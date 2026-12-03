"""One call builds the deck, checks it and draws its previews, and says only what is wrong (creator, 2026-12-01; odd
task presentacion-consumo, S1). Every case runs nami's short work script, `presentation/armar.py`, through the
launcher's cage (launcher/run.py) in a fake job, as nami runs it. Its findings are compared with what the delivery
gate (deliver.py) reports on the same draft, in every mode.

Run: PYTHONPATH=<python components> python3 -m unittest tests.test_deck_job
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
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent.parent / "plugins" / "profe-nakama"
SCRIPTS = PLUGIN / "scripts"
RUN = SCRIPTS / "launcher" / "run.py"
FONTS = Path("/System/Library/Fonts/Supplemental")
sys.path.insert(0, str(SCRIPTS))

DESIGN = f'''import pptx_engine as e
e.use_design(fonts_dir="{FONTS}", title_font="Arial", title_bold_font="Arial", body_font="Arial",
             body_bold_font="Arial", ink="1F2933", soft_ink="52606D", accent="C2410C", background="FFFFFF",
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
RA1 = '''    {"key": "portada", "tipo": "portada", "titulo": "Unidad de prueba", "clics": 0},
    {"key": "s1", "tipo": "seccion", "titulo": "Primer tema", "numero": 1, "fondo": "invertido", "clics": 0},
    {"key": "t1_uno", "tipo": "contenido", "ra": 1, "titulo": "Una idea clara", "recursos": ["texto"], "clics": 1,
     "auto": 0, "texto": "Un párrafo corto que explica la idea de la diapositiva."},
    {"key": "t1_dos", "tipo": "contenido", "ra": 1, "titulo": "Otra  idea\\nclara", "recursos": ["texto"],
     "clics": 1, "auto": 0, "fondo": "invertido", "texto": "Otro párrafo corto con la segunda idea."},
'''
RA2 = '''    {"key": "s2", "tipo": "seccion", "titulo": "Segundo tema", "numero": 2, "clics": 0},
    {"key": "t2_uno", "tipo": "contenido", "ra": 2, "titulo": "Idea del segundo RA", "recursos": ["texto"],
     "clics": 1, "auto": 0, "texto": "Un párrafo del segundo resultado de aprendizaje."},
'''
CLOSING = '    {"key": "gracias", "tipo": "despedida", "titulo": "Muchas gracias", "clics": 0},\n'


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def titles(deck):
    import deck_job
    return deck_job._titles(deck)


@unittest.skipUnless((FONTS / "Arial.ttf").exists(), "measured with the macOS Arial files")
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
            f'import sys\nimport deck_job\nsys.exit(deck_job.run({title!r}, fonts_dir="{FONTS}"{arguments}))\n',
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
        return [item for _, items in deliver.problems(str(self.draft), "presentacion", str(FONTS), scope=scope,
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
        run = self.armar(f', teacher="{self.teacher}", outcome=2')
        self.assertIn("Armada: Unidad de prueba.pptx (7 diapositivas; vista previa: 5-6)", run.stdout, run.stderr)
        self.assertEqual(self.previews(), ["diapositiva-05.png", "diapositiva-06.png"])
        self.assertEqual(self.sheets(), ["hoja-05-06.png"])
        self.assertEqual(digest(self.teacher), before)
        self.same_as_gate(run.stdout, self.teacher)

    def test_a_fix_on_the_teacher_deck_finds_its_slide_even_when_the_title_has_odd_spaces(self):
        self.deliver_first_outcome()
        run = self.armar(f', teacher="{self.teacher}", outcome=1, redo=["t1_dos"], changed=["t1_dos"]')
        self.assertIn("vista previa: 4)", run.stdout, run.stderr)
        self.assertEqual(self.previews(), ["diapositiva-04.png"])
        self.same_as_gate(run.stdout, self.teacher)

    def test_a_slide_of_another_outcome_is_never_silently_skipped(self):
        self.deliver_first_outcome()
        run = self.armar(f', teacher="{self.teacher}", outcome=2, redo=["t1_uno"]')
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("Solo se rehacen diapositivas del RA 2: t1_uno es de otro.", run.stderr)

    def test_a_delivered_deck_is_never_rebuilt(self):
        self.deliver_first_outcome()
        before = digest(self.teacher)
        run = self.armar()
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("La presentación ya está entregada (Unidad de prueba.pptx): nunca se rehace", run.stderr)
        self.assertEqual(digest(self.teacher), before)

    def test_the_old_version_of_a_retitled_slide_leaves_the_deck(self):
        self.deliver_first_outcome()
        self.storyboard(RA1.replace('"Una idea clara"', '"La idea, retitulada"'), RA2)
        run = self.armar(f', teacher="{self.teacher}", outcome=1, drop_titles=["Una idea clara"]')
        self.assertIn("Armada:", run.stdout, run.stderr)
        self.assertNotIn("Una idea clara", titles(self.draft))
        self.assertIn("La idea, retitulada", titles(self.draft))
        run = self.armar(f', teacher="{self.teacher}", outcome=1, drop_titles=["No existe"]')
        self.assertIn("no tiene diapositivas con estos títulos: No existe.", run.stderr)

    def test_adding_an_outcome_keeps_the_credits_of_the_earlier_ones(self):
        """CC BY and CC BY-SA need their attribution: the credits list every photo of the merged deck, not only the
        outcome just added (T7 recheck, D2)."""
        from PIL import Image
        images = self.tmp / "imagenes"
        images.mkdir()
        Image.new("RGB", (1600, 1000), (120, 90, 60)).save(images / "volcan.jpg")
        (images / "index.json").write_text(json.dumps({"volcan": {
            "archivo": "volcan.jpg", "licencia": "CC BY 4.0", "origen": "commons", "titulo": "File:Volcán.jpg",
            "pagina": "https://commons.wikimedia.org/wiki/File:Volc%C3%A1n.jpg", "autor": "Autor de prueba"}}),
            encoding="utf-8")
        (self.work / "diseno.py").write_text(DESIGN.replace('"E4E7EB"})', f'"E4E7EB"}}, images="{images}")'),
                                             encoding="utf-8")
        (self.work / "diapositivas" / "t1_uno.py").write_text(TEXT.replace(
            "    sl.click(tb)\n", '    sl.click(tb, e.photo(sl, sl.sh, "volcan", 900, 300, 300, 200))\n'),
            encoding="utf-8")
        credits = self.hidden / "presentacion" / "image-credits.md"
        files = f', index_path="{images / "index.json"}", credits="{credits}"'
        self.armar(files)
        self.assertIn("| 3 | `imagenes/volcan.jpg`", credits.read_text(encoding="utf-8"))
        self.deliver_first_outcome()
        run = self.armar(f', teacher="{self.teacher}", outcome=2' + files)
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
        images = self.tmp / "imagenes"
        images.mkdir()
        (self.work / "diseno.py").write_text(
            DESIGN.replace('"E4E7EB"})', f'"E4E7EB"}}, images="{images}", pending={{"volcan": "Un volcán activo"}})'),
            encoding="utf-8")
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
        run = self.armar(f', teacher="{self.teacher}"')
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("hace falta outcome=", run.stderr)


@unittest.skipUnless((FONTS / "Arial.ttf").exists(), "measured with the macOS Arial files")
class WithoutSlides(unittest.TestCase):
    def test_only_the_slide_list_changes_every_other_part_is_kept(self):
        import deck_job
        import pptx_engine as e
        import pptx_merge as mg
        tmp = Path(tempfile.mkdtemp(prefix="pn-without-"))
        self.addCleanup(shutil.rmtree, tmp, True)
        e.use_design(fonts_dir=FONTS, title_font="Arial", title_bold_font="Arial", body_font="Arial",
                     body_bold_font="Arial")
        slides = [dict(key=f"k{n}", tipo="contenido", titulo=t, clics=0, auto="todo", ra=1, recursos=[])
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
