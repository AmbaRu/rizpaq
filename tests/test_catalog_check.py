from __future__ import annotations

import os
import shutil
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core import archive_index
from core.catalog_check import (
    PAR2_NONE,
    PAR2_OK,
    PAR2_STALE,
    STATE_FAIL,
    STATE_MISSING,
    STATE_OK,
    STATE_PENDING,
    backup_state,
    collect_targets,
    par2_state,
    summarize,
    tail,
    verify_cmd,
)

DAY = 86400


class _TempIndex(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="catcheck_"))
        archive_index._set_index_path_for_tests(self.tmp / "index.sqlite")

    def tearDown(self):
        archive_index._set_index_path_for_tests(None)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def touch(self, name, size=8, age_days=0):
        path = self.tmp / name
        path.write_bytes(b"z" * size)
        stamp = time.time() - age_days * DAY
        os.utime(path, (stamp, stamp))
        return path


class TestCollectTargets(_TempIndex):
    def test_returns_catalog_rows_with_state(self):
        good = self.touch("good.zpaq")
        gone = self.touch("gone.zpaq")
        archive_index.catalog_upsert(str(good), 8, 1)
        archive_index.catalog_upsert(str(gone), 8, 1)
        gone.unlink()

        rows = {row["path"]: row for row in collect_targets()}

        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[str(good)]["state"], STATE_PENDING)
        self.assertEqual(rows[str(good)]["size"], 8)
        self.assertEqual(rows[str(gone)]["state"], STATE_MISSING)

    def test_missing_rows_are_reported_not_dropped(self):
        gone = self.tmp / "gone.zpaq"
        archive_index.catalog_upsert(str(gone), 4, 1)
        archive_index.catalog_mark_scanned([str(self.tmp)], [])

        rows = collect_targets()

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["state"], STATE_MISSING)

    def test_multipart_mask_is_kept(self):
        mask = str(self.tmp / "set_???.zpaq")
        archive_index.catalog_upsert(mask, 0, 0)

        rows = collect_targets()

        self.assertEqual([row["path"] for row in rows], [mask])

    def test_multipart_mask_with_parts_is_pending(self):
        for part in ("set_001.zpaq", "set_002.zpaq"):
            self.touch(part, size=4)
        mask = str(self.tmp / "set_???.zpaq")
        archive_index.catalog_upsert(mask, 0, 0)

        rows = collect_targets()

        self.assertEqual(rows[0]["state"], STATE_PENDING)
        self.assertEqual(rows[0]["size"], 8)
        self.assertEqual(rows[0]["backup"], "fresh")

    def test_multipart_mask_without_parts_is_missing(self):
        mask = str(self.tmp / "gone_???.zpaq")
        archive_index.catalog_upsert(mask, 0, 0)

        rows = collect_targets()

        self.assertEqual(rows[0]["state"], STATE_MISSING)

    def test_multipart_mask_par2_is_detected(self):
        parts = [self.touch("set_001.zpaq"), self.touch("set_002.zpaq")]
        now = time.time()
        for part in parts:
            par2 = Path(str(part) + ".par2")
            par2.write_bytes(b"p")
            os.utime(par2, (now, now))
        mask = str(self.tmp / "set_???.zpaq")
        archive_index.catalog_upsert(mask, 0, 0)

        rows = collect_targets()

        self.assertEqual(rows[0]["par2"], PAR2_OK)

    def test_empty_catalog_gives_empty_list(self):
        self.assertEqual(collect_targets(), [])


class TestBackupState(_TempIndex):
    def test_fresh_archive(self):
        path = self.touch("a.zpaq", age_days=1)
        self.assertEqual(backup_state(str(path)), "fresh")

    def test_aging_archive(self):
        path = self.touch("a.zpaq", age_days=10)
        self.assertEqual(backup_state(str(path)), "aging")

    def test_stale_archive(self):
        path = self.touch("a.zpaq", age_days=45)
        self.assertEqual(backup_state(str(path)), "stale")

    def test_unknown_when_file_is_gone(self):
        path = self.touch("a.zpaq")
        path.unlink()
        self.assertEqual(backup_state(str(path)), "unknown")

    def test_now_parameter_is_used(self):
        path = self.touch("a.zpaq", age_days=0)
        future = time.time() + 20 * DAY
        self.assertEqual(backup_state(str(path), now=future), "aging")


