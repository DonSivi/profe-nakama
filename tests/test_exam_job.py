"""The exam inside a job: the program lists the approved documents of the material folder and the spec names files by
name (group 9 part 2a, unit C; plan odd/tmp/g9-part2a/plan.md sections 5, 12 and 13).

Run: PROFE_NAKAMA_NO_REPORTS=1 <the plugin's Python> -m unittest tests.test_exam_job
"""
import copy
import json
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

import stamp  # noqa: E402
from test_exam_docx import BASE, SELECCION, class_deck, paragraphs  # noqa: E402

DECK = "Presentación.pptx"


def named(name, deck=DECK):
    """The spec's first question, naming the class slide by `name` (a file name, or an old full path)."""
    part = copy.deepcopy(SELECCION)
    part["items"][0]["diapositivas"] = [{"archivo": name, "diapositiva": 1}] * 3
    return part


def spec_for(*parts, **extra):
    spec = {k: v for k, v in BASE.items() if k != "material_aprobado"}
    spec.update(total=1, partes=list(parts) or [named(DECK)])
    spec.update(extra)
    return spec


class Job(unittest.TestCase):
    """A job on a scratch computer: <tmp>/home/topics/X (hidden, with topic.json) and <tmp>/Material."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="pn-exam-job-")).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.hidden = self.tmp / "home" / "topics" / "X"
        self.work = self.hidden / "drafts"
        self.work.mkdir(parents=True)
        self.material = self.tmp / "Material"
        (self.material / "presentaciones").mkdir(parents=True)
        self.link()

    def link(self, folder=None):
        (self.hidden / "topic.json").write_text(json.dumps({"folder": str(folder or self.material)}), encoding="utf-8")

    def deck(self, name=DECK, kind="presentacion", folder="presentaciones"):
        (self.tmp / "made").mkdir(exist_ok=True)
        made = class_deck(self.tmp / "made")
        target = self.material / folder / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(made, target)
        if kind:
            stamp.apply(target, kind)
        return target

    def build(self, spec, out=None, cwd=None):
        out = out or self.work / "examen.docx"
        spec_path = self.hidden / "examen.json"
        spec_path.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
        result = subprocess.run([sys.executable, str(SCRIPTS / "exam_docx.py"), str(spec_path), str(out)],
                                capture_output=True, text=True, cwd=str(cwd or self.work))
        return result, out


class SavedJob(Job):
    """Saving Nakama.txt cleans the spec (group 9 part 2a, 13): the saved job builds its exam with the same documents."""

    def save(self):
        import nakama
        (self.hidden / "topic.json").write_text(json.dumps({"id": "x1", "topic": "X", "folder": str(self.material)}),
                                                encoding="utf-8")
        self.assertIn(nakama.save(self.material, self.hidden)["status"], ("created", "updated"))
        return json.loads((self.hidden / "examen.json").read_text(encoding="utf-8"))

    def test_a_saved_spec_names_the_approved_deck_by_name_and_builds_the_same_exam(self):
        deck = self.deck()
        spec = spec_for(named(str(deck)), material_aprobado=[str(deck)])
        before, out_before = self.build(spec)
        self.assertEqual(before.returncode, 0, before.stderr)
        saved = self.save()
        self.assertEqual(saved["material_aprobado"], [DECK])
        self.assertEqual(saved["partes"][0]["items"][0]["diapositivas"][0]["archivo"], DECK)
        after, out_after = self.build(saved)
        self.assertEqual(after.returncode, 0, after.stderr)
        self.assertEqual(paragraphs(out_before), paragraphs(out_after))

    def test_a_deck_that_exists_only_as_written_outside_the_material_still_fills_its_slot_after_saving(self):
        (self.tmp / "elsewhere").mkdir()
        elsewhere = class_deck(self.tmp / "elsewhere")      # not in the material folder
        spec = spec_for(named(str(elsewhere)), material_aprobado=[str(elsewhere)])
        before, out_before = self.build(spec)
        self.assertEqual(before.returncode, 0, before.stderr)
        saved = self.save()
        self.assertEqual(saved["material_aprobado"], [str(elsewhere)])   # its bare name would point to no file
        after, out_after = self.build(saved)
        self.assertEqual(after.returncode, 0, after.stderr)
        self.assertEqual(paragraphs(out_before), paragraphs(out_after))


class ByName(Job):
    def test_a_spec_naming_the_deck_by_its_name_builds_without_a_list_of_files(self):
        self.deck()
        result, out = self.build(spec_for())
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(any("Sale de: " in t and "diapositiva 1" in t for t in paragraphs(out)))

    def test_an_old_spec_with_another_computers_full_path_is_read_by_its_name(self):
        self.deck()
        old = "/Users/otra-persona/Escritorio/Material/presentaciones/" + DECK
        result, out = self.build(spec_for(named(old), material_aprobado=[old]))
        self.assertEqual(result.returncode, 0, result.stderr)
        result_by_name, out_by_name = self.build(spec_for())
        self.assertEqual(paragraphs(out), paragraphs(out_by_name))

    def test_an_old_spec_whose_full_path_exists_as_written_behaves_as_today(self):
        (self.tmp / "elsewhere").mkdir()
        elsewhere = class_deck(self.tmp / "elsewhere")      # not in the material folder, not stamped
        result, out = self.build(spec_for(named(str(elsewhere)), material_aprobado=[str(elsewhere)]))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("Usé", result.stdout)

    def test_the_teachers_own_deck_beside_a_stamped_one_is_not_approved(self):
        self.deck()
        self.deck("Del docente.pptx", kind=None)
        ok, _ = self.build(spec_for())
        self.assertEqual(ok.returncode, 0, ok.stderr)
        result, _ = self.build(spec_for(named("Del docente.pptx")))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("«Del docente.pptx» no es la presentación aprobada de este material: use «Presentación.pptx»",
                      result.stderr)
        self.assertNotIn("material_aprobado", result.stderr)

    def test_a_picture_from_a_document_that_is_not_approved_is_refused_by_name(self):
        self.deck()
        self.deck("Del docente.pptx", kind=None)
        picture = {"tipo": "identificacion", "instrumento": "Identificación", "ra": 1,
                   "instruccion": "Escriba el nombre de cada parte numerada.", "marcas": [[0.3, 0.4]],
                   "respuestas": ["Monitor"], "fuente": {"archivo": "Del docente.pptx", "diapositiva": 1, "imagen": 1}}
        result, _ = self.build(spec_for(named(DECK), picture, total=3))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("«Del docente.pptx» no es un documento aprobado de este material (la Antología, la presentación "
                      "o una práctica entregadas)", result.stderr)
        self.assertNotIn("material_aprobado", result.stderr)

    def test_the_material_folder_not_found_stops_plainly(self):
        self.link(self.tmp / "no-existe")
        result, _ = self.build(spec_for())
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("No se encuentra la carpeta del material de este trabajo en esta computadora", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_a_material_without_deck_or_anthology_says_so_without_naming_material_aprobado(self):
        result, _ = self.build(spec_for())
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("el material no tiene todavía su presentación ni su Antología entregadas", result.stderr)
        self.assertNotIn("material_aprobado", result.stderr)

    def test_a_delivery_into_the_material_folder_finds_its_job_from_the_working_folder(self):
        self.deck()
        out = self.material / "examen" / "Examen Unidad.docx"
        out.parent.mkdir()
        result, _ = self.build(spec_for(), out=out)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(out.is_file())


class LoneAndSeveral(Job):
    def test_a_lone_unstamped_deck_is_used_and_the_exam_says_which(self):
        self.deck("Mi unidad.pptx", kind=None)
        result, _ = self.build(spec_for(named("Mi unidad.pptx")))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("«Mi unidad.pptx»", result.stdout)
        self.assertIn("no trae la marca", result.stdout)

    def test_several_decks_refuse_naming_them_and_saying_which_to_keep(self):
        self.deck("Uno.pptx")
        self.deck("Dos.pptx")
        result, _ = self.build(spec_for(named("Uno.pptx")))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("«Dos.pptx»", result.stderr)
        self.assertIn("«Uno.pptx»", result.stderr)
        self.assertIn("deje en presentaciones/ solo la presentación que se usó en clase", result.stderr)
        self.assertNotIn("todavía su presentación", result.stderr)

    def test_several_unstamped_decks_refuse_by_name_and_never_fall_to_no_deck(self):
        self.deck("Uno.pptx", kind=None)
        self.deck("Dos.pptx", kind=None)
        result, _ = self.build(spec_for(named("Uno.pptx")))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("«Dos.pptx»", result.stderr)
        self.assertIn("«Uno.pptx»", result.stderr)
        self.assertNotIn("todavía su presentación", result.stderr)

    def test_several_unstamped_anthologies_refuse_by_name_for_a_correspondence(self):
        from docx import Document
        for name in ("Antología RA1.docx", "Antología RA2.docx"):
            path = self.material / "antología" / name
            path.parent.mkdir(exist_ok=True)
            Document().save(path)
        part = {"tipo": "correspondencia", "instrumento": "Correspondencia", "ra": 1, "tema": "Redes",
                "instruccion": "Relacione.", "filas": [["A", "a"], ["B", "b"], ["C", "c"], ["D", "d"], ["E", "e"]]}
        result, _ = self.build(spec_for(part))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("«Antología RA1.docx»", result.stderr)
        self.assertIn("«Antología RA2.docx»", result.stderr)


class PracticeByName(Job):
    def test_a_practice_figure_is_taken_from_the_practice_named_by_its_file_name(self):
        from test_exam_short_answer import picture, practice_with
        self.deck()
        made = self.tmp / "made"
        made.mkdir(exist_ok=True)
        source = practice_with(made, picture(made, "partes.png"))
        target = self.material / "practicas" / "RA1" / "Práctica 1 RA1 - El taller.docx"
        target.parent.mkdir(parents=True)
        shutil.copy(source, target)
        part = {"tipo": "identificacion", "instrumento": "Identificación", "ra": 1,
                "instruccion": "Escriba el nombre de cada parte numerada.",
                "fuente": {"archivo": target.name, "punto": "1.1."}}
        result, out = self.build(spec_for(named(DECK), part, total=3))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(any("Sale de: «Práctica 1 RA1 - El taller», punto 1.1." in t for t in paragraphs(out)))


class Scope(Job):
    """Job mode applies only when `out` lies in the job's hidden folder or in its material folder (verifier B1, A1)."""

    def test_a_scratch_out_is_outside_a_job_even_with_the_working_folder_inside_one(self):
        self.link(self.tmp / "no-existe")
        (self.tmp / "scratch").mkdir()
        elsewhere = class_deck(self.tmp / "scratch")
        result, out = self.build(spec_for(named(str(elsewhere))), out=self.tmp / "scratch" / "examen.docx")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("«material_aprobado»", result.stderr)                       # the spec decides, as on baseline
        self.assertNotIn("No se encuentra la carpeta del material", result.stderr)

    def test_a_spec_that_names_a_deck_as_written_keeps_it_and_adds_no_second_deck(self):
        self.deck()                                                                # stamped, in presentaciones/
        (self.hidden / "drafts").mkdir(exist_ok=True)
        draft = class_deck(self.tmp / "made") if (self.tmp / "made").mkdir(exist_ok=True) is None else None
        target = self.hidden / "drafts" / "Borrador.pptx"
        shutil.copy(draft, target)
        result, out = self.build(spec_for(named(str(target)), material_aprobado=[str(target)]))
        self.assertEqual(result.returncode, 0, result.stderr)
        text = paragraphs(out)
        self.assertTrue(any(t.startswith("Sale de: diapositiva 1") for t in text))
        self.assertFalse(any("Borrador" in t or "Presentación.pptx" in t for t in text), text)


