"""Build the «Plan de práctica pedagógica» from a JSON spec (skills/franky/references/teaching-plan.md).

Usage: pn teaching_plan_docx.py spec.json out.docx
Built from scratch, copying the MEP template's look: letter landscape, Century Gothic, an administrative
table and the five-column plan table. Every strategy and evidence paragraph is measured with Century Gothic
and the build stops if one exceeds MAX_LINES lines at its column width.
"""
import json
import re
import sys
from pathlib import Path

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt, RGBColor

from header import apply_header
from page_footer import page_bar
from language import spanish
from stamp import apply
import text_forms

# Century Gothic as in the MEP template; without it, a similar font the computer has (creator, 2026-11-03: «si no la
# encuentra que use Arial o Verdana o lo que encuentre … que sean similares, que no vayan a romper demasiado con
# nuestras reglas o controles»). Verdana is as wide as Century Gothic, so the 5-line limit still holds.
FONT_CHOICES = [("Century Gothic", "Century Gothic.ttf", "Century Gothic Bold.ttf"),
                ("Verdana", "Verdana.ttf", "Verdana Bold.ttf"), ("Arial", "Arial.ttf", "Arial Bold.ttf")]
FONT = "Century Gothic"
DARK = "1F3864"
MAX_LINES = 5
# Template column widths (inches), scaled to the text width.
PLAN_COLS = [2.0, 2.09, 2.3, 2.09, 1.09]   # MEP template «Plantilla-Practica-Pedagogica» (2026-10-15)
LABEL = 12   # labels and table headings
BODY = 10    # every cell of the plan rows
CELL_PAD = 5.4   # Word's default left/right cell margin, points
ADMIN_FRACTIONS = [0.357, 0.213, 0.04, 0.39]   # the administrative table's columns (name_fit.py measures the first)
DOCENTE_LABEL = "Nombre de la persona docente:"   # on its own line; the name goes below it


CATALOGS = json.loads((Path(__file__).resolve().parent.parent / "assets" / "plan-catalogs.json").read_text(encoding="utf-8"))
_sdt_id = [7300]


def catalog_value(name, value):
    """The catalog entry for a programme value (the catalog may number its entries: «7. Discernimiento…»)."""
    plain = lambda x: text_forms.key(re.sub(r"^\s*\d+\.\s*", "", x))   # any accents, capitals or spacing
    hit = next((c for c in CATALOGS[name] if plain(c) == plain(value)), None)
    if hit is None:
        # way-out: tcat
        sys.exit(f"«{value}» no está en el catálogo de {name} de la plantilla del MEP: {CATALOGS[name]}")
    return hit


def combo(p, name, value, size):
    """A Word combo box (content control) with the template's full choice list and the chosen value."""
    sdt = OxmlElement("w:sdt")
    pr = OxmlElement("w:sdtPr")
    rpr = OxmlElement("w:rPr")
    fonts = OxmlElement("w:rFonts"); fonts.set(qn("w:ascii"), FONT); fonts.set(qn("w:hAnsi"), FONT); rpr.append(fonts)
    sz = OxmlElement("w:sz"); sz.set(qn("w:val"), str(size * 2)); rpr.append(sz)
    pr.append(rpr)
    _sdt_id[0] += 1
    i = OxmlElement("w:id"); i.set(qn("w:val"), str(_sdt_id[0])); pr.append(i)
    box = OxmlElement("w:comboBox")
    for item in CATALOGS[name]:
        li = OxmlElement("w:listItem"); li.set(qn("w:displayText"), item); li.set(qn("w:value"), item); box.append(li)
    pr.append(box)
    sdt.append(pr)
    content = OxmlElement("w:sdtContent")
    r = OxmlElement("w:r")
    import copy
    r.append(copy.deepcopy(rpr))
    t = OxmlElement("w:t"); t.text = catalog_value(name, value); t.set(qn("xml:space"), "preserve"); r.append(t)
    content.append(r)
    sdt.append(content)
    p._p.append(sdt)


def _font_file(bold, family=None):
    import fonts   # macOS and Windows file names and folders
    return fonts.path(family or FONT, bold)


