                       







from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from core import mount as M


class TestCommand(unittest.TestCase):
    def test_default_profile_is_network_drive(self):
        self.assertEqual(M.DEFAULT_PROFILE, M.PROFILE_NETWORK)

    def test_latest_version_uses_network_profile_by_default(self):
        cmd = M.build_mount_cmd(
            "zpaq", r"C:\a.zpaq", "Z:"
        )
        self.assertEqual(cmd[:4], ["zpaq", "mount", r"C:\a.zpaq", "Z:"])
        self.assertNotIn("-all", cmd)
        fuse = cmd[cmd.index("-fuseopt") + 1]
        self.assertIn("VolumePrefix=", fuse)

    def test_all_versions(self):
        cmd = M.build_mount_cmd(
            "zpaq", r"C:\a.zpaq", r"C:\mnt", mode="all"
        )
        self.assertIn("-all", cmd)

    def test_until_and_range(self):
        cmd = M.build_mount_cmd(
            "zpaq", r"C:\a.zpaq", r"C:\mnt", mode="until", until="3"
        )
        self.assertEqual(cmd[cmd.index("-until") + 1], "3")
        cmd = M.build_mount_cmd(
            "zpaq", r"C:\a.zpaq", r"C:\mnt", mode="range", range_="1:3"
        )
        self.assertEqual(cmd[cmd.index("-range") + 1], "1:3")

    def test_password_is_passed(self):
        cmd = M.build_mount_cmd(
            "zpaq", r"C:\a.zpaq", r"C:\mnt", password="secret"
        )
        self.assertEqual(cmd[cmd.index("-key") + 1], "secret")

    def test_network_profile_is_for_drive_letters_only(self):
        pass
        cmd = M.build_mount_cmd(
            "zpaq", r"C:\a.zpaq", r"C:\folder_that_does_not_exist"
        )
        self.assertNotIn("-fuseopt", cmd)
        cmd = M.build_mount_cmd("zpaq", r"C:\a.zpaq", "Z:")
        self.assertIn("-fuseopt", cmd)
        self.assertIn("VolumePrefix=", cmd[cmd.index("-fuseopt") + 1])

    def test_ntfs_profile_works_with_folder(self):
        cmd = M.build_mount_cmd(
            "zpaq", r"C:\a.zpaq", r"C:\folder_that_does_not_exist",
            profile=M.PROFILE_NTFS,
        )
        fuse = cmd[cmd.index("-fuseopt") + 1]
        self.assertIn("FileSystemName=NTFS", fuse)
        self.assertNotIn("VolumePrefix=", fuse)

    def test_plain_profile_has_no_fuseopt(self):
        cmd = M.build_mount_cmd(
            "zpaq", r"C:\a.zpaq", r"C:\mnt", profile=M.PROFILE_PLAIN
        )
        self.assertNotIn("-fuseopt", cmd)

    def test_ntfs_profile_adds_option(self):
        cmd = M.build_mount_cmd(
            "zpaq", r"C:\a.zpaq", "Z:", profile=M.PROFILE_NTFS
        )
        fuse = cmd[cmd.index("-fuseopt") + 1]
        self.assertIn("VolumePrefix=", fuse)
        self.assertIn("FileSystemName=NTFS", fuse)

    def test_volume_name_is_sanitized(self):
        name = M.safe_volume_name(r"C:\My Backups\a?b*.zpaq")
        self.assertNotIn("?", name)
        self.assertNotIn("*", name)
        self.assertNotIn("\\", name)
        self.assertTrue(name)


class TestEngineDetection(unittest.TestCase):
    def test_utf8_help_with_cyrillic_is_recognized(self):
        """Справка движка в UTF-8 не должна ломать проверку mount."""
        help_text = "zpaqfranz v66.1a\nCMD mount           Смонтировать архив\n"
        result = subprocess.CompletedProcess(
            args=["zpaqfranz", "h", "mount"], returncode=0,
            stdout=help_text.encode("utf-8"), stderr=b"",
        )
        engine = sys.executable
        with mock.patch.object(M.subprocess, "run", return_value=result), \
             mock.patch.object(M, "_ENGINE_CACHE", {}):
            self.assertTrue(M.engine_supports_mount(engine))


