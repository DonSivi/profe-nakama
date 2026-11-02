"""Tests for the practice checks that refuse the build in scripts/practice_docx.py (brook, practice.md; creator,
2026-11-01): nothing asks to draw, a case has at least 4 lines, a written question has at least 2 answer lines or a
declared space to build, and the last answer line leaves air before the next question. The same drawing check
refuses projects and exams.

Run: PYTHONPATH=<python components> python3 -m unittest discover -s tests
"""
import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "plugins" / "profe-nakama" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from docx import Document  # noqa: E402

import practice_docx as p  # noqa: E402

LONG_CASE = ("Una soda vende almuerzos a trabajadores de oficinas cercanas. La dueña anota cada pedido en un cuaderno "
             "y al final del día suma a mano lo vendido. Muchas veces los números no coinciden con el dinero de la "
             "caja y no sabe qué platos se venden más. Quiere saber qué datos conviene anotar, cómo ordenarlos y qué "
             "información le daría una hoja de cálculo para decidir qué cocinar cada semana sin desperdiciar comida.")

RUBRIC = ["Escribe correctamente los 3 datos", "Escribe correctamente de 1 a 2 datos",
          "No escribe ningún dato o todos son erróneos"]

SPEC = {
    "colegio": "Colegio Técnico Profesional de Pavas", "docente": "Nombre del docente", "numero": 1, "ra": 1,
    "unidad": "Ofimática", "titulo": "La soda", "instrucciones": ["Trabaje de forma individual."],
    "partes": [{"titulo": "Parte 1 – Los datos de la soda", "caso": LONG_CASE, "items": [
        {"id": "1.1.", "pregunta": "Escriba tres datos que la dueña debería anotar.", "lineas": 3,
         "aspecto": "Datos", "rubrica": RUBRIC, "respuesta": "Plato, cantidad y precio."},
        {"id": "1.2.", "pregunta": "Explique por qué conviene ordenarlos en una tabla.", "lineas": 2,
         "aspecto": "Orden", "rubrica": RUBRIC, "respuesta": "Para sumar y comparar."}]}],
}


def spec_with(**item):
    s = copy.deepcopy(SPEC)
    s["partes"][0]["items"][0].update(item)
    return s


def problems(spec):
    return [why for _where, why in p.check_practice(spec)]


class Drawing(unittest.TestCase):
    def test_a_practice_without_drawing_passes(self):
        self.assertEqual(problems(SPEC), [])

    def test_asking_to_draw_is_refused(self):
        for text in ("Dibuje el plano de la soda.", "Dibujen una historieta.", "Haga un boceto del local.",
                     "Complete las viñetas en blanco.", "Use un dibujo para explicarlo.", "Debe dibujar la red."):
            with self.subTest(text=text):
                self.assertIn("pide dibujar", " ".join(problems(spec_with(pregunta=text))))

    def test_labelling_a_given_diagram_is_allowed(self):
        self.assertEqual(problems(spec_with(pregunta="Rotule cada parte del dibujo dado.")), [])

    def test_the_same_check_runs_on_any_spec(self):
        self.assertEqual(p.drawing_requests({"partes": [{"instruccion": "Dibuje el diagrama."}]}),
                         [("partes > 1 > instruccion", "Dibuje el diagrama.")])
        self.assertEqual(p.drawing_requests({"partes": [{"instruccion": "Responda."}]}), [])


class CaseLength(unittest.TestCase):
    def test_a_case_of_four_lines_passes(self):
        self.assertGreaterEqual(p.case_lines(LONG_CASE), 4)
        self.assertEqual(problems(SPEC), [])

    def test_a_short_case_is_refused(self):
        s = copy.deepcopy(SPEC)
        s["partes"][0]["caso"] = "Una tapicería forra sillones. Cada semana le sobran retazos de tela."
        self.assertIn("el caso ocupa", " ".join(problems(s)))


