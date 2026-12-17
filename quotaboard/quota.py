"""只读查询 Codex 的滚动额度窗口。凭证仅从服务端配置读取。"""

from __future__ import annotations

import json
import logging
import math
import os
import re
import subprocess
import tempfile
import threading
import urllib.error
import urllib.request
from concurrent.futures import Future, ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from .codex_rpc import RpcError
from .oauth import OAuthManager
from .storage import Storage, ValidationError, now_iso

log = logging.getLogger("quotaboard.quota")
USAGE_URL = "https://chatgpt.com/backend-api/codex/usage"
CODEX_PROVIDER = re.compile(r"^(?:chatgpt|codex|openai|gpt)(?:$|[\s_-]|\d)", re.I)
Source = str | tuple[str, str] | None  # 托管登录目录引用、手动凭证或未配置


class ProbeError(Exception):
    """可直接展示的错误，不能包含请求头、上游响应或原始异常。"""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None  # 不向重定向目标发送凭证


def _window_label(seconds: int) -> str:
    if seconds == 604800:
        return "每周"
    if seconds == 2592000:
        return "每月"
    if seconds >= 86400:
        return f"{seconds / 86400:g}天"
    if seconds >= 3600:
        return f"{seconds / 3600:g}小时"
    return f"{seconds / 60:g}分钟" if seconds else "周期"


def _parse_usage(data: dict) -> dict:
    rate = data.get("rate_limit") or {}
    windows = []
    for key in ("primary_window", "secondary_window"):
        window = rate.get(key)
        if not window:
            continue
        pct = float(window["used_percent"])
        if not math.isfinite(pct) or isinstance(window["used_percent"], bool):
            raise ValueError
        seconds = max(0, int(window.get("limit_window_seconds") or 0))
        reset = int(window.get("reset_at") or 0)
        reset_at = datetime.fromtimestamp(reset, timezone.utc).isoformat().replace("+00:00", "Z") if reset > 0 else None
        windows.append({
            "label": _window_label(seconds), "seconds": seconds,
            "used": round(max(0, min(100, pct))), "resetAt": reset_at,
        })
    if not windows:
        raise ProbeError("Codex 未返回可用的额度窗口")
    plan = data.get("plan_type") or ""
    if not isinstance(plan, str) or not re.fullmatch(r"[a-zA-Z0-9_ -]{0,40}", plan):
        plan = ""
    return {"quotaWindows": windows, "quotaPlan": f"ChatGPT {plan}".strip(), "used": max(w["used"] for w in windows)}


def _parse_limits(account: dict, result: dict) -> dict:
    """App Server 使用分钟为窗口单位，转换后与手动凭证共用校验和展示格式。"""
    try:
        limits = (result.get("rateLimitsByLimitId") or {}).get("codex") or result["rateLimits"]
        if limits.get("limitId") not in (None, "codex"):
            raise RpcError("Codex 未返回主额度窗口")
        rate = {}
        for key in ("primary", "secondary"):
            if window := limits.get(key):
                rate[key + "_window"] = {
                    "used_percent": window["usedPercent"],
                    "limit_window_seconds": int(window.get("windowDurationMins") or 0) * 60,
                    "reset_at": window.get("resetsAt"),
                }
        return _parse_usage({"rate_limit": rate, "plan_type": limits.get("planType") or account.get("planType")})
    except (AttributeError, KeyError, OSError, OverflowError, TypeError, ValueError, ProbeError):
        raise RpcError("Codex 未返回可用的额度窗口") from None


