from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core import surface_ops


class TestSurfaceCommands(unittest.TestCase):
    def test_build_command_for_drive_letter(self):
        self.assertEqual(
            surface_ops.build_surface_cmd("zpaq", "c"),
            ["zpaq", "f", "C:", "-test"],
        )

    def test_build_command_for_disk_number(self):
        self.assertEqual(
            surface_ops.build_surface_cmd("zpaq", "1"),
            ["zpaq", "f", "1", "-test"],
        )

    def test_rejects_paths_and_empty(self):
        for bad in ("C:/Windows", "\\\\server\\share", "", "abc"):
            with self.subTest(target=bad):
                with self.assertRaises(surface_ops.SurfaceError):
                    surface_ops.build_surface_cmd("zpaq", bad)


if __name__ == "__main__":
    unittest.main()
