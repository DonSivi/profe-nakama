"""Tests for scripts/header.py: page setup and header built in code, with no Word template (creator, 2026-10-17).

Run: PROFE_NAKAMA_NO_REPORTS=1 <the plugin's Python> -m unittest discover -s tests
"""
import sys
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent.parent / "plugins" / "profe-nakama"
sys.path.insert(0, str(PLUGIN / "scripts"))

from docx import Document  # noqa: E402
from docx.oxml.ns import qn  # noqa: E402
from docx.shared import Inches, Twips  # noqa: E402

import header  # noqa: E402

PAVAS = "CTP de Pavas"


def anchors(doc):
    """{picture name: (horizontal alignment, vertical offset in EMU, image bytes)} of the first header."""
    hdr = doc.sections[0].header
    out = {}
    for anchor in hdr._element.iter(qn("wp:anchor")):
        name = anchor.find(qn("wp:docPr")).get("name")
        side = anchor.find(qn("wp:positionH")).find(qn("wp:align")).text
        top = int(anchor.find(qn("wp:positionV")).find(qn("wp:posOffset")).text)
        rid = anchor.find(".//" + qn("a:blip")).get(qn("r:embed"))
        out[name] = (side, top, hdr.part.related_parts[rid].blob)
    return out


class NoTemplates(unittest.TestCase):
    def test_the_plugin_ships_no_word_or_powerpoint_file(self):
        office = [p for p in PLUGIN.rglob("*") if p.suffix.lower() in {".docx", ".dotx", ".pptx", ".potx", ".xlsx"}]
        self.assertEqual(office, [])


class BaseDocument(unittest.TestCase):
    def setUp(self):
        self.doc = header.base_document()

    def test_page_is_letter_with_the_written_margins(self):
        sec = self.doc.sections[0]
        self.assertEqual((sec.page_width, sec.page_height), (Inches(8.5), Inches(11)))
        inches = {k: round(getattr(sec, k) / 914400, 2) for k in ("top_margin", "bottom_margin", "left_margin",
                                                                  "right_margin", "header_distance")}
        self.assertEqual(inches, {"top_margin": 1.32, "bottom_margin": 0.69, "left_margin": 0.79,
                                  "right_margin": 0.79, "header_distance": 0.49})

    def test_defaults_are_spanish_word_2013_with_arial_body_text(self):
        styles = self.doc.styles.element
        lang = styles.find(".//" + qn("w:rPrDefault") + "//" + qn("w:lang"))
        spacing = styles.find(".//" + qn("w:pPrDefault") + "//" + qn("w:spacing"))
        self.assertEqual(lang.get(qn("w:val")), "es-419")
        self.assertEqual((spacing.get(qn("w:line")), spacing.get(qn("w:after"))), ("259", "160"))
        mode = next(s for s in self.doc.settings.element.iter(qn("w:compatSetting"))
                    if s.get(qn("w:name")) == "compatibilityMode")
        self.assertEqual(mode.get(qn("w:val")), "15")
        normal = self.doc.styles["Normal"]
        self.assertEqual((normal.font.name, normal.font.size.pt), ("Arial", 12))
        grid = self.doc.styles["Table Grid"]
        self.assertEqual(grid.paragraph_format.line_spacing, 1.0)

    def test_header_holds_the_two_logos_at_the_margins(self):
        pics = anchors(self.doc)
        self.assertEqual(pics["Imagen 1122872014"], ("left", 308849, header.MEP_LOGO.read_bytes()))
        self.assertEqual(pics[header.CREST_NAME], ("right", -106971, header.CTP_CREST.read_bytes()))
        self.assertEqual(self.doc.sections[0].header.paragraphs[0].text, "")      # no text box, no text

    def test_the_document_saves_and_opens_again(self):
        import io
        buf = io.BytesIO()
        self.doc.save(buf)
        buf.seek(0)
        self.assertEqual(len(anchors(Document(buf))), 2)


class PlanHeader(unittest.TestCase):
    def test_the_landscape_plan_keeps_its_page_and_the_arrangement_set_in_word(self):
        doc = Document()
        sec = doc.sections[0]
        sec.page_width, sec.page_height = Inches(11), Inches(8.5)
        header.apply_header(doc, PAVAS, "Nombre del docente", keep_geometry=True)
        self.assertEqual(sec.page_width, Inches(11))
        self.assertEqual(sec.top_margin, Twips(1900))          # 1.32 in, so the tables start below the logos
        pics = anchors(doc)
        self.assertEqual(pics["Imagen 1122872014"][:2], ("left", 308610))
        self.assertEqual(pics[header.CREST_NAME][:2], ("right", -106256))


if __name__ == "__main__":
    unittest.main()