def probe(access_token: str, account_id: str) -> dict:
    req = urllib.request.Request(USAGE_URL, headers={
        "Authorization": f"Bearer {access_token}",
        "ChatGPT-Account-Id": account_id,
        "User-Agent": "codex_cli_rs",
        "originator": "codex_cli_rs",
    })
    try:
        with urllib.request.build_opener(_NoRedirect).open(req, timeout=8) as resp:
            raw = resp.read(1024 * 1024)
    except urllib.error.HTTPError as e:
        e.close()
        reason = {
            401: "凭证失效，请更新凭证",
            403: "访问被拒，请检查凭证或网络",
            429: "查询过于频繁，请稍后重试",
        }.get(e.code, "查询失败")
        raise ProbeError(f"Codex {reason}（HTTP {e.code}）") from None
    except OSError:
        raise ProbeError("无法连接 Codex 或请求超时") from None
    try:
        return _parse_usage(json.loads(raw))
    except (AttributeError, KeyError, OSError, OverflowError, TypeError, ValueError):
        raise ProbeError("Codex 返回的额度数据格式异常") from None


def _read_config(path: Path) -> dict:
    try:
        data = json.loads(path.read_text("utf-8-sig"))
        if not isinstance(data, dict):
            raise ValueError
        return data
    except FileNotFoundError:
        return {}
    except (OSError, ValueError, RecursionError):
        raise ValidationError("Codex 凭证文件读取失败，请检查权限和格式") from None


def _write_config(path: Path, data: dict) -> None:
    """同目录原子替换。POSIX 临时文件默认 0600，Windows 在写入内容之前限制访问。"""
    tmp = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as f:
            tmp = Path(f.name)
            if os.name == "nt":
                # 仅文件所有者、SYSTEM 与本机管理员；用 SID 兼容不同语言的 Windows。
                subprocess.run(
                    [os.path.join(os.environ["SystemRoot"], "System32", "icacls.exe"), str(tmp),
                     "/inheritance:r", "/grant:r", "*S-1-3-4:F", "*S-1-5-18:F", "*S-1-5-32-544:F"],
                    check=True, timeout=10, capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW,
                )
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.write("\n")
        os.replace(tmp, path)
        tmp = None
    except (OSError, ValueError, subprocess.SubprocessError):
        raise ValidationError("无法安全保存 Codex 凭证，请检查文件权限") from None
    finally:
        if tmp is not None:
            try:
                tmp.unlink(missing_ok=True)
            except OSError:
                log.error("清理 Codex 凭证临时文件失败")


def _pair(token: str, account_id: str) -> tuple[str, str] | None:
    if all(isinstance(v, str) and re.fullmatch(r"[!-~]+", v.strip()) for v in (token, account_id)):
        return token.strip(), account_id.strip()
    return None


def _credentials(path: Path) -> tuple[dict[str, tuple[str, str]], str]:
    """每次刷新重新读取，支持运行中补充或轮换凭证。"""
    try:
        data = _read_config(path)
    except ValidationError as e:
        return {}, str(e)
    result = {}
    for email, entry in data.items():
        if not isinstance(entry, dict):
            continue
        if pair := _pair(entry.get("accessToken"), entry.get("accountId")):
            result[email.strip().casefold()] = pair
    return result, "未配置 Codex 凭证"


