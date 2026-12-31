from __future__ import annotations

import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.verbose_log import (
    DEFAULT_MAX_BYTES,
    append_verbose_log,
    archive_log_path,
    write_archive_log,
)

NOW = datetime(2026, 12, 31, 12, 0, 0)
STAMP = "[2026-12-31 12:00:00] "


class TestArchiveLogPath(unittest.TestCase):
    def test_simple_archive(self):
        self.assertEqual(
            archive_log_path(r"D:\back\kdn.zpaq"),
            Path(r"D:\back\kdn.log"),
        )

    def test_multipart_part(self):
        self.assertEqual(
            archive_log_path(r"D:\back\kdn_00000002.zpaq"),
            Path(r"D:\back\kdn_00000002.log"),
        )

    def test_multipart_mask_uses_base(self):
        self.assertEqual(
            archive_log_path(r"D:\back\kdn_????????.zpaq"),
            Path(r"D:\back\kdn.log"),
        )


class TestAppendVerboseLog(unittest.TestCase):
    def test_each_line_gets_timestamp(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "kdn.log"
            append_verbose_log(path, "first\nsecond\n", now=NOW)
            self.assertEqual(
                path.read_text(encoding="utf-8"),
                STAMP + "first\n" + STAMP + "second\n",
            )

    def test_password_and_key_are_masked(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "kdn.log"
            append_verbose_log(
                path,
                "Command: zpaqfranz a kdn.zpaq -key secret123\n"
                "secret123\n"
                "Add 2026-12-31 10:00:00 1234\n",
                password="secret123",
                now=NOW,
            )
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("secret123", text)
            self.assertIn("-key ***", text)
            self.assertIn(STAMP + "Add 2026-12-31 10:00:00 1234", text)

    def test_append_keeps_both_runs(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "kdn.log"
            append_verbose_log(path, "old\n", now=NOW)
            append_verbose_log(path, "new\n", now=NOW)
            text = path.read_text(encoding="utf-8")
            self.assertIn(STAMP + "old\n", text)
            self.assertIn(STAMP + "new\n", text)

    def test_size_is_bounded_and_keeps_tail(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "kdn.log"
            lines = "\n".join(f"line-{i:02d}-" + "x" * 40 for i in range(20)) + "\n"
            append_verbose_log(path, lines, max_bytes=200, now=NOW)
            data = path.read_text(encoding="utf-8")
            self.assertLessEqual(len(data.encode("utf-8")), 200)
            self.assertIn("line-19-", data)
            self.assertNotIn("line-00-", data)
            for ln in data.splitlines():
                self.assertTrue(ln.startswith(STAMP), ln)

    def test_default_limit_is_positive(self):
        self.assertGreater(DEFAULT_MAX_BYTES, 0)


class TestWriteArchiveLog(unittest.TestCase):
    def test_full_mode_writes_next_to_archive(self):
        with tempfile.TemporaryDirectory() as td:
            dest = str(Path(td) / "kdn.zpaq")
            write_archive_log(
                dest, "Add 1\nAdd 2\n",
                {"task_log_mode": "full"}, password=None, now=NOW,
            )
            log = Path(td) / "kdn.log"
            self.assertTrue(log.is_file())
            text = log.read_text(encoding="utf-8")
            self.assertIn(STAMP + "Add 1", text)
            self.assertIn(STAMP + "Add 2", text)

    def test_other_modes_write_nothing(self):
        for mode in (None, "", "none", "short"):
            with self.subTest(mode=mode), \
                    tempfile.TemporaryDirectory() as td:
                dest = str(Path(td) / "kdn.zpaq")
                write_archive_log(
                    dest, "Add 1\n", {"task_log_mode": mode}, now=NOW)
                self.assertFalse((Path(td) / "kdn.log").exists())

    def test_mask_and_empty_dest_are_ignored(self):
        with tempfile.TemporaryDirectory() as td:
            for dest in ("", str(Path(td) / "kdn_????????.zpaq")):
                with self.subTest(dest=dest):
                    write_archive_log(
                        dest, "Add 1\n", {"task_log_mode": "full"}, now=NOW)
            self.assertFalse((Path(td) / "kdn.log").exists())


if __name__ == "__main__":
    unittest.main()
