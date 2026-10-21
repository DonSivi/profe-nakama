"""Estimate on which page each heading of a generated DOCX lands, without opening Word.

Used only for the first version of a book, so its table of contents already shows Word's final
look (dot leaders and page numbers). It replays Word's layout rules that matter at this scale:
Arial metrics (line height = 1.15 em x line spacing), word wrap at the text width, spacing
before/after, explicit page breaks, keep-with-next, widow/orphan control and table rows.
Word recomputes the real numbers when the user presses «Actualizar tabla».
"""
import re
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn
from docx.table import Table
from docx.text.paragraph import Paragraph
from PIL import ImageFont

FONT_DIR = Path("/System/Library/Fonts/Supplemental")
FONT_FILES = {False: "Arial.ttf", True: "Arial Bold.ttf"}
LINE_EM = (1854 + 434 + 67) / 2048  # Arial ascent + descent + line gap, in em
_fonts = {}
SCALE = 100


def font(size, bold):
    key = (round(size * SCALE), bold)
    if key not in _fonts:
        # 100x: at small pixel sizes the hinted advances round up and lines break earlier than in Word
        _fonts[key] = ImageFont.truetype(str(FONT_DIR / FONT_FILES[bold]), round(size * SCALE))
    return _fonts[key]


def style_chain(style):
    while style is not None:
        yield style
        style = style.base_style


class _PPrHolder:
    """Lets python-docx's ParagraphFormat read a bare <w:pPr> (table style or document defaults)."""
    def __init__(self, pPr):
        self.pPr = pPr


def _fallback_formats(p):
    """Formats Word applies below the paragraph's own styles: the table style (for a paragraph in a cell),
    then the document defaults. Calibrated on the RA2 practice PDF (2026-10-14): the student documents'
    defaults (scripts/header.py) use line spacing 1.08 (w:line=259), which Normal inherits but «Table Grid» resets to single."""
    from docx.text.parfmt import ParagraphFormat
    out = []
    tbl = next((a for a in p._p.iterancestors(qn("w:tbl"))), None)
    if tbl is not None:
        ts = tbl.find(qn("w:tblPr") + "/" + qn("w:tblStyle"))
        if ts is not None:
            el = p.part.styles.element.find(f"{qn('w:style')}[@{qn('w:styleId')}='{ts.get(qn('w:val'))}']")
            ppr = el.find(qn("w:pPr")) if el is not None else None
            if ppr is not None:
                out.append(ParagraphFormat(_PPrHolder(ppr)))
    dd = p.part.styles.element.find(qn("w:docDefaults") + "/" + qn("w:pPrDefault") + "/" + qn("w:pPr"))
    if dd is not None:
        out.append(ParagraphFormat(_PPrHolder(dd)))
    return out


def resolve(p, attr, default=None):
    value = getattr(p.paragraph_format, attr)
    if value is not None:
        return value
    for st in style_chain(p.style):
        value = getattr(st.paragraph_format, attr)
        if value is not None:
            return value
    if attr in ("line_spacing", "space_before", "space_after"):
        for fmt in _fallback_formats(p):
            value = getattr(fmt, attr)
            if value is not None:
                return value
    return default


def run_size(p, run):
    if run.font.size:
        return run.font.size.pt
    for st in style_chain(p.style):
        if st.font.size:
            return st.font.size.pt
    return 12.0


def run_bold(p, run):
    if run.bold is not None:
        return run.bold
    for st in style_chain(p.style):
        if st.font.bold is not None:
            return st.font.bold
    return False


