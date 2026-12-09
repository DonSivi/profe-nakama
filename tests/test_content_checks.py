"""Tests for scripts/content_checks.py: the text rules every document must meet (quality round, Q3, Q4, Q8, Q19–Q21,
plus the defects chopper found before the round: Markdown marks, figure gaps, repeated rubric numbers, 4-level rubrics,
cases worth too many points, «X no es Y» titles, «25 %» with a space and the forbidden glossary).

Run: PROFE_NAKAMA_NO_REPORTS=1 <the plugin's Python> -m unittest discover -s tests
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

    def test_subject_places_pass_and_every_other_place_is_still_found(self):
        """Creator, 2026-12-07: a topic that is the outcome's own subject (the regions of Costa Rica in tourism) is the
        exception to «no geographic names»; any other place is still refused."""
        subject = ["Región Chorotega", "Región Brunca"]
        self.assertEqual(cc.geography(["2. Región Brunca: atractivos naturales", "REGION CHOROTEGA"], subject), [])
        self.assertTrue(has(cc.geography(["Un hotel en Cartago, Región Chorotega"], subject), "«Cartago»"))
        self.assertTrue(has(cc.geography(["1. Región Chorotega"]), "zona geográfica"))   # without it, as before
        # Any form of a subject place: the short name inside the long one, and the long one around the short one.
        self.assertEqual(cc.geography(["Pacífico Central", "Huetar Norte"],
                                      ["Región Pacífico Central", "Región Huetar Norte"]), [])
        self.assertEqual(cc.geography(["1. Región Chorotega"], ["Chorotega"]), [])
        self.assertTrue(has(cc.geography(["Pacífico Sur"], ["Región Pacífico Central"]), "«Pacífico Sur»"))
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        d = Document()
        d.add_paragraph("1. Región Chorotega")
        d.add_paragraph("2. Región Brunca")
        d.save(str(tmp / "Práctica RA3.docx"))
        import deliver
        geo = lambda places: [f for g, found in deliver.problems(str(tmp / "Práctica RA3.docx"), "cuestionario",
                                                                 places=places)
                              for f in found if "zona geográfica" in f]
        self.assertEqual(len(geo(())), 2)
        self.assertEqual(geo(subject), [])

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

    def test_a_crossword_rubric_has_one_row_per_word_and_two_levels(self):
        # creator, 2026-12-07: «cada acierto debe valer 1pto, y solo habrá logrado y no logrado»
        doc = Document()
        self.rubric(doc, ["Aspectos para evaluar", "Logrado\n(1 pt)", "No logrado\n(0 pts)", "Puntos"],
                    [[f"{n} horizontal", "Escribe correctamente la palabra.",
                      "No escribe la palabra o la escribe de forma errónea.", ""] for n in (1, 2, 3)])
        self.assertFalse(has(cc.table_rules(self.save(doc)), "niveles"))
        doc = Document()   # two levels only for the words of a crossword
        self.rubric(doc, ["Aspectos para evaluar", "Logrado\n(1 pt)", "No logrado\n(0 pts)", "Puntos"],
                    [["1.1. Anotaciones", "Escribe las 6 anotaciones.", "No escribe ninguna anotación.", ""]])
        self.assertTrue(has(cc.table_rules(self.save(doc)), "niveles"))
        doc = Document()
        self.rubric(doc, ["Aspectos para evaluar", "Logrado\n(1 pt)", "En proceso\n(2 pts)", "Puntos"],
                    [["1 horizontal", "Escribe correctamente la palabra.", "No aplica.", ""]])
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


class DeckTitles(unittest.TestCase):
    def test_deck_titles_are_still_checked_for_slogans_and_case_names(self):
        """The slide titles keep feeding the slogan and case-name rules (pinned after a T7 edit broke it)."""
        from pptx import Presentation
        from pptx.util import Emu
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        prs = Presentation()
        sl = prs.slides.add_slide(prs.slide_layouts[6])
        for k, (name, text) in enumerate((("Título", "Las redes no son magia"),
                                          ("Título 2", "Ejemplo: El enrutador de don Mario"))):
            tb = sl.shapes.add_textbox(Emu(0), Emu(k * 600000), Emu(6000000), Emu(500000))
            tb.name = name
            tb.text_frame.text = text
        prs.save(str(tmp / "Presentación.pptx"))
        found = cc.check(tmp / "Presentación.pptx")
        self.assertTrue(has(found, "eslogan"), found)
        self.assertTrue(has(found, "nombre de caso"), found)


def chart_with_every_text(shapes):
    """A python-pptx chart whose text sits in every place a chart keeps it: title, two-level categories, a series name
    written as a literal, literal categories in a second series, a trendline name; each ends with a final period except
    «EE. UU.»; numbers and their format stay numbers."""
    from pptx.chart.data import CategoryChartData
    from pptx.enum.chart import XL_CHART_TYPE
    from pptx.oxml.ns import qn
    from pptx.util import Emu
    from lxml import etree
    data = CategoryChartData(number_format="0.0")
    north = data.add_category("Norte.")
    north.add_sub_category("Enero.")
    north.add_sub_category("EE. UU.")
    data.add_series("Ventas anuales.", (1.5, 2.5))
    data.add_series("Gastos.", (3.0, 4.0))
    chart = shapes.add_chart(XL_CHART_TYPE.LINE, Emu(0), Emu(0), Emu(4000000), Emu(3000000), data).chart
    chart.has_title = True
    chart.chart_title.text_frame.text = "Resultados."
    series = list(chart._chartSpace.iter(qn("c:ser")))
    tx = series[1].find(qn("c:tx"))
    for child in list(tx):
        tx.remove(child)
    etree.SubElement(tx, qn("c:v")).text = "Gastos literales."
    cat = series[1].find(qn("c:cat"))
    for child in list(cat):
        cat.remove(child)
    lit = etree.SubElement(cat, qn("c:strLit"))
    etree.SubElement(lit, qn("c:ptCount"), val="2")
    for k, text in enumerate(("Uno.", "Dos")):
        pt = etree.SubElement(lit, qn("c:pt"), idx=str(k))
        etree.SubElement(pt, qn("c:v")).text = text
    trend = etree.Element(qn("c:trendline"))
    etree.SubElement(trend, qn("c:name")).text = "Tendencia."
    etree.SubElement(trend, qn("c:trendlineType"), val="linear")
    series[0].find(qn("c:val")).addprevious(trend)
    return chart


class FinalPeriod(unittest.TestCase):
    """No sentence on a slide ends with a final period (creator, 2026-12-02: «el punto y seguido claramente si
    funciona, pero el punto final es totalmente innecesario»; T7, 2026-12-03: the gate checks it)."""

    def deck(self, *texts):
        from pptx import Presentation
        from pptx.util import Emu
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        prs = Presentation()
        sl = prs.slides.add_slide(prs.slide_layouts[6])
        for k, text in enumerate(texts):
            tb = sl.shapes.add_textbox(Emu(0), Emu(k * 600000), Emu(6000000), Emu(500000))
            tb.text_frame.text = text
        path = tmp / "Presentación.pptx"
        prs.save(str(path))
        return path

    def test_a_final_period_on_a_slide_is_rejected(self):
        found = cc.check(self.deck("Una idea clara. Otra idea que la explica.", "Una etiqueta"))
        self.assertTrue(has(found, "oración con punto final"), found)
        self.assertTrue(has(found, "diapositiva 1"), found)
        self.assertTrue(has(found, "Otra idea que la explica."), found)

    def test_the_period_between_sentences_and_other_endings_pass(self):
        texts = ("Una idea clara. Otra idea que la explica", "¿Qué es una red?", "Herramientas, materiales, etc.",
                 "Y así sigue…", "Espere...", "Muchas gracias", "La imprenta llegó hacia 1450 d. C.",
                 "Roma cayó en 476 a. C.", "Una empresa de EE. UU.", "Distribuidora S.A.", "Por ejemplo, p. ej.",
                 "Materiales, herramientas, ej.")
        self.assertFalse(has(cc.check(self.deck(*texts)), "punto final"))

    def test_common_abbreviations_keep_their_period_and_odd_endings_hide_none(self):
        """T7 review G1 and G4; creator, 2026-12-03: «siempre tratemos de hacer "trim" para eliminar espacios en blanco
        o caracteres raros»."""
        import text_forms
        for text in ("Nombre del docente, Licda.", "Nombre, M.Sc.", "Distribuidora Ltda.", "Hermanos y Cía.",
                     "Ver la fig.", "Calle 5, Av.", "Dra. Nombre, Ph.D.", "Ing.", "Tomo 2, vol.", "Lcda."):
            self.assertIsNone(text_forms.final_period(text), text)
        for text in ("Una empresa, S. A.", "Recursos de RR. HH.", "Una firma S.R.L."):
            self.assertIsNone(text_forms.final_period(text), text)
        for text in ("Grupo A. B.", "Las opciones A. B. C.", "Hola.\u200b", "Hola.\u2060", "Hola.\ufeff", "Hola. ", "Hola.\u00a0", "Dijo ‹hola.›",
                     "Fin.}", "Hecho.\t", "Listo.\n", "Así es.»\u200b ", "Comida."):
            self.assertIsNotNone(text_forms.final_period(text), repr(text))

    def test_short_words_and_a_lone_number_with_a_period_are_final_periods(self):
        """Creator, 2026-12-03: «esas palabras cortas como Sí. eso no son siglas»; «1. NO es permitido»."""
        for text in ("Sí. No.", "Lo es. Ya.", "1.", "Tema 1.", "Versión 2.0.", "Una sigla, la ONU.", "SÍ. NO."):
            self.assertTrue(cc.final_periods([(1, text)]), text)

    def test_a_period_inside_closing_quotes_or_in_a_table_is_rejected(self):
        for text in ("Dijo: «basta.»", 'Dijo: "basta."', "Una idea (entre paréntesis.)"):
            self.assertTrue(has(cc.check(self.deck(text)), "oración con punto final"), text)
        from pptx import Presentation
        from pptx.util import Emu
        path = self.deck("Una etiqueta")
        prs = Presentation(str(path))
        table = prs.slides[0].shapes.add_table(1, 2, Emu(0), Emu(2000000), Emu(6000000), Emu(800000)).table
        table.cell(0, 0).text = "Una celda corta"
        table.cell(0, 1).text = "Una celda que termina en punto."
        prs.save(str(path))
        self.assertTrue(has(cc.check(path), "Una celda que termina en punto."))

    def test_a_period_in_a_chart_is_rejected(self):
        from pptx import Presentation
        from pptx.chart.data import CategoryChartData
        from pptx.enum.chart import XL_CHART_TYPE
        from pptx.util import Emu
        path = self.deck("Una etiqueta")
        prs = Presentation(str(path))
        data = CategoryChartData()
        data.categories = ["Uno", "Dos"]
        data.add_series("Serie", (1, 2))
        chart = prs.slides[0].shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Emu(0), Emu(0), Emu(4000000),
                                               Emu(3000000), data).chart
        chart.has_title = True
        chart.chart_title.text_frame.text = "Ventas por mes."
        prs.save(str(path))
        self.assertTrue(has(cc.check(path), "Ventas por mes."))

    def test_a_period_in_chart_category_or_series_names_is_rejected(self):
        from pptx import Presentation
        from pptx.chart.data import CategoryChartData
        from pptx.enum.chart import XL_CHART_TYPE
        from pptx.util import Emu
        path = self.deck("Una etiqueta")
        prs = Presentation(str(path))
        data = CategoryChartData()
        data.categories = ["Ventas.", "Compras"]
        data.add_series("Serie anual.", (1, 2))
        prs.slides[0].shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Emu(0), Emu(0), Emu(4000000), Emu(3000000), data)
        prs.save(str(path))
        found = cc.check(path)
        self.assertTrue(has(found, "Ventas."), found)
        self.assertTrue(has(found, "Serie anual."), found)

    def test_every_chart_text_with_a_final_period_is_rejected(self):
        from pptx import Presentation
        path = self.deck("Una etiqueta")
        prs = Presentation(str(path))
        chart_with_every_text(prs.slides[0].shapes)
        prs.save(str(path))
        found = cc.check(path)
        for text in ("Resultados.", "Norte.", "Enero.", "Ventas anuales.", "Gastos literales.", "Uno.", "Tendencia."):
            self.assertTrue(has(found, text), (text, found))
        self.assertFalse(has(found, "EE. UU."), found)
        self.assertFalse(any("«1.5»" in f or "«0.0»" in f for f in found), found)

    def test_only_the_slides_in_scope_are_checked(self):
        import ownership
        from pptx import Presentation
        path = self.deck("Una idea que termina en punto.")
        prs = Presentation(str(path))
        other = prs.slides.add_slide(prs.slide_layouts[6])
        other.shapes.add_textbox(0, 0, 6000000, 500000).text_frame.text = "Otra diapositiva sin punto"
        prs.save(str(path))
        prs = Presentation(str(path))
        self.assertFalse(has(cc.check(path, {ownership.slide_hash(prs.slides[1])}), "punto final"))
        self.assertTrue(has(cc.check(path, {ownership.slide_hash(prs.slides[0])}), "punto final"))

    def test_a_word_document_is_not_checked(self):
        self.assertEqual(cc.final_periods([]), [])
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        doc = Document()
        doc.add_paragraph("Un párrafo de la Antología que termina en punto.")
        doc.save(str(tmp / "doc.docx"))
        self.assertFalse(has(cc.check(tmp / "doc.docx"), "punto final"))


if __name__ == "__main__":
    unittest.main()
