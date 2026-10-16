"""Shared institutional page header for every student DOCX (book and practices).

The header (MEP and government logos, school/teacher text box, CTP de Pavas crest) lives in
assets/plantilla-practica.docx exactly as the user arranged it. `apply_header` copies it into
any python-docx Document, fills {{COLEGIO}}/{{DOCENTE}}, sets the school crest (set_crest),
and sets the page geometry the header needs (body starts below the logos).
"""
import copy
import sys
from pathlib import Path

from docx import Document
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.opc.packuri import PackURI
from docx.oxml.ns import qn
from docx.shared import Inches, Twips

TEMPLATE = Path(__file__).resolve().parent.parent / "assets" / "plantilla-practica.docx"
# Landscape header of the teaching plan, positions adjusted by the creator in Word (2026-10-15): logos on the
# left margin, crest on the right margin, text box between them.
PLAN_TEMPLATE = Path(__file__).resolve().parent.parent / "assets" / "plantilla-plan-encabezado.docx"
CREST_NAME = "Imagen 253773955"


def is_ctp_pavas(colegio):
    """True for the CTP de Pavas however it is written: with or without accents, «de» or dots (CTP Pavas, C.T.P. de
    Pavas, Colegio Tecnico Profesional de Pavas…), so the bundled crest is never lost to a spelling variant."""
    import re
    import unicodedata
    name = unicodedata.normalize("NFKD", colegio or "").encode("ascii", "ignore").decode().lower()
    name = " ".join(name.replace(".", " ").split())
    return re.fullmatch(r"(colegio tecnico profesional|c ?t ?p)( de)? pavas", name.replace("c t p", "ctp")) is not None


def set_crest(header, colegio, escudo=None):
    """The school crest at the right margin of a header (creator, 2026-10-16; spec S8): CTP de Pavas keeps the
    crest bundled in the template; another school with a crest image (the teacher's profile) gets that image in
    the same place, fitted inside the same box with its own proportions; without an image the crest is removed
    and the header carries only the MEP and government logos."""
    pr = next((p for p in header._element.iter(qn("wp:docPr")) if p.get("name") == CREST_NAME), None)
    if pr is None or is_ctp_pavas(colegio):
        return
    anchor = pr.getparent()
    # The bundled crest's images (the picture and its SVG version): dropped from the header when no longer used,
    # so another school's document carries no hidden copy of the CTP de Pavas crest.
    old_rids = {el.get(qn("r:embed")) for el in anchor.iter() if el.get(qn("r:embed"))}
    if not escudo:
        drawing = anchor.getparent()
        drawing.getparent().remove(drawing)
        for rid in old_rids:
            header.part.drop_rel(rid)
        return
    rid, image = header.part.get_or_add_image(str(Path(escudo).expanduser()))
    blip = anchor.find(".//" + qn("a:blip"))
    blip.set(qn("r:embed"), rid)
    for ext_lst in blip.findall(qn("a:extLst")):     # e.g. an SVG version of the bundled crest
        blip.remove(ext_lst)
    for crop in anchor.iter(qn("a:srcRect")):
        crop.getparent().remove(crop)
    extent = anchor.find(qn("wp:extent"))
    box_cx, box_cy = int(extent.get("cx")), int(extent.get("cy"))
    scale = min(box_cx / image.px_width, box_cy / image.px_height)
    cx, cy = int(image.px_width * scale), int(image.px_height * scale)
    extent.set("cx", str(cx)); extent.set("cy", str(cy))
    xfrm_ext = anchor.find(".//" + qn("a:xfrm")).find(qn("a:ext"))
    xfrm_ext.set("cx", str(cx)); xfrm_ext.set("cy", str(cy))
    for rid in old_rids - {rid}:
        header.part.drop_rel(rid)


def apply_header(doc, colegio, docente, keep_geometry=False, template=TEMPLATE, escudo=None):
    """Copy the header. By default the page takes the template's geometry (portrait practices and book).
    With keep_geometry the document keeps its own page (e.g. the landscape teaching plan): the whole group of
    logos, text box and crest keeps its arrangement and is centred on the page, and the top margin grows
    only as much as the template's, so the body still starts below the logos."""
    if not colegio or not docente:
        sys.exit("Faltan «colegio» o «docente»: se preguntan al iniciar el trabajo.")
    src = Document(str(template)).sections[0]
    sec = doc.sections[0]
    if keep_geometry:
        shift = (sec.page_width - src.page_width) // 2
        sec.top_margin = max(sec.top_margin, src.top_margin)
        sec.header_distance = src.header_distance
    else:
        # Page geometry from the template, so the logos, text box and crest land where the user put them.
        for attr in ("page_width", "page_height", "top_margin", "bottom_margin", "left_margin",
                     "right_margin", "header_distance", "footer_distance"):
            setattr(sec, attr, getattr(src, attr))
    sec.different_first_page_header_footer = False
    dst_hdr = sec.header
    dst_hdr.is_linked_to_previous = False
    src_part, dst_part = src.header.part, dst_hdr.part
    # Re-link the header images into the target document under new relationship ids. Each template image gets a
    # part name that is free in the TARGET package and is registered there, so a later picture (the teacher's crest,
    # a figure in the body) never reuses the same name: two parts with one name broke the package and replaced the
    # MEP/government logos (independent verifier, 2026-10-16).
    pkg = dst_part.package
    rid_map = {}
    for rid, rel in src_part.rels.items():
        if rel.reltype == RT.IMAGE:
            part = rel.target_part
            used = {str(x.partname) for x in pkg.iter_parts()} | {str(x.partname) for x in pkg.image_parts}
            ext = str(part.partname).rsplit(".", 1)[-1]
            n = 1
            while f"/word/media/image{n}.{ext}" in used:
                n += 1
            part.partname = PackURI(f"/word/media/image{n}.{ext}")
            rid_map[rid] = dst_part.relate_to(part, RT.IMAGE)
            pkg.image_parts.append(part)
    dst_el = dst_hdr._element
    for child in list(dst_el):
        dst_el.remove(child)
    for child in src.header._element:
        dst_el.append(copy.deepcopy(child))
    for el in dst_el.iter():
        for attr in (qn("r:embed"), qn("r:id"), qn("r:link")):
            if el.get(attr) in rid_map:
                el.set(attr, rid_map[el.get(attr)])
    if keep_geometry:
        # Same arrangement, centred: page-relative offsets move by the page difference; column-relative ones
        # also absorb the difference between the template's left margin and this document's.
        for pos in dst_el.iter(qn("wp:positionH")):
            off = pos.find(qn("wp:posOffset"))
            if off is None:
                continue
            delta = shift + (src.left_margin - sec.left_margin if pos.get("relativeFrom") == "column" else 0)
            off.text = str(int(off.text) + delta)
    for t in dst_el.iter(qn("w:t")):
        # Each name appears twice: the DrawingML text box and its VML fallback.
        t.text = t.text.replace("{{COLEGIO}}", colegio).replace("{{DOCENTE}}", docente)
    set_crest(dst_hdr, colegio, escudo)
    return sec
