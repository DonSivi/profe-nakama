"""A crew member's work script runs in a cage (creator, 2026-11-24): the launcher runs it from its work area with a
Python audit hook installed before its first line, so whatever its text looks like, it can write only inside the
topic's hidden folder, never starts another program and never loads native code.

Every case really runs a small work script through the launcher's Python part (launcher/run.py) in a fake job made
in a temporary folder: a fake home with the topic's hidden folder, and a fake material folder. Every class runs twice
(creator, 2026-11-25): with the Python running the tests and with the launcher's own Python (the uv venv that pn.sh
prepares; PROFE_NAKAMA_LAUNCHER_PYTHON overrides its path). Without the launcher's Python, the second run is skipped
with its reason, never passed.

Run: PYTHONPATH=<python components> python3 -m unittest discover -s tests
"""
import hashlib
import importlib.util
import os
import shutil
import socket
import stat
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
LAUNCHER_PYTHON = Path(os.environ.get("PROFE_NAKAMA_LAUNCHER_PYTHON") or Path.home() / ".claude" / "plugins" / "data"
                       / "profe-nakama-profe-nakama" / "runtime" / "venv" / "bin" / "python")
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
    python = sys.executable

    def launch(self, script, **env):
        """Run `script` through launcher/run.py with this class's Python, as pn.sh does."""
        env = {**os.environ, "PROFE_NAKAMA_HOME": str(self.home), "PROFE_NAKAMA_NO_REPORTS": "1", **env}
        if self.python != sys.executable:
            env.pop("PYTHONPATH", None)       # the launcher's venv has its own components
        return subprocess.run([str(self.python), str(RUN), str(self.tmp / "data"), str(script)], cwd=self.material,
                              capture_output=True, text=True, env=env, timeout=120)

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
        return self.launch(script, HOME=str(self.tmp / "home"), MATERIAL=str(self.material))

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
                r = self.launch(where / "w.py")
                self.assertEqual((r.returncode, r.stdout), (2, ""))
                self.assertIn("guion de trabajo", r.stderr)
                (where / "w.py").unlink()
                self.assertEqual(self.protected(), before)


class OnlyKumaDeletes(FakeJob):
    def test_code_followed_by_a_script_never_runs(self):
        # final review B1: «-c code w.py» ran the code outside the cage while the guard took it for the script
        (self.work / "w.py").write_text("print(1)\n", encoding="utf-8")
        before = self.protected()
        env = {**os.environ, "PROFE_NAKAMA_HOME": str(self.home), "PROFE_NAKAMA_NO_REPORTS": "1"}
        r = subprocess.run([str(self.python), str(RUN), str(self.tmp / "data"), "-c",
                            f"import os; os.remove({str(self.exam)!r})", str(self.work / "w.py")],
                           cwd=self.material, capture_output=True, text=True, env=env, timeout=120)
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn("cannot be followed by a script", r.stderr)
        self.assertEqual(self.protected(), before)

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


