"""Tests for the version check when a job is resumed (scripts/versions.py) and the AI mark in the stamp (stamp.py).

Creator, 2026-11-02: one version number for the whole project; the first two numbers change only with the core (every
AI), the third one also with a change of one AI, and each version says whom it is for: «(claude)», «(codex)»,
«(gemini)» or «(profe-nakama)» for all. Every document records the AI that made it. When a job is resumed, a different
rules level (first two numbers) offers chopper's review; a later third number meant for this AI or for all runs the
automatic checks silently; anything else says nothing.

Run: PROFE_NAKAMA_NO_REPORTS=1 <the plugin's Python> -m unittest discover -s tests
"""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "plugins" / "profe-nakama" / "scripts"))

from docx import Document  # noqa: E402

import stamp  # noqa: E402
import versions  # noqa: E402

CHANGELOG = """# Registro de versiones

## 1.1.0 (profe-nakama)
- regla nueva

## 1.0.3 (codex)
- modelos de Codex

## 1.0.2 (claude)
- ajuste de Claude

## 1.0.1 (profe-nakama)
- arreglo de un generador

## 1.0.0 (profe-nakama)
- primera versión
"""


class Scopes(unittest.TestCase):
    def test_each_version_says_whom_it_is_for(self):
        self.assertEqual(versions.scopes(CHANGELOG), {"1.1.0": "profe-nakama", "1.0.3": "codex", "1.0.2": "claude",
                                                      "1.0.1": "profe-nakama", "1.0.0": "profe-nakama"})

    def test_a_different_rules_level_offers_the_review(self):
        self.assertEqual(versions.what_changed("1.0.3", "1.1.0", "claude", CHANGELOG), "reglas")
        self.assertEqual(versions.what_changed("beta", "1.0.0", "claude", CHANGELOG), "reglas")

    def test_a_later_third_number_for_this_ai_or_for_all_runs_the_checks(self):
        self.assertEqual(versions.what_changed("1.0.1", "1.0.3", "claude", CHANGELOG), "controles")
        self.assertEqual(versions.what_changed("1.0.0", "1.0.1", "gemini", CHANGELOG), "controles")

    def test_versions_meant_only_for_another_ai_change_nothing(self):
        self.assertIsNone(versions.what_changed("1.0.2", "1.0.3", "claude", CHANGELOG))
        self.assertIsNone(versions.what_changed("1.0.3", "1.0.3", "claude", CHANGELOG))

    def test_an_unstamped_document_is_never_offered_for_review(self):
        # Nota 106.3: a document without the stamp is the teacher's: approved as it is.
        self.assertIsNone(versions.what_changed(None, "1.0.3", "claude", CHANGELOG))


class ResumeCheck(unittest.TestCase):
    def setUp(self):
        self.material = Path(tempfile.mkdtemp())
        (self.material / "examen").mkdir()
        self.doc = self.material / "examen" / "Examen Tema.docx"
        Document().save(str(self.doc))

    def tearDown(self):
        shutil.rmtree(self.material, ignore_errors=True)

    def test_the_stamp_records_the_ai(self):
        stamp.apply(self.doc, "examen")
        self.assertEqual(stamp.read(self.doc)["ia"], "claude")

    def test_documents_are_grouped_by_what_changed(self):
        stamp.apply(self.doc, "examen")
        found = versions.check(self.material, current="1.1.0", platform="claude", changelog=CHANGELOG)
        self.assertEqual(found, {"reglas": ["examen/Examen Tema.docx"], "controles": []})
        same = versions.check(self.material, current=stamp.plugin_version(), platform="claude", changelog=CHANGELOG)
        self.assertEqual(same, {"reglas": [], "controles": []})

    def test_the_teachers_own_document_is_left_out(self):
        stamp.apply(self.doc, "examen")
        Document().save(str(self.material / "examen" / "Mi examen.docx"))   # no stamp
        found = versions.check(self.material, current="1.1.0", platform="claude", changelog=CHANGELOG)
        self.assertEqual(found, {"reglas": ["examen/Examen Tema.docx"], "controles": []})


if __name__ == "__main__":
    unittest.main()
