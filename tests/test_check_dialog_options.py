from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PySide6.QtWidgets import QApplication  # noqa: E402

_APP = QApplication.instance() or QApplication([])

from ui.archive_check_dialog import ArchiveCheckDialog  # noqa: E402
from ui.i18n import tr  # noqa: E402

WORK = {"title": "W", "sources": ["D:/a"], "dest": "D:/a.zpaq", "jobs": []}


class TestCheckDialogOptions(unittest.TestCase):
    def _dialog(self, initial=None):
        dlg = ArchiveCheckDialog(WORK, initial_settings=initial)
        self.addCleanup(dlg.deleteLater)
        return dlg

    def test_defaults_are_auto_and_normal(self):
        dlg = self._dialog()
        self.assertEqual(dlg._threads_spin.value(), 0)
        self.assertEqual(
            dlg._threads_spin.specialValueText(), tr("create.threads_auto")
        )
        self.assertEqual(
            [
                dlg._priority_combo.itemData(i)
                for i in range(dlg._priority_combo.count())
            ],
            ["normal", "below", "low"],
        )
        settings = dlg._collect_settings()
        self.assertEqual(settings["threads"], "auto")
        self.assertEqual(settings["priority"], "normal")

    def test_settings_survive_roundtrip(self):
        dlg = self._dialog({"threads": "4", "priority": "low"})
        self.assertEqual(dlg._threads_spin.value(), 4)
        self.assertEqual(dlg._priority_combo.currentData(), "low")
        settings = dlg._collect_settings()
        self.assertEqual(settings["threads"], "4")
        self.assertEqual(settings["priority"], "low")

    def test_bad_values_fall_back_to_defaults(self):
        for value in ("abc", "0", "999", None):
            with self.subTest(value=value):
                dlg = self._dialog({"threads": value, "priority": "unknown"})
                self.assertEqual(dlg._threads_spin.value(), 0)
                self.assertEqual(dlg._priority_combo.currentData(), "normal")

    def test_collected_job_keeps_options(self):
        from core import tasks

        container = tasks.empty_container("C")
        work = tasks.add_work(
            container, title="W", sources=["D:/a"], dest="D:/a.zpaq"
        )
        dlg = self._dialog({"threads": "8", "priority": "below"})
        job = tasks.add_job(container, work["id"], dlg._collect_settings())
        self.assertEqual(job["threads"], "8")
        self.assertEqual(job["priority"], "below")

    def test_password_status_comes_from_store(self):
        from unittest import mock

        import ui.archive_check_dialog as mod

        with mock.patch.object(mod, "has_password", return_value=True):
            dlg = self._dialog()
        self.assertEqual(dlg._pwd_status.text(), tr("check.password_set"))

        with mock.patch.object(mod, "has_password", return_value=False):
            dlg = self._dialog()
        self.assertEqual(dlg._pwd_status.text(), tr("check.password_not_set"))


if __name__ == "__main__":
    unittest.main()
