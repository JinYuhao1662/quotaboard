"""看板用户、PBKDF2 密码哈希、内存会话与连续失败自锁。"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import re
import secrets
import tempfile
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from .storage import ValidationError

log = logging.getLogger("quotaboard.auth")

PBKDF2_ITERATIONS = 600_000
COOKIE_NAME = "qb_session"


def normalize_username(value: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", value.strip()):
        raise ValidationError("用户名限 1 到 64 位英文字母、数字、下划线、点或短横线")
    return value.strip().lower()


def admin_username() -> str:
    return normalize_username(os.environ.get("QUOTABOARD_ADMIN", "jinyuhao"))


def _validate_password(password: str) -> None:
    if not isinstance(password, str) or len(password) < 8:
        raise ValidationError("密码至少 8 位")
    try:
        password.encode("utf-8")
    except UnicodeEncodeError:
        raise ValidationError("密码包含无效字符") from None


def hash_password(password: str, iterations: int = PBKDF2_ITERATIONS) -> dict:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return {"algo": "pbkdf2_sha256", "iterations": iterations, "salt": salt.hex(), "hash": digest.hex()}


def verify_password(password: str, record: dict) -> bool:
    if not isinstance(password, str):
        return False
    try:
        digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(record["salt"]), int(record["iterations"]))
        return hmac.compare_digest(digest.hex(), str(record["hash"]))
    except (KeyError, TypeError, ValueError, OverflowError):
        return False


def _load_records(auth_file: Path) -> tuple[dict[str, dict], bool]:
    """返回用户哈希表和旧格式标记。单口令只迁给指定管理员。"""
    try:
        doc = json.loads(Path(auth_file).read_text("utf-8"))
    except FileNotFoundError:
        return {}, False
    if isinstance(doc, dict) and doc.get("algo") == "pbkdf2_sha256":
        return {admin_username(): doc}, True
    users = doc.get("users") if isinstance(doc, dict) and doc.get("version") == 2 else None
    if not isinstance(users, dict) or not users or any(
        normalize_username(name) != name or not isinstance(rec, dict) or rec.get("algo") != "pbkdf2_sha256"
        for name, rec in users.items()
    ):
        raise RuntimeError(f"用户文件格式不对：{auth_file}")
    return users, False


def _save_records(auth_file: Path, records: dict[str, dict]) -> None:
    auth_file = Path(auth_file)
    auth_file.parent.mkdir(parents=True, exist_ok=True)
    f = tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=auth_file.parent, delete=False)
    tmp = Path(f.name)
    try:
        with f:
            json.dump({"version": 2, "users": records}, f, indent=2)
            f.write("\n")
        tmp.replace(auth_file)
    finally:
        tmp.unlink(missing_ok=True)


def load_password_record(auth_file: Path) -> dict | None:
    """读取管理员哈希，兼容旧调用方。"""
    records, _ = _load_records(auth_file)
    return records.get(admin_username())


def save_password_record(auth_file: Path, record: dict, *, username: str | None = None) -> None:
    """替换单个用户的哈希。未指定用户名时延用原接口，更新管理员。"""
    name = admin_username() if username is None else normalize_username(username)
    records, _ = _load_records(auth_file)
    records[name] = record
    _save_records(auth_file, records)


def set_password(auth_file: Path, username: str, password: str) -> None:
    """命令行创建或重置指定用户，保留其他用户的密码。"""
    name = normalize_username(username)
    _validate_password(password)
    save_password_record(auth_file, hash_password(password), username=name)


def read_lockdown(lockdown_file: Path) -> dict | None:
    """有锁定文件就返回其内容（解析失败也算锁定），没有返回 None。"""
    try:
        return json.loads(Path(lockdown_file).read_text("utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, json.JSONDecodeError):
        return {"time": "?", "ip": "?", "failures": "?"}


class Auth:
    """每个会话绑定一个用户名。连续验证失败时清空所有会话并触发自锁。"""

    @classmethod
    def open(cls, auth_file: Path, lockdown_file: Path, *, env_password: str | None = None, **kwargs) -> Auth | None:
        records, legacy = _load_records(auth_file)
        admin = admin_username()
        if admin not in records and env_password:
            _validate_password(env_password)
            records[admin] = hash_password(env_password)
            _save_records(auth_file, records)
        elif not records:
            return None
        elif admin not in records:
            raise RuntimeError(f"管理员 {admin} 不存在，请检查 QUOTABOARD_ADMIN 或先执行 set-password")
        elif legacy:
            _save_records(auth_file, records)
        return cls(records, lockdown_file, auth_file=auth_file, **kwargs)

    def __init__(
        self,
        record: dict,
        lockdown_file: Path,
        *,
        auth_file: Path | None = None,
        max_failures: int = 5,
        session_hours: float = 24,
        fail_delay: float = 1.0,
        on_lockdown: Callable[[], None] | None = None,
    ):
        self.admin = admin_username()
        self._records = {self.admin: record} if record.get("algo") == "pbkdf2_sha256" else record
        self._auth_file = auth_file
        self.lockdown_file = Path(lockdown_file)
        self.max_failures = max(1, int(max_failures))
        self.session_seconds = float(session_hours) * 3600
        self.fail_delay = fail_delay
        self.on_lockdown = on_lockdown
        self.failures = 0
        self.locked = False
        self.sessions: dict[str, dict] = {}
        self._lock = threading.Lock()

    def users(self) -> list[str]:
        with self._lock:
            return sorted(self._records)

    def _store_password(self, name: str, password: str) -> None:
        """持锁调用。写入成功之后才替换内存中的哈希。"""
        updated = {**self._records, name: hash_password(password)}
        if self._auth_file is not None:
            _save_records(self._auth_file, updated)
        self._records = updated

    def create_user(self, username: str, password: str) -> None:
        name = normalize_username(username)
        _validate_password(password)
        with self._lock:
            if name in self._records:
                raise ValidationError("用户名已存在")
            self._store_password(name, password)

    def change_password(self, token: str | None, current: str, new: str) -> None:
        _validate_password(new)
        with self._lock:
            session = self._session(token)
            if not session:
                raise ValidationError("登录已失效，请重新登录")
            name = session["username"]
            if verify_password(current, self._records[name]):
                self._store_password(name, new)
                self.sessions = {
                    key: s for key, s in self.sessions.items() if key == token or s["username"] != name
                }
                self.failures = 0
                return
            self._failed(session["ip"])
        if self.fail_delay:
            time.sleep(self.fail_delay)
        raise ValidationError("当前密码不正确")

    # ---- 登录 / 会话 ----
    def login(self, username: str, password: str, ip: str) -> tuple[str | None, int]:
        """返回 (会话令牌或 None, 剩余可尝试次数)。"""
        try:
            name = normalize_username(username)
        except ValidationError:
            name = ""
        with self._lock:
            if self.locked:
                return None, 0
            # 未知用户名也做同样的密码计算，避免通过响应时间区分用户是否存在。
            record = self._records.get(name)
            if verify_password(password, record or self._records[self.admin]) and record is not None:
                self.failures = 0
                token = secrets.token_urlsafe(32)
                now = time.time()
                self.sessions[token] = {"username": name, "created": now, "seen": now, "ip": ip}
                log.info("登录成功：%s 来自 %s", name, ip)
                return token, self.max_failures
            remaining = self._failed(ip)
        if self.fail_delay:
            time.sleep(self.fail_delay)  # 拖慢暴力尝试；放在锁外，不阻塞其它请求
        return None, max(0, remaining)

    def _session(self, token: str | None) -> dict | None:
        """持锁调用，检查并延长会话。"""
        s = self.sessions.get(token) if token else None
        if not s:
            return None
        now = time.time()
        if now - s["seen"] > self.session_seconds:
            del self.sessions[token]
            return None
        s["seen"] = now
        return s

    def username(self, token: str | None) -> str | None:
        with self._lock:
            session = self._session(token)
            return session["username"] if session else None

    def check(self, token: str | None) -> bool:
        return self.username(token) is not None

    def logout(self, token: str | None) -> None:
        if token:
            with self._lock:
                self.sessions.pop(token, None)

    # ---- 自锁 ----
    def _failed(self, ip: str) -> int:
        self.failures += 1
        remaining = self.max_failures - self.failures
        log.warning("用户名或密码错误（来源 %s），连续失败 %d/%d", ip, self.failures, self.max_failures)
        if remaining <= 0:
            self._lockdown(ip)
        return remaining

    def _lockdown(self, ip: str) -> None:
        self.locked = True
        self.sessions.clear()
        info = {
            "time": datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
            "ip": ip,
            "failures": self.failures,
        }
        try:
            self.lockdown_file.parent.mkdir(parents=True, exist_ok=True)
            self.lockdown_file.write_text(json.dumps(info, ensure_ascii=False, indent=2) + "\n", "utf-8")
        except OSError:
            log.exception("写入锁定文件失败：%s", self.lockdown_file)
        log.critical(
            "连续 %d 次口令错误（最后来源 %s），服务已锁定并停止。处理：先 python -m quotaboard set-password 换口令，再 python -m quotaboard unlock 后重新启动。",
            self.failures, ip,
        )
        if self.on_lockdown:
            self.on_lockdown()
