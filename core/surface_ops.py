from __future__ import annotations

import re


class SurfaceError(ValueError):
    """Некорректная цель теста поверхности."""


def normalize_surface_target(target) -> str:
    text = str(target or "").strip()
    if re.fullmatch(r"[A-Za-z]", text):
        return text.upper() + ":"
    if re.fullmatch(r"[A-Za-z]:", text):
        return text.upper()
    if re.fullmatch(r"\d+:?", text):
        return text
    raise SurfaceError("Укажите букву диска (C:) или номер диска")


def build_surface_cmd(zpaq, target) -> list:
    return [str(zpaq), "f", normalize_surface_target(target), "-test"]
