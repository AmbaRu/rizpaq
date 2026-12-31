from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core import engine_version as ev  # noqa: E402


class TestParseVersion(unittest.TestCase):
    def test_banner_of_bundled_engine(self):
        line = (
            "zpaqfranz v66.4a-JIT8+M,SFTP,RES-L,HW BLK3,SHA1/2,4,"
            "SFX64 66.1,(2026-12-12)"
        )
        self.assertEqual(ev.parse_version(line), (66, 4, "a"))

    def test_banner_of_67_1(self):
        line = (
            "zpaqfranz v67.1z-JIT8+M,SFTP,RES-L,HW BLK3,SHA1/2,4,"
            "SFX64 67.1,(2026-12-30)"
        )
        self.assertEqual(ev.parse_version(line), (67, 1, "z"))

    def test_numeric_minor_without_letter(self):
        self.assertEqual(
            ev.parse_version("zpaqfranz v65.20, (2026-01-01)"), (65, 20, "")
        )

    def test_garbage_gives_none(self):
        self.assertIsNone(ev.parse_version("hello world"))
        self.assertIsNone(ev.parse_version(""))
        self.assertIsNone(ev.parse_version(None))


class TestAtLeast(unittest.TestCase):
    def test_compares_major_and_minor(self):
        self.assertFalse(ev.at_least((66, 4, "a"), 66, 5))
        self.assertFalse(ev.at_least((66, 4, "z"), 66, 5))
        self.assertTrue(ev.at_least((66, 5, ""), 66, 5))
        self.assertTrue(ev.at_least((67, 1, "z"), 66, 5))
        self.assertTrue(ev.at_least((67, 1, "z"), 66, 6))
        self.assertTrue(ev.at_least((67, 1, "z"), 67, 1))
        self.assertFalse(ev.at_least((67, 1, "z"), 67, 2))

    def test_unknown_version_is_never_at_least(self):
        self.assertFalse(ev.at_least(None, 66, 5))


class TestEngineVersion(unittest.TestCase):
    def setUp(self):
        ev.clear_cache()
        self.addCleanup(ev.clear_cache)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.exe = Path(tmp.name) / "fake_zpaqfranz.exe"
        self.exe.write_bytes(b"fake")

    def _proc(self, text="zpaqfranz v67.1z-JIT8+M,SFTP 67.1\n"):
        return subprocess.CompletedProcess(
            args=[], returncode=0, stdout=text.encode("utf-8")
        )

    def test_runs_version_command_and_caches(self):
        with mock.patch.object(
            ev.subprocess, "run", return_value=self._proc()
        ) as run:
            first = ev.engine_version(str(self.exe))
            second = ev.engine_version(str(self.exe))
        self.assertEqual(first, (67, 1, "z"))
        self.assertEqual(second, (67, 1, "z"))
        run.assert_called_once()
        self.assertEqual(run.call_args[0][0][1], "version")

    def test_cache_rechecks_file_change(self):
        with mock.patch.object(
            ev.subprocess, "run", return_value=self._proc()
        ) as run:
            ev.engine_version(str(self.exe))
            self.exe.write_bytes(b"fake, upgraded and bigger")
            changed = ev.engine_version(str(self.exe))
        self.assertEqual(changed, (67, 1, "z"))
        self.assertEqual(run.call_count, 2)

    def test_failure_is_unknown_and_cached(self):
        with mock.patch.object(
            ev.subprocess, "run", side_effect=OSError("no such file")
        ) as run:
            self.assertIsNone(ev.engine_version(str(self.exe)))
            self.assertIsNone(ev.engine_version(str(self.exe)))
        run.assert_called_once()

    def test_timeout_is_unknown(self):
        with mock.patch.object(
            ev.subprocess, "run",
            side_effect=subprocess.TimeoutExpired("zpaqfranz", 1),
        ):
            self.assertIsNone(ev.engine_version(str(self.exe)))

    def test_missing_file_is_unknown(self):
        self.assertIsNone(ev.engine_version(str(self.exe) + ".absent"))


if __name__ == "__main__":
    unittest.main()
