from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PySide6.QtWidgets import QApplication, QDialog, QMainWindow  # noqa: E402

_APP = QApplication.instance() or QApplication([])

from core import disk_image, sftp_ops, surface_ops  # noqa: E402
from ui.i18n import set_language  # noqa: E402
from ui.menu_actions import MenuActionsMixin  # noqa: E402
from ui.tool_actions import ToolActionsMixin  # noqa: E402
from ui.tool_dialogs import DiskImageDialog, SftpDialog, SurfaceDialog  # noqa: E402

set_language("ru", str(ROOT / "locales"), notify=False)


class _FakeDialog:
    Accepted = QDialog.Accepted

    def __init__(self, *args, **kwargs):
        self.settings = {}

    def exec(self):
        return QDialog.Accepted

    def result_settings(self):
        return dict(self.settings)


class TestDiskImageDialog(unittest.TestCase):
    def test_create_settings(self):
        dlg = DiskImageDialog("create")
        self.addCleanup(dlg.deleteLater)
        dlg._source_combo.setCurrentText("d")
        dlg._archive_edit.setText("D:/img.zpaq")
        dlg._password_edit.setText("pw")
        self.assertEqual(
            dlg.result_settings(),
            {
                "mode": "create",
                "archive": "D:/img.zpaq",
                "password": "pw",
                "source": "D:",
            },
        )

    def test_create_rejects_path_as_source(self):
        dlg = DiskImageDialog("create")
        self.addCleanup(dlg.deleteLater)
        dlg._source_combo.setCurrentText("D:/Windows")
        dlg._archive_edit.setText("D:/img.zpaq")
        with self.assertRaises(disk_image.DiskImageError):
            dlg.result_settings()

    def test_export_settings(self):
        dlg = DiskImageDialog("export", archive="D:/c.zpaq")
        self.addCleanup(dlg.deleteLater)
        dlg._target_edit.setText("D:/out.vhdx")
        dlg._until_spin.setValue(2)
        dlg._raw_check.setChecked(True)
        dlg._ssd_check.setChecked(True)
        dlg._force_check.setChecked(True)
        s = dlg.result_settings()
        self.assertEqual(s["archive"], "D:/c.zpaq")
        self.assertEqual(s["target"], "D:/out.vhdx")
        self.assertEqual(s["until"], 2)
        self.assertTrue(s["raw"])
        self.assertTrue(s["ssd"])
        self.assertTrue(s["force"])

    def test_export_rejects_non_virtual_target(self):
        dlg = DiskImageDialog("export", archive="D:/c.zpaq")
        self.addCleanup(dlg.deleteLater)
        dlg._target_edit.setText("G:")
        with self.assertRaises(disk_image.DiskImageError):
            dlg.result_settings()


class TestSftpDialog(unittest.TestCase):
    def _filled(self):
        dlg = SftpDialog(local_file="D:/a.zpaq")
        self.addCleanup(dlg.deleteLater)
        dlg._host_edit.setText("example.com")
        dlg._port_spin.setValue(2222)
        dlg._user_edit.setText("user")
        dlg._password_edit.setText("pw")
        dlg._remote_edit.setText("/backup")
        return dlg

    def test_settings(self):
        dlg = self._filled()
        s = dlg.result_settings()
        self.assertEqual(s["host"], "example.com")
        self.assertEqual(s["port"], 2222)
        self.assertEqual(s["user"], "user")
        self.assertEqual(s["password"], "pw")
        self.assertEqual(s["local_file"], "D:/a.zpaq")
        self.assertEqual(s["remote_dir"], "/backup")
        self.assertTrue(s["verify"])

    def test_missing_fields_raise(self):
        dlg = SftpDialog()
        self.addCleanup(dlg.deleteLater)
        with self.assertRaises(sftp_ops.SftpError):
            dlg.result_settings()


