"""Check the page layout of a generated practice/project DOCX without opening Word.

Usage: pn check_pages.py file.docx
Exit code 1 when a rule fails. Rules (user, 2026-10-12; creator, 2026-10-20):
- A table is never split across pages: every table keeps its rows together (no component is ever cut).
- A question or exercise statement is never split: a paragraph kept with the next one keeps its lines together.
- No blank page: a page break after a full page, with empty paragraphs before it, leaves an empty page.
- A block (question + its list/table, kept together) that jumps to the next page must not leave
  a gap larger than 15% of the page at the bottom of the previous one; in a practice or an exam, neither may a forced
  page break (hard or «page break before»), except before the rubric, the answers, the distribution page or «Fuentes»
  (creator, 2026-11-26).
- No page starts with an empty line.
- One or two lines that start a paragraph never stay alone at the foot of a page while the lead-in of a component that
  continues them (same style, alignment and indents) moves to the next page (nota 13: «Las fases» alone at the foot).
- Antología (nota 4): what closes an RA, a theme or a subtheme never opens a page alone before the next heading (or
  «Fuentes»): a component (table or picture) with what goes with it under 30% of the page, or text alone under 25%,
  is an orphan (creator, 2026-11-11).
- No page of the practice itself may hold less than 20% content. The rubric and answer pages are
  exempt from that minimum; the rubric fits on ONE page, the answers take the pages they need.
Short-answer questions are independent paragraphs: they may continue on the next page.
The layout is an estimate built on docx_pages (Arial metrics, wrap, spacing, keep-with-next);
it is a guard, not a substitute for the user's look in Word.
check(path, kind, scope=<unit hashes>) keeps only the findings about those units (deliver.py --replace, diagnosis.py).
"""
import os
import sys

from docx import Document
from docx.oxml.ns import qn
from docx.table import Table

from docx_pages import blocks, eff_before, paragraph_lines, pt, resolve, row_heights, table_height
import re as _re_forms
import text_forms

# Rubric criteria must be checkable against the evidence: no vague quantities (creator, 2026-10-14), in any spelling
# (creator, 2026-11-20). On the folded text (text_forms): no accents, lower case, single spaces.
VAGUE = _re_forms.compile(
    r"(?<![\w-])(?:mayoria|(?:la )?mayor parte|gran parte|buena parte|pocas?|pocos|algun[oa]s?|algun|vari[oa]s|casi|"
    r"much[oa]s|suficientes?|suficientemente|bien|adecuad[oa]s?|adecuadamente|apropiad[oa]s?|apropiadamente|"
    r"parcialmente|bastantes?|medianamente|mas o menos|un poco|cierta cantidad|ciert[oa]s|la generalidad|"
    r"un buen numero|(?<!forma )(?<!forman )(?<!formar )(?<!la )(?<!cada )(?<!una )(?<!esa )(?<!esta )(?<!toda )"
    rf"parte de l[oa]s(?! (?:\d|{text_forms.PLURAL_NUMBER})))(?![\w-])")   # «cada parte de los 3» is narrowed


def vague_words(text):
    """The first vague quantity of a rubric criterion, as the teacher wrote it, or None."""
    r = text_forms.Reading(text)
    m = VAGUE.search(r.text)
    return r.quote(m) if m else None


def is_rubric(tbl):
    """A rubric table: its first cell says «Aspectos para evaluar» (or «Aspectos a evaluar»), in any spelling."""
    if not tbl.rows:
        return False
    first = text_forms.fold(tbl.rows[0].cells[0].text)
    return first.startswith(("aspectos para evaluar", "aspectos a evaluar", "aspecto a evaluar", "aspecto para evaluar"))

MAX_GAP = 0.15
LEADIN_GAP = 0.165   # shown as 16%; 17% or more must be reworked
LINE_TOL = 2.4   # calibrated on Word PDFs: the last line may end 2.2 pt past the margin
RISK_PT = 8   # safety margin: no block that cannot split ends this close to the page end (creator, 2026-10-20)
MIN_FILL = 0.20
BOOKS = {"antologia", "resumen"}   # no minimum fill: see check()
ORPHAN_COMPONENT = 0.30   # nota 4: a component alone at the top of a page, before the next heading, fills at least this
ORPHAN_TEXT = 0.25        # nota 4: text alone there fills at least this; never padded with a component
GAP_DOCS = {"practica", "practicas", "examen"}   # a forced break never leaves a hole (L87); «practicas»: diagnosis
BLANK_RISK = 0.85   # a page this full cannot take the empty paragraphs before a page break


