"""Page setup and institutional header for every Word document, built entirely in code (creator, 2026-10-17:
no Word templates or sample files in the plugin; every margin and position is written here).

- `base_document()`: a new document with the page, document defaults, styles, theme fonts and compatibility
  settings of the student documents (practices, projects, questionnaires, exams), and the header.
- `apply_header(doc, …)`: puts the header (and, unless the document keeps its own page, the same page geometry)
  into a document a generator built itself (the Antología, the teaching plan).
- `set_crest(header, school, crest)`: the school crest at the right margin.

The header holds two pictures from `assets/logos/`, nothing else (no text box, creator 2026-10-16):
the MEP and Costa Rica government logo at the left margin, behind the text, and the CTP de Pavas crest at the
right margin. Their sizes and offsets are the ones the creator arranged in Word on 2026-10-10.
"""
import re
import sys
from pathlib import Path

from docx import Document
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.opc.packuri import PackURI
from docx.oxml import parse_xml
from docx.oxml.ns import qn
from docx.parts.image import ImagePart
from docx.shared import Twips

LOGOS = Path(__file__).resolve().parent.parent / "assets" / "logos"
MEP_LOGO = LOGOS / "mep-logo.png"
CTP_CREST = LOGOS / "ctp-pavas-crest.emf"
CREST_NAME = "Imagen 253773955"   # header_logos.py and set_crest find the crest by this name

# Letter portrait (twips: 1440 per inch). Top 1.32 in so the body starts below the logos; bottom 0.69 in;
# left and right 0.79 in; header and footer 0.49 in from the edge.
PAGE = {"page_width": 12240, "page_height": 15840, "top_margin": 1900, "bottom_margin": 993,
        "left_margin": 1134, "right_margin": 1133, "header_distance": 708, "footer_distance": 708}

# MEP and government logo: 4.98 x 0.81 in (EMU: 914400 per inch), 0.34 in from the page top, at the left
# margin, behind the text, no wrapping. The picture is cropped 2.839 % at the top and padded 17.255 % at the
# bottom, as arranged in Word.
LOGO_CX, LOGO_CY, LOGO_TOP = 4551056, 737304, 308849
# School crest: 0.75 x 0.70 in, at the right margin, 0.12 in above the header paragraph, tight wrapping.
CREST_CX, CREST_CY, CREST_TOP = 681990, 641350, -106971
# The landscape teaching plan, as the creator arranged it in Word (2026-10-15): the same pictures, a hair higher
# (0.3375 in and 0.116 in) and the crest written first.
PLAN_LOGO_TOP, PLAN_CREST_TOP = 308610, -106256
CREST_WRAP = [(6034, 0), (0, 3208), (0, 16681), (5430, 20531), (7240, 21172), (8447, 21172), (12067, 21172),
              (17497, 20531), (21117, 14115), (21117, 6416), (18101, 1925), (14480, 0), (6034, 0)]

NS = ('xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
      'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
      'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
      'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
      'xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture" '
      'xmlns:a14="http://schemas.microsoft.com/office/drawing/2010/main" '
      'xmlns:wp14="http://schemas.microsoft.com/office/word/2010/wordprocessingDrawing" '
      'xmlns:w14="http://schemas.microsoft.com/office/word/2010/wordml"')
LOCAL_DPI = '<a:extLst><a:ext uri="{28A0092B-C50C-407E-A947-70E740481C1C}"><a14:useLocalDpi val="0"/></a:ext></a:extLst>'

# Document defaults of the student documents: body text 11 pt with theme fonts, Spanish (Latin America),
# paragraphs 8 pt after and 1.08 line spacing (Normal then sets Arial 12 and no space after).
DOC_DEFAULTS = f"""<w:docDefaults {NS}><w:rPrDefault><w:rPr><w:rFonts w:asciiTheme="minorHAnsi" w:eastAsiaTheme="minorHAnsi"
 w:hAnsiTheme="minorHAnsi" w:cstheme="minorBidi"/><w:kern w:val="2"/><w:sz w:val="22"/><w:szCs w:val="22"/>
<w:lang w:val="es-419" w:eastAsia="en-US" w:bidi="ar-SA"/><w14:ligatures w14:val="standardContextual"/></w:rPr></w:rPrDefault>
<w:pPrDefault><w:pPr><w:spacing w:after="160" w:line="259" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults>"""

