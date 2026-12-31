"""rc=1 от проверок zpaqfranz 66.6+ — предупреждение, а не провал.

С 66.6 `t` возвращает 1, если файлы в старом архиве не с чем сравнить
(хеш из нулей), и пишет в конце «(with warnings)». Приложение должно
показать предупреждение, но не считать архив сломанным.
"""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PySide6.QtWidgets import QApplication  # noqa: E402

_APP = QApplication.instance() or QApplication([])

from ui import archive_actions as aa  # noqa: E402
from ui import i18n  # noqa: E402

i18n.set_language("ru", notify=False)

WARN_OUTPUT = (
    "t            : 00000002 files, 14 B\n"
    "stored       : 00000000 of 00000002 as stored (hash of zeros)\n"
    "0.1s (00:00:00,1MB,OS REPORT 11MB) (with warnings)\n"
)


class _Host(aa.ArchiveActionsMixin):
    def __init__(self):
        self.messages = []
        self.logs = []
        self._test_progress_dialog = None
        self._create_report = None

    def _stop_busy(self):
        pass

    def statusBar(self):
        return self

    def showMessage(self, text):
        self.messages.append(text)

    def log_output(self, text):
        self.logs.append(text)


class TestTestResultWarnings(unittest.TestCase):
    def setUp(self):
        i18n.set_language("ru", notify=False)

    def _result(self, rc):
        return {
            "rc": rc,
            "output": WARN_OUTPUT,
            "context": {"path": str(ROOT / "arc.zpaq"), "job_context": None},
            "cancelled": False,
        }

    def test_rc_one_warns_instead_of_failing(self):
        host = _Host()
        with mock.patch.object(aa.QMessageBox, "warning") as warn, \
                mock.patch.object(aa.QMessageBox, "information") as info:
            host._on_test_result(self._result(1))
        warn.assert_called_once()
        info.assert_not_called()
        self.assertIn("предупрежд", host.messages[-1].lower())

    def test_rc_zero_is_still_ok(self):
        host = _Host()
        with mock.patch.object(aa.QMessageBox, "warning") as warn, \
                mock.patch.object(aa.QMessageBox, "information") as info:
            host._on_test_result(self._result(0))
        info.assert_called_once()
        warn.assert_not_called()

    def test_rc_two_is_still_failure(self):
        host = _Host()
        with mock.patch.object(aa.QMessageBox, "warning") as warn, \
                mock.patch.object(aa.QMessageBox, "information") as info:
            host._on_test_result(self._result(2))
        warn.assert_called_once()
        info.assert_not_called()
        self.assertIn("не пройдена", host.messages[-1])


class TestHeadlessTestWarnings(unittest.TestCase):
    def setUp(self):
        i18n.set_language("ru", notify=False)

    def test_test_action_rc_one_is_ok_with_warnings(self):
        from tests.test_headless_actions import TestHeadlessActions

        base = TestHeadlessActions("test_backup_action_runs")
        base.setUp()
        try:
            rc, calls, job_id = base._run(
                "test", fake_run=lambda cmd: (1, WARN_OUTPUT)
            )
            state = base._job_state(job_id)
        finally:
            base.doCleanups()
        self.assertEqual(rc, 0)
        self.assertEqual(state.get("last_status"), "ok")

    def test_backup_action_rc_one_is_ok(self):
        from tests.test_headless_actions import TestHeadlessActions

        base = TestHeadlessActions("test_backup_action_runs")
        base.setUp()
        try:
            rc, calls, job_id = base._run(
                "backup", fake_run=lambda cmd: (1, WARN_OUTPUT)
            )
            state = base._job_state(job_id)
        finally:
            base.doCleanups()
        self.assertEqual(rc, 0)
        self.assertEqual(state.get("last_status"), "ok")


if __name__ == "__main__":
    unittest.main()
