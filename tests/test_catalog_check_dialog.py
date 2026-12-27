from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QApplication, QMainWindow

from core.catalog_check import (
    STATE_FAIL,
    STATE_MISSING,
    STATE_OK,
    STATE_PENDING,
)
from ui import i18n
from ui.menu_actions import MenuActionsMixin
from ui.test_modes import TEST_MODES_UI
from ui.version_menu import VersionMenuMixin
from ui.catalog_check_actions import CatalogCheckMixin
from ui.catalog_check_dialog import (
    COL_BACKUP,
    COL_CHECK,
    COL_PAR2,
    COL_PATH,
    COL_SIZE,
    CatalogCheckDialog,
)

_APP = QApplication.instance() or QApplication([])

_MENU_STUBS = (
    "_build_profile_menu",
    "_build_skin_menu",
    "_change_language",
    "_choose_7z_path",
    "_choose_zpaq_path",
    "_focus_search",
    "_on_about",
    "_on_archive_info",
    "_on_compare_versions",
    "_on_convert_current_to_zpaq",
    "_on_create_archive_current",
    "_on_edit_task",
    "_on_open_archive_dialog",
    "_on_open_association_dialog",
    "_on_open_manual",
    "_on_open_scheduler",
    "_on_refresh",
    "_on_run_task",
    "_on_salvage_archive",
    "_on_test_archive",
    "_on_toggle_latest",
    "_on_unpack_all",
    "_par2_menu_create",
    "_par2_menu_repair",
    "_par2_menu_verify",
    "_rebuild_unpack_menu",
    "_refresh_par2_menu",
)


class _MenuHost(QMainWindow, MenuActionsMixin, VersionMenuMixin,
                CatalogCheckMixin):
    pass


for _name in _MENU_STUBS:
    setattr(_MenuHost, _name, lambda self, *a, **k: None)


class _FakeWorker(QObject):
    progress = Signal(dict)
    done = Signal(dict)

    def __init__(self, targets, engine=""):
        super().__init__()
        self.targets = [dict(t) for t in targets]
        self.engine = engine
        self.started = False
        self.cancelled = False

    def start(self):
        self.started = True

    def cancel_request(self):
        self.cancelled = True

    def finish(self, states, cancelled=False):
        results = []
        for index, state in enumerate(states):
            row = dict(self.targets[index])
            row["state"] = state
            if state == STATE_FAIL:
                row["note"] = "CRC mismatch"
            results.append(row)
            self.progress.emit({
                "index": index, "total": len(self.targets),
                "row": row, "cancelled": cancelled,
            })
        failed = states.count(STATE_FAIL)
        self.done.emit({
            "total": len(self.targets),
            "done": len(results),
            "cancelled": cancelled,
            "results": results,
            "summary": {
                "total": len(self.targets),
                "ok": states.count(STATE_OK),
                "failed": failed,
                "missing": states.count(STATE_MISSING),
                "pending": len(self.targets) - len(results),
                "clean": False,
            },
        })


def _targets(*names):
    return [{"path": name, "size": 1024, "state": STATE_PENDING,
             "backup": "fresh", "par2": "ok", "note": "", "rc": None}
            for name in names]