STYLES = {
    "Normal": """<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/><w:qFormat/>
<w:pPr><w:spacing w:after="0"/></w:pPr><w:rPr><w:rFonts w:ascii="Arial" w:eastAsia="Arial" w:hAnsi="Arial" w:cs="Arial"/>
<w:sz w:val="24"/></w:rPr></w:style>""",
    # Single spacing inside tables and 0.5 pt borders everywhere.
    "TableGrid": """<w:style w:type="table" w:styleId="TableGrid"><w:name w:val="Table Grid"/><w:basedOn w:val="TableNormal"/>
<w:uiPriority w:val="39"/><w:pPr><w:spacing w:after="0" w:line="240" w:lineRule="auto"/></w:pPr><w:tblPr><w:tblBorders>"""
    + "".join(f'<w:{side} w:val="single" w:sz="4" w:space="0" w:color="auto"/>'
              for side in ("top", "left", "bottom", "right", "insideH", "insideV")) + "</w:tblBorders></w:tblPr></w:style>",
    "Header": """<w:style w:type="paragraph" w:styleId="Header"><w:name w:val="header"/><w:basedOn w:val="Normal"/>
<w:link w:val="HeaderChar"/><w:uiPriority w:val="99"/><w:unhideWhenUsed/><w:pPr><w:tabs><w:tab w:val="center" w:pos="4419"/>
<w:tab w:val="right" w:pos="8838"/></w:tabs><w:spacing w:line="240" w:lineRule="auto"/></w:pPr></w:style>""",
    "HeaderChar": """<w:style w:type="character" w:customStyle="1" w:styleId="HeaderChar"><w:name w:val="Header Char"/>
<w:basedOn w:val="DefaultParagraphFont"/><w:link w:val="Header"/><w:uiPriority w:val="99"/></w:style>""",
}

# Word 2013+ layout (compatibility mode 15), as Word saves a new document today.
COMPAT = "".join(f'<w:compatSetting w:name="{name}" w:uri="http://schemas.microsoft.com/office/word" w:val="{val}"/>'
                 for name, val in (("compatibilityMode", 15), ("overrideTableStyleFontSizeAndJustification", 1),
                                   ("enableOpenTypeFeatures", 1), ("doNotFlipMirrorIndents", 1),
                                   ("differentiateMultirowTableHeaders", 1), ("useWord2013TrackBottomHyphenation", 0)))
THEME_FONTS = {"major": "Aptos Display", "minor": "Aptos"}


def _xml(text):
    return parse_xml("".join(text.split("\n")))


def is_ctp_pavas(school):
    """True for the CTP de Pavas however it is written: with or without accents, «de» or dots (CTP Pavas, C.T.P. de
    Pavas, Colegio Tecnico Profesional de Pavas…), so the bundled crest is never lost to a spelling variant."""
    import unicodedata
    name = unicodedata.normalize("NFKD", school or "").encode("ascii", "ignore").decode().lower()
    name = " ".join(name.replace(".", " ").split())
    return re.fullmatch(r"(colegio tecnico profesional|c ?t ?p)( de)? pavas", name.replace("c t p", "ctp")) is not None


