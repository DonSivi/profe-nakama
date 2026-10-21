"""Tests for scripts/docx_pages.py and scripts/check_pages.py: the page model calibrated against Word.

Each test pins one rule learned by comparing the estimate with Word PDFs (2026-10-13 and 2026-10-14, see
skills/luffy/references/components.md and known-failures.md), so a later change cannot silently undo it.
The model measures text with the macOS Arial files; the tests are skipped where they are missing.

Run: PYTHONPATH=<python-packages> python3 -m unittest discover -s tests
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

ARIAL = docx_pages.FONT_DIR / docx_pages.FONT_FILES[False]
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
        self.assertTrue(any("queda justo en el límite" in p and "+3 pt" in p for p in problems), problems)

    def test_a_page_break_before_that_leaves_a_gap_fails(self):
        doc = Document()
        for _ in range(2):
            lines_of(doc, 40, 10)
            doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
        lines_of(doc, 30, 10)                               # page 3 half empty
        exact(doc.add_paragraph("Parte 2"), 12).paragraph_format.page_break_before = True
        _, problems = self.check(doc)
        self.assertTrue(any("por el salto de página antes de «Parte 2»" in p for p in problems), problems)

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

    def test_empty_paragraphs_before_a_page_break_on_a_full_page_fail(self):
        # Q18 (creator, 2026-10-20): groups 4, 5 and 7 of the project left a blank page before the rubric.
        doc = Document()
        lines_of(doc, 56, 10.8)                             # 93% of the page
        exact(doc.add_paragraph(), 12)
        doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
        exact(doc.add_paragraph("Rúbrica"), 12)
        _, problems = self.check(doc)
        self.assertTrue(any("página en blanco" in p for p in problems), problems)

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
