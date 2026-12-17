"""JSON 文件存储：单文件、加锁、原子写入、字段校验。"""

from __future__ import annotations

import json
import logging
import os
import re
import shutil
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

log = logging.getLogger("quotaboard.storage")

SCHEMA_VERSION = 3  # v3：owners 指定可访问的用户，空数组仅管理员可见
REQUIRED_TEXT = ("name", "provider", "account", "password")
OPTIONAL_TEXT = ("notes", "mailPlatform", "recoveryEmail", "phone", "smsPlatform", "totp")
QUOTA_FIELDS = ("quotaWindows", "quotaPlan", "quotaCheckedAt", "quotaError")
TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
TIER_RE = re.compile(r"^(.*?)[\s_-]*(\d+)\s*[xX×]$")  # 服务商名结尾的档位：5X / 20x / 20×
DEFAULT_TIER = "20X"  # 升级 v1 数据时，没写档位的存量账号一律算 20X
ARCHIVE_REASONS = ("banned", "expired", "other")  # 已封号 / 已到期 / 其他
LABELS = {
    "name": "账号显示名",
    "provider": "服务商",
    "account": "账号",
    "password": "密码",
}


class ValidationError(ValueError):
    """请求数据不合法（返回 400）。"""


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def normalize_provider(name: str) -> str:
    """服务商和档位平铺在一个字段里（Claude 5X、Claude 20X）。压缩空白，结尾的档位统一写成「 20X」，免得同一档分成几组。"""
    name = " ".join(name.split())
    m = TIER_RE.match(name)
    if m and m[1]:
        return f"{m[1]} {int(m[2])}X"
    return name


def schema_version(doc: dict) -> int:
    """数据文件的结构版本；最早的文件可能没写，按 1 算。"""
    try:
        return int(doc.get("version") or 1)
    except (TypeError, ValueError):
        raise RuntimeError(f"数据文件的 version 不是数字：{doc.get('version')!r}") from None


def legacy_owners(value: Any) -> list[str]:
    """旧标签保留为归属，但不再有隐式的全员共享。"""
    name = str(value or "").strip().lower()
    return [] if name in ("", "全部", "共享") else [name]


def migrate(doc: dict) -> bool:
    """把旧版数据就地升级到当前结构，返回是否有改动。"""
    version = schema_version(doc)
    if version >= SCHEMA_VERSION:
        return False
    if version < 2:
        for acc in doc["accounts"]:
            provider = normalize_provider(str(acc.get("provider") or ""))
            if provider and not TIER_RE.match(provider):
                provider = f"{provider} {DEFAULT_TIER}"
            acc["provider"] = provider
            acc.setdefault("archived", False)
            acc.setdefault("archiveReason", "")
            acc.setdefault("archivedAt", None)
    if version < 3:
        for acc in doc["accounts"]:
            acc["owners"] = legacy_owners(acc.pop("owner", None))
    doc["version"] = SCHEMA_VERSION
    return True


def settle_archive(acc: dict, ts: str) -> None:
    """归档字段收尾：归档时记下时间、原因缺省为 other；不在归档栏的账号不留原因和时间。"""
    if acc.get("archived"):
        acc["archiveReason"] = acc.get("archiveReason") or "other"
        acc["archivedAt"] = acc.get("archivedAt") or ts
    else:
        acc["archived"] = False
        acc["archiveReason"] = ""
        acc["archivedAt"] = None


def validate_account(data: Any, *, partial: bool = False) -> dict:
    """校验并规范化账号字段。partial=True 时只处理请求里出现的字段（用于更新）。"""
    if not isinstance(data, dict):
        raise ValidationError("请求体必须是 JSON 对象")
    out: dict = {}

    for key in REQUIRED_TEXT:
        if key in data or not partial:
            val = str(data.get(key) or "").strip()
            if not val:
                raise ValidationError(f"{LABELS[key]}不能为空")
            out[key] = val
    if "provider" in out:
        out["provider"] = normalize_provider(out["provider"])

    if "resetDay" in data or not partial:
        try:
            day = int(data.get("resetDay"))
        except (TypeError, ValueError, OverflowError):
            raise ValidationError("重置时间（周几）必须是 1 到 7 的整数") from None
        if not 1 <= day <= 7:
            raise ValidationError("重置时间（周几）必须是 1 到 7 的整数")
        out["resetDay"] = day

    if "resetTime" in data or not partial:
        t = str(data.get("resetTime") or "").strip()
        if not TIME_RE.match(t):
            raise ValidationError("重置时间（几点）格式应为 HH:MM")
        out["resetTime"] = t

    if "subStart" in data or not partial:
        s = str(data.get("subStart") or "").strip()
        try:
            dt = datetime.fromisoformat(s)           # 接受 2026-09-21、2026-09-21T08:30、2026-09-21 08:30
        except ValueError:
            raise ValidationError("订阅开始时间格式应为 YYYY-MM-DDTHH:MM") from None
        if dt.tzinfo is not None:
            raise ValidationError("订阅开始时间不要带时区")
        out["subStart"] = dt.strftime("%Y-%m-%dT%H:%M")   # 统一带时分；只给日期的按 00:00

    if "used" in data or not partial:
        try:
            used = int(round(float(data.get("used"))))
        except (TypeError, ValueError, OverflowError):
            raise ValidationError("已用额度必须是 0 到 100 的数字") from None
        if not 0 <= used <= 100:
            raise ValidationError("已用额度必须是 0 到 100 的数字")
        out["used"] = used

    for key in OPTIONAL_TEXT:
        if key in data or not partial:
            out[key] = str(data.get(key) or "").strip()
    if "owners" in data:
        owners = data["owners"]
        if not isinstance(owners, list) or any(not isinstance(u, str) or not u.strip() for u in owners):
            raise ValidationError("所属用户必须是非空用户名组成的数组")
        out["owners"] = list(dict.fromkeys(u.strip().lower() for u in owners))
    elif "owner" in data:
        raise ValidationError("请从现有用户中选择所属用户")
    elif not partial:
        out["owners"] = []

    if "archived" in data or not partial:
        archived = data.get("archived", False)
        if not isinstance(archived, bool):
            raise ValidationError("归档标记必须是 true 或 false")
        out["archived"] = archived

    if "archiveReason" in data or not partial:
        reason = str(data.get("archiveReason") or "").strip()
        if reason and reason not in ARCHIVE_REASONS:
            raise ValidationError(f"归档原因只能是 {' / '.join(ARCHIVE_REASONS)}")
        out["archiveReason"] = reason

    return out


