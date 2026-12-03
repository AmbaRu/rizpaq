                       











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

    def _run(self, sources, admin):
        container = T.empty_container("live")
        work = T.add_work(container, "Work", sources, str(self.dest))
        job = T.add_job(
            container,
            work["id"],
            {"title": "Job", "action": "backup", "task_log_mode": "full",
             "vss": True},
        )
        T.save_container(self.rzp, container)
        calls = []

        def fake_run(cmd, is_cancelled=None, set_proc=None):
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


if __name__ == "__main__":
    unittest.main(verbosity=2)