class TestSurfaceDialog(unittest.TestCase):
    def test_settings(self):
        dlg = SurfaceDialog()
        self.addCleanup(dlg.deleteLater)
        dlg._target_combo.setCurrentText("d")
        self.assertEqual(dlg.result_settings(), {"target": "D:"})

    def test_bad_target_raises(self):
        dlg = SurfaceDialog()
        self.addCleanup(dlg.deleteLater)
        dlg._target_combo.setCurrentText("nonsense")
        with self.assertRaises(surface_ops.SurfaceError):
            dlg.result_settings()


class _ToolHost(ToolActionsMixin, QMainWindow):
    def __init__(self):
        super().__init__()
        self.zpaq_bin = "zpaq"
        self.zpaq_available = True
        self.calls = []

    def _run_tool_steps(self, steps, title):
        self.calls.append((steps, title))


class TestToolActions(unittest.TestCase):
    def _build_action(self, action, settings):
        host = _ToolHost()
        fake = _FakeDialog()
        fake.settings = settings
        with mock.patch(
            "ui.tool_actions.DiskImageDialog", return_value=fake
        ), mock.patch(
            "ui.tool_actions.SftpDialog", return_value=fake
        ), mock.patch(
            "ui.tool_actions.SurfaceDialog", return_value=fake
        ):
            if action == "create":
                host._on_create_disk_image()
            elif action == "whole":
                host._on_create_whole_pc()
            elif action == "export":
                host._on_export_disk_image()
            elif action == "sftp":
                host._on_sftp_upload()
            elif action == "surface":
                host._on_surface_test()
        return host.calls

    def test_create_image_command(self):
        calls = self._build_action(
            "create",
            {"archive": "D:/img.zpaq", "source": "C:", "password": None},
        )
        self.assertEqual(
            calls[0][0][0]["cmd"],
            ["zpaq", "a", "D:/img.zpaq", "C:", "-image"],
        )

    def test_export_image_command(self):
        calls = self._build_action(
            "export",
            {
                "archive": "D:/c.zpaq", "target": "D:/out.vhdx",
                "until": 3, "raw": False, "ssd": True, "force": False,
                "password": "pw",
            },
        )
        cmd = calls[0][0][0]["cmd"]
        self.assertEqual(cmd[:5], ["zpaq", "image", "D:/c.zpaq", "-to", "D:/out.vhdx"])
        self.assertIn("-until", cmd)
        self.assertIn("-ssd", cmd)
        self.assertEqual(cmd[-2:], ["-key", "pw"])

    def test_sftp_upload_includes_verify_step(self):
        calls = self._build_action(
            "sftp",
            {
                "local_file": "D:/a.zpaq", "host": "h", "port": 22,
                "user": "u", "password": "pw", "ssh_key": None,
                "remote_dir": "/backup", "bandwidth": None, "verify": True,
            },
        )
        steps = calls[0][0]
        self.assertEqual(len(steps), 2)
        self.assertEqual(steps[0]["cmd"][:5], ["zpaq", "sftp", "upload", "D:/a.zpaq", "/backup"])
        self.assertEqual(steps[1]["cmd"][:4], ["zpaq", "sftp", "verify", "D:/a.zpaq"])
        self.assertEqual(steps[1]["cmd"][4], "/backup/a.zpaq")

    def test_surface_command(self):
        calls = self._build_action("surface", {"target": "D:"})
        self.assertEqual(
            calls[0][0][0]["cmd"], ["zpaq", "f", "D:", "-test"]
        )

    def test_menu_contains_new_actions(self):
        class Host(MenuActionsMixin, QMainWindow):
            def __getattr__(self, name):
                return lambda *a, **k: None

        host = Host()
        host.latest_only_action = host.menuBar().addAction("latest")
        host._create_actions()

        def collect(menu):
            texts = []
            for act in menu.actions():
                sub = act.menu()
                if sub is not None:
                    texts.extend(collect(sub))
                texts.append(act.text())
            return texts

        texts = collect(host.menuBar())
        self.assertIn("Образы дисков", texts)
        self.assertIn("Загрузить архив на SFTP...", texts)
        self.assertIn("Тест поверхности диска/флешки...", texts)


if __name__ == "__main__":
    unittest.main()
