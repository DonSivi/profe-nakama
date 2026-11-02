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


@unittest.skipUnless((FONTS / "Arial.ttf").exists(), "measured with the macOS Arial files")
class Centring(unittest.TestCase):
    """Centring done at build time, on the visible letters: the deck checks find nothing to fix (plan, stage 3)."""

    def setUp(self):
        Design.setUp(self)
        self.deck = m.Deck()
        self.s = self.deck.new_slide()

    def ink_centre(self, tb):
        ink = m.chk.preview.visible_text_bbox(m.chk.preview.layout(tb._element.find(m.qn("p:txBody")),
                                                                     tb.width / m.PX, tb.height / m.PX))
        return tb.left / m.PX + (ink[0] + ink[2]) / 2, tb.top / m.PX + (ink[1] + ink[3]) / 2

    def test_a_number_is_centred_in_its_circle_at_any_size(self):
        for n, d, size in [(1, 40, 18), (7, 56, 28), (24, 120, 60)]:
            _disc, nb = m.numbered_disc(self.s.shapes, 300, 300, n, d, size, "0A84FF", "FFFFFF")
            x, y = self.ink_centre(nb)
            self.assertLess(abs(x - 300), 1, (n, d))
            self.assertLess(abs(y - 300), 1, (n, d))
        self.assertEqual(m.chk.check_number_centering(self.deck.prs), [])

    def test_a_label_is_centred_in_its_chip(self):
        m.box(self.s.shapes, 100, 500, 180, 40, "round", fill="0A84FF", name="Chip")
        tb, _ = m.text(self.s.shapes, 100, 500, 180, [m.body("Creatividad", 16, align="c")], h=40, name="Texto del chip")
        x, y = self.ink_centre(m.center_ink(tb))
        self.assertLess(abs(x - 190), 1)
        self.assertLess(abs(y - 520), 1)

    def test_a_marker_sits_on_the_first_line_capitals(self):
        tb, _ = m.text(self.s.shapes, 160, 200, 400, [m.body("Ahorrar energía en el local y en la producción", 20)],
                       anchor="t", name="Texto")
        dot = m.box(self.s.shapes, 120, 200, 24, 24, "ellipse", fill="0A84FF", name="Viñeta")
        self.assertTrue(m.chk.check_marker_alignment(self.deck.prs))   # placed by eye: off its line
        m.align_marker(dot, tb)
        self.assertEqual(m.chk.check_marker_alignment(self.deck.prs), [])


if __name__ == "__main__":
    unittest.main()
