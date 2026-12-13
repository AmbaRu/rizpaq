                       














from __future__ import annotations

import json
import os
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from ui import i18n

from PySide6.QtWidgets import QApplication              

_APP = QApplication.instance() or QApplication([])

from core import scheduler as S              
from workers.schedule_worker import ScheduleCreateWorker              


def _work():
    return {"id": "w1", "title": "Документы"}


def _job(**kwargs):
    job = {"id": "job-12345678", "title": "Бэкап", "action": "backup"}
    job.update(kwargs)
    return job


def _schedule(**kwargs):
    schedule = {
        "enabled": True,
        "frequency": "daily",
        "time": "10:00",
        "interval": 1,
    }
    schedule.update(kwargs)
    return schedule


class _WindowsCase(unittest.TestCase):
    pass

    def setUp(self):
        patcher = mock.patch.object(S.os, "name", "nt")
        patcher.start()
        self.addCleanup(patcher.stop)


def _status(job, schedule=None, admin=True, rc=0):
    pass
    with mock.patch.object(
        S, "_schtasks_bin", return_value="schtasks.exe"
    ), mock.patch.object(
        S, "_rizpaq_cmd", return_value=r'"C:\Rz\Rizpaq.exe"'
    ), mock.patch.object(
        S, "_run_schtasks", return_value=SimpleNamespace(returncode=rc)
    ) as run, mock.patch.object(
        S, "is_admin", return_value=admin
    ):
        ok, error = S.create_scheduled_task_status(
            r"C:\tasks\t.rzp",
            _work(),
            job,
            _schedule() if schedule is None else schedule,
        )
    return ok, error, (run.call_args[0][0] if run.call_args else None)


class TestHighestPrivileges(_WindowsCase):
    def test_vss_job_gets_run_level_highest(self):
        ok, error, cmd = _status(_job(vss=True))
        self.assertTrue(ok)
        self.assertEqual(error, "")
        self.assertEqual(cmd[cmd.index("/rl") + 1], "HIGHEST")

    def test_plain_job_has_no_run_level(self):
        ok, error, cmd = _status(_job())
        self.assertTrue(ok)
        self.assertEqual(error, "")
        self.assertNotIn("/rl", cmd)

    def test_vss_false_is_treated_as_plain_job(self):
        ok, error, cmd = _status(_job(vss=False))
        self.assertTrue(ok)
        self.assertNotIn("/rl", cmd)


class TestWithoutAdmin(_WindowsCase):
    def test_vss_job_is_refused_before_schtasks(self):
        ok, error, cmd = _status(_job(vss=True), admin=False)
        self.assertFalse(ok)
        self.assertEqual(error, S.ELEVATION_REQUIRED_KEY)
        self.assertIsNone(cmd)

    def test_plain_job_is_registered_without_admin(self):
        ok, error, cmd = _status(_job(), admin=False)
        self.assertTrue(ok)
        self.assertEqual(error, "")
        self.assertIsNotNone(cmd)

    def test_disabled_vss_schedule_is_removed_without_admin(self):
        with mock.patch.object(
            S, "remove_scheduled_task", return_value=True
        ) as remove, mock.patch.object(
            S, "is_admin", return_value=False
        ), mock.patch.object(
            S, "_run_schtasks"
        ) as run:
            ok, error = S.create_scheduled_task_status(
                r"C:\tasks\t.rzp",
                _work(),
                _job(vss=True),
                {"enabled": False},
            )
        self.assertTrue(ok)
        self.assertEqual(error, "")
        remove.assert_called_once()
        run.assert_not_called()

    def test_bool_wrapper_still_returns_false(self):
        with mock.patch.object(S, "is_admin", return_value=False):
            ok = S.create_scheduled_task(
                r"C:\tasks\t.rzp", _work(), _job(vss=True), _schedule()
            )
        self.assertFalse(ok)

    def test_bool_wrapper_returns_true_for_plain_job(self):
        with mock.patch.object(
            S, "_schtasks_bin", return_value="schtasks.exe"
        ), mock.patch.object(
            S, "_rizpaq_cmd", return_value="rizpaq"
        ), mock.patch.object(
            S, "_run_schtasks", return_value=SimpleNamespace(returncode=0)
        ), mock.patch.object(
            S, "is_admin", return_value=False
        ):
            ok = S.create_scheduled_task(
                r"C:\tasks\t.rzp", _work(), _job(), _schedule()
            )
        self.assertTrue(ok)


class TestWorkerReportsKey(unittest.TestCase):
    def test_worker_passes_status_error_to_ui(self):
        worker = ScheduleCreateWorker(
            r"C:\tasks\t.rzp", _work(), _job(vss=True), _schedule()
        )
        received = []
        worker.done.connect(lambda ok, err: received.append((ok, err)))
        with mock.patch(
            "core.scheduler.create_scheduled_task_status",
            return_value=(False, S.ELEVATION_REQUIRED_KEY),
        ) as status:
            worker.run()
        _APP.processEvents()
        self.assertEqual(received, [(False, S.ELEVATION_REQUIRED_KEY)])
        status.assert_called_once()

    def test_worker_reports_success_with_empty_error(self):
        worker = ScheduleCreateWorker(
            r"C:\tasks\t.rzp", _work(), _job(), _schedule()
        )
        received = []
        worker.done.connect(lambda ok, err: received.append((ok, err)))
        with mock.patch(
            "core.scheduler.create_scheduled_task_status",
            return_value=(True, ""),
        ):
            worker.run()
        _APP.processEvents()
        self.assertEqual(received, [(True, "")])


class TestLocaleKey(unittest.TestCase):
    def test_key_exists_in_all_locales(self):
        files = sorted((ROOT / "locales").glob("*.json"))
        self.assertEqual({path.stem for path in files}, set(i18n.LANGUAGES))
        for path in files:
            data = json.loads(path.read_text(encoding="utf-8"))
            value = data.get("strings", {}).get(
                "scheduler.vss_admin_required"
            )
            self.assertTrue(value, path.name)

    def test_key_has_no_placeholders(self):
        files = sorted((ROOT / "locales").glob("*.json"))
        for path in files:
            data = json.loads(path.read_text(encoding="utf-8"))
            value = data["strings"]["scheduler.vss_admin_required"]
            self.assertNotIn("{", value, path.name)

    def test_locale_values_are_not_mojibake(self):
        pass
        files = sorted((ROOT / "locales").glob("*.json"))
        for path in files:
            data = json.loads(path.read_text(encoding="utf-8"))
            value = data["strings"]["scheduler.vss_admin_required"]
            self.assertNotIn("??", value, path.name)


if __name__ == "__main__":
    unittest.main()
