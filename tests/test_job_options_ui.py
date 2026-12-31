from __future__ import annotations

import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

_APP = QApplication.instance() or QApplication([])

from ui.archive_create_dialog import ArchiveCreateDialog

SRC = ["D:/Data"]
DEST = r"D:\backup.zpaq"


class TestJobOptionsDialog(unittest.TestCase):
    def setUp(self):
        self.dlg = ArchiveCreateDialog(SRC, DEST)

    def tearDown(self):
        try:
            self.dlg.close()
        except Exception:
            pass
        self.dlg.deleteLater()
        _APP.processEvents()

    def test_defaults(self):
        settings = self.dlg._collect_settings()
        self.assertEqual(settings.get("task_log_mode"), "short")
        self.assertEqual(settings.get("threads"), "auto")
        self.assertEqual(settings.get("priority"), "normal")

    def test_collect_history_full(self):
        self.dlg._log_mode_combo.setCurrentIndex(
            self.dlg._log_mode_combo.findData("full"))
        self.assertEqual(
            self.dlg._collect_settings().get("task_log_mode"), "full")

    def test_collect_threads_number(self):
        self.dlg._threads_spin.setValue(4)
        self.assertEqual(self.dlg._collect_settings().get("threads"), "4")

    def test_collect_priority(self):
        combo = self.dlg._priority_combo
        combo.setCurrentIndex(combo.findData("low"))
        self.assertEqual(self.dlg._collect_settings().get("priority"), "low")

    def test_apply_restores_options(self):
        self.dlg._apply_settings({
            "sources": SRC, "dest": DEST,
            "task_log_mode": "none", "threads": "8", "priority": "below",
        })
        self.assertEqual(
            self.dlg._log_mode_combo.currentData(), "none")
        self.assertEqual(self.dlg._threads_spin.value(), 8)
        self.assertEqual(self.dlg._priority_combo.currentData(), "below")


if __name__ == "__main__":
    unittest.main()