class TestPreflight(unittest.TestCase):
    def test_existing_folder_is_a_blocker(self):
        with tempfile.TemporaryDirectory(prefix="mount_pre_") as d:
            self.assertEqual(
                M.mount_problem(Path(d), winfsp_ok=True, engine_ok=True),
                M.MOUNT_POINT_EXISTS,
            )

    def test_fresh_folder_is_ok(self):
        with tempfile.TemporaryDirectory(prefix="mount_pre_") as d:
            point = Path(d) / "new"
            self.assertEqual(
                M.mount_problem(point, winfsp_ok=True, engine_ok=True), ""
            )

    def test_winfsp_is_checked_first(self):
        self.assertEqual(
            M.mount_problem(r"C:\new", winfsp_ok=False, engine_ok=False),
            M.MOUNT_NO_WINFSP,
        )

    def test_engine_build_must_support_mount(self):
        self.assertEqual(
            M.mount_problem(r"C:\new", winfsp_ok=True, engine_ok=False),
            M.MOUNT_NO_ENGINE,
        )

    def test_letter_in_use(self):
        with mock.patch.object(M, "used_drive_letters", return_value=1 << (ord("Z") - 65)):
            self.assertEqual(
                M.mount_problem("Z:", admin=True, winfsp_ok=True, engine_ok=True),
                M.MOUNT_LETTER_BUSY,
            )


class TestPreflightAdmin(unittest.TestCase):
    def test_environment_check_ignores_mount_point(self):
        pass
        self.assertEqual(
            M.environment_problem(winfsp_ok=True, engine_ok=True), ""
        )
        self.assertEqual(
            M.environment_problem(winfsp_ok=False, engine_ok=True),
            M.MOUNT_NO_WINFSP,
        )

    def test_drive_letter_requires_admin(self):
        with mock.patch.object(M, "used_drive_letters", return_value=0):
            self.assertEqual(
                M.mount_problem("Z:", admin=False, winfsp_ok=True, engine_ok=True),
                M.MOUNT_LETTER_NO_ADMIN,
            )

    def test_drive_letter_ok_for_admin(self):
        with mock.patch.object(M, "used_drive_letters", return_value=0):
            self.assertEqual(
                M.mount_problem("Z:", admin=True, winfsp_ok=True, engine_ok=True),
                "",
            )


class TestStartup(unittest.TestCase):
    def test_alive_process_counts_as_mounted(self):
        proc = mock.MagicMock()
        proc.wait.side_effect = subprocess.TimeoutExpired("zpaq", 1)
        ok, text = M.wait_mount_started(proc, Path("missing.log"), timeout=0)
        self.assertTrue(ok)
        self.assertEqual(text, "")

    def test_dead_process_returns_log_tail(self):
        proc = mock.MagicMock()
        proc.wait.return_value = 2
        with tempfile.TemporaryDirectory(prefix="mount_log_") as d:
            log = Path(d) / "mount.log"
            log.write_text("Cannot create WinFsp-FUSE file system\n",
                           encoding="utf-8")
            ok, text = M.wait_mount_started(proc, log, timeout=0)
        self.assertFalse(ok)
        self.assertIn("Cannot create WinFsp", text)

    def test_normal_mount_writes_log_instead_of_pipe(self):
        with tempfile.TemporaryDirectory(prefix="mount_log_") as d:
            log = Path(d) / "mount.log"
            proc = M.start_mount(
                [sys.executable, "-c", "print('hello-from-mount')"],
                log_path=log,
            )
            proc.wait(timeout=30)
            self.assertIsNone(proc.stdout)
            self.assertIn(
                "hello-from-mount", log.read_text(encoding="utf-8")
            )


class TestInstaller(unittest.TestCase):
    def test_msi_sha_matches_expected_size(self):
        self.assertEqual(len(M.WINFSP_MSI_SHA256), 64)
        self.assertGreater(M.WINFSP_MSI_SIZE, 1000000)

    def test_verify_msi_data(self):
        data = b"x" * 32
        good = hashlib.sha256(data).hexdigest().upper()
        self.assertTrue(
            M.verify_msi(data, good, len(data))
        )
        self.assertFalse(M.verify_msi(data, "0" * 64, len(data)))
        self.assertFalse(M.verify_msi(data, good, len(data) + 1))


class TestWinFspName(unittest.TestCase):
    @unittest.skipUnless(os.name == "nt", "Windows only")
    def test_dll_matches_architecture(self):
        cases = {
            "AMD64": "winfsp-x64.dll",
            "ARM64": "winfsp-a64.dll",
            "x86": "winfsp-x86.dll",
        }
        for machine, expected in cases.items():
            with mock.patch("platform.machine", return_value=machine):
                self.assertEqual(M.winfsp_dll_name(), expected)