class AnswerLines(unittest.TestCase):
    def test_one_line_is_refused(self):
        self.assertIn("menos de 2 líneas", " ".join(problems(spec_with(lineas=1))))

    def test_no_lines_without_a_space_to_build_is_refused(self):
        self.assertIn("menos de 2 líneas", " ".join(problems(spec_with(lineas=0))))

    def test_a_declared_space_to_build_passes(self):
        self.assertEqual(problems(spec_with(lineas=0, construir=2.5)), [])

    def test_tables_and_options_need_no_lines(self):
        table = {"encabezados": ["Dato", "Uso"], "filas": [["Plato", ""]], "anchos": [3, 3.9]}
        self.assertEqual(problems(spec_with(lineas=0, tabla=table)), [])


class Build(unittest.TestCase):
    def run_build(self, spec):
        tmp = Path(tempfile.mkdtemp())
        (tmp / "spec.json").write_text(json.dumps(spec), encoding="utf-8")
        out = tmp / "out.docx"
        r = subprocess.run([sys.executable, str(SCRIPTS / "practice_docx.py"), str(tmp / "spec.json"), str(out)],
                           capture_output=True, text=True)
        return r, out

    def test_the_build_refuses_a_bad_practice(self):
        r, out = self.run_build(spec_with(pregunta="Dibuje la soda.", lineas=1))
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("pide dibujar", r.stderr)
        self.assertIn("menos de 2 líneas", r.stderr)
        self.assertFalse(out.exists())

    def test_air_after_the_last_answer_line_and_the_case_in_a_box(self):
        r, out = self.run_build(SPEC)
        self.assertEqual(r.returncode, 0, r.stderr)
        doc = Document(str(out))
        texts = [x.text for x in doc.paragraphs]
        second = next(x for x in doc.paragraphs if x.text.startswith("1.2."))
        self.assertGreaterEqual(second.paragraph_format.space_before.pt, p.LINES_AIR)
        case = doc.paragraphs[next(i for i, t in enumerate(texts) if t.startswith("Caso:"))]
        borders = case._p.pPr.find(p.qn("w:pBdr"))
        self.assertEqual({e.tag.split("}")[1] for e in borders}, {"top", "left", "bottom", "right"})

    def test_the_last_question_keeps_its_answer_lines_before_the_rubrics(self):
        r, out = self.run_build(SPEC)
        self.assertEqual(r.returncode, 0, r.stderr)
        paragraphs = Document(str(out)).paragraphs
        last = next(i for i, x in enumerate(paragraphs) if x.text.startswith("1.2."))
        rubrics = next(i for i, x in enumerate(paragraphs) if x.text.startswith("Rúbrica"))
        lines = [x for x in paragraphs[last + 1:rubrics] if x._p.find(".//" + p.qn("w:pBdr")) is not None]
        self.assertEqual(len(lines), 2)

    def test_a_space_to_build_is_a_blank_frame_without_lines(self):
        r, out = self.run_build(spec_with(lineas=0, construir=2.0))
        self.assertEqual(r.returncode, 0, r.stderr)
        doc = Document(str(out))
        self.assertTrue(any(len(t.rows) == 1 and len(t.columns) == 1 and t.rows[0].height
                            and abs(t.rows[0].height.inches - 2.0) < 0.01 for t in doc.tables))


class OtherDocuments(unittest.TestCase):
    def test_projects_and_exams_refuse_drawing(self):
        import project_docx
        import exam_docx
        with self.assertRaises(SystemExit) as e:
            project_docx.check_drawing({"partes": [{"intro": "Hagan un boceto del prototipo."}]})
        self.assertIn("pide dibujar", str(e.exception))
        with self.assertRaises(SystemExit) as e:
            exam_docx.check_drawing({"partes": [{"instruccion": "Dibuje el diagrama de red."}]})
        self.assertIn("pide dibujar", str(e.exception))
        project_docx.check_drawing({"partes": [{"intro": "Investiguen el tema."}]})   # passes


if __name__ == "__main__":
    unittest.main()
