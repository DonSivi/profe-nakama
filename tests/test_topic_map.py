"""The map of a topic's deck in one call (creator, 2026-12-01; odd task presentacion-consumo, S2): where each thing is
and in what state, so nami does not walk the hidden folder or read the plugin's code to find its way. It only reads.

Run: PROFE_NAKAMA_NO_REPORTS=1 <the plugin's Python> -m unittest tests.test_topic_map
"""
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent.parent / "plugins" / "profe-nakama"
SCRIPTS = PLUGIN / "scripts"
FONTS = Path("/System/Library/Fonts/Supplemental")
sys.path.insert(0, str(SCRIPTS))

STORYBOARD = '''UNIDAD = "Unidad de prueba"
SLIDES = [
    {"key": "portada", "tipo": "portada", "titulo": UNIDAD},
    {"key": "s1", "tipo": "seccion", "titulo": "Primer tema"},
    {"key": "t1_uno", "tipo": "contenido", "ra": 1, "titulo": "Una idea clara", "pasos": ["auto", "clic"], "recursos": ["texto"]},
    {"key": "s2", "tipo": "seccion", "titulo": "Segundo tema"},
    dict(key="t2_uno", tipo="contenido", ra=2, titulo="Idea del segundo RA", pasos=["auto"], recursos=["texto"]),
    {"key": "gracias", "tipo": "despedida", "titulo": "Muchas gracias"},
]
'''


def snapshot(folder):
    return {str(p.relative_to(folder)): hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else "dir"
            for p in sorted(folder.rglob("*"))}


