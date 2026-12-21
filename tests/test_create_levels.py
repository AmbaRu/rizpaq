from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


class LevelCatalogTest(unittest.TestCase):
    def test_zstd_levels_are_available(self):
        from ui.archive_create_dialog import LEVEL_ARGS

        self.assertEqual(LEVEL_ARGS.get("m6"), ["-m6"])
        self.assertEqual(LEVEL_ARGS.get("m7"), ["-m7"])
        self.assertEqual(LEVEL_ARGS.get("m8l"), ["-m8l"])
        self.assertEqual(LEVEL_ARGS.get("m9"), ["-m9"])

    def test_zstd_presets_are_available(self):
        from ui.archive_create_dialog import LEVEL_ARGS

        self.assertEqual(LEVEL_ARGS.get("fast"), ["-fast"])
        self.assertEqual(LEVEL_ARGS.get("good"), ["-good"])
        self.assertEqual(LEVEL_ARGS.get("xl"), ["-xl"])

    def test_every_combo_item_has_args(self):
        from ui.archive_create_dialog import LEVEL_ARGS, LEVEL_ITEMS

        keys = [key for key, _ in LEVEL_ITEMS]
        self.assertIn("method", keys)
        for key in keys:
            if key == "method":
                continue
            self.assertIn(
                key, LEVEL_ARGS,
                f"для пункта {key} нет ключей командной строки",
            )

    def test_default_is_recommended_zstd(self):
        from ui.archive_create_dialog import DEFAULT_LEVEL_KEY, LEVEL_ITEMS

        self.assertEqual(DEFAULT_LEVEL_KEY, "m8l")
        keys = [key for key, _ in LEVEL_ITEMS]
        self.assertIn(DEFAULT_LEVEL_KEY, keys)

    def test_legacy_levels_still_present(self):
        from ui.archive_create_dialog import LEVEL_ARGS, LEVEL_ITEMS

        keys = [key for key, _ in LEVEL_ITEMS]
        for legacy in ("m0", "m1", "m2", "m3", "m4", "m5"):
            self.assertIn(legacy, keys)
            self.assertIn(legacy, LEVEL_ARGS)

    def test_level_labels_translated_everywhere(self):
        import json

        from ui.archive_create_dialog import LEVEL_ITEMS

        locales = ROOT / "locales"
        langs = ("de", "en", "es", "fr", "it", "ja", "ko", "pl", "pt", "ru",
                 "tr", "zh")
        scale_keys = ["create.lvl_suffix"]
        for grade in ("none", "weak", "medium", "strong", "max"):
            scale_keys.append(f"create.lvl_ratio_{grade}")
        for grade in ("veryfast", "fast", "medium", "slow", "veryslow"):
            scale_keys.append(f"create.lvl_speed_{grade}")
        problems = []
        for lang in langs:
            strings = json.loads(
                (locales / f"{lang}.json").read_text(encoding="utf-8")
            )["strings"]
            for _key, label_key in LEVEL_ITEMS:
                if label_key not in strings:
                    problems.append(f"{lang}: {label_key}")
            for key in scale_keys:
                if not strings.get(key):
                    problems.append(f"{lang}: {key}")
        self.assertEqual(
            problems, [],
            "нет подписи уровня во всех языках:\n" + "\n".join(problems),
        )

    def test_level_labels_explain_ratio_and_speed(self):
        from ui.archive_create_dialog import (
            LEVEL_ITEMS, LEVEL_SCALE, level_label,
        )
        from ui.i18n import set_language, tr

        set_language("en")
        base = level_label("method")
        self.assertEqual(base, tr("create.level_method"))
        for key, _label_key in LEVEL_ITEMS:
            if key == "method":
                continue
            ratio, speed = LEVEL_SCALE[key]
            label = level_label(key)
            self.assertIn(tr(f"create.lvl_ratio_{ratio}"), label, key)
            self.assertIn(tr(f"create.lvl_speed_{speed}"), label, key)

    def test_level_labels_not_mangled(self):
        import json

        from ui.archive_create_dialog import LEVEL_ITEMS

        locales = ROOT / "locales"
        langs = ("de", "en", "es", "fr", "it", "ja", "ko", "pl", "pt", "ru",
                 "tr", "zh")
        problems = []
        for lang in langs:
            strings = json.loads(
                (locales / f"{lang}.json").read_text(encoding="utf-8")
            )["strings"]
            for _key, label_key in LEVEL_ITEMS:
                value = strings.get(label_key, "")
                if "?" in value:
                    problems.append(f"{lang}: {label_key} = {value!r}")
        self.assertEqual(
            problems, [],
            "подписи уровней повреждены (вопросительные знаки):\n"
            + "\n".join(problems),
        )

    def test_fast_label_describes_fast_zstd_not_level_three(self):
        import json

        locales = ROOT / "locales"
        langs = ("de", "en", "es", "fr", "it", "ja", "ko", "pl", "pt", "ru",
                 "tr", "zh")
        problems = []
        for lang in langs:
            strings = json.loads(
                (locales / f"{lang}.json").read_text(encoding="utf-8")
            )["strings"]
            value = strings.get("create.level_fast", "")
            if "zstd 3" in value:
                problems.append(f"{lang}: {value!r}")
        self.assertEqual(
            problems, [],
            "fast описан как zstd уровня 3 вместо быстрого zstd:\n"
            + "\n".join(problems),
        )


    def test_levels_sorted_by_ratio_then_speed(self):
        from ui.archive_create_dialog import LEVEL_ITEMS, LEVEL_SCALE

        ratio_order = {"none": 0, "weak": 1, "medium": 2, "strong": 3, "max": 4}
        speed_order = {"veryfast": 0, "fast": 1, "medium": 2, "slow": 3,
                       "veryslow": 4}
        ordered = [key for key, _label in LEVEL_ITEMS if key in LEVEL_SCALE]
        ranks = [
            (ratio_order[LEVEL_SCALE[key][0]], speed_order[LEVEL_SCALE[key][1]])
            for key in ordered
        ]
        self.assertEqual(
            ranks, sorted(ranks),
            "уровни не отсортированы по сжатию и скорости: " + repr(ordered),
        )
        self.assertEqual(LEVEL_ITEMS[-1][0], "method")


if __name__ == "__main__":
    unittest.main()
