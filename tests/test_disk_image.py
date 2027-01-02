from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core import disk_image


class TestDiskImageCommands(unittest.TestCase):
    def test_create_image_basic(self):
        cmd = disk_image.build_create_image_cmd(
            "zpaq", "D:/c.zpaq", "c"
        )
        self.assertEqual(cmd, ["zpaq", "a", "D:/c.zpaq", "C:", "-image"])

    def test_create_image_with_password(self):
        cmd = disk_image.build_create_image_cmd(
            "zpaq", "D:/c.zpaq", "C:", password="secret"
        )
        self.assertEqual(cmd[-2:], ["-key", "secret"])
        self.assertIn("-image", cmd)

    def test_create_image_rejects_path_as_source(self):
        with self.assertRaises(disk_image.DiskImageError):
            disk_image.build_create_image_cmd(
                "zpaq", "D:/c.zpaq", "C:/Windows"
            )

    def test_create_whole_pc(self):
        cmd = disk_image.build_create_whole_pc_cmd(
            "zpaq", "D:/pc.zpaq", password="pw",
            all_partitions=True, exclude=["d:"],
        )
        self.assertEqual(cmd[:3], ["zpaq", "ac", "D:/pc.zpaq"])
        self.assertIn("-all", cmd)
        self.assertEqual(cmd[cmd.index("-not") + 1], "D:")
        self.assertEqual(cmd[-2:], ["-key", "pw"])

    def test_export_image_options(self):
        cmd = disk_image.build_export_image_cmd(
            "zpaq", "D:/c.zpaq", "D:/out.vhdx",
            until=3, raw=True, ssd=True, force=True,
        )
        self.assertEqual(cmd[:5], ["zpaq", "image", "D:/c.zpaq", "-to", "D:/out.vhdx"])
        self.assertEqual(cmd[cmd.index("-until") + 1], "3")
        for flag in ("-raw", "-ssd", "-force"):
            self.assertIn(flag, cmd)

    def test_export_whole_pc_uses_xc(self):
        cmd = disk_image.build_export_image_cmd(
            "zpaq", "D:/pc.zpaq", "D:/out.vmdk", whole=True,
        )
        self.assertEqual(cmd[:2], ["zpaq", "xc"])
        self.assertIn("-to", cmd)

    def test_export_target_must_be_virtual_disk(self):
        for bad in ("G:", "D:/folder", "D:/out.exe", ""):
            with self.subTest(target=bad):
                with self.assertRaises(disk_image.DiskImageError):
                    disk_image.build_export_image_cmd(
                        "zpaq", "D:/c.zpaq", bad
                    )

    def test_plan_whole_pc(self):
        self.assertEqual(
            disk_image.build_plan_whole_pc_cmd("zpaq", "D:/pc.zpaq"),
            ["zpaq", "xc", "D:/pc.zpaq"],
        )

    def test_normalize_drive_letter(self):
        self.assertEqual(disk_image.normalize_drive("c"), "C:")
        self.assertEqual(disk_image.normalize_drive(" D: "), "D:")


if __name__ == "__main__":
    unittest.main()
