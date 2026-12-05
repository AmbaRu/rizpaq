                       
























from __future__ import annotations

import ctypes
import os
from typing import Iterable, Optional, Tuple

                                                     
VSS_OK = ""
VSS_NO_SOURCES = "no_sources"
VSS_NOT_LOCAL = "not_local"
VSS_UNC = "unc"
VSS_MULTIPLE_DRIVES = "multiple_drives"
VSS_LONGPATH_SKIPPED = "longpath_skipped"

                                                                
                                                                  
_ADMIN_TEXT = (
    "VSS requires administrator rights, but this run is not elevated. "
    "Start Rizpaq as administrator (for a scheduled job, register the "
    "task with 'Run with highest privileges') or disable VSS."
)

                                                                       
                                                                    
                                                                        
                                                               
_LONGPATH_SKIPPED_TEXT = (
    "VSS already handles long paths, so the -longpath flag is not sent to "
    r"zpaqfranz: with -vss the engine rewrites sources to //?/C:\... and "
    "fails with 'VSS need X:something as path'. The backup continues with "
    "VSS only."
)


def is_admin() -> bool:
    pass
    if os.name != "nt":
        return False
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def source_problem(sources: Iterable[object]) -> Tuple[str, str]:
    pass






    first_drive: Optional[str] = None
    seen_any = False
    for raw in sources or []:
        text = str(raw or "").strip()
        if not text:
            continue
        seen_any = True
                                                                          
        if text.startswith("\\\\") or text.startswith("//"):
            return VSS_UNC, text
        if len(text) < 2 or text[1] != ":" or not text[0].isalpha():
            return VSS_NOT_LOCAL, text
        drive = text[0].upper()
        if first_drive is None:
            first_drive = drive
        elif drive != first_drive:
            return VSS_MULTIPLE_DRIVES, text
    if not seen_any or first_drive is None:
        return VSS_NO_SOURCES, ""
    return VSS_OK, ""


def longpath_warning(settings: dict) -> str:
    pass





    cfg = settings or {}
    if cfg.get("vss") and cfg.get("longpath"):
        return _LONGPATH_SKIPPED_TEXT
    return ""


def problem_locale_key(code: str) -> str:
    pass
    if code == VSS_MULTIPLE_DRIVES:
        return "create.vss_one_drive"
    if code == VSS_LONGPATH_SKIPPED:
        return "create.vss_longpath_skipped"
    if code in (VSS_NOT_LOCAL, VSS_UNC, VSS_NO_SOURCES):
        return "create.vss_local_only"
    return ""


def _problem_text(code: str, bad: str) -> str:
    pass
    if code == VSS_UNC:
        return (
            "VSS cannot use the network path %s: it needs a local path "
            "with a drive letter. Use a local disk or disable VSS." % bad
        )
    if code == VSS_MULTIPLE_DRIVES:
        return (
            "VSS can back up only one drive per run, but the sources are "
            "on different drives (%s). Split the job or disable VSS." % bad
        )
    if code == VSS_NO_SOURCES:
        return "VSS needs at least one local source path."
    if code == VSS_LONGPATH_SKIPPED:
        return _LONGPATH_SKIPPED_TEXT
    return (
        "VSS needs local paths with a drive letter (for example "
        r"C:\Users\...), got %s. Use a local disk or disable VSS." % bad
    )


def precheck(settings: dict, sources: Iterable[object],
             admin: Optional[bool] = None) -> str:
    pass






    if not (settings or {}).get("vss"):
        return ""
    code, bad = source_problem(sources)
    if code:
        return _problem_text(code, bad)
    if not (is_admin() if admin is None else admin):
        return _ADMIN_TEXT
    return ""


def failure_locale_key(output: str) -> str:
    pass






    text = (output or "").lower()
    if "vss need x:something" in text or "vss need" in text and "missing :" in text:
        return "create.vss_local_only"
    if "vss can only run" in text:
        return "create.vss_one_drive"
    if (
        "admin rights required" in text
        or "elevated run did not start" in text
        or "elevated permission" in text
        or "not having a elevated" in text
        or "run rzpaq in elevated mode" in text
    ):
        return "create.vss_admin_failed"
    return ""
