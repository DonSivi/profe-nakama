"""Build a practice DOCX from a JSON spec, following the blueprint in skills/brook/references/practice.md.

Usage: PYTHONPATH=<python-docx deps> python3 practice_docx.py spec.json output.docx
The spec must include «colegio» and «docente» (asked once when the job starts).
Layout follows skills/brook/references/practice.md: title «Práctica N – RA<n>», student data block,
Indicaciones generales, case title and Caso, numbered parts with answer lines,
then «Rúbricas» on its own page and «Respuestas correctas» on another page.
Arial 12, justified text, no fields that make Word prompt on open.
The build refuses a practice that breaks the rules `check_practice` checks (creator, 2026-11-01): an instruction or
item that asks to draw, a case under 4 lines, a written question with fewer than 2 answer lines and no declared
space to build («construir»: height in inches of a blank frame, for a diagram, a table or a chart), and a practice in
groups whose cases, groups, section size, answer blocks or directions do not match («grupos»: {"integrantes": [3, 3, 4],
"seccion": 10}; a part's «casos_grupo»: [{"grupo": 1, "titulo", "caso", "respuestas": {item id: answer}}]).
"""
import copy
import json
import random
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

from page_footer import empty_footer, page_bar

from header import base_document, set_crest
from language import spanish
from table_style import center_all
from stamp import apply

FONT = "Arial"
J = WD_ALIGN_PARAGRAPH.JUSTIFY
C = WD_ALIGN_PARAGRAPH.CENTER
L = WD_ALIGN_PARAGRAPH.LEFT
HEADER_FILL = "D9D9D9"  # formal: bold text on light grey, no colours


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


LINES_AIR = 18  # points of air between the last answer line and the next question («hay que dejar aire siempre»)
MIN_LINES = 2    # every written question has at least 2 answer lines (creator, 2026-11-01)
MIN_CASE_LINES = 4
CASE_PAD = 5     # points between the case's box and its text

# Asking to draw (creator, 2026-10-25): never an activity that depends on drawing; labelling a given diagram
# («Rotule…») stays allowed. Fields with answers or the case's own story are not instructions.
DRAWING = re.compile(r"(?<![\wáéíóúñ])(dibuj(?:e|en|ar|o|os)|bocetos?|viñetas en blanco)(?![\wáéíóúñ])", re.I)
NOT_INSTRUCTIONS = ("respuesta", "caso", "solucion", "clave", "correcta")


def drawing_requests(spec, where=""):
    """[(where, text)] of every instruction or item in a spec (practice, project or exam) that asks to draw."""
    out = []
    items = spec.items() if isinstance(spec, dict) else enumerate(spec, 1) if isinstance(spec, list) else []
    for key, value in items:
        if isinstance(key, str) and key.lower().startswith(NOT_INSTRUCTIONS):
            continue
        here = f"{where} > {key}" if where else str(key)
        if isinstance(value, str):
            if DRAWING.search(value) and "rotul" not in value.lower():
                out.append((here, value))
        else:
            out.extend(drawing_requests(value, here))
    return out


def check_drawing(spec):
    """Stop the build when a spec asks to draw (practices, projects and exams)."""
    bad = drawing_requests(spec)
    if bad:
        sys.exit("Consignas que piden dibujar (nunca una actividad que dependa de dibujar; rotular un diagrama dado "
                 "sí vale):\n" + "\n".join(f"- {w}: «{t}» → pide dibujar" for w, t in bad))


def case_box(p):
    """The case goes in a box, apart from the instructions and the questions (creator, 2026-11-01)."""
    p.paragraph_format.left_indent = Pt(CASE_PAD)
    p.paragraph_format.right_indent = Pt(CASE_PAD)
    pbdr = OxmlElement("w:pBdr")
    for side in ("top", "left", "bottom", "right"):
        edge = OxmlElement("w:" + side)
        for k, v in (("val", "single"), ("sz", "6"), ("space", "4"), ("color", "auto")):
            edge.set(qn("w:" + k), v)
        pbdr.append(edge)
    p._p.get_or_add_pPr().append(pbdr)
    return p


