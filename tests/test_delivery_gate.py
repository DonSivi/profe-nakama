"""Tests for the delivery gate (creator, 2026-11-02; notes L487-494): scripts/deliver.py copies a draft to the teacher's
folder only when every check passes and prints «APROBADO»; otherwise «NO APROBADO» with only the failures, and the
draft stays where it is. Generators never write into a material folder.

Run: PYTHONPATH=<python components> python3 -m unittest discover -s tests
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
        self.assertEqual(dest.read_bytes(), draft.read_bytes())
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


if __name__ == "__main__":
    unittest.main()
