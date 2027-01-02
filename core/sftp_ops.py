from __future__ import annotations

from pathlib import Path


class SftpError(ValueError):
    """Некорректные параметры SFTP-операции."""


def _clean(value) -> str:
    return str(value or "").strip()


def remote_file_path(remote_dir, local_file) -> str:
    name = Path(str(local_file or "")).name
    folder = _clean(remote_dir).replace("\\", "/").rstrip("/")
    return f"{folder}/{name}" if folder else name


def _auth_args(password=None, ssh_key=None, port=22, bandwidth=None) -> list:
    args = []
    if password is not None and str(password) != "":
        args += ["-password", str(password)]
    if ssh_key:
        args += ["-ssh", str(ssh_key).strip()]
    if port not in (None, "", 22, "22"):
        try:
            port_number = int(port)
        except (TypeError, ValueError):
            raise SftpError("Некорректный порт")
        if not 1 <= port_number <= 65535:
            raise SftpError("Некорректный порт")
        args += ["-port", str(port_number)]
    if bandwidth:
        args += ["-bandwidth", str(bandwidth).strip()]
    return args


def _server_args(host, user, password=None, ssh_key=None, port=22, bandwidth=None) -> list:
    host = _clean(host)
    user = _clean(user)
    if not host:
        raise SftpError("Не указан SFTP-сервер")
    if not user:
        raise SftpError("Не указан пользователь SFTP")
    if not password and not ssh_key:
        raise SftpError("Укажите пароль или SSH-ключ")
    return ["-host", host, "-user", user] + _auth_args(
        password=password, ssh_key=ssh_key, port=port, bandwidth=bandwidth
    )


def build_sftp_upload_cmd(
    zpaq,
    local_file,
    remote_dir,
    host,
    user,
    password=None,
    port=22,
    ssh_key=None,
    bandwidth=None,
) -> list:
    local = _clean(local_file)
    remote = _clean(remote_dir)
    if not local:
        raise SftpError("Не указан локальный файл")
    if not remote:
        raise SftpError("Не указана удалённая папка")
    return [
        str(zpaq), "sftp", "upload", local, remote,
        *_server_args(host, user, password, ssh_key, port, bandwidth),
    ]


def build_sftp_verify_cmd(
    zpaq,
    local_file,
    remote_dir,
    host,
    user,
    password=None,
    port=22,
    ssh_key=None,
    bandwidth=None,
) -> list:
    local = _clean(local_file)
    if not local:
        raise SftpError("Не указан локальный файл")
    if not _clean(remote_dir):
        raise SftpError("Не указана удалённая папка")
    return [
        str(zpaq), "sftp", "verify", local, remote_file_path(remote_dir, local),
        *_server_args(host, user, password, ssh_key, port, bandwidth),
    ]


def validate_settings(
    host,
    user,
    local_file,
    remote_dir,
    password=None,
    ssh_key=None,
) -> list:
    missing = []
    if not _clean(host):
        missing.append("host")
    if not _clean(user):
        missing.append("user")
    if not _clean(local_file):
        missing.append("local_file")
    if not _clean(remote_dir):
        missing.append("remote_dir")
    if not password and not _clean(ssh_key):
        missing.append("auth")
    return missing
