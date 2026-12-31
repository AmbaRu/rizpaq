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

from core.incomplete_archive import source_changed_during_run

HOUSTON = (
    "add : \\A_ОАААОИР_IAEOE_ОБЕСПЕЧЕНИЕ_ОАЕ\\PECETP.xlsx\n"
    "2.1181 WARN expected 24.921  got 24.645  for "
    "Q:/КДН/2026/СОГЛАШЕНИЯ/РЕЕСТР сдачи документов 29.12.2026.xlsx\n"
    "1.312 +added, 2.032 -removed.\n"
    "021715 HOUSTON expected 1.380.413.552, done 1.380.413.276, diff 276\n"
    "021725 Corrupted source files? Lost connection? Cannot access? "
    "Media full?\n"
    "021735 >= The updated .zpaq archive is almost certainly incomplete\n"
    "276.968s (00:04:36,283.75MB,OS REPORT 522.18MB, WRITTEN 91.26MB, "
    "ARCHIVE 156.23GB) (with errors)\n"
)


class TestSourceChangedDetection(unittest.TestCase):
    def test_recognizes_houston_output(self):
        self.assertTrue(source_changed_during_run(HOUSTON))

    def test_recognizes_phrases_separately(self):
        for text in (
            "HOUSTON expected 10, done 8, diff 2",
            "Corrupted source files? Lost connection?",
            "The updated .zpaq archive is almost certainly incomplete",
        ):
            with self.subTest(text=text):
                self.assertTrue(source_changed_during_run(text))

    def test_ignores_clean_and_other_errors(self):
        self.assertFalse(source_changed_during_run(""))
        self.assertFalse(source_changed_during_run(None))
        self.assertFalse(source_changed_during_run(
            "0.406s (00:00:00,11.23MB) (all OK)"))
        self.assertFalse(source_changed_during_run(
            "Wrong password for encrypted archive"))


class _Stub:
    def __init__(self):
        self._archive_progress_dialog = None
        self._archive_create_worker = None
        self._create_report = None
        self.status = []
        self._handle_incomplete_archive = mock.Mock()
        self._invalidate_archive_info = mock.Mock()
        self._refresh_archive_info_if_exists = mock.Mock()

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


class TestHoustonNotIncomplete(unittest.TestCase):
    def _result(self):
        return {
            "rc": 2,
            "output": HOUSTON,
            "cancelled": False,
            "context": {
                "dest": r"D:\02 - backup\Files\Q\kdn_00000002.zpaq",
                "is_update": True,
            },
        }

    def test_source_change_explains_instead_of_trim(self):
        stub = _Stub()
        with mock.patch("ui.archive_actions.QMessageBox") as box, \
                mock.patch(
                    "ui.archive_actions.vss_ops.failure_locale_key",
                    lambda text: None):
            aa.ArchiveActionsMixin._on_create_result(stub, self._result())
        stub._handle_incomplete_archive.assert_not_called()
        self.assertTrue(box.warning.called)
        args = box.warning.call_args[0]
        self.assertEqual(args[1], tr("create.error_title"))
        self.assertIn(
            tr("create.source_changed_text", name="kdn_00000002.zpaq"),
            args[2],
        )
        self.assertIn("HOUSTON", args[2])

    def test_clean_error_still_checks_for_incomplete(self):
        stub = _Stub()
        result = self._result()
        result["output"] = "Wrong password for encrypted archive"
        with mock.patch("ui.archive_actions.QMessageBox"), \
                mock.patch(
                    "ui.archive_actions.vss_ops.failure_locale_key",
                    lambda text: None):
            aa.ArchiveActionsMixin._on_create_result(stub, result)
        stub._handle_incomplete_archive.assert_called_once()


if __name__ == "__main__":
    unittest.main(verbosity=2)
