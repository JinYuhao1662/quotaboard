"""Codex 托管登录。每次授权使用新的私有目录，校验通过才替换当前授权。"""

from __future__ import annotations

import logging
import os
import re
import secrets
import shutil
import subprocess
import threading
import time
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from .codex_rpc import CodexClient, RpcError
from .storage import Storage, ValidationError

log = logging.getLogger("quotaboard.oauth")
DEVICE_URL = "https://auth.openai.com/codex/device"
LOGIN_SECONDS = 15 * 60
MAX_LOGINS = 4
DEFAULT_BIN = Path(__file__).resolve().parent.parent / "bin" / ("codex.exe" if os.name == "nt" else "codex")


def _secure_root(root: Path) -> None:
    root.mkdir(mode=0o700, exist_ok=True)
    if root.is_symlink() or root.is_junction() or not root.is_dir():
        raise RpcError("Codex 登录目录无效")
    if os.name == "nt":
        # 子目录及 CLI 创建的文件继承受限 ACL。使用 SID 避免依赖操作系统语言。
        subprocess.run(
            [os.path.join(os.environ["SystemRoot"], "System32", "icacls.exe"), str(root),
             "/inheritance:r", "/grant:r", "*S-1-3-4:(OI)(CI)F", "*S-1-5-18:(OI)(CI)F",
             "*S-1-5-32-544:(OI)(CI)F"],
            capture_output=True, timeout=10, check=True, creationflags=subprocess.CREATE_NO_WINDOW,
        )
    else:
        root.chmod(0o700)


@dataclass
class _Login:
    owner: bytes
    ticket: str = field(default_factory=lambda: secrets.token_urlsafe(32))
    cancel: threading.Event = field(default_factory=threading.Event)
    status: str = "pending"
    error: str = ""
    deadline: float = 0


