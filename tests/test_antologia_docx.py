"""Tests for scripts/antologia_docx.py: the Antología builder, independent of any particular job.

Run: PYTHONPATH=<python components> python3 -m unittest discover -s tests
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

import sello  # noqa: E402

UNIT = "Redes de prueba"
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
    (folder / "libro.md").write_text(SOURCE, encoding="utf-8")
    (folder / "antologia.json").write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
    out = out or folder / f"Antología {UNIT}.docx"
    result = subprocess.run([sys.executable, str(SCRIPTS / "antologia_docx.py"), str(folder / "libro.md"),
                             str(folder / "antologia.json"), str(out), *extra], capture_output=True, text=True)
    return result, out


class Builder(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result, cls.out = build()
        cls.text = paragraphs(cls.out) if cls.result.returncode == 0 else []

    def test_builds(self):
        self.assertEqual(self.result.returncode, 0, self.result.stderr)

    def test_cover_has_unit_subtitle_and_teacher(self):
        self.assertEqual(self.text[0], UNIT)
        self.assertIn("Subárea de prueba", self.text[1])
        self.assertIn("Docente: Nombre del docente", self.text[1])

    def test_outcomes_and_numbered_themes(self):
        for expected in ("Resultado de aprendizaje 1", "Describir las redes.", "1. Conceptos de red",
                         "Resultado de aprendizaje 2", "2. Topologías"):
            self.assertIn(expected, self.text)

    def test_questions_never_in_the_antologia(self):
        self.assertFalse(any("¿Qué conecta una red?" in t for t in self.text))

    def test_stamped_as_antologia(self):
        self.assertEqual(sello.leer(self.out)["documento"], "antologia")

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
