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
        self.seq = [dict(key="plaza", tipo="contenido", titulo="La plaza", clics=0, auto="todo", recursos=["imagen"]),
                    dict(key="texto", tipo="contenido", titulo="Sin foto", clics=0, auto="todo", recursos=[])]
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


if __name__ == "__main__":
    unittest.main()
