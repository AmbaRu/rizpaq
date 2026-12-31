from __future__ import annotations

import glob
import os
import re
import time

from core import archive_index
from core.par2_ops import par2_set_files
from core.paths import archive_alias, backup_base, is_backup_set

FRESH_DAYS = 7
STALE_DAYS = 30

STATE_PENDING = "pending"
STATE_OK = "ok"
STATE_FAIL = "fail"
STATE_MISSING = "missing"

PAR2_OK = "ok"
PAR2_STALE = "stale"
PAR2_NONE = "none"

TAIL_LIMIT = 400


def is_warning(rc, text) -> bool:
    """Код 1 и последняя строка «(with warnings)» — предупреждение.

    С zpaqfranz 66.6 у проверок три вердикта: 0 — «(all OK)», 1 —
    «(with warnings)», 2 — «(with errors)». Предупреждение (например,
    старый архив без хешей) — не поломка архива.
    """
    try:
        if int(rc) != 1:
            return False
    except (TypeError, ValueError):
        return False
    lines = [
        line.strip().lower()
        for line in str(text or "").splitlines()
        if line.strip()
    ]
    return bool(lines) and "(with warnings)" in lines[-1]


def _matches(path: str) -> list:
    source = str(path or "")
    if glob.has_magic(source):
        try:
            return sorted(p for p in glob.glob(source) if os.path.isfile(p))
        except Exception:
            return []
    return [source] if os.path.isfile(source) else []


def _newest(paths) -> float:
    newest = 0.0
    for name in paths:
        try:
            newest = max(newest, os.path.getmtime(name))
        except OSError:
            continue
    return newest


def _total_size(paths) -> int:
    total = 0
    for name in paths:
        try:
            total += os.path.getsize(name)
        except OSError:
            continue
    return total


def collect_targets() -> list:
    rows = []
    seen = set()
    for item in archive_index.catalog_list():
        path = str(item.get("path") or "")
        if not path or path in seen:
            continue
        seen.add(path)
        files = _matches(path)
        missing = bool(item.get("missing")) or not files
        size = int(item.get("size") or 0)
        if not size and files:
            size = _total_size(files)
        rows.append({
            "path": path,
            "size": size,
            "state": STATE_MISSING if missing else STATE_PENDING,
            "backup": "unknown" if missing else backup_state(path),
            "par2": PAR2_NONE if missing else par2_state(path),
            "rc": None,
            "note": "",
        })
    rows.sort(key=lambda row: row["path"].lower())
    return rows


def backup_state(path: str, now: float = None) -> str:
    stamp = _newest(_matches(path))
    if not stamp:
        return "unknown"
    age = (now if now is not None else time.time()) - stamp
    if age <= FRESH_DAYS * 86400:
        return "fresh"
    if age <= STALE_DAYS * 86400:
        return "aging"
    return "stale"


def par2_state(path: str) -> str:
    files = []
    for part in _matches(path) or [str(path)]:
        files.extend(par2_set_files(part))
    files = sorted(set(files))
    if not files:
        return PAR2_NONE
    archive_stamp = _newest(_matches(path))
    newest = _newest(files)
    if archive_stamp and newest and newest + 1.0 < archive_stamp:
        return PAR2_STALE
    return PAR2_OK


def verify_cmd(engine: str, path: str) -> list:
    source = str(path)
    if is_backup_set(source):
        return [engine, "testbackup", backup_base(source)]
    return [engine, "t", archive_alias(source)]


def summarize(rows) -> dict:
    total = len(rows)
    ok = sum(1 for row in rows if row.get("state") == STATE_OK)
    failed = sum(1 for row in rows if row.get("state") == STATE_FAIL)
    missing = sum(1 for row in rows if row.get("state") == STATE_MISSING)
    pending = sum(1 for row in rows if row.get("state") == STATE_PENDING)
    return {
        "total": total,
        "ok": ok,
        "failed": failed,
        "missing": missing,
        "pending": pending,
        "clean": failed == 0 and missing == 0 and pending == 0,
    }


_ERROR_HINTS = (
    "damaged", "cannot read", "error", "failed", "missing", "corrupt",
    "not found", "denied",
)
_SKIP_HINTS = ("no error",)
_CODE_RE = re.compile(r"^\d{3,}[!$#]\s*")


def tail(text: str, limit: int = TAIL_LIMIT) -> str:
    lines = [ln.strip() for ln in str(text or "").splitlines() if ln.strip()]
    if not lines:
        return ""
    picked = [
        _CODE_RE.sub("", line)
        for line in lines
        if not any(skip in line.lower() for skip in _SKIP_HINTS)
        and any(hint in line.lower() for hint in _ERROR_HINTS)
    ]
    out = " / ".join(picked[:2] or [_CODE_RE.sub("", lines[-1])])
    if len(out) <= limit:
        return out
    return out[: limit - 1].rstrip() + "…"
