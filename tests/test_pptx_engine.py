"""Tests for scripts/pptx_engine.py: the generic slide engine with a per-job design (spec S12).

Run: PROFE_NAKAMA_NO_REPORTS=1 <the plugin's Python> -m unittest discover -s tests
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

class BuildPlan(unittest.TestCase):
    """Grupo 4 4b (creator, 2026-12-05, approved list points 1, 2, 7 and 8; notas 14, 48, 52 and 57): the storyboard's
    «pasos» say what enters, in which order and how (auto, clic, tras); the engine builds from them."""

    def setUp(self):
        Design.setUp(self)

    def slide(self, n=3, unlisted_after=None):
        deck = m.Deck()
        sl = m.Sl(deck, {"key": "prueba", "tipo": "contenido", "ra": 1, "recursos": []}, 1)
        sl.title("Título")
        blocks = []
        for k in range(n):   # built in reading order; the unlisted text right after its block
            blocks.append(m.text(sl.sh, 72, 160 + 90 * k, 500, [m.body(f"Bloque {k} con texto")], name=f"Bloque {k}")[0])
            sl.click(blocks[-1])
            if unlisted_after == k:
                m.text(sl.sh, 700, 160 + 90 * k, 400, [m.body("Texto que nadie listó")], name="Suelto")
        return sl, blocks

    def test_the_plan_sets_each_step_trigger(self):
        sl, (a, b, c) = self.slide()
        sl.finalize(m.plan_of({"key": "prueba", "tipo": "contenido", "pasos": ["auto", "clic", "tras"]}, sl.steps))
        groups = m.chk._groups(sl.s)
        self.assertEqual([g[0] for g in groups], ["auto", "click"])
        self.assertEqual([e[0] for e in groups[0][1]][-1], str(a.shape_id))
        self.assertEqual([e[0] for e in groups[1][1]], [str(b.shape_id), str(c.shape_id)])
        self.assertEqual(m.chk.step_mark(c), "tras")
        self.assertEqual(m.chk.check_build_plan(Holder(sl.s)), [])

    def test_a_dependent_step_after_the_first_enters_with_the_opening(self):
        sl, (a, b, c) = self.slide()
        sl.finalize(m.plan_of({"key": "prueba", "tipo": "contenido", "pasos": ["auto", "tras", "clic"]}, sl.steps))
        groups = m.chk._groups(sl.s)
        self.assertEqual([e[0] for e in groups[0][1]][-2:], [str(a.shape_id), str(b.shape_id)])
        self.assertEqual([e[0] for e in groups[1][1]], [str(c.shape_id)])

    def test_a_wrong_plan_stops_the_build(self):
        sl, _ = self.slide()
        spec = {"key": "prueba", "tipo": "contenido"}
        for pasos, why in ((None, "falta «pasos»"), (["auto", "clic"], "3 pasos construidos, el plan tiene 2"),
                           (["clic", "clic", "clic"], "el primer paso entra solo"),
                           (["auto", "auto", "clic"], "solo el primer paso es «auto»"),
                           (["auto", "clic", "luego"], "«luego»")):
            with self.subTest(pasos=pasos):
                with self.assertRaisesRegex(ValueError, why):
                    m.plan_of(dict(spec, **({} if pasos is None else {"pasos": pasos})), sl.steps)
        self.assertEqual(m.plan_of({"key": "p", "tipo": "portada"}, sl.steps), "todo")

    def test_text_nobody_listed_never_rides_in_a_click(self):
        # nota 14: the paragraph entered with the first click, with an arrow and «Definir»
        sl, _ = self.slide(unlisted_after=1)
        with self.assertRaisesRegex(ValueError, "«Suelto»: texto sin paso"):
            sl.finalize(m.plan_of({"key": "prueba", "tipo": "contenido", "pasos": ["auto", "clic", "clic"]}, sl.steps))
        sl, _ = self.slide(unlisted_after=0)          # with the opening it enters at once, as before
        sl.finalize(m.plan_of({"key": "prueba", "tipo": "contenido", "pasos": ["auto", "clic", "clic"]}, sl.steps))

    def test_a_chain_enters_one_after_another_with_the_usual_duration(self):
        # creator, 2026-12-06: «solamente permito las animaciones con ENTER o las animaciones UNA DESPUÉS DE LA OTRA»;
        # durations are never changed and no pause is added
        sl, blocks = self.slide(n=24)
        sl.finalize(m.plan_of({"key": "prueba", "tipo": "contenido", "pasos": ["auto"] + ["tras"] * 23}, sl.steps))
        (trig, effects), = m.chk._groups(sl.s)
        self.assertEqual({dur for _, _, dur in effects}, {m.EFFECT_MS})
        self.assertEqual([b - a for (_, a, _), (_, b, _) in zip(effects, effects[1:])], [m.EFFECT_MS] * (len(effects) - 1))
        self.assertEqual(m.chk.check_chain_pause(Holder(sl.s)), [])


class Holder:
    """A presentation-like holder of one slide, for the deck checks."""
    def __init__(self, slide):
        self.slides = [slide]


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
        self.assertEqual(m.chk.check_label_centering(self.deck.prs), [])

    def test_a_label_is_centred_in_its_chip(self):
        m.box(self.s.shapes, 100, 500, 180, 40, "round", fill="0A84FF", name="Chip")
        tb, _ = m.text(self.s.shapes, 100, 500, 180, [m.body("Creatividad", 16, align="c")], h=40, name="Texto del chip")
        x, y = self.ink_centre(m.center_ink(tb))
        self.assertLess(abs(x - 190), 1)
        self.assertLess(abs(y - 520), 1)

    def label_centre(self, tb):
        band = m.chk.preview.label_bbox(m.chk.preview.layout(tb._element.find(m.qn("p:txBody")), tb.width / m.PX,
                                                             tb.height / m.PX))
        return tb.left / m.PX + (band[0] + band[2]) / 2, tb.top / m.PX + (band[1] + band[3]) / 2

    def test_a_label_with_descenders_and_accents_is_centred_between_its_letters_and_baseline(self):
        # notes 12 and 19: a «p» or an accent never moves the label off the middle of its chip
        import pptx_pieces as pieces
        sl = type("S", (), {"sh": self.s.shapes})()
        g, w, h = pieces.chip(sl, "Plataforma o pagos", 100, 400, pieces.look(fill="0A84FF", ink="FFFFFF"))
        tb = [s for s in g.shapes if s.name.endswith(": texto")][0]
        x, y = self.label_centre(tb)
        self.assertLess(abs(x - (100 + w / 2)), 1)
        self.assertLess(abs(y - (400 + h / 2)), 1)
        self.assertEqual(round(m.chk.paragraph_pitch(tb.text_frame.paragraphs[0], m.chk.paragraph_runs(
            tb.text_frame.paragraphs[0])) / tb.text_frame.paragraphs[0].runs[0].font.size.pt, 2), m.LABEL_PITCH)
        self.assertEqual(m.chk.check_label_centering(self.deck.prs), [])

    def test_a_short_card_text_among_taller_siblings_keeps_its_place_at_the_top(self):
        import pptx_pieces as pieces
        sl = type("S", (), {"sh": self.s.shapes})()
        pieces.cards(sl, ["Breve", "Una idea bastante más larga que ocupa varias líneas en su tarjeta hermana"], 72, 150,
                     700, pieces.look(fill="E8EEF7"))
        self.assertEqual(m.chk.check_label_centering(self.deck.prs), [])

    def test_a_card_heading_is_not_judged_against_its_whole_card(self):
        # verifier of 4c: a one-line heading at the top of a card with its own body text is not a label in a chip
        m.box(self.s.shapes, 100, 200, 360, 180, "rect", fill="E8EEF7", name="Tarjeta 1")
        m.text(self.s.shapes, 120, 216, 320, [m.body("Preparación", 22)], anchor="t", name="Título de la tarjeta")
        m.text(self.s.shapes, 120, 270, 320, [m.body("Un texto de dos líneas que explica la tarjeta con detalle suficiente "
                                                     "para cubrir", 20)], anchor="t", name="Cuerpo")
        self.assertEqual(m.chk.check_label_centering(self.deck.prs), [])

    def test_a_word_badge_sits_on_the_middle_of_its_text(self):
        # note 19, creator: «Si lo apruebo como decis»: a badge with words is centred with its whole paragraph
        tb, _ = m.text(self.s.shapes, 300, 200, 420, [m.body("Vende empanadas y café a quienes pasan por la parada del "
                                                             "bus cada mañana", 20)], anchor="t", name="Texto")
        badge = m.box(self.s.shapes, 120, 200, 150, 44, "round", fill="0A84FF", name="Insignia")
        label, _ = m.text(self.s.shapes, 120, 200, 150, [m.body("Soda", 20, align="c")], h=44, name="Insignia: texto")
        self.assertTrue(m.chk.check_marker_alignment(self.deck.prs))     # on the first line: off the paragraph's middle
        m.align_badge(badge, tb)
        label.top = badge.top
        m.center_ink(label)
        self.assertEqual(m.chk.check_marker_alignment(self.deck.prs), [])

    def test_a_marker_sits_on_the_first_line_capitals(self):
        tb, _ = m.text(self.s.shapes, 160, 200, 400, [m.body("Ahorrar energía en el local y en la producción", 20)],
                       anchor="t", name="Texto")
        dot = m.box(self.s.shapes, 120, 200, 24, 24, "ellipse", fill="0A84FF", name="Viñeta")
        self.assertTrue(m.chk.check_marker_alignment(self.deck.prs))   # placed by eye: off its line
        m.align_marker(dot, tb)
        self.assertEqual(m.chk.check_marker_alignment(self.deck.prs), [])


class WholeWords(unittest.TestCase):
    """Notes 13, 30, 48 and 52 of the beta test: one wrap model with PowerPoint's 2 % margin, and a word never broken."""

    def setUp(self):
        Design.setUp(self)

    def test_a_line_within_two_percent_of_its_box_counts_one_more_line(self):
        par = m.body("una palabra final", 20)
        raw = m.chk.preview.text_w("una palabra final", "Arial", False, 20 / 0.75)
        self.assertEqual(m.lines_of([par], raw * 1.03), 1)      # PowerPoint wraps at most 2 % wider than the model
        self.assertEqual(m.lines_of([par], raw * 1.01), 2)      # it may wrap there: the box is measured for two

    def test_a_heading_with_a_long_word_steps_down_instead_of_breaking_it(self):
        deck = m.Deck()
        s = deck.new_slide()
        width = m.t_w(m.R("Estrategias", 24)) - 6
        tb, _ = m.text(s.shapes, 100, 100, width, [m.body("Estrategias", 24)], name="Encabezado")
        size = tb.text_frame.paragraphs[0].runs[0].font.size.pt
        self.assertLess(size, 24)
        self.assertGreaterEqual(size, m.chk.MIN_BODY_PT)
        self.assertFalse(m.chk.preview.layout(tb._element.find(m.qn("p:txBody")), tb.width / m.PX,
                                              tb.height / m.PX)["broken"])

    def test_a_word_that_cannot_fit_is_refused(self):
        deck = m.Deck()
        s = deck.new_slide()
        with self.assertRaises(ValueError) as refused:
            m.text(s.shapes, 100, 100, 60, [m.body("Responsabilidades", 24)], name="Encabezado")
        self.assertIn("nunca se corta", str(refused.exception))


