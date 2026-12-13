from __future__ import annotations

import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from ui.backup_summary import backup_summary
from ui.i18n import set_language

set_language("ru", notify=False)


def _container(jobs):
    return {"works": [{
        "id": "w1", "title": "W",
        "jobs": [{"id": jid, "title": title} for jid, title in jobs],
    }]}


class TestBackupSummary(unittest.TestCase):
    def test_running_job_has_priority(self):
        now = datetime(2026, 12, 13, 10, 0)
        container = _container([("j1", "Документы"), ("j2", "Фото")])
        info = {
            "j1": {"sched_status": "Ready",
                   "next_run": "13.12.2026 10:05"},
            "j2": {"sched_status": "Running", "next_run": ""},
        }
        text = backup_summary(container, info, now=now)
        self.assertIn("Фото", text)
        self.assertIn("Идёт", text)

    def test_next_run_shows_minutes(self):
        now = datetime(2026, 12, 13, 10, 0)
        container = _container([("j1", "Документы")])
        info = {"j1": {"sched_status": "Ready",
                       "next_run": "13.12.2026 10:12"}}
        text = backup_summary(container, info, now=now)
        self.assertIn("Документы", text)
        self.assertIn("12", text)

    def test_empty_reports_no_backups(self):
        text = backup_summary({}, {}, now=datetime(2026, 1, 1))
        self.assertTrue(text)
        self.assertNotIn("{", text)

    def test_busy_process_without_schedule(self):
        text = backup_summary({}, {}, now=datetime(2026, 1, 1), busy=1)
        self.assertIn("zpaqfranz", text)
        self.assertNotIn("{", text)

    def test_busy_process_appended_to_next_run(self):
        now = datetime(2026, 12, 13, 10, 0)
        container = _container([("j1", "Документы")])
        info = {"j1": {"sched_status": "Ready",
                       "next_run": "13.12.2026 10:12"}}
        text = backup_summary(container, info, now=now, busy=2)
        self.assertIn("Документы", text)
        self.assertIn("zpaqfranz", text)
