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


if __name__ == "__main__":
    unittest.main()