def choose_font():
    """The first font of FONT_CHOICES the computer has; a notice to the creator when it is not Century Gothic."""
    global FONT
    for family, _, _ in FONT_CHOICES:
        if _font_file(False, family) is not None:
            if family != FONT_CHOICES[0][0]:
                import report_failure
                report_failure.notice("planeamiento", f"fuente: sin Century Gothic, se usó {family}")
            FONT = family
            return family
    return None


_fonts = {}


def measure(text, size, bold=False):
    """Width of text in points with the plan's font (FONT), at 100x for hinting accuracy."""
    from PIL import ImageFont
    key = (FONT, size, bold)
    if key not in _fonts:
        path = _font_file(bold)
        if path is None:
            # way-out: tfont
            sys.exit(f"No se encontró la fuente {FONT} para medir las líneas.")
        _fonts[key] = ImageFont.truetype(str(path), size * 100)
    return _fonts[key].getlength(text) / 100


def line_count(runs, size, width):
    """Lines a paragraph takes: runs is [(text, bold)], wrapped word by word at width points."""
    words = []
    for text, bold in runs:
        for w in text.split(" "):
            if w:
                words.append((w, bold))
    lines, cur = 1, 0.0
    space = measure(" ", size)
    for w, bold in words:
        wl = measure(w, size, bold)
        if cur and cur + space + wl > width:
            lines, cur = lines + 1, wl
        else:
            cur = cur + space + wl if cur else wl
    return lines


def style_run(run, size, bold=False, color=None):
    run.font.name = FONT
    run._r.get_or_add_rPr().get_or_add_rFonts().set(qn("w:hAnsi"), FONT)
    run.font.size = Pt(size)
    run.bold = bold
    if color:
        run.font.color.rgb = RGBColor.from_string(color)


def tight(p, align=None, indent=None):
    pf = p.paragraph_format
    pf.space_before = Pt(0)
    pf.space_after = Pt(0)
    pf.line_spacing = 1.0
    if align is not None:
        p.alignment = align
    if indent is not None:
        pf.left_indent = Inches(indent)
    return p


def shade(cell, fill):
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto"); shd.set(qn("w:fill"), fill)
    cell._tc.get_or_add_tcPr().append(shd)


def borders(table):
    tblPr = table._tbl.tblPr
    b = OxmlElement("w:tblBorders")
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        e = OxmlElement(f"w:{side}")
        e.set(qn("w:val"), "single"); e.set(qn("w:sz"), "4"); e.set(qn("w:space"), "0"); e.set(qn("w:color"), "auto")
        b.append(e)
    tblPr.append(b)
    lay = OxmlElement("w:tblLayout"); lay.set(qn("w:type"), "fixed"); tblPr.append(lay)


def set_widths(table, widths):
    for gc, w in zip(table._tbl.tblGrid.findall(qn("w:gridCol")), widths):
        gc.set(qn("w:w"), str(int(w * 1440)))
    for row in table.rows:
        for cell, w in zip(row.cells, widths):
            cell.width = Inches(w)


def write(cell, runs, size, align=None, first=True, indent=None):
    """Add one paragraph of [(text, bold)] runs to a cell (reusing its empty first paragraph)."""
    p = cell.paragraphs[0] if first else cell.add_paragraph()
    tight(p, align, indent)
    for text, bold in runs:
        style_run(p.add_run(text), size, bold)
    return p


def exact_gap(doc, points):
    p = tight(doc.add_paragraph())
    p.paragraph_format.line_spacing = Pt(points)
    p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    return p


