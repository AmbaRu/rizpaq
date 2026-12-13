from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


class TestDeferredEngineChecks(unittest.TestCase):
    def _init_body(self) -> str:
        source = (ROOT / "ui" / "main_window.py").read_text(encoding="utf-8")
        start = source.index("    def __init__(self):")
        end = source.index("    def _verify_engines", start)
        return source[start:end]

    def test_engines_are_not_checked_synchronously(self):
        body = self._init_body()
        self.assertNotIn("self._verify_zpaq()", body)
        self.assertNotIn("self._verify_7z()", body)

    def test_engines_are_checked_from_event_loop(self):
        body = self._init_body()
        self.assertIn("QTimer.singleShot(0, self._verify_engines)", body)

    def test_verify_engines_calls_both_checks(self):
        source = (ROOT / "ui" / "main_window.py").read_text(encoding="utf-8")
        start = source.index("    def _verify_engines")
        end = source.index("    def _choose_profile_on_first_run", start)
        body = source[start:end]
        self.assertIn("self._verify_zpaq()", body)
        self.assertIn("self._verify_7z()", body)


class TestPackaging(unittest.TestCase):
    def test_spec_drops_unused_qt_modules(self):
        source = (ROOT / "Rizpaq.spec").read_text(encoding="utf-8").lower()
        for name in ("qt6qml.dll", "qt6quick.dll", "qt6pdf.dll"):
            self.assertIn(name, source)
        self.assertIn("a.binaries = [", source)


class TestNoConsoleNoise(unittest.TestCase):
    def test_temp_cleanup_does_not_print(self):
        source = (ROOT / "main.py").read_text(encoding="utf-8")
        start = source.index("from core.temp_cleanup import cleanup_stale_temp")
        body = source[start:start + 400]
        self.assertNotIn("print(", body)
        self.assertNotIn("stale temp dir", body)


if __name__ == "__main__":
    unittest.main()
