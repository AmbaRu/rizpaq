



































from __future__ import annotations

import csv
import io
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from core.tasks import scheduler_task_name
from core.vss import is_admin

                                                                     
                                                                
                                                               
                       
TASK_PREFIX = "Rizpaq_"

                                                                       
                                                           
                          
ELEVATION_REQUIRED_KEY = "scheduler.vss_admin_required"

                                                                   
                                                                   
                                                                 
                                                                      
SCHTASKS_TIMEOUT = 20


def _run_schtasks(cmd: list) -> "subprocess.CompletedProcess | None":
    pass






    try:
        return subprocess.run(
            cmd,
            capture_output=True,
            timeout=SCHTASKS_TIMEOUT,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except Exception:
        return None


def _schtasks_bin() -> str:
    return "schtasks.exe" if os.name == "nt" else "schtasks"


def _runner_exe() -> Optional[str]:
    pass









    if not getattr(sys, "frozen", False):
        return None
    try:
        cand = Path(sys.executable).resolve().parent / "rizpaq_task.exe"
    except Exception:
        return None
    return str(cand) if cand.is_file() else None


def _rizpaq_cmd() -> str:
    pass
    runner = _runner_exe()
    if runner:
        return f'"{runner}"'
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}"'
    here = Path(__file__).resolve().parent.parent
    main_py = here / "main.py"
    return f'"{sys.executable}" "{main_py}"'


                                                                             
                      
                                                                             

def _exec_cmd_for(rzp_path, job_id: str, if_changed: bool = False) -> str:
    pass











    rizpaq = _rizpaq_cmd()
    changed = " --if-changed" if if_changed else ""
    return f'{rizpaq} --task "{rzp_path}" --job "{job_id}"{changed}'


                                                                    
                                                                     
HEARTBEAT_TASK_NAME = TASK_PREFIX + "Heartbeat"


def heartbeat_cmd() -> str:
    pass
    if getattr(sys, "frozen", False):
        return '"%s" --heartbeat' % sys.executable
    here = Path(__file__).resolve().parent.parent
    return '"%s" "%s" --heartbeat' % (sys.executable, here / "main.py")


def create_heartbeat_task(hour: int = 9) -> bool:
    pass
    if os.name != "nt":
        return False
    try:
        hour = max(0, min(23, int(hour)))
    except (TypeError, ValueError):
        hour = 9
    cmd = [
        _schtasks_bin(), "/create", "/tn", HEARTBEAT_TASK_NAME,
        "/tr", heartbeat_cmd(), "/sc", "DAILY",
        "/st", "%02d:00" % hour, "/f",
    ]
    result = _run_schtasks(cmd)
    return bool(result and result.returncode == 0)


def remove_heartbeat_task() -> bool:
    pass
    if os.name != "nt":
        return False
    cmd = [_schtasks_bin(), "/delete", "/tn", HEARTBEAT_TASK_NAME, "/f"]
    result = _run_schtasks(cmd)
    return bool(result and result.returncode == 0)


def is_heartbeat_task_scheduled() -> bool:
    pass
    if os.name != "nt":
        return False
    result = _run_schtasks(
        [_schtasks_bin(), "/query", "/tn", HEARTBEAT_TASK_NAME]
    )
    return bool(result and result.returncode == 0)


def _vss_enabled(job: dict) -> bool:
    pass






    return bool((job or {}).get("vss"))


def _vss_needs_admin(job: dict) -> bool:
    pass







    return _vss_enabled(job) and not is_admin()