def case_lines(text):
    """Lines the case takes in the document, measured with the real Arial 12 metrics at the box's text width."""
    from docx_pages import paragraph_lines
    doc = base_document()
    set_font(doc.styles["Normal"])
    p = case_box(para(doc, f"**Caso:** {text}"))
    sec = doc.sections[0]
    width = (sec.page_width - sec.left_margin - sec.right_margin) / 12700 - CASE_PAD
    return len(paragraph_lines(p, width))


def written(item):
    """A question answered on lines (no table, no options)."""
    return not item.get("tabla") and not item.get("opciones") and not item.get("correspondencia")


INLINE_LIST = re.compile(r"(^|\s)1[.)]\s.+\s2[.)]\s", re.S)


def inline_numbering(answer):
    """True for an answer numbered inline inside one paragraph («1. … 2. …»), which must be a list instead."""
    return isinstance(answer, str) and bool(INLINE_LIST.search(answer))


def answer_list(doc, parts, indent=0.3):
    """A multi-part answer (creator, 2026-10-25): one numbered part per line with a hanging indent, left-aligned;
    a part given as [text, alternative, …] lists its other valid answers under it, one level deeper."""
    hang = Inches(0.3)
    last = None
    for k, part in enumerate(parts, 1):
        text, subs = (part[0], part[1:]) if isinstance(part, list) else (part, [])
        for level, line in [(0, f"{k}. {text}")] + [(1, f"– {s}") for s in subs]:
            last = para(doc, line, align=L, after=2)
            last.paragraph_format.left_indent = Inches(indent) + hang * (level + 1)
            last.paragraph_format.first_line_indent = -hang
    if last is not None:
        last.paragraph_format.space_after = Pt(8)


def answer_block(doc, answer, indent=0.3):
    """«Respuesta: …» on one paragraph, or «Respuestas:» in bold on its own line above the numbered list."""
    if isinstance(answer, list):
        head = para(doc, "**Respuestas:**", align=L, after=2)
        head.paragraph_format.left_indent = Inches(indent)
        answer_list(doc, answer, indent)
        return
    p = para(doc, f"**Respuesta:** {answer}", after=4)
    p.paragraph_format.left_indent = Inches(indent)


def group_problems(spec):
    """A practice in groups (creator, 2026-11-01): the teacher's distribution for THIS practice («grupos»: members of
    each group, which may differ, and the section size when known), one case per group with its own answer block, and
    directions that say the same numbers."""
    parts = [p for p in spec["partes"] if p.get("casos_grupo")]
    if not parts:
        return []
    dist = spec.get("grupos")
    if not dist or not dist.get("integrantes"):
        return [("grupos", "falta la distribución de los grupos que dio el docente para esta práctica")]
    sizes, out = dist["integrantes"], []
    if dist.get("seccion") and sum(sizes) != dist["seccion"]:
        out.append(("grupos", f"los grupos suman {sum(sizes)} estudiantes y la sección tiene {dist['seccion']}"))
    for part in parts:
        cases = part["casos_grupo"]
        if len(cases) != len(sizes):
            out.append((part["titulo"], f"hay {len(cases)} casos para {len(sizes)} grupos: un caso por grupo"))
        if sorted(c.get("grupo") for c in cases) != list(range(1, len(cases) + 1)):
            out.append((part["titulo"], "los casos no van numerados por grupo del 1 en adelante"))
        for c in cases:
            for item in part["items"]:
                answer = (c.get("respuestas") or {}).get(item["id"])
                if not answer:
                    out.append((part["titulo"], f"el caso del grupo {c.get('grupo')} no tiene la respuesta de {item['id']}"))
                elif inline_numbering(answer):
                    out.append((item["id"], f"respuesta del grupo {c.get('grupo')} con numeración seguida: escríbala como lista"))
    said = " ".join(spec.get("instrucciones", []) + spec.get("indicaciones", []))
    for n in re.findall(r"(\d+)\s+grupos", said):
        if int(n) != len(sizes):
            out.append(("indicaciones", f"las indicaciones dicen {n} grupos y son {len(sizes)}"))
    for n in re.findall(r"grupos de (\d+)", said):
        if int(n) not in sizes:
            out.append(("indicaciones", f"las indicaciones dicen grupos de {n} y los grupos son de {', '.join(map(str, sorted(set(sizes))))}"))
    return out


