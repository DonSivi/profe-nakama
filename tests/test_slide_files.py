"""One file per slide and the check of the slides just changed (creator, nota 68: «Por qué una corrección cuesta 100-250
turnos … en algo que no es crear, sino corregir, que no es todo, sino específico?»). The deck is still built whole
from the one storyboard (contenido.py) and delivered through every deck-wide check; only the code that draws each
slide lives in its own small file, and a changed slide can be checked, with its neighbours, before delivery.
Run: PYTHONPATH=<python components> python3 -m unittest discover -s tests
"""
import os
os.environ["PROFE_NAKAMA_NO_REPORTS"] = "1"
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "plugins" / "profe-nakama" / "scripts"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import presentation_pptx  # noqa: E402
import pptx_checks  # noqa: E402
import test_deck_checks as t  # noqa: E402


class SlideFiles(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.folder = self.tmp / "presentacion" / "diapositivas"
        self.folder.mkdir(parents=True)
        (self.tmp / "presentacion" / "diseno.py").write_text("def tarjeta():\n    return 'tarjeta'\n", encoding="utf-8")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write(self, name, text):
        (self.folder / name).write_text(text, encoding="utf-8")

    def test_each_file_is_the_builder_of_the_slide_it_names(self):
        self.write("ra1-portada.py", "def build(sl, c):\n    return 'portada'\n")
        self.write("ra1-t1-s1.py", "import diseno\n\ndef build(sl, c):\n    return diseno.tarjeta()\n")
        self.write("_ayuda.py", "x = 1\n")      # a helper of the slides, never a slide
        builders = presentation_pptx.slide_builders(self.folder)
        self.assertEqual(sorted(builders), ["ra1-portada", "ra1-t1-s1"])
        self.assertEqual(builders["ra1-portada"](None, None), "portada")
        self.assertEqual(builders["ra1-t1-s1"](None, None), "tarjeta")   # shared components stay one file

    def test_a_file_without_its_builder_stops_with_its_name(self):
        self.write("ra1-t1-s2.py", "def construir(sl, c):\n    pass\n")
        with self.assertRaises(ValueError) as e:
            presentation_pptx.slide_builders(self.folder)
        self.assertIn("ra1-t1-s2.py", str(e.exception))


class ChangedSlides(unittest.TestCase):
    """The check of the changed slides counts them and their neighbours (the rotation of resources compares them),
    never the rest; the delivery still checks the whole deck."""

    def setUp(self):
        prs = t.deck()
        for k in range(1, 7):
            sl = t.slide(prs)
            t.text(sl, "Título", f"Título {k}", 72, 44, 1136, 66, 34)
            if k in (2, 5):
                t.text(sl, "Cuerpo", "palabra " * 120, 72, 200, 200, 40, 22)
        fd, self.deck = tempfile.mkstemp(suffix=".pptx")
        os.close(fd)
        prs.save(self.deck)

    def tearDown(self):
        os.remove(self.deck)

    def fit(self, report):
        return sorted({n for n, *_ in dict(report)["Texto que no entra en su caja"]})

    def test_a_changed_slide_is_checked_with_its_neighbours_only(self):
        self.assertEqual(self.fit(pptx_checks.deck_report(self.deck, t.FONTS)), [2, 5])
        scope = pptx_checks.slides_scope(self.deck, [4])
        self.assertEqual(self.fit(pptx_checks.deck_report(self.deck, t.FONTS, scope=scope)), [5])
        scope = pptx_checks.slides_scope(self.deck, [1])
        self.assertEqual(self.fit(pptx_checks.deck_report(self.deck, t.FONTS, scope=scope)), [2])

    def test_the_command_takes_the_slide_numbers(self):
        env = dict(os.environ, PYTHONPATH=os.pathsep.join([str(ROOT / ".python-packages"), os.environ.get("PYTHONPATH", "")]))
        out = subprocess.run([sys.executable, str(SCRIPTS / "pptx_checks.py"), self.deck, "--fonts", str(t.FONTS),
                              "--slides", "4"], capture_output=True, text=True, env=env)
        self.assertIn("diapositiva 5 |", out.stdout)
        self.assertNotIn("diapositiva 2 |", out.stdout)
        bad = subprocess.run([sys.executable, str(SCRIPTS / "pptx_checks.py"), self.deck, "--fonts", str(t.FONTS),
                              "--slides", "9"], capture_output=True, text=True, env=env)
        self.assertNotEqual(bad.returncode, 0)
        self.assertIn("La presentación tiene 6 diapositivas", bad.stdout + bad.stderr)


class NoOwnChecks(SlideFiles):
    """Creator, nota 59: the slide code of a job never invents a limit (a margin, a cap, an assert on a size)."""

    def test_slide_code_never_checks_by_itself(self):
        self.write("ra1-t1-s1.py", "def build(sl, c):\n    pass\n")
        self.write("ra1-t1-s2.py", "def build(sl, c):\n    assert len(c['titulo']) < 40\n")
        self.write("ra1-t1-s3.py", "def build(sl, c):\n    if c.get('x'):\n        raise ValueError('margen')\n")
        found = presentation_pptx.own_checks(presentation_pptx.slide_builders(self.folder))
        self.assertEqual([(f, w) for f, _, w in found], [("ra1-t1-s2.py", "assert"), ("ra1-t1-s3.py", "raise")])
        with self.assertRaises(SystemExit) as e:
            presentation_pptx.build([{"key": "ra1-t1-s1", "tipo": "contenido", "titulo": "x", "clics": 0}],
                                    presentation_pptx.slide_builders(self.folder), self.tmp / "d.pptx")
        self.assertIn("ra1-t1-s2.py línea 2 (assert)", str(e.exception))
        # the way out: remove the checks; the build goes on to its usual steps
        self.write("ra1-t1-s2.py", "def build(sl, c):\n    pass\n")
        self.write("ra1-t1-s3.py", "def build(sl, c):\n    pass\n")
        self.assertEqual(presentation_pptx.own_checks(presentation_pptx.slide_builders(self.folder)), [])


class OwnChecksInSharedCode(SlideFiles):
    """Review of group 1: a check hidden in the design (diseno.py) or in a helper beside the slides is found too."""

    def test_the_design_and_the_helpers_are_read_too(self):
        self.write("ra1-t1-s1.py", "def build(sl, c):\n    pass\n")
        self.write("_medidas.py", "def ancho(x):\n    assert x < 900\n    return x\n")
        (self.tmp / "presentacion" / "diseno.py").write_text("def tarjeta():\n    raise ValueError('tope')\n",
                                                             encoding="utf-8")
        found = presentation_pptx.own_checks(presentation_pptx.slide_builders(self.folder))
        self.assertEqual(sorted((f, w) for f, _, w in found), [("_medidas.py", "assert"), ("diseno.py", "raise")])


if __name__ == "__main__":
    unittest.main()
