"""看板用户迁移、密码持久化及会话的隔离。"""

import json

import pytest

from quotaboard import auth as users
from quotaboard.auth import Auth, hash_password, normalize_username, set_password
from quotaboard.storage import ValidationError


@pytest.fixture(autouse=True)
def configure(monkeypatch):
    monkeypatch.setenv("QUOTABOARD_ADMIN", " Chief ")
    monkeypatch.setattr(users, "hash_password", lambda pw: hash_password(pw, iterations=1000))


@pytest.fixture
def files(tmp_path):
    return tmp_path / "auth.json", tmp_path / "LOCKDOWN.json"


def test_legacy_password_migrates_to_admin_only(files):
    path, _ = files
    old_hash = hash_password("existing", iterations=1000)
    path.write_text(json.dumps(old_hash), "utf-8")
    auth = Auth.open(*files, fail_delay=0)
    assert auth.admin == "chief" and auth.users() == ["chief"]
    assert json.loads(path.read_text("utf-8")) == {"version": 2, "users": {"chief": old_hash}}
    assert auth.login("", "existing", "ip")[0] is None
    assert auth.login("missing", "existing", "ip")[0] is None
    token, _ = auth.login("CHIEF", "existing", "ip")
    assert auth.username(token) == "chief"


def test_cli_preserves_existing_users_even_before_migration(files):
    path, _ = files
    path.write_text(json.dumps(hash_password("original", iterations=1000)), "utf-8")
    set_password(path, "Sally", "password1")
    set_password(path, "sally", "password2")
    auth = Auth.open(*files, fail_delay=0)
    assert auth.users() == ["chief", "sally"]
    assert auth.login("chief", "original", "ip")[0]
    assert not auth.login("sally", "password1", "ip")[0]
    assert auth.login("sally", "password2", "ip")[0]
    assert "password" not in path.read_text("utf-8")


def test_env_bootstrap_does_not_reset_changed_password(files):
    assert Auth.open(*files) is None
    with pytest.raises(ValidationError):
        Auth.open(*files, env_password="short")
    auth = Auth.open(*files, env_password="bootstrap")
    token, _ = auth.login("chief", "bootstrap", "ip")
    auth.change_password(token, "bootstrap", "changed!")
    restored = Auth.open(*files, env_password="bootstrap", fail_delay=0)
    assert not restored.login("chief", "bootstrap", "ip")[0]
    assert restored.login("chief", "changed!", "ip")[0]


def test_create_user_and_change_only_own_password(files):
    auth = Auth.open(*files, env_password="admin-pw", fail_delay=0)
    auth.create_user("  Bob.smith-_1 ", "12345678")
    with pytest.raises(ValidationError, match="已存在"):
        auth.create_user("bob.smith-_1", "new-pass")
    admin, _ = auth.login("chief", "admin-pw", "ip")
    bob, _ = auth.login("BOB.SMITH-_1", "12345678", "ip")
    other, _ = auth.login("bob.smith-_1", "12345678", "ip")
    with pytest.raises(ValidationError):
        auth.change_password(bob, "admin-pw", "new-pass")
    assert auth.check(other)
    auth.change_password(bob, "12345678", "new-pass")
    assert auth.username(admin) == "chief"
    assert auth.username(bob) == "bob.smith-_1"
    assert auth.username(other) is None
    with pytest.raises(ValidationError):
        auth.change_password(other, "new-pass", "hijacked")
    restored = Auth.open(*files, fail_delay=0)
    assert not restored.login("bob.smith-_1", "12345678", "ip")[0]
    assert restored.login("bob.smith-_1", "new-pass", "ip")[0]
    assert restored.login("chief", "admin-pw", "ip")[0]
    assert "new-pass" not in files[0].read_text("utf-8")


@pytest.mark.parametrize("value", [None, [], 42, "", "  ", "a b", "a/b", "x" * 65, "非英文"])
def test_username_validation(value):
    with pytest.raises(ValidationError):
        normalize_username(value)


@pytest.mark.parametrize("pw", [None, {}, 12345678, "", "1234567", "\ud800" * 8])
def test_invalid_password_cannot_be_saved(files, pw):
    auth = Auth.open(*files, env_password="admin-pw")
    token, _ = auth.login("chief", "admin-pw", "ip")
    before = files[0].read_bytes()
    with pytest.raises(ValidationError):
        set_password(files[0], "chief", pw)
    with pytest.raises(ValidationError):
        auth.create_user("bob", pw)
    with pytest.raises(ValidationError):
        auth.change_password(token, "admin-pw", pw)
    assert auth.users() == ["chief"] and files[0].read_bytes() == before


def test_change_password_checks_expiry_and_counts_failures(files):
    auth = Auth.open(*files, env_password="admin-pw", max_failures=2, fail_delay=0)
    expired, _ = auth.login("chief", "admin-pw", "ip")
    auth.sessions[expired]["seen"] -= auth.session_seconds + 1
    with pytest.raises(ValidationError, match="失效"):
        auth.change_password(expired, "admin-pw", "new-pass")
    token, _ = auth.login("chief", "admin-pw", "ip")
    for _ in range(2):
        with pytest.raises(ValidationError, match="当前密码"):
            auth.change_password(token, "bad", "new-pass")
    assert auth.locked and files[1].exists() and not auth.check(token)


def test_disk_error_leaves_in_memory_user_table_unchanged(files, monkeypatch):
    auth = Auth.open(*files, env_password="admin-pw")
    token, _ = auth.login("chief", "admin-pw", "ip")

    def fail(*_):
        raise OSError("disk full")

    monkeypatch.setattr(users, "_save_records", fail)
    with pytest.raises(OSError):
        auth.create_user("bob", "password")
    with pytest.raises(OSError):
        auth.change_password(token, "admin-pw", "new-pass")
    assert auth.users() == ["chief"]
    assert auth.login("chief", "admin-pw", "ip")[0]
