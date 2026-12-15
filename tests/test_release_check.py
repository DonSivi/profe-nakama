"""tools/release_check.py without arguments: the real jobs of this computer, the most recently changed first; the
anonymized copy only when there is none (creator, 2026-11-08). The rebuild itself is stubbed: rebuilding the copy end to
end takes about two minutes, so it runs as a publish step, not as a unit test."""
import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import release_check  # noqa: E402


class ReleaseCheckJobsTest(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp(prefix="release-check-home-"))
        self.addCleanup(shutil.rmtree, self.home, ignore_errors=True)
        patcher = mock.patch.dict(os.environ, {"PROFE_NAKAMA_HOME": str(self.home)})
        patcher.start()
        self.addCleanup(patcher.stop)

    def job(self, name, when):
        folder = self.home / "topics" / name
        folder.mkdir(parents=True)
        (folder / "topic.json").write_text(json.dumps({"id": name, "topic": name}), encoding="utf-8")
        (folder / "book.md").write_text("# texto\n", encoding="utf-8")
        for path in (folder / "topic.json", folder / "book.md", folder):
            os.utime(path, (when, when))
        return folder

    def main(self, *args):
        checked = []
        out = io.StringIO()
        with mock.patch.object(release_check, "check", side_effect=lambda job: checked.append(job) or 0), \
                mock.patch.object(release_check, "photos", return_value=0), mock.patch.object(sys, "argv", ["release_check.py", *args]), contextlib.redirect_stdout(out):
            with self.assertRaises(SystemExit) as end:
                release_check.main()
        return end.exception.code, checked, out.getvalue()

    def test_no_jobs_uses_the_anonymized_copy(self):
        code, checked, out = self.main()
        self.assertEqual(code, 0)
        self.assertEqual(checked, [release_check.FIXTURE])
        self.assertIn("se usa la copia anonimizada de tests/fixtures/release-job/", out)
        self.assertIn("LISTO PARA PUBLICAR", out)

    def test_a_real_job_is_used_instead_of_the_copy(self):
        job = self.job("Tema real", 1_700_000_000)
        code, checked, out = self.main()
        self.assertEqual(code, 0)
        self.assertEqual(checked, [job])
        self.assertNotIn(release_check.FIXTURE, checked)
        self.assertIn("Materiales de esta computadora: Tema real", out)

    def test_the_most_recently_changed_job_first(self):
        old = self.job("Tema viejo", 1_600_000_000)
        new = self.job("Tema nuevo", 1_700_000_000)
        _, checked, _ = self.main()
        self.assertEqual(checked, [new, old])

    def test_arguments_keep_checking_only_the_given_folders(self):
        self.job("Tema real", 1_700_000_000)
        given = self.home / "otro"
        given.mkdir()
        _, checked, _ = self.main(str(given))
        self.assertEqual(checked, [given])

    def test_a_failure_blocks_the_release(self):
        out = io.StringIO()
        with mock.patch.object(release_check, "check", return_value=2), \
                mock.patch.object(release_check, "photos", return_value=0), \
                mock.patch.object(sys, "argv", ["release_check.py"]), contextlib.redirect_stdout(out):
            with self.assertRaises(SystemExit) as end:
                release_check.main()
        self.assertEqual(end.exception.code, 1)
        self.assertIn("NO SE PUEDE PUBLICAR: 2 programa(s) que fallan", out.getvalue())


