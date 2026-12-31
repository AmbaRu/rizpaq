from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core import tasks as T
from core import zpaq_cli as ZC


class TestSecretFlagMasking(unittest.TestCase):
    def test_all_secret_value_flags_are_masked(self):
        flags = ("-key", "-key2", "-franzen", "-franzen2",
                 "-mailpassword", "-password")
        for flag in flags:
            with self.subTest(flag=flag):
                cmd = ["zpaqfranz", "a", "a.zpaq", flag, "TopSecret"]
                masked = ZC.mask_secrets(cmd)
                self.assertEqual(masked[-1], "***")
                self.assertNotIn("TopSecret", " ".join(masked))
                self.assertIn(flag, masked)

    def test_key2_is_in_secret_flags(self):
        self.assertIn("-key2", ZC._PASSWORD_VALUE_FLAGS)


class TestJobSecretFields(unittest.TestCase):
    def test_persisted_and_runtime_fields_are_disjoint(self):
        self.assertIn("new_password", T.RUNTIME_JOB_FIELDS)
        self.assertNotIn("new_password", T.PERSISTED_JOB_FIELDS)
        self.assertTrue(
            set(T.PERSISTED_JOB_FIELDS).isdisjoint(T.RUNTIME_JOB_FIELDS)
        )

    def test_new_password_is_not_written_to_container(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "tasks.rzp"
            container = T.empty_container()
            work = T.add_work(container, "W", ["D:/src"], "D:/a.zpaq")
            T.add_job(container, work["id"], {
                "title": "Пароль",
                "action": T.ACTION_PASSWORD,
                "new_password": "TopSecretNew",
            })
            T.save_container(path, container)
            raw = path.read_text(encoding="utf-8")
            self.assertNotIn("TopSecretNew", raw)
            loaded = T.load_container(path)
            job = next(iter(T.iter_jobs(loaded)))[1]
            self.assertIsNone(job.get("new_password"))

    def test_update_job_does_not_persist_new_password(self):
        container = T.empty_container()
        work = T.add_work(container, "W", ["D:/src"], "D:/a.zpaq")
        job = T.add_job(container, work["id"], {
            "title": "Пароль", "action": T.ACTION_PASSWORD,
        })
        T.update_job(container, job["id"], new_password="TopSecretNew")
        self.assertNotIn("new_password", job)

    def test_work_password_moves_to_secret_store(self):
        from core import password_store, secret_store
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "tasks.rzp"
            secrets = Path(tmp) / "secrets.dat"
            container = T.empty_container()
            with mock.patch.object(secret_store, "default_path",
                                   return_value=secrets):
                work = T.add_work(container, "W", ["D:/src"], "D:/a.zpaq",
                                  password="ArchiveSecret")
                T.save_container(path, container)
                self.assertEqual(
                    password_store.get_password("D:/a.zpaq"), "ArchiveSecret")
            raw = path.read_text(encoding="utf-8")
            self.assertNotIn("ArchiveSecret", raw)
            self.assertNotIn("password_b64", work)


class TestWorkPasswordPresence(unittest.TestCase):
    """Индикатор «пароль задан» должен смотреть в secrets.dat, а не в
    устаревшее поле password_b64 (после перехода на хранилище оно пустое)."""

    def test_secret_store_and_legacy_are_seen(self):
        import base64
        import json

        from core import password_store, secret_store
        from core.archive_id import legacy_key

        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            secrets = tmp / "secrets.dat"
            legacy = tmp / "archive_passwords.json"
            with mock.patch.object(
                secret_store, "default_path", return_value=secrets
            ), mock.patch.object(
                password_store, "_store_path", return_value=legacy
            ):
                self.assertFalse(password_store.has_password("D:/none.zpaq"))

                password_store.set_password("D:/one.zpaq", "pw-one")
                self.assertTrue(password_store.has_password("D:/one.zpaq"))
                self.assertFalse(password_store.has_password("D:/two.zpaq"))

                encoded = base64.b64encode(b"pw-two").decode("ascii")
                legacy.write_text(
                    json.dumps({legacy_key("D:/two.zpaq"): encoded}),
                    encoding="utf-8",
                )
                self.assertTrue(password_store.has_password("D:/two.zpaq"))

                # Проверка только читает: миграции в хранилище быть не должно.
                archives = secret_store.load(secrets).get("archives") or {}
                self.assertNotIn(
                    "path:" + legacy_key("D:/two.zpaq"), archives
                )

    def test_cache_follows_store_changes(self):
        from core import password_store, secret_store

        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            secrets = tmp / "secrets.dat"
            with mock.patch.object(
                secret_store, "default_path", return_value=secrets
            ), mock.patch.object(
                password_store, "_store_path",
                return_value=tmp / "archive_passwords.json",
            ):
                self.assertFalse(password_store.has_password("D:/x.zpaq"))
                password_store.set_password("D:/x.zpaq", "pw")
                self.assertTrue(password_store.has_password("D:/x.zpaq"))
                password_store.set_password("D:/x.zpaq", None)
                self.assertFalse(password_store.has_password("D:/x.zpaq"))


if __name__ == "__main__":
    unittest.main()
