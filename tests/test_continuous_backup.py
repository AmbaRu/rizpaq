                       




















from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core import dashboard_alerts as DA
from core import headless as H
from core import scheduler as S
from ui import presentation as P


def _work():
    return {"id": "w1", "title": "Документы"}


def _job():
    return {"id": "job-12345678", "title": "Бэкап", "action": "backup"}


def _value_after(cmd, option):
    return cmd[cmd.index(option) + 1]


class TestExecCmd(unittest.TestCase):
    def test_plain_command(self):
        with mock.patch.object(
            S, "_rizpaq_cmd", return_value=r'"C:\Rz\Rizpaq.exe"'
        ):
            cmd = S._exec_cmd_for(r"C:\tasks\мой.rzp", "abc")
        self.assertEqual(
            cmd,
            r'"C:\Rz\Rizpaq.exe" --task "C:\tasks\мой.rzp" --job "abc"',
        )
        self.assertNotIn("--if-changed", cmd)

    def test_if_changed_flag(self):
        with mock.patch.object(
            S, "_rizpaq_cmd", return_value=r'"C:\Rz\Rizpaq.exe"'
        ):
            cmd = S._exec_cmd_for(r"C:\tasks\t.rzp", "abc", if_changed=True)
        self.assertTrue(cmd.endswith(' --if-changed'))
        self.assertIn('"C:\\tasks\\t.rzp"', cmd)
        self.assertIn('--job "abc"', cmd)

    def test_path_with_spaces_stays_quoted(self):
        with mock.patch.object(S, "_rizpaq_cmd", return_value="rizpaq"):
            cmd = S._exec_cmd_for(r"C:\My Tasks\tasks.rzp", "j1")
        self.assertIn('--task "C:\\My Tasks\\tasks.rzp"', cmd)


class TestCreateScheduledTaskContinuous(unittest.TestCase):
    def setUp(self):
        self._real_name = S.os.name
        S.os.name = "nt"
        self.addCleanup(self._restore_os_name)

    def _restore_os_name(self):
        S.os.name = self._real_name

    def _create(self, schedule):
        with mock.patch.object(
            S, "_schtasks_bin", return_value="schtasks.exe"
        ), mock.patch.object(
            S, "_rizpaq_cmd", return_value=r'"C:\Rz\Rizpaq.exe"'
        ), mock.patch.object(
            S, "_run_schtasks", return_value=SimpleNamespace(returncode=0)
        ) as run:
            ok = S.create_scheduled_task(
                r"C:\tasks\t.rzp", _work(), _job(), schedule
            )
        return ok, (run.call_args[0][0] if run.call_args else None)

    def test_continuous_uses_minute_schedule_and_if_changed(self):
        ok, cmd = self._create({
            "enabled": True,
            "frequency": "continuous",
            "interval": 5,
            "time": "00:00",
        })
        self.assertTrue(ok)
        self.assertEqual(_value_after(cmd, "/sc"), "minute")
        self.assertEqual(_value_after(cmd, "/mo"), "5")
        self.assertEqual(_value_after(cmd, "/st"), "00:00")
        self.assertIn("--if-changed", _value_after(cmd, "/tr"))
        self.assertIn("/f", cmd)

    def test_continuous_interval_is_clamped(self):
        for given, expected in ((0, "1"), (-10, "1"), (999, "60")):
            with self.subTest(given=given):
                ok, cmd = self._create({
                    "enabled": True,
                    "frequency": "continuous",
                    "interval": given,
                })
                self.assertTrue(ok)
                self.assertEqual(_value_after(cmd, "/mo"), expected)

    def test_continuous_without_time_defaults_to_midnight(self):
        ok, cmd = self._create({
            "enabled": True,
            "frequency": "continuous",
            "interval": 3,
        })
        self.assertTrue(ok)
        self.assertEqual(_value_after(cmd, "/st"), "00:00")

    def test_other_schedules_do_not_get_if_changed(self):
        cases = [
            {"frequency": "minute", "interval": 15},
            {"frequency": "hourly", "interval": 2},
            {"frequency": "daily", "interval": 1, "time": "10:00"},
        ]
        for schedule in cases:
            with self.subTest(frequency=schedule["frequency"]):
                schedule = dict(schedule, enabled=True)
                ok, cmd = self._create(schedule)
                self.assertTrue(ok)
                self.assertNotIn("--if-changed", _value_after(cmd, "/tr"))

    def test_ordinary_schedule_with_skip_gets_if_changed(self):
        cases = [
            {"frequency": "minute", "interval": 15},
            {"frequency": "hourly", "interval": 2},
            {"frequency": "daily", "interval": 1, "time": "10:00"},
            {"frequency": "weekly", "interval": 1, "time": "10:00",
             "days": ["MON"]},
            {"frequency": "monthly", "interval": 1, "time": "10:00",
             "day_of_month": 1},
        ]
        for schedule in cases:
            with self.subTest(frequency=schedule["frequency"]):
                schedule = dict(schedule, enabled=True, skip_unchanged=True)
                ok, cmd = self._create(schedule)
                self.assertTrue(ok)
                self.assertIn("--if-changed", _value_after(cmd, "/tr"))

    def test_skip_unchanged_false_keeps_flag_out(self):
        ok, cmd = self._create(dict(
            {"frequency": "daily", "interval": 1, "time": "10:00"},
            enabled=True,
            skip_unchanged=False,
        ))
        self.assertTrue(ok)
        self.assertNotIn("--if-changed", _value_after(cmd, "/tr"))

    def test_disabled_schedule_removes_task(self):
        with mock.patch.object(
            S, "remove_scheduled_task", return_value=True
        ) as remove, mock.patch.object(S, "_run_schtasks") as run:
            ok = S.create_scheduled_task(
                r"C:\tasks\t.rzp", _work(), _job(), {"enabled": False}
            )
        self.assertTrue(ok)
        remove.assert_called_once()
        run.assert_not_called()

    def test_empty_schedule_removes_task(self):
        with mock.patch.object(
            S, "remove_scheduled_task", return_value=True
        ) as remove:
            ok = S.create_scheduled_task(
                r"C:\tasks\t.rzp", _work(), _job(), {}
            )
        self.assertTrue(ok)
        remove.assert_called_once()


