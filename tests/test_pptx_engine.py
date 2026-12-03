"""Tests for scripts/pptx_engine.py: the generic slide engine with a per-job design (spec S12).

Run: PYTHONPATH=<python components> python3 -m unittest discover -s tests
"""
import os
os.environ["PROFE_NAKAMA_NO_REPORTS"] = "1"   # no test ever reaches the creator's form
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

    def test_content_paragraphs_take_the_design_content_size(self):
        m.use_design(content_size=20)
        try:
            self.assertEqual(m.body("Texto")["runs"][0][1], 20)
        finally:
            m.use_design(content_size=22)

    def test_background_uses_the_design(self):
        deck = m.Deck()
        xml = deck.prs.slide_master._element.xml
        self.assertIn('val="F4F6FA"', xml)


class Motion(unittest.TestCase):
    def setUp(self):
        Design.setUp(self)

    def build(self, kind):
        deck = m.Deck()
        sl = m.Sl(deck, {"key": "prueba", "tipo": "contenido", "ra": 1, "recursos": []}, 1)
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
        sl = m.Sl(deck, {"key": "prueba", "tipo": "contenido", "ra": 1, "recursos": []}, 1)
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
        sl = m.Sl(deck, dict(key="prueba", tipo="contenido", **{"ra": 1, **spec}), 1)
        sl.title("Título")
        sl.finalize(auto=1)
        return sl.s

    def test_declared_resources_are_recorded_for_the_checks(self):
        slide = self.finalize({"recursos": ["Tarjetas:invertida", "imagen"]})
        self.assertEqual(m.chk.slide_resources(slide), ["ra:1", "tarjetas:invertida", "imagen"])

    def test_a_content_slide_without_its_learning_outcome_stops_the_build(self):
        with self.assertRaisesRegex(ValueError, "falta «ra»"):
            self.finalize({"ra": None, "recursos": []})

    def test_a_content_slide_without_resources_stops_the_build(self):
        with self.assertRaisesRegex(ValueError, "falta «recursos»"):
            self.finalize({})

    def test_cards_without_their_design_stop_the_build(self):
        with self.assertRaisesRegex(ValueError, "tarjetas sin diseño"):
            self.finalize({"recursos": ["tarjetas"]})