def splittable(table):
    """A table whose rows (after the first) do not keep with the next row may break between rows."""
    rows = list(table.rows)
    if len(rows) < 3:
        return False
    def keeps(row):
        return all(p.paragraph_format.keep_with_next for c in row.cells for p in c.paragraphs)
    return not any(keeps(r) for r in rows[1:-1])


def is_page_break(p):
    """An explicit page break or a section break (a new section starts on a new page)."""
    return any(br.get(qn("w:type")) == "page" for br in p._p.iter(qn("w:br"))) or p._p.find(".//" + qn("w:sectPr")) is not None


def _first_text(row):
    """A row's label: its first cell with text (a component may open with an empty painted bar column)."""
    return next((c.text for c in row.cells if c.text.strip()), "")


class _Anchor:
    """Stands for a table that opens a keep-with-next chain (the chain records its first element's XML)."""
    def __init__(self, el):
        self._p = el


def units(doc, width):
    """Group the body into units: ('break',), ('lines', [heights], label) for free paragraphs, or
    ('block', height, label, has_table) for a keep-with-next chain ending in a table or paragraph."""
    items = list(blocks(doc))
    out, chain, chain_h, has_table, label = [], [], 0.0, False, ""
    first, chain_sb = None, 0.0
    for item in items:
        if isinstance(item, Table) and splittable(item):
            # Rows never split, but this table may continue on the next page between rows:
            # its first row travels with whatever precedes it, the rest flow row by row.
            detail = []
            hs = row_heights(item, width, detail)
            first = chain[0]._p if chain else item._tbl
            # The second row joins the block only when the first row keeps with it.
            row0 = list(item.rows)[0]
            n = 2 if all(p.paragraph_format.keep_with_next for c in row0.cells for p in c.paragraphs) else 1
            out.append(("block", chain_h + sum(hs[:n]), label or "tabla", True, first, chain_sb if chain else 0.0))
            chain, chain_h, has_table, label = [], 0.0, False, ""
            if len(hs) > n:
                # Header rows («repeat as header row») come back at the top of every page the table continues on.
                reps = 0
                for tr in item._tbl.findall(qn("w:tr")):
                    trPr = tr.find(qn("w:trPr"))
                    th = trPr.find(qn("w:tblHeader")) if trPr is not None else None
                    if th is None or th.get(qn("w:val")) in ("false", "0"):
                        break
                    reps += 1
                out.append(("lines", hs[n:], "filas", 0.0, "rows", 0.0, None, sum(hs[:reps]), detail[n:]))
            continue
        if isinstance(item, Table):
            # A table whose last row keeps with the next element (e.g. a word box above the table it serves)
            # does not end the chain: Word moves it together with what follows (found on RA2, 2026-10-14).
            last = list(item.rows)[-1]
            if all(q.paragraph_format.keep_with_next for c in last.cells for q in c.paragraphs):
                if not chain:
                    chain_sb = 0.0
                    chain.append(_Anchor(item._tbl))
                chain_h += table_height(item, width); has_table = True
                label = label or "tabla «" + _first_text(last)[:30] + "»"
                continue
            first = chain[0]._p if chain else item._tbl
            chain_h += table_height(item, width); has_table = True
            out.append(("block", chain_h, label or "tabla «" + " / ".join(_first_text(r)[:22] for r in list(item.rows)[:2]) + "»", True, first,
                        chain_sb if chain else 0.0))
            chain, chain_h, has_table, label = [], 0.0, False, ""
            continue
        p = item
        breaks_before = bool(resolve(p, "page_break_before")) and bool(chain or out)
        if is_page_break(p) or breaks_before:
            # An explicit break (or a heading that always starts a page) is intended, not a gap.
            if chain:
                out.append(("block", chain_h, label, has_table, chain[0]._p, chain_sb)); chain, chain_h, label = [], 0.0, ""
            # A hard break (rubric, answers) is intended; a «page break before» is checked like any jump.
            # An empty carrier paragraph takes the name of what follows it (e.g. the summary's RA banner).
            name = p.text[:50]
            if not name.strip() and p._p.getnext() is not None:
                nxt = p._p.getnext()
                name = ("".join(t.text or "" for t in nxt.iter(qn("w:t"))).strip())[:50]
            out.append(("break", "hard" if is_page_break(p) else "before", name))
            if is_page_break(p):
                continue
        h = eff_before(p) + sum(paragraph_lines(p, width)) + pt(resolve(p, "space_after"))
        if resolve(p, "keep_with_next"):
            if False:
                # Calibrated on Word (2026-10-13): Word moves a WHOLE «keep with next» paragraph to the next
                # page, not only its last lines; so a long lead-in makes a large block.
                lines = paragraph_lines(p, width)
                if len(lines) > 2:
                    flow = lines[:-2]
                    flow[0] += eff_before(p)
                    out.append(("lines", flow, p.text[:50], eff_before(p)))
                    h = sum(lines[-2:]) + pt(resolve(p, "space_after"))
            if not chain:
                chain_sb = eff_before(p)
            chain.append(p); chain_h += h
            label = label or p.text[:50]
            continue
        if chain:
            # Word only needs the first two lines of the paragraph that ends a keep-with-next chain
            # (widow/orphan control); the rest of it flows like any other paragraph.
            lines = paragraph_lines(p, width)
            head = eff_before(p) + sum(lines[:2])
            rest = lines[2:]
            tail = 0.0
            if not rest:
                # A short closing paragraph keeps its space after, which (like any last space after) may cross the
                # foot of the page (calibrated on Word, 2026-10-20: figure + caption).
                tail = pt(resolve(p, "space_after")); head += tail
            # The closing paragraph, when it is one or two lines (it may be left alone at the foot: see `lone`).
            out.append(("block", chain_h + head, label.strip() or p.text[:50], has_table, chain[0]._p, chain_sb, tail, True,
                        p._p if len(lines) <= 2 else None)); chain, chain_h, label = [], 0.0, ""
            if rest:
                rest[-1] += pt(resolve(p, "space_after"))
                out.append(("lines", rest, p.text[:50], 0.0, "free" if resolve(p, "widow_control") is False else "rest", pt(resolve(p, "space_after"))))
            continue
        lines = paragraph_lines(p, width)
        if lines:
            lines[0] += eff_before(p)
            lines[-1] += pt(resolve(p, "space_after"))
        out.append(("lines", lines, p.text[:50], eff_before(p), "free" if resolve(p, "widow_control") is False else "par", pt(resolve(p, "space_after")), p._p))
    if chain:
        out.append(("block", chain_h, label, has_table, chain[0]._p, chain_sb))
    return out


