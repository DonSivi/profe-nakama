"""Build the Antología (the editable student book, version 1) from its Markdown source and the job spec.

Usage: pn anthology_docx.py <book.md> <anthology.json> <out.docx> [--replace] [--move <deny.txt>] [--no-finish]
After building, the finishing steps run (finish_anthology.py): air, sources, lead-ins, learning-outcome page
breaks, table-of-contents numbers and the page check, whose findings robin fixes in the writing.
The spec holds what is particular to each job (skills/robin/references/anthology.md):
  {"unidad": "<literal unit title>", "colegio": "...", "docente": "...", "escudo": "<crest image or null>",
   "portada_titulo": "<cover title, may contain \n>" (default: unidad),
   "portada_subtitulo": "<subárea or especialidad>", "portada_anio": "<nivel, e.g. Undécimo año>", "portada_docente": true,
   (an older "portada_subtitulo" of two lines gives its last line as the year)
   "resultados": [{"numero": 1, "texto": "<literal learning outcome>", "temas": [1, 2, 3]}, ...]}
A delivered Antología belongs to the teacher: later changes are made in place (after `backup.py save`),
never by rebuilding it; the build refuses to overwrite an existing file without --replace.
"""
import os
import re
import sys
from pathlib import Path

import json
from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.shared import Inches, Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

sys.path.insert(0, str(Path(__file__).resolve().parent))
from header import apply_header
from language import spanish
from stamp import apply
from word_components import ComponentError, Kit
from table_style import center_all, center_data
import word_blocks
from docx.table import Table

SPEC = {}   # the job spec, loaded by main()
# Formal document: every text in automatic colour (black on paper, white in Word dark mode).
FONT, BODY_PT = "Arial", 12
BACK_MATTER = ("Fuentes",)   # no glossary, ever (creator, 2026-10-13)
ANSWER_PREFIX = "   **Respuesta:** "
TABLE_SEPARATOR = re.compile(r"^\s*:?-{3,}:?\s*$")
# Heading levels: learning outcome > theme > subtheme > questions block (user, 2026-10-11).
OUTCOME_STYLE, THEME_STYLE, SUBTHEME_STYLE, LOWER_STYLE = "Heading 1", "Heading 2", "Heading 3", "Heading 4"



def theme_title(number, title):
    # Numbered like the deck's section slides, so book and slides are easy to match.
    return f"{number}. {title}"


def outcome_title(number):
    # The TOC and the heading show only the number; the long literal text goes in the body below it.
    return f"Resultado de aprendizaje {number}"


def outcome_of(theme_number):
    """(outcome number, literal outcome text) for a 1-based theme number, from the spec's «resultados»."""
    for ra in SPEC["resultados"]:
        if theme_number in ra["temas"]:
            return ra["numero"], re.sub(r"^\d+\.\s*", "", ra["texto"])
    # way-out: atheme
    sys.exit(f"El tema {theme_number} no pertenece a ningún resultado de aprendizaje de la especificación.")

def set_fonts(element, name=FONT):
    """Pin every script slot so Word never substitutes a theme font."""
    rPr = element.get_or_add_rPr()
    rFonts = rPr.get_or_add_rFonts()
    for attr in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):
        rFonts.attrib.pop(qn("w:" + attr), None)
    for attr in ("ascii", "hAnsi", "eastAsia", "cs"):
        rFonts.set(qn("w:" + attr), name)


def style_font(style, size=None, name=FONT):
    style.font.name = name
    set_fonts(style.element, name)
    if size is not None:
        style.font.size = Pt(size)


def keep_with_next(p):
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.keep_together = True   # a paragraph kept with the next one never splits either


def add_field(p, instruction):
    run = p.add_run()
    begin = OxmlElement("w:fldChar"); begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText"); instr.set(qn("xml:space"), "preserve"); instr.text = instruction
    separate = OxmlElement("w:fldChar"); separate.set(qn("w:fldCharType"), "separate")
    placeholder = OxmlElement("w:t"); placeholder.text = "1"
    end = OxmlElement("w:fldChar"); end.set(qn("w:fldCharType"), "end")
    for elem in (begin, instr, separate, placeholder, end):
        run._r.append(elem)


def add_link(p, label, anchor):
    link = OxmlElement("w:hyperlink")
    link.set(qn("w:anchor"), anchor)
    r = OxmlElement("w:r")
    props = OxmlElement("w:rPr")
    r.append(props)
    t = OxmlElement("w:t"); t.text = label
    r.append(t); link.append(r); p._p.append(link)