@unittest.skipUnless((FONTS / "Arial.ttf").exists(), "measured with the macOS Arial files")
class TopicMap(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="pn-topic-map-")).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.hidden = self.tmp / "topics" / "Unidad"
        self.work = self.hidden / "presentation"
        (self.work / "diapositivas").mkdir(parents=True)
        (self.hidden / "presentacion").mkdir()
        (self.hidden / "fonts").mkdir()
        self.material = self.tmp / "Material"
        (self.material / "presentaciones").mkdir(parents=True)
        (self.hidden / "topic.json").write_text(json.dumps({"id": "x", "topic": "Unidad de prueba",
                                                            "folder": str(self.material)}), encoding="utf-8")
        (self.work / "contenido.py").write_text(STORYBOARD, encoding="utf-8")
        (self.work / "diseno.py").write_text("def tarjeta(sl):\n    pass\n\n\ndef chip(sl):\n    pass\n",
                                             encoding="utf-8")
        for key in ("portada", "s1", "t1_uno", "gracias", "vieja"):
            (self.work / "diapositivas" / f"{key}.py").write_text("def build(sl, c):\n    pass\n", encoding="utf-8")
        (self.work / "diapositivas" / "_medidas.py").write_text("def ancho(x):\n    return x\n", encoding="utf-8")
        (self.hidden / "presentacion" / "pending-images.json").write_text(
            json.dumps([{"diapositiva": 3, "clave": "plaza"}]), encoding="utf-8")
        (self.hidden / "fonts" / "Arial.ttf").write_bytes(b"font")
        self.deliver_deck(["Unidad de prueba", "Primer tema", "Una idea clara", "Una diapositiva del docente",
                           "Muchas gracias"])

    def deliver_deck(self, titles):
        import pptx_engine as e
        import pptx_merge as mg
        e.use_design(fonts_dir=FONTS, title_font="Arial", title_bold_font="Arial", body_font="Arial",
                     body_bold_font="Arial")
        slides = [dict(key=f"k{n}", tipo="portada" if n == 0 else "contenido", titulo=t, pasos=[],
                       ra=1, recursos=[]) for n, t in enumerate(titles)]
        mg.build_all(slides, {c["key"]: (lambda sl, c: sl.title(c["titulo"])) for c in slides}, 1,
                     self.material / "presentaciones" / "Unidad de prueba.pptx")

    def map(self, *options):
        import topic_map
        return "\n".join(topic_map.report(self.hidden, *options))

    def test_each_storyboard_row_says_its_outcome_its_delivered_slide_and_its_file(self):
        out = self.map()
        self.assertIn("Tema: Unidad de prueba", out)
        self.assertIn("Presentación entregada: presentaciones/Unidad de prueba.pptx (5 diapositivas", out)
        self.assertIn("   3 | t1_uno | contenido | auto clic | Una idea clara | 1 | 3 | sí", out)
        self.assertIn("   4 | s2 | seccion |  | Segundo tema | 2 |  | FALTA", out)
        self.assertIn("   5 | t2_uno | contenido | auto | Idea del segundo RA | 2 |  | FALTA", out)
        self.assertIn("Guion: presentation/contenido.py, 6 diapositivas (RA 1: 2, RA 2: 2)", out)

    def test_it_names_what_is_out_of_place(self):
        out = self.map()
        self.assertIn("Archivos de diapositiva sin fila en el guion: vieja", out)
        self.assertIn("Diapositivas entregadas que no están en el guion (del docente o retituladas): 4 «Una "
                      "diapositiva del docente»", out)

    def test_it_lists_the_design_pieces_helpers_pending_images_and_fonts(self):
        out = self.map()
        self.assertIn("Diseño: presentation/diseno.py: tarjeta (l. 1), chip (l. 5)", out)
        self.assertIn("Ayuda: diapositivas/_medidas.py: ancho (l. 1)", out)
        self.assertIn("Imágenes pendientes: presentacion/pending-images.json, 1: plaza (diap. 3)", out)
        self.assertIn("Fuentes: fonts/ Arial.ttf", out)

    def test_frames_the_teacher_fills_are_never_listed_as_pending(self):
        (self.hidden / "presentacion" / "pending-images.json").write_text(json.dumps(
            [{"diapositiva": 3, "clave": "plaza"}, {"diapositiva": 5, "clave": "local"}]), encoding="utf-8")
        (self.hidden / "images").mkdir()
        (self.hidden / "images" / "teacher-photos.json").write_text(json.dumps(["local"]), encoding="utf-8")
        out = self.map()
        self.assertIn("Marcos que pone el docente («No, las busco yo»): 1: local (diap. 5)", out)
        self.assertIn("Imágenes pendientes: presentacion/pending-images.json, 1: plaza (diap. 3)", out)

    def test_photos_are_counted_by_their_credits_and_a_missing_file_is_named(self):
        images = self.hidden / "images"
        images.mkdir()
        (images / "index.json").write_text(json.dumps({"plaza": {"archivo": "plaza.jpg"},
                                                       "local": {"archivo": "local.jpg"}}), encoding="utf-8")
        (images / "plaza.jpg").write_bytes(b"jpg")
        (images / "local.jpg").write_bytes(b"jpg")
        self.assertIn("Imágenes: images/index.json, 2 fotos\n", self.map() + "\n")
        # Nakama.txt carries the credits, never the photos: a photo without its file is searched again (images.md)
        (images / "local.jpg").unlink()
        self.assertIn("Imágenes: images/index.json, 2 fotos; 1 sin su archivo en images/ (se busca de nuevo): local",
                      self.map())

    def test_one_outcome_only(self):
        out = self.map(2)
        self.assertIn("t2_uno", out)
        self.assertNotIn("t1_uno |", out)

    def test_the_engine_functions_come_one_line_each(self):
        out = self.map(None, True)
        self.assertIn("deck_job.run(title, families=()", out)
        self.assertIn("pptx_merge.add(", out)
        self.assertIn("pptx_pieces.cards(sl, items, x, y, w, lk", out)

    def test_it_changes_nothing(self):
        before = snapshot(self.tmp)
        run = subprocess.run([sys.executable, str(SCRIPTS / "topic_map.py"), str(self.hidden), "--engine"],
                             capture_output=True, text=True, timeout=120)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("Tema: Unidad de prueba", run.stdout)
        self.assertEqual(snapshot(self.tmp), before)

    def test_a_wrong_folder_or_outcome_is_said_plainly(self):
        run = subprocess.run([sys.executable, str(SCRIPTS / "topic_map.py"), str(self.tmp / "nada")],
                             capture_output=True, text=True, timeout=120)
        self.assertEqual(run.returncode, 2)
        self.assertIn("No existe la carpeta oculta del tema", run.stdout)
        run = subprocess.run([sys.executable, str(SCRIPTS / "topic_map.py"), str(self.hidden), "--ra", "x"],
                             capture_output=True, text=True, timeout=120)
        self.assertIn("--ra lleva el número", run.stdout)

    def test_code_kept_in_presentacion_is_found(self):
        shutil.move(str(self.work), str(self.hidden / "presentacion" / "codigo"))
        (self.hidden / "presentacion" / "construir.py").write_text("x = 1\n", encoding="utf-8")
        (self.hidden / "presentacion" / "diseno.py").write_text("def marco(sl):\n    pass\n", encoding="utf-8")
        out = self.map()
        self.assertIn("Diseño: presentacion/diseno.py: marco (l. 1)", out)
        self.assertIn("Otros guiones en presentacion/: construir.py", out)
        self.assertIn("Guion: presentacion/contenido.py no existe", out)

    def test_a_storyboard_built_by_code_is_said_never_counted_as_empty(self):
        (self.work / "contenido.py").write_text("A = [{'key': 'a'}]\nSLIDES = A + [{'key': 'b'}]\n",
                                                encoding="utf-8")
        self.assertIn("arma SLIDES con código (o tiene un error): el mapa no lo lee sin correrlo", self.map())
        (self.work / "contenido.py").write_text("SLIDES = [dict(key=k) for k in 'ab']\n", encoding="utf-8")
        self.assertIn("arma SLIDES con código", self.map())

    def test_rows_that_unpack_a_base_keep_its_fields(self):
        (self.work / "contenido.py").write_text(
            'BASE = {"tipo": "contenido", "ra": 3}\nT = "Título"\n'
            'SLIDES = [{**BASE, "key": "a", "titulo": T, "pasos": ["auto"]}, dict(**BASE, key="b", titulo=f"x{T}")]\n',
            encoding="utf-8")
        out = self.map()
        self.assertIn("   1 | a | contenido | auto | Título | 3 |", out)
        self.assertIn("   2 | b | contenido |  | … | 3 |", out)

    def test_broken_files_never_stop_the_map(self):
        (self.hidden / "topic.json").write_text("{roto", encoding="utf-8")
        (self.hidden / "presentacion" / "pending-images.json").write_text('{"a": 1}', encoding="utf-8")
        out = self.map()
        self.assertIn("Carpeta del material: sin registrar", out)
        self.assertIn("presentacion/pending-images.json no se puede leer", out)

    def test_two_decks_are_listed_without_saying_there_is_none(self):
        shutil.copy(self.material / "presentaciones" / "Unidad de prueba.pptx",
                    self.material / "presentaciones" / "Copia.pptx")
        out = self.map()
        self.assertIn("Presentación entregada: presentaciones/Copia.pptx", out)
        self.assertNotIn("Presentación entregada: ninguna", out)
        self.assertIn("Hay más de una presentación en presentaciones/", out)


class FontsOfTheMap(unittest.TestCase):
    def test_a_collection_in_fonts_is_listed_with_the_single_fonts(self):
        """A job whose fonts are a .ttc (a Mac system collection) is not shown as «Fuentes: ninguna»."""
        import topic_map
        tmp = Path(tempfile.mkdtemp(prefix="pn-topic-map-ttc-")).resolve()
        self.addCleanup(shutil.rmtree, tmp, True)
        hidden = tmp / "topics" / "Unidad"
        (hidden / "fonts").mkdir(parents=True)
        (hidden / "topic.json").write_text(json.dumps({"id": "x", "topic": "Unidad de prueba"}), encoding="utf-8")
        (hidden / "fonts" / "Athelas.ttc").write_bytes(b"ttcf")
        (hidden / "fonts" / "Atkinson.ttf").write_bytes(b"font")
        (hidden / "fonts" / "OFL.txt").write_text("licence", encoding="utf-8")
        self.assertIn("Fuentes: fonts/ Athelas.ttc, Atkinson.ttf", "\n".join(topic_map.report(hidden)))


if __name__ == "__main__":
    unittest.main()