def paragraph_lines(p, width):
    """Return (line heights) for paragraph p wrapped at width (points)."""
    # Words as Word sees them: a word may span several runs (an italic term followed by a comma in another
    # run) and only real spaces separate words; each word is (width, space width after it, size).
    from docx.text.run import Run
    words, cur_w, cur_size, last_sw = [], 0.0, 0.0, 0.0
    for run in (Run(r, p) for r in p._p.iter(qn("w:r"))):   # includes runs inside hyperlinks
        size, bold = run_size(p, run), run_bold(p, run)
        f = font(size, bold)
        for ch_part in re.split(r"( |\n)", run.text):
            if ch_part == " ":
                if cur_w: words.append((cur_w, f.getlength(" ") / SCALE, cur_size)); cur_w, cur_size = 0.0, 0.0
            elif ch_part == "\n":
                if cur_w: words.append((cur_w, 0.0, cur_size)); cur_w, cur_size = 0.0, 0.0
                words.append(("\n", 0.0, size))
            elif ch_part:
                cur_w += f.getlength(ch_part) / SCALE; cur_size = max(cur_size, size)
    if cur_w: words.append((cur_w, 0.0, cur_size))
    numbered = p._p.pPr is not None and p._p.pPr.numPr is not None
    left = (resolve(p, "left_indent") or 0)
    left = left.pt if hasattr(left, "pt") else 0
    first = resolve(p, "first_line_indent") or 0
    first = first.pt if hasattr(first, "pt") else 0
    avail = width - left
    spacing = resolve(p, "line_spacing", 1.0)
    multiple = spacing if isinstance(spacing, float) else None
    sizes = [s for w_, _, s in words if w_ != "\n" and s] or [run_size(p, p.runs[0]) if p.runs else 12.0]
    lines, cur, cur_max = [], (first if not numbered else 0), 0.0
    if numbered:
        cur += font(12, True).getlength("10. ") / SCALE
    for w, sw, size in words:
        if w == "\n":
            lines.append(cur_max or size); cur, cur_max = 0, 0.0
            continue
        if cur > 0 and cur + w > avail:
            lines.append(cur_max or size); cur, cur_max = 0, 0.0
        cur += w + sw
        cur_max = max(cur_max, size)
    lines.append(cur_max or max(sizes))
    if multiple is not None:
        out = [s * LINE_EM * multiple for s in lines]
    else:
        out = [spacing.pt for _ in lines]  # exact/at-least spacing
    # Inline pictures: the line holding a picture is as tall as the picture.
    pics = [int(e.get("cy")) / 12700 for e in p._p.iter("{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}extent")]
    if pics:
        out[0] = max(out[0], max(pics) + 4)
    return out


def blocks(doc):
    body = doc.element.body
    for child in body.iterchildren():
        if child.tag == qn("w:p"):
            yield Paragraph(child, doc)
        elif child.tag == qn("w:tbl"):
            yield Table(child, doc)
        elif child.tag == qn("w:sdt"):
            for p in child.iter(qn("w:p")):
                yield Paragraph(p, doc)


def pt(v):
    return v.pt if v is not None and hasattr(v, "pt") else 0.0


def eff_before(par):
    """Space before as Word lays it out: between two paragraphs Word keeps the LARGER of the previous
    paragraph's space after and this one's space before, not their sum (calibrated on a Word PDF, 2026-10-13)."""
    sb = pt(resolve(par, "space_before"))
    prev = par._p.getprevious()
    while prev is not None and prev.tag in (qn("w:bookmarkStart"), qn("w:bookmarkEnd")):
        prev = prev.getprevious()
    if prev is not None and prev.tag == qn("w:p"):
        sb = max(0.0, sb - pt(resolve(Paragraph(prev, par.part), "space_after")))
    return sb


def _twips(el, side, default):
    e = el.find(qn(f"w:{side}")) if el is not None else None
    return int(e.get(qn("w:w"))) / 20 if e is not None and e.get(qn("w:w")) else default


def _border(el, side):
    e = el.find(qn(f"w:{side}")) if el is not None else None
    if e is None or e.get(qn("w:val")) in (None, "nil", "none"):
        return 0.0
    return int(e.get(qn("w:sz"), "0")) / 8


