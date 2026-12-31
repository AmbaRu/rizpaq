"""Версия движка zpaqfranz, установленного в программе.

Нужна там, где меняется синтаксис команд: с 66.5 команда `password`
принимает только `-to <результат>` (старая форма из двух имён отклоняется
кодом 46707), с 66.6 у проверок другой отчёт и другие коды возврата.
Версия определяется один раз на файл движка (запуск `zpaqfranz version`)
и кэшируется до изменения самого файла. Если определить не удалось —
считаем версию неизвестной и работаем по-старому.
"""
from __future__ import annotations

import os
import re
import subprocess
from typing import Optional, Tuple

Version = Tuple[int, int, str]

_BANNER_RE = re.compile(r"zpaqfranz\s+v(\d+)\.(\d+)([a-z]?)", re.IGNORECASE)

_CACHE: dict = {}


def parse_version(text) -> Optional[Version]:
    match = _BANNER_RE.search(str(text or ""))
    if not match:
        return None
    return int(match.group(1)), int(match.group(2)), match.group(3).lower()


def at_least(version: Optional[Version], major: int, minor: int) -> bool:
    if not version:
        return False
    return (version[0], version[1]) >= (int(major), int(minor))


def _cache_key(zpaq_bin: str) -> tuple:
    path = os.path.abspath(str(zpaq_bin or ""))
    try:
        info = os.stat(path)
        return os.path.normcase(path), info.st_mtime_ns, info.st_size
    except OSError:
        return os.path.normcase(path), None, None


def _popen_kwargs() -> dict:
    kwargs: dict = {}
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    if flags and os.name == "nt":
        kwargs["creationflags"] = flags
    return kwargs


def _decode(data: bytes) -> str:
    for enc in ("utf-8", "cp1251", "cp866", "latin-1"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def engine_version(zpaq_bin: str, timeout: float = 10.0) -> Optional[Version]:
    key = _cache_key(zpaq_bin)
    if key in _CACHE:
        return _CACHE[key]
    version: Optional[Version] = None
    try:
        proc = subprocess.run(
            [str(zpaq_bin), "version"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=timeout,
            **_popen_kwargs(),
        )
        version = parse_version(_decode(proc.stdout or b""))
    except Exception:
        version = None
    _CACHE[key] = version
    return version


def clear_cache() -> None:
    _CACHE.clear()
