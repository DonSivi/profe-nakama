"""Tests for the delivery gate (creator, 2026-11-02; notes L487-494): scripts/deliver.py copies a draft to the teacher's
folder only when every check passes and prints «APROBADO»; otherwise «NO APROBADO» with only the failures, and the
draft stays where it is. Generators never write into a material folder.

Run: PROFE_NAKAMA_NO_REPORTS=1 <the plugin's Python> -m unittest discover -s tests
"""
import os
os.environ["PROFE_NAKAMA_NO_REPORTS"] = "1"   # no test ever reaches the creator's form
import copy
import json
import os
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

from docx import Document  # noqa: E402

from test_practice_checks import SPEC  # noqa: E402

import ownership  # noqa: E402
import stamp  # noqa: E402


def run(script, *args, home=None):
    env = dict(os.environ, PROFE_NAKAMA_HOME=str(home)) if home else None
    return subprocess.run([sys.executable, str(SCRIPTS / script), *map(str, args)], capture_output=True, text=True, env=env)


class Gate(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.material = self.tmp / "material"
        (self.material / "practicas").mkdir(parents=True)
        (self.material / ".profe-nakama").write_text(json.dumps({"id": "t1", "title": "Tema"}), encoding="utf-8")
        self.drafts = self.tmp / "hidden" / "drafts"
        self.drafts.mkdir(parents=True)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def practice(self, spec=SPEC):
        (self.tmp / "spec.json").write_text(json.dumps(spec), encoding="utf-8")
        draft = self.drafts / "Práctica 1 RA1 - La soda.docx"
        r = run("practice_docx.py", self.tmp / "spec.json", draft)
        self.assertEqual(r.returncode, 0, r.stderr)
        return draft

    def test_a_document_that_passes_every_check_is_copied_and_approved(self):
        draft = self.practice()
        dest = self.material / "practicas" / draft.name
        r = run("deliver.py", draft, dest, "--kind", "practica", home=self.tmp / "home")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(r.stdout.strip(), f"APROBADO: {dest}")
        self.assertTrue(dest.is_file())

    def test_a_failing_document_is_not_copied_and_only_failures_are_listed(self):
        draft = self.practice()
        doc = Document(str(draft))
        doc.add_paragraph("Tome el **póster** de la clase.")
        doc.save(str(draft))
        dest = self.material / "practicas" / draft.name
        r = run("deliver.py", draft, dest, "--kind", "practica", home=self.tmp / "home")
        self.assertEqual(r.returncode, 1)
        self.assertTrue(r.stdout.startswith("NO APROBADO (no se entregó"), r.stdout)
        self.assertNotIn(": 0", r.stdout)
        self.assertIn("póster", r.stdout)
        self.assertFalse(dest.exists())
        self.assertTrue(draft.exists())

    def test_a_delivered_document_is_never_overwritten_without_replace(self):
        draft = self.practice()
        dest = self.material / "practicas" / draft.name
        dest.write_bytes(b"entregado")
        r = run("deliver.py", draft, dest, "--kind", "practica", home=self.tmp / "home")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("ya existe", r.stderr)
        self.assertEqual(dest.read_bytes(), b"entregado")

    def test_replace_backs_up_the_delivered_document_first(self):
        draft = self.practice()
        dest = self.material / "practicas" / draft.name
        dest.write_bytes(b"entregado")
        r = run("deliver.py", draft, dest, "--kind", "practica", "--replace", home=self.tmp / "home")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        # The delivered file is the draft plus its record of the plugin's units (nota 106.3).
        self.assertEqual([p.text for p in Document(str(dest)).paragraphs],
                         [p.text for p in Document(str(draft)).paragraphs])
        self.assertEqual(ownership.read_record(dest), set(ownership.units(draft)))
        backups = list((self.tmp / "home" / "backups").rglob(draft.name))
        self.assertEqual([b.read_bytes() for b in backups], [b"entregado"])

    def test_no_option_skips_a_check(self):
        self.assertNotIn("--skip", (SCRIPTS / "deliver.py").read_text(encoding="utf-8"))
        self.assertNotIn("--force", (SCRIPTS / "deliver.py").read_text(encoding="utf-8"))

    def test_a_generator_refuses_to_write_into_the_material_folder(self):
        (self.tmp / "spec.json").write_text(json.dumps(copy.deepcopy(SPEC)), encoding="utf-8")
        out = self.material / "practicas" / "Práctica 1 RA1 - La soda.docx"
        r = run("practice_docx.py", self.tmp / "spec.json", out)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("No se escribe directo en la carpeta del material", r.stderr)
        self.assertFalse(out.exists())


def edit(path, index, text):
    """Change the text of one paragraph (a single-run paragraph keeps its format), as Word would save it."""
    doc = Document(str(path))
    runs = doc.paragraphs[index].runs
    runs[0].text = text
    for r in runs[1:]:
        r.text = ""
    doc.save(str(path))


TEACHER, FIXED = 7, 8   # «• Trabaje de forma individual.» and «• Lea con atención las indicaciones…» of the practice


class TeacherEdits(unittest.TestCase):
    """Creator, nota 106.3: «Lo que haga el docente se da por aprobado, no se revisa ni se alerta de errores de nada,
    no nos hacemos cargo de sus ajustes y/o cambios.»"""
    setUp, tearDown, practice = Gate.setUp, Gate.tearDown, Gate.practice

    def delivered(self):
        draft = self.practice()
        dest = self.material / "practicas" / draft.name
        r = run("deliver.py", draft, dest, "--kind", "practica", home=self.tmp / "home")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        edit(dest, TEACHER, "•\xa0Trabaje con su **póster** de clase.")   # the teacher, in Word
        fix = self.drafts / "arreglo.docx"
        shutil.copy2(dest, fix)
        return dest, fix

    def replace(self, dest, fix):
        return run("deliver.py", fix, dest, "--kind", "practica", "--replace", home=self.tmp / "home")

    def test_the_first_delivery_records_every_unit(self):
        draft = self.practice()
        dest = self.material / "practicas" / draft.name
        self.assertEqual(run("deliver.py", draft, dest, "--kind", "practica", home=self.tmp / "home").returncode, 0)
        self.assertEqual(ownership.read_record(dest), set(ownership.units(draft)))

    def test_a_teacher_edited_paragraph_with_a_forbidden_word_does_not_block_replace(self):
        dest, fix = self.delivered()
        edit(fix, FIXED, "•\xa0Lea con cuidado las indicaciones de cada parte antes de responder.")
        r = self.replace(dest, fix)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(r.stdout.strip(), f"APROBADO: {dest}")
        self.assertEqual(Document(str(dest)).paragraphs[TEACHER].text, "•\xa0Trabaje con su **póster** de clase.")

    def test_a_paragraph_the_fix_changed_with_that_word_blocks(self):
        dest, fix = self.delivered()
        before = dest.read_bytes()
        edit(fix, FIXED, "•\xa0Lea con atención las indicaciones del **póster** antes de responder.")
        r = self.replace(dest, fix)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("póster", r.stdout)
        self.assertEqual(dest.read_bytes(), before)

    def test_the_record_after_replace_excludes_the_teachers_paragraph_and_includes_the_fixed_one(self):
        dest, fix = self.delivered()
        edit(fix, FIXED, "•\xa0Lea con cuidado las indicaciones de cada parte antes de responder.")
        self.assertEqual(self.replace(dest, fix).returncode, 0)
        record = ownership.read_record(dest)
        self.assertIn(ownership.digest("• Lea con cuidado las indicaciones de cada parte antes de responder."), record)
        self.assertNotIn(ownership.digest("• Trabaje con su **póster** de clase."), record)
        self.assertIn(ownership.digest("Indicaciones generales"), record)   # approved before, still the plugin's
        self.assertEqual(record, set(ownership.units(dest)) - {ownership.digest("• Trabaje con su **póster** de clase.")})

    def test_a_stamped_document_without_a_record_counts_as_the_plugins(self):
        draft = self.practice()
        dest = self.material / "practicas" / draft.name
        shutil.copy2(draft, dest)   # delivered before the record existed: stamped, no record
        self.assertIsNone(ownership.read_record(dest))
        self.assertTrue(stamp.read(dest)["version"])
        fix = self.drafts / "arreglo.docx"
        shutil.copy2(dest, fix)
        edit(fix, FIXED, "•\xa0Lea con cuidado las indicaciones de cada parte antes de responder.")
        self.assertEqual(self.replace(dest, fix).returncode, 0)
        self.assertEqual(ownership.read_record(dest), set(ownership.units(fix)))

    def test_a_long_record_is_split_into_properties_office_keeps(self):
        draft = self.practice()
        hashes = {ownership.digest(str(n)) for n in range(100)}
        ownership.write_record(draft, hashes)
        props = stamp.properties(draft)
        self.assertTrue(all(len(v) <= 255 for k, v in props.items() if k.startswith(ownership.RECORD)))
        self.assertEqual(ownership.read_record(draft), hashes)
        ownership.write_record(draft, set(list(hashes)[:3]))   # a shorter record leaves no old part behind
        self.assertEqual(ownership.read_record(draft), set(list(hashes)[:3]))


class MaterialId(unittest.TestCase):
    """Group 9: every delivered document carries the id of its material, written by the gate (never by the AI)."""
    setUp, tearDown, practice = Gate.setUp, Gate.tearDown, Gate.practice

    def deliver(self, draft, dest, *extra):
        return run("deliver.py", draft, dest, "--kind", "practica", *extra, home=self.tmp / "home")

    def job(self, nakama=False):
        """The material is the job's recorded folder (topic.json in the hidden folder); «Nakama.txt» only when asked."""
        (self.material / ".profe-nakama").unlink()
        (self.tmp / "hidden" / "topic.json").write_text(
            json.dumps({"id": "job1", "topic": "Tema", "folder": str(self.material)}), encoding="utf-8")
        if nakama:
            (self.material / ".profe-nakama").write_text(json.dumps({"id": "job1", "title": "Tema"}), encoding="utf-8")

    def test_a_delivered_document_carries_its_materials_id(self):
        draft = self.practice()
        self.assertIsNone(stamp.read(draft)["tema"])
        dest = self.material / "practicas" / draft.name
        r = self.deliver(draft, dest)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        after, before = stamp.read(dest), stamp.read(draft)
        self.assertEqual(after["tema"], "t1")
        self.assertEqual({k: v for k, v in after.items() if k != "tema"}, {k: v for k, v in before.items() if k != "tema"})
        self.assertEqual(ownership.read_record(dest), set(ownership.units(draft)))   # the record rides in the same write
        self.assertEqual(stamp.properties(draft).get(stamp.KEYS["tema"]), None)      # the draft's bytes stay as built

    def test_the_id_comes_from_the_job_when_nakama_is_missing(self):
        draft = self.practice()
        self.job()
        dest = self.material / "practicas" / draft.name
        self.assertEqual(self.deliver(draft, dest).returncode, 0)
        self.assertEqual(stamp.read(dest)["tema"], "job1")

    def test_an_id_that_is_not_text_never_stops_a_delivery(self):
        for where in ("job", "marker"):
            for bad in (123, ["x"], {"a": 1}):
                draft = self.practice()
                if (self.material / ".profe-nakama").exists():
                    (self.material / ".profe-nakama").unlink()
                record = {"id": bad, "topic": "Tema", "folder": str(self.material)}
                (self.tmp / "hidden" / "topic.json").write_text(json.dumps(record), encoding="utf-8")
                if where == "marker":
                    (self.material / ".profe-nakama").write_text(json.dumps({"id": bad, "title": "Tema"}),
                                                                 encoding="utf-8")
                dest = self.material / "practicas" / f"{where}-{type(bad).__name__}-{draft.name}"
                r = self.deliver(draft, dest)
                self.assertEqual(r.returncode, 0, f"{where} {bad!r}: {r.stdout}{r.stderr}")
                self.assertIsNone(stamp.read(dest)["tema"])
                self.assertEqual(ownership.read_record(dest), set(ownership.units(draft)))

    def test_a_delivery_outside_the_jobs_material_gets_no_id(self):
        draft = self.practice()
        self.job()
        dest = self.tmp / "suelto" / draft.name
        r = self.deliver(draft, dest)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIsNone(stamp.read(dest)["tema"])
        self.assertTrue(stamp.read(dest)["version"])
        self.assertEqual(ownership.read_record(dest), set(ownership.units(draft)))

    def test_a_foreign_id_the_draft_carries_is_dropped_where_no_id_is_found(self):
        for where in ("outside", "bad id"):
            draft = self.practice()
            stamp.write(draft, {stamp.KEYS["tema"]: "otro"})
            if where == "outside":
                dest = self.tmp / "suelto" / draft.name
            else:
                (self.material / ".profe-nakama").write_text(json.dumps({"id": 123, "title": "Tema"}), encoding="utf-8")
                dest = self.material / "practicas" / draft.name
            r = self.deliver(draft, dest)
            self.assertEqual(r.returncode, 0, f"{where}: {r.stdout}{r.stderr}")
            self.assertIsNone(stamp.read(dest)["tema"], where)
            self.assertTrue(stamp.read(dest)["version"])
            self.assertEqual(ownership.read_record(dest), set(ownership.units(draft)))
            self.assertEqual(stamp.read(draft)["tema"], "otro")   # the draft's bytes stay as built

    def test_the_folders_nakama_wins_over_the_jobs_record(self):
        draft = self.practice()
        self.job(nakama=True)
        (self.material / ".profe-nakama").write_text(json.dumps({"id": "carpeta", "title": "Tema"}), encoding="utf-8")
        dest = self.material / "practicas" / draft.name
        self.assertEqual(self.deliver(draft, dest).returncode, 0)
        self.assertEqual(stamp.read(dest)["tema"], "carpeta")

    def test_a_fix_of_a_document_from_another_material_takes_this_materials_id(self):
        draft = self.practice()
        dest = self.material / "practicas" / draft.name
        self.assertEqual(self.deliver(draft, dest).returncode, 0)
        stamp.write(dest, {stamp.KEYS["tema"]: "otro", stamp.KEYS["version"]: "0.9.0"})
        fix = self.drafts / "arreglo.docx"
        shutil.copy2(dest, fix)
        r = self.deliver(fix, dest, "--replace")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        after = stamp.read(dest)
        self.assertEqual((after["tema"], after["version"]), ("t1", "0.9.0"))
        self.assertEqual(ownership.read_record(dest), set(ownership.units(fix)))

    def test_an_unstamped_document_gets_no_id(self):
        import deliver
        draft = self.drafts / "suelto.docx"
        doc = Document()
        doc.add_paragraph("Un documento del docente.")
        doc.save(str(draft))
        dest = self.material / "practicas" / "suelto.docx"
        ok, _ = deliver.deliver(draft, dest, "practica", skip_gate=True)
        self.assertTrue(ok)
        self.assertEqual(stamp.read(dest), {"version": None, "documento": None, "tema": None, "ia": None})

    def test_a_copy_of_a_delivered_document_is_still_a_good_change_on_top(self):
        import deliver
        draft = self.practice()
        dest = self.material / "practicas" / draft.name
        self.assertEqual(self.deliver(draft, dest).returncode, 0)
        copy = self.drafts / "copia.docx"
        on_top = self.drafts / "encima.docx"
        shutil.copy2(dest, copy)
        shutil.copy2(dest, on_top)
        self.assertEqual(stamp.read(copy)["tema"], "t1")
        self.assertEqual(deliver._on_top_source(copy, on_top), on_top)

    def test_a_restored_approved_copy_keeps_its_id(self):
        import approved
        draft = self.practice()
        dest = self.material / "practicas" / draft.name
        self.assertEqual(self.deliver(draft, dest).returncode, 0)
        topic_folder = self.tmp / "hidden"
        approved.save(topic_folder, self.material, dest)
        dest.unlink()
        self.assertEqual(run("approved.py", "check", "--restore", topic_folder, self.material).returncode, 1)
        self.assertEqual(stamp.read(dest)["tema"], "t1")


if __name__ == "__main__":
    unittest.main()
