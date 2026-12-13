from __future__ import annotations

from datetime import datetime
from typing import Optional

from core import tasks
from core.next_run import minutes_until, parse_next_run
from ui.i18n import tr

RUNNING = ("running", "выполняется", "in progress")


def backup_summary(container: dict, schedule_info: dict,
                   now: Optional[datetime] = None,
                   busy: int = 0) -> str:
    running = []
    upcoming = []
    for work, job in tasks.iter_jobs(container or {}):
        job_id = str(job.get("id") or "")
        title = str(job.get("title") or work.get("title") or "")
        info = (schedule_info or {}).get(job_id) or {}
        status = str(info.get("sched_status") or "").strip().lower()
        if status in RUNNING:
            running.append(title)
            continue
        minutes = minutes_until(parse_next_run(info.get("next_run")), now)
        if minutes:
            upcoming.append((minutes, title))
    busy_text = tr("status.zpaq_busy", n=int(busy)) if busy else ""
    if running:
        return tr("status.running_backup", title=running[0])
    if upcoming:
        minutes, title = min(upcoming)
        text = tr("status.next_backup", title=title, n=minutes)
        return f"{text} · {busy_text}" if busy_text else text
    if busy_text:
        return tr("status.zpaq_running", n=int(busy))
    return tr("status.no_backup")
