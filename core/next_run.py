from __future__ import annotations

import math
from datetime import datetime
from typing import Optional

FORMATS = (
    "%d.%m.%Y %H:%M:%S",
    "%d.%m.%Y %H:%M",
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%d %H:%M",
    "%m/%d/%Y %H:%M:%S",
    "%m/%d/%Y %H:%M",
)

EMPTY = ("", "n/a", "never", "—", "-")


def parse_next_run(text) -> Optional[datetime]:
    value = str(text or "").strip()
    if not value or value.lower() in EMPTY:
        return None
    for fmt in FORMATS:
        try:
            return datetime.strptime(value, fmt)
        except ValueError:
            continue
    return None


def minutes_until(target: Optional[datetime],
                  now: Optional[datetime] = None) -> Optional[int]:
    if target is None:
        return None
    current = now or datetime.now()
    seconds = (target - current).total_seconds()
    if seconds <= 0:
        return 0
    return max(1, int(math.ceil(seconds / 60)))
