"""Codex 额度查询与定时刷新。只使用模拟的 HTTP 响应。"""

import io
import json
import os
import threading
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import pytest

from quotaboard import quota
from quotaboard.server import build_parser
from quotaboard.storage import Storage, ValidationError


USAGE = {
    "plan_type": "pro",
    "rate_limit": {
        "primary_window": {"used_percent": 95, "limit_window_seconds": 18000, "reset_at": 1700000000},
        "secondary_window": {"used_percent": "32.7", "limit_window_seconds": 604800},
    },
}
SAMPLE = {
    "name": "主号", "provider": "ChatGPT 500$", "account": "One@example.com", "password": "p",
    "resetDay": 3, "resetTime": "08:00", "subStart": "2026-09-09", "used": 25, "owners": ["one"],
}
PAIR = {"accessToken": "fake-token", "accountId": "fake-id"}


@pytest.fixture(autouse=True)
def http(monkeypatch):
    requests = []

    def fake_open(opener, req, *, timeout):
        requests.append((opener, req, timeout))
        return io.BytesIO(json.dumps(USAGE).encode())

    monkeypatch.setattr(urllib.request.OpenerDirector, "open", fake_open)
    return requests


@pytest.fixture
def service(tmp_path):
    storage = Storage(tmp_path / "accounts.json")
    storage.create(SAMPLE)
    service = quota.QuotaService(storage, tmp_path / "codex.json")
    try:
        yield service
    finally:
        service.stop()


def configure(service, data=None):
    if data is None:
        data = {"one@example.com": PAIR}
    service.credentials_path.write_text(json.dumps(data), "utf-8-sig")


def test_command_defaults_to_manual_refresh(monkeypatch):
    monkeypatch.delenv("QUOTABOARD_REFRESH_MINUTES", raising=False)
    assert build_parser().parse_args(["serve"]).refresh_minutes == 0


def test_probe_request_and_window_normalization(http):
    fields = quota.probe("fake-token", "fake-id")
    assert fields == {
        "quotaPlan": "ChatGPT pro", "used": 95,
        "quotaWindows": [
            {"label": "5小时", "used": 95, "seconds": 18000, "resetAt": "2023-11-14T22:13:20Z"},
            {"label": "每周", "used": 33, "seconds": 604800, "resetAt": None},
        ],
    }
    (opener, req, timeout), = http
    assert req.full_url == "https://chatgpt.com/backend-api/codex/usage" and req.get_method() == "GET"
    assert 0 < timeout <= 10
    assert {k.lower(): v for k, v in req.header_items()} == {
        "authorization": "Bearer fake-token", "chatgpt-account-id": "fake-id",
        "user-agent": "codex_cli_rs", "originator": "codex_cli_rs",
    }
    redirect, = [h for h in opener.handlers if isinstance(h, urllib.request.HTTPRedirectHandler)]
    assert redirect.redirect_request(req, None, 302, "", {}, "https://example.org") is None


@pytest.mark.parametrize("usage", [
    {}, {"rate_limit": {"primary_window": {"reset_at": 1700000000}}},
    {"rate_limit": {"primary_window": {"used_percent": "NaN"}}},
    {"rate_limit": {"primary_window": {"used_percent": "fake-token"}}},
])
def test_invalid_payload_does_not_look_like_unused_quota(monkeypatch, usage):
    monkeypatch.setattr(urllib.request.OpenerDirector, "open", lambda *a, **kw: io.BytesIO(json.dumps(usage).encode()))
    with pytest.raises(quota.ProbeError) as exc:
        quota.probe("fake-token", "fake-id")
    assert "fake-token" not in str(exc.value)