class Unreadable(Job):
    def test_a_lone_deck_that_cannot_be_opened_is_named_never_called_missing(self):
        (self.material / "presentaciones" / "Roto.pptx").write_bytes(b"not a zip")
        result, _ = self.build(spec_for(named("Roto.pptx")))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("no se puede abrir la presentación «Roto.pptx»", result.stderr)
        self.assertNotIn("todavía su presentación", result.stderr)
        self.assertNotIn("material_aprobado", result.stderr)

    def test_messages_for_a_vanished_approved_file_never_ask_to_edit_material_aprobado(self):
        import exam_docx
        ghost = self.material / "presentaciones" / "Fantasma.pptx"
        spec = {"_aprobados": [ghost], "_ambiguos": {}}
        self.assertNotIn("material_aprobado", exam_docx.taught(spec)["problem"])
        part = {"fuente": {"archivo": "Fantasma.pptx", "diapositiva": 1, "imagen": 1}}
        why = exam_docx.resolve_source(spec, part)[0][0]
        self.assertNotIn("material_aprobado", why)
        self.assertNotIn("dé la ruta", why)

    def test_the_rules_ask_the_ai_for_no_material_aprobado_inside_a_job(self):
        skills = ROOT / "plugins" / "profe-nakama" / "skills"
        exam = (skills / "zoro" / "references" / "exam.md").read_text(encoding="utf-8")
        row = next(l for l in (skills / "luffy" / "references" / "way-outs.md").read_text(encoding="utf-8").splitlines()
                   if l.startswith("| excorrtema"))
        for text in (exam.split("2. **Correspondencia**")[1].split("3. **Identificación**")[0],
                     exam.split("3. **Identificación**")[1].split("\n4. ")[0], row):
            for sentence in text.replace("\n", " ").split(". "):
                if "material_aprobado" in sentence:
                    self.assertIn("outside a job", sentence + text[:0], sentence)


