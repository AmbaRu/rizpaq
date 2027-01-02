from __future__ import annotations

import os
from pathlib import Path

VIRTUAL_DISK_EXTS = (".vhd", ".vhdx", ".vmdk", ".raw", ".img", ".bin")


class DiskImageError(ValueError):
    """Некорректные параметры операции с образом диска."""


def normalize_drive(source) -> str:
    text = str(source or "").strip()
    if len(text) == 1 and text.isalpha():
        return text.upper() + ":"
    if len(text) == 2 and text[0].isalpha() and text[1] == ":":
        return text[0].upper() + ":"
    raise DiskImageError("Укажите букву диска, например C:")


def _archive_text(archive) -> str:
    text = str(archive or "").strip()
    if not text:
        raise DiskImageError("Не указан файл архива")
    return text


def _key_args(password) -> list:
    if password is None or str(password) == "":
        return []
    return ["-key", str(password)]


def validate_export_target(target) -> str:
    text = str(target or "").strip()
    if not text or text.endswith(":"):
        raise DiskImageError("Укажите файл виртуального диска")
    suffix = Path(text).suffix.lower()
    if suffix not in VIRTUAL_DISK_EXTS:
        raise DiskImageError(
            "Допустимые расширения: " + ", ".join(VIRTUAL_DISK_EXTS)
        )
    return text


def build_create_image_cmd(zpaq, archive, source, password=None) -> list:
    return [
        str(zpaq), "a", _archive_text(archive), normalize_drive(source), "-image",
        *_key_args(password),
    ]


def build_create_whole_pc_cmd(
    zpaq, archive, password=None, all_partitions=False, exclude=None
) -> list:
    cmd = [str(zpaq), "ac", _archive_text(archive)]
    if all_partitions:
        cmd.append("-all")
    for item in exclude or []:
        cmd += ["-not", normalize_drive(item)]
    cmd += _key_args(password)
    return cmd


def build_export_image_cmd(
    zpaq,
    archive,
    target,
    until=None,
    raw=False,
    ssd=False,
    force=False,
    password=None,
    whole=False,
) -> list:
    archive_text = _archive_text(archive)
    target_text = validate_export_target(target)
    cmd = [
        str(zpaq), "xc" if whole else "image", archive_text, "-to", target_text,
    ]
    if until not in (None, "", 0, "0"):
        try:
            version = int(until)
        except (TypeError, ValueError):
            raise DiskImageError("Некорректный номер версии")
        if version < 1:
            raise DiskImageError("Некорректный номер версии")
        cmd += ["-until", str(version)]
    if raw:
        cmd.append("-raw")
    if ssd:
        cmd.append("-ssd")
    if force:
        cmd.append("-force")
    cmd += _key_args(password)
    return cmd


def build_plan_whole_pc_cmd(zpaq, archive, password=None) -> list:
    return [str(zpaq), "xc", _archive_text(archive), *_key_args(password)]


def list_drive_letters() -> list:
    if os.name != "nt":
        return []
    try:
        import ctypes

        mask = ctypes.windll.kernel32.GetLogicalDrives()
    except Exception:
        return []
    return [f"{chr(65 + i)}:" for i in range(26) if mask & (1 << i)]


def is_admin() -> bool:
    if os.name != "nt":
        return False
    try:
        import ctypes

        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False