def _anchor(rid, name, pic_id, cx, cy, top, side, behind, z, logo):
    """One picture anchored in the header: aligned to the left or right margin, `top` EMU down."""
    v_from = "page" if logo else "paragraph"
    wrap = ("<wp:wrapNone/>" if logo else '<wp:wrapTight wrapText="bothSides"><wp:wrapPolygon edited="0">'
            + "".join(f'<wp:{"start" if i == 0 else "lineTo"} x="{x}" y="{y}"/>' for i, (x, y) in enumerate(CREST_WRAP))
            + "</wp:wrapPolygon></wp:wrapTight>")
    effect = 'l="0" t="0" r="5715" b="0"' if logo else 'l="0" t="0" r="3810" b="6350"'
    descr = ' descr="Logos del Ministerio de Educación Pública y del Gobierno de Costa Rica"' if logo else ""
    locks = '<a:graphicFrameLocks noChangeAspect="1"/>' if logo else ""
    blip = (f'<a:blip r:embed="{rid}">{LOCAL_DPI}</a:blip><a:srcRect t="2839" b="-17255"/><a:stretch/>' if logo else
            f'<a:blip r:embed="{rid}" cstate="print">{LOCAL_DPI}</a:blip><a:srcRect/><a:stretch><a:fillRect/></a:stretch>')
    fill = "" if logo else "<a:noFill/>"
    shadow = ('<a:extLst><a:ext uri="{53640926-AAD7-44D8-BBD7-CCE9431645EC}"><a14:shadowObscured/></a:ext></a:extLst>'
              if logo else "")
    rel = "margin" if logo else "page"
    rotate = ' rotWithShape="1"' if logo else ""
    return (f'<wp:anchor distT="0" distB="0" distL="114300" distR="114300" simplePos="0" relativeHeight="{z}" '
            f'behindDoc="{1 if behind else 0}" locked="0" layoutInCell="1" allowOverlap="1"><wp:simplePos x="0" y="0"/>'
            f'<wp:positionH relativeFrom="margin"><wp:align>{side}</wp:align></wp:positionH>'
            f'<wp:positionV relativeFrom="{v_from}"><wp:posOffset>{top}</wp:posOffset></wp:positionV>'
            f'<wp:extent cx="{cx}" cy="{cy}"/><wp:effectExtent {effect}/>{wrap}'
            f'<wp:docPr id="{name.split()[-1]}" name="{name}"{descr}/><wp:cNvGraphicFramePr>{locks}</wp:cNvGraphicFramePr>'
            '<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture"><pic:pic>'
            f'<pic:nvPicPr><pic:cNvPr id="{pic_id}" name="Imagen 2"{descr}/><pic:cNvPicPr/></pic:nvPicPr>'
            f'<pic:blipFill{rotate}>{blip}</pic:blipFill>'
            f'<pic:spPr bwMode="auto"><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
            f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom>{fill}<a:ln><a:noFill/></a:ln>{shadow}</pic:spPr>'
            '</pic:pic></a:graphicData></a:graphic>'
            f'<wp14:sizeRelH relativeFrom="{rel}"><wp14:pctWidth>0</wp14:pctWidth></wp14:sizeRelH>'
            f'<wp14:sizeRelV relativeFrom="{rel}"><wp14:pctHeight>0</wp14:pctHeight></wp14:sizeRelV></wp:anchor>')


def _add_picture(header_part, path):
    """Relate a logo file to the header under a media name that is free in the whole package, so a later picture
    (the teacher's crest, a figure in the body) never reuses it: two parts with one name broke the package and
    replaced the logos (independent verifier, 2026-10-16). Works for the EMF crest, which python-docx cannot read."""
    pkg = header_part.package
    used = {str(x.partname) for x in pkg.iter_parts()} | {str(x.partname) for x in pkg.image_parts}
    ext = path.suffix[1:]
    n = 1
    while f"/word/media/image{n}.{ext}" in used:
        n += 1
    ctype = {"png": "image/png", "emf": "image/x-emf"}[ext]
    part = ImagePart(PackURI(f"/word/media/image{n}.{ext}"), ctype, path.read_bytes())
    pkg.image_parts.append(part)
    return header_part.relate_to(part, RT.IMAGE)


