from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PySide6.QtWidgets import QApplication

from core.catalog_check import STATE_FAIL, STATE_MISSING, STATE_OK, STATE_PENDING
from workers import catalog_verify_worker as cw
from workers.catalog_verify_worker import CatalogVerifyWorker

_APP = QApplication.instance() or QApplication([])


class _ScriptedWorker(CatalogVerifyWorker):
    def __init__(self, targets, engine="zpaqfranz"):
        super().__init__(targets, engine)
        self.script = []
        self.seen = []

    def _execute(self, path):
        self.seen.append(path)
        return self.script.pop(0)


class TestCatalogVerifyWorker(unittest.TestCase):
    def _targets(self, *paths):
        return [{"path": p, "state": STATE_PENDING} for p in paths]

    def test_checks_every_target_in_order(self):
        worker = _ScriptedWorker(self._targets("a.zpaq", "b.zpaq"))
        worker.script = [(0, "Archive OK"), (1, "ERROR: crc mismatch")]
        progress, done = [], []
        worker.progress.connect(progress.append)
        worker.done.connect(done.append)

        worker.run()

        self.assertEqual(worker.seen, ["a.zpaq", "b.zpaq"])
        self.assertEqual([p["row"]["state"] for p in progress],
                         [STATE_OK, STATE_FAIL])
        self.assertEqual(progress[1]["row"]["note"], "ERROR: crc mismatch")
        self.assertEqual([p["index"] for p in progress], [0, 1])
        summary = done[0]["summary"]
        self.assertEqual(summary["total"], 2)
        self.assertEqual(summary["ok"], 1)
        self.assertEqual(summary["failed"], 1)
        self.assertFalse(done[0]["cancelled"])

    def test_missing_target_is_reported_without_engine_call(self):
        worker = _ScriptedWorker(
            [{"path": "gone.zpaq", "state": STATE_MISSING}])
        progress, done = [], []
        worker.progress.connect(progress.append)
        worker.done.connect(done.append)

        worker.run()

        self.assertEqual(worker.seen, [])
        self.assertEqual(progress[0]["row"]["state"], STATE_MISSING)
        self.assertEqual(done[0]["summary"]["missing"], 1)

    def test_cancel_stops_before_first_archive(self):
        worker = _ScriptedWorker(self._targets("a.zpaq", "b.zpaq"))
        worker.cancel_request()
        progress, done = [], []
        worker.progress.connect(progress.append)
        worker.done.connect(done.append)

        worker.run()

        self.assertEqual(worker.seen, [])
        self.assertEqual(progress, [])
        self.assertTrue(done[0]["cancelled"])
        self.assertEqual(done[0]["summary"]["pending"], 2)

    def test_failure_note_is_trimmed(self):
        worker = _ScriptedWorker(self._targets("a.zpaq"))
        worker.script = [(1, "x" * 2000)]
        progress = []
        worker.progress.connect(progress.append)

        worker.run()

        self.assertLessEqual(len(progress[0]["row"]["note"]), 400)

    def test_execute_uses_engine_check_command(self):
        worker = CatalogVerifyWorker(self._targets("a.zpaq"), "z.exe")
        with mock.patch.object(cw, "run_zpaq", return_value=(0, "ok")) as run:
            worker.run()
        cmd = run.call_args[0][0]
        self.assertEqual(cmd[:2], ["z.exe", "t"])
        self.assertEqual(cmd[2], "a.zpaq")

    def test_stored_password_is_passed_to_engine(self):
        worker = CatalogVerifyWorker(self._targets("a.zpaq"), "z.exe")
        with mock.patch.object(cw, "run_zpaq", return_value=(0, "ok")) as run, \
                mock.patch.object(CatalogVerifyWorker, "_password",
                                  return_value="s3cret"):
            worker.run()
        cmd = run.call_args[0][0]
        self.assertEqual(cmd[-2:], ["-key", "s3cret"])

    def test_warning_rc_is_ok_with_note(self):
        # zpaqfranz 66.6+: rc=1 — проверка прошла с предупреждениями
        # (например, старый архив без хешей). Это не провал.
        worker = _ScriptedWorker(self._targets("a.zpaq"))
        worker.script = [(1, "GOOD: 1 of 1\n0.1s (all OK) (with warnings)")]
        progress, done = [], []
        worker.progress.connect(progress.append)
        worker.done.connect(done.append)

        worker.run()

        row = progress[0]["row"]
        self.assertEqual(row["state"], STATE_OK)
        self.assertEqual(row["rc"], 1)
        self.assertTrue(row["note"])
        self.assertEqual(done[0]["summary"]["ok"], 1)
        self.assertEqual(done[0]["summary"]["failed"], 0)


if __name__ == "__main__":
    unittest.main()
