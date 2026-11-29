













from __future__ import annotations

from pathlib import Path

from core.container_lock import container_is_locked, container_lock
from core.paths import multipart_base

LOCK_SUFFIX = ".rizpaq-lock"


def lock_path_for(dest: str) -> Path:
    pass
    base = multipart_base(str(dest or ""))
    return Path(base + LOCK_SUFFIX)


def archive_lock(dest: str, timeout_s: float = 2.0):
    pass
    return container_lock(lock_path_for(dest), timeout_s)


def archive_is_locked(dest: str) -> bool:
    pass
    return container_is_locked(lock_path_for(dest))
