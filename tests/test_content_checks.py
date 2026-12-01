"""Tests for scripts/content_checks.py: the text rules every document must meet (quality round, Q3, Q4, Q8, Q19–Q21,
plus the defects chopper found before the round: Markdown marks, figure gaps, repeated rubric numbers, 4-level rubrics,
cases worth too many points, «X no es Y» titles, «25 %» with a space and the forbidden glossary).

Run: PYTHONPATH=<python components> python3 -m unittest discover -s tests
"""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "plugins" / "profe-nakama" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from docx import Document  # noqa: E402
from docx.enum.text import WD_ALIGN_PARAGRAPH  # noqa: E402

import content_checks as cc  # noqa: E402
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT  # noqa: E402


def has(findings, fragment):
    return any(fragment in f for f in findings)


class TextRules(unittest.TestCase):
    def test_geographic_names_are_found_in_any_text(self):
        for text in ("Ejemplo: una casa de dos plantas en Cartago", "Una agencia de viajes de Alajuela",
                     "Piense en un hostal en Puerto Viejo", "La oficina queda en Madrid"):
            self.assertTrue(has(cc.geography([text]), "zona geográfica"), text)

    def test_ordinary_words_and_school_names_are_not_places(self):
        self.assertEqual(cc.geography(["Una floristería vende flores y plantas", "Colegio Técnico Profesional de Pavas",
                                       "La familia Rodríguez Mora", "Jugo de limón"]), [])

    def test_a_school_name_inside_a_line_is_not_a_place(self):
        self.assertEqual(cc.geography(["Centro educativo: Colegio Técnico Profesional de Pavas"]), [])
        self.assertTrue(has(cc.geography(["Centro educativo: Colegio Técnico Profesional de Pavas. Una tienda en Hatillo"]),
                            "«Hatillo»"))

    def test_percent_with_a_space_is_rejected(self):
        self.assertTrue(has(cc.percent_space(["Valor porcentual: 25 %"]), "25%"))
        self.assertTrue(has(cc.percent_space(["el 70 % de los casos"]), "70%"))
        self.assertEqual(cc.percent_space(["Valor porcentual: 25%"]), [])

    def test_visible_markdown_marks_are_rejected(self):
        for text in ("Un *modulador* y un *demodulador*", "Escriba **siempre** la clave", "el comando `ipconfig`",
                     "## Tema 1", "Vea [la guía](https://ejemplo.org)"):
            self.assertTrue(has(cc.markdown([text]), "Markdown"), text)
        self.assertEqual(cc.markdown(["2 * 3 = 6", "Un texto normal"]), [])

    def test_the_symbols_of_a_matching_item_are_not_markdown(self):
        self.assertEqual(cc.markdown(["# - 5. Inversionistas", "* - Confidencialidad", "@ - Capital semilla"]), [])

    def test_figure_numbers_have_no_gaps_or_repeats(self):
        self.assertTrue(has(cc.figure_numbers(["Figura 1. A", "Figura 2. B", "Figura 3. C", "Figura 5. D"]), "Figura 4"))
        self.assertTrue(has(cc.figure_numbers(["Figura 1. A", "Figura 1. B"]), "repite"))
        self.assertEqual(cc.figure_numbers(["Figura 1. A", "Figura 2. B", "Vea la Figura 1."]), [])

    def test_slogan_titles_are_rejected(self):
        self.assertTrue(has(cc.slogan_titles(["Reiniciar no es restablecer"]), "eslogan"))
        self.assertTrue(has(cc.slogan_titles(["Usar la red no es lo mismo que administrarla"]), "eslogan"))
        self.assertEqual(cc.slogan_titles(["¿Qué es el enrutador?"]), [])

    def test_a_glossary_section_is_rejected(self):
        self.assertTrue(has(cc.glossary(["Contenido", "Glosario", "Fuentes"]), "glosario"))
        self.assertEqual(cc.glossary(["El glosario de la red es útil"]), [])


class CaseNames(unittest.TestCase):
    def test_ai_pattern_case_names_are_rejected(self):
        for name in ("El semáforo de los mensajes", "El enrutador de don Mario", "El teléfono de doña Lucía",
                     "La red del hostal", "La casa de los Mora", "La computadora de la agencia de viajes",
                     "Una pulpería de barrio", "Un gimnasio pequeño", "Una sala de belleza",
                     "Una familia con abuelos y nietos", "Una casa de estudiantes universitarios", "La casa conectada"):
            self.assertTrue(cc.case_names([name]), name)

    def test_plain_human_names_pass(self):
        for name in ("La veterinaria", "Pulpería", "Salón de belleza", "Gimnasio", "Una óptica", "La Agencia de Viajes",
                     "Un estudio de fotografía", "El hostal",
                     # nota 74: plain names without an article, and invented business names alone
                     "Floristería", "Taller de impresoras", "Alquiler de mobiliario", "Magenta", "Party Mob"):
            self.assertEqual(cc.case_names([name]), [], name)


