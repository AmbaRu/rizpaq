from __future__ import annotations

import base64
import ctypes
import datetime as _dt
import json
import os
import struct
import tempfile
from ctypes import wintypes
from pathlib import Path
from typing import Optional

from core.archive_id import archive_id, legacy_key

MAGIC = b"RZSD"
VERSION = 1
ENTROPY = b"RizpaqSecretsV1"
STORE_NAME = "secrets.dat"
_CORRUPT_SUFFIX = ".corrupt"


class SecretStoreError(RuntimeError):
    pass


class _DATA_BLOB(ctypes.Structure):
    _fields_ = [
        ("cbData", wintypes.DWORD),
        ("pbData", ctypes.c_void_p),
    ]


def _apis():
    if os.name != "nt":
        raise SecretStoreError("DPAPI доступен только на Windows")
    try:
        return (ctypes.WinDLL("crypt32", use_last_error=True),
                ctypes.WinDLL("kernel32", use_last_error=True))
    except OSError as exc:
        raise SecretStoreError(f"не удалось загрузить DPAPI: {exc}") from exc


def _blob(data: bytes) -> tuple:
    buffer = ctypes.create_string_buffer(data)
    return buffer, _DATA_BLOB(len(data), ctypes.cast(buffer, ctypes.c_void_p))


def protect(data: bytes, entropy: bytes = ENTROPY) -> bytes:
    crypt32, kernel32 = _apis()
    crypt32.CryptProtectData.argtypes = [
        ctypes.POINTER(_DATA_BLOB), wintypes.LPCWSTR,
        ctypes.POINTER(_DATA_BLOB), wintypes.LPVOID, wintypes.LPVOID,
        wintypes.DWORD, ctypes.POINTER(_DATA_BLOB),
    ]
    crypt32.CryptProtectData.restype = wintypes.BOOL
    _buffer, source = _blob(data)
    _entropy_buffer, optional = _blob(entropy)
    output = _DATA_BLOB()
    ok = crypt32.CryptProtectData(
        ctypes.byref(source), None, ctypes.byref(optional), None, None,
        0x1, ctypes.byref(output),
    )
    if not ok:
        raise SecretStoreError(
            f"CryptProtectData: ошибка {ctypes.get_last_error()}"
        )
    result = ctypes.string_at(output.pbData, output.cbData)
    _free(kernel32, output.pbData)
    return result


def _free(kernel32, pointer) -> None:
    kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    kernel32.LocalFree.restype = ctypes.c_void_p
    kernel32.LocalFree(ctypes.c_void_p(pointer))


def unprotect(blob: bytes, entropy: bytes = ENTROPY) -> bytes:
    crypt32, kernel32 = _apis()
    crypt32.CryptUnprotectData.argtypes = [
        ctypes.POINTER(_DATA_BLOB), ctypes.POINTER(wintypes.LPWSTR),
        ctypes.POINTER(_DATA_BLOB), wintypes.LPVOID, wintypes.LPVOID,
        wintypes.DWORD, ctypes.POINTER(_DATA_BLOB),
    ]
    crypt32.CryptUnprotectData.restype = wintypes.BOOL
    _buffer, source = _blob(blob)
    _entropy_buffer, optional = _blob(entropy)
    output = _DATA_BLOB()
    ok = crypt32.CryptUnprotectData(
        ctypes.byref(source), None, ctypes.byref(optional), None, None,
        0x1, ctypes.byref(output),
    )
    if not ok:
        raise SecretStoreError(
            f"CryptUnprotectData: ошибка {ctypes.get_last_error()}"
        )
    result = ctypes.string_at(output.pbData, output.cbData)
    _free(kernel32, output.pbData)
    return result


def default_path() -> Path:
    from core.config import default_path as config_default_path
    return config_default_path().parent / STORE_NAME


def _empty() -> dict:
    return {"archives": {}, "smtp_password": "", "telegram_token": ""}


def _normalise(data) -> dict:
    result = _empty()
    if not isinstance(data, dict):
        return result
    archives = data.get("archives")
    if isinstance(archives, dict):
        for key, value in archives.items():
            if key and value:
                result["archives"][str(key)] = str(value)
    for key in ("smtp_password", "telegram_token"):
        value = data.get(key)
        if value:
            result[key] = str(value)
    return result


def _quarantine(path: Path) -> None:
    stamp = _dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    try:
        os.replace(str(path), f"{path}{_CORRUPT_SUFFIX}.{stamp}")
    except OSError:
        pass


def load(path: Optional[Path] = None) -> dict:
    target = Path(path) if path else default_path()
    if not target.is_file():
        return _empty()
    try:
        raw = target.read_bytes()
    except OSError:
        return _empty()
    try:
        if raw[:4] != MAGIC or raw[4] != VERSION:
            raise SecretStoreError("неизвестный формат secrets.dat")
        length = struct.unpack("<I", raw[8:12])[0]
        blob = raw[12:12 + length]
        if len(blob) != length:
            raise SecretStoreError("усечённый blob secrets.dat")
        text = unprotect(blob).decode("utf-8")
        data = json.loads(text)
    except Exception:
        _quarantine(target)
        return _empty()
    return _normalise(data)


def save(data: dict, path: Optional[Path] = None) -> None:
    target = Path(path) if path else default_path()
    payload = _normalise(data)
    text = json.dumps(payload, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"))
    blob = protect(text.encode("utf-8"))
    raw = MAGIC + bytes([VERSION, 0, 0, 0]) + struct.pack("<I", len(blob)) + blob
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        prefix=".rizpaq_secrets_", suffix=".tmp", dir=str(target.parent))
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(raw)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_name, str(target))
        tmp_name = None
    finally:
        if tmp_name:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass


def get_archive_password(archive_key: str, path: Optional[Path] = None):
    return load(path)["archives"].get(str(archive_key))


def set_archive_password(archive_key: str, password,
                         path: Optional[Path] = None) -> None:
    data = load(path)
    key = str(archive_key)
    if password:
        data["archives"][key] = str(password)
    else:
        data["archives"].pop(key, None)
    save(data, path)


def get_secret(name: str, path: Optional[Path] = None) -> str:
    return load(path).get(name, "")


def set_secret(name: str, value, path: Optional[Path] = None) -> None:
    data = load(path)
    if value:
        data[name] = str(value)
    else:
        data.pop(name, None)
    save(data, path)


def migrate_legacy(legacy_path, target_path: Optional[Path] = None) -> int:
    source = Path(legacy_path)
    if not source.is_file():
        return 0
    try:
        data = json.loads(source.read_text(encoding="utf-8"))
    except Exception:
        return 0
    if not isinstance(data, dict):
        return 0
    result = load(target_path)
    count = 0
    for raw_key, encoded in data.items():
        if not encoded:
            continue
        try:
            password = base64.b64decode(
                str(encoded).encode("ascii")).decode("utf-8")
        except Exception:
            continue
        aid = archive_id(raw_key)
        key = f"id:{aid}" if aid else f"path:{legacy_key(raw_key)}"
        result["archives"][key] = password
        count += 1
    if count:
        save(result, target_path)
    stamp = _dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    try:
        os.replace(str(source), f"{source}.migrated.{stamp}")
    except OSError:
        pass
    return count
