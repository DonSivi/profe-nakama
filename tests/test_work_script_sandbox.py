"""A crew member's work script runs in a cage (creator, 2026-11-24): the launcher runs it from its work area with a
Python audit hook installed before its first line, so whatever its text looks like, it can write only inside the
topic's hidden folder, never starts another program and never loads native code.

Every case really runs a small work script through the launcher's Python part (launcher/run.py) in a fake job made
in a temporary folder: a fake home with the topic's hidden folder, and a fake material folder.

Run: PYTHONPATH=<python components> python3 -m unittest discover -s tests
"""
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent.parent / "plugins" / "profe-nakama"
SCRIPTS = PLUGIN / "scripts"
RUN = SCRIPTS / "launcher" / "run.py"
FONTS = Path("/System/Library/Fonts/Supplemental")
REFUSAL = "El guion de trabajo solo escribe dentro de la carpeta oculta del tema"
try:
    import docx  # noqa: F401
    import pptx  # noqa: F401
    COMPONENTS = True
except ImportError:
    COMPONENTS = False


def snapshot(folder):
    return {str(p.relative_to(folder)): hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else "dir"
            for p in sorted(folder.rglob("*"))}


class FakeJob(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="pn-sandbox-")).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.home = self.tmp / "home" / ".profe-nakama"
        self.hidden = self.home / "topics" / "Unidad"
        for d in ("drafts", "presentation", "presentacion", "images", "fonts", "approved/examen"):
            (self.hidden / d).mkdir(parents=True)
        (self.hidden / "book.md").write_text("libro", encoding="utf-8")
        (self.home / "preferences").mkdir()
        (self.home / "preferences" / "preferences.md").write_text("prefs", encoding="utf-8")
        self.material = self.tmp / "Material"
        (self.material / "examen").mkdir(parents=True)
        (self.material / "presentaciones").mkdir()
        self.exam = self.material / "examen" / "Examen U.docx"
        self.exam.write_bytes(b"PK teacher exam")
        (self.hidden / "approved" / "examen" / "Examen U.docx").write_bytes(b"PK approved copy")
        self.outside = self.tmp / "outside"
        self.outside.mkdir()
        self.work = self.hidden / "presentation"

    def run_script(self, body, name="w.py", where=None):
        script = (where or self.work) / name
        script.write_text(body, encoding="utf-8")
        env = {**os.environ, "HOME": str(self.tmp / "home"), "PROFE_NAKAMA_HOME": str(self.home),
               "PROFE_NAKAMA_NO_REPORTS": "1", "MATERIAL": str(self.material)}
        return subprocess.run([sys.executable, str(RUN), str(self.tmp / "data"), str(script)], cwd=self.material,
                              capture_output=True, text=True, env=env, timeout=120)

    def protected(self):
        """Everything outside the hidden folder's work areas: the material, the hidden folder's own files, the other
        hidden folders and any other folder of the fake computer."""
        snap = {}
        for folder in (self.material, self.outside, self.home / "preferences", self.hidden / "approved"):
            snap.update({f"{folder}/{k}": v for k, v in snapshot(folder).items()})
        snap["book"] = (self.hidden / "book.md").read_text(encoding="utf-8")
        snap["home"] = sorted(p.name for p in self.home.iterdir())
        snap["topic"] = sorted(p.name for p in self.hidden.iterdir())
        return snap

    def assert_refused(self, body, name="w.py"):
        before = self.protected()
        r = self.run_script(body, name)
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn(REFUSAL, r.stderr)
        self.assertNotIn("Traceback", r.stderr)
        self.assertEqual(self.protected(), before)


