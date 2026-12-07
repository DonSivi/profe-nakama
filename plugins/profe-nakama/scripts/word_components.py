"""Word visual components for books and other student documents (creator-approved catalog).

Rules (references/book.md «Visual components and page flow»): grayscale only; exactly the text width;
air before and after; one uniform table style; column widths from content, never cutting a word;
nothing splits across pages.

    kit = Kit(doc)
    kit.table(anchor_el, head, rows, title=None)    # uniform table (title band optional)
    kit.steps(anchor_el, "Fase", [(title, [(label, text)]), ...])
    kit.grid(anchor_el, [(title, [(label, text)]), ...])   # even count only
    kit.code(anchor_el, "Pseudocódigo", lines)
    kit.figure(anchor_el, png, caption)
Every builder inserts BEFORE `anchor_el` (pass a paragraph or table element) and returns the new element.
"""
import re

from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from docx.text.paragraph import Paragraph
from PIL import ImageFont

import fonts  # noqa: E402  (macOS and Windows: fonts.py)

INK, BAND, HEAD, LIGHT, LINE, WHITE, MUTED = "1F2937", "D9D9D9", "E5E7EB", "F3F4F6", "BFC4CC", "FFFFFF", "4B5563"
OUTCOME_FILL = "D1D5DB"   # the callout's bluish grey scale, two steps darker (creator, 2026-10-15)
_F = {(b, i): ImageFont.truetype(str(fonts.require("Arial", b, i)), 44) for b in (0, 1) for i in (0, 1)}
CELL_PAD_PT = 11 + 8   # left+right cell margins (110 twips each) plus a safety margin


def text_width(s, size=11, bold=False, italic=False):
    return _F[(int(bold), int(italic))].getlength(s) / 4 * size / 11


def longest_word(s, size=11):
    """Worst case: measured in bold italic, so no word is ever cut by characters."""
    return max((text_width(w, size, True, True) for w in (s.split() or [""])), default=0)


CELL_MARGINS_PT = 11   # left + right cell margins of the Kit's tables (110 twips each): where Word wraps the text


def wrapped_lines(text, width, size=11, bold=False):
    """Lines the text takes in a cell whose text is `width` points wide, measured like the page model (docx_pages)
    measures it: Word wraps at spaces and never breaks a word; each «\n» starts a paragraph."""
    from docx_pages import SCALE, font
    f = font(size, bold)
    count = 0
    space = f.getlength(" ") / SCALE
    for para in str(text).split("\n"):
        count += 1
        line = 0.0
        for word in para.split():
            w = f.getlength(word) / SCALE
            if line and line + space + w > width:
                count += 1
                line = w
            else:
                line = line + space + w if line else w
    return max(count, 1)


ANSWER_WORDS = {"sí", "si", "no", "verdadero", "falso", "v", "f", "x", "✓", "✗", "—", "-"}


def is_single_datum(text):
    """One datum: a number, a letter or a short single token («1», «A», «10 %», «Sí»)."""
    t = text.strip()
    return bool(t) and (t.lower() in ANSWER_WORDS or (len(t.split()) == 1 and len(t) <= 6) or
                        re.fullmatch(r"[\d.,]+\s?%?", t) is not None)


class ComponentError(ValueError):
    """A component whose content breaks a catalogue rule (odd grid, cards not in threes, words wider than the text):
    word_blocks and summary_docx turn it into a refusal with its way out."""


