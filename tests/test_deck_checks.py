"""Tests for the deck rules of the quality round in scripts/pptx_checks.py (Q5, Q6, Q7, Q9, Q10, Q11, Q13, Q15, Q16, Q17).

Run: PROFE_NAKAMA_NO_REPORTS=1 <the plugin's Python> -m unittest discover -s tests
"""
import os
os.environ["PROFE_NAKAMA_NO_REPORTS"] = "1"   # no test ever reaches the creator's form
import io
import sys
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "plugins" / "profe-nakama" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from PIL import Image  # noqa: E402
from pptx import Presentation  # noqa: E402
from pptx.enum.shapes import MSO_SHAPE  # noqa: E402
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN  # noqa: E402
from pptx.util import Pt  # noqa: E402

import pptx_checks as c  # noqa: E402

FONTS = Path("/System/Library/Fonts/Supplemental")
PX = 9525


def deck():
    prs = Presentation()
    prs.slide_width, prs.slide_height = 1280 * PX, 720 * PX
    return prs


def slide(prs):
    return prs.slides.add_slide(prs.slide_layouts[6])


def text(sl, name, t, x, y, w, h, size=20):
    tb = sl.shapes.add_textbox(x * PX, y * PX, w * PX, h * PX)
    tb.name = name
    tb.text_frame.text = t
    for r in tb.text_frame.paragraphs[0].runs:
        r.font.size = Pt(size)
        r.font.name = "Arial"
    return tb


def box(sl, name, x, y, w, h, shape=MSO_SHAPE.RECTANGLE):
    s = sl.shapes.add_shape(shape, x * PX, y * PX, w * PX, h * PX)
    s.name = name
    return s


def picture(sl, x, y, w, h, px=(1200, 900)):
    buf = io.BytesIO()
    Image.new("RGB", px, (200, 200, 200)).save(buf, "PNG")
    buf.seek(0)
    return sl.shapes.add_picture(buf, x * PX, y * PX, w * PX, h * PX)


class Cover(unittest.TestCase):
    def test_cover_holds_only_unit_and_teacher(self):
        prs = deck()
        sl = slide(prs)
        text(sl, "Título", "Redes domésticas seguras", 100, 200, 600, 100, 40)
        text(sl, "Campo", "ESPECIALIDAD", 100, 380, 500, 36)
        text(sl, "Campo", "NIVEL", 100, 460, 500, 36)
        self.assertEqual(len(c.check_cover(prs)), 2)
        prs = deck()
        sl = slide(prs)
        text(sl, "Título", "Redes domésticas seguras", 100, 200, 600, 100, 40)
        text(sl, "Campo", "DOCENTE", 100, 380, 500, 36)
        self.assertEqual(c.check_cover(prs), [])


class Thanks(unittest.TestCase):
    def test_thanks_slide_holds_only_the_thanks_and_the_teacher(self):
        prs = deck()
        sl = slide(prs)
        text(sl, "Rótulo", "FIN DE LA SESIÓN", 100, 100, 400, 40)
        text(sl, "Título", "Muchas gracias", 100, 300, 500, 100, 54)
        text(sl, "Subtítulo", "Redes domésticas seguras", 100, 500, 500, 40)
        self.assertTrue(c.check_thanks(prs))
        prs = deck()
        sl = slide(prs)
        text(sl, "Título", "Muchas gracias", 100, 300, 500, 100, 54)
        text(sl, "Subtítulo", "Nombre del docente", 100, 500, 500, 40)
        self.assertEqual(c.check_thanks(prs), [])