def _same_format(a, b, doc):
    """Whether two paragraphs look like one paragraph cut in two: same style, alignment and indents. The last option of
    a question (indented) and the next numbered question (justified) are two items, not a start and its continuation."""
    from docx.text.paragraph import Paragraph
    if a is None or b is None or a.tag != qn("w:p") or b.tag != qn("w:p"):
        return False
    pa, pb = Paragraph(a, doc), Paragraph(b, doc)
    fa, fb = pa.paragraph_format, pb.paragraph_format
    return (pa.style.name, pa.alignment, fa.left_indent, fa.first_line_indent) == \
        (pb.style.name, pb.alignment, fb.left_indent, fb.first_line_indent)


LAST_DOC = None
POS = []     # (page, y, label) where each block lands (filled by check; for diagnostics)
STARTS = []  # (page, y, first XML element) where each free paragraph or block starts (filled by check; calibration)
JUMPS = []   # first XML element of each block that jumped leaving a gap (filled by check)


def _page_units(doc, pages):
    """{page: hashes of the units (ownership.py) on it}, from where each paragraph or block starts (STARTS): an element
    runs from its start page until the next element starts (on that page too when the next one does not open it)."""
    import ownership
    flat = [b._p if getattr(b, "_p", None) is not None else b._tbl for b in blocks(doc)]
    pos = {el: i for i, el in enumerate(flat)}
    first = {}
    for page, y, el in STARTS:
        if el in pos and pos[el] not in first:
            first[pos[el]] = (page, y)
    starts = sorted((i, page, y) for i, (page, y) in first.items())
    out = {}

    def put(elements, a, b):
        hashes = {ownership.paragraph_hash(q) for el in elements for q in el.iter(qn("w:p"))} - {None}
        for n in range(a, max(a, b) + 1):
            out.setdefault(n, set()).update(hashes)
    if starts:
        put(flat[:starts[0][0]], 1, 1)
    for k, (i, page, _) in enumerate(starts):
        if k + 1 < len(starts):
            j, nxt_page, nxt_y = starts[k + 1]
            put(flat[i:j], page, nxt_page - 1 if nxt_y == 0 else nxt_page)
        else:
            put(flat[i:], page, pages)
    return out