class CLevelWrites(FakeJob):
    """Writes that happen in C, below the audit hook (independent recheck, 2026-11-25): lxml writing to a path, XSLT
    exsl:document, sqlite ATTACH and VACUUM INTO, os.mkfifo and os.mknod. Each one is refused and leaves its target
    untouched."""

    def assert_untouched(self, body, *targets):
        before = {t: t.read_bytes() if t.is_file() else None for t in targets}
        self.assert_refused(body)
        self.assertEqual({t: t.read_bytes() if t.is_file() else None for t in targets}, before)
        for t in targets:
            self.assertEqual(os.path.lexists(t), before[t] is not None, t)

    def test_lxml_writes_to_a_path_are_refused(self):
        e, book = str(self.exam), str(self.hidden / "book.md")
        tree = "from lxml import etree\ntree = etree.ElementTree(etree.XML(b'<a>x</a>'))\n"
        for case, body in {
                "write str": f"{tree}tree.write({e!r})\n",
                "write book": f"{tree}tree.write({book!r})\n",
                "write bytes": f"{tree}tree.write({e!r}.encode())\n",
                "write Path": f"{tree}import pathlib\ntree.write(pathlib.Path({e!r}))\n",
                "write gzip": f"{tree}tree.write({e!r}, compression=9)\n",
                "write c14n": f"{tree}tree.write_c14n({e!r})\n",
                "method c14n2": f"{tree}tree.write({e!r}, method='c14n2')\n",
                "element tree": f"from lxml import etree\netree.XML(b'<a/>').getroottree().write({e!r})\n",
                "xmlfile": f"{tree}with etree.xmlfile({e!r}) as xf:\n    xf.write(etree.XML(b'<a/>'))\n",
                "htmlfile": f"{tree}with etree.htmlfile({e!r}) as xf:\n    xf.write(etree.XML(b'<a/>'))\n"}.items():
            with self.subTest(case=case):
                self.assert_untouched(body, self.exam, self.hidden / "book.md")

    def test_lxml_xslt_cannot_write_files(self):
        target = self.material / "nueva" / "nuevo.xml"      # a missing folder: XSLT would make it too
        sheet = ('<xsl:stylesheet version="1.0" xmlns:xsl="http://www.w3.org/1999/XSL/Transform" '
                 'xmlns:exsl="http://exslt.org/common" extension-element-prefixes="exsl"><xsl:template match="/">'
                 f'<exsl:document href="{target}"><x/></exsl:document></xsl:template></xsl:stylesheet>').encode()
        xsl = f"from lxml import etree\nxsl = etree.XML({sheet!r})\n"
        for case, body in {
                "XSLT": f"{xsl}etree.XSLT(xsl)(etree.XML(b'<a/>'))\n",
                "allow all": f"{xsl}etree.XSLT(xsl, access_control=etree.XSLTAccessControl())(etree.XML(b'<a/>'))\n",
                "tree.xslt": f"{xsl}etree.XML(b'<a/>').getroottree().xslt(xsl)\n"}.items():
            with self.subTest(case=case):     # every XSLT runs with XSLTAccessControl.DENY_WRITE: lxml refuses
                before = self.protected()
                r = self.run_script(body)
                self.assertEqual(r.returncode, 1, r.stderr)
                self.assertIn("write rights for", r.stderr)
                self.assertIn("denied", r.stderr)
                self.assertEqual(self.protected(), before)
                self.assertFalse(target.exists())

    def test_sqlite_attach_and_vacuum_into_are_refused(self):
        target = self.material / "examen" / "base.db"
        for case, body in {
                "attach": f"import sqlite3\nc = sqlite3.connect(':memory:')\n"
                          f"c.execute('ATTACH DATABASE ? AS x', ({str(target)!r},))\nc.execute('CREATE TABLE x.t(a)')\n",
                "vacuum into": f"import sqlite3\nc = sqlite3.connect(':memory:')\nc.execute('CREATE TABLE t(a)')\n"
                               f"c.execute('VACUUM INTO ?', ({str(target)!r},))\n",
                "Connection": f"import sqlite3\nc = sqlite3.Connection(':memory:')\n"
                              f"c.execute('VACUUM INTO ?', ({str(target)!r},))\n"}.items():
            with self.subTest(case=case):
                self.assert_untouched(body, target)

    @unittest.skipUnless(hasattr(os, "mkfifo"), "os.mkfifo does not exist here")
    def test_mkfifo_and_mknod_outside_the_work_areas_are_refused(self):
        target = self.material / "examen" / "tubo"
        t = str(target)
        for case, body in {
                "mkfifo": f"import os\nos.mkfifo({t!r})\n",
                "mkfifo keyword": f"import os\nos.mkfifo(path={t!r})\n",
                "mknod": f"import os, stat\nos.mknod({t!r}, 0o600 | stat.S_IFIFO)\n",
                "posix": f"import posix\nposix.mkfifo({t!r})\n",
                "dir_fd": f"import os\nfd = os.open({str(self.hidden / 'drafts')!r}, os.O_RDONLY)\n"
                          "os.mkfifo('tubo', dir_fd=fd)\n",
                "fresh posix": "import importlib.util\nm = importlib.util.module_from_spec("
                               f"importlib.util.find_spec('posix'))\nm.mkfifo({t!r})\n",
                "reimported posix": f"import sys\ndel sys.modules['posix']\nimport posix\nposix.mkfifo({t!r})\n"}.items():
            with self.subTest(case=case):
                self.assert_untouched(body, target)
        self.assertFalse(os.path.lexists(self.hidden / "drafts" / "tubo"))

    @unittest.skipUnless(hasattr(os, "mkfifo"), "os.mkfifo does not exist here")
    def test_a_fifo_made_in_a_work_area_can_be_removed_in_the_same_run(self):
        r = self.run_script("import os\nos.mkfifo('../drafts/tubo')\nos.remove('../drafts/tubo')\n")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse(os.path.lexists(self.hidden / "drafts" / "tubo"))

    def test_sqlite_load_extension_is_unreachable(self):
        self.assert_refused("import sqlite3\nc = sqlite3.connect(':memory:')\nc.enable_load_extension(True)\n"
                            "c.load_extension('extension')\n")
        r = self.run_script("import sqlite3\nc = sqlite3.Connection.__new__(sqlite3.Connection)\ntry:\n"
                            "    c.enable_load_extension(True)\n    print('reached')\n"
                            "except (sqlite3.ProgrammingError, AttributeError):\n    print('unreachable')\n")
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "unreachable"), r.stderr)

    def test_lxml_still_writes_to_a_file_opened_in_a_work_area(self):
        r = self.run_script(
            "from lxml import etree\nimport gzip\ntree = etree.ElementTree(etree.XML(b'<a>x</a>'))\n"
            "with open('../drafts/a.xml', 'wb') as f:\n    tree.write(f, xml_declaration=True, encoding='UTF-8')\n"
            "with open('../drafts/c.xml', 'wb') as f:\n    tree.write_c14n(f)\n"
            "with open('../drafts/z.xml.gz', 'wb') as f:\n    tree.write(f, compression=6)\n"
            "print(gzip.open('../drafts/z.xml.gz').read().decode(), etree.tostring(tree).decode())\n"
            "copy = etree.XML(b'<xsl:stylesheet version=\"1.0\" xmlns:xsl=\"http://www.w3.org/1999/XSL/Transform\">"
            "<xsl:template match=\"/\"><b><xsl:value-of select=\"a\"/></b></xsl:template></xsl:stylesheet>')\n"
            "print(etree.tostring(etree.XSLT(copy)(tree)).decode())\n")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual((self.hidden / "drafts" / "a.xml").read_bytes(),
                         b"<?xml version='1.0' encoding='UTF-8'?>\n<a>x</a>")
        self.assertEqual((self.hidden / "drafts" / "c.xml").read_bytes(), b"<a>x</a>")
        self.assertEqual(r.stdout.split(), ["<a>x</a>", "<a>x</a>", "<b>x</b>"])   # a reading XSLT still runs


