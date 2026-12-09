"""Table rules every generator applies (creator, 2026-10-20): a column of short data is centred.

A short datum is a number, a percentage, a single letter, a short upper-case code («WPA2») or a one-word
answer («Sí», «No»). content_checks.py uses the same definition to check finished documents.
"""
import re

from docx.enum.text import WD_ALIGN_PARAGRAPH

ANSWER_WORDS = {"sí", "si", "no", "verdadero", "falso", "v", "f", "x", "✓", "✗", "—", "-"}


def is_datum(text):
    """One datum: a number, a percentage, a single letter, a short upper-case code («WPA2») or a one-word answer."""
    t = text.strip().strip("*").strip()
    return bool(t) and (t.lower() in ANSWER_WORDS or re.fullmatch(r"[\d.,]+%?|[A-ZÑ]|[A-Z0-9][A-Z0-9-]{0,5}", t) is not None)


def center_data(table):
    """Centres, header included, every column whose filled body cells (the «Total» row aside) are all short data."""
    rows = [r.cells for r in table.rows]
    if len(rows) < 2:
        return
    width = len(rows[0])
    for k in range(width):
        body = [r[k] for r in rows[1:] if len(r) == width and r[k].text.strip()
                and not r[0].text.strip().strip("*").lower().startswith("total")]
        if len(body) < 2 or not all(is_datum(c.text) for c in body):
            continue
        for r in rows:
            if len(r) == width:
                for p in r[k].paragraphs:
                    p.alignment = WD_ALIGN_PARAGRAPH.CENTER


# The crossword's clue columns: a borderless layout table whose two headings must sit at the same height, so its cells
# go to the top (creator, 2026-12-08: «Lo de los titulos si deben quedar a la misma altura»). Marked by its caption.
TOP_CAPTION = "Pistas del crucigrama"


def top_aligned(tc):
    """True for a cell of a table marked with TOP_CAPTION (the crossword's clue columns)."""
    from docx.oxml.ns import qn
    tbl = next((a for a in tc.iterancestors(qn("w:tbl"))), None)
    cap = None if tbl is None else tbl.find(f"{qn('w:tblPr')}/{qn('w:tblCaption')}")
    return cap is not None and cap.get(qn("w:val")) == TOP_CAPTION


def center_all(doc):
    """Short-data columns centred, and every cell of every table vertically centred (creator, 2026-11-02: «en todos
    los documentos te pido alineacion vertical al centro»)."""
    from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
    from docx.table import _Cell
    from docx.oxml.ns import qn
    for table in doc.tables:
        center_data(table)
    for tc in doc.element.body.iter(qn("w:tc")):
        _Cell(tc, None).vertical_alignment = (WD_CELL_VERTICAL_ALIGNMENT.TOP if top_aligned(tc)
                                              else WD_CELL_VERTICAL_ALIGNMENT.CENTER)


def _is_foreign(t):
    from docx.oxml.ns import qn
    tblPr = t._tbl.tblPr
    style = tblPr.find(qn("w:tblStyle"))
    return (style is not None and style.get(qn("w:val")) == "TableGrid") or tblPr.find(qn("w:tblBorders")) is None


def foreign_tables(path, scope, delivered=None):
    """Tables of an Antología or a summary that are not the catalog component (creator, 2026-12-07: «si por algun motivo
    no se usara el componente, que sería prohibido»): Word's «Table Grid» or a table without the component's lines.
    Only tables made in this delivery count: all of a table's text in `scope` (the units the change made; None, a
    first delivery: every table). An old table is never flagged, even when a fix changes one of its cells or all of
    them («las tablas a nivel de diseño, no se corrigen retroactivamente»): with `delivered` (the document as the
    teacher has it, on a change in place), a table that shares a cell with one of its tables, or stands where it had a
    table that was not the component, is old. Only the delivery gate runs it, never chopper's diagnosis."""
    from docx import Document
    from docx.oxml.ns import qn
    import ownership
    def cells(t):
        return {ownership.paragraph_hash(p) for p in t._tbl.iter(qn("w:p"))} - {None}
    old_cells, old_foreign = set(), set()
    if delivered is not None and ownership.readable(delivered):
        for k, t in enumerate(Document(str(delivered)).tables):
            old_cells |= cells(t)
            if _is_foreign(t):
                old_foreign.add(k)
    out = []
    for k, t in enumerate(Document(str(path)).tables):
        if not _is_foreign(t):
            continue
        hashes = cells(t)
        if (scope is not None and not (hashes and hashes <= scope)) or hashes & old_cells or k in old_foreign:
            continue
        head = " | ".join(c.text.strip() for c in t.rows[0].cells)
        # way-out: tablelook
        out.append(f"la tabla «{head[:60]}» no es el componente «tabla» del catálogo: escríbala como tabla del texto "
                   "o como bloque «tabla»")
    return out
