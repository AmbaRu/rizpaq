
from __future__ import annotations

import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock

from core import retention


class TestRetentionCommands(unittest.TestCase):
    def test_preview_and_apply(self):
        preview = retention.preview_cmd("zpaq", "F:/a.zpaq", "7d4w12my", "pw")
        self.assertEqual(preview, [
            "zpaq", "repack", "F:/a.zpaq", "7d4w12my", "-test",
            "-key", "pw",
        ])
        apply = retention.apply_cmd("zpaq", "F:/a.zpaq", "7d4w12my", "F:/t.zpaq")
        self.assertEqual(apply, [
            "zpaq", "repack", "F:/a.zpaq", "7d4w12my", "-to", "F:/t.zpaq",
        ])
        self.assertEqual(
            retention.verify_cmd("zpaq", "F:/t.zpaq"),
            ["zpaq", "t", "F:/t.zpaq"],
        )

    def test_set_commands(self):
        self.assertEqual(
            retention.consolidate_cmd("zpaq", "F:/b.zpaq", "F:/tmp/b", "pw"),
            ["zpaq", "consolidate", "F:/b.zpaq", "-to", "F:/tmp/b",
             "-key", "pw"],
        )
        self.assertEqual(
            retention.recover_cmd("zpaq", "F:/tmp/b"),
            ["zpaq", "consolidate", "F:/tmp/b", "-recover", "-md5", "-force"],
        )
        self.assertEqual(
            retention.testbackup_cmd("zpaq", "F:/tmp/b", "pw"),
            ["zpaq", "testbackup", "F:/tmp/b", "-key", "pw"],
        )

    def test_policy_validation(self):
        self.assertTrue(retention.valid_policy("7d4w12my"))
        self.assertTrue(retention.valid_policy("10last"))
        self.assertFalse(retention.valid_policy(""))
        self.assertFalse(retention.valid_policy("a; rm -rf /"))

    def test_every_days(self):
        self.assertEqual(retention.every_days(None), retention.DEFAULT_EVERY_DAYS)
        self.assertEqual(retention.every_days(""), retention.DEFAULT_EVERY_DAYS)
        self.assertEqual(retention.every_days("bad"), retention.DEFAULT_EVERY_DAYS)
        self.assertEqual(retention.every_days("0"), 0)
        self.assertEqual(retention.every_days(7), 7)
        self.assertEqual(retention.every_days(-5), 0)

    def test_should_apply(self):
        now = datetime(2026, 12, 27, 12, 0, 0)
        self.assertTrue(retention.should_apply(None, 30, now))
        self.assertTrue(retention.should_apply("", 30, now))
        self.assertTrue(retention.should_apply("мусор", 30, now))
        self.assertTrue(retention.should_apply(
            "27.12.2026 11:00:00", 0, now))
        self.assertFalse(retention.should_apply(
            "01.12.2026 10:00:00", 30, now))
        self.assertTrue(retention.should_apply(
            "01.11.2026 10:00:00", 30, now))
        self.assertTrue(retention.should_apply(
            (now - timedelta(days=31)).strftime("%d.%m.%Y %H:%M:%S"), 30, now))
        self.assertFalse(retention.should_apply(
            (now - timedelta(days=29)).strftime("%d.%m.%Y %H:%M:%S"), 30, now))

    def test_stamp_matches_container_format(self):
        text = retention.stamp()
        parsed = datetime.strptime(text, "%d.%m.%Y %H:%M:%S")
        self.assertEqual(parsed.strftime("%d.%m.%Y %H:%M:%S"), text)


class TestRunApply(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="retention_test_")
        self.dir = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)
        self.arc = self.dir / "a.zpaq"
        self.arc.write_bytes(b"original")

    def test_replaces_only_after_verify(self):
        seen = []

        def runner(cmd):
            seen.append(list(cmd))
            if cmd[1] == "repack":
                Path(cmd[cmd.index("-to") + 1]).write_bytes(b"new")
                return 0, "repack ok"
            return 0, "test ok"

        ok, text = retention.run_apply("zpaq", str(self.arc), "7d4w12my",
                                       runner=runner)
        self.assertTrue(ok)
        self.assertEqual(self.arc.read_bytes(), b"new")
        self.assertEqual([c[1] for c in seen], ["repack", "t"])
        self.assertIn("архив заменён", text)

    def test_verify_failure_keeps_original(self):
        def runner(cmd):
            if cmd[1] == "repack":
                Path(cmd[cmd.index("-to") + 1]).write_bytes(b"new")
                return 0, "repack ok"
            return 1, "test failed"

        ok, text = retention.run_apply("zpaq", str(self.arc), "7d4w12my",
                                       runner=runner)
        self.assertFalse(ok)
        self.assertEqual(self.arc.read_bytes(), b"original")
        self.assertIn("test failed", text)

    def test_repack_failure_keeps_original(self):
        def runner(cmd):
            return 2, "repack failed"

        ok, _text = retention.run_apply("zpaq", str(self.arc), "7d4w12my",
                                        runner=runner)
        self.assertFalse(ok)
        self.assertEqual(self.arc.read_bytes(), b"original")


class TestRunApplyMultipart(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="retention_multi_")
        self.dir = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)
        self.base = self.dir / "m.zpaq"
        (self.dir / "m_00000001.zpaq").write_bytes(b"chunk1")
        (self.dir / "m_00000002.zpaq").write_bytes(b"chunk2")

    def test_regular_multipart_is_refused(self):
        seen = []

        def runner(cmd):
            seen.append(list(cmd))
            return 0, "should not run"

        ok, text = retention.run_apply(
            "zpaq", str(self.base), "7d4w12my", runner=runner
        )
        self.assertFalse(ok)
        self.assertIn("многотомн", text)
        self.assertEqual(seen, [])
        self.assertEqual((self.dir / "m_00000001.zpaq").read_bytes(), b"chunk1")