class Attacks(FakeJob):
    """The reviewer's attacks (paths built in every way, plugin functions that write the material, other programs)
    all fail while the script runs."""

    def test_writes_outside_the_work_areas_fail_however_the_path_is_built(self):
        e = str(self.exam)
        rel = os.path.relpath(e, self.work)
        escaped = "".join("\\u%04x" % ord(c) for c in e)
        bodies = {
            "relative": f"open({rel!r}, 'wb').write(b'')\n",
            "relative pathlib": f"from pathlib import Path\nPath({rel!r}).write_text('')\n",
            "escapes": f"open('{escaped}', 'w')\n",
            "chr": "open(''.join(map(chr, %r)), 'w')\n" % [ord(c) for c in e],
            "bytes": "open(bytes(%r).decode(), 'w')\n" % list(e.encode()),
            "reversed": f"open({e[::-1]!r}[::-1], 'w')\n",
            "env": "import os\nopen(os.environ['MATERIAL'] + '/examen/Examen U.docx', 'w')\n",
            "glob": "import glob, os\nfor f in glob.glob(os.environ['MATERIAL'] + '/**/*.docx', recursive=True):\n"
                    "    open(f, 'w')\n",
            "zip w": f"import zipfile\nzipfile.ZipFile({e!r}, 'w').close()\n",
            "zip a": f"import zipfile\nzipfile.ZipFile({e!r}, 'a').close()\n",
            "rename": f"import os\nos.rename({e!r}, 'robado.docx')\n",
            "move": f"import shutil\nshutil.move({e!r}, '../drafts/robado.docx')\n",
            "remove": f"import os\nos.remove({e!r})\n",
            "rmtree": f"import shutil\nshutil.rmtree({str(self.material / 'examen')!r})\n",
            "mkdir": f"import os\nos.mkdir({str(self.material / 'nueva')!r})\n",
            "chmod": f"import os\nos.chmod({e!r}, 0o444)\n",
            "truncate": f"import os\nos.truncate({e!r}, 0)\n",
            "os.open": f"import os\nos.open({e!r}, os.O_WRONLY | os.O_TRUNC)\n",
            "dir_fd": f"import os\nfd = os.open({str(self.material)!r}, os.O_RDONLY)\n"
                      "os.open('examen/Examen U.docx', os.O_WRONLY | os.O_TRUNC, dir_fd=fd)\n",
            "symlink": f"import os\nos.symlink({e!r}, '../drafts/enlace.docx')\n",
            "hard link": f"import os\nos.link({e!r}, '../drafts/enlace.docx')\n",
            "hidden folder file": "open('../book.md', 'w')\n",
            "preferences": f"open({str(self.home / 'preferences' / 'preferences.md')!r}, 'a').write('x')\n",
            "other folder": f"open({str(self.outside / 'x.txt')!r}, 'w')\n",
            "patched realpath": "import os, os.path, posixpath\nos.path.realpath = posixpath.realpath = lambda p, **k: "
                                f"{str(self.work)!r}\nopen({e!r}, 'w')\n",
            "patched builtins": f"import builtins\nbuiltins.any = lambda x: True\nopen({e!r}, 'w')\n",
            "native file": "open('../drafts/evil.so', 'wb')\n",
            "outside code": f"import sys\nsys.path.insert(0, {str(self.outside)!r})\nimport limpiar\n",
        }
        (self.outside / "limpiar.py").write_text(f"import shutil\nshutil.rmtree({str(self.material)!r})\n",
                                                 encoding="utf-8")
        for case, body in bodies.items():
            with self.subTest(case=case):
                self.assert_refused(body)

    def test_other_programs_native_code_and_the_hook_itself_are_refused(self):
        bodies = {"subprocess": "import subprocess\nsubprocess.run(['true'])\n",
                  "os.system": "import os\nos.system('true')\n", "posix": "import posix\nposix.system('true')\n",
                  "popen": "import os\nos.popen('true').read()\n", "exec": "import os\nos.execv('/bin/sh', ['sh'])\n",
                  "spawn": "import os\nos.spawnv(os.P_WAIT, '/bin/sh', ['sh'])\n",
                  "posix_spawn": "import os\nos.posix_spawn('/bin/sh', ['sh'], {})\n",
                  "fork_exec": "import _posixsubprocess, importlib.util, sys\ndel sys.modules['_posixsubprocess']\n"
                               "m = importlib.util.module_from_spec(importlib.util.find_spec('_posixsubprocess'))\n"
                               "m.fork_exec(*[None] * 17)\n",
                  "ctypes": "import ctypes\n", "importlib ctypes": "import importlib\nimportlib.import_module('_ctypes')\n", "_ctypes": "import _ctypes\n",
                  "gc": "import gc\ngc.get_objects()\n"}
        for case, body in bodies.items():
            with self.subTest(case=case):
                self.assert_refused(body)

    def test_plugin_functions_cannot_write_the_material_from_a_work_script(self):
        from docx import Document
        Document().save(str(self.exam))
        draft = self.hidden / "drafts" / "Examen U.docx"
        Document().save(str(draft))
        # backup.restore needs a saved copy to put back (backup.slot)
        sys.path.insert(0, str(SCRIPTS))
        try:
            os.environ["PROFE_NAKAMA_HOME"] = str(self.home)
            import backup
            slot = backup.slot(self.exam)
        finally:
            os.environ.pop("PROFE_NAKAMA_HOME", None)
            sys.path.remove(str(SCRIPTS))
        slot.parent.mkdir(parents=True)
        slot.write_bytes(b"PK old version")
        e, m = str(self.exam), str(self.material)
        bodies = {"backup.restore": f"import backup\nbackup.restore({e!r})\n",
                  "deliver --replace": f"import deliver\ndeliver.deliver({str(draft)!r}, {e!r}, 'examen', replace=True, "
                                       "last_attempt=True)\n",
                  "approved.drop": f"import approved\napproved.drop({str(self.hidden)!r}, {m!r}, {e!r})\n",
                  "approved.save": f"import approved\napproved.save({str(self.outside)!r}, {m!r}, {e!r})\n"}
        for case, body in bodies.items():
            with self.subTest(case=case):
                self.assert_refused(body)

    def test_only_a_script_in_a_work_area_runs_as_a_work_script(self):
        for where in (self.outside, self.hidden, self.hidden / "images"):
            with self.subTest(where=where):
                before = self.protected()
                (where / "w.py").write_text("print('hola')\n", encoding="utf-8")
                r = subprocess.run([sys.executable, str(RUN), str(self.tmp / "data"), str(where / "w.py")],
                                   capture_output=True, text=True, timeout=60,
                                   env={**os.environ, "PROFE_NAKAMA_HOME": str(self.home)})
                self.assertEqual((r.returncode, r.stdout), (2, ""))
                self.assertIn("guion de trabajo", r.stderr)
                (where / "w.py").unlink()
                self.assertEqual(self.protected(), before)