class ReleaseCheckPhotosTest(unittest.TestCase):
    """Two real searches with common words must give candidates before a release (creator, nota 55)."""

    def run_photos(self, counts):
        sys.path.insert(0, str(ROOT / "plugins" / "profe-nakama" / "scripts"))
        import free_images

        def fake(bank):
            def search(key, query, folder, need=None):
                (Path(folder) / "candidates").mkdir(parents=True, exist_ok=True)
                n = counts[(bank, query)]
                if n is None:
                    raise SystemExit("No se pudo descargar")
                (Path(folder) / "candidates" / f"{key}.json").write_text(json.dumps([{"id": i} for i in range(n)]))
            return search
        out = io.StringIO()
        with mock.patch.object(free_images, "openverse_search", fake("openverse")), \
                mock.patch.object(free_images, "commons_search", fake("commons")), contextlib.redirect_stdout(out):
            return release_check.photos(), out.getvalue()

    def test_a_common_search_without_candidates_in_both_banks_blocks(self):
        failed, out = self.run_photos({("openverse", "shop owner"): 0, ("commons", "shop owner"): None,
                                       ("openverse", "classroom"): 3, ("commons", "classroom"): 1})
        self.assertEqual(failed, 1)
        self.assertIn("FALLÓ fotos «shop owner»: ningún candidato en Openverse ni en Wikimedia Commons", out)
        self.assertIn("Fotos «classroom»: 4 candidatos", out)

    def test_candidates_in_one_bank_are_enough(self):
        failed, out = self.run_photos({("openverse", "shop owner"): None, ("commons", "shop owner"): 2,
                                       ("openverse", "classroom"): 5, ("commons", "classroom"): 0})
        self.assertEqual(failed, 0)
        self.assertNotIn("FALLÓ", out)

    def test_a_failed_search_blocks_the_release(self):
        out = io.StringIO()
        with mock.patch.object(release_check, "check", return_value=0), \
                mock.patch.object(release_check, "photos", return_value=1), \
                mock.patch.object(release_check, "jobs_to_check", return_value=[release_check.FIXTURE]), \
                mock.patch.object(sys, "argv", ["release_check.py"]), contextlib.redirect_stdout(out):
            with self.assertRaises(SystemExit) as end:
                release_check.main()
        self.assertEqual(end.exception.code, 1)
        self.assertIn("NO SE PUEDE PUBLICAR: 1 programa(s) que fallan", out.getvalue())


class ReleaseCheckVerdictTest(unittest.TestCase):
    """Creator, note 104: «que encontre cosas que están mal porque son versiones viejas está bien y es lo esperado,
    pero eso no es un error»: only a program that breaks blocks the release."""

    def check(self, built, problems=lambda doc, kind: []):
        job = Path(tempfile.mkdtemp(prefix="release-check-job-"))
        self.addCleanup(shutil.rmtree, job, ignore_errors=True)
        (job / "book.md").write_text("# texto\n", encoding="utf-8")
        out = io.StringIO()
        import deliver
        with mock.patch.object(release_check, "builds", lambda copy, folder: iter(built)), \
                mock.patch.object(deliver, "problems", side_effect=problems), \
                mock.patch.object(release_check, "run", return_value=(True, [], False)), contextlib.redirect_stdout(out):
            failed = release_check.check(job)
        return failed, out.getvalue()

    def test_a_document_refused_by_todays_rules_is_information(self):
        failed, out = self.check(
            [("practica", Path("Práctica.docx"), False, ["La práctica no cumple las reglas:", "- 1.: la tabla"], False),
             ("antologia", Path("Antología.docx"), True, [], False)],
            problems=lambda doc, kind: [("Páginas", ["hueco al final de la página 2"])])
        self.assertEqual(failed, 0)
        self.assertIn("con reglas de hoy: practica Práctica.docx", out)
        self.assertIn("con reglas de hoy: antologia Antología.docx", out)
        self.assertIn("Páginas: hueco al final de la página 2", out)

    def test_a_program_that_breaks_blocks(self):
        def crash(doc, kind):
            raise KeyError("filas")
        failed, out = self.check(
            [("examen", Path("Examen.docx"), False, ["Traceback (most recent call last):", "AssertionError"], True),
             ("antologia", Path("Antología.docx"), True, [], False)], problems=crash)
        self.assertEqual(failed, 2)
        self.assertIn("FALLÓ examen Examen.docx", out)
        self.assertIn("FALLÓ el control de antologia Antología.docx: KeyError", out)