def check_practice(spec):
    """[(where, problem)] of the practice rules the build enforces (creator, 2026-11-01)."""
    out = [(w, f"«{t}» pide dibujar") for w, t in drawing_requests(spec)]
    cases = [("caso", spec.get("caso"))] + [(f"{part['titulo']}, caso", part.get("caso")) for part in spec["partes"]] \
        + [(f"{part['titulo']}, caso del grupo {c.get('grupo')}", c.get("caso"))
           for part in spec["partes"] for c in part.get("casos_grupo", [])]
    for where, text in cases:
        if text:
            n = case_lines(text)
            if n < MIN_CASE_LINES:
                out.append((where, f"el caso ocupa {n} líneas en el documento: necesita al menos {MIN_CASE_LINES}, "
                                   "con todos los datos para responder"))
    out += group_problems(spec)
    for part in spec["partes"]:
        for item in part["items"]:
            if inline_numbering(item.get("respuesta")):
                out.append((item["id"], "respuesta con numeración seguida en un solo párrafo: escríbala como lista"))
            if written(item) and item.get("lineas", 3) < MIN_LINES and not item.get("construir"):
                out.append((item["id"], f"pregunta escrita con menos de {MIN_LINES} líneas de respuesta: ponga "
                                        f"{MIN_LINES} o más, o declare un espacio para construir («construir»)"))
    return out


def build_space(doc, height):
    """A blank frame to build a diagram, a database table or a chart: lines would get in the way."""
    table = doc.add_table(rows=1, cols=1)
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.rows[0].cells[0].width = Inches(6.9)
    table.rows[0].height = Inches(height)
    keep_table(table)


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
    from docx_pages import table_height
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
    from docx_pages import SCALE, font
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


SYMBOLS = "%$@*#"


def correspondence(pairs, rng=random):
    """A matching item from its correct pairs [[concept, description], ...] (creator, 2026-10-25): column A shows each
    concept with a random symbol («* - Confidencialidad»), column B the descriptions shuffled and without letters,
    each with its parenthesis right next to it. Returns (rows, answer): the answer is the symbols in description
    order («$, %, #»). At most 5 concepts, one per symbol."""
    if len(pairs) > len(SYMBOLS):
        raise ValueError(f"correspondencia de {len(pairs)} conceptos: máximo {len(SYMBOLS)}, uno por símbolo")
    symbols = rng.sample(SYMBOLS, len(pairs))
    order = list(range(len(pairs)))
    rng.shuffle(order)
    rows = [[f"{symbols[i]} - {pairs[i][0]}", "(       )", pairs[order[i]][1]] for i in range(len(pairs))]
    return rows, ", ".join(symbols[j] for j in order)


def correspondence_table(doc, pairs, heads=("Columna A", "", "Columna B")):
    """Draws a matching item and returns its answer; the parentheses sit right-aligned, next to column B."""
    rows, answer = correspondence(pairs)
    answer_table(doc, {"encabezados": list(heads), "filas": rows, "anchos": [1.9, 0.7, 4.3], "alinear": "lrl"})
    return answer


