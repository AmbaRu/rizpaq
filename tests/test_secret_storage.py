from __future__ import annotations

import base64
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core import archive_id as AID
from core import secret_store as SS


class TestArchiveId(unittest.TestCase):
    def test_stable_on_rename_and_copy(self):
        with tempfile.TemporaryDirectory() as tmp:
            first = Path(tmp) / "a.zpaq"
            second = Path(tmp) / "b.zpaq"
            first.write_bytes(b"header" + b"x" * 200000)
            second.write_bytes(first.read_bytes())
            self.assertEqual(AID.archive_id(first), AID.archive_id(second))

    def test_changes_when_header_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "a.zpaq"
            file.write_bytes(b"header" + b"x" * 200000)
            before = AID.archive_id(file)
            file.write_bytes(b"HEAder" + b"x" * 200000)
            self.assertNotEqual(before, AID.archive_id(file))

    def test_missing_file_returns_none(self):
        self.assertIsNone(AID.archive_id("Z:/no-such-file.zpaq"))


class TestSecretStore(unittest.TestCase):
    def test_roundtrip_and_no_plaintext(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "secrets.dat"
            data = SS._empty()
            data["archives"]["id:0123456789abcdef"] = "TopSecret"
            data["smtp_password"] = "SmtpSecret"
            SS.save(data, path)
            raw = path.read_bytes()
            self.assertTrue(raw.startswith(b"RZSD\x01"))
            self.assertNotIn(b"TopSecret", raw)
            loaded = SS.load(path)
            self.assertEqual(
                loaded["archives"]["id:0123456789abcdef"], "TopSecret")
            self.assertEqual(loaded["smtp_password"], "SmtpSecret")

    def test_get_set_archive_password(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "secrets.dat"
            SS.set_archive_password("id:abc", "secret", path)
            self.assertEqual(SS.get_archive_password("id:abc", path), "secret")
            SS.set_archive_password("id:abc", "", path)
            self.assertIsNone(SS.get_archive_password("id:abc", path))

    def test_get_set_secret(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "secrets.dat"
            SS.set_secret("telegram_token", "token-123", path)
            self.assertEqual(SS.get_secret("telegram_token", path), "token-123")

    def test_corrupt_file_is_quarantined(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "secrets.dat"
            path.write_bytes(b"RZSD\x01\x00\x00\x00\x00\x00\x00\x00garbage")
            self.assertEqual(SS.load(path), SS._empty())
            others = [p.name for p in Path(tmp).iterdir() if p.name != "secrets.dat"]
            self.assertTrue(any(".corrupt" in name for name in others))

    def test_migrate_legacy_base64(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            archive = tmp_path / "a.zpaq"
            archive.write_bytes(b"header" + b"x" * 200000)
            legacy = tmp_path / "archive_passwords.json"
            legacy.write_text(json.dumps({
                str(archive): base64.b64encode(b"LegacySecret").decode("ascii")
            }), encoding="utf-8")
            count = SS.migrate_legacy(legacy, tmp_path / "secrets.dat")
            self.assertEqual(count, 1)
            aid = f"id:{AID.archive_id(archive)}"
            self.assertEqual(
                SS.get_archive_password(aid, tmp_path / "secrets.dat"),
                "LegacySecret",
            )
            self.assertFalse(legacy.exists())
            self.assertTrue(any(
                ".migrated." in p.name for p in tmp_path.iterdir()))


if __name__ == "__main__":
    unittest.main()
