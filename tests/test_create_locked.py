from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

_APP = QApplication.instance() or QApplication([])

from ui import archive_actions as aa
from ui.i18n import set_language, tr

set_language("ru", str(ROOT / "locales"))

PID_OUTPUT = (
    "26253$ Starting backup @ 2026-12-16 07:37:09\n"
    "26253! Quit because backup seems running. -space to bypass\n"
    "0.000s (00:00:00,728,OS REPORT 10.70MB) (with warnings)\n"
)
OPEN_OUTPUT = (
    "17264$ Running add (updating/creating archive) on <<D:/arc/kdn.zpaq>>\n"
    "17276! Sorry, another zpaqfranz is running, we need to abort\n"
)


class _Stub:
    def __init__(self):
        self._archive_progress_dialog = None
        self._archive_create_worker = None
        self._create_report = None
        self.status = []

    def _stop_busy(self):
        pass

    def log_output(self, text):
        pass

    def _queue_deferred_mail(self, *a, **k):
        pass

    def statusBar(self):
        return self

    def showMessage(self, msg):
        self.status.append(msg)

    def _cleanup_transcode_temp_dir(self):
        pass

    def _flush_deferred_mail(self):
        pass


def _result(output: str) -> dict:
    return {
        "rc": 1,
        "output": output,
        "cancelled": False,
        "context": {"dest": r"D:\arc\kdn.zpaq"},
    }


class TestPidLockResult(unittest.TestCase):
    def test_reported_as_lock_not_as_created_with_warnings(self):
        stub = _Stub()
        with mock.patch("ui.archive_actions.QMessageBox") as box:
            aa.ArchiveActionsMixin._on_create_result(stub, _result(PID_OUTPUT))
        self.assertTrue(box.warning.called)
        args = box.warning.call_args[0]
        self.assertEqual(args[1], tr("create.locked_title"))
        self.assertIn("kdn_00000000.pid", args[2])
        self.assertNotIn(tr("create.warn_title"), [a for a in args if isinstance(a, str)])
        self.assertIn(tr("create.busy_status", name="kdn.zpaq"), stub.status)

    def test_open_lock_still_uses_plain_busy(self):
        stub = _Stub()
        with mock.patch("ui.archive_actions.QMessageBox") as box:
            aa.ArchiveActionsMixin._on_create_result(stub, _result(OPEN_OUTPUT))
        self.assertTrue(box.information.called)
        self.assertEqual(
            box.information.call_args[0][1], tr("create.busy_title")
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