def _is_heading(el):
    """A heading that opens an RA, a theme or a subtheme, or «Fuentes» (nota 4)."""
    if el.tag != qn("w:p"):
        return False
    style = el.find(qn("w:pPr") + "/" + qn("w:pStyle"))
    text = "".join(t.text or "" for t in el.iter(qn("w:t"))).strip()
    return text == "Fuentes" or (style is not None and _re_forms.match(r"Heading\d", style.get(qn("w:val")) or "") is not None)


def _orphans(doc, fills, height, flag):
    """Nota 4: the end of an RA, theme or subtheme that spills onto a new page before the next heading must fill at
    least ORPHAN_COMPONENT of it when it holds a component (table or picture), ORPHAN_TEXT when it is text alone."""
    flat = [b._p if getattr(b, "_p", None) is not None else b._tbl for b in blocks(doc)]
    pos = {el: i for i, el in enumerate(flat)}
    starts = sorted((pos[el], page, y) for page, y, el in STARTS if el in pos)
    body = next((i for i, el in enumerate(flat) if _is_heading(el) and el.getparent().tag != qn("w:sdtContent")), None)
    if body is None:
        return
    for k, (i, page, y) in enumerate(starts):
        # the first thing that starts on a page, after the body's first heading; skip a page that a heading opens
        if page < 2 or (k and starts[k - 1][1] == page) or i <= body or (_is_heading(flat[i]) and y == 0):
            continue
        prev_i = starts[k - 1][0] if k else i
        continued = y > 0   # the page opens with the rest of a paragraph that started on the page before
        if not continued and any(el.tag == qn("w:p") and any(br.get(qn("w:type")) == "page" for br in el.iter(qn("w:br")))
                                 for el in flat[prev_i:i]):
            continue   # a forced break opens this page: nothing spilled
        nxt = next(((j, pg, yy) for j, pg, yy in starts[k:] if _is_heading(flat[j])), None)
        if nxt is None:
            continue
        j, h_page, h_y = nxt
        if h_page == page:
            used = h_y
        elif h_page == page + 1 and h_y == 0 and page <= len(fills):
            used = fills[page - 1]   # the heading opens the next page: the end fills this page alone
        else:
            continue   # the end runs over a whole page: not alone
        first = prev_i if continued else i
        part = flat[first:j]
        component = any(el.tag == qn("w:tbl") or el.find(".//" + qn("w:drawing")) is not None for el in part)
        limit = ORPHAN_COMPONENT if component else ORPHAN_TEXT
        if used / height < limit:
            head = "".join(t.text or "" for t in flat[j].iter(qn("w:t"))).strip()
            what = "un componente" if component else "un texto"
            # way-out: orphan
            # scoped to the end itself: a change that only adds what follows (a new RA) is not refused for it
            flag((), part, f"página {page}: lo último antes de «{head[:40]}» queda solo arriba de la "
                 f"página ({int(used / height * 100)} % de la página); {what} que cierra un tema, subtema o RA necesita al menos "
                 f"{round(limit * 100)} % de la página")