def _crest_run(rid, top):
    """The run that holds the school crest anchored in a header (the bundled crest until set_crest changes it)."""
    return ('<w:r><w:rPr><w:rFonts w:ascii="Calibri" w:eastAsia="Times New Roman" w:hAnsi="Calibri" w:cs="Times New Roman"/>'
            '<w:b/><w:noProof/><w:color w:val="000000"/><w:szCs w:val="20"/><w:lang w:eastAsia="es-CR"/></w:rPr><w:drawing>'
            f'{_anchor(rid, CREST_NAME, 3, CREST_CX, CREST_CY, top, "right", False, 251661312, False)}'
            '</w:drawing></w:r>')


def _header(section, plan=False):
    """The header paragraph with the two pictures, replacing whatever the section's header held."""
    section.different_first_page_header_footer = False
    hdr = section.header
    hdr.is_linked_to_previous = False
    logo, crest = _add_picture(hdr.part, MEP_LOGO), _add_picture(hdr.part, CTP_CREST)
    logo_top, crest_top = (PLAN_LOGO_TOP, PLAN_CREST_TOP) if plan else (LOGO_TOP, CREST_TOP)
    logo_run = (f'<w:r><w:rPr><w:noProof/><w:lang w:eastAsia="es-CR"/></w:rPr><w:drawing>'
                f'{_anchor(logo, "Imagen 1122872014", 1843032597, LOGO_CX, LOGO_CY, logo_top, "left", True, 251659264, True)}'
                '</w:drawing></w:r>')
    crest_run = _crest_run(crest, crest_top)
    runs = crest_run + logo_run if plan else logo_run + crest_run
    el = hdr._element
    for child in list(el):
        el.remove(child)
    el.append(_xml(f'<w:p {NS}><w:pPr><w:pStyle w:val="Header"/></w:pPr>{runs}</w:p>'))
    return hdr


def _page(section):
    for attr, twips in PAGE.items():
        setattr(section, attr, Twips(twips))


def base_document():
    """A new student document: page, defaults, styles, theme fonts, Word 2013+ layout and the header with both
    logos (the generator then calls set_crest for the school)."""
    doc = Document()
    styles = doc.styles.element
    styles.replace(styles.find(qn("w:docDefaults")), _xml(DOC_DEFAULTS))
    for sid, xml in STYLES.items():
        old = styles.find(f"{qn('w:style')}[@{qn('w:styleId')}='{sid}']")
        if old is not None:
            styles.remove(old)
        styles.append(_xml(xml.replace("<w:style ", f"<w:style {NS} ", 1)))
    settings = doc.settings.element
    compat = settings.find(qn("w:compat"))
    for child in list(compat):
        compat.remove(child)
    for setting in _xml(f"<w:compat {NS}>{COMPAT}</w:compat>"):
        compat.append(setting)
    lang = settings.find(qn("w:themeFontLang"))
    lang.attrib.clear()
    lang.set(qn("w:val"), "es-419")
    theme = doc.part.part_related_by(RT.THEME)
    xml = theme.blob.decode("utf-8")
    for role, face in THEME_FONTS.items():
        xml = re.sub(rf'(<a:{role}Font>\s*<a:latin typeface=")[^"]*', rf"\g<1>{face}", xml)
    theme._blob = xml.encode("utf-8")
    sec = doc.sections[0]
    _page(sec)
    sec._sectPr.find(qn("w:pgSz")).set(qn("w:code"), "1")       # Letter, as Word marks it
    sec._sectPr.find(qn("w:cols")).set(qn("w:space"), "708")
    _header(sec)
    return doc


