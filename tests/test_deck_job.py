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

    def test_redo_pendientes_rebuilds_the_slides_still_waiting_for_their_photo(self):
        """T7: the same slides as redo=<keys of the pending frames>."""
        (self.work / "diapositivas" / "t1_uno.py").write_text(TEXT.replace(
            "    sl.click(tb)\n", '    sl.click(tb, e.photo(sl, sl.sh, "volcan", 900, 300, 300, 200))\n'),
            encoding="utf-8")
        (self.work / "diseno.py").write_text(
            DESIGN.replace('"E4E7EB"})', '"E4E7EB"}, pending={"volcan": "Un volcán activo"})'), encoding="utf-8")
        self.deliver_first_outcome()
        self.with_photo()
        import ownership
        from pptx import Presentation

        def hashes():
            return [ownership.slide_hash(s) for s in Presentation(str(self.draft)).slides]
        plain = self.armar(', teacher=True, outcome=1')
        without = hashes()
        pending = self.armar(', teacher=True, outcome=1, redo="pendientes"')
        by_pending = hashes()
        listed = self.armar(', teacher=True, outcome=1, redo=["t1_uno"]')
        self.assertIn("Armada:", pending.stdout, pending.stderr)
        self.assertEqual(by_pending, hashes())
        self.assertNotEqual(by_pending, without)
        self.assertEqual(pending.stdout.splitlines()[0], listed.stdout.splitlines()[0])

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
