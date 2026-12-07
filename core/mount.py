                       













from __future__ import annotations

import ctypes
import hashlib
import json
import os
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional

from core import config as cfg_mod
from core.zpaq_cli import decode_bytes

MOUNT_OK = ""
MOUNT_NO_WINFSP = "winfsp_missing"
MOUNT_NO_ENGINE = "engine_no_mount"
MOUNT_POINT_EXISTS = "point_exists"
MOUNT_LETTER_BUSY = "letter_busy"
MOUNT_LETTER_NO_ADMIN = "letter_needs_admin"

PROFILE_PLAIN = "plain"                        
PROFILE_NETWORK = "network"                                                   
PROFILE_NTFS = "ntfs"                                                 
DEFAULT_PROFILE = PROFILE_NETWORK
PROFILES = (PROFILE_PLAIN, PROFILE_NETWORK, PROFILE_NTFS)

WINFSP_MSI_NAME = "winfsp-2.1.25156.msi"
WINFSP_MSI_URL = (
    "https://www.francocorbelli.it/zpaqfranz/win64/" + WINFSP_MSI_NAME
)
WINFSP_MSI_SIZE = 2191360
WINFSP_MSI_SHA256 = (
    "073A70E00F77423E34BED98B86E600DEF93393BA5822204FAC57A29324DB9F7A"
)

_ENGINE_CACHE: Dict[tuple, bool] = {}


def problem_locale_key(code: str) -> str:
    pass
    return {
        MOUNT_NO_WINFSP: "mount.winfsp_missing",
        MOUNT_NO_ENGINE: "mount.engine_no_mount",
        MOUNT_POINT_EXISTS: "mount.point_exists",
        MOUNT_LETTER_BUSY: "mount.letter_busy",
        MOUNT_LETTER_NO_ADMIN: "mount.letter_needs_admin",
    }.get(code, "")


def winfsp_install_dir() -> str:
    pass
    if os.name != "nt":
        return ""
    try:
        import winreg

        for key in (r"SOFTWARE\WOW6432Node\WinFsp", r"SOFTWARE\WinFsp"):
            try:
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key) as h:
                    value, _ = winreg.QueryValueEx(h, "InstallDir")
                    if value:
                        return str(value)
            except OSError:
                continue
    except Exception:
        pass
    return ""


def winfsp_dll_name() -> str:
    if os.name != "nt":
        return "winfsp.dll"
    try:
        import platform

        machine = platform.machine().lower()
    except Exception:
        machine = ""
    if machine in ("arm64", "aarch64"):
        return "winfsp-a64.dll"
    if machine in ("x86", "i386", "i686"):
        return "winfsp-x86.dll"
    return "winfsp-x64.dll"


def winfsp_dll_path(zpaq_bin: Optional[os.PathLike] = None) -> str:
    pass
    name = winfsp_dll_name()
    if zpaq_bin:
        near = Path(zpaq_bin).resolve().parent / name
        if near.is_file():
            return str(near)
    install = winfsp_install_dir()
    if install:
        p = Path(install) / "bin" / name
        if p.is_file():
            return str(p)
    return ""


def winfsp_ok(zpaq_bin: Optional[os.PathLike] = None) -> bool:
    return bool(winfsp_dll_path(zpaq_bin))


def engine_supports_mount(zpaq_bin: os.PathLike) -> bool:
    pass
    path = str(zpaq_bin)
    try:
        key = (path, os.path.getmtime(path))
    except OSError:
        return False
    if key in _ENGINE_CACHE:
        return _ENGINE_CACHE[key]
    ok = False
    try:
        # Без text=True: на русской Windows subprocess декодировал бы
        # UTF-8-справку движка как cp1251 и падал до проверки фразы.
        out = subprocess.run(
            [path, "h", "mount"], capture_output=True,
            timeout=30,
        )
        text = decode_bytes(out.stdout or "") + decode_bytes(out.stderr or "")
        ok = "CMD mount" in text
    except Exception:
        ok = False
    _ENGINE_CACHE[key] = ok
    return ok


def is_drive_letter(text: object) -> bool:
    pass
    s = str(text or "").strip().rstrip("/\\")
    return len(s) == 2 and s[1] == ":" and s[0].isalpha()


def used_drive_letters() -> int:
    if os.name != "nt":
        return 0
    try:
        return int(ctypes.windll.kernel32.GetLogicalDrives())
    except Exception:
        return 0


def first_free_drive_letter() -> str:
    used = used_drive_letters()
    for code in range(ord("Z"), ord("D") - 1, -1):
        if not used & (1 << (code - 65)):
            return chr(code) + ":"
    return ""