class TestHasTaskFlag(unittest.TestCase):
    def test_finds_flag_anywhere(self):
        rest = [r"C:\tasks\t.rzp", "--job", "j1", "--if-changed"]
        self.assertTrue(H._has_task_flag(rest, "--if-changed"))

    def test_case_insensitive(self):
        self.assertTrue(
            H._has_task_flag(["--IF-CHANGED"], "--if-changed")
        )

    def test_whitespace_around_flag(self):
        self.assertTrue(
            H._has_task_flag(["  --if-changed  "], "--if-changed")
        )

    def test_missing_or_empty(self):
        self.assertFalse(H._has_task_flag([], "--if-changed"))
        self.assertFalse(H._has_task_flag(None, "--if-changed"))
        self.assertFalse(
            H._has_task_flag(["--job", "j1"], "--if-changed")
        )

    def test_exact_match_only(self):
        self.assertFalse(
            H._has_task_flag(["--if-changed=1"], "--if-changed")
        )
        self.assertFalse(
            H._has_task_flag([r"C:\--if-changed"], "--if-changed")
        )

    def test_empty_flag_never_matches(self):
        self.assertFalse(H._has_task_flag(["--if-changed"], ""))


class TestContinuousPrecheck(unittest.TestCase):
    def _run(self, rc, log="", sources=None, password=None):
        with mock.patch(
            "core.zpaq_cli.run_zpaq", return_value=(rc, log)
        ) as run:
            result = H._continuous_precheck(
                "zpaq",
                r"C:\arc\a.zpaq",
                password,
                sources if sources is not None else [r"D:\Docs"],
            )
        return result, run

    def test_rc_zero_means_skip(self):
        (decision, rc, log, cmd), run = self._run(0, "same")
        self.assertEqual(decision, "skip")
        self.assertEqual(rc, 0)
        self.assertEqual(log, "same")
        self.assertEqual(cmd[:3], ["zpaq", "sync", r"C:\arc\a.zpaq"])
        self.assertEqual(cmd[-1], r"D:\Docs")
        run.assert_called_once()

    def test_rc_two_means_run(self):
        (decision, rc, log, cmd), _ = self._run(2, "differences")
        self.assertEqual(decision, "run")
        self.assertEqual(rc, 2)

    def test_other_rc_means_error(self):
        for rc in (3, 128):
            with self.subTest(rc=rc):
                (decision, got_rc, log, cmd), _ = self._run(rc, "boom")
                self.assertEqual(decision, "error")
                self.assertEqual(got_rc, rc)
                self.assertEqual(log, "boom")

    def test_rc_one_without_fatal_marker_runs(self):
        (decision, got_rc, log, cmd), _ = self._run(
            1, "External and internal paths does not match"
        )
        self.assertEqual(decision, "run")
        self.assertEqual(got_rc, 1)
        self.assertIn("paths does not match", log)

    def test_rc_one_with_fatal_marker_is_error(self):
        (decision, got_rc, log, cmd), _ = self._run(
            1, "39127! Archive not found: a.zpaq"
        )
        self.assertEqual(decision, "error")
        self.assertEqual(got_rc, 1)

    def test_rc_two_with_missing_source_is_error(self):
        pass




        log = (
            "66838! <<D:\\Gone>> does not exist: nothing to compare, "
            "nothing done\n"
        )
        (decision, rc, got_log, cmd), _ = self._run(2, log)
        self.assertEqual(decision, "error")
        self.assertEqual(got_log, log)

    def test_rc_two_with_nothing_compared_is_error(self):
                                                          
        (decision, rc, log, cmd), _ = self._run(2, "66839! Nothing compared")
        self.assertEqual(decision, "error")

    def test_rc_two_with_missing_archive_is_error(self):
        (decision, rc, log, cmd), _ = self._run(
            2, "39127! Archive not found: a.zpaq")
        self.assertEqual(decision, "error")

    def test_fatal_marker_detection(self):
        for marker in H.SYNC_FATAL_MARKERS:
            with self.subTest(marker=marker):
                self.assertTrue(H.sync_log_is_fatal(f"text {marker} text"))
        self.assertFalse(H.sync_log_is_fatal("Total delta 5 (5.00 B)"))
        self.assertFalse(H.sync_log_is_fatal(""))
        self.assertFalse(H.sync_log_is_fatal(None))

    def test_all_sources_are_passed(self):
        sources = [r"D:\Photos", r"D:\Docs"]
        (decision, rc, log, cmd), _ = self._run(2, sources=sources)
        self.assertEqual(decision, "run")
        self.assertEqual(cmd[3:], sources)

    def test_password_is_kept(self):
        (decision, rc, log, cmd), _ = self._run(2, password="secret")
        self.assertEqual(decision, "run")
        self.assertEqual(cmd[-2:], ["-key", "secret"])

    def test_empty_log_becomes_empty_string(self):
        (decision, rc, log, cmd), _ = self._run(0, None)
        self.assertEqual(log, "")


