from __future__ import annotations

import sys
import unittest
from datetime import date
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from ui import skins
from ui.new_year import (
    NEW_YEAR_SKINS,
    NewYearBar,
    apply_seasonal,
    is_new_year_skin,
    season_key,
)

_APP = QApplication.instance() or QApplication([])


class TestNewYearGraphics(unittest.TestCase):
    def tearDown(self):
        skins.set_current(skins.DEFAULT_SKIN)

    def test_festive_skins_are_known(self):
        self.assertEqual(
            set(NEW_YEAR_SKINS), {"new_year_night", "new_year_frost"})
        self.assertTrue(is_new_year_skin("new_year_night"))
        self.assertTrue(is_new_year_skin("new_year_frost"))
        self.assertFalse(is_new_year_skin(skins.DEFAULT_SKIN))

    def test_bar_does_not_intercept_mouse(self):
        bar = NewYearBar()
        self.assertTrue(bar.testAttribute(Qt.WA_TransparentForMouseEvents))
        bar.deleteLater()

    def test_bar_visible_only_for_festive_skins(self):
        bar = NewYearBar()
        bar.show()
        skins.set_current("new_year_night")
        bar.sync_visibility()
        self.assertFalse(bar.isHidden())

        skins.set_current("soft_azure")
        bar.sync_visibility()
        self.assertTrue(bar.isHidden())
        bar.deleteLater()

    def _render(self, name):
        skins.set_current(name)
        bar = NewYearBar()
        bar.resize(640, NewYearBar.HEIGHT)
        bar.show()
        _APP.processEvents()
        image = bar.grab().toImage()
        colors = {
            image.pixel(x, y)
            for y in range(image.height())
            for x in range(image.width())
        }
        bar.deleteLater()
        return image, colors

    def test_animation_runs_only_for_festive_skin(self):
        bar = NewYearBar()
        skins.set_current("new_year_night")
        bar.sync_visibility()
        self.assertTrue(
            bar.is_animating(), "на новогодней теме мерцание не запустилось")

        skins.set_current("soft_azure")
        bar.sync_visibility()
        self.assertFalse(
            bar.is_animating(), "мерцание продолжает работать без новогодней темы")
        bar.deleteLater()

    def test_bulbs_twinkle_over_time(self):
        skins.set_current("new_year_night")
        bar = NewYearBar()
        bar.resize(640, NewYearBar.HEIGHT)
        bar.show()
        bar.phase = 0
        first = bar.grab().toImage()
        bar.advance()
        second = bar.grab().toImage()

        diff = sum(
            1
            for y in range(first.height())
            for x in range(first.width())
            if first.pixel(x, y) != second.pixel(x, y)
        )
        self.assertGreater(
            diff, 20, "кадры мерцания не отличаются — лампочки не мигают")
        bar.deleteLater()

    def test_graphics_render_and_follow_theme(self):
        night, night_colors = self._render("new_year_night")
        frost, frost_colors = self._render("new_year_frost")

        self.assertGreater(
            len(night_colors), 4,
            "новогодняя полоса отрисовалась почти одним цветом")
        self.assertGreater(
            len(frost_colors), 4,
            "морозная полоса отрисовалась почти одним цветом")

        diff = sum(
            1
            for y in range(night.height())
            for x in range(night.width())
            if night.pixel(x, y) != frost.pixel(x, y)
        )
        self.assertGreater(
            diff, 200,
            "графика не перекрашивается вместе с темой")


