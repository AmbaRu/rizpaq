from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.headless import _build_create_cmd


def _settings(**extra):
    data = {
        "level": ["-m2"],
        "hash": "",
        "comment": "",
        "only_masks": [],
        "not_masks": [],
    }
    data.update(extra)
    return data


class OneDriveSwitchTest(unittest.TestCase):
    def test_headless_uses_onedrive_switch(self):
        cmd = _build_create_cmd(
            zpaq_bin="zpaqfranz",
            settings=_settings(noonedrive=True),
            srcs=["D:/docs"],
            dest="D:/backup.zpaq",
            password=None,
        )
        self.assertIn(
            "-onedrive", cmd,
            "headless должен передавать существующий ключ -onedrive "
            "(do NOT add OneDrive placeholders)",
        )
        self.assertNotIn(
            "-noonedrive", cmd,
            "-noonedrive не существует в zpaqfranz: движок игнорирует его "
            "с предупреждением, плейсхолдеры попадают в архив",
        )

    def test_headless_skips_onedrive_when_unchecked(self):
        cmd = _build_create_cmd(
            zpaq_bin="zpaqfranz",
            settings=_settings(),
            srcs=["D:/docs"],
            dest="D:/backup.zpaq",
            password=None,
        )
        self.assertNotIn("-onedrive", cmd)
        self.assertNotIn("-noonedrive", cmd)

    def test_gui_uses_onedrive_switch(self):
        src = (ROOT / "ui" / "archive_actions.py").read_text(encoding="utf-8")
        self.assertIn('cmd.append("-onedrive")', src)
        self.assertNotIn('"-noonedrive"', src)


if __name__ == "__main__":
    unittest.main()
