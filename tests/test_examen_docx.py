"""Tests for scripts/examen_docx.py: performance exam («examen de ejecución») and the written default.

Run: PYTHONPATH=<python-docx deps> python3 -m unittest discover -s tests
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


def paragraphs(path):
    xml = zipfile.ZipFile(path).read("word/document.xml").decode()
    texts = ("".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", p)) for p in re.findall(r"<w:p[ >].*?</w:p>", xml, re.S))
    return [html.unescape(t) for t in texts if t.strip()]


BASE = {
    "colegio": "Colegio Técnico Profesional de Pavas", "especialidad": "Informática", "subarea": "Bases de datos",
    "docente": "Nombre del docente", "nivel": "Undécimo", "unidad": "Bases de datos", "paginas": 3,
}

SELECCION = {
    "tipo": "seleccion", "instrumento": "Selección de respuesta", "instruccion": "Marque con una X la opción correcta.",
    "items": [{"ra": 1, "pregunta": "¿Qué es una tabla?", "opciones": ["Un conjunto de filas", "Un archivo", "Un dato"],
               "correcta": 0}],
}

EJECUCION = {
    "tipo": "ejecucion", "instrumento": "Ejecución en SQLite Studio", "ra": 2,
    "instruccion": "Abra el archivo indicado en SQLite Studio y realice las tareas.",
    "contexto": "Una ferretería guarda sus productos en una base de datos.",
    "archivos": ["ferreteria.db"],
    "tareas": ["Liste los productos con precio mayor a 5000.", "Agregue la columna «proveedor» a la tabla productos."],
    "entrega": "Guarde el archivo como «Apellido Nombre.db» en la carpeta compartida del laboratorio.",
    "rubrica": [
        {"aspecto": "Consulta", "rubrica": ["Devuelve los 4 productos esperados", "Devuelve de 1 a 3", "No devuelve ninguno"]},
        {"aspecto": "Columna", "rubrica": ["Columna creada con el nombre pedido", "Columna creada con otro nombre", "No la crea"]},
    ],
    "respuesta": "SELECT * FROM productos WHERE precio > 5000; ALTER TABLE productos ADD COLUMN proveedor TEXT;",
}


def build(spec):
    out = Path(tempfile.mkdtemp()) / "examen.docx"
    spec_path = out.with_suffix(".json")
    spec_path.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run([sys.executable, str(SCRIPTS / "examen_docx.py"), str(spec_path), str(out)],
                            capture_output=True, text=True)
    return result, out


class PerformanceExam(unittest.TestCase):
    def setUp(self):
        self.spec = dict(BASE, modalidad="ejecucion", total=7, partes=[SELECCION, EJECUCION])
        self.result, self.out = build(self.spec)

    def test_builds(self):
        self.assertEqual(self.result.returncode, 0, self.result.stderr)

    def test_general_instructions_are_not_for_pen_and_paper(self):
        text = "\n".join(paragraphs(self.out))
        self.assertNotIn("lapicero", text)
        self.assertNotIn("corrector", text)
        self.assertIn("Entregue cada archivo con el nombre y en el lugar que indica cada parte.", text)

    def test_part_points_are_three_per_rubric_row(self):
        self.assertIn("II Parte. Ejecución en SQLite Studio (6pts)", paragraphs(self.out))

    def test_part_shows_files_tasks_delivery_and_rubric(self):
        text = paragraphs(self.out)
        self.assertIn("Archivos que recibe: ferreteria.db", text)
        self.assertIn("1. Liste los productos con precio mayor a 5000.", text)
        self.assertIn("2. Agregue la columna «proveedor» a la tabla productos.", text)
        self.assertIn("Entrega: Guarde el archivo como «Apellido Nombre.db» en la carpeta compartida del laboratorio.", text)
        self.assertIn("Devuelve los 4 productos esperados", text)

    def test_distribution_and_answer_key(self):
        text = paragraphs(self.out)
        self.assertIn("RA 2 (6 pts)", text)
        self.assertIn(EJECUCION["respuesta"], text)

    def test_spec_instructions_override_the_defaults(self):
        spec = dict(self.spec, instrucciones_generales=["Trabaje en la computadora asignada."])
        result, out = build(spec)
        self.assertEqual(result.returncode, 0, result.stderr)
        text = paragraphs(out)
        self.assertIn("1- Trabaje en la computadora asignada.", text)
        self.assertIn("2- El examen consta de dos partes: selección de respuesta y ejecución en SQLite Studio.", text)


class WrittenExamUnchanged(unittest.TestCase):
    def test_written_default_keeps_pen_and_paper_instructions(self):
        result, out = build(dict(BASE, total=1, partes=[SELECCION]))
        self.assertEqual(result.returncode, 0, result.stderr)
        text = paragraphs(out)
        self.assertIn("3- Utilizar lapicero de tinta negra o azul.", text)
        self.assertIn("5- En caso de utilizar corrector, tachones o lápiz pierde el derecho a reclamos.", text)


if __name__ == "__main__":
    unittest.main()
