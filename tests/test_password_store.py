from __future__ import annotations

import base64
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core import config, password_store as ps, recovery, secret_store


class StoreTestBase(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="rizpaq_pw_"))
        self.addCleanup(shutil.rmtree, self.dir, ignore_errors=True)
        self.secrets = self.dir / "secrets.dat"
        self.legacy = self.dir / "archive_passwords.json"
        self.reports = []

        def spy(message, name="password_store.log"):
            self.reports.append(str(message))

        self._old_log = ps.write_error_log
        ps.write_error_log = spy
        self.addCleanup(setattr, ps, "write_error_log", self._old_log)
        self._old_secrets = ps._secrets_path
        self._old_store = ps._store_path
        ps._secrets_path = lambda: self.secrets
        ps._store_path = lambda: self.legacy
        self.addCleanup(setattr, ps, "_secrets_path", self._old_secrets)
        self.addCleanup(setattr, ps, "_store_path", self._old_store)


class TestBasics(StoreTestBase):
    def test_set_then_get(self):
        ps.set_password("C:\\a\\arc.zpaq", "секрет")
        self.assertEqual(ps.get_password("C:\\a\\arc.zpaq"), "секрет")

    def test_key_is_normalised(self):
        ps.set_password("C:\\Docs\\Arc.ZPAQ", "секрет")
        self.assertEqual(ps.get_password("c:\\docs\\arc.zpaq"), "секрет")

    def test_missing_returns_none(self):
        self.assertIsNone(ps.get_password("C:\\нет\\такого.zpaq"))

    def test_rewrite_keeps_other_archives(self):
        ps.set_password("C:\\a.zpaq", "первый")
        ps.set_password("C:\\b.zpaq", "второй")
        ps.set_password("C:\\a.zpaq", "изменённый")
        self.assertEqual(ps.get_password("C:\\a.zpaq"), "изменённый")
        self.assertEqual(ps.get_password("C:\\b.zpaq"), "второй")

    def test_removal(self):
        ps.set_password("C:\\a.zpaq", "секрет")
        ps.set_password("C:\\a.zpaq", None)
        self.assertIsNone(ps.get_password("C:\\a.zpaq"))

    def test_password_not_stored_in_clear(self):
        ps.set_password("C:\\a.zpaq", "оченьсекретныйпароль")
        raw = self.secrets.read_bytes()
        self.assertNotIn("оченьсекретныйпароль".encode("utf-8"), raw)

    def test_survives_reload(self):
        ps.set_password("C:\\a.zpaq", "секрет")
        self.assertEqual(secret_store.get_archive_password(
            ps._key_for("C:\\a.zpaq"), self.secrets), "секрет")

    def test_archive_id_used_when_file_exists(self):
        archive = self.dir / "real.zpaq"
        archive.write_bytes(b"header" + b"x" * 100000)
        ps.set_password(str(archive), "секрет")
        key = ps._key_for(str(archive))
        self.assertTrue(key.startswith("id:"))
        self.assertEqual(secret_store.get_archive_password(key, self.secrets),
                         "секрет")


class TestMigration(StoreTestBase):
    def test_legacy_base64_is_migrated(self):
        archive = self.dir / "real.zpaq"
        archive.write_bytes(b"header" + b"x" * 100000)
        self.legacy.write_text(json.dumps({
            str(archive): base64.b64encode(b"LegacySecret").decode("ascii")
        }), encoding="utf-8")
        self.assertEqual(ps.get_password(str(archive)), "LegacySecret")
        self.assertFalse(self.legacy.exists())
        self.assertEqual(ps.get_password(str(archive)), "LegacySecret")

    def test_recovery_passphrase_works_without_cache(self):
        archive = self.dir / "a.zpaq"
        archive.write_bytes(b"header" + b"x" * 100000)
        recovery.create(archive, "RecoveredSecret", "motionless tree",
                        path=recovery.default_path(archive))
        self.assertEqual(
            ps.get_password(str(archive), passphrase="motionless tree"),
            "RecoveredSecret",
        )
        self.assertIsNone(secret_store.get_archive_password(
            ps._key_for(str(archive)), self.secrets))

    def test_recovery_can_be_cached(self):
        archive = self.dir / "b.zpaq"
        archive.write_bytes(b"header" + b"y" * 100000)
        recovery.create(archive, "CachedSecret", "phrase",
                        path=recovery.default_path(archive))
        self.assertEqual(
            ps.get_password(str(archive), passphrase="phrase", cache=True),
            "CachedSecret",
        )
        self.assertEqual(secret_store.get_archive_password(
            ps._key_for(str(archive)), self.secrets), "CachedSecret")

    def test_corrupt_legacy_does_not_break(self):
        self.legacy.write_text("{not json", encoding="utf-8")
        self.assertIsNone(ps.get_password("C:\\a.zpaq"))
        self.assertTrue(self.reports)


if __name__ == "__main__":
    unittest.main()