def toc_styles(doc):
    """Word's built-in «toc 1»/«toc 2» styles: what Word applies when the user updates the table."""
    width = doc.sections[0].page_width - doc.sections[0].left_margin - doc.sections[0].right_margin
    for level in (1, 2):
        style = doc.styles.add_style(f"TOC {level}", WD_STYLE_TYPE.PARAGRAPH)
        style.element.find(qn("w:name")).set(qn("w:val"), f"toc {level}")
        # Without customStyle Word treats it as ITS built-in «toc N» and keeps this definition
        # (bold, indent, leaders) when the user updates the table; as a custom style Word
        # would rebuild the entries with its own default «toc N» (no bold).
        style.element.attrib.pop(qn("w:customStyle"), None)
        style.base_style = doc.styles["Normal"]
        pf = style.paragraph_format
        pf.alignment = WD_ALIGN_PARAGRAPH.LEFT
        pf.space_before = Pt(8 if level == 1 else 0)
        pf.space_after = Pt(3)
        pf.left_indent = Inches(0 if level == 1 else .3)
        pf.tab_stops.add_tab_stop(width, WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
        style.font.bold = level == 1


def outline_level_1(p):
    # Lists a «Title» section (Glosario, Fuentes) at level 1 in the TOC through its \u switch.
    lvl = OxmlElement("w:outlineLvl"); lvl.set(qn("w:val"), "0"); p._p.get_or_add_pPr().append(lvl)


def field_char(run, kind):
    e = OxmlElement("w:fldChar"); e.set(qn("w:fldCharType"), kind); run._r.append(e)


def add_toc(doc, title, entries):
    """A real Word table of contents (TOC field): outcomes (Heading 1), themes (Heading 2)
    and paragraphs with outline level 1.

    Returns {(entry text, anchor): page-number run} so the numbers are filled in once the body exists. No
    updateFields flag, so Word never prompts on open; «Actualizar tabla» recomputes everything.
    """
    number_runs = {}
    for n, (level, text, anchor) in enumerate(entries):
        p = doc.add_paragraph(style=next(s for s in doc.styles if s.name == f"toc {level}"))
        if n == 0:
            r = p.add_run(); field_char(r, "begin")
            instr = OxmlElement("w:instrText"); instr.set(qn("xml:space"), "preserve")
            # Levels 1-2: outcomes (Heading 1) and their themes (Heading 2); the u switch adds the outline-level
            # back matter. Subthemes (Heading 3) stay out: they made the table far too long.
            instr.text = ' TOC \\o "1-2" \\h \\z \\u '
            r._r.append(instr)
            field_char(p.add_run(), "separate")
        add_link(p, text, anchor)
        p.add_run("\t")  # right tab with dot leaders (toc styles)
        number_runs[(text, anchor)] = p.add_run()
        if n == len(entries) - 1:
            field_char(p.add_run(), "end")
    # Wrap title and field in Word's «Table of Contents» content control: that is what makes Word
    # treat it as its own table, with the «Actualizar tabla» button on top.
    sdt = OxmlElement("w:sdt")
    pr = OxmlElement("w:sdtPr")
    part = OxmlElement("w:docPartObj")
    gallery = OxmlElement("w:docPartGallery"); gallery.set(qn("w:val"), "Table of Contents")
    unique = OxmlElement("w:docPartUnique")
    part.append(gallery); part.append(unique); pr.append(part); sdt.append(pr)
    content = OxmlElement("w:sdtContent"); sdt.append(content)
    body = title._p.getparent()
    body.insert(body.index(title._p), sdt)
    for el in list(body)[body.index(sdt) + 1:]:
        if el.tag == qn("w:sectPr"):
            break
        content.append(el)
    return number_runs


def add_bookmark(p, name, number):
    start = OxmlElement("w:bookmarkStart"); start.set(qn("w:id"), str(number)); start.set(qn("w:name"), name)
    end = OxmlElement("w:bookmarkEnd"); end.set(qn("w:id"), str(number))
    p._p.insert(0, start); p._p.append(end)


def numbered_question_groups(doc, count):
    root = doc.part.numbering_part.element
    abstract_ids = [int(e.get(qn("w:abstractNumId"))) for e in root.findall(qn("w:abstractNum"))]
    num_ids = [int(e.get(qn("w:numId"))) for e in root.findall(qn("w:num"))]
    abstract_id = max(abstract_ids, default=0) + 1
    abstract = OxmlElement("w:abstractNum"); abstract.set(qn("w:abstractNumId"), str(abstract_id))
    multi = OxmlElement("w:multiLevelType"); multi.set(qn("w:val"), "singleLevel"); abstract.append(multi)
    level = OxmlElement("w:lvl"); level.set(qn("w:ilvl"), "0")
    for tag, value in (("start", "1"), ("numFmt", "decimal"), ("lvlText", "%1."), ("lvlJc", "left")):
        e = OxmlElement("w:" + tag); e.set(qn("w:val"), value); level.append(e)
    # A single space after the number (no tab gap); wrapped lines align under the question text.
    suff = OxmlElement("w:suff"); suff.set(qn("w:val"), "space"); level.append(suff)
    lvl_pr = OxmlElement("w:pPr"); ind = OxmlElement("w:ind"); ind.set(qn("w:left"), "360"); ind.set(qn("w:hanging"), "360")
    lvl_pr.append(ind); level.append(lvl_pr)
    abstract.append(level)
    root.append(abstract)
    groups = []
    for offset in range(count):  # one restarting list per theme questionnaire
        num_id = max(num_ids, default=0) + offset + 1
        num = OxmlElement("w:num"); num.set(qn("w:numId"), str(num_id))
        ref = OxmlElement("w:abstractNumId"); ref.set(qn("w:val"), str(abstract_id)); num.append(ref)
        # Restart at 1 for each theme; without the override Word continues the shared list (11, 21, ...).
        override = OxmlElement("w:lvlOverride"); override.set(qn("w:ilvl"), "0")
        start = OxmlElement("w:startOverride"); start.set(qn("w:val"), "1"); override.append(start)
        num.append(override)
        root.append(num); groups.append(num_id)
    return groups


def set_question_numbering(p, num_id):
    pr = p._p.get_or_add_pPr()
    numPr = OxmlElement("w:numPr")
    lvl = OxmlElement("w:ilvl"); lvl.set(qn("w:val"), "0")
    num = OxmlElement("w:numId"); num.set(qn("w:val"), str(num_id))
    numPr.append(lvl); numPr.append(num); pr.append(numPr)


def inline(p, text):
    # Source syntax intentionally limited to bold, italic, and inline code.
    for token in re.split(r"(\*\*.*?\*\*|\*[^*]+\*|`[^`]+`|\[[^]]+\]\(https?://[^)]+\))", text):
        if not token:
            continue
        if token.startswith("**") and token.endswith("**"):
            p.add_run(token[2:-2]).bold = True
        elif token.startswith("*") and token.endswith("*"):
            p.add_run(token[1:-1]).italic = True
        elif token.startswith("`") and token.endswith("`"):
            r = p.add_run(token[1:-1]); r.font.name = "Courier New"; r.font.size = Pt(BODY_PT)
        elif token.startswith("[") and "](http" in token:
            label, url = token[1:].split("](", 1)
            p.add_run(label + " — " + url[:-1])
        else:
            p.add_run(token)


def setup(doc):
    # Same institutional header and page geometry as the practices.
    section = apply_header(doc, SPEC["colegio"], SPEC["docente"], crest=SPEC.get("escudo"))
    styles = doc.styles
    normal = styles["Normal"]
    defaults = doc.styles.element.find(qn("w:docDefaults")).find(qn("w:rPrDefault")).find(qn("w:rPr"))
    rFonts = defaults.find(qn("w:rFonts"))
    for attr in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):
        rFonts.attrib.pop(qn("w:" + attr), None)
    for attr in ("ascii", "hAnsi", "eastAsia", "cs"):
        rFonts.set(qn("w:" + attr), FONT)
    style_font(normal, BODY_PT)
    normal.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    normal.paragraph_format.line_spacing = 1.16
    normal.paragraph_format.space_after = Pt(8)
    # Outcome, theme, subtheme, questions block.
    for level, size, before, after in ((1, 22, 0, 10), (2, 20, 0, 13), (3, 13.5, 17, 7), (4, 12, 13, 6)):
        s = styles[f"Heading {level}"]
        style_font(s, size); s.font.bold = True; s.font.italic = False
        s.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
        s.paragraph_format.space_before = Pt(before)
        s.paragraph_format.space_after = Pt(after)
        s.paragraph_format.keep_with_next = True
        s.paragraph_format.keep_together = True
    for name in ("List Number", "List Bullet"):
        style_font(styles[name], BODY_PT)
        styles[name].paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        styles[name].paragraph_format.space_after = Pt(4)
    for name in ("Title", "Caption"):
        style_font(styles[name])
        styles[name].paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
    for style in styles:
        # Built-in styles carry theme colours (blue headings, borders under Title): drop them.
        rPr = style.element.find(qn("w:rPr"))
        if rPr is not None:
            for color in rPr.findall(qn("w:color")):
                rPr.remove(color)
        pPr = style.element.find(qn("w:pPr"))
        if pPr is not None:
            for border in pPr.findall(qn("w:pBdr")):
                pPr.remove(border)
    f = section.footer.paragraphs[0]
    f.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    add_field(f, " PAGE ")  # page number only
    doc.core_properties.title = SPEC["unidad"]
    doc.core_properties.subject = SPEC["unidad"]