def is_admin() -> bool:
    pass







    if os.name != "nt":
        return True
    try:
        from ctypes import wintypes

        advapi = ctypes.WinDLL("advapi32", use_last_error=True)
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)

        class _Sia(ctypes.Structure):
            _fields_ = [("Value", ctypes.c_ubyte * 6)]

        class _Linked(ctypes.Structure):
            _fields_ = [("LinkedToken", wintypes.HANDLE)]

        advapi.AllocateAndInitializeSid.argtypes = [
            ctypes.POINTER(_Sia), ctypes.c_ubyte,
            ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong,
            ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong,
            ctypes.c_ulong, ctypes.c_ulong,
            ctypes.POINTER(ctypes.c_void_p),
        ]
        advapi.AllocateAndInitializeSid.restype = wintypes.BOOL
        kernel.GetCurrentProcess.restype = wintypes.HANDLE
        advapi.OpenProcessToken.argtypes = [
            wintypes.HANDLE, wintypes.DWORD,
            ctypes.POINTER(wintypes.HANDLE),
        ]
        advapi.OpenProcessToken.restype = wintypes.BOOL
        advapi.GetTokenInformation.argtypes = [
            wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p,
            wintypes.DWORD, ctypes.POINTER(wintypes.DWORD),
        ]
        advapi.GetTokenInformation.restype = wintypes.BOOL
        advapi.CheckTokenMembership.argtypes = [
            wintypes.HANDLE, ctypes.c_void_p,
            ctypes.POINTER(wintypes.BOOL),
        ]
        advapi.CheckTokenMembership.restype = wintypes.BOOL
        advapi.FreeSid.argtypes = [ctypes.c_void_p]
        kernel.CloseHandle.argtypes = [wintypes.HANDLE]

        psid = ctypes.c_void_p()
        sia = _Sia((0, 0, 0, 0, 0, 5))                         
        if not advapi.AllocateAndInitializeSid(
            ctypes.byref(sia), 2, 32, 544,
            0, 0, 0, 0, 0, 0, ctypes.byref(psid),
        ):
            return False
        token = wintypes.HANDLE()
        if not advapi.OpenProcessToken(
            kernel.GetCurrentProcess(), 0x0008, ctypes.byref(token)
        ):
            advapi.FreeSid(psid)
            return False
        linked = _Linked()
        size = wintypes.DWORD()
        use = token
        has_linked = bool(
            advapi.GetTokenInformation(
                token, 19, ctypes.byref(linked),                     
                ctypes.sizeof(linked), ctypes.byref(size),
            )
            and linked.LinkedToken
        )
        if has_linked:
            use = linked.LinkedToken
        member = wintypes.BOOL()
        ok = advapi.CheckTokenMembership(use, psid, ctypes.byref(member))
        if has_linked:
            kernel.CloseHandle(linked.LinkedToken)
        kernel.CloseHandle(token)
        advapi.FreeSid(psid)
        return bool(ok and member.value)
    except Exception:
        try:
            return bool(ctypes.windll.shell32.IsUserAnAdmin())
        except Exception:
            return False


def environment_problem(winfsp_ok: bool = True,
                        engine_ok: bool = True) -> str:
    pass




    if not winfsp_ok:
        return MOUNT_NO_WINFSP
    if not engine_ok:
        return MOUNT_NO_ENGINE
    return MOUNT_OK


def mount_problem(point: object, winfsp_ok: bool = True,
                  engine_ok: bool = True,
                  admin: Optional[bool] = None) -> str:
    pass
    code = environment_problem(winfsp_ok, engine_ok)
    if code:
        return code
    text = str(point or "").strip()
    if is_drive_letter(text):
        if not (is_admin() if admin is None else admin):
            return MOUNT_LETTER_NO_ADMIN
        bit = 1 << (ord(text[0].upper()) - 65)
        if used_drive_letters() & bit:
            return MOUNT_LETTER_BUSY
        return MOUNT_OK
    if not text or Path(text).exists():
        return MOUNT_POINT_EXISTS
    return MOUNT_OK


def safe_volume_name(archive: os.PathLike) -> str:
    pass
    base = Path(str(archive)).name
    for suffix in (".zpaq", ".ZPAQ"):
        if base.endswith(suffix):
            base = base[:-len(suffix)]
            break
    name = "".join(
        ch if ch.isalnum() else "#" for ch in base
    )[:32]
    return name or "zpaq"


