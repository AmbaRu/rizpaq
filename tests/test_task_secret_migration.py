from __future__ import annotations

import base64
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core import config, password_store, secret_store, tasks as T


class TestTaskSecrets(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="task_secret_"))
        self.addCleanup(shutil.rmtree, self.dir, ignore_errors=True)
        self.secrets = self.dir / "secrets.dat"
        self._old = secret_store.default_path
        secret_store.default_path = lambda: self.secrets
        self.addCleanup(setattr, secret_store, "default_path", self._old)

    def test_password_b64_not_persisted_in_container(self):
        container = T.empty_container()
        work = T.add_work(container, "W", ["D:/src"], "D:/a.zpaq",
                          password="ArchiveSecret")
        self.assertNotIn("password_b64", work)
        raw = str(container)
        self.assertNotIn("ArchiveSecret", raw)
        self.assertEqual(
            secret_store.get_archive_password(
                f"path:{password_store.legacy_key('D:/a.zpaq')}"),
            "ArchiveSecret",
        )

    def test_job_settings_read_password_from_store(self):
        container = T.empty_container()
        work = T.add_work(container, "W", ["D:/src"], "D:/a.zpaq")
        job = T.add_job(container, work["id"], {"title": "J"})
        with mock.patch.object(password_store, "get_password",
                               return_value="FromStore") as get:
            settings = T.job_to_runnable_settings(work, job)
        self.assertEqual(settings["password"], "FromStore")
        get.assert_called_once_with("D:/a.zpaq")

    def test_migration_moves_legacy_password_b64(self):
        container = T.empty_container()
        work = T.add_work(container, "W", ["D:/src"], "D:/a.zpaq")
        work["password_b64"] = base64.b64encode(
            b"OldSecret").decode("ascii")
        path = T.container_path(str(self.dir))
        T.save_container(path, container)
        count = T.migrate_work_passwords(str(path))
        self.assertEqual(count, 1)
        loaded = T.load_container(str(path))
        self.assertNotIn("password_b64", loaded["works"][0])
        self.assertEqual(
            T.job_to_runnable_settings(loaded["works"][0], {})["password"],
            "OldSecret",
        )

    def test_load_container_migrates_password_b64(self):
        container = T.empty_container()
        work = T.add_work(container, "W", ["D:/src"], "D:/a.zpaq")
        work["password_b64"] = base64.b64encode(
            b"OldSecret").decode("ascii")
        path = T.container_path(str(self.dir))
        T.save_container(path, container)

        loaded = T.load_container(str(path))

        self.assertEqual(
            T.job_to_runnable_settings(loaded["works"][0], {})["password"],
            "OldSecret",
        )
        self.assertNotIn("password_b64", path.read_text(encoding="utf-8"))

    def test_load_container_leaves_plain_container_alone(self):
        container = T.empty_container()
        work = T.add_work(container, "W", ["D:/src"], "D:/a.zpaq")
        T.add_job(container, work["id"], {"title": "J"})
        path = T.container_path(str(self.dir))
        T.save_container(path, container)
        before = path.read_text(encoding="utf-8")

        T.load_container(str(path))

        self.assertEqual(path.read_text(encoding="utf-8"), before)

    def test_migration_gives_up_on_busy_container(self):
        container = T.empty_container()
        work = T.add_work(container, "W", ["D:/src"], "D:/a.zpaq")
        work["password_b64"] = base64.b64encode(
            b"OldSecret").decode("ascii")
        path = T.container_path(str(self.dir))
        T.save_container(path, container)

        with mock.patch.object(T, "container_lock",
                               side_effect=T.ContainerLockBusy("занят")):
            self.assertEqual(T.migrate_work_passwords(str(path)), 0)
        saved = json.loads(path.read_text(encoding="utf-8"))
        self.assertIn("password_b64", saved["works"][0])


if __name__ == "__main__":
    unittest.main()
