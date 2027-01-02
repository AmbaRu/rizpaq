from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

README = ROOT / "README.md"
UPDATE_NOTES = ROOT / "UPDATE-3.9.0.md"
SITE_URL = "https://www.francocorbelli.it/zpaqfranz/home.html"
COMMANDS_URL = "https://github.com/fcorbelli/zpaqfranz/wiki/Command"
ENGINE = ROOT / "zpaqfranz.exe"


def _section(text: str, heading: str) -> str:
    start = text.index(heading)
    rest = text[start + len(heading):]
    ends = [
        pos
        for marker in ("\n## ", "\n# ", "\n---")
        if (pos := rest.find(marker)) != -1
    ]
    if ends:
        rest = rest[: min(ends)]
    return rest


class TestReadmeWithoutRizpaq(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = README.read_text(encoding="utf-8")

    def test_english_section_says_rizpaq_is_optional(self):
        section = _section(self.text, "## Rizpaq is optional")
        low = section.lower()
        self.assertIn("standard", low)
        self.assertIn("without rizpaq", low)
        self.assertIn("convenience", low)

    def test_english_section_has_links_and_extract_commands(self):
        section = _section(self.text, "## Rizpaq is optional")
        self.assertIn(SITE_URL, section)
        self.assertIn(COMMANDS_URL, section)
        self.assertIn("zpaqfranz x", section)
        self.assertIn("-to", section)
        self.assertIn("FRANZKEY", section)
        self.assertIn("doc/restore.md", section)

    def test_russian_section_says_rizpaq_is_optional(self):
        section = _section(self.text, "## Rizpaq можно не использовать")
        low = section.lower()
        self.assertIn("надстройка", low)
        self.assertIn("без rizpaq", low)
        self.assertIn("удобств", low)

    def test_russian_section_has_links_and_extract_commands(self):
        section = _section(self.text, "## Rizpaq можно не использовать")
        self.assertIn(SITE_URL, section)
        self.assertIn(COMMANDS_URL, section)
        self.assertIn("zpaqfranz x", section)
        self.assertIn("-to", section)
        self.assertIn("FRANZKEY", section)
        self.assertIn("doc/restore.md", section)


class TestUpdateNotesFile(unittest.TestCase):
    def test_update_notes_cover_new_features_in_both_languages(self):
        self.assertTrue(UPDATE_NOTES.is_file())
        text = UPDATE_NOTES.read_text(encoding="utf-8")
        self.assertGreaterEqual(text.count("Rizpaq 3.9.0"), 2)
        for needle in (
            "Disk images",
            "SFTP",
            "surface",
            "SSD",
            "Образы дисков",
            "поверхности",
            "SSD",
            "without Rizpaq",
            "Rizpaq можно не использовать",
        ):
            with self.subTest(needle=needle):
                self.assertIn(needle, text)


@unittest.skipUnless(ENGINE.is_file(), "zpaqfranz.exe not found")
class TestReadmeCommandsWithEngine(unittest.TestCase):
    def _run(self, args, cwd, env=None):
        return subprocess.run(
            [str(ENGINE), *args],
            cwd=cwd,
            capture_output=True,
            timeout=60,
            env=env,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )

    def _assert_ok(self, args, cwd, env=None):
        res = self._run(args, cwd, env=env)
        self.assertEqual(
            res.returncode, 0,
            res.stdout.decode("utf-8", "replace")
            + res.stderr.decode("utf-8", "replace"),
        )

    def test_readme_list_check_and_extract_commands(self):
        with tempfile.TemporaryDirectory() as td:
            work = Path(td)
            data = work / "file.txt"
            data.write_text("version one", encoding="utf-8")
            self._assert_ok(["a", "backup.zpaq", "file.txt", "-eng"], work)
            data.write_text("version two changed", encoding="utf-8")
            self._assert_ok(["a", "backup.zpaq", "file.txt", "-eng"], work)

            for cmd in ("l", "i", "t"):
                with self.subTest(command=cmd):
                    self._assert_ok([cmd, "backup.zpaq", "-eng"], work)

            self._assert_ok(
                ["x", "backup.zpaq", "-to", "restore_latest", "-eng"], work
            )
            self.assertEqual(
                (work / "restore_latest" / "file.txt").read_text(encoding="utf-8"),
                "version two changed",
            )

            self._assert_ok(
                [
                    "x", "backup.zpaq", "-to", "restore_until",
                    "-until", "1", "-eng",
                ],
                work,
            )
            self.assertEqual(
                (work / "restore_until" / "file.txt").read_text(encoding="utf-8"),
                "version one",
            )

            self._assert_ok(
                ["x", "backup.zpaq", "-to", "restore_all", "-all", "-eng"], work
            )
            restored = {
                p.read_text(encoding="utf-8")
                for p in (work / "restore_all").rglob("file.txt")
            }
            self.assertEqual(restored, {"version one", "version two changed"})

    def test_readme_encrypted_extract_with_franzkey(self):
        with tempfile.TemporaryDirectory() as td:
            work = Path(td)
            (work / "secret.txt").write_text("secret data", encoding="utf-8")
            self._assert_ok(
                ["a", "enc.zpaq", "secret.txt", "-key", "secret", "-eng"], work
            )
            env = dict(os.environ)
            env["FRANZKEY"] = "secret"
            self._assert_ok(["x", "enc.zpaq", "-to", "restore", "-eng"], work, env)
            self.assertEqual(
                (work / "restore" / "secret.txt").read_text(encoding="utf-8"),
                "secret data",
            )


if __name__ == "__main__":
    unittest.main()
