                       

from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class _Case(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="office_temp_")
        self.addCleanup(self._tmp.cleanup)
        self.dir = Path(self._tmp.name)


class TestMasks(unittest.TestCase):
    def test_adds_office_lock_mask_once(self):
        from ui.archive_create_dialog import with_office_temp_masks

        self.assertEqual(with_office_temp_masks(["*.tmp"]),
                         ["*~$*", "*.tmp"])
        self.assertEqual(with_office_temp_masks(["*~$*", "*.tmp"]),
                         ["*~$*", "*.tmp"])

    def test_can_disable_and_split_back(self):
        from ui.archive_create_dialog import (
            split_office_temp_masks,
            with_office_temp_masks,
        )

        self.assertEqual(with_office_temp_masks(["*.tmp"], False),
                         ["*.tmp"])
        masks, enabled = split_office_temp_masks(["*~$*", "*.tmp"])
        self.assertTrue(enabled)
        self.assertEqual(masks, ["*.tmp"])


@unittest.skipUnless(
    (ROOT / "zpaqfranz.exe").is_file(), "zpaqfranz.exe не найден"
)
class TestEngineExclusion(_Case):
    def test_office_lock_file_is_not_archived(self):
        (self.dir / "data").mkdir()
        (self.dir / "data" / "normal.docx").write_bytes(b"data")
        (self.dir / "data" / "~$normal.docx").write_bytes(b"lock")
        arc = self.dir / "test.zpaq"
        p = subprocess.run(
            [str(ROOT / "zpaqfranz.exe"), "a", str(arc),
             str(self.dir / "data"), "-not", "*~$*", "-nolfast"],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        self.assertIn(p.returncode, (0, 1), p.stdout + p.stderr)
        listing = subprocess.run(
            [str(ROOT / "zpaqfranz.exe"), "l", str(arc)],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        self.assertIn("normal.docx", listing.stdout)
        self.assertNotIn("~$normal.docx", listing.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
