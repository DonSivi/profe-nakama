"""Tests for scripts/stamp.py: the plugin version stamped in every generated DOCX/PPTX (spec S6).

Run: PROFE_NAKAMA_NO_REPORTS=1 <the plugin's Python> -m unittest discover -s tests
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

import stamp  # noqa: E402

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
        stamp.apply(path, "practica")
        self.assertEqual(stamp.read(path), {"version": VERSION, "documento": "practica", "tema": None, "ia": "claude"})

    def test_pptx_records_plugin_version_and_document_type(self):
        path = new_pptx()
        stamp.apply(path, "presentacion")
        self.assertEqual(stamp.read(path), {"version": VERSION, "documento": "presentacion", "tema": None, "ia": "claude"})

    def test_unstamped_file_reads_as_unknown(self):
        self.assertEqual(stamp.read(new_docx()), {"version": None, "documento": None, "tema": None, "ia": None})

    def test_restamping_updates_without_duplicating(self):
        path = new_docx()
        stamp.apply(path, "practica")
        stamp.apply(path, "examen")
        self.assertEqual(stamp.read(path)["documento"], "examen")
        xml = zipfile.ZipFile(path).read("docProps/custom.xml").decode()
        self.assertEqual(xml.count('name="profe-nakama-version"'), 1)

    def test_stamped_files_still_open(self):
        d, p = new_docx(), new_pptx()
        stamp.apply(d, "practica"); stamp.apply(p, "presentacion")
        self.assertEqual(Document(str(d)).paragraphs[0].text, "Hola")
        Presentation(str(p))

    def test_other_parts_are_untouched(self):
        path = new_docx()
        before = {n: zipfile.ZipFile(path).read(n) for n in zipfile.ZipFile(path).namelist()}
        stamp.apply(path, "practica")
        after = zipfile.ZipFile(path)
        changed = [n for n, data in before.items()
                   if n not in ("[Content_Types].xml", "_rels/.rels") and after.read(n) != data]
        self.assertEqual(changed, [])

    def test_command_line(self):
        path = new_docx()
        run = lambda *a: subprocess.run([sys.executable, str(SCRIPTS / "stamp.py"), *a], capture_output=True, text=True)
        self.assertEqual(run(str(path), "antologia").returncode, 0)
        result = run("--read", str(path))
        self.assertIn(f"versión {VERSION}", result.stdout)
        self.assertIn("antologia", result.stdout)


class GeneratorsStamp(unittest.TestCase):
    def test_exam_generator_stamps_its_output(self):
        from test_exam_docx import BASE, SELECCION, build
        result, out = build(dict(BASE, total=1, partes=[SELECCION]))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(stamp.read(out), {"version": VERSION, "documento": "examen", "tema": None, "ia": "claude"})


if __name__ == "__main__":
    unittest.main()
