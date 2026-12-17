"""The folders of a job come from the program, never from a file that travels (creator, 2026-12-14; group 9 part 2a,
odd/tmp/g9-part2a/plan.md unit A and sections 12-13): `job_paths` tells which strings of the deck's code name a folder
or a file of a computer, finds the job's own folders, and lists the documents the exam may use.

Run: PROFE_NAKAMA_NO_REPORTS=1 <the plugin's Python> -m unittest tests.test_job_paths
"""
import os
import shutil
import sys
import tempfile
import unicodedata
import unittest
from pathlib import Path
from unittest import mock

SCRIPTS = Path(__file__).resolve().parent.parent / "plugins" / "profe-nakama" / "scripts"
sys.path.insert(0, str(SCRIPTS))


def make_docx(path, kind=None):
    from docx import Document
    import stamp
    path.parent.mkdir(parents=True, exist_ok=True)
    Document().save(path)
    if kind:
        stamp.apply(path, kind)
    return path


def make_pptx(path, kind=None):
    from pptx import Presentation
    import stamp
    path.parent.mkdir(parents=True, exist_ok=True)
    Presentation().save(path)
    if kind:
        stamp.apply(path, kind)
    return path


class Machine(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="pn-job-paths-")).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.user = self.tmp / "user"
        (self.user / "Documents").mkdir(parents=True)
        (self.user / "informe.docx").write_bytes(b"x")
        self.home = self.tmp / "fake home" / ".profe-nakama"
        self.material = self.tmp / unicodedata.normalize("NFC", "Matérial Unidad")
        self.material.mkdir()
        env = mock.patch.dict(os.environ, {"HOME": str(self.user), "USERPROFILE": str(self.user),
                                            "PROFE_NAKAMA_HOME": str(self.home)})
        env.start()
        self.addCleanup(env.stop)
        import job_paths
        self.jp = job_paths
        (self.home / "topics" / "X").mkdir(parents=True)
        (self.home / "topics" / "X" / "topic.json").write_text('{"folder": %s}' % __import__("json").dumps(
            str(self.material)), encoding="utf-8")
        self.roots = job_paths.roots(self.home / "topics" / "X")

    def flagged(self, text):
        return self.jp.machine_path(text, self.roots) is not None

    def test_teaching_text_is_never_flagged(self):
        for text in ("/etc/hosts", "C:\\Users\\Usuario\\Documentos", "~/Documentos", "/", "https://example.org/a/b.png",
                     "fondos/papel.png", "../fonts", str(self.user / "Documents"), ""):
            self.assertFalse(self.flagged(text), text)

    def test_every_profe_nakama_form_is_flagged(self):
        for text in ("C:\\Users\\Ana\\.profe-nakama\\topics\\X\\presentation\\fondo.png",
                     "~/.profe-nakama/topics/X/book.md", str(self.home / "topics" / "X" / "presentation" / "a.png"),
                     "/Users/otra/.profe-nakama/topics/Y/presentation/fondos/x.png",
                     "/Users/otra/.claude/plugins/cache/profe-nakama/x/scripts",
                     str(self.home / "topics" / "X" / "book.md"),
                     str(self.material / "presentaciones" / "x.pptx"),
                     unicodedata.normalize("NFD", str(self.material / "presentaciones" / "x.pptx")),
                     str(self.material).upper(),
                     str(SCRIPTS.parent / "scripts" / "stamp.py")):
            self.assertTrue(self.flagged(text), text)

    def test_a_prefix_that_is_not_a_segment_boundary_is_not_flagged(self):
        self.assertFalse(self.flagged(str(self.material) + "2/x.png"))

    def test_an_existing_file_of_the_home_is_flagged_but_not_its_folders(self):
        self.assertTrue(self.flagged(str(self.user / "informe.docx")))
        self.assertFalse(self.flagged(str(self.user / "Documents")))
        self.assertFalse(self.flagged(str(self.user / "no-existe.docx")))

    def test_what_the_program_gives_in_a_job_is_never_flagged(self):
        """The four things deck_job gives (fonts/, images/, images/index.json, presentacion/image-credits.md) are
        ignored when an old script names them, so naming them is no machine path (13.3); anything else of the topic is."""
        for text in (str(self.home / "topics" / "X" / "fonts"), str(self.home / "topics" / "X" / "images") + "/",
                     str(self.home / "topics" / "X" / "images" / "index.json"),
                     str(self.home / "topics" / "X" / "presentacion" / "image-credits.md"),
                     "/Users/otra/.profe-nakama/topics/Y/fonts", "C:\\Users\\Ana\\.profe-nakama\\topics\\Y\\fonts"):
            self.assertFalse(self.flagged(text), text)
        for text in (str(self.home / "topics" / "X" / "fonts" / "Arial.ttf"),
                     str(self.home / "topics" / "X" / "images" / "volcan.jpg"),
                     "/Users/otra/.profe-nakama/topics/Y/presentation/fondo.png"):
            self.assertTrue(self.flagged(text), text)

    def test_the_hidden_folder_and_the_home_root_alone_are_no_machine_path(self):
        """An old script builds the four folders from a constant (HIDDEN + "/fonts", os.path.join, Path() / ...): the
        constant alone, or the bare `.profe-nakama`, is never refused; the deck's own files inside it still are."""
        for text in (str(self.home / "topics" / "X"), str(self.home / "topics" / "X") + "/", str(self.home),
                     ".profe-nakama", "~/.profe-nakama", "/Users/otra/.profe-nakama/topics/Y",
                     "C:\\Users\\Ana\\.profe-nakama\\topics\\Y", "C:\\Users\\Ana\\.profe-nakama"):
            self.assertFalse(self.flagged(text), text)
        for text in (str(self.home / "topics" / "X" / "presentation" / "fondos" / "x.png"),
                     str(self.home / "topics" / "X" / "book.md"), str(self.material), str(self.material / "x.png")):
            self.assertTrue(self.flagged(text), text)

    def test_hidden_and_material_are_found_from_the_work_area(self):
        work = self.home / "topics" / "X" / "presentation"
        work.mkdir()
        self.assertEqual(self.jp.hidden(work), (self.home / "topics" / "X").resolve())
        self.assertEqual(self.jp.hidden(self.tmp), None)
        self.assertEqual(self.jp.material(self.home / "topics" / "X"), self.material)
        (self.home / "topics" / "X" / "topic.json").write_text('{"folder": "/no/existe/aqui"}', encoding="utf-8")
        self.assertIsNone(self.jp.material(self.home / "topics" / "X"))


