"""Tests for scripts/exam_docx.py: performance exam («examen de ejecución») and the written default.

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

from docx import Document  # noqa: E402
from docx.enum.text import WD_ALIGN_PARAGRAPH  # noqa: E402
from docx.oxml.ns import qn  # noqa: E402


def paragraphs(path):
    xml = zipfile.ZipFile(path).read("word/document.xml").decode()
    texts = ("".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", p)) for p in re.findall(r"<w:p[ >].*?</w:p>", xml, re.S))
    return [html.unescape(t) for t in texts if t.strip()]


# What the class presentation shows: every question of these tests names its one slide (creator, 2026-12-09: «el único
# recurso valido es la presentación»).
CLASS_TEXT = ("Una tabla es un conjunto de filas. Un archivo guarda cada dato. Un cable une los equipos. La selección "
              "de respuesta.")


def class_deck(folder=None):
    """An approved deck with one slide that shows CLASS_TEXT."""
    from pptx import Presentation
    from pptx.util import Inches
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    slide.shapes.add_textbox(Inches(1), Inches(1), Inches(8), Inches(2)).text_frame.text = CLASS_TEXT
    path = Path(folder or tempfile.mkdtemp()) / "Presentación.pptx"
    prs.save(path)
    return path


CLASS_DECK = str(class_deck())
BASE = {
    "colegio": "Colegio Técnico Profesional de Pavas", "especialidad": "Informática", "subarea": "Bases de datos",
    "docente": "Nombre del docente", "nivel": "Undécimo", "unidad": "Bases de datos", "paginas": 3,
    "material_aprobado": [CLASS_DECK],
}

SELECCION = {
    "tipo": "seleccion", "instrumento": "Selección de respuesta", "instruccion": "Marque con una X la opción correcta.",
    "items": [{"ra": 1, "mide": "definición de tabla", "pregunta": "¿Qué es una tabla?", "opciones": ["Un conjunto de filas", "Un archivo", "Un dato"],
               "correcta": 0,
               # the class slide, named with its file: other tests add decks of their own to the material
               "diapositivas": [{"archivo": CLASS_DECK, "diapositiva": 1}] * 3}],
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
    result = subprocess.run([sys.executable, str(SCRIPTS / "exam_docx.py"), str(spec_path), str(out)],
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

    def test_the_program_always_writes_the_general_instructions(self):
        # Creator, 2026-12-01: «la IA NO PODRÁ ESCRIBIR indicaciones [...] Igual aplica para los otros documentos,
        # proyecto, examen»: a spec's «instrucciones_generales» never replaces the program's list
        spec = dict(self.spec, instrucciones_generales=["Trabaje en la computadora asignada."])
        result, out = build(spec)
        self.assertEqual(result.returncode, 0, result.stderr)
        text = paragraphs(out)
        self.assertNotIn("Trabaje en la computadora asignada.", text)
        self.assertIn("1- Lea cuidadosamente las instrucciones de cada parte antes de iniciar.", text)
        self.assertTrue(any(t.endswith("- El examen consta de dos partes: selección de respuesta y ejecución en SQLite "
                                       "Studio.") for t in text))


class WrittenExamUnchanged(unittest.TestCase):
    def test_written_default_keeps_pen_and_paper_instructions(self):
        result, out = build(dict(BASE, total=1, partes=[SELECCION]))
        self.assertEqual(result.returncode, 0, result.stderr)
        text = paragraphs(out)
        self.assertIn("3- Utilizar lapicero de tinta negra o azul.", text)
        self.assertIn("5- En caso de utilizar corrector, tachones o lápiz pierde el derecho a reclamos.", text)


class ExamPercentage(unittest.TestCase):
    """Z5 (creator, note 87): the teacher says what percentage of the grade the exam is worth."""

    def test_the_percentage_the_teacher_chose_is_printed(self):
        result, out = build(dict(BASE, total=1, porcentaje=30, partes=[SELECCION]))
        self.assertEqual(result.returncode, 0, result.stderr)
        text = paragraphs(out)
        self.assertIn("Valor porcentual: 30%", text)
        self.assertNotIn("Valor porcentual: 25%", text)

    def test_a_spec_from_an_older_version_keeps_its_25_percent(self):
        result, out = build(dict(BASE, total=1, partes=[SELECCION]))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Valor porcentual: 25%", paragraphs(out))


def drawn(img):
    """A picture with shapes on it: a blank one cannot be compared with the class pictures (creator, 2026-11-21)."""
    from PIL import ImageDraw
    d = ImageDraw.Draw(img)
    w, h = img.size
    d.rectangle((w // 10, h // 10, w // 2, h // 2), fill=(60, 60, 60))
    d.ellipse((w // 2, h // 2, w - w // 10, h - h // 10), outline=(0, 0, 0), width=max(4, w // 60))
    return img


def seen_in_class(image):
    """The approved deck whose slide 1 shows the picture as content (picture 2): an exam takes its picture from there
    (creator, 2026-11-24); the class deck the other questions name goes too."""
    from test_exam_short_answer import deck_with
    return [str(deck_with(tempfile.mkdtemp(), image)), CLASS_DECK]


def from_deck(material):
    return {"archivo": material[0], "diapositiva": 1, "imagen": 2}


class IdentificationPart(unittest.TestCase):
    def test_the_figure_has_air_below_the_instructions(self):
        from PIL import Image
        import check_pages
        image = Path(tempfile.mkdtemp()) / "figura.png"
        drawn(Image.new("RGB", (600, 300), "white")).save(image)
        part = {"tipo": "identificacion", "instrumento": "Identificación", "ra": 1, "ancho": 4.0,
                "marcas": [[0.3, 0.4], [0.7, 0.6]],
                "instruccion": "La figura muestra las partes del proceso. Escriba el nombre de cada una.",
                "respuestas": ["Preparación", "Incubación"]}
        material = seen_in_class(image)
        part["fuente"] = from_deck(material)
        result, out = build(dict(BASE, total=3, partes=[SELECCION, part], material_aprobado=material))
        self.assertEqual(result.returncode, 0, result.stderr)
        _, problems = check_pages.check(out)
        self.assertFalse([p for p in problems if "pegado" in p], problems)


    def figure(self, size, ancho=4.0):
        from PIL import Image
        image = Path(tempfile.mkdtemp()) / "figura.png"
        drawn(Image.new("RGB", size, "white")).save(image)
        part = {"tipo": "identificacion", "instrumento": "Identificación", "ra": 1, "ancho": ancho,
                "marcas": [[0.3, 0.4], [0.7, 0.6]],
                "instruccion": "La figura muestra las partes del proceso. Escriba el nombre de cada una.",
                "respuestas": ["Preparación", "Incubación"]}
        material = seen_in_class(image)
        part["fuente"] = from_deck(material)
        result, out = build(dict(BASE, total=3, partes=[SELECCION, part], material_aprobado=material))
        self.assertEqual(result.returncode, 0, result.stderr)
        doc = Document(str(out))
        sec = doc.sections[0]
        text_width = (sec.page_width - sec.left_margin - sec.right_margin) / 914400
        pictures = [p for p in doc.paragraphs if p._p.find(".//" + qn("w:drawing")) is not None]
        extent = pictures[0]._p.find(".//" + qn("wp:extent"))
        return pictures[0], int(extent.get("cx")) / 914400, int(extent.get("cy")) / 914400, text_width, sec

    def test_the_figure_is_centred_and_as_wide_as_the_text(self):
        # Beta 2026-11-03: «la figura no está ocupando el 100% del ancho, ni está centrada si no lo ocupase … casi no
        # se lee esa letra de la figura, y tiene margen para crecer»
        paragraph, width, _, text_width, _ = self.figure((600, 150))
        self.assertEqual(paragraph.alignment, WD_ALIGN_PARAGRAPH.CENTER)
        self.assertAlmostEqual(width, text_width, places=2)

    def test_a_tall_figure_shrinks_only_to_fit_a_page_and_never_under_its_width(self):
        _, width, height, text_width, sec = self.figure((600, 900))
        text_height = (sec.page_height - sec.top_margin - sec.bottom_margin) / 914400
        self.assertGreaterEqual(width, 4.0 - 0.01)
        self.assertLess(width, text_width)
        self.assertLess(height, text_height - 1.5)   # the instructions and the table fit on the same page
        _, width, _, _, _ = self.figure((300, 3000), ancho=2.0)
        self.assertAlmostEqual(width, 2.0, places=2)   # never under the width zoro gave it

if __name__ == "__main__":
    unittest.main()
