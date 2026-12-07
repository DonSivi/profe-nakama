"""Tests for scripts/docx_pages.py and scripts/check_pages.py: the page model calibrated against Word.

Each test pins one rule learned by comparing the estimate with Word PDFs (2026-10-13 and 2026-10-14, see
skills/luffy/references/components.md and known-failures.md), so a later change cannot silently undo it.
The model measures text with the macOS Arial files; the tests are skipped where they are missing.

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
from docx.enum.text import WD_BREAK  # noqa: E402
from docx.oxml import OxmlElement  # noqa: E402
from docx.oxml.ns import qn  # noqa: E402
from docx.shared import Pt  # noqa: E402

import check_pages  # noqa: E402
import docx_pages  # noqa: E402

ARIAL = docx_pages.fonts.require("Arial")
WIDTH, HEIGHT = 432.0, 648.0   # text area of python-docx's default page (Letter, 1 in and 1.25 in margins)
TEXT = ("La seguridad de los datos depende de cómo se configuran los dispositivos conectados, "
        "de quién puede acceder a ellos y de qué se hace con la información que recogen cada día.")


def exact(p, line, before=0, after=0):
    """Give a paragraph exact line height and spacing, so its height is known to the point."""
    pf = p.paragraph_format
    pf.line_spacing, pf.space_before, pf.space_after = Pt(line), Pt(before), Pt(after)
    return p


def lines_of(doc, n, line):
    for _ in range(n):
        exact(doc.add_paragraph("relleno"), line)


@unittest.skipUnless(ARIAL.exists(), "the page model measures text with the macOS Arial files")
class PageModel(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def check(self, doc):
        path = self.tmp / "doc.docx"
        doc.save(path)
        return check_pages.check(path)

    def test_the_space_between_two_paragraphs_is_the_larger_one_not_the_sum(self):
        doc = Document()
        exact(doc.add_paragraph("uno"), 12, after=12)
        more = exact(doc.add_paragraph("dos"), 12, before=18)
        exact(doc.add_paragraph("tres"), 12, after=12)
        less = exact(doc.add_paragraph("cuatro"), 12, before=6)
        self.assertEqual(docx_pages.eff_before(more), 6)    # 12 after + 6 more = the larger, 18
        self.assertEqual(docx_pages.eff_before(less), 0)    # the 12 after already covers it

    def test_paragraphs_inherit_the_line_spacing_of_the_document_defaults(self):
        doc = Document()
        spacing = doc.styles.element.find(".//" + qn("w:pPrDefault") + "//" + qn("w:spacing"))
        spacing.set(qn("w:line"), "259")   # 1.08, as in the practice template
        p = doc.add_paragraph("hola")
        self.assertAlmostEqual(docx_pages.paragraph_lines(p, WIDTH)[0], 12 * docx_pages.LINE_EM * 259 / 240)

    def test_text_inside_a_hyperlink_counts(self):
        doc = Document()
        plain = doc.add_paragraph("Ver")
        linked = doc.add_paragraph("Ver")
        link = OxmlElement("w:hyperlink")
        run = OxmlElement("w:r")
        t = OxmlElement("w:t")
        t.text = " " + TEXT * 2
        run.append(t)
        link.append(run)
        linked._p.append(link)
        self.assertEqual(len(docx_pages.paragraph_lines(plain, WIDTH)), 1)
        self.assertGreater(len(docx_pages.paragraph_lines(linked, WIDTH)), 2)

    def test_a_word_split_across_runs_wraps_as_one_word(self):
        doc = Document()
        whole = doc.add_paragraph(TEXT)
        split = doc.add_paragraph()
        for word in TEXT.split(" "):
            split.add_run(word[:2])
            split.add_run(word[2:] + " ")   # e.g. an italic term and its comma in another run
        split.runs[-1].text = split.runs[-1].text.rstrip()
        for width in range(120, 432, 7):
            self.assertEqual(len(docx_pages.paragraph_lines(whole, width)),
                             len(docx_pages.paragraph_lines(split, width)), width)

    def table(self, doc, rows=3, style=None):
        t = doc.add_table(rows=rows, cols=2, style=style)
        for cell in t._cells:
            exact(cell.paragraphs[0], 12)
            cell.paragraphs[0].add_run("celda")
        return t

    def test_cell_padding_counts_in_the_row_height(self):
        doc = Document()
        bare = self.table(doc)
        padded = self.table(doc)
        mar = OxmlElement("w:tblCellMar")
        for side in ("top", "bottom"):
            el = OxmlElement(f"w:{side}")
            el.set(qn("w:w"), "100")    # 5 pt
            el.set(qn("w:type"), "dxa")
            mar.append(el)
        padded._tbl.tblPr.append(mar)
        diff = [b - a for a, b in zip(docx_pages.row_heights(bare, WIDTH), docx_pages.row_heights(padded, WIDTH))]
        self.assertEqual(diff, [10, 10, 10])

    def test_cells_wider_than_the_table_wrap_as_if_shrunk_to_it(self):
        # Calibrated on Word (2026-10-20): a fixed table whose cells add up to 34 in is drawn at the text width,
        # so its text wraps there; reading the raw cell widths made such tables look one line tall.
        from docx.shared import Inches
        doc = Document()
        text = "Un dispositivo dentro de la red de la vivienda que el enrutador identifica"
        rows = []
        for wide in (False, True):
            t = doc.add_table(rows=1, cols=2)
            lay = OxmlElement("w:tblLayout"); lay.set(qn("w:type"), "fixed"); t._tbl.tblPr.append(lay)
            for cell in t._cells:
                cell.width = Inches(17 if wide else WIDTH / 72 / 2)
                exact(cell.paragraphs[0], 12)
                cell.paragraphs[0].add_run(text)
            rows.append(docx_pages.row_heights(t, WIDTH)[0])
        self.assertEqual(rows[1], rows[0])
        self.assertGreaterEqual(rows[0], 24)     # two lines of 12 pt: the text really wraps at half the text width

    def test_borders_inherited_from_the_table_style_count(self):
        doc = Document()
        plain = self.table(doc)
        grid = self.table(doc, style="Table Grid")      # 0.5 pt borders everywhere
        diff = [b - a for a, b in zip(docx_pages.row_heights(plain, WIDTH), docx_pages.row_heights(grid, WIDTH))]
        self.assertEqual(diff, [0.5, 0.5, 1.0])         # top edge, inner edge, inner edge plus bottom

    def test_a_cell_border_set_to_nil_wins_over_the_table_border(self):
        doc = Document()
        grid = self.table(doc, style="Table Grid")
        before = docx_pages.row_heights(grid, WIDTH)
        for cell in grid.rows[1].cells:
            borders = OxmlElement("w:tcBorders")
            top = OxmlElement("w:top")
            top.set(qn("w:val"), "nil")
            borders.append(top)
            cell._tc.get_or_add_tcPr().append(borders)
        self.assertEqual(before[1] - docx_pages.row_heights(grid, WIDTH)[1], 0.5)

    def test_the_last_line_may_cross_the_margin_by_its_extra_leading(self):
        doc = Document()
        lines_of(doc, 64, 10)
        exact(doc.add_paragraph("última"), 10.2)          # ends 2.2 pt past the margin: still page 1
        fills, _ = self.check(doc)
        self.assertEqual(len(fills), 1)
        doc = Document()
        lines_of(doc, 64, 10)
        exact(doc.add_paragraph("última"), 10.6)          # 2.6 pt past: Word moves it
        fills, _ = self.check(doc)
        self.assertEqual(len(fills), 2)

    def test_the_space_after_is_dropped_at_the_foot_of_a_page(self):
        doc = Document()
        lines_of(doc, 63, 10)
        exact(doc.add_paragraph("última"), 10, after=30)
        fills, _ = self.check(doc)
        self.assertEqual(len(fills), 1)

    def test_the_space_before_is_dropped_at_the_top_of_a_page(self):
        doc = Document()
        lines_of(doc, 30, 10)
        doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
        exact(doc.add_paragraph("arriba"), 20, before=40)
        fills, _ = self.check(doc)
        self.assertAlmostEqual(fills[1][0] * HEIGHT, 20)

    def test_widow_and_orphan_control_moves_a_two_line_paragraph_whole(self):
        doc = Document()
        lines_of(doc, 63, 10)                               # 630 pt: room for one 12 pt line only
        exact(doc.add_paragraph("primera\nsegunda"), 12)
        fills, _ = self.check(doc)
        self.assertAlmostEqual(fills[0][0] * HEIGHT, 630)
        self.assertAlmostEqual(fills[1][0] * HEIGHT, 24)

    def test_a_whole_keep_with_next_paragraph_moves_and_its_gap_fails(self):
        doc = Document()
        lines_of(doc, 40, 10)                               # 400 pt used, 248 pt left
        lead = exact(doc.add_paragraph("Responda las preguntas. " + TEXT * 12), 12)
        lead.paragraph_format.keep_with_next = True
        exact(doc.add_paragraph("Pregunta siguiente"), 12)
        _, problems = self.check(doc)
        self.assertTrue(any("pasa entero a la página siguiente" in p and "Responda" in p for p in problems), problems)

    def test_a_block_within_8_pt_of_the_page_end_fails(self):
        doc = Document()
        lines_of(doc, 97, 5)                                # 485 pt used, 163 pt left
        for n in range(7):                                  # 7 × 20 pt kept together, plus the 20 pt they keep with
            exact(doc.add_paragraph(f"Paso {n + 1}"), 20).paragraph_format.keep_with_next = True
        exact(doc.add_paragraph("Fin"), 20)
        _, problems = self.check(doc)
        self.assertTrue(any("termina a menos de 8 pt del final" in p and "+3 pt" in p for p in problems), problems)

    def test_a_page_break_before_that_leaves_a_gap_fails(self):
        doc = Document()
        for _ in range(2):
            lines_of(doc, 40, 10)
            doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
        lines_of(doc, 30, 10)                               # page 3 half empty
        exact(doc.add_paragraph("Parte 2"), 12).paragraph_format.page_break_before = True
        _, problems = self.check(doc)
        self.assertTrue(any("por el salto de página antes de «Parte 2»" in p for p in problems), problems)

    def test_a_table_followed_by_a_heading_on_a_new_page_is_not_glued(self):
        doc = Document()
        lines_of(doc, 4, 10)
        exact(doc.add_paragraph("Ubique cada enunciado:"), 10, after=8)
        doc.add_table(rows=1, cols=2).cell(0, 0).text = "Clientes"
        exact(doc.add_paragraph("Rúbricas"), 14).paragraph_format.page_break_before = True
        lines_of(doc, 5, 10)
        _, problems = self.check(doc)
        self.assertFalse([p for p in problems if "pegado" in p], problems)

    def test_a_table_followed_by_a_heading_on_the_same_page_is_still_glued(self):
        doc = Document()
        lines_of(doc, 4, 10)
        exact(doc.add_paragraph("Ubique cada enunciado:"), 10, after=8)
        doc.add_table(rows=1, cols=2).cell(0, 0).text = "Clientes"
        exact(doc.add_paragraph("Rúbricas"), 14)
        lines_of(doc, 5, 10)
        _, problems = self.check(doc)
        self.assertIn("objeto pegado al texto de abajo: «Rúbricas»", problems)

    def test_a_table_whose_last_row_keeps_with_the_next_paragraph_joins_its_block(self):
        doc = Document()
        box = self.table(doc, rows=1)
        for cell in box.rows[0].cells:
            cell.paragraphs[0].paragraph_format.keep_with_next = True
        exact(doc.add_paragraph("Complete la tabla"), 12)
        blocks = [u for u in check_pages.units(doc, WIDTH) if u[0] == "block"]
        self.assertEqual(len(blocks), 1)
        self.assertTrue(blocks[0][3])                       # the block holds the table
        self.assertAlmostEqual(blocks[0][1], docx_pages.table_height(box, WIDTH) + 12)

    def test_a_table_whose_rows_do_not_keep_together_fails(self):
        # Q1 (creator, 2026-10-20): Word split the Antología's plain tables on pages 24/25 and 28/29.
        doc = Document()
        self.table(doc, rows=4)
        _, problems = self.check(doc)
        self.assertTrue(any("no mantiene sus filas juntas" in p for p in problems), problems)
        kept = Document()
        t = self.table(kept, rows=4)
        for row in list(t.rows)[:-1]:
            for cell in row.cells:
                cell.paragraphs[0].paragraph_format.keep_with_next = True
        _, problems = self.check(kept)
        self.assertFalse(any("no mantiene sus filas juntas" in p for p in problems), problems)

    def test_a_statement_that_keeps_with_the_next_but_can_split_inside_fails(self):
        # creator, 2026-11-02 (notes L647-651): Word split exercise 2 of an exam across two pages.
        doc = Document()
        doc.add_paragraph(TEXT * 3).paragraph_format.keep_with_next = True
        doc.add_paragraph("respuesta")
        _, problems = self.check(doc)
        self.assertTrue(any("puede quedar partido" in p for p in problems), problems)
        kept = Document()
        p = kept.add_paragraph(TEXT * 3)
        p.paragraph_format.keep_with_next = p.paragraph_format.keep_together = True
        kept.add_paragraph("respuesta")
        _, problems = self.check(kept)
        self.assertFalse(any("puede quedar partido" in p for p in problems), problems)

    # ---- calibrated on Word against the Alfa Antología, 2026-10-20 (every element of 44 pages on Word's page)
    def rows_table(self, doc, heights, header=False, cant_split=False):
        """A one-column table of exact 12 pt lines: one row per entry, with that many lines."""
        t = doc.add_table(rows=len(heights), cols=1)
        for row, n in zip(t.rows, heights):
            exact(row.cells[0].paragraphs[0], 12)
            row.cells[0].paragraphs[0].add_run("\n".join(["línea"] * n))
            if cant_split:
                cs = OxmlElement("w:cantSplit"); cs.set(qn("w:val"), "true"); row._tr.get_or_add_trPr().append(cs)
        if header:
            th = OxmlElement("w:tblHeader"); th.set(qn("w:val"), "true"); t.rows[0]._tr.get_or_add_trPr().append(th)
        return t

    def test_a_header_row_comes_back_on_every_page_the_table_continues_on(self):
        pages = []
        for header in (False, True):
            doc = Document()
            lines_of(doc, 60, 10)                           # 600 pt: the header, then three rows fit
            self.rows_table(doc, [1] * 11, header=header)
            fills, _ = self.check(doc)
            pages.append(fills[1][0] * HEIGHT)
        self.assertAlmostEqual(pages[0], 7 * 12)
        self.assertAlmostEqual(pages[1], 12 + 7 * 12)       # the header row is drawn again on top

    def test_a_row_without_cant_split_breaks_line_by_line(self):
        doc = Document()
        lines_of(doc, 59, 10)                               # 590 + 12 + 12 = 614: 34 pt left, room for 2 lines
        self.rows_table(doc, [1, 1, 6])
        fills, _ = self.check(doc)
        self.assertAlmostEqual(fills[1][0] * HEIGHT, 4 * 12)
        doc = Document()
        lines_of(doc, 59, 10)
        self.rows_table(doc, [1, 1, 6], cant_split=True)    # «cantSplit»: the whole row moves
        fills, _ = self.check(doc)
        self.assertAlmostEqual(fills[1][0] * HEIGHT, 6 * 12)

    def test_a_line_in_a_cell_never_crosses_the_margin(self):
        doc = Document()
        lines_of(doc, 59, 10)
        t = self.rows_table(doc, [1, 1, 6])
        exact(t.rows[1].cells[0].paragraphs[0], 11.5)       # 613.5: 34.5 pt left, a third line would need 36
        fills, _ = self.check(doc)
        self.assertAlmostEqual(fills[1][0] * HEIGHT, 4 * 12)

    def test_the_thickest_top_border_of_a_row_sets_its_edge(self):
        doc = Document()
        plain = doc.add_table(rows=1, cols=3)
        marked = doc.add_table(rows=1, cols=3)
        for t in (plain, marked):
            for cell in t._cells:
                exact(cell.paragraphs[0], 12)
        for k in (0, 2):                                    # two of three cells: a 4.5 pt top border
            borders = OxmlElement("w:tcBorders"); top = OxmlElement("w:top")
            top.set(qn("w:val"), "single"); top.set(qn("w:sz"), "36"); borders.append(top)
            marked.rows[0].cells[k]._tc.get_or_add_tcPr().append(borders)
        diff = docx_pages.row_heights(marked, WIDTH)[0] - docx_pages.row_heights(plain, WIDTH)[0]
        self.assertAlmostEqual(diff, 4.5)

    def test_a_character_arial_lacks_makes_its_line_taller(self):
        doc = Document()
        plain, symbol = doc.add_paragraph(), doc.add_paragraph()
        for p, text in ((plain, "x  SSID poco recomendable"), (symbol, "✗  SSID poco recomendable")):
            p.paragraph_format.line_spacing = 1.0
            p.add_run(text).font.size = Pt(11)
        self.assertAlmostEqual(docx_pages.paragraph_lines(plain, WIDTH)[0], 11 * docx_pages.LINE_EM)
        self.assertAlmostEqual(docx_pages.paragraph_lines(symbol, WIDTH)[0], 11 * docx_pages.FALLBACK_LINE_EM)

    def test_a_picture_line_is_the_picture_plus_the_font_descent(self):
        from PIL import Image
        png = self.tmp / "pic.png"
        Image.new("RGB", (40, 40), "white").save(png)
        doc = Document()
        p = doc.add_paragraph()
        p.add_run().add_picture(str(png), height=Pt(100))
        size = docx_pages.run_size(p, p.runs[0])
        self.assertAlmostEqual(docx_pages.paragraph_lines(p, WIDTH)[0], 100 + size * docx_pages.ARIAL_DESCENT_EM, places=1)

    def test_a_merged_cell_of_a_fixed_table_spans_its_grid_columns(self):
        doc = Document()
        t = doc.add_table(rows=2, cols=2)
        lay = OxmlElement("w:tblLayout"); lay.set(qn("w:type"), "fixed"); t._tbl.tblPr.append(lay)
        for g, w_ in zip(t._tbl.tblGrid.findall(qn("w:gridCol")), (700, 9000)):   # 35 pt and 450 pt
            g.set(qn("w:w"), str(w_))
        head = t.cell(0, 0).merge(t.cell(0, 1))
        exact(head.paragraphs[0], 12)
        head.paragraphs[0].add_run("Buenas prácticas con las actualizaciones")
        for cell in t.rows[1].cells:
            exact(cell.paragraphs[0], 12)
        self.assertAlmostEqual(docx_pages.row_heights(t, WIDTH)[0], 12)   # one line across both columns

    def test_a_short_closing_paragraph_keeps_its_space_after(self):
        doc = Document()
        lines_of(doc, 62, 10)
        exact(doc.add_paragraph("figura"), 10).paragraph_format.keep_with_next = True
        exact(doc.add_paragraph("Figura 1. Pie"), 10, after=30)   # 640 + 30: the space after may cross the foot
        exact(doc.add_paragraph("siguiente"), 5)                  # ...but what follows starts on the next page
        fills, _ = self.check(doc)
        self.assertEqual(len(fills), 2)

    def test_a_block_ending_in_text_may_cross_the_margin_like_a_line(self):
        doc = Document()
        lines_of(doc, 63, 10)
        exact(doc.add_paragraph("título"), 10).paragraph_format.keep_with_next = True
        exact(doc.add_paragraph("texto"), 8.2)             # 630 + 10 + 8.2: ends 0.2 pt past the margin, page 1
        fills, _ = self.check(doc)
        self.assertEqual(len(fills), 1)

    def test_a_word_wider_than_its_line_breaks_across_lines(self):
        doc = Document()
        p = exact(doc.add_paragraph("Responsable"), 12)
        width = docx_pages.font(12, False).getlength("Responsable") / docx_pages.SCALE
        self.assertEqual(len(docx_pages.paragraph_lines(p, width - 4)), 2)    # Word cuts it letter by letter

    def test_the_space_before_stays_after_a_page_break_before(self):
        doc = Document()
        lines_of(doc, 10, 10)
        head = exact(doc.add_paragraph("Fuentes"), 20, before=12)
        head.paragraph_format.page_break_before = True
        fills, _ = self.check(doc)
        self.assertAlmostEqual(fills[1][0] * HEIGHT, 32)                      # 12 before + 20: kept at the top

    def test_a_table_wider_than_the_text_fails(self):
        doc = Document()
        t = self.table(doc, rows=1)
        for g in t._tbl.tblGrid.findall(qn("w:gridCol")):
            g.set(qn("w:w"), "26000")                       # 2 x 18 in, on a 6 in text width
        _, problems = self.check(doc)
        self.assertTrue(any("pulgadas de ancho" in p for p in problems), problems)

    def test_empty_paragraphs_before_a_page_break_on_a_full_page_fail(self):
        # Q18 (creator, 2026-10-20): groups 4, 5 and 7 of the project left a blank page before the rubric.
        doc = Document()
        lines_of(doc, 56, 10.8)                             # 93% of the page
        exact(doc.add_paragraph(), 12)
        doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
        exact(doc.add_paragraph("Rúbrica"), 12)
        _, problems = self.check(doc)
        self.assertTrue(any("página en blanco" in p for p in problems), problems)

    def test_a_forced_break_that_leaves_a_hole_in_a_practice_or_an_exam_fails(self):
        # creator, 2026-11-26 (L87): «nunca por un tema de espacio, deberá dejar un hueco en una página, eso no se
        # acepta». The word search moved whole to page 2 left page 1 with the header and instructions only (42%).
        for kind in ("practica", "examen"):
            hard = Document()
            lines_of(hard, 27, 10)                          # 42% of the page
            hard.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
            exact(hard.add_paragraph("Parte 1 – Vocabulario"), 12)
            path = self.tmp / "hard.docx"
            hard.save(path)
            _, problems = check_pages.check(path, kind)
            self.assertTrue(any("página 1: hueco de" in p and "por el salto de página antes de «Parte 1 – Vocabulario»"
                                in p for p in problems), (kind, problems))
            before = Document()
            lines_of(before, 27, 10)
            exact(before.add_paragraph("Parte 2"), 12).paragraph_format.page_break_before = True
            path = self.tmp / "before.docx"
            before.save(path)
            _, problems = check_pages.check(path, kind)
            self.assertTrue(any("página 1: hueco de" in p and "«Parte 2»" in p for p in problems), (kind, problems))

    def test_a_hard_break_gap_is_a_practice_and_exam_rule_only(self):
        # final review N6: with no document type (the CLI, the questionnaire, the Antología's finishing passes) a hard
        # break counted as a hole too; the rule is the creator's for practices and exams (L87)
        for kind in (None, "antologia", "resumen", "cuestionario", "proyecto"):
            hard = Document()
            lines_of(hard, 27, 10)                          # 42% of the page
            hard.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
            exact(hard.add_paragraph("Tema 2"), 12)
            path = self.tmp / "hard.docx"
            hard.save(path)
            _, problems = check_pages.check(path, kind)
            self.assertFalse([p for p in problems if "hueco" in p], (kind, problems))
        _, problems = check_pages.check(path, "practicas")   # the diagnosis's category name
        self.assertTrue([p for p in problems if "hueco" in p], problems)

    def test_a_forced_break_before_the_rubric_or_the_answers_or_after_a_full_page_passes(self):
        for label in ("Rúbricas", "Respuestas correctas", "Hoja de respuestas", "Distribución de puntos"):
            doc = Document()
            lines_of(doc, 27, 10)
            doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
            exact(doc.add_paragraph(label), 12)
            path = self.tmp / "free.docx"
            doc.save(path)
            _, problems = check_pages.check(path, "practica")
            self.assertFalse([p for p in problems if "hueco" in p], (label, problems))
        full = Document()
        lines_of(full, 56, 10)                              # 86%: what is left is within MAX_GAP
        full.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
        exact(full.add_paragraph("Parte 2"), 12)
        path = self.tmp / "full.docx"
        full.save(path)
        self.assertFalse([p for p in check_pages.check(path, "practica")[1] if "hueco" in p])

    def test_a_page_break_after_a_page_with_room_passes(self):
        doc = Document()
        lines_of(doc, 30, 10.8)
        exact(doc.add_paragraph(), 12)
        doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
        exact(doc.add_paragraph("Rúbrica"), 12)
        _, problems = self.check(doc)
        self.assertFalse(any("página en blanco" in p for p in problems), problems)


if __name__ == "__main__":
    unittest.main()


@unittest.skipUnless(ARIAL.exists(), "the page model measures text with the macOS Arial files")
class ParagraphBorders(unittest.TestCase):
    """Word draws a paragraph border with its space and its width, and the page grows by them (Word PDF of a
    practice, 2026-11-03: the model left them out and lost about 40 pt on two pages, so a part jumped a page that
    the check said fit)."""

    def test_a_boxed_case_grows_by_its_top_and_bottom_borders(self):
        import practice_docx
        doc = Document()
        p = practice_docx.case_box(exact(doc.add_paragraph("Caso: una soda."), 12))
        self.assertAlmostEqual(sum(docx_pages.paragraph_lines(p, WIDTH)), 12 + 2 * (4 + 0.75 + docx_pages.BORDER_EXTRA),
                               places=2)

    def test_answer_lines_grow_by_the_border_between_them_and_the_last_one(self):
        import practice_docx
        doc = Document()
        exact(doc.add_paragraph("1.1. Escriba una idea."), 12)
        practice_docx.answer_lines(doc, 2, before=0)
        lines = [exact(p, 12) for p in doc.paragraphs[1:]]
        self.assertAlmostEqual(sum(sum(docx_pages.paragraph_lines(p, WIDTH)) for p in lines),
                               2 * 12 + 2 * (1 + 0.75 + docx_pages.BORDER_EXTRA), places=2)

    def test_a_question_with_two_answer_lines_takes_what_word_gives_it(self):
        # Word PDF, 2026-11-03: one-line questions with 2 answer lines one after another start 89.3 pt apart.
        import copy
        import practice_docx
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from test_practice_checks import SPEC
        spec = copy.deepcopy(SPEC)
        spec["partes"][0].pop("caso")
        spec["partes"][0]["items"] = [dict(spec["partes"][0]["items"][1], id=f"1.{n}.", lineas=2,
                                           pregunta="M – Modificar. ¿Qué se puede cambiar o ampliar?")
                                      for n in range(1, 6)]
        out = Path(tempfile.mkdtemp()) / "out.docx"
        practice_docx.build(spec, str(out))
        check_pages.check(out, "practica")
        starts = [y for page, y, label in check_pages.POS if page == 1 and label.startswith("1.")]
        pitches = [b - a for a, b in zip(starts[1:], starts[2:])]
        for pitch in pitches:
            self.assertAlmostEqual(pitch, 89.3, delta=1.0)


class AnswerPages(unittest.TestCase):
    """The answers take the pages they need; only the rubric must fit on one page (creator, 2026-10-25)."""

    def build(self, label):
        doc = Document()
        doc.add_paragraph("Práctica")
        doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
        doc.add_paragraph(label).runs[0].bold = True
        for i in range(90):
            doc.add_paragraph(f"{i + 1}. Respuesta completa y exacta de la pregunta, sin acortarla para que entre.")
        path = Path(tempfile.mkdtemp()) / "p.docx"
        doc.save(path)
        try:
            return check_pages.check(path)[1]
        finally:
            shutil.rmtree(path.parent)

    def test_answers_over_several_pages_pass(self):
        self.assertFalse([p for p in self.build("Respuestas") if "respuestas" in p])

    def test_a_rubric_over_several_pages_is_still_reported(self):
        self.assertIn("la sección de rúbrica ocupa", " ".join(self.build("Rúbrica")))


@unittest.skipUnless(ARIAL.exists(), "the page model measures text with the macOS Arial files")
class OrphanEnds(unittest.TestCase):
    """Nota 4 (Beta 3): what closes an RA, a theme or a subtheme never opens a page alone before the next heading.
    Creator: «si es un componente, la única manera de que valga solo es que ocupe un 30% del espacio […] Con el texto
    igual, si el texto que pasa a la otra página es menor al 25% de la página, es texto huérfano»."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def doc(self, spill_lines=0, table=False, after_table=0):
        """A theme that fills page 1 (36 lines of 18 pt) and spills `spill_lines` lines, or a small table followed by
        `after_table` lines, onto page 2, before the next theme's heading."""
        doc = Document()
        exact(doc.add_heading("Tema 1", 2), 18)
        lines_of(doc, 35, 18)
        lines_of(doc, spill_lines, 18)
        if table:
            t = doc.add_table(rows=2, cols=2)
            for row in t.rows:
                trPr = row._tr.get_or_add_trPr()
                trPr.append(OxmlElement("w:cantSplit"))
                for c in row.cells:
                    c.text = "dato"
            lines_of(doc, after_table, 18)
        exact(doc.add_heading("Tema 2", 2), 18)
        lines_of(doc, 3, 18)
        return doc

    def orphans(self, doc, document="antologia"):
        path = self.tmp / "doc.docx"
        doc.save(path)
        return [p for p in check_pages.check(path, document)[1] if "queda solo arriba de la página" in p]

    def test_a_change_counts_the_orphan_only_when_it_wrote_the_end(self):
        """Verifier 5a: adding the next heading (a new RA after a delivered one) does not make the old end the change's
        finding; the end is the content it closes, so only a change that wrote it is refused (nota 106.3)."""
        import ownership
        doc = self.doc(spill_lines=6)
        after = [q for q in doc.paragraphs][-3:]
        for k, q in enumerate(after):
            q.runs[0].text = f"nuevo {k}"   # the new RA's own paragraphs, told apart from the old filler
        path = self.tmp / "doc.docx"
        doc.save(path)
        paras = Document(path).paragraphs
        heading = next(q for q in paras if q.text == "Tema 2")
        end = paras[paras.index(heading) - 1]
        def found(units):
            scope = {ownership.paragraph_hash(q._p) for q in units} - {None}
            return [m for m in check_pages.check(path, "antologia", scope)[1] if "queda solo arriba de la página" in m]
        self.assertEqual(found([heading] + paras[paras.index(heading) + 1:]), [])
        self.assertEqual(len(found([end])), 1)

    def test_text_under_a_quarter_of_the_page_before_the_next_heading_is_an_orphan(self):
        found = self.orphans(self.doc(spill_lines=6))
        self.assertEqual(len(found), 1, found)
        self.assertIn("«Tema 2»", found[0])
        self.assertIn("25 %", found[0])

    def test_a_component_under_30_percent_of_the_page_before_the_next_heading_is_an_orphan(self):
        found = self.orphans(self.doc(table=True))
        self.assertEqual(len(found), 1, found)
        self.assertIn("30 %", found[0])

    def test_a_component_with_text_that_reaches_30_percent_is_not_an_orphan(self):
        self.assertEqual(self.orphans(self.doc(table=True, after_table=12)), [])

    def test_text_over_a_quarter_of_the_page_is_not_an_orphan(self):
        self.assertEqual(self.orphans(self.doc(spill_lines=12)), [])

    def test_only_the_anthology_is_checked(self):
        self.assertEqual(self.orphans(self.doc(spill_lines=6), document="práctica"), [])

    def test_orphan_way_out(self):
        # Refused: six lines of text alone at the top of page 2. Way out (b): reduce the theme by those lines so its
        # end fits on page 1; way out (a): add text until it fills a quarter of the page. Both pass.
        self.assertTrue(self.orphans(self.doc(spill_lines=6)))
        self.assertEqual(self.orphans(self.doc(spill_lines=0)), [])
        self.assertEqual(self.orphans(self.doc(spill_lines=10)), [])
