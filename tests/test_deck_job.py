"""One call builds the deck, checks it and draws its previews, and says only what is wrong (creator, 2026-12-01; odd
task presentacion-consumo, S1). Every case runs nami's short work script, `presentation/armar.py`, through the
launcher's cage (launcher/run.py) in a fake job, as nami runs it. Its findings are compared with what the delivery
gate (deliver.py) reports on the same draft, in every mode.

Run: PROFE_NAKAMA_NO_REPORTS=1 <the plugin's Python> -m unittest tests.test_deck_job
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from unittest import mock
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent.parent / "plugins" / "profe-nakama"
SCRIPTS = PLUGIN / "scripts"
RUN = SCRIPTS / "launcher" / "run.py"
# The fonts every case measures with, on every computer (group 9 part 2a, 12.10): the showcase fonts of the tests, copied
# into the job's own fonts/ folder, where the program finds them.
FONTS = Path(__file__).resolve().parent / "fixtures" / "showcase-fonts"
FAMILY = "Atkinson Hyperlegible"
sys.path.insert(0, str(SCRIPTS))

DESIGN = f'''import pptx_engine as e
e.use_design(title_font="{FAMILY}", title_bold_font="{FAMILY}", body_font="{FAMILY}",
             body_bold_font="{FAMILY}", ink="1F2933", soft_ink="52606D", accent="C2410C", background="FFFFFF",
             inverted={{"background": "1F2933", "ink": "FFFFFF", "soft_ink": "E4E7EB"}})
'''
TITLE_ONLY = 'def build(sl, c):\n    sl.title(c["titulo"])\n'
TEXT = '''import diseno  # noqa: F401
import pptx_engine as e


def build(sl, c):
    sl.title(c["titulo"])
    tb, _ = e.text(sl.sh, 72, 200, 900, [e.body(c["texto"])])
    sl.click(tb)
'''
RA1 = '''    {"key": "portada", "tipo": "portada", "titulo": "Unidad de prueba"},
    {"key": "s1", "tipo": "seccion", "titulo": "Primer tema", "numero": 1, "fondo": "invertido"},
    {"key": "t1_uno", "tipo": "contenido", "ra": 1, "titulo": "Una idea clara", "recursos": ["texto"], "pasos": ["auto"],
     "texto": "Un párrafo corto que explica la idea de la diapositiva."},
    {"key": "t1_dos", "tipo": "contenido", "ra": 1, "titulo": "Otra  idea\\nclara", "recursos": ["texto"],
     "pasos": ["auto"], "fondo": "invertido", "texto": "Otro párrafo corto con la segunda idea."},
'''
RA2 = '''    {"key": "s2", "tipo": "seccion", "titulo": "Segundo tema", "numero": 2},
    {"key": "t2_uno", "tipo": "contenido", "ra": 2, "titulo": "Idea del segundo RA", "recursos": ["texto"],
     "pasos": ["auto"], "texto": "Un párrafo del segundo resultado de aprendizaje."},
'''
CLOSING = '    {"key": "gracias", "tipo": "despedida", "titulo": "Muchas gracias"},\n'


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def titles(deck):
    import deck_job
    return deck_job._titles(deck)


def qn_pic():
    from pptx.oxml.ns import qn
    return qn("p:pic")


def qn_cnvpr():
    from pptx.oxml.ns import qn
    return qn("p:cNvPr")


def qn_blip():
    from pptx.oxml.ns import qn
    return qn("a:blip")


def qn_embed():
    from pptx.oxml.ns import qn
    return qn("r:embed")


def pictures(deck):
    """{(slide number, picture name): sha256 of its image} for every picture of the deck, inside groups too."""
    from pptx import Presentation
    found = {}
    for n, slide in enumerate(Presentation(str(deck)).slides, 1):
        for pic in slide.shapes._spTree.iter(qn_pic()):
            rid = pic.find(".//" + qn_blip()).get(qn_embed())
            found[(n, pic.find(".//" + qn_cnvpr()).get("name"))] = hashlib.sha256(
                slide.part.related_part(rid).blob).hexdigest()
    return found


class DeckJob(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="pn-deck-job-")).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.home = self.tmp / "home" / ".profe-nakama"
        self.hidden = self.home / "topics" / "Unidad"
        self.work = self.hidden / "presentation"
        (self.work / "diapositivas").mkdir(parents=True)
        for d in ("drafts", "presentacion", "previews"):
            (self.hidden / d).mkdir()
        self.material = self.tmp / "Material"
        (self.material / "presentaciones").mkdir(parents=True)
        (self.hidden / "topic.json").write_text(json.dumps({"id": "x", "topic": "Unidad de prueba",
                                                            "folder": str(self.material)}), encoding="utf-8")
        (self.work / "diseno.py").write_text(DESIGN, encoding="utf-8")
        (self.hidden / "fonts").mkdir()
        for font in FONTS.glob("*.ttf"):
            shutil.copy(font, self.hidden / "fonts" / font.name)
        self.storyboard(RA1)
        for key in ("portada", "s1", "s2", "gracias"):
            (self.work / "diapositivas" / f"{key}.py").write_text(TITLE_ONLY, encoding="utf-8")
        for key in ("t1_uno", "t1_dos", "t2_uno"):
            (self.work / "diapositivas" / f"{key}.py").write_text(TEXT, encoding="utf-8")
        self.draft = self.hidden / "drafts" / "Unidad de prueba.pptx"
        self.teacher = self.material / "presentaciones" / "Unidad de prueba.pptx"

    def storyboard(self, *parts):
        (self.work / "contenido.py").write_text("SLIDES = [\n" + "".join(parts) + CLOSING + "]\n", encoding="utf-8")

    def armar(self, arguments="", title="Unidad de prueba"):
        (self.work / "armar.py").write_text(
            f'import sys\nimport deck_job\nsys.exit(deck_job.run({title!r}{arguments}))\n',
            encoding="utf-8")
        env = {**os.environ, "PROFE_NAKAMA_HOME": str(self.home), "PROFE_NAKAMA_NO_REPORTS": "1"}
        return subprocess.run([sys.executable, str(RUN), str(self.tmp / "data"), str(self.work / "armar.py")],
                              cwd=self.tmp, capture_output=True, text=True, env=env, timeout=300)

    def deliver_first_outcome(self):
        """Build RA 1 and hand it to the teacher, as the gate would; the previews are cleaned as kuma does."""
        self.armar()
        shutil.copy(self.draft, self.teacher)
        for png in (self.hidden / "previews").glob("*.png"):
            png.unlink()
        self.storyboard(RA1, RA2)

    def previews(self):
        return sorted(p.name for p in (self.hidden / "previews").glob("diapositiva-*.png"))

    def sheets(self):
        return sorted(p.name for p in (self.hidden / "previews").glob("hoja-*.png"))

    def gate(self, teacher=None):
        """What the delivery gate would say about the draft, finding by finding, as deliver.py scopes it."""
        import deliver
        import ownership
        own, scope = ownership.after_fix(teacher, self.draft) if teacher else (None, None)
        return [item for _, items in deliver.problems(str(self.draft), "presentacion", str(self.hidden / "fonts"),
                                                      scope=scope,
                                                      own=own) for item in items]

    def same_as_gate(self, out, teacher=None):
        """Every finding of the gate is printed, and nothing else is counted (a finding may hold line breaks)."""
        gate = self.gate(teacher)
        findings = out.split("Vista previa en ")[0]   # the sheet lines come after the findings
        for item in gate:
            self.assertIn(f"   {item}", findings)
        last = out.rstrip().splitlines()[-1]
        self.assertEqual(last, f"NO APROBADO: {len(gate)} falla(s)" if gate else "APROBADO")

    def test_one_call_builds_checks_and_previews_every_slide_of_a_first_outcome(self):
        run = self.armar()
        self.assertEqual(run.returncode, 1, run.stderr)
        self.assertIn("Armada: Unidad de prueba.pptx (5 diapositivas; vista previa: 1-5)", run.stdout)
        self.assertTrue(self.draft.is_file())
        self.assertEqual(self.previews(), [f"diapositiva-0{n}.png" for n in range(1, 6)])
        self.assertEqual(self.sheets(), ["hoja-01-04.png", "hoja-05.png"])
        self.assertIn("   hoja-01-04.png (diapositivas 1-4)", run.stdout)
        self.assertIn("salida «empty» (way-outs.md)", run.stdout)
        self.same_as_gate(run.stdout)

    def test_a_fix_before_the_first_delivery_previews_its_slides_and_is_checked_whole_like_the_gate(self):
        run = self.armar(', changed=["gracias"]')
        self.assertIn("vista previa: 5)", run.stdout, run.stderr)
        self.assertEqual(self.previews(), ["diapositiva-05.png"])
        self.assertEqual(self.sheets(), ["hoja-05.png"])
        self.assertGreater(len(self.gate()), 1)   # findings outside slide 5 count too, as in the gate
        self.same_as_gate(run.stdout)

    def test_a_key_not_in_the_storyboard_is_refused_before_building(self):
        run = self.armar(', changed=["t1_dso"]')
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("Estas claves no están en contenido.py: t1_dso.", run.stderr)
        self.assertNotIn("APROBADO", run.stdout)
        self.assertFalse(self.draft.exists())

    def test_on_the_teacher_deck_only_the_new_outcome_is_built_checked_and_previewed(self):
        self.deliver_first_outcome()
        before = digest(self.teacher)
        run = self.armar(', teacher=True, outcome=2')
        self.assertIn("Armada: Unidad de prueba.pptx (7 diapositivas; vista previa: 5-6)", run.stdout, run.stderr)
        self.assertEqual(self.previews(), ["diapositiva-05.png", "diapositiva-06.png"])
        self.assertEqual(self.sheets(), ["hoja-05-06.png"])
        self.assertEqual(digest(self.teacher), before)
        self.same_as_gate(run.stdout, self.teacher)

    def test_a_fix_on_the_teacher_deck_finds_its_slide_even_when_the_title_has_odd_spaces(self):
        self.deliver_first_outcome()
        run = self.armar(', teacher=True, outcome=1, redo=["t1_dos"], changed=["t1_dos"]')
        self.assertIn("vista previa: 4)", run.stdout, run.stderr)
        self.assertEqual(self.previews(), ["diapositiva-04.png"])
        self.same_as_gate(run.stdout, self.teacher)

    def test_a_slide_of_another_outcome_is_never_silently_skipped(self):
        self.deliver_first_outcome()
        run = self.armar(', teacher=True, outcome=2, redo=["t1_uno"]')
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("Solo se rehacen diapositivas del RA 2: t1_uno es de otro.", run.stderr)

    def test_a_delivered_deck_is_never_rebuilt(self):
        self.deliver_first_outcome()
        before = digest(self.teacher)
        run = self.armar()
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("La presentación ya está entregada (Unidad de prueba.pptx): nunca se rehace", run.stderr)
        self.assertIn("con teacher=True y outcome=<RA>", run.stderr)
        self.assertEqual(digest(self.teacher), before)

    def test_the_old_version_of_a_retitled_slide_leaves_the_deck(self):
        self.deliver_first_outcome()
        self.storyboard(RA1.replace('"Una idea clara"', '"La idea, retitulada"'), RA2)
        run = self.armar(', teacher=True, outcome=1, drop_titles=["Una idea clara"]')
        self.assertIn("Armada:", run.stdout, run.stderr)
        self.assertNotIn("Una idea clara", titles(self.draft))
        self.assertIn("La idea, retitulada", titles(self.draft))
        run = self.armar(', teacher=True, outcome=1, drop_titles=["No existe"]')
        self.assertIn("no tiene diapositivas con estos títulos: No existe.", run.stderr)

    def test_adding_an_outcome_keeps_the_credits_of_the_earlier_ones(self):
        """CC BY and CC BY-SA need their attribution: the credits list every photo of the merged deck, not only the
        outcome just added (T7 recheck, D2)."""
        from PIL import Image
        images = self.hidden / "images"     # the topic's own photo folder, where the program looks
        images.mkdir()
        Image.new("RGB", (1600, 1000), (120, 90, 60)).save(images / "volcan.jpg")
        (images / "index.json").write_text(json.dumps({"volcan": {
            "archivo": "volcan.jpg", "licencia": "CC BY 4.0", "origen": "commons", "titulo": "File:Volcán.jpg",
            "pagina": "https://commons.wikimedia.org/wiki/File:Volc%C3%A1n.jpg", "autor": "Autor de prueba"}}),
            encoding="utf-8")
        (self.work / "diapositivas" / "t1_uno.py").write_text(TEXT.replace(
            "    sl.click(tb)\n", '    sl.click(tb, e.photo(sl, sl.sh, "volcan", 900, 300, 300, 200))\n'),
            encoding="utf-8")
        credits = self.hidden / "presentacion" / "image-credits.md"
        self.armar()        # no folder named anywhere: the program gives the photos, the index and the credits
        self.assertIn("| 3 | `imagenes/volcan.jpg`", credits.read_text(encoding="utf-8"))
        self.deliver_first_outcome()
        run = self.armar(', teacher=True, outcome=2')
        self.assertIn("Armada:", run.stdout, run.stderr)
        self.assertIn("| 3 | `imagenes/volcan.jpg`", credits.read_text(encoding="utf-8"))

    def test_the_credits_say_how_to_fill_a_waiting_frame_and_where_the_photos_travel(self):
        images = self.hidden / "images"     # credits are written from the photo index; «lago» has no photo: it waits
        images.mkdir()
        (images / "index.json").write_text("{}", encoding="utf-8")
        (self.work / "diapositivas" / "t1_uno.py").write_text(TEXT.replace(
            "    sl.click(tb)\n", '    sl.click(tb, e.photo(sl, sl.sh, "lago", 900, 300, 300, 200))\n'),
            encoding="utf-8")
        self.armar()
        credits = (self.hidden / "presentacion" / "image-credits.md").read_text(encoding="utf-8")
        self.assertIn("Cambiar imagen", credits)          # today's frame: the default image, replaced in place
        self.assertIn("la foto sugerida está descrita en la tabla de abajo", credits)   # the slide shows no description
        self.assertNotIn("borde azul discontinuo", credits)
        self.assertNotIn("Formato de forma", credits)
        self.assertIn("Las fotos viajan dentro de la presentación", credits)

    def test_a_slide_paused_and_redone_at_once_is_refused_by_name(self):
        run = self.armar(', paused=["t1_uno"], changed=["t1_uno"]')
        self.assertIn("t1_uno está en paused y también en redo o changed", run.stderr)

    def test_a_paused_slide_is_left_out_of_the_build(self):
        run = self.armar(', paused=["t1_uno"]')
        self.assertIn("Armada: Unidad de prueba.pptx (4 diapositivas", run.stdout, run.stderr)
        self.assertNotIn("Una idea clara", titles(self.draft))

    def test_the_images_handoff_is_always_written(self):
        self.armar()
        handoff = self.hidden / "presentacion" / "pending-images.json"
        self.assertEqual(json.loads(handoff.read_text(encoding="utf-8")), [])

    def test_the_handoff_says_what_to_look_for_from_the_design(self):
        """Without pending= the handoff takes the descriptions the design gave use_design (T6 review)."""
        (self.work / "diseno.py").write_text(
            DESIGN.replace('"E4E7EB"})', '"E4E7EB"}, pending={"volcan": "Un volcán activo"})'), encoding="utf-8")
        (self.work / "diapositivas" / "t1_uno.py").write_text(TEXT.replace(
            "    sl.click(tb)\n", '    sl.click(tb, e.photo(sl, sl.sh, "volcan", 900, 300, 300, 200))\n'),
            encoding="utf-8")
        self.armar()
        rows = json.loads((self.hidden / "presentacion" / "pending-images.json").read_text(encoding="utf-8"))
        self.assertEqual([(r["clave"], r["buscar"]) for r in rows], [("volcan", "Un volcán activo")])

    def test_a_control_the_teacher_forced_is_left_out_as_the_gate_does(self):
        (self.home / "preferences").mkdir()
        (self.home / "preferences" / "preferences.md").write_text(
            "[presentación] Forzado (empty) «quiero diapositivas con aire» (2026-12-02)\n", encoding="utf-8")
        run = self.armar()
        self.assertIn("Armada:", run.stdout, run.stderr)
        self.assertNotIn("salida «empty»", run.stdout)
        self.assertIn("salida «variety»", run.stdout)

    def test_a_title_that_is_not_a_file_name_is_refused(self):
        run = self.armar(title="4G/5G")
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("no puede ser el nombre de un archivo", run.stderr)

    def test_a_title_windows_refuses_as_a_file_name_is_refused(self):
        for title in ("Redes: TCP", "¿Qué es TCP?", "A*B", "Fin.", "Fin "):
            run = self.armar(title=title)
            self.assertNotEqual(run.returncode, 0, title)
            self.assertIn("no puede ser el nombre de un archivo", run.stderr, title)
            self.assertNotIn("Armada:", run.stdout, title)

    def test_the_slide_code_still_runs_in_the_cage(self):
        outside = self.tmp / "fuera.txt"
        (self.work / "diapositivas" / "t1_uno.py").write_text(
            f'def build(sl, c):\n    open(r"{outside}", "w").write("x")\n', encoding="utf-8")
        run = self.armar()
        self.assertEqual(run.returncode, 1)
        self.assertIn("El guion de trabajo solo escribe dentro de la carpeta oculta del tema", run.stderr)
        self.assertFalse(outside.exists())

    def test_with_the_teacher_deck_the_outcome_is_required(self):
        self.deliver_first_outcome()
        run = self.armar(', teacher=True')
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("hace falta outcome=", run.stderr)

    # ------------------------------------------------------------------ no folder in the deck's files (group 9 part 2a)
    def script(self, source):
        """Run a work script of the job through the launcher's cage, as the crew's armar.py runs."""
        (self.work / "armar.py").write_text(source, encoding="utf-8")
        env = {**os.environ, "PROFE_NAKAMA_HOME": str(self.home), "PROFE_NAKAMA_NO_REPORTS": "1"}
        return subprocess.run([sys.executable, str(RUN), str(self.tmp / "data"), str(self.work / "armar.py")],
                              cwd=self.tmp, capture_output=True, text=True, env=env, timeout=300)

    def with_photo(self):
        """A photo of the topic in its own images/ folder and a slide that asks for it, still with no image yet."""
        from PIL import Image
        (self.hidden / "images").mkdir(exist_ok=True)
        Image.new("RGB", (1600, 1000), (120, 90, 60)).save(self.hidden / "images" / "volcan.jpg")
        (self.hidden / "images" / "index.json").write_text(json.dumps({"volcan": {
            "archivo": "volcan.jpg", "licencia": "CC BY 4.0", "origen": "commons", "titulo": "File:Volcán.jpg",
            "pagina": "https://commons.wikimedia.org/wiki/File:Volc%C3%A1n.jpg", "autor": "Autor de prueba"}}),
            encoding="utf-8")

    # ------------------------------------------------------------------ whose picture is it (group 9 part 4, Unit 1)
    PHOTO = '    sl.click(tb, e.photo(sl, sl.sh, "{key}", 900, 300, 300, 200, content=True, alt="Foto"))\n'

    def photo_and_frame(self):
        """t1_uno shows the photo «volcan» (its file is in images/); t1_dos waits for «lago» (no file yet)."""
        self.with_photo()
        for slide, key in (("t1_uno", "volcan"), ("t1_dos", "lago")):
            (self.work / "diapositivas" / f"{slide}.py").write_text(
                TEXT.replace("    sl.click(tb)\n", self.PHOTO.format(key=key)), encoding="utf-8")

    def placed(self):
        path = self.hidden / "images" / "placed.json"
        return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None

    def deliver_draft(self):
        """The delivery gate's copy into presentaciones/ (deliver.py writes the stamp and the ownership record)."""
        import deliver
        with mock.patch.dict(os.environ, {"PROFE_NAKAMA_HOME": str(self.home)}):
            ok, _ = deliver.deliver(str(self.draft), str(self.teacher), "presentacion", fonts=str(self.hidden / "fonts"),
                                    skip_gate=True)
        self.assertTrue(ok)

    def delivered_photo_and_frame(self):
        self.photo_and_frame()
        run = self.armar()
        self.assertIn("Armada:", run.stdout, run.stderr)
        self.deliver_draft()
        return self.placed()

    def classify(self, placed):
        import deck_job
        return deck_job.frame_pictures(self.teacher, {"t1_uno": 3, "t1_dos": 4}, placed)

    def edit_teacher_deck(self, change):
        """Open the delivered deck as PowerPoint would, apply `change(slides)` and save it in place."""
        from pptx import Presentation
        prs = Presentation(str(self.teacher))
        change(list(prs.slides))
        prs.save(str(self.teacher))

    @staticmethod
    def swap_picture(slide, prefix, colour):
        """«Cambiar imagen»: the picture keeps its name and place, its image is another one (same format)."""
        import io
        from PIL import Image
        for pic in slide.shapes._spTree.iter(qn_pic()):
            name = pic.find(".//" + qn_cnvpr()).get("name")
            if name.startswith(prefix):
                rid = pic.find(".//" + qn_blip()).get(qn_embed())
                part = slide.part.related_part(rid)
                out = io.BytesIO()
                Image.new("RGB", (640, 480), colour).save(out, "PNG" if part.partname.endswith(".png") else "JPEG")
                part._blob = out.getvalue()
                return
        raise AssertionError(f"no picture named {prefix}")

    @staticmethod
    def fingerprints(placed):
        """placed.json as Unit 1 wrote it: the byte fingerprints only (Unit 2 adds the pixel fingerprint and the shot)."""
        return {k: {p: {r: v[r] for r in ("foto", "marco")} for p, v in slots.items()} for k, slots in placed.items()}

    def test_the_build_records_each_frame_with_its_pixels_and_each_photo_with_its_shot(self):
        """Unit 2: next to the byte fingerprints, placed.json holds the pixel fingerprint of each waiting frame's default
        image (so a PowerPoint that re-encodes the PNG still leaves it recognised) and each photo's shot (focus,
        inverted slide, alternative text, content mark), the inverted slide's included. A built photo is no pending frame."""
        import io
        import deck_job
        from PIL import Image
        placed = self.delivered_photo_and_frame()
        found = pictures(self.draft)
        photo, frame = found[(3, "Imagen: volcan")], found[(4, "Marco de imagen pendiente: lago")]
        self.assertEqual(placed["t1_uno"]["volcan"]["toma"],
                         {"foco": [0.5, 0.5], "invertida": False, "alt": "Foto", "contenido": True})
        self.assertEqual(placed["t1_dos"]["lago"]["toma"],
                         {"foco": [0.5, 0.5], "invertida": True, "alt": "Foto", "contenido": True})
        self.assertNotIn("marco_pixeles", placed["t1_uno"]["volcan"])
        self.assertEqual(placed["t1_uno"]["volcan"]["foto"], [photo])
        self.assertEqual(placed["t1_dos"]["lago"]["marco"], [frame])
        from pptx import Presentation
        pic = next(p for p in Presentation(str(self.draft)).slides[3].shapes._spTree.iter(qn_pic()))
        blob = Presentation(str(self.draft)).slides[3].part.related_part(pic.find(".//" + qn_blip()).get(qn_embed())).blob
        self.assertEqual(placed["t1_dos"]["lago"]["marco_pixeles"], [deck_job._pixel_print(blob)])
        again = io.BytesIO()
        Image.open(io.BytesIO(blob)).save(again, "PNG", optimize=True, compress_level=1)
        self.assertEqual(deck_job._pixel_print(again.getvalue()), deck_job._pixel_print(blob))   # same pixels, same print
        other = Image.open(io.BytesIO(blob)).convert("RGB")
        other.putpixel((3, 3), (1, 2, 3))
        again = io.BytesIO()
        other.save(again, "PNG")
        self.assertNotEqual(deck_job._pixel_print(again.getvalue()), deck_job._pixel_print(blob))
        rows = json.loads((self.hidden / "presentacion" / "pending-images.json").read_text(encoding="utf-8"))
        self.assertEqual([r["clave"] for r in rows], ["lago"])      # the built photo gives no pending row
        credits = (self.hidden / "presentacion" / "image-credits.md").read_text(encoding="utf-8")
        self.assertIn("| 3 | `imagenes/volcan.jpg`", credits)
        self.assertNotIn("«volcan»", credits)         # a built photo is no pending credit line
        self.assertIn("| 4 | «lago» |", credits)

    def test_a_shot_records_the_focus_and_is_replaced_on_a_new_build(self):
        (self.work / "diapositivas" / "t1_uno.py").write_text(TEXT.replace(
            "    sl.click(tb)\n", '    sl.click(tb, e.photo(sl, sl.sh, "volcan", 900, 300, 300, 200, focus=(0.2, 0.7), '
            'alt="Un volcán"))\n'), encoding="utf-8")
        self.with_photo()
        run = self.armar()
        self.assertIn("Armada:", run.stdout, run.stderr)
        self.assertEqual(self.placed()["t1_uno"]["volcan"]["toma"],
                         {"foco": [0.2, 0.7], "invertida": False, "alt": "Un volcán", "contenido": False})
        (self.work / "diapositivas" / "t1_uno.py").write_text(TEXT.replace(
            "    sl.click(tb)\n", '    sl.click(tb, e.photo(sl, sl.sh, "volcan", 900, 300, 300, 200, focus=(0.4, 0.4)))\n'),
            encoding="utf-8")
        run = self.armar(', changed=["t1_uno"]')
        self.assertIn("Armada:", run.stdout, run.stderr)
        toma = self.placed()["t1_uno"]["volcan"]["toma"]
        self.assertEqual((toma["foco"], toma["alt"]), ([0.4, 0.4], "volcan"))

    def test_the_credits_and_the_handoff_find_a_bare_photo_and_a_frame_inside_a_named_group(self):
        """A photo is a bare «Imagen: <key>» (or inside the group a builder named); a waiting frame the builder named
        sits in that group: the credits still list the photo and the handoff the frame."""
        import types
        import deck_job
        self.with_photo()
        for slide, key in (("t1_uno", "volcan"), ("t1_dos", "lago")):
            (self.work / "diapositivas" / f"{slide}.py").write_text(TEXT.replace(
                "    sl.click(tb)\n", f'    sl.click(tb, e.photo(sl, sl.sh, "{key}", 900, 300, 300, 200, name="Tarjeta"))\n'),
                encoding="utf-8")
        run = self.armar()
        self.assertIn("Armada:", run.stdout, run.stderr)
        rows = json.loads((self.hidden / "presentacion" / "pending-images.json").read_text(encoding="utf-8"))
        self.assertEqual([(r["diapositiva"], r["clave"]) for r in rows], [(4, "lago")])
        self.assertIn("| 3 | `imagenes/volcan.jpg`",
                      (self.hidden / "presentacion" / "image-credits.md").read_text(encoding="utf-8"))
        self.deliver_draft()
        found = deck_job._merged_images(self.teacher, types.SimpleNamespace(images=[]), self.draft).images
        self.assertEqual(sorted(found), [(3, "volcan", "foto"), (4, "lago", "pendiente")])

    def test_the_pixel_fingerprint_is_computed_only_for_waiting_frames(self):
        import deck_job
        self.delivered_photo_and_frame()
        seen = []
        real = deck_job._pixel_print
        with mock.patch.object(deck_job, "_pixel_print", side_effect=lambda blob: seen.append(blob) or real(blob)):
            deck_job.record_placed(self.hidden, self.draft, [None, None, "t1_uno", "t1_dos", None], {})
        self.assertEqual(len(seen), 1)      # the frame's default image; the photo's crop is never decoded
        photo = [p for p in deck_job._slot_pictures(__import__("pptx").Presentation(str(self.draft)).slides[2],
                                                    pixels=True) if p[1] == "foto"][0]
        self.assertEqual(photo[3], [None])

    def test_one_damaged_slot_of_placed_json_never_makes_the_other_slots_unreadable(self):
        import deck_job
        good = {"foto": ["a" * 64], "marco": [], "marco_pixeles": ["b" * 64],
                "toma": {"foco": [0.5, 0.5], "invertida": False, "alt": "x", "contenido": False}}
        (self.hidden / "images").mkdir(exist_ok=True)
        (self.hidden / "images" / "placed.json").write_text(json.dumps({
            "a": {"uno": dict(good)},
            "b": {"dos": {"foto": [], "marco": ["c" * 64], "marco_pixeles": "roto", "toma": {"foco": "roto"}}}}),
            encoding="utf-8")
        read = deck_job._read_placed(self.hidden)
        self.assertEqual(read["a"]["uno"], good)
        self.assertEqual(read["b"]["dos"], {"foto": [], "marco": ["c" * 64]})

    def test_the_first_build_writes_the_fingerprints_of_the_pictures_it_placed(self):
        """S-B: images/placed.json lists, per slide key and photo key, the sha256 of the photo crop under «foto» and of
        the default image of a waiting frame under «marco»; the delivered copy holds those same pictures; a rebuild
        adds no duplicate."""
        placed = self.delivered_photo_and_frame()
        found = pictures(self.draft)
        photo, frame = found[(3, "Imagen: volcan")], found[(4, "Marco de imagen pendiente: lago")]
        self.assertEqual(self.fingerprints(placed), {"t1_uno": {"volcan": {"foto": [photo], "marco": []}},
                                                     "t1_dos": {"lago": {"foto": [], "marco": [frame]}}})
        delivered = pictures(self.teacher)
        self.assertEqual((delivered[(3, "Imagen: volcan")], delivered[(4, "Marco de imagen pendiente: lago")]),
                         (photo, frame))
        run = self.armar(', teacher=True, outcome=1, redo=["t1_uno", "t1_dos"]')
        self.assertIn("Armada:", run.stdout, run.stderr)
        self.assertEqual(self.placed(), placed)

    def test_a_picture_of_the_teacher_is_never_recorded_as_the_plugins(self):
        """A picture the rebuild carries as the teacher's («Imagen del docente: <key>») never enters placed.json."""
        self.with_photo()
        (self.work / "diapositivas" / "t1_uno.py").write_text(TEXT.replace("    sl.click(tb)\n", (
            '    pic = sl.sh.add_picture(str(e.D.images / "volcan.jpg"), 900 * 9525, 300 * 9525, 300 * 9525, '
            '200 * 9525)\n    pic.name = "Imagen del docente: volcan"\n    sl.click(tb, pic)\n')), encoding="utf-8")
        run = self.armar()
        self.assertIn("Armada:", run.stdout, run.stderr)
        self.assertIn((3, "Imagen del docente: volcan"), pictures(self.draft))
        self.assertIsNone(self.placed())

    def test_the_plugins_pictures_are_told_by_their_fingerprints(self):
        """A default image is a frame still waiting; the plugin's crop is the plugin's photo."""
        placed = self.delivered_photo_and_frame()
        self.assertEqual(self.classify(placed), {("t1_uno", "volcan"): "plugin", ("t1_dos", "lago"): "waiting"})

    def test_a_picture_changed_with_cambiar_imagen_is_the_teachers(self):
        """A different picture in a waiting frame or in the plugin's photo is the teacher's, even if she kept the name."""
        placed = self.delivered_photo_and_frame()
        self.edit_teacher_deck(lambda s: (self.swap_picture(s[2], "Imagen: volcan", "red"),
                                          self.swap_picture(s[3], "Marco de imagen pendiente: lago", "green")))
        self.assertEqual(self.classify(placed), {("t1_uno", "volcan"): "teacher", ("t1_dos", "lago"): "teacher"})

    def test_a_job_made_before_the_fingerprints_tells_by_the_names_on_slides_the_teacher_never_touched(self):
        """No placed.json (an old job): an untouched slide is read by its names; on a slide the teacher changed (here
        only its text) the picture is hers, so nothing of hers is ever overwritten."""
        self.delivered_photo_and_frame()
        self.assertEqual(self.classify(None), {("t1_uno", "volcan"): "plugin", ("t1_dos", "lago"): "waiting"})

        def retext(slides):
            for sh in slides[2].shapes:
                if sh.has_text_frame and "párrafo" in sh.text_frame.text:
                    sh.text_frame.paragraphs[0].runs[0].text += " Cambiado."
        self.edit_teacher_deck(retext)
        self.assertEqual(self.classify({}), {("t1_uno", "volcan"): "teacher", ("t1_dos", "lago"): "waiting"})

    def test_fingerprints_that_do_not_match_the_deck_fail_towards_the_teacher(self):
        """A placed.json that does not match the delivered deck (another job's, damaged) never makes her picture the
        plugin's: any doubt keeps it."""
        self.delivered_photo_and_frame()
        wrong = {"t1_uno": {"volcan": {"foto": ["0" * 64], "marco": []}},
                 "t1_dos": {"lago": {"foto": [], "marco": ["1" * 64]}}}
        self.assertEqual(self.classify(wrong), {("t1_uno", "volcan"): "teacher", ("t1_dos", "lago"): "teacher"})

    def test_a_deck_without_the_stamp_is_the_teachers(self):
        """A deck re-saved by another program loses the stamp: every picture in it is the teacher's."""
        import stamp
        placed = self.delivered_photo_and_frame()
        stamp.write(self.teacher, {}, drop=lambda name: True)
        self.assertEqual(self.classify(placed), {("t1_uno", "volcan"): "teacher", ("t1_dos", "lago"): "teacher"})

    def test_an_old_frame_filled_as_a_shape_is_the_teachers(self):
        """An old frame filled with «Formato de forma ▸ Relleno» (a shape with a picture fill) is the teacher's; an old
        empty frame still waits."""
        from pptx.oxml import parse_xml
        placed = self.delivered_photo_and_frame()

        def old_frames(slides):
            tree = slides[3].shapes._spTree
            rid = next(tree.iter(qn_blip())).get(qn_embed())
            for n, (name, fill) in enumerate((("viejo", f'<a:blipFill><a:blip r:embed="{rid}"/><a:stretch>'
                                                        '<a:fillRect/></a:stretch></a:blipFill>'),
                                              ("vacio", "<a:noFill/>")), 90):
                tree.append(parse_xml(
                    '<p:sp xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
                    'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
                    'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
                    f'<p:nvSpPr><p:cNvPr id="{n}" name="Marco de imagen pendiente: {name}"/><p:cNvSpPr/><p:nvPr/>'
                    '</p:nvSpPr><p:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="952500" cy="952500"/></a:xfrm>'
                    f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom>{fill}</p:spPr></p:sp>'))
        self.edit_teacher_deck(old_frames)
        found = self.classify(placed)
        self.assertEqual((found[("t1_dos", "viejo")], found[("t1_dos", "vacio")], found[("t1_dos", "lago")]),
                         ("teacher", "waiting", "waiting"))

    # ------------------------------------------------------------------ the photos stage (group 9 part 4, Unit 2)
    FIXED = Path(__file__).resolve().parent / "fixtures" / "powerpoint-saved"
    # the storyboards of the PowerPoint-saved fixtures (unit0/make.py, unit0c/make.py): the same keys and titles
    UNIT0 = '''    {"key": "portada", "tipo": "portada", "titulo": "Unidad de prueba"},
    {"key": "con_foto", "tipo": "contenido", "ra": 1, "titulo": "Diapositiva con foto", "recursos": ["texto"],
     "pasos": ["auto"], "texto": "Esta foto la puso el plugin."},
    {"key": "con_marco", "tipo": "contenido", "ra": 1, "titulo": "Diapositiva con marco", "recursos": ["texto"],
     "pasos": ["auto"], "texto": "Este marco espera una foto."},
    {"key": "solo_texto", "tipo": "contenido", "ra": 1, "titulo": "Diapositiva solo con texto",
     "recursos": ["texto"], "pasos": ["auto"], "texto": "Solo texto."},
'''
    UNIT0B = UNIT0.replace('''    {"key": "con_marco", "tipo": "contenido", "ra": 1, "titulo": "Diapositiva con marco", "recursos": ["texto"],
     "pasos": ["auto"], "texto": "Este marco espera una foto."},
''', "")
    UNIT0C = '''    {"key": "portada", "tipo": "portada", "titulo": "Unidad de prueba"},
    {"key": "clara", "tipo": "contenido", "ra": 1, "titulo": "Diapositiva clara con marco", "recursos": ["texto", "imagen"],
     "pasos": ["auto"], "texto": "Cambiá solo este texto y guardá."},
    {"key": "oscura", "tipo": "contenido", "ra": 1, "titulo": "Diapositiva oscura con marco", "fondo": "invertido",
     "recursos": ["texto", "imagen"], "pasos": ["auto"], "texto": "En esta diapositiva no toques nada."},
'''
    SHOT = '    sl.click(tb, e.photo(sl, sl.sh, "{key}", 900, 300, 300, 200, content=True, alt="Foto"{kw}))\n'
    STAGE = ', teacher=True, outcome=1, redo="pendientes"'

    def add_file(self, key, size=(1600, 1000), row=True):
        """images/<key>.jpg, a gradient (so a crop shows where it was centred), and its row of the photo index."""
        import numpy as np
        from PIL import Image
        images = self.hidden / "images"
        images.mkdir(exist_ok=True)
        w, h = size
        shade = np.stack([np.broadcast_to(np.linspace(0, 255, w), (h, w)),
                          np.broadcast_to(np.linspace(0, 255, h)[:, None], (h, w)), np.full((h, w), 90.0)], -1)
        Image.fromarray(shade.astype("uint8")).save(images / f"{key}.jpg", quality=90)
        index = images / "index.json"
        rows = json.loads(index.read_text(encoding="utf-8")) if index.is_file() else {}
        if row:
            rows[key] = {"archivo": f"{key}.jpg", "licencia": "CC BY 4.0", "origen": "commons", "titulo": f"File:{key}.jpg",
                         "pagina": f"https://commons.wikimedia.org/wiki/File:{key}.jpg", "autor": "Autor de prueba"}
        index.write_text(json.dumps(rows), encoding="utf-8")

    def waiting(self, **slides):
        """Each slide file gets one waiting frame: slides = {slide key: (photo key, extra arguments of photo())}. The
        deck is built and delivered (so the ownership record exists); returns the fingerprints placed.json holds."""
        for slide, (key, kw) in slides.items():
            (self.work / "diapositivas" / f"{slide}.py").write_text(
                TEXT.replace("    sl.click(tb)\n", self.SHOT.format(key=key, kw=kw)), encoding="utf-8")
        run = self.armar()
        self.assertIn("Armada:", run.stdout, run.stderr)
        self.deliver_draft()
        return self.placed()

    def stage(self, extra=""):
        return self.armar(self.STAGE + extra)

    def powerpoint_job(self, name, slides):
        """The PowerPoint-saved deck `name` (tests/fixtures/powerpoint-saved) as the delivered deck of a job whose
        storyboard is `slides`, with the fingerprints and shots its build recorded. unit0 and unit0b were saved without
        an ownership record: it is written as their build would have had it."""
        import ownership
        shutil.copy(self.FIXED / f"{name}.pptx", self.teacher)
        self.storyboard(slides)
        if name == "unit0c":
            placed = json.loads((self.FIXED / "unit0c-placed.json").read_text(encoding="utf-8"))
        else:
            meta = json.loads((self.FIXED / f"{name}.json").read_text(encoding="utf-8"))
            placed = meta["placed"]
            ownership.write_record(self.teacher, meta["slide_hashes"])
        (self.hidden / "images").mkdir(exist_ok=True)
        (self.hidden / "images" / "placed.json").write_text(json.dumps(placed), encoding="utf-8")

    @staticmethod
    def change_picture(slide, prefix, colour):
        """«Cambiar imagen» as PowerPoint does it: a new image part and a new relationship for that one picture, the
        name kept, the alternative text and the title wiped (unit 0)."""
        import io
        from PIL import Image
        for pic in slide.shapes._spTree.iter(qn_pic()):
            cnv = pic.find(".//" + qn_cnvpr())
            if cnv.get("name").startswith(prefix):
                blip = pic.find(".//" + qn_blip())
                old = blip.get(qn_embed())
                out = io.BytesIO()
                Image.new("RGB", (640, 480), colour).save(out, "JPEG")
                _, rid = slide.part.get_or_add_image_part(io.BytesIO(out.getvalue()))
                blip.set(qn_embed(), rid)
                slide.part.drop_rel(old)
                for attr in ("descr", "title"):
                    cnv.attrib.pop(attr, None)
                return
        raise AssertionError(f"no picture named {prefix}")

    @staticmethod
    def slide_package(deck, n):
        """(slide xml, its rels) of the n-th slide of the deck, as bytes."""
        from pptx import Presentation
        name = str(Presentation(str(deck)).slides[n - 1].part.partname).lstrip("/")
        with zipfile.ZipFile(deck) as z:
            return z.read(name), z.read(name.replace("slides/", "slides/_rels/") + ".rels")

    @staticmethod
    def pic_of(deck, n, prefix):
        """The p:pic element of slide n whose name starts with `prefix`, and the bytes of its image."""
        from pptx import Presentation
        slide = Presentation(str(deck)).slides[n - 1]
        for pic in slide.shapes._spTree.iter(qn_pic()):
            if pic.find(".//" + qn_cnvpr()).get("name").startswith(prefix):
                return pic, slide.part.related_part(pic.find(".//" + qn_blip()).get(qn_embed())).blob
        raise AssertionError(f"no picture named {prefix} on slide {n}")

    def expected_crop(self, key, w, h, focus=(0.5, 0.5)):
        """The crop the engine makes for a photo `key` of the job at w by h design px."""
        import pptx_engine as pe
        with mock.patch.object(pe.D, "images", self.hidden / "images"):
            return pe.crop_cover(key, w, h, focus, fix=None).getvalue()

    def package(self, deck):
        with zipfile.ZipFile(deck) as z:
            return {n: z.read(n) for n in z.namelist()}

    def handoff(self):
        return json.loads((self.hidden / "presentacion" / "pending-images.json").read_text(encoding="utf-8"))

    def credits(self):
        return (self.hidden / "presentacion" / "image-credits.md").read_text(encoding="utf-8")

    def record(self):
        import ownership
        return ownership.read_record(self.teacher)

    def replace_with_draft(self):
        import deliver
        with mock.patch.dict(os.environ, {"PROFE_NAKAMA_HOME": str(self.home)}):
            ok, _ = deliver.deliver(str(self.draft), str(self.teacher), "presentacion", fonts=str(self.hidden / "fonts"),
                                    replace=True, skip_gate=True)
        self.assertTrue(ok)

    # -- 23
    def test_a_frame_she_filled_is_never_touched_listed_or_credited(self):
        self.powerpoint_job("unit0", self.UNIT0)
        self.add_file("paisaje")
        for with_file in (True, False):
            if with_file:
                self.add_file("lago")
            else:
                (self.hidden / "images" / "lago.jpg").unlink()
            run = self.stage()
            self.assertIn("Armada:", run.stdout, run.stderr)
            self.assertEqual(self.package(self.draft), self.package(self.teacher))     # her slides, rels and media as they are
            self.assertEqual(self.handoff(), [])
            self.assertNotIn("lago", self.credits())
            self.assertNotIn("Fotos puestas", run.stdout)
            if with_file:
                self.assertEqual(run.stdout.count("diapositiva 3 («Diapositiva con marco»)"), 1, run.stdout)
                self.assertIn("Marcos que ya tienen una imagen que no es la del plugin, sin tocar", run.stdout)
            else:
                self.assertIn("1 marco ya tiene una imagen suya.", run.stdout)
                self.assertNotIn("Marcos que ya tienen", run.stdout)

    def test_a_frame_she_filled_on_a_built_deck_is_never_touched(self):
        self.waiting(t1_uno=("lago", ""))
        self.add_file("lago")
        self.edit_teacher_deck(lambda s: self.change_picture(s[2], "Marco de imagen pendiente: lago", "green"))
        before = self.package(self.teacher)
        run = self.stage()
        self.assertIn("Armada:", run.stdout, run.stderr)
        self.assertEqual(self.package(self.draft), before)
        self.assertEqual(self.handoff(), [])
        self.assertNotIn("lago.jpg", self.credits())
        self.assertIn("diapositiva 3 («Una idea clara»)", run.stdout)

    def test_a_deck_with_no_waiting_frame_comes_back_as_it_was(self):
        """unit0b: only its text was edited in PowerPoint and its photo is the plugin's own."""
        self.powerpoint_job("unit0b", self.UNIT0B)
        self.add_file("paisaje")
        run = self.stage()
        self.assertIn("Armada:", run.stdout, run.stderr)
        self.assertEqual(self.package(self.draft), self.package(self.teacher))
        self.assertEqual(self.handoff(), [])
        self.assertNotIn("Fotos puestas", run.stdout)

    # -- 24
    def test_her_slide_keeps_her_text_place_and_animation_when_the_photo_goes_in(self):
        from pptx import Presentation
        import io
        from PIL import Image
        from lxml import etree
        from pptx.oxml.ns import qn
        import deck_job
        import ownership
        self.powerpoint_job("unit0c", self.UNIT0C)
        self.add_file("lago")
        before = self.package(self.teacher)
        pic_before, _ = self.pic_of(self.teacher, 2, "Marco de imagen pendiente: lago")
        run = self.stage()
        self.assertIn("Armada:", run.stdout, run.stderr)
        self.assertIn("Fotos puestas en su marco: diapositiva 2 («Diapositiva clara con marco»).", run.stdout)
        self.assertEqual(run.stdout.rstrip().splitlines()[-1], "APROBADO", run.stdout)
        pic, blob = self.pic_of(self.draft, 2, "Imagen: lago")
        cnv, was = pic.find(".//" + qn_cnvpr()), pic_before.find(".//" + qn_cnvpr())
        self.assertEqual((cnv.get("id"), cnv.get("descr"), cnv.get("title")), (was.get("id"), "Lago de prueba", "Imagen de contenido"))
        for tag in ("a:xfrm", "a:prstGeom"):
            self.assertEqual(etree.tostring(pic.find(".//" + qn(tag))), etree.tostring(pic_before.find(".//" + qn(tag))))
        size = Image.open(io.BytesIO(blob)).size
        self.assertAlmostEqual(size[0] / size[1], 360 / 240, delta=0.01)
        self.assertGreaterEqual(size[0] / 360, 1.5)
        xml, other = self.slide_package(self.draft, 2)[0], self.slide_package(self.teacher, 2)[0]
        self.assertIn("Cambiá solo este texto cambios".encode(), xml)
        self.assertEqual(xml.split(b"<p:timing")[1].split(b"</p:timing>")[0], other.split(b"<p:timing")[1].split(b"</p:timing>")[0])
        after = self.package(self.draft)
        for name, data in before.items():     # every other slide, as it was
            if name.startswith("ppt/slides/") and "slide2" not in name:
                self.assertEqual(after[name], data, name)
        self.assertEqual(deck_job._titles(self.draft), deck_job._titles(self.teacher))
        import exam_docx
        order = lambda deck: [p._element.find(".//" + qn_cnvpr()).get("id")      # noqa: E731  (the exam counts them in this order)
                              for p in exam_docx._deck_pictures(Presentation(str(deck)).slides[1])]
        self.assertEqual(order(self.draft), order(self.teacher))
        self.replace_with_draft()
        self.assertNotIn(ownership.slide_hash(Presentation(str(self.teacher)).slides[1]), self.record())   # still hers
        placed = self.placed()
        self.assertIn(hashlib.sha256(blob).hexdigest(), placed["clara"]["lago"]["foto"])
        found = deck_job.frame_pictures(self.teacher, {"clara": 2, "oscura": 3}, placed)
        self.assertEqual(found[("clara", "lago")], "plugin")
        self.stage()
        self.assertEqual([r["clave"] for r in self.handoff()], ["bosque"])
        self.assertIn("lago.jpg", self.credits())
        self.assertEqual(self.package(self.draft), self.package(self.teacher))      # a second run changes nothing

    def test_her_frame_moved_and_resized_gets_a_crop_of_its_new_proportions(self):
        import io
        from PIL import Image
        self.waiting(t1_uno=("lago", ""))
        self.add_file("lago")

        def move(slides):
            for sh in slides[2].shapes:
                if sh.name.startswith("Marco de imagen pendiente"):
                    sh.left, sh.top, sh.width, sh.height = 100 * 9525, 500 * 9525, 400 * 9525, 200 * 9525
                elif sh.has_text_frame and "párrafo" in sh.text_frame.text:
                    sh.text_frame.paragraphs[0].runs[0].text += " Cambiado."
        self.edit_teacher_deck(move)
        was, _ = self.pic_of(self.teacher, 3, "Marco de imagen pendiente: lago")
        run = self.stage()
        self.assertIn("Fotos puestas en su marco: diapositiva 3 («Una idea clara»).", run.stdout)
        pic, blob = self.pic_of(self.draft, 3, "Imagen: lago")
        self.assertEqual(pic.find(".//" + qn_cnvpr()).get("id"), was.find(".//" + qn_cnvpr()).get("id"))
        self.assertEqual(pic.find(".//{*}xfrm").find("{*}off").attrib, was.find(".//{*}xfrm").find("{*}off").attrib)
        size = Image.open(io.BytesIO(blob)).size
        self.assertAlmostEqual(size[0] / size[1], 2.0, delta=0.01)
        self.assertIn(b"Cambiado.", self.slide_package(self.draft, 3)[0])
        self.assertEqual(run.stdout.rstrip().splitlines()[-1], "APROBADO", run.stdout)

    # -- 25
    def test_an_edit_the_hash_cannot_see_is_kept_and_the_slide_counts_as_the_plugins(self):
        from pptx import Presentation
        import ownership
        self.waiting(t1_uno=("lago", ""), t1_dos=("bosque", ""))
        self.add_file("lago")
        self.add_file("bosque")

        def edit(slides):
            tree = slides[2].shapes._spTree
            next(tree.iter(qn_pic())).find(".//{*}prstGeom").set("prst", "snip1Rect")
            timing = slides[3]._element.find("{*}timing")
            slides[3]._element.remove(timing)
        self.edit_teacher_deck(edit)
        run = self.stage()
        self.assertIn("Fotos puestas en su marco", run.stdout, run.stderr)
        pic, _ = self.pic_of(self.draft, 3, "Imagen: lago")
        self.assertEqual(pic.find(".//{*}prstGeom").get("prst"), "snip1Rect")
        self.assertIsNone(Presentation(str(self.draft)).slides[3]._element.find("{*}timing"))
        self.replace_with_draft()
        record = self.record()
        self.assertTrue(all(ownership.slide_hash(s) in record for s in list(Presentation(str(self.teacher)).slides)[2:4]))

    # -- 26
    def test_a_slide_she_never_touched_gets_its_photo_in_place_and_is_checked(self):
        from pptx import Presentation
        import ownership
        self.waiting(t1_uno=("lago", ""))
        self.add_file("lago")
        ids = [s.slide_id for s in Presentation(str(self.teacher)).slides]
        run = self.stage()
        self.assertIn("Fotos puestas en su marco: diapositiva 3 («Una idea clara»).", run.stdout)
        slides = Presentation(str(self.draft)).slides
        self.assertEqual([s.slide_id for s in slides], ids)
        own, scope = ownership.after_fix(self.teacher, self.draft)
        new = ownership.slide_hash(slides[2])
        self.assertIn(new, scope)
        self.assertIn("lago.jpg", self.credits())
        self.replace_with_draft()
        self.assertIn(new, self.record())

    # -- 27
    def test_on_another_computer_a_placed_photo_is_left_and_the_waiting_frame_is_filled_with_its_shot(self):
        self.with_photo()
        placed = self.waiting(t1_uno=("volcan", ""), t1_dos=("lago", ", focus=(0.2, 0.7)"))
        self.assertIn("lago", placed["t1_dos"])
        _, volcan = self.pic_of(self.teacher, 3, "Imagen: volcan")
        (self.hidden / "images" / "volcan.jpg").unlink()
        self.add_file("lago")
        run = self.stage()
        self.assertIn("Fotos puestas en su marco: diapositiva 4", run.stdout, run.stderr)
        self.assertEqual(self.pic_of(self.draft, 3, "Imagen: volcan")[1], volcan)
        self.assertEqual(self.pic_of(self.draft, 4, "Imagen: lago")[1], self.expected_crop("lago", 300, 200, (0.2, 0.7)))

    # -- 28
    def test_a_frame_is_found_by_the_frame_never_by_the_slide_title_or_place(self):
        from pptx import Presentation
        extra = ('    {"key": "t1_tres", "tipo": "contenido", "ra": 1, "titulo": "Una idea clara", "recursos": ["texto"],\n'
                 '     "pasos": ["auto"], "texto": "Una copia de la primera."},\n')
        self.storyboard(RA1 + extra)
        (self.work / "diapositivas" / "t1_tres.py").write_text(TEXT, encoding="utf-8")
        self.waiting(t1_uno=("lago", ""), t1_dos=("bosque", ""), t1_tres=("lago", ""))
        self.add_file("lago")
        self.add_file("bosque")

        def edit(slides):
            for sh in slides[3].shapes:
                if sh.name.startswith("Título"):
                    sh.text_frame.paragraphs[0].runs[0].text = "Retitulada por la docente"
        self.edit_teacher_deck(edit)
        prs = Presentation(str(self.teacher))
        lst = prs.slides._sldIdLst
        last = lst[4]            # the copy of t1_uno goes before the first slide of the outcome
        lst.remove(last)
        lst.insert(0, last)
        prs.save(str(self.teacher))
        count = len(Presentation(str(self.teacher)).slides)
        run = self.stage()
        self.assertEqual(len(Presentation(str(self.draft)).slides), count)
        self.assertEqual(run.stdout.count("Fotos puestas en su marco"), 1, run.stdout)
        names = [sorted(n for n in (sh.name for sh in s.shapes) if n.startswith(("Imagen: ", "Marco de imagen")))
                 for s in Presentation(str(self.draft)).slides]
        self.assertEqual([x for x in names if x], [["Imagen: lago"], ["Imagen: lago"], ["Imagen: bosque"]])

    # -- 29
    def test_an_old_job_without_fingerprints_fills_what_is_untouched_and_keeps_what_is_hers(self):
        from pptx.oxml import parse_xml
        extra = ('    {"key": "t1_tres", "tipo": "contenido", "ra": 1, "titulo": "Una tercera idea", "recursos": ["texto"],\n'
                 '     "pasos": ["auto"], "texto": "Otro párrafo de prueba."},\n')
        self.storyboard(RA1 + extra)
        (self.work / "diapositivas" / "t1_tres.py").write_text(TEXT, encoding="utf-8")
        self.waiting(t1_uno=("lago", ""), t1_dos=("bosque", ""), t1_tres=("rio", ""))
        (self.hidden / "images" / "placed.json").unlink()
        for key in ("lago", "bosque", "rio"):
            self.add_file(key)

        def edit(slides):
            pic = next(slides[3].shapes._spTree.iter(qn_pic()))
            sp = pic.find("{*}spPr")
            sp.append(parse_xml('<a:ln xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" w="19050">'
                                '<a:prstDash val="dash"/></a:ln>'))     # a line with no colour: the slide's hash cannot see it
            for sh in slides[4].shapes:
                if sh.has_text_frame and "párrafo" in sh.text_frame.text:
                    sh.text_frame.paragraphs[0].runs[0].text += " Cambiado."
        self.edit_teacher_deck(edit)
        run = self.stage()
        out = run.stdout
        self.assertIn("Fotos puestas en su marco: diapositiva 3 («Una idea clara»), diapositiva 4", out, run.stderr)
        self.assertIn("Diapositiva 3 («Una idea clara»): la foto se puso centrada y con el color del diseño, porque la "
                      "diapositiva se hizo con una versión anterior del plugin.", out)
        self.assertIn("Diapositiva 4 («Otra idea clara»): el marco se hizo con una versión anterior del plugin; si trae un "
                      "borde o una sombra, quedó como estaba.", out)
        self.assertIn("diapositiva 5 («Una tercera idea»)", out.split("sin tocar")[1])
        self.assertEqual(self.pic_of(self.draft, 3, "Imagen: lago")[1], self.expected_crop("lago", 300, 200))
        pic, _ = self.pic_of(self.draft, 4, "Imagen: bosque")
        self.assertIsNotNone(pic.find(".//{*}ln"))
        self.pic_of(self.draft, 5, "Marco de imagen pendiente: rio")

    def test_an_old_job_can_run_the_photos_stage_again_before_delivering(self):
        """Review R1-001/R3-001: the first run records the photo it put in the draft; the delivered deck still shows
        the default image, so a second run (the gate refused the draft) fills the frame again."""
        self.waiting(t1_uno=("lago", ""))
        (self.hidden / "images" / "placed.json").unlink()
        self.add_file("lago")
        first = self.stage()
        self.assertIn("Fotos puestas en su marco: diapositiva 3", first.stdout, first.stderr)
        again = self.stage()
        self.assertIn("Fotos puestas en su marco: diapositiva 3", again.stdout, again.stderr)
        self.assertEqual(self.pic_of(self.draft, 3, "Imagen: lago")[1], self.expected_crop("lago", 300, 200))

    def test_an_outcome_added_to_a_deck_without_the_stamp_hands_over_its_own_waiting_frames(self):
        """Review R3-002/R4-001: the slides built in this run are the plugin's even when the delivered deck lost its
        stamp; their waiting frames go to the images handoff."""
        import stamp
        (self.work / "diapositivas" / "t2_uno.py").write_text(
            TEXT.replace("    sl.click(tb)\n", self.SHOT.format(key="rio", kw="")), encoding="utf-8")
        self.deliver_first_outcome()
        stamp.write(self.teacher, {}, drop=lambda name: True)
        run = self.armar(', teacher=True, outcome=2')
        self.assertIn("Armada:", run.stdout, run.stderr)
        self.assertEqual([r["clave"] for r in self.handoff()], ["rio"])

    # -- 30
    def test_a_default_image_saved_again_with_the_same_pixels_is_still_a_waiting_frame(self):
        import io
        from PIL import Image
        self.waiting(t1_uno=("lago", ""), t1_dos=("bosque", ""))
        self.add_file("lago")
        self.add_file("bosque")

        def reencode(slides):
            for slide, change in ((slides[2], False), (slides[3], True)):
                for pic in slide.shapes._spTree.iter(qn_pic()):
                    part = slide.part.related_part(pic.find(".//" + qn_blip()).get(qn_embed()))
                    im = Image.open(io.BytesIO(part.blob)).convert("RGB")
                    if change:
                        im.putpixel((3, 3), (1, 2, 3))
                    out = io.BytesIO()
                    im.save(out, "PNG", compress_level=1)
                    part._blob = out.getvalue()
        self.edit_teacher_deck(reencode)
        run = self.stage()
        self.assertIn("Fotos puestas en su marco: diapositiva 3 («Una idea clara»).", run.stdout, run.stderr)
        self.pic_of(self.draft, 3, "Imagen: lago")
        self.pic_of(self.draft, 4, "Marco de imagen pendiente: bosque")
        self.assertIn("diapositiva 4 («Otra idea clara»)", run.stdout.split("sin tocar")[1])

    # -- 31
    def test_a_picture_of_hers_named_like_a_photo_is_left_and_only_the_waiting_frame_is_filled(self):
        self.with_photo()
        placed = self.waiting(t1_uno=("volcan", ""), t1_dos=("lago", ""))
        self.add_file("lago")
        self.edit_teacher_deck(lambda s: self.change_picture(s[2], "Imagen: volcan", "red"))
        _, hers = self.pic_of(self.teacher, 3, "Imagen: volcan")
        run = self.stage()
        self.assertIn("Fotos puestas en su marco: diapositiva 4", run.stdout, run.stderr)
        self.assertEqual(self.pic_of(self.draft, 3, "Imagen: volcan")[1], hers)
        now = self.placed()
        self.assertEqual(now["t1_uno"], placed["t1_uno"])
        self.assertEqual(len(now["t1_dos"]["lago"]["foto"]), 1)
        self.assertIn("volcan.jpg", self.credits())

    # -- 32
    DESIGN_FRAME = DESIGN + '''

def adorned(sl, parent, key, x, y, w, h, desc):
    g = e.group(sl.s.shapes, "Adorno")
    e.box(g.shapes, x - 20, y - 20, w + 40, h + 40, "rect", fill="C2410C", name="Bloque de color")
    e.picture_slot(sl, key, x, y, w, h, desc, geom="round1Rect", shapes=g.shapes)
    return g


e.use_design(pending_frame=adorned)
'''

    def test_a_design_group_is_one_frame_and_becomes_a_photo_when_it_is_filled(self):
        from pptx import Presentation
        (self.work / "diseno.py").write_text(self.DESIGN_FRAME, encoding="utf-8")
        self.waiting(t1_uno=("lago", ""))
        self.assertEqual([(r["diapositiva"], r["clave"]) for r in self.handoff()], [(3, "lago")])
        self.add_file("lago")
        run = self.stage()
        self.assertIn("Fotos puestas en su marco: diapositiva 3", run.stdout, run.stderr)
        group = next(sh for sh in Presentation(str(self.draft)).slides[2].shapes if sh.shape_type == 6)
        self.assertEqual(group.name, "Foto: lago")
        self.assertEqual([sh.name for sh in group.shapes], ["Bloque de color", "Imagen: lago"])
        self.assertEqual(self.handoff(), [])
        self.assertNotIn(self.PENDING_NAME, self.slide_package(self.draft, 3)[0].decode())

    PENDING_NAME = "Marco de imagen pendiente"

    # -- 33
    def test_a_frame_she_deleted_gives_nothing_to_fill_no_row_and_no_line(self):
        from pptx import Presentation
        (self.work / "diseno.py").write_text(self.DESIGN_FRAME, encoding="utf-8")
        self.waiting(t1_uno=("lago", ""), t1_dos=("bosque", ""))
        self.add_file("lago")
        self.add_file("bosque")

        def delete(slides):
            groups = [sh for s in (slides[2], slides[3]) for sh in s.shapes if sh.shape_type == 6]
            groups[0]._element.getparent().remove(groups[0]._element)       # the whole frame
            pic = next(groups[1]._element.iter(qn_pic()))
            pic.getparent().remove(pic)                                      # only the picture of the group
        self.edit_teacher_deck(delete)
        before = self.package(self.teacher)
        run = self.stage()
        self.assertEqual(self.package(self.draft), before)
        self.assertEqual(self.handoff(), [])
        for text in ("Fotos puestas", "ya tienen", "ya tiene", "versión anterior", "sin tocar"):
            self.assertNotIn(text, run.stdout)

    # -- 34
    def test_a_downloaded_photo_without_credits_is_not_placed(self):
        self.waiting(t1_uno=("lago", ""))
        self.add_file("lago", row=False)
        self.add_file("paisaje")      # the index exists but has no row for lago
        before = self.package(self.teacher)
        run = self.stage()
        self.assertEqual(self.package(self.draft), before)
        self.assertIn("Diapositiva 3 («Una idea clara»): la foto descargada no tiene sus créditos; no se pone.", run.stdout)

    # -- 35
    def test_an_old_dashed_frame_is_not_filled_and_says_so(self):
        from pptx.oxml import parse_xml
        self.waiting(t1_uno=("lago", ""))
        self.add_file("lago")

        def old(slides):
            pic = next(slides[2].shapes._spTree.iter(qn_pic()))
            tree = pic.getparent()
            pid = pic.find(".//" + qn_cnvpr()).get("id")
            tree.remove(pic)
            tree.append(parse_xml(
                '<p:sp xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
                'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
                '<p:nvSpPr><p:cNvPr id="%s" name="Marco de imagen pendiente: lago"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>'
                '<p:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="952500" cy="952500"/></a:xfrm>'
                '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:noFill/></p:spPr></p:sp>' % pid))
        self.edit_teacher_deck(old)
        run = self.stage()
        self.assertEqual(self.handoff(), [])
        self.assertIn("Diapositiva 3 («Una idea clara»): el marco es de una versión anterior del plugin; la foto no se "
                      "puede poner sola.", run.stdout)
        self.assertNotIn("Fotos puestas", run.stdout)

    # -- 36
    def test_a_key_on_two_slides_takes_the_shot_of_its_own_slide(self):
        self.waiting(t1_uno=("lago", ", focus=(0.1, 0.1)"), t1_dos=("lago", ", focus=(0.9, 0.9)"))
        self.add_file("lago")
        run = self.stage()
        self.assertIn("Fotos puestas en su marco: diapositiva 3 («Una idea clara»), diapositiva 4", run.stdout, run.stderr)
        first, second = (self.pic_of(self.draft, n, "Imagen: lago")[1] for n in (3, 4))
        self.assertEqual(first, self.expected_crop("lago", 300, 200, (0.1, 0.1)))
        self.assertEqual(second, self.expected_crop("lago", 300, 200, (0.9, 0.9)))

    # -- 37
    def test_the_stage_refuses_a_text_change_or_a_dropped_slide_without_a_traceback(self):
        for extra in (', changed=["t1_uno"]', ', drop_titles=["Una idea clara"]'):
            run = self.armar(self.STAGE + extra)
            self.assertNotEqual(run.returncode, 0)
            self.assertIn("no se combina con changed ni con drop_titles", run.stderr)
            self.assertNotIn("Traceback", run.stderr)

    def test_a_photo_too_small_for_her_enlarged_frame_says_so_on_her_slide_only(self):
        self.waiting(t1_uno=("lago", ""), t1_dos=("bosque", ""))
        self.add_file("lago", size=(200, 130))
        self.add_file("bosque", size=(200, 130))

        def enlarge_and_retext(slides):
            for sh in slides[2].shapes:
                if sh.name.startswith("Marco de imagen pendiente"):
                    sh.width, sh.height = 600 * 9525, 400 * 9525
            for sh in slides[2].shapes:
                if sh.has_text_frame and "párrafo" in sh.text_frame.text:
                    sh.text_frame.paragraphs[0].runs[0].text += " Cambiado."
        self.edit_teacher_deck(enlarge_and_retext)
        run = self.stage()
        blur = "la foto puede verse algo borrosa porque el marco se agrandó después de buscarla."
        self.assertIn(f"Diapositiva 3 («Una idea clara»): {blur}", run.stdout, run.stderr)    # hers: the gate does not look
        self.assertNotIn("Diapositiva 4 («Otra idea clara»): " + blur, run.stdout)            # the plugin's: the gate does

    def test_an_inverted_slide_takes_the_colour_fix_of_the_inverted_design(self):
        brighten, darken = "lambda im: im.point(lambda v: min(255, v + 40))", "lambda im: im.point(lambda v: max(0, v - 40))"
        (self.work / "diseno.py").write_text(DESIGN.replace(
            'inverted={"background": "1F2933", "ink": "FFFFFF", "soft_ink": "E4E7EB"})',
            'inverted={"background": "1F2933", "ink": "FFFFFF", "soft_ink": "E4E7EB", "color_fix": %s},\n'
            '             color_fix=%s)' % (darken, brighten)), encoding="utf-8")
        self.waiting(t1_uno=("lago", ""), t1_dos=("bosque", ""))
        self.add_file("lago")
        self.add_file("bosque")
        self.stage()
        import pptx_engine as pe
        with mock.patch.object(pe.D, "images", self.hidden / "images"):
            light = pe.crop_cover("lago", 300, 200, fix=eval(brighten)).getvalue()
            dark = pe.crop_cover("bosque", 300, 200, fix=eval(darken)).getvalue()
        self.assertEqual(self.pic_of(self.draft, 3, "Imagen: lago")[1], light)
        self.assertEqual(self.pic_of(self.draft, 4, "Imagen: bosque")[1], dark)

    def test_a_rebuilt_slide_never_takes_the_id_of_a_slide_that_left_the_deck(self):
        """She edited the last slide of the outcome, then the storyboard retitles it: the old slide leaves and the rebuilt
        one must not reuse its id, or it would look like hers (not checked, not in the record)."""
        import ownership
        from pptx import Presentation
        self.deliver_first_outcome()
        run = self.armar(", teacher=True, outcome=2")
        self.assertIn("Armada:", run.stdout, run.stderr)
        self.replace_with_draft()

        def edit(slides):
            for sh in slides[-2].shapes:
                if sh.has_text_frame and "párrafo" in sh.text_frame.text:
                    sh.text_frame.paragraphs[0].runs[0].text += " Editado por la docente."
        self.edit_teacher_deck(edit)
        was = {s.slide_id for s in Presentation(str(self.teacher)).slides}
        self.storyboard(RA1, RA2.replace('"Idea del segundo RA"', '"Idea retitulada"'))
        run = self.armar(', teacher=True, outcome=2, redo=["t2_uno"], changed=["t2_uno"], '
                         'drop_titles=["Idea del segundo RA"]')
        self.assertIn("Armada:", run.stdout, run.stderr)
        draft = Presentation(str(self.draft))
        new = next(s for s in draft.slides if "retitulada" in " ".join(
            sh.text_frame.text for sh in s.shapes if sh.has_text_frame))
        self.assertNotIn(new.slide_id, was)
        own, scope = ownership.after_fix(self.teacher, self.draft)
        self.assertIn(ownership.slide_hash(new), scope)
        self.assertIn(ownership.slide_hash(new), own)

    def test_a_locked_draft_stops_the_stage_with_one_plain_line(self):
        self.waiting(t1_uno=("lago", ""))
        self.add_file("lago")
        (self.work / "armar.py").write_text(
            'import sys\nimport shutil\nfrom unittest import mock\nimport deck_job\n'
            'with mock.patch.object(shutil, "copyfile", side_effect=PermissionError("locked")):\n'
            f'    sys.exit(deck_job.run("Unidad de prueba"{self.STAGE}))\n', encoding="utf-8")
        env = {**os.environ, "PROFE_NAKAMA_HOME": str(self.home), "PROFE_NAKAMA_NO_REPORTS": "1"}
        run = subprocess.run([sys.executable, str(RUN), str(self.tmp / "data"), str(self.work / "armar.py")],
                             cwd=self.tmp, capture_output=True, text=True, env=env, timeout=300)
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("No se pudo guardar el borrador de la presentación: está abierto en otro programa.", run.stderr)
        self.assertNotIn("Traceback", run.stderr)

    # -- 38
    def test_the_stage_never_calls_the_slide_finder_of_the_old_stage(self):
        import ast
        tree = ast.parse((SCRIPTS / "deck_job.py").read_text(encoding="utf-8"))
        calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call) and (
            getattr(n.func, "attr", None) == "pending_keys" or getattr(n.func, "id", None) == "pending_keys")]
        self.assertEqual(calls, [])

    # -- 39
    def test_the_handoff_has_one_row_per_waiting_frame_with_the_size_of_its_picture(self):
        """A design's frame is a group with a block of colour around the picture: one row, the picture's size (the old
        handoff gave the group's); a frame inside a group a builder named is found too."""
        (self.work / "diseno.py").write_text(self.DESIGN_FRAME, encoding="utf-8")
        for slide, key, kw in (("t1_uno", "lago", ""), ("t1_dos", "bosque", ', name="Tarjeta"')):
            (self.work / "diapositivas" / f"{slide}.py").write_text(
                TEXT.replace("    sl.click(tb)\n", self.SHOT.format(key=key, kw=kw)), encoding="utf-8")
        self.armar()
        rows = self.handoff()
        self.assertEqual([(r["diapositiva"], r["clave"], r["ancho"], r["alto"]) for r in rows],
                         [(3, "lago", 300, 200), (4, "bosque", 300, 200)])
        self.assertTrue(all({"buscar", "palabras"} <= set(r) for r in rows))

    # ------------------------------------------------------------------ rebuilt slides keep every picture (group 9 part 4, Unit 3)
    FIX = ', teacher=True, outcome=1, redo=["t1_uno"], changed=["t1_uno"]'

    def pic_names(self, deck, n):
        from pptx import Presentation
        return [p.find(".//" + qn_cnvpr()).get("name") for p in Presentation(str(deck)).slides[n - 1].shapes._spTree.iter(qn_pic())]

    def delivered_photo(self, key="volcan", args=""):
        """RA 1 delivered with the photo `key` (its file in images/) on t1_uno; returns the bytes of its picture."""
        self.add_file(key)
        self.waiting(t1_uno=(key, args))
        return self.pic_of(self.teacher, 3, f"Imagen: {key}")[1]

    def lose_file(self, key):
        """Another computer: Nakama.txt brought images/index.json and placed.json, never the downloaded photo."""
        (self.hidden / "images" / f"{key}.jpg").unlink()

    def content_types(self, deck):
        import re
        return re.findall(r"<(?:Default|Override) [^>]*/>", self.package(deck)["[Content_Types].xml"].decode("utf8"))

    # -- 1 (F1)
    def test_a_slide_rebuilt_on_another_computer_keeps_the_photo_it_showed(self):
        before = self.delivered_photo()
        self.lose_file("volcan")
        run = self.armar(self.FIX)
        self.assertIn("Armada:", run.stdout, run.stderr)
        self.assertEqual(run.stdout.rstrip().splitlines()[-1], "APROBADO", run.stdout)
        self.assertEqual(self.pic_names(self.draft, 3), ["Imagen: volcan"])
        self.assertEqual(self.pic_of(self.draft, 3, "Imagen: volcan")[1], before)     # the same bytes, the same colours
        self.assertIn("volcan.jpg", self.credits())
        self.assertEqual(self.handoff(), [])
        self.assertEqual(self.placed()["t1_uno"]["volcan"]["foto"].count(hashlib.sha256(before).hexdigest()), 1)

    # -- 2 (previous behaviour)
    def test_on_the_same_computer_an_untouched_photo_is_rebuilt_from_its_file(self):
        self.delivered_photo()
        run = self.armar(self.FIX)
        self.assertIn("Armada:", run.stdout, run.stderr)
        self.assertEqual(self.pic_names(self.draft, 3), ["Imagen: volcan"])
        self.assertEqual(self.pic_of(self.draft, 3, "Imagen: volcan")[1], self.expected_crop("volcan", 300, 200))

    # -- 3 (F5)
    def test_a_photo_she_swapped_is_kept_as_hers_and_never_credited(self):
        import pptx_checks as chk
        from pptx import Presentation
        self.delivered_photo()
        self.edit_teacher_deck(lambda s: self.change_picture(s[2], "Imagen: volcan", "green"))
        hers = self.pic_of(self.teacher, 3, "Imagen: volcan")[1]
        run = self.armar(self.FIX)                                   # her photo's file is still here: it is not used
        self.assertIn("Armada:", run.stdout, run.stderr)
        self.assertEqual(self.pic_names(self.draft, 3), ["Imagen del docente: volcan"])
        self.assertEqual(self.pic_of(self.draft, 3, "Imagen del docente: volcan")[1], hers)
        self.assertNotIn("volcan.jpg", self.credits())
        self.assertEqual(self.handoff(), [])
        found = chk.check_photo_balance(Presentation(str(self.draft)), {"volcan": {"categoria": "mujer"}}, max_run=0)
        self.assertEqual(len(found), 1)                              # it counts as a photo of the deck
        self.assertEqual(self.placed()["t1_uno"]["volcan"]["foto"],                     # she is never recorded as the plugin
                         [hashlib.sha256(self.expected_crop("volcan", 300, 200)).hexdigest()])

    # -- 4 (F5)
    def test_a_frame_she_filled_keeps_her_picture_in_the_frames_shape_with_its_title_and_alternative_text(self):
        self.waiting(t1_uno=("lago", ""))
        self.add_file("lago")

        def fill(slides):
            self.change_picture(slides[2], "Marco de imagen pendiente: lago", "green")
            pic = next(p for p in slides[2].shapes._spTree.iter(qn_pic())
                       if p.find(".//" + qn_cnvpr()).get("name").startswith("Marco de imagen"))
            pic.find(".//" + qn_cnvpr()).set("descr", "Su foto del lago")
            pic.find(".//" + qn_cnvpr()).set("title", "Imagen de contenido")
        self.edit_teacher_deck(fill)
        old, hers = self.pic_of(self.teacher, 3, "Marco de imagen pendiente: lago")
        run = self.armar(self.FIX)
        self.assertIn("Armada:", run.stdout, run.stderr)
        self.assertEqual(self.pic_names(self.draft, 3), ["Imagen del docente: lago"])
        pic, blob = self.pic_of(self.draft, 3, "Imagen del docente: lago")
        self.assertEqual(blob, hers)
        cnv = pic.find(".//" + qn_cnvpr())
        self.assertEqual((cnv.get("descr"), cnv.get("title")), ("Su foto del lago", "Imagen de contenido"))
        geometry = lambda el: [(g.tag, dict(g.attrib), [dict(c.attrib) for c in g.iter()]) for g in el.iter() if g.tag.endswith("prstGeom")]
        self.assertEqual(geometry(pic), geometry(old))                # the frame's shape
        self.assertEqual(self.handoff(), [])
        self.assertNotIn("lago", self.credits())

    # -- 5 (F8)
    def stripped(self, stamp_too=True):
        """The delivered deck saved by a program that drops the picture names and the stamp (Google Slides, Keynote)."""
        import stamp

        def rename(slides):
            for slide in slides:
                for pic in slide.shapes._spTree.iter(qn_pic()):
                    pic.find(".//" + qn_cnvpr()).set("name", "Imagen 7")
        self.edit_teacher_deck(rename)
        if stamp_too:
            stamp.write(self.teacher, {}, drop=lambda name: True)

    def test_a_picture_with_the_frames_rectangle_is_carried_as_hers_when_the_names_are_gone(self):
        before = self.delivered_photo()
        self.stripped()
        run = self.armar(self.FIX)
        self.assertIn("Armada:", run.stdout, run.stderr)
        self.assertEqual(self.pic_names(self.draft, 3), ["Imagen del docente: volcan"])
        self.assertEqual(self.pic_of(self.draft, 3, "Imagen del docente: volcan")[1], before)
        self.assertEqual(self.handoff(), [])

    def test_with_the_names_gone_and_nothing_in_the_frames_place_the_frame_waits_and_is_reported(self):
        from pptx.util import Emu
        self.delivered_photo()
        self.lose_file("volcan")
        self.stripped(stamp_too=False)      # a deck without the stamp is all hers: its frames are never listed (Unit 1)
        self.edit_teacher_deck(lambda s: setattr(next(
            sh for sh in s[2].shapes if sh.shape_type == 13), "left", Emu(100 * 9525)))   # she moved it elsewhere
        run = self.armar(self.FIX)
        self.assertIn("Armada:", run.stdout, run.stderr)
        self.assertEqual(self.pic_names(self.draft, 3), ["Marco de imagen pendiente: volcan"])
        self.assertEqual([r["clave"] for r in self.handoff()], ["volcan"])

    # -- review advisories (R1-001, R3-002 / R4-002, R1-002 / R3-004 / R4-005, R4-002)
    def test_an_unnamed_picture_with_the_bytes_of_the_plugins_photo_is_the_plugins_and_stays_credited(self):
        self.delivered_photo()
        self.stripped(stamp_too=False)       # the program dropped the picture names and kept the stamp
        for lost in (False, True):
            if lost:
                self.lose_file("volcan")     # the copy the delivered deck holds is what is carried
            run = self.armar(self.FIX)
            self.assertIn("Armada:", run.stdout, run.stderr)
            self.assertEqual(self.pic_names(self.draft, 3), ["Imagen: volcan"], lost)
            self.assertIn("volcan", self.credits(), lost)
            self.assertNotIn("no se pudo conservar", run.stdout)

    def test_a_picture_she_put_on_a_slide_that_the_rebuild_cannot_keep_is_reported_never_dropped_silently(self):
        import io
        from PIL import Image
        from pptx.util import Emu
        self.delivered_photo()
        out = io.BytesIO()
        Image.new("RGB", (80, 60), "green").save(out, "PNG")
        self.edit_teacher_deck(lambda s: s[2].shapes.add_picture(
            io.BytesIO(out.getvalue()), Emu(40 * 9525), Emu(500 * 9525), Emu(160 * 9525), Emu(120 * 9525)))
        run = self.armar(self.FIX)
        self.assertIn("Armada:", run.stdout, run.stderr)
        line = "Diapositiva 3 («Una idea clara»): una imagen que usted había puesto en esta diapositiva no se pudo conservar"
        self.assertEqual(run.stdout.count(line), 1, run.stdout)
        self.assertIn("copia entregada anterior", run.stdout)

    def test_her_picture_in_a_frame_the_fix_removed_is_reported_never_dropped_silently(self):
        self.delivered_photo()
        self.edit_teacher_deck(lambda s: self.change_picture(s[2], "Imagen: volcan", "green"))     # hers now
        (self.work / "diapositivas" / "t1_uno.py").write_text(TEXT, encoding="utf-8")            # the fix removed the frame
        run = self.armar(self.FIX)
        self.assertIn("Armada:", run.stdout, run.stderr)
        self.assertEqual(self.pic_names(self.draft, 3), [])
        self.assertEqual(run.stdout.count("Diapositiva 3 («Una idea clara»): una imagen que usted había puesto"), 1,
                         run.stdout)

    def preview_script(self, error):
        return ('import sys\nfrom unittest import mock\nimport deck_job\nimport preview\n'
                f'with mock.patch.object(preview, "render_slide", side_effect={error}):\n'
                '    sys.exit(deck_job.run("Unidad de prueba"))\n')

    def test_any_other_error_while_drawing_a_preview_surfaces_and_is_never_blamed_on_an_image(self):
        for message in ("cannot open resource", "image file is truncated (3 bytes not processed)"):
            run = self.script(self.preview_script(f'OSError("{message}")'))
            self.assertNotIn("no se pudo dibujar su vista previa", run.stdout, message)
            self.assertIn(f"OSError: {message}", run.stderr)

    def test_a_full_disk_while_copying_the_draft_stops_the_stage_with_one_plain_line_and_leaves_no_partial_draft(self):
        self.waiting(t1_uno=("lago", ""))
        self.add_file("lago")
        before = digest(self.draft)
        (self.work / "armar.py").write_text(
            'import sys\nimport shutil\nfrom pathlib import Path\nfrom unittest import mock\nimport deck_job\n'
            'def copy(src, dst):\n    Path(dst).write_bytes(b"partial")\n    raise OSError(28, "No space left on device")\n'
            'with mock.patch.object(shutil, "copyfile", side_effect=copy):\n'
            f'    sys.exit(deck_job.run("Unidad de prueba"{self.STAGE}))\n', encoding="utf-8")
        env = {**os.environ, "PROFE_NAKAMA_HOME": str(self.home), "PROFE_NAKAMA_NO_REPORTS": "1"}
        run = subprocess.run([sys.executable, str(RUN), str(self.tmp / "data"), str(self.work / "armar.py")],
                             cwd=self.tmp, capture_output=True, text=True, env=env, timeout=300)
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("No se pudo guardar el borrador de la presentación: el disco está lleno o la carpeta no deja "
                      "escribir. Libere espacio o revise la carpeta y vuelva a correr.", run.stderr)
        self.assertNotIn("Traceback", run.stderr)
        self.assertEqual(digest(self.draft), before)         # the earlier draft is not left truncated

    # -- 6 (F7)
    def test_a_frame_grown_past_what_the_copy_covers_waits_for_a_new_photo_and_says_why(self):
        self.delivered_photo()
        self.lose_file("volcan")
        (self.work / "diapositivas" / "t1_uno.py").write_text(
            TEXT.replace("    sl.click(tb)\n", self.SHOT.format(key="volcan", kw="").replace("900, 300, 300, 200", "300, 300, 700, 400")),
            encoding="utf-8")
        run = self.armar(self.FIX)
        self.assertIn("Armada:", run.stdout, run.stderr)
        self.assertEqual(self.pic_names(self.draft, 3), ["Marco de imagen pendiente: volcan"])
        row = self.handoff()[0]
        self.assertEqual((row["clave"], row["ancho"], row["alto"]), ("volcan", 700, 400))
        self.assertIn("Diapositiva 3 («Una idea clara»): el marco se agrandó", run.stdout)
        self.assertEqual(run.stdout.count("el marco se agrandó"), 1)
        self.assertNotIn("volcan", run.stdout)

    # -- 7
    def test_the_copy_is_embedded_as_it_is_never_corrected_twice_and_a_new_shape_is_a_crop(self):
        with_fix = DESIGN + "import PIL.ImageOps as _ops\ne.D.color_fix = _ops.invert\n"
        (self.work / "diseno.py").write_text(with_fix, encoding="utf-8")
        before = self.delivered_photo()
        self.assertNotEqual(before, self.expected_crop("volcan", 300, 200, (0.5, 0.5)))   # the design's fix is in it
        self.lose_file("volcan")
        for frame, cropped in (("900, 300, 300, 200", False), ("900, 300, 300, 240", True)):
            (self.work / "diapositivas" / "t1_uno.py").write_text(
                TEXT.replace("    sl.click(tb)\n", self.SHOT.format(key="volcan", kw="").replace("900, 300, 300, 200", frame)),
                encoding="utf-8")
            run = self.armar(self.FIX)
            self.assertIn("Armada:", run.stdout, run.stderr)
            pic, blob = self.pic_of(self.draft, 3, "Imagen: volcan")
            self.assertEqual(blob, before, frame)
            self.assertEqual(pic.find(".//{http://schemas.openxmlformats.org/drawingml/2006/main}srcRect") is not None, cropped)

    # -- 8
    def carry_as_hers(self, ext, content_type, blob):
        """The delivered photo replaced, as «Cambiar imagen» would, by a picture of another format; rebuilt; returns the
        draft's picture and the part it relates to."""
        from pptx.opc.package import Part
        from pptx.opc.constants import RELATIONSHIP_TYPE as RT
        from pptx.opc.packuri import PackURI
        from pptx.parts.image import ImagePart

        def swap(slides):
            part = slides[2].part
            image = ImagePart(part.package.next_image_partname(ext), content_type, part.package, blob)
            rid = part.relate_to(image, RT.IMAGE)
            pic = next(p for p in slides[2].shapes._spTree.iter(qn_pic()) if p.find(".//" + qn_cnvpr()).get("name") == "Imagen: volcan")
            pic.find(".//" + qn_blip()).set(qn_embed(), rid)
        self.edit_teacher_deck(swap)
        run = self.armar(self.FIX)
        self.assertIn("Armada:", run.stdout, run.stderr)
        return run

    def test_her_picture_is_copied_byte_for_byte_with_its_own_format(self):
        import io
        from PIL import Image
        self.delivered_photo()
        original = self.teacher.read_bytes()
        image = Image.new("RGB", (64, 48), (200, 30, 30))
        for ext, fmt, ct in (("gif", "GIF", "image/gif"), ("bmp", "BMP", "image/bmp"), ("tiff", "TIFF", "image/tiff")):
            self.teacher.write_bytes(original)
            out = io.BytesIO()
            image.save(out, fmt)
            self.carry_as_hers(ext, ct, out.getvalue())
            pic, blob = self.pic_of(self.draft, 3, "Imagen del docente: volcan")
            self.assertEqual(blob, out.getvalue(), ext)
            related = [n for n in self.package(self.draft) if n.startswith("ppt/media/") and n.endswith("." + ext)]
            self.assertEqual(len(related), 1, ext)
            self.assertTrue(any(ct in c and (f'Extension="{ext}"' in c or related[0] in c) for c in self.content_types(self.draft)), ext)

    def test_a_picture_the_program_cannot_decode_is_copied_as_it_is_and_the_build_goes_on(self):
        import struct
        self.delivered_photo()
        header = struct.pack("<II4i4iIIIIIHHIII2iII", 1, 88, 0, 0, 99, 99, 0, 0, 2646, 2646, 0x464D4520, 0x10000, 108, 2, 1, 0, 0, 0, 0, 0, 1280, 720, 338, 190)
        emf = header[:88].ljust(88, b"\0") + struct.pack("<IIIII", 14, 20, 0, 16, 20)
        run = self.carry_as_hers("emf", "image/x-emf", emf)
        self.assertEqual(run.returncode, 0, run.stderr)       # the preview cannot draw an EMF here: it says so, never a traceback
        self.assertIn("Diapositiva 3: no se pudo dibujar su vista previa", run.stdout)
        self.assertEqual(self.pic_of(self.draft, 3, "Imagen del docente: volcan")[1], emf)
        self.assertTrue(any("image/x-emf" in c for c in self.content_types(self.draft)))
        self.assertEqual(self.handoff(), [])

    def test_a_vector_twin_of_her_picture_is_carried_with_it(self):
        from pptx.opc.constants import RELATIONSHIP_TYPE as RT
        from pptx.opc.package import Part
        from pptx.opc.packuri import PackURI
        from lxml import etree
        self.delivered_photo()
        svg = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><rect width="10" height="10" fill="red"/></svg>'

        def twin(slides):
            part = slides[2].part
            image = Part(PackURI(part.package.next_partname("/ppt/media/image%d.svg")), "image/svg+xml", part.package, svg)
            rid = part.relate_to(image, RT.IMAGE)
            blip = next(slides[2].shapes._spTree.iter(qn_blip()))
            ext = etree.SubElement(etree.SubElement(blip, "{http://schemas.openxmlformats.org/drawingml/2006/main}extLst"),
                                   "{http://schemas.openxmlformats.org/drawingml/2006/main}ext", uri="{96DAC541-7B7A-43D3-8B79-37D633B846F1}")
            etree.SubElement(ext, "{http://schemas.microsoft.com/office/drawing/2016/SVG/main}svgBlip",
                             {qn_embed(): rid}, nsmap={"asvg": "http://schemas.microsoft.com/office/drawing/2016/SVG/main"})
        self.edit_teacher_deck(twin)
        # her picture: the plugin's photo replaced by another image, so it is hers
        self.edit_teacher_deck(lambda s: self.change_picture(s[2], "Imagen: volcan", "green"))
        run = self.armar(self.FIX)
        self.assertIn("Armada:", run.stdout, run.stderr)
        files = self.package(self.draft)
        self.assertIn(svg, files.values())
        self.assertTrue(any("image/svg+xml" in c for c in self.content_types(self.draft)))

    # -- §10 point 1
    def test_a_retitled_slide_takes_the_photo_of_the_slide_it_replaces(self):
        before = self.delivered_photo()
        self.lose_file("volcan")
        self.storyboard(RA1.replace('"Una idea clara"', '"La idea, retitulada"'))
        run = self.armar(', teacher=True, outcome=1, redo=["t1_uno"], changed=["t1_uno"], drop_titles=["Una idea clara"]')
        self.assertIn("Armada:", run.stdout, run.stderr)
        self.assertIn("La idea, retitulada", titles(self.draft))
        self.assertNotIn("Una idea clara", titles(self.draft))
        slide = titles(self.draft).index("La idea, retitulada") + 1
        self.assertEqual(self.pic_of(self.draft, slide, "Imagen: volcan")[1], before)

    # -- §10 points 9 and 10
    def test_her_picture_keeps_its_place_in_the_order_of_the_slides_pictures_and_its_mark(self):
        from pptx import Presentation
        self.add_file("volcan")
        self.add_file("lago")
        (self.work / "diapositivas" / "t1_uno.py").write_text(TEXT.replace(
            "    sl.click(tb)\n", '    sl.click(tb, e.photo(sl, sl.sh, "volcan", 900, 300, 300, 200, content=True, alt="Foto"),\n'
                              '             e.photo(sl, sl.sh, "lago", 900, 520, 300, 150, content=True, alt="Foto"))\n'),
            encoding="utf-8")
        run = self.armar()
        self.assertIn("Armada:", run.stdout, run.stderr)
        self.deliver_draft()

        def swap(slides):
            self.change_picture(slides[2], "Imagen: volcan", "green")
            pic = next(p for p in slides[2].shapes._spTree.iter(qn_pic()) if p.find(".//" + qn_cnvpr()).get("name") == "Imagen: volcan")
            pic.find(".//" + qn_cnvpr()).set("title", "Imagen de contenido")
        self.edit_teacher_deck(swap)
        run = self.armar(self.FIX)
        self.assertIn("Armada:", run.stdout, run.stderr)
        self.assertEqual(self.pic_names(self.draft, 3), ["Imagen del docente: volcan", "Imagen: lago"])
        import exam_docx
        shown = exam_docx._deck_pictures(Presentation(str(self.draft)).slides[2])
        self.assertEqual([p.name for p in shown], ["Imagen del docente: volcan", "Imagen: lago"])
        self.assertEqual(shown[0]._element.nvPicPr.cNvPr.get("title"), "Imagen de contenido")

    # -- a linked picture of hers is kept as hers, its link intact
    def test_a_linked_picture_of_hers_keeps_its_link_and_is_never_credited_or_overwritten(self):
        from pptx.opc.constants import RELATIONSHIP_TYPE as RT
        from pptx import Presentation
        self.delivered_photo()
        url = "file:///C:/fotos/mia.jpg"

        def link(slides):
            part = slides[2].part
            rid = part.relate_to(url, RT.IMAGE, is_external=True)
            pic = next(p for p in slides[2].shapes._spTree.iter(qn_pic()) if p.find(".//" + qn_cnvpr()).get("name") == "Imagen: volcan")
            blip = pic.find(".//" + qn_blip())
            old = blip.get(qn_embed())
            del blip.attrib[qn_embed()]
            blip.set("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}link", rid)
            part.drop_rel(old)
        self.edit_teacher_deck(link)
        run = self.armar(self.FIX)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("Armada:", run.stdout, run.stderr)
        self.assertEqual(self.pic_names(self.draft, 3), ["Imagen del docente: volcan"])
        slide = Presentation(str(self.draft)).slides[2]
        pic = next(slide.shapes._spTree.iter(qn_pic()))
        blip = pic.find(".//" + qn_blip())
        rid = blip.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}link")
        self.assertIsNone(blip.get(qn_embed()))
        self.assertTrue(slide.part.rels[rid].is_external)
        self.assertEqual(slide.part.rels[rid].target_ref, url)
        self.assertNotIn("volcan.jpg", self.credits())
        self.assertEqual(self.handoff(), [])

    # -- the same photo key on two frames of one slide: each frame keeps what it showed
    def test_two_frames_of_one_key_each_keep_what_they_showed(self):
        import io
        from PIL import Image
        self.add_file("volcan")
        (self.work / "diapositivas" / "t1_uno.py").write_text(TEXT.replace(
            "    sl.click(tb)\n", '    sl.click(tb, e.photo(sl, sl.sh, "volcan", 900, 300, 300, 200, content=True, alt="Foto"),\n'
                              '             e.photo(sl, sl.sh, "volcan", 100, 450, 300, 200, content=True, alt="Foto"))\n'),
            encoding="utf-8")
        run = self.armar()
        self.assertIn("Armada:", run.stdout, run.stderr)
        self.deliver_draft()

        def swap_first(slides):
            pic = next(p for p in slides[2].shapes._spTree.iter(qn_pic()) if p.find(".//" + qn_cnvpr()).get("name") == "Imagen: volcan")
            out = io.BytesIO()
            Image.new("RGB", (640, 480), "green").save(out, "JPEG")
            _, rid = slides[2].part.get_or_add_image_part(io.BytesIO(out.getvalue()))
            pic.find(".//" + qn_blip()).set(qn_embed(), rid)
        before = [b for _, b in (self.pic_of(self.teacher, 3, "Imagen: volcan"),)]
        self.edit_teacher_deck(swap_first)
        from pptx import Presentation
        slide = Presentation(str(self.teacher)).slides[2]
        blobs = [slide.part.related_part(p.find(".//" + qn_blip()).get(qn_embed())).blob
                 for p in slide.shapes._spTree.iter(qn_pic())]
        self.lose_file("volcan")
        run = self.armar(self.FIX)
        self.assertIn("Armada:", run.stdout, run.stderr)
        self.assertEqual(self.pic_names(self.draft, 3), ["Imagen del docente: volcan", "Imagen: volcan"])
        slide = Presentation(str(self.draft)).slides[2]
        got = [slide.part.related_part(p.find(".//" + qn_blip()).get(qn_embed())).blob
               for p in slide.shapes._spTree.iter(qn_pic())]
        self.assertEqual(got, blobs)         # her picture in the first frame, the plugin's own copy in the second

    # -- previous behaviour: a frame still waiting is rebuilt as a waiting frame
    def test_a_frame_still_waiting_is_rebuilt_as_a_waiting_frame(self):
        self.waiting(t1_uno=("lago", ""))
        run = self.armar(self.FIX)
        self.assertIn("Armada:", run.stdout, run.stderr)
        self.assertEqual(self.pic_names(self.draft, 3), ["Marco de imagen pendiente: lago"])
        self.assertEqual([r["clave"] for r in self.handoff()], ["lago"])

    def test_no_folder_is_named_and_the_deck_builds_with_the_topics_own(self):
        """T4: fonts, photos, index and credits come from the topic's hidden folder; nothing is written in the files."""
        self.with_photo()
        (self.work / "diapositivas" / "t1_uno.py").write_text(TEXT.replace(
            "    sl.click(tb)\n", '    sl.click(tb, e.photo(sl, sl.sh, "volcan", 900, 300, 300, 200))\n'),
            encoding="utf-8")
        run = self.armar()
        self.assertIn("Armada: Unidad de prueba.pptx (5 diapositivas", run.stdout, run.stderr)
        self.assertNotIn("Traceback", run.stderr)
        self.assertIn("| 3 | `imagenes/volcan.jpg`",
                      (self.hidden / "presentacion" / "image-credits.md").read_text(encoding="utf-8"))
        for name in ("armar.py", "diseno.py"):
            self.assertNotIn(str(self.hidden), (self.work / name).read_text(encoding="utf-8"))

    def test_the_folders_a_script_names_for_the_four_things_are_ignored_never_refused(self):
        """T5 (12.7, 13.3): inside a job the program's own fonts, photos, index and credits are always used, however an
        old script names them (a constant, a variable, positional)."""
        self.with_photo()
        (self.work / "diapositivas" / "t1_uno.py").write_text(TEXT.replace(
            "    sl.click(tb)\n", '    sl.click(tb, e.photo(sl, sl.sh, "volcan", 900, 300, 300, 200))\n'),
            encoding="utf-8")
        (self.work / "diseno.py").write_text(DESIGN.replace('"E4E7EB"})', '"E4E7EB"}, images="/otra/imagenes")')
                                             .replace("e.use_design(", 'e.use_design(fonts_dir="/otra/fuentes", '),
                                             encoding="utf-8")
        elsewhere = self.script(
            'import sys\nimport deck_job\nsys.exit(deck_job.run("Unidad de prueba", fonts_dir="/otra/fuentes", '
            'index_path="/otra/index.json", credits="/otra/creditos.md"))\n')
        self.assertIn("Armada:", elsewhere.stdout, elsewhere.stderr)
        self.assertIn("| 3 | `imagenes/volcan.jpg`",
                      (self.hidden / "presentacion" / "image-credits.md").read_text(encoding="utf-8"))
        self.assertFalse(Path("/otra").exists())
        topic = self.hidden
        named = self.script(
            f'import sys\nimport deck_job\nFONTS = "{topic / "fonts"}"\nINDEX = "{topic / "images" / "index.json"}"\n'
            f'sys.exit(deck_job.run("Unidad de prueba", (), FONTS, None, None, INDEX, '
            f'"{topic / "presentacion" / "image-credits.md"}"))\n')
        self.assertIn("Armada:", named.stdout, named.stderr)
        self.assertNotIn("nombra carpetas", named.stderr)

    EMBED = (', families=[("Atkinson Hyperlegible", "AtkinsonHyperlegible-400.ttf", "AtkinsonHyperlegible-700.ttf", '
             '"AtkinsonHyperlegible-400i.ttf", "AtkinsonHyperlegible-700i.ttf")]')

    def deliver_with_fonts(self):
        """RA 1 built with its fonts embedded and handed to the teacher; then the topic's fonts/ folder is gone."""
        run = self.armar(self.EMBED)
        self.assertIn("Armada:", run.stdout, run.stderr)
        shutil.copy(self.draft, self.teacher)
        self.storyboard(RA1, RA2)
        originals = {f.name: f.read_bytes() for f in (self.hidden / "fonts").glob("Atkinson*.ttf")}
        shutil.rmtree(self.hidden / "fonts")
        return originals

    def rewrite_embedded(self, change):
        """The delivered deck with every embedded font (.fntdata) changed by `change(bytes) -> bytes`."""
        with zipfile.ZipFile(self.teacher) as z:
            items = [(i, z.read(i.filename)) for i in z.infolist()]
        with zipfile.ZipFile(self.teacher, "w", zipfile.ZIP_DEFLATED) as z:
            for info, data in items:
                z.writestr(info, change(data) if info.filename.endswith(".fntdata") else data)

    def test_missing_fonts_come_back_from_the_delivered_deck(self):
        """An old Nakama.txt carried no fonts: the faces the delivered deck embeds come back byte for byte (F5/F7: the
        spec names of armar.py stay the old ones, and the build with teacher=True does not need them)."""
        originals = self.deliver_with_fonts()
        run = self.armar(self.EMBED + ", teacher=True, outcome=2")
        self.assertIn("Armada: Unidad de prueba.pptx", run.stdout, run.stderr)
        back = sorted((self.hidden / "fonts").iterdir())
        self.assertEqual(len(back), 4)
        for name, data in originals.items():
            self.assertIn(data, [p.read_bytes() for p in back], name)
        self.assertEqual(len([p for p in back if p.suffix == ".ttf"]), 4)

    def test_a_font_cut_short_in_the_folder_is_written_again_whole_from_the_deck(self):
        """R4-001: a rescue cut short (the computer turned off) left half a font; the next build writes it whole."""
        originals = self.deliver_with_fonts()
        (self.hidden / "fonts").mkdir()
        cut = self.hidden / "fonts" / "Atkinson Hyperlegible regular.ttf"
        whole = originals["AtkinsonHyperlegible-400.ttf"]
        cut.write_bytes(whole[:len(whole) // 2])
        run = self.armar(self.EMBED + ", teacher=True, outcome=2")
        self.assertIn("Armada: Unidad de prueba.pptx", run.stdout, run.stderr)
        self.assertEqual(cut.read_bytes(), whole)
        self.assertEqual([p.name for p in (self.hidden / "fonts").iterdir() if not p.name.endswith(".ttf")], [])

    def test_one_embedded_font_missing_from_the_deck_keeps_the_others(self):
        """R3-003: a deck whose list names a font part it no longer holds still gives back the faces it does hold."""
        self.deliver_with_fonts()
        with zipfile.ZipFile(self.teacher) as z:
            items = [(i, z.read(i.filename)) for i in z.infolist()]
        dropped = sorted(i.filename for i, _ in items if i.filename.endswith(".fntdata"))[-1]
        with zipfile.ZipFile(self.teacher, "w", zipfile.ZIP_DEFLATED) as z:
            for info, data in items:
                if info.filename != dropped:
                    z.writestr(info, data)
        run = self.armar(self.EMBED + ", teacher=True, outcome=2")
        self.assertIn("Armada: Unidad de prueba.pptx", run.stdout, run.stderr)
        self.assertEqual(len(list((self.hidden / "fonts").glob("*.ttf"))), 3)

    def test_a_design_loaded_before_run_rescues_only_for_the_delivered_deck(self):
        """R3-002: armar.py may load the design before run; use_design then rescues only when the job builds the
        delivered deck (teacher=…), never for a new deck."""
        self.deliver_with_fonts()
        new = self.script('import sys\nimport diseno\nimport deck_job\n'
                          f'sys.exit(deck_job.run("Otra unidad"{self.EMBED}))\n')
        self.assertNotEqual(new.returncode, 0)
        self.assertNotIn("Traceback", new.stderr)
        self.assertIn("Faltan en esta computadora las fuentes del diseño (Atkinson Hyperlegible)", new.stderr)
        self.assertFalse((self.hidden / "fonts").exists() and any((self.hidden / "fonts").iterdir()))
        delivered = self.script('import sys\nimport diseno\nimport deck_job\n'
                                f'sys.exit(deck_job.run("Unidad de prueba"{self.EMBED}, teacher=True, outcome=2))\n')
        self.assertIn("Armada: Unidad de prueba.pptx", delivered.stdout, delivered.stderr)

    def test_a_new_deck_never_takes_its_fonts_from_a_delivered_one(self):
        """The rescue is for the delivered deck's own build (teacher=True): a new deck embeds the files its design
        names, which the rescue does not write, so it stops plainly with fontsgone instead of failing on a missing file."""
        self.deliver_with_fonts()
        run = self.armar(self.EMBED, title="Otra unidad")
        self.assertNotEqual(run.returncode, 0)
        self.assertNotIn("Traceback", run.stderr)
        self.assertIn("Faltan en esta computadora las fuentes del diseño (Atkinson Hyperlegible)", run.stderr)
        self.assertFalse((self.hidden / "fonts").exists() and any((self.hidden / "fonts").iterdir()))

    def test_a_compressed_or_subset_font_in_the_deck_is_not_taken(self):
        import font_files
        import presentation_pptx
        import struct
        self.deliver_with_fonts()
        original = self.teacher.read_bytes()

        def compressed(blob):
            return blob[:12] + struct.pack("<I", struct.unpack("<I", blob[12:16])[0] | 0x4) + blob[16:]

        def without_enye(blob):
            font = bytearray(font_files.from_eot(blob))
            cmap = font_files.directory(bytes(font))[b"cmap"][1]
            for i in range(struct.unpack(">H", font[cmap + 2:cmap + 4])[0]):
                plat, enc, off = struct.unpack(">HHI", font[cmap + 4 + 8 * i:cmap + 12 + 8 * i])
                if (plat, enc) != (3, 1):
                    continue
                sub = cmap + off
                segs = struct.unpack(">H", font[sub + 6:sub + 8])[0] // 2
                for k in range(segs):
                    at = sub + 16 + 2 * segs + 2 * k
                    start, end = struct.unpack(">H", font[at:at + 2])[0], struct.unpack(">H", font[sub + 14 + 2 * k:sub + 16 + 2 * k])[0]
                    if start <= 0xF1 <= end:
                        font[at:at + 2] = struct.pack(">H", 0xF2)
            return presentation_pptx.eot_wrap(bytes(font))

        for label, change in (("compressed", compressed), ("subset", without_enye)):
            self.teacher.write_bytes(original)
            self.rewrite_embedded(change)
            run = self.armar(self.EMBED + ", teacher=True, outcome=2")
            self.assertNotEqual(run.returncode, 0, label)
            self.assertIn("Faltan en esta computadora las fuentes del diseño (Atkinson Hyperlegible)", run.stderr, label)
            self.assertNotIn("Traceback", run.stderr, label)
            self.assertFalse((self.hidden / "fonts").exists() and any((self.hidden / "fonts").iterdir()), label)

    def test_one_declared_family_missing_is_not_measured_with_another(self):
        """Check 8: fonts/ holds Atkinson only and the design declares Bricolage too: stopped naming it, never a build
        measured with Atkinson in silence."""
        for font in (self.hidden / "fonts").glob("Bricolage*"):
            font.unlink()
        (self.work / "diseno.py").write_text(DESIGN.replace('title_font="%s"' % FAMILY,
                                                            'title_font="Bricolage Grotesque"'), encoding="utf-8")
        run = self.armar()
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("Faltan en esta computadora las fuentes del diseño (Bricolage Grotesque)", run.stderr)
        self.assertNotIn("Atkinson", run.stderr.split("Faltan en esta computadora")[1].split("Copiá")[0])
        self.assertFalse(self.draft.exists())
        shutil.copy(FONTS / "BricolageGrotesque-800.ttf", self.hidden / "fonts")       # the first way out
        self.assertIn("Armada:", self.armar().stdout)

    def test_fontsgone_way_out(self):
        """Nothing anywhere holds the fonts: the fixed text names both families and the three ways out; copying the
        fonts into fonts/ (the first way) builds."""
        shutil.rmtree(self.hidden / "fonts")
        (self.work / "diseno.py").write_text(DESIGN.replace(FAMILY, "Lexend", 1), encoding="utf-8")
        run = self.armar()
        self.assertNotEqual(run.returncode, 0)
        self.assertNotIn("Traceback", run.stderr)
        self.assertIn("Faltan en esta computadora las fuentes del diseño (Lexend, Atkinson Hyperlegible)", run.stderr)
        self.assertIn("ni Nakama.txt ni la presentación entregada las traen completas", run.stderr)
        self.assertIn("font_census.py --copy", run.stderr)
        self.assertIn("descargá de nuevo esa misma familia", run.stderr)
        self.assertIn("elegí otra familia con los criterios del diseño", run.stderr)
        self.assertIn("las diapositivas ya entregadas conservan la fuente anterior", run.stderr)
        self.assertFalse(self.draft.exists())
        (self.hidden / "fonts").mkdir()
        for font in FONTS.glob("Atkinson*.ttf"):                                          # the fonts it has
            shutil.copy(font, self.hidden / "fonts" / font.name)
        run = self.armar()
        self.assertIn("Faltan en esta computadora las fuentes del diseño (Lexend)", run.stderr)   # Lexend still missing
        (self.work / "diseno.py").write_text(DESIGN, encoding="utf-8")   # the third way alone: another family it has
        self.assertIn("Armada:", self.armar().stdout)                    # (the first way: one_declared_family_missing)

    def test_a_direct_design_gets_its_fonts_from_the_deck_or_stops_with_fontsgone(self):
        """F11.5: pptx_engine.use_design has two outcomes for a job without its fonts: rescued silently from the
        delivered deck when the job builds it (teacher=…), or the fontsgone stop."""
        script = (f'import pptx_engine\npptx_engine.use_design(title_font="{FAMILY}", body_font="{FAMILY}")\n'
                  'import preview\nprint("FAMILIES:", sorted(preview.FAMILIES))\n')
        shutil.rmtree(self.hidden / "fonts")
        run = self.script(script)
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("Faltan en esta computadora las fuentes del diseño (Atkinson Hyperlegible)", run.stderr)
        (self.hidden / "fonts").mkdir()
        for font in FONTS.glob("*.ttf"):
            shutil.copy(font, self.hidden / "fonts" / font.name)
        self.deliver_with_fonts()
        run = self.script(script)                       # a direct design builds a new deck: never rescued (R3-002)
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("Faltan en esta computadora las fuentes del diseño (Atkinson Hyperlegible)", run.stderr)
        run = self.script(script + 'import deck_job\nif False:\n    deck_job.run("Unidad de prueba", teacher=True)\n')
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("FAMILIES: ['Atkinson Hyperlegible']", run.stdout)

    def test_teacher_true_is_the_delivered_deck_and_adds_the_outcome_like_the_path_form(self):
        """T6: the same slides as the path of the teacher's file gave."""
        self.deliver_first_outcome()
        before = digest(self.teacher)
        run = self.armar(', teacher=True, outcome=2')
        self.assertIn("Armada: Unidad de prueba.pptx (7 diapositivas; vista previa: 5-6)", run.stdout, run.stderr)
        self.assertEqual(digest(self.teacher), before)
        by_name = self.armar(', teacher="Unidad de prueba.pptx", outcome=2')
        self.assertIn("Armada: Unidad de prueba.pptx (7 diapositivas; vista previa: 5-6)", by_name.stdout,
                      by_name.stderr)

    def test_teacher_true_with_nothing_delivered_is_refused_by_name(self):
        run = self.armar(', teacher=True, outcome=1')
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("teacher=True es la presentación ya entregada, y todavía no hay ninguna en presentaciones/: el "
                      "primer RA se arma sin teacher.", run.stderr)
        self.assertNotIn("Traceback", run.stderr)
        self.assertFalse(self.draft.exists())

    def test_a_teacher_that_is_not_a_file_is_refused_naming_it_without_a_traceback(self):
        self.deliver_first_outcome()
        run = self.armar(', teacher="Falta.pptx", outcome=2')
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("Falta.pptx", run.stderr)
        self.assertNotIn("Traceback", run.stderr)
        self.assertNotIn("PackageNotFoundError", run.stderr)

    def test_teacher_true_takes_the_one_deck_of_presentaciones_whatever_its_name(self):
        """12.4: a deck the teacher renamed is still the deck; with several the refusal names them."""
        self.deliver_first_outcome()
        renamed = self.material / "presentaciones" / "Mi presentación.pptx"
        self.teacher.rename(renamed)
        run = self.armar(', teacher=True, outcome=2')
        self.assertIn("Armada: Unidad de prueba.pptx (7 diapositivas; vista previa: 5-6)", run.stdout, run.stderr)
        shutil.copy(renamed, self.material / "presentaciones" / "Otra.pptx")
        run = self.armar(', teacher=True, outcome=2')
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("Mi presentación.pptx", run.stderr)
        self.assertIn("Otra.pptx", run.stderr)
        self.assertNotIn("Traceback", run.stderr)

    def test_redo_pendientes_without_the_teachers_deck_is_refused(self):
        run = self.armar(', redo="pendientes"')
        self.assertNotEqual(run.returncode, 0)
        self.assertIn('redo="pendientes" necesita teacher=True y outcome=<RA>', run.stderr)
        self.assertNotIn("Traceback", run.stderr)

    def machine_files(self):
        """What T8 builds: the deck's code names the delivered deck and a background image by this computer's folders."""
        from PIL import Image
        outside = self.home / "otros" / "papel.png"
        outside.parent.mkdir(parents=True)
        Image.new("RGB", (64, 36), (240, 240, 240)).save(outside)
        (self.work / "diseno.py").write_text(
            DESIGN.replace('background="FFFFFF"', f'background=("i", r"{outside}")'), encoding="utf-8")
        return outside

    def test_jobpath_way_out(self):
        """T8: the code that names a folder or a file of this computer is refused before building, with its way out."""
        self.deliver_first_outcome()
        outside = self.machine_files()
        run = self.armar(f', teacher="{self.teacher}", outcome=2')
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("El código de la presentación nombra carpetas o archivos de esta computadora", run.stderr)
        self.assertIn("armar.py línea 3", run.stderr)
        self.assertIn("diseno.py línea 3", run.stderr)
        self.assertIn("teacher=True", run.stderr)
        self.assertIn("presentation/", run.stderr)
        self.assertNotIn("Traceback", run.stderr)
        self.assertFalse(self.draft.exists() and "Armada:" in run.stdout)
        # the way out: the delivered deck as teacher=True and the image kept in presentation/, named relative to it
        (self.work / "fondos").mkdir()
        shutil.copy(outside, self.work / "fondos" / "papel.png")
        (self.work / "diseno.py").write_text(DESIGN.replace('background="FFFFFF"', 'background=("i", "fondos/papel.png")'),
                                             encoding="utf-8")
        run = self.armar(', teacher=True, outcome=2')
        self.assertIn("Armada: Unidad de prueba.pptx (7 diapositivas", run.stdout, run.stderr)
        self.assertNotIn("nombra carpetas", run.stderr)

    def test_a_refusal_for_a_machine_path_writes_no_draft(self):
        outside = self.machine_files()
        self.assertTrue(outside.is_file())
        run = self.armar()
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("diseno.py línea 3", run.stderr)
        self.assertFalse(self.draft.exists())

    def test_slide_texts_that_teach_paths_are_never_refused(self):
        """T9: a unit on operating systems or networks shows folders; none is this computer's."""
        text = "Abrí /etc/hosts, C:\\Users\\Usuario\\Documentos, ~/Documentos y https://example.org/a/b.png"
        self.storyboard(RA1.replace("Un párrafo corto que explica la idea de la diapositiva.",
                                    json.dumps(text, ensure_ascii=False)[1:-1]))
        run = self.armar()
        self.assertIn("Armada: Unidad de prueba.pptx (5 diapositivas", run.stdout, run.stderr)
        self.assertNotIn("nombra carpetas", run.stderr)

    def test_a_comment_or_docstring_naming_the_first_computer_is_refused(self):
        """12.10: the carried text never names the first computer, comments included."""
        (self.work / "diapositivas" / "t1_uno.py").write_text(
            TEXT + f"# la foto estaba en {self.home}/topics/Unidad/images/x.png\n", encoding="utf-8")
        run = self.armar()
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("t1_uno.py línea", run.stderr)

    # ---- the weight of the design images (group 9 part 2a; odd/tmp/g9-weight/plan-v2.md, section 13) ----

    def noise_image(self, name, size, fmt="PNG"):
        """A design file in presentation/; noise cannot be compressed, so its weight is real."""
        from PIL import Image
        path = self.work / name
        path.parent.mkdir(parents=True, exist_ok=True)
        Image.frombytes("RGB", size, os.urandom(size[0] * size[1] * 3)).save(path, fmt)
        return path

    def backgrounds(self, **kinds):
        """diseno.py with the given backgrounds by kind of slide: a name with a dot or a slash is an image, else a colour."""
        spec = ", ".join(f'"{kind}": ("i", "{name}")' if "/" in name or "." in name else f'"{kind}": "{name}"'
                         for kind, name in kinds.items())
        (self.work / "diseno.py").write_text(DESIGN + f"e.use_design(backgrounds={{{spec}}})\n", encoding="utf-8")

    def design_weight(self):
        return sum(p.stat().st_size for p in (self.work / "fondos").glob("*") if p.is_file())

    def work_script(self, name, source):
        """A work script run through the launcher's cage, as nami's way outs are."""
        (self.work / name).write_text(source, encoding="utf-8")
        env = {**os.environ, "PROFE_NAKAMA_HOME": str(self.home), "PROFE_NAKAMA_NO_REPORTS": "1"}
        done = subprocess.run([sys.executable, str(RUN), str(self.tmp / "data"), str(self.work / name)],
                              cwd=self.tmp, capture_output=True, text=True, env=env, timeout=120)
        (self.work / name).unlink()
        return done

    def test_heavy_design_images_are_fitted_by_the_program(self):
        """The design files weigh 2 MB at most: over it the program shrinks the backgrounds, says so, and does it once."""
        from PIL import Image
        a, b = self.noise_image("fondos/a.png", (800, 600)), self.noise_image("fondos/b.png", (800, 600))
        self.backgrounds(portada="fondos/a.png", contenido="fondos/b.png")
        self.assertGreater(self.design_weight(), 2 * 1024 * 1024)
        run = self.armar()
        self.assertIn("Armada: Unidad de prueba.pptx (5 diapositivas", run.stdout, run.stderr)
        self.assertIn("Imágenes del diseño: pesaban", run.stdout)
        self.assertIn("calidad 92", run.stdout)
        self.assertIn("«fondos/a.png»", run.stdout)
        self.assertNotIn("Traceback", run.stderr)
        self.assertLessEqual(self.design_weight(), 2 * 1024 * 1024)
        for path in (a, b):
            with Image.open(path) as image:
                self.assertEqual(image.format, "JPEG", path.name)   # JPEG bytes under the same name: the code never changes
        files = {p: p.read_bytes() for p in (a, b)}
        again = self.armar()
        self.assertNotIn("Imágenes del diseño", again.stdout)
        self.assertEqual({p: p.read_bytes() for p in (a, b)}, files)

    def test_deckweight_way_out(self):
        """Not even the floor fits: the build stops, nothing is written, and the written way out is applied in each of
        its forms: a file that is not a background goes to drafts/; the teacher allows the weight (heavy_backgrounds=True)
        or lets nami change the backgrounds for ones the engine draws."""
        # 1) a heavy file that is not a background: it counts by its weight and the message names it
        self.noise_image("fondos/a.png", (300, 300))
        pesada = self.work / "fondos" / "pesada.bin"
        pesada.write_bytes(os.urandom(2300 * 1024))
        self.backgrounds(portada="fondos/a.png")
        run = self.armar()
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("«fondos/pesada.bin»", run.stderr)
        self.assertIn("(no es un fondo del diseño)", run.stderr)
        self.assertNotIn("Traceback", run.stderr)
        self.assertFalse(self.draft.exists())
        done = self.work_script("mover.py", 'from pathlib import Path\nPath("fondos/pesada.bin").replace("../drafts/pesada.bin")\n')
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("Armada: Unidad de prueba.pptx (5 diapositivas", self.armar().stdout)
        # 2) two heavy backgrounds the design uses: the floor, the fixed question to the teacher, nothing written
        a, b = self.noise_image("fondos/a.png", (1920, 1080)), self.noise_image("fondos/b.png", (1920, 1080))
        self.backgrounds(portada="fondos/a.png", contenido="fondos/b.png")
        files = {p: p.read_bytes() for p in (a, b)}
        self.draft.unlink()
        run = self.armar()
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("«Los fondos de la presentación pesan más de lo esperado. ¿Qué prefiere?»", run.stderr)
        self.assertIn("«Permitir que pesen más» / «Cambiarlos para aliviar el peso»", run.stderr)
        self.assertIn("heavy_backgrounds=True", run.stderr)
        self.assertNotIn("Traceback", run.stderr)
        self.assertEqual({p: p.read_bytes() for p in (a, b)}, files)
        self.assertFalse(self.draft.exists())
        # 2a) «Permitir que pesen más»: heavy_backgrounds=True in the run call; they go to 75, it builds, nothing again
        run = self.armar(", heavy_backgrounds=True")
        self.assertIn("Armada: Unidad de prueba.pptx (5 diapositivas", run.stdout, run.stderr)
        self.assertIn("calidad 75", run.stdout)
        self.assertIn("pesan más de lo esperado", run.stdout)
        self.assertGreater(self.design_weight(), 2 * 1024 * 1024)
        self.assertNotIn("Imágenes del diseño", self.armar(", heavy_backgrounds=True").stdout)
        self.draft.unlink()
        self.assertNotEqual(self.armar().returncode, 0)   # without the flag it is still refused
        # 2b) «Cambiarlos para aliviar el peso»: engine-drawn backgrounds, the images go to drafts/
        self.backgrounds(portada="F2EFE6", contenido="E8EEF2")
        done = self.work_script("mover.py", 'from pathlib import Path\n'
                                'for n in ("a.png", "b.png"):\n    Path("fondos", n).replace(Path("..", "drafts", n))\n')
        self.assertEqual(done.returncode, 0, done.stderr)
        run = self.armar()
        self.assertIn("Armada: Unidad de prueba.pptx (5 diapositivas", run.stdout, run.stderr)
        self.assertNotIn("Imágenes del diseño", run.stdout)

    def test_deckimage_way_out(self):
        """A background that cannot travel (it is not carried) or cannot be opened stops with its name, no traceback."""
        from PIL import Image
        (self.hidden / "images").mkdir()
        Image.new("RGB", (64, 36), (200, 220, 200)).save(self.hidden / "images" / "x.jpg")
        (self.work / "fondos").mkdir()
        (self.work / "fondos" / "corta.jpg").write_bytes(b"\xff\xd8\xff\xe0 a picture that was cut")
        (self.work / "drafts").mkdir()
        (self.work / "drafts" / "papel.png").write_bytes(b"x")   # inside presentation/, but drafts/ never travels
        for name, why in (("../images/x.jpg", "no viaja"), ("drafts/papel.png", "no viaja"),
                          ("fondos/corta.jpg", "no se puede abrir")):
            self.backgrounds(portada=name)
            run = self.armar()
            self.assertNotEqual(run.returncode, 0, name)
            self.assertIn(f"«{name}» {why}", run.stderr)
            self.assertNotIn("Traceback", run.stderr)
            self.assertFalse(self.draft.exists())
        # the way outs: copy the image into presentation/ and name it relative to it; or change that background
        done = self.work_script("copiar.py", 'from PIL import Image\n'
                                'Image.open("../images/x.jpg").save("fondos/x.jpg", "JPEG", quality=92)\n')
        self.assertEqual(done.returncode, 0, done.stderr)
        self.backgrounds(portada="fondos/x.jpg")
        self.assertIn("Armada: Unidad de prueba.pptx (5 diapositivas", self.armar().stdout)
        self.draft.unlink()
        self.backgrounds(portada="F2EFE6")
        self.assertIn("Armada: Unidad de prueba.pptx (5 diapositivas", self.armar().stdout)

    def test_jobpath_stops_before_the_weight(self):
        """A path of this computer and heavy images: jobpath says so first and nothing in presentation/ is rewritten."""
        a, b = self.noise_image("fondos/a.png", (800, 600)), self.noise_image("fondos/b.png", (800, 600))
        outside = self.machine_files()
        files = {p: p.read_bytes() for p in (a, b)}
        run = self.armar()
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("nombra carpetas o archivos de esta computadora", run.stderr)
        self.assertNotIn("Imágenes del diseño", run.stdout + run.stderr)
        self.assertEqual({p: p.read_bytes() for p in (a, b)}, files)
        self.assertTrue(outside.is_file())

    def test_the_deck_rebuilt_on_another_computer_needs_no_fit(self):
        """What travels is already within the limit: another computer builds the same files, byte for byte, and says nothing."""
        import nakama
        import topic
        self.noise_image("fondos/a.png", (800, 600))
        self.noise_image("fondos/b.png", (800, 600))
        self.backgrounds(portada="fondos/a.png", contenido="fondos/b.png")
        self.assertIn("Imágenes del diseño", self.armar().stdout)
        self.assertEqual(nakama.save(self.material, hidden=self.hidden)["status"], "created")
        other = self.tmp / "casa" / ".profe-nakama"
        old = os.environ.get("PROFE_NAKAMA_HOME")
        os.environ["PROFE_NAKAMA_HOME"] = str(other)
        try:
            found = topic.find(self.material)
        finally:
            if old is None:
                os.environ.pop("PROFE_NAKAMA_HOME")
            else:
                os.environ["PROFE_NAKAMA_HOME"] = old
        self.assertEqual(found["status"], "restored", found)
        new = Path(found["hidden"])
        for name in ("a.png", "b.png"):
            self.assertEqual((new / "presentation" / "fondos" / name).read_bytes(),
                             (self.work / "fondos" / name).read_bytes())
        self.assertEqual(sorted(p.name for p in (new / "fonts").iterdir()), sorted(p.name for p in FONTS.glob("*.ttf")))
        env = {**os.environ, "PROFE_NAKAMA_HOME": str(other), "PROFE_NAKAMA_NO_REPORTS": "1"}
        run = subprocess.run([sys.executable, str(RUN), str(self.tmp / "data2"), str(new / "presentation" / "armar.py")],
                             cwd=self.tmp, capture_output=True, text=True, env=env, timeout=300)
        self.assertIn("Armada:", run.stdout, run.stderr)
        self.assertNotIn("Imágenes del diseño", run.stdout)
        for name in ("a.png", "b.png"):
            self.assertEqual((new / "presentation" / "fondos" / name).read_bytes(),
                             (self.work / "fondos" / name).read_bytes())

    def test_design_images_added_in_a_later_outcome(self):
        """A heavy background added for the second outcome is fitted on that build; the teacher's slides keep their bytes."""
        self.noise_image("fondos/a.png", (300, 300))
        self.backgrounds(portada="fondos/a.png")
        self.deliver_first_outcome()
        before = digest(self.teacher)
        self.noise_image("fondos/b.png", (800, 600))
        self.noise_image("fondos/c.png", (1000, 700))
        self.backgrounds(portada="fondos/a.png", contenido="fondos/b.png", seccion="fondos/c.png")
        self.assertGreater(self.design_weight(), 2 * 1024 * 1024)
        run = self.armar(", teacher=True, outcome=2")
        self.assertIn("Imágenes del diseño: pesaban", run.stdout, run.stderr)
        self.assertIn("Armada: Unidad de prueba.pptx (7 diapositivas", run.stdout, run.stderr)
        self.assertLessEqual(self.design_weight(), 2 * 1024 * 1024)
        self.assertEqual(digest(self.teacher), before)
        self.same_as_gate(run.stdout, self.teacher)

    def test_deckfile_way_out(self):
        """T10: a file the code opens that is not on this computer stops with its name, never a traceback."""
        (self.work / "diapositivas" / "t1_uno.py").write_text(
            TEXT.replace("    sl.title", '    open("/otra-computadora/fondo.png", "rb")\n    sl.title'), encoding="utf-8")
        run = self.armar()
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("No se encuentra «/otra-computadora/fondo.png»", run.stderr)
        self.assertIn("presentation/", run.stderr)
        self.assertNotIn("Traceback", run.stderr)
        self.assertFalse(self.draft.exists())
        (self.work / "diapositivas" / "t1_uno.py").write_text(TEXT, encoding="utf-8")   # the way out: another resource
        self.assertIn("Armada:", self.armar().stdout)

    def test_a_missing_file_of_the_plugin_is_never_blamed_on_the_deck(self):
        import errno
        import deck_job
        from pptx.exc import PackageNotFoundError

        def through_the_net(exc):
            with deck_job._net():
                raise exc
        with self.assertRaises(FileNotFoundError):
            through_the_net(FileNotFoundError(errno.ENOENT, "No such file", str(SCRIPTS / "falta.py")))
        for exc in (FileNotFoundError(errno.ENOENT, "No such file", "/otra/f.ttf"),
                    OSError(errno.ENOENT, "No such file or directory", "/otra/carpeta"),
                    PackageNotFoundError("Package not found at '/otra/Unidad.pptx'")):
            with self.assertRaises(SystemExit) as stop:
                through_the_net(exc)
            self.assertIn("No se encuentra", str(stop.exception))
            self.assertIn("/otra/", str(stop.exception))
        with self.assertRaises(PermissionError):    # not a missing file: left as it is
            through_the_net(PermissionError(errno.EACCES, "denied", "/otra/f.ttf"))

    def test_an_old_script_builds_the_four_folders_from_a_constant_inside_a_job(self):
        """An old armar.py writes the topic's folder once and builds fonts, photos and index from it: it still builds."""
        topic = self.hidden
        scripts = {
            "concatenated": f'HIDDEN = "{topic}"\nargs = dict(fonts_dir=HIDDEN + "/fonts", index_path=HIDDEN + "/images/index.json")\n',
            "os.path.join": f'import os\nHIDDEN = "{topic}"\nargs = dict(fonts_dir=os.path.join(HIDDEN, "fonts"))\n',
            "Path": f'from pathlib import Path\nHIDDEN = "{topic}"\nargs = dict(fonts_dir=Path(HIDDEN) / "images")\n',
            "home": 'from pathlib import Path\nargs = dict(fonts_dir=Path.home() / ".profe-nakama" / "topics" / "Unidad" / "fonts")\n',
        }
        for name, head in scripts.items():
            run = self.script("import sys\nimport deck_job\n" + head +
                              'sys.exit(deck_job.run("Unidad de prueba", **args))\n')
            self.assertIn("Armada:", run.stdout, f"{name}: {run.stderr}")
            self.assertNotIn("nombra carpetas", run.stderr, name)

    def test_an_absolute_file_inside_the_hidden_folder_is_still_refused(self):
        run = self.script(f'import sys\nimport deck_job\nBG = "{self.hidden}/presentation/fondos/x.png"\n'
                          'sys.exit(deck_job.run("Unidad de prueba"))\n')
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("armar.py línea 3", run.stderr)
        self.assertNotIn("Armada:", run.stdout)

    def test_the_environment_is_never_blamed_on_the_deck(self):
        """12.6 / correction: a missing file under the Python's own folders, the plugin's data or a program the plugin
        launches is the environment's; a relative deck file stays the deck's."""
        import errno
        import deck_job
        import pptx
        template = os.path.join(os.path.dirname(pptx.__file__), "templates", "default.pptx")
        from pptx.exc import PackageNotFoundError

        def through_the_net(exc):
            with deck_job._net():
                raise exc
        for exc in (FileNotFoundError(errno.ENOENT, "No such file", template),
                    PackageNotFoundError(f"Package not found at '{template}'")):
            with self.assertRaises((FileNotFoundError, PackageNotFoundError)):
                through_the_net(exc)
        with self.assertRaises(FileNotFoundError):              # a program the plugin launches is the environment's
            with deck_job._net():
                subprocess.run(["profe-nakama-no-such-program"], check=False)
        with mock.patch.dict(os.environ, {"CLAUDE_PLUGIN_DATA": str(self.tmp / "data")}):
            with self.assertRaises(FileNotFoundError):
                through_the_net(FileNotFoundError(errno.ENOENT, "No such file", str(self.tmp / "data" / "x" / "y.bin")))
        for name in ("fonts/x.ttf", "fondos/x.png", "papel.png", "fondos"):   # R3-002: a bare folder is the deck's
            with self.assertRaises(SystemExit):
                through_the_net(FileNotFoundError(errno.ENOENT, "No such file", name))

    def test_a_missing_package_file_is_caught_by_the_net(self):
        """12.6: python-pptx's PackageNotFoundError of a deck path the code opens is also a missing file."""
        (self.work / "diapositivas" / "t1_uno.py").write_text(
            TEXT.replace("    sl.title", '    from pptx import Presentation\n    Presentation("/otra/Unidad.pptx")\n'
                         '    sl.title'), encoding="utf-8")
        run = self.armar()
        self.assertIn("No se encuentra", run.stderr)
        self.assertIn("/otra/Unidad.pptx", run.stderr)
        self.assertNotIn("Traceback", run.stderr)

    def test_a_deck_built_with_presentation_pptx_directly_is_not_refused(self):
        """T12: older decks that do not go through deck_job keep their absolute paths; 2a does not touch them."""
        script = (f'import sys\nimport diseno\nimport contenido\nimport presentation_pptx as pp\n'
                  f'FONTS = "{self.hidden / "fonts"}"\n'
                  f'builders = pp.slide_builders("{self.work / "diapositivas"}")\n'
                  f'pp.build(contenido.SLIDES, builders, "{self.draft}", fonts_dir=FONTS, replace=True)\n')
        run = self.script(script)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertTrue(self.draft.is_file())
        self.assertNotIn("nombra carpetas", run.stderr)

    def test_a_direct_build_inside_a_job_without_the_topic_fonts_stops_plainly(self):
        """R3-001: use_design ignores an explicit fonts_dir inside a job, so with no fonts in <hidden>/fonts it stops
        with the same plain message as deck_job.run, never builds silently with other fonts."""
        elsewhere = self.tmp / "otras-fuentes"
        shutil.move(str(self.hidden / "fonts"), str(elsewhere))
        script = (f'import sys\nimport pptx_engine\npptx_engine.use_design(fonts_dir="{elsewhere}")\n'
                  f'import diseno\nimport contenido\nimport presentation_pptx as pp\n'
                  f'builders = pp.slide_builders("{self.work / "diapositivas"}")\n'
                  f'pp.build(contenido.SLIDES, builders, "{self.draft}", fonts_dir="{elsewhere}", replace=True)\n')
        run = self.script(script)
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("Faltan en esta computadora las fuentes del diseño (Atkinson Hyperlegible)", run.stderr)
        self.assertNotIn("Traceback", run.stderr)
        self.assertFalse(self.draft.is_file())

    CARDS = ('''import diseno  # noqa: F401
import pptx_engine as e
import pptx_icons
import pptx_pieces as p


def build(sl, c):
    sl.title(c["titulo"])
    pptx_icons.use_icon_set("lucide", "linea")
    made, _ = p.cards(sl, [{"titulo": "Sol", "texto": "Luz y calor.", "icono": "sun"},
                           {"titulo": "Viento", "texto": "Aire en movimiento.", "icono": "wind"}],
                      72, 200, 1136, p.look(fill="F2F3F5"))
    sl.click(made[0])
    sl.click(made[1])
''')

    def cards_slide(self):
        self.storyboard(RA1.replace('"pasos": ["auto"],\n     "texto": "Un párrafo corto que explica la idea de la diapositiva."',
                                    '"pasos": ["auto", "clic"], "texto": "Tarjetas."'))
        (self.work / "diapositivas" / "t1_uno.py").write_text(self.CARDS, encoding="utf-8")

    def parts(self, deck):
        with zipfile.ZipFile(deck) as z:
            return {n: z.read(n) for n in z.namelist()}

    def test_icons_are_drawn_inside_the_cage(self):
        """Since 2026-12-02 every card with icons lost them silently: the cage refuses rsvg-convert and the shared icon
        folder. The plugin draws them itself and keeps each in the job's icons/ folder."""
        self.cards_slide()
        run = self.armar()
        self.assertIn("Armada:", run.stdout, run.stderr)
        parts = self.parts(self.draft)
        svgs = sorted(n for n in parts if n.endswith(".svg"))
        self.assertEqual(len(svgs), 2, run.stdout)
        self.assertEqual(len([n for n in parts if n.startswith("ppt/media/") and n.endswith(".png")]) >= 2, True)
        slide = next(parts[n] for n in parts if n.startswith("ppt/slides/slide") and "Ícono: sun".encode() in parts[n])
        self.assertIn("Ícono: wind".encode(), slide)
        saved = sorted(p.name for p in (self.hidden / "icons").rglob("*.svg"))
        self.assertEqual(saved, ["sun.svg", "wind.svg"])
        self.assertIn("lucide-static@1.66.0", str(next((self.hidden / "icons").rglob("sun.svg"))))
        self.assertFalse((self.home / "icons").exists())    # the shared folder is not used

    def test_a_restored_job_rebuilds_the_same_deck_without_any_network(self):
        """Group 9 part 3: the job travels with its icons; another computer, with no network, draws the same SVG at the
        same positions (the PNG fallback may differ by an edge pixel across systems)."""
        import nakama
        import topic
        self.cards_slide()
        self.assertIn("Armada:", self.armar().stdout)
        first = self.parts(self.draft)
        self.assertEqual(nakama.save(self.material, hidden=self.hidden)["status"], "created")
        away = self.tmp / "away"
        shutil.move(str(self.home), str(away))
        other = self.tmp / "casa" / ".profe-nakama"
        old = os.environ.get("PROFE_NAKAMA_HOME")
        os.environ["PROFE_NAKAMA_HOME"] = str(other)
        try:
            found = topic.find(self.material)
        finally:
            if old is None:
                os.environ.pop("PROFE_NAKAMA_HOME")
            else:
                os.environ["PROFE_NAKAMA_HOME"] = old
        self.assertEqual(found["status"], "restored", found)
        new = Path(found["hidden"])
        self.assertEqual(sorted(p.name for p in (new / "icons").rglob("*.svg")), ["sun.svg", "wind.svg"])
        self.assertEqual(sorted(p.name for p in (new / "fonts").iterdir()), sorted(p.name for p in FONTS.glob("*.ttf")))
        env = {**os.environ, "PROFE_NAKAMA_HOME": str(other), "PROFE_NAKAMA_NO_REPORTS": "1",
               "HTTPS_PROXY": "http://127.0.0.1:9", "HTTP_PROXY": "http://127.0.0.1:9"}
        run = subprocess.run([sys.executable, str(RUN), str(self.tmp / "data2"), str(new / "presentation" / "armar.py")],
                             cwd=self.tmp, capture_output=True, text=True, env=env, timeout=300)
        self.assertIn("Armada:", run.stdout, run.stderr)
        second = self.parts(new / "drafts" / "Unidad de prueba.pptx")
        self.assertEqual(sorted(second), sorted(first))
        different = [n for n in first if first[n] != second[n] and not n.startswith("docProps/")]
        self.assertEqual(different, [])

    def test_a_relative_design_file_opens_from_the_work_area_whatever_the_working_folder(self):
        """13.4: ("i", "fondos/papel.png") is read from <hidden>/presentation/, not from the process folder."""
        from PIL import Image
        (self.work / "fondos").mkdir()
        Image.new("RGB", (64, 36), (240, 240, 240)).save(self.work / "fondos" / "papel.png")
        (self.work / "diseno.py").write_text(DESIGN.replace('background="FFFFFF"', 'background=("i", "fondos/papel.png")'),
                                             encoding="utf-8")
        elsewhere = self.tmp / "otra carpeta"
        elsewhere.mkdir()
        code = (f'import sys\nsys.path.insert(0, r"{SCRIPTS}")\nimport deck_job\n'
                f'sys.exit(deck_job.run("Unidad de prueba", work=r"{self.work}"))\n')
        env = {**os.environ, "PROFE_NAKAMA_HOME": str(self.home), "PROFE_NAKAMA_NO_REPORTS": "1"}
        run = subprocess.run([sys.executable, "-c", code], cwd=elsewhere, capture_output=True, text=True, env=env,
                             timeout=300)
        self.assertIn("Armada: Unidad de prueba.pptx (5 diapositivas", run.stdout, run.stderr)
        self.assertNotIn("Traceback", run.stderr)

    def test_nami_rules_name_no_folder_in_the_decks_files(self):
        """T19: the rules write no folder into armar.py or diseno.py (the renamed-label guard)."""
        rules = PLUGIN / "skills" / "nami" / "references"
        engine = (rules / "engine.md").read_text(encoding="utf-8")
        images = (rules / "images.md").read_text(encoding="utf-8")
        design = [ln for ln in engine.splitlines() if "pptx_engine.use_design(" in ln]
        self.assertEqual(len(design), 1)
        for old in ("fonts_dir=", "images=", "<fonts>", "<image folder>"):
            self.assertNotIn(old, design[0])
        script = engine[engine.index("import sys\nimport deck_job"):].split("```")[0]
        for old in ("fonts_dir=", "index_path=", "credits=", "<fonts>", "<images>", "<hidden>"):
            self.assertNotIn(old, script)
        for text in (engine, images):
            self.assertNotIn("pending_keys(", text)
            self.assertNotIn('teacher="<', text)
            self.assertNotIn("slide_builders(", text)
        self.assertIn('teacher=True, outcome=<n>, redo="pendientes"', images)
        self.assertIn("never name a folder or a file of this computer", engine)
        self.assertIn("named relative to it", engine)


class WithoutSlides(unittest.TestCase):
    def test_only_the_slide_list_changes_every_other_part_is_kept(self):
        import deck_job
        import pptx_engine as e
        import pptx_merge as mg
        tmp = Path(tempfile.mkdtemp(prefix="pn-without-"))
        self.addCleanup(shutil.rmtree, tmp, True)
        e.use_design(fonts_dir=FONTS, title_font=FAMILY, title_bold_font=FAMILY, body_font=FAMILY,
                     body_bold_font=FAMILY)
        slides = [dict(key=f"k{n}", tipo="contenido", titulo=t, pasos=[], ra=1, recursos=[])
                  for n, t in enumerate(["Uno", "Dos", "Tres"])]
        mg.build_all(slides, {c["key"]: (lambda sl, c: sl.title(c["titulo"])) for c in slides}, 1, tmp / "a.pptx")
        self.assertEqual(deck_job.without_slides(tmp / "a.pptx", ["Dos"], tmp / "b.pptx"), [])
        self.assertEqual(titles(tmp / "b.pptx"), ["Uno", "Tres"])
        with zipfile.ZipFile(tmp / "a.pptx") as a, zipfile.ZipFile(tmp / "b.pptx") as b:
            changed = [n for n in a.namelist() if a.read(n) != b.read(n)]
        self.assertEqual(sorted(changed), ["ppt/_rels/presentation.xml.rels", "ppt/presentation.xml"])


class Outcomes(unittest.TestCase):
    def test_a_section_slide_belongs_to_the_outcome_of_the_theme_it_opens(self):
        import deck_job
        slides = [dict(tipo="portada"), dict(tipo="seccion"), dict(tipo="contenido", ra=1),
                  dict(tipo="seccion"), dict(tipo="contenido", ra=2), dict(tipo="contenido", ra=2),
                  dict(tipo="despedida")]
        self.assertEqual(deck_job.outcomes(slides), [None, 1, 1, 2, 2, 2, None])


if __name__ == "__main__":
    unittest.main()
