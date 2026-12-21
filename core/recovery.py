from __future__ import annotations

import datetime as _dt
import hashlib
import json
import os
import struct
import tempfile
from pathlib import Path
from typing import Optional

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

MAGIC = b"RZPR"
VERSION = 1
KDF_PBKDF2 = 1
AEAD_AESGCM = 1
ITERATIONS = 600_000
SALT_SIZE = 32
NONCE_SIZE = 12
HEADER_SIZE = 64
TAG_SIZE = 16


class RecoveryError(RuntimeError):
    pass


def _derive_key(passphrase: str, salt: bytes, iterations: int = ITERATIONS) -> bytes:
    return hashlib.pbkdf2_hmac(
        "sha256", str(passphrase).encode("utf-8"), salt, iterations, dklen=32)


def default_path(archive_path) -> Path:
    file = Path(str(archive_path))
    return file.with_suffix(file.suffix + ".rzpr")


def create(archive_path, password: str, passphrase: str,
           archive_id_value: str = "", note: str = "",
           path: Optional[Path] = None) -> Path:
    target = Path(path) if path else default_path(archive_path)
    payload = {
        "archive_id": str(archive_id_value or ""),
        "password": str(password),
        "created_utc": _dt.datetime.now(_dt.timezone.utc).strftime(
            "%Y-%m-%dT%H:%M:%SZ"),
        "note": str(note or ""),
    }
    plaintext = json.dumps(payload, ensure_ascii=False,
                           separators=(",", ":")).encode("utf-8")
    salt = os.urandom(SALT_SIZE)
    nonce = os.urandom(NONCE_SIZE)
    key = _derive_key(passphrase, salt)
    header = (
        MAGIC + bytes([VERSION, KDF_PBKDF2, AEAD_AESGCM, 0])
        + struct.pack("<II", ITERATIONS, 0)
        + bytes([1, 0, 0, 0])
        + salt + nonce
    )
    if len(header) != HEADER_SIZE:
        raise RecoveryError("неверный размер заголовка")
    encrypted = AESGCM(key).encrypt(nonce, plaintext, header)
    raw = header + struct.pack("<I", len(encrypted)) + encrypted
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        prefix=".rizpaq_rzpr_", suffix=".tmp", dir=str(target.parent))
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
    return target


def read(path, passphrase: str) -> dict:
    target = Path(path)
    try:
        raw = target.read_bytes()
    except OSError as exc:
        raise RecoveryError(f"не удалось прочитать {target}: {exc}") from exc
    if len(raw) < HEADER_SIZE + 8 or raw[:4] != MAGIC:
        raise RecoveryError("неизвестный формат recovery-файла")
    version, kdf_id, aead_id, _flags = raw[4:8]
    if version != VERSION or kdf_id != KDF_PBKDF2 or aead_id != AEAD_AESGCM:
        raise RecoveryError("неподдерживаемый формат recovery-файла")
    iterations, _param2 = struct.unpack("<II", raw[8:16])
    salt = raw[20:52]
    nonce = raw[52:64]
    length = struct.unpack("<I", raw[64:68])[0]
    encrypted = raw[68:68 + length]
    if len(encrypted) != length or length < TAG_SIZE:
        raise RecoveryError("усечённый recovery-файл")
    key = _derive_key(passphrase, salt, iterations)
    try:
        plaintext = AESGCM(key).decrypt(nonce, encrypted, raw[:64])
        data = json.loads(plaintext.decode("utf-8"))
    except Exception as exc:
        raise RecoveryError(f"не удалось расшифровать recovery-файл: {exc}") from exc
    if not isinstance(data, dict) or not data.get("password"):
        raise RecoveryError("в recovery-файле нет пароля")
    return data
