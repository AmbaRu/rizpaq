from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core import updater  # noqa: E402


class UpdateScriptRunnerTests(unittest.TestCase):
    def test_script_copies_top_level_release_files(self):
        script = updater.build_update_script(
            "C:/tmp/rizpaq-update.zip", "C:/app", 1234, "C:/tmp"
        )
        self.assertIn("Get-ChildItem -LiteralPath $srcRoot -File", script)
        self.assertIn("Copy-Item -LiteralPath $f.FullName", script)
        self.assertIn("Join-Path $install $f.Name", script)
        self.assertIn("$appExeName", script)

    def test_script_still_copies_internal_folder(self):
        script = updater.build_update_script(
            "C:/tmp/rizpaq-update.zip", "C:/app", 1234, "C:/tmp"
        )
        self.assertIn("Copy-Item -LiteralPath $srcInternal", script)


if __name__ == "__main__":
    unittest.main()