class TestRunApplyBackupSet(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="retention_set_")
        self.dir = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)
        self.base = self.dir / "b.zpaq"
        (self.dir / "b_00000000_backup.index").write_text(
            "$zpaqfranz backupfile|7|md5|1\n", encoding="utf-8")
        (self.dir / "b_00000000_backup.txt").write_text("set", encoding="utf-8")
        (self.dir / "b_00000001.zpaq").write_bytes(b"chunk1")
        (self.dir / "b_00000002.zpaq").write_bytes(b"chunk2")

    def _runner(self, fail=None, seen=None):
        def runner(cmd):
            if seen is not None:
                seen.append(list(cmd))
            name = cmd[1]
            if name == "consolidate" and "-recover" not in cmd:
                if fail == "consolidate":
                    return 3, "consolidate failed"
                target = Path(cmd[cmd.index("-to") + 1])
                Path(str(target) + "_00000001.zpaq").write_bytes(b"merged")
                return 0, "consolidate ok"
            if name == "repack":
                if fail == "repack":
                    return 2, "repack failed"
                Path(cmd[cmd.index("-to") + 1]).write_bytes(b"kept")
                return 0, "repack ok"
            if name == "t":
                if fail == "verify":
                    return 1, "test failed"
                return 0, "test ok"
            if name == "consolidate" and "-recover" in cmd:
                if fail == "recover":
                    return 4, "recover failed"
                folder = Path(cmd[2]).parent
                (folder / "b_00000000_backup.index").write_text(
                    "$zpaqfranz backupfile|7|md5|1\n", encoding="utf-8")
                (folder / "b_00000000_backup.txt").write_text(
                    "rebuilt", encoding="utf-8")
                return 0, "recover ok"
            if name == "testbackup":
                if fail == "testbackup":
                    return 5, "testbackup failed"
                return 0, "testbackup ok"
            return 9, "unexpected %s" % name
        return runner

    def test_replaces_set_after_full_check(self):
        seen = []
        ok, text = retention.run_apply("zpaq", str(self.base), "7d4w12my",
                                       runner=self._runner(seen=seen))
        self.assertTrue(ok, text)
        self.assertEqual(
            [c[1] for c in seen],
            ["consolidate", "repack", "t", "consolidate", "testbackup"],
        )
        self.assertEqual((self.dir / "b_00000001.zpaq").read_bytes(), b"kept")
        self.assertFalse((self.dir / "b_00000002.zpaq").exists())
        self.assertIn("rebuilt",
                      (self.dir / "b_00000000_backup.txt").read_text("utf-8"))
        self.assertEqual(list(self.dir.glob(".rizpaq_retention_*")), [])
        self.assertIn("набор заменён", text)

    def test_repack_failure_keeps_set(self):
        ok, _text = retention.run_apply("zpaq", str(self.base), "7d4w12my",
                                        runner=self._runner(fail="repack"))
        self.assertFalse(ok)
        self.assertEqual((self.dir / "b_00000001.zpaq").read_bytes(), b"chunk1")
        self.assertEqual((self.dir / "b_00000002.zpaq").read_bytes(), b"chunk2")
        self.assertEqual(list(self.dir.glob(".rizpaq_retention_*")), [])

    def test_verify_failure_keeps_set(self):
        ok, _text = retention.run_apply("zpaq", str(self.base), "7d4w12my",
                                        runner=self._runner(fail="verify"))
        self.assertFalse(ok)
        self.assertEqual((self.dir / "b_00000001.zpaq").read_bytes(), b"chunk1")

    def test_recover_failure_keeps_set(self):
        ok, _text = retention.run_apply("zpaq", str(self.base), "7d4w12my",
                                        runner=self._runner(fail="recover"))
        self.assertFalse(ok)
        self.assertEqual((self.dir / "b_00000001.zpaq").read_bytes(), b"chunk1")
        self.assertEqual((self.dir / "b_00000002.zpaq").read_bytes(), b"chunk2")

    def test_no_space_refuses(self):
        seen = []
        with mock.patch.object(retention, "_free_bytes", return_value=10):
            ok, text = retention.run_apply("zpaq", str(self.base), "7d4w12my",
                                           runner=self._runner(seen=seen))
        self.assertFalse(ok)
        self.assertIn("места", text)
        self.assertEqual(seen, [])


class TestRetentionJobFlags(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="retention_flags_")
        self.dir = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)
        self.arc = self.dir / "a.zpaq"
        self.arc.write_bytes(b"original")

    def _run(self, settings):
        seen = []

        def runner(cmd):
            seen.append(list(cmd))
            if cmd[1] == "repack":
                Path(cmd[cmd.index("-to") + 1]).write_bytes(b"new")
                return 0, "repack ok"
            return 0, "test ok"

        ok, _text = retention.run_apply(
            "zpaq", str(self.arc), "7d4w12my", "pw",
            runner=runner, settings=settings,
        )
        self.assertTrue(ok)
        return seen

    def test_threads_and_verbose_reach_all_commands(self):
        seen = self._run({"threads": "2", "task_log_mode": "full"})
        self.assertEqual([c[1] for c in seen], ["repack", "t"])
        for cmd in seen:
            self.assertIn("-t2", cmd)
            self.assertIn("-verbose", cmd)
            self.assertEqual(cmd[-2:], ["-key", "pw"])

    def test_without_settings_commands_unchanged(self):
        seen = self._run(None)
        for cmd in seen:
            self.assertFalse(any(a[:2] == "-t" and a[2:].isdigit() for a in cmd))
            self.assertNotIn("-verbose", cmd)


if __name__ == "__main__":
    unittest.main()