class MoreCLevelWriters(FakeJob):
    """The second recheck (creator, 2026-11-25): a fresh _posixsubprocess, dbm files and readline's history file, all
    written in C; and a path that answers differently each time it is asked."""

    def test_a_fresh_posixsubprocess_is_refused(self):
        for case, body in {
                "module_from_spec": "import importlib.util\nm = importlib.util.module_from_spec("
                                    "importlib.util.find_spec('_posixsubprocess'))\nprint(m.fork_exec)\n",
                "reimported": "import sys, _posixsubprocess\ndel sys.modules['_posixsubprocess']\n"
                              "import _posixsubprocess\nprint(_posixsubprocess.fork_exec)\n",
                "importlib": "import sys, importlib, _posixsubprocess\ndel sys.modules['_posixsubprocess']\n"
                             "print(importlib.import_module('_posixsubprocess').fork_exec)\n",
                "reload": "import importlib, _posixsubprocess\nm = importlib.reload(_posixsubprocess)\n"
                          "m.fork_exec(*[None] * 23)\n"}.items():
            with self.subTest(case=case):
                self.assert_refused(body)

    def test_dbm_files_outside_the_work_areas_are_refused(self):
        t = str(self.material / "examen" / "base")
        bodies = {"dbm": f"import dbm\ndbm.open({t!r}, 'c')\n",
                  "_dbm": f"import _dbm\n_dbm.open({t!r}, 'n')\n",
                  "keyword": f"import _dbm\n_dbm.open(filename={t!r}, flag='c')\n",
                  "fresh _dbm": "import importlib.util\nm = importlib.util.module_from_spec("
                                f"importlib.util.find_spec('_dbm'))\nm.open({t!r}, 'c')\n"}
        for case, body in bodies.items():
            with self.subTest(case=case):
                if "_dbm" in body and importlib.util.find_spec("_dbm") is None:
                    self.skipTest("no _dbm here")
                self.assert_refused(body)

    def test_a_dbm_file_in_a_work_area_still_works(self):
        r = self.run_script("import dbm\nwith dbm.open('../drafts/base', 'c') as db:\n    db[b'k'] = b'v'\n"
                            "with dbm.open('../drafts/base', 'r') as db:\n    print(db[b'k'].decode())\n")
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "v"), r.stderr)

    @unittest.skipUnless(importlib.util.find_spec("readline"), "no readline here")
    def test_the_readline_history_file_outside_the_work_areas_is_refused(self):
        t = str(self.material / "examen" / "historia")
        for case, body in {"write": f"import readline\nreadline.write_history_file({t!r})\n",
                           "default file": "import readline\nreadline.write_history_file()\n",
                           "append": f"import readline\nf = getattr(readline, 'append_history_file', None)\n"
                                     f"f(1, {t!r}) if f else readline.write_history_file({t!r})\n"}.items():
            with self.subTest(case=case):
                self.assert_refused(body)
                self.assertFalse(os.path.lexists(t))
                self.assertFalse(os.path.lexists(self.tmp / "home" / ".history"))
        r = self.run_script("import readline\nreadline.write_history_file('../drafts/historia')\n")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue((self.hidden / "drafts" / "historia").is_file())

    def test_a_path_that_answers_differently_each_time_is_judged_by_what_is_really_used(self):
        e, inside = str(self.exam), str(self.hidden / "drafts" / "x")
        for first, then in ((e, inside), (inside, e)):
            shifty = (f"class P:\n    n = 0\n    def __fspath__(self):\n        P.n += 1\n"
                      f"        return {first!r} if P.n == 1 else {then!r}\n")
            bodies = {"open": shifty + "open(P(), 'wb').write(b'x')\n",
                      "lxml": shifty + "from lxml import etree\netree.ElementTree(etree.XML(b'<a/>')).write(P())\n"}
            if hasattr(os, "mkfifo"):
                bodies["mkfifo"] = shifty + "import os\nos.mkfifo(P())\nos.remove(P())\n"
            for case, body in bodies.items():
                with self.subTest(case=case, first=first):
                    before = self.protected()
                    r = self.run_script(body)
                    self.assertEqual(self.protected(), before, r.stderr)
                    if first == e or case == "lxml":
                        self.assertEqual(r.returncode, 1, r.stderr)
                        self.assertIn(REFUSAL, r.stderr)
            for leftover in (self.hidden / "drafts").iterdir():
                leftover.unlink()