INLINE_MARKS = re.compile(r"(\*\*.*?\*\*|\*[^*]+\*|`[^`]+`|\[[^]]+\]\(https?://[^)]+\))")


def plain(text):
    """The cell text as the reader sees it, without the source's inline marks (what `inline` prints)."""
    def mark(m):
        t = m.group(0)
        if t.startswith("["):
            label, url = t[1:].split("](", 1)
            return label + " — " + url[:-1]
        return t.strip("*`")
    return INLINE_MARKS.sub(mark, text)


def add_table(doc, kit, rows, line_number):
    """A Markdown table with the catalog «tabla» look (nota 3, creator 2026-12-07: «ese diseño de tabla lo quiero solo
    en la antologia y en el resumen!»): the Kit's table, with its measured widths (nota 66), one cell per column (nota
    64), never cut across pages; the source's bold, italic and code marks become formatting."""
    end = doc.add_paragraph()
    end.paragraph_format.space_after = Pt(0)
    flat = [[plain(c) for c in r] for r in rows]
    try:
        tbl = kit.table(end._p, flat[0], flat[1:])
    except ComponentError as exc:
        # way-out: rowcells, acomp
        sys.exit(f"Tabla en la línea {line_number} del texto fuente: {exc}")
    table = Table(tbl, doc)
    for j, (row, source) in enumerate(zip(table.rows, rows)):
        for cell, value in zip(row.cells, source):
            if value == plain(value):
                continue
            p = cell.paragraphs[0]
            size = p.runs[0].font.size if p.runs else None
            for r in list(p.runs):
                r._r.getparent().remove(r._r)
            inline(p, value)
            for r in p.runs:
                r.font.size = size
                if j == 0:
                    r.bold = True
    center_data(table)


