                       

from __future__ import annotations

import unittest
from pathlib import Path
from unittest import mock

import main

ROOT = Path(__file__).resolve().parent.parent


class TestWindowsTaskbarIcon(unittest.TestCase):
    def test_app_user_model_id_is_set_before_qapplication(self):
        src = (ROOT / "main.py").read_text(encoding="utf-8")
        id_call = src.index("SetCurrentProcessExplicitAppUserModelID(")
        app_call = src.index("app = QApplication(")
        bootstrap_call = src.index("_set_app_user_model_id()", id_call)
        self.assertLess(id_call, bootstrap_call)
        self.assertLess(bootstrap_call, app_call)
        self.assertIn('"Rizpaq.App"', src[id_call:id_call + 120])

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
