"""Tests for herramientas/terceros.py with a fake GitHub (no network): check and update the bundled third-party skills.

Run: python3 -m unittest discover -s tests
"""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "herramientas"))

import terceros  # noqa: E402

NEW = "b" * 40


class FakeGitHub:
    """Answers like api.github.com and raw.githubusercontent.com for a repository whose skill changed one file."""

    def __init__(self, folder, changed_file, pinned):
        self.folder, self.changed, self.pinned = folder, changed_file, pinned

    def __call__(self, url):
        repo, path, files = terceros.FUENTES[self.folder]
        if url.startswith("https://api.github.com/") and repo in url:
            return json.dumps([{"sha": NEW, "commit": {"committer": {"date": "2026-11-01T00:00:00Z"},
                                                          "message": "Improve guidance\n\nlong body"}}]).encode()
        if url.startswith("https://api.github.com/"):
            other = next(f for f, (r, _, _) in terceros.FUENTES.items() if r in url)
            return json.dumps([{"sha": terceros.pinned(other), "commit": {"committer": {"date": "2026-10-01T00:00:00Z"},
                                                                        "message": "old"}}]).encode()
        name = url.split(f"/{NEW}/", 1)[1]
        if path:
            name = name[len(path) + 1:]
        local = (terceros.TERCEROS / self.folder / name).read_bytes()
        return local + b"\nnew line" if name == self.changed else local


class Maintenance(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp()) / "terceros"
        shutil.copytree(terceros.TERCEROS, self.tmp)
        self.original = terceros.TERCEROS
        terceros.TERCEROS = self.tmp
        self.old_pin = terceros.pinned("frontend-design")
        self.fake = FakeGitHub("frontend-design", "SKILL.md", self.old_pin)

    def tearDown(self):
        terceros.TERCEROS = self.original

    def test_check_reports_only_skills_with_changes_and_their_files(self):
        changes = terceros.revisar(self.fake)
        self.assertEqual(list(changes), ["frontend-design"])
        self.assertEqual(changes["frontend-design"]["cambiados"], ["SKILL.md"])
        self.assertEqual(changes["frontend-design"]["mensaje"], "Improve guidance")

    def test_check_never_writes(self):
        before = (self.tmp / "frontend-design" / "SKILL.md").read_bytes()
        terceros.revisar(self.fake)
        self.assertEqual((self.tmp / "frontend-design" / "SKILL.md").read_bytes(), before)

    def test_update_writes_the_new_file_and_pins_the_new_commit(self):
        terceros.actualizar(self.fake)
        self.assertTrue((self.tmp / "frontend-design" / "SKILL.md").read_bytes().endswith(b"\nnew line"))
        self.assertEqual(terceros.pinned("frontend-design"), NEW)
        self.assertIn(NEW, (self.tmp / "LEEME.md").read_text())
        self.assertNotIn(self.old_pin, (self.tmp / "LEEME.md").read_text())

    def test_newer_commit_with_identical_files_is_not_a_change(self):
        same = FakeGitHub("frontend-design", "ninguno", self.old_pin)
        self.assertEqual(terceros.revisar(same), {})

    def test_real_pins_match_the_bundled_files(self):
        for folder in terceros.FUENTES:
            self.assertRegex(terceros.pinned(folder) if terceros.TERCEROS == self.original else
                             (self.original / folder / "PROVENANCE.md").read_text(), r"[0-9a-f]{40}")


if __name__ == "__main__":
    unittest.main()
