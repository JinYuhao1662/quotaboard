"""仅通过本地标准流调用 Codex 的托管设备登录与额度接口。每个实例串行使用。"""

from __future__ import annotations

import json
import os
import signal
import subprocess
import threading
import time
from contextlib import suppress
from pathlib import Path

from . import __version__

_RPC_TIMEOUT = 15
_MAX_LINE = 1024 * 1024
_DISCONNECTED = "Codex 客户端连接中断"
_INVALID = "Codex 客户端返回的数据格式异常"
_ERRORS = {
    "initialize": "Codex 初始化失败，请检查 CLI 版本",
    "initialized": "Codex 初始化失败",
    "account/login/start": "无法发起 Codex 设备授权，请检查网络和 CLI 版本",
    "account/login/cancel": "取消 Codex 设备授权失败",
    "account/read": "读取 Codex 账号失败，请检查登录状态",
    "account/rateLimits/read": "读取 Codex 额度失败，请检查网络或重新授权",
    "account/logout": "退出 Codex 登录失败",
}


class RpcError(Exception):
    """可展示的固定错误。不能带入 CLI 输出、凭证、路径或原始异常。"""


def _environment(home: Path) -> dict[str, str]:
    # 从空环境开始，避免继承服务进程的登录、代理、请求地址或调试设置。
    env = dict.fromkeys(("CODEX_HOME", "HOME", "TMPDIR", "TEMP", "TMP"), str(home))
    if os.name == "nt":
        root = os.environ["SystemRoot"]
        env.update(SystemRoot=root, PATH=os.path.join(root, "System32"),
                   USERPROFILE=str(home), APPDATA=str(home), LOCALAPPDATA=str(home))
    else:
        env["PATH"] = os.defpath
    return env