def test_reload_config_and_batch_filter(service, http):
    storage = service.storage
    for i, provider in enumerate(("Codex", "OpenAI 5X", "GPT", "Claude", "ChatGPT 20X"), 2):
        storage.create({**SAMPLE, "provider": provider, "account": f"{i}@example.com", "archived": i == 6})
    initial = storage.path.read_bytes()
    assert service.annotate(storage.list())[0]["quotaConfigured"] is False
    assert [r["ok"] for r in service.refresh(storage.list())] == [False] * 4
    assert storage.path.read_bytes() == initial and not http

    configure(service, {
        "one@example.com": PAIR, "2@example.com": {"accessToken": "other", "accountId": "other-id"},
        "3@example.com": {"accessToken": "fake-token\nInjected: header", "accountId": "3"},
        "4@example.com": {"accessToken": "no-id"}, "5@example.com": PAIR, "6@example.com": PAIR,
    })
    rows = service.annotate(storage.list())
    assert [r.get("quotaConfigured") for r in rows] == [True, True, False, False, None, True]
    assert "fake-token" not in json.dumps(rows)
    results = service.refresh(storage.list())
    assert [(r["id"], r["ok"]) for r in results] == [(1, True), (2, True), (3, False), (4, False)]
    assert sorted(req.get_header("Chatgpt-account-id") for _, req, _ in http) == ["fake-id", "other-id"]
    assert "fake-token" not in storage.path.read_text("utf-8") + json.dumps(results)
    assert "quotaConfigured" not in storage.get(1)
    assert [a["used"] for a in storage.list()] == [95, 95, 25, 25, 25, 25]

    service.credentials_path.write_text("{invalid", "utf-8")
    assert service.annotate(storage.list())[0]["quotaConfigured"] is False
    assert "读取失败" in service.refresh([storage.get(1)])[0]["error"]
    assert len(http) == 2


def test_http_error_preserves_last_success_and_redacts_details(service, monkeypatch, caplog):
    configure(service)
    storage = service.storage
    assert service.refresh(storage.list()) == [{"id": 1, "ok": True}]
    saved = storage.get(1)
    assert saved["quotaUpdatedAt"] == saved["quotaCheckedAt"] and saved["quotaError"] == ""

    def unauthorized(*args, **kwargs):
        raise urllib.error.HTTPError(quota.USAGE_URL, 401, "fake-token", {}, io.BytesIO(b"fake-id"))

    with monkeypatch.context() as m:
        m.setattr(urllib.request.OpenerDirector, "open", unauthorized)
        results = service.refresh(storage.list())
    assert not results[0]["ok"] and "401" in results[0]["error"]
    failed = storage.get(1)
    assert failed["quotaError"] == results[0]["error"]
    for key in ("used", "quotaWindows", "quotaUpdatedAt", "quotaPlan"):
        assert failed[key] == saved[key]
    for secret in PAIR.values():
        assert secret not in json.dumps(results) + storage.path.read_text("utf-8") + caplog.text
    assert service.refresh(storage.list())[0]["ok"] and storage.get(1)["quotaError"] == ""


@pytest.mark.parametrize("change", [
    {"used": 72}, {"archived": True}, {"owners": ["other"]}, {"account": "other@example.com"},
])
def test_do_not_overwrite_edits_during_probe(service, monkeypatch, change):
    configure(service)
    storage = service.storage

    def edit_during_probe(*args):
        storage.update(1, change)
        return quota._parse_usage(USAGE)

    monkeypatch.setattr(quota, "probe", edit_during_probe)
    assert not service.refresh(storage.list())[0]["ok"]
    assert storage.get(1)["used"] == change.get("used", 25) and "quotaWindows" not in storage.get(1)


