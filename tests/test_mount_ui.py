                       

from __future__ import annotations

import os
import sys
import tempfile
import unittest
import warnings
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PySide6.QtWidgets import QApplication, QMainWindow              

_APP = QApplication.instance() or QApplication(sys.argv)

from core import mount as M              
from ui import i18n              
from ui.menu_actions import MenuActionsMixin              
from ui.mount_actions import MountActionsMixin              
from ui.mount_dialog import MountDialog              

i18n.set_language("ru", notify=False)


class TestDialog(unittest.TestCase):
    def _dialog(self):
        dlg = MountDialog(archive=r"C:\Backups\docs.zpaq")
        self.addCleanup(dlg.deleteLater)
        return dlg

    def test_defaults(self):
        dlg = self._dialog()
        self.assertEqual(dlg.result_settings()["profile"], M.PROFILE_NETWORK)
        self.assertTrue(dlg.result_settings()["unmount_on_exit"])
        self.assertTrue(dlg._folder_rb.isChecked())
        self.assertEqual(dlg.result_settings()["mode"], "latest")

    def test_result_settings_from_widgets(self):
        dlg = self._dialog()
        dlg._profile_combo.setCurrentIndex(2)
        dlg._unmount_cb.setChecked(False)
        dlg._mode_combo.setCurrentIndex(1)
        dlg._password_edit.setText("secret")
        result = dlg.result_settings()
        self.assertEqual(result["profile"], M.PROFILE_NTFS)
        self.assertFalse(result["unmount_on_exit"])
        self.assertEqual(result["mode"], "all")
        self.assertEqual(result["password"], "secret")

    def test_suggested_point_does_not_exist(self):
        dlg = self._dialog()
        point = Path(dlg._point_edit.text())
        self.assertFalse(point.exists())
        self.assertIn("docs", point.name)

    def test_folder_plus_network_profile_shows_hint(self):
        dlg = self._dialog()
        self.assertTrue(dlg._folder_rb.isChecked())
        self.assertEqual(
            dlg.result_settings()["profile"], M.PROFILE_NETWORK
        )
        self.assertTrue(dlg._profile_warning.text())

    def test_letter_is_disabled_without_admin(self):
        with mock.patch.object(M, "is_admin", return_value=False):
            dlg = self._dialog()
        self.assertFalse(dlg._letter_rb.isEnabled())
        self.assertTrue(dlg._letter_rb.toolTip())
        self.assertTrue(dlg._folder_rb.isChecked())

    def test_letter_is_enabled_for_admin(self):
        with mock.patch.object(M, "is_admin", return_value=True):
            dlg = self._dialog()
        self.assertTrue(dlg._letter_rb.isEnabled())

    def test_until_mode_requires_value(self):
        from PySide6.QtWidgets import QDialog, QMessageBox

        dlg = self._dialog()
        dlg._mode_combo.setCurrentIndex(2)         
        dlg._until_edit.setText("")
        with mock.patch.object(QMessageBox, "warning") as warning:
            dlg._validate_and_accept()
        self.assertEqual(dlg.result(), QDialog.Rejected)
        warning.assert_called_once()


class TestMenu(unittest.TestCase):
    def test_mount_actions_exist(self):
        class Host(MenuActionsMixin, QMainWindow):
            def __getattr__(self, name):
                return lambda *a, **k: None

        host = Host()
        host.latest_only_action = host.menuBar().addAction("latest")
        host._create_actions()
        archive_menu = None
        for act in host.menuBar().actions():
            if act.menu() and act.text() == i18n.tr("menu.archive"):
                archive_menu = act.menu()
                break
        self.assertIsNotNone(archive_menu)
        mount_menu = None
        for act in archive_menu.actions():
            if act.menu() and act.text() == i18n.tr("menu.mount"):
                mount_menu = act.menu()
                break
        self.assertIsNotNone(mount_menu)
        texts = [a.text() for a in mount_menu.actions()]
        self.assertIn(i18n.tr("menu.mount.all"), texts)
        self.assertIn(i18n.tr("menu.mount.unmount"), texts)
        host.deleteLater()


