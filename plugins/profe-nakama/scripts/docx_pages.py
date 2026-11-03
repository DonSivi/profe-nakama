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
from docx.table import Table, _Cell as Cell
from docx.text.paragraph import Paragraph
from PIL import ImageFont

FONT_DIR = Path("/System/Library/Fonts/Supplemental")
FONT_FILES = {False: "Arial.ttf", True: "Arial Bold.ttf"}
LINE_EM = (1854 + 434 + 67) / 2048  # Arial ascent + descent + line gap, in em
ARIAL_DESCENT_EM = 434 / 2048
# A character Arial lacks (✓, ✗…) is drawn by Word from Segoe UI Symbol, whose line is taller: ascent 1.079 em plus
# descent 0.251 em (calibrated on Word, 2026-10-20: rows starting with «✗» measured about 2 pt more at 11 pt).
FALLBACK_LINE_EM = 1.079 + 0.251
_fonts = {}
_covered = {}
SCALE = 100


def _cmap(path):
    """The code points a TrueType font draws (cmap formats 4 and 12), read straight from the file."""
    import struct
    data = Path(path).read_bytes()
    n = struct.unpack(">H", data[4:6])[0]
    tables = {data[12 + 16 * i:16 + 16 * i]: struct.unpack(">I", data[20 + 16 * i:24 + 16 * i])[0] for i in range(n)}
    base = tables[b"cmap"]
    out = set()
    for i in range(struct.unpack(">H", data[base + 2:base + 4])[0]):
        off = base + struct.unpack(">I", data[base + 8 + 8 * i:base + 12 + 8 * i])[0]
        fmt = struct.unpack(">H", data[off:off + 2])[0]
        if fmt == 4:
            segs = struct.unpack(">H", data[off + 6:off + 8])[0] // 2
            ends = struct.unpack(f">{segs}H", data[off + 14:off + 14 + 2 * segs])
            starts = struct.unpack(f">{segs}H", data[off + 16 + 2 * segs:off + 16 + 4 * segs])
            for a, b in zip(starts, ends):
                if a != 0xFFFF:
                    out.update(range(a, b + 1))
        elif fmt == 12:
            groups = struct.unpack(">I", data[off + 12:off + 16])[0]
            for g in range(groups):
                a, b, _ = struct.unpack(">III", data[off + 16 + 12 * g:off + 28 + 12 * g])
                out.update(range(a, b + 1))
    return out