class Backgrounds(unittest.TestCase):
    """The base background every slide shares: solid, gradient, noise, blur or the design's own image (S4)."""

    def setUp(self):
        Design.setUp(self)
        self.dir = Path(tempfile.mkdtemp())

    def tearDown(self):
        m.use_design(background="F4F6FA", inverted=None)

    def deck(self, background, slides=2):
        m.use_design(background=background)
        deck = m.Deck()
        for _ in range(slides):
            deck.new_slide()
        out = self.dir / "d.pptx"
        deck.prs.save(out)
        return out

    def first_slide(self, path):
        from pptx import Presentation
        return Presentation(path).slides[0]

    def media(self, path):
        return [n for n in zipfile.ZipFile(path).namelist() if n.startswith("ppt/media/")]

    def test_noise_is_drawn_over_the_base_colour_and_embedded_once(self):
        out = self.deck(("n", "203040", 0.08))
        self.assertEqual(len(self.media(out)), 1)
        img = m.chk.preview.render_slide(self.first_slide(out), scale=0.5, ss=1).convert("L")
        from PIL import ImageStat
        stat = ImageStat.Stat(img)
        self.assertGreater(stat.stddev[0], 3)                          # grain, not a flat colour
        self.assertLess(abs(stat.mean[0] - 45), 8)                     # around the base (luma of 203040)

    def test_noise_can_sit_on_a_gradient(self):
        out = self.deck(("n", ("l", 0, [(0, "000000", 1), (100, "FFFFFF", 1)]), 0.05))
        img = m.chk.preview.render_slide(self.first_slide(out), scale=0.5, ss=1).convert("L")
        self.assertLess(img.getpixel((20, 180)), 60)
        self.assertGreater(img.getpixel((620, 180)), 190)

    def test_blur_spreads_soft_colour_blobs_over_the_base(self):
        out = self.deck(("d", "FFFFFF", [(320, 360, 260, "0A84FF", 1.0)], 120))
        bg = lambda x, y: m.chk.preview.bg_color_at(self.first_slide(out), x, y)
        near, far = bg(320, 360), bg(1240, 40)
        self.assertGreater(near[2] - near[0], 60)                      # blue where the blob sits
        self.assertGreater(min(far), 240)                              # the base far from it

    def grain(self, img, box):
        from PIL import ImageStat
        return ImageStat.Stat(img.crop(box)).stddev[0]

    def test_noise_can_cover_only_part_of_the_slide(self):
        out = self.deck(("n", "F4F1EA", 0.08, ("l", 0, [(0, 0), (40, 0), (100, 1)])))     # clean left, grainy right
        img = m.chk.preview.render_slide(self.first_slide(out), scale=0.5, ss=1).convert("L")
        self.assertLess(self.grain(img, (10, 100, 150, 250)), 1.5)
        self.assertGreater(self.grain(img, (490, 100, 630, 250)), 3)

    def test_noise_mixes_over_a_blur(self):
        blur = ("d", "FFFFFF", [(320, 360, 260, "0A84FF", 1.0)], 120)
        clean = m.chk.preview.render_slide(self.first_slide(self.deck(blur)), scale=0.5, ss=1).convert("L")
        out = self.deck(("n", blur, 0.06))
        near = m.chk.preview.bg_color_at(self.first_slide(out), 320, 360)
        self.assertGreater(near[2] - near[0], 60)
        img = m.chk.preview.render_slide(self.first_slide(out), scale=0.5, ss=1).convert("L")
        self.assertGreater(self.grain(img, (500, 20, 630, 120)), self.grain(clean, (500, 20, 630, 120)) + 1.5)

    def test_the_design_can_bring_its_own_background_image(self):
        from PIL import Image
        Image.new("RGB", (1920, 1080), (200, 30, 60)).save(self.dir / "fondo.png")
        out = self.deck(("i", self.dir / "fondo.png"))
        got = m.chk.preview.bg_color_at(self.first_slide(out), 600, 300)
        self.assertLessEqual(max(abs(a - b) for a, b in zip(got, (200, 30, 60))), 2)    # JPEG-encoded


class Inverted(unittest.TestCase):
    """The inverted background, the only one that breaks the base, with its own text colours (S3)."""

    def setUp(self):
        Design.setUp(self)
        m.use_design(inverted=dict(background="101820", ink="F4F6FA", soft_ink="DDE3EE"))

    def tearDown(self):
        m.use_design(inverted=None)

    def build(self, **extra):
        deck = m.Deck()
        sl = m.Sl(deck, dict(key="prueba", tipo="contenido", ra=2, recursos=["tabla"], **extra), 1)
        seen = (m.D.ink, m.D.soft_ink)
        sl.title("Título")
        sl.finalize(auto=1)
        return sl.s, seen

    def test_an_inverted_slide_takes_the_inverted_background_and_text_colours(self):
        slide, seen = self.build(fondo="invertido")
        self.assertEqual(seen, ("F4F6FA", "DDE3EE"))
        bg = slide._element.find(m.qn("p:cSld")).find(m.qn("p:bg"))
        self.assertIn('val="101820"', m.etree.tostring(bg).decode())
        self.assertEqual(m.chk.slide_resources(slide), ["ra:2", "fondo:invertido", "tabla"])

    def test_the_design_tokens_come_back_after_the_inverted_slide(self):
        self.build(fondo="invertido")
        self.assertEqual((m.D.ink, m.D.soft_ink, m.D.background), ("101820", "2A2F3A", "F4F6FA"))

    def test_a_normal_slide_keeps_the_base(self):
        slide, seen = self.build()
        self.assertEqual(seen, ("101820", "2A2F3A"))
        self.assertEqual(m.chk.slide_resources(slide), ["ra:2", "tabla"])

    def test_inverting_without_the_inverted_design_stops_the_build(self):
        m.use_design(inverted=None)
        with self.assertRaisesRegex(ValueError, "fondo invertido"):
            self.build(fondo="invertido")

    def test_the_inverted_design_only_takes_design_fields(self):
        with self.assertRaises(ValueError):
            m.use_design(inverted=dict(background="000000", tinta_rara="FFFFFF"))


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