class TestActions(unittest.TestCase):
    class Host(MountActionsMixin):
        def __init__(self):
            self.archive_path = r"C:\a.zpaq"
            self.zpaq_bin = "zpaq"
            self._workers = []
            self._status = []
            self._cleanup_worker = lambda w: None

        def statusBar(self):
            return mock.MagicMock(showMessage=self._status.append)

    def _dialog(self, **overrides):
        settings = {
            "archive": r"C:\a.zpaq", "mountpoint": r"C:\mnt",
            "mode": "latest", "until": "", "range": "",
            "profile": M.PROFILE_NETWORK, "password": "",
            "unmount_on_exit": True,
        }
        settings.update(overrides)
        dlg = mock.MagicMock()
        dlg.exec.return_value = 1
        dlg.result_settings.return_value = settings
        return dlg

    def test_preflight_passes_when_environment_is_ready(self):
        host = self.Host()
        with mock.patch.object(M, "winfsp_ok", return_value=True), \
             mock.patch.object(M, "engine_supports_mount", return_value=True):
            self.assertTrue(host._mount_preflight("zpaq"))

    def test_missing_winfsp_still_opens_dialog_for_install_button(self):
        from ui import mount_actions as A

        host = self.Host()
        dlg = mock.MagicMock()
        dlg.exec.return_value = 0
        with mock.patch.object(M, "winfsp_ok", return_value=False), \
             mock.patch.object(M, "engine_supports_mount", return_value=True), \
             mock.patch.object(A, "MountDialog", return_value=dlg) as dialog_cls:
            host._on_mount_archive()
        dialog_cls.assert_called_once()

    def test_mount_uses_network_profile_and_registers(self):
        from ui import mount_actions as A

        host = self.Host()
        with mock.patch.object(A, "MountDialog", return_value=self._dialog()), \
             mock.patch.object(A, "MountWorker") as worker_cls, \
             mock.patch.object(host, "_mount_preflight", return_value=True), \
             mock.patch.object(M, "add_mount") as add, \
             mock.patch.object(M, "engine_supports_mount", return_value=True):
            worker_cls.return_value.mounted.connect.side_effect = (
                lambda slot: slot(4242, 777)
            )
            host._on_mount_archive()
        cmd = worker_cls.call_args.args[0]
                                                                         
        self.assertNotIn("-fuseopt", cmd)
        self.assertNotIn("-test", cmd)
        self.assertFalse(worker_cls.call_args.kwargs.get("detached"))
        entry = add.call_args.args[0]
        self.assertEqual(entry["mountpoint"], r"C:\mnt")
        self.assertEqual(entry["created"], 777)

    def test_unchecked_on_exit_runs_detached(self):
        from ui import mount_actions as A

        host = self.Host()
        dlg = self._dialog(unmount_on_exit=False)
        with mock.patch.object(A, "MountDialog", return_value=dlg), \
             mock.patch.object(A, "MountWorker") as worker_cls, \
             mock.patch.object(host, "_mount_preflight", return_value=True), \
             mock.patch.object(M, "add_mount"), \
             mock.patch.object(M, "engine_supports_mount", return_value=True):
            host._on_mount_archive()
        self.assertTrue(worker_cls.call_args.kwargs.get("detached"))

    def test_mount_test_appends_flag(self):
        from ui import mount_actions as A

        host = self.Host()
        with mock.patch.object(A, "MountWorker") as worker_cls, \
             mock.patch.object(host, "_mount_preflight", return_value=True), \
             mock.patch.object(M, "engine_supports_mount", return_value=True):
            host._on_mount_test()
        cmd = worker_cls.call_args.args[0]
        self.assertIn("-test", cmd)
        self.assertTrue(worker_cls.call_args.kwargs.get("test_only"))

    def test_unmount_on_exit_only_flagged(self):
        host = self.Host()
        mounts = [
            {"pid": 1, "archive": r"C:\a.zpaq", "mountpoint": r"C:\m1",
             "unmount_on_exit": True},
            {"pid": 2, "archive": r"C:\b.zpaq", "mountpoint": r"C:\m2",
             "unmount_on_exit": False},
        ]
        with mock.patch.object(M, "prune_mounts", return_value=mounts), \
             mock.patch.object(M, "terminate_mount", return_value=True) as term, \
             mock.patch.object(M, "remove_mount"):
            host._unmount_on_exit()
        term.assert_called_once_with(1, r"C:\a.zpaq", r"C:\m1", 0)


