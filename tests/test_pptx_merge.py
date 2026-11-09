"""Tests for the images stage on scripts/pptx_merge.py and presentation_pptx.write_pending: the deck goes out with
pending frames, then only the slides still waiting are rebuilt with their photos (plan, stage 4).

Run: PYTHONPATH=<python components> python3 -m unittest discover -s tests
"""
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "plugins" / "profe-nakama" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from PIL import Image  # noqa: E402

import pptx_engine as e  # noqa: E402
import pptx_merge as mg  # noqa: E402
import presentation_pptx as pp  # noqa: E402

FONTS = Path("/System/Library/Fonts/Supplemental")


def slide_xml(path, title):
    """The XML of the slide whose title is `title`."""
    with zipfile.ZipFile(path) as z:
        part = next(s["part"] for s in mg.user_layout(z) if s["title"] == title)
        return z.read(part).decode("utf8")


@unittest.skipUnless((FONTS / "Arial.ttf").exists(), "measured with the macOS Arial files")
class ImagesStage(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        e.use_design(fonts_dir=FONTS, title_font="Arial", title_bold_font="Arial", body_font="Arial",
                     body_bold_font="Arial", images=self.dir / "imagenes")
        self.seq = [dict(key="plaza", tipo="contenido", titulo="La plaza", clics=0, auto="todo", ra=1, recursos=["imagen"]),
                    dict(key="texto", tipo="contenido", titulo="Sin foto", clics=0, auto="todo", ra=1, recursos=[])]
        ends = [dict(key="portada", tipo="portada", titulo="Portada", clics=0)]
        closing = [dict(key="gracias", tipo="despedida", titulo="Muchas gracias", clics=0)]
        self.builders = {c["key"]: (lambda sl, c: sl.title(c["titulo"])) for c in ends + self.seq + closing}
        self.builders["plaza"] = lambda sl, c: (sl.title(c["titulo"]), e.photo(sl, sl.sh, "plaza", 600, 150, 500, 400))
        self.teacher = self.dir / "docente.pptx"
        self.deck = mg.build_all(ends + self.seq + closing, self.builders, 1, self.teacher)

    def test_the_handoff_lists_each_pending_frame_with_what_to_look_for_and_its_size(self):
        rows = pp.write_pending(self.deck, self.dir / "pendientes.json", {"plaza": "plaza de un pueblo con árboles"})
        self.assertEqual(rows, [dict(diapositiva=2, clave="plaza", buscar="plaza de un pueblo con árboles", ancho=500, alto=400)])
        self.assertEqual(json.loads((self.dir / "pendientes.json").read_text()), rows)

    def test_only_the_slides_still_waiting_are_rebuilt_with_their_photo(self):
        self.assertEqual(mg.pending_keys(self.teacher, self.seq), {"plaza"})
        (self.dir / "imagenes").mkdir()
        Image.new("RGB", (2400, 1600), (90, 120, 150)).save(self.dir / "imagenes" / "plaza.jpg")
        out = self.dir / "con-fotos.pptx"
        mg.add(self.teacher, out, self.seq, self.builders, redo=mg.pending_keys(self.teacher, self.seq))
        self.assertIn('name="Imagen: plaza"', slide_xml(out, "La plaza"))
        self.assertNotIn(e.PENDING, slide_xml(out, "La plaza"))
        self.assertEqual(slide_xml(out, "Sin foto"), slide_xml(self.teacher, "Sin foto"))
        self.assertEqual(mg.pending_keys(out, self.seq), set())


    def titles(self, path):
        with zipfile.ZipFile(path) as z:
            return [s["title"] for s in mg.user_layout(z)]

    def teacher_deck(self, middle):
        """A delivered deck whose sequence region holds `middle` (keys), as the teacher left it."""
        extra = {"kahoot": dict(key="kahoot", tipo="contenido", titulo="Kahoot", clics=0, auto="todo", ra=1, recursos=[]),
                 "copia": dict(key="copia", tipo="contenido", titulo="Sin foto", clics=0, auto="todo", ra=1, recursos=[])}
        specs = {c["key"]: c for c in self.seq} | extra
        deck = [dict(key="portada", tipo="portada", titulo="Portada", clics=0)] + [specs[k] for k in middle] + \
            [dict(key="gracias", tipo="despedida", titulo="Muchas gracias", clics=0)]
        builders = {**self.builders, **{k: (lambda sl, c: sl.title(c["titulo"])) for k in extra}}
        path = self.dir / f"docente-{'-'.join(middle)}.pptx"
        mg.build_all(deck, builders, 1, path)
        return path

    def test_a_slide_the_teacher_added_inside_the_themes_stays_where_it_was(self):
        # creator, 2026-11-09: «Lo que haya hecho un docente no debería frenar nada, el sabrá lo que hace».
        teacher = self.teacher_deck(["plaza", "kahoot", "texto"])
        out = self.dir / "con-kahoot.pptx"
        mg.add(teacher, out, self.seq, self.builders, redo={"plaza"})
        self.assertEqual(self.titles(out), ["Portada", "La plaza", "Kahoot", "Sin foto", "Muchas gracias"])

    def test_two_teacher_slides_with_one_title_are_both_kept(self):
        teacher = self.teacher_deck(["plaza", "texto", "copia"])
        out = self.dir / "con-copia.pptx"
        mg.add(teacher, out, self.seq, self.builders)
        self.assertEqual(self.titles(out), ["Portada", "La plaza", "Sin foto", "Sin foto", "Muchas gracias"])

    def test_a_deck_without_any_theme_slide_gets_the_sequence_after_its_opening(self):
        teacher = self.teacher_deck(["kahoot"])
        out = self.dir / "sin-temas.pptx"
        mg.add(teacher, out, self.seq, self.builders)
        self.assertEqual(self.titles(out), ["Portada", "Kahoot", "La plaza", "Sin foto", "Muchas gracias"])

    def test_a_deck_without_a_blank_layout_uses_its_emptiest_layout(self):
        teacher = self.teacher_deck(["plaza"])
        renamed = self.dir / "en-blanco.pptx"
        with zipfile.ZipFile(teacher) as zi, zipfile.ZipFile(renamed, "w", zipfile.ZIP_DEFLATED) as zo:
            for info in zi.infolist():
                data = zi.read(info.filename)
                if info.filename.startswith("ppt/slideLayouts/slideLayout"):
                    data = data.replace(b'name="Blank"', b'name="En blanco"')
                zo.writestr(info, data)
        out = self.dir / "sin-blank.pptx"
        mg.add(renamed, out, self.seq, self.builders)
        self.assertEqual(self.titles(out), ["Portada", "La plaza", "Sin foto", "Muchas gracias"])

    def test_slides_added_later_keep_a_rendered_base_background(self):
        e.use_design(background=("n", "F4F1EA", 0.06), inverted=dict(background="203040", ink="FFFFFF"))
        try:
            teacher = self.dir / "ruido.pptx"
            first = [dict(key="portada", tipo="portada", titulo="Portada", clics=0)] + self.seq[1:] + \
                [dict(key="ra2", tipo="seccion", titulo="Resultado de aprendizaje 2", clics=0),
                 dict(key="gracias", tipo="despedida", titulo="Muchas gracias", clics=0)]
            mg.build_all(first, {**self.builders, "ra2": lambda sl, c: sl.title(c["titulo"])}, 1, teacher)
            later = [dict(key="nueva", tipo="contenido", titulo="Nueva", clics=0, auto="todo", ra=2, recursos=["tabla"],
                          fondo="invertido"),
                     dict(key="otra", tipo="contenido", titulo="Otra", clics=0, auto="todo", ra=2, recursos=["diagrama"])]
            builders = {c["key"]: (lambda sl, c: sl.title(c["titulo"])) for c in later}
            out = self.dir / "ruido-2.pptx"
            mg.add(teacher, out, later, builders)
            from pptx import Presentation
            slides = list(Presentation(out).slides)
            self.assertEqual([s.shapes.title.text if s.shapes.title else e.chk._title(s).text_frame.text
                              for s in slides[2:4]], ["Nueva", "Otra"])
            self.assertEqual(e.chk.preview.bg_color_at(slides[2], 600, 300), (32, 48, 64))
            self.assertIsNotNone(e.chk.preview.bg_image(slides[3]))
        finally:
            e.use_design(background="FFFFFF", inverted=None)


if __name__ == "__main__":
    unittest.main()
