from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core import sftp_ops
from core.zpaq_cli import mask_secrets


class TestSftpCommands(unittest.TestCase):
    def test_upload_command(self):
        cmd = sftp_ops.build_sftp_upload_cmd(
            "zpaq", "D:/a.zpaq", "/backup/dir/",
            "example.com", "user", password="pw", port=2222,
        )
        self.assertEqual(cmd[:5], ["zpaq", "sftp", "upload", "D:/a.zpaq", "/backup/dir/"])
        self.assertEqual(cmd[cmd.index("-host") + 1], "example.com")
        self.assertEqual(cmd[cmd.index("-user") + 1], "user")
        self.assertEqual(cmd[cmd.index("-password") + 1], "pw")
        self.assertEqual(cmd[cmd.index("-port") + 1], "2222")

    def test_default_port_is_omitted_and_ssh_key_supported(self):
        cmd = sftp_ops.build_sftp_upload_cmd(
            "zpaq", "D:/a.zpaq", "/backup",
            "example.com", "user", ssh_key="D:/key.ppk",
        )
        self.assertNotIn("-port", cmd)
        self.assertEqual(cmd[cmd.index("-ssh") + 1], "D:/key.ppk")

    def test_verify_uses_remote_file_path(self):
        cmd = sftp_ops.build_sftp_verify_cmd(
            "zpaq", "D:/dir/a.zpaq", "/backup/",
            "example.com", "user", password="pw",
        )
        self.assertEqual(cmd[:4], ["zpaq", "sftp", "verify", "D:/dir/a.zpaq"])
        self.assertEqual(cmd[4], "/backup/a.zpaq")

    def test_remote_file_path_normalizes_slashes(self):
        self.assertEqual(
            sftp_ops.remote_file_path("/backup/", "D:/data/a.zpaq"),
            "/backup/a.zpaq",
        )
        self.assertEqual(
            sftp_ops.remote_file_path("/backup", "a.zpaq"),
            "/backup/a.zpaq",
        )

    def test_validation_reports_missing_fields(self):
        missing = sftp_ops.validate_settings(
            host="", user="", local_file="", remote_dir="",
            password=None, ssh_key=None,
        )
        self.assertIn("host", missing)
        self.assertIn("user", missing)
        self.assertIn("local_file", missing)
        self.assertIn("remote_dir", missing)
        self.assertIn("auth", missing)

    def test_validation_accepts_complete_settings(self):
        self.assertEqual(
            sftp_ops.validate_settings(
                host="h", user="u", local_file="D:/a.zpaq",
                remote_dir="/backup", password="pw", ssh_key=None,
            ),
            [],
        )

    def test_password_is_masked_in_logs(self):
        cmd = sftp_ops.build_sftp_upload_cmd(
            "zpaq", "D:/a.zpaq", "/backup",
            "example.com", "user", password="topsecret",
        )
        masked = mask_secrets(cmd)
        self.assertNotIn("topsecret", masked)
        self.assertIn("***", masked)


if __name__ == "__main__":
    unittest.main()
