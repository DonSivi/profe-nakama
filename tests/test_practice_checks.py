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


def group_spec(sizes=(3, 3, 4), cases=3, section=10, said="Trabajen en 3 grupos."):
    s = copy.deepcopy(SPEC)
    s["grupos"] = {"integrantes": list(sizes), "seccion": section}
    s["instrucciones"] = [said]
    part = s["partes"][0]
    part.pop("caso")
    part["casos_grupo"] = [{"grupo": g, "titulo": f"Negocio {g}", "caso": LONG_CASE,
                            "respuestas": {"1.1.": "Plato, cantidad y precio.", "1.2.": "Para sumar y comparar."}}
                           for g in range(1, cases + 1)]
    return s


class Groups(unittest.TestCase):
    """Creator, 2026-11-01 (notes L84-91, L101): one case per group, the groups cover the section, one answer block per
    case, and the directions say the same numbers."""

    def test_a_coherent_group_practice_passes(self):
        self.assertEqual(problems(group_spec()), [])

    def test_an_unequal_distribution_is_allowed(self):
        self.assertEqual(problems(group_spec(sizes=(3, 3, 3, 3, 4), cases=5, section=16, said="Trabajen en 5 grupos.")), [])

    def test_fewer_cases_than_groups_is_refused(self):
        self.assertIn("hay 2 casos para 3 grupos", " ".join(problems(group_spec(cases=2))))

    def test_groups_that_do_not_cover_the_section_are_refused(self):
        self.assertIn("los grupos suman 10 estudiantes y la sección tiene 12", " ".join(problems(group_spec(section=12))))

    def test_a_case_without_its_answers_is_refused(self):
        s = group_spec()
        del s["partes"][0]["casos_grupo"][1]["respuestas"]["1.2."]
        self.assertIn("el caso del grupo 2 no tiene la respuesta de 1.2.", " ".join(problems(s)))

    def test_directions_with_another_number_of_groups_are_refused(self):
        self.assertIn("las indicaciones dicen 4 grupos y son 3", " ".join(problems(group_spec(said="Trabajen en 4 grupos."))))

    def test_group_cases_without_the_distribution_are_refused(self):
        s = group_spec()
        del s["grupos"]
        self.assertIn("falta la distribución de los grupos", " ".join(problems(s)))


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

    def test_each_group_case_and_its_answer_block_are_in_the_document(self):
        r, out = self.run_build(group_spec())
        self.assertEqual(r.returncode, 0, r.stderr)
        texts = [x.text for x in Document(str(out)).paragraphs]
        answers = texts.index("Respuestas correctas")
        self.assertEqual(sum(t.startswith("Caso del grupo") for t in texts[:answers]), 3)
        self.assertEqual([t for t in texts[answers:] if t.startswith("Grupo ")],
                         ["Grupo 1: Negocio 1", "Grupo 2: Negocio 2", "Grupo 3: Negocio 3"])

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


class ProjectGroups(unittest.TestCase):
    def spec(self, sizes=(3, 3, 3, 3, 4), section=16, numbers=(1,), said="Trabajen en 5 grupos."):
        return {"distribucion": {"integrantes": list(sizes), "seccion": section}, "instrucciones": [said],
                "grupos": [{"numero": n, "tema": f"Tema {n}"} for n in numbers]}

    def test_the_first_group_of_a_coherent_distribution_passes(self):
        import project_docx
        self.assertEqual(project_docx.group_problems(self.spec()), [])

    def test_a_missing_distribution_and_mismatches_are_reported(self):
        import project_docx
        self.assertEqual(project_docx.group_problems({"grupos": []}),
                         ["falta la distribución de los grupos que dio el docente para este proyecto («distribucion»)"])
        self.assertEqual(project_docx.group_problems(self.spec(section=18, numbers=(1, 6), said="Son 4 grupos.")),
                         ["los grupos suman 16 estudiantes y la sección tiene 18",
                          "el grupo 6 no está en la distribución de 5 grupos",
                          "las indicaciones dicen 4 grupos y son 5"])


class ProjectCases(unittest.TestCase):
    def test_a_case_that_narrows_the_context_is_reported(self):
        import project_docx
        spec = {"distribucion": {"integrantes": [3, 3]}, "grupos": [
            {"numero": 1, "tema": "Soda", "descripcion": "Una soda para los jóvenes del barrio."},
            {"numero": 2, "tema": "Taller", "descripcion": "Un taller que repara bicicletas."}]}
        self.assertEqual(project_docx.group_problems(spec),
                         ["el caso del grupo 1 acota el contexto de más («los jóvenes», «del barrio»): sin barrio, edad ni público"])


if __name__ == "__main__":
    unittest.main()
