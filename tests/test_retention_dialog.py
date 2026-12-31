from __future__ import annotations

import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

_APP = QApplication.instance() or QApplication([])

from ui.archive_create_dialog import ArchiveCreateDialog

SRC = ["D:/Data"]
DEST = r"D:\backup.zpaq"


class TestRetentionDialog(unittest.TestCase):
    def setUp(self):
        self.dlg = ArchiveCreateDialog(SRC, DEST)

    def tearDown(self):
        try:
            self.dlg.close()
        except Exception:
            pass
        self.dlg.deleteLater()
        _APP.processEvents()

    def test_retention_is_off_by_default(self):
        settings = self.dlg._collect_settings()
        self.assertEqual(settings.get("retention_policy"), "")
        self.assertEqual(settings.get("retention_every_days"), 0)

    def test_enable_fills_default_policy(self):
        self.dlg._opt_retention.setChecked(True)
        settings = self.dlg._collect_settings()
        self.assertEqual(settings.get("retention_policy"), "7d4w12my")
        self.assertEqual(settings.get("retention_every_days"), 30)

    def test_collect_custom_policy(self):
        self.dlg._opt_retention.setChecked(True)
        self.dlg._retention_policy_edit.setText("10last")
        self.dlg._retention_days_spin.setValue(7)
        settings = self.dlg._collect_settings()
        self.assertEqual(settings.get("retention_policy"), "10last")
        self.assertEqual(settings.get("retention_every_days"), 7)

    def test_apply_restores_policy(self):
        self.dlg._apply_settings({
            "sources": SRC,
            "dest": DEST,
            "retention_policy": "10last",
            "retention_every_days": 14,
        })
        settings = self.dlg._collect_settings()
        self.assertEqual(settings.get("retention_policy"), "10last")
        self.assertEqual(settings.get("retention_every_days"), 14)

    def test_invalid_policy_blocks_ok(self):
        from unittest import mock

        self.dlg._opt_retention.setChecked(True)
        self.dlg._retention_policy_edit.setText("10last*")
        with mock.patch("ui.archive_create_dialog.QMessageBox") as box:
            ok = self.dlg._validate_settings(self.dlg._collect_settings())
        self.assertFalse(ok)
        self.assertTrue(box.warning.called)

    def test_valid_policy_passes(self):
        self.dlg._opt_retention.setChecked(True)
        self.dlg._retention_policy_edit.setText("10last")
        ok = self.dlg._validate_settings(self.dlg._collect_settings())
        self.assertTrue(ok)


if __name__ == "__main__":
    unittest.main(verbosity=2)
