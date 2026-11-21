"""The exam's «Respuesta corta» and «Respuesta restringida» parts (zoro exam.md, MEP 11.4 and 11.5; creator, note 77:
«nunca un caso para respuesta breve, ni rubricas ni nada, no corresponde en esa sección»).

Each way-out test builds what the control refuses, checks it is refused, applies the way out and checks it passes.

Run: PYTHONPATH=<python components> python3 -m unittest discover -s tests
"""
import copy
import os
import sys
import unittest
from pathlib import Path

os.environ["PROFE_NAKAMA_NO_REPORTS"] = "1"
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_exam_docx import BASE, SELECCION, build, paragraphs  # noqa: E402

import exam_docx  # noqa: E402

SHORT = {"tipo": "respuesta_corta", "instrumento": "Respuesta corta", "ra": 1, "instruccion": "Responda de forma breve.",
         "items": [{"pregunta": "Cite dos medios de transmisión.", "respuesta": ["Cable de cobre", "Fibra óptica"]},
                   {"pregunta": "El equipo que une dos redes distintas se llama", "completar": True,
                    "respuesta": [["Enrutador", "Router"]], "ra": 2}]}
RESTRICTED = {"tipo": "respuesta_restringida", "instrumento": "Respuesta restringida", "ra": 2,
              "instruccion": "Responda con oraciones completas.",
              "items": [{"pregunta": "Explique dos ventajas de la fibra óptica frente al cable de cobre.", "puntos": 4,
                         "respuesta": ["Transmite a mayor velocidad.", "No la afectan las interferencias eléctricas."],
                         "criterios": [["Explica la primera ventaja", 2], ["Explica la segunda ventaja", 2]]}]}


def exam(*parts):
    spec = dict(BASE, partes=[copy.deepcopy(p) for p in parts])
    spec["total"] = sum(exam_docx.part_points(p) for p in spec["partes"])
    return spec


def ids(spec):
    return {i for _, _, i in exam_docx.written_answer_problems(spec)}


def with_item(part, **changes):
    p = copy.deepcopy(part)
    p["items"][0].update(changes)
    for k, v in changes.items():
        if v is None:
            p["items"][0].pop(k)
    return p


