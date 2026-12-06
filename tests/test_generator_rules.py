"""The generators themselves follow the creator's Alfa review (2026-10-20): what the checks catch is never produced.

Run: PROFE_NAKAMA_NO_REPORTS=1 <the plugin's Python> -m unittest discover -s tests
"""
import sys
import unittest
from pathlib import Path

from docx import Document

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "plugins" / "profe-nakama" / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

import check_pages  # noqa: E402
import content_checks  # noqa: E402
import practice_docx  # noqa: E402
import anthology_docx  # noqa: E402
import free_images  # noqa: E402
from test_exam_docx import BASE, EJECUCION, SELECCION, build as build_exam  # noqa: E402


class Exam(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        practical = dict(EJECUCION, rubrica=[
            {"aspecto": "Consulta", "rubrica": ["Devuelve correctamente los 4 productos esperados",
                                                "Devuelve correctamente de 1 a 3 productos",
                                                "No devuelve ningún producto o todos son erróneos"]},
            {"aspecto": "Columna", "rubrica": ["Crea correctamente la columna con el nombre pedido",
                                               "Crea la columna con otro nombre", "No crea ninguna columna"]}])
        cls.result, cls.out = build_exam(dict(BASE, modalidad="ejecucion", total=7, partes=[SELECCION, practical]))
        cls.doc = Document(str(cls.out))

    def test_builds(self):
        self.assertEqual(self.result.returncode, 0, self.result.stderr)

    def test_percent_has_no_space(self):
        texts = [p.text for p in self.doc.paragraphs] + [c.text for t in self.doc.tables for r in t.rows for c in r.cells]
        self.assertEqual(content_checks.percent_space(texts), [])
        self.assertTrue(any("Valor porcentual: 25%" in t for t in texts))

    def test_scoring_tables_end_with_total_and_short_data_are_centred(self):
        self.assertEqual(content_checks.table_rules(self.doc), [])


class Tables(unittest.TestCase):
    def test_an_antologia_table_keeps_its_rows_together_and_centres_short_data(self):
        doc = Document()
        anthology_docx.add_table(doc, ["| Puerto | Uso |", "| 80 | Web |", "| 443 | Web segura |"]
                                 if False else [["Puerto", "Uso"], ["80", "Web"], ["443", "Web segura"]])
        table = doc.tables[0]
        self.assertFalse(check_pages.splittable(table))
        self.assertEqual(content_checks.table_rules(doc), [])


class BlankPage(unittest.TestCase):
    def test_a_section_on_a_new_page_leaves_no_empty_paragraph_before_it(self):
        doc = Document()
        practice_docx.para(doc, "Última pregunta")
        practice_docx.para(doc, after=6)
        heading = practice_docx.new_page(doc, "Rúbricas", bold=True)
        self.assertTrue(heading.paragraph_format.page_break_before)
        texts = [p.text for p in doc.paragraphs]
        self.assertEqual(texts, ["Última pregunta", "Rúbricas"])


class Images(unittest.TestCase):
    def test_small_sources_are_left_out_and_unsplash_downloads_a_large_size(self):
        self.assertFalse(free_images.big_enough(1080, 720))
        self.assertTrue(free_images.big_enough(4000, 2667))
        url = free_images.unsplash_large({"raw": "https://images.unsplash.com/photo-1?ixid=a", "regular": "r"})
        self.assertEqual(url, "https://images.unsplash.com/photo-1?ixid=a&w=2400&q=85&fm=jpg")


if __name__ == "__main__":
    unittest.main()