class QuotaService:
    """手动和定时刷新共用线程池。同一账号同时只发起一次查询。"""

    def __init__(self, storage: Storage, credentials_path: Path, refresh_minutes: int = 15):
        self.storage = storage
        self.credentials_path = Path(credentials_path)
        self.refresh_minutes = refresh_minutes
        self.oauth = OAuthManager(storage, _parse_limits)
        self._pool = ThreadPoolExecutor(max_workers=4, thread_name_prefix="quota-probe")
        self._pending: dict[int, tuple[Source, Future]] = {}
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread = None

    def save_credentials(self, account: dict, access_token: str, account_id: str) -> None:
        provider = account.get("provider") if isinstance(account, dict) else None
        if not isinstance(provider, str) or not CODEX_PROVIDER.match(provider) or account.get("archived"):
            raise ValidationError("只能为未归档的 Codex 账号配置凭证")
        if account.get("oauthRef"):
            raise ValidationError("请先断开独立授权再修改手动凭证")
        email = account.get("account")
        if not isinstance(email, str) or not email.strip():
            raise ValidationError("Codex 登录账号不能为空")
        pair = _pair(access_token, account_id)
        if pair is None:
            raise ValidationError("请填写有效的 Access Token 和 Account ID，不能包含空格或换行")
        email = email.strip()
        with self._lock:
            data = _read_config(self.credentials_path)
            keys = [key for key in data if key.strip().casefold() == email.casefold()]
            for key in keys:
                del data[key]
            data[keys[0] if keys else email] = {"accessToken": pair[0], "accountId": pair[1]}
            _write_config(self.credentials_path, data)

    def _current_pair(self, email: str) -> tuple[str, str] | None:
        with self._lock:
            credentials, _ = _credentials(self.credentials_path)
            return credentials.get(email.strip().casefold())

    def annotate(self, accounts: list[dict]) -> list[dict]:
        with self._lock:
            credentials, _ = _credentials(self.credentials_path)
        public = []
        for acc in accounts:
            row = acc.copy()
            ref = row.pop("oauthRef", None)
            if CODEX_PROVIDER.match(acc["provider"]):
                manual = acc["account"].strip().casefold() in credentials
                row["quotaMode"] = "oauth" if ref else "manual" if manual else None
                row["quotaConfigured"] = bool(ref or manual)
            public.append(row)
        return public

    def refresh(self, accounts: list[dict]) -> list[dict]:
        jobs = {}
        with self._lock:
            if self._stop.is_set():
                return []
            credentials, missing = _credentials(self.credentials_path)
            for acc in accounts:
                if acc.get("archived") or not CODEX_PROVIDER.match(acc["provider"]):
                    continue
                key = acc["id"]
                source = acc.get("oauthRef") or credentials.get(acc["account"].strip().casefold())
                previous = self._pending.get(key)
                if previous is None or previous[0] != source or previous[1].done():
                    self._pending[key] = source, self._pool.submit(self._refresh_one, acc, source, missing)
                jobs[key] = self._pending[key]
        try:
            return [job.result() for _, job in jobs.values()]
        finally:
            with self._lock:
                for key, job in jobs.items():
                    if self._pending.get(key) is job:
                        del self._pending[key]

    def _refresh_one(self, acc: dict, source: Source, missing: str) -> dict:
        key = acc["id"]
        if source is None:
            return {"id": key, "ok": False, "error": missing}
        managed = isinstance(source, str)
        try:
            fields = self.oauth.probe(acc) if managed else probe(*source)
            timestamp = now_iso()
            fields.update(quotaError="", quotaUpdatedAt=timestamp, quotaCheckedAt=timestamp)
        except (ProbeError, RpcError) as e:
            fields = {"quotaError": str(e), "quotaCheckedAt": now_iso()}
        except Exception:
            fields = {"quotaError": "Codex 查询失败", "quotaCheckedAt": now_iso()}
        try:
            # 保存凭证和复核凭证都先持有存储锁，再获取服务锁。网络请求始终在两把锁之外。
            saved = self.storage.record_quota(acc, fields, valid=lambda: managed or self._current_pair(acc["account"]) == source)
        except Exception:
            log.error("账号 #%s 额度写入失败", key)
            return {"id": key, "ok": False, "error": "额度写入失败"}
        if not saved:
            return {"id": key, "ok": False, "error": "账号已变更，请重新刷新"}
        if fields["quotaError"]:
            return {"id": key, "ok": False, "error": fields["quotaError"]}
        return {"id": key, "ok": True}

    def start(self) -> None:
        self.oauth.recover()
        if self.refresh_minutes > 0 and self._thread is None:
            self._thread = threading.Thread(target=self._poll, name="quota-scheduler", daemon=True)
            self._thread.start()

    def _poll(self) -> None:
        while not self._stop.is_set():
            try:
                self.refresh(self.storage.list())
            except Exception:
                log.error("定时刷新额度失败，将在下一周期重试")
            self._stop.wait(self.refresh_minutes * 60)

    def stop(self) -> None:
        with self._lock:
            self._stop.set()
        if self._thread is not None:
            self._thread.join()
        self._pool.shutdown()
        self.oauth.stop()
