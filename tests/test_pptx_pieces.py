"""The slide pieces (scripts/pptx_pieces.py; creator, 2026-12-01; odd task presentacion-consumo, S4/S4b): small bricks
that take the design's look, never whole-slide templates. The two showcase decks (tests/pieces_showcase.py: system
fonts, downloaded fonts) put every piece with its shortest and longest texts and must pass the delivery gate's checks
as they are; the other cases pin each piece's geometry and each refusal with its way out
(skills/luffy/references/way-outs.md).

Run: PROFE_NAKAMA_NO_REPORTS=1 <the plugin's Python> -m unittest tests.test_pptx_pieces
"""
import os
os.environ["PROFE_NAKAMA_NO_REPORTS"] = "1"   # no test ever reaches the creator's form
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "plugins" / "profe-nakama" / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

import pieces_showcase as showcase  # noqa: E402

FONTS = Path("/System/Library/Fonts/Supplemental")    # the Arial files the geometry cases measure with
TOKENS = dict(title_font="Arial", title_bold_font="Arial", body_font="Arial", body_bold_font="Arial", ink="1F2933",
              soft_ink="3E4C59", accent="C2410C", background="FFFFFF", light="FFFFFF",
              inverted={"background": "C2410C", "ink": "FFFFFF", "soft_ink": "FFFFFF"})


def slide(**spec):
    """A fresh slide of a fresh deck, in the test design."""
    import pptx_engine as e
    e.D.__init__()
    e.use_design(fonts_dir=FONTS, **TOKENS)
    return e.Sl(e.Deck(), dict(dict(key="k", tipo="contenido", titulo="T"), **spec), 1)


def first_line(tb):
    """Where the first line of a text box is drawn (px from the top of the slide), on the preview's model."""
    import pptx_engine as e
    lay = e.chk.preview.layout(tb._element.find(e.qn("p:txBody")), tb.width / e.PX, tb.height / e.PX)
    return tb.top / e.PX + lay["lines"][0]["baseline"]


def px(shape, attr):
    import pptx_engine as e
    return getattr(shape, attr) / e.PX


