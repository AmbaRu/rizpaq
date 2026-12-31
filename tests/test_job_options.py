from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.job_options import (
    append_before_key,
    threads_flag,
    verbose_flag,
)


class TestThreadsFlag(unittest.TestCase):
    def test_auto_values_produce_no_flag(self):
        for value in (None, "", "auto", 0, "0", "abc", -2, 999):
            with self.subTest(value=value):
                self.assertEqual(threads_flag(value), "")

    def test_positive_number_produces_tn(self):
        for value, expected in ((1, "-t1"), ("4", "-t4"), (8, "-t8")):
            with self.subTest(value=value):
                self.assertEqual(threads_flag(value), expected)


class TestVerboseFlag(unittest.TestCase):
    def test_only_full_log_mode_is_verbose(self):
        for mode in (None, "", "none", "short"):
            with self.subTest(mode=mode):
                self.assertEqual(verbose_flag({"task_log_mode": mode}), "")
        self.assertEqual(verbose_flag({"task_log_mode": "full"}), "-verbose")
        self.assertEqual(verbose_flag({}), "")


class TestAppendBeforeKey(unittest.TestCase):
    def test_inserts_before_key_block(self):
        cmd = ["zpaq", "a", "x.zpaq", "src", "-key", "pw"]
        out = append_before_key(cmd, ["-t4", "-verbose"])
        self.assertEqual(out, [
            "zpaq", "a", "x.zpaq", "src", "-t4", "-verbose", "-key", "pw",
        ])
        self.assertEqual(cmd, ["zpaq", "a", "x.zpaq", "src", "-key", "pw"])

    def test_without_key_appends_to_end(self):
        self.assertEqual(
            append_before_key(["zpaq", "a", "x.zpaq"], ["-t2"]),
            ["zpaq", "a", "x.zpaq", "-t2"],
        )


if __name__ == "__main__":
    unittest.main()