class TestSeasonalDefault(unittest.TestCase):
    def test_season_window(self):
        self.assertIsNone(season_key(date(2026, 12, 24)))
        self.assertEqual(season_key(date(2026, 12, 25)), 2026)
        self.assertEqual(season_key(date(2026, 12, 31)), 2026)
        self.assertEqual(season_key(date(2027, 1, 1)), 2026)
        self.assertEqual(season_key(date(2027, 1, 7)), 2026)
        self.assertIsNone(season_key(date(2027, 1, 8)))
        self.assertIsNone(season_key(date(2027, 6, 1)))
        self.assertIsNone(season_key(date(2026, 11, 30)))

    def test_default_skin_switches_once(self):
        cfg = SimpleNamespace(skin="soft_azure", new_year_year=0)
        self.assertTrue(apply_seasonal(cfg, date(2026, 12, 25)))
        self.assertEqual(cfg.skin, "new_year_night")
        self.assertEqual(cfg.new_year_year, 2026)
        self.assertFalse(apply_seasonal(cfg, date(2026, 12, 27)))
        self.assertEqual(cfg.skin, "new_year_night")

    def test_any_theme_switches_to_new_year_night(self):
        for name in skins.skin_names():
            cfg = SimpleNamespace(skin=name, new_year_year=0)
            self.assertTrue(
                apply_seasonal(cfg, date(2026, 12, 25)), "тема " + name)
            self.assertEqual(cfg.skin, "new_year_night", "тема " + name)
            self.assertEqual(cfg.new_year_year, 2026, "тема " + name)

    def test_user_choice_survives_rest_of_season(self):
        cfg = SimpleNamespace(skin="catppuccin_mocha", new_year_year=0)
        self.assertTrue(apply_seasonal(cfg, date(2026, 12, 25)))
        self.assertEqual(cfg.skin, "new_year_night")
        cfg.skin = "deep_black"
        self.assertFalse(apply_seasonal(cfg, date(2026, 12, 29)))
        self.assertEqual(cfg.skin, "deep_black")
        cfg.skin = "soft_azure"
        self.assertFalse(apply_seasonal(cfg, date(2027, 1, 3)))
        self.assertEqual(cfg.skin, "soft_azure")

    def test_switches_again_next_season(self):
        cfg = SimpleNamespace(skin="soft_azure", new_year_year=2026)
        self.assertTrue(apply_seasonal(cfg, date(2027, 12, 25)))
        self.assertEqual(cfg.skin, "new_year_night")
        self.assertEqual(cfg.new_year_year, 2027)

    def test_custom_skin_is_replaced_once_then_kept(self):
        cfg = SimpleNamespace(skin="catppuccin_mocha", new_year_year=0)
        self.assertTrue(apply_seasonal(cfg, date(2026, 12, 26)))
        self.assertEqual(cfg.skin, "new_year_night")
        self.assertEqual(cfg.new_year_year, 2026)
        cfg.skin = "catppuccin_mocha"
        self.assertFalse(apply_seasonal(cfg, date(2026, 12, 28)))
        self.assertEqual(cfg.skin, "catppuccin_mocha")

    def test_outside_season_leaves_config_alone(self):
        cfg = SimpleNamespace(skin="soft_azure", new_year_year=0)
        self.assertFalse(apply_seasonal(cfg, date(2026, 12, 20)))
        self.assertEqual(cfg.skin, "soft_azure")
        self.assertEqual(cfg.new_year_year, 0)

    def test_missing_marker_field_is_tolerated(self):
        cfg = SimpleNamespace(skin="soft_azure")
        self.assertTrue(apply_seasonal(cfg, date(2026, 12, 25)))
        self.assertEqual(cfg.skin, "new_year_night")
        self.assertEqual(cfg.new_year_year, 2026)


class TestSeasonPersistence(unittest.TestCase):
    def setUp(self):
        import tempfile

        self._dir = tempfile.mkdtemp(prefix="zpaq_ny_test_")
        self.path = Path(self._dir) / "cfg.json"

    def tearDown(self):
        import shutil

        shutil.rmtree(self._dir, ignore_errors=True)

    def test_marker_survives_restart(self):
        from core import config

        config.save(config.Settings(skin="soft_azure"), self.path)
        first = config.load(self.path)
        self.assertTrue(apply_seasonal(first, date(2026, 12, 26)))
        config.save(first, self.path)

        second = config.load(self.path)
        self.assertEqual(second.skin, "new_year_night")
        self.assertEqual(second.new_year_year, 2026)
        self.assertFalse(apply_seasonal(second, date(2027, 1, 3)))
        self.assertEqual(second.skin, "new_year_night")


class TestStartupWiring(unittest.TestCase):
    def test_seasonal_switch_runs_before_theme_is_applied(self):
        source = (ROOT / "main.py").read_text(encoding="utf-8")
        self.assertIn("from ui.new_year import apply_seasonal", source)
        start = source.index("apply_seasonal(cfg)")
        saved = source.index("_save_cfg(cfg)", start)
        applied = source.index("apply_theme(app, cfg.skin)", start)
        self.assertLess(saved, applied)


if __name__ == "__main__":
    unittest.main()
