"""Air around every object of a Word document, in any order (creator audit, 2026-10-15).

Usage: PYTHONPATH=<python-packages> python3 word_spacing.py file.docx ...     (in place)
       from word_spacing import aplicar_aire; aplicar_aire(doc)    (before saving)

An object is a body-level table (every component of the catalogue is a table) or a paragraph holding a
picture. Rules, applied after any reordering and before the page check:
- text above an object: at least AFTER_TEXT points after it;
- text below an object: at least BEFORE_TEXT points before it (a figure caption stays attached);
- a heading above an object: at least AFTER_HEADING points after it;
- an object right after another object: an exact SPACER-point empty paragraph between them. Without it the
  two are glued (and Word merges two adjacent tables into one).
"""
import sys

from docx import Document
from docx.enum.text import WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt
from docx.text.paragraph import Paragraph

AFTER_TEXT, BEFORE_TEXT, AFTER_HEADING, SPACER = 10, 12, 8, 12


def _text(el):
    return "".join(t.text or "" for t in el.iter(qn("w:t"))).strip()


def is_object(el):
    return el is not None and (el.tag == qn("w:tbl") or (el.tag == qn("w:p") and el.find(".//" + qn("w:drawing")) is not None))


def _is_heading(doc, el):
    return el.tag == qn("w:p") and Paragraph(el, doc).style.name.startswith("Heading")


def _spacer(doc, after_el):
    p_el = OxmlElement("w:p")
    after_el.addnext(p_el)
    p = Paragraph(p_el, doc)
    pf = p.paragraph_format
    pf.space_before = Pt(0); pf.space_after = Pt(0)
    pf.line_spacing = Pt(SPACER); pf.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    return p_el


def aplicar_aire(doc):
    """Apply the air rules to a python-docx Document; returns how many places changed."""
    n = 0
    for el in list(doc.element.body.iterchildren()):
        if not is_object(el):
            continue
        prev, nxt = el.getprevious(), el.getnext()
        if prev is not None and prev.tag == qn("w:p") and _text(prev) and not is_object(prev):
            pf = Paragraph(prev, doc).paragraph_format
            need = AFTER_HEADING if _is_heading(doc, prev) else AFTER_TEXT
            if (pf.space_after or Pt(0)) < Pt(need):
                pf.space_after = Pt(need); n += 1
        if is_object(nxt):
            _spacer(doc, el); n += 1
        elif nxt is not None and nxt.tag == qn("w:p") and _text(nxt) and not _text(nxt).startswith("Figura"):
            pf = Paragraph(nxt, doc).paragraph_format
            if (pf.space_before or Pt(0)) < Pt(BEFORE_TEXT):
                pf.space_before = Pt(BEFORE_TEXT); n += 1
    return n


if __name__ == "__main__":
    for path in sys.argv[1:]:
        doc = Document(path)
        n = aplicar_aire(doc)
        doc.save(path)
        print(f"{path}: aire ajustado en {n} lugares")
