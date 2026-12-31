from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QWidget

_APP = QApplication.instance() or QApplication([])

from core import retention
from core.tasks import add_job, add_work, empty_container
from ui.archive_actions import ArchiveActionsMixin
from ui.i18n import set_language

set_language("ru", str(ROOT / "locales"))


class _Host(ArchiveActionsMixin, QWidget):
    def __init__(self, container, meta_calls=None):
        QWidget.__init__(self)
        self._container = container
        self.meta_calls = meta_calls

    def _load_container(self):
        return self._container, "fake.rzp"

    def _write_run_log_record(self, *a, **k):
        pass

    def _notify_job_result(self, *a, **k):
        pass

    def statusBar(self):
        return self

    def showMessage(self, msg):
        pass

    def log_output(self, text):
        pass


class TestUpdateJobMetaExtra(unittest.TestCase):
    def _container_with_job(self):
        c = empty_container()
        w = add_work(c, title="w", sources=[], dest="d:/x.zpaq")
        j = add_job(c, w["id"], {})
        return c, j

    def test_extra_field_is_written(self):
        c, j = self._container_with_job()
        host = _Host(c)
        with mock.patch(
            "ui.archive_actions.update_container",
            side_effect=lambda path, fn: fn(c),
        ):
            host._update_job_meta_after_run(
                {"job_id": j["id"]}, "ok", rc=0, output="out",
                extra={"last_retention": "2026-12-27 12:00:00"},
            )
        self.assertEqual(j.get("last_retention"), "2026-12-27 12:00:00")

    def test_no_extra_leaves_field_untouched(self):
        c, j = self._container_with_job()
        j["last_retention"] = "2026-01-01 00:00:00"
        host = _Host(c)
        with mock.patch(
            "ui.archive_actions.update_container",
            side_effect=lambda path, fn: fn(c),
        ):
            host._update_job_meta_after_run({"job_id": j["id"]}, "ok", rc=0)
        self.assertEqual(j.get("last_retention"), "2026-01-01 00:00:00")


class _DoneHost(_Host):
    def __init__(self):
        super().__init__(empty_container())
        self.meta_calls = []

    def _update_job_meta_after_run(self, job_context, status, reason=None,
                                   rc=None, output=None, **kw):
        self.meta_calls.append((dict(job_context or {}), status, kw))


class TestManualRetentionStamps(unittest.TestCase):
    def _host(self):
        host = _DoneHost()
        host._retention_context = {"job_id": "j1"}
        return host

    def test_ok_stamps_last_retention(self):
        host = self._host()
        with mock.patch("ui.archive_actions.QMessageBox"):
            host._on_retention_done({
                "ok": True, "path": "d:/x.zpaq", "text": "ok",
            })
        self.assertEqual(len(host.meta_calls), 1)
        _ctx, status, kw = host.meta_calls[0]
        self.assertEqual(status, "ok")
        extra = kw.get("extra") or {}
        self.assertEqual(
            extra.get("last_retention"), retention.stamp()
        )

    def test_failure_does_not_stamp(self):
        host = self._host()
        with mock.patch("ui.archive_actions.QMessageBox"):
            host._on_retention_done({
                "ok": False, "path": "d:/x.zpaq", "text": "boom",
            })
        self.assertEqual(len(host.meta_calls), 1)
        _ctx, status, kw = host.meta_calls[0]
        self.assertEqual(status, "error")
        self.assertIsNone(kw.get("extra"))


class TestCropPathChoice(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="retention_ui_")
        self.dir = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)

    def _host(self):
        host = _Host(empty_container())
        host.zpaq_available = True
        host.archive_path = ""
        return host

    def test_regular_multipart_is_refused(self):
        (self.dir / "x_00000001.zpaq").write_bytes(b"a")
        (self.dir / "x_00000002.zpaq").write_bytes(b"b")
        host = self._host()
        host.archive_path = str(self.dir / "x_00000001.zpaq")
        with mock.patch("ui.archive_actions.QMessageBox") as box, \
                mock.patch("ui.archive_actions.QInputDialog") as inp:
            host._run_crop(host.archive_path, None)
        self.assertTrue(box.warning.called)
        self.assertFalse(inp.getText.called)

    def test_backup_set_asks_for_policy(self):
        (self.dir / "x_00000001.zpaq").write_bytes(b"a")
        (self.dir / "x_00000000_backup.txt").write_text(
            "$zpaqfranz backupfile|2|MD5|x|y\n", encoding="utf-8"
        )
        host = self._host()
        with mock.patch("ui.archive_actions.QMessageBox") as box, \
                mock.patch("ui.archive_actions.QInputDialog") as inp:
            inp.getText.return_value = ("", False)
            host._run_crop(str(self.dir / "x.zpaq"), None)
        self.assertTrue(inp.getText.called)
        self.assertEqual(
            inp.getText.call_args.kwargs.get("text"), retention.DEFAULT_POLICY
        )
        self.assertFalse(box.warning.called)


if __name__ == "__main__":
    unittest.main(verbosity=2)