class Tables(unittest.TestCase):
    def grid(self, sl, heights, dot_row=None):
        y = 150
        for k, h in enumerate(heights):
            for col, x in enumerate((72, 472)):
                box(sl, "Celda", x, y, 396, h)
            if k == dot_row:
                box(sl, "LED", 840, y + h // 2 - 7, 14, 14, MSO_SHAPE.OVAL)
            y += h + 4

    def test_body_rows_have_equal_height(self):
        prs = deck()
        self.grid(slide(prs), [56, 88, 56, 88])
        self.assertTrue(c.check_table_rows(prs))
        prs = deck()
        self.grid(slide(prs), [58, 92, 92, 92])
        self.assertEqual(c.check_table_rows(prs), [])

    def test_a_lone_decorative_dot_in_a_table_is_reported(self):
        prs = deck()
        self.grid(slide(prs), [58, 58, 58, 58], dot_row=3)
        self.assertTrue(c.check_stray_dots(prs))
        prs = deck()
        self.grid(slide(prs), [58, 58, 58, 58])
        self.assertEqual(c.check_stray_dots(prs), [])


class ImageAndCard(unittest.TestCase):
    def test_an_image_and_a_single_card_side_by_side_share_height(self):
        prs = deck()
        sl = slide(prs)
        picture(sl, 712, 124, 496, 500)
        box(sl, "Fondo barra", 72, 124, 600, 364)
        self.assertTrue(c.check_image_card(prs))
        prs = deck()
        sl = slide(prs)
        picture(sl, 712, 124, 496, 500)
        box(sl, "Fondo barra", 72, 124, 600, 500)
        self.assertEqual(c.check_image_card(prs), [])

    def beside_a_card(self, holder, card_h=240):
        """A 360x240 photo at (700, 200), alone or with a holder, and a text card at its left."""
        prs = deck()
        sl = slide(prs)
        if holder == "bezel":    # a photo delivered with the old bezel: its picture sits 7 px inside the box
            box(sl, "Marco de foto", 700, 200, 360, 240)
            picture(sl, 707, 207, 346, 226)
        elif holder == "card":   # a wide card behind the photo, with room for more than the photo
            box(sl, "Fondo foto", 600, 100, 640, 480)
            picture(sl, 700, 200, 360, 240)
        else:
            picture(sl, 700, 200, 360, 240)
        box(sl, "Tarjeta de texto", 72, 200, 480, card_h)
        return prs

    def test_a_photo_on_a_wide_card_is_its_own_frame_and_is_compared_with_the_card_beside_it(self):
        self.assertEqual(c.check_image_card(self.beside_a_card("card")), [])
        self.assertTrue(c.check_image_card(self.beside_a_card("card", card_h=300)))

    def test_a_photo_with_the_old_bezel_still_has_the_bezel_as_its_frame(self):
        prs = self.beside_a_card("bezel")
        pic = next(s for s in prs.slides[0].shapes if s.shape_type == 13)
        self.assertEqual(c._frame_of(prs.slides[0], pic).name, "Marco de foto")
        self.assertEqual(c.check_image_card(prs), [])

    def test_the_image_beside_a_card_check_gives_the_same_verdict_with_and_without_the_bezel(self):
        for card_h in (240, 300):
            self.assertEqual(bool(c.check_image_card(self.beside_a_card("bezel", card_h))),
                             bool(c.check_image_card(self.beside_a_card("bare", card_h))), card_h)

    def photo(self, made_from):
        import numpy as np
        detail = Image.fromarray(np.random.default_rng(1).integers(0, 255, (made_from[1], made_from[0], 3), dtype=np.uint8))
        buf = io.BytesIO()
        detail.resize((1200, 900), Image.BICUBIC).save(buf, "PNG")
        buf.seek(0)
        prs = deck()
        slide(prs).shapes.add_picture(buf, 100 * PX, 100 * PX, 600 * PX, 450 * PX)
        return prs

    def test_a_photo_enlarged_from_a_small_one_is_reported(self):
        self.assertEqual(len(c.check_image_sharpness(self.photo((150, 112)))), 1)

    def test_a_sharp_photo_passes(self):
        self.assertEqual(c.check_image_sharpness(self.photo((1200, 900))), [])

    def test_her_picture_is_never_judged_for_resolution_or_sharpness(self):
        """It is hers: the program does not judge what she put in (it keeps the checks for the plugin's own photos)."""
        for name, expected in (("Imagen: foto", True), ("Imagen del docente: foto", False)):
            prs = deck()
            picture(slide(prs), 100, 100, 546, 594, px=(440, 479)).name = name
            self.assertEqual(bool(c.check_image_resolution(prs)), expected, name)
            prs = self.photo((150, 112))
            next(s for s in prs.slides[0].shapes if s.shape_type == 13).name = name
            self.assertEqual(bool(c.check_image_sharpness(prs)), expected, name)

    def test_low_resolution_images_are_reported(self):
        prs = deck()
        picture(slide(prs), 100, 100, 546, 594, px=(440, 479))
        self.assertTrue(c.check_image_resolution(prs))
        prs = deck()
        picture(slide(prs), 100, 100, 546, 594, px=(1200, 1300))
        self.assertEqual(c.check_image_resolution(prs), [])


class Emphasis(unittest.TestCase):
    def test_no_sentence_is_larger_than_the_title(self):
        prs = deck()
        sl = slide(prs)
        text(sl, "Título", "¿Qué es el DHCP?", 72, 44, 1136, 66, 34)
        text(sl, "Texto", "La dirección se presta por un tiempo", 72, 200, 1136, 100, 36)
        self.assertTrue(c.check_emphasis(prs))
        prs = deck()
        sl = slide(prs)
        text(sl, "Título", "¿Qué es el DHCP?", 72, 44, 1136, 66, 34)
        text(sl, "Cifra", "500 000", 72, 200, 600, 100, 54)
        self.assertEqual(c.check_emphasis(prs), [])


class Repetition(unittest.TestCase):
    def test_the_same_closing_bar_on_many_slides_is_reported(self):
        prs = deck()
        for _ in range(6):
            sl = slide(prs)
            text(sl, "Título", "Un título", 72, 44, 1136, 66, 34)
            box(sl, "Fondo barra", 72, 609, 1136, 84)
        self.assertTrue(c.check_repeated_closing(prs))
        prs = deck()
        for k in range(6):
            sl = slide(prs)
            text(sl, "Título", "Un título", 72, 44, 1136, 66, 34)
            if k == 0:
                box(sl, "Fondo barra", 72, 609, 1136, 84)
        self.assertEqual(c.check_repeated_closing(prs), [])


class SlideCounts(unittest.TestCase):
    def build(self, per_theme):
        prs = deck()
        text(slide(prs), "Título", "Portada", 72, 200, 600, 100, 40)
        for n, k in enumerate(per_theme, 1):
            text(slide(prs), "Número", str(n), 72, 51, 150, 150, 88)
            for _ in range(k):
                text(slide(prs), "Título", "Contenido", 72, 44, 1136, 66, 34)
        text(slide(prs), "Título", "Muchas gracias", 72, 300, 600, 100, 54)
        return prs

    def test_per_theme_and_per_outcome_ranges(self):
        self.assertTrue(c.check_slide_counts(self.build([1, 5])))                       # theme 1 below 2 (nota 127)
        self.assertEqual(c.check_slide_counts(self.build([3, 5]), {1: [1, 2]}), [])        # 3: no per-theme range any more
        self.assertEqual(c.check_slide_counts(self.build([10, 3, 3]), {1: [1, 2, 3]}), [])  # a wide theme takes more
        self.assertTrue(c.check_slide_counts(self.build([15, 2, 2]), {1: [1, 2, 3]}))      # 19 with 3 themes: only if approved
        self.assertEqual(c.check_slide_counts(self.build([5, 5, 5]), {1: [1, 2, 3]}), [])  # 8 to 16: no question (N7)
        self.assertEqual(c.check_slide_counts(self.build([4, 4]), {1: [1, 2]}), [])        # 8: still inside
        self.assertTrue(c.check_slide_counts(self.build([9, 8]), {1: [1, 2]}))             # 17 with 2 themes: only if approved
        self.assertEqual(c.check_slide_counts(self.build([6, 6, 5]), {1: [1, 2, 3]}), [])  # 17 with 3 themes: inside 8 to 18
        self.assertTrue(c.check_slide_counts(self.build([4]), {1: [1]}))                   # 4: only if approved
        self.assertEqual(c.check_slide_counts(self.build([5, 6]), {1: [1, 2]}), [])

    def test_the_outcome_range_follows_how_many_themes_it_has(self):
        """Nota 127, the table: 3 themes pass up to 18 without asking, 6 themes up to 30, and the unit aims at 100."""
        self.assertEqual(c.check_slide_counts(self.build([12, 3, 3]), {1: [1, 2, 3]}), [])        # 18 with 3 themes
        self.assertTrue(c.check_slide_counts(self.build([13, 3, 3]), {1: [1, 2, 3]}))             # 19: only if approved
        self.assertEqual(c.check_slide_counts(self.build([5] * 6), {1: [1, 2, 3, 4, 5, 6]}), [])  # 30 with 6 themes
        self.assertTrue(c.check_slide_counts(self.build([10] * 4), {1: [1, 2, 3, 4]}))            # 40 with 4 themes
        twelve = {ra: [ra] for ra in range(1, 9)}                                                  # 8 outcomes of 1 theme
        self.assertEqual(c.check_slide_counts(self.build([12] * 8), twelve), [])                   # 96: inside the aim
        found = c.check_slide_counts(self.build([14] * 8), twelve)                                 # 112: past 110
        self.assertTrue(any("110" in f[2] for f in found), found)
        found = c.check_slide_counts(self.build([13] * 8), twelve)                                 # 104: only if justified
        self.assertTrue(any("100" in f[2] for f in found), found)

    def test_every_theme_at_the_maximum_is_reported(self):
        self.assertTrue(c.check_slide_counts(self.build([6, 6, 6, 6])))


@unittest.skipUnless((FONTS / "Arial.ttf").exists(), "the gate measures with the macOS Arial files")
class TeacherSlides(unittest.TestCase):
    """Nota 106.3: the gate on a change in place counts only the plugin's slides in its deck-wide checks."""

    def test_a_slide_the_teacher_added_does_not_count_in_the_gate_deck_wide_checks(self):
        import shutil
        import tempfile
        import ownership
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        path = tmp / "d.pptx"
        SlideCounts.build(None, [5, 6, 6]).save(path)   # themes of 5, 6 and 6 content slides
        plugin = set(ownership.units(path))
        prs = Presentation(str(path))
        text(slide(prs), "Título", "Kahoot 1", 72, 44, 1136, 66, 34)   # the teacher adds a quiz slide to theme 1: 6, 6, 6
        ids = prs.slides._sldIdLst
        ids.insert(7, ids[-1])
        prs.slides[2].shapes[0].text_frame.text = "Contenido corregido"   # this fix changes a slide of theme 1
        prs.save(path)
        changed = set(ownership.units(path)) - plugin - {ownership.slide_hash(prs.slides[7])}
        self.assertEqual(len(changed), 1)

        def copied(own):
            report = dict(c.deck_report(path, FONTS, scope=changed, own=own))
            return [pr for pr in report["Cantidad de diapositivas"] if pr[1] == "presentación"]
        self.assertEqual(copied(plugin | changed), [])
        self.assertTrue(copied(set(ownership.units(path))))   # had the plugin made it, every theme would be at 6: copied

    def _photos_swapped(self, per_theme, teacher, fixed=None):
        """A delivered deck where the teacher changed the slides at `teacher` (deck positions from 0, as when swapping a
        pending photo) and a fix changed the one at `fixed`: (path, plugin units before, units this fix made)."""
        import shutil
        import tempfile
        import ownership
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        path = tmp / "d.pptx"
        SlideCounts.build(None, per_theme).save(path)
        plugin = set(ownership.units(path))
        prs = Presentation(str(path))
        for k, n in enumerate(teacher):
            prs.slides[n].shapes[0].text_frame.text = f"Foto del docente {k}"
        if fixed is not None:
            prs.slides[fixed].shapes[0].text_frame.text = "Contenido corregido"
        prs.save(path)
        made = {ownership.slide_hash(prs.slides[fixed])} if fixed is not None else set()
        return path, plugin, made

    def test_slides_the_teacher_changed_still_count_toward_the_theme_minimum(self):
        """Nota 130 (P8, B1): themes of 3, 3 and 3; the teacher swaps the photo of two slides of theme 1 and a fix
        changes the third. Theme 1 still has 3 content slides: no «al menos 2» finding."""
        path, plugin, made = self._photos_swapped([3, 3, 3], teacher=[2, 3], fixed=4)
        report = dict(c.deck_report(path, FONTS, scope=made, own=plugin | made))
        self.assertEqual([pr for pr in report["Cantidad de diapositivas"] if pr[1] == "tema 1"], [])

    def test_a_theme_really_below_the_minimum_is_still_reported(self):
        """Nota 130: counting every slide never hides a theme that has fewer than 2 in the whole deck."""
        path, plugin, made = self._photos_swapped([1, 3, 3], teacher=[], fixed=2)
        report = dict(c.deck_report(path, FONTS, scope=made, own=plugin | made))
        self.assertTrue([pr for pr in report["Cantidad de diapositivas"] if pr[1] == "tema 1"])


class TeacherSlidesInDiagnosis(unittest.TestCase):
    """Nota 130 (P8, B1): chopper counts every slide to see whether any are missing, and only the plugin's to see
    whether there are too many."""

    def _delivered(self, per_theme, teacher=(), added=0):
        import shutil
        import tempfile
        import ownership
        import stamp
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        path = tmp / "d.pptx"
        SlideCounts.build(None, per_theme).save(path)
        stamp.apply(path, "presentacion")
        ownership.write_record(path, ownership.units(path))
        prs = Presentation(str(path))
        for k, n in enumerate(teacher):
            prs.slides[n].shapes[0].text_frame.text = f"Foto del docente {k}"
        ids = prs.slides._sldIdLst
        for k in range(added):   # the teacher adds slides to theme 1, right after its section slide
            text(slide(prs), "Título", f"Kahoot {k}", 72, 44, 1136, 66, 34)
            ids.insert(2, ids[-1])
        prs.save(path)
        return path

    def counts(self, path, outcomes):
        import diagnosis
        found = diagnosis.document_findings(path, "presentación", 1, {"outcomes": outcomes})
        return [f["detalle"] for f in found if "cantidad de diapositivas" in f["detalle"]]

    def test_photos_the_teacher_swapped_do_not_make_slides_missing(self):
        path = self._delivered([5, 5], teacher=[2, 3, 4, 5, 6])   # every slide of theme 1 got the teacher's photo
        self.assertEqual(self.counts(path, {1: [1, 2]}), [])

    def test_slides_the_teacher_added_never_make_too_many(self):
        path = self._delivered([8, 8], added=6)   # 16 of the plugin (inside 8 to 16) plus 6 of the teacher
        self.assertEqual(self.counts(path, {1: [1, 2]}), [])

    def test_too_many_slides_of_the_plugin_are_still_reported(self):
        path = self._delivered([9, 9])   # 18 of the plugin with 2 themes: past 16
        self.assertTrue(self.counts(path, {1: [1, 2]}))


@unittest.skipUnless((FONTS / "Arial.ttf").exists(), "the glyph check measures with the macOS Arial files")
def words(n):
    return " ".join(f"palabra{i}" for i in range(n))


class TextLoad(unittest.TestCase):
    """Text per slide (slide-design.md): 90 words at most, no table beside half a slide of text, one content size."""

    def test_more_than_90_words_under_the_title_are_reported(self):
        # creator, 2026-12-01: «subamos el tope a 90 palabras» (nota 32: a ceiling, never a target)
        prs = deck()
        sl = slide(prs)
        text(sl, "Título", words(10), 72, 40, 1100, 60, 34)
        text(sl, "Texto", words(50), 72, 150, 560, 300, 22)
        text(sl, "Tarjeta", words(41), 700, 150, 500, 300, 22)
        self.assertEqual([f[2] for f in c.check_text_load(prs)], ["91 palabras sin contar el título: máximo 90"])

    def test_90_words_pass(self):
        prs = deck()
        text(slide(prs), "Texto", words(90), 72, 150, 560, 400, 22)
        self.assertEqual(c.check_text_load(prs), [])

    def table_slide(self, n_words, rows):
        prs = deck()
        sl = slide(prs)
        text(sl, "Texto", words(n_words), 72, 150, 560, 200, 22)
        sl.shapes.add_table(rows, 2, 700 * PX, 150 * PX, 500 * PX, rows * 40 * PX)
        return [f[2] for f in c.check_text_beside_table(prs)]

    def test_a_table_beside_half_a_slide_of_text_is_reported(self):
        self.assertEqual(self.table_slide(40, 3), ["40 palabras de texto y una tabla: va en dos diapositivas"])

    def test_a_one_row_table_or_less_text_passes(self):
        self.assertEqual(self.table_slide(40, 2), [])
        self.assertEqual(self.table_slide(39, 3), [])

    def content(self, *sizes, name="Texto"):
        prs = deck()
        for z in sizes:
            text(slide(prs), name, words(20), 72, 150, 560, 300, z)
        return [f[2] for f in c.check_content_size(prs)]

    def test_content_in_one_size_from_20_passes(self):
        self.assertEqual(self.content(22, 22, 22), [])
        self.assertEqual(self.content(20, 20), [])

    def test_content_in_another_size_than_the_rest_is_reported(self):
        self.assertEqual(self.content(22, 20, 22), ["texto de contenido a 20 pt; el resto va a 22 pt"])

    def test_content_under_20_points_is_reported(self):
        self.assertEqual(self.content(18, 18), ["texto de contenido a 18 pt: mínimo 20"] * 2)

    def test_notes_titles_and_short_labels_play_by_their_own_rules(self):
        prs = deck()
        sl = slide(prs)
        text(sl, "Texto", words(20), 72, 150, 560, 300, 22)
        text(sl, "Nota al pie", words(20), 72, 500, 900, 80, 18)
        text(sl, "Título", words(16), 72, 40, 1100, 80, 34)
        text(sl, "Etiqueta", words(3), 700, 150, 200, 40, 16)
        self.assertEqual(c.check_content_size(prs), [])


class AnimationRules(unittest.TestCase):
    """Creator, 2026-11-02 (notes L343-344, L459-465): every shape animated, a connector with its element, a visible
    pause in automatic chains, one click per sibling with text, side notes never in the middle of a series."""

    def builds(self, sl, steps):
        sys.path.insert(0, str(Path(c.__file__).parent))
        import pptx_engine
        pptx_engine.add_builds(sl, [dict(trig=t, kind=None, shapes=list(shapes)) for t, shapes in steps])

    def cards(self, n=3, words="Una frase que el docente lee y explica"):
        prs = deck()
        sl = slide(prs)
        title = text(sl, "Título", "Habilidades", 72, 40, 600, 50, 36)
        cards = [text(sl, f"Tarjeta {k}", words, 72 + k * 380, 200, 340, 120) for k in range(n)]
        return prs, sl, title, cards

    def test_a_visible_shape_without_animation_is_reported(self):
        prs, sl, title, cards = self.cards()
        self.builds(sl, [("auto", [title, cards[0]]), ("click", [cards[1]])])
        self.assertEqual([(f[1], f[2]) for f in c.check_unanimated(prs)], [("Tarjeta 2", "forma visible sin animación")])

    def test_every_shape_animated_passes(self):
        prs, sl, title, cards = self.cards()
        self.builds(sl, [("auto", [title, cards[0]]), ("click", [cards[1]]), ("click", [cards[2]])])
        self.assertEqual(c.check_unanimated(prs), [])

    def test_siblings_with_text_sharing_a_click_are_reported(self):
        prs, sl, title, cards = self.cards()
        self.builds(sl, [("auto", [title, cards[0]]), ("click", [cards[1], cards[2]])])
        found = c.check_siblings_per_click(prs)
        self.assertEqual([f[2] for f in found], ["entra en el mismo clic que «Tarjeta 1»: cada idea nueva va en su clic"])

    def test_one_click_per_sibling_passes(self):
        # way out «siblings»: the slide above, each new idea now on its own click («clic») ...
        prs, sl, title, cards = self.cards()
        self.builds(sl, [("auto", [title, cards[0]]), ("click", [cards[1]]), ("click", [cards[2]])])
        self.assertEqual(c.check_siblings_per_click(prs), [])
        # ... or, when the third depends on the second (the practice after its error), planned «tras» after it
        prs, sl, title, cards = self.cards()
        for card, word in ((cards[0], "auto"), (cards[1], "clic"), (cards[2], "tras")):
            c.mark_step(card._element, word)
        self.builds(sl, [("auto", [title, cards[0]]), ("click", [cards[1], cards[2]])])
        self.assertEqual(c.check_siblings_per_click(prs), [])

    def test_two_new_ideas_entering_with_the_slide_are_reported(self):
        # nota 57: «entran "preparación" y "escucha activa" de entrada, cuando solo deberia llegar hasta preparación»
        prs, sl, title, cards = self.cards()
        for card, word in ((cards[0], "auto"), (cards[1], "auto"), (cards[2], "clic")):
            c.mark_step(card._element, word)
        self.builds(sl, [("auto", [title, cards[0], cards[1]]), ("click", [cards[2]])])
        self.assertEqual([f[2] for f in c.check_siblings_per_click(prs)],
                         ["entra al entrar a la diapositiva que «Tarjeta 0»: cada idea nueva va en su clic"])

    def test_a_planned_dependent_sibling_may_follow_in_the_same_click(self):
        # nota 57: «una vez que se muestra un error, se anime automáticamente tras el error la flecha y práctica»
        prs, sl, title, cards = self.cards()
        for card, word in ((cards[0], "auto"), (cards[1], "clic"), (cards[2], "tras")):
            c.mark_step(card._element, word)
        self.builds(sl, [("auto", [title, cards[0]]), ("click", [cards[1], cards[2]])])
        self.assertEqual(c.check_siblings_per_click(prs), [])
        self.assertEqual(c.check_build_plan(prs), [])

    def test_a_dependent_sibling_after_its_arrow_may_follow_in_the_same_click(self):
        # review R3-001: a «tras» step listed arrow first, then its card (the practice after its error): the card is
        # marked «parte» and still belongs to the «tras» step
        from pptx.enum.shapes import MSO_CONNECTOR
        prs, sl, title, cards = self.cards()
        arrow = sl.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, 100 * PX, 100 * PX, 200 * PX, 100 * PX)
        arrow.name = "~Flecha"
        for shape, word in ((cards[0], "auto"), (cards[1], "clic"), (arrow, "tras"), (cards[2], "parte")):
            c.mark_step(shape._element, word)
        self.builds(sl, [("auto", [title, cards[0]]), ("click", [cards[1], arrow, cards[2]])])
        self.assertEqual(c.check_siblings_per_click(prs), [])
        self.assertEqual(c.check_build_plan(prs), [])

    def test_a_clic_step_with_a_parte_sibling_is_still_reported(self):
        # verifier of R3-001: a «parte» takes its step's word, so two new ideas in one «clic» step stay a finding
        prs, sl, title, cards = self.cards()
        for card, word in ((cards[0], "auto"), (cards[1], "clic"), (cards[2], "parte")):
            c.mark_step(card._element, word)
        self.builds(sl, [("auto", [title, cards[0]]), ("click", [cards[1], cards[2]])])
        self.assertEqual([f[2] for f in c.check_siblings_per_click(prs)],
                         ["entra en el mismo clic que «Tarjeta 1»: cada idea nueva va en su clic"])

    def test_a_build_that_follows_its_plan_passes(self):
        prs, sl, title, cards = self.cards()
        for card, word in ((cards[0], "auto"), (cards[1], "clic"), (cards[2], "clic")):
            c.mark_step(card._element, word)
        self.builds(sl, [("auto", [title, cards[0]]), ("click", [cards[1]]), ("click", [cards[2]])])
        self.assertEqual(c.check_build_plan(prs), [])

    def test_a_build_that_differs_from_its_plan_is_reported(self):
        prs, sl, title, cards = self.cards()
        extra = text(sl, "Suelto", "Un texto que el docente agregó", 72, 500, 600, 50)
        for card, word in ((cards[0], "clic"), (cards[1], "auto"), (cards[2], "tras")):
            c.mark_step(card._element, word)
        self.builds(sl, [("auto", [title, cards[0]]), ("click", [cards[1]]), ("click", [cards[2], extra])])
        self.assertEqual([(f[1], f[2]) for f in c.check_build_plan(prs)], [
            ("Tarjeta 0", "el plan le da su propio clic y no lo tiene"),
            ("Tarjeta 1", "el plan la hace entrar sola al empezar y entra con un clic"),
            ("Tarjeta 2", "el plan la hace entrar sola tras la anterior y pide un clic propio")])
        # «Suelto», unlisted, is the teacher's own: what the teacher adds is approved, never reported

    def test_the_plan_mark_holds_its_word(self):
        # the file format needs one element inside every extension; PowerPoint repairs an empty one
        prs, sl, title, cards = self.cards()
        c.mark_step(cards[0]._element, "clic")
        ext = cards[0]._element.find(".//{http://schemas.openxmlformats.org/drawingml/2006/main}ext")
        self.assertEqual([(ch.tag, ch.text) for ch in ext], [("{urn:profe-nakama:plan}paso", "clic")])
        self.assertEqual(c.step_mark(cards[0]), "clic")

    def hub(self, centre_first=True, lengths=(100, 100, 100), marked=True):
        from pptx.enum.shapes import MSO_CONNECTOR
        prs = deck()
        sl = slide(prs)
        centre = box(sl, "Centro", 560, 300, 160, 100)
        cards, lines = [], []
        for k, (dx, dy) in enumerate(((-1, 0), (1, 0), (0, 1))):
            gap = lengths[k]
            x0 = 640 + dx * 80 if dx else 640
            y0 = 350 + dy * 50 if dy else 350
            x1, y1 = x0 + dx * gap, y0 + dy * gap
            ln = sl.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, int(x0 * PX), int(y0 * PX), int(x1 * PX), int(y1 * PX))
            ln.name = f"~Línea {k}"
            cx = x1 - 80 if dx < 0 else x1 if dx > 0 else x1 - 80
            cy = y1 - 30 if dy == 0 else y1
            cards.append(box(sl, f"Tarjeta {k}", cx, cy, 80 if dx else 160, 60))
            lines.append(ln)
        order = [centre, lines[0], cards[0]] if centre_first else [lines[0], cards[0], centre]
        if marked:
            c.mark_step(centre._element if centre_first else cards[0]._element, "auto")
        self.builds(sl, [("auto", order), ("click", [lines[1], cards[1]]), ("click", [lines[2], cards[2]])])
        return prs

    def test_a_centre_entering_after_its_cards_is_reported(self):
        # nota 48: «el circulo del centro se anima antes que la ultima card … el centro debería ser lo primero»
        self.assertEqual([(f[1], f[2]) for f in c.check_hub_first(self.hub(centre_first=False))],
                         [("Centro", "el centro entra después de «Tarjeta 0»: entra primero, y enseguida la primera tarjeta")])

    def test_lines_of_different_length_to_a_centre_are_reported(self):
        # nota 48: «lineas de diferentes tamaños, lineas apuntando a un centro ausente»
        found = c.check_hub_first(self.hub(lengths=(60, 100, 140)))
        self.assertEqual([f[2] for f in found], ["las líneas hacia el centro son de distinto largo: iguales, o ninguna"])

    def test_a_centre_first_with_even_lines_passes(self):
        self.assertEqual(c.check_hub_first(self.hub()), [])

    def test_a_slide_made_before_plans_is_never_judged_as_a_centre(self):
        # creator, 2026-12-06: the teacher's earlier slides are kept as they are and never stop the delivery
        self.assertEqual(c.check_hub_first(self.hub(centre_first=False, lengths=(60, 100, 140), marked=False)), [])

    def test_a_result_the_inputs_converge_on_is_not_a_centre(self):
        # verifier 4b: three inputs on the left with arrows into a «Resultado» that enters last
        from pptx.enum.shapes import MSO_CONNECTOR
        prs = deck()
        sl = slide(prs)
        result = box(sl, "Resultado", 900, 300, 200, 100)
        steps = []
        for k in range(3):
            card = box(sl, f"Entrada {k}", 200, 150 + k * 150, 200, 100)
            ln = sl.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, 400 * PX, (200 + k * 150) * PX, 900 * PX, 350 * PX)
            ln.name = f"~Flecha {k}"
            c.mark_step(card._element, "auto" if k == 0 else "clic")
            steps.append([card, ln])
        c.mark_step(result._element, "clic")
        self.builds(sl, [("auto", steps[0]), ("click", steps[1]), ("click", steps[2]), ("click", [result])])
        self.assertEqual(c.check_hub_first(prs), [])

    def test_a_note_in_the_middle_of_a_series_is_reported(self):
        prs, sl, title, cards = self.cards()
        note = text(sl, "Nota", "El dinero de terceros tiene un costo", 72, 500, 900, 60)
        self.builds(sl, [("auto", [title, cards[0]]), ("click", [cards[1]]), ("click", [note]), ("click", [cards[2]])])
        self.assertEqual([(f[1], f[2]) for f in c.check_note_in_series(prs)],
                         [("Nota", "una nota interrumpe la serie: va después del texto que complementa o al final")])

    def test_a_note_at_the_end_passes(self):
        prs, sl, title, cards = self.cards()
        note = text(sl, "Nota", "El dinero de terceros tiene un costo", 72, 500, 900, 60)
        self.builds(sl, [("auto", [title, cards[0]]), ("click", [cards[1]]), ("click", [cards[2]]), ("click", [note])])
        self.assertEqual(c.check_note_in_series(prs), [])

    def connected(self, arrow_step):
        from pptx.enum.shapes import MSO_CONNECTOR
        prs = deck()
        sl = slide(prs)
        a = box(sl, "Caja 1", 72, 100, 100, 50)
        b = box(sl, "Caja 2", 300, 100, 100, 50)
        ar = sl.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, int(176 * PX), int(125 * PX), int(296 * PX), int(125 * PX))
        ar.name = "~Enlace"
        steps = [("auto", [a]), ("click", [ar, b])] if arrow_step == "with" else [("auto", [a]), ("click", [ar]), ("click", [b])]
        self.builds(sl, steps)
        return prs

    def test_a_connector_in_another_step_than_its_element_is_reported(self):
        found = c.check_connector_step(self.connected("apart"))
        self.assertEqual([f[2] for f in found], ["el conector entra en otro paso que «Caja 2», a donde lleva"])

    def test_a_connector_with_its_element_passes(self):
        self.assertEqual(c.check_connector_step(self.connected("with")), [])

    def test_a_chain_without_a_pause_is_reported_and_the_engine_chain_passes(self):
        prs, sl, title, cards = self.cards()
        self.builds(sl, [("auto", [title, cards[0], cards[1], cards[2]])])
        self.assertEqual(c.check_chain_pause(prs), [])
        for cond in sl._element.iter("{http://schemas.openxmlformats.org/presentationml/2006/main}cond"):
            if cond.get("delay", "").isdigit() and int(cond.get("delay")) > 0:
                cond.set("delay", "0")     # everything at once
        self.assertTrue(c.check_chain_pause(prs))


