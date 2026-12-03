                       








from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.scheduler import ELEVATION_REQUIRED_KEY              
from ui.i18n import set_language, tr              
from ui.schedule_messages import schedule_error_detail              


class TestScheduleErrorDetail(unittest.TestCase):
    def setUp(self):
        set_language("ru", notify=False)
        self.addCleanup(set_language, "en", notify=False)

    def test_elevation_key_is_translated(self):
        self.assertEqual(
            schedule_error_detail(ELEVATION_REQUIRED_KEY),
            tr(ELEVATION_REQUIRED_KEY),
        )

    def test_unknown_text_is_returned_as_is(self):
        self.assertEqual(schedule_error_detail("boom"), "boom")

    def test_empty_stays_empty(self):
        self.assertEqual(schedule_error_detail(""), "")


if __name__ == "__main__":
    unittest.main()