class MovingBackgrounds(unittest.TestCase):
    """Backgrounds that move with the kind of slide (creator, 2026-12-02: «no me gusta que siempre sale la mancha en el
    mismo sitio, deberia moverse dependiendo del tipo de diapositiva … que sea más dinámico, no todo igual») and a
    blurred stain with a shape of its own («la mancha debe verse radial, o deforme, o con formas libres extrañas»)."""

    def setUp(self):
        Design.setUp(self)
        self.addCleanup(m.use_design, backgrounds={}, inverted=None)

    def colour(self, slide):
        bg = slide._element.find(m.qn("p:cSld")).find(m.qn("p:bg"))
        return bg.find(".//" + m.qn("a:srgbClr")).get("val")

    def slides(self, kinds, **extra):
        deck = m.Deck()
        out = []
        for n, kind in enumerate(kinds, 1):
            spec = dict(key=f"s{n}", tipo=kind, clics=0, **extra)
            if kind == "contenido":
                spec.update(ra=1, recursos=["texto"])
            sl = m.Sl(deck, spec, n)
            sl.title("Título")
            sl.finalize(auto="todo" if kind != "contenido" else 1)
            out.append(sl.s)
        return out

    def test_each_kind_of_slide_takes_its_own_background_and_content_slides_take_turns(self):
        m.use_design(backgrounds={"portada": "111111", "contenido": ["222222", "333333"], "despedida": "444444"})
        made = self.slides(["portada", "contenido", "contenido", "contenido", "seccion", "despedida"])
        self.assertEqual([self.colour(s) for s in made], ["111111", "222222", "333333", "222222", "F4F6FA", "444444"])
        self.assertEqual(m.D.background, "F4F6FA")       # the base comes back after every slide

    def test_inverted_slides_take_turns_among_their_own_backgrounds(self):
        m.use_design(inverted=dict(background="101820", ink="F4F6FA", backgrounds={"contenido": ["202020", "303030"]}))
        made = self.slides(["contenido", "contenido"], fondo="invertido")
        self.assertEqual([self.colour(s) for s in made], ["202020", "303030"])

    def test_an_inverted_slide_without_backgrounds_of_its_own_keeps_the_inverted_one(self):
        m.use_design(backgrounds={"contenido": ["222222"]}, inverted=dict(background="101820", ink="F4F6FA"))
        made = self.slides(["contenido"], fondo="invertido") + self.slides(["contenido"])
        self.assertEqual([self.colour(s) for s in made], ["101820", "222222"])

    def test_ebgs_way_out(self):
        with self.assertRaisesRegex(ValueError, "tipo de diapositiva"):
            m.use_design(backgrounds={"intermedia": "111111"})
        with self.assertRaisesRegex(ValueError, "lista vacía"):
            m.use_design(backgrounds={"contenido": []})
        m.use_design(backgrounds={"contenido": ["111111"]})
        self.assertEqual(self.colour(self.slides(["contenido"])[0]), "111111")
        # cover, section and closing keep one fixed design each; only content slides take turns (creator, L75)
        for kind in ("portada", "seccion", "despedida"):
            with self.subTest(kind=kind):
                with self.assertRaisesRegex(ValueError, "solo las de contenido"):
                    m.use_design(backgrounds={kind: ["111111", "222222"]})
                with self.assertRaisesRegex(ValueError, "solo las de contenido"):
                    m.use_design(inverted=dict(background="101820", backgrounds={kind: ["111111"]}))
        m.use_design(backgrounds={"portada": "111111", "seccion": "222222", "despedida": "333333"})
        self.assertEqual([self.colour(s) for s in self.slides(["portada", "seccion", "seccion", "despedida"])],
                         ["111111", "222222", "222222", "333333"])

    def test_ebg_way_out_a_background_is_checked_when_the_design_is_set(self):
        for bad, words in ((("x", 1), "fondo desconocido"), (["l", 90, [(0, "FFFFFF", 1)]], "solo va cuando los fondos se turnan"),
                           (("f", "FFFFFF", [(640, 360, 100, "FF0000", 0.2, 6, None)]), "número"),
                           (("f", "FFFFFF", [(640, 360, 100, "FF0000", 2.0, 6, 1)]), "opacidad")):
            with self.subTest(bad=bad):
                with self.assertRaisesRegex(ValueError, words):
                    m.use_design(backgrounds={"seccion": bad})
        with self.assertRaisesRegex(ValueError, "fondo desconocido"):
            m.use_design(inverted=dict(background="101820", backgrounds={"contenido": [("x", 1)]}))
        m.use_design(backgrounds={"seccion": ("f", "FFFFFF", [(640, 360, 100, "FF0000", 0.2, 6, 1)])})
        self.assertEqual(m.D.backgrounds["seccion"][0], "f")

    def test_a_free_form_stain_has_a_shape_of_its_own(self):
        import math
        arr = m._layer_array(("f", "FFFFFF", [(640, 360, 220, "FF0000", 1.0, 6, 3)]), 1280, 720)
        reach = []
        for k in range(16):                              # how far the stain reaches along 16 directions
            a = 2 * math.pi * k / 16
            r = 0
            while r < 400 and arr[int(360 + r * math.sin(a)), int(640 + r * math.cos(a))][1] < 128:
                r += 1
            reach.append(r)
        self.assertGreater(min(reach), 60)
        self.assertGreater(max(reach) / min(reach), 1.25, reach)    # not a circle: an irregular edge
        self.assertGreater(arr[360, 640][1], -1)
        self.assertEqual(tuple(arr[5, 5].astype(int)), (255, 255, 255))
        m.use_design(backgrounds={"contenido": ("f", "FFFFFF", [(640, 360, 220, "FF0000", 0.2, 6, 3)])})
        bg = self.slides(["contenido"])[0]._element.find(m.qn("p:cSld")).find(m.qn("p:bg"))
        self.assertIsNotNone(bg.find(".//" + m.qn("a:blip")))       # a slide on a stain draws it as its picture


