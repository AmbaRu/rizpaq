"""
Подробный лог движка рядом с архивом.

Пишется только в полном режиме журнала задания: каждая строка получает
метку времени, секреты маскируются, размер файла ограничен (при превышении
отбрасывается самая старая часть, по границе строк).
"""
from __future__ import annotations

import os
import re
from datetime import datetime
from pathlib import Path
from typing import Optional

from core.paths import multipart_base
from core.zpaq_cli import _MASK, _PASSWORD_VALUE_FLAGS

DEFAULT_MAX_BYTES = 10 * 1024 * 1024
STAMP_FMT = "%Y-%m-%d %H:%M:%S"

_FLAGS = "|".join(re.escape(f) for f in _PASSWORD_VALUE_FLAGS)
_SECRET_TOKEN_RE = re.compile(
    r"(?i)(?P<flag>^|\s)(?P<key>" + _FLAGS + r")(?P<sep>[= ]+)(?P<val>\S+)"
)


def archive_log_path(archive_path: str) -> Path:
    """Путь к `<архив>.log` рядом с архивом (для маски — по базовому имени)."""
    p = Path(str(archive_path))
    if "?" in p.name:
        p = Path(multipart_base(str(p)))
    return p.with_suffix(".log")


def mask_log_line(line: str, password: Optional[str] = None) -> str:
    """Скрыть пароль и значения флагов пароля в строке вывода."""
    text = _SECRET_TOKEN_RE.sub(
        lambda m: f"{m.group('flag')}{m.group('key')}{m.group('sep')}{_MASK}",
        line,
    )
    if password and len(str(password)) >= 2:
        token = re.escape(str(password))
        text = re.sub(r"(^|\s)" + token + r"(?=\s|$)", r"\g<1>" + _MASK, text)
    return text


def format_verbose_lines(
    text: str,
    password: Optional[str] = None,
    now: Optional[datetime] = None,
) -> str:
    stamp = (now or datetime.now()).strftime(STAMP_FMT)
    lines = [
        f"[{stamp}] {mask_log_line(raw, password)}"
        for raw in (text or "").replace("\r", "\n").splitlines()
    ]
    return "\n".join(lines) + ("\n" if lines else "")


def _bound_file(path: Path, max_bytes: int) -> None:
    if max_bytes <= 0:
        return
    try:
        size = path.stat().st_size
    except OSError:
        return
    if size <= max_bytes:
        return
    data = path.read_bytes()
    tail = data[-max_bytes:]
    nl = tail.find(b"\n")
    if nl != -1:
        tail = tail[nl + 1:]
    tmp = path.with_name(path.name + ".tmp")
    try:
        tmp.write_bytes(tail)
        os.replace(tmp, path)
    except OSError:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass


def append_verbose_log(
    path,
    text: str,
    password: Optional[str] = None,
    max_bytes: int = DEFAULT_MAX_BYTES,
    now: Optional[datetime] = None,
) -> None:
    """Дописать вывод движка с метками времени, ограничив размер файла."""
    payload = format_verbose_lines(text, password, now)
    if not payload:
        return
    target = Path(path)
    with open(target, "a", encoding="utf-8") as fh:
        fh.write(payload)
    _bound_file(target, max_bytes)


def write_archive_log(
    dest,
    output: str,
    settings: Optional[dict] = None,
    password: Optional[str] = None,
    max_bytes: int = DEFAULT_MAX_BYTES,
    now: Optional[datetime] = None,
) -> Optional[Path]:
    """Полный журнал задания: вывод движка в `<архив>.log`.

    Пишется только при `task_log_mode == "full"` и только для реального
    файла архива (маска `?` и пустой путь игнорируются).
    """
    mode = str((settings or {}).get("task_log_mode") or "").strip().lower()
    if mode != "full":
        return None
    text = str(dest or "").strip()
    if not text or "?" in text:
        return None
    path = archive_log_path(text)
    try:
        append_verbose_log(path, output, password, max_bytes, now)
    except OSError:
        return None
    return path