class TypeAndGeometry(unittest.TestCase):
    """Creator, 2026-11-02 (notes L431, L466-468): a fixed type scale, card numbers at the same height, geometric
    cycle arrows."""

    def test_more_than_five_text_styles_on_a_slide_are_reported(self):
        prs = deck()
        sl = slide(prs)
        text(sl, "Título", "La cultura emprendedora", 72, 40, 900, 50, 34)
        for k, size in enumerate((18, 20, 22, 26)):
            text(sl, f"Texto {k}", "Una frase de contenido", 72, 120 + k * 60, 900, 50, size)
        found = c.check_type_scale(prs)
        self.assertEqual(len(found), 1)
        self.assertTrue(found[0][2].startswith("5 estilos de letra en la diapositiva (máximo 4)"))

    def test_bold_inside_the_text_is_not_another_style(self):
        prs = deck()
        sl = slide(prs)
        text(sl, "Título", "La cultura emprendedora", 72, 40, 900, 50, 34)
        text(sl, "Idea", "Una idea destacada", 72, 110, 900, 50, 26)
        body = text(sl, "Texto", "Una frase de contenido", 72, 180, 900, 50, 22)
        run = body.text_frame.paragraphs[0].add_run()
        run.text, run.font.bold, run.font.size, run.font.name = " con una parte en negrita", True, Pt(22), "Arial"
        text(sl, "Rótulo", "Un rótulo corto aquí", 72, 260, 900, 50, 18)
        self.assertEqual(c.check_type_scale(prs), [])

    def test_a_highlight_almost_as_big_as_the_title_is_reported(self):
        prs = deck()
        sl = slide(prs)
        text(sl, "Título", "Qué es una oportunidad", 72, 40, 900, 50, 34)
        text(sl, "Idea", "La idea nace en la mente", 72, 140, 900, 50, 28)
        self.assertEqual([f[2] for f in c.check_type_scale(prs)],
                         ["texto destacado de 28 pt junto a un título de 34 pt: debe ser claramente más chico (hasta 27 pt)"])

    def test_a_clear_scale_passes(self):
        prs = deck()
        sl = slide(prs)
        text(sl, "Título", "Qué es una oportunidad", 72, 40, 900, 50, 34)
        text(sl, "Idea", "La idea nace en la mente", 72, 140, 900, 50, 26)
        text(sl, "Texto", "Una frase de contenido", 72, 240, 900, 50, 22)
        self.assertEqual(c.check_type_scale(prs), [])

    def cards(self, offsets):
        prs = deck()
        sl = slide(prs)
        for k, dy in enumerate(offsets):
            box(sl, f"Tarjeta {k + 1}", 72 + k * 300, 200, 260, 160)
            text(sl, f"Número {k + 1}", str(k + 1), 90 + k * 300, 220 + dy, 40, 40, 18)
        return prs

    def test_card_numbers_at_different_heights_are_reported(self):
        found = c.check_card_numbers(self.cards([0, 30, 0]))
        self.assertEqual([(f[1], f[2]) for f in found],
                         [("Número 2", "los números de las tarjetas hermanas no están a la misma altura")])

    def test_card_numbers_at_the_same_height_pass(self):
        self.assertEqual(c.check_card_numbers(self.cards([0, 0, 0])), [])

    def cycle(self, engine=True):
        sys.path.insert(0, str(Path(c.__file__).parent))
        import pptx_engine
        prs = deck()
        sl = slide(prs)
        boxes = [box(sl, f"Paso {k + 1}", x, y, 200, 100) for k, (x, y) in
                 enumerate([(540, 120), (900, 310), (540, 500), (180, 310)])]
        for b in boxes:
            b.text_frame.text = b.name
        if engine:
            pptx_engine.cycle_arrows(sl.shapes, boxes)
        else:
            pptx_engine.arrow(sl.shapes, 745, 175, 900, 330)
            pptx_engine.arrow(sl.shapes, 1000, 415, 745, 520)
            pptx_engine.arrow(sl.shapes, 540, 560, 420, 420)       # stops 40 px short of its box
            pptx_engine.arrow(sl.shapes, 300, 305, 535, 170)
        return prs, sl

    def test_engine_cycle_arrows_pass_and_sit_behind_the_boxes(self):
        prs, sl = self.cycle()
        self.assertEqual(c.check_cycle_arrows(prs), [])
        names = [sh.name for sh in sl.shapes]
        self.assertTrue(all(n.startswith("~Flecha del ciclo") for n in names[:4]), names)
        lengths = {round(((a.end_x - a.begin_x) ** 2 + (a.end_y - a.begin_y) ** 2) ** 0.5) for a in list(sl.shapes)[:4]}
        self.assertLessEqual(max(lengths) - min(lengths), 2)

    def test_hand_drawn_uneven_cycle_arrows_are_reported(self):
        prs, _ = self.cycle(engine=False)
        self.assertTrue(any("separación" in f[2] for f in c.check_cycle_arrows(prs)))

    def five(self, places):
        sys.path.insert(0, str(Path(c.__file__).parent))
        import pptx_engine
        prs = deck()
        sl = slide(prs)
        boxes = [box(sl, f"Etapa {k + 1}", x, y, 220, 90) for k, (x, y) in enumerate(places)]
        for b in boxes:
            b.text_frame.text = b.name
        arrows = pptx_engine.cycle_arrows(sl.shapes, boxes)
        return prs, [((a.end_x - a.begin_x) ** 2 + (a.end_y - a.begin_y) ** 2) ** 0.5 / PX for a in arrows]

    def test_each_cycle_arrow_fills_its_own_space(self):
        # note 20: the bottom arrow had a large space and the length of the shortest diagonal
        prs, lengths = self.five([(530, 130), (950, 300), (800, 560), (260, 560), (110, 300)])
        self.assertGreater(max(lengths) - min(lengths), 50)
        self.assertTrue(any("repartidos parejo" in f[2] for f in c.check_cycle_arrows(prs)))

    def test_cycle_boxes_keep_their_order_and_never_overlap(self):
        # verifier of 4c: compact areas or tall boxes used to settle in a star order with boxes on top of each other
        import itertools
        import math
        sys.path.insert(0, str(Path(c.__file__).parent))
        import pptx_engine
        for n, (w, h, bw, bh) in [(5, (600, 560, 220, 90)), (6, (1136, 400, 240, 160)), (7, (1136, 400, 180, 140)),
                                  (8, (1136, 400, 180, 140)), (5, (1136, 560, 200, 200)), (7, (1136, 560, 200, 200))]:
            try:
                pos = pptx_engine.cycle_boxes(n, 72, 130, w, h, bw, bh)
            except ValueError as refused:
                self.assertIn("sin encimarse", str(refused))
                continue
            for (x1, y1), (x2, y2) in itertools.combinations(pos, 2):
                self.assertTrue(abs(x1 - x2) >= bw or abs(y1 - y2) >= bh, (n, w, h, bw, bh))
            ang = [math.atan2(y + bh / 2 - (130 + h / 2), x + bw / 2 - (72 + w / 2)) for x, y in pos]
            turn = sum((ang[(i + 1) % n] - ang[i]) % (2 * math.pi) for i in range(n))
            self.assertAlmostEqual(turn, 2 * math.pi, places=6)

    def test_boxes_placed_by_cycle_boxes_give_alike_arrows(self):
        sys.path.insert(0, str(Path(c.__file__).parent))
        import pptx_engine
        prs, lengths = self.five(pptx_engine.cycle_boxes(5, 72, 130, 1136, 560, 220, 90))
        self.assertLessEqual(max(lengths) - min(lengths), 2)
        self.assertEqual(c.check_cycle_arrows(prs), [])