def is_autofit(table):
    tblPr = table._tbl.tblPr
    lay = tblPr.find(qn("w:tblLayout"))
    return lay is None or lay.get(qn("w:type")) != "fixed"


def effective_widths(table, width):
    """Column widths as Word draws them. In an autofit table Word widens a column whose longest word does not
    fit and takes that space from the columns with room to spare, keeping the table width."""
    from docx.text.run import Run
    grid = [int(g.get(qn("w:w"))) / 20 for g in table._tbl.tblGrid.findall(qn("w:gridCol"))]
    if not grid or not is_autofit(table):
        return grid
    mar = table._tbl.tblPr.find(qn("w:tblCellMar"))
    pad = _twips(mar, "left", 5.4) + _twips(mar, "right", 5.4)
    need = [0.0] * len(grid)
    for row in table.rows:
        for k, tc in enumerate(row._tr.tc_lst):
            if k >= len(grid) or (tc.tcPr is not None and tc.tcPr.find(qn("w:gridSpan")) is not None):
                continue
            for pr in tc.iter(qn("w:p")):
                par = Paragraph(pr, table._parent)
                for r in (Run(x, par) for x in pr.iter(qn("w:r"))):
                    f = font(run_size(par, r), run_bold(par, r))
                    for w in r.text.split():
                        need[k] = max(need[k], f.getlength(w) / SCALE + pad)
    pref = []
    for row in table.rows[:1]:
        for k, tc in enumerate(row._tr.tc_lst):
            w = tc.tcPr.find(qn("w:tcW")) if tc.tcPr is not None else None
            pref.append(int(w.get(qn("w:w"))) / 20 if w is not None and w.get(qn("w:type")) == "dxa" else grid[k])
    if len(pref) != len(grid):
        pref = grid
    total = sum(pref)
    out = [max(p_, n) for p_, n in zip(pref, need)]
    extra = sum(out) - total
    if extra > 0:
        slack = [max(0.0, o - n) if o == p_ else 0.0 for o, p_, n in zip(out, pref, need)]
        s = sum(slack)
        if s > 0:
            out = [o - extra * sl / s for o, sl in zip(out, slack)]
    return out


def _fixed_widths(table, row, width):
    """Cell widths of a row as Word draws them. Cells whose widths add up to more than the table may hold
    (its own dxa width, else the text width) are shrunk in proportion: Word lays them out that way
    (calibrated on Word against a 45-page Antología, 2026-10-20: tables written 34 in wide wrapped as if 7 in)."""
    cells = row.cells
    ws = [c.width / 12700 if c.width else width / len(cells) for c in cells]
    tw = table._tbl.tblPr.find(qn("w:tblW"))
    limit = int(tw.get(qn("w:w"))) / 20 if tw is not None and tw.get(qn("w:type")) == "dxa" and int(tw.get(qn("w:w")) or 0) else width
    limit = min(limit, width) if limit else width
    total = sum(ws)
    return [x * limit / total for x in ws] if total > limit + 1 else ws


