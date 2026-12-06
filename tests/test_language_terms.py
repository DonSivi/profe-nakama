"""Tests for the vocabulary part of scripts/language.py (creator, 2026-11-01): «póster» becomes «cartel» when the
language marks are fixed, and «monos» is only reported (it is also the animal).

Run: PROFE_NAKAMA_NO_REPORTS=1 <the plugin's Python> -m unittest discover -s tests
"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "plugins" / "profe-nakama" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from docx import Document  # noqa: E402

import language  # noqa: E402


def make(*texts):
    path = Path(tempfile.mkdtemp()) / "doc.docx"
    doc = Document()
    for t in texts:
        doc.add_paragraph(t)
    doc.save(str(path))
    return path


class Poster(unittest.TestCase):
    def test_poster_becomes_cartel_keeping_case_and_number(self):
        path = make("Póster de una oportunidad", "Cada grupo hace un póster.", "Los pósters se presentan.",
                    "Un poster sencillo.", "Los posters y los pósteres.")
        language.spanish(path)
        self.assertEqual([x.text for x in Document(str(path)).paragraphs],
                         ["Cartel de una oportunidad", "Cada grupo hace un cartel.", "Los carteles se presentan.",
                          "Un cartel sencillo.", "Los carteles y los carteles."])
        self.assertEqual(language.to_replace(path), {})

    def test_check_mode_fails_while_poster_remains(self):
        path = make("Un póster.")
        self.assertEqual(language.to_replace(path), {"póster": 1})
        r = subprocess.run([sys.executable, str(SCRIPTS / "language.py"), "--check", str(path)],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        self.assertIn("póster", r.stdout)

    def test_other_words_stay(self):
        path = make("La postura y el cartel.")
        language.spanish(path)
        self.assertEqual(Document(str(path)).paragraphs[0].text, "La postura y el cartel.")


class Monos(unittest.TestCase):
    def test_monos_is_reported_not_replaced(self):
        path = make("En cuatro viñetas, con monos sencillos.")
        language.spanish(path)
        self.assertEqual(Document(str(path)).paragraphs[0].text, "En cuatro viñetas, con monos sencillos.")
        self.assertEqual(language.to_review(path), {"monos": 1})
        r = subprocess.run([sys.executable, str(SCRIPTS / "language.py"), "--check", str(path)],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0)
        self.assertIn("REVISAR", r.stdout)
        self.assertIn("monos", r.stdout)

    def test_a_clean_text_has_nothing_to_review(self):
        self.assertEqual(language.to_review(make("Dibujos hechos a mano.")), {})



class TeacherText(unittest.TestCase):
    """Nota 106.3: nothing rewrites the teacher's text in a copy of a delivered document."""

    def test_the_teachers_paragraph_keeps_its_words_and_marks(self):
        import shutil
        import ownership
        delivered = make("Texto del plugin.")
        self.addCleanup(shutil.rmtree, delivered.parent, True)
        ownership.write_record(delivered, ownership.units(delivered))   # delivered: the plugin's paragraph
        doc = Document(str(delivered))
        run = doc.add_paragraph().add_run("Mi póster favorito.")   # the teacher, in an English Word
        lang = run._r.get_or_add_rPr().makeelement("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}lang")
        lang.set("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}val", "en-US")
        run._r.get_or_add_rPr().append(lang)
        doc.save(str(delivered))
        draft = delivered.parent / "arreglo.docx"
        shutil.copy2(delivered, draft)
        doc = Document(str(draft))
        doc.add_paragraph("Un póster nuevo del arreglo.")   # this change
        doc.save(str(draft))
        language.spanish(draft, delivered)
        texts = [p.text for p in Document(str(draft)).paragraphs]
        self.assertIn("Mi póster favorito.", texts)
        self.assertIn("Un cartel nuevo del arreglo.", texts)
        self.assertIn("en-US", language.foreign(draft))
        self.assertEqual(language.to_replace(draft, {ownership.digest("Un cartel nuevo del arreglo.")}), {})

    def test_a_fresh_build_is_rewritten_whole(self):
        path = make("Un póster.")
        language.spanish(path)
        self.assertEqual([p.text for p in Document(str(path)).paragraphs], ["Un cartel."])


if __name__ == "__main__":
    unittest.main()