def answer_table(doc, spec):
    """Table to complete: given columns filled, the remaining columns left blank for the student
    (rows given as [] are fully blank, e.g. a sorting table with one column per category).

    spec = {"encabezados": [...], "filas": [[...], ...], "anchos": [inches, ...], optional "alinear": "lrl"}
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
        align = spec.get("alinear", "l" * len(heads))     # per column: l, r or c
        for col, (cell, v, w) in enumerate(zip(row.cells, list(values) + [""] * (len(heads) - len(values)), widths)):
            cell.width = w
            p = cell.paragraphs[0]
            p.alignment = {"l": L, "r": WD_ALIGN_PARAGRAPH.RIGHT, "c": C}[align[col]]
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
    """Keep this paragraph on the same page as the next one (question → list → table), and never split it
    (creator, 2026-11-02: an exam exercise was cut across two pages)."""
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.keep_together = True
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


def new_page(doc, text, **kw):
    """A heading that starts a new page, with no empty paragraph before it: empty paragraphs before a page
    break on a nearly full page spill over and leave a blank page (creator, 2026-10-20). Answer lines are blank
    paragraphs with a border: they stay (creator, 2026-10-25)."""
    body = doc.element.body
    while True:
        tail = [e for e in body if e.tag != qn("w:sectPr")]
        el = tail[-1] if tail else None
        if el is None or el.tag != qn("w:p") or "".join(el.itertext()).strip() \
                or el.findall(".//" + qn("w:drawing")) or el.findall(".//" + qn("w:br")) \
                or el.findall(".//" + qn("w:pBdr")):
            break
        body.remove(el)
    p = para(doc, text, **kw)
    p.paragraph_format.page_break_before = True
    return p


def item_label(part, item):
    """«**1.1.** » before an item, or nothing when its part has a single item: numbering one thing is noise
    (creator, 2026-10-14). Non-numeric labels (e.g. «Clave final.») are always kept."""
    alone = len(part["items"]) == 1 and re.fullmatch(r"\d+(\.\d+)*\.?", item["id"].strip())
    return "" if alone else f"**{item['id']}** "


def rubric_rows(spec):
    """One rubric row per item; an item with `rubrica_grupos` (e.g. a 12-row table graded in
    groups of 4) gets one row per group instead of a single all-or-nothing row."""
    for part in spec["partes"]:
        for item in part["items"]:
            # An empty list means the item is graded together with another item's rubric row.
            groups = item.get("rubrica_grupos")
            for group in [item] if groups is None else groups:
                yield f"{item_label(part, item)}{group['aspecto']}", group["rubrica"]


def student_block(doc, unit, total):
    """Student data block (creator, 2026-10-13), shared by practices and projects:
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
    para(doc, f"**Unidad de estudio:** {unit}", align=L, after=6)
    form_line("Total de puntos:", f"{total} puntos", "Puntos obtenidos:")
    form_line("Porcentaje obtenido:", None, "Nota obtenida:")
    form_line("Fecha de entrega:", after=12)


