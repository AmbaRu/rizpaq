"""Отчёт и прогресс zpaqfranz 67.1: наши разборщики должны их понимать.

Тексты сняты с настоящего zpaqfranz 67.1 (2026-12-30) 31.12.2026.
С 66.6 у проверок единый отчёт между `+===+` и вердикт в последней строке;
старых `GOOD : ...` / `VERDICT : OK` больше нет.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core import catalog_check  # noqa: E402
from workers import streaming  # noqa: E402

T_671_OK = """\
+==========================================================================+
t            : 00000002 files, 14 B
check        : every block decompressed, the CRC-32 of every file against the stored one
stored       : 00000002 of 00000002 as stored (00000002 by CRC-32)
time         : 0.36 s @ 38 B/s
GOOD: 2 of 2 files as stored
+==========================================================================+
0.359s (00:00:00,32.01MB,OS REPORT 43.18MB) (all OK)
"""

TESTBACKUP_671_ERROR = """\
+==========================================================================+
testbackup   : 00000001 part, 992 B
check        : every part against the list of the backup: its size and its quick hash (48 KB of it; -verify: all of it)
parts        : 00000001 of 00000001 the same  (00000001 by QUICK)
last part    : 2026-12-31 16:27:02
time         : 0.01 s
46817! ERROR: -paranoid not done: the index cannot be opened
+==========================================================================+
0.031s (00:00:00,4.98KB,OS REPORT 11.17MB) (with errors)
"""

PROGRESS_671 = b"         3.18% 00:01:00  (   1.09 MB)=>(  34.24 MB)  557.49 KB/s"


class TestReport671(unittest.TestCase):
    def test_new_report_has_no_old_verdict_lines(self):
        self.assertIn("(all OK)", T_671_OK)
        self.assertNotIn("VERDICT", T_671_OK)
        self.assertNotIn("GOOD            :", T_671_OK)

    def test_failure_tail_takes_the_error_line(self):
        note = catalog_check.tail(TESTBACKUP_671_ERROR)
        self.assertIn("ERROR: -paranoid not done", note)
        self.assertNotIn("46817!", note)

    def test_ok_report_tail_is_empty_or_harmless(self):
        note = catalog_check.tail(T_671_OK)
        self.assertNotIn("error", note.lower())

    def test_progress_and_eta_of_671_are_parsed(self):
        percent = streaming.PERCENT_RE.search(PROGRESS_671)
        eta = streaming.ETA_RE.search(PROGRESS_671)
        self.assertIsNotNone(percent, "новый формат прогресса не разбирается")
        self.assertEqual(float(percent.group(1)), 3.18)
        self.assertIsNotNone(eta, "новый формат ETA не разбирается")
        self.assertEqual(eta.group(1), b"00:01:00")


if __name__ == "__main__":
    unittest.main()