class HealingByName(Job):
    def built(self, ref, **extra):
        self.deck()
        return self.build(spec_for(named(ref), **extra))

    def test_nfd_and_nfc_names_are_the_same_file(self):
        import unicodedata
        for form in ("NFD", "NFC"):
            result, _ = self.built(unicodedata.normalize(form, DECK))
            self.assertEqual(result.returncode, 0, (form, result.stderr))

    def test_the_case_of_the_name_does_not_matter(self):
        result, _ = self.built("presentación.PPTX")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_a_windows_path_of_another_computer_heals_by_its_name(self):
        result, _ = self.built("C:\\Users\\Ana\\Escritorio\\Material\\presentaciones\\" + DECK)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_a_lock_file_is_never_the_deck(self):
        (self.material / "presentaciones").mkdir(exist_ok=True)
        (self.material / "presentaciones" / ("~$" + DECK)).write_bytes(b"lock")
        result, _ = self.built("~$" + DECK)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("no es la presentación aprobada de este material", result.stderr)

    def test_a_copy_is_never_the_deck(self):
        self.deck()
        shutil.copy(self.material / "presentaciones" / DECK, self.material / "presentaciones" / "Presentación (1).pptx")
        result, _ = self.build(spec_for(named("Presentación (1).pptx")))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("no es la presentación aprobada de este material", result.stderr)

    def test_dot_dot_traversal_never_opens_a_file_outside_the_list(self):
        result, _ = self.built("../../../../etc/hosts")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("«hosts» no es la presentación aprobada de este material", result.stderr)

    def test_a_same_named_file_in_a_subfolder_is_not_picked(self):
        self.deck()
        old = self.material / "presentaciones" / "viejas"
        old.mkdir()
        shutil.copy(self.material / "presentaciones" / DECK, old / "Vieja.pptx")
        result, _ = self.build(spec_for(named("Vieja.pptx")))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("«Vieja.pptx» no es la presentación aprobada de este material", result.stderr)