class ReleaseCheckCrestTest(unittest.TestCase):
    """A synced spec names its crest by file name, beside the spec (group 9 part 2a, 12.5): the check reads it from the
    job folder, never from the process folder."""

    def test_a_crest_named_by_file_name_is_read_from_the_job_folder(self):
        job = Path(tempfile.mkdtemp(prefix="release-check-crest-"))
        self.addCleanup(shutil.rmtree, job, ignore_errors=True)
        (job / "book.md").write_text("# texto\n", encoding="utf-8")
        (job / "identity-crest.png").write_bytes(b"png")
        (job / "anthology.json").write_text(json.dumps(
            {"colegio": "Liceo", "escudo": "identity-crest.png",
             "resultados": [{"numero": 1, "texto": "Texto", "temas": [1]}]}), encoding="utf-8")
        calls = []

        def fake_run(script, *args, env=None, cwd=None):
            calls.append((script, [str(a) for a in args]))
            return True, [], False
        elsewhere = Path(tempfile.mkdtemp(prefix="release-check-cwd-"))
        self.addCleanup(shutil.rmtree, elsewhere, ignore_errors=True)
        previous = Path.cwd()
        os.chdir(elsewhere)
        self.addCleanup(os.chdir, previous)
        with mock.patch.object(release_check, "run", fake_run):
            list(release_check.builds(job, elsewhere))
        questionnaire = [args for script, args in calls if script == "questionnaire_docx.py"]
        self.assertEqual(len(questionnaire), 1)
        self.assertIn("--crest", questionnaire[0])
        self.assertEqual(questionnaire[0][questionnaire[0].index("--crest") + 1], str(job / "identity-crest.png"))


class AnonymizedCopyTest(unittest.TestCase):
    """The copy holds texts and specs only, and nothing personal (CLAUDE.md «Datos personales»)."""

    def test_texts_and_specs_only(self):
        files = [p for p in release_check.FIXTURE.rglob("*") if p.is_file()]
        self.assertTrue((release_check.FIXTURE / "book.md").is_file())
        self.assertTrue((release_check.FIXTURE / "anthology.json").is_file())
        extra = [p.name for p in files if p.suffix not in {".md", ".json"} and p.name != "proceso-creativo.png"]
        self.assertEqual(extra, [])
        for folder in ("images", "fonts", "icons", "presentacion", "drafts"):
            self.assertFalse((release_check.FIXTURE / folder).exists(), folder)

    def test_placeholders_and_no_machine_paths(self):
        anthology = json.loads((release_check.FIXTURE / "anthology.json").read_text(encoding="utf-8"))
        self.assertEqual(anthology["docente"], "Nombre del docente")
        self.assertEqual(anthology["colegio"], "Nombre del colegio")
        for path in release_check.FIXTURE.rglob("*"):
            if path.is_file() and path.suffix in {".md", ".json"}:
                text = path.read_text(encoding="utf-8")
                self.assertNotIn("/Users/", text, path.name)
                self.assertNotIn(Path.home().name.lower(), text.lower(), path.name)

    def test_the_exam_image_is_relative_to_the_copy(self):
        exam = json.loads((release_check.FIXTURE / "exam" / "examen.json").read_text(encoding="utf-8"))
        images = [part["imagen"] for part in _parts(exam) if part.get("imagen")]
        self.assertTrue(images)
        for image in images:
            self.assertFalse(Path(image).is_absolute())
            self.assertTrue((release_check.FIXTURE / image).is_file())


def _parts(data):
    """Every dict inside a spec."""
    if isinstance(data, dict):
        yield data
        for value in data.values():
            yield from _parts(value)
    elif isinstance(data, list):
        for value in data:
            yield from _parts(value)


if __name__ == "__main__":
    unittest.main()