def row_heights(table, width):
    """Row heights as Word draws them: text + cell padding (table or cell margins) + the border between rows."""
    tblPr = table._tbl.tblPr
    mar = tblPr.find(qn("w:tblCellMar"))
    top, bottom = _twips(mar, "top", 0.0), _twips(mar, "bottom", 0.0)
    left, right = _twips(mar, "left", 5.4), _twips(mar, "right", 5.4)
    tb = tblPr.find(qn("w:tblBorders"))
    if tb is None and table.style is not None:
        # Borders inherited from the table style (e.g. «Table Grid»: 0.5 pt everywhere); Word draws them too.
        # Calibrated on the RA2 practice PDF (2026-10-14): ignoring them lost about 0.5 pt per row.
        spr = table.style._element.find(qn("w:tblPr"))
        tb = spr.find(qn("w:tblBorders")) if spr is not None else None
    inside = _border(tb, "insideH")
    out = []
    eff = effective_widths(table, width)
    rows = list(table.rows)
    for i, row in enumerate(rows):
        h = 0.0
        fixed = _fixed_widths(table, row, width)
        for k_, cell in enumerate(row.cells):
            tcPr = cell._tc.tcPr
            cm = tcPr.find(qn("w:tcMar")) if tcPr is not None else None
            ct, cb = _twips(cm, "top", top), _twips(cm, "bottom", bottom)
            cl, cr = _twips(cm, "left", left), _twips(cm, "right", right)
            cw = ((eff[k_] if eff and len(eff) == len(row.cells) and is_autofit(table) else None)
                  or fixed[k_]) - cl - cr
            ch = ct + cb + sum(eff_before(cp) + sum(paragraph_lines(cp, cw)) +
                               pt(resolve(cp, "space_after")) for cp in cell.paragraphs)
            h = max(h, ch)
        trh = row._tr.find(qn("w:trPr") + "/" + qn("w:trHeight")) if row._tr.trPr is not None else None
        if trh is not None:
            h = max(h, int(trh.get(qn("w:val"))) / 20)   # minimum row height, twips -> points
        # The border drawn on this row's top edge: a cell-level border (or «nil») wins over the table's.
        def cell_side(c, side):
            tcPr = c._tc.tcPr
            b = tcPr.find(qn("w:tcBorders")) if tcPr is not None else None
            return _border(b, side) if b is not None and b.find(qn(f"w:{side}")) is not None else None
        default = _border(tb, "top") if i == 0 else inside
        tops = [cell_side(c, "top") for c in row.cells]
        bots = [cell_side(c, "bottom") for c in rows[i - 1].cells] if i > 0 else [None]
        if all(v is not None for v in tops):
            edge = max(tops)
        elif i > 0 and all(v is not None for v in bots):
            edge = max(bots)
        else:
            edge = default
        if i == len(rows) - 1:
            edge += _border(tb, "bottom")
        out.append(h + edge)
    return out


def table_height(table, width):
    return sum(row_heights(table, width))


def estimate(path, wanted, with_y=False):
    """Return {heading text: page} for paragraphs whose text is in `wanted` (first occurrence);
    with_y=True returns {text: (page, fraction of the page already used above it)}."""
    doc = Document(path if hasattr(path, "read") else str(path))
    sec = doc.sections[0]
    width = (sec.page_width - sec.left_margin - sec.right_margin) / 12700
    height = (sec.page_height - sec.top_margin - sec.bottom_margin) / 12700
    page, y, found = 1, 0.0, {}
    items = list(blocks(doc))

    def new_page():
        nonlocal page, y
        page += 1; y = 0.0

    for idx, item in enumerate(items):
        if isinstance(item, Table):
            for h in row_heights(item, width):
                if y + h > height and y > 0:
                    new_page()
                y += h
            continue
        p = item
        if resolve(p, "page_break_before"):
            if y > 0:
                new_page()
        if any(br.get(qn("w:type")) == "page" for br in p._p.iter(qn("w:br"))):
            new_page()
            continue
        before = eff_before(p) if y > 0 else 0.0
        after = pt(resolve(p, "space_after"))
        lines = paragraph_lines(p, width)
        need = before + sum(lines[:2])
        if resolve(p, "keep_with_next") and idx + 1 < len(items) and isinstance(items[idx + 1], Paragraph):
            nxt = items[idx + 1]
            need = before + sum(lines) + after + eff_before(nxt) + sum(paragraph_lines(nxt, width)[:2])
        if y + need > height and y > 0:
            new_page(); before = 0.0
        if p.text in wanted and p.text not in found:
            found[p.text] = (page, y / height) if with_y else page
        y += before
        for i, lh in enumerate(lines):
            if y + lh > height:
                # widow/orphan control: never leave a single line behind or carry one alone
                new_page()
            y += lh
        y += after
    return found