class Tables(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def save(self, doc):
        path = self.tmp / "doc.docx"
        doc.save(path)
        return Document(str(path))

    def rubric(self, doc, head, rows):
        t = doc.add_table(rows=1 + len(rows), cols=len(head))
        for c, h in zip(t.rows[0].cells, head):
            c.text = h
        for r, row in zip(t.rows[1:], rows):
            for c, v in zip(r.cells, row):
                c.text = v
        for cell in t._cells:   # as every generator leaves its tables: vertically centred
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        return t

    def test_rubric_levels_are_the_three_fixed_ones(self):
        doc = Document()
        self.rubric(doc, ["Criterio", "Logrado (3 pts)", "En proceso (2 pts)", "Inicial (1 pt)", "No logrado (0 pts)"],
                    [["Medidas", "Escribe las 3 medidas correctas", "Escribe 2", "Escribe 1", "No escribe ninguna medida o todas son erróneas"]])
        self.assertTrue(has(cc.table_rules(self.save(doc)), "niveles"))

    def test_logrado_says_correct_and_no_logrado_means_none(self):
        doc = Document()
        self.rubric(doc, ["Aspectos para evaluar", "Logrado (3 pts)", "En proceso (2 pts)", "No logrado (0 pts)", "Puntos"],
                    [["1.1. Anotaciones", "Escribe las 6 anotaciones", "Escribe de 2 a 5 anotaciones de forma correcta",
                      "Escribe 1 anotación correcta o ninguna", ""],
                     ["Total: 3 puntos", "", "", "", ""]])
        found = cc.table_rules(self.save(doc))
        self.assertTrue(has(found, "«correctamente»"))
        self.assertTrue(has(found, "No logrado"))
        self.assertTrue(has(found, "1 a 5"))   # En proceso must cover every case between none and all

    def test_a_good_rubric_passes(self):
        doc = Document()
        self.rubric(doc, ["Aspectos para evaluar", "Logrado (3 pts)", "En proceso (2 pts)", "No logrado (0 pts)", "Puntos"],
                    [["1.1. Anotaciones", "Escribe las 6 anotaciones de forma correcta", "Escribe de 1 a 5 anotaciones de forma correcta",
                      "No hace ninguna anotación o todas son erróneas", ""],
                     ["1.2. Medidas", "Nombra las 3 medidas correctamente", "Nombra 1 o 2 medidas correctamente",
                      "No nombra ninguna medida o todas son erróneas", ""],
                     ["Total: 6 puntos", "", "", "", ""]])
        self.assertEqual(cc.table_rules(self.save(doc)), [])

    def test_repeated_rubric_numbers_are_rejected(self):
        doc = Document()
        self.rubric(doc, ["Aspectos para evaluar", "Logrado (3 pts)", "En proceso (2 pts)", "No logrado (0 pts)", "Puntos"],
                    [["1.1. Uno", "Hace las 2 correctamente", "Hace 1 correctamente", "No hace ninguna", ""],
                     ["1.1. Dos", "Hace las 2 correctamente", "Hace 1 correctamente", "No hace ninguna", ""],
                     ["Total: 6 puntos", "", "", "", ""]])
        self.assertTrue(has(cc.table_rules(self.save(doc)), "«1.1.»"))

    def test_scoring_tables_end_with_a_total_row(self):
        doc = Document()
        self.rubric(doc, ["Criterio", "Puntos"], [["Nombra el equipo", "1"], ["Explica la causa", "2"]])
        self.assertTrue(has(cc.table_rules(self.save(doc)), "Total"))

    def test_single_data_columns_are_centred(self):
        doc = Document()
        t = self.rubric(doc, ["Equipo", "N.°"], [["Módem", "1"], ["Enrutador", "2"]])
        found = cc.table_rules(self.save(doc))
        self.assertTrue(has(found, "centrad"))
        for row in t.rows:
            row.cells[1].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
        self.assertFalse(has(cc.table_rules(self.save(doc)), "centrad"))


class Exam(unittest.TestCase):
    def test_a_case_part_worth_more_than_five_points_is_flagged(self):
        self.assertTrue(has(cc.exam_cases(["VII Parte. Resolución de casos (6pts)"]), "6 puntos"))
        self.assertEqual(cc.exam_cases(["VII Parte. Resolución de casos (5pts)"]), [])


class Documents(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_a_document_title_in_the_file_name_is_checked(self):
        path = self.tmp / "Práctica 1 RA2 - El enrutador de don Mario.docx"
        d = Document()
        d.add_paragraph("Texto normal.")
        d.save(path)
        self.assertTrue(has(cc.check(path), "don/doña"))

    def test_case_titles_inside_a_document_are_checked(self):
        path = self.tmp / "Examen.docx"
        d = Document()
        p = d.add_paragraph()
        p.add_run("La computadora de la agencia de viajes").bold = True
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        d.add_paragraph("Caso: En una agencia de viajes instalaron una computadora.")
        d.save(path)
        self.assertTrue(has(cc.check(path), "nombre de caso"))


class VerticalAlignment(unittest.TestCase):
    """creator, 2026-11-02: «en todos los documentos te pido alineacion vertical al centro»."""

    def cells(self, centred):
        from docx import Document
        from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
        doc = Document()
        table = doc.add_table(rows=2, cols=2)
        for i, cell in enumerate(table._cells):
            cell.text = f"Celda {i}"
            if centred or i:
                cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        path = Path(tempfile.mkdtemp()) / "doc.docx"
        doc.save(str(path))
        return [x for x in cc.check(path) if "alineación vertical" in x]

    def test_a_cell_not_centred_vertically_is_reported(self):
        self.assertEqual(self.cells(False), ["1 celda(s) de tabla sin alineación vertical al centro (la primera: «Celda 0»)"])

    def test_every_cell_centred_passes(self):
        self.assertEqual(self.cells(True), [])


if __name__ == "__main__":
    unittest.main()
