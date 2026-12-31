from __future__ import annotations

import os
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import workers.streaming as streaming
from core.proc_priority import (
    PRIORITIES,
    normalize_priority,
    priority_flags,
)
from core.zpaq_cli import _popen_kwargs

CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
BELOW_NORMAL = getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0x00004000)
IDLE = getattr(subprocess, "IDLE_PRIORITY_CLASS", 0x00000040)


class TestNormalizePriority(unittest.TestCase):
    def test_defaults_to_normal(self):
        for value in (None, "", "normal", "unknown", 123):
            with self.subTest(value=value):
                self.assertEqual(normalize_priority(value), "normal")

    def test_known_aliases(self):
        for value, expected in (
            ("below", "below"),
            ("below_normal", "below"),
            ("below-normal", "below"),
            ("low", "low"),
            ("idle", "low"),
        ):
            with self.subTest(value=value):
                self.assertEqual(normalize_priority(value), expected)

    def test_priorities_tuple(self):
        self.assertEqual(PRIORITIES, ("normal", "below", "low"))


@unittest.skipUnless(os.name == "nt", "флаги приоритета только на Windows")
class TestPriorityFlagsWindows(unittest.TestCase):
    def test_normal_keeps_create_no_window(self):
        self.assertEqual(priority_flags("normal"), CREATE_NO_WINDOW)

    def test_below_normal(self):
        self.assertEqual(
            priority_flags("below"), CREATE_NO_WINDOW | BELOW_NORMAL
        )

    def test_low_idle(self):
        self.assertEqual(priority_flags("low"), CREATE_NO_WINDOW | IDLE)

    def test_popen_kwargs_helpers(self):
        self.assertEqual(_popen_kwargs("below")["creationflags"],
                         CREATE_NO_WINDOW | BELOW_NORMAL)
        self.assertEqual(streaming.popen_kwargs("low")["creationflags"],
                         CREATE_NO_WINDOW | IDLE)


class TestPriorityFlagsNonWindows(unittest.TestCase):
    def test_ignored_on_posix(self):
        with mock.patch("os.name", "posix"):
            self.assertEqual(priority_flags("low"), 0)
            self.assertEqual(_popen_kwargs("low"), {})
            self.assertEqual(streaming.popen_kwargs("low"), {})


if __name__ == "__main__":
    unittest.main()
