from __future__ import annotations

import os
import re
import shutil
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from typing import Callable, Optional

DEFAULT_POLICY = "7d4w12my"
DEFAULT_EVERY_DAYS = 30
_POLICY_RE = re.compile(r"^[0-9A-Za-z,:\- ]{1,64}$")
_STAMP_FMT = "%d.%m.%Y %H:%M:%S"


def valid_policy(policy: str) -> bool:
    return bool(_POLICY_RE.match(str(policy or "").strip()))


def every_days(value) -> int:
    try:
        number = int(str(value).strip())
    except (TypeError, ValueError):
        return DEFAULT_EVERY_DAYS
    return max(0, number)


def should_apply(last_run, days, now: Optional[datetime] = None) -> bool:
    now = now or datetime.now()
    interval = every_days(days)
    if interval <= 0:
        return True
    text = str(last_run or "").strip()
    if not text:
        return True
    try:
        last = datetime.strptime(text, _STAMP_FMT)
    except ValueError:
        return True
    return (now - last) >= timedelta(days=interval)


def stamp() -> str:
    return datetime.now().strftime(_STAMP_FMT)


def preview_cmd(zpaq: str, arc: str, policy: str,
                password: Optional[str] = None) -> list:
    cmd = [str(zpaq), "repack", str(arc), str(policy).strip(), "-test"]
    if password:
        cmd += ["-key", str(password)]
    return cmd


def temp_archive(arc: str) -> Path:
    folder = Path(str(arc)).parent
    fd, path = tempfile.mkstemp(
        prefix=".rizpaq_retention_", suffix=".zpaq", dir=str(folder)
    )
    os.close(fd)
    os.unlink(path)
    return Path(path)


def apply_cmd(zpaq: str, arc: str, policy: str, temp: str,
              password: Optional[str] = None) -> list:
    cmd = [str(zpaq), "repack", str(arc), str(policy).strip(),
           "-to", str(temp)]
    if password:
        cmd += ["-key", str(password)]
    return cmd


def verify_cmd(zpaq: str, temp: str,
               password: Optional[str] = None) -> list:
    cmd = [str(zpaq), "t", str(temp)]
    if password:
        cmd += ["-key", str(password)]
    return cmd


def consolidate_cmd(zpaq: str, base: str, temp: str,
                    password: Optional[str] = None) -> list:
    cmd = [str(zpaq), "consolidate", str(base), "-to", str(temp)]
    if password:
        cmd += ["-key", str(password)]
    return cmd


def recover_cmd(zpaq: str, base: str) -> list:
    return [str(zpaq), "consolidate", str(base), "-recover", "-md5", "-force"]


def testbackup_cmd(zpaq: str, base: str,
                   password: Optional[str] = None) -> list:
    cmd = [str(zpaq), "testbackup", str(base)]
    if password:
        cmd += ["-key", str(password)]
    return cmd


def _free_bytes(folder) -> int:
    try:
        return int(shutil.disk_usage(str(folder)).free)
    except OSError:
        return -1


def _need_bytes(total: int) -> int:
    return int(total) * 2 + 5 * 1024 * 1024


def _human(size: int) -> str:
    value = float(size)
    for unit in ("Б", "КБ", "МБ", "ГБ", "ТБ"):
        if value < 1024 or unit == "ТБ":
            return "%.1f %s" % (value, unit)
        value /= 1024.0
    return "%d Б" % size


def run_apply(zpaq: str, arc: str, policy: str,
              password: Optional[str] = None,
              runner: Optional[Callable] = None,
              settings: Optional[dict] = None) -> tuple:
    if not valid_policy(policy):
        return False, "[retention] некорректная политика: %r" % policy
    if "?" in str(arc):
        return False, "[retention] многотомные архивы не поддерживаются"

    from core.paths import backup_binary_index_path, backup_set_exists, is_backup_set
    from core.job_options import append_before_key, job_extra_flags

    runner = runner or _default_runner()
    flags = job_extra_flags(settings or {})
    if flags:
        base_runner = runner

        def runner(cmd):
            return base_runner(append_before_key(list(cmd), flags))
    if backup_set_exists(arc):
        if not (is_backup_set(arc)
                or Path(backup_binary_index_path(arc)).is_file()):
            return False, "[retention] многотомные архивы не поддерживаются"
        return _apply_backup_set(zpaq, arc, policy, password, runner)
    return _apply_single(zpaq, arc, policy, password, runner)