def admin_table(doc, spec, width):
    """Administrative data as in the MEP template: three columns (about 36 / 25 / 39 %) and a last row split
    57 / 43 % for «Competencias para el desarrollo humano» and «Eje de la política educativa»."""
    a = spec["datos"]
    t = doc.add_table(rows=6, cols=4)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    borders(t)
    set_widths(t, [width * f for f in ADMIN_FRACTIONS])
    title = t.cell(0, 0).merge(t.cell(0, 3))
    write(title, [("PLAN DE PRÁCTICA PEDAGÓGICA", True)], LABEL, WD_ALIGN_PARAGRAPH.CENTER)
    title.paragraphs[0].runs[0].font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
    shade(title, DARK)
    title.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER

    def field(r, c0, c1, label, value, catalog=None):
        cell = t.cell(r, c0).merge(t.cell(r, c1)) if c1 > c0 else t.cell(r, c0)
        if catalog:
            # Same drop-down list as the MEP template; the value always comes from its catalog.
            p = write(cell, [(f"{label}: ", True)], LABEL)
            combo(p, catalog, value, LABEL)
        elif label == "Nombre de la persona docente":
            # The label on its own line and the name below it (creator, 2026-12-10), one point smaller where it does
            # not fit its line (name_fit.py): label run, break run, name run.
            import name_fit
            p = write(cell, [(DOCENTE_LABEL, True)], LABEL)
            br = p.add_run()
            style_run(br, LABEL)
            br.add_break()
            style_run(p.add_run(value or ""), name_fit.reduced_pt("planeamiento", "docente", value) or LABEL)
        else:
            write(cell, [(f"{label}: ", True), (value or "", False)], LABEL)
    field(1, 0, 3, "Centro educativo", a["centro"])
    field(2, 0, 0, "Nombre de la persona docente", a["docente"])
    field(2, 1, 2, "Nivel", a["nivel"])
    field(2, 3, 3, "Curso lectivo", a["curso"])
    field(3, 0, 0, "Especialidad", a["especialidad"])
    field(3, 1, 2, "Modalidad", a["modalidad"], "modalidad")
    field(3, 3, 3, "Campo detallado", a.get("campo", ""))
    field(4, 0, 0, "Subárea", a["subarea"])
    field(4, 1, 2, "Unidad de estudio", a["unidad"])
    field(4, 3, 3, "Tiempo estimado", a["tiempo"])
    field(5, 0, 1, "Competencias para el desarrollo humano", a["competencias"], "competencias")
    field(5, 2, 3, "Eje de la política educativa", a["eje"], "eje")


def plan_table(doc, spec, width):
    scale = width / sum(PLAN_COLS)
    widths = [w * scale for w in PLAN_COLS]
    t = doc.add_table(rows=1, cols=5)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    borders(t)
    heads = ["Resultados de aprendizaje", "Saberes esenciales", "Estrategias para la mediación pedagógica",
             "Evidencias de aprendizaje", "Tiempo estimado (horas)"]
    for cell, h in zip(t.rows[0].cells, heads):
        write(cell, [(h, True)], LABEL, WD_ALIGN_PARAGRAPH.CENTER)
        cell.paragraphs[0].runs[0].font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        shade(cell, DARK)
        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
    th = OxmlElement("w:tblHeader"); th.set(qn("w:val"), "true")
    t.rows[0]._tr.get_or_add_trPr().append(th)

    usable = [w * 72 - 2 * CELL_PAD for w in widths]
    problems = []
    for ra in spec["resultados"]:
        cells = t.add_row().cells
        write(cells[0], [(ra["texto"], False)], BODY)
        marks = {1: ("•", 0.0), 2: ("◦", 0.18), 3: ("▪", 0.36)}
        for k, (level, text) in enumerate(ra["saberes"]):
            mark, ind = marks[level]
            # Hanging indent: a wrapped line lines up with the text, not under the bullet.
            p = write(cells[1], [(f"{mark}\t{text}", False)], BODY, first=(k == 0), indent=ind + 0.17)
            p.paragraph_format.first_line_indent = Inches(-0.17)
            p.paragraph_format.tab_stops.add_tab_stop(Inches(ind + 0.17))
        # An RA with no material behind it keeps columns 3 and 4 blank, with only the template's «D/» and «E/»
        # marks so the teacher can write next to them (creator, 2026-10-14).
        if not ra["estrategias"]:
            write(cells[2], [("D/ ", False)], BODY, WD_ALIGN_PARAGRAPH.LEFT)
            write(cells[2], [], BODY, first=False)
            write(cells[2], [("E/ ", False)], BODY, WD_ALIGN_PARAGRAPH.LEFT, first=False)
        if not ra["evidencias"]:
            tight(cells[3].paragraphs[0])
        # Column 3: D/ then E/ paragraphs, one empty paragraph between them; the prefix always stays.
        for k, (who, text) in enumerate(ra["estrategias"]):
            runs = [(f"{who}/ ", False), (text, False)]
            n = line_count(runs, BODY, usable[2])
            if n > MAX_LINES:
                problems.append(f"RA{ra['numero']} {who}/ ocupa {n} líneas: «{text[:60]}…»")
            if k:
                write(cells[2], [], BODY, first=False)
            write(cells[2], runs, BODY, WD_ALIGN_PARAGRAPH.LEFT, first=(k == 0))
        # Column 4: «Tipo:» in bold + name of the evidence + topic.
        for k, (kind, text) in enumerate(ra["evidencias"]):
            runs = [(f"{kind}: ", True), (text, False)]
            n = line_count(runs, BODY, usable[3])
            if n > MAX_LINES:
                problems.append(f"RA{ra['numero']} evidencia ocupa {n} líneas: «{text[:60]}…»")
            if k:
                write(cells[3], [], BODY, first=False)
            write(cells[3], runs, BODY, WD_ALIGN_PARAGRAPH.LEFT, first=(k == 0))
        tight(cells[4].paragraphs[0], WD_ALIGN_PARAGRAPH.CENTER)   # time: the teacher fills it
    last = t.add_row().cells
    write(last[0], [("Observaciones", True)], LABEL)
    rest = last[1].merge(last[4])
    tight(rest.paragraphs[0])
    set_widths(t, widths)
    return problems