class FinalPeriods(unittest.TestCase):
    """The engine removes a final period by itself while it builds a slide: no rejection, no rebuild (creator,
    2026-12-03: «quitar el punto y ya, no quiero gasto de tokens por un puto punto, se quita y YA»)."""

    def test_the_final_period_is_removed_while_building(self):
        m.D.__init__()
        m.use_design(fonts_dir=FONTS, title_font="Arial", title_bold_font="Arial", body_font="Arial",
                     body_bold_font="Arial", ink="1F2933", soft_ink="52606D", accent="C2410C", background="FFFFFF")
        sl = m.Sl(m.Deck(), dict(key="k", tipo="contenido", titulo="T", ra=1, recursos=["texto"]), 1)
        sl.title("Una idea clara.")
        cases = {"Una idea. Otra idea que la explica.": "Una idea. Otra idea que la explica",
                 "Sí.": "Sí", "1.": "1", "Dijo: «basta.»": "Dijo: «basta»", "Espere...": "Espere...",
                 "Así sigue…": "Así sigue…", "Llegó en 1450 d. C.": "Llegó en 1450 d. C.",
                 "Una empresa de EE. UU.": "Una empresa de EE. UU.", "Herramientas, etc.": "Herramientas, etc."}
        boxes = [m.text(sl.sh, 72, 120 + 50 * k, 900, [m.body(t)])[0] for k, t in enumerate(cases)]
        two_runs, _ = m.text(sl.sh, 72, 620, 900, [m.P([m.R("Una parte ", 20), m.R("y otra.", 20)])])
        sl.finalize(auto="todo")
        self.assertEqual([b.text_frame.text for b in boxes], list(cases.values()))
        self.assertEqual(two_runs.text_frame.text, "Una parte y otra")
        self.assertEqual(sl.s.shapes.title.text_frame.text if sl.s.shapes.title else
                         next(s.text_frame.text for s in sl.s.shapes if s.name.startswith("Título")), "Una idea clara")


