                       

from __future__ import annotations

import unittest
from pathlib import Path
from unittest import mock

import main

ROOT = Path(__file__).resolve().parent.parent


class TestWindowsTaskbarIcon(unittest.TestCase):
    def test_app_user_model_id_is_set_before_qapplication(self):
        with mock.patch(
            "ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID"
        ) as set_id:
            main._set_app_user_model_id()
        set_id.assert_called_once_with("Rizpaq.App")

    def test_window_gets_icon_explicitly(self):
        window = mock.Mock()
        with mock.patch("PySide6.QtGui.QIcon") as qicon:
            main._apply_window_icon(window, str(ROOT / "app.ico"))
        qicon.assert_called_once_with(str(ROOT / "app.ico"))
        window.setWindowIcon.assert_called_once_with(qicon.return_value)

    def test_missing_icon_file_is_ignored(self):
        window = mock.Mock()
        with mock.patch("PySide6.QtGui.QIcon") as qicon:
            main._apply_window_icon(window, str(ROOT / "no_such_icon.ico"))
        qicon.assert_not_called()
        window.setWindowIcon.assert_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)