def covered(ch, bold=False):
    """Whether Arial draws this character itself (else Word takes it from a fallback font)."""
    if bold not in _covered:
        _covered[bold] = _cmap(FONT_DIR / FONT_FILES[bold])
    return ord(ch) in _covered[bold]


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
    tall = set()      # indexes of words holding a character Arial lacks
    cur_tall = False
    for run in (Run(r, p) for r in p._p.iter(qn("w:r"))):   # includes runs inside hyperlinks
        size, bold = run_size(p, run), run_bold(p, run)
        f = font(size, bold)
        for ch_part in re.split(r"( |\n)", run.text):
            if ch_part == " ":
                if cur_w:
                    if cur_tall: tall.add(len(words))
                    words.append((cur_w, f.getlength(" ") / SCALE, cur_size)); cur_w, cur_size, cur_tall = 0.0, 0.0, False
            elif ch_part == "\n":
                if cur_w:
                    if cur_tall: tall.add(len(words))
                    words.append((cur_w, 0.0, cur_size)); cur_w, cur_size, cur_tall = 0.0, 0.0, False
                words.append(("\n", 0.0, size))
            elif ch_part:
                cur_w += f.getlength(ch_part) / SCALE; cur_size = max(cur_size, size)
                cur_tall = cur_tall or any(not covered(c, bold) for c in ch_part if c not in "\t\xa0")
    if cur_w:
        if cur_tall: tall.add(len(words))
        words.append((cur_w, 0.0, cur_size))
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
    tall_lines, cur_has_tall = set(), False
    if numbered:
        cur += font(12, True).getlength("10. ") / SCALE
    for k, (w, sw, size) in enumerate(words):
        if w == "\n":
            if cur_has_tall: tall_lines.add(len(lines))
            lines.append(cur_max or size); cur, cur_max, cur_has_tall = 0, 0.0, False
            continue
        if cur > 0 and cur + w > avail:
            if cur_has_tall: tall_lines.add(len(lines))
            lines.append(cur_max or size); cur, cur_max, cur_has_tall = 0, 0.0, False
        while w > avail > 0:
            # A word wider than the line is broken across lines, letter by letter (calibrated on Word, 2026-10-20:
            # «Responsable» in a 64 pt cell took two lines).
            lines.append(max(cur_max, size)); w -= avail; cur, cur_max = 0, 0.0
        cur += w + sw
        cur_max = max(cur_max, size)
        cur_has_tall = cur_has_tall or k in tall
    if cur_has_tall: tall_lines.add(len(lines))
    lines.append(cur_max or max(sizes))
    if multiple is not None:
        out = [s * (FALLBACK_LINE_EM if i in tall_lines else LINE_EM) * multiple for i, s in enumerate(lines)]
    else:
        out = [spacing.pt for _ in lines]  # exact/at-least spacing
    # Inline pictures: the line holding a picture is as tall as the picture.
    pics = [int(e.get("cy")) / 12700 for e in p._p.iter("{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}extent")]
    if pics:
        # The picture stands on the baseline: its line is the picture plus the font's descent (calibrated on
        # Word, 2026-10-20: 134.9 pt and 287.5 pt pictures gave lines 2.4-2.8 pt taller, Arial descent 0.212 em).
        out[0] = max(out[0], max(pics) + max(sizes) * ARIAL_DESCENT_EM)
    _add_borders(p, out)
    return out


BORDER_EXTRA = 0.4   # points Word adds per drawn paragraph border beyond its space and width (Word PDF, 2026-11-03)


def _paragraph_border(el):
    """(borders, indents) of a paragraph element as Word groups them, or None without borders."""
    ppr = el.find(qn("w:pPr")) if el is not None and el.tag == qn("w:p") else None
    bdr = ppr.find(qn("w:pBdr")) if ppr is not None else None
    if bdr is None:
        return None
    from lxml import etree
    ind = ppr.find(qn("w:ind"))
    return etree.tostring(bdr), etree.tostring(ind) if ind is not None else b""


def _add_borders(p, out):
    """Word draws a paragraph border with its space and its width, and the paragraph grows by them. Consecutive
    paragraphs with the same borders and indents form one box: the top border only above the first, the
    «between» border between them and the bottom border only below the last (calibrated on the Word PDF of a
    practice, 2026-11-03: a boxed case grew about 10 pt, each question with 2 answer lines about 4.7 pt)."""
    mine = _paragraph_border(p._p)
    if mine is None or not out:
        return
    bdr = p._p.pPr.find(qn("w:pBdr"))

    def edge(side):
        e = bdr.find(qn(f"w:{side}"))
        if e is None or e.get(qn("w:val")) in (None, "nil", "none"):
            return 0.0
        return int(e.get(qn("w:space"), "0")) + int(e.get(qn("w:sz"), "0")) / 8 + BORDER_EXTRA

    if _paragraph_border(p._p.getprevious()) != mine:
        out[0] += edge("top")
    out[-1] += edge("between") if _paragraph_border(p._p.getnext()) == mine else edge("bottom")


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
    """Cell widths of a row as Word draws a fixed-layout table: each cell spans its grid columns (gridSpan), and a grid
    wider than the table may be (its own dxa width, else the text width) is shrunk in proportion (calibrated on Word
    against a 45-page Antología, 2026-10-20: tables written 34 in wide wrapped as if 7 in, minus their outer cell margins)."""
    cells = row._tr.tc_lst
    grid = [int(g.get(qn("w:w"))) / 20 for g in table._tbl.tblGrid.findall(qn("w:gridCol"))] if table._tbl.tblGrid is not None else []
    spans = []
    for tc in cells:
        gs = tc.tcPr.find(qn("w:gridSpan")) if tc.tcPr is not None else None
        spans.append(int(gs.get(qn("w:val"))) if gs is not None else 1)
    if not grid or sum(spans) > len(grid):
        ws = [Cell(tc, table).width / 12700 if Cell(tc, table).width else width / len(cells) for tc in cells]
        return _expand(row, cells, ws)
    tw = table._tbl.tblPr.find(qn("w:tblW"))
    limit = int(tw.get(qn("w:w"))) / 20 if tw is not None and tw.get(qn("w:type")) == "dxa" and int(tw.get(qn("w:w")) or 0) else width
    limit = min(limit, width) if limit else width
    total = sum(grid)
    if total > limit + 1:
        # Word fits the whole table, its outer cell margins included, inside that width.
        mar = table._tbl.tblPr.find(qn("w:tblCellMar"))
        fit = limit - _twips(mar, "left", 5.4) - _twips(mar, "right", 5.4)
        grid = [g * fit / total for g in grid]
    ws, k = [], 0
    for n in spans:
        ws.append(sum(grid[k:k + n])); k += n
    return _expand(row, cells, ws)