class FinalPeriodsAcrossLines(unittest.TestCase):
    def setUp(self):
        m.D.__init__()
        m.use_design(fonts_dir=FONTS, title_font="Arial", title_bold_font="Arial", body_font="Arial",
                     body_bold_font="Arial", ink="1F2933", soft_ink="52606D", accent="C2410C", background="FFFFFF")
        self.sl = m.Sl(m.Deck(), dict(key="k", tipo="contenido", titulo="T", ra=1, recursos=["texto"]), 1)

    def test_a_label_split_over_lines_keeps_its_inner_period_and_loses_the_last(self):
        labels = m.even_texts(["Primero. Después viene el segundo paso del proceso.", "Corto."], 160)
        self.assertTrue(all(p.get("joined") for p in labels[0][:-1]))
        boxes = [m.text(self.sl.sh, 72 + 200 * k, 300, 160, paras)[0] for k, paras in enumerate(labels)]
        self.sl.title("Título")
        self.sl.finalize(auto="todo")
        first = " ".join(p.text for p in boxes[0].text_frame.paragraphs)
        self.assertIn("Primero.", first)
        self.assertFalse(first.endswith("."))
        self.assertEqual(boxes[1].text_frame.text, "Corto")

    def test_the_gate_reads_a_label_or_title_split_over_lines_as_one_text(self):
        """gentle-ai review R3: a line of a title or label split after an inner period keeps that period, and the
        delivery gate reads the lines together, so the engine's own output is never rejected for it."""
        import shutil
        import tempfile
        sys_path = str(Path(__file__).resolve().parents[1] / "plugins" / "profe-nakama" / "scripts")
        import sys
        sys.path.insert(0, sys_path)
        import content_checks
        labels = m.even_texts(["Primero. Después viene el segundo paso del proceso.", "Corto."], 160)
        boxes = [m.text(self.sl.sh, 72 + 200 * k, 300, 160, paras)[0] for k, paras in enumerate(labels)]
        first, second = m.body("Una idea."), m.body("Y la siguiente.")
        first["joined"] = True
        title_like, _ = m.text(self.sl.sh, 72, 500, 600, [first, second])
        self.sl.title("Título")
        self.sl.finalize(auto="todo")
        self.assertIn("Primero.", " ".join(p.text for p in boxes[0].text_frame.paragraphs))
        self.assertEqual([p.text for p in title_like.text_frame.paragraphs], ["Una idea.", "Y la siguiente"])
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        path = tmp / "Presentación.pptx"
        self.sl.deck.prs.save(str(path))
        self.assertFalse([f for f in content_checks.check(path) if "punto final" in f])
        lone = m.body("Una línea marcada que quedó sola.")
        lone["joined"] = True
        box, _ = m.text(self.sl.sh, 72, 600, 600, [lone])
        self.sl.finalize(auto="todo")
        self.assertEqual(box.text_frame.text, "Una línea marcada que quedó sola")
        from pptx import Presentation
        reopened = Presentation(str(path))     # the mark is valid OOXML: the file opens and keeps it
        self.assertIn("A6E1F7C2-4B3D-4F5A-9C8E-2D7B1E0F3A91", m.etree.tostring(reopened.slides[0]._element).decode())

    def test_a_line_break_before_an_abbreviation_keeps_it(self):
        """T7 review G2: a break inside a paragraph reads as a space, so «etc.» is still an abbreviation; a word at the
        end after a break is still a final period (creator: «"comida." entonces sería válido? tené cuidado»)."""
        from pptx.util import Emu
        tb = self.sl.sh.add_textbox(Emu(0), Emu(0), Emu(3000000), Emu(500000))
        p = tb.text_frame.paragraphs[0]
        p.add_run().text = "papel, tinta"
        p.add_line_break()
        p.add_run().text = "etc."
        tb2 = self.sl.sh.add_textbox(Emu(0), Emu(600000), Emu(3000000), Emu(500000))
        q = tb2.text_frame.paragraphs[0]
        q.add_run().text = "Hay pan."
        q.add_line_break()
        q.add_run().text = "Y comida."
        self.sl.title("Título")
        self.sl.finalize(auto="todo")
        self.assertEqual(tb.text_frame.text, "papel, tinta\vetc.")
        self.assertEqual(tb2.text_frame.text, "Hay pan.\vY comida")

    def test_a_box_mixing_engine_lines_and_hand_written_lines_decides_line_by_line(self):
        """T7 review G3: a joined line keeps its period; a line added or edited by hand loses its final period."""
        first, second = m.body("Primero esto."), m.body("Luego aquello.")
        first["joined"] = True
        tb, _ = m.text(self.sl.sh, 72, 200, 300, [first, second], name="Etiqueta")
        tb.text_frame.add_paragraph().text = "Nota añadida."
        engine_box, _ = m.text(self.sl.sh, 72, 400, 600, [m.body("Un texto del motor")])
        engine_box.text_frame.paragraphs[0].runs[-1].text = "Un texto editado después."
        self.sl.title("Título")
        self.sl.finalize(auto="todo")
        self.assertEqual([p.text for p in tb.text_frame.paragraphs], ["Primero esto.", "Luego aquello", "Nota añadida"])
        self.assertEqual(engine_box.text_frame.text, "Un texto editado después")
        self.assertNotIn("urn:profe-nakama", m.etree.tostring(self.sl.s._element).decode())

    def test_chart_text_loses_its_final_period(self):
        """T7 review G4: chart titles and labels live in the chart part."""
        from pptx.chart.data import CategoryChartData
        from pptx.enum.chart import XL_CHART_TYPE
        from pptx.util import Emu
        data = CategoryChartData()
        data.categories = ["Uno", "Dos"]
        data.add_series("Serie", (1, 2))
        chart = self.sl.sh.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Emu(0), Emu(0), Emu(4000000), Emu(3000000),
                                     data).chart
        chart.has_title = True
        chart.chart_title.text_frame.text = "Ventas por mes."
        self.sl.title("Título")
        self.sl.finalize(auto="todo")
        self.assertEqual(chart.chart_title.text_frame.text, "Ventas por mes")

    def test_chart_category_and_series_names_lose_their_final_period(self):
        from pptx.chart.data import CategoryChartData
        from pptx.enum.chart import XL_CHART_TYPE
        from pptx.util import Emu
        data = CategoryChartData()
        data.categories = ["Ventas.", "Compras"]
        data.add_series("Serie anual.", (1, 2))
        chart = self.sl.sh.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Emu(0), Emu(0), Emu(4000000), Emu(3000000),
                                     data).chart
        self.sl.title("Título")
        self.sl.finalize(auto="todo")
        self.assertEqual(list(chart.plots[0].categories), ["Ventas", "Compras"])
        self.assertEqual(chart.series[0].name, "Serie anual")
        import io
        import zipfile
        book = zipfile.ZipFile(io.BytesIO(chart.part.chart_workbook.xlsx_part.blob))
        strings = " ".join(book.read(n).decode("utf8") for n in book.namelist() if n.startswith("xl/sharedStrings"))
        self.assertIn("Ventas<", strings)        # «Editar datos» shows the names without their period too
        self.assertNotIn("Ventas.<", strings)
        self.assertNotIn("Serie anual.<", strings)

    def test_every_chart_text_and_its_data_sheet_lose_their_final_period(self):
        """T7 review: every place a chart keeps text (title, categories of every level, series names written either way,
        literal categories, trendline names) and the data sheet behind «Editar datos» (shared strings, inline strings,
        formula strings); numbers, number formats and phonetic hints stay as they are."""
        import io
        import sys
        import zipfile
        from pptx.oxml.ns import qn
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from test_content_checks import chart_with_every_text
        chart = chart_with_every_text(self.sl.sh)
        part = chart.part.chart_workbook.xlsx_part
        source = zipfile.ZipFile(io.BytesIO(part.blob))
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w") as target:
            for info in source.infolist():
                data = source.read(info.filename)
                if info.filename == "xl/sharedStrings.xml":
                    data = data.replace(b"<t>Norte.</t>", b'<t>Norte.</t><rPh sb="0" eb="1"><t>fono.</t></rPh>', 1)
                if info.filename == "xl/worksheets/sheet1.xml":
                    data = data.replace(b"</sheetData>", b'<row r="9"><c r="A9" t="inlineStr"><is><t>Interno.</t></is>'
                                        b'</c><c r="B9" t="inlineStr"><is><r><t>Por </t></r><r><t>partes.</t></r></is></c>'
                                        b'<c r="C9" t="str"><f>"x"</f><v>Calculado.</v></c><c r="D9"><v>2.5</v></c>'
                                        b'</row></sheetData>', 1)
                target.writestr(info, data)
        part._blob = out.getvalue()
        self.sl.title("Título")
        self.sl.finalize(auto="todo")
        values = [v.text for v in chart._chartSpace.iter(qn("c:v"))]
        for text in ("Norte.", "Enero.", "Ventas anuales.", "Gastos literales.", "Uno."):
            self.assertNotIn(text, values)
        for text in ("Norte", "Enero", "Ventas anuales", "Gastos literales", "Uno", "Dos", "EE. UU.", "1.5", "4.0"):
            self.assertIn(text, values)
        self.assertEqual(chart._chartSpace.find(".//" + qn("c:trendline")).find(qn("c:name")).text, "Tendencia")
        self.assertEqual(chart.chart_title.text_frame.text, "Resultados")
        self.assertEqual({f.text for f in chart._chartSpace.iter(qn("c:formatCode"))}, {"0.0"})
        book = zipfile.ZipFile(io.BytesIO(chart.part.chart_workbook.xlsx_part.blob))
        self.assertIsNone(book.testzip())
        strings = book.read("xl/sharedStrings.xml").decode("utf8")
        sheet = book.read("xl/worksheets/sheet1.xml").decode("utf8")
        self.assertIn("<t>Norte</t>", strings)
        self.assertIn("<t>fono.</t>", strings)       # a phonetic hint is never slide text
        self.assertIn("<t>EE. UU.</t>", strings)
        self.assertNotIn("Ventas anuales.<", strings)
        for kept in ("<t>Interno</t>", "<t>partes</t>", "<v>Calculado</v>", "<v>2.5</v>"):
            self.assertIn(kept, sheet)

    def test_text_written_outside_the_engine_and_table_cells_lose_their_final_period(self):
        from pptx.util import Emu
        tb = self.sl.sh.add_textbox(Emu(0), Emu(0), Emu(3000000), Emu(500000))
        tb.text_frame.text = "Un texto escrito a mano."
        tb.text_frame.add_paragraph().text = "Otro punto de la lista."
        table = self.sl.sh.add_table(1, 2, Emu(0), Emu(3000000), Emu(6000000), Emu(800000)).table
        table.cell(0, 0).text = "Una celda."
        table.cell(0, 1).text = "Sin punto"
        self.sl.title("Título")
        self.sl.finalize(auto="todo")
        self.assertEqual([p.text for p in tb.text_frame.paragraphs], ["Un texto escrito a mano", "Otro punto de la lista"])
        self.assertEqual([table.cell(0, 0).text, table.cell(0, 1).text], ["Una celda", "Sin punto"])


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
            spec = dict(key=f"s{n}", tipo=kind, **extra)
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