def create_scheduled_task_status(
    rzp_path,
    work: dict,
    job: dict,
    schedule: dict,
) -> Tuple[bool, str]:
    pass

























    if os.name != "nt":
        return False, ""

    task_name = scheduler_task_name(work, job)

    if not schedule or not schedule.get("enabled"):
        return remove_scheduled_task(work, job), ""

    if _vss_needs_admin(job):
        return False, ELEVATION_REQUIRED_KEY

    frequency = str(schedule.get("frequency", "daily") or "daily").lower()
    time_str = schedule.get("time", "10:00")
                                                                      
                                                                 
                                                                        
                                                                    
                            
    try:
        interval = max(1, int(schedule.get("interval", 1) or 1))
    except (TypeError, ValueError):
        interval = 1
    days = schedule.get("days") or None
    day_of_month = schedule.get("day_of_month")

    cmd = [_schtasks_bin(), "/create", "/tn", task_name,
           "/tr", _exec_cmd_for(
               rzp_path, str(job.get("id") or ""),
               if_changed=(
                   frequency == "continuous"
                   or bool(schedule.get("skip_unchanged"))
               ),
           ),
           "/f"]

    if _vss_enabled(job):
                                                                     
                                                                
        cmd += ["/rl", "HIGHEST"]

    if frequency == "minute":
                                                                   
                                                                        
                                                                  
                                          
        interval = max(1, min(59, interval))
        cmd += ["/sc", "minute", "/mo", str(interval)]
    elif frequency == "continuous":
                                                                
                                                                        
                                                                     
                                                    
        interval = max(1, min(60, interval))
        time_str = schedule.get("time") or "00:00"
        cmd += ["/sc", "minute", "/mo", str(interval)]
    elif frequency == "hourly":
        cmd += ["/sc", "hourly", "/mo", str(interval)]
    elif frequency == "daily":
        cmd += ["/sc", "daily", "/mo", str(interval)]
    elif frequency == "weekly":
        cmd += ["/sc", "weekly", "/mo", str(interval)]
        cmd += ["/d", ",".join(days) if days else "MON"]
    elif frequency == "monthly":
        cmd += ["/sc", "monthly", "/mo", str(interval)]
        cmd += ["/d", str(day_of_month or 1)]
    else:
        return False

    cmd += ["/st", time_str]

    result = _run_schtasks(cmd)
    return bool(result and result.returncode == 0), ""


def create_scheduled_task(
    rzp_path,
    work: dict,
    job: dict,
    schedule: dict,
) -> bool:
    pass





    ok, _ = create_scheduled_task_status(rzp_path, work, job, schedule)
    return ok


def remove_scheduled_task(work: dict, job: dict) -> bool:
    pass
    if os.name != "nt":
        return False
    return remove_scheduled_task_by_name(scheduler_task_name(work, job))


def remove_scheduled_task_by_name(task_name: str) -> bool:
    pass






    if os.name != "nt" or not task_name:
        return False
    cmd = [_schtasks_bin(), "/delete", "/tn", task_name, "/f"]
    result = _run_schtasks(cmd)
    return bool(result and result.returncode == 0)


                                                                             
                    
                                                                             

