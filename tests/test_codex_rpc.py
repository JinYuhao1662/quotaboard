"""用独立 Python 子进程模拟 stdio，不运行 Codex 或访问网络。"""

import json
import os
from pathlib import Path
import subprocess
import sys
import threading

import pytest

from quotaboard import codex_rpc
from quotaboard.codex_rpc import CodexClient, RpcError


FAKE = r"""
import json, sys, time

mode = sys.argv[1]
def emit(**msg):
    print(json.dumps(msg))

def completed(login_id, success):
    emit(method="account/login/completed", params={
        "loginId": login_id, "success": success, "error": None if success else "fake-secret",
    })

print("fake-secret", file=sys.stderr)
for line in sys.stdin:
    with open("requests.jsonl", "a", encoding="utf-8") as log:
        log.write(line)
    msg = json.loads(line)
    method = msg["method"]
    if method == "initialized":
        continue
    rid = msg["id"]
    if method == "initialize":
        if mode == "init_error":
            emit(id=rid, error={"message": "fake-secret"})
        elif mode == "hang":
            time.sleep(15)
        else:
            emit(id=rid, result={"userAgent": "mock"})
    elif method == "account/login/start":
        if mode == "early":
            completed("login-42", True)
        completed("someone-else", False)
        emit(id=rid, result={
            "type": "chatgptDeviceCode", "loginId": "login-42",
            "verificationUrl": "https://auth.openai.com/codex/device", "userCode": "TEST-0000",
        })
        if mode == "failure":
            completed("login-42", False)
    elif method == "account/login/cancel":
        completed("login-42", False)
    elif method == "account/read":
        if mode == "malformed":
            print("fake-secret")
            break
        emit(id=rid + 10, result={"account": None})
        emit(method="account/updated", params={"authMode": "chatgpt"})
        account = {"type": "chatgpt", "email": "a@example.com", "planType": "pro"}
        emit(id=rid, result={"account": None if mode == "empty" else account})
    elif method == "account/rateLimits/read":
        if mode == "error":
            emit(id=rid, error={"code": -1, "message": "fake-secret"})
        else:
            emit(id=rid, result={"rateLimits": {"primary": {"usedPercent": 25}}})
    elif method == "account/logout":
        emit(id=rid, result={})
    else:
        raise AssertionError(method)
"""


@pytest.fixture
def client(tmp_path, monkeypatch):
    for key in ("CODEX_HOME", "HOME", "CODEX_API_KEY", "OPENAI_API_KEY", "OPENAI_BASE_URL",
                "CODEX_ACCESS_TOKEN", "HTTPS_PROXY", "RUST_LOG"):
        monkeypatch.setenv(key, "fake-secret")
    popen = subprocess.Popen
    children = []
    # Windows 虚拟环境的启动器会再派生一个解释器，直接使用原生解释器测试进程回收。
    python = Path(sys.base_prefix) / "python.exe" if os.name == "nt" else Path(sys.executable)

    def make(mode):
        def launch(args, **options):
            assert args[1] == "app-server" and "--listen" not in args
            assert 'cli_auth_credentials_store="file"' in args
            assert 'forced_login_method="chatgpt"' in args
            assert options["stderr"] == subprocess.DEVNULL
            env = options["env"]
            assert "fake-secret" not in env.values()
            assert Path(env["HOME"]) == Path(env["CODEX_HOME"]) == options["cwd"] == tmp_path.resolve()
            if os.name == "nt":
                assert env["USERPROFILE"] == env["HOME"]
            proc = popen([python, "-I", "-u", "-c", FAKE, mode], **options)
            children.append(proc)
            return proc

        monkeypatch.setattr(subprocess, "Popen", launch)
        return CodexClient(python, tmp_path)

    yield make
    for proc in children:
        assert proc.poll() is not None and proc.stdin.closed and proc.stdout.closed


def requests(tmp_path):
    return [json.loads(line) for line in (tmp_path / "requests.jsonl").read_text("utf-8").splitlines()]


def test_early_login_and_reads(client, tmp_path):
    with client("early") as rpc:
        login = rpc.start_login()
        assert login["userCode"] == "TEST-0000"
        rpc.wait_login(login["loginId"], threading.Event(), 1)
        assert rpc.account() == {"type": "chatgpt", "email": "a@example.com", "planType": "pro"}
        assert rpc.rate_limits() == {"rateLimits": {"primary": {"usedPercent": 25}}}
        rpc.logout()
    sent = requests(tmp_path)
    assert [m["method"] for m in sent] == [
        "initialize", "initialized", "account/login/start", "account/read",
        "account/rateLimits/read", "account/logout",
    ]
    assert "id" not in sent[1]
    assert sent[2]["params"] == {"type": "chatgptDeviceCode"}
    assert sent[3]["params"] == {"refreshToken": False}
    assert "params" not in sent[4] and "params" not in sent[5]


def test_empty_account(client):
    with client("empty") as rpc:
        assert rpc.account() is None


@pytest.mark.parametrize("cancelled", [True, False])
def test_login_cancel_or_timeout(client, tmp_path, cancelled):
    cancel = threading.Event()
    with client("pending") as rpc:
        login = rpc.start_login()
        timer = threading.Timer(0.03, cancel.set)
        if cancelled:
            timer.start()
        try:
            with pytest.raises(RpcError, match="取消" if cancelled else "超时"):
                rpc.wait_login(login["loginId"], cancel, 1 if cancelled else 0.05)
        finally:
            timer.cancel()
    message = requests(tmp_path)[-1]
    assert message["method"] == "account/login/cancel"
    assert message["params"] == {"loginId": "login-42"}


@pytest.mark.parametrize("mode", ["init_error", "failure", "error", "malformed"])
def test_redacted_errors(client, mode):
    with pytest.raises(RpcError) as error:
        with client(mode) as rpc:
            if mode == "failure":
                rpc.wait_login(rpc.start_login()["loginId"], threading.Event(), 1)
            elif mode == "error":
                rpc.rate_limits()
            else:
                rpc.account()
    assert "fake-secret" not in str(error.value)
    assert "Codex" in str(error.value)


def test_hung_process_is_reaped_on_init_timeout(client, monkeypatch):
    monkeypatch.setattr(codex_rpc, "_RPC_TIMEOUT", 0.1)
    with pytest.raises(RpcError, match="超时"):
        with client("hang"):
            pytest.fail("不应完成初始化")


def test_missing_executable(tmp_path):
    with pytest.raises(RpcError) as error:
        with CodexClient(tmp_path / "fake-secret.exe", tmp_path):
            pytest.fail("不应启动成功")
    assert "fake-secret" not in str(error.value)
