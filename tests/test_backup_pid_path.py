from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.paths import backup_pid_path


class TestBackupPidPath(unittest.TestCase):
    def test_base_archive(self):
        got = backup_pid_path(r"D:\arc\kdn.zpaq")
        self.assertEqual(Path(got).name, "kdn_00000000.pid")

    def test_any_part_uses_the_same_pid(self):
        got = backup_pid_path(r"D:\arc\kdn_00000002.zpaq")
        self.assertEqual(Path(got).name, "kdn_00000000.pid")

    def test_mask_uses_the_same_pid(self):
        got = backup_pid_path(r"D:\arc\kdn_????????.zpaq")
        self.assertEqual(Path(got).name, "kdn_00000000.pid")


if __name__ == "__main__":
    unittest.main(verbosity=2)
