"""Build a practice DOCX in the user's sample format from a JSON spec.

Usage: PYTHONPATH=<python-docx deps> python3 practica_docx.py spec.json output.docx
The spec must include «colegio» and «docente» (asked once when the job starts).
Layout follows skills/brook/references/practice-template.md: title «Práctica N – RA<n>», student data block,
Indicaciones generales, case title and Caso, numbered parts with answer lines,
then «Rúbricas» on its own page and «Respuestas correctas» on another page.
Arial 12, justified text, no fields that make Word prompt on open.
"""
import copy
import json
import re
import sys
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_LINE_SPACING, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

from pie_paginas import empty_footer, page_bar

from encabezado import set_crest
from idioma import spanish
from sello import sellar

FONT = "Arial"
J = WD_ALIGN_PARAGRAPH.JUSTIFY
C = WD_ALIGN_PARAGRAPH.CENTER
L = WD_ALIGN_PARAGRAPH.LEFT
HEADER_FILL = "D9D9D9"  # formal: bold text on light grey, no colours
# Built from the user's sample and their own layout adjustments: header with the MEP and
# government logos (transparent, behind the text), a text box with the school and teacher names,
# and the school crest; page size and margins. Only {{COLEGIO}} and {{DOCENTE}} change per job.
TEMPLATE = Path(__file__).resolve().parent.parent / "assets" / "plantilla-practica.docx"


def set_font(style):
    style.font.name = FONT
    style.font.size = Pt(12)
    rpr = style.element.get_or_add_rPr()
    fonts = rpr.find(qn("w:rFonts"))
    if fonts is None:
        fonts = OxmlElement("w:rFonts")
        rpr.append(fonts)
    for attr in ("ascii", "hAnsi", "eastAsia", "cs"):
        fonts.set(qn("w:" + attr), FONT)
    for attr in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):
        fonts.attrib.pop(qn("w:" + attr), None)


def para(doc, text="", bold=False, size=None, align=J, after=0, before=0):
    p = doc.add_paragraph()
    p.alignment = align
    p.paragraph_format.space_after = Pt(after)
    p.paragraph_format.space_before = Pt(before)
    if text:
        add_runs(p, text, bold, size)
    return p


def add_runs(p, text, bold=False, size=None):
    # «**label**» marks bold segments inside a line.
    parts = text.split("**")
    for i, part in enumerate(parts):
        if not part:
            continue
        r = p.add_run(part)
        r.bold = bold or (i % 2 == 1)
        if size:
            r.font.size = Pt(size)


BULLET_GAP = Pt(7.5)  # width of «•» plus a non-breaking space in Arial 12


def bullet(doc, text):
    # «•» + one non-breaking space: justified lines stretch ordinary spaces (and tabs jump),
    # which left a different gap after each bullet; the hanging indent aligns wrapped lines.
    p = para(doc, after=2)
    p.paragraph_format.left_indent = Inches(0.2) + BULLET_GAP
    p.paragraph_format.first_line_indent = -BULLET_GAP
    add_runs(p, "•\u00a0" + text)
    return p


def answer_lines(doc, n):
    for i in range(n):
        p = para(doc, " ", after=0, before=10)
        # A question and its answer lines stay on one page (short-answer questions may flow, whole).
        p.paragraph_format.keep_with_next = i < n - 1
        pbdr = OxmlElement("w:pBdr")
        # Word merges consecutive paragraphs with equal borders into one box, so a lone bottom
        # border draws a single line; the «between» border draws the lines in between.
        for side in ("bottom", "between"):
            edge = OxmlElement("w:" + side)
            for k, v in (("val", "single"), ("sz", "6"), ("space", "1"), ("color", "808080")):
                edge.set(qn("w:" + k), v)
            pbdr.append(edge)
        p._p.get_or_add_pPr().append(pbdr)


def shade(cell, color):
    tcpr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), color)
    tcpr.append(shd)


def rubric_table(doc, rows, total):
    """Rubric text at 12 pt like the rest of the document; only when it does not fit on one page it drops to
    11 pt, which is the floor (creator, 2026-10-14). If it does not fit at 11 pt either, the descriptions must be
    shortened or rewritten: building stops instead of shrinking further or splitting the table."""
    from paginas_docx import table_height
    sec = doc.sections[0]
    width = (sec.page_width - sec.left_margin - sec.right_margin) / 12700
    room = (sec.page_height - sec.top_margin - sec.bottom_margin) / 12700 - 40   # the «Rúbrica» title above it
    for size in (12, 11):
        table = _rubric(doc, rows, total, size)
        if table_height(table, width) <= room:
            return table
        table._tbl.getparent().remove(table._tbl)
    sys.exit("La rúbrica no entra en una página ni a 11 pt: acorte o replantee las descripciones.")