def build_mount_cmd(zpaq: os.PathLike, archive: os.PathLike,
                    point: object, *, mode: str = "latest", until: str = "",
                    range_: str = "", password: str = "",
                    profile: str = DEFAULT_PROFILE,
                    threads: int = 0) -> List[str]:
    pass
    cmd = [str(zpaq), "mount", str(archive), str(point)]
    if mode == "all":
        cmd.append("-all")
    elif mode == "until" and str(until or "").strip():
        cmd += ["-until", str(until).strip()]
    elif mode == "range" and str(range_ or "").strip():
        cmd += ["-range", str(range_).strip()]
    if password:
        cmd += ["-key", password]
    if threads and int(threads) > 0:
        cmd += ["-threads", str(int(threads))]
    opts: List[str] = []
                                                                     
                                                                       
    if is_drive_letter(point) and profile in (PROFILE_NETWORK, PROFILE_NTFS):
        opts.append(
            "VolumePrefix=\\zpaqfuse\\" + safe_volume_name(archive)
        )
    if profile == PROFILE_NTFS:
        opts.append("FileSystemName=NTFS")
    if opts:
        cmd += ["-fuseopt", ",".join(opts)]
    return cmd


def mount_log_path() -> Path:
    pass
    base = Path(tempfile.gettempdir()) / "Rizpaq"
    try:
        base.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass
    return base / ("mount_%d_%d.log" % (os.getpid(), time.time_ns()))


def start_mount(cmd: List[str], detached: bool = False,
                log_path: Optional[os.PathLike] = None):
    pass








    log = Path(log_path) if log_path else mount_log_path()
    try:
        log.parent.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass
    log_handle = open(log, "w", encoding="utf-8", errors="replace")
    kwargs = {
        "stdout": log_handle,
        "stderr": subprocess.STDOUT,
    }
    if os.name == "nt":
        flags = subprocess.CREATE_NEW_PROCESS_GROUP
        if detached:
            flags |= subprocess.DETACHED_PROCESS
            si = subprocess.STARTUPINFO()
            si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            si.wShowWindow = 0           
            kwargs["startupinfo"] = si
        kwargs["creationflags"] = flags
    try:
        return subprocess.Popen(cmd, **kwargs)
    finally:
                                                                         
                                          
        log_handle.close()


def _read_log_tail(log_path: os.PathLike, limit: int = 4000) -> str:
    try:
        text = Path(log_path).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""
    text = text.strip()
    return text[-limit:]


def wait_mount_started(proc, log_path: os.PathLike,
                       timeout: float = 2.0) -> tuple:
    pass





    try:
        proc.wait(timeout=max(0.0, float(timeout)))
    except subprocess.TimeoutExpired:
        return True, ""
    except Exception as exc:
        return False, str(exc)
    return False, _read_log_tail(log_path)


def _process_info(pid: int) -> Optional[Dict[str, object]]:
    pass





    if os.name != "nt":
        return None
    try:
        from ctypes import wintypes

        kernel = ctypes.WinDLL("kernel32", use_last_error=True)

        class _FileTime(ctypes.Structure):
            _fields_ = [
                ("dwLowDateTime", wintypes.DWORD),
                ("dwHighDateTime", wintypes.DWORD),
            ]

        kernel.OpenProcess.argtypes = [
            wintypes.DWORD, wintypes.BOOL, wintypes.DWORD,
        ]
        kernel.OpenProcess.restype = wintypes.HANDLE
        kernel.GetProcessTimes.argtypes = [
            wintypes.HANDLE,
            ctypes.POINTER(_FileTime), ctypes.POINTER(_FileTime),
            ctypes.POINTER(_FileTime), ctypes.POINTER(_FileTime),
        ]
        kernel.GetProcessTimes.restype = wintypes.BOOL
        kernel.QueryFullProcessImageNameW.argtypes = [
            wintypes.HANDLE, wintypes.DWORD,
            wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD),
        ]
        kernel.QueryFullProcessImageNameW.restype = wintypes.BOOL
        kernel.GetExitCodeProcess.argtypes = [
            wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD),
        ]
        kernel.GetExitCodeProcess.restype = wintypes.BOOL
        kernel.CloseHandle.argtypes = [wintypes.HANDLE]

                                                                       
        handle = kernel.OpenProcess(0x1000, False, int(pid))
        if not handle:
            return None
        try:
                                                                    
                                                                       
                                        
            created = _FileTime()
            end = _FileTime()
            kernel_time = _FileTime()
            user_time = _FileTime()
            if not kernel.GetProcessTimes(
                handle,
                ctypes.byref(created), ctypes.byref(end),
                ctypes.byref(kernel_time), ctypes.byref(user_time),
            ):
                return None
            created_ns = (int(created.dwHighDateTime) << 32) | int(
                created.dwLowDateTime
            )
            buf = ctypes.create_unicode_buffer(32768)
            size = wintypes.DWORD(len(buf))
            if kernel.QueryFullProcessImageNameW(
                handle, 0, buf, ctypes.byref(size)
            ):
                exe = buf.value
            else:
                exe = ""
            exit_code = wintypes.DWORD(259)                
            kernel.GetExitCodeProcess(handle, ctypes.byref(exit_code))
            return {
                "pid": int(pid),
                "created": created_ns,
                "exe": exe,
                "exit_code": int(exit_code.value),
            }
        finally:
            kernel.CloseHandle(handle)
    except Exception:
        return None


