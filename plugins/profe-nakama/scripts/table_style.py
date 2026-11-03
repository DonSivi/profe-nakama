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


def center_all(doc):
    """Short-data columns centred, and every cell of every table vertically centred (creator, 2026-11-02: «en todos
    los documentos te pido alineacion vertical al centro»)."""
    from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
    from docx.table import _Cell
    from docx.oxml.ns import qn
    for table in doc.tables:
        center_data(table)
    for tc in doc.element.body.iter(qn("w:tc")):
        _Cell(tc, None).vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