class Scan(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="pn-job-scan-")).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        import job_paths
        self.jp = job_paths

    def write(self, name, text):
        path = self.tmp / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def test_constants_f_strings_comments_and_docstrings_are_read(self):
        """The carried text never names the first computer, comments and docstrings included (12.10)."""
        f = self.write("a.py", '"""Fonts in ~/.profe-nakama/topics/X/book.md."""\n'
                               'A = "/Users/ana/.profe-nakama/topics/X/book.md"\n'
                               'B = f"C:\\\\Users\\\\Ana\\\\.profe-nakama\\\\topics\\\\X\\\\{n}.png"\n'
                               '# the file is ~/.profe-nakama/topics/X/notes.md here\n'
                               'C = "fondos/papel.png"\n')
        found = self.jp.scan([f], [])
        self.assertEqual([(name, line) for name, line, _, _ in found],
                         [("a.py", 1), ("a.py", 2), ("a.py", 3), ("a.py", 4)])

    def test_a_file_that_does_not_parse_is_skipped(self):
        self.assertEqual(self.jp.scan([self.write("b.py", "def (:\n")], []), [])

    def test_loaded_files_are_what_the_job_loads(self):
        work = self.tmp / "presentation"
        for name in ("armar.py", "contenido.py", "diseno.py", "componentes.py", "diapositivas.py", "viejo.py"):
            self.write(f"presentation/{name}", "import componentes\n" if name == "diseno.py" else "")
        self.write("presentation/diapositivas/t1.py", "import diseno\n")
        self.write("presentation/diapositivas/_ayuda.py", "")
        names = [p.name for p in self.jp.loaded_files(work, work / "armar.py")]
        self.assertEqual(sorted(names), ["_ayuda.py", "armar.py", "componentes.py", "contenido.py", "diseno.py",
                                         "t1.py"])

    def test_the_font_families_the_files_declare(self):
        f = self.write("diseno.py", 'import pptx_engine as e\n'
                                    'e.use_design(title_font="Lexend", body_font="Atkinson", body_bold_font="Atkinson")\n'
                                    'F = dict(families=[("Lexend", "a.ttf", "b.ttf"), ["Manrope", "c.ttf"]])\n')
        self.assertEqual(self.jp.declared_families([f]), ["Lexend", "Atkinson", "Manrope"])

    def test_a_module_level_string_constant_is_resolved_where_it_names_a_font(self):
        """F11.3: `TITLE = "X"` then `title_font=TITLE` declares X; a constant of another file of the job counts too;
        a name that is no plain string constant declares nothing."""
        d = self.write("diseno.py", 'TITLE = "Lexend"\nBODY: str = "Atkinson"\nOTHER = TITLE + "x"\n'
                                    'e.use_design(title_font=TITLE, body_font=BODY, body_bold_font=OTHER)\n')
        s = self.write("diapositivas/t1.py", 'F = dict(families=[(SHARED, "a.ttf")])\n')
        c = self.write("componentes.py", 'SHARED = "Manrope"\n')
        self.assertEqual(self.jp.declared_families([d, s, c]), ["Lexend", "Atkinson", "Manrope"])

    def test_a_constant_named_differently_in_two_files_is_read_where_it_is_used(self):
        """R3-004: a file's own constant wins; a name two other files bind to different strings declares nothing, so
        a valid build is never stopped for a family nobody chose."""
        d = self.write("diseno.py", 'TITLE = "Lexend"\ne.use_design(title_font=TITLE)\n')
        a = self.write("componentes.py", 'TITLE = "Manrope"\nBODY = "Atkinson"\n')
        b = self.write("otros.py", 'BODY = "Bricolage"\n')
        s = self.write("diapositivas/t1.py", 'F = dict(families=[(BODY, "a.ttf")])\n')
        self.assertEqual(self.jp.declared_families([a, d, b, s]), ["Lexend"])


