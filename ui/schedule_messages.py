                       










from __future__ import annotations

from core.scheduler import ELEVATION_REQUIRED_KEY
from ui.i18n import tr


def schedule_error_detail(error_text: str) -> str:
    pass






    if not error_text:
        return ""
    if error_text == ELEVATION_REQUIRED_KEY:
        return tr(ELEVATION_REQUIRED_KEY)
    return error_text