class TestDialog(unittest.TestCase):
    def setUp(self):
        i18n.set_language("ru", notify=False)
        self.tmp = Path(tempfile.mkdtemp(prefix="ccdlg_"))

    def _dialog(self, targets):
        created = []

        def factory(rows, engine):
            worker = _FakeWorker(rows, engine)
            created.append(worker)
            return worker

        dialog = CatalogCheckDialog(
            targets, engine="z.exe", worker_factory=factory)
        self.addCleanup(dialog.deleteLater)
        return dialog, created

    def test_rows_are_listed_before_start(self):
        dialog, created = self._dialog(_targets("F:/a.zpaq", "F:/b.zpaq"))
        self.assertEqual(dialog.table.rowCount(), 2)
        self.assertEqual(dialog.table.item(0, COL_PATH).text(), "F:/a.zpaq")
        self.assertEqual(dialog.table.item(0, COL_CHECK).text(), "в очереди")
        self.assertEqual(dialog.table.item(0, COL_BACKUP).text(), "свежий")
        self.assertEqual(dialog.table.item(0, COL_PAR2).text(), "есть")
        self.assertTrue(dialog.table.item(0, COL_SIZE).text())
        self.assertEqual(created, [])

    def test_start_runs_worker_and_shows_progress(self):
        dialog, created = self._dialog(_targets("F:/a.zpaq", "F:/b.zpaq"))
        dialog.start()
        self.assertEqual(len(created), 1)
        self.assertTrue(created[0].started)
        self.assertIn("0", dialog.progress_label.text())

        created[0].finish([STATE_OK, STATE_FAIL])

        self.assertEqual(dialog.table.item(0, COL_CHECK).text(), "OK")
        self.assertEqual(dialog.table.item(1, COL_CHECK).text(), "Ошибка")
        self.assertIn("1", dialog.summary_label.text())
        self.assertTrue(dialog.export_btn.isEnabled())
        self.assertFalse(dialog.stop_btn.isEnabled())

    def test_stop_asks_worker_to_cancel(self):
        dialog, created = self._dialog(_targets("F:/a.zpaq"))
        dialog.start()
        dialog.stop_btn.click()
        self.assertTrue(created[0].cancelled)
        self.assertFalse(dialog.stop_btn.isEnabled())

    def test_export_writes_html_report(self):
        dialog, created = self._dialog(_targets("F:/a.zpaq", "F:/b.zpaq"))
        dialog.start()
        created[0].finish([STATE_OK, STATE_FAIL])
        out = self.tmp / "report.html"

        with mock.patch(
            "ui.catalog_check_dialog.QFileDialog.getSaveFileName",
            return_value=(str(out), ""),
        ):
            dialog.export_btn.click()

        text = out.read_text(encoding="utf-8")
        self.assertIn("F:/a.zpaq", text)
        self.assertIn('class="error"', text)
        self.assertIn("CRC mismatch", text)

    def test_missing_archive_is_marked(self):
        dialog, created = self._dialog(_targets("F:/gone.zpaq"))
        dialog.start()
        created[0].finish([STATE_MISSING])
        self.assertEqual(dialog.table.item(0, COL_CHECK).text(), "нет файла")

    def test_empty_catalog_shows_hint_and_does_not_start(self):
        dialog, created = self._dialog([])
        self.assertTrue(dialog.empty_label.isVisibleTo(dialog))
        dialog.start()
        self.assertEqual(created, [])
        self.assertEqual(dialog.table.rowCount(), 0)
        self.assertFalse(dialog.export_btn.isEnabled())


class TestMenu(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        i18n.set_language("ru", notify=False)

    def test_check_all_action_triggers_handler(self):
        host = _MenuHost()
        self.addCleanup(host.deleteLater)
        calls = []
        host._on_check_catalog_all = lambda: calls.append(True)
        host._create_actions()
        action = host.check_all_catalog_action
        self.assertTrue(action.isEnabled())
        self.assertEqual(action.text(), "Проверить всё…")
        action.trigger()
        self.assertEqual(calls, [True])


class _DialogHost(CatalogCheckMixin, QMainWindow):
    pass


class TestMixin(unittest.TestCase):
    def test_dialog_gets_targets_and_engine(self):
        host = _DialogHost()
        host.zpaq_bin = "zpaqfranz.exe"
        self.addCleanup(host.deleteLater)

        opened = []

        class _Dialog:
            def __init__(self, targets, engine="", parent=None, **kwargs):
                opened.append((list(targets), engine))

            def start(self):
                opened.append("started")

            def exec(self):
                return 0

        targets = _targets("F:/a.zpaq")
        with mock.patch(
            "ui.catalog_check_actions.collect_targets", return_value=targets
        ), mock.patch(
            "ui.catalog_check_actions.CatalogCheckDialog", _Dialog
        ):
            host._on_check_catalog_all()

        self.assertEqual(opened[0], (targets, "zpaqfranz.exe"))
        self.assertEqual(opened[1], "started")

    def test_empty_catalog_is_reported(self):
        host = _DialogHost()
        self.addCleanup(host.deleteLater)
        shown = []
        with mock.patch(
            "ui.catalog_check_actions.collect_targets", return_value=[]
        ), mock.patch(
            "ui.catalog_check_actions.QMessageBox.information",
            side_effect=lambda *a, **k: shown.append(a),
        ), mock.patch(
            "ui.catalog_check_actions.CatalogCheckDialog"
        ) as dialog:
            host._on_check_catalog_all()

        self.assertEqual(len(shown), 1)
        dialog.assert_not_called()


if __name__ == "__main__":
    unittest.main()
