"""登录、会话、自锁的行为测试。"""

import http.client
import http.cookies
import json
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

import pytest

from quotaboard.auth import Auth, hash_password, verify_password
from quotaboard.server import QuotaServer
from quotaboard.storage import Storage


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


OPENER = urllib.request.build_opener(NoRedirect)


def request(url, method="GET", data=None, headers=None, form=None):
    """返回 (status, headers, body_bytes)，不跟随重定向。"""
    body = None
    hdrs = dict(headers or {})
    if form is not None:
        body = urllib.parse.urlencode(form).encode()
        hdrs["Content-Type"] = "application/x-www-form-urlencoded"
    elif data is not None:
        body = json.dumps(data).encode()
        hdrs["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=body, method=method, headers=hdrs)
    try:
        with OPENER.open(req, timeout=5) as r:
            return r.status, r.headers, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.headers, e.read()


@pytest.fixture
def srv(tmp_path, monkeypatch):
    monkeypatch.setenv("QUOTABOARD_ADMIN", "jinyuhao")
    auth = Auth(hash_password("correct horse", iterations=1000), tmp_path / "LOCKDOWN.json", max_failures=3, session_hours=1, fail_delay=0)
    server = QuotaServer(("127.0.0.1", 0), Storage(tmp_path / "accounts.json"), auth)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    server.test_thread = thread
    server.tmp_path = tmp_path
    try:
        yield server
    finally:
        if thread.is_alive():
            server.shutdown()
        server.server_close()


def url(server, path):
    return f"http://127.0.0.1:{server.server_address[1]}{path}"


def cookie_of(headers):
    c = http.cookies.SimpleCookie()
    c.load(headers.get("Set-Cookie", ""))
    return c


def test_password_hashing_roundtrip():
    rec = hash_password("s3cret-pass", iterations=1000)
    assert verify_password("s3cret-pass", rec) and not verify_password("S3cret-pass", rec)
    assert not verify_password("x", {"algo": "pbkdf2_sha256"})


def test_unauthenticated_requests_are_denied(srv):
    status, headers, _ = request(url(srv, "/"))
    assert status == 302 and headers["Location"] == "/login"
    status, _, body = request(url(srv, "/api/accounts"))
    assert status == 401 and json.loads(body)["error"] == "未登录"
    status, _, _ = request(url(srv, "/api/accounts"), "POST", data={"name": "x"})
    assert status == 401
    status, headers, body = request(url(srv, "/login"))
    assert status == 200 and "text/html" in headers["Content-Type"] and 'name="username"' in body.decode() and 'name="password"' in body.decode()


def test_login_logout_flow(srv):
    status, headers, body = request(url(srv, "/login"), "POST", form={"username": "jinyuhao", "password": "wrong"})
    assert status == 401 and "还可尝试 2 次" in body.decode()

    status, headers, _ = request(url(srv, "/login"), "POST", form={"username": "jinyuhao", "password": "correct horse"})
    assert status == 302 and headers["Location"] == "/"
    c = cookie_of(headers)["qb_session"]
    assert c["httponly"] and c["samesite"] == "Strict" and c["path"] == "/"
    cookie = {"Cookie": f"qb_session={c.value}"}

    status, _, body = request(url(srv, "/api/health"), headers=cookie)
    assert status == 200 and json.loads(body)["authEnabled"] is True
    status, _, _ = request(url(srv, "/api/accounts"), headers=cookie)
    assert status == 200
    status, headers, _ = request(url(srv, "/login"), headers=cookie)
    assert status == 302 and headers["Location"] == "/", "已登录访问 /login 应回首页"

    status, headers, _ = request(url(srv, "/logout"), "POST", headers=cookie)
    assert status == 302 and headers["Location"] == "/login"
    assert cookie_of(headers)["qb_session"]["max-age"] == "0"
    status, _, _ = request(url(srv, "/api/accounts"), headers=cookie)
    assert status == 401, "退出后旧会话失效"


def login(srv, name="jinyuhao", password="correct horse"):
    status, headers, _ = request(url(srv, "/login"), "POST", form={"username": name, "password": password})
    assert status == 302
    return {"Cookie": "qb_session=" + cookie_of(headers)["qb_session"].value}


def test_user_management_api(srv):
    assert request(url(srv, "/login"), "POST", form={"password": "correct horse"})[0] == 401
    admin = login(srv)
    endpoint = url(srv, "/api/users")
    assert request(endpoint, "POST", {"username": "alice", "password": "short"}, admin)[0] == 400
    status, _, body = request(endpoint, "POST", {"username": "Alice", "password": "new pass"}, admin)
    assert status == 201 and json.loads(body)["users"] == ["alice", "jinyuhao"]
    assert request(endpoint, "POST", {"username": "alice", "password": "new pass"}, admin)[0] == 400
    alice = login(srv, "alice", "new pass")
    old = login(srv, "alice", "new pass")
    assert request(endpoint, "POST", {"username": "bob", "password": "new pass"}, alice)[0] == 403
    change = url(srv, "/api/password")
    assert request(change, "POST", {"currentPassword": "new pass", "newPassword": "short"}, alice)[0] == 400
    assert request(change, "POST", {"currentPassword": "new pass", "newPassword": "updated!"}, alice)[0] == 200
    assert request(url(srv, "/api/accounts"), headers=old)[0] == 401
    assert request(url(srv, "/api/accounts"), headers=alice)[0] == 200
    assert login(srv, "alice", "updated!") and login(srv)


def test_denied_writes_consume_body_and_keep_connection(srv):
    srv.auth.create_user("alice", "alice-pw")
    headers = {**login(srv, "alice", "alice-pw"), "Content-Type": "application/json"}
    conn = http.client.HTTPConnection(*srv.server_address, timeout=5)
    try:
        conn.connect()
        sock = conn.sock
        for method, path in (("POST", "/api/users"), ("POST", "/api/accounts"), ("DELETE", "/api/accounts/1")):
            conn.request(method, path, json.dumps({"name": "a" * 8192}), headers)
            res = conn.getresponse()
            assert res.status == 403 and json.loads(res.read())["error"]
            conn.request("GET", "/api/accounts", headers=headers)
            res = conn.getresponse()
            assert res.status == 200 and json.loads(res.read())["accounts"] == []
            assert conn.sock is sock
    finally:
        conn.close()


def test_account_permissions_and_quota_scope(srv, monkeypatch):
    from quotaboard import quota

    admin = login(srv)
    srv.auth.create_user("alice", "alice-pw")
    srv.auth.create_user("bob", "bobs-pass")
    alice = login(srv, "alice", "alice-pw")
    base = url(srv, "/api/accounts")
    sample = {"name": "plan", "provider": "ChatGPT 500$", "password": "pw", "resetDay": 2,
              "resetTime": "08:00", "used": 3, "subStart": "2026-12-10", "account": "test@example.com"}
    credentials = {}
    for i, owners in enumerate((["Alice", "bob", "alice"], ["bob"], ["jinyuhao"], ["alice"]), 1):
        email = f"{i}@example.com"
        row = {**sample, "owners": owners, "account": email, "archived": i == 4}
        assert request(base, "POST", row, admin)[0] == 201
        credentials[email] = {"accessToken": "private-token", "accountId": f"id-{i}"}
    srv.quota.credentials_path.write_text(json.dumps(credentials), "utf-8")
    assert request(base, "POST", sample, alice)[0] == 403
    assert request(base, "POST", {**sample, "owners": ["unknown"]}, admin)[0] == 400
    root = json.loads(request(base, headers=admin)[2])
    assert root["isAdmin"] and len(root["accounts"]) == 4 and root["accounts"][0]["owners"] == ["alice", "bob"]
    data = json.loads(request(base + "?user=bob", headers=alice)[2])
    assert data["username"] == "alice" and not data["isAdmin"] and "users" not in data
    assert [a["id"] for a in data["accounts"]] == [1, 4]
    assert data["accounts"][0]["owners"] == ["alice"] and data["accounts"][0]["quotaConfigured"]
    assert "bob" not in json.dumps(data) and "private-token" not in json.dumps(data)
    health = json.loads(request(url(srv, "/api/health"), headers=alice)[2])
    assert health["count"] == 2 and "dataPath" not in health and "mtime" not in health
    assert request(base + "/2", headers=alice)[0] == 404
    assert request(base + "/2", "PATCH", {"used": 45}, alice)[0] == 404
    assert request(base + "/1", "DELETE", headers=alice)[0] == 403
    for edit in ({"owners": ["alice"]}, {"owner": "alice"}, {"used": 2, "password": "new"}, {"archived": True}):
        assert request(base + "/1", "PUT", edit, alice)[0] == 403
    assert request(base + "/4", "PUT", {"used": 42}, alice)[0] == 403
    calls = []

    def fake_probe(token, account_id):
        calls.append(account_id)
        return {"quotaWindows": [{"label": "每周", "used": 78, "seconds": 604800, "resetAt": None}],
                "quotaPlan": "ChatGPT pro", "used": 78}

    monkeypatch.setattr(quota, "probe", fake_probe)
    assert request(base + "/2/refresh", "POST", headers=alice)[0] == 404
    assert request(base + "/4/refresh", "POST", headers=alice)[0] == 400
    assert request(base + "/1/refresh", "POST", headers=alice)[0] == 200
    batch = json.loads(request(base + "/refresh", "POST", {"ids": [2]}, alice)[2])
    assert batch == {"results": [{"id": 1, "ok": True}]} and calls == ["id-1", "id-1"]
    assert srv.storage.get(1)["used"] == 78 and srv.storage.get(2)["used"] == 3
    changed = json.loads(request(base + "/1", "PUT", {"used": 35}, alice)[2])
    assert changed["owners"] == ["alice"] and "quotaWindows" not in changed and changed["used"] == 35
    assert srv.storage.get(1)["owners"] == ["alice", "bob"]
    assert request(base + "/1", "PUT", {"owners": ["bob"]}, admin)[0] == 200
    assert request(base + "/1", headers=alice)[0] == 404
    assert request(base + "/1/refresh", "POST", headers=alice)[0] == 404
    assert len(json.loads(request(base + "/refresh", "POST", headers=admin)[2])["results"]) == 3


def test_owner_can_only_replace_credentials_for_assigned_accounts(srv, monkeypatch, caplog):
    from quotaboard import quota

    srv.auth.create_user("alice", "alice-pw")
    admin, alice = login(srv), login(srv, "alice", "alice-pw")
    base = url(srv, "/api/accounts")
    for i, owners in enumerate((["alice", "jinyuhao"], ["jinyuhao"], ["alice"], ["alice"]), 1):
        srv.storage.create({
            "name": "plan", "provider": "ChatGPT 500$" if i != 4 else "Claude",
            "account": f"test{i}@example.com", "password": "plan-pw", "resetDay": 2,
            "resetTime": "08:00", "used": 3, "subStart": "2026-12-10", "owners": owners, "archived": i == 3,
        })
    pair = {"accessToken": "private-token-value", "accountId": "private-account-value"}
    path = srv.quota.credentials_path
    endpoint = base + "/1/credentials"
    assert request(endpoint, "POST", pair)[0] == 401
    assert request(base + "/2/credentials", "POST", pair, alice)[0] == 404
    assert request(base + "/3/credentials", "POST", pair, alice)[0] == 400
    assert request(base + "/4/credentials", "POST", pair, alice)[0] == 400
    assert request(endpoint, "POST", {**pair, "account": "test2@example.com"}, alice)[0] == 400
    assert request(endpoint, "POST", {"accessToken": "invalid"}, alice)[0] == 400
    assert not path.exists()
    status, _, body = request(endpoint, "POST", pair, alice)
    assert status == 200 and json.loads(body) == {"ok": True}
    assert json.loads(path.read_text("utf-8")) == {"test1@example.com": pair}
    called = []

    def probe(token, account_id):
        called.append((token, account_id))
        return {"used": 42, "quotaWindows": [], "quotaPlan": "ChatGPT"}

    monkeypatch.setattr(quota, "probe", probe)
    assert request(base + "/1/refresh", "POST", {}, alice)[0] == 200
    assert called == [(pair["accessToken"], pair["accountId"])]
    for user in (admin, alice):
        for target in (base, base + "/1", endpoint):
            _, _, response = request(target, headers=user)
            for secret in pair.values():
                assert secret not in response.decode() + srv.storage.path.read_text("utf-8") + caplog.text
    assert json.loads(request(base + "/1", headers=alice)[2])["quotaConfigured"] is True
    srv.storage.update(2, {"account": "TEST1@example.com"})
    changed = {**pair, "accessToken": "replacement"}
    assert request(endpoint, "POST", changed, alice)[0] == 400
    srv.storage.update(1, {"owners": ["jinyuhao"]})
    assert request(endpoint, "POST", changed, alice)[0] == 404
    assert json.loads(path.read_text("utf-8")) == {"test1@example.com": pair}
    assert request(endpoint, "POST", changed, admin)[0] == 200


def test_login_returns_to_requested_page(srv):
    status, headers, _ = request(url(srv, "/?user=%E6%88%91"))
    assert status == 302 and headers["Location"] == "/login?next=%2F%3Fuser%3D%25E6%2588%2591"
    status, _, body = request(url(srv, headers["Location"]))
    assert status == 200 and 'action="/login?next=%2F%3Fuser%3D%25E6%2588%2591"' in body.decode()
    status, headers, _ = request(url(srv, headers["Location"]), "POST", form={"username": "jinyuhao", "password": "correct horse"})
    assert status == 302 and headers["Location"] == "/?user=%E6%88%91"
    # 站外地址不跟随
    status, headers, _ = request(url(srv, "/login?next=//evil.example/"), "POST", form={"username": "jinyuhao", "password": "correct horse"})
    assert status == 302 and headers["Location"] == "/"


def test_lockdown_after_repeated_failures(srv):
    for i in range(2):
        status, _, _ = request(url(srv, "/login"), "POST", form={"username": "jinyuhao", "password": f"bad{i}"})
        assert status == 401
    status, _, body = request(url(srv, "/login"), "POST", form={"username": "jinyuhao", "password": "bad3"})
    assert status == 403 and "已锁定" in body.decode()

    lock = srv.tmp_path / "LOCKDOWN.json"
    assert lock.exists() and json.loads(lock.read_text("utf-8"))["failures"] == 3
    assert srv.lockdown_triggered
    srv.test_thread.join(timeout=5)
    assert not srv.test_thread.is_alive(), "触发自锁后 serve_forever 应退出"


def test_no_auth_server_is_open(tmp_path):
    server = QuotaServer(("127.0.0.1", 0), Storage(tmp_path / "accounts.json"), None)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        status, headers, _ = request(url(server, "/login"))
        assert status == 302 and headers["Location"] == "/"
        status, _, body = request(url(server, "/api/health"))
        assert status == 200 and json.loads(body)["authEnabled"] is False
    finally:
        server.shutdown()
        server.server_close()


def test_cli_refuses_public_bind_without_password(tmp_path, capsys):
    from quotaboard.server import main

    code = main(["serve", "--host", "0.0.0.0", "--port", "0", "--data", str(tmp_path / "a.json")])
    assert code == 2


def test_cli_refuses_to_start_when_locked(tmp_path):
    from quotaboard.server import main

    (tmp_path / "LOCKDOWN.json").write_text('{"time": "t", "ip": "1.2.3.4", "failures": 5}', "utf-8")
    code = main(["serve", "--host", "127.0.0.1", "--port", "0", "--data", str(tmp_path / "a.json")])
    assert code == 3
    assert main(["unlock", "--data", str(tmp_path / "a.json")]) == 0
    assert not (tmp_path / "LOCKDOWN.json").exists()


def test_cli_set_password_writes_hash(tmp_path):
    from quotaboard.server import main
    from quotaboard.auth import load_password_record

    data = tmp_path / "a.json"
    assert main(["set-password", "--data", str(data), "--password", "short"]) == 1
    assert main(["set-password", "--data", str(data), "--password", "long-enough-pw"]) == 0
    rec = load_password_record(tmp_path / "auth.json")
    assert rec["algo"] == "pbkdf2_sha256" and verify_password("long-enough-pw", rec)


@pytest.fixture
def fake_codex(srv, monkeypatch):
    """在临时目录模拟设备授权。手动凭证查询也不能访问外网。"""
    import sys
    from pathlib import Path
    from quotaboard.codex_rpc import RpcError

    class FakeClient:
        approved = threading.Event()
        email = "alice@example.com"

        def __init__(self, executable, home):
            assert home.resolve().is_relative_to(srv.tmp_path.resolve())
            self.auth_path = home / "auth.json"

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def start_login(self):
            return {"type": "chatgptDeviceCode", "loginId": "upstream-id",
                    "verificationUrl": "https://auth.openai.com/codex/device", "userCode": "DEMO-ABCD"}

        def wait_login(self, login_id, cancel, timeout):
            assert login_id == "upstream-id"
            deadline = time.monotonic() + min(timeout, 10)
            while not self.approved.wait(0.01):
                if cancel.is_set():
                    raise RpcError("已取消")
                if time.monotonic() >= deadline:
                    raise RpcError("模拟登录超时")
            self.auth_path.write_text("{}", "utf-8")

        def account(self):
            return {"type": "chatgpt", "email": self.email, "planType": "plus"}

        def rate_limits(self):
            assert self.auth_path.is_file()
            primary = {"usedPercent": 15, "windowDurationMins": 300, "resetsAt": 1800000000}
            return {"rateLimits": {"primary": primary, "secondary": None}}

        def logout(self):
            self.auth_path.unlink(missing_ok=True)

    def manual_probe(token, account_id):
        assert (token, account_id) == ("demo-token", "demo-id")
        return {"used": 42, "quotaWindows": [], "quotaPlan": "ChatGPT"}

    monkeypatch.setattr("quotaboard.oauth.CodexClient", FakeClient)
    monkeypatch.setattr(srv.quota.oauth, "executable", Path(sys.executable))
    monkeypatch.setattr("quotaboard.quota.probe", manual_probe)
    srv.auth.create_user("alice", "alice-pw")
    srv.storage.create({
        "name": "plan", "provider": "ChatGPT 500$", "account": FakeClient.email, "password": "plan-pw",
        "resetDay": 2, "resetTime": "08:00", "used": 3, "subStart": "2026-12-10", "owners": ["alice"],
    })
    return FakeClient


def start_oauth(account, cookie):
    status, _, body = request(account + "/oauth/start", "POST", {}, cookie)
    assert status == 200, body
    data = json.loads(body)
    assert data["verificationUrl"] == "https://auth.openai.com/codex/device"
    assert data["userCode"] == "DEMO-ABCD" and data["loginId"] and data["expiresIn"] > 0
    return {"loginId": data["loginId"]}


def oauth_status(account, cookie, ticket, *, wait=False):
    deadline = time.monotonic() + 5
    while True:
        status, _, body = request(account + "/oauth/status", "POST", ticket, cookie)
        assert status == 200, body
        result = json.loads(body)
        if not wait or result["status"] != "pending":
            return result
        assert time.monotonic() < deadline, "模拟登录未结束"
        time.sleep(0.01)


def test_oauth_permissions_and_request_validation(srv, fake_codex):
    alice = login(srv, "alice", "alice-pw")
    base = url(srv, "/api/accounts")
    sample = srv.storage.get(1)
    srv.storage.create({**sample, "account": "admin@example.com", "owners": ["jinyuhao"]})
    srv.storage.create({**sample, "account": "archived@example.com", "archived": True})
    srv.storage.create({**sample, "account": "claude@example.com", "provider": "Claude"})
    for action in ("start", "status", "cancel", "disconnect"):
        path = "/oauth/" + action
        data = {"loginId": "sample"} if action in ("status", "cancel") else {}
        assert request(base + "/1" + path, "POST", data)[0] == 401
        assert request(base + "/2" + path, "POST", data, alice)[0] == 404
        assert request(base + "/99" + path, "POST", data, alice)[0] == 404
        assert request(base + "/1" + path, "POST", {"account": "extra"}, alice)[0] == 400
    for key in (3, 4):
        assert request(f"{base}/{key}/oauth/start", "POST", {}, alice)[0] == 400


def test_oauth_status_and_cancel_require_initiating_session(srv, fake_codex):
    alice = login(srv, "alice", "alice-pw")
    other_session = login(srv, "alice", "alice-pw")
    account = url(srv, "/api/accounts/1")
    srv.storage.create({**srv.storage.get(1), "account": "second@example.com"})
    ticket = start_oauth(account, alice)
    for action in ("status", "cancel"):
        path = "/oauth/" + action
        assert request(account + path, "POST", ticket, other_session)[0] == 400
        assert request(url(srv, "/api/accounts/2") + path, "POST", ticket, alice)[0] == 400
        assert request(account + path, "POST", {"loginId": 123}, alice)[0] == 400
    assert oauth_status(account, alice, ticket)["status"] == "pending"
    assert request(account + "/oauth/cancel", "POST", ticket, alice)[0] == 200
    assert oauth_status(account, alice, ticket, wait=True)["status"] == "cancelled"
    assert json.loads(request(account, headers=alice)[2])["quotaConfigured"] is False


@pytest.mark.parametrize("manual", [False, True])
def test_oauth_refresh_and_disconnect(srv, fake_codex, manual):
    alice = login(srv, "alice", "alice-pw")
    account = url(srv, "/api/accounts/1")
    pair = {"accessToken": "demo-token", "accountId": "demo-id"}
    if manual:
        assert request(account + "/credentials", "POST", pair, alice)[0] == 200

    def check_mode(mode):
        row = json.loads(request(account, headers=alice)[2])
        assert row["quotaMode"] == mode and row["quotaConfigured"] is (mode is not None)
        assert "DEMO-ABCD" not in json.dumps(row)

    ticket = start_oauth(account, alice)
    assert oauth_status(account, alice, ticket)["status"] == "pending"
    check_mode("manual" if manual else None)
    fake_codex.approved.set()
    assert oauth_status(account, alice, ticket, wait=True)["status"] == "success"
    check_mode("oauth")
    assert "quotaWindows" not in json.loads(request(account, headers=alice)[2])
    assert request(account + "/credentials", "POST", {**pair, "accessToken": "other"}, alice)[0] == 400
    assert request(account + "/refresh", "POST", {}, alice)[0] == 200
    row = json.loads(request(account, headers=alice)[2])
    assert row["used"] == 15 and row["quotaWindows"][0]["seconds"] == 18000
    status, _, body = request(account + "/oauth/disconnect", "POST", {}, alice)
    assert status == 200 and json.loads(body) == {"ok": True}
    check_mode("manual" if manual else None)
    if manual:
        assert request(account + "/refresh", "POST", {}, alice)[0] == 200
        assert srv.storage.get(1)["used"] == 42


def test_oauth_export_returns_auth_file_for_admin_only(srv, fake_codex):
    admin, alice = login(srv), login(srv, "alice", "alice-pw")
    account = url(srv, "/api/accounts/1")
    assert request(account + "/oauth/export", "POST", {}, admin)[0] == 400
    home = bind_oauth(srv, fake_codex, alice)
    content = '{"tokens":{"access_token":"demo","refresh_token":"demo-r"}}\n'
    (home / "auth.json").write_text(content, "utf-8")
    assert request(account + "/oauth/export", "POST", {})[0] == 401
    assert request(account + "/oauth/export", "POST", {}, alice)[0] == 403
    assert request(account + "/oauth/export", "POST", {"extra": 1}, admin)[0] == 400
    status, _, body = request(account + "/oauth/export", "POST", {}, admin)
    assert status == 200 and json.loads(body) == {"content": content}
    (home / "auth.json").unlink()
    assert request(account + "/oauth/export", "POST", {}, admin)[0] == 400


def test_oauth_wrong_email_does_not_bind(srv, fake_codex):
    admin = login(srv)
    account = url(srv, "/api/accounts/1")
    fake_codex.email = "other@example.com"
    ticket = start_oauth(account, admin)
    fake_codex.approved.set()
    result = oauth_status(account, admin, ticket, wait=True)
    assert result["status"] == "failed" and result["error"]
    row = json.loads(request(account, headers=admin)[2])
    assert row["quotaConfigured"] is False and row["quotaMode"] is None


def bind_oauth(srv, fake_codex, cookie):
    account = url(srv, "/api/accounts/1")
    ticket = start_oauth(account, cookie)
    fake_codex.approved.set()
    assert oauth_status(account, cookie, ticket, wait=True) == {"status": "success"}
    fake_codex.approved.clear()
    home, = srv.quota.oauth.root.iterdir()
    assert (home / "auth.json").is_file()
    return home


def wait_oauth_cleanup(home):
    deadline = time.monotonic() + 5
    while home.exists():
        assert time.monotonic() < deadline, "临时授权目录未清理"
        time.sleep(0.01)


def test_oauth_failed_reauthorization_preserves_private_binding(srv, fake_codex):
    alice, admin = login(srv, "alice", "alice-pw"), login(srv)
    base = url(srv, "/api/accounts")
    account = base + "/1"
    original = bind_oauth(srv, fake_codex, alice)
    ref = srv.storage.get(1)["oauthRef"]
    ticket = start_oauth(account, alice)
    replacement, = set(srv.quota.oauth.root.iterdir()) - {original}
    fake_codex.email = "wrong@example.com"
    fake_codex.approved.set()
    assert oauth_status(account, alice, ticket, wait=True)["status"] == "failed"
    wait_oauth_cleanup(replacement)
    assert srv.storage.get(1)["oauthRef"] == ref and (original / "auth.json").is_file()

    fake_codex.email = "alice@example.com"
    status, _, body = request(account + "/refresh", "POST", {}, alice)
    assert status == 200 and json.loads(body) == {"results": [{"id": 1, "ok": True}]}
    for cookie in (alice, admin):
        for endpoint, method, data in ((base, "GET", None), (account, "GET", None), (account, "PUT", {"used": 15})):
            status, _, body = request(endpoint, method, data, cookie)
            assert status == 200 and b"oauthRef" not in body and ref.encode() not in body
            row = json.loads(body)
            assert (row["accounts"][0] if endpoint == base else row)["quotaMode"] == "oauth"


@pytest.mark.parametrize("change", [{"archived": True}, {"account": "new@example.com"}])
def test_oauth_account_change_retires_login(srv, fake_codex, change):
    admin = login(srv)
    home = bind_oauth(srv, fake_codex, admin)
    status, _, body = request(url(srv, "/api/accounts/1"), "PUT", change, admin)
    assert status == 200 and json.loads(body)["quotaConfigured"] is False
    assert "oauthRef" not in srv.storage.get(1)
    wait_oauth_cleanup(home)


@pytest.mark.parametrize("action", ["logout", "reassign"])
def test_oauth_pending_login_cannot_bind_after_losing_access(srv, fake_codex, action):
    alice, admin = login(srv, "alice", "alice-pw"), login(srv)
    account = url(srv, "/api/accounts/1")
    ticket = start_oauth(account, alice)
    home, = srv.quota.oauth.root.iterdir()
    if action == "logout":
        assert request(url(srv, "/logout"), "POST", headers=alice)[0] == 302
    else:
        assert request(account, "PUT", {"owners": ["jinyuhao"]}, admin)[0] == 200
    expected = 401 if action == "logout" else 404
    assert request(account + "/oauth/status", "POST", ticket, alice)[0] == expected
    fake_codex.approved.set()
    wait_oauth_cleanup(home)
    assert "oauthRef" not in srv.storage.get(1)
    assert json.loads(request(account, headers=admin)[2])["quotaConfigured"] is False


def test_oauth_requires_same_origin_when_present(srv, fake_codex):
    alice = login(srv, "alice", "alice-pw")
    account = url(srv, "/api/accounts/1")
    origin = url(srv, "")
    secure_origin = origin.replace("http://", "https://")
    for value in ("https://other.example.com", "null", "http://[invalid", secure_origin):
        headers = {**alice, "Origin": value}
        assert request(account + "/oauth/start", "POST", {}, headers)[0] == 403
    proxy = {**alice, "Origin": secure_origin, "X-Forwarded-Proto": "https"}
    assert request(account + "/oauth/start", "POST", {}, proxy)[0] == 403
    ticket = start_oauth(account, {**alice, "Origin": origin})
    srv.trust_proxy = True
    assert oauth_status(account, proxy, ticket)["status"] == "pending"
    for action in ("status", "cancel", "disconnect"):
        data = {} if action == "disconnect" else ticket
        headers = {**proxy, "Origin": "https://other.example.com"}
        assert request(account + "/oauth/" + action, "POST", data, headers)[0] == 403
    assert request(account + "/oauth/cancel", "POST", ticket, proxy)[0] == 200