def build(spec, out):
    import identity
    spec = identity.applied(spec, out, inner="datos", keys=("centro", "docente", "escudo"))
    import name_fit
    name_fit.require(spec["datos"].get("docente"), spec["datos"].get("centro"), spec["datos"].get("forzado"))
    choose_font()
    doc = Document()
    normal = doc.styles["Normal"]
    normal.font.name = FONT
    normal.element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:hAnsi"), FONT)
    normal.font.size = Pt(12)
    normal.paragraph_format.space_after = Pt(0)
    normal.paragraph_format.line_spacing = 1.0
    sec = doc.sections[0]
    sec.orientation = WD_ORIENT.LANDSCAPE
    sec.page_width, sec.page_height = Inches(11), Inches(8.5)
    for side in ("top_margin", "bottom_margin", "left_margin", "right_margin"):
        setattr(sec, side, Cm(2.5))
    sec.header_distance = Cm(1.25)
    # The same institutional header as the practices (logos, school and teacher, crest), in the landscape
    # arrangement the creator set in Word; the page number goes to the footer like the practices («Página X | Y»).
    apply_header(doc, spec["datos"]["centro"], spec["datos"]["docente"], keep_geometry=True,
                 crest=spec["datos"].get("escudo"))
    page_bar(sec)
    width = (sec.page_width - sec.left_margin - sec.right_margin) / 914400
    body = doc.element.body
    for p in list(body.iterchildren(qn("w:p"))):
        body.remove(p)
    admin_table(doc, spec, width)
    # Word needs a paragraph between two tables (or it joins them) and after the last one: both are made
    # exactly small, so they add no visible space and never push a blank page.
    exact_gap(doc, 8)
    problems = plan_table(doc, spec, width)
    # Legend of the D/ and E/ marks, right under the table, as in the MEP template.
    for i, text in enumerate(("D/ Docente", "E/ Estudiante")):
        p = tight(doc.add_paragraph())
        if i == 0:
            p.paragraph_format.space_before = Pt(6)
        style_run(p.add_run(text), BODY)
    if problems:
        # way-out: t5
        sys.exit("Textos demasiado largos (máximo 5 líneas):\n" + "\n".join(problems))
    doc.core_properties.title = "Plan de práctica pedagógica"
    doc.core_properties.subject = spec["datos"]["unidad"]
    import topic
    topic.refuse_material_output(out)   # the delivery gate: deliver.py copies it
    from table_style import center_all
    center_all(doc)   # every table cell vertically centred (creator, 2026-11-02)
    doc.save(out)
    spanish(out)   # every language mark in Spanish (creator rule, 2026-10-15)
    apply(out, "planeamiento")   # plugin version and document kind (spec S6)


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8") as fh:
        build(json.load(fh), sys.argv[2])
    print(sys.argv[2])
