from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.headless import _build_create_cmd, _build_test_cmd


class TestJobFlagsInCommands(unittest.TestCase):
    def test_create_command_gets_threads_and_verbose_before_key(self):
        cmd = _build_create_cmd(
            "zpaq",
            {"threads": "4", "task_log_mode": "full"},
            ["D:/src"],
            "D:/a.zpaq",
            "pw",
        )
        self.assertIn("-t4", cmd)
        self.assertIn("-verbose", cmd)
        self.assertEqual(cmd[-2:], ["-key", "pw"])
        self.assertLess(cmd.index("-t4"), cmd.index("-key"))
        self.assertLess(cmd.index("-verbose"), cmd.index("-key"))

    def test_create_command_without_options_is_unchanged(self):
        cmd = _build_create_cmd("zpaq", {}, ["D:/src"], "D:/a.zpaq", "pw")
        self.assertFalse(any(a.startswith("-t") for a in cmd))
        self.assertNotIn("-verbose", cmd)
        self.assertEqual(cmd[-2:], ["-key", "pw"])

    def test_test_command_gets_threads(self):
        cmd = _build_test_cmd(
            "zpaq", "D:/a.zpaq", "pw", "full",
            settings={"threads": 2, "task_log_mode": "short"},
        )
        self.assertIn("-t2", cmd)
        self.assertNotIn("-verbose", cmd)
        self.assertEqual(cmd[-2:], ["-key", "pw"])