class EmptySlides(unittest.TestCase):
    """creator, 2026-11-03: «son demasiado vacías, no tienen suficiente contenido … esto no tiene valor!»."""

    def setUp(self):
        c.use_fonts(FONTS)

    def content(self, prs, resources="ra:1; tarjetas:banda"):
        sl = slide(prs)
        sl._element.find("{http://schemas.openxmlformats.org/presentationml/2006/main}cSld").set("name", "recursos: " + resources)
        text(sl, "Título", "Pasos para atender una queja", 72, 44, 1136, 50, 34)
        return sl

    def test_a_photo_panel_at_one_side_leaves_the_rest_judged_to_the_edge(self):
        # verifier of 4c: a half-width photo from top to bottom hid the margin of everything beside it
        prs = deck()
        sl = self.content(prs)
        picture(sl, 640, 0, 640, 720)
        box(sl, "Tarjeta", 72, 150, 520, 400)            # ends at 550: a wide empty foot beside the photo
        self.assertTrue(c.check_bottom_margin(prs))
        prs = deck()
        sl = self.content(prs)
        picture(sl, 640, 0, 640, 720)
        box(sl, "Tarjeta", 72, 150, 520, 546)            # ends 24 px above the edge
        self.assertEqual(c.check_bottom_margin(prs), [])

    def test_a_content_slide_with_half_of_it_empty_is_reported(self):
        prs = deck()
        sl = self.content(prs)
        text(sl, "Introducción", "Una queja bien atendida puede convertir a un cliente molesto en uno fiel.", 72, 110, 1136, 40)
        for i in range(4):
            box(sl, f"Paso {i + 1}", 72 + i * 289, 180, 269, 160)
        self.assertEqual([f[0] for f in c.check_empty(prs)], [1])

    def test_a_full_slide_and_a_slide_without_content_resources_pass(self):
        prs = deck()
        sl = self.content(prs)
        for i in range(4):
            box(sl, f"Paso {i + 1}", 72 + i * 289, 120, 269, 560)
        cover = slide(prs)   # a cover or a section declares no learning outcome
        text(cover, "Título de la unidad", "Servicio al cliente", 76, 190, 620, 80, 64)
        self.assertEqual(c.check_empty(prs), [])

    def test_a_short_text_in_a_tall_box_counts_only_its_lines(self):
        prs = deck()
        sl = self.content(prs, "ra:1; imagen")
        text(sl, "Explicación", "Dos líneas de texto.", 72, 110, 700, 560)
        picture(sl, 840, 130, 368, 542)
        self.assertEqual([f[0] for f in c.check_empty(prs)], [1])


