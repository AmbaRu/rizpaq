"""Приоритет процесса движка (только Windows, поверх CREATE_NO_WINDOW)."""
from __future__ import annotations

import os
import subprocess

PRIORITIES = ("normal", "below", "low")

_ALIASES = {
    "normal": "normal",
    "default": "normal",
    "below": "below",
    "below_normal": "below",
    "below-normal": "below",
    "low": "low",
    "idle": "low",
}

_EXTRA = {
    "normal": 0,
    "below": getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0),
    "low": getattr(subprocess, "IDLE_PRIORITY_CLASS", 0),
}


def normalize_priority(value) -> str:
    if not isinstance(value, str):
        return "normal"
    return _ALIASES.get(value.strip().lower(), "normal")


def priority_flags(value) -> int:
    """Флаги creationflags для запуска процесса; на не-Windows — 0."""
    if os.name != "nt":
        return 0
    base = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    return base | _EXTRA[normalize_priority(value)]