def without_questions(lines):
    """The book never carries the end-of-theme questions: they live in cuestionarios/ (creator, 2026-10-13).
    Blanks each «### Preguntas del tema N» block up to the next heading (blank lines keep the source line numbers,
    so a block error can name its line; the builder skips blank lines)."""
    out, skip = [], False
    for line in lines:
        if line.startswith("### Preguntas del tema "):
            skip = True; out.append(""); continue
        if skip and line.startswith("#"):
            skip = False
        out.append("" if skip else line)
    return out


def build(source, output):
    import identity
    SPEC.update(identity.applied(dict(SPEC), output))   # the job's record decides the teacher, school and crest
    import name_fit
    name_fit.require(SPEC.get("docente"), SPEC.get("colegio"), SPEC.get("forzado"))   # one line each, or forced
    lines = without_questions(Path(source).read_text(encoding="utf-8").splitlines())
    doc = Document(); setup(doc); kit = Kit(doc)
    question_groups = numbered_question_groups(doc, sum(l.startswith("### Preguntas del tema ") for l in lines))
    cover = doc.add_paragraph()
    cover.paragraph_format.space_before = Pt(125)
    cover.paragraph_format.space_after = Pt(24)
    r = cover.add_run(SPEC.get("portada_titulo") or SPEC["unidad"])
    cover.alignment = WD_ALIGN_PARAGRAPH.LEFT
    r.font.bold = True; r.font.size = Pt(31)
    # Cover (creator, 2026-10-25): title; subárea or especialidad; a blank line; «Docente: …»; and the year alone,
    # centred at the foot of the cover, above the page number.
    sub_lines = SPEC["portada_subtitulo"].split("\n")
    year = SPEC.get("portada_anio") or (sub_lines.pop() if len(sub_lines) > 1 else None)
    subtitle = doc.add_paragraph("\n".join(sub_lines))
    subtitle.paragraph_format.space_after = Pt(24)
    subtitle.alignment = WD_ALIGN_PARAGRAPH.LEFT
    for r in subtitle.runs:
        r.font.size = Pt(13)
    if SPEC.get("portada_docente", True):
        size = subtitle.runs[-1].font.size
        subtitle.add_run().add_break()
        subtitle.add_run().add_break()
        subtitle.add_run(f"Docente: {SPEC['docente']}").font.size = size
    if year:
        foot = doc.add_paragraph()
        foot.alignment = WD_ALIGN_PARAGRAPH.CENTER
        foot.add_run(year).font.size = Pt(13)
        frame = OxmlElement("w:framePr")
        for k, v in (("w", "9360"), ("hAnchor", "margin"), ("xAlign", "center"), ("vAnchor", "margin"),
                     ("yAlign", "bottom"), ("wrap", "around")):
            frame.set(qn("w:" + k), v)
        ppr = foot._p.get_or_add_pPr()
        style = ppr.find(qn("w:pStyle"))
        ppr.insert(1 if style is not None else 0, frame)
    toc = doc.add_paragraph("Contenido", "Title")
    toc.paragraph_format.page_break_before = True
    toc.paragraph_format.space_after = Pt(18)
    toc_styles(doc)
    entries = []
    topic_count = 0; outcome_seen = None
    for line in lines:
        if line.startswith("# ") and line[2:] != SPEC["unidad"]:
            topic_count += 1
            outcome_number, _ = outcome_of(topic_count)
            if outcome_number != outcome_seen:
                outcome_seen = outcome_number
                entries.append((1, outcome_title(outcome_number), f"resultado_{outcome_number}"))
            entries.append((2, theme_title(topic_count, line[2:]), f"tema_{topic_count}"))
        elif line.startswith("## ") and line[3:] in BACK_MATTER:
            entries.append((1, line[3:], "seccion_" + line[3:].split()[0].lower()))
        # Only main titles in the table of contents: subthemes made it far too long.
    toc_numbers = add_toc(doc, toc, entries)
    i = 1; question_group = -1; outcome_seen = None
    while i < len(lines):
        line = lines[i]
        if not line.strip(): i += 1; continue
        if line.startswith("# "):
            topic_count = len([s for s in lines[:i+1] if s.startswith("# ")]) - 1
            outcome_number, outcome_text = outcome_of(topic_count)
            opens_outcome = outcome_number != outcome_seen
            if opens_outcome:
                # The outcome starts a new page; its first theme follows on the same page.
                outcome_seen = outcome_number
                head = doc.add_paragraph(outcome_title(outcome_number), OUTCOME_STYLE)
                head.paragraph_format.page_break_before = True
                add_bookmark(head, f"resultado_{outcome_number}", 800 + outcome_number)
                keep_with_next(doc.add_paragraph(outcome_text, "Normal"))
            p = doc.add_paragraph(theme_title(topic_count, line[2:]), THEME_STYLE)
            p.paragraph_format.page_break_before = not opens_outcome
            add_bookmark(p, f"tema_{topic_count}", topic_count)
        elif line.startswith("## "):
            if line[3:] in BACK_MATTER:
                p = doc.add_paragraph(line[3:], "Title")
                p.paragraph_format.page_break_before = True
                add_bookmark(p, "seccion_" + line[3:].split()[0].lower(), 901 + BACK_MATTER.index(line[3:]))
                outline_level_1(p)
            else:
                sub_index = len([s for s in lines[:i+1] if s.startswith("## ")])
                p = doc.add_paragraph(line[3:], SUBTHEME_STYLE)
                add_bookmark(p, f"subtema_{sub_index}", 100 + sub_index)
        elif line.startswith("### "):
            doc.add_paragraph(line[4:], LOWER_STYLE)
            if line.startswith("### Preguntas del tema "):
                question_group += 1
        elif line.lstrip().startswith("|"):
            # One Markdown table -> one Word table: the separator row (|---|, | :--- |, ...) is dropped.
            rows, start_line = [], i + 1
            while i < len(lines) and lines[i].lstrip().startswith("|"):
                parts = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(TABLE_SEPARATOR.match(c) for c in parts): rows.append(parts)
                i += 1
            add_table(doc, kit, rows, start_line); continue
        elif line.startswith("```componente"):
            # An approved catalog component written as a block (spec S11): built in place, then the anchor goes.
            kind, start, block = line[len("```componente"):].strip(), i + 1, []; i += 1
            while i < len(lines) and not lines[i].startswith("```"):
                block.append(lines[i]); i += 1
            anchor = doc.add_paragraph()._p
            try:
                word_blocks.render(kit, anchor, kind, word_blocks.parse("\n".join(block), start), Path(source).parent)
            except word_blocks.BlockError as exc:
                # way-out: acomp, afig
                sys.exit(f"Componente en la línea {start} del texto fuente: {exc}")
            anchor.getparent().remove(anchor)
        elif line.startswith("```"):
            block = []; i += 1
            while i < len(lines) and not lines[i].startswith("```"):
                block.append(lines[i]); i += 1
            for s in block:
                p = doc.add_paragraph(style="Normal")
                p.paragraph_format.left_indent = Inches(.22)
                p.paragraph_format.space_after = Pt(1)
                r = p.add_run(s or " "); r.font.name = "Courier New"; r.font.size = Pt(8.4)
                p.paragraph_format.keep_together = True
                p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        elif re.match(r"^\d+\. ", line):
            p = doc.add_paragraph(style="List Number")
            set_question_numbering(p, question_groups[question_group])
            p.paragraph_format.keep_with_next = True
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(2)
            inline(p, re.sub(r"^\d+\. ", "", line))
            for r in p.runs:  # questions in bold so they stand apart from their answers
                r.bold = True
        elif line.startswith(ANSWER_PREFIX):
            # Answer under its question: unnumbered, indented to the question text.
            p = doc.add_paragraph(style="Normal")
            p.paragraph_format.left_indent = Inches(.25)
            p.paragraph_format.space_after = Pt(16)  # clear gap before the next question
            inline(p, line.lstrip())
        else:
            p = doc.add_paragraph(style="Normal"); inline(p, line)
        i += 1
    # No w:updateFields: it makes Word ask to update fields every time the file opens.
    # Version 1 already shows the final table of contents (dot leaders and page numbers), from the page check
    # (check_pages, calibrated against Word), the same calculation the finishing steps use (nota 2).
    import topic
    topic.refuse_material_output(output)   # the delivery gate: deliver.py copies it
    output.parent.mkdir(parents=True, exist_ok=True)
    center_all(doc)
    doc.save(output)
    from finish_anthology import heading_pages
    pages = heading_pages(str(output), list(toc_numbers))
    for run, page in zip(toc_numbers.values(), pages):
        if page is not None:
            run.text = str(page)
    doc.save(output)
    spanish(output)   # every language mark in Spanish (creator rule, 2026-10-15)
    apply(output, "antologia")   # plugin version and document kind (spec S6)
    print(output)


