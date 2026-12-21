from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core import recovery


class TestRecovery(unittest.TestCase):
    def test_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.zpaq.rzpr"
            recovery.create("a.zpaq", "ArchiveSecret", "correct horse battery",
                            "abc123", path=path)
            data = recovery.read(path, "correct horse battery")
            self.assertEqual(data["password"], "ArchiveSecret")
            self.assertEqual(data["archive_id"], "abc123")
            self.assertTrue(data["created_utc"].endswith("Z"))

    def test_wrong_passphrase(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.zpaq.rzpr"
            recovery.create("a.zpaq", "secret", "phrase", path=path)
            with self.assertRaises(recovery.RecoveryError):
                recovery.read(path, "wrong phrase")

    def test_tampered_header(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.zpaq.rzpr"
            recovery.create("a.zpaq", "secret", "phrase", path=path)
            raw = bytearray(path.read_bytes())
            raw[8] ^= 0xFF
            path.write_bytes(bytes(raw))
            with self.assertRaises(recovery.RecoveryError):
                recovery.read(path, "phrase")

    def test_default_path_next_to_archive(self):
        self.assertEqual(
            recovery.default_path("D:/backups/a.zpaq"),
            Path("D:/backups/a.zpaq.rzpr"),
        )


if __name__ == "__main__":
    unittest.main()