def process_created(pid: int) -> int:
    pass
    info = _process_info(pid)
    return int(info.get("created") or 0) if info else 0


def process_alive(pid: int, created: int = 0) -> bool:
    info = _process_info(pid)
    if not info:
        return False
    if int(info.get("exit_code", 259)) != 259:                
        return False
    if created and int(info.get("created") or 0) != int(created):
        return False
    return True


def find_mounts() -> List[Dict[str, object]]:
    pass
    return [
        m for m in load_mounts()
        if process_alive(int(m.get("pid") or 0), int(m.get("created") or 0))
    ]


def terminate_mount(pid: int, archive: os.PathLike, point: object,
                    created: int = 0) -> bool:
    pass









    del archive, point
    if os.name != "nt":
        return False
    info = _process_info(pid)
    if not info:
        return False
    if int(info.get("exit_code", 259)) != 259:                  
        return False
    if created and int(info.get("created") or 0) != int(created):
        return False
    exe_name = Path(str(info.get("exe") or "")).name.lower()
    if "zpaqfranz" not in exe_name:
        return False
    try:
        from ctypes import wintypes

        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.OpenProcess.argtypes = [
            wintypes.DWORD, wintypes.BOOL, wintypes.DWORD,
        ]
        kernel.OpenProcess.restype = wintypes.HANDLE
        kernel.TerminateProcess.argtypes = [wintypes.HANDLE, wintypes.UINT]
        kernel.TerminateProcess.restype = wintypes.BOOL
        kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        kernel.WaitForSingleObject.restype = wintypes.DWORD
        kernel.CloseHandle.argtypes = [wintypes.HANDLE]
                                         
        handle = kernel.OpenProcess(0x0001 | 0x00100000, False, int(pid))
        if not handle:
            return False
        try:
            ok = bool(kernel.TerminateProcess(handle, 15))
            if ok:
                kernel.WaitForSingleObject(handle, 15000)
        finally:
            kernel.CloseHandle(handle)
        return ok
    except Exception:
        return False


def state_path() -> Path:
    return cfg_mod.default_path().with_name("mount_state.json")


def load_mounts() -> List[Dict[str, object]]:
    try:
        data = json.loads(state_path().read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def save_mounts(mounts: List[Dict[str, object]]) -> None:
    try:
        p = state_path()
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(
            json.dumps(mounts, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8", newline="\n",
        )
    except Exception:
        pass


def add_mount(entry: Dict[str, object]) -> None:
    mounts = [m for m in load_mounts() if m.get("pid") != entry.get("pid")]
    mounts.append(entry)
    save_mounts(mounts)


def remove_mount(pid: int) -> None:
    save_mounts([m for m in load_mounts() if m.get("pid") != int(pid)])


def prune_mounts() -> List[Dict[str, object]]:
    pass




    mounts = load_mounts()
    kept = [
        m for m in mounts
        if process_alive(
            int(m.get("pid") or 0), int(m.get("created") or 0)
        )
    ]
    if len(kept) != len(mounts):
        save_mounts(kept)
    return kept


def winfsp_cache_dir() -> Path:
    pass
    path = Path(tempfile.gettempdir()) / "Rizpaq" / "winfsp"
    try:
        path.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass
    return path


def verify_msi(data: bytes, expected_sha: str,
               expected_size: int) -> bool:
    if len(data) != int(expected_size):
        return False
    return hashlib.sha256(data).hexdigest().upper() == str(expected_sha).upper()


def download_winfsp(dest_dir: os.PathLike, opener=None) -> Path:
    pass
    dest = Path(dest_dir) / WINFSP_MSI_NAME
    opener = opener or urllib.request.urlopen
    with opener(WINFSP_MSI_URL, timeout=120) as response:
        data = response.read()
    if not verify_msi(data, WINFSP_MSI_SHA256, WINFSP_MSI_SIZE):
        raise ValueError("WinFsp installer failed SHA-256/size check")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    return dest


def install_winfsp_elevated(msi: os.PathLike) -> bool:
    pass
    if os.name != "nt":
        return False
    try:
        rc = ctypes.windll.shell32.ShellExecuteW(
            None, "runas", "msiexec.exe",
            '/i "%s" /qn /norestart' % str(msi), None, 0,
        )
        return int(rc) > 32
    except Exception:
        return False