def main(argv):
    deny = []
    if "--move" in argv:
        k = argv.index("--move"); deny_file = argv[k + 1] if k + 1 < len(argv) else None
        if deny_file and not deny_file.startswith("--"):
            deny = [l.strip() for l in open(deny_file, encoding="utf-8")]; argv = argv[:k + 1] + argv[k + 2:]
    args = [a for a in argv if not a.startswith("--")]
    if len(args) != 3:
        print(__doc__.split("\n\n")[1]); return 2
    source, spec_path, out = args
    SPEC.clear(); SPEC.update(json.loads(Path(spec_path).read_text(encoding="utf-8")))
    import identity
    SPEC.update(identity.applied(dict(SPEC), out))
    for key in ("unidad", "colegio", "docente", "portada_subtitulo", "resultados"):
        if not SPEC.get(key):
            # way-out: akey
            sys.exit(f"Falta «{key}» en la especificación de la Antología.")
    out = Path(out).expanduser()
    if out.exists() and "--replace" not in argv:
        # way-out: aexists
        sys.exit(f"{out.name} ya existe: una Antología entregada se cambia en el archivo del docente, no se rehace.")
    build(source, out)
    if "--no-finish" not in argv:
        from finish_anthology import finish, report
        result = finish(out, move="--move" in argv, deny=deny)
        spanish(out); apply(out, "antologia")
        print(report(result))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
