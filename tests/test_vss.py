                       











from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from core import headless as H
from core import tasks as T
from core import vss
from core.headless import _build_create_cmd
from ui import i18n

ROOT = Path(__file__).resolve().parent.parent


class TestSourceProblem(unittest.TestCase):
    def test_local_sources_on_one_drive_are_ok(self):
        self.assertEqual(
            vss.source_problem([r"D:\data", r"D:\photos\*"]), ("", "")
        )

    def test_relative_mask_is_rejected(self):
        code, bad = vss.source_problem(["*"])
        self.assertEqual(code, vss.VSS_NOT_LOCAL)
        self.assertEqual(bad, "*")

    def test_unc_path_is_rejected(self):
        unc = r"\\server\share\data"
        code, bad = vss.source_problem([unc])
        self.assertEqual(code, vss.VSS_UNC)
        self.assertEqual(bad, unc)

    def test_multiple_drives_are_rejected(self):
        code, bad = vss.source_problem([r"D:\data", r"E:\photos"])
        self.assertEqual(code, vss.VSS_MULTIPLE_DRIVES)
        self.assertEqual(bad, r"E:\photos")

    def test_same_drive_is_case_insensitive(self):
        self.assertEqual(
            vss.source_problem([r"D:\data", r"d:\photos"]), ("", "")
        )

    def test_empty_sources_are_rejected(self):
        self.assertEqual(vss.source_problem([])[0], vss.VSS_NO_SOURCES)


class TestPrecheck(unittest.TestCase):
    def test_vss_off_has_no_problem(self):
        self.assertEqual(
            vss.precheck({"vss": False}, [r"\\server\share"], admin=False), ""
        )

    def test_admin_required_message(self):
        text = vss.precheck({"vss": True}, [r"D:\data"], admin=False)
        self.assertIn("VSS", text)
        self.assertIn("administrator", text.lower())

    def test_admin_ok(self):
        self.assertEqual(
            vss.precheck({"vss": True}, [r"D:\data"], admin=True), ""
        )

    def test_bad_source_message_names_path(self):
        text = vss.precheck({"vss": True}, [r"\\server\share"], admin=True)
        self.assertIn(r"\\server\share", text)
        self.assertIn("local", text.lower())

    def test_longpath_with_vss_is_not_a_blocker(self):
        pass
        self.assertEqual(
            vss.precheck(
                {"vss": True, "longpath": True}, [r"C:\data"], admin=True
            ),
            "",
        )

    def test_longpath_warning_when_vss_on(self):
        text = vss.longpath_warning({"vss": True, "longpath": True})
        self.assertIn("long path", text.lower())

    def test_no_longpath_warning_when_vss_off(self):
        self.assertEqual(
            vss.longpath_warning({"vss": False, "longpath": True}), ""
        )

    def test_no_longpath_warning_without_longpath(self):
        self.assertEqual(
            vss.longpath_warning({"vss": True, "longpath": False}), ""
        )


class TestLocaleKeys(unittest.TestCase):
    def test_problem_locale_keys(self):
        self.assertEqual(
            vss.problem_locale_key(vss.VSS_UNC), "create.vss_local_only"
        )
        self.assertEqual(
            vss.problem_locale_key(vss.VSS_NOT_LOCAL),
            "create.vss_local_only",
        )
        self.assertEqual(
            vss.problem_locale_key(vss.VSS_MULTIPLE_DRIVES),
            "create.vss_one_drive",
        )
        self.assertEqual(
            vss.problem_locale_key(vss.VSS_LONGPATH_SKIPPED),
            "create.vss_longpath_skipped",
        )

    def test_longpath_warning_key_in_all_locales(self):
        files = sorted((ROOT / "locales").glob("*.json"))
        self.assertEqual({path.stem for path in files}, set(i18n.LANGUAGES))
        for path in files:
            data = json.loads(path.read_text(encoding="utf-8"))
            self.assertTrue(
                data["strings"].get("create.vss_longpath_skipped"),
                path.name,
            )

    def test_failure_hint_for_path_error(self):
        output = (
            "zpaqfranz error: VSS need X:something as path (missing :)"
        )
        self.assertEqual(
            vss.failure_locale_key(output), "create.vss_local_only"
        )

    def test_failure_hint_for_one_drive_error(self):
        self.assertEqual(
            vss.failure_locale_key("VSS can only runs on ONE drive"),
            "create.vss_one_drive",
        )

    def test_failure_hint_for_admin_error(self):
        for line in (
            "00565: Admin rights required => getting the power!",
            "00567! The elevated run did not start (refused?)",
            "vss backup can't start due to not having a elevated permission "
            "(unless you run rzpaq in elevated mode)",
        ):
            with self.subTest(line=line):
                self.assertEqual(
                    vss.failure_locale_key(line), "create.vss_admin_failed"
                )

    def test_unrelated_output_has_no_hint(self):
        self.assertEqual(vss.failure_locale_key("(all OK)"), "")