def visible_to(acc: dict, viewer: str | None) -> bool:
    owners = acc.get("owners")
    return viewer is None or (isinstance(owners, list) and viewer in owners)


def check_owners(fields: dict, users: list[str] | None, existing: list[str] | None = None) -> None:
    if "owners" not in fields:
        return
    if not fields["owners"] and existing != []:
        raise ValidationError("请至少选择一个所属用户")
    if users is not None and set(fields["owners"]) - set(users) - set(existing or []):
        raise ValidationError("请先创建对应的用户，再分配账号")


class Storage:
    """所有账号存在一个 JSON 文件里：{"version", "nextId", "accounts": [...]}。"""

    def __init__(self, path: Path | str):
        self.path = Path(path)
        self._lock = threading.Lock()
        self.on_oauth_detach: Callable[[int, str], None] | None = None
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self._write({"version": SCHEMA_VERSION, "nextId": 1, "accounts": []})
        else:
            self._upgrade()

    # ---------- 文件读写 ----------
    def _load(self) -> dict:
        try:
            with self.path.open("r", encoding="utf-8") as f:
                doc = json.load(f)
        except FileNotFoundError:
            doc = {"version": SCHEMA_VERSION}
        except json.JSONDecodeError as e:
            raise RuntimeError(f"数据文件 {self.path} 不是合法 JSON：{e}") from e
        if not isinstance(doc, dict):
            raise RuntimeError(f"数据文件 {self.path} 顶层必须是对象")
        doc.setdefault("accounts", [])
        doc.setdefault("nextId", max([int(a.get("id", 0)) for a in doc["accounts"]] + [0]) + 1)
        return doc

    def _read(self) -> dict:
        doc = self._load()
        migrate(doc)  # 运行中被换进来的旧版文件先在内存里升级，下一次写入时落盘
        return doc

    def _upgrade(self) -> None:
        """启动时把旧版数据文件升级落盘，升级前留一份备份（accounts.json.v1.bak）。"""
        with self._lock:
            try:
                doc = self._load()
                old = schema_version(doc)
                if not migrate(doc):
                    return
                backup = self.path.with_name(f"{self.path.name}.v{old}.bak")
                if not backup.exists():
                    shutil.copy2(self.path, backup)
                self._write(doc)
            except Exception as e:  # noqa: BLE001 - 文件坏了不拦启动，照旧留到请求时报错，界面上能看到原因
                log.error("数据文件 %s 升级没有落盘：%s", self.path, e)
                return
            log.info("数据文件 %s 已从 v%d 升级到 v%d：%d 个账号，没写档位的服务商按 %s 处理；旧文件备份在 %s",
                     self.path, old, SCHEMA_VERSION, len(doc["accounts"]), DEFAULT_TIER, backup)

    def _write(self, doc: dict) -> None:
        tmp = self.path.with_name(self.path.name + ".tmp")
        with tmp.open("w", encoding="utf-8") as f:
            json.dump(doc, f, ensure_ascii=False, indent=2)
            f.write("\n")
        os.replace(tmp, self.path)

    # ---------- 对外接口 ----------
    def list(self, *, viewer: str | None = None) -> list[dict]:
        """viewer 为 None 表示管理员或后台任务，否则只返回显式分配的账号。"""
        with self._lock:
            return [a for a in self._read()["accounts"] if visible_to(a, viewer)]

    def get(self, id_: int, *, viewer: str | None = None) -> dict | None:
        return next((a for a in self.list(viewer=viewer) if a.get("id") == id_), None)

    def create(self, data: Any, *, users: list[str] | None = None) -> dict:
        fields = validate_account(data)
        check_owners(fields, users)
        with self._lock:
            doc = self._read()
            ts = now_iso()
            acc = {"id": doc["nextId"], **fields, "quotaUpdatedAt": ts, "createdAt": ts, "updatedAt": ts}
            settle_archive(acc, ts)
            doc["nextId"] += 1
            doc["accounts"].append(acc)
            self._write(doc)
            return acc

    def update(self, id_: int, data: Any, *, viewer: str | None = None, users: list[str] | None = None) -> dict | None:
        detached = None
        with self._lock:
            doc = self._read()
            acc = next((a for a in doc["accounts"] if a.get("id") == id_), None)
            if acc is None or not visible_to(acc, viewer):
                return None
            if viewer is not None and (acc.get("archived") or not isinstance(data, dict) or data.keys() != {"used"}):
                raise PermissionError("只能更新自己名下未归档账号的已用额度")
            fields = validate_account(data, partial=True)
            check_owners(fields, users, acc.get("owners", []))
            ts = now_iso()
            if fields.get("archived") or any(
                k in fields and fields[k].casefold() != acc[k].casefold() for k in ("account", "provider")
            ):
                detached = acc.pop("oauthRef", None)
            if "used" in fields or any(k in fields and fields[k] != acc.get(k) for k in ("account", "provider")):
                for k in QUOTA_FIELDS:
                    acc.pop(k, None)
            acc.update(fields)
            if "used" in fields:  # 只要提交了已用额度，就视为重新记录了一次（前端只在改动或确认重置时提交）
                acc["quotaUpdatedAt"] = ts
            if "archived" in fields or "archiveReason" in fields:
                settle_archive(acc, ts)
            acc["updatedAt"] = ts
            self._write(doc)
        if detached and self.on_oauth_detach:
            self.on_oauth_detach(id_, detached)
        return acc

    def set_oauth(self, snapshot: dict, ref: str | None, *, viewer: str | None, reading: dict | None = None) -> None:
        """授权期间可能发生转交、改名或其他登录。原子提交目录引用与首次余量，令牌由 CLI 保管。"""
        with self._lock:
            doc = self._read()
            acc = next((a for a in doc["accounts"] if a["id"] == snapshot["id"]), None)
            if (not acc or not visible_to(acc, viewer) or acc.get("archived")
                    or any(acc.get(k) != snapshot.get(k) for k in ("account", "provider", "owners", "oauthRef"))):
                raise ValidationError("账号或授权已变更，请刷新后重试")
            if ref:
                acc["oauthRef"] = ref
                if reading:
                    ts = now_iso()
                    acc.update(reading, quotaCheckedAt=ts, quotaUpdatedAt=ts, quotaError="")
            else:
                acc.pop("oauthRef", None)
                for key in QUOTA_FIELDS:
                    acc.pop(key, None)
            self._write(doc)

    def configure_credentials(self, id_: int, save: Callable[[dict], None], *, viewer: str | None) -> bool:
        """检查权限和绑定邮箱之后再写凭证，期间不能变更账号归属或邮箱。"""
        with self._lock:
            rows = self._read()["accounts"]
            acc = next((a for a in rows if a["id"] == id_), None)
            if acc is None or not visible_to(acc, viewer):
                return False
            if acc.get("archived"):
                raise ValidationError("归档账号无法更新查询凭证")
            # 凭证按邮箱查找，同邮箱若另有不可见记录，不允许间接替换其凭证。
            email = acc["account"].strip().casefold()
            if viewer is not None and any(not visible_to(a, viewer) and not a.get("archived")
                                          and a["account"].strip().casefold() == email for a in rows):
                raise ValidationError("该邮箱有多条账号记录，请联系管理员配置")
            save(acc)
            return True

    def record_quota(self, snapshot: dict, fields: dict, *, valid: Callable[[], bool] | None = None) -> bool:
        """联网期间不持锁。写回前检查归属、账号和额度，避免覆盖并发编辑。"""
        with self._lock:
            doc = self._read()
            acc = next((a for a in doc["accounts"] if a.get("id") == snapshot["id"]), None)
            keys = ("account", "provider", "owners", "used", "quotaUpdatedAt", "quotaCheckedAt", "oauthRef")
            if not acc or acc.get("archived") or any(acc.get(k) != snapshot.get(k) for k in keys):
                return False
            if valid and not valid():
                return False
            acc.update(fields)
            self._write(doc)
            return True

    def delete(self, id_: int) -> bool:
        with self._lock:
            doc = self._read()
            acc = next((a for a in doc["accounts"] if a.get("id") == id_), None)
            if not acc:
                return False
            doc["accounts"].remove(acc)
            self._write(doc)
        if acc.get("oauthRef") and self.on_oauth_detach:
            self.on_oauth_detach(id_, acc["oauthRef"])
        return True

    def mtime(self) -> float | None:
        try:
            return self.path.stat().st_mtime
        except OSError:
            return None