def _rubric(doc, rows, total, size):
    """Rubric shared by practices and projects (creator, 2026-10-14): it ALWAYS fits on one page, never split.
    Fixed column layout across the full text width, so Word cannot redistribute the columns; «Puntos» gets only
    the width of its own word (the teacher writes a single number from 0 to 3) and the rest goes to the text
    columns. `rows` is [(aspect, [logrado, en proceso, no logrado])]."""
    from paginas_docx import SCALE, font
    sec = doc.sections[0]
    text_w = (sec.page_width - sec.left_margin - sec.right_margin) / 12700          # points
    points_w = font(12, True).getlength("Puntos") / SCALE + 2 * 5.4 + 3              # word + cell padding + slack
    rest = text_w - points_w
    # The aspects column is at least as wide as its longest word (measured bold, the safe side), and the
    # three descriptor columns share the rest equally.
    longest = max(font(size or 12, True).getlength(w.strip("*")) / SCALE
                  for a, _ in rows for w in a.split()) + 2 * 5.4 + 3
    aspect_w = max(rest * 0.22, longest)
    widths = [aspect_w, *[(rest - aspect_w) / 3] * 3, points_w]
    heads = ["Aspectos para evaluar", "Logrado\n(3 pts)", "En proceso\n(2 pts)", "No logrado\n(0 pts)", "Puntos"]
    table = doc.add_table(rows=1, cols=5)
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    tblPr = table._tbl.tblPr
    lay = OxmlElement("w:tblLayout"); lay.set(qn("w:type"), "fixed"); tblPr.append(lay)
    for gc, w in zip(table._tbl.tblGrid.findall(qn("w:gridCol")), widths):
        gc.set(qn("w:w"), str(int(w * 20)))
    for cell, h, w in zip(table.rows[0].cells, heads, widths):
        cell.width = Pt(w)
        p = cell.paragraphs[0]; p.alignment = C
        add_runs(p, h, bold=True)
        shade(cell, HEADER_FILL)
        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
    th = OxmlElement("w:tblHeader"); th.set(qn("w:val"), "true")
    table.rows[0]._tr.get_or_add_trPr().append(th)
    for aspecto, rubrica in rows:
        row = table.add_row()
        cant = OxmlElement("w:cantSplit"); cant.set(qn("w:val"), "true"); row._tr.get_or_add_trPr().append(cant)
        for cell, v, w in zip(row.cells, [aspecto, *rubrica, ""], widths):
            cell.width = Pt(w)
            p = cell.paragraphs[0]; p.alignment = L
            add_runs(p, v, size=size)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
    row = table.add_row()
    merged = row.cells[0].merge(row.cells[3])
    p = merged.paragraphs[0]; p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    add_runs(p, f"**Total: {total} puntos**")
    # Every row keeps with the next one: the rubric moves as one block and can never be split across pages.
    for row in list(table.rows)[:-1]:
        for c in row.cells:
            for cp in c.paragraphs:
                cp.paragraph_format.keep_with_next = True
    return table


def answer_table(doc, spec):
    """Table to complete: given columns filled, the remaining columns left blank for the student
    (rows given as [] are fully blank, e.g. a sorting table with one column per category).

    spec = {"encabezados": [...], "filas": [[...], ...], "anchos": [inches, ...]}
    """
    heads = spec["encabezados"]
    table = doc.add_table(rows=1, cols=len(heads))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    widths = [Inches(w) for w in spec["anchos"]]
    for cell, h, w in zip(table.rows[0].cells, heads, widths):
        cell.width = w
        p = cell.paragraphs[0]; p.alignment = C
        add_runs(p, h, bold=True)
        shade(cell, HEADER_FILL)
    trpr = table.rows[0]._tr.get_or_add_trPr()
    th = OxmlElement("w:tblHeader"); th.set(qn("w:val"), "true"); trpr.append(th)
    for values in spec["filas"]:
        row = table.add_row()
        cant = OxmlElement("w:cantSplit"); cant.set(qn("w:val"), "true"); row._tr.get_or_add_trPr().append(cant)
        if spec.get("alto_fila"):
            # Room to write by hand in cells the student completes.
            row.height = Inches(spec["alto_fila"])
        for cell, v, w in zip(row.cells, list(values) + [""] * (len(heads) - len(values)), widths):
            cell.width = w
            p = cell.paragraphs[0]; p.alignment = L
            p.paragraph_format.space_before = Pt(4); p.paragraph_format.space_after = Pt(4)
            add_runs(p, v)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
    keep_table(table)
    # No empty spacer paragraph after a table: it can land at the top of the next page as a blank line.
    # The next heading or question carries its own space before.


TABLE_AIR = 12  # points between a question or list and the table below it