class TestCommandStillCarriesVss(unittest.TestCase):
    def test_vss_flag_for_local_source(self):
        cmd = _build_create_cmd(
            "zpaq", {"vss": True}, [r"D:\src"], r"D:\data.zpaq", None
        )
        self.assertIn("-vss", cmd)

    def test_no_vss_flag_without_setting(self):
        cmd = _build_create_cmd(
            "zpaq", {}, [r"D:\src"], r"D:\data.zpaq", None
        )
        self.assertNotIn("-vss", cmd)

    def test_longpath_flag_dropped_when_vss_on(self):
        cmd = _build_create_cmd(
            "zpaq", {"vss": True, "longpath": True},
            [r"D:\src"], r"D:\data.zpaq", None
        )
        self.assertIn("-vss", cmd)
        self.assertNotIn("-longpath", cmd)

    def test_longpath_flag_kept_when_vss_off(self):
        cmd = _build_create_cmd(
            "zpaq", {"longpath": True}, [r"D:\src"], r"D:\data.zpaq", None
        )
        self.assertIn("-longpath", cmd)


class TestHeadlessRefusesBeforeEngine(unittest.TestCase):
    pass

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="vss_headless_")
        self.dir = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)
        self.src = self.dir / "src"
        self.src.mkdir()
        (self.src / "a.txt").write_text("data\n", encoding="utf-8")
        self.dest = self.dir / "arc.zpaq"
        self.rzp = self.dir / "tasks.rzp"

    def _run(self, sources, admin, extra_job=None):
        container = T.empty_container("live")
        work = T.add_work(container, "Work", sources, str(self.dest))
        job_data = {"title": "Job", "action": "backup",
                    "task_log_mode": "full", "vss": True}
        if extra_job:
            job_data.update(extra_job)
        job = T.add_job(container, work["id"], job_data)
        T.save_container(self.rzp, container)
        calls = []

        def fake_run(cmd, is_cancelled=None, set_proc=None, priority=None):
            calls.append(list(cmd))
            return 0, "engine output\n"

        cfg = self.dir / "cfg.json"
        cfg.write_text(json.dumps({"notify_mode": "off"}), encoding="utf-8")
        with mock.patch.dict(
            os.environ,
            {"ZPAQ_BIN": "zpaq_test_engine",
             "ZPAQ_GUI_CONFIG": str(cfg)},
        ), mock.patch(
            "core.zpaq_cli.run_zpaq", fake_run
        ), mock.patch(
            "core.index_refresh.refresh_index_sync", lambda *a, **k: None
        ), mock.patch(
            "core.vss.is_admin", return_value=admin
        ):
            rc = H._headless_task([str(self.rzp), "--job", job["id"]])
        log = Path(str(self.rzp) + ".log").read_text(
            encoding="utf-8", errors="replace"
        )
        return rc, calls, log

    def test_admin_missing_is_reported_and_engine_not_started(self):
        rc, calls, log = self._run([str(self.src)], admin=False)
        self.assertNotEqual(rc, 0)
        self.assertEqual(calls, [])
        self.assertIn("administrator", log.lower())

    def test_bad_source_is_reported_and_engine_not_started(self):
        rc, calls, log = self._run(["*"], admin=True)
        self.assertNotEqual(rc, 0)
        self.assertEqual(calls, [])
        self.assertIn("local path", log.lower())

    def test_longpath_with_vss_runs_without_the_flag_and_warns(self):
        rc, calls, log = self._run(
            [str(self.src)], admin=True, extra_job={"longpath": True}
        )
        self.assertEqual(rc, 0)
        self.assertEqual(len(calls), 1)
        self.assertIn("-vss", calls[0])
        self.assertNotIn("-longpath", calls[0])
        self.assertIn("long path", log.lower())


if __name__ == "__main__":
    unittest.main(verbosity=2)