class PictureSlot(unittest.TestCase):
    """creator, 2026-11-03/04: a frame left for a missing image is a default image «con las animaciones y orden
    establecido», in the frame's shape, changed with «Cambiar imagen › Desde un archivo»; «"papel" para diapositivas
    oscuras, y "tinta" para diapositivas claras»."""

    def setUp(self):
        Design.setUp(self)
        m.D.images = Path(tempfile.mkdtemp())   # no image files: every photo is a pending frame

    def build(self, background):
        from pptx import Presentation
        m.use_design(background=background)
        deck = m.Deck()
        sl = m.Sl(deck, {"key": "prueba", "tipo": "contenido", "ra": 1, "recursos": ["imagen"]}, 1)
        sl.title("Una diapositiva con foto")
        a, _ = m.text(sl.sh, 72, 200, 500, [m.body("Primer bloque")], name="Bloque A")
        frame = m.photo(sl, sl.sh, "oficina", 700, 160, 400, 480)
        sl.click(a)
        sl.click(frame)
        sl.finalize(auto=1)
        out = Path(tempfile.mkdtemp()) / "d.pptx"
        deck.prs.save(out)
        slide = Presentation(out).slides[0]
        pic = next(s for s in slide.shapes if s.name.startswith(m.PENDING))
        return out, pic

    def test_a_missing_image_is_a_default_picture_with_its_animation_and_shape(self):
        import io
        from PIL import Image
        out, pic = self.build("FBF7F2")
        self.assertEqual(pic.shape_type, 13)                                      # a picture: «Cambiar imagen»
        xml = zipfile.ZipFile(out).read("ppt/slides/slide1.xml").decode()
        clicks = xml.split('nodeType="clickEffect"')
        self.assertTrue(any(f'spid="{pic.shape_id}"' in c for c in clicks[1:]))   # its own step, after the text
        self.assertEqual(pic._element.spPr.find(m.qn("a:prstGeom")).get("prst"), "roundRect")
        im = Image.open(io.BytesIO(pic.image.blob)).convert("RGB")
        self.assertLess(sum(im.getpixel((2, 2))), 3 * 60)                         # «Tinta» on a light slide
        self.assertAlmostEqual(im.width / im.height, 400 / 480, places=2)         # drawn for its own frame

    def test_on_a_dark_slide_the_default_picture_is_light(self):
        import io
        from PIL import Image
        _, pic = self.build("141414")
        im = Image.open(io.BytesIO(pic.image.blob)).convert("RGB")
        self.assertGreater(sum(im.getpixel((2, 2))), 3 * 200)                    # «Papel» on a dark slide

