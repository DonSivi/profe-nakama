"""Tests for scripts/pptx_engine.py: the generic slide engine with a per-job design (spec S12).

Run: PYTHONPATH=<python components> python3 -m unittest discover -s tests
"""
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "plugins" / "profe-nakama" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import pptx_engine as m  # noqa: E402

FONTS = Path("/System/Library/Fonts/Supplemental")   # Arial ships with macOS; any job font folder works the same


class Design(unittest.TestCase):
    def setUp(self):
        m.use_design(fonts_dir=FONTS, title_font="Arial", title_bold_font="Arial", body_font="Arial", body_bold_font="Arial",
                      ink="101820", soft_ink="2A2F3A", accent="0A84FF", background="F4F6FA")

    def test_unknown_design_field_is_refused(self):
        with self.assertRaises(ValueError):
            m.use_design(color_raro="FFFFFF")

    def test_runs_take_the_design_defaults(self):
        self.assertEqual(m.R("Hola", 20), ("Hola", 20, "Arial", False, "2A2F3A"))

    def test_background_uses_the_design(self):
        deck = m.Deck()
        xml = deck.prs.slide_master._element.xml
        self.assertIn('val="F4F6FA"', xml)


class Motion(unittest.TestCase):
    def setUp(self):
        Design.setUp(self)

    def build(self, kind):
        deck = m.Deck()
        sl = m.Sl(deck, {"key": "prueba", "tipo": "contenido", "recursos": []}, 1)
        sl.title("Una diapositiva de prueba")
        a, _ = m.text(sl.sh, 72, 200, 500, [m.body("Primer bloque")], name="Bloque A")
        b, _ = m.text(sl.sh, 72, 300, 500, [m.body("Segundo bloque")], name="Bloque B")
        sl.click(a)
        sl.click(b, kind=kind)
        sl.finalize(auto=1)
        out = Path(tempfile.mkdtemp()) / "d.pptx"
        deck.prs.save(out)
        return zipfile.ZipFile(out).read("ppt/slides/slide1.xml").decode()

    def test_explicit_effect_is_used(self):
        self.assertIn('presetID="53"', self.build("zoom"))     # zoom

    def test_default_effect_is_fade_for_plain_names(self):
        xml = self.build(None)
        self.assertIn('presetID="10"', xml)
        self.assertNotIn('presetID="53"', xml)

    def test_every_element_enters_on_its_own(self):
        xml = self.build(None)
        self.assertNotIn('nodeType="withEffect"', xml)
        self.assertIn('nodeType="clickEffect"', xml)

    def test_a_shape_not_listed_is_still_animated(self):
        deck = m.Deck()
        sl = m.Sl(deck, {"key": "prueba", "tipo": "contenido", "recursos": []}, 1)
        sl.title("Título")
        a, _ = m.text(sl.sh, 72, 200, 500, [m.body("Listado")], name="Bloque A")
        extra, _ = m.text(sl.sh, 72, 320, 500, [m.body("Sin listar")], name="Bloque extra")
        sl.click(a)
        sl.finalize(auto=1)
        out = Path(tempfile.mkdtemp()) / "d.pptx"
        deck.prs.save(out)
        xml = zipfile.ZipFile(out).read("ppt/slides/slide1.xml").decode()
        self.assertIn(f'spid="{extra.shape_id}"', xml)

class Resources(unittest.TestCase):
    def setUp(self):
        Design.setUp(self)

    def finalize(self, spec):
        deck = m.Deck()
        sl = m.Sl(deck, dict(key="prueba", tipo="contenido", **spec), 1)
        sl.title("Título")
        sl.finalize(auto=1)
        return sl.s

    def test_declared_resources_are_recorded_for_the_checks(self):
        slide = self.finalize({"recursos": ["Tarjetas:invertida", "imagen"]})
        self.assertEqual(m.chk.slide_resources(slide), ["tarjetas:invertida", "imagen"])

    def test_a_content_slide_without_resources_stops_the_build(self):
        with self.assertRaisesRegex(ValueError, "falta «recursos»"):
            self.finalize({})

    def test_cards_without_their_design_stop_the_build(self):
        with self.assertRaisesRegex(ValueError, "tarjetas sin diseño"):
            self.finalize({"recursos": ["tarjetas"]})


if __name__ == "__main__":
    unittest.main()