class TestContinuousPresentation(unittest.TestCase):
    @staticmethod
    def _fake_tr(key, **params):
        if not params:
            return key
        parts = ",".join(f"{k}={v}" for k, v in sorted(params.items()))
        return f"{key}|{parts}"

    def _format(self, schedule):
        with mock.patch.object(P, "tr", self._fake_tr):
            return P.format_schedule(schedule)

    def test_continuous_every_minute(self):
        self.assertEqual(
            self._format({
                "enabled": True,
                "frequency": "continuous",
                "interval": 1,
            }),
            "sched.fmt.continuous_one",
        )

    def test_continuous_interval(self):
        self.assertEqual(
            self._format({
                "enabled": True,
                "frequency": "continuous",
                "interval": 5,
            }),
            "sched.fmt.continuous_n|n=5",
        )

    def test_invalid_interval_falls_back_to_one(self):
        self.assertEqual(
            self._format({
                "enabled": True,
                "frequency": "continuous",
                "interval": "bad",
            }),
            "sched.fmt.continuous_one",
        )

    def test_ordinary_schedule_gets_skip_suffix(self):
        text = self._format({
            "enabled": True,
            "frequency": "daily",
            "interval": 1,
            "time": "02:00",
            "skip_unchanged": True,
        })
        self.assertIn("time=02:00", text)
        self.assertTrue(text.endswith("sched.fmt.skip_suffix"))

    def test_ordinary_schedule_without_flag_has_no_suffix(self):
        text = self._format({
            "enabled": True,
            "frequency": "daily",
            "interval": 1,
            "time": "02:00",
        })
        self.assertNotIn("sched.fmt.skip_suffix", text)

    def test_continuous_never_gets_the_suffix(self):
        text = self._format({
            "enabled": True,
            "frequency": "continuous",
            "interval": 5,
            "skip_unchanged": True,
        })
        self.assertEqual(text, "sched.fmt.continuous_n|n=5")

    def test_disabled_is_dash(self):
        self.assertEqual(
            self._format({
                "enabled": False,
                "frequency": "continuous",
                "interval": 5,
            }),
            "sched.fmt.none",
        )

    def test_unknown_frequency_is_dash(self):
        self.assertEqual(
            self._format({
                "enabled": True,
                "frequency": "future",
            }),
            "sched.fmt.none",
        )


