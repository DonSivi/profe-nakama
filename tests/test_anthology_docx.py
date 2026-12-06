"""Tests for scripts/anthology_docx.py: the Antología builder, independent of any particular job.

Run: PROFE_NAKAMA_NO_REPORTS=1 <the plugin's Python> -m unittest discover -s tests
"""
import html
import json
import re
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "plugins" / "profe-nakama" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import stamp  # noqa: E402

UNIT = "Redes de prueba"
from docx.oxml.ns import qn  # noqa: E402

SOURCE = f"""# {UNIT}

# Conceptos de red

Una red conecta equipos para compartir información y recursos.

## Equipos y enlaces

Los equipos se comunican por enlaces con cable o inalámbricos.

### Preguntas del tema 1

1. ¿Qué conecta una red?
   **Respuesta:** Equipos.

# Topologías

Una topología describe cómo se disponen los equipos de una red.

## Fuentes

Programa de estudio del MEP.
"""

SPEC = {"unidad": UNIT, "colegio": "Colegio Técnico Profesional de Puriscal", "docente": "Nombre del docente",
        "portada_subtitulo": "Subárea de prueba\nDécimo año",
        "resultados": [{"numero": 1, "texto": "Describir las redes.", "temas": [1]},
                       {"numero": 2, "texto": "Comparar topologías.", "temas": [2]}]}


def paragraphs(path):
    xml = zipfile.ZipFile(path).read("word/document.xml").decode()
    texts = ("".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", p)) for p in re.findall(r"<w:p[ >].*?</w:p>", xml, re.S))
    return [html.unescape(t) for t in texts if t.strip()]


def build(spec=SPEC, out=None, extra=()):
    folder = Path(tempfile.mkdtemp())
    (folder / "book.md").write_text(SOURCE, encoding="utf-8")
    (folder / "anthology.json").write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
    out = out or folder / f"Antología {UNIT}.docx"
    result = subprocess.run([sys.executable, str(SCRIPTS / "anthology_docx.py"), str(folder / "book.md"),
                             str(folder / "anthology.json"), str(out), *extra], capture_output=True, text=True)
    return result, out


class Builder(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result, cls.out = build()
        cls.text = paragraphs(cls.out) if cls.result.returncode == 0 else []

    def test_builds(self):
        self.assertEqual(self.result.returncode, 0, self.result.stderr)

    def test_the_outcome_statement_never_splits_across_pages(self):
        # Beta 2026-11-02: the delivery gate rejected every Antología because the statement kept with the next
        # paragraph without keeping its own lines together.
        from docx import Document
        para = next(p for p in Document(str(self.out)).paragraphs if p.text == "Describir las redes.")
        self.assertTrue(para.paragraph_format.keep_with_next)
        self.assertTrue(para.paragraph_format.keep_together)

    def test_the_page_check_passes_an_antologia_built_one_outcome_at_a_time(self):
        # The table of contents holds only the outcomes written so far: a short page there is not a gap.
        import check_pages
        _, problems = check_pages.check(self.out, "antologia")
        self.assertEqual([p for p in problems if "partido" in p or "de contenido" in p], [])

    def test_cover_has_unit_subtitle_and_teacher(self):
        self.assertEqual(self.text[0], UNIT)
        self.assertIn("Subárea de prueba", self.text[1])
        self.assertIn("Docente: Nombre del docente", self.text[1])

    def test_a_blank_line_separates_the_subtitle_from_the_teacher(self):
        from docx import Document
        cover = Document(self.out).paragraphs[1]
        self.assertEqual(cover.text.split("\n"), ["Subárea de prueba", "", "Docente: Nombre del docente"])

    def test_the_year_goes_alone_centred_at_the_foot_of_the_cover(self):
        from docx import Document
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        year = next(p for p in Document(self.out).paragraphs if p.text == "Décimo año")
        self.assertEqual(year.alignment, WD_ALIGN_PARAGRAPH.CENTER)
        frame = year._p.pPr.find(qn("w:framePr"))
        self.assertEqual((frame.get(qn("w:vAnchor")), frame.get(qn("w:yAlign"))), ("margin", "bottom"))
        self.assertLess(self.text.index("Décimo año"), self.text.index("Contenido"))

    def test_outcomes_and_numbered_themes(self):
        for expected in ("Resultado de aprendizaje 1", "Describir las redes.", "1. Conceptos de red",
                         "Resultado de aprendizaje 2", "2. Topologías"):
            self.assertIn(expected, self.text)

    def test_questions_never_in_the_antologia(self):
        self.assertFalse(any("¿Qué conecta una red?" in t for t in self.text))

    def test_stamped_as_antologia(self):
        self.assertEqual(stamp.read(self.out)["documento"], "antologia")

    def test_refuses_to_overwrite_a_delivered_file(self):
        result, _ = build(out=self.out)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("ya existe", result.stdout + result.stderr)

    def test_missing_spec_value_is_reported(self):
        spec = {k: v for k, v in SPEC.items() if k != "docente"}
        result, _ = build(spec)
        self.assertIn("docente", result.stdout + result.stderr)

    def test_theme_without_outcome_is_reported(self):
        spec = dict(SPEC, resultados=[SPEC["resultados"][0]])
        result, _ = build(spec)
        self.assertIn("El tema 2", result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
