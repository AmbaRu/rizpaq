from __future__ import annotations

import hashlib
import os
from pathlib import Path
from typing import Optional

SAMPLE_SIZE = 64 * 1024
ID_LENGTH = 32


def archive_id(path, sample_size: int = SAMPLE_SIZE) -> Optional[str]:
    try:
        file = Path(str(path))
        if not file.is_file():
            return None
        with file.open("rb") as fh:
            sample = fh.read(sample_size)
    except OSError:
        return None
    if not sample:
        return None
    return hashlib.sha256(sample).hexdigest()[:ID_LENGTH]


def legacy_key(path) -> str:
    try:
        return os.path.normcase(os.path.abspath(str(path)))
    except Exception:
        return str(path)
