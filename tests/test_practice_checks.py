"""Tests for the practice checks that refuse the build in scripts/practice_docx.py (brook, practice.md; creator,
2026-11-01): nothing asks to draw, a case has at least 4 lines, a written question has at least 2 answer lines or a
declared space to build, and the last answer line leaves air before the next question. The same drawing check
refuses projects and exams.

Run: PROFE_NAKAMA_NO_REPORTS=1 <the plugin's Python> -m unittest discover -s tests
"""
import os
os.environ["PROFE_NAKAMA_NO_REPORTS"] = "1"   # no test ever reaches the creator's form
import copy
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "plugins" / "profe-nakama" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from docx import Document  # noqa: E402
from docx.oxml.ns import qn  # noqa: E402

import practice_docx as p  # noqa: E402

LONG_CASE = ("Una soda vende almuerzos a trabajadores de oficinas cercanas. La dueña anota cada pedido en un cuaderno "
             "y al final del día suma a mano lo vendido. Muchas veces los números no coinciden con el dinero de la "
             "caja y no sabe qué platos se venden más. Quiere saber qué datos conviene anotar, cómo ordenarlos y qué "
             "información le daría una hoja de cálculo para decidir qué cocinar cada semana sin desperdiciar comida.")

RUBRIC = ["Escribe correctamente los 3 datos", "Escribe correctamente de 1 a 2 datos",
          "No escribe ningún dato o todos son erróneos"]