class ReviewNotes(Job):
    """Native review notes of d01bf42 (R3-001, R3-002, R3-003)."""

    def test_an_unreadable_sibling_never_hides_the_one_readable_deck(self):
        self.deck("Mi unidad.pptx", kind=None)
        (self.material / "presentaciones" / "Parcial.pptx").write_bytes(b"not a zip")
        result, _ = self.build(spec_for(named("Mi unidad.pptx")))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("«Mi unidad.pptx»", result.stdout)

    def test_the_answer_sheet_names_a_practice_by_its_file_name_whatever_path_the_spec_wrote(self):
        from test_exam_short_answer import picture, practice_with
        self.deck()
        made = self.tmp / "made"
        made.mkdir(exist_ok=True)
        source = practice_with(made, picture(made, "partes.png"))
        target = self.material / "practicas" / "RA1" / "Práctica 1 RA1 - El taller.docx"
        target.parent.mkdir(parents=True)
        shutil.copy(source, target)
        part = {"tipo": "identificacion", "instrumento": "Identificación", "ra": 1,
                "instruccion": "Escriba el nombre de cada parte numerada.",
                "fuente": {"archivo": "C:\\Users\\Ana\\Material\\practicas\\RA1\\" + target.name, "punto": "1.1."}}
        result, out = self.build(spec_for(named(DECK), part, total=3))
        self.assertEqual(result.returncode, 0, result.stderr)
        text = paragraphs(out)
        self.assertTrue(any("Sale de: «Práctica 1 RA1 - El taller», punto 1.1." in t for t in text), text)
        self.assertFalse(any("C:\\Users" in t for t in text))

    def test_a_delivery_into_the_material_folder_from_outside_every_job_is_read_as_the_spec_says(self):
        self.deck()
        out = self.material / "examen" / "Examen Unidad.docx"
        out.parent.mkdir()
        result, _ = self.build(spec_for(), out=out, cwd=self.tmp)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("«material_aprobado»", result.stderr)      # no job found: the spec decides, as before 2a
