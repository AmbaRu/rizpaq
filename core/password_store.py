from __future__ import annotations

import base64
import json
from pathlib import Path
from typing import Optional

from core import recovery, secret_store
from core.archive_id import archive_id, legacy_key
from core.config import default_path, write_error_log

STORE_NAME = "archive_passwords.json"
CORRUPT_SUFFIX = ".corrupt"


def _store_dir() -> Path:
    return default_path().parent


def _store_path() -> Path:
    return _store_dir() / STORE_NAME


def _secrets_path() -> Path:
    return secret_store.default_path()


def _norm_key(archive_path: str) -> str:
    return legacy_key(archive_path)


def _report(message: str) -> None:
    try:
        write_error_log(message, name="password_store.log")
    except Exception:
        pass


def _key_for(archive_path: str) -> str:
    aid = archive_id(archive_path)
    if aid:
        return f"id:{aid}"
    return f"path:{legacy_key(archive_path)}"


def _legacy_read() -> dict:
    path = _store_path()
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        _report(f"файл паролей повреждён и не будет прочитан: {path} ({exc})")
        return {}
    if not isinstance(data, dict):
        return {}
    return {legacy_key(key): value for key, value in data.items()}


def migrate_legacy_store() -> int:
    path = _store_path()
    if not path.is_file():
        return 0
    count = secret_store.migrate_legacy(path, _secrets_path())
    if count:
        _report(f"перенесено паролей архивов в secrets.dat: {count}")
    return count


def get_password(archive_path: str, passphrase=None, cache: bool = False):
    key = _key_for(archive_path)
    secret = secret_store.get_archive_password(key, _secrets_path())
    if secret:
        return secret
    encoded = _legacy_read().get(legacy_key(archive_path))
    password = None
    if encoded:
        try:
            password = base64.b64decode(
                str(encoded).encode("ascii")).decode("utf-8")
        except Exception as exc:
            _report(f"запись пароля для {legacy_key(archive_path)} "
                    f"не расшифровывается: {type(exc).__name__}: {exc}")
        else:
            migrate_legacy_store()
            password = secret_store.get_archive_password(
                key, _secrets_path()) or password
    if password:
        return password
    if passphrase:
        try:
            data = recovery.read(recovery.default_path(archive_path), passphrase)
        except Exception as exc:
            _report(f"recovery-файл не прочитан: {type(exc).__name__}: {exc}")
            return None
        password = str(data.get("password") or "")
        if password and cache:
            try:
                secret_store.set_archive_password(key, password, _secrets_path())
            except Exception as exc:
                _report(f"не удалось закэшировать пароль: {type(exc).__name__}: {exc}")
        return password or None
    return None


_PRESENCE_CACHE = {"stamp": None, "values": {}}


def _store_stamp():
    stamp = []
    for path in (_secrets_path(), _store_path()):
        try:
            info = path.stat()
            stamp.append((str(path), info.st_mtime_ns, info.st_size))
        except OSError:
            stamp.append((str(path), None, None))
    return tuple(stamp)


def has_password(archive_path: str) -> bool:
    """Есть ли пароль для архива — только чтение, без миграции.

    Нужно интерфейсу: после перехода на secrets.dat поле password_b64 в
    контейнере больше не хранится, и проверять наличие пароля по нему нельзя.
    Результат кэшируется до изменения файлов хранилищ: дашборд спрашивает
    про каждый архив и каждое задание, а чтение secrets.dat — это DPAPI.
    """
    cache = _PRESENCE_CACHE
    stamp = _store_stamp()
    if cache["stamp"] != stamp:
        cache["stamp"] = stamp
        cache["values"] = {}
    key = legacy_key(archive_path)
    if key in cache["values"]:
        return cache["values"][key]
    found = False
    try:
        if secret_store.get_archive_password(_key_for(archive_path),
                                             _secrets_path()):
            found = True
    except Exception as exc:
        _report(f"не удалось прочитать secrets.dat: "
                f"{type(exc).__name__}: {exc}")
    if not found:
        found = bool(_legacy_read().get(key))
    cache["values"][key] = found
    return found


def set_password(archive_path: str, password) -> None:
    try:
        secret_store.set_archive_password(
            _key_for(archive_path), password, _secrets_path())
    except Exception as exc:
        _report(f"не удалось сохранить пароль в secrets.dat: "
                f"{type(exc).__name__}: {exc}")