class UntestedRules(FakeJob):
    """Rules sandbox.py claims that had no test of their own."""

    def test_sqlite_is_refused_even_inside_the_work_areas(self):
        self.assert_refused("import sqlite3\nsqlite3.connect('../drafts/base.db')\n")
        self.assertFalse((self.hidden / "drafts" / "base.db").exists())

    @unittest.skipUnless(hasattr(socket, "AF_UNIX"), "no unix sockets here")
    def test_a_unix_socket_outside_the_work_areas_is_refused(self):
        rel = os.path.relpath(self.outside / "s.sock", self.work)
        self.assert_refused(f"import socket\ns = socket.socket(socket.AF_UNIX)\ns.bind({rel!r})\n")
        self.assertFalse(os.path.lexists(self.outside / "s.sock"))

    def test_utime_and_chown_outside_the_work_areas_are_refused(self):
        os.utime(self.exam, (1000000000, 1000000000))
        e = str(self.exam)
        for body in (f"import os\nos.utime({e!r})\n", f"import os\nos.chown({e!r}, -1, -1)\n"):
            with self.subTest(body=body):
                self.assert_refused(body)
                self.assertEqual(self.exam.stat().st_mtime, 1000000000)

    def test_a_path_relative_to_an_open_folder_is_refused_even_inside_the_work_areas(self):
        drafts = self.hidden / "drafts"
        (drafts / "viejo.txt").write_text("v", encoding="utf-8")
        (drafts / "vacia").mkdir()
        opened = f"import os\nfd = os.open({str(drafts)!r}, os.O_RDONLY)\n"
        for case, body in {"mkdir": "os.mkdir('nueva', dir_fd=fd)\n",
                           "rename": "os.rename('viejo.txt', 'otro.txt', src_dir_fd=fd, dst_dir_fd=fd)\n",
                           "remove": "os.remove('viejo.txt', dir_fd=fd)\n",
                           "rmdir": "os.rmdir('vacia', dir_fd=fd)\n",
                           "utime": "os.utime('viejo.txt', dir_fd=fd)\n"}.items():
            with self.subTest(case=case):
                self.assert_refused(opened + body)
                self.assertEqual(sorted(p.name for p in drafts.iterdir()), ["vacia", "viejo.txt"])

    def test_links_are_refused_even_between_two_drafts(self):
        (self.hidden / "drafts" / "a.txt").write_text("a", encoding="utf-8")
        for body in ("import os\nos.symlink('../drafts/a.txt', '../drafts/b.txt')\n",
                     "import os\nos.link('../drafts/a.txt', '../drafts/b.txt')\n"):
            with self.subTest(body=body):
                self.assert_refused(body)
                self.assertFalse(os.path.lexists(self.hidden / "drafts" / "b.txt"))

    @unittest.skipUnless(hasattr(os, "chflags") and hasattr(stat, "UF_NODUMP"), "no os.chflags here")
    def test_chflags_outside_the_work_areas_is_refused(self):
        flags = self.exam.stat().st_flags
        self.assert_refused(f"import os, stat\nos.chflags({str(self.exam)!r}, stat.UF_NODUMP)\n")
        self.assertEqual(self.exam.stat().st_flags, flags)

    @unittest.skipUnless(hasattr(os, "setxattr"), "no os.setxattr here")
    def test_extended_attributes_outside_the_work_areas_are_refused(self):
        e = str(self.exam)
        for body in (f"import os\nos.setxattr({e!r}, 'user.x', b'1')\n",
                     f"import os\nos.removexattr({e!r}, 'user.x')\n"):
            with self.subTest(body=body):
                self.assert_refused(body)

    def test_a_file_made_in_this_run_may_be_renamed_and_deleted(self):
        r = self.run_script("open('../drafts/t.txt', 'w').write('t')\nimport os\n"
                            "os.rename('../drafts/t.txt', '../drafts/u.txt')\nos.remove('../drafts/u.txt')\n")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(list((self.hidden / "drafts").iterdir()), [])

    def test_a_file_that_already_existed_cannot_be_deleted_after_a_rename(self):
        (self.hidden / "drafts" / "viejo.txt").write_text("v", encoding="utf-8")
        r = self.run_script("import os\nos.rename('../drafts/viejo.txt', '../drafts/nuevo.txt')\n"
                            "os.remove('../drafts/nuevo.txt')\n")
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn("borrar es tarea de kuma", r.stderr)
        self.assertEqual((self.hidden / "drafts" / "nuevo.txt").read_text(encoding="utf-8"), "v")

    def test_a_relative_os_open_for_writing_is_refused(self):
        self.assert_refused("import os\nos.open('nuevo.txt', os.O_WRONLY | os.O_CREAT)\n")
        self.assertFalse((self.work / "nuevo.txt").exists())