def test_manual_and_scheduled_refresh_share_work(service, monkeypatch):
    service.refresh_minutes = 15
    configure(service, {"one@example.com": PAIR, "two@example.com": {**PAIR, "accountId": "other-id"}})
    started = threading.Event()
    release = threading.Event()
    calls = []

    def slow_probe(token, account_id):
        calls.append(account_id)
        if account_id == "fake-id":
            started.set()
            assert release.wait(3)
        else:
            release.set()
        return quota._parse_usage(USAGE)

    monkeypatch.setattr(quota, "probe", slow_probe)
    service.start()
    assert started.wait(3)
    # 首轮查询仍在进行。手动查询第 2 个账号会放行第 1 个账号，且不会重复查询它。
    service.storage.create({**SAMPLE, "account": "two@example.com"})
    assert service.refresh(service.storage.list()) == [{"id": 1, "ok": True}, {"id": 2, "ok": True}]
    assert calls == ["fake-id", "other-id"]


def test_default_disables_scheduler_but_keeps_manual_refresh(service):
    service.start()
    assert service._thread is None
    configure(service)
    assert service.refresh(service.storage.list()) == [{"id": 1, "ok": True}]


def test_save_credentials_preserves_other_entries_and_rotates_in_place(service, http):
    other = {"accessToken": "", "accountId": ""}
    configure(service, {"OTHER@example.com": other, "one@example.com": PAIR})
    acc = service.storage.get(1)
    service.save_credentials(acc, " new-token ", " new-id ")
    assert json.loads(service.credentials_path.read_text("utf-8")) == {
        "OTHER@example.com": other, "one@example.com": {"accessToken": "new-token", "accountId": "new-id"},
    }
    if os.name != "nt":
        assert service.credentials_path.stat().st_mode & 0o077 == 0
    assert service.annotate([acc])[0]["quotaConfigured"]
    assert service.refresh([acc]) == [{"id": 1, "ok": True}]
    assert http[0][1].get_header("Authorization") == "Bearer new-token"
    assert "new-token" not in service.storage.path.read_text("utf-8")


@pytest.mark.parametrize("change,token,account_id", [
    ({"provider": "Claude"}, "fake-token", "fake-id"),
    ({"archived": True}, "fake-token", "fake-id"),
    ({}, "", "fake-id"), ({}, "fake-token", None), ({}, 3, "fake-id"),
    ({}, "fake-token\nheader", "fake-id"), ({}, "fake-token", "fake-id invalid"),
])
def test_invalid_credentials_never_saved_or_echoed(service, change, token, account_id):
    with pytest.raises(ValidationError) as exc:
        service.save_credentials({**SAMPLE, **change}, token, account_id)
    assert "fake-token" not in str(exc.value) and "fake-id" not in str(exc.value)
    assert not service.credentials_path.exists()


@pytest.mark.parametrize("bad", ["[]", '{"fake-token":'])
def test_corrupt_credentials_file_never_overwritten(service, bad):
    service.credentials_path.write_text(bad, "utf-8")
    with pytest.raises(ValidationError) as exc:
        service.save_credentials(SAMPLE, "fake-token", "fake-id")
    assert "fake-token" not in str(exc.value)
    assert service.credentials_path.read_text("utf-8") == bad


def test_failed_replace_preserves_old_file_and_removes_temp(service, monkeypatch):
    configure(service)
    target = service.credentials_path
    original = target.read_bytes()
    before = set(target.parent.iterdir())

    def denied(src, dst):
        assert src.parent == target.parent and dst == target
        raise PermissionError("fake-token")

    monkeypatch.setattr(quota.os, "replace", denied)
    with pytest.raises(ValidationError) as exc:
        service.save_credentials(SAMPLE, "new-token", "new-id")
    assert "fake-token" not in str(exc.value)
    assert target.read_bytes() == original and set(target.parent.iterdir()) == before


def test_concurrent_credential_writes_are_serialized(service):
    def save(i):
        service.save_credentials({**SAMPLE, "account": f"{i}@example.com"}, f"token-{i}", f"id-{i}")

    with ThreadPoolExecutor(4) as pool:
        list(pool.map(save, range(4)))
    entries = json.loads(service.credentials_path.read_text("utf-8"))
    assert len(entries) == 4 and all(entries[f"{i}@example.com"]["accountId"] == f"id-{i}" for i in range(4))