class TestPar2State(_TempIndex):
    def test_no_par2_set(self):
        path = self.touch("a.zpaq", age_days=1)
        self.assertEqual(par2_state(str(path)), PAR2_NONE)

    def test_fresh_par2_set(self):
        path = self.touch("a.zpaq", age_days=2)
        par2 = Path(str(path) + ".par2")
        par2.write_bytes(b"p")
        now = time.time()
        os.utime(par2, (now, now))
        self.assertEqual(par2_state(str(path)), PAR2_OK)

    def test_outdated_par2_set(self):
        path = self.touch("a.zpaq", age_days=2)
        par2 = Path(str(path) + ".par2")
        par2.write_bytes(b"p")
        old = time.time() - 5 * DAY
        os.utime(par2, (old, old))
        self.assertEqual(par2_state(str(path)), PAR2_STALE)

    def test_unknown_for_missing_archive(self):
        path = self.tmp / "none.zpaq"
        self.assertEqual(par2_state(str(path)), PAR2_NONE)


class TestVerifyCommand(unittest.TestCase):
    def test_plain_archive_uses_test_command(self):
        cmd = verify_cmd("zpaqfranz.exe", r"C:\arc\docs.zpaq")
        self.assertEqual(cmd[:2], ["zpaqfranz.exe", "t"])
        self.assertTrue(cmd[2].endswith("docs.zpaq"))

    def test_mask_is_passed_as_is(self):
        cmd = verify_cmd("z.exe", r"C:\arc\set_???.zpaq")
        self.assertEqual(cmd, ["z.exe", "t", r"C:\arc\set_???.zpaq"])


class TestSummarize(unittest.TestCase):
    def test_counts_states(self):
        rows = [
            {"state": STATE_OK},
            {"state": STATE_OK},
            {"state": STATE_FAIL},
            {"state": STATE_MISSING},
            {"state": STATE_PENDING},
        ]
        summary = summarize(rows)
        self.assertEqual(summary["total"], 5)
        self.assertEqual(summary["ok"], 2)
        self.assertEqual(summary["failed"], 1)
        self.assertEqual(summary["missing"], 1)
        self.assertEqual(summary["pending"], 1)
        self.assertFalse(summary["clean"])

    def test_clean_when_everything_passed(self):
        summary = summarize([{"state": STATE_OK}, {"state": STATE_OK}])
        self.assertTrue(summary["clean"])

    def test_pending_is_not_clean(self):
        summary = summarize([{"state": STATE_OK}, {"state": STATE_PENDING}])
        self.assertFalse(summary["clean"])


class TestTail(unittest.TestCase):
    def test_picks_error_lines(self):
        text = (
            "zpaqfranz v66.4a\n"
            "Skipping block at 7034: missing end of segment marker\n"
            "72415! DAMAGED ARCHIVE: blocks are missing in 1 version(s)\n"
            "GOOD            : 00000001 of 00000001\n"
            "VERDICT         : OK\n"
            "0.00 no error detected\n"
        )
        note = tail(text)
        self.assertIn("missing end of segment marker", note)
        self.assertIn("DAMAGED ARCHIVE", note)
        self.assertNotIn("72415!", note)
        self.assertNotIn("no error detected", note)
        self.assertNotIn("VERDICT", note)

    def test_only_two_lines_are_kept(self):
        text = "\n".join(f"error {index}" for index in range(5))
        note = tail(text)
        self.assertEqual(note, "error 0 / error 1")

    def test_falls_back_to_last_line(self):
        self.assertEqual(tail("one\ntwo\n\nthree\n"), "three")

    def test_empty_text_gives_empty_note(self):
        self.assertEqual(tail("   \n\n "), "")


if __name__ == "__main__":
    unittest.main()
