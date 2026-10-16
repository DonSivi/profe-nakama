"""Tests for the school crest in the institutional header (encabezado.set_crest, spec S8).

Run: PYTHONPATH=<python components> python3 -m unittest discover -s tests
"""
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "plugins" / "profe-nakama" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from docx import Document  # noqa: E402
from docx.oxml.ns import qn  # noqa: E402
from PIL import Image  # noqa: E402

import encabezado  # noqa: E402

PAVAS = "Colegio Técnico Profesional de Pavas"
OTHER = "Colegio Técnico Profesional de Puriscal"


def crest_anchor(doc):
    for pr in doc.sections[0].header._element.iter(qn("wp:docPr")):
        if pr.get("name") == encabezado.CREST_NAME:
            return pr.getparent()
    return None


def crest_bytes(doc):
    anchor = crest_anchor(doc)
    rid = anchor.find(".//" + qn("a:blip")).get(qn("r:embed"))
    return doc.sections[0].header.part.related_parts[rid].blob


def make_png(width, height):
    path = Path(tempfile.mkdtemp()) / "escudo.png"
    Image.new("RGB", (width, height), (120, 30, 30)).save(path)
    return path


class SetCrest(unittest.TestCase):
    def setUp(self):
        self.doc = Document(str(encabezado.TEMPLATE))
        self.original = crest_bytes(self.doc)
        ext = crest_anchor(self.doc).find(qn("wp:extent"))
        self.box = int(ext.get("cx")), int(ext.get("cy"))

    def test_pavas_keeps_the_bundled_crest_even_with_an_image(self):
        encabezado.set_crest(self.doc.sections[0].header, PAVAS, make_png(200, 100))
        self.assertEqual(crest_bytes(self.doc), self.original)

    def test_other_school_without_image_has_no_crest(self):
        encabezado.set_crest(self.doc.sections[0].header, OTHER, None)
        self.assertIsNone(crest_anchor(self.doc))

    def test_other_school_with_image_uses_it(self):
        png = make_png(200, 100)
        encabezado.set_crest(self.doc.sections[0].header, OTHER, png)
        self.assertEqual(crest_bytes(self.doc), png.read_bytes())

    def test_supplied_image_fits_the_crest_box_keeping_its_shape(self):
        encabezado.set_crest(self.doc.sections[0].header, OTHER, make_png(200, 100))
        anchor = crest_anchor(self.doc)
        ext = anchor.find(qn("wp:extent"))
        cx, cy = int(ext.get("cx")), int(ext.get("cy"))
        self.assertLessEqual(cx, self.box[0])
        self.assertLessEqual(cy, self.box[1])
        self.assertAlmostEqual(cx / cy, 2.0, places=2)
        xfrm_ext = anchor.find(".//" + qn("a:xfrm")).find(qn("a:ext"))
        self.assertEqual((int(xfrm_ext.get("cx")), int(xfrm_ext.get("cy"))), (cx, cy))

    def test_supplied_image_is_not_overridden_by_an_svg_version(self):
        encabezado.set_crest(self.doc.sections[0].header, OTHER, make_png(100, 100))
        blip = crest_anchor(self.doc).find(".//" + qn("a:blip"))
        self.assertIsNone(blip.find(qn("a:extLst")))

    def test_removed_or_replaced_crest_leaves_no_hidden_copy(self):
        for escudo in (None, make_png(100, 100)):
            doc = Document(str(encabezado.TEMPLATE))
            header = doc.sections[0].header
            encabezado.set_crest(header, OTHER, escudo)
            blobs = [rel.target_part.blob for rel in header.part.rels.values() if "image" in rel.reltype]
            self.assertNotIn(self.original, blobs)

    def test_header_on_another_document_keeps_logos_and_unique_parts(self):
        """apply_header on a different document plus the teacher's crest: no two parts share a name, and the
        MEP/government logos keep their own image (independent verifier, blocker B1)."""
        import io, zipfile
        logos = {rel.target_part.blob for rel in Document(str(encabezado.TEMPLATE)).sections[0].header.part.rels.values()
                 if "image" in rel.reltype}
        doc = Document()
        doc.add_paragraph("Texto")
        encabezado.apply_header(doc, OTHER, "Nombre del docente", escudo=make_png(120, 100))
        doc.add_picture(str(make_png(300, 200)))   # a figure in the body, added after the header
        buf = io.BytesIO(); doc.save(buf); buf.seek(0)
        names = zipfile.ZipFile(buf).namelist()
        self.assertEqual(len(names), len(set(names)), "duplicate parts in the package")
        reloaded = Document(buf)
        header_blobs = {rel.target_part.blob for rel in reloaded.sections[0].header.part.rels.values() if "image" in rel.reltype}
        self.assertTrue(header_blobs & (logos - {self.original}), "the MEP/government logos were lost")

    def test_pavas_is_recognized_however_it_is_written(self):
        for name in ("CTP de Pavas", "CTP Pavas", "C.T.P. de Pavas", "Colegio Tecnico Profesional de Pavas",
                     "colegio técnico profesional de pavas", "  Colegio  Técnico Profesional de Pavas "):
            self.assertTrue(encabezado.is_ctp_pavas(name), name)
        for name in ("Colegio Técnico Profesional de Puriscal", "Liceo de Pavas", "CTP de Pavas Sur", ""):
            self.assertFalse(encabezado.is_ctp_pavas(name), name)

    def test_apply_header_passes_the_crest(self):
        doc = Document()
        png = make_png(100, 120)
        encabezado.apply_header(doc, OTHER, "Nombre del docente", escudo=png)
        self.assertEqual(crest_bytes(doc), png.read_bytes())


if __name__ == "__main__":
    unittest.main()