class TestMountWorker(unittest.TestCase):
    def test_quick_failure_is_reported(self):
        from workers.mount_worker import MountWorker

        proc = mock.MagicMock()
        proc.pid = 123
        worker = MountWorker(["zpaq", "mount", "a", "b"])
        errors = []
        worker.failed.connect(errors.append)
        with mock.patch.object(M, "start_mount", return_value=proc), \
             mock.patch.object(
                 M, "wait_mount_started", return_value=(False, "mount failed")
             ):
            worker.run()
        self.assertEqual(errors, ["mount failed"])
        self.assertEqual(worker.pid, 123)

    def test_large_filetime_survives_signal(self):
        """FILETIME не влезает в 32-битный Qt int."""
        from workers.mount_worker import MountWorker

        worker = MountWorker(["zpaq", "mount", "a", "b"])
        got = []
        worker.mounted.connect(lambda pid, created: got.append((pid, created)))
        created = 134412083066198058
        with warnings.catch_warnings():
            warnings.simplefilter("error", RuntimeWarning)
            worker.mounted.emit(123, created)
        self.assertEqual(got, [(123, created)])

    def test_successful_start_reports_pid(self):
        from workers.mount_worker import MountWorker

        proc = mock.MagicMock()
        proc.pid = 777
        worker = MountWorker(["zpaq", "mount", "a", "b"])
        pids = []
        worker.mounted.connect(lambda pid, created: pids.append((pid, created)))
        with mock.patch.object(M, "start_mount", return_value=proc), \
             mock.patch.object(M, "process_created", return_value=12345), \
             mock.patch.object(
                 M, "wait_mount_started", return_value=(True, "")
             ):
            worker.run()
        self.assertEqual(pids, [(777, 12345)])
        self.assertEqual(worker.created, 12345)

    def test_test_only_returns_engine_output(self):
        from workers.mount_worker import MountWorker

        proc = mock.MagicMock()
        proc.pid = 9
        proc.wait.return_value = 0
        out = []
        with tempfile.TemporaryDirectory(prefix="mount_out_") as d:
            log = Path(d) / "mount.log"
            log.write_text("Mount test: OK\n", encoding="utf-8")
            with mock.patch.object(M, "start_mount", return_value=proc), \
                 mock.patch.object(M, "mount_log_path", return_value=log):
                worker = MountWorker(
                    ["zpaq", "mount", "a", "b", "-test"], test_only=True
                )
                worker.output.connect(out.append)
                worker.run()
        self.assertTrue(any("Mount test: OK" in text for text in out))


class TestWinFspWorker(unittest.TestCase):
    def test_download_emits_path(self):
        from workers.winfsp_worker import WinFspDownloadWorker

        worker = WinFspDownloadWorker()
        paths = []
        worker.done.connect(paths.append)
        with mock.patch.object(M, "winfsp_cache_dir", return_value=Path(".")), \
             mock.patch.object(
                 M, "download_winfsp", return_value=Path(r"C:\x\w.msi")
             ):
            worker.run()
        self.assertEqual(paths, [r"C:\x\w.msi"])

    def test_download_failure_is_reported(self):
        from workers.winfsp_worker import WinFspDownloadWorker

        worker = WinFspDownloadWorker()
        errors = []
        worker.failed.connect(errors.append)
        with mock.patch.object(M, "winfsp_cache_dir", return_value=Path(".")), \
             mock.patch.object(
                 M, "download_winfsp", side_effect=ValueError("bad sha")
             ):
            worker.run()
        self.assertEqual(errors, ["bad sha"])


class TestInstallAction(unittest.TestCase):
    def test_install_starts_download_worker(self):
        from PySide6.QtWidgets import QMessageBox

        from ui import mount_actions as A

        host = TestActions.Host()
        with mock.patch.object(
                 QMessageBox, "question", return_value=QMessageBox.Yes
             ), \
             mock.patch.object(A, "WinFspDownloadWorker") as worker_cls:
            host._on_install_winfsp()
        self.assertEqual(len(host._workers), 1)
        worker_cls.return_value.start.assert_called_once()


if __name__ == "__main__":
    unittest.main(verbosity=2)