class Timeline(unittest.TestCase):
    """The deck's timeline (nami slide-design.md: «A timeline requires temporal progression»): events with «fecha» and
    «etiqueta» in order on a horizontal rail, built by the engine and passing the deck checks."""

    EVENTS = [{"fecha": "1969", "etiqueta": "Primera red entre universidades"},
              {"fecha": "1991", "etiqueta": "Nace la web"},
              {"fecha": "2007", "etiqueta": "Llega el teléfono inteligente"}]

    def setUp(self):
        Design.setUp(self)
        self.deck = m.Deck()
        self.s = self.deck.new_slide()

    def saved(self):
        from pptx import Presentation
        out = Path(tempfile.mkdtemp()) / "t.pptx"
        self.deck.prs.save(str(out))
        return Presentation(str(out))

    def test_a_timeline_is_built_in_order_fits_and_passes_the_deck_checks(self):
        stages = m.timeline(self.s.shapes, self.EVENTS)
        self.assertEqual(len(stages), 3)
        prs = self.saved()
        shapes = list(prs.slides[0].shapes)
        names = [sh.name for sh in shapes]
        dots = [sh for sh in shapes if sh.name.startswith("Hito")]
        dates = [sh.text_frame.text for sh in shapes if sh.name.startswith("Fecha")]
        labels = [sh.text_frame.text for sh in shapes if sh.name.startswith("Evento")]
        self.assertEqual(dates, ["1969", "1991", "2007"])
        self.assertEqual([" ".join(t.split()) for t in labels], [e["etiqueta"] for e in self.EVENTS])
        self.assertEqual(len({t.count("\n") for t in labels}), 1)     # every label on as many lines as the longest
        self.assertEqual([d.left for d in dots], sorted(d.left for d in dots))                # left to right, in time
        self.assertEqual(len({d.top for d in dots}), 1)                                      # one horizontal rail
        rail = [k for k, n in enumerate(names) if n.startswith("~Riel")]
        self.assertEqual(len(rail), 3)
        self.assertLess(max(rail), min(names.index(d.name) for d in dots))                   # the rail behind the dots
        for k, (seg, dot, date, label) in enumerate(stages):                                 # each stage brings its segment
            self.assertAlmostEqual(seg.end_x, dot.left + dot.width // 2, delta=2)
            self.assertLess(date.top + date.height, dot.top)
            self.assertGreater(label.top, dot.top + dot.height)
        W, H = prs.slide_width, prs.slide_height
        self.assertTrue(all(0 <= sh.left and sh.left + sh.width <= W and 0 <= sh.top and sh.top + sh.height <= H
                            for sh in shapes))
        for check in (m.chk.check_fit, m.chk.check_overlap, m.chk.check_arrows_over_text):
            self.assertEqual(check(prs), [], check.__name__)

    def test_etimeline_way_out(self):
        for bad in ([self.EVENTS[0]], [{"fecha": "1969"}, {"fecha": "1991", "etiqueta": "Nace la web"}]):
            with self.assertRaises(ValueError) as e:
                m.timeline(self.s.shapes, bad)
            self.assertIn("«fecha» y «etiqueta»", str(e.exception))
        crowded = [{"fecha": str(1900 + 10 * k), "etiqueta": "Un acontecimiento importante de la historia del país"}
                   for k in range(9)]
        with self.assertRaises(ValueError) as e:
            m.timeline(self.s.shapes, crowded)
        fit = int(__import__("re").search(r"entran (\d+) eventos", str(e.exception)).group(1))
        self.assertLess(fit, 9)
        stages = m.timeline(self.deck.new_slide().shapes, crowded[:fit])   # the way out: that many events
        self.assertEqual(len(stages), fit)
        with self.assertRaises(ValueError) as e:
            m.timeline(self.deck.new_slide().shapes, self.EVENTS, y=640)
        self.assertIn("de alto", str(e.exception))
        m.timeline(self.deck.new_slide().shapes, self.EVENTS, y=400)       # the way out: higher on the slide


class ContentMark(unittest.TestCase):
    """creator, 2026-11-24: an exam picture comes from the deck only when it teaches the subject («nunca se usará una
    imagen de una diapositiva que es meramente decorativa»): nami marks it with content=True, decorative never."""

    def setUp(self):
        Design.setUp(self)
        from PIL import Image
        m.D.images = Path(tempfile.mkdtemp())
        for key in ("placa", "adorno"):
            Image.new("RGB", (800, 500), (90, 120, 160)).save(m.D.images / f"{key}.jpg")

    def test_only_a_picture_marked_as_content_carries_the_mark_in_the_saved_deck(self):
        from pptx import Presentation
        deck = m.Deck()
        sl = m.Sl(deck, {"key": "prueba", "tipo": "contenido", "ra": 1, "recursos": ["imagen"]}, 1)
        sl.title("Las partes de la tarjeta madre")
        m.photo(sl, sl.sh, "placa", 72, 160, 500, 400, content=True)
        m.photo(sl, sl.sh, "adorno", 700, 160, 400, 400)
        out = Path(tempfile.mkdtemp()) / "d.pptx"
        deck.prs.save(out)
        pics = {}
        def walk(shapes):
            for sh in shapes:
                if sh.shape_type == 6:
                    walk(sh.shapes)
                elif sh.shape_type == 13:
                    pics[sh.name] = sh._element.nvPicPr.cNvPr.get("title")
        walk(Presentation(out).slides[0].shapes)
        self.assertEqual(pics, {"Imagen: placa": m.CONTENT_MARK, "Imagen: adorno": None})

    def test_a_pending_frame_planned_as_content_keeps_the_mark_for_the_teachers_image(self):
        from pptx import Presentation
        m.D.images = Path(tempfile.mkdtemp())   # no image files: pending frames
        deck = m.Deck()
        sl = m.Sl(deck, {"key": "prueba", "tipo": "contenido", "ra": 1, "recursos": ["imagen"]}, 1)
        sl.title("Los órganos del cuerpo")
        m.photo(sl, sl.sh, "organos", 72, 160, 500, 400, content=True)
        m.photo(sl, sl.sh, "adorno", 700, 160, 400, 400)
        out = Path(tempfile.mkdtemp()) / "d.pptx"
        deck.prs.save(out)
        marks = [el.get("title") for el in Presentation(out).slides[0]._element.iter(m.qn("p:cNvPr"))
                 if el.getparent().tag == m.qn("p:nvPicPr")]
        self.assertEqual(sorted(marks, key=str), [m.CONTENT_MARK, None])


if __name__ == "__main__":
    unittest.main()
