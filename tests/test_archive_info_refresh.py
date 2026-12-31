from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.parser import parse_info
from core.paths import archive_alias
from ui.archive_actions import ArchiveActionsMixin
from ui.archive_loader import ArchiveLoaderMixin

INFO_ONE = (
    "1 versions, 137 files, 42365169 bytes\n"
    "V1 2026-06-12 20:25:10 +137 -0 -> 42365169\n"
)

INFO_TWO = (
    "2 versions, 140 files, 50000000 bytes\n"
    "V1 2026-06-12 20:25:10 +137 -0 -> 42365169\n"
    "V2 2026-12-31 10:00:00 +3 -0 -> 50000000\n"
)


class _Host(ArchiveLoaderMixin, ArchiveActionsMixin):
    """Хост без Qt-виджетов: только методы, нужные для сценария прогона."""

    def __init__(self, dest: str, info_output: str = INFO_ONE):
        self.dest = dest
        self.info_output = info_output
        self.archive_path = dest
        self.mode = "archive"
        self._arc_cache = {}
        self._workers = []
        self._create_report = None
        self._pending_create_report = None
        self._report_gate = None
        self._archive_progress_dialog = None
        self._archive_create_worker = None
        self._par2_worker = None
        self._ver_group = None
        self._versions_menu = object()
        self._load_info_calls = []
        self._rebuild_calls = 0

        summary, versions = parse_info(info_output)
        self.summary = summary
        self.versions = versions
        c = self._cache(dest)
        c["summary"] = summary
        c["versions"] = versions
        c["loaded"] = True
        c["info_loaded"] = True

    def statusBar(self):
        return self

    def showMessage(self, text):
        pass

    def log_output(self, text):
        pass

    def log_command(self, cmd, password=None):
        pass

    def _cleanup_worker(self, worker):
        pass

    def _rebuild_versions_menu(self):
        self._rebuild_calls += 1

    def _refresh_status_for_current_mode(self):
        pass

    def _on_info_result_ready(self, path):
        pass

    def _load_info(self, path, quiet=False):
        self._load_info_calls.append((path, quiet))

    def _stop_busy(self):
        pass

    def _cleanup_transcode_temp_dir(self):
        pass

    def _queue_deferred_mail(self, *a, **kw):
        pass

    def _update_job_meta_after_run(self, *a, **kw):
        pass

    def _refresh_index_after_create(self, dest, password=None):
        pass

    def _start_par2_worker(self, *a, **kw):
        return False

    def _flush_deferred_mail(self):
        pass

    def _show_create_report(self):
        pass

    def _on_refresh(self):
        pass

    def tree(self):
        return self

    def reveal_archive(self, path):
        pass


class TestArchiveInfoRefreshAfterRun(unittest.TestCase):
    def _run_create(self, host, rc=0, output="backup done", is_update=True):
        host.tree = _TreeStub()
        with mock.patch("ui.archive_actions.QMessageBox"):
            host._on_create_result({
                "rc": rc,
                "output": output,
                "context": {
                    "dest": host.dest,
                    "is_update": is_update,
                    "password": None,
                },
            })

    def test_successful_create_replaces_one_version_with_two(self):
        dest = str(Path(tempfile.gettempdir()) / "rizpaq_info_refresh.zpaq")
        host = _Host(dest, INFO_ONE)
        self.assertEqual(len(host.versions), 1)

        self._run_create(host, rc=0)

        alias = archive_alias(dest)
        self.assertFalse(
            host._cache(alias)["info_loaded"],
            "кэш i не сброшен после создания: сводка останется старой",
        )
        self.assertEqual(
            host._load_info_calls,
            [(alias, True)],
            "сводка и версии не перечитываются после успешного прогона",
        )

        host._handle_info_result(alias, 0, INFO_TWO)
        self.assertEqual(len(host.versions), 2)
        self.assertEqual(host.summary.versions, 2)
        self.assertEqual(host._cache(alias)["summary"].versions, 2)

    def test_failed_create_refreshes_existing_archive(self):
        with tempfile.TemporaryDirectory() as td:
            dest = str(Path(td) / "existing.zpaq")
            Path(dest).write_bytes(b"dummy")
            host = _Host(dest, INFO_ONE)

            with mock.patch.object(
                host, "_handle_incomplete_archive"
            ) as handle_incomplete:
                self._run_create(host, rc=2, output="backup failed")

            handle_incomplete.assert_called_once()
            alias = archive_alias(dest)
            self.assertFalse(host._cache(alias)["info_loaded"])
            self.assertEqual(
                host._load_info_calls,
                [(alias, True)],
                "после неудачного прогона версии не обновились",
            )

    def test_busy_run_keeps_cached_info(self):
        dest = str(Path(tempfile.gettempdir()) / "rizpaq_info_busy.zpaq")
        host = _Host(dest, INFO_ONE)
        output = "Quit because backup seems running. -space to bypass"

        self._run_create(host, rc=1, output=output)

        self.assertTrue(host._cache(archive_alias(dest))["info_loaded"])
        self.assertEqual(host._load_info_calls, [])

    def test_failed_run_on_backup_set_loads_mask_not_base_name(self):
        from core.paths import BACKUP_INDEX_SIGNATURE, BACKUP_INDEX_SUFFIX

        with tempfile.TemporaryDirectory() as td:
            base = Path(td) / "kdn"
            (Path(td) / "kdn_00000001.zpaq").write_bytes(b"dummy")
            (Path(td) / ("kdn" + BACKUP_INDEX_SUFFIX)).write_text(
                BACKUP_INDEX_SIGNATURE + "\n", encoding="utf-8"
            )
            dest = str(base.with_suffix(".zpaq"))
            host = _Host(dest, INFO_ONE)

            with mock.patch.object(host, "_handle_incomplete_archive"):
                self._run_create(host, rc=2, output="backup failed")

            alias = archive_alias(dest)
            self.assertIn("?", alias)
            self.assertEqual(host._load_info_calls, [(alias, True)])

    def test_failed_create_does_not_load_info_for_missing_archive(self):
        with tempfile.TemporaryDirectory() as td:
            dest = str(Path(td) / "missing.zpaq")
            host = _Host(dest, INFO_ONE)

            with mock.patch.object(host, "_handle_incomplete_archive"):
                self._run_create(host, rc=2, output="backup failed")

            self.assertFalse(host._cache(archive_alias(dest))["info_loaded"])
            self.assertEqual(host._load_info_calls, [])


class _TreeStub:
    def reveal_archive(self, path):
        pass


if __name__ == "__main__":
    unittest.main()