class TestDashboardSilence(unittest.TestCase):
    def test_continuous_is_a_minute_interval(self):
        pass
        self.assertEqual(DA._INTERVAL_SECONDS["continuous"], 60)


class TestPrecheckBlocked(unittest.TestCase):
    pass








    def test_plain_work_is_not_blocked(self):
        self.assertEqual(
            H._precheck_blocked_reason({}, r"D:\arc\arc.zpaq"), ""
        )

    def test_only_masks_block_precheck(self):
        reason = H._precheck_blocked_reason(
            {"only_masks": ["*.txt"]}, r"D:\arc\arc.zpaq"
        )
        self.assertIn("masks", reason)

    def test_not_masks_block_precheck(self):
        reason = H._precheck_blocked_reason(
            {"not_masks": ["*.tmp"]}, r"D:\arc\arc.zpaq"
        )
        self.assertIn("masks", reason)

    def test_chunk_blocks_precheck(self):
        reason = H._precheck_blocked_reason(
            {"chunk": "100m"}, r"D:\arc\arc.zpaq"
        )
        self.assertIn("multi-volume", reason)

    def test_multivolume_path_blocks_precheck(self):
        reason = H._precheck_blocked_reason({}, r"D:\arc\arc_????.zpaq")
        self.assertIn("multi-volume", reason)

    def test_empty_masks_do_not_block(self):
        reason = H._precheck_blocked_reason(
            {"only_masks": [], "not_masks": []}, r"D:\arc\arc.zpaq"
        )
        self.assertEqual(reason, "")


class TestEmptyArchive(unittest.TestCase):
    pass







    def _tmp(self):
        return tempfile.TemporaryDirectory(prefix="empty_archive_")

    def test_empty_file_is_empty(self):
        with self._tmp() as tmp:
            path = Path(tmp) / "arc.zpaq"
            path.write_bytes(b"")
            self.assertTrue(H._archive_is_empty(path))

    def test_non_empty_file_is_not_empty(self):
        with self._tmp() as tmp:
            path = Path(tmp) / "arc.zpaq"
            path.write_bytes(b"data")
            self.assertFalse(H._archive_is_empty(path))

    def test_missing_file_is_not_empty(self):
        with self._tmp() as tmp:
            path = Path(tmp) / "missing.zpaq"
            self.assertFalse(H._archive_is_empty(path))

    def test_directory_is_not_empty_archive(self):
        with self._tmp() as tmp:
            self.assertFalse(H._archive_is_empty(Path(tmp)))


if __name__ == "__main__":
    unittest.main(verbosity=2)
