"""Tests for scripts/sello.py: the plugin version stamped in every generated DOCX/PPTX (spec S6).

Run: PYTHONPATH=<python components> python3 -m unittest discover -s tests
"""
import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLUGIN = ROOT / "plugins" / "profe-nakama"
SCRIPTS = PLUGIN / "scripts"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from docx import Document  # noqa: E402
from pptx import Presentation  # noqa: E402

import sello  # noqa: E402

VERSION = json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text())["version"]


def new_docx():
    path = Path(tempfile.mkdtemp()) / "doc.docx"
    doc = Document(); doc.add_paragraph("Hola"); doc.save(path)
    return path


def new_pptx():
    path = Path(tempfile.mkdtemp()) / "deck.pptx"
    Presentation().save(path)
    return path


class Stamp(unittest.TestCase):
    def test_docx_records_plugin_version_and_document_type(self):
        path = new_docx()
        sello.sellar(path, "practica")
        self.assertEqual(sello.leer(path), {"version": VERSION, "documento": "practica"})

    def test_pptx_records_plugin_version_and_document_type(self):
        path = new_pptx()
        sello.sellar(path, "presentacion")
        self.assertEqual(sello.leer(path), {"version": VERSION, "documento": "presentacion"})

    def test_unstamped_file_reads_as_unknown(self):
        self.assertEqual(sello.leer(new_docx()), {"version": None, "documento": None})

    def test_restamping_updates_without_duplicating(self):
        path = new_docx()
        sello.sellar(path, "practica")
        sello.sellar(path, "examen")
        self.assertEqual(sello.leer(path)["documento"], "examen")
        xml = zipfile.ZipFile(path).read("docProps/custom.xml").decode()
        self.assertEqual(xml.count('name="profe-nakama-version"'), 1)

    def test_stamped_files_still_open(self):
        d, p = new_docx(), new_pptx()
        sello.sellar(d, "practica"); sello.sellar(p, "presentacion")
        self.assertEqual(Document(str(d)).paragraphs[0].text, "Hola")
        Presentation(str(p))

    def test_other_parts_are_untouched(self):
        path = new_docx()
        before = {n: zipfile.ZipFile(path).read(n) for n in zipfile.ZipFile(path).namelist()}
        sello.sellar(path, "practica")
        after = zipfile.ZipFile(path)
        changed = [n for n, data in before.items()
                   if n not in ("[Content_Types].xml", "_rels/.rels") and after.read(n) != data]
        self.assertEqual(changed, [])

    def test_command_line(self):
        path = new_docx()
        run = lambda *a: subprocess.run([sys.executable, str(SCRIPTS / "sello.py"), *a], capture_output=True, text=True)
        self.assertEqual(run(str(path), "antologia").returncode, 0)
        result = run("--leer", str(path))
        self.assertIn(f"versión {VERSION}", result.stdout)
        self.assertIn("antologia", result.stdout)


class GeneratorsStamp(unittest.TestCase):
    def test_exam_generator_stamps_its_output(self):
        from test_examen_docx import BASE, SELECCION, build
        result, out = build(dict(BASE, total=1, partes=[SELECCION]))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(sello.leer(out), {"version": VERSION, "documento": "examen"})


if __name__ == "__main__":
    unittest.main()