SPEC = {
    "colegio": "Colegio Técnico Profesional de Pavas", "docente": "Nombre del docente", "numero": 1, "ra": 1,
    "unidad": "Ofimática", "titulo": "La soda", "modalidad": "individual", "instrucciones": [],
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
    def test_one_to_five_lines_pass_and_more_are_refused(self):
        # Beta nota 73: «si es una pregunta que se responde en una línea, con una línea basta [...] nunca más»
        for n in (1, 2, 5):
            self.assertNotIn("líneas de respuesta", " ".join(problems(spec_with(lineas=n))), n)
        self.assertIn("como máximo 5", " ".join(problems(spec_with(lineas=6))))

    def test_no_lines_without_a_space_to_build_is_refused(self):
        self.assertIn("sin líneas de respuesta", " ".join(problems(spec_with(lineas=0))))

    def test_an_activity_done_in_class_needs_no_lines(self):
        # Beta 2026-11-02: «esto es la presentación, acá no deben escribir nada, que hacen esas líneas ahi?»
        self.assertEqual(problems(spec_with(lineas=0, sin_escritura=True)), [])

    def test_a_declared_space_to_build_passes(self):
        self.assertEqual(problems(spec_with(lineas=0, construir=2.5)), [])

    def test_a_table_of_more_than_15_rows_is_refused(self):
        table = {"encabezados": ["Dato", "Uso"], "filas": [["Plato", ""]] * 16, "anchos": [3, 3.9],
                 "escribe": {"Uso": "frase"}}
        self.assertIn("la tabla tiene 16 filas: como máximo 15", " ".join(problems(spec_with(lineas=0, tabla=table))))
        self.assertEqual(problems(spec_with(lineas=0, tabla=dict(table, filas=[["Plato", ""]] * 15))), [])

    def test_lines_under_a_list_need_a_label_saying_what_to_write(self):
        # Beta 2026-11-02: «los estudiantes no tienen por qué saber a que responden esas 2 lineas debajo de la lista»
        self.assertTrue(any("rótulo" in w for w in problems(spec_with(lista=["Tema uno", "Tema dos"]))))
        self.assertEqual(problems(spec_with(lista=["Tema uno", "Tema dos"], rotulo_lineas="Escriban su tema:")), [])

    def test_one_table_continued_in_the_next_item_is_refused(self):
        # Beta 2026-11-02: «Cuando se dividen tablas deberán ser para enunciados distintos que evaluan otras cosas»
        table = {"encabezados": ["Letra", "Idea"], "filas": [["S", ""]], "anchos": [3.4, 3.4]}
        s = copy.deepcopy(SPEC)
        for item in s["partes"][0]["items"]:
            item.pop("lineas")
            item["tabla"] = table
        self.assertTrue(any("misma tabla" in w for w in problems(s)))

    def test_a_column_to_complete_says_what_the_student_writes(self):
        # Beta 2026-11-02: «la columna donde el estudiante escribe … Debe ser coherente con lo que debe escribir»
        table = {"encabezados": ["Dato", "Uso"], "filas": [["Plato", ""]], "anchos": [3, 3.9]}
        self.assertTrue(any("«Uso» no dice qué escribe" in w for w in problems(spec_with(lineas=0, tabla=table))))
        self.assertEqual(problems(spec_with(lineas=0, tabla=dict(table, escribe={"Uso": "palabra"}))), [])

    def test_a_matching_item_goes_in_correspondencia_with_at_most_5_pairs(self):
        # brook's rule (creator, 2026-11-01): «Asocie» in the exam's matching format, «at most 5» pairs
        table = {"encabezados": ["Columna A", "Letra", "Columna B"], "filas": [["1. Uno", "", "A. Uno"]] * 6,
                 "anchos": [2.2, 0.7, 4.0], "escribe": {"Letra": "letra"}}
        self.assertTrue(any("«correspondencia»" in w for w in problems(spec_with(lineas=0, tabla=table))))
        self.assertTrue(any("6 pares: como máximo 5" in w
                            for w in problems(spec_with(lineas=0, correspondencia=[["Uno", "Uno"]] * 6))))
        self.assertEqual(problems(spec_with(lineas=0, correspondencia=[["Uno", "Uno"]] * 5)), [])

    def test_tables_and_options_need_no_lines(self):
        table = {"encabezados": ["Dato", "Uso"], "filas": [["Plato", ""]], "anchos": [3, 3.9], "escribe": {"Uso": "frase"}}
        self.assertEqual(problems(spec_with(lineas=0, tabla=table)), [])


def group_spec(sizes=(3, 3, 4), cases=3, section=10, said=None):
    # the program writes the modality line from «modalidad» and «grupos»; the directions say nothing about the groups
    said = said or "Lea el caso de su grupo antes de responder."
    s = copy.deepcopy(SPEC)
    s["modalidad"] = "grupos"
    s["grupos"] = {"integrantes": list(sizes), "seccion": section}
    s["instrucciones"] = [said]
    part = s["partes"][0]
    part.pop("caso")
    part["casos_grupo"] = [{"grupo": g, "titulo": f"Negocio {g}", "caso": LONG_CASE,
                            "respuestas": {"1.1.": "Plato, cantidad y precio.", "1.2.": "Para sumar y comparar."}}
                           for g in range(1, cases + 1)]
    return s


class Groups(unittest.TestCase):
    """Creator, nota 84 (confirmed 2026-11-23): «Las prácticas prefiero que sean individuales o a lo mucho en parejas.
    Los grupos dejemoslo solo para proyectos»: a practice in groups, or with one case per group, is refused."""

    def test_a_group_practice_is_refused_with_its_way_out(self):
        found = " ".join(problems(group_spec()))
        self.assertIn("los grupos son solo para el proyecto", found)
        self.assertIn("casos por grupo", found)

    def test_the_way_out_individual_or_pairs_with_one_case_passes(self):
        for modality in ("individual", "parejas"):
            s = copy.deepcopy(SPEC)
            s["modalidad"] = modality
            self.assertEqual(problems(s), [], modality)


PAIR_TOPICS = ["Una panadería que vende por encargo", "Un taller de bicicletas del barrio",
               "Una floristería con entregas a domicilio", "Una pulpería que fía a sus clientes"]


def topics_spec(topics, **extra):
    s = copy.deepcopy(SPEC)
    s["modalidad"] = "parejas"
    s["partes"][0]["items"][0].update({"temas_asignados": topics,
                                        "rotulo_lineas": "Escriban los tres datos para el negocio que se les asignó:",
                                        "respuesta": [f"Tres datos propios de {t.lower()}." for t in topics]},
                                       **extra)
    return s


class OneDocumentOrOnePerPair(unittest.TestCase):
    """Creator, nota 72: «Si cada tema del grupo hubiese entrado en una linea y las preguntas a responder son todas
    iguales, se podría haber manejadon en un mismo archivo. Pero en esta ocasión, el caso es ENORME, cuando no es un
    tema de una línea sino un caso de más de una línea, ya amerita que vaya en archivos separados»."""

    def test_a_topic_longer_than_one_line_is_refused_with_its_way_out(self):
        long_topic = ("Una ferretería de barrio que anota en un cuaderno los productos, los proveedores, los precios de "
                      "compra y de venta y las ventas a crédito de cada cliente")
        found = " ".join(problems(topics_spec(PAIR_TOPICS[:2] + [long_topic])))
        self.assertIn("el tema asignado 3 ocupa 2 líneas", found)
        self.assertIn("su propio documento", found)

    def test_topics_of_one_line_in_one_document_pass(self):
        self.assertEqual(problems(topics_spec(PAIR_TOPICS)), [])
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        (tmp / "spec.json").write_text(json.dumps(topics_spec(PAIR_TOPICS)), encoding="utf-8")
        out = tmp / "out.docx"
        r = subprocess.run([sys.executable, str(SCRIPTS / "practice_docx.py"), str(tmp / "spec.json"), str(out)],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        texts = [x.text for x in Document(str(out)).paragraphs]
        for n, topic in enumerate(PAIR_TOPICS, 1):
            self.assertIn(f"{n}. {topic}", texts)

    def test_topics_and_a_list_together_are_refused(self):
        found = " ".join(problems(topics_spec(PAIR_TOPICS, lista=["Plato", "Precio"])))
        self.assertIn("«lista» y «temas_asignados»", found)

    def test_topics_without_one_answer_each_are_refused_with_its_way_out(self):
        found = " ".join(problems(topics_spec(PAIR_TOPICS, respuesta="Depende del negocio asignado.")))
        self.assertIn("una respuesta por tema", found)
        found = " ".join(problems(topics_spec(PAIR_TOPICS, respuesta=["Solo una."])))
        self.assertIn("una respuesta por tema", found)

    def test_the_answers_page_names_each_topic_with_its_answer(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        (tmp / "spec.json").write_text(json.dumps(topics_spec(PAIR_TOPICS)), encoding="utf-8")
        out = tmp / "out.docx"
        r = subprocess.run([sys.executable, str(SCRIPTS / "practice_docx.py"), str(tmp / "spec.json"), str(out)],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        texts = [x.text for x in Document(str(out)).paragraphs]
        key = texts[texts.index("Respuestas correctas"):]
        for n, topic in enumerate(PAIR_TOPICS, 1):
            self.assertIn(f"{n}. {topic}: Tres datos propios de {topic.lower()}.", key)

    def test_lines_under_the_topics_need_their_label(self):
        s = topics_spec(PAIR_TOPICS)
        s["partes"][0]["items"][0].pop("rotulo_lineas")
        self.assertIn("lista sin rótulo", " ".join(problems(s)))

    def test_a_label_with_the_whole_task_passes_and_one_asking_only_the_topic_is_refused(self):
        # Creator, 2026-12-07: «yo escribiría "región central" o la que me haya correspondido y no la respuesta a lo
        # que decía la instrucción superior … eso es ambiguo y puede confundir»
        for label in ("Escriban el negocio que se les asignó:", "Escriban la región asignada:",
                      "Anoten el nombre del tema que les tocó:"):
            found = " ".join(problems(topics_spec(PAIR_TOPICS, rotulo_lineas=label)))
            self.assertIn("pide solo escribir lo asignado", found, label)
            self.assertIn("la consigna completa", found)
        # The way out: the statement says how the list is handed out; the label carries the whole task.
        fixed = topics_spec(PAIR_TOPICS, pregunta="De la siguiente lista, a cada pareja le corresponde un negocio.",
                            rotulo_lineas="Anoten el nombre del negocio que se les asignó y escriban tres datos "
                                          "que debería anotar:")
        self.assertEqual(problems(fixed), [])
        self.assertEqual(problems(topics_spec(PAIR_TOPICS)), [])   # «los tres datos para el negocio …» still passes


class OnePartOrTwoNeverThree(unittest.TestCase):
    """Creator, 2026-12-07: «practicas de 1 parte o maximo 2 justificado! 3 nunca! si ya necesita 3 es porque eso es
    otra practica!»."""

    def part(self, n):
        return {"titulo": f"Parte {n} – Conceptos", "items": [
            {"id": f"{n}.1.", "pregunta": "Explique qué es una hoja de cálculo.", "lineas": 2, "aspecto": "Concepto",
             "rubrica": RUBRIC, "respuesta": "Un programa de tablas."}]}

    def test_a_third_part_is_refused_and_two_parts_pass(self):
        s = copy.deepcopy(SPEC)
        s["partes"] += [self.part(2), self.part(3)]
        found = " ".join(problems(s))
        self.assertIn("la práctica tiene 3 partes", found)
        self.assertIn("es otra práctica", found)
        s["partes"].pop()   # the way out: what would need a third part is another practice
        self.assertEqual(problems(s), [])
        self.assertEqual(problems(SPEC), [])   # one part, as before


class CaseOfOnePart(unittest.TestCase):
    """Creator, 2026-12-07: «primero Parte 1, luego el Caso, y finalmente las preguntas. Ahora bien, creo que el título
    del caso sobra» and «un caso solo responde una parte de una práctica»."""

    def test_a_practice_wide_case_is_refused_with_its_way_out(self):
        s = copy.deepcopy(SPEC)
        s["caso"] = s["partes"][0].pop("caso")
        self.assertTrue(any("un caso responde una sola parte" in w for w in problems(s)), problems(s))

    def test_a_case_moved_to_its_part_passes(self):
        self.assertEqual(problems(SPEC), [])
        s = copy.deepcopy(SPEC)   # a second part that does not use the case
        s["partes"].append({"titulo": "Parte 2 – Conceptos", "items": [
            {"id": "2.1.", "pregunta": "Explique qué es una hoja de cálculo.", "lineas": 2, "aspecto": "Concepto",
             "rubrica": RUBRIC, "respuesta": "Un programa de tablas."}]})
        self.assertEqual(problems(s), [])

    def test_part_then_case_then_questions_with_no_title_over_the_case(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        (tmp / "spec.json").write_text(json.dumps(SPEC), encoding="utf-8")
        out = tmp / "out.docx"
        r = subprocess.run([sys.executable, str(SCRIPTS / "practice_docx.py"), str(tmp / "spec.json"), str(out)],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        texts = [x.text for x in Document(str(out)).paragraphs if x.text.strip()]
        part = texts.index(SPEC["partes"][0]["titulo"])
        self.assertTrue(texts[part + 1].startswith("Caso:"), texts[part:part + 3])
        self.assertTrue(texts[part + 2].startswith("1.1."), texts[part:part + 3])
        self.assertEqual(texts.count(SPEC["titulo"]), 0)   # no practice title over the part (creator, 2026-12-07)


class Build(unittest.TestCase):
    def run_build(self, spec):
        tmp = Path(tempfile.mkdtemp())
        (tmp / "spec.json").write_text(json.dumps(spec), encoding="utf-8")
        out = tmp / "out.docx"
        r = subprocess.run([sys.executable, str(SCRIPTS / "practice_docx.py"), str(tmp / "spec.json"), str(out)],
                           capture_output=True, text=True)
        return r, out

    def test_the_build_refuses_a_bad_practice(self):
        r, out = self.run_build(spec_with(pregunta="Dibuje la soda.", lineas=6))
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("pide dibujar", r.stderr)
        self.assertIn("como máximo 5", r.stderr)
        self.assertFalse(out.exists())

    def test_no_practice_title_over_the_first_part(self):
        # Creator, 2026-12-07: «no sé que valor tiene ese titulo "atractivos de una región"»
        r, out = self.run_build(SPEC)
        self.assertEqual(r.returncode, 0, r.stderr)
        doc = Document(str(out))
        texts = [x.text for x in doc.paragraphs]
        self.assertNotIn("La soda", texts)
        self.assertIn("Parte 1 – Los datos de la soda", texts)
        self.assertEqual(doc.core_properties.title, "Práctica 1 - La soda")   # it still names the file

    def test_a_number_written_before_an_answer_is_not_printed_twice(self):
        r, out = self.run_build(spec_with(respuesta=["1. Plato.", "2) Cantidad.", "Precio."]))
        self.assertEqual(r.returncode, 0, r.stderr)
        texts = [x.text for x in Document(str(out)).paragraphs]
        key = texts[texts.index("Respuestas correctas"):]
        for line in ("1. Plato.", "2. Cantidad.", "3. Precio."):
            self.assertIn(line, key)
        self.assertFalse(any(t.startswith(("1. 1.", "2. 2)")) for t in key))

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

    def test_the_build_refuses_a_group_practice(self):
        r, out = self.run_build(group_spec())
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("solo para el proyecto", r.stdout + r.stderr)

    def test_an_activity_done_in_class_draws_no_answer_lines(self):
        def lines(spec):
            r, out = self.run_build(spec)
            self.assertEqual(r.returncode, 0, r.stderr)
            return sum(1 for x in Document(str(out)).paragraphs if x._p.find(".//" + qn("w:pBdr")) is not None)
        self.assertEqual(lines(spec_with(lineas=2)) - lines(spec_with(lineas=0, sin_escritura=True)), 2)

    def test_the_label_goes_right_above_the_answer_lines(self):
        r, out = self.run_build(spec_with(lista=["Tema uno", "Tema dos"], rotulo_lineas="Escriba el tema elegido y una razón:"))
        self.assertEqual(r.returncode, 0, r.stderr)
        paragraphs = Document(str(out)).paragraphs
        i = next(i for i, x in enumerate(paragraphs) if x.text == "Escriba el tema elegido y una razón:")
        self.assertIsNotNone(paragraphs[i + 1]._p.find(".//" + qn("w:pBdr")))
        self.assertTrue(paragraphs[i].paragraph_format.keep_with_next)

    def test_a_part_after_a_table_has_the_air_of_a_part_after_answer_lines(self):
        # Beta 2026-11-02: «no veo el suficiente aire entre la tabla y el titulo de "Parte 3"»
        s = spec_with(tabla={"encabezados": ["A", "B"], "filas": [["uno", ""], ["dos", ""]], "anchos": [3.4, 3.4],
                             "escribe": {"B": "palabra"}})
        del s["partes"][0]["items"][0]["lineas"]
        s["partes"][0]["items"] = s["partes"][0]["items"][:1]
        s["partes"].append({"titulo": "Parte 2 – Cierre", "items": [copy.deepcopy(SPEC["partes"][0]["items"][1])]})
        r, out = self.run_build(s)
        self.assertEqual(r.returncode, 0, r.stderr)
        heading = next(x for x in Document(str(out)).paragraphs if x.text == "Parte 2 – Cierre")
        self.assertGreaterEqual(heading.paragraph_format.space_before.pt, 12)

    def test_the_directions_of_a_part_go_under_its_heading_not_inside_an_item(self):
        # Beta 2026-11-02: «Si hay instrucciones generales, no deberían ir como parte de un ítem en particular»
        s = copy.deepcopy(SPEC)
        s["partes"][0]["consigna"] = "Lea el caso y responda cada punto con sus palabras."
        r, out = self.run_build(s)
        self.assertEqual(r.returncode, 0, r.stderr)
        texts = [x.text for x in Document(str(out)).paragraphs]
        at = texts.index("Lea el caso y responda cada punto con sus palabras.")
        self.assertTrue(texts[at - 1].startswith("Caso:"))
        self.assertTrue(texts[at + 1].startswith("1.1."))
        self.assertTrue(Document(str(out)).paragraphs[at].paragraph_format.keep_with_next)
        s["partes"][0]["consigna"] = "Dibuje la soda."
        self.assertTrue(any("pide dibujar" in w for w in problems(s)))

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


class GeneralDirections(unittest.TestCase):
    def test_the_program_always_writes_the_general_directions(self):
        # Creator, 2026-12-01: «la IA NO PODRÁ ESCRIBIR indicaciones, prohibido terminantemente, y siempre usaremos
        # las que el programa tiene»; like the header, nothing the spec says reaches them. Nota 73: never another
        # document («Material de apoyo: el libro de la unidad» was the old default).
        import content_checks as cc
        tmp = Path(tempfile.mkdtemp())
        out = tmp / "Práctica 1 RA1.docx"
        s = copy.deepcopy(SPEC)
        s["indicaciones"] = ["Material de apoyo: la antología de la unidad y los apuntes de clase."]
        s["instrucciones"] = ["Lean el caso completo antes de empezar."]
        p.build(s, str(out))
        lines = [par.text for par in Document(str(out)).paragraphs]
        start = lines.index("Indicaciones generales")
        self.assertEqual([t.lstrip("•\xa0 ") for t in lines[start + 1:start + 4]],
                         ["Trabajo individual.",
                          "Entregue el trabajo en la fecha y hora establecidas; si lo entrega después, se revisará "
                          "de forma formativa.",
                          "Lea con atención las indicaciones de cada parte antes de responder."])
        text = " ".join(lines)
        for gone in ("Material de apoyo", "antología", "Lean el caso completo antes de empezar."):
            self.assertNotIn(gone, text)
        self.assertFalse([f for f in cc.check(out) if f.startswith("menciona otro documento")])
        shutil.rmtree(tmp)


class ProjectGroups(unittest.TestCase):
    def spec(self, sizes=(3, 3, 3, 3, 4), section=16, numbers=(1,), said=None):
        said = said or "Lean las indicaciones de cada parte."
        return {"modalidad": "grupos", "distribucion": {"integrantes": list(sizes), "seccion": section},
                "partes": [{"indicaciones": [said]}],   # general directions are the program's: only a part's are read
                "grupos": [{"numero": n, "tema": f"Tema {n}"} for n in numbers]}

    def test_the_first_group_of_a_coherent_distribution_passes(self):
        import project_docx
        self.assertEqual(project_docx.group_problems(self.spec()), [])

    def test_a_missing_distribution_and_mismatches_are_reported(self):
        import project_docx
        self.assertEqual(project_docx.group_problems({"modalidad": "grupos", "grupos": []}),
                         ["falta la distribución de los grupos que dio el docente para este proyecto («distribucion»)"])
        self.assertEqual(project_docx.group_problems(self.spec(section=18, numbers=(1, 6), said="Son 4 grupos.")),
                         ["las indicaciones dicen «4 grupos»: quiten esa frase: la modalidad la escribe el programa",
                          "los grupos suman 16 estudiantes y la sección tiene 18",
                          "el grupo 6 no está en la distribución de 5 grupos"])


class ProjectCases(unittest.TestCase):
    def test_a_case_that_narrows_the_context_is_reported(self):
        import project_docx
        spec = {"modalidad": "grupos", "distribucion": {"integrantes": [3, 3]}, "indicaciones": [], "grupos": [
            {"numero": 1, "tema": "Soda", "descripcion": "Una soda para los jóvenes del barrio."},
            {"numero": 2, "tema": "Taller", "descripcion": "Un taller que repara bicicletas."}]}
        self.assertEqual(project_docx.group_problems(spec),
                         ["el caso del grupo 1 acota el contexto de más («los jóvenes», «del barrio»): sin barrio, edad ni público"])



ROW = "Una oficina guarda facturas en papel y pierde datos de clientes cada mes."


def long_spec(rows=0, entries=0):
    """A practice whose first item is a long table (rows) or a numbered list above a sorting table (entries)."""
    s = copy.deepcopy(SPEC)
    s["partes"][0]["items"] = s["partes"][0]["items"][:1]   # one exercise: nothing left alone on a last page
    item = s["partes"][0]["items"][0]
    del item["lineas"]
    if rows:
        item["tabla"] = {"encabezados": ["Situación", "Herramienta"], "filas": [[ROW, ""]] * rows, "anchos": [4.4, 2.5],
                         "escribe": {"Herramienta": "palabra"}}
    else:
        item["lista"] = [ROW] * entries
        item["tabla"] = {"encabezados": ["A", "B", "C"], "filas": [[]] * -(-entries // 3), "anchos": [2.3, 2.3, 2.3]}
    return s


@unittest.skipUnless(Path("/System/Library/Fonts/Supplemental/Arial.ttf").exists(), "the page model needs Arial")
class Fitting(unittest.TestCase):
    """creator, 2026-11-02: «al usuario le llegue un documento terminado, que cumpla las reglas, los formatos y que no
    le diga que hubo un problema»: the build changes only the layout until the pages pass, never the content."""

    def build(self, spec):
        import check_pages
        out = Path(tempfile.mkdtemp()) / "out.docx"
        (out.parent / "spec.json").write_text(json.dumps(spec), encoding="utf-8")
        r = subprocess.run([sys.executable, str(SCRIPTS / "practice_docx.py"), str(out.parent / "spec.json"), str(out)],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        _, found = check_pages.check(out, "practica")
        self.assertEqual(found, [])
        return Document(str(out))

    def rubric(self, doc):
        table = doc.tables[[i for i, t in enumerate(doc.tables) if t.rows[0].cells[0].text == "Aspectos para evaluar"][0]]
        return [r.cells[0].text for r in table.rows[1:]]

    def test_every_row_of_a_table_is_as_tall_as_the_tallest(self):
        # Beta 2026-11-02: «no me gusta es que las tablas tengan diferente tamaño de altura en las filas … o bien,
        # hacer más altas todas, como si fuese de dos líneas»
        from docx_pages import row_heights
        s = long_spec(rows=4)
        s["partes"][0]["items"][0]["tabla"]["filas"] = [["Corta.", ""], [ROW + " " + ROW, ""], ["Otra corta.", ""], [ROW, ""]]
        table = self.build(s).tables[0]
        heights = row_heights(table, 6.9 * 72)[1:]
        self.assertLess(max(heights) - min(heights), 1, heights)

    def test_a_table_is_never_continued_in_another_table(self):
        # Beta 2026-11-02: «JAMÁS una continuación de tabla así. es aberrante, NUNCA hagas eso!»
        doc = self.build(long_spec(rows=4))
        self.assertEqual(len([t for t in doc.tables if t.rows[0].cells[0].text == "Situación"]), 1)
        self.assertFalse(any(x.text.startswith("Continuación") for x in doc.paragraphs))

    def test_a_table_that_does_not_fit_tells_how_many_rows_fit(self):
        # «O cortás hasta donde entra y calificás esos puntos»: brook keeps the rows that fit; nothing is saved.
        out = Path(tempfile.mkdtemp()) / "out.docx"
        (out.parent / "spec.json").write_text(json.dumps(long_spec(rows=15)), encoding="utf-8")
        r = subprocess.run([sys.executable, str(SCRIPTS / "practice_docx.py"), str(out.parent / "spec.json"), str(out)],
                           capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)
        self.assertRegex(r.stderr, r"La tabla del punto 1\.1 no entra entera donde empieza: entran (\d+) de sus 15 filas\. Sin avisar al docente: "
                                   r"recórtela a \1 filas o menos.*solo funciona completo")
        self.assertFalse(out.exists())

    def test_a_sorting_table_is_never_cut_below_its_list(self):
        # G7, 2026-12-07: cutting the rows of a sorting table left fewer cells than its list and the build answered
        # «la tabla para ordenar tiene 4 casillas para 6 elementos», which was not the problem.
        out = Path(tempfile.mkdtemp()) / "out.docx"
        (out.parent / "spec.json").write_text(json.dumps(long_spec(entries=45)), encoding="utf-8")
        r = subprocess.run([sys.executable, str(SCRIPTS / "practice_docx.py"), str(out.parent / "spec.json"), str(out)],
                           capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)
        self.assertNotIn("casillas para", r.stderr)
        self.assertNotIn("La tabla del punto", r.stderr)
        self.assertFalse(out.exists())

    def test_text_columns_take_the_width_their_text_needs(self):
        # «por qué nunca se te ocurrió hacer algo así … Debes poder tener claridad para cambiar anchos de columnas»
        s = long_spec(rows=4)
        s["partes"][0]["items"][0]["tabla"] = {
            "encabezados": ["Letra y acción", "Pregunta", "Idea para la barbería"], "anchos": [1.85, 2.45, 2.6],
            "escribe": {"Idea para la barbería": "frase"},
            "filas": [["S – Sustituir", "¿Qué se puede reemplazar?"], ["C – Combinar", "¿Qué se puede unir?"],
                      ["A – Adaptar", "¿Qué se puede tomar de otro negocio?"],
                      ["M – Modificar", "¿Qué se puede cambiar o ampliar?"]]}
        from docx_pages import SCALE, font
        table = self.build(s).tables[0]
        grid = [int(g.get(qn("w:w"))) / 1440 for g in table._tbl.tblGrid.findall(qn("w:gridCol"))]
        self.assertGreaterEqual(grid[2], p.WRITE["frase"][0] - 0.001)   # at least a phrase written by hand
        self.assertLess(grid[0], 1.85)
        longest = font(12, False).getlength("¿Qué se puede tomar de otro negocio?") / SCALE + 2 * 5.4
        self.assertGreater(grid[1] * 72, longest)   # every question on one line

    def test_the_room_to_write_follows_the_air_but_never_under_the_least(self):
        import practice_docx
        from docx_pages import row_heights
        s = long_spec(rows=4)
        s["partes"][0]["items"][0]["tabla"]["escribe"] = {"Herramienta": "frase"}
        s["partes"][0]["items"][0]["tabla"]["filas"] = [["Corta.", ""]] * 4
        out = Path(tempfile.mkdtemp()) / "out.docx"
        practice_docx.build(copy.deepcopy(s), str(out), air=0.7)
        heights = row_heights(Document(str(out)).tables[0], 6.9 * 72)[1:]
        self.assertAlmostEqual(min(heights), p.MIN_ROW_HEIGHT * 72 + 0.5, delta=1)

    def test_a_column_for_one_letter_is_narrow_but_never_cuts_its_heading(self):
        # «si solo tiene que escribir una letra, puede ser del ancho de una letra»; «cuidar el titulo de cada columna»
        from docx_pages import SCALE, font
        s = long_spec(rows=4)
        s["partes"][0]["items"][0]["tabla"] = {
            "encabezados": ["Situación", "X", "Financiamiento"], "anchos": [4.4, 1.25, 1.25],
            "escribe": {"X": "letra", "Financiamiento": "letra"}, "filas": [[ROW, "", ""]] * 4}
        grid = [int(g.get(qn("w:w"))) / 1440 for g in self.build(s).tables[0]._tbl.tblGrid.findall(qn("w:gridCol"))]
        self.assertAlmostEqual(grid[1], p.WRITE["letra"][0], places=2)
        self.assertGreaterEqual(grid[2] * 72, font(12, True).getlength("Financiamiento") / SCALE + 2 * 5.4)

    def test_a_short_given_column_leaves_the_rest_to_the_student(self):
        # Beta 2026-11-02: «si la columna de las ERRE no usa nada de espacio, porque no ledas el 20% a esa columna y
        # 80% a lo que escribe el estudiante???»
        s = long_spec(rows=3)
        s["partes"][0]["items"][0]["tabla"] = {
            "encabezados": ["Erre", "Acción para la pizzería"], "anchos": [5.5, 1.4],
            "escribe": {"Acción para la pizzería": "frase"}, "filas": [["Reducir"], ["Reutilizar"], ["Reciclar"]]}
        grid = [int(g.get(qn("w:w"))) / 1440 for g in self.build(s).tables[0]._tbl.tblGrid.findall(qn("w:gridCol"))]
        self.assertLess(grid[0], 1.5)
        self.assertGreater(grid[1], 5.4)

    def test_one_exercise_alone_on_a_nearly_empty_last_page_is_found(self):
        # «si eso va a pasar prefiero que se suprima ese ejercicio, es un desperdicio total»
        fills = [(0.9, "práctica"), (0.26, "práctica"), (0.8, "rúbrica")]
        self.assertEqual(p.lone_exercise(fills, [(1, 0, "1.1. Uno"), (2, 0, "3.2. Con los datos")]), "3.2.")
        self.assertEqual(p.lone_exercise(fills, [(2, 0, "Parte 3 – Cierre"), (2, 40, "3.1. Escriba")]), "3.1.")
        self.assertIsNone(p.lone_exercise(fills, [(2, 0, "3.1. Uno"), (2, 90, "3.2. Dos")]))
        self.assertIsNone(p.lone_exercise(fills, [(2, 60, "3.2. Con los datos")]))   # lines of 3.1 open the page
        self.assertIsNone(p.lone_exercise([(0.9, "práctica"), (0.6, "práctica")], [(2, 0, "3.2. Uno")]))

    def test_a_practice_that_fits_is_built_as_before(self):
        import practice_docx
        out = Path(tempfile.mkdtemp()) / "out.docx"
        self.assertEqual(practice_docx.build_fitted(SPEC, str(out)), 1.0)


class LastAttemptAlwaysDelivers(unittest.TestCase):
    """The third attempt always delivers (creator, 2026-11-08: «un documento NUNCA debería no poder ser entregado»)."""

    def test_an_asocie_over_five_pairs_keeps_five_and_is_delivered(self):
        spec = json.loads((ROOT / "tests" / "fixtures" / "release-job" / "practices" / "practica-ra1.json")
                          .read_text(encoding="utf-8"))

        def first_matching(o):
            if isinstance(o, dict):
                if "correspondencia" in o:
                    return o
                o = list(o.values())
            if isinstance(o, list):
                for v in o:
                    found = first_matching(v)
                    if found:
                        return found
            return None
        first_matching(spec)["correspondencia"] += [["Ahorro", "Parte del ingreso que se guarda."],
                                                    ["Riesgo", "Posibilidad de perder lo invertido."]]
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "practica.docx"
            p.build_fitted(spec, str(out), last_attempt=True)
            self.assertTrue(out.exists())
            text = "\n".join(c.text for t in Document(str(out)).tables for r in t.rows for c in r.cells)
            self.assertNotIn("Riesgo", text)


if __name__ == "__main__":
    unittest.main()
