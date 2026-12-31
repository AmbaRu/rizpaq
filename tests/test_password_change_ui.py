                       








from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from ui import i18n              

i18n.set_language("ru", notify=False)

import ui.archive_actions as aa              


class PasswordChangeUiTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        base = Path(self._tmp.name)
        self.archive = base / "arc.zpaq"
        self.archive.write_bytes(b"old archive")
        self.target = base / "arc.new.zpaq"
        self.target.write_bytes(b"new archive")

        host = aa.ArchiveActionsMixin.__new__(aa.ArchiveActionsMixin)
        host._stop_busy = lambda: None
        host.statusBar = lambda: host
        host.showMessage = lambda *a, **k: None
        host.log_output = lambda *a, **k: None
        host._on_refresh = lambda: None
        self.cache = {}
        host._cache = lambda _p: self.cache
        self.host = host

    def _result(self, rc=0, output=""):
        return {
            "rc": rc,
            "output": output,
            "context": {
                "path": str(self.archive),
                "target": str(self.target),
                "new_password": "newpass",
                "job_context": None,
            },
        }

    def test_success_replaces_archive_and_stores_new_password(self):
        with mock.patch.object(aa, "set_password") as store, \
                mock.patch.object(aa.QMessageBox, "information"), \
                mock.patch.object(aa.QMessageBox, "warning"):
            self.host._on_password_result(self._result())

        self.assertEqual(self.archive.read_bytes(), b"new archive")
        self.assertFalse(self.target.exists())
        store.assert_called_once_with(str(self.archive), "newpass")
        self.assertEqual(self.cache["password"], "newpass")

    def test_failure_removes_temp_and_keeps_archive(self):
        with mock.patch.object(aa, "set_password") as store, \
                mock.patch.object(aa.QMessageBox, "information"), \
                mock.patch.object(aa.QMessageBox, "warning"):
            self.host._on_password_result(self._result(rc=1, output="boom"))

        self.assertEqual(self.archive.read_bytes(), b"old archive")
        self.assertFalse(self.target.exists())
        store.assert_not_called()

    def test_replace_failure_keeps_archive_and_reports_error(self):
        with mock.patch.object(
                aa.os, "replace", side_effect=OSError("busy")) as replace, \
                mock.patch.object(aa, "set_password") as store, \
                mock.patch.object(aa.QMessageBox, "information") as info, \
                mock.patch.object(aa.QMessageBox, "warning") as warn:
            self.host._on_password_result(self._result())

        replace.assert_called_once()
        self.assertEqual(self.archive.read_bytes(), b"old archive")
        store.assert_not_called()
        info.assert_not_called()
        warn.assert_called_once()
        self.assertIn("cannot replace", warn.call_args[0][2])


class PasswordCommandSyntaxUiTest(unittest.TestCase):
    """_run_password: с 66.5 движок принимает только `password ... -to ...`."""

    def _host(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        archive = Path(tmp.name) / "arc.zpaq"
        archive.write_bytes(b"old archive")
        host = aa.ArchiveActionsMixin.__new__(aa.ArchiveActionsMixin)
        host._stop_busy = lambda: None
        host.statusBar = lambda: host
        host.showMessage = lambda *a, **k: None
        host.log_output = lambda *a, **k: None
        host.archive_path = str(archive)
        host.zpaq_available = True
        host.zpaq_bin = "zpaq_test_engine"
        host._workers = []
        host._cleanup_worker = lambda w: None
        host._password_progress = mock.Mock()
        self.cmds = []
        host.log_command = lambda cmd: self.cmds.append(list(cmd))
        return host, archive

    def _start(self, version):
        from core import engine_version

        host, archive = self._host()
        started = []

        class FakeWorker:
            def __init__(self, kind, cmd, context):
                started.append((kind, list(cmd), context))
                self.result = mock.Mock()
                self.percent = mock.Mock()
                self.progress_info = mock.Mock()
                self.line_received = mock.Mock()
                self.finished = mock.Mock()

            def start(self):
                pass

        settings = {"password": "oldpass", "new_password": "newpass"}
        with mock.patch.object(aa, "ZpaqWorker", FakeWorker), \
                mock.patch.object(
                    aa.QMessageBox, "question",
                    return_value=aa.QMessageBox.Yes), \
                mock.patch.object(aa.QMessageBox, "warning"), \
                mock.patch.object(
                    engine_version, "engine_version",
                    return_value=version):
            host._run_password(str(archive), {}, settings)
        self.assertEqual(len(started), 1)
        return started[0], archive, host

    def test_new_engine_uses_to(self):
        (kind, cmd, context), archive, host = self._start((67, 1, "z"))
        self.assertEqual(kind, "password")
        self.assertEqual(cmd[1], "password")
        self.assertEqual(cmd[2], str(archive))
        self.assertEqual(cmd[3], "-to")
        self.assertTrue(cmd[4].endswith("arc.new.zpaq"))
        self.assertEqual(context["target"], cmd[4])

    def test_old_engine_keeps_two_names(self):
        (kind, cmd, context), archive, host = self._start((66, 4, "a"))
        self.assertNotIn("-to", cmd)
        self.assertTrue(cmd[3].endswith("arc.new.zpaq"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