class Showcase(unittest.TestCase):
    """Each deck is built once for all the cases (the system deck copies its fonts from the census, which takes a
    while)."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="pn-pieces-")).resolve()
        cls.made = {}

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, True)

    def deck(self, name):
        if name not in self.made:
            self.made[name] = showcase.build(name, self.tmp / f"{name}.pptx", self.tmp / "trabajo")
        if self.made[name] is None:
            self.skipTest(f"this computer's font census does not list {', '.join(showcase.SYSTEM_FAMILIES)}")
        return self.made[name]

    def passes(self, name):
        import deliver
        deck, fonts = self.deck(name)
        found = [f"{group}: {item}" for group, items in deliver.problems(str(deck), "presentacion", str(fonts))
                 for item in items]
        self.assertEqual(found, [], name)
        return deck

    def test_the_deck_with_downloaded_fonts_passes_the_delivery_gate(self):
        self.passes("descargadas")

    def test_the_deck_with_system_fonts_passes_the_delivery_gate(self):
        self.passes("sistema")

    def test_no_sentence_ends_with_a_final_period(self):
        from pptx import Presentation
        for name in showcase.DECKS:
            with self.subTest(name):
                deck, _ = self.deck(name)
                for n, sld in enumerate(Presentation(str(deck)).slides, 1):
                    for par in (p for sh in sld.shapes for tf in _frames(sh) for p in tf.paragraphs):
                        text = "".join(r.text for r in par.runs).strip()
                        self.assertFalse(text.endswith("."), (name, n, text))

    def test_sibling_cards_have_one_size_and_their_first_lines_drawn_at_one_height(self):
        from pptx import Presentation
        for name, numbers in (("descargadas", (4, 8)), ("sistema", (2,))):  # two rows; short texts; a closing card
            with self.subTest(name):
                deck, fonts = self.deck(name)
                import pptx_engine as e
                e.chk.use_fonts(fonts)      # measured with the deck's own fonts (another deck may have been built since)
                for n in numbers:
                    groups = [g for g in Presentation(str(deck)).slides[n - 1].shapes if g.name.startswith("Tarjeta ")]
                    backs = [next(s for s in g.shapes if s.name.endswith("fondo")) for g in groups]
                    texts = [next(s for s in g.shapes if s.name.endswith("texto")) for g in groups]
                    self.assertGreater(len(groups), 2, n)
                    self.assertEqual({(b.width, b.height) for b in backs}, {(backs[0].width, backs[0].height)}, n)
                    for row in {b.top for b in backs}:
                        lines = [first_line(t) - px(b, "top") for b, t in zip(backs, texts) if b.top == row]
                        self.assertLess(max(lines) - min(lines), 1, (n, lines))


def _frames(shape):
    """Every text frame of a shape, inside groups too."""
    if shape.shape_type == 6:      # a group
        for sub in shape.shapes:
            yield from _frames(sub)
    elif shape.has_text_frame:
        yield shape.text_frame


@unittest.skipUnless((FONTS / "Arial.ttf").exists(), "measured with the macOS Arial files")
class Pieces(unittest.TestCase):
    def test_a_single_card_centres_its_text_and_fills_the_height_asked(self):
        import pptx_pieces as p
        sl = slide()
        (card,), h = p.cards(sl, ["Una idea sola."], 100, 200, 500, p.look(fill="F2F3F5"), h=300)
        self.assertEqual(h, 300)
        back, text = card.shapes
        self.assertAlmostEqual(px(back, "height"), 300, delta=1)
        self.assertAlmostEqual(px(text, "top") - px(back, "top"), px(back, "top") + px(back, "height")
                               - px(text, "top") - px(text, "height"), delta=1)

    def test_steps_spread_evenly_with_the_rail_behind_the_discs(self):
        import pptx_pieces as p
        sl = slide()
        made, _ = p.steps(sl, ["Uno", "Dos", "Tres"], 72, 300, 1136)
        centres = [px(d, "left") + px(d, "width") / 2 for _, d, _, _ in made]
        self.assertAlmostEqual(centres[1] - centres[0], centres[2] - centres[1], delta=1)
        order = list(sl.sh._spTree)
        self.assertIsNone(made[0][0])
        for seg, disc, _, _ in made[1:]:
            self.assertLess(order.index(seg._element), order.index(made[0][1]._element))

    def test_an_arrow_leaves_its_gap_to_both_edges_and_sits_behind_them(self):
        import pptx_pieces as p
        sl = slide()
        (a, b), _ = p.cards(sl, ["Causa.", "Efecto."], 72, 300, 1136, p.look(fill="F2F3F5"), gap=200)
        arrow = p.link(sl, a, b, gap=12)
        self.assertAlmostEqual(px(arrow, "left"), px(a, "left") + px(a, "width") + 12, delta=1)
        self.assertAlmostEqual(px(arrow, "left") + px(arrow, "width"), px(b, "left") - 12, delta=1)
        order = list(sl.sh._spTree)
        self.assertLess(order.index(arrow._element), order.index(a._element))

    def test_an_arrow_stays_in_front_of_a_panel_drawn_before_what_it_joins(self):
        """Behind the two shapes it joins, never behind a panel under them (T7, W2)."""
        import pptx_pieces as p
        sl = slide()
        panel, _ = p.cards(sl, ["Un panel de fondo con su texto."], 40, 260, 1200, p.look(fill="E5E7EB"))
        (a, b), _ = p.cards(sl, ["Causa.", "Efecto."], 72, 300, 1136, p.look(fill="F2F3F5"), gap=200)
        arrow = p.link(sl, a, b, gap=12)
        order = list(sl.sh._spTree)
        self.assertLess(order.index(panel[0]._element), order.index(arrow._element))
        self.assertLess(order.index(arrow._element), order.index(a._element))

    def test_a_text_made_before_the_cards_enters_before_them_though_the_arrow_sits_behind(self):
        # creator, 2026-12-02: «una vez que doy enter, anima primero el texto de la izquierda y luego la caja»
        import pptx_pieces as p
        sl = slide(recursos=["tarjetas:gris", "flechas"], ra=1)
        sl.title("Causa y efecto")
        text, _ = p.e.text(sl.sh, 72, 150, 400, [p.e.body("Una explicación")], anchor="t", name="Explicación")
        (a, b), _ = p.cards(sl, ["Uno", "Dos"], 520, 150, 688, p.look(fill="F2F3F5"), gap=160)
        arrow = p.link(sl, a, b)
        # at the very back, behind the explanation too, as an arrow drawn first or a panel would be: only the
        # reading-order rule (first_made) keeps the explanation in the opening then
        sl.sh._spTree.remove(arrow._element)
        sl.sh._spTree.insert(2, arrow._element)
        sl.click(a)
        sl.click(arrow, b)
        sl.finalize(1)
        steps = [[sh.name for sh in st["shapes"]] for st in sl.final_steps]
        self.assertEqual(steps[0], ["Título", "Explicación"])
        self.assertNotIn("Explicación", sum(steps[1:], []))

    def test_a_shape_made_after_a_listed_one_joins_its_step(self):
        """The unchanged part of finalize (T7, W1): a shape nobody listed, made after a step's shape, enters with that
        step; only what was made before the first listed shape goes with the title. A text nobody listed never rides in
        a click step (grupo4 4b, nota 14): the build stops and names it."""
        import pptx_engine as e
        from pptx.enum.shapes import MSO_SHAPE
        sl = slide(recursos=[], ra=1)
        sl.title("T")
        a, _ = e.text(sl.sh, 72, 200, 500, [e.body("Listado A")], name="A")
        b, _ = e.text(sl.sh, 72, 300, 500, [e.body("Listado B")], name="B")
        mark = sl.sh.add_shape(MSO_SHAPE.OVAL, 600 * e.PX, 300 * e.PX, 20 * e.PX, 20 * e.PX)
        mark.name = "Marca"
        sl.click(a)
        sl.click(b)
        sl.finalize(0)
        self.assertEqual([[sh.name for sh in st["shapes"]] for st in sl.final_steps], [["Título"], ["A"], ["B", "Marca"]])
        sl = slide(recursos=[], ra=1)
        sl.title("T")
        a, _ = e.text(sl.sh, 72, 200, 500, [e.body("Listado A")], name="A")
        b, _ = e.text(sl.sh, 72, 300, 500, [e.body("Listado B")], name="B")
        e.text(sl.sh, 72, 400, 500, [e.body("Sin listar")], name="Extra")
        sl.click(a)
        sl.click(b)
        with self.assertRaisesRegex(ValueError, "«Extra»: texto sin paso"):
            sl.finalize(0)

    def drawn_lines(self, tb):
        import pptx_engine as e
        return len(e.chk.preview.layout(tb._element.find(e.qn("p:txBody")), tb.width / e.PX, 10 ** 5)["lines"])

    def test_timeline_labels_all_take_as_many_lines_as_the_longest(self):
        # creator, 2026-12-02: «si la ultima va a ser a dos lineas, se ve raro que las otras sean a una, en ese caso,
        # prefiero todas a 2 lineas, congruencia, homogenidad»
        import pptx_engine as e
        sl = slide()
        events = [{"fecha": "1450", "etiqueta": "Primer taller"}, {"fecha": "1465", "etiqueta": "Llega a Italia"},
                  {"fecha": "1476", "etiqueta": "Llega a Inglaterra"},
                  {"fecha": "1500", "etiqueta": "Más de 250 ciudades europeas"}]
        labels = [stage[3] for stage in e.timeline(sl.sh, events, x=72, y=300, w=1136)]
        self.assertEqual([self.drawn_lines(t) for t in labels], [2, 2, 2, 2])

    def test_step_texts_all_take_as_many_lines_as_the_longest(self):
        import pptx_pieces as p
        sl = slide()
        made, _ = p.steps(sl, ["Leer", "Pensar con calma", "Escribir la respuesta completa con sus razones"], 72, 300,
                          1136)
        counts = [self.drawn_lines(stage[3]) for stage in made]
        self.assertEqual(len(set(counts[1:])), 1, counts)    # «Leer» is one word: it cannot be split
        self.assertGreater(counts[1], 1, counts)

    def test_a_card_type_with_a_left_edge_draws_its_band_and_moves_the_text_past_it(self):
        import pptx_pieces as p
        sl = slide()
        made, _ = p.cards(sl, ["Uno", "Dos"], 72, 200, 1136, p.look(fill="F2F3F5", kind="rect", edge=("left", "C2410C", 8)))
        for g in made:
            back, band, text = (next(s for s in g.shapes if s.name.endswith(end)) for end in ("fondo", "borde", "texto"))
            self.assertEqual((band.left, band.top, band.height), (back.left, back.top, back.height))
            self.assertAlmostEqual(px(band, "width"), 8, delta=0.1)
            self.assertAlmostEqual(px(text, "left") - px(back, "left"), 24 + 8, delta=0.1)

    def parts(self, g):
        return {s.name.split(": ")[-1]: s for s in g.shapes}

    def test_a_bottom_or_top_band_thicker_than_the_margin_never_covers_the_text(self):
        import pptx_pieces as p
        sl = slide()
        for side in ("bottom", "top"):
            made, _ = p.cards(sl, ["Una idea", "Otra idea con más palabras para dos líneas en la tarjeta"], 72, 150,
                              1136, p.look(fill="F2F3F5", r=4, edge=(side, "C2410C", 40)))
            for g in made:
                part = self.parts(g)
                band, text = part["borde"], part["texto"]
                if side == "bottom":
                    self.assertLessEqual(px(text, "top") + px(text, "height"), px(band, "top") + 0.1, side)
                else:
                    self.assertGreaterEqual(px(text, "top") + 0.1, px(band, "top") + px(band, "height"), side)
            sl = slide()

    def test_a_band_on_a_rounded_card_starts_and_ends_where_the_curve_does(self):
        import pptx_pieces as p
        sl = slide()
        made, _ = p.cards(sl, ["Uno", "Dos"], 72, 200, 1136, p.look(fill="F2F3F5", r=16, edge=("left", "C2410C", 6)))
        part = self.parts(made[0])
        back, band = part["fondo"], part["borde"]
        self.assertAlmostEqual(px(band, "top"), px(back, "top") + 16, delta=0.1)
        self.assertAlmostEqual(px(band, "height"), px(back, "height") - 32, delta=0.1)

    def test_a_figure_in_a_card_type_with_a_band_draws_the_band(self):
        import pptx_pieces as p
        sl = slide()
        g, _ = p.figure(sl, "6", "volcanes", 72, 200, 500, lk=p.look(fill="F2F3F5", r=4, edge=("left", "C2410C", 8)))
        self.assertIn("borde", self.parts(g))

    def test_when_one_icon_cannot_be_drawn_no_card_carries_an_icon_nor_its_space(self):
        import pptx_icons
        import pptx_pieces as p
        saved = pptx_icons.CHOSEN, pptx_icons.FOLDER
        self.addCleanup(lambda: setattr(pptx_icons, "CHOSEN", saved[0]) or setattr(pptx_icons, "FOLDER", saved[1]))
        pptx_icons.use_icons(ROOT / "tests" / "fixtures" / "showcase-icons" / "lucide")
        items = [{"titulo": "Lava", "texto": "Roca líquida", "icono": "flame"},
                 {"titulo": "Gas", "texto": "Invisible", "icono": "no-existe-este-icono"}]
        sl = slide()
        made, h = p.cards(sl, items, 72, 200, 1136, p.look(fill="F2F3F5"))
        plain, h0 = p.cards(slide(), [{k: v for k, v in it.items() if k != "icono"} for it in items], 72, 200, 1136,
                            p.look(fill="F2F3F5"))
        self.assertFalse([s.name for g in made for s in g.shapes if s.name.startswith("Ícono")])
        self.assertAlmostEqual(h, h0, delta=0.1)

    @unittest.skipUnless(shutil.which("rsvg-convert"), "icons are drawn with rsvg-convert")
    def test_cards_with_icons_draw_each_icon_at_the_top_and_the_text_under_it(self):
        import pptx_icons
        import pptx_pieces as p
        saved = pptx_icons.CHOSEN, pptx_icons.FOLDER
        self.addCleanup(lambda: setattr(pptx_icons, "CHOSEN", saved[0]) or setattr(pptx_icons, "FOLDER", saved[1]))
        pptx_icons.use_icons(ROOT / "tests" / "fixtures" / "showcase-icons" / "lucide")
        sl = slide()
        made, _ = p.cards(sl, [{"titulo": "Lava", "texto": "Roca líquida", "icono": "flame"},
                               {"titulo": "Gas", "texto": "Invisible", "icono": "wind"}], 72, 200, 1136,
                          p.look(fill="F2F3F5"))
        for g in made:
            icon = next(s for s in g.shapes if s.name.startswith("Ícono"))
            back = next(s for s in g.shapes if s.name.endswith("fondo"))
            text = next(s for s in g.shapes if s.name.endswith("texto"))
            self.assertGreaterEqual(px(text, "top"), px(icon, "top") + px(icon, "height"))
            self.assertGreater(px(icon, "top"), px(back, "top"))

    def test_a_figure_on_a_card_in_the_accent_draws_its_number_in_the_card_ink(self):
        import pptx_pieces as p
        sl = slide()
        g, _ = p.figure(sl, "6", "volcanes activos", 72, 200, 600, lk=p.look(fill="C2410C", ink="FFFFFF"))
        text = next(s for s in g.shapes if s.name.endswith("texto"))
        number = text._element.find(".//" + p.e.qn("a:srgbClr")).get("val")
        self.assertEqual(number, "FFFFFF")

    def test_on_an_inverted_slide_in_the_accent_the_pieces_draw_in_the_ink(self):
        import pptx_pieces as p
        sl = slide(fondo="invertido")
        made, _ = p.steps(sl, ["Uno", "Dos"], 72, 300, 1136)
        fill = made[0][1]._element.find(".//" + p.e.qn("a:srgbClr")).get("val")
        self.assertEqual(fill, "FFFFFF")


@unittest.skipUnless((FONTS / "Arial.ttf").exists(), "measured with the macOS Arial files")
class WayOuts(unittest.TestCase):
    """Each refusal of a piece, then its way out applied, then the piece drawn."""

    def refused(self, call, words):
        with self.assertRaises(ValueError) as cm:
            call()
        self.assertIn(words, str(cm.exception))

    def test_elook_way_out(self):
        import pptx_pieces as p
        slide()
        self.refused(lambda: p.look(), "sin relleno ni contorno")
        self.refused(lambda: p.look(fill="FFFFFF"), "mismo relleno que el fondo")
        self.refused(lambda: p.look(line=("1F2933", 2, (8, 6))), "trazo que PowerPoint no conoce")
        self.assertEqual(p.look(line=("1F2933", 2, "dash"))["line"][2], "dash")
        self.assertEqual(p.look(fill="FFFFFF", line=("1F2933", 2, None))["fill"], "FFFFFF")
        self.refused(lambda: p.look(fill="F2F3F5", edge=("right", "C2410C", 6)), "borde que no se entiende")
        self.assertEqual(p.look(fill="F2F3F5", edge=("bottom", "C2410C", 6))["edge"][0], "bottom")

    def test_eplace_way_out(self):
        import pptx_pieces as p
        sl = slide()
        self.refused(lambda: p.cards(sl, ["Una idea."] * 3, 72, 650, 1136, p.look(fill="F2F3F5")), "sale del área")
        made, _ = p.cards(sl, ["Una idea."] * 3, 72, 400, 1136, p.look(fill="F2F3F5"))
        self.assertEqual(len(made), 3)

    def test_eword_way_out(self):
        import pptx_pieces as p
        sl = slide()
        long_word = ["Electroencefalografistas"] * 4
        self.refused(lambda: p.cards(sl, long_word, 72, 200, 700, p.look(fill="F2F3F5")), "no entra en")
        made, _ = p.cards(sl, long_word, 72, 200, 1136, p.look(fill="F2F3F5"), cols=2)
        self.assertEqual(len(made), 4)

    def test_ecards_way_out(self):
        import pptx_pieces as p
        sl = slide()
        self.refused(lambda: p.cards(sl, [], 72, 200, 1136, p.look(fill="F2F3F5")), "al menos una")
        self.refused(lambda: p.cards(sl, [{"titulo": "Solo título"}], 72, 200, 1136, p.look(fill="F2F3F5")),
                     "sin «texto»")
        made, _ = p.cards(sl, [{"titulo": "Título", "texto": "Y su texto."}], 72, 200, 1136, p.look(fill="F2F3F5"))
        self.assertEqual(len(made), 1)
        self.refused(lambda: p.cards(sl, [{"texto": "Uno", "icono": "flame"}, {"texto": "Dos"}], 72, 400, 1136,
                                     p.look(fill="F2F3F5")), "todas llevan el suyo")
        made, _ = p.cards(sl, [{"texto": "Uno"}, {"texto": "Dos"}], 72, 400, 1136, p.look(fill="F2F3F5"))
        self.assertEqual(len(made), 2)

    def test_efigure_way_out(self):
        import pptx_pieces as p
        sl = slide()
        self.refused(lambda: p.figure(sl, "85%", "", 72, 200, 400), "necesita el número")
        self.refused(lambda: p.figure(sl, "1.250.000.000", "personas", 72, 200, 300, size=80), "no entra")
        g, _ = p.figure(sl, "1.250.000.000", "personas", 72, 200, 1000, size=80)
        self.assertTrue(g.name.startswith("Cifra"))

    def test_esteprow_way_out(self):
        import pptx_pieces as p
        sl = slide()
        self.refused(lambda: p.steps(sl, ["Solo uno"], 72, 300, 1136), "al menos 2")
        long = ["Un paso que se explica con muchas palabras para ver hasta dónde llega el texto debajo"] * 6
        self.refused(lambda: p.steps(sl, long, 72, 200, 1136), "acorte los textos o use menos pasos")
        made, _ = p.steps(sl, long[:2], 72, 200, 1136)
        self.assertEqual(len(made), 2)

    def test_elink_way_out(self):
        import pptx_pieces as p
        sl = slide()
        (a, b), _ = p.cards(sl, ["Uno.", "Dos."], 72, 200, 1136, p.look(fill="F2F3F5"), gap=24)
        self.refused(lambda: p.link(sl, a, b), "sepárelas")
        (a, b), _ = p.cards(sl, ["Uno.", "Dos."], 72, 420, 1136, p.look(fill="F2F3F5"), gap=120)
        self.assertGreater(p.link(sl, a, b).width, 0)

    def test_ecolor_way_out(self):
        import pptx_pieces as p
        first = slide()
        accent_card = p.look(fill="C2410C", r=8)    # a card type of the design, made on the light background
        sl = p.e.Sl(first.deck, dict(key="k2", tipo="contenido", titulo="T", fondo="invertido"), 2)
        self.refused(lambda: p.steps(sl, ["Uno", "Dos"], 72, 200, 1136, color="C2410C"), "es el del fondo")
        self.refused(lambda: p.cards(sl, ["Uno."], 72, 400, 600, accent_card), "no se vería")
        p.steps(sl, ["Uno", "Dos"], 72, 200, 1136, color="FFFFFF")
        made, _ = p.cards(sl, ["Uno."], 72, 400, 600, p.look(fill="C2410C", line=("FFFFFF", 2, None)))
        self.assertEqual(len(made), 1)
        # text the colour of its own card: on this slide the ink is white, and so is the card
        white = p.look(fill="FFFFFF", r=8)
        self.refused(lambda: p.cards(sl, [{"titulo": "Causa", "texto": "Uno"}], 72, 400, 600, white),
                     "color de su relleno")
        self.refused(lambda: p.figure(sl, "6", "volcanes", 72, 400, 600, lk=white), "color de su relleno")
        dark_ink = p.look(fill="FFFFFF", r=8, ink="1F2933", title_ink="1F2933")
        made, _ = p.cards(sl, [{"titulo": "Causa", "texto": "Uno"}], 72, 400, 600, dark_ink)
        self.assertEqual(len(made), 1)
        g, _ = p.figure(sl, "6", "volcanes", 72, 400, 600, lk=dark_ink)
        self.assertTrue(g.name.startswith("Cifra"))


if __name__ == "__main__":
    unittest.main()
