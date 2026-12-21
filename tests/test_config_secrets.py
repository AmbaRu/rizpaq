from __future__ import annotations

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core import config, secret_store


class TestConfigSecrets(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="rizpaq_cfg_secret_"))
        self.addCleanup(shutil.rmtree, self.dir, ignore_errors=True)
        self.cfg = self.dir / "zpaq_gui.json"
        self.sec = self.dir / "secrets.dat"
        self.cfg.write_text("{}\n", encoding="utf-8")
        self._old_cfg = config.default_path
        self._old_sec = secret_store.default_path
        config.default_path = lambda: self.cfg
        secret_store.default_path = lambda: self.sec
        self.addCleanup(setattr, config, "default_path", self._old_cfg)
        self.addCleanup(setattr, secret_store, "default_path", self._old_sec)

    def test_save_does_not_write_secrets_to_json(self):
        settings = config.Settings()
        settings.mail_smtp_password = "SmtpSecret"
        settings.notify_telegram_token = "TokenSecret"
        config.save(settings)
        raw = self.cfg.read_text(encoding="utf-8")
        self.assertNotIn("SmtpSecret", raw)
        self.assertNotIn("TokenSecret", raw)
        self.assertEqual(secret_store.get_secret("smtp_password"), "SmtpSecret")
        self.assertEqual(
            secret_store.get_secret("telegram_token"), "TokenSecret")

    def test_load_reads_secrets_from_store(self):
        secret_store.set_secret("smtp_password", "SmtpSecret")
        secret_store.set_secret("telegram_token", "TokenSecret")
        loaded = config.load()
        self.assertEqual(loaded.mail_smtp_password, "SmtpSecret")
        self.assertEqual(loaded.notify_telegram_token, "TokenSecret")

    def test_migrate_removes_plaintext_keys(self):
        self.cfg.write_text(json.dumps({
            "mail_smtp_password": "SmtpSecret",
            "notify_telegram_token": "TokenSecret",
            "language": "ru",
        }), encoding="utf-8")
        config.migrate_secrets()
        data = json.loads(self.cfg.read_text(encoding="utf-8"))
        self.assertNotIn("mail_smtp_password", data)
        self.assertNotIn("notify_telegram_token", data)
        self.assertEqual(data["language"], "ru")
        self.assertEqual(secret_store.get_secret("smtp_password"), "SmtpSecret")
        self.assertEqual(
            secret_store.get_secret("telegram_token"), "TokenSecret")


if __name__ == "__main__":
    unittest.main()