def set_crest(header, school, crest=None):
    """The school crest at the right margin of a header (creator, 2026-10-16; spec S8): CTP de Pavas keeps the
    bundled crest; another school with a crest image (the teacher's profile) gets that image in the same place,
    fitted inside the same box with its own proportions; without an image the crest is removed and the header
    carries only the MEP and government logos."""
    pr = next((p for p in header._element.iter(qn("wp:docPr")) if p.get("name") == CREST_NAME), None)
    if pr is None or is_ctp_pavas(school):
        return
    anchor = pr.getparent()
    # The bundled crest is dropped from the package when no longer used, so another school's document carries no
    # hidden copy of the CTP de Pavas crest.
    old_rids = {el.get(qn("r:embed")) for el in anchor.iter() if el.get(qn("r:embed"))}
    if not crest:
        drawing = anchor.getparent()
        drawing.getparent().remove(drawing)
        for rid in old_rids:
            header.part.drop_rel(rid)
        return
    rid, image = header.part.get_or_add_image(str(Path(crest).expanduser()))
    blip = anchor.find(".//" + qn("a:blip"))
    blip.set(qn("r:embed"), rid)
    for ext_lst in blip.findall(qn("a:extLst")):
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


def _crest_docpr(header):
    return next((p for p in header._element.iter(qn("wp:docPr")) if p.get("name") == CREST_NAME), None)


def crest_hash(header):
    """sha256 of the crest picture a header holds, or None when it holds none: how the change routine reads back
    which crest a document really carries."""
    import hashlib
    pr = _crest_docpr(header)
    if pr is None:
        return None
    blip = pr.getparent().find(".//" + qn("a:blip"))
    rid = blip.get(qn("r:embed")) if blip is not None else None
    part = header.part.related_parts.get(rid) if rid else None
    return hashlib.sha256(part.blob).hexdigest() if part is not None else None


def bundled_crest_hash():
    import hashlib
    return hashlib.sha256(CTP_CREST.read_bytes()).hexdigest()


def has_logos(header):
    """Whether a header is one of the plugin's (it holds the MEP and government logo)."""
    return any(p.get("name") == "Imagen 1122872014" for p in header._element.iter(qn("wp:docPr")))


def replace_crest(header, school, crest=None):
    """Change the crest of a header the plugin wrote to the one `school` and `crest` say (CTP de Pavas: the bundled
    crest; another school with an image: that image; without an image: none), in the place the header's own layout
    gives it (the landscape plan writes it first and a hair higher). Nothing else of the header changes."""
    logo = next((p for p in header._element.iter(qn("wp:docPr")) if p.get("name") == "Imagen 1122872014"), None)
    if logo is None:
        return False
    plan = int(logo.getparent().find(qn("wp:positionV")).find(qn("wp:posOffset")).text) == PLAN_LOGO_TOP
    pr = _crest_docpr(header)
    if pr is not None:
        anchor = pr.getparent()
        rids = {el.get(qn("r:embed")) for el in anchor.iter() if el.get(qn("r:embed"))}
        run = anchor.getparent().getparent()
        run.getparent().remove(run)
        for rid in rids:
            header.part.drop_rel(rid)
    if not is_ctp_pavas(school) and not crest:
        return True
    rid = _add_picture(header.part, CTP_CREST)
    run = _xml(_crest_run(rid, PLAN_CREST_TOP if plan else CREST_TOP).replace("<w:r>", f"<w:r {NS}>", 1))
    logo_run = logo.getparent().getparent().getparent()
    if plan:
        logo_run.addprevious(run)
    else:
        logo_run.addnext(run)
    set_crest(header, school, crest)
    return True


def apply_header(doc, school, teacher, keep_geometry=False, crest=None):
    """Put the header into a document a generator built itself. By default the page takes the student documents'
    geometry (portrait practices and book). With keep_geometry the document keeps its own page (e.g. the landscape
    teaching plan): both pictures are aligned to the margins, so they follow its width; the top margin grows to at
    least 1.32 in so the body still starts below the logos."""
    if not school or not teacher:
        # way-out: key
        sys.exit("Faltan «colegio» o «docente»: se preguntan al iniciar el trabajo.")
    sec = doc.sections[0]
    if keep_geometry:
        sec.top_margin = max(sec.top_margin, Twips(PAGE["top_margin"]))
        sec.header_distance = Twips(PAGE["header_distance"])
    else:
        _page(sec)
    hdr = _header(sec, plan=keep_geometry)
    set_crest(hdr, school, crest)
    return sec