def test_rotation_prevents_stale_write_and_allows_immediate_refresh(service, monkeypatch):
    configure(service)
    acc = service.storage.get(1)
    started = threading.Event()
    release = threading.Event()

    def delayed_probe(token, account_id):
        if token == "fake-token":
            started.set()
            assert release.wait(5)
            return quota._parse_usage(USAGE)
        release.set()
        return quota._parse_usage({"rate_limit": {"primary_window": {"used_percent": 7}}})

    monkeypatch.setattr(quota, "probe", delayed_probe)
    with ThreadPoolExecutor(1) as pool:
        first = pool.submit(service.refresh, [acc])
        assert started.wait(3)
        service.save_credentials(acc, "new-token", "other-id")
        assert service.refresh([acc]) == [{"id": 1, "ok": True}]
        assert not first.result()[0]["ok"]
    assert service.storage.get(1)["used"] == 7


def test_app_server_prefers_codex_bucket_and_normalizes_minutes():
    limits = {
        "rateLimits": {"limitId": "other", "primary": {"usedPercent": 100}},
        "rateLimitsByLimitId": {"codex": {
            "primary": {"usedPercent": 95, "windowDurationMins": 300, "resetsAt": 1700000000},
            "secondary": {"usedPercent": 32.7, "windowDurationMins": 10080, "resetsAt": None},
        }},
    }
    assert quota._parse_limits({"planType": "pro"}, limits) == quota._parse_usage(USAGE)
    for bad in [None, {}, {"limitId": "other", "primary": {"usedPercent": 99}},
                {"primary": {"usedPercent": True}}, {"secondary": {"usedPercent": "bad"}}]:
        with pytest.raises(quota.RpcError):
            quota._parse_limits({}, {"rateLimits": bad})


def test_restart_keeps_active_login_and_cleans_only_owned_orphans(service, monkeypatch, http):
    manager = service.oauth
    manager.root.mkdir()
    ref = "a" * 32
    live = manager._home(1, ref)
    orphan = manager._home(1, "b" * 32)
    unrelated = manager._home(1, "c" * 32)
    for home in (live, orphan, unrelated):
        home.mkdir()
        if home != unrelated:
            (home / ".quotaboard").touch()
    (live / "auth.json").write_text("{}", "utf-8")
    service.storage.set_oauth(service.storage.get(1), ref, viewer="one")
    configure(service)
    service.stop()

    class Client:
        def __init__(self, executable, home):
            assert home == live

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def account(self):
            return {"type": "chatgpt", "email": "ONE@EXAMPLE.COM", "planType": "plus"}

        def rate_limits(self):
            return {"rateLimits": {"primary": {"usedPercent": 13}}}

    monkeypatch.setattr("quotaboard.oauth.CodexClient", Client)
    restored = quota.QuotaService(Storage(service.storage.path), service.credentials_path, 0)
    try:
        restored.start()
        assert restored.refresh(restored.storage.list()) == [{"id": 1, "ok": True}]
        assert restored.storage.get(1)["used"] == 13
        (live / "auth.json").unlink()
        assert not restored.refresh(restored.storage.list())[0]["ok"]
        assert restored.storage.get(1)["used"] == 13
        assert not http  # 独立登录失效不能静默切换到旧的手动凭证
    finally:
        restored.stop()
    assert not orphan.exists() and live.exists() and unrelated.exists()


def test_disconnect_during_managed_refresh_cannot_restore_old_quota(service, monkeypatch):
    current = service.storage
    current.set_oauth(current.get(1), "d" * 32, viewer="one")

    def race(acc):
        current.set_oauth(acc, None, viewer="one")
        return quota._parse_usage(USAGE)

    monkeypatch.setattr(service.oauth, "probe", race)
    assert not service.refresh(current.list())[0]["ok"]
    assert current.get(1)["used"] == 25
    assert "quotaWindows" not in current.get(1)
