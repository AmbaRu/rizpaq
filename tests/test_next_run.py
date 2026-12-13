from __future__ import annotations

import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.next_run import minutes_until, parse_next_run


class TestParseNextRun(unittest.TestCase):
    def test_russian_datetime(self):
        self.assertEqual(
            parse_next_run("13.12.2026 02:00"),
            datetime(2026, 12, 13, 2, 0),
        )

    def test_iso_datetime(self):
        self.assertEqual(
            parse_next_run("2026-12-13 02:00:00"),
            datetime(2026, 12, 13, 2, 0),
        )

    def test_empty_is_none(self):
        self.assertIsNone(parse_next_run(""))
        self.assertIsNone(parse_next_run("N/A"))


class TestMinutesUntil(unittest.TestCase):
    def test_rounds_up(self):
        now = datetime(2026, 12, 13, 1, 48, 30)
        target = now + timedelta(minutes=12) - timedelta(seconds=10)
        self.assertEqual(minutes_until(target, now), 12)

    def test_past_is_zero(self):
        now = datetime(2026, 12, 13, 2, 0)
        self.assertEqual(minutes_until(now - timedelta(minutes=5), now), 0)

    def test_none_is_none(self):
        self.assertIsNone(minutes_until(None))
