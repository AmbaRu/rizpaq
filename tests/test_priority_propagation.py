from __future__ import annotations

import os
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import core.zpaq_cli as zc
from workers.streaming import StreamingZpaqThread

CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
BELOW_NORMAL = getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0x00004000)


class _FakeStdout:
    def __init__(self):
        self._done = False

    def fileno(self):
        return 0

    def read(self, n=4096):
        if self._done:
            return b""
        self._done = True
        return b"done\n"


class _FakeProc:
    def __init__(self, cmd, **kwargs):
        self.cmd = cmd
        self.kwargs = kwargs
        self.stdout = _FakeStdout()
        self.returncode = 0

    def poll(self):
        return 0

    def wait(self, timeout=None):
        return 0


@unittest.skipUnless(os.name == "nt", "creationflags только на Windows")
class TestRunZpaqPriority(unittest.TestCase):
    def _run(self, **kwargs):
        captured = {}

        def make_proc(cmd, **kw):
            captured.update(kw)
            return _FakeProc(cmd, **kw)

        with mock.patch.object(zc.subprocess, "Popen", side_effect=make_proc), \
                mock.patch("os.set_blocking"), \
                mock.patch.object(zc, "wait_bounded", return_value=0):
            zc.run_zpaq(["zpaq", "a", "x.zpaq"], **kwargs)
        return captured

    def test_priority_reaches_popen(self):
        captured = self._run(priority="below")
        self.assertEqual(
            captured["creationflags"], CREATE_NO_WINDOW | BELOW_NORMAL
        )

    def test_default_priority_keeps_create_no_window(self):
        captured = self._run()
        self.assertEqual(captured["creationflags"], CREATE_NO_WINDOW)


@unittest.skipUnless(os.name == "nt", "creationflags только на Windows")
class TestStreamingPriority(unittest.TestCase):
    def test_thread_defaults_to_normal(self):
        thread = StreamingZpaqThread(["zpaq"])
        self.assertEqual(thread.priority, "normal")

    def test_thread_normalises_alias(self):
        thread = StreamingZpaqThread(["zpaq"], priority="idle")
        self.assertEqual(thread.priority, "low")

    def test_thread_kwargs_carry_flags(self):
        thread = StreamingZpaqThread(["zpaq"], priority="below")
        self.assertEqual(
            thread._popen_kwargs()["creationflags"],
            CREATE_NO_WINDOW | BELOW_NORMAL,
        )


if __name__ == "__main__":
    unittest.main()
