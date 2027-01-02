from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.headless import _build_test_cmd
from core.tasks import JOB_FIELDS, add_job, empty_container, job_to_runnable_settings


class TestVerifySsdOption(unittest.TestCase):
    def test_verify_mode_gets_ssd_before_key(self):
        cmd = _build_test_cmd(
            "zpaq", "D:/a.zpaq", "pw", "verify",
            settings={"verify_ssd": True},
        )
        self.assertIn("-ssd", cmd)
        self.assertLess(cmd.index("-ssd"), cmd.index("-key"))
        self.assertEqual(cmd[-2:], ["-key", "pw"])

    def test_verify_fs_mode_gets_ssd(self):
        cmd = _build_test_cmd(
            "zpaq", "D:/a.zpaq", None, "verify_fs",
            settings={"verify_ssd": True},
        )
        self.assertEqual(cmd[:3], ["zpaq", "v", "D:/a.zpaq"])
        self.assertIn("-ssd", cmd)

    def test_full_mode_does_not_get_ssd(self):
        cmd = _build_test_cmd(
            "zpaq", "D:/a.zpaq", None, "full",
            settings={"verify_ssd": True},
        )
        self.assertNotIn("-ssd", cmd)

    def test_disabled_option_does_not_add_ssd(self):
        cmd = _build_test_cmd(
            "zpaq", "D:/a.zpaq", None, "verify",
            settings={"verify_ssd": False},
        )
        self.assertNotIn("-ssd", cmd)

    def test_job_field_is_persisted(self):
        self.assertIn("verify_ssd", JOB_FIELDS)
        container = empty_container("C")
        work = {"id": "w", "title": "W", "sources": ["D:/src"], "dest": "D:/a.zpaq"}
        container["works"].append(work)
        job = add_job(container, "w", {"verify_ssd": True})
        self.assertTrue(job["verify_ssd"])
        settings = job_to_runnable_settings(work, job)
        self.assertTrue(settings["verify_ssd"])

    def test_check_dialog_roundtrip(self):
        import os
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        from ui.archive_check_dialog import ArchiveCheckDialog

        _app = QApplication.instance() or QApplication([])
        work = {"title": "W", "sources": ["D:/a"], "dest": "D:/a.zpaq", "jobs": []}
        dlg = ArchiveCheckDialog(work, initial_settings={"verify_ssd": True})
        try:
            self.assertTrue(dlg._verify_ssd_check.isChecked())
            self.assertTrue(dlg._collect_settings()["verify_ssd"])
        finally:
            dlg.deleteLater()


if __name__ == "__main__":
    unittest.main()