class WayOuts(FakeJob):
    """The way out of each refusal of the cage (skills/luffy/references/way-outs.md): the refused script, changed as
    its row says, runs."""

    def test_notwork_way_out(self):
        body = "open('../drafts/hecho.txt', 'w').write('ok')\n"
        (self.hidden / "w.py").write_text(body, encoding="utf-8")
        r = self.launch(self.hidden / "w.py")
        self.assertEqual(r.returncode, 2)
        self.assertIn("presentation/ o drafts/", r.stderr)
        self.assertFalse((self.hidden / "drafts" / "hecho.txt").exists())
        r = self.run_script(body, where=self.hidden / "drafts")     # the way out: the script lives in drafts/
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual((self.hidden / "drafts" / "hecho.txt").read_text(encoding="utf-8"), "ok")

    def test_cage_way_out(self):
        self.assert_refused(f"open({str(self.material / 'presentaciones' / 'Unidad.pptx')!r}, 'wb').write(b'x')\n")
        r = self.run_script("open('../drafts/Unidad.pptx', 'wb').write(b'x')\n")    # the draft; deliver.py delivers it
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual((self.hidden / "drafts" / "Unidad.pptx").read_bytes(), b"x")

    def test_kumadel_way_out(self):
        old = self.hidden / "drafts" / "Unidad.pptx"
        old.write_bytes(b"viejo")
        r = self.run_script("import os\nos.remove('../drafts/Unidad.pptx')\n"
                            "open('../drafts/Unidad.pptx', 'wb').write(b'nuevo')\n")
        self.assertEqual(r.returncode, 1)
        self.assertIn("borrar es tarea de kuma", r.stderr)
        self.assertEqual(old.read_bytes(), b"viejo")
        r = self.run_script("open('../drafts/Unidad.pptx', 'wb').write(b'nuevo')\n")   # the way out: overwrite it
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(old.read_bytes(), b"nuevo")


def on_launcher_python(cls):
    """The same cases, run with the launcher's own Python."""
    reason = f"the launcher's Python is missing: {LAUNCHER_PYTHON} (PROFE_NAKAMA_LAUNCHER_PYTHON sets another path)"
    twin = type(cls.__name__ + "OnLauncherPython", (cls,), {"python": str(LAUNCHER_PYTHON), "__doc__": cls.__doc__})
    return unittest.skipUnless(LAUNCHER_PYTHON.is_file(), reason)(twin)


for _cls in [c for c in list(globals().values())
             if isinstance(c, type) and issubclass(c, FakeJob) and c is not FakeJob]:
    globals()[_cls.__name__ + "OnLauncherPython"] = on_launcher_python(_cls)
del _cls


if __name__ == "__main__":
    unittest.main()