class Approved(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="pn-job-approved-")).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.hidden = self.tmp / "home" / "topics" / "X"
        self.hidden.mkdir(parents=True)
        self.material = self.tmp / "Material"
        self.material.mkdir()
        (self.hidden / "topic.json").write_text('{"folder": %s}' % __import__("json").dumps(str(self.material)),
                                                encoding="utf-8")
        import job_paths
        self.jp = job_paths

    def names(self, files):
        return [f.name for f in files]

    def test_the_stamped_documents_are_listed_sorted_and_the_rest_left_out(self):
        m = self.material
        make_docx(m / "antología" / "Antología RA1.docx", "antologia")
        make_pptx(m / "presentaciones" / "Unidad.pptx", "presentacion")
        make_pptx(m / "presentaciones" / "Del docente.pptx")                    # a stamped deck beside it decides
        make_docx(m / "practicas" / "RA2" / "Práctica 1 RA2 - La barbería.docx", "practica")
        make_docx(m / "practicas" / "RA1" / "Práctica 1 RA1 - El taller.docx", "practica")
        make_docx(m / "resumen" / "Resumen RA1.docx", "resumen")
        make_docx(m / "cuestionarios" / "Cuestionario RA1.docx", "cuestionario")
        approved = self.jp.approved(self.hidden)
        self.assertEqual(self.names(approved.files), ["Antología RA1.docx", "Práctica 1 RA1 - El taller.docx",
                                                      "Práctica 1 RA2 - La barbería.docx", "Unidad.pptx"])
        self.assertEqual(approved.ambiguous, {})
        self.assertEqual(approved.lone, [])

    def test_a_practice_counts_stamped_or_not_because_its_name_carries_its_ra(self):
        m = self.material
        make_docx(m / "practicas" / "RA1" / "Práctica 1 RA1 - A.docx", "practica")
        make_docx(m / "practicas" / "RA1" / "Práctica 2 RA1 - B.docx")           # re-saved elsewhere: no stamp
        make_docx(m / "practicas" / "RA2" / "Práctica 1 RA2 - C.docx")
        approved = self.jp.approved(self.hidden)
        self.assertEqual(self.names(approved.files), ["Práctica 1 RA1 - A.docx", "Práctica 2 RA1 - B.docx",
                                                      "Práctica 1 RA2 - C.docx"])
        self.assertEqual(approved.ambiguous, {})

    def test_lock_files_copies_and_unreadable_files_are_skipped_never_raised(self):
        m = self.material
        make_pptx(m / "presentaciones" / "Unidad.pptx", "presentacion")
        (m / "presentaciones" / "~$Unidad.pptx").write_bytes(b"lock")
        make_pptx(m / "presentaciones" / "Unidad copia.pptx", "presentacion")
        make_pptx(m / "presentaciones" / "Unidad (1).pptx", "presentacion")
        (m / "presentaciones" / "Rota.pptx").write_bytes(b"not a zip")
        approved = self.jp.approved(self.hidden)
        self.assertEqual(self.names(approved.files), ["Unidad.pptx"])
        self.assertEqual(approved.ambiguous, {})

    def test_a_lone_deck_that_cannot_be_opened_is_still_the_lone_candidate(self):
        (self.material / "presentaciones").mkdir()
        (self.material / "presentaciones" / "Rota.pptx").write_bytes(b"not a zip")
        approved = self.jp.approved(self.hidden)
        self.assertEqual(self.names(approved.files), ["Rota.pptx"])
        self.assertEqual(self.names(approved.lone), ["Rota.pptx"])

    def test_a_lone_unstamped_deck_is_the_deck_and_says_so(self):
        """A deck re-saved from Google Slides or Keynote loses its stamp: the only pptx there is the deck (12.2)."""
        make_pptx(self.material / "presentaciones" / "Mi unidad.pptx")
        make_docx(self.material / "antología" / "Antología RA1.docx")
        approved = self.jp.approved(self.hidden)
        self.assertEqual(self.names(approved.files), ["Antología RA1.docx", "Mi unidad.pptx"])
        self.assertEqual(self.names(approved.lone), ["Antología RA1.docx", "Mi unidad.pptx"])

    def test_several_decks_with_none_stamped_are_ambiguous_never_no_deck(self):
        make_pptx(self.material / "presentaciones" / "Uno.pptx")
        make_pptx(self.material / "presentaciones" / "Dos.pptx")
        approved = self.jp.approved(self.hidden)
        self.assertEqual(approved.files, [])
        self.assertEqual(self.names(approved.ambiguous["presentaciones"]), ["Dos.pptx", "Uno.pptx"])

    def test_several_stamped_decks_are_ambiguous_and_several_stamped_practices_are_not(self):
        make_pptx(self.material / "presentaciones" / "Uno.pptx", "presentacion")
        make_pptx(self.material / "presentaciones" / "Dos.pptx", "presentacion")
        make_docx(self.material / "practicas" / "RA1" / "Práctica 1 RA1 - A.docx", "practica")
        make_docx(self.material / "practicas" / "RA1" / "Práctica 2 RA1 - B.docx", "practica")
        approved = self.jp.approved(self.hidden)
        self.assertEqual(self.names(approved.ambiguous["presentaciones"]), ["Dos.pptx", "Uno.pptx"])
        self.assertEqual(self.names(approved.files), ["Práctica 1 RA1 - A.docx", "Práctica 2 RA1 - B.docx"])

    def test_the_material_folder_not_found_gives_none(self):
        (self.hidden / "topic.json").write_text('{"folder": "/no/existe/aqui"}', encoding="utf-8")
        self.assertIsNone(self.jp.approved(self.hidden))

    def test_by_name_finds_the_one_file_whose_name_equals_the_names_last_part(self):
        files = [self.material / "presentaciones" / "Unidad de prueba.pptx",
                 self.material / "practicas" / "RA2" / "Práctica 1 RA2 - La barbería.docx"]
        self.assertEqual(self.jp.by_name("Unidad de prueba.pptx", files), files[0])
        self.assertEqual(self.jp.by_name("C:\\Users\\Ana\\Material\\unidad de prueba.PPTX", files), files[0])
        self.assertEqual(self.jp.by_name(unicodedata.normalize("NFD", "/otra/Práctica 1 RA2 - La barbería.docx"),
                                         files), files[1])
        self.assertIsNone(self.jp.by_name("Otra.pptx", files))
        self.assertIsNone(self.jp.by_name("Unidad de prueba.pptx", files + files[:1]))


if __name__ == "__main__":
    unittest.main()