class SectionNumber(unittest.TestCase):
    def setUp(self):
        c.use_fonts(FONTS)

    def number(self, anchor, top_inset=0):
        prs = deck()
        sl = slide(prs)
        box(sl, "Marco número", 72, 51, 150, 150)
        tb = text(sl, "Número", "1", 72, 51, 150, 150, 88)
        tf = tb.text_frame
        tf.vertical_anchor = anchor
        tf.paragraphs[0].alignment = PP_ALIGN.CENTER
        tf.margin_top, tf.margin_bottom, tf.margin_left, tf.margin_right = top_inset * PX, 0, 0, 0
        return prs

    def small_badge(self, shift_px):
        prs = deck()
        sl = slide(prs)
        box(sl, "Círculo", 72, 51, 32, 32)
        tb = text(sl, "Número", "3", 72, 51 + shift_px, 32, 32, 16)
        tb.text_frame.vertical_anchor = MSO_ANCHOR.MIDDLE
        tb.text_frame.paragraphs[0].alignment = PP_ALIGN.CENTER
        tb.text_frame.margin_top = tb.text_frame.margin_bottom = tb.text_frame.margin_left = tb.text_frame.margin_right = 0
        return prs

    def test_a_small_badge_number_off_centre_is_reported(self):
        found = c.check_label_centering(self.small_badge(6))
        self.assertEqual(len(found), 1)
        self.assertIn("«3» no centrado", found[0][2])

    def test_a_small_number_with_no_frame_is_not_checked(self):
        prs = deck()
        text(slide(prs), "Dato", "7", 72, 51, 60, 40, 16)
        self.assertEqual(c.check_label_centering(prs), [])

    def bullet_and_text(self, marker_top):
        prs = deck()
        sl = slide(prs)
        box(sl, "Viñeta", 72, marker_top, 12, 12)
        tb = text(sl, "Texto", "Genera ideas nuevas y útiles para el negocio", 100, 50, 500, 120, 24)
        tb.text_frame.vertical_anchor = MSO_ANCHOR.TOP
        tb.text_frame.margin_top = tb.text_frame.margin_bottom = 0
        return prs

    def test_a_bullet_below_its_first_line_is_reported_and_its_offset_fixes_it(self):
        prs = self.bullet_and_text(80)
        found = c.check_marker_alignment(prs)
        self.assertEqual(len(found), 1)
        mk = [s for s in prs.slides[0].shapes if s.name == "Viñeta"][0]
        mk.top = int(mk.top + found[0][3] * PX)
        self.assertEqual(c.check_marker_alignment(prs), [])

    def arrow_and_text(self, y):
        from pptx.enum.shapes import MSO_CONNECTOR
        prs = deck()
        sl = slide(prs)
        text(sl, "Paso", "Definir el problema que vale la pena resolver", 100, 100, 400, 60, 20)
        c_ = sl.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, int(80 * PX), int(y * PX), int(600 * PX), int(y * PX))
        c_.name = "~Enlace"
        return prs

    def test_an_arrow_across_a_text_is_reported(self):
        found = c.check_arrows_over_text(self.arrow_and_text(120))
        self.assertEqual(len(found), 1)
        self.assertIn("flecha encima del texto", found[0][2])

    def test_an_arrow_clear_of_the_text_passes(self):
        self.assertEqual(c.check_arrows_over_text(self.arrow_and_text(200)), [])

    def subtitle_over_boxes(self, box_top):
        prs = deck()
        sl = slide(prs)
        tb = text(sl, "Subtítulo", "Economía lineal", 72, 300, 300, 30, 18)
        tb.text_frame.margin_top = tb.text_frame.margin_bottom = 0
        box(sl, "Extraer", 72, box_top, 200, 50)
        return prs

    def test_a_subtitle_glued_to_its_boxes_is_reported(self):
        self.assertEqual(len(c.check_subtitle_air(self.subtitle_over_boxes(330))), 1)

    def test_a_subtitle_with_air_passes(self):
        self.assertEqual(c.check_subtitle_air(self.subtitle_over_boxes(350)), [])

    def table(self, rows, cols=2, width=250):
        """A native table of `rows` × `cols`, every cell holding `text` (a function of row and column)."""
        prs = deck()
        sl = slide(prs)
        frame = sl.shapes.add_table(len(rows), cols, 72 * PX, 150 * PX, cols * width * PX, len(rows) * 50 * PX)
        for r, texts in enumerate(rows):
            for col, t in enumerate(texts):
                frame.table.cell(r, col).text = t
                for run in frame.table.cell(r, col).text_frame.paragraphs[0].runs:
                    run.font.name = "Arial"   # measured with the face it names, never the folder's fallback face
        return [f[2] for f in c.check_table_text(prs)]

    def test_a_short_table_passes(self):
        self.assertEqual(self.table([["Criterio", "Peso"], ["Costo", "30%"], ["Demanda", "40%"]]), [])

    def test_a_cell_of_more_than_two_lines_is_reported(self):
        long = "Inscribirse ante la municipalidad y el ministerio antes de abrir el local al público en general"
        self.assertEqual(self.table([["Trámite", "Qué hacer"], ["Patente", long]]),
                         ["una celda ocupa 5 líneas (máximo 2): va en otro componente"])

    def test_a_table_of_more_than_sixty_words_is_reported(self):
        rows = [["Uno dos tres", "cuatro cinco seis"] for _ in range(11)]
        self.assertEqual(self.table(rows, width=400), ["la tabla tiene 66 palabras (máximo 60): va en otro componente"])

    def italic(self, sentence, italic=True):
        prs = deck()
        tb = text(slide(prs), "Destacado", sentence, 72, 300, 500, 120)
        tb.text_frame.word_wrap = True    # a box that wraps, as on a real slide (python-pptx draws it on one line)
        tb.text_frame.margin_left = tb.text_frame.margin_right = 0   # declared, so the check and PowerPoint wrap alike
        for run in tb.text_frame.paragraphs[0].runs:
            run.font.italic = italic
        return c.check_long_italic(prs)

    LONG = "Ser emprendedor es una actitud: buscar oportunidades, asumir riesgos con cuidado y aprender de cada intento."

    def test_an_italic_paragraph_of_two_or_more_lines_is_reported(self):
        self.assertEqual([f[2] for f in self.italic(self.LONG)],
                         ["párrafo en cursiva de 3 líneas: la cursiva ocupa una línea como máximo"])

    def test_an_italic_line_passes(self):
        self.assertEqual(self.italic("Una actitud, no un título."), [])

    def test_the_same_paragraph_without_italics_passes(self):
        self.assertEqual(self.italic(self.LONG, italic=False), [])

    def flow(self, order):
        sys.path.insert(0, str(Path(c.__file__).parent))
        import pptx_engine
        from pptx.enum.shapes import MSO_CONNECTOR
        prs = deck()
        sl = slide(prs)
        a = box(sl, "Caja 1", 72, 100, 100, 50)
        b = box(sl, "Caja 2", 300, 100, 100, 50)
        ar = sl.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, int(172 * PX), int(125 * PX), int(300 * PX), int(125 * PX))
        ar.name = "~Enlace"
        named = {"a": a, "ar": ar, "b": b}
        pptx_engine.add_builds(sl, [dict(trig="click", kind=None, shapes=[named[k] for k in order])])
        return prs

    def test_animation_in_flow_order_passes(self):
        self.assertEqual(c.check_flow_order(self.flow(["a", "ar", "b"])), [])

    def test_an_arrow_before_its_source_box_is_reported(self):
        found = c.check_flow_order(self.flow(["ar", "a", "b"]))
        self.assertEqual([f[2] for f in found], ["la flecha entra antes que «Caja 1», de donde sale"])

    def test_an_arrow_without_its_own_animation_is_reported(self):
        found = c.check_flow_order(self.flow(["a", "b"]))
        self.assertEqual([f[2] for f in found], ["flecha sin animación propia entre elementos animados"])

    def grouped(self, separate):
        sys.path.insert(0, str(Path(c.__file__).parent))
        import pptx_engine
        from pptx.enum.shapes import MSO_CONNECTOR
        prs = deck()
        sl = slide(prs)
        g = sl.shapes.add_group_shape()
        g.name = "Pasos"
        first = g.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, 72 * PX, 100 * PX, 200 * PX, 80 * PX)
        first.text_frame.text = "Extraer"
        if separate:    # two boxes and the arrow between them, all in one group
            g.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, 272 * PX, 140 * PX, 400 * PX, 140 * PX)
            g.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, 400 * PX, 100 * PX, 200 * PX, 80 * PX).text_frame.text = "Producir"
        else:           # one card: its title and its text inside its box
            text_in = g.shapes.add_textbox(90 * PX, 140 * PX, 160 * PX, 30 * PX)
            text_in.text_frame.text = "Se sacan los recursos"
        pptx_engine.add_builds(sl, [dict(trig="click", kind=None, shapes=[g])])
        return prs

    def test_elements_animated_as_one_block_are_reported(self):
        found = c.check_block_motion(self.grouped(True))
        self.assertEqual([f[2] for f in found], ["3 elementos entran juntos, con una sola animación"])

    def test_a_card_animated_as_one_passes(self):
        self.assertEqual(c.check_block_motion(self.grouped(False)), [])

    def intro(self, table_auto):
        sys.path.insert(0, str(Path(c.__file__).parent))
        import pptx_engine
        prs = deck()
        sl = slide(prs)
        title = text(sl, "Título", "Trámites", 72, 40, 600, 50, 36)
        intro = text(sl, "Introducción", "Antes de abrir hay que hacer estos trámites:", 72, 100, 900, 40)
        row1 = box(sl, "Fila 1", 72, 200, 900, 40)
        row2 = box(sl, "Fila 2", 72, 240, 900, 40)
        steps = [dict(trig="auto", kind=None, shapes=[title, intro] + ([row1] if table_auto else []))]
        steps += [dict(trig="click", kind=None, shapes=[sh]) for sh in ([row2] if table_auto else [row1, row2])]
        pptx_engine.add_builds(sl, steps)
        return prs

    def test_an_intro_left_alone_waiting_for_a_click_is_reported(self):
        found = c.check_intro_alone(self.intro(False))
        self.assertEqual([f[2] for f in found], ["la introducción termina en «:» y lo que anuncia espera un clic"])

    def test_an_intro_followed_by_its_content_passes(self):
        self.assertEqual(c.check_intro_alone(self.intro(True)), [])

    def listed(self, sentence):
        prs = deck()
        text(slide(prs), "Introducción", sentence, 72, 100, 1100, 80)
        return c.check_listed_items(prs)

    def test_a_paragraph_listing_more_than_three_items_is_reported(self):
        found = self.listed("Rasgos: creatividad, iniciativa, liderazgo, perseverancia, tolerancia al riesgo y visión.")
        self.assertEqual([f[2] for f in found], ["un párrafo enumera 6 elementos: más de tres van en otra forma "
                                                 "(chips, tarjetas u otro recurso)"])

    def test_three_items_in_a_paragraph_pass(self):
        self.assertEqual(self.listed("Busca clientes, socios y proveedores."), [])

    def test_clauses_joined_by_commas_are_not_a_list(self):
        self.assertEqual(self.listed("Sin clientes no hay ventas; además, indica qué necesita, evalúa la calidad y, "
                                     "con su opinión, atrae o aleja a otros compradores."), [])

    def highlighted(self, color, card="2E6B5E"):
        """A card painted in the palette and a sentence whose key word is highlighted with `color`."""
        sys.path.insert(0, str(Path(c.__file__).parent))
        import pptx_engine as e
        from pptx.dml.color import RGBColor
        from pptx.oxml.ns import qn
        prs = deck()
        sl = slide(prs)
        painted = box(sl, "Tarjeta", 72, 300, 400, 100)
        painted.fill.solid()
        painted.fill.fore_color.rgb = RGBColor.from_string(card)
        tb = sl.shapes.add_textbox(72 * PX, 100 * PX, 900 * PX, 60 * PX)
        tb.name = "Introducción"
        e.write_text(tb, [e.P([e.R("Lo ", 20, "Arial"), e.R("clave", 20, "Arial", color="111111") + (color,)])])
        return prs, tb._element.find(".//" + qn("a:highlight"))

    def test_a_highlight_from_the_palette_passes(self):
        prs, hl = self.highlighted("2E6B5E")
        self.assertIsNotNone(hl)
        self.assertEqual(c.check_highlight(prs), [])

    def test_office_yellow_highlight_is_reported(self):
        prs, _ = self.highlighted("FFFF00")
        self.assertEqual([f[2] for f in c.check_highlight(prs)], ["resaltado con un color que no es de la paleta (FFFF00)"])

    def test_a_highlight_colour_the_deck_never_paints_with_is_reported(self):
        prs, _ = self.highlighted("E4C9A8")
        self.assertEqual([f[2] for f in c.check_highlight(prs)], ["resaltado con un color que no es de la paleta (E4C9A8)"])

    def test_the_engine_refuses_a_highlight_outside_the_palette(self):
        sys.path.insert(0, str(Path(c.__file__).parent))
        import pptx_engine as e
        e.use_design(accent="2E6B5E")
        try:
            self.assertEqual(e.R("clave", 20, highlight="2e6b5e")[5], "2E6B5E")
            for bad in ("FFFF00", "E4C9A8"):
                with self.assertRaisesRegex(ValueError, "solo colores de la paleta"):
                    e.R("clave", 20, highlight=bad)
        finally:
            e.use_design(accent="444444")

    def rotation(self, *slides):
        """A deck whose slides declared these resources (None: a slide without the record)."""
        prs = deck()
        for res in slides:
            sl = slide(prs)
            if res is not None:
                sl._element.find("p:cSld", c.NS).set("name", "recursos: " + "; ".join(res))
        return [f[:3] for f in c.check_resource_rotation(prs)]

    def test_the_same_resource_on_consecutive_slides_is_reported(self):
        self.assertEqual(self.rotation(["tabla"], ["tabla", "imagen"]), [(2, "", "repite tabla de la diapositiva anterior")])

    def test_different_resources_on_consecutive_slides_pass(self):
        self.assertEqual(self.rotation(["tabla"], ["imagen"], ["tabla"], []), [])

    def test_a_slide_without_the_record_breaks_the_comparison(self):
        self.assertEqual(self.rotation(["tabla"], None, ["tabla"]), [])

    def test_cards_repeating_the_design_they_used_last_are_reported(self):
        self.assertEqual(self.rotation(["tarjetas:invertida"], ["imagen"], ["tarjetas:invertida"]),
                         [(3, "", "tarjetas con el mismo diseño que la última vez (invertida)")])

    def test_cards_rotating_their_designs_pass(self):
        self.assertEqual(self.rotation(["tarjetas:invertida"], ["imagen"], ["tarjetas:contorno"]), [])

    def test_chips_back_before_two_candidates_in_another_form_are_reported(self):
        found = self.rotation(["chips:pastilla"], ["imagen"], ["candidato", "tarjetas:contorno"], ["tabla"], ["chips:contorno"])
        self.assertEqual(found, [(5, "", "chips otra vez antes de dos candidatos mostrados de otra forma")])

    def test_chips_back_after_two_candidates_in_another_form_pass(self):
        self.assertEqual(self.rotation(["chips:pastilla"], ["imagen"], ["candidato", "tarjetas:contorno"], ["tabla"],
                                       ["candidato", "diagrama"], ["imagen"], ["chips:contorno"]), [])

    def test_chips_repeating_their_last_design_are_reported(self):
        found = self.rotation(["chips:pastilla"], ["imagen"], ["candidato", "tabla"], ["imagen"], ["candidato", "diagrama"],
                              ["imagen"], ["chips:pastilla"])
        self.assertEqual(found, [(7, "", "chips con el mismo diseño que la última vez (pastilla)")])

    def test_the_outcome_and_the_inverted_background_are_not_resources_that_rotate(self):
        self.assertEqual(self.rotation(["ra:1", "fondo:invertido", "tabla"], ["ra:1", "fondo:invertido", "imagen"]), [])

    def variety(self, *slides):
        """A deck whose slides declared these resources, and what the outcome check reports."""
        prs = deck()
        for res in slides:
            sl = slide(prs)
            if res is not None:
                sl._element.find("p:cSld", c.NS).set("name", "recursos: " + "; ".join(res))
        return [f[1:3] for f in c.check_outcome_variety(prs)]

    def test_each_outcome_with_an_image_and_an_inverted_background_passes(self):
        self.assertEqual(self.variety(None, ["ra:1", "tabla"], ["ra:1", "imagen", "fondo:invertido"],
                                      ["ra:2", "fondo:invertido", "diagrama"], ["ra:2", "imagen"], None), [])

    def test_an_outcome_without_an_image_slide_is_reported(self):
        self.assertEqual(self.variety(["ra:1", "imagen", "fondo:invertido"], ["ra:2", "tabla", "fondo:invertido"]),
                         [("RA2", "ninguna diapositiva con imagen")])

    def test_an_outcome_without_an_inverted_background_is_reported(self):
        self.assertEqual(self.variety(["ra:3", "imagen"], ["ra:3", "tabla"]),
                         [("RA3", "ninguna diapositiva con el fondo invertido")])

    def test_slides_without_the_record_are_not_judged(self):
        self.assertEqual(self.variety(None, ["tabla"], None), [])

    def balance(self, *cats):
        """A deck with one photo per slide, of these categories, and its image index."""
        prs, index = deck(), {}
        for i, cat in enumerate(cats):
            pic = picture(slide(prs), 72, 100, 400, 300)
            pic.name = f"Imagen: foto{i}"
            index[f"foto{i}"] = {"categoria": cat}
        return [f[2] for f in c.check_photo_balance(prs, index)]

    def test_two_photos_in_a_row_of_the_same_category_pass(self):
        self.assertEqual(self.balance("mujer", "mujer", "hombre", "grupo", "grupo", "sin-personas"), [])

    def test_a_third_photo_in_a_row_of_the_same_category_is_reported(self):
        self.assertEqual(self.balance("hombre", "mujer", "mujer", "mujer"),
                         ["3 fotos seguidas de la misma categoría (mujer): máximo 2"])

    def test_a_picture_of_the_teacher_in_a_photos_place_counts_in_the_balance(self):
        """Group 9 part 4, Unit 3: a rebuilt slide keeps her picture as «Imagen del docente: <key>»; it is still a photo of
        the deck for the balance (creator, 2026-12-17)."""
        prs, index = deck(), {}
        for i, (cat, name) in enumerate((("mujer", "Imagen: a"), ("mujer", "Imagen del docente: b"),
                                         ("mujer", "Imagen: c"))):
            picture(slide(prs), 72, 100, 400, 300).name = name
            index[name.split(": ")[1]] = {"categoria": cat}
        self.assertEqual([f[2] for f in c.check_photo_balance(prs, index)],
                         ["3 fotos seguidas de la misma categoría (mujer): máximo 2"])

    def chips(self, rows, start=72, fill=(200, 60, 60), sl=None, prs=None):
        """Chip rows under a title at x=72 on a 1280-wide slide: the content spans 72 to 1208."""
        from pptx.dml.color import RGBColor
        prs = prs or deck()
        sl = sl or slide(prs)
        text(sl, "Título", "Rasgos", 72, 40, 600, 50, 36)
        span = rows[0][0] * rows[0][1] + (rows[0][0] - 1) * rows[0][2]
        for r, (n, width, gap) in enumerate(rows):
            x = start + (span - (n * width + (n - 1) * gap)) / 2     # later rows centred under the first
            for k in range(n):
                ch = box(sl, f"Chip {r}{k}", x + k * (width + gap), 300 + r * 60, width, 40, MSO_SHAPE.ROUNDED_RECTANGLE)
                ch.text_frame.text = f"Rasgo {r}{k}"
                ch.fill.solid()
                ch.fill.fore_color.rgb = RGBColor(*fill)
        return prs

    def test_a_chip_row_across_the_full_width_passes(self):
        self.assertEqual(c.check_chip_rows(self.chips([(4, 269, 20)])), [])      # 4 x 269 + 3 x 20 = 1136

    def test_a_chip_row_hugging_the_left_is_reported(self):
        found = c.check_chip_rows(self.chips([(4, 150, 20)]))
        self.assertEqual([f[2] for f in found], ["la fila de chips no ocupa el ancho del contenedor"])

    def test_an_orphan_chip_is_reported(self):
        found = c.check_chip_rows(self.chips([(4, 269, 20), (1, 269, 20)]))
        self.assertEqual([f[2] for f in found], ["un chip huérfano en la última fila"])

    def test_the_same_chip_style_on_consecutive_slides_is_reported(self):
        prs = self.chips([(4, 269, 20)])
        self.chips([(4, 269, 20)], prs=prs)
        found = c.check_chip_rows(prs)
        self.assertEqual([(f[0], f[2]) for f in found], [(2, "el mismo estilo de chip que la diapositiva anterior")])
        prs = self.chips([(4, 269, 20)])
        self.chips([(4, 269, 20)], prs=prs, fill=(40, 90, 160))
        self.assertEqual(c.check_chip_rows(prs), [])

    def test_a_number_not_centred_in_its_frame_is_reported(self):
        self.assertTrue(c.check_label_centering(self.number(MSO_ANCHOR.TOP)))

    def test_a_centred_number_passes(self):
        prs = self.number(MSO_ANCHOR.MIDDLE)
        found = c.check_label_centering(prs)
        if found:   # the ink of «1» is not where the line box is: move the box by the reported offsets
            down, right = found[0][3]
            tb = [s for s in prs.slides[0].shapes if s.name == "Número"][0]
            tb.top, tb.left = int(tb.top + down * PX), int(tb.left + right * PX)
        self.assertEqual(c.check_label_centering(prs), [])


if __name__ == "__main__":
    unittest.main()
