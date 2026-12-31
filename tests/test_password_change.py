from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core import engine_version  # noqa: E402
from core import password_change as pc  # noqa: E402


class TestBuildCommand(unittest.TestCase):
    def test_old_engine_gets_two_names(self):
        cmd = pc.build_command(
            "zpaqfranz.exe", "D:/arc.zpaq", "D:/arc.new.zpaq",
            "old", "new", to_syntax=False,
        )
        self.assertEqual(cmd[:4],
                         ["zpaqfranz.exe", "password", "D:/arc.zpaq",
                          "D:/arc.new.zpaq"])
        self.assertIn("-key", cmd)
        self.assertIn("old", cmd)
        self.assertIn("-key2", cmd)
        self.assertIn("new", cmd)
        self.assertIn("-force", cmd)
        self.assertNotIn("-to", cmd)

    def test_new_engine_gets_to_syntax(self):
        cmd = pc.build_command(
            "zpaqfranz.exe", "D:/arc.zpaq", "D:/arc.new.zpaq",
            "old", "new", to_syntax=True,
        )
        self.assertEqual(cmd[:5],
                         ["zpaqfranz.exe", "password", "D:/arc.zpaq",
                          "-to", "D:/arc.new.zpaq"])
        self.assertIn("old", cmd)
        self.assertIn("new", cmd)
        self.assertIn("-force", cmd)

    def test_syntax_follows_detected_version(self):
        with mock.patch.object(
            engine_version, "engine_version", return_value=(66, 4, "a")
        ):
            old = pc.build_command("z.exe", "a.zpaq", "b.zpaq", "o", "n")
        self.assertNotIn("-to", old)
        with mock.patch.object(
            engine_version, "engine_version", return_value=(67, 1, "z")
        ):
            new = pc.build_command("z.exe", "a.zpaq", "b.zpaq", "o", "n")
        self.assertIn("-to", new)

    def test_unknown_version_uses_old_syntax(self):
        with mock.patch.object(
            engine_version, "engine_version", return_value=None
        ):
            cmd = pc.build_command("z.exe", "a.zpaq", "b.zpaq", "o", "n")
        self.assertNotIn("-to", cmd)

    def test_target_name(self):
        self.assertEqual(
            pc.target_for(r"D:\bk\arc.zpaq"), r"D:\bk\arc.new.zpaq"
        )
        self.assertEqual(
            pc.target_for("arc"), "arc.new.zpaq"
        )


class TestHeadlessPasswordCommand(unittest.TestCase):
    """Headless-задание должно собирать команду под версию движка."""

    def _run(self, version):
        import core.headless as H
        from core import tasks as T
        from tests.test_headless_actions import TestHeadlessActions

        base = TestHeadlessActions(
            "test_password_action_writes_separate_file_and_replaces"
        )
        base.setUp()
        try:
            base.dest.write_bytes(b"old encrypted archive")
            job_id = base._make_container(
                "password", {"new_password": "newpass"}, password="oldpass",
            )
            calls = []

            def fake_run(cmd):
                calls.append(list(cmd))
                target = Path(cmd[4] if "-to" in cmd else cmd[3])
                target.write_bytes(b"new encrypted archive")
                return 0, "password changed\n"

            cfg_path = base.dir / "test_config.json"
            cfg_path.write_text(
                json.dumps({"notify_mode": "off"}), encoding="utf-8"
            )
            with mock.patch.dict(
                os.environ,
                {"ZPAQ_BIN": "zpaq_test_engine",
                 "ZPAQ_GUI_CONFIG": str(cfg_path)},
            ), mock.patch(
                "core.zpaq_cli.run_zpaq",
                lambda cmd, **kw: fake_run(cmd),
            ), mock.patch(
                "core.index_refresh.refresh_index_sync", lambda *a, **k: None
            ), mock.patch(
                "core.headless.job_to_runnable_settings",
                side_effect=lambda work, job: dict(
                    T.job_to_runnable_settings(work, job),
                    new_password="newpass",
                ),
            ), mock.patch.object(
                engine_version, "engine_version", return_value=version
            ):
                rc = H._headless_task([str(base.rzp), "--job", job_id])
            data = base.dest.read_bytes()
            state = base._job_state(job_id)
        finally:
            base.doCleanups()
        return rc, calls, data, state

    def test_new_engine_uses_to(self):
        rc, calls, data, state = self._run((67, 1, "z"))
        self.assertEqual(rc, 0)
        cmd = calls[0]
        self.assertEqual(cmd[1], "password")
        self.assertEqual(cmd[3], "-to")
        self.assertTrue(cmd[4].endswith("arc.new.zpaq"))
        self.assertEqual(data, b"new encrypted archive")
        self.assertEqual(state.get("last_status"), "ok")

    def test_old_engine_keeps_two_names(self):
        rc, calls, data, state = self._run((66, 4, "a"))
        self.assertEqual(rc, 0)
        cmd = calls[0]
        self.assertNotIn("-to", cmd)
        self.assertTrue(cmd[3].endswith("arc.new.zpaq"))
        self.assertEqual(data, b"new encrypted archive")
        self.assertEqual(state.get("last_status"), "ok")


if __name__ == "__main__":
    unittest.main()