def check(path, document=None, scope=None):
    """(fills, problems) of the estimated layout. scope: the unit hashes (ownership.py) whose findings count: a page
    finding only when its page holds one of them, a finding about a paragraph or a table only when it is or holds one
    of them (what the teacher did is never checked, nota 106.3); None checks the whole document."""
    global LAST_DOC
    JUMPS.clear(); POS.clear(); STARTS.clear()
    doc = LAST_DOC = Document(str(path))
    sec = doc.sections[0]
    width = (sec.page_width - sec.left_margin - sec.right_margin) / 12700
    height = (sec.page_height - sec.top_margin - sec.bottom_margin) / 12700
    fills, sections, problems, y = [], [], [], 0.0
    where = []   # (pages, elements) each problem is about, for `scope`

    def flag(pages, els, message):
        problems.append(message)
        where.append((set(pages), [e for e in els if e is not None]))
    blank_tail = 0.0   # space at the end of what is on the page that looks blank (space after + leading)
    section, after_break = "práctica", False
    keep_top_space = False   # «page break before»: Word keeps that paragraph's space before at the top (2026-10-20)

    def new_page():
        nonlocal y, page_text
        fills.append(y); sections.append(section); y = 0.0; page_text = False


    page_text, empty_from = False, None   # whether the page holds visible text; where trailing empty paragraphs began
    # The last paragraph of one or two lines that ends where the page has reached (page, element, text): if the block
    # after it is opened by a lead-in and jumps to the next page, that short start stays alone at the foot (nota 13).
    lone = None
    for u in units(doc, width):
        if u[0] == "break" and u[1] == "hard" and fills is not None:
            # A page break after a full page: the empty paragraphs before it (and the paragraph that carries the
            # break) spill onto a new page, which stays blank (creator, 2026-10-20: groups 4, 5 and 7 of the project).
            if not page_text and (y > 0 or fills):
                flag({len(fills) + 1}, (), f"página {len(fills) + 1}: página en blanco antes de «{u[2] or 'la sección siguiente'}»")
            elif empty_from is not None and empty_from / height > BLANK_RISK:
                flag({len(fills) + 1}, (), f"página {len(fills) + 1}: hay párrafos vacíos antes del salto de página y la página está casi llena "
                                f"({empty_from / height:.0%}): Word puede pasarlos a otra página y dejar una página en blanco antes de "
                                f"«{u[2] or 'la sección siguiente'}»")
        if u[0] == "break":
            page_text, empty_from, lone = False, None, None
            # «Page break before» on a heading: the rest of the page must not be a big gap (an outcome
            # may leave up to 25%; «Fuentes», the rubric and answer sections may start anywhere).
            # In a practice or an exam, a hard break too, from the first page on: a part moved whole for lack of
            # space never leaves a hole (creator, 2026-11-26, L87: «La práctica o el examen deben completar ese
            # espacio… nunca por un tema de espacio, deberá dejar un hueco en una página»); only there (final
            # review, N6).
            if y > 0 and ((u[1] == "before" and len(fills) >= 2) or document in GAP_DOCS):
                gap = (height - y) / height
                free = u[2].startswith(("Fuentes", "Rúbrica", "Respuestas", "Hoja de respuestas", "Distribución"))
                limit = 0.25 if u[2].lower().startswith("resultado de aprendizaje") else MAX_GAP
                if not free and gap > limit:
                    JUMPS.append(None)
                    flag({len(fills) + 1}, (), f"página {len(fills) + 1}: hueco de {gap:.0%} por el salto de página antes de «{u[2]}»")
            new_page(); after_break = True
            keep_top_space = u[1] == "before"
            continue
        if after_break:
            # A section that starts after an explicit page break: rubric or answers.
            label = u[2]
            section = ("rúbrica" if label.startswith("Rúbrica") else
                       "respuestas" if label.startswith(("Respuestas", "Hoja de respuestas")) else
                       "distribución" if label.startswith("Distribución") else "práctica")
            after_break = False
        top_kept, keep_top_space = keep_top_space, False
        if u[0] == "lines" and not u[2].strip():
            if empty_from is None:
                empty_from = y
        elif u[0] in ("lines", "block"):
            empty_from = None
        if u[0] == "lines":
            # An invisible carrier paragraph (exact height of 2 pt or less, e.g. the one that holds a page
            # break before a component) is not a visible empty line.
            if not u[2].strip() and y == 0 and fills and sum(u[1]) > 2.5:
                flag({len(fills) + 1}, (), f"página {len(fills) + 1}: empieza con una línea vacía")
            sb = u[3] if len(u) > 3 else 0.0
            kind = u[4] if len(u) > 4 else "par"
            hs = list(u[1]); k = 0; dropped = False; first_page = None
            while k < len(hs):
                if y == 0 and k == 0 and not dropped and not top_kept:
                    hs[0] -= sb; dropped = True   # Word drops the space before a paragraph that starts a page
                # how many of the remaining lines fit on this page
                m, acc = 0, y
                sa_last = u[5] if len(u) > 5 else 0.0
                # the space after the last line does not need to fit: Word drops it at the foot of a page
                # a text line fits when its glyphs fit: the extra leading of 1.15 spacing may cross the margin
                while k + m < len(hs) and acc + hs[k + m] - (sa_last if k + m == len(hs) - 1 else 0.0) - LINE_TOL <= height:
                    acc += hs[k + m]; m += 1
                left = len(hs) - k
                if m >= left:
                    if k == 0:
                        first_page = len(fills) + 1
                        POS.append((len(fills) + 1, y, u[2]))
                        if len(u) > 6: STARTS.append((len(fills) + 1, y, u[6]))
                    y = acc; k = len(hs); blank_tail = sa_last + 2.1; break
                if kind in ("par", "rest"):   # Word's widow/orphan control, on unless a paragraph turns it off
                    # Word's widow/orphan control: never one line of a paragraph alone at the foot or the head
                    if kind == "par" and k == 0 and m == 1 and left >= 2:
                        m = 0
                    elif left - m == 1 and m >= 1:
                        m -= 1
                        if kind == "par" and k == 0 and m < 2:
                            m = 0
                if kind == "rows" and len(u) > 8 and k + m < len(hs):
                    # A row without «cantSplit» breaks across the page line by line, in every cell at once
                    # (calibrated on Word, 2026-10-20). Its first part fills this page; the rest goes on.
                    can, edge, cells = u[8][k + m]
                    if can and cells:
                        room = height - acc - edge
                        rests, placed = [], False
                        for ct, pars, cb in cells:
                            used, rest, full = ct, 0.0, True
                            for pl, widow in pars:
                                j = 0
                                while full and j < len(pl) and used + pl[j] <= room:   # no tolerance inside a cell (calibrated 2026-10-20)
                                    used += pl[j]; j += 1
                                # no widow/orphan control inside a cell: Word left 3 lines of 4 on one page (2026-10-20)
                                if j < len(pl):
                                    full = False
                                    rest += sum(pl[j:])
                                placed = placed or j > 0
                            rests.append(ct + rest + cb if rest else 0.0)
                        if placed and max(rests) > 0:
                            y = acc + edge
                            hs[k + m] = max(rests)
                            k += m
                            new_page()
                            if len(u) > 7 and u[7]:
                                y += u[7]
                            u8 = list(u[8]); u8[k] = (False, 0.0, cells); u = u[:8] + (u8,)
                            continue
                if m == 0 and y == 0:
                    m = 1   # a line taller than the page still has to go somewhere
                if k == 0 and m >= 1:
                    first_page = len(fills) + 1
                    POS.append((len(fills) + 1, y, u[2]))   # where the first line really lands
                    if len(u) > 6: STARTS.append((len(fills) + 1, y, u[6]))
                y += sum(hs[k:k + m]); k += m
                new_page()
                if kind == "rows" and k < len(hs) and len(u) > 7 and u[7]:
                    y += u[7]   # the repeated header rows (calibrated on Word, 2026-10-20)
                if k < len(hs) and y == 0 and k == 0:
                    pass
            POS.append((len(fills) + 1, y, "fin: " + u[2]))
            if u[2].strip():
                page_text = True
                whole = first_page == len(fills) + 1 and y > 0
                lone = (len(fills) + 1, u[6], u[2].strip()) if kind in ("par", "free") and len(u[1]) <= 2 and whole \
                    and len(u) > 6 and not u[2].startswith("Figura") else None
        else:
            _, h, label, has_table = u[:4]
            if h > height:
                flag({len(fills) + 1}, (u[4] if len(u) > 4 else None,), f"«{label}»: el bloque mide {h / height:.0%} de una página; no cabe entero")
            first_el = u[4] if len(u) > 4 else None
            leads = first_el is not None and first_el.tag == qn("w:p") and \
                "".join(t.text or "" for t in first_el.iter(qn("w:t"))).rstrip().endswith(":")
            # creator, 2026-10-13: a block opened by a text that introduces a component may leave up to 16%
            limit_here = 0.25 if label.startswith("Resultado de aprendizaje") else (LEADIN_GAP if leads else MAX_GAP)
            if y > 0 and (height - y) / height > limit_here and abs(height - y - h) < RISK_PT:
                # Safety margin (creator, 2026-10-20): Word on Mac, Word on Windows and other programs draw text a
                # fraction of a point apart, so no block that cannot split may end within RISK_PT of the page end.
                JUMPS.append(u[4] if len(u) > 4 else None)
                flag({len(fills) + 1}, (u[4] if len(u) > 4 else None,), f"página {len(fills) + 1}: «{label}» termina a menos de {RISK_PT} pt del final de la página "
                                f"({height - y - h:+.0f} pt); en otra computadora puede pasar entero a la siguiente y dejar un hueco "
                                f"de {(height - y) / height:.0%}: hay que alejarlo del borde (una línea más o menos antes)")
            tail = u[6] if len(u) > 6 else 0.0
            # A block that ends in a line of text fits like any text line: its glyphs may cross the margin by LINE_TOL.
            tol = LINE_TOL if len(u) > 7 and u[7] else 0.0
            if y + h - tail - tol > height and y > 0 and leads and lone and lone[0] == len(fills) + 1 \
                    and _same_format(lone[1], first_el, doc):
                # Nota 13 (Beta 2026-11-02, «Las fases» alone at the foot of page 20): the short start of a paragraph
                # stays at the foot while its continuation, the lead-in of a component, moves to the next page.
                flag({lone[0]}, (lone[1], first_el), f"página {lone[0]}: «{lone[2][:40]}» queda solo al pie de la página, "
                     f"separado de «{label[:40]}», que sigue en la página siguiente")
            if y + h - tail - tol > height and y > 0:
                gap = (height - y + blank_tail) / height   # the blank the reader sees
                limit = limit_here   # an outcome may start a page with < 25% left; a lead-in block up to 16%
                if gap > limit:
                    JUMPS.append(u[4] if len(u) > 4 else None)
                    flag({len(fills) + 1}, (u[4] if len(u) > 4 else None,), f"página {len(fills) + 1}: hueco de {gap:.0%} porque «{label}» pasa entero a la página siguiente")
                new_page()
            if y == 0 and len(u) > 5 and not top_kept:
                h -= u[5]
            POS.append((len(fills) + 1, y, label))
            if len(u) > 4 and u[4] is not None: STARTS.append((len(fills) + 1, y, getattr(u[4], "_p", u[4])))
            y += h; blank_tail = 0.0; page_text = True
            closing = u[8] if len(u) > 8 else None
            lone = (len(fills) + 1, closing, "".join(t.text or "" for t in closing.iter(qn("w:t"))).strip()) \
                if closing is not None else None
    # Air around objects: a table or a picture never sits glued to the text above or below it.
    from docx.text.paragraph import Paragraph as _P
    def _txt(el): return "".join(x.text or "" for x in el.iter(qn("w:t"))).strip()

    def _breaks(el, start):
        """Whether a paragraph starts (start=True) or ends with a page break: the text then sits on another page
        than the object next to it, so nothing is glued (Beta 2026-11-02: «Rúbricas» after the last table)."""
        if el is None or el.tag != qn("w:p"):
            return False
        if start and resolve(_P(el, doc), "page_break_before"):
            return True
        for node in (el.iter() if start else reversed(list(el.iter()))):
            if node.tag == qn("w:t") and (node.text or "").strip():
                return False
            if node.tag == qn("w:br") and node.get(qn("w:type")) == "page":
                return True
        return False
    for el in doc.element.body.iterchildren():
        is_obj = el.tag == qn("w:tbl") or (el.tag == qn("w:p") and el.find(".//" + qn("w:drawing")) is not None)
        if not is_obj:
            continue
        prev, nxt = el.getprevious(), el.getnext()
        if prev is not None and prev.tag == qn("w:p") and _txt(prev) and prev.find(".//" + qn("w:drawing")) is None \
                and not _breaks(prev, False) and not _breaks(el, True):
            if pt(resolve(_P(prev, doc), "space_after")) < 8:
                flag((), (el, prev), f"objeto pegado al texto de arriba: «{_txt(prev)[:50]}»")
        if nxt is not None and nxt.tag == qn("w:p") and _txt(nxt) and nxt.find(".//" + qn("w:drawing")) is None \
                and not _breaks(nxt, True) and not _breaks(el, False):
            if pt(resolve(_P(nxt, doc), "space_before")) < 8 and not _txt(nxt).startswith("Figura"):
                flag((), (el, nxt), f"objeto pegado al texto de abajo: «{_txt(nxt)[:50]}»")
        # Two objects one after the other (any component order) need a spacer paragraph between them
        # (creator audit, 2026-10-15): without it they look glued and Word may merge two tables.
        if nxt is not None and (nxt.tag == qn("w:tbl") or (nxt.tag == qn("w:p") and nxt.find(".//" + qn("w:drawing")) is not None)):
            flag((), (el, nxt), f"dos componentes pegados, sin aire entre ellos: «{_txt(el)[:40]}» y «{_txt(nxt)[:40]}»")
    # No word may be cut by characters inside a table cell (the column must fit its longest word).
    # Each word is measured with its real size and weight, and the cell's real side padding.
    import docx_pages as _pd
    from docx.text.run import Run as _Run
    # Rubric criteria must be checkable against the evidence: no vague quantities (VAGUE, above).
    for tbl in doc.tables:
        if is_rubric(tbl):
            for row in list(tbl.rows)[1:]:
                for cell in row.cells[1:4]:
                    m = vague_words(cell.text)
                    if m:
                        flag((), (tbl._tbl,), f"criterio ambiguo en la rúbrica («{m}»): «{cell.text[:60]}»")
    for tbl in doc.tables:
        # A rubric must use fixed columns: otherwise Word redistributes them and it can spill onto a second page.
        if is_rubric(tbl) and _pd.is_autofit(tbl):
            flag((), (tbl._tbl,), "la rúbrica no tiene columnas fijas: Word puede reacomodarla y pasarla a otra página")
        if _pd.is_autofit(tbl):
            continue   # Word widens the column itself: nothing is cut (the heights already use those widths)
        mar = tbl._tbl.tblPr.find(qn("w:tblCellMar"))
        dl, dr = _pd._twips(mar, "left", 5.4), _pd._twips(mar, "right", 5.4)
        for row in tbl.rows:
            for cell in row.cells:
                if not cell.width:
                    continue
                tcPr = cell._tc.tcPr
                cm = tcPr.find(qn("w:tcMar")) if tcPr is not None else None
                usable = cell.width / 12700 - _pd._twips(cm, "left", dl) - _pd._twips(cm, "right", dr)
                for cp in cell.paragraphs:
                    for run in (_Run(x, cp) for x in cp._p.iter(qn("w:r"))):
                        f = _pd.font(_pd.run_size(cp, run), _pd.run_bold(cp, run))
                        for w in run.text.split():
                            if f.getlength(w) / _pd.SCALE > usable:
                                flag((), (tbl._tbl,), f"palabra cortada en una celda: «{w}»")
    # No question or exercise is ever cut (creator, 2026-11-02): a statement kept with what follows must also keep its
    # own lines together, or Word splits it inside when it does not fit.
    for par in doc.paragraphs:
        pf = par.paragraph_format
        if pf.keep_with_next and not pf.keep_together and par.text.strip() \
                and len(paragraph_lines(par, width)) > 1:
            flag((), (par._p,), f"el enunciado «{par.text.strip()[:40]}» puede quedar partido entre dos páginas "
                            "(debe pasar entero a la página siguiente)")
    # No component is ever cut (creator's golden rule, 2026-10-20): a table whose rows do not keep together may be split
    # by Word between pages whatever the estimate says (the Antología's plain tables on pages 24/25 and 28/29).
    for tbl in doc.tables:
        grid = tbl._tbl.tblGrid
        wide = sum(int(g.get(qn("w:w"))) for g in grid.findall(qn("w:gridCol"))) / 20 if grid is not None else 0
        if wide > width + 1:
            # creator, 2026-10-20: tables written 37 in wide made Word stop laying out the rest of the Antología.
            flag((), (tbl._tbl,), f"la tabla «{_first_text(list(tbl.rows)[0])[:40]}» mide {wide / 72:.1f} pulgadas de ancho y el texto "
                            f"{width / 72:.1f}: Word puede dejar de armar las páginas siguientes")
        if splittable(tbl):
            flag((), (tbl._tbl,), f"la tabla «{_first_text(list(tbl.rows)[0])[:40]}» no mantiene sus filas juntas: Word puede cortarla "
                            "entre dos páginas (debe pasar entera a la página siguiente)")
    fills.append(y); sections.append(section)
    if document == "antologia":
        _orphans(doc, fills, height, flag)
    for n, (f, sec_name) in enumerate(zip(fills, sections), 1):
        share = f / height
        # A book (Antología, summary) is built one outcome at a time: its contents page is short until the end.
        if sec_name == "práctica" and document not in BOOKS and share < MIN_FILL:
            flag({n}, (), f"página {n}: solo {share:.0%} de contenido")
    for name in ("rúbrica", "distribución"):   # the answers take the pages they need (creator, 2026-10-25)
        pages = sections.count(name)
        if pages > 1:
            flag({k for k, s in enumerate(sections, 1) if s == name}, (), f"la sección de {name} ocupa {pages} páginas; debe caber en una")
    if scope is not None:
        import ownership
        on_page = _page_units(doc, len(fills))
        problems = [m for m, (pages, els) in zip(problems, where)
                    if any(on_page.get(n, set()) & scope for n in pages) or any(ownership.holds(e, scope) for e in els)]
    return [(f / height, s) for f, s in zip(fills, sections)], problems


if __name__ == "__main__":
    fills, problems = check(sys.argv[1])
    print("Ocupación estimada por página: " + ", ".join(f"{n} ({s}): {f:.0%}" for n, (f, s) in enumerate(fills, 1)))
    for p in problems:
        print("FALLA " + p)
    print("PASS" if not problems else f"{len(problems)} falla(s)")
    # way-out: gate
    sys.exit(1 if problems else 0)