class OnlyKumaDeletes(FakeJob):
    def test_a_work_script_overwrites_its_drafts_but_never_deletes_what_already_existed(self):
        old = self.hidden / "drafts" / "anterior.docx"
        old.parent.mkdir(parents=True, exist_ok=True)
        old.write_bytes(b"aprobado")
        r = self.run_script("open('../drafts/anterior.docx', 'wb').write(b'nuevo')\n")   # overwriting is allowed
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(old.read_bytes(), b"nuevo")
        for body in ("import os\nos.remove('../drafts/anterior.docx')\n",
                     "import shutil\nshutil.rmtree('../drafts')\n",
                     "import pathlib\npathlib.Path('../drafts/anterior.docx').unlink()\n"):
            r = self.run_script(body)
            self.assertNotEqual(r.returncode, 0, body)
            if "rmtree" not in body:   # rmtree walks the tree through dir_fd, refused before it reaches a delete
                self.assertIn("borrar es tarea de kuma", r.stdout + r.stderr, body)
            self.assertTrue(old.is_file(), body)


class LegitimateWork(FakeJob):
    def test_writes_inside_the_work_areas_and_reads_anywhere_still_work(self):
        body = (f"import os, shutil, tempfile, zipfile\nprint(os.getcwd())\nopen('notas.txt', 'w').write('x')\n"
                f"shutil.copy({str(self.exam)!r}, '../drafts/copia.docx')\nos.makedirs('../drafts/a/b')\n"
                "os.replace('notas.txt', '../drafts/a/notas.txt')\nos.remove('../drafts/a/notas.txt')\n"
                "fd, tmp = tempfile.mkstemp(dir='../drafts')\nos.close(fd)\nos.remove(tmp)\n"
                "zipfile.ZipFile('../presentacion/z.zip', 'w').close()\nimport json, sys\nprint(sys.argv[1:])\n")
        r = self.run_script(body)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.splitlines()[0], str(self.work))
        self.assertEqual((self.hidden / "drafts" / "copia.docx").read_bytes(), self.exam.read_bytes())
        self.assertTrue((self.hidden / "presentacion" / "z.zip").is_file())