def _default_runner() -> Callable:
    from core.zpaq_cli import run_zpaq

    return run_zpaq


def _apply_single(zpaq: str, arc: str, policy: str,
                  password: Optional[str], runner: Callable) -> tuple:
    temp = temp_archive(arc)
    notes = []
    try:
        rc, out = runner(apply_cmd(zpaq, arc, policy, str(temp), password))
        notes.append((rc, out or ""))
        if rc != 0 or not temp.is_file():
            return False, _notes_text(notes)

        rc, out = runner(verify_cmd(zpaq, str(temp), password))
        notes.append((rc, out or ""))
        if rc != 0:
            return False, _notes_text(notes)

        try:
            os.replace(str(temp), str(arc))
        except OSError as exc:
            notes.append((1, "не удалось заменить архив: %s" % exc))
            return False, _notes_text(notes)
        notes.append((0, "архив заменён отобранной версией"))
        return True, _notes_text(notes)
    except Exception as exc:
        notes.append((1, "%s: %s" % (type(exc).__name__, exc)))
        return False, _notes_text(notes)
    finally:
        try:
            if temp.exists():
                temp.unlink()
        except OSError:
            pass


def _apply_backup_set(zpaq: str, arc: str, policy: str,
                      password: Optional[str], runner: Callable) -> tuple:
    from core.paths import backup_base, backup_parts

    base = Path(str(backup_base(arc)))
    folder = base.parent
    parts = [p for p in backup_parts(base) if p.is_file()]
    if not parts:
        return False, "[retention] части backup-набора не найдены: %s" % base

    total = sum(p.stat().st_size for p in parts)
    free = _free_bytes(folder)
    need = _need_bytes(total)
    if free >= 0 and free < need:
        return False, ("[retention] недостаточно свободного места: нужно ~%s, "
                       "свободно %s" % (_human(need), _human(free)))

    staging = Path(tempfile.mkdtemp(
        prefix=".rizpaq_retention_", dir=str(folder)
    ))
    stem = base.stem
    staging_base = staging / stem
    kept = staging / "kept.zpaq"
    merged = Path(str(staging_base) + "_00000001.zpaq")
    notes = []
    try:
        rc, out = runner(consolidate_cmd(
            zpaq, str(base), str(staging_base), password
        ))
        notes.append((rc, out or ""))
        if rc != 0 or not merged.is_file():
            return False, _notes_text(notes)

        rc, out = runner(apply_cmd(
            zpaq, str(merged), policy, str(kept), password
        ))
        notes.append((rc, out or ""))
        if rc != 0 or not kept.is_file():
            return False, _notes_text(notes)

        rc, out = runner(verify_cmd(zpaq, str(kept), password))
        notes.append((rc, out or ""))
        if rc != 0:
            return False, _notes_text(notes)

        os.replace(str(kept), str(merged))

        rc, out = runner(recover_cmd(zpaq, str(staging_base)))
        notes.append((rc, out or ""))
        if rc != 0:
            return False, _notes_text(notes)

        rc, out = runner(testbackup_cmd(zpaq, str(staging_base), password))
        notes.append((rc, out or ""))
        if rc != 0:
            return False, _notes_text(notes)

        _swap_backup_set(base, staging, parts)
        notes.append((0, "набор заменён отобранной версией"))
        return True, _notes_text(notes)
    except Exception as exc:
        notes.append((1, "%s: %s" % (type(exc).__name__, exc)))
        return False, _notes_text(notes)
    finally:
        shutil.rmtree(staging, ignore_errors=True)


def _swap_backup_set(base: Path, staging: Path, parts: list) -> None:
    folder = base.parent
    stem = base.stem
    for suffix in ("_00000000_backup.txt", "_00000000_backup.index"):
        src = staging / (stem + suffix)
        if src.is_file():
            os.replace(str(src), str(folder / (stem + suffix)))
    new_part = staging / (stem + "_00000001.zpaq")
    os.replace(str(new_part), str(parts[0]))
    for old in parts[1:]:
        try:
            old.unlink()
        except OSError:
            pass


def _notes_text(notes) -> str:
    lines = ["[retention] шаг %d: rc=%s\n%s" % (i + 1, rc, (out or "").strip())
             for i, (rc, out) in enumerate(notes)]
    return "\n".join(lines)