def build(spec, out):
    for key in ("colegio", "docente"):
        if not spec.get(key):
            sys.exit(f"Falta «{key}» en la especificación: se pregunta al iniciar el trabajo.")
    bad = check_practice(spec)
    if bad:
        sys.exit("La práctica no cumple las reglas:\n" + "\n".join(f"- {w}: {why}" for w, why in bad))
    doc = base_document()
    set_crest(doc.sections[0].header, spec["colegio"], spec.get("escudo"))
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
    directions = spec.get("indicaciones") or (
        ["Entregue el trabajo en la fecha y hora establecidas; si lo entrega después, se revisará de forma formativa."]
        + spec["instrucciones"]
        + ["Lea con atención las indicaciones de cada parte antes de responder.",
           "Material de apoyo: el libro de la unidad y los apuntes de clase."])
    for line in directions:
        bullet(doc, line)
    para(doc, after=6)
    part_case = any(part.get("caso") for part in spec["partes"])
    if not part_case:
        para(doc, spec["titulo"], bold=True, size=14, align=C, after=10)
    if spec.get("caso"):
        case_box(para(doc, f"**Caso:** {spec['caso']}", after=8))

    lines_before = False   # the previous item ended with answer lines: the next block leaves air after them
    for part in spec["partes"]:
        keep(para(doc, part["titulo"], bold=True, size=14, before=LINES_AIR if lines_before else 8, after=6))
        lines_before = False
        if part.get("caso"):
            # A case placed only before the parts that use it, so unrelated parts are not confused by it;
            # the practice title is the case's name and goes right above it.
            keep(para(doc, spec["titulo"], bold=True, size=14, align=C, before=4, after=6))
            # The case is never split and travels with its part heading and first question block.
            p = keep(case_box(para(doc, f"**Caso:** {part['caso']}", after=8)))
            p.paragraph_format.keep_together = True
        for c in part.get("casos_grupo", []):
            # One case per group (creator, 2026-11-01): each group answers the items with its own case.
            keep(para(doc, f"Caso del grupo {c['grupo']}: {c['titulo']}", bold=True, before=6, after=4))
            p = case_box(para(doc, c["caso"], after=8))
            p.paragraph_format.keep_together = True
        for item in part["items"]:
            entries = item.get("lista", [])
            # Real air (12 pt) between the text and the table under it (user, 2026-10-12).
            words = item.get("palabras", [])
            keep(para(doc, f"{item_label(part, item)}{item['pregunta']}", before=LINES_AIR if lines_before else 8,
                      after=6 if entries else TABLE_AIR))
            if words:
                word_box(doc, words)
            for n, text in enumerate(entries, 1):
                # Numbered list the student sorts into the table below (by number).
                p = keep(para(doc, f"{n}. {text}", align=L, after=TABLE_AIR if n == len(entries) else 2))
                p.paragraph_format.left_indent = Inches(0.3)
            if item.get("correspondencia"):
                item["respuesta"] = correspondence_table(doc, item["correspondencia"])
            elif item.get("opciones"):
                options_row(doc, item["opciones"])
            elif item.get("tabla"):
                if entries and all(not r for r in item["tabla"]["filas"]):
                    # Sorting table: every listed item must have a cell (none is left out).
                    cells = len(item["tabla"]["filas"]) * len(item["tabla"]["encabezados"])
                    assert cells >= len(entries), (item["id"], "tabla con menos casillas que elementos", cells, len(entries))
                answer_table(doc, item["tabla"])
            elif item.get("construir") and not item.get("lineas"):
                build_space(doc, item["construir"])
            else:
                answer_lines(doc, item.get("lineas", 3))
            lines_before = written(item) and not (item.get("construir") and not item.get("lineas"))

    new_page(doc, "Rúbricas", bold=True, size=14, align=C, after=8)
    rubric_table(doc, rows, total)

    # «Página X | Y» like the exams: it counts the practice and the rubric; the answers are the teacher's,
    # in their own section without numbering (creator, 2026-10-13).
    page_bar(doc.sections[0])
    teacher = doc.add_section(WD_SECTION.NEW_PAGE)
    empty_footer(teacher)
    para(doc, "Respuestas correctas", bold=True, size=14, align=C, after=8)
    if spec.get("caso_titulo"):
        para(doc, spec["caso_titulo"], bold=True, align=C, after=8)
    for part in spec["partes"]:
        if part.get("casos_grupo"):
            # One block per assigned case, to check group by group (creator, 2026-10-25).
            for c in part["casos_grupo"]:
                para(doc, f"Grupo {c['grupo']}: {c['titulo']}", bold=True, before=10, after=2)
                for item in part["items"]:
                    label = item_label(part, item) or f"**{part['titulo'].split(' – ')[0]}.** "
                    para(doc, f"{label}{item['pregunta']}", before=6, after=2)
                    answer_block(doc, c["respuestas"][item["id"]])
            continue
        for item in part["items"]:
            # On the teacher's page a lone item is named by its part, so each answer is easy to find.
            label = item_label(part, item) or f"**{part['titulo'].split(' – ')[0]}.** "
            para(doc, f"{label}{item['pregunta']}", before=8, after=2)
            answer_block(doc, item["respuesta"])
    doc.core_properties.title = f"Práctica {spec['numero']} - {spec['titulo']}"
    center_all(doc)
    import topic
    topic.refuse_material_output(out)   # the delivery gate: deliver.py copies it
    doc.save(out)
    spanish(out)   # every language mark in Spanish (creator rule, 2026-10-15)
    apply(out, "practica")   # plugin version and document kind (spec S6)


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8") as fh:
        build(json.load(fh), sys.argv[2])
    print(sys.argv[2])