class TestProcessLookup(unittest.TestCase):
    def test_find_mounts_uses_live_registry_entries(self):
        mounts = [
            {"pid": 1, "created": 10, "mountpoint": r"C:\m1"},
            {"pid": 2, "created": 20, "mountpoint": r"C:\m2"},
        ]
        with mock.patch.object(M, "load_mounts", return_value=mounts), \
             mock.patch.object(M, "process_alive", side_effect=[True, False]):
            found = M.find_mounts()
        self.assertEqual([m["pid"] for m in found], [1])

    def test_wrong_creation_time_is_not_killed(self):
        info = M._process_info(os.getpid())
        if not info:
            self.skipTest("WinAPI process info unavailable")
        with mock.patch.object(M, "_process_info", return_value=info):
            self.assertFalse(
                M.terminate_mount(
                    os.getpid(), "", "", int(info["created"]) + 1
                )
            )

    def test_foreign_exe_is_not_killed(self):
        info = M._process_info(os.getpid())
        if not info:
            self.skipTest("WinAPI process info unavailable")
        with mock.patch.object(M, "_process_info", return_value=info):
            self.assertFalse(
                M.terminate_mount(os.getpid(), "", "", int(info["created"]))
            )

    @unittest.skipUnless(os.name == "nt", "Windows only")
    def test_our_process_is_terminated(self):
        import shutil

        source = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "ping.exe"
        if not source.is_file():
            self.skipTest("ping.exe not found")
        with tempfile.TemporaryDirectory(prefix="mount_kill_") as d:
            exe = Path(d) / "zpaqfranz_dummy.exe"
            shutil.copyfile(source, exe)
            proc = subprocess.Popen(
                [str(exe), "-n", "30", "127.0.0.1"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            try:
                created = M.process_created(proc.pid)
                self.assertTrue(created)
                self.assertTrue(
                    M.terminate_mount(proc.pid, "", "", created)
                )
                proc.wait(timeout=20)
            finally:
                                                                        
                                                                        
                if proc.poll() is None:
                    proc.kill()
                    proc.wait(timeout=20)


class TestRegistry(unittest.TestCase):
    def test_add_remove_roundtrip(self):
        with tempfile.TemporaryDirectory(prefix="mount_reg_") as d:
            path = Path(d) / "state.json"
            with mock.patch.object(M, "state_path", return_value=path):
                M.add_mount({
                    "pid": 1, "archive": r"C:\a.zpaq",
                    "mountpoint": r"C:\mnt", "unmount_on_exit": True,
                })
                mounts = M.load_mounts()
                self.assertEqual(len(mounts), 1)
                self.assertEqual(mounts[0]["pid"], 1)
                M.remove_mount(1)
                self.assertEqual(M.load_mounts(), [])

    def test_state_file_may_be_missing(self):
        with tempfile.TemporaryDirectory(prefix="mount_reg_") as d:
            with mock.patch.object(M, "state_path", return_value=Path(d) / "no.json"):
                self.assertEqual(M.load_mounts(), [])

    def test_prune_drops_entries_whose_process_is_gone(self):
        mounts = [
            {"pid": 1, "archive": r"C:\a.zpaq", "mountpoint": r"C:\m1"},
            {"pid": 2, "archive": r"C:\b.zpaq", "mountpoint": r"C:\m2"},
        ]
        with mock.patch.object(M, "load_mounts", return_value=mounts), \
             mock.patch.object(M, "process_alive", side_effect=[True, False]), \
             mock.patch.object(M, "save_mounts") as save:
            kept = M.prune_mounts()
        self.assertEqual([m["pid"] for m in kept], [1])
        save.assert_called_once_with(kept)

    def test_prune_keeps_live_entries(self):
        mounts = [
            {"pid": 1, "archive": r"C:\a.zpaq", "mountpoint": r"C:\m1"},
        ]
        with mock.patch.object(M, "load_mounts", return_value=list(mounts)), \
             mock.patch.object(M, "process_alive", return_value=True), \
             mock.patch.object(M, "save_mounts") as save:
            kept = M.prune_mounts()
        self.assertEqual(kept, mounts)
        save.assert_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)