class PhotoLook(unittest.TestCase):
    """creator, 2026-12-17 (group 9 part 4, Unit 2): «sin borde ni sombra», every photo goes alone in its frame's shape,
    the frame is built first and the photo fills it; a design may decorate freely around the photo."""

    def setUp(self):
        Design.setUp(self)
        from PIL import Image
        self.files = m.D.images = Path(tempfile.mkdtemp())
        for key in ("placa", "adorno"):
            Image.new("RGB", (1600, 1000), (90, 120, 160)).save(self.files / f"{key}.jpg")
        self.addCleanup(m.use_design, pending_frame=None)

    def build(self, fn, files=True, background=None):
        from pptx import Presentation
        m.D.images = self.files if files else Path(tempfile.mkdtemp())
        deck = m.Deck()
        sl = m.Sl(deck, {"key": "prueba", "tipo": "contenido", "ra": 1, "recursos": ["imagen"]}, 1)
        sl.title("Una diapositiva con foto")
        out = fn(sl)
        sl.finalize(auto=1)
        path = Path(tempfile.mkdtemp()) / "d.pptx"
        deck.prs.save(path)
        return deck, Presentation(path).slides[0], out

    @staticmethod
    def pics(slide):
        return [el for el in slide._element.iter(m.qn("p:pic"))]

    @staticmethod
    def name(el):
        return el.find(".//" + m.qn("p:cNvPr")).get("name")

    @staticmethod
    def look(pic):
        """Everything of a picture that would draw a border or a shadow."""
        sp = pic.find(m.qn("p:spPr"))
        return [c.tag for c in sp if c.tag in (m.qn("a:ln"), m.qn("a:effectLst"), m.qn("a:effectDag"))]

    def images_of(self, slide):
        return [r for r in slide.part.rels.values() if r.reltype.endswith("/image")]

    SHADOW = ('<a:effectLst xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"><a:outerShdw blurRad="50800" '
              'dist="38100"><a:srgbClr val="000000"/></a:outerShdw></a:effectLst>')

    def test_a_photo_is_one_picture_in_its_box_without_bezel_border_or_shadow(self):
        import io
        from PIL import Image
        _, slide, _ = self.build(lambda sl: m.photo(sl, sl.sh, "placa", 100, 160, 400, 300, content=True, alt="La placa"))
        pics = self.pics(slide)
        self.assertEqual([self.name(p) for p in pics], ["Imagen: placa"])
        self.assertNotIn("Marco de foto", [sh.name for sh in slide.shapes])
        pic = next(sh for sh in slide.shapes if sh.shape_type == 13)
        self.assertEqual((pic.left, pic.top, pic.width, pic.height), tuple(m.E(v) for v in (100, 160, 400, 300)))
        cnv = pics[0].find(".//" + m.qn("p:cNvPr"))
        self.assertEqual((cnv.get("descr"), cnv.get("title")), ("La placa", m.CONTENT_MARK))
        self.assertEqual(self.look(pics[0]), [])
        self.assertEqual(Image.open(io.BytesIO(pic.image.blob)).size, (800, 600))     # the box's proportions, twice
        self.assertEqual(len(self.images_of(slide)), 1)       # no default image and no placeholder left behind

    def test_the_waiting_frame_and_the_photo_of_the_same_call_have_the_same_shape_and_place(self):
        seen = []
        for files in (False, True):
            _, slide, _ = self.build(lambda sl: m.photo(sl, sl.sh, "placa", 100, 160, 400, 300), files=files)
            pic = self.pics(slide)[0]
            tree = list(pic.getparent())
            geom = pic.find(".//" + m.qn("a:prstGeom"))
            seen.append((pic.tag, geom.get("prst"), [(g.get("name"), g.get("fmla")) for g in geom.iter(m.qn("a:gd"))],
                         [(o.tag, dict(o.attrib)) for o in pic.find(".//" + m.qn("a:xfrm"))],
                         tree.index(pic)))
        self.assertEqual(seen[0], seen[1])

    def design_frame(self):
        def frame(sl, parent, key, x, y, w, h, desc):
            g = m.group(sl.s.shapes, "Adorno")
            m.box(g.shapes, x - 30, y - 30, w + 60, h + 60, "rect", fill="C8102E", name="Bloque de color")
            pic = m.picture_slot(sl, key, x, y, w, h, desc, geom="round2SameRect", adj={"adj1": 16667, "adj2": 0},
                                 line=("FF0000", 3), shapes=g.shapes)
            pic._element.spPr.append(m.etree.fromstring(self.SHADOW))
            g._element.grpSpPr.append(m.etree.fromstring(self.SHADOW))
            return g
        m.use_design(pending_frame=frame)

    def test_a_design_frame_keeps_its_shape_and_decoration_but_its_photo_has_no_line_or_shadow(self):
        self.design_frame()
        for files in (True, False):
            _, slide, g = self.build(lambda sl: m.photo(sl, sl.sh, "placa", 100, 160, 400, 300), files=files)
            group = next(sh for sh in slide.shapes if sh.shape_type == 6)
            self.assertEqual(group.name, "Foto: placa" if files else f"{m.PENDING}placa")
            block = next(sh for sh in group.shapes if sh.name == "Bloque de color")
            self.assertIn('val="C8102E"', block._element.xml)                       # decoration keeps its look
            self.assertEqual([c.tag for c in group._element.grpSpPr if c.tag == m.qn("a:effectLst")], [])
            pic = self.pics(slide)[0]
            self.assertEqual(pic.find(".//" + m.qn("a:prstGeom")).get("prst"), "round2SameRect")
            self.assertEqual(self.look(pic), [])
            self.assertEqual(self.name(pic), "Imagen: placa" if files else f"{m.PENDING}placa")

    def test_corners_are_a_fixed_radius_in_pixels_and_square_when_the_slide_asks(self):
        for files in (False, True):
            for size, r in (((200, 150), None), ((640, 720), None), ((640, 720), 0),
                                    ((400, 400), 12)):
                def build(sl):
                    return (m.photo(sl, sl.sh, "placa", 50, 160, size[0], size[1]) if r is None
                            else m.photo(sl, sl.sh, "placa", 50, 160, size[0], size[1], r=r))
                _, slide, _ = self.build(build, files=files)
                geom = self.pics(slide)[0].find(".//" + m.qn("a:prstGeom"))
                if r == 0:
                    self.assertEqual(geom.get("prst"), "rect")
                    continue
                self.assertEqual(geom.get("prst"), "roundRect")
                radius = 20 if r is None else r
                adj = int(next(g for g in geom.iter(m.qn("a:gd"))).get("fmla").split()[1])
                self.assertEqual(adj, int(min(50000, radius / min(size) * 100000)))

    def test_the_parent_is_honoured_by_the_photo_and_by_the_waiting_frame(self):
        for files in (False, True):
            def build(sl):
                g = m.group(sl.s.shapes, "Tarjeta")
                m.photo(sl, g.shapes, "placa", 100, 160, 400, 300)
                return g
            _, slide, _ = self.build(build, files=files)
            group = next(sh for sh in slide.shapes if sh.shape_type == 6)
            inside = [sh for sh in group.shapes if sh.shape_type == 13]
            self.assertEqual(len(inside), 1)
            self.assertEqual(len([sh for sh in slide.shapes if sh.shape_type == 13]), 0)

    def test_the_photo_enters_in_the_animation_place_of_its_waiting_frame(self):
        orders = []
        for files in (False, True):
            def build(sl):
                a, _ = m.text(sl.sh, 72, 200, 500, [m.body("Primer bloque")], name="Bloque A")
                frame = m.photo(sl, sl.sh, "placa", 700, 160, 400, 300)
                sl.click(a)
                sl.click(frame)
            _, slide, _ = self.build(build, files=files)
            xml = slide._element.xml
            ids = {sh.shape_id: sh.name for sh in slide.shapes}
            order = [ids[int(i)] for i in __import__("re").findall(r'spid="(\d+)"', xml)]
            orders.append([("photo" if n.startswith(("Imagen: ", m.PENDING)) else n) for n in order])
        self.assertEqual(orders[0], orders[1])
        self.assertIn("photo", orders[1])

    def hers(self, colour=(10, 200, 30), crop=(0.1, 0.0)):
        """Carried of a picture of hers in a delivered slide (a filled frame): a picture with its own crop and alt text."""
        import io
        from PIL import Image
        from pptx import Presentation
        prs = Presentation()
        slide = prs.slides.add_slide(prs.slide_layouts[6])
        buf = io.BytesIO()
        Image.new("RGB", (640, 480), colour).save(buf, "PNG")
        pic = slide.shapes.add_picture(io.BytesIO(buf.getvalue()), 0, 0, m.E(400), m.E(300))
        pic.crop_left, pic.crop_right = crop
        pic._element.nvPicPr.cNvPr.set("descr", "Su foto")
        self.blob = buf.getvalue()
        return m.carried_from(slide.part, pic._element, "teacher")

    def test_her_picture_enters_in_the_animation_place_of_the_frame_it_fills(self):
        """A picture of hers kept in a rebuilt slide is animated as the frame it fills was (it is not clicked here: the
        engine puts a photo in the opening, with the title)."""
        orders = []
        for carried in (None, "hers"):
            def build(sl):
                m.CARRY.clear()
                if carried:
                    m.CARRY[("prueba", "placa")] = self.hers()
                    self.addCleanup(m.CARRY.clear)
                a, _ = m.text(sl.sh, 72, 200, 500, [m.body("Primer bloque")], name="Bloque A")
                m.photo(sl, sl.sh, "placa", 700, 160, 400, 300)
                b, _ = m.text(sl.sh, 72, 300, 500, [m.body("Segundo bloque")], name="Bloque B")
                sl.click(a)
                sl.click(b)
            _, slide, _ = self.build(build, files=False)
            ids = {sh.shape_id: sh.name for sh in slide.shapes}
            order = [ids[int(i)] for i in __import__("re").findall(r'spid="(\d+)"', slide._element.xml)]
            orders.append([("photo" if n.startswith(("Imagen del docente: ", m.PENDING)) else n) for n in order])
        self.assertEqual(orders[0], orders[1])
        self.assertIn("photo", orders[1])

    def test_her_picture_goes_into_the_frame_byte_for_byte_with_her_crop_and_text_and_no_default_image_is_left(self):
        _, slide, _ = self.build(lambda sl: (m.CARRY.update({("prueba", "placa"): self.hers()}),
                                             m.photo(sl, sl.sh, "placa", 100, 160, 400, 300))[1], files=True)
        self.addCleanup(m.CARRY.clear)
        pic = self.pics(slide)[0]
        self.assertEqual(self.name(pic), "Imagen del docente: placa")
        self.assertEqual(pic.find(".//" + m.qn("p:cNvPr")).get("descr"), "Su foto")
        shape = next(sh for sh in slide.shapes if sh.shape_type == 13)
        self.assertEqual(shape.image.blob, self.blob)                                      # her bytes, her format
        self.assertEqual(len(self.images_of(slide)), 1)                                    # no default image left behind
        self.assertEqual((shape.left, shape.top), (m.E(100), m.E(160)))                    # the frame's place
        self.assertEqual(self.look(pic), [])
        # her crop (10 % off the left of a 640x480 picture) is kept and trimmed to the frame's 4:3: 5 % off top and bottom
        self.assertEqual((round(shape.crop_left, 3), round(shape.crop_right, 3)), (0.1, 0.0))
        self.assertEqual((round(shape.crop_top, 2), round(shape.crop_bottom, 2)), (0.05, 0.05))

    def test_the_hd_photo_layer_of_her_picture_is_related_again_with_its_own_relationship_type(self):
        """Review R3-003 / R4-003: a picture with PowerPoint's artistic effects or background removal holds an a14:imgLayer
        that points to a .wdp part through Microsoft's hdphoto relationship; it is not an «image» relationship."""
        import io
        from lxml import etree
        from pptx import Presentation
        from pptx.opc.package import Part
        from pptx.opc.packuri import PackURI
        hdphoto = "http://schemas.microsoft.com/office/2007/relationships/hdphoto"
        a14 = "http://schemas.microsoft.com/office/drawing/2010/main"
        prs = Presentation()
        slide = prs.slides.add_slide(prs.slide_layouts[6])
        pic = slide.shapes.add_picture(io.BytesIO(self.png()), 0, 0, m.E(400), m.E(300))
        layer = Part(PackURI("/ppt/media/hdphoto1.wdp"), "image/vnd.ms-photo", slide.part.package, b"wdp-layer-bytes")
        rid = slide.part.relate_to(layer, hdphoto)
        blip = pic._element.find(".//" + m.qn("a:blip"))
        ext = etree.SubElement(etree.SubElement(blip, m.qn("a:extLst")), m.qn("a:ext"), uri="{BEBA8EAE-BF5A-486C-A8C5-ECC9F3942E4B}")
        etree.SubElement(etree.SubElement(ext, f"{{{a14}}}imgProps", nsmap={"a14": a14}), f"{{{a14}}}imgLayer",
                         {m.qn("r:embed"): rid})
        carried = m.carried_from(slide.part, pic._element, "teacher")
        self.assertEqual(carried.parts[rid][3], hdphoto)             # read from the delivered deck with its own type
        _, rebuilt, _ = self.build(lambda sl: (m.CARRY.update({("prueba", "placa"): carried}),
                                               m.photo(sl, sl.sh, "placa", 100, 160, 400, 300))[1], files=True)
        self.addCleanup(m.CARRY.clear)
        related = {r.reltype: r.target_part.blob for r in rebuilt.part.rels.values() if not r.is_external}
        self.assertEqual(related.get(hdphoto), b"wdp-layer-bytes")
        self.assertEqual(len([r for r in rebuilt.part.rels.values() if r.reltype == hdphoto]), 1)
        self.assertNotIn(b"wdp-layer-bytes", [r.target_part.blob for r in self.images_of(rebuilt)])

    def png(self):
        import io
        from PIL import Image
        buf = io.BytesIO()
        Image.new("RGB", (640, 480), (10, 200, 30)).save(buf, "PNG")
        return buf.getvalue()

    def test_her_picture_fitted_whole_in_its_frame_keeps_its_margins_and_is_never_stretched(self):
        """Review R3-001/R4-001: «Recortar › Ajustar» fits a 4:3 picture whole in a 16:9 frame with negative margins
        (a sixth of its width on each side); the rebuilt slide keeps them, so the picture is not drawn wider."""
        edge = -1 / 6
        _, slide, _ = self.build(lambda sl: (m.CARRY.update({("prueba", "placa"): self.hers(crop=(edge, edge))}),
                                             m.photo(sl, sl.sh, "placa", 100, 160, 400, 225))[1], files=True)
        self.addCleanup(m.CARRY.clear)
        shape = next(sh for sh in slide.shapes if sh.shape_type == 13)
        self.assertEqual((round(shape.crop_left, 3), round(shape.crop_right, 3)), (round(edge, 3), round(edge, 3)))
        self.assertEqual((round(shape.crop_top, 3), round(shape.crop_bottom, 3)), (0.0, 0.0))

    def test_the_arguments_of_older_builders_still_build_and_a_name_makes_a_group(self):
        _, slide, _ = self.build(lambda sl: m.photo(sl, sl.sh, "placa", 100, 160, 400, 300, pad=0, bezel=False, shadow=None))
        self.assertEqual([self.name(p) for p in self.pics(slide)], ["Imagen: placa"])
        _, slide, _ = self.build(lambda sl: m.photo(sl, sl.sh, "placa", 100, 160, 400, 300, name="X"))
        group = next(sh for sh in slide.shapes if sh.shape_type == 6)
        self.assertEqual(group.name, "X")
        self.assertEqual([sh.name for sh in group.shapes], ["Imagen: placa"])
        self.assertEqual(self.look(self.pics(slide)[0]), [])

    def test_the_mark_goes_only_on_the_pictures_of_the_frame_never_on_a_decoration_picture(self):
        def frame(sl, parent, key, x, y, w, h, desc):
            g = m.group(sl.s.shapes, "Adorno")
            deco = g.shapes.add_picture(str(self.files / "adorno.jpg"), m.E(x - 20), m.E(y - 20), m.E(40), m.E(40))
            deco.name = "Detalle"
            m.picture_slot(sl, key, x, y, w, h, desc, shapes=g.shapes)
            return g
        m.use_design(pending_frame=frame)
        for files in (False, True):
            _, slide, _ = self.build(lambda sl: m.photo(sl, sl.sh, "placa", 100, 160, 400, 300, content=True),
                                     files=files)
            marks = {self.name(p): p.find(".//" + m.qn("p:cNvPr")).get("title") for p in self.pics(slide)}
            self.assertEqual(marks, {"Detalle": None,
                                     ("Imagen: placa" if files else f"{m.PENDING}placa"): m.CONTENT_MARK})

    def test_the_exam_reads_the_same_pictures_in_the_same_order(self):
        import exam_docx
        def build(sl):
            m.photo(sl, sl.sh, "placa", 72, 160, 500, 400, content=True)
            m.photo(sl, sl.sh, "adorno", 700, 160, 400, 400)
        _, slide, _ = self.build(build)
        pics = exam_docx._deck_pictures(slide)
        self.assertEqual([(sh.name, sh._element.nvPicPr.cNvPr.get("title")) for sh in pics],
                         [("Imagen: placa", m.CONTENT_MARK), ("Imagen: adorno", None)])


    def test_a_name_is_kept_when_the_design_draws_its_group_at_slide_level(self):
        """The group a builder names holds the design's own group too, with and without the photo's file."""
        def frame(sl, parent, key, x, y, w, h, desc):
            g = m.group(sl.s.shapes, "Adorno")
            m.box(g.shapes, x - 30, y - 30, w + 60, h + 60, "rect", fill="C8102E", name="Bloque")
            m.picture_slot(sl, key, x, y, w, h, desc, shapes=g.shapes)
            return g
        m.use_design(pending_frame=frame)
        for files in (True, False):
            _, slide, _ = self.build(lambda sl: m.photo(sl, sl.sh, "placa", 100, 160, 400, 300, name="X"), files=files)
            self.assertEqual([sh.name for sh in slide.shapes], ["Título", "X"], files)
            holder = next(sh for sh in slide.shapes if sh.name == "X")
            inner = [sh.name for sh in holder.shapes]
            self.assertEqual(inner, ["Foto: placa" if files else f"{m.PENDING}placa"], files)
            self.assertEqual(len(self.pics(slide)), 1)

    def test_a_design_frame_that_delegates_to_the_neutral_one_gets_square_corners_for_r_0(self):
        def delegating(sl, parent, key, x, y, w, h, desc, r=20):
            return m.pending_frame(sl, parent, key, x, y, w, h, desc, r=r)

        def older(sl, parent, key, x, y, w, h, desc):      # an older design: no r in its signature
            return m.pending_frame(sl, parent, key, x, y, w, h, desc)
        for files in (False, True):
            for fn, r, expect in ((delegating, 0, "rect"), (delegating, None, "roundRect"), (older, 0, "roundRect")):
                m.use_design(pending_frame=fn)
                _, slide, _ = self.build(lambda sl: m.photo(sl, sl.sh, "placa", 100, 160, 400, 300) if r is None
                                         else m.photo(sl, sl.sh, "placa", 100, 160, 400, 300, r=r), files=files)
                geom = self.pics(slide)[0].find(".//" + m.qn("a:prstGeom"))
                self.assertEqual(geom.get("prst"), expect, (files, fn.__name__, r))


if __name__ == "__main__":
    unittest.main()
