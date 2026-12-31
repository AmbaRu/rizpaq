from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.job_options import normalize_threads
from core.tasks import (
    JOB_FIELDS,
    add_job,
    empty_container,
    job_to_runnable_settings,
    update_job,
)


class TestNormalizeThreads(unittest.TestCase):
    def test_auto_values(self):
        for value in (None, "", "auto", 0, "0", "abc", -1, 999, True):
            with self.subTest(value=value):
                self.assertEqual(normalize_threads(value), "auto")

    def test_numbers(self):
        for value, expected in ((1, "1"), ("4", "4"), (8, "8")):
            with self.subTest(value=value):
                self.assertEqual(normalize_threads(value), expected)


class TestJobFieldsRegistered(unittest.TestCase):
    def test_new_fields_are_persisted(self):
        self.assertIn("threads", JOB_FIELDS)
        self.assertIn("priority", JOB_FIELDS)


class TestJobOptionsRoundTrip(unittest.TestCase):
    def test_add_job_normalises_new_fields(self):
        container = empty_container()
        work = {
            "id": "work_1",
            "title": "Работа",
            "sources": ["D:/src"],
            "dest": "D:/a.zpaq",
        }
        container["works"].append(work)
        job = add_job(container, "work_1", {"threads": "8", "priority": "LOW"})
        self.assertEqual(job["threads"], "8")
        self.assertEqual(job["priority"], "low")

    def test_add_job_defaults(self):
        container = empty_container()
        container["works"].append({
            "id": "work_1", "title": "Р", "sources": [], "dest": "D:/a.zpaq",
        })
        job = add_job(container, "work_1", {})
        self.assertEqual(job["threads"], "auto")
        self.assertEqual(job["priority"], "normal")

    def test_update_job_normalises(self):
        container = empty_container()
        container["works"].append({
            "id": "work_1", "title": "Р", "sources": [], "dest": "D:/a.zpaq",
        })
        job = add_job(container, "work_1", {})
        update_job(container, job["id"], threads="16", priority="below")
        found = container["works"][0]["jobs"][0]
        self.assertEqual(found["threads"], "16")
        self.assertEqual(found["priority"], "below")

    def test_settings_carry_options(self):
        work = {"id": "w", "title": "Р", "sources": [], "dest": "D:/a.zpaq"}
        job = {
            "id": "j", "title": "З", "created": "2026-01-01 10:00:00",
            "modified": "2026-01-01 10:00:00", "threads": "4",
            "priority": "below",
        }
        settings = job_to_runnable_settings(work, job)
        self.assertEqual(settings["threads"], "4")
        self.assertEqual(settings["priority"], "below")


if __name__ == "__main__":
    unittest.main()