def _expand(row, cells, ws):
    """python-docx lists a merged cell once per grid column it spans: give each listed cell its tc's width."""
    by_tc = {id(tc): w_ for tc, w_ in zip(cells, ws)}
    return [by_tc.get(id(c._tc), ws[0]) for c in row.cells]


def row_heights(table, width, detail=None):
    """Row heights as Word draws them: text + cell padding (table or cell margins) + the border between rows.
    With a list as `detail`, also appends per row (can split, top edge, [(top pad, paragraphs, bottom pad) per cell]),
    each paragraph being (line heights, widow control) with its space before on the first line and its space after on
    the last: what a row needs to break across pages line by line."""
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
        cells_lines, seen = [], set()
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
            if detail is not None and id(cell._tc) not in seen:
                seen.add(id(cell._tc))
                pars = []
                for cp in cell.paragraphs:
                    pl = list(paragraph_lines(cp, cw))
                    pl[0] += eff_before(cp); pl[-1] += pt(resolve(cp, "space_after"))
                    pars.append((pl, resolve(cp, "widow_control") is not False))
                cells_lines.append((ct, pars, cb))
        trh = row._tr.find(qn("w:trPr") + "/" + qn("w:trHeight")) if row._tr.trPr is not None else None
        if trh is not None:
            h = max(h, int(trh.get(qn("w:val"))) / 20)   # minimum row height, twips -> points
        # The border drawn on this row's top edge: a cell-level border (or «nil») wins over the table's.
        def cell_side(c, side):
            tcPr = c._tc.tcPr
            b = tcPr.find(qn("w:tcBorders")) if tcPr is not None else None
            return _border(b, side) if b is not None and b.find(qn(f"w:{side}")) is not None else None
        # Each cell's top edge: its own border, else the border of the cell above, else the table's. The row is
        # as tall as its thickest edge (calibrated on Word, 2026-10-20: a 4.5 pt top border on two of three cells).
        default = _border(tb, "top") if i == 0 else inside
        above = rows[i - 1].cells if i > 0 else []
        edges = []
        for k_, c in enumerate(row.cells):
            v = cell_side(c, "top")
            if v is None and i > 0 and len(above) == len(row.cells):
                v = cell_side(above[k_], "bottom")
            edges.append(default if v is None else v)
        edge = max(edges) if edges else default
        if i == len(rows) - 1:
            edge += _border(tb, "bottom")
        out.append(h + edge)
        if detail is not None:
            trPr = row._tr.trPr
            cs = trPr.find(qn("w:cantSplit")) if trPr is not None else None
            detail.append((cs is None or cs.get(qn("w:val")) in ("false", "0"), edge, cells_lines))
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
