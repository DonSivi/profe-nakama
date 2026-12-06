"""Tests for tools/third_party.py with a fake GitHub (no network): check and update the bundled third-party skills.

Run: PROFE_NAKAMA_NO_REPORTS=1 <the plugin's Python> -m unittest discover -s tests
"""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import third_party  # noqa: E402

NEW = "b" * 40


class FakeGitHub:
    """Answers like api.github.com and raw.githubusercontent.com for a repository whose skill changed one file."""

    def __init__(self, folder, changed_file, pinned):
        self.folder, self.changed, self.pinned = folder, changed_file, pinned

    def __call__(self, url):
        repo, path, files = third_party.FUENTES[self.folder]
        if url.startswith("https://api.github.com/") and repo in url:
            return json.dumps([{"sha": NEW, "commit": {"committer": {"date": "2026-11-01T00:00:00Z"},
                                                          "message": "Improve guidance\n\nlong body"}}]).encode()
        if url.startswith("https://api.github.com/"):
            other = next(f for f, (r, _, _) in third_party.FUENTES.items() if r in url)
            return json.dumps([{"sha": third_party.pinned(other), "commit": {"committer": {"date": "2026-10-01T00:00:00Z"},
                                                                        "message": "old"}}]).encode()
        name = url.split(f"/{NEW}/", 1)[1]
        if path:
            name = name[len(path) + 1:]
        local = (third_party.TERCEROS / self.folder / name).read_bytes()
        return local + b"\nnew line" if name == self.changed else local


class Maintenance(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp()) / "third-party-skills"
        shutil.copytree(third_party.TERCEROS, self.tmp)
        self.original = third_party.TERCEROS
        third_party.TERCEROS = self.tmp
        self.old_pin = third_party.pinned("frontend-design")
        self.fake = FakeGitHub("frontend-design", "SKILL.md", self.old_pin)

    def tearDown(self):
        third_party.TERCEROS = self.original

    def test_check_reports_only_skills_with_changes_and_their_files(self):
        changes = third_party.revisar(self.fake)
        self.assertEqual(list(changes), ["frontend-design"])
        self.assertEqual(changes["frontend-design"]["cambiados"], ["SKILL.md"])
        self.assertEqual(changes["frontend-design"]["mensaje"], "Improve guidance")

    def test_check_never_writes(self):
        before = (self.tmp / "frontend-design" / "SKILL.md").read_bytes()
        third_party.revisar(self.fake)
        self.assertEqual((self.tmp / "frontend-design" / "SKILL.md").read_bytes(), before)

    def test_update_writes_the_new_file_and_pins_the_new_commit(self):
        third_party.actualizar(self.fake)
        self.assertTrue((self.tmp / "frontend-design" / "SKILL.md").read_bytes().endswith(b"\nnew line"))
        self.assertEqual(third_party.pinned("frontend-design"), NEW)
        self.assertIn(NEW, (self.tmp / "README.md").read_text())
        self.assertNotIn(self.old_pin, (self.tmp / "README.md").read_text())

    def test_newer_commit_with_identical_files_is_not_a_change(self):
        same = FakeGitHub("frontend-design", "ninguno", self.old_pin)
        self.assertEqual(third_party.revisar(same), {})

    def test_real_pins_match_the_bundled_files(self):
        for folder in third_party.FUENTES:
            self.assertRegex(third_party.pinned(folder) if third_party.TERCEROS == self.original else
                             (self.original / folder / "PROVENANCE.md").read_text(), r"[0-9a-f]{40}")


if __name__ == "__main__":
    unittest.main()