class Builds(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result, cls.out = build(exam(SELECCION, SHORT, RESTRICTED))
        cls.text = paragraphs(cls.out) if cls.result.returncode == 0 else []

    def test_builds(self):
        self.assertEqual(self.result.returncode, 0, self.result.stderr)

    def test_short_answer_points_are_one_per_expected_answer(self):
        self.assertEqual(exam_docx.part_points(SHORT), 3)
        self.assertIn("II Parte. Respuesta corta (3pts)", self.text)
        self.assertIn("III Parte. Respuesta restringida (4pts)", self.text)

    def test_parts_print_direct_questions_without_case_or_rubric(self):
        sheet = self.text.index("Distribución de puntos")
        part = self.text[self.text.index("II Parte. Respuesta corta (3pts)"):sheet]
        self.assertIn("1. Cite dos medios de transmisión. (2 pts)", part)
        self.assertFalse([t for t in part if t.startswith("Caso") or "Rúbrica" in t or "Criterio" in t])
        self.assertTrue(any(t.startswith("2. El equipo que une dos redes distintas se llama ____") and t.endswith("(1 pt)")
                            for t in part))

    def test_the_restricted_criteria_are_only_on_the_answer_sheet(self):
        sheet = self.text.index("Hoja de respuestas")
        self.assertNotIn("Criterios de calificación", self.text[:sheet])
        self.assertIn("Criterios de calificación", self.text[sheet:])
        self.assertIn("Explica la primera ventaja", self.text[sheet:])

    def test_answers_and_distribution_include_the_new_parts(self):
        sheet = self.text[self.text.index("Hoja de respuestas"):]
        for answer in ("1. Cable de cobre", "2. Fibra óptica", "1. Enrutador", "– Router", "1. Transmite a mayor velocidad."):
            self.assertIn(answer, sheet)
        per_ra = exam_docx.Counter()
        for p in exam(SHORT, RESTRICTED)["partes"]:
            per_ra.update(exam_docx.ra_points(p))
        self.assertEqual(per_ra, {1: 2, 2: 5})   # the second short question belongs to RA 2


class LinesFollowTheAnswer(unittest.TestCase):
    def test_a_longer_expected_answer_gets_more_lines_and_never_fewer_than_two(self):
        self.assertEqual(exam_docx.written_lines("Sí"), 2)
        self.assertEqual(exam_docx.written_lines(["Uno", "Dos", "Tres"]), 3)
        long = "La fibra óptica transmite con luz, por eso no la afectan las interferencias eléctricas de motores cercanos."
        self.assertGreater(exam_docx.written_lines([long, long]), exam_docx.written_lines(["Luz", "Cobre"]))

    def test_a_completion_blank_is_as_long_as_its_answer(self):
        self.assertGreater(exam_docx.blank_length("Protocolo de control de transmisión"), exam_docx.blank_length("Red"))
        self.assertEqual(exam_docx.blank_length("Red"), 16)


class WayOuts(unittest.TestCase):
    def test_extipo_way_out(self):
        r, _ = build(exam(SELECCION) | {"partes": [SELECCION, dict(SHORT, tipo="respuesta_breve")], "total": 4})
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("«respuesta_breve»", r.stderr)
        r, _ = build(exam(SELECCION, SHORT))
        self.assertEqual(r.returncode, 0, r.stderr)   # the type the message lists

    def test_shortcase_way_out(self):
        for bad in (dict(SHORT, caso="Una soda vende almuerzos."), dict(SHORT, rubrica=[["Criterio", 2]]),
                    dict(SHORT, instruccion="Lea el CASO y responda."), dict(SHORT, texto="Situación larga."),
                    with_item(SHORT, pregunta="Según la rúbrica, cite dos medios de transmisión."),
                    with_item(SHORT, criterio="Procedimiento"),
                    dict(RESTRICTED, titulo="La soda"), with_item(RESTRICTED, rubrica=[["Criterio", 4]]),
                    with_item(RESTRICTED, pregunta="Lea el caso anterior y explique dos ventajas.")):
            self.assertIn("shortcase", ids(exam(bad)), bad)
        r, _ = build(exam(dict(SHORT, caso="Una soda vende almuerzos.")))
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("sin caso ni rúbrica", r.stderr)
        # The way out: direct questions; «en caso de» is not a case.
        ok = with_item(SHORT, pregunta="Cite dos medidas que se toman en caso de un corte de energía.")
        self.assertNotIn("shortcase", ids(exam(ok)))
        self.assertEqual(build(exam(SHORT, RESTRICTED))[0].returncode, 0)

    def test_shortpoints_way_out(self):
        six = with_item(SHORT, pregunta="Cite seis medios.", respuesta=["a", "b", "c", "d", "e", "f"])
        self.assertIn("shortpoints", ids(exam(six)))
        self.assertIn("shortpoints", ids(exam(with_item(SHORT, puntos=4))))
        self.assertIn("shortpoints", ids(exam(with_item(RESTRICTED, puntos=1, criterios=[["Explica", 1]]))))
        self.assertIn("shortpoints", ids(exam(dict(SHORT, items=[]))))
        self.assertNotIn("shortpoints", ids(exam(with_item(SHORT, puntos=2))))   # puntos = number of answers
        self.assertEqual(ids(exam(SHORT, RESTRICTED)), set())

    def test_shortend_way_out(self):
        for ending in ("El equipo que une dos redes se llama el", "La velocidad se mide en", "El enrutador ESTÁ",
                       "Los datos viajan SEGÚN", "La red que cubre una ciudad es…"):
            self.assertIn("shortend", ids(exam(with_item(SHORT, pregunta=ending, completar=True, respuesta="x"))), ending)
        self.assertIn("shortend", ids(exam(with_item(SHORT, completar=True))))   # two answers in one blank
        self.assertIn("shortend", ids(exam(with_item(SHORT, pregunta="¿Qué une dos redes?", completar=True, respuesta="x"))))
        # The way out: end on the word before the blank, one answer.
        self.assertNotIn("shortend", ids(exam(with_item(SHORT, pregunta="La unidad de velocidad de una red se llama",
                                                        completar=True, respuesta="Bit por segundo"))))

    def test_shortcount_way_out(self):
        self.assertIn("shortcount", ids(exam(with_item(SHORT, pregunta="Cite medios de transmisión."))))
        self.assertIn("shortcount", ids(exam(with_item(RESTRICTED, pregunta="Explique las ventajas de la fibra."))))
        self.assertIn("shortcount", ids(exam(with_item(SHORT, pregunta="Cite 12 medios."))))   # 12 is not 2
        for said in ("Cite dos medios.", "Cite 2 medios.", "CITE DOS MEDIOS.", "Cite los (2) medios."):
            self.assertNotIn("shortcount", ids(exam(with_item(SHORT, pregunta=said))), said)

    def test_restrverbs_way_out(self):
        for bad in ("Cite y explique dos ventajas de la fibra.", "Mencione y justifique dos ventajas.",
                    "Según su opinión, explique dos ventajas.", "¿QUÉ PIENSA USTED de las dos ventajas? Explíquelas.",
                    "En su opinión, compare dos ventajas."):
            self.assertIn("restrverbs", ids(exam(with_item(RESTRICTED, pregunta=bad))), bad)
        self.assertNotIn("restrverbs", ids(exam(RESTRICTED)))

    def test_restrcriteria_way_out(self):
        self.assertIn("restrcriteria", ids(exam(with_item(RESTRICTED, criterios=None))))
        self.assertIn("restrcriteria", ids(exam(with_item(RESTRICTED, criterios=[["Explica", 3]]))))
        self.assertIn("restrcriteria", ids(exam(with_item(RESTRICTED, criterios=[["", 4]]))))
        self.assertNotIn("restrcriteria", ids(exam(RESTRICTED)))


class ExistingPartsUnchanged(unittest.TestCase):
    def test_a_case_part_still_prints_its_text_and_rubric(self):
        case = {"tipo": "caso", "instrumento": "Resolución de casos", "ra": 1, "instruccion": "Lea el caso y responda.",
                "titulo": "La soda", "texto": "Una soda anota sus pedidos en un cuaderno y pierde ventas cada semana.",
                "rubrica": [["Propone una mejora con los datos del caso", 2]],
                "items": [{"letra": "a", "pregunta": "¿Qué conviene anotar?", "puntos": 2, "respuesta": "Plato y precio."}]}
        r, out = build(exam(SELECCION, case))
        self.assertEqual(r.returncode, 0, r.stderr)
        text = paragraphs(out)
        self.assertTrue(any(t.startswith("Caso:") for t in text))
        self.assertIn("Rúbrica de evaluación del caso", text)


if __name__ == "__main__":
    unittest.main()