class CodexClient:
    """home 由调用方预先创建，专属于本次授权或已绑定的账号。"""

    def __init__(self, executable: Path, home: Path):
        self._exe = executable
        self._home = home
        self._proc = None
        self._reader = None
        self._condition = threading.Condition()
        self._closed = False
        self._id = 0
        self._reply = None
        self._completed: dict[str, bool] = {}

    def __enter__(self) -> CodexClient:
        if self._proc is not None or self._closed:
            raise RpcError("Codex 客户端不能重复启动")
        try:
            home = self._home.resolve(strict=True)
            exe = self._exe.resolve(strict=True)
            if os.name == "nt" and exe.suffix.lower() != ".exe":
                raise RpcError("请指定原生 codex.exe 的路径")
            self._proc = subprocess.Popen(
                [exe, "app-server", "-c", 'cli_auth_credentials_store="file"',
                 "-c", 'forced_login_method="chatgpt"', "-c", "project_root_markers=[]",
                 "-c", "analytics.enabled=false", "-c", "check_for_update_on_startup=false"],
                cwd=home, env=_environment(home), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL, start_new_session=os.name != "nt", umask=0o077,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
            )
            self._reader = threading.Thread(target=self._read, args=(self._proc.stdout,), daemon=True)
            self._reader.start()
            self._call("initialize", {"clientInfo": {
                "name": "quotaboard", "title": "QuotaBoard", "version": __version__,
            }})
            self._send("initialized", {})
            return self
        except RpcError:
            self._close()
            raise
        except (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError):
            self._close()
            raise RpcError("无法启动 Codex，请检查 CLI 路径和目录权限") from None

    def __exit__(self, exc_type, exc_value, traceback):
        self._close()

    def _close(self):
        proc, self._proc = self._proc, None
        if proc is None:
            return
        with suppress(OSError):
            proc.stdin.close()
        try:
            proc.wait(timeout=1)
        except (OSError, subprocess.TimeoutExpired):
            # POSIX 的 npm 启动器可能派生原生 CLI，连同独立进程组一起回收。
            if os.name != "nt":
                with suppress(OSError):
                    os.killpg(proc.pid, signal.SIGKILL)
            with suppress(OSError, subprocess.TimeoutExpired):
                proc.kill()
                proc.wait(timeout=2)
        if self._reader and self._reader.ident is not None:
            self._reader.join(timeout=1)
        else:
            with suppress(OSError):
                proc.stdout.close()

    def _read(self, stream):
        # Windows 的匿名管道不支持 select。让单独的线程读取，调用方限时等待。
        try:
            with stream:
                while line := stream.readline(_MAX_LINE + 1):
                    if len(line) > _MAX_LINE:
                        break
                    msg = json.loads(line)
                    if not isinstance(msg, dict):
                        break
                    with self._condition:
                        if msg.get("method") == "account/login/completed":
                            # 通知可能比 login/start 响应更早到达。只缓存 ID 和结果。
                            params = msg.get("params")
                            if isinstance(params, dict) and isinstance(params.get("loginId"), str):
                                self._completed[params["loginId"]] = (
                                    params.get("success") is True and params.get("error") is None
                                )
                        elif "method" not in msg and type(msg.get("id")) is int and msg["id"] == self._id:
                            self._reply = msg
                        else:
                            continue
                        self._condition.notify_all()
        except (OSError, ValueError, RecursionError):
            pass
        finally:
            with self._condition:
                self._closed = True
                self._condition.notify_all()

    def _send(self, method: str, params: dict | None):
        if method not in _ERRORS or self._proc is None or self._closed:
            raise RpcError(_DISCONNECTED)
        msg = {"method": method}
        if method != "initialized":
            self._id += 1
            msg["id"] = self._id
        if params is not None:
            msg["params"] = params
        try:
            self._proc.stdin.write(json.dumps(msg).encode() + b"\n")
            self._proc.stdin.flush()
        except (OSError, ValueError, TypeError):
            raise RpcError(_DISCONNECTED) from None

    def _call(self, method: str, params: dict | None = None) -> dict:
        with self._condition:
            self._reply = None
            self._send(method, params)
            if not self._condition.wait_for(lambda: self._reply is not None or self._closed, _RPC_TIMEOUT):
                raise RpcError("Codex 请求超时，请稍后重试")
            reply, self._reply = self._reply, None
        if reply is None:
            raise RpcError(_DISCONNECTED)
        if "error" in reply:
            raise RpcError(_ERRORS[method])
        if not isinstance(reply.get("result"), dict):
            raise RpcError(_INVALID)
        return reply["result"]

    def start_login(self) -> dict:
        result = self._call("account/login/start", {"type": "chatgptDeviceCode"})
        fields = ("loginId", "verificationUrl", "userCode")
        if result.get("type") != "chatgptDeviceCode" or not all(
            isinstance(result.get(k), str) and result[k] for k in fields
        ):
            raise RpcError(_INVALID)
        return result

    def wait_login(self, login_id: str, cancel: threading.Event, timeout: float) -> None:
        deadline = time.monotonic() + timeout
        with self._condition:
            while True:
                remaining = deadline - time.monotonic()
                if cancel.is_set() or remaining <= 0:
                    # 取消后不等待回复，避免再消耗一次完整的 RPC 超时。
                    with suppress(RpcError):
                        self._send("account/login/cancel", {"loginId": login_id})
                    raise RpcError("已取消 Codex 设备授权" if cancel.is_set() else "Codex 设备授权超时")
                if login_id in self._completed:
                    if not self._completed.pop(login_id):
                        raise RpcError("Codex 设备授权失败，请重新授权")
                    return
                if self._closed or self._proc is None:
                    raise RpcError(_DISCONNECTED)
                self._condition.wait(min(0.2, remaining))

    def account(self) -> dict | None:
        # 托管模式由 Codex 按需刷新，避免每次轮询都强制轮换。
        result = self._call("account/read", {"refreshToken": False})
        if "account" not in result or not isinstance(result["account"], (dict, type(None))):
            raise RpcError(_INVALID)
        return result["account"]

    def rate_limits(self) -> dict:
        return self._call("account/rateLimits/read")

    def logout(self) -> None:
        self._call("account/logout")