def options_row(doc, options):
    """Multiple-choice options side by side in one bordered row, the letter inside each cell («K) Texto»)."""
    table = doc.add_table(rows=1, cols=len(options))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    for cell, (letter, text) in zip(table.rows[0].cells, options):
        cell.width = Inches(6.9 / len(options))
        p = cell.paragraphs[0]; p.alignment = L
        p.paragraph_format.space_before = Pt(4); p.paragraph_format.space_after = Pt(4)
        add_runs(p, f"**{letter})** {text}")
        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
    keep_table(table)


def word_box(doc, words):
    """Words to choose from, in a bordered box, centered and well spaced (never inline in the question).
    The dot is glued to the word before it so a line never starts with «·»."""
    table = doc.add_table(rows=1, cols=1)
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    cell = table.rows[0].cells[0]
    cell.width = Inches(6.9)
    p = cell.paragraphs[0]; p.alignment = C
    p.paragraph_format.space_before = Pt(6); p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.line_spacing = 1.2
    add_runs(p, "\u00a0\u00a0\u00a0·    ".join(words))
    keep_table(table)
    for par in cell.paragraphs:
        par.paragraph_format.keep_with_next = True
    # Exactly TABLE_AIR points of air: an empty paragraph would otherwise take a full line at 1.08 spacing
    # plus its space after (about 21 pt in Word; RA2 PDF, 2026-10-14).
    gap = keep(para(doc, after=0))
    gap.paragraph_format.line_spacing = Pt(TABLE_AIR)
    gap.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY


def keep(p):
    """Keep this paragraph on the same page as the next one (question → list → table)."""
    p.paragraph_format.keep_with_next = True
    return p


def keep_table(table):
    """A table never splits across pages: rows can't break and every row but the last keeps
    with the next, so Word moves the whole table (and its question) to the next page."""
    rows = table.rows
    for i, row in enumerate(rows):
        for cell in row.cells:
            for p in cell.paragraphs:
                p.paragraph_format.keep_with_next = i < len(rows) - 1


def page_break(doc):
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


def item_label(parte, item):
    """«**1.1.** » before an item, or nothing when its part has a single item: numbering one thing is noise
    (creator, 2026-10-14). Non-numeric labels (e.g. «Clave final.») are always kept."""
    alone = len(parte["items"]) == 1 and re.fullmatch(r"\d+(\.\d+)*\.?", item["id"].strip())
    return "" if alone else f"**{item['id']}** "


def rubric_rows(spec):
    """One rubric row per item; an item with `rubrica_grupos` (e.g. a 12-row table graded in
    groups of 4) gets one row per group instead of a single all-or-nothing row."""
    for parte in spec["partes"]:
        for item in parte["items"]:
            # An empty list means the item is graded together with another item's rubric row.
            grupos = item.get("rubrica_grupos")
            for grupo in [item] if grupos is None else grupos:
                yield f"{item_label(parte, item)}{grupo['aspecto']}", grupo["rubrica"]


def student_block(doc, unidad, total):
    """Student data block as in the teacher's sample (creator, 2026-10-13), shared by practices and projects:
    two aligned columns, long blanks drawn with underscore tab leaders across the full text width,
    no «Valor», no learning outcome, no objective."""
    sec = doc.sections[0]
    text_w = (sec.page_width - sec.left_margin - sec.right_margin) / 914400
    mid, right_col = text_w * 0.47, text_w * 0.47 + 0.25
    def form_line(left, left_value=None, right=None, after=6):
        p = para(doc, align=L, after=after)
        ts = p.paragraph_format.tab_stops
        add_runs(p, f"**{left}** " + (left_value or ""))
        if left_value is None:
            ts.add_tab_stop(Inches(mid), WD_TAB_ALIGNMENT.LEFT, WD_TAB_LEADER.LINES); p.add_run("\t")
        if right:
            ts.add_tab_stop(Inches(right_col)); p.add_run("\t")
            add_runs(p, f"**{right}** ")
            ts.add_tab_stop(Inches(text_w), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.LINES); p.add_run("\t")
        return p
    para(doc, f"**Unidad de estudio:** {unidad}", align=L, after=6)
    form_line("Total de puntos:", f"{total} puntos", "Puntos obtenidos:")
    form_line("Porcentaje obtenido:", None, "Nota obtenida:")
    form_line("Fecha de entrega:", after=12)


