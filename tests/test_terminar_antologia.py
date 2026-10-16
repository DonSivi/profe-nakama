"""Tests for the Antología finishing steps (scripts/terminar_antologia.py), run by antologia_docx.py after building.

Run: PYTHONPATH=<python components> python3 -m unittest discover -s tests
"""
import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_antologia_docx import SCRIPTS, SPEC, UNIT  # noqa: E402

from docx import Document  # noqa: E402
from docx.oxml.ns import qn  # noqa: E402

LONG = "Este párrafo desarrolla el tema con suficiente detalle para ocupar varias líneas de la página. " * 3

SOURCE = f"""# {UNIT}

# Conceptos de red

{LONG}

## Equipos y enlaces

{LONG}

Los enlaces más comunes se comparan en la siguiente tabla:

| Enlace | Medio |
| --- | --- |
| Cable | Cobre |

# Topologías

{LONG}

## Glosario

**Nodo:** equipo de la red.

## Fuentes

Ministerio de Educación Pública. Programa de estudio. https://www.mep.go.cr/programas
"""


def build(extra=()):
    folder = Path(tempfile.mkdtemp())
    (folder / "libro.md").write_text(SOURCE, encoding="utf-8")
    (folder / "antologia.json").write_text(json.dumps(SPEC, ensure_ascii=False), encoding="utf-8")
    out = folder / "Antología.docx"
    result = subprocess.run([sys.executable, str(SCRIPTS / "antologia_docx.py"), str(folder / "libro.md"),
                             str(folder / "antologia.json"), str(out), *extra], capture_output=True, text=True)
    return result, out


class Finishing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result, cls.out = build()
        cls.doc = Document(str(cls.out)) if cls.result.returncode == 0 else None

    def test_builds_and_reports(self):
        self.assertEqual(self.result.returncode, 0, self.result.stderr)

    def test_themes_do_not_force_a_page_break(self):
        for p in self.doc.paragraphs:
            if p.style.name == "Heading 2":
                self.assertFalse(p.paragraph_format.page_break_before, p.text)

    def test_second_outcome_continues_when_the_page_has_room(self):
        ra2 = next(p for p in self.doc.paragraphs if p.text == "Resultado de aprendizaje 2")
        self.assertFalse(ra2.paragraph_format.page_break_before)

    def test_no_glossary_anywhere(self):
        xml = zipfile.ZipFile(self.out).read("word/document.xml").decode()
        self.assertNotIn("Glosario", xml)
        self.assertNotIn("equipo de la red", xml)

    def test_sources_start_a_page_and_show_links_not_urls(self):
        fuentes = next(p for p in self.doc.paragraphs if p.text == "Fuentes")
        self.assertTrue(fuentes.paragraph_format.page_break_before)
        xml = zipfile.ZipFile(self.out).read("word/document.xml").decode()
        self.assertIn("Ir a la fuente", xml)
        self.assertNotIn(">https://www.mep.go.cr", xml)
        rels = zipfile.ZipFile(self.out).read("word/_rels/document.xml.rels").decode()
        self.assertIn("https://www.mep.go.cr/programas", rels)

    def test_lead_in_travels_with_its_table(self):
        lead = next(p for p in self.doc.paragraphs if p.text.endswith("en la siguiente tabla:"))
        self.assertTrue(lead.paragraph_format.keep_with_next)

    def test_toc_has_page_numbers(self):
        xml = zipfile.ZipFile(self.out).read("word/document.xml").decode()
        sdt = xml[xml.index("<w:sdt>"):xml.index("</w:sdt>")]
        self.assertNotIn("Glosario", sdt)
        entries = [p for p in self.doc.element.body.iter(qn("w:p")) if p.getparent().tag == qn("w:sdtContent")]
        numbered = [p for p in entries if "".join(t.text or "" for t in p.iter(qn("w:t"))).rstrip()[-1:].isdigit()]
        self.assertGreaterEqual(len(numbered), 4)

    def test_without_finishing_flag_keeps_the_base(self):
        result, out = build(("--sin-terminar",))
        self.assertEqual(result.returncode, 0, result.stderr)
        ra2 = next(p for p in Document(str(out)).paragraphs if p.text == "Resultado de aprendizaje 2")
        self.assertTrue(ra2.paragraph_format.page_break_before)   # the base breaks every outcome; finishing decides


if __name__ == "__main__":
    unittest.main()