class Kit:
    def __init__(self, doc):
        self.doc = doc
        sec = doc.sections[0]
        self.text_w = (sec.page_width - sec.left_margin - sec.right_margin) / 914400   # inches

    # ---------- low-level ----------
    @staticmethod
    def shade(cell, fill):
        tcPr = cell._tc.get_or_add_tcPr()
        for e in tcPr.findall(qn("w:shd")): tcPr.remove(e)
        s = OxmlElement("w:shd"); s.set(qn("w:val"), "clear"); s.set(qn("w:color"), "auto"); s.set(qn("w:fill"), fill)
        tcPr.append(s)

    @staticmethod
    def para_shade(p, fill):
        s = OxmlElement("w:shd"); s.set(qn("w:val"), "clear"); s.set(qn("w:color"), "auto"); s.set(qn("w:fill"), fill)
        p._p.get_or_add_pPr().append(s)

    @staticmethod
    def borders(t, sz, color):
        tblPr = t._tbl.tblPr
        for e in tblPr.findall(qn("w:tblBorders")): tblPr.remove(e)
        b = OxmlElement("w:tblBorders")
        for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
            e = OxmlElement(f"w:{side}"); e.set(qn("w:val"), "single"); e.set(qn("w:sz"), str(sz)); e.set(qn("w:color"), color)
            b.append(e)
        tblPr.append(b)

    @staticmethod
    def left_text(t):
        """Text inside cards is left-aligned: justified text in narrow cells opens big gaps (creator, 2026-10-13)."""
        for row in t.rows:
            for c in row.cells:
                for p in c.paragraphs:
                    if p.alignment is None: p.alignment = WD_ALIGN_PARAGRAPH.LEFT

    @staticmethod
    def gap_borders(t, sz):
        """White gaps between cards only: no outer left/right border, so the cards span the full text width."""
        Kit.borders(t, sz, WHITE)
        for side in ("left", "right"):
            e = t._tbl.tblPr.find(qn("w:tblBorders")).find(qn(f"w:{side}")); e.set(qn("w:val"), "nil"); e.set(qn("w:sz"), "0")

    @staticmethod
    def margins(t, top, bottom, left, right):
        tblPr = t._tbl.tblPr
        for e in tblPr.findall(qn("w:tblCellMar")): tblPr.remove(e)
        m = OxmlElement("w:tblCellMar")
        for side, v in (("top", top), ("left", left), ("bottom", bottom), ("right", right)):
            e = OxmlElement(f"w:{side}"); e.set(qn("w:w"), str(v)); e.set(qn("w:type"), "dxa"); m.append(e)
        tblPr.append(m)

    def full_width(self, t, fractions):
        tblPr = t._tbl.tblPr
        for tag in ("w:tblW", "w:tblLayout", "w:tblInd"):
            for e in tblPr.findall(qn(tag)): tblPr.remove(e)
        w = OxmlElement("w:tblW"); w.set(qn("w:w"), str(int(self.text_w * 1440))); w.set(qn("w:type"), "dxa"); tblPr.append(w)
        lay = OxmlElement("w:tblLayout"); lay.set(qn("w:type"), "fixed"); tblPr.append(lay)
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        t.autofit = False
        # Shares, not inches: a table never gets wider than the text (creator, 2026-10-20: weights such as
        # 1.3 and 4 made tables 37 in wide, and Word stopped laying out the Antología at that table).
        total = sum(fractions) or 1
        widths = [Inches(self.text_w * f / total) for f in fractions]
        for gc, wd in zip(t._tbl.tblGrid.findall(qn("w:gridCol")), widths):
            gc.set(qn("w:w"), str(int(wd.inches * 1440)))
        for row in t.rows:
            if len(row.cells) == len(widths):
                for c, wd in zip(row.cells, widths): c.width = wd

    def auto_fracs(self, rows, size=11):
        """The measured split (nota 66, creator: «dejó una columna super comprimida y la otra super ancha, cuando
        distribuyendo mejor los anchos cabian bien ambas columnas»): every column gets at least its longest word (never
        a word cut), and the rest goes where the table ends up lowest, counting each row as tall as its fullest cell;
        among equally low splits, the most even one. Rows[0] is the header, in bold."""
        n = len(rows[0]); total = self.text_w * 72
        floor = [max(longest_word(r[i], size) for r in rows) + CELL_PAD_PT for i in range(n)]
        if sum(floor) > total + 1:
            # way-out: acomp, scomp
            raise ComponentError("las palabras más largas de la tabla no entran en el ancho del texto (encabezados: "
                                 + " | ".join(rows[0]) + "): use palabras más cortas o menos columnas")
        if n == 1:
            return [1.0]
        step = 3.0   # points between the widths tried
        grid = int((total - sum(floor)) // step)   # extra steps to share out
        # lines[c][r][k]: lines of cell (r, c) with floor[c] + k steps (fewer or equal as k grows)
        # a [campo, nota] cell is two paragraphs: the point between them (Kit.write) counts as a twelfth of a line
        lines = [[[wrapped_lines(r[c], floor[c] + k * step - CELL_MARGINS_PT, size, bold=(j == 0)) + r[c].count("\n") / 12
                   for k in range(grid + 1)]
                  for j, r in enumerate(rows)] for c in range(n)]

        def height(ks):
            return sum(max(lines[c][j][ks[c]] for c in range(n)) for j in range(len(rows)))

        def unevenness(ks):
            ws = [floor[c] + ks[c] * step for c in range(n)]
            mean = sum(ws) / n
            return sum((w - mean) ** 2 for w in ws)

        def score(ks):
            return height(ks), unevenness(ks)
        if n <= 3:
            # every split on the grid
            if n == 2:
                splits = [(a, grid - a) for a in range(grid + 1)]
            else:
                splits = [(a, b, grid - a - b) for a in range(grid + 1) for b in range(grid + 1 - a)]
            best = min(splits, key=score)
        else:
            # from the most even split, move steps between columns while the table gets lower or, as low, more even
            ks = [0] * n
            for _ in range(grid):
                ks[min(range(n), key=lambda c: floor[c] + ks[c] * step)] += 1
            best, moved = tuple(ks), True
            while moved:
                moved = False
                for size_ in (8, 4, 2, 1):
                    for a in range(n):
                        for b in range(n):
                            if a == b or best[b] < size_:
                                continue
                            ks = list(best); ks[a] += size_; ks[b] -= size_
                            if score(ks) < score(best):
                                best, moved = tuple(ks), True
        widths = [floor[c] + best[c] * step for c in range(n)]
        spare = total - sum(widths)   # less than one step per column: to the widest, harmless
        widths[widths.index(max(widths))] += spare
        return [w / total for w in widths]

    def write(self, target, parts, first=True, align=None, size=11, color=None, after=2, before=0, font=None, noproof=False):
        p = target if isinstance(target, Paragraph) else (target.paragraphs[0] if first else target.add_paragraph())
        for txt, st in parts:
            r = p.add_run(txt); r.bold = "b" in st; r.italic = "i" in st; r.font.size = Pt(size)
            if color: r.font.color.rgb = RGBColor.from_string(color)
            if font: r.font.name = font; r._r.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), font)
            if noproof: r._r.get_or_add_rPr().append(OxmlElement("w:noProof"))
        pf = p.paragraph_format; pf.space_before = Pt(before); pf.space_after = Pt(after); pf.line_spacing = 1.0
        if align is not None: p.alignment = align
        return p

    @staticmethod
    def unbreakable(t):
        rows = t.rows
        for i, row in enumerate(rows):
            trPr = row._tr.get_or_add_trPr()
            if trPr.find(qn("w:cantSplit")) is None:
                cs = OxmlElement("w:cantSplit"); cs.set(qn("w:val"), "true"); trPr.append(cs)
            for cell in row.cells:
                for p in cell.paragraphs:
                    p.paragraph_format.keep_with_next = i < len(rows) - 1
                    p.paragraph_format.keep_together = True

    def _table(self, anchor_el, nrows, ncols):
        t = self.doc.add_table(rows=nrows, cols=ncols)
        anchor_el.addprevious(t._tbl)
        return t

    def caption(self, anchor_el, text):
        p = OxmlElement("w:p"); anchor_el.addprevious(p); par = Paragraph(p, self.doc)
        r = par.add_run(text); r.bold = True
        pf = par.paragraph_format; pf.keep_with_next = True; pf.space_before = Pt(12); pf.space_after = Pt(8)
        return p

    # ---------- components ----------
    def table(self, anchor_el, head, rows, title=None, fractions=None, size=11):
        """Uniform table: optional dark title band, light-grey header row, thin grey lines.
        Cells may be text or (bold field, muted note)."""
        for k, r in enumerate(rows, 1):
            if len(r) != len(head):
                # way-out: rowcells
                raise ComponentError(f"la fila {k} de la tabla, sin contar los encabezados, tiene {len(r)} celdas y la tabla {len(head)} columnas "
                                     f"(encabezados: {' | '.join(map(str, head))}): cada fila lleva una celda por columna, "
                                     "en el orden de los encabezados")
        extra = 1 if title else 0
        flat = [[c if isinstance(c, str) else c[0] + "\n" + c[1] for c in r] for r in [head] + rows]   # field, note
        t = self._table(anchor_el, len(rows) + 1 + extra, len(head))
        self.full_width(t, fractions or self.auto_fracs(flat, size)); self.borders(t, 6, LINE); self.margins(t, 70, 70, 110, 110)
        if title:
            band = t.rows[0].cells[0].merge(t.rows[0].cells[len(head) - 1]); self.shade(band, INK)
            self.write(band, [(title, "b")], color=WHITE, size=12)
        for c, h in zip(t.rows[extra].cells, head):
            self.shade(c, HEAD); self.write(c, [(h, "b")], size=size)
        # A column of single data (a number, a letter, a short code) is centred, header included; so is
        # any cell holding a one-word answer such as «Sí», «No», «Verdadero» or «Falso» (creator, 2026-10-13).
        single = [all(isinstance(r[k], str) and is_single_datum(r[k]) for r in rows) for k in range(len(head))]
        for k, c in enumerate(t.rows[extra].cells):
            if single[k]: c.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
        for i, row in enumerate(rows, extra + 1):
            for k, (c, v) in enumerate(zip(t.rows[i].cells, row)):
                if isinstance(v, str) and (single[k] or v.strip().lower() in ANSWER_WORDS):
                    self.write(c, [(v, "")], size=size, align=WD_ALIGN_PARAGRAPH.CENTER)
                    c.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
                    continue
                if isinstance(v, tuple):
                    self.write(c, [(v[0], "b")], after=1, size=size); self.write(c, [(v[1], "")], first=False, size=size, color=MUTED)
                else:
                    self.write(c, [(v, "")], size=size)
                c.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.TOP
        self.left_text(t); self.unbreakable(t)
        return t._tbl

    def steps(self, anchor_el, label, items):
        """Numbered steps for true sequences: dark «LABEL n» tile + light content cell."""
        t = self._table(anchor_el, len(items), 2)
        self.full_width(t, [0.15, 0.85]); self.gap_borders(t, 24); self.margins(t, 60, 60, 130, 130)
        for i, (head, fields) in enumerate(items):
            a, b = t.rows[i].cells
            self.shade(a, INK); self.shade(b, LIGHT); a.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            self.write(a, [(label.upper(), "b")], align=WD_ALIGN_PARAGRAPH.CENTER, size=11, color=HEAD, after=0)
            self.write(a, [(str(i + 1), "b")], first=False, align=WD_ALIGN_PARAGRAPH.CENTER, size=20, color=WHITE, after=0)
            self.write(b, [(head, "b")], size=12, after=2)
            for lbl, txt in fields:
                st = "i" if lbl.lower().startswith("ejemplo") else ""
                self.write(b, ([(lbl + ": ", "b" + st)] if lbl else []) + [(txt, st)], first=False, size=11,
                           color=MUTED if st else None, after=0)
        self.left_text(t); self.unbreakable(t)
        return t._tbl

    def grid(self, anchor_el, items):
        """Two-column card grid, ONLY for an even number of items. Each pair of cards is a title row
        (12 pt, vertically centred, same band height on both sides) over a body row (11 pt)."""
        if len(items) % 2:
            # way-out: acomp, scomp
            raise ComponentError(f"la cuadrícula necesita una cantidad par de tarjetas (tiene {len(items)})")
        t = self._table(anchor_el, len(items), 2)
        self.full_width(t, [0.5, 0.5]); self.gap_borders(t, 48); self.margins(t, 110, 110, 150, 150)
        for k, (head, fields) in enumerate(items):
            r = 2 * (k // 2)
            hc, bc = t.rows[r].cells[k % 2], t.rows[r + 1].cells[k % 2]
            _cell_border(hc, bottom=("nil", 0, "auto")); _cell_border(bc, top=("nil", 0, "auto"))
            self.shade(hc, BAND); self.shade(bc, LIGHT)
            hc.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            self.write(hc, [(head, "b")], size=12, before=3, after=3)
            for j, (lbl, txt) in enumerate(fields):
                st = "i" if lbl.lower().startswith("ejemplo") else ""
                self.write(bc, ([(lbl + ": ", "b" + st)] if lbl else []) + [(txt, st)], first=(j == 0), size=11,
                           before=4 if j == 0 else 0, after=4 if j < len(fields) - 1 else 0)
        self.left_text(t); self.unbreakable(t)
        return t._tbl

    def code(self, anchor_el, title, lines):
        """Framed, readable pseudocode/code: keywords in bold, blank line before the loop, no spell-check marks."""
        t = self._table(anchor_el, 2, 1)
        self.full_width(t, [1.0]); self.borders(t, 6, "9CA3AF"); self.margins(t, 90, 90, 180, 180)
        self.shade(t.rows[0].cells[0], INK); self.write(t.rows[0].cells[0], [(title, "b")], color=WHITE, size=11)
        c = t.rows[1].cells[0]; self.shade(c, "F8FAFC")
        kw = re.compile(r"(?<![\w_])(si no|si|en cada|mientras|para|o)(?![\w_])")
        first = True
        for ln in lines:
            if ln.startswith(("en cada", "mientras", "para ")) and not first:
                self.write(c, [(" ", "")], first=False, size=6, after=0)
            parts, pos = [], 0
            for m in kw.finditer(ln):
                parts += [(ln[pos:m.start()], ""), (m.group(0), "b")]; pos = m.end()
            parts.append((ln[pos:], ""))
            parts = [(s.replace(" ", " "), st) for s, st in parts if s]
            q = self.write(c, parts or [(" ", "")], first=first, size=11, font="Consolas", after=0, noproof=True)
            q.paragraph_format.line_spacing = Pt(15)
            first = False
        self.unbreakable(t)
        return t._tbl

    def figure(self, anchor_el, png, caption):
        p = OxmlElement("w:p"); anchor_el.addprevious(p); pic = Paragraph(p, self.doc)
        pic.alignment = WD_ALIGN_PARAGRAPH.CENTER
        pic.add_run().add_picture(png, width=Inches(self.text_w))
        pf = pic.paragraph_format; pf.space_before = Pt(10); pf.space_after = Pt(4); pf.keep_with_next = True
        q = OxmlElement("w:p"); anchor_el.addprevious(q); cp = Paragraph(q, self.doc)
        r = cp.add_run(caption); r.italic = True; r.font.size = Pt(10)
        cp.alignment = WD_ALIGN_PARAGRAPH.CENTER; cp.paragraph_format.space_after = Pt(12)
        return p


# ---------- more components (catalog round 2, 2026-10-13) ----------
def _cell_border(cell, **sides):
    tcPr = cell._tc.get_or_add_tcPr()
    b = tcPr.find(qn("w:tcBorders"))
    if b is None:
        b = OxmlElement("w:tcBorders"); tcPr.append(b)
    for side, (val, sz, color) in sides.items():
        e = OxmlElement(f"w:{side}"); e.set(qn("w:val"), val); e.set(qn("w:sz"), str(sz)); e.set(qn("w:color"), color); b.append(e)


BAR = 0.07    # inches: width of the dark bar of the callout and the outcome banner


def _bar_box(self, anchor_el, fill, bar_color, pad_top, pad_bottom, bar=BAR):
    """A full-width box with a dark bar on the left. The bar is a narrow painted column, not a thick cell
    border: Word draws half of a thick border outside the table, which shifted the box left of the other
    components (creator review, 2026-10-15). Returns (table, content cell)."""
    t = self._table(anchor_el, 1, 2)
    frac = bar / self.text_w
    self.full_width(t, [frac, 1 - frac]); self.borders(t, 0, WHITE)
    self.margins(t, pad_top, pad_bottom, 260, 200)
    bar, c = t.rows[0].cells
    self.shade(bar, bar_color); self.shade(c, fill)
    tcPr = bar._tc.get_or_add_tcPr()
    mar = OxmlElement("w:tcMar")
    for side in ("left", "right"):
        e = OxmlElement(f"w:{side}"); e.set(qn("w:w"), "0"); e.set(qn("w:type"), "dxa"); mar.append(e)
    tcPr.append(mar)
    pb = bar.paragraphs[0].paragraph_format
    pb.space_before = Pt(0); pb.space_after = Pt(0); pb.line_spacing = Pt(1)
    return t, c


def callout(self, anchor_el, label, text):
    """Key idea: dark bar on the left, light background, small capital label."""
    t, c = _bar_box(self, anchor_el, LIGHT, INK, 140, 140)
    self.write(c, [(label.upper(), "b")], size=11, color=MUTED, after=3)
    self.write(c, [(text, "")], first=False, size=12, after=0).alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    self.unbreakable(t); return t._tbl


def outcome_box(self, anchor_el, text, label="Resultado de aprendizaje"):
    """Learning-outcome banner (creator, 2026-10-15): the summary's heading of each RA. Same family as the
    key-idea callout (same bluish grey scale) but distinct: a darker shade, a wider dark bar and a dark label,
    so it is never mistaken for a key idea of the content. The outcome's text is regular, not bold."""
    t, c = _bar_box(self, anchor_el, OUTCOME_FILL, INK, 160, 160, bar=BAR * 1.6)
    self.write(c, [(label.upper(), "b")], size=11, color=INK, after=4)
    self.write(c, [(text, "")], first=False, size=12, after=0).alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    self.unbreakable(t); return t._tbl


def definition(self, anchor_el, term, text, note=None):
    """Definition card: label band, the term large, its definition; optional muted note."""
    t = self._table(anchor_el, 2, 1)
    self.full_width(t, [1.0]); self.borders(t, 8, MUTED); self.margins(t, 100, 120, 200, 200)
    top, body_ = t.rows[0].cells[0], t.rows[1].cells[0]
    self.shade(top, INK); self.write(top, [("DEFINICIÓN", "b")], size=11, color=HEAD, after=0)
    self.write(body_, [(term, "b")], size=16, after=4)
    self.write(body_, [(text, "")], first=False, size=12, after=2 if note else 0).alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    if note:
        self.write(body_, [(note, "i")], first=False, size=11, color=MUTED, after=0)
    self.unbreakable(t); return t._tbl


def cards_row(self, anchor_el, items):
    """Three (or a multiple of three) cards in a row. Each row of cards is three table rows: number
    (under the dark top bar), title (12 pt, vertically centred, same height across the row) and body (11 pt)."""
    if len(items) % 3:
        # way-out: acomp, scomp
        raise ComponentError(f"las tarjetas en fila van en múltiplos de 3 (hay {len(items)})")
    t = self._table(anchor_el, len(items), 3)
    self.full_width(t, [1 / 3] * 3); self.gap_borders(t, 48); self.margins(t, 0, 0, 150, 150)
    none = ("nil", 0, "auto")
    for k, (title, text) in enumerate(items):
        r = 3 * (k // 3)
        nc, tc, bc = (t.rows[r + i].cells[k % 3] for i in range(3))
        _cell_border(nc, top=("single", 36, INK), bottom=none); _cell_border(tc, top=none, bottom=none); _cell_border(bc, top=none)
        for c in (nc, tc, bc): self.shade(c, LIGHT)
        tc.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        self.write(nc, [(f"{k + 1:02d}", "b")], size=20, color=MUTED, before=7, after=0)
        self.write(tc, [(title, "b")], size=12, before=2, after=4)
        fields = text if isinstance(text, list) else [("", text)]   # text or [(label, text)]
        for j, (lbl, txt) in enumerate(fields):
            self.write(bc, ([(lbl + ": ", "b")] if lbl else []) + [(txt, "")], first=(j == 0), size=11,
                       after=4 if j < len(fields) - 1 else 7)
    self.left_text(t); self.unbreakable(t); return t._tbl


def stats(self, anchor_el, items):
    """Highlighted figures: big number + short caption, side by side (2 to 4)."""
    t = self._table(anchor_el, 1, len(items))
    self.full_width(t, [1 / len(items)] * len(items)); self.gap_borders(t, 48); self.margins(t, 160, 160, 120, 120)
    for c, (value, caption) in zip(t.rows[0].cells, items):
        self.shade(c, INK)
        self.write(c, [(value, "b")], align=WD_ALIGN_PARAGRAPH.CENTER, size=28, color=WHITE, after=2)
        self.write(c, [(caption, "")], first=False, align=WD_ALIGN_PARAGRAPH.CENTER, size=11, color=HEAD, after=0)
    self.left_text(t); self.unbreakable(t); return t._tbl


def case_box(self, anchor_el, title, text, question=None):
    """A case or example: dashed frame, «CASO» tag and title, optional guiding question."""
    t = self._table(anchor_el, 1, 1)
    self.full_width(t, [1.0]); self.margins(t, 140, 140, 220, 220)
    tblPr = t._tbl.tblPr; b = OxmlElement("w:tblBorders")
    for side in ("top", "left", "bottom", "right"):
        e = OxmlElement(f"w:{side}"); e.set(qn("w:val"), "dashed"); e.set(qn("w:sz"), "12"); e.set(qn("w:color"), DARK_HEX); b.append(e)
    tblPr.append(b)
    c = t.rows[0].cells[0]
    self.write(c, [("CASO  ", "b"), (title, "b")], size=12, after=4)
    self.write(c, [(text, "")], first=False, size=12, after=4 if question else 0).alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    if question:
        self.write(c, [("Para pensar: ", "b"), (question, "i")], first=False, size=11, color=MUTED, after=0)
    self.unbreakable(t); return t._tbl


def checklist(self, anchor_el, title, items):
    """Checklist: title band and one line per item with an empty box."""
    t = self._table(anchor_el, len(items) + 1, 2)
    self.full_width(t, [0.07, 0.93]); self.borders(t, 4, LINE); self.margins(t, 70, 70, 120, 120)
    band = t.rows[0].cells[0].merge(t.rows[0].cells[1]); self.shade(band, HEAD)
    self.write(band, [(title, "b")], size=12)
    for i, it in enumerate(items, 1):
        a, b_ = t.rows[i].cells
        self.write(a, [("☐", "")], align=WD_ALIGN_PARAGRAPH.CENTER, size=14, after=0)
        if isinstance(it, tuple):   # (action, why)
            self.write(b_, [(it[0], "b")], size=12, after=1); self.write(b_, [(it[1], "")], first=False, size=11, color=MUTED, after=0)
        else:
            self.write(b_, [(it, "")], size=12, after=0)
        a.vertical_alignment = b_.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
    self.left_text(t); self.unbreakable(t); return t._tbl


def versus(self, anchor_el, left, right):
    """Two cards face to face with «VS» in between: left/right = (title, [lines])."""
    t = self._table(anchor_el, 1, 3)
    self.full_width(t, [0.45, 0.10, 0.45]); self.borders(t, 0, WHITE); self.margins(t, 140, 140, 160, 160)
    for c, (title, lines) in ((t.rows[0].cells[0], left), (t.rows[0].cells[2], right)):
        self.shade(c, LIGHT); _cell_border(c, top=("single", 36, INK))
        self.write(c, [(title, "b")], size=13, after=6)
        for ln in lines:
            self.write(c, [("• " + ln, "")], first=False, size=11, after=3)
    mid = t.rows[0].cells[1]; mid.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
    self.write(mid, [("VS", "b")], align=WD_ALIGN_PARAGRAPH.CENTER, size=18, color=MUTED, after=0)
    self.left_text(t); self.unbreakable(t); return t._tbl


def quote(self, anchor_el, text, source):
    """Highlighted quotation with large quote mark and its source."""
    t = self._table(anchor_el, 1, 2)
    self.full_width(t, [0.1, 0.9]); self.borders(t, 0, WHITE); self.margins(t, 100, 100, 120, 120)
    a, b_ = t.rows[0].cells
    self.write(a, [("“", "b")], size=48, color=MUTED, after=0, align=WD_ALIGN_PARAGRAPH.CENTER)
    self.write(b_, [(text, "i")], size=13, after=6).alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    self.write(b_, [("— " + source, "b")], first=False, size=11, color=MUTED, after=0)
    _cell_border(b_, left=("single", 12, MID_HEX))
    self.unbreakable(t); return t._tbl


def vtimeline(self, anchor_el, events):
    """Vertical timeline: date | dot on a line | event."""
    t = self._table(anchor_el, len(events), 3)
    self.full_width(t, [0.16, 0.06, 0.78]); self.borders(t, 0, WHITE); self.margins(t, 60, 60, 100, 100)
    for i, (date, title, text) in enumerate(events):
        a, b_, c = t.rows[i].cells
        self.write(a, [(date, "b")], size=13, align=WD_ALIGN_PARAGRAPH.RIGHT, after=0)
        self.write(b_, [("●", "")], size=13, align=WD_ALIGN_PARAGRAPH.CENTER, after=0)
        _cell_border(c, left=("single", 12, MID_HEX))   # the timeline's vertical line
        self.write(c, [(title, "b")], size=12, after=1)
        self.write(c, [(text, "")], first=False, size=11, color=MUTED, after=6)
    self.left_text(t); self.unbreakable(t); return t._tbl


DARK_HEX, MID_HEX = "4B5563", "9CA3AF"
for _f in (callout, outcome_box, definition, cards_row, stats, case_box, checklist, versus, quote, vtimeline):
    setattr(Kit, _f.__name__, _f)