def build(spec, out):
    doc = Document(str(TEMPLATE))
    for key in ("colegio", "docente"):
        if not spec.get(key):
            sys.exit(f"Falta «{key}» en la especificación: se pregunta al iniciar el trabajo.")
    for t in doc.sections[0].header._element.iter(qn("w:t")):
        # Each name appears twice: the DrawingML text box and its VML fallback.
        t.text = t.text.replace("{{COLEGIO}}", spec["colegio"]).replace("{{DOCENTE}}", spec["docente"])
    set_crest(doc.sections[0].header, spec["colegio"], spec.get("escudo"))
    body = doc.element.body
    for child in list(body):
        if child.tag != qn("w:sectPr"):
            body.remove(child)
    core = doc.core_properties
    core.title = f"Práctica {spec['numero']}" + (f" – RA{spec['ra']}" if spec.get("ra") else "")
    core.subject = spec["unidad"]
    set_font(doc.styles["Normal"])
    doc.styles["Normal"].paragraph_format.space_after = Pt(0)

    rows = list(rubric_rows(spec))
    total = 3 * len(rows)
    ra = f" – RA{spec['ra']}" if spec.get("ra") else ""
    para(doc, f"Práctica {spec['numero']}{ra}", bold=True, size=16, align=C, after=10)
    student_block(doc, spec["unidad"], total)

    # General indications, adapted to the practice: delivery, modality and what each practice needs.
    para(doc, "Indicaciones generales", align=L, after=4)
    indicaciones = spec.get("indicaciones") or (
        ["Entregue el trabajo en la fecha y hora establecidas; si lo entrega después, se revisará de forma formativa."]
        + spec["instrucciones"]
        + ["Lea con atención las indicaciones de cada parte antes de responder.",
           "Material de apoyo: el libro de la unidad y los apuntes de clase."])
    for line in indicaciones:
        bullet(doc, line)
    para(doc, after=6)
    part_case = any(parte.get("caso") for parte in spec["partes"])
    if not part_case:
        para(doc, spec["titulo"], bold=True, size=14, align=C, after=10)
    if spec.get("caso"):
        para(doc, f"**Caso:** {spec['caso']}", after=8)

    for parte in spec["partes"]:
        keep(para(doc, parte["titulo"], bold=True, size=14, before=8, after=6))
        if parte.get("caso"):
            # A case placed only before the parts that use it, so unrelated parts are not confused by it;
            # the practice title is the case's name and goes right above it.
            keep(para(doc, spec["titulo"], bold=True, size=14, align=C, before=4, after=6))
            # The case is never split and travels with its part heading and first question block.
            p = keep(para(doc, f"**Caso:** {parte['caso']}", after=8))
            p.paragraph_format.keep_together = True
        for item in parte["items"]:
            lista = item.get("lista", [])
            # Real air (12 pt) between the text and the table under it (user, 2026-10-12).
            palabras = item.get("palabras", [])
            keep(para(doc, f"{item_label(parte, item)}{item['pregunta']}", before=8,
                      after=6 if lista else TABLE_AIR))
            if palabras:
                word_box(doc, palabras)
            for n, text in enumerate(lista, 1):
                # Numbered list the student sorts into the table below (by number).
                p = keep(para(doc, f"{n}. {text}", align=L, after=TABLE_AIR if n == len(lista) else 2))
                p.paragraph_format.left_indent = Inches(0.3)
            if item.get("opciones"):
                options_row(doc, item["opciones"])
            elif item.get("tabla"):
                if lista and all(not r for r in item["tabla"]["filas"]):
                    # Sorting table: every listed item must have a cell (none is left out).
                    cells = len(item["tabla"]["filas"]) * len(item["tabla"]["encabezados"])
                    assert cells >= len(lista), (item["id"], "tabla con menos casillas que elementos", cells, len(lista))
                answer_table(doc, item["tabla"])
            else:
                answer_lines(doc, item.get("lineas", 3))

    page_break(doc)
    para(doc, "Rúbricas", bold=True, size=14, align=C, after=8)
    rubric_table(doc, rows, total)

    # «Página X | Y» like the exams: it counts the practice and the rubric; the answers are the teacher's,
    # in their own section without numbering (creator, 2026-10-13).
    page_bar(doc.sections[0])
    teacher = doc.add_section(WD_SECTION.NEW_PAGE)
    empty_footer(teacher)
    para(doc, "Respuestas correctas", bold=True, size=14, align=C, after=8)
    if spec.get("caso_titulo"):
        para(doc, spec["caso_titulo"], bold=True, align=C, after=8)
    for parte in spec["partes"]:
        for item in parte["items"]:
            # On the teacher's page a lone item is named by its part, so each answer is easy to find.
            label = item_label(parte, item) or f"**{parte['titulo'].split(' – ')[0]}.** "
            para(doc, f"{label}{item['pregunta']}", before=8, after=2)
            p = para(doc, f"**Respuesta:** {item['respuesta']}", after=4)
            p.paragraph_format.left_indent = Inches(0.3)
    doc.core_properties.title = f"Práctica {spec['numero']} - {spec['titulo']}"
    doc.save(out)
    spanish(out)   # every language mark in Spanish (creator rule, 2026-10-15)
    sellar(out, "practica")   # plugin version and document kind (spec S6)


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8") as fh:
        build(json.load(fh), sys.argv[2])
    print(sys.argv[2])