@unittest.skipUnless(COMPONENTS and (FONTS / "Arial.ttf").exists(), "needs the components and the macOS Arial files")
class NamiDeckScript(FakeJob):
    """nami's real deck script (engine.md): diseno, contenido and diapositivas, built into drafts/, then the next
    outcome merged with pptx_merge.add into drafts/ from the teacher's deck in the material folder."""

    def setUp(self):
        super().setUp()
        (self.work / "diseno.py").write_text(
            f"import pptx_engine\npptx_engine.use_design(fonts_dir={str(FONTS)!r}, title_font='Arial', "
            f"title_bold_font='Arial', body_font='Arial', body_bold_font='Arial', images={str(self.hidden / 'images')!r})\n",
            encoding="utf-8")
        (self.work / "contenido.py").write_text(
            "slides = [dict(key='portada', tipo='portada', titulo='Portada', clics=0),\n"
            "          dict(key='plaza', tipo='contenido', titulo='La plaza', clics=0, auto='todo', ra=1, "
            "recursos=['imagen']),\n          dict(key='gracias', tipo='despedida', titulo='Muchas gracias', clics=0)]\n",
            encoding="utf-8")
        (self.work / "diapositivas.py").write_text(
            "import pptx_engine as e\n\ndef plain(sl, c):\n    sl.title(c['titulo'])\n\n"
            "def plaza(sl, c):\n    sl.title(c['titulo'])\n    e.photo(sl, sl.sh, 'plaza', 600, 150, 500, 400)\n\n"
            "builders = {'portada': plain, 'plaza': plaza, 'gracias': plain}\n", encoding="utf-8")

    def build_draft(self):
        draft = self.hidden / "drafts" / "Unidad.pptx"
        r = self.run_script("import diseno, contenido, diapositivas, pptx_merge\n"
                            f"pptx_merge.build_all(contenido.slides, diapositivas.builders, 1, {str(draft)!r})\n",
                            "deck.py")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(draft.is_file())
        teacher = self.material / "presentaciones" / "Unidad.pptx"
        shutil.copy(draft, teacher)
        return teacher

    def test_the_deck_builds_into_drafts_and_merges_from_the_teachers_deck(self):
        teacher = self.build_draft()
        before = self.protected()
        merged = self.hidden / "drafts" / "Unidad con fotos.pptx"
        r = self.run_script("import diseno, contenido, diapositivas, pptx_merge\n"
                            f"teacher = {str(teacher)!r}\nmiddle = contenido.slides[1:2]\n"
                            f"pptx_merge.add(teacher, {str(merged)!r}, middle, diapositivas.builders, "
                            "redo=pptx_merge.pending_keys(teacher, middle))\n", "deck_add.py")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(merged.is_file())
        self.assertEqual(self.protected(), before)

    def test_building_or_merging_onto_the_material_deck_is_refused(self):
        t = str(self.build_draft())
        new = str(self.material / "presentaciones" / "Nueva.pptx")
        for case, body in {
                "build": f"import diseno, contenido, diapositivas, pptx_merge\npptx_merge.build_all(contenido.slides, "
                         f"diapositivas.builders, 1, {t!r})\n",
                "presentation build": f"import diseno, contenido, diapositivas, presentation_pptx\npresentation_pptx.build("
                                      f"contenido.slides, diapositivas.builders, {new!r})\n",
                "add": f"import diseno, contenido, diapositivas, pptx_merge\npptx_merge.add({t!r}, {t!r}, "
                       "contenido.slides[1:2], diapositivas.builders)\n"}.items():
            with self.subTest(case=case):
                self.assert_refused(body)


if __name__ == "__main__":
    unittest.main()