def _decode_schtasks_output(data: bytes) -> str:
    pass
    for enc in ("utf-8", "cp866", "cp1251", "latin-1"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def list_rizpaq_tasks() -> List[Dict[str, str]]:
    pass
    if os.name != "nt":
        return []

    cmd = [_schtasks_bin(), "/query", "/fo", "CSV", "/nh"]
    result = _run_schtasks(cmd)
    if result is None or result.returncode != 0:
        return []

    try:
        stdout = _decode_schtasks_output(result.stdout)
        stdout = stdout.lstrip("\ufeff")

        tasks = []
        reader = csv.reader(io.StringIO(stdout))
        for row in reader:
            if len(row) < 2:
                continue
            name = row[0].strip().lstrip("\\")
            if not name.startswith(TASK_PREFIX):
                continue
            next_run = row[1].strip() if len(row) > 1 else ""
            status = row[2].strip() if len(row) > 2 else ""
            tasks.append({
                "name": name,
                "status": status,
                "next_run": next_run,
            })
        return tasks
    except Exception:
        return []


def is_task_scheduled(work: dict, job: dict) -> bool:
    pass
    if os.name != "nt":
        return False
    task_name = scheduler_task_name(work, job)
    cmd = [_schtasks_bin(), "/query", "/tn", task_name]
    result = _run_schtasks(cmd)
    return bool(result and result.returncode == 0)


def schedule_info_for_container(container: dict) -> dict:
    pass











    result: Dict[str, Dict[str, object]] = {}
    if os.name != "nt":
        return result

    try:
        tasks = list_rizpaq_tasks()
    except Exception:
        tasks = []

    by_name: Dict[str, Dict[str, str]] = {}
    for t in tasks or []:
        name = t.get("name")
        if name:
            by_name[name] = t

    from core.tasks import iter_jobs

    for work, job in iter_jobs(container):
        job_id = str(job.get("id") or "")
        if not job_id:
            continue
        try:
            name = scheduler_task_name(work, job)
        except Exception:
            continue
        entry = by_name.get(name)
        if entry is None:
            result[job_id] = {
                "scheduled": False,
                "next_run": "",
                "sched_status": "",
            }
        else:
            result[job_id] = {
                "scheduled": True,
                "next_run": entry.get("next_run", "") or "",
                "sched_status": entry.get("status", "") or "",
            }

    return result


                                                                             
                                                         
                                                                             

def container_task_map(container: dict) -> Dict[str, Tuple[dict, dict]]:
    pass













    if os.name != "nt":
        return {}

    from core.tasks import iter_jobs

    out: Dict[str, Tuple[dict, dict]] = {}
    try:
        for work, job in iter_jobs(container):
            try:
                name = scheduler_task_name(work, job)
            except Exception:
                continue
            if name:
                out[name] = (work, job)
    except Exception:
        return {}
    return out


                                                                             
                                        
                                                                             

def find_orphan_tasks(container: dict) -> List[Dict[str, str]]:
    pass











    if os.name != "nt":
        return []

    try:
        tasks = list_rizpaq_tasks()
    except Exception:
        return []

    known = set(container_task_map(container).keys())
                                                                        
                                                                      
                                                   
    known.add(HEARTBEAT_TASK_NAME)
    return [t for t in tasks if t.get("name") not in known]


def compute_sync_actions(
    container: dict,
    rzp_path,
    commands: Optional[Dict[str, str]] = None,
) -> Dict[str, List]:
    pass























    empty = {"add": [], "remove": [], "disable": []}
    if os.name != "nt":
        return empty

    try:
        tasks = list_rizpaq_tasks()
    except Exception:
        tasks = []

    by_name: Dict[str, Dict[str, str]] = {}
    for t in tasks or []:
        name = t.get("name")
        if name:
            by_name[name] = t

    commands = commands or {}

    from core.tasks import iter_jobs

    add_list: List[Tuple[dict, dict]] = []
    disable_list: List[Tuple[dict, dict]] = []
    remove_list: List[Dict[str, str]] = []
    seen_names: set = set()

    for work, job in iter_jobs(container):
        try:
            name = scheduler_task_name(work, job)
        except Exception:
            continue
        seen_names.add(name)

        schedule = job.get("schedule")
        enabled = bool(schedule and schedule.get("enabled"))
        in_scheduler = name in by_name

        if enabled and not in_scheduler:
            add_list.append((work, job))
        elif enabled and in_scheduler:
            command = str(commands.get(name) or "")
            if command and runner_command_has_missing_exe(command):
                remove_list.append(by_name[name])
                add_list.append((work, job))
        elif not enabled and in_scheduler:
            disable_list.append((work, job))

    remove_list.extend(
        t for name, t in by_name.items()
        if name not in seen_names and name != HEARTBEAT_TASK_NAME
    )

    return {
        "add": add_list,
        "remove": remove_list,
        "disable": disable_list,
    }


                                                                             
                                                             
                                                                             

def is_stale_runner_command(command: str) -> bool:
    pass








    text = (command or "").strip().lower()
    if "--task" not in text:
        return False
    has_python = "python.exe" in text or "pythonw.exe" in text
    has_source = "main.py" in text or "\\main.py" in text
    return has_python and has_source


_RUNNER_EXE_RE = re.compile(r'"([^"]+\.exe)"|([^\s"]+\.exe)', re.I)


def _command_exe_path(command: str) -> str:
    text = str(command or "")
    for match in _RUNNER_EXE_RE.finditer(text):
        return match.group(1) or match.group(2) or ""
    return ""


def runner_command_has_missing_exe(command: str) -> bool:
    path = _command_exe_path(command)
    if not path:
        return False
    try:
        return not os.path.isfile(path)
    except OSError:
        return True


def list_rizpaq_tasks_with_command() -> List[Dict[str, str]]:
    pass






    if os.name != "nt":
        return []
    cmd = [_schtasks_bin(), "/query", "/fo", "CSV", "/v", "/nh"]
    result = _run_schtasks(cmd)
    if result is None or result.returncode != 0:
        return []
    try:
        stdout = _decode_schtasks_output(result.stdout).lstrip("\ufeff")
        tasks = []
        for row in csv.reader(io.StringIO(stdout)):
            if len(row) < 3:
                continue
            name = row[1].strip().lstrip("\\")
            if not name.startswith(TASK_PREFIX):
                continue
            command = ""
            for field in row:
                if "--task" in field and (".exe" in field.lower() or ".py" in field.lower()):
                    command = field.strip()
                    break
            tasks.append({
                "name": name,
                "status": row[4].strip() if len(row) > 4 else "",
                "next_run": row[2].strip() if len(row) > 2 else "",
                "command": command,
            })
        return tasks
    except Exception:
        return []


def find_stale_runner_tasks() -> List[Dict[str, str]]:
    pass
    if os.name != "nt":
        return []
    try:
        tasks = list_rizpaq_tasks_with_command()
    except Exception:
        return []
    return [
        t for t in tasks
        if is_stale_runner_command(t.get("command", ""))
        or runner_command_has_missing_exe(t.get("command", ""))
    ]
