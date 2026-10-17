"""Footer page numbering «1 de 2» (PAGE de NUMPAGES fields), shared by Word generators."""
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn


def _field(paragraph, instruction):
    run = paragraph.add_run()
    for kind, text in (("begin", None), ("instr", instruction), ("separate", None), ("text", "1"), ("end", None)):
        if kind == "instr":
            el = OxmlElement("w:instrText"); el.set(qn("xml:space"), "preserve"); el.text = f" {text} "
        elif kind == "text":
            el = OxmlElement("w:t"); el.text = text
        else:
            el = OxmlElement("w:fldChar"); el.set(qn("w:fldCharType"), kind)
        run._r.append(el)
        if kind in ("instr", "text"):
            run = paragraph.add_run()


def page_x_of_y(doc, size_pt=10):
    """Replace every section footer with a centered «N de M»."""
    from docx.shared import Pt
    for sec in doc.sections:
        footer = sec.footer
        footer.is_linked_to_previous = False
        for child in list(footer._element):
            footer._element.remove(child)
        p = footer.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        _field(p, "PAGE")
        p.add_run(" de ")
        _field(p, "NUMPAGES")
        for r in p.runs:
            r.font.name = "Arial"; r.font.size = Pt(size_pt)


def page_bar(section, total="SECTIONPAGES", size_pt=10, color="8C96A8"):
    """Right-aligned «Página X | Y» in light grey, letter-spaced; Y counts this section's pages only."""
    from docx.shared import Pt, RGBColor
    footer = section.footer
    footer.is_linked_to_previous = False
    for child in list(footer._element):
        footer._element.remove(child)
    p = footer.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p.add_run("Página ")
    _field(p, "PAGE")
    p.add_run(" | ")
    _field(p, total)
    for r in p.runs:
        r.font.name = "Calibri"; r.font.size = Pt(size_pt); r.font.color.rgb = RGBColor.from_string(color)
        sp = OxmlElement("w:spacing"); sp.set(qn("w:val"), "30"); r._r.get_or_add_rPr().append(sp)


def empty_footer(section):
    footer = section.footer
    footer.is_linked_to_previous = False
    for child in list(footer._element):
        footer._element.remove(child)
    footer.add_paragraph()
