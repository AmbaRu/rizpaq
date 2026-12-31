from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core import zpaq_cli as ZC


class TestEnvSecretExtraction(unittest.TestCase):
    def test_key_and_franzen_move_to_env(self):
        cmd = ["zpaqfranz", "a", "a.zpaq", "-key", "secret",
               "-franzen", "frzpass", "-key2", "newpass"]
        clean, env = ZC.extract_env_secrets(cmd)
        self.assertEqual(clean, ["zpaqfranz", "a", "a.zpaq", "-key2", "newpass"])
        self.assertEqual(env, {"FRANZKEY": "secret", "FRANZFRANZEN": "frzpass"})

    def test_dot_and_trailing_flags_stay(self):
        cmd = ["zpaqfranz", "a", "a.zpaq", "-key", ".", "-key"]
        clean, env = ZC.extract_env_secrets(cmd)
        self.assertEqual(clean, cmd)
        self.assertEqual(env, {})

    def test_keyfile_stays(self):
        cmd = ["zpaqfranz", "a", "a.zpaq", "-key", "secret",
               "-keyfile", "F.key"]
        clean, env = ZC.extract_env_secrets(cmd)
        self.assertEqual(clean, ["zpaqfranz", "a", "a.zpaq", "-keyfile", "F.key"])
        self.assertEqual(env, {"FRANZKEY": "secret"})

    def test_empty_and_none_safe(self):
        self.assertEqual(ZC.extract_env_secrets([]), ([], {}))
        self.assertEqual(ZC.extract_env_secrets(None), ([], {}))


class TestRunZpaqEnv(unittest.TestCase):
    def test_secrets_passed_without_touching_global_environ(self):
        before = os.environ.copy()
        cmd = ["zpaqfranz", "a", "a.zpaq", "-key", "secret"]
        with mock.patch.object(ZC, "rewrite_cmd",
                               side_effect=lambda c: (list(c), None, [])), \
             mock.patch.object(ZC, "drop_substitutes", lambda *a: None), \
             mock.patch.object(ZC, "_run_prepared", return_value=(0, "ok")) as run:
            ZC.run_zpaq(cmd)
        passed_cmd, _cwd, _cancel, _set_proc, env, _priority = run.call_args.args
        self.assertEqual(passed_cmd, ["zpaqfranz", "a", "a.zpaq"])
        self.assertEqual(env, {"FRANZKEY": "secret"})
        self.assertEqual(os.environ, before)


if __name__ == "__main__":
    unittest.main()