class OAuthManager:
    def __init__(self, storage: Storage, parse_limits: Callable[[dict, dict], dict]):
        self.storage = storage
        self.parse_limits = parse_limits
        self.root = storage.path.parent.absolute() / "codex-oauth"
        self.executable = Path(os.environ.get("QUOTABOARD_CODEX_BIN") or DEFAULT_BIN).absolute()
        self._lock = threading.Lock()
        self._sessions: dict[int, _Login] = {}
        self._pool = ThreadPoolExecutor(max_workers=MAX_LOGINS, thread_name_prefix="device-login")
        self._cleanup = ThreadPoolExecutor(max_workers=2, thread_name_prefix="device-logout")
        self._stopped = False
        self._prepared = False
        self._account_locks: dict[int, threading.Lock] = {}
        storage.on_oauth_detach = self.retire

    def _home(self, key: int, ref: str) -> Path:
        if not isinstance(ref, str) or not re.fullmatch("[0-9a-f]{32}", ref) or type(key) is not int:
            raise RpcError("Codex 授权记录无效，请重新授权")
        home = self.root / f"{key}-{ref}"
        if (self.root.is_symlink() or self.root.is_junction() or home.is_symlink() or home.is_junction()
                or home.resolve().parent != self.root.resolve()):
            raise RpcError("Codex 登录目录无效")
        return home

    def _account_lock(self, key: int) -> threading.Lock:
        with self._lock:
            return self._account_locks.setdefault(key, threading.Lock())

    def recover(self) -> None:
        """启动时只处理本服务创建且已无账号引用的登录，保留仍在使用的授权。"""
        if not self.root.is_dir() or self.root.is_symlink() or self.root.is_junction():
            return
        try:
            live = {a["id"]: a.get("oauthRef") for a in self.storage.list()}
            for entry in self.root.iterdir():
                match = re.fullmatch(r"([1-9]\d{0,17})-([0-9a-f]{32})", entry.name)
                if match and (entry / ".quotaboard").is_file():
                    key, ref = int(match[1]), match[2]
                    if live.get(key) != ref:
                        self.retire(key, ref)
        except (OSError, RuntimeError, ValueError):
            log.warning("未能检查中断的 Codex 授权，保留现有登录目录")

    def _check_account(self, client: CodexClient, email: str) -> dict:
        account = client.account()
        if not account or account.get("type") != "chatgpt":
            raise RpcError("Codex 登录已失效，请重新授权")
        actual = account.get("email")
        if not isinstance(actual, str) or actual.strip().casefold() != email.strip().casefold():
            raise RpcError("授权邮箱与看板账号不一致，请使用该账号重新授权")
        return account

    def _read(self, client: CodexClient, email: str) -> dict:
        account = self._check_account(client, email)
        return self.parse_limits(account, client.rate_limits())

    def probe(self, acc: dict) -> dict:
        key = acc["id"]
        with self._account_lock(key):
            home = self._home(key, acc["oauthRef"])
            if not (home / "auth.json").is_file():
                raise RpcError("服务器上的 Codex 登录已失效，请重新授权")
            with CodexClient(self.executable, home) as client:
                return self._read(client, acc["account"])

    def export_auth(self, acc: dict) -> str:
        """返回该账号 Codex 登录目录中 auth.json 的完整内容（供本人迁移到其他设备）。"""
        if not acc.get("oauthRef"):
            raise ValidationError("此账号尚未完成 Codex 授权")
        key = acc["id"]
        with self._account_lock(key):
            try:
                home = self._home(key, acc["oauthRef"])
            except RpcError as exc:
                raise ValidationError(str(exc)) from None
            path = home / "auth.json"
            if path.is_symlink() or not path.is_file():
                raise ValidationError("服务器上的 Codex 登录已失效，请重新授权")
            try:
                return path.read_text("utf-8")
            except (OSError, UnicodeDecodeError):
                raise ValidationError("无法读取 Codex 授权文件，请稍后重试") from None

    def start(self, acc: dict, viewer: str | None, owner: bytes, valid: Callable[[], bool]) -> dict:
        if not self.executable.is_file():
            raise ValidationError("服务器尚未安装 Codex CLI，请联系管理员")
        if not re.fullmatch(r"[^@\s]+@[^@\s]+", acc["account"]):
            raise ValidationError("请先将账号填写为 Codex 登录邮箱")
        key = acc["id"]
        job = _Login(owner)
        ready = Future()
        with self._lock:
            if self._stopped:
                raise ValidationError("服务正在关闭")
            previous = self._sessions.get(key)
            if previous and previous.status == "pending":
                raise ValidationError("该账号已有授权正在进行，请先取消或等待过期")
            if sum(j.status == "pending" for j in self._sessions.values()) >= MAX_LOGINS:
                raise ValidationError("正在授权的账号较多，请稍后重试")
            self._sessions[key] = job
            self._pool.submit(self._login, acc, viewer, valid, job, ready)
        try:
            return ready.result(timeout=45)
        except TimeoutError:
            job.cancel.set()
            raise ValidationError("获取设备码超时，请稍后重试") from None

    def status(self, key: int, owner: bytes, ticket: str, *, cancel: bool = False) -> dict:
        with self._lock:
            job = self._sessions.get(key)
            if not job or job.owner != owner or not isinstance(ticket, str) or job.ticket != ticket:
                raise ValidationError("找不到本次授权，请在发起授权的页面操作")
            if cancel and job.status == "pending":
                job.cancel.set()
                job.status = "cancelled"
            return {"status": job.status, **({"error": job.error} if job.error else {})}

    def _login(self, acc: dict, viewer: str | None, valid: Callable[[], bool], job: _Login, ready: Future):
        key = acc["id"]
        ref = secrets.token_hex(16)
        created = bound = False
        error = "无法完成 Codex 授权，请稍后重试"
        try:
            with self._lock:
                if not self._prepared:
                    _secure_root(self.root)
                    self._prepared = True
            home = self._home(key, ref)
            home.mkdir(mode=0o700)
            created = True
            (home / ".quotaboard").touch()
            with CodexClient(self.executable, home) as client:
                result = client.start_login()
                if (result["verificationUrl"].removesuffix("/") != DEVICE_URL
                        or not re.fullmatch(r"[A-Za-z0-9-]{6,32}", result["userCode"])):
                    raise RpcError("Codex 未返回有效的官方设备授权信息")
                job.deadline = time.monotonic() + LOGIN_SECONDS
                ready.set_result({"loginId": job.ticket, "verificationUrl": DEVICE_URL,
                                  "userCode": result["userCode"], "expiresIn": LOGIN_SECONDS})
                client.wait_login(result["loginId"], job.cancel, LOGIN_SECONDS)
                if job.cancel.is_set() or not valid():
                    raise RpcError("登录已结束，请重新登录看板后授权")
                # 授权只核对账号身份，不顺带查询额度。额度由面板上的手动刷新触发。
                self._check_account(client, acc["account"])
            if not (home / "auth.json").is_file():
                raise RpcError("Codex 未能保存登录状态，请重新授权")
            # 在临界区内复核浏览器会话、用户归属和原授权。任何失败均不替换旧登录。
            with self._lock:
                if job.cancel.is_set() or time.monotonic() >= job.deadline or not valid():
                    raise RpcError("授权已结束，请重新发起")
                self.storage.set_oauth(acc, ref, viewer=viewer)
                bound = True
                job.status = "success"
            if acc.get("oauthRef"):
                self.retire(key, acc["oauthRef"])
        except (RpcError, ValidationError) as exc:
            error = str(exc)
        except (OSError, subprocess.SubprocessError):
            error = "无法创建 Codex 私有登录目录，请检查服务器权限"
        except Exception:
            log.error("账号 #%s 设备授权失败", key)
        finally:
            if not bound:
                with self._lock:
                    if job.cancel.is_set():
                        job.status = "cancelled"
                    elif job.deadline and time.monotonic() >= job.deadline:
                        job.status = "expired"
                    else:
                        job.status, job.error = "failed", error
                if not ready.done():
                    ready.set_exception(ValidationError(error))
                if created:
                    self._discard(key, ref)

    def disconnect(self, acc: dict, viewer: str | None) -> None:
        key = acc["id"]
        with self._lock:
            if not acc.get("oauthRef"):
                raise ValidationError("此账号没有独立授权")
            self.storage.set_oauth(acc, None, viewer=viewer)
            job = self._sessions.get(key)
            if job and job.status == "pending":
                job.cancel.set()
        self._discard(key, acc["oauthRef"])

    def retire(self, key: int, ref: str):
        # 归档、更换账号、删除与重新授权时，旧登录在独立线程中退出。
        self._cleanup.submit(self._discard, key, ref)

    def _discard(self, key: int, ref: str):
        with self._account_lock(key):
            try:
                home = self._home(key, ref)
                if not home.is_dir():
                    return
                if (home / "auth.json").is_file():
                    try:
                        with CodexClient(self.executable, home) as client:
                            client.logout()
                    except Exception:
                        log.warning("账号 #%s 无法向 Codex 确认退出，继续清理本地登录", key)
                # Windows 上子进程退出后，目录句柄可能稍晚才释放。
                for delay in (0, 0.2, 0.5, 1, 2):
                    if delay:
                        time.sleep(delay)
                    try:
                        shutil.rmtree(home)
                        return
                    except PermissionError:
                        if delay == 2:
                            raise
            except (OSError, RpcError):
                log.error("账号 #%s 未能清理登录目录，请管理员检查", key)

    def stop(self):
        with self._lock:
            self._stopped = True
            for job in self._sessions.values():
                job.cancel.set()
        self._pool.shutdown()
        self._cleanup.shutdown()
