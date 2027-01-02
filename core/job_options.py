"""Общие флаги задания: потоки и подробный журнал."""
from __future__ import annotations

from typing import Iterable

MAX_THREADS = 256


def normalize_threads(value) -> str:
    """`auto` или число потоков строкой (для поля задания)."""
    if value is None or isinstance(value, bool):
        return "auto"
    try:
        text = str(value).strip().lower()
    except Exception:
        return "auto"
    if not text or text in ("auto", "0"):
        return "auto"
    try:
        n = int(text)
    except ValueError:
        return "auto"
    if n <= 0 or n > MAX_THREADS:
        return "auto"
    return str(n)


def threads_flag(value) -> str:
    """`-tN` для числа потоков; пусто для «авто» и некорректных значений."""
    if value is None or isinstance(value, bool):
        return ""
    try:
        text = str(value).strip().lower()
    except Exception:
        return ""
    if not text or text in ("auto", "0"):
        return ""
    try:
        n = int(text)
    except ValueError:
        return ""
    if n <= 0 or n > 256:
        return ""
    return f"-t{n}"


def verbose_flag(settings: dict) -> str:
    """`-verbose` только в полном режиме журнала задания."""
    if not settings:
        return ""
    mode = str(settings.get("task_log_mode") or "").strip().lower()
    return "-verbose" if mode == "full" else ""


def verify_ssd_flag(settings: dict) -> str:
    """`-ssd` для многопоточной проверки на SSD/NVMe."""
    if not settings:
        return ""
    return "-ssd" if bool(settings.get("verify_ssd")) else ""


def test_extra_flags(settings: dict, mode: str) -> list:
    """Флаги проверки: общие опции задачи плюс `-ssd` для verify/verify_fs."""
    flags = list(job_extra_flags(settings or {}))
    if str(mode or "").strip().lower() in ("verify", "verify_fs"):
        flag = verify_ssd_flag(settings or {})
        if flag:
            flags.append(flag)
    return flags


def job_extra_flags(settings: dict) -> list:
    """Флаги потоков и подробного вывода в стабильном порядке."""
    flags = []
    t = threads_flag(settings.get("threads") if settings else None)
    if t:
        flags.append(t)
    v = verbose_flag(settings)
    if v:
        flags.append(v)
    return flags


def append_before_key(cmd: list, flags: Iterable[str]) -> list:
    """Добавить флаги до блока `-key`, чтобы ключ оставался последним аргументом."""
    out = list(cmd or [])
    extra = [f for f in flags if f]
    if not extra:
        return out
    key_at = None
    for i, arg in enumerate(out):
        if arg in ("-key", "-key2", "-franzen", "-franzen2"):
            key_at = i
            break
    if key_at is None:
        return out + extra
    return out[:key_at] + extra + out[key_at:]
