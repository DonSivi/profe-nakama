"""The exam's «Respuesta corta» and «Respuesta restringida» parts (zoro exam.md, MEP 11.4 and 11.5; creator, note 77:
«nunca un caso para respuesta breve, ni rubricas ni nada, no corresponde en esa sección»; 2026-11-21: «La respuesta
restringida debe llevar su rubrica en efecto! como dice el MEP!»), and the exam's mix of instruments: correspondences
(at most two, one topic each), one case part, and pictures seen in class (creator, 2026-11-21).

Each way-out test builds what the control refuses, checks it is refused, applies the way out to that same spec and
checks the result passes.

Run: PROFE_NAKAMA_NO_REPORTS=1 <the plugin's Python> -m unittest discover -s tests
"""
import copy
import os
import sys
import tempfile
import unittest
import zipfile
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
# The reviewer's disguised case (independent review, 2026-11-21): a situation told inside the question.
SCENARIO = ("Una soda anota cada mañana en un cuaderno los almuerzos vendidos, el dinero recibido y lo que compró en la "
            "feria. Al final de la semana nunca le cuadran los números y no sabe qué platos se venden más. ")


def exam(*parts, **extra):
    spec = dict(BASE, partes=[copy.deepcopy(p) for p in parts], **extra)
    try:
        spec["total"] = sum(exam_docx.part_points(p) for p in spec["partes"])
    except (KeyError, TypeError, AttributeError):   # a malformed part the build refuses before counting
        spec["total"] = 0
    return spec


def ids(spec):
    return {i for _, _, i in exam_docx.written_answer_problems(spec) + exam_docx.instrument_problems(spec)}


def with_item(part, **changes):
    p = copy.deepcopy(part)
    for k, v in changes.items():
        if v is None:
            p["items"][0].pop(k, None)
        else:
            p["items"][0][k] = v
    return p


# ---------------------------------------------------------------- approved material of a job
def antologia(folder, themes):
    """A small Antología: one numbered theme heading and its text per (title, text)."""
    from docx import Document
    doc = Document()
    doc.core_properties.title = "Antología - Redes"
    doc.add_heading("Resultado de aprendizaje 1", level=1)
    for k, (title, text) in enumerate(themes, 1):
        doc.add_heading(f"{k}. {title}", level=1)
        doc.add_paragraph(text)
    doc.add_heading("Fuentes", level=1)
    path = Path(folder) / "Antología.docx"
    doc.save(path)
    return path


def picture(folder, name, shade=90, size=(600, 300)):
    from PIL import Image, ImageDraw
    img = Image.new("RGB", size, (255, 255, 255))
    d = ImageDraw.Draw(img)
    d.rectangle((40, 40, size[0] // 2, size[1] - 40), fill=(shade, shade, shade))
    d.ellipse((size[0] // 2 + 40, 60, size[0] - 60, size[1] - 60), outline=(0, 0, 0), width=8)
    path = Path(folder) / name
    img.save(path)
    return path


def practice_with(folder, image):
    """An approved practice built by the program, with a figure to label in point 1.1. made from the picture."""
    import practice_docx
    from test_practice_puzzles import spec_with
    spec = spec_with({"diagrama_rotular": {"imagen": str(image), "pedido_docente": "use esta imagen", "rotulos": [{"nombre": "Monitor", "x": 0.3, "y": 0.4},
                                                                             {"nombre": "Teclado", "x": 0.75, "y": 0.6}]}})
    path = Path(folder) / "Práctica 1 RA1.docx"
    practice_docx.build(spec, str(path))
    return path


def deck_with(folder, image, content=True):
    """An approved deck: slide 1 with a decorative picture, then the picture (marked as content when `content`)."""
    import pptx_engine
    from pptx import Presentation
    from pptx.util import Inches
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    slide.shapes.add_picture(str(picture(folder, "adorno.png", shade=200)), Inches(6), Inches(1), width=Inches(2))
    pic = slide.shapes.add_picture(str(image), Inches(1), Inches(1), width=Inches(5))
    if content:
        pic._element.nvPicPr.cNvPr.set("title", pptx_engine.CONTENT_MARK)
    path = Path(folder) / "Presentación.pptx"
    prs.save(path)
    return path


THEMES = [("Seguridad de la información", "La confidencialidad protege los datos de miradas ajenas. La integridad evita "
           "cambios no autorizados. La disponibilidad mantiene el servicio. La autenticación comprueba quién entra. "
           "El cifrado vuelve ilegible un mensaje."),
          ("Redes", "Un enrutador une redes distintas. Un conmutador une equipos de una red local. La fibra óptica "
           "transmite con luz. El cable de cobre transmite con electricidad. Un punto de acceso da red inalámbrica.")]
CORR = {"tipo": "correspondencia", "instrumento": "Correspondencia", "ra": 1, "tema": "Seguridad de la información",
        "instruccion": "Relacione cada concepto con su descripción.",
        "filas": [["Confidencialidad", "Protege los datos de miradas ajenas"], ["Integridad", "Evita cambios no autorizados"],
                  ["Disponibilidad", "Mantiene el servicio"], ["Autenticación", "Comprueba quién entra"],
                  ["Cifrado", "Vuelve ilegible un mensaje"]]}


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

    def test_the_short_answer_prints_direct_questions_without_case_or_rubric(self):
        part = self.text[self.text.index("II Parte. Respuesta corta (3pts)"):self.text.index("III Parte. Respuesta "
                                                                                              "restringida (4pts)")]
        self.assertIn("1. Cite dos medios de transmisión. (2 pts)", part)
        self.assertFalse([t for t in part if t.startswith("Caso") or "Rúbrica" in t or "Criterio" in t])
        self.assertTrue(any(t.startswith("2. El equipo que une dos redes distintas se llama ____") and t.endswith("(1 pt)")
                            for t in part))

    def test_the_restricted_answer_prints_its_rubric_with_the_item(self):
        part = self.text[self.text.index("III Parte. Respuesta restringida (4pts)"):self.text.index("Distribución de puntos")]
        self.assertIn("Rúbrica de evaluación", part)
        from docx import Document
        tables = [[c.text for c in r.cells] for t in Document(str(self.out)).tables for r in t.rows]
        self.assertIn(["Explica la primera ventaja", "2"], tables)
        self.assertIn(["Total", "4"], tables)

    def test_answers_are_numbered_once_and_the_distribution_has_the_new_parts(self):
        sheet = self.text[self.text.index("Hoja de respuestas"):]
        for answer in ("a) Cable de cobre", "b) Fibra óptica", "2. Enrutador (también se acepta: Router)",
                       "a) Transmite a mayor velocidad."):
            self.assertIn(answer, sheet)
        self.assertFalse([t for t in sheet if t.startswith("1. 1.")])
        per_ra = exam_docx.Counter()
        for p in exam(SHORT, RESTRICTED)["partes"]:
            per_ra.update(exam_docx.ra_points(p))
        self.assertEqual(per_ra, {1: 2, 2: 5})   # the second short question belongs to RA 2


class LinesFollowTheAnswer(unittest.TestCase):
    def test_a_longer_expected_answer_gets_more_lines_from_one_to_five(self):
        # Beta nota 73: «si es una pregunta que se responde en una línea, con una línea basta [...] nunca más»
        self.assertEqual(exam_docx.written_lines("Sí"), 1)
        self.assertEqual(exam_docx.written_lines(["Uno", "Dos", "Tres", "Cuatro", "Cinco", "Seis", "Siete"]), 5)
        self.assertEqual(exam_docx.written_lines(["Uno", "Dos", "Tres"]), 3)
        long = "La fibra óptica transmite con luz, por eso no la afectan las interferencias eléctricas de motores cercanos."
        self.assertGreater(exam_docx.written_lines([long, long]), exam_docx.written_lines(["Luz", "Cobre"]))

    def test_a_completion_blank_is_as_long_as_its_answer(self):
        self.assertGreater(exam_docx.blank_length("Protocolo de control de transmisión"), exam_docx.blank_length("Red"))
        self.assertEqual(exam_docx.blank_length("Red"), 16)


class WayOuts(unittest.TestCase):
    def assert_way_out(self, bad, fix, wid, needle):
        """`bad` is refused with `wid` (and the build stops with `needle`); `fix(bad)` is that spec with the way out."""
        self.assertIn(wid, ids(bad))
        r, out = build(bad)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn(needle, r.stderr)
        fixed = fix(copy.deepcopy(bad))
        fixed["total"] = sum(exam_docx.part_points(p) for p in fixed["partes"])
        self.assertEqual(ids(fixed), set())
        r, _ = build(fixed)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_extipo_way_out(self):
        bad = dict(BASE, total=4, partes=[copy.deepcopy(SELECCION), dict(copy.deepcopy(SHORT), tipo="respuesta_breve")])
        r, _ = build(bad)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("«respuesta_breve»", r.stderr)
        bad["partes"][1]["tipo"] = "respuesta_corta"   # a type the message lists
        self.assertEqual(build(bad)[0].returncode, 0)

    def test_shortcase_way_out(self):
        for bad in (dict(SHORT, caso="Una soda vende almuerzos."), dict(SHORT, situacion=SCENARIO),
                    dict(SHORT, instruccion="Lea el CASO y responda."), with_item(SHORT, escenario=SCENARIO),
                    with_item(SHORT, puntaje=[["Escribe 2", 2]]), with_item(SHORT, puntos=2),
                    with_item(SHORT, pregunta="Según la rúbrica, cite dos medios de transmisión."),
                    dict(RESTRICTED, titulo="La soda"), dict(RESTRICTED, rubrica=[["Criterio", 4]]),
                    with_item(RESTRICTED, pregunta="Lea el caso anterior y explique dos ventajas.")):
            self.assertIn("shortcase", ids(exam(bad)), bad)

        def fix(spec):
            spec["partes"][0].pop("situacion")
            spec["partes"][0]["items"][0].pop("escenario")
            return spec
        self.assert_way_out(exam(with_item(dict(SHORT, situacion=SCENARIO), escenario=SCENARIO)), fix, "shortcase",
                            "«situacion»")
        ok = with_item(SHORT, pregunta="Cite dos medidas que se toman en caso de un corte de energía.")
        self.assertNotIn("shortcase", ids(exam(ok)))   # «en caso de» is not a case

    def test_shortfields_way_out(self):
        for bad in (dict(SHORT, items=[]), dict(SHORT, items=["Cite dos cosas."]), with_item(SHORT, respuesta=None),
                    with_item(SHORT, pregunta=None), with_item(SHORT, respuesta=["Cobre", ""])):
            self.assertIn("shortfields", ids(exam(bad)), bad)

        def fix(spec):
            spec["partes"][0]["items"] = [{"pregunta": "Cite dos cosas.", "respuesta": ["Cobre", "Fibra"]}]
            return spec
        self.assert_way_out(exam(dict(SHORT, items=["Cite dos cosas."])), fix, "shortfields", "texto suelto")

    def test_sentences_split_at_semicolons_and_unspaced_periods_but_not_abbreviations(self):
        self.assertEqual(exam_docx.sentences("Vende almuerzos; anota todo; ¿qué dos datos debe anotar?"), 3)
        self.assertEqual(exam_docx.sentences("Vende almuerzos.Anota todo.¿Qué dos datos debe anotar?"), 3)
        self.assertEqual(exam_docx.sentences("Cite dos dispositivos, p. ej. los de la capa 2, etc. según el Sr. Pérez."), 1)
        self.assertEqual(exam_docx.sentences("¿Cuál es la máscara 255.255.255.0 en decimal?"), 1)
        for case in ("Doña Marta vende almuerzos frente al colegio; anota todo en un cuaderno y no le cuadra; ¿qué dos "
                     "datos debe anotar?", "Doña Marta vende almuerzos.Anota todo en un cuaderno.No le cuadra.¿Qué dos "
                     "datos debe anotar?"):
            self.assertIn("shortlong", ids(exam(with_item(SHORT, pregunta=case, respuesta=["Fecha", "Cantidad"]))), case)

    def test_the_count_is_the_number_before_the_plural_noun(self):
        self.assertEqual(exam_docx.stated_count("En la versión 4 del protocolo IP, cite dos clases de direcciones."), 2)
        self.assertEqual(exam_docx.stated_count("¿Qué dos protocolos usa el puerto 80 de la capa 7?"), 2)
        self.assertIsNone(exam_docx.stated_count("¿Qué hace la capa 7?"))
        ok = with_item(SHORT, pregunta="En la versión 4 del protocolo IP, cite dos clases de direcciones.", respuesta=["A", "B"])
        self.assertNotIn("shortcount", ids(exam(ok)))

    def test_shortlong_way_out(self):
        disguised = with_item(SHORT, pregunta=SCENARIO + "¿Qué dos datos debería anotar además del precio?",
                              respuesta=["Fecha", "Cantidad"])
        self.assertIn("shortlong", ids(exam(disguised)))
        long = with_item(SHORT, pregunta="Cite dos medios de transmisión que una empresa pequeña con varias oficinas "
                                         "repartidas en distintos pisos de un mismo edificio podría usar para unir "
                                         "todos sus equipos de trabajo y sus impresoras compartidas sin perder velocidad.")
        self.assertIn("shortlong", ids(exam(long)))
        self.assertIn("shortlong", ids(exam(with_item(RESTRICTED, pregunta=SCENARIO + "Explique dos ventajas de anotar "
                                                                                      "en una hoja de cálculo."))))

        def fix(spec):   # one direct question, the situation left out
            spec["partes"][0]["items"][0]["pregunta"] = "Cite dos datos que conviene anotar en una venta, además del precio."
            return spec
        self.assert_way_out(exam(disguised), fix, "shortlong", "una sola pregunta directa")

    def test_a_situation_joined_with_commas_is_refused_and_a_direct_question_is_not(self):
        comma_case = ("Una soda anota en un cuaderno los almuerzos diarios que vende, nunca le cuadra la caja, ¿qué dos "
                      "datos debe anotar?")
        self.assertEqual((exam_docx.sentences(comma_case), len(comma_case.split())), (1, 21))
        for case in (comma_case, "Una tienda vende ropa por internet, recibe muchos pedidos, cite dos medios de pago."):
            problems = exam_docx.written_answer_problems(exam(with_item(SHORT, pregunta=case, respuesta=["A", "B"])))
            self.assertTrue(any("cuenta una situación antes de lo que pregunta" in why for _, why, _ in problems), case)
        for direct in ("En la versión 4 del protocolo IP, cite dos clases de direcciones.", "Cite dos medios de transmisión.",
                       "¿Qué dos protocolos usa el puerto 80 de la capa 7?", "Cuando una red crece, ¿qué dos equipos la dividen?",
                       "Cite dos medidas que se toman en caso de un corte de energía."):
            self.assertNotIn("shortlong", ids(exam(with_item(SHORT, pregunta=direct, respuesta=["A", "B"]))), direct)
        self.assertNotIn("shortlong", ids(exam(SHORT)))   # its sentence to complete

        def fix(spec):   # only the direct question
            spec["partes"][0]["items"][0]["pregunta"] = "¿Qué dos datos conviene anotar de cada almuerzo vendido?"
            return spec
        self.assert_way_out(exam(with_item(SHORT, pregunta=comma_case, respuesta=["Plato", "Precio"])), fix, "shortlong",
                            "cuenta una situación")

    def test_a_lead_in_that_only_refers_to_what_was_studied_is_a_direct_question(self):
        # Independent recheck at 6500069: «De acuerdo con lo estudiado…» tells no situation, characters nor data.
        for direct in ("De acuerdo con lo estudiado en la unidad sobre redes de área local, ¿cuáles son dos topologías "
                       "físicas?",
                       "Según lo visto en clase sobre el modelo OSI de redes LAN, cite dos capas.",
                       "Con base en lo estudiado en el tema de seguridad de la información, ¿qué dos principios existen?"):
            self.assertNotIn("shortlong", ids(exam(with_item(SHORT, pregunta=direct, respuesta=["A", "B"]))), direct)
        for situation in ("Doña Marta vende almuerzos frente al colegio, anota todo en un cuaderno y no le cuadra, ¿qué "
                          "dos datos debe anotar?",
                          "De acuerdo con lo estudiado, una soda anota sus ventas en un cuaderno, ¿qué dos datos le faltan?",
                          "Según lo visto en clase sobre la soda de Marta que vende 40 almuerzos, ¿qué dos datos anota?"):
            problems = exam_docx.written_answer_problems(exam(with_item(SHORT, pregunta=situation, respuesta=["A", "B"])))
            self.assertTrue(any("cuenta una situación antes de lo que pregunta" in why for _, why, _ in problems),
                            situation)

    def test_shortpoints_way_out(self):
        six = with_item(SHORT, pregunta="Cite seis medios.", respuesta=["a", "b", "c", "d", "e", "f"])
        self.assertIn("shortpoints", ids(exam(six)))
        for pts in (1, 20, True, 2.5, -1, "4"):
            self.assertIn("shortpoints", ids(exam(with_item(RESTRICTED, puntos=pts))), pts)

        def fix(spec):
            spec["partes"][0]["items"][0]["respuesta"] = ["a", "b", "c", "d", "e"]
            spec["partes"][0]["items"][0]["pregunta"] = "Cite cinco medios."
            return spec
        self.assert_way_out(exam(six), fix, "shortpoints", "como máximo 5")

    def test_shortend_way_out(self):
        for ending in ("El equipo que une dos redes se llama el", "La velocidad se mide en", "El enrutador ESTÁ",
                       "Los datos viajan SEGÚN", "La red que cubre una ciudad es…"):
            self.assertIn("shortend", ids(exam(with_item(SHORT, pregunta=ending, completar=True, respuesta="x"))), ending)
        self.assertIn("shortend", ids(exam(with_item(SHORT, completar=True))))   # two answers in one blank

        def fix(spec):
            spec["partes"][0]["items"][0]["pregunta"] = "La unidad de velocidad de una red se llama"
            return spec
        bad = exam(with_item(SHORT, pregunta="La velocidad se mide en", completar=True, respuesta="Bit por segundo"))
        self.assert_way_out(bad, fix, "shortend", "termina en «en»")

    def test_exlines_way_out(self):
        bad = exam(with_item(SHORT, lineas=7))
        self.assertIn("exlines", {i for _, _, i in exam_docx.line_problems(bad)})
        r, out = build(bad)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("van de 1 a 5", r.stderr)
        fixed = exam(with_item(SHORT, lineas=3))
        self.assertEqual(exam_docx.line_problems(fixed), [])
        r, _ = build(fixed)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_shortcount_way_out(self):
        self.assertIn("shortcount", ids(exam(with_item(SHORT, pregunta="Cite medios de transmisión."))))
        self.assertIn("shortcount", ids(exam(with_item(RESTRICTED, pregunta="Explique las ventajas de la fibra."))))
        self.assertIn("shortcount", ids(exam(with_item(SHORT, pregunta="Cite 12 medios."))))   # 12 is not 2
        wrong = exam(with_item(SHORT, pregunta="Cite tres medios de transmisión."))
        self.assertTrue(any("pide tres y «respuesta» trae 2" in why for _, why, _ in exam_docx.written_answer_problems(wrong)))
        for said in ("Cite dos medios.", "Cite 2 medios.", "CITE DOS MEDIOS.", "Cite los (2) medios."):
            self.assertNotIn("shortcount", ids(exam(with_item(SHORT, pregunta=said))), said)

        def fix(spec):
            spec["partes"][0]["items"][0]["pregunta"] = "Cite dos medios de transmisión."
            return spec
        self.assert_way_out(wrong, fix, "shortcount", "iguale el número")

    def test_restrverbs_way_out(self):
        for bad in ("Cite y explique dos ventajas de la fibra.", "Mencione y justifique dos ventajas.",
                    "Según su opinión, explique dos ventajas.", "¿QUÉ PIENSA USTED de las dos ventajas?",
                    "En su opinión, compare dos ventajas."):
            self.assertIn("restrverbs", ids(exam(with_item(RESTRICTED, pregunta=bad))), bad)

        def fix(spec):
            spec["partes"][0]["items"][0]["pregunta"] = "Explique dos ventajas de la fibra óptica."
            return spec
        self.assert_way_out(exam(with_item(RESTRICTED, pregunta="Cite y explique dos ventajas de la fibra.")), fix,
                            "restrverbs", "junta «cite»")

    def test_restrcriteria_way_out(self):
        for crit in (None, [["Explica", 3]], [["", 4]], [["A", 3], ["B", -1]], [["A", 2.0], ["B", 2.0]], [["A", True]]):
            self.assertIn("restrcriteria", ids(exam(with_item(RESTRICTED, criterios=crit))), crit)

        def fix(spec):
            spec["partes"][0]["items"][0]["criterios"] = [["Explica la primera ventaja", 2], ["Explica la segunda", 2]]
            return spec
        self.assert_way_out(exam(with_item(RESTRICTED, criterios=[["Explica", 3]])), fix, "restrcriteria", "suman 3")

    def test_excases_way_out(self):
        case = {"tipo": "caso", "instrumento": "Resolución de casos", "ra": 1, "instruccion": "Lea el caso y responda.",
                "titulo": "La soda", "texto": "Una soda anota sus pedidos en un cuaderno y pierde ventas cada semana.",
                "rubrica": [["Propone una mejora con los datos del caso", 2]],
                "items": [{"letra": "a", "pregunta": "¿Qué conviene anotar?", "puntos": 2, "respuesta": "Plato y precio."}]}

        def fix(spec):   # the second case becomes short answer
            spec["partes"][2] = copy.deepcopy(SHORT)
            return spec
        self.assert_way_out(exam(SELECCION, case, dict(case, titulo="El taller")), fix, "excases", "como máximo un caso")


class Correspondences(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp()
        self.material = [str(antologia(self.folder, THEMES))]

    def test_excorr_way_out(self):
        three = exam(SELECCION, CORR, CORR, CORR, material_aprobado=self.material)
        self.assertIn("excorr", ids(three))
        six = exam(SELECCION, dict(CORR, filas=CORR["filas"] + [["Firewall", "Filtra el tráfico"]]),
                   material_aprobado=self.material)
        self.assertIn("excorr", ids(six))

        def fix(spec):
            spec["partes"] = spec["partes"][:3]   # two correspondences at most
            return spec
        WayOuts.assert_way_out(self, three, fix, "excorr", "como máximo 2")

    def test_two_correspondences_of_one_topic_each_pass(self):
        redes = dict(CORR, tema="2. Redes", filas=[["Enrutador", "Une redes distintas"], ["Conmutador", "Une equipos"],
                                                   ["Fibra óptica", "Transmite con luz"]])
        spec = exam(SELECCION, CORR, redes, material_aprobado=self.material)
        self.assertEqual(ids(spec), set())
        self.assertEqual(build(spec)[0].returncode, 0)

    def test_excorrtema_way_out(self):
        mixed = dict(CORR, filas=CORR["filas"][:3] + [["Enrutador", "Une redes distintas"], ["Conmutador", "Une equipos"]])
        bad = exam(SELECCION, mixed, material_aprobado=self.material)
        self.assertTrue(any("«Enrutador» no aparece en el tema «Seguridad de la información»" in why
                            for _, why, _ in exam_docx.instrument_problems(bad)))
        self.assertIn("excorrtema", ids(exam(SELECCION, dict(CORR, tema=None), material_aprobado=self.material)))
        self.assertIn("excorrtema", ids(exam(SELECCION, dict(CORR, tema="Bases de datos"), material_aprobado=self.material)))
        self.assertIn("excorrtema", ids(exam(SELECCION, CORR)))   # no Antología to check against

        def fix(spec):   # split it in two, one per topic
            spec["partes"][1]["filas"] = CORR["filas"][:3]
            spec["partes"].append(dict(copy.deepcopy(CORR), tema="Redes", filas=[["Enrutador", "Une redes distintas"],
                                                                                 ["Conmutador", "Une equipos"]]))
            return spec
        WayOuts.assert_way_out(self, bad, fix, "excorrtema", "no aparece en el tema")

    def test_the_topic_check_reads_whole_words_with_plurals_and_skips_a_summary(self):
        plural = dict(CORR, tema="Redes", filas=[["Enrutadores", "Unen redes"], ["Fibras ópticas", "Transmiten con luz"]])
        self.assertNotIn("excorrtema", ids(exam(SELECCION, plural, material_aprobado=self.material)))
        part_word = dict(CORR, tema="Redes", filas=[["Red", "Une equipos"], ["Luz", "Viaja por la fibra"]])
        self.assertNotIn("excorrtema", ids(exam(SELECCION, part_word, material_aprobado=self.material)))
        inside = dict(CORR, tema="Redes", filas=[["Ruta", "x"], ["Enrutador", "Une redes distintas"]])   # «ruta» ⊄ «enrutador»
        problems = exam_docx.instrument_problems(exam(SELECCION, inside, material_aprobado=self.material))
        self.assertTrue(any("«Ruta» no aparece" in why for _, why, _ in problems))
        two_words = dict(CORR, tema="Redes", filas=[["Fibra plástica", "x"], ["Enrutador", "Une redes"]])
        problems = exam_docx.instrument_problems(exam(SELECCION, two_words, material_aprobado=self.material))
        self.assertTrue(any("«Fibra plástica» no aparece" in why and "la Antología dice" in why for _, why, _ in problems))
        from docx import Document
        summary = Document()
        summary.core_properties.title = "Resumen - Redes"
        summary.add_heading("1. Redes", level=1)
        summary.add_paragraph("Resumen breve.")
        summary.save(Path(self.folder) / "Resumen.docx")
        first = [str(Path(self.folder) / "Resumen.docx")] + self.material
        self.assertNotIn("excorrtema", ids(exam(SELECCION, plural, material_aprobado=first)))

    def test_the_real_antologia_gives_its_theme_sections(self):
        from test_anthology_docx import build as build_antologia
        r, out = build_antologia()
        self.assertEqual(r.returncode, 0, r.stderr)
        sections = exam_docx.antologia_sections({"material_aprobado": [str(out)]})
        self.assertEqual(sorted(sections), ["conceptos de red", "topologias"])
        self.assertIn("enlaces", sections["conceptos de red"])


class PicturesFromTheSource(unittest.TestCase):
    """creator, 2026-11-24: the exam's picture exists in the deck or a practice («no se la debe sacar de los huevos») and
    is one whose parts are the knowledge measured, never a decorative slide picture: the program takes it itself."""

    def setUp(self):
        self.folder = tempfile.mkdtemp()
        self.shown = picture(self.folder, "partes.png")
        self.deck = str(deck_with(self.folder, self.shown))
        self.practice = str(practice_with(self.folder, self.shown))

    def part(self, **source):
        return {"tipo": "identificacion", "instrumento": "Identificación", "ra": 1, "fuente": source,
                "marcas": [[0.3, 0.4], [0.75, 0.6]],
                "instruccion": "Escriba el nombre de cada parte numerada.", "respuestas": ["Monitor", "Teclado"]}

    def exam_with(self, part, material=None):
        return exam(SELECCION, part, material_aprobado=[self.deck, self.practice] if material is None else material)

    def problems(self, spec):
        return [why for _, why, i in exam_docx.instrument_problems(spec) if i in ("exseen", "exmarks")]

    def printed(self, spec):
        import io
        from docx import Document
        from PIL import Image
        r, out = build(spec)
        self.assertEqual(r.returncode, 0, r.stderr)
        doc = Document(str(out))
        blob = doc.inline_shapes[0]._inline.graphic.graphicData.pic.blipFill.blip.embed
        return Image.open(io.BytesIO(doc.part.related_parts[blob].blob)).convert("L")

    def test_identification_never_prints_a_list_of_names_to_choose_from(self):
        """Note 81 (creator, 2026-11-19): «Mejor saquemos la dificultad como parámetro, y que todos los examenes sean de
        nivel intermedio»: the list of names, given only at easy difficulty, is never printed, even if a spec has one."""
        from docx import Document
        part = dict(self.part(archivo=self.deck, diapositiva=1, imagen=2),
                    pregunta_lista="Elija los nombres de esta lista:", lista=["Monitor", "Teclado", "Ratón"])
        r, out = build(self.exam_with(part))
        self.assertEqual(r.returncode, 0, r.stderr)
        doc = Document(str(out))
        text = " ".join(p.text for p in doc.paragraphs)
        cells = " ".join(c.text for t in doc.tables for row in t.rows for c in row.cells)
        self.assertNotIn("Elija los nombres de esta lista", text)
        self.assertNotIn("Ratón", text + cells)

    def test_a_content_picture_of_the_deck_is_taken_from_the_slide_with_the_programs_markers(self):
        spec = self.exam_with(self.part(archivo=self.deck, diapositiva=1, imagen=2))
        self.assertEqual(ids(spec), set())
        image = self.printed(spec)
        w, h = image.size
        self.assertLess(image.getpixel((int(0.3 * w) + 10, int(0.4 * h))), 60)   # a marker the program drew
        self.assertEqual(image.getpixel((5, 5)), 255)                            # the deck's picture, white corner

    def test_the_figure_to_label_of_a_practice_is_taken_as_printed_there_with_its_numbers_and_answers(self):
        # creator, 2026-11-24: «lo que ya existe se sabe que existe y se usa tal cual, nada de copias ni trucos raros»
        import io
        from docx import Document
        from PIL import Image
        part = self.part(archivo=self.practice, punto="1.1.")
        del part["marcas"], part["respuestas"]
        spec = self.exam_with(part)
        spec["total"] = 3
        self.assertEqual(ids(spec), set())
        printed = Document(self.practice)
        first = printed.inline_shapes[0]._inline.graphic.graphicData.pic.blipFill.blip.embed
        as_printed = Image.open(io.BytesIO(printed.part.related_parts[first].blob)).convert("L")
        self.assertEqual(list(self.printed(spec).getdata()), list(as_printed.getdata()))
        self.assertEqual(exam_docx.identification_answers(spec["partes"][1]), ["Monitor", "Teclado"])
        r, out = build(spec)
        sheet = paragraphs(out)[paragraphs(out).index("Hoja de respuestas"):]
        self.assertIn("1. Monitor", sheet)
        self.assertIn("2. Teclado", sheet)
        with zipfile.ZipFile(self.practice) as z:   # the practice keeps no hidden copy of the picture without numbers
            media = [z.read(n) for n in z.namelist() if n.startswith("word/media/")]
        self.assertNotIn(Path(self.shown).read_bytes(), media)

    def test_a_practice_figure_brings_no_markers_nor_answers_of_its_own(self):
        part = self.part(archivo=self.practice, punto="1.1.")
        problems = self.problems(self.exam_with(part))
        self.assertTrue(any("ya trae sus números y sus respuestas: quite «marcas» y «respuestas»" in w for w in problems))

    def test_exseen_way_out(self):
        bad = self.exam_with(self.part(archivo=self.deck, diapositiva=1, imagen=1))   # the decorative picture

        def fix(spec):   # the content picture of the same slide
            spec["partes"][1]["fuente"]["imagen"] = 2
            return spec
        WayOuts.assert_way_out(self, bad, fix, "exseen", "es decorativa")

    def test_each_wrong_source_gets_its_own_message(self):
        cases = [(self.part(archivo=self.deck, diapositiva=1, imagen=1), "la imagen 1 de la diapositiva 1 es decorativa"),
                 (self.part(archivo=self.deck, diapositiva=3, imagen=1), "tiene 1 diapositivas y no hay diapositiva 3"),
                 (self.part(archivo=self.deck, diapositiva=1, imagen=5), "tiene 2 imagen(es) y no hay imagen 5"),
                 (self.part(archivo=self.practice, punto="2.1."), "no tiene una figura para rotular (puntos con "
                                                                   "figura para rotular: 1.1)"),
                 (self.part(), "no dice de dónde sale su imagen"),
                 (dict(self.part(archivo=self.deck, diapositiva=1, imagen=2), imagen=str(self.shown)), "trae «imagen»")]
        for part, needle in cases:
            self.assertTrue(any(needle in why for why in self.problems(self.exam_with(part))), needle)
        outside = self.exam_with(self.part(archivo=self.deck, diapositiva=1, imagen=2), material=[self.practice])
        self.assertTrue(any("«Presentación.pptx» no está en «material_aprobado»" in why for why in self.problems(outside)))
        from docx import Document
        doc = Document()
        doc.add_heading("1. Tema", level=1)
        doc.save(Path(self.folder) / "Antología.docx")
        book = str(Path(self.folder) / "Antología.docx")
        spec = self.exam_with(self.part(archivo=book, punto="1.1."), material=[book])
        self.assertTrue(any("no es la presentación ni una práctica" in why for why in self.problems(spec)))

    def test_exmarks_way_out(self):
        part = self.part(archivo=self.deck, diapositiva=1, imagen=2)
        cases = [(dict(part, marcas=[[0.3, 0.4]]), "tiene 1 marcas y 2 respuestas"),
                 (dict(part, marcas=[[0.3, 0.4], [1.2, 0.6]]), "la marca 2 (1.2, 0.6) queda fuera de la imagen"),
                 (dict(part, marcas=[[0.3, 0.4], "abajo"]), "la marca 2 no es una posición [x, y]"),
                 (dict(part, marcas=None), "le faltan las posiciones de sus partes")]
        for bad, needle in cases:
            problems = self.problems(self.exam_with(bad))
            self.assertEqual(len([w for w in problems if needle in w]), 1, (needle, problems))
        bad = self.exam_with(cases[1][0])

        def fix(spec):   # the marker moved inside the picture
            spec["partes"][1]["marcas"][1] = [0.75, 0.6]
            return spec
        WayOuts.assert_way_out(self, bad, fix, "exmarks", "queda fuera de la imagen")


class TeacherAskedPicture(unittest.TestCase):
    """creator, 2026-11-26 (L85): «las imágenes que el docente sube solo se toman en cuenta para práctica o examen si lo
    pide explícitamente, nunca se toman en cuenta por default»; and L61: «el docente puede pedirlo explicito, quiero que
    la imagen de la diapositiva X sea evaluada y debemos tener la capacidad de hacerlo»."""

    def setUp(self):
        self.folder = tempfile.mkdtemp()
        self.shown = picture(self.folder, "partes.png")
        self.deck = str(deck_with(self.folder, self.shown, content=False))   # picture 2 is not marked as content

    def part(self, request=None, deck=None, slide=1, image=2):
        source = {"archivo": deck or self.deck, "diapositiva": slide, "imagen": image}
        if request is not None:
            source["pedido_docente"] = request
        return {"tipo": "identificacion", "instrumento": "Identificación", "ra": 1, "fuente": source,
                "marcas": [[0.3, 0.4], [0.75, 0.6]],
                "instruccion": "Escriba el nombre de cada parte numerada.", "respuestas": ["Monitor", "Teclado"]}

    def exam_with(self, part, decks=None):
        return exam(SELECCION, part, material_aprobado=decks or [self.deck])

    def problems(self, spec):
        return [(why, i) for _, why, i in exam_docx.instrument_problems(spec) if i.startswith("ex")]

    def test_an_unmarked_picture_is_never_used_by_default_and_is_used_when_the_teacher_asks_for_it(self):
        refused = self.problems(self.exam_with(self.part()))
        self.assertTrue(any("la imagen 2 de la diapositiva 1 es decorativa" in w and "«pedido_docente»" in w
                            for w, _ in refused), refused)
        for words in ("Quiero que la imagen 2 de la diapositiva 1 sea evaluada.",
                      "Evalúen la segunda imagen de la primera diapositiva",
                      "quiero que la imagen de la diapositiva uno sea evaluada"):
            spec = self.exam_with(self.part(words))
            self.assertEqual(self.problems(spec), [], words)
        r, _ = build(self.exam_with(self.part("Quiero que la imagen 2 de la diapositiva 1 sea evaluada.")))
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_exrequest_way_out(self):
        cases = [("Quiero que la imagen de la diapositiva 3 sea evaluada.", "pide la diapositiva 3 y «fuente» usa la 1"),
                 ("Quiero evaluar la imagen 1 de la diapositiva 1.", "pide la imagen 1 y «fuente» usa la imagen 2"),
                 ("Quiero que esa imagen sea evaluada.", "no dice de qué diapositiva"),
                 ("  ", "va con las palabras del docente"),
                 (["imagen 2"], "va con las palabras del docente")]
        for words, needle in cases:
            problems = self.problems(self.exam_with(self.part(words)))
            self.assertTrue(any(needle in w and i == "exrequest" for w, i in problems), (needle, problems))
        bad = self.exam_with(self.part(cases[0][0]))

        def fix(spec):   # the picture the teacher's words name
            spec["partes"][1]["fuente"]["pedido_docente"] = "Quiero que la imagen 2 de la diapositiva 1 sea evaluada."
            return spec
        WayOuts.assert_way_out(self, bad, fix, "exrequest", "pide la diapositiva 3")

    def test_a_marked_picture_needs_no_request_and_a_wrong_request_is_still_refused(self):
        marked = str(deck_with(tempfile.mkdtemp(), self.shown))
        self.assertEqual(self.problems(self.exam_with(self.part(deck=marked), [marked])), [])
        wrong = self.part("La imagen de la diapositiva 4.", deck=marked)
        self.assertIn("exrequest", {i for _, i in self.problems(self.exam_with(wrong, [marked]))})

    def test_expicture_way_out(self):
        # The program's own analysis of a picture asked for: one it cannot open (a vector EMF) is refused plainly.
        import pptx_engine
        from pptx import Presentation
        from pptx.util import Inches
        prs = Presentation()
        for image in (picture(self.folder, "vector.png", shade=30), self.shown):   # two image parts, not one shared
            pic = prs.slides.add_slide(prs.slide_layouts[6]).shapes.add_picture(str(image), Inches(1), Inches(1),
                                                                                 width=Inches(5))
            pic._element.nvPicPr.cNvPr.set("title", pptx_engine.CONTENT_MARK)
        first = prs.slides[0].shapes[0]
        first.part.related_part(first._element.blipFill.blip.rEmbed)._blob = b"\x01\x00\x00\x00" + b"\x00" * 36 + b" EMF"
        deck = str(Path(tempfile.mkdtemp()) / "Presentación.pptx")
        prs.save(deck)
        bad = self.exam_with(self.part(deck=deck, image=1), [deck])
        problems = self.problems(bad)
        self.assertTrue(any("la imagen 1 de la diapositiva 1 está en un formato que el programa no puede abrir" in w
                            and i == "expicture" for w, i in problems), problems)
        asked = self.exam_with(self.part("La imagen de la diapositiva 1.", deck=deck, image=1), [deck])
        self.assertIn("expicture", {i for _, i in self.problems(asked)})

        def fix(spec):   # another picture marked as content
            spec["partes"][1]["fuente"]["diapositiva"] = 2
            return spec
        WayOuts.assert_way_out(self, bad, fix, "expicture", "no puede abrir")


class FiguresMadeWithShapes(unittest.TestCase):
    """creator, 2026-11-24: a figure made with shapes (an ER model, a UML diagram, a flowchart), made by the plugin or by
    the teacher, used as it is in the deck, redrawn black on white; some boxes emptied with a letter, or arrows with a
    letter, and the answers on lines below the figure («no en la figura, sino en lineas abajo»)."""

    def setUp(self):
        from test_figure_render import engine_deck, er_deck, flow_deck
        self.folder = tempfile.mkdtemp()
        self.er, self.flow = str(er_deck(self.folder)), str(flow_deck(self.folder))
        self.engine = str(engine_deck(self.folder))

    def part(self, deck=None, slide=1, letters=None, **extra):
        return dict({"tipo": "identificacion", "instrumento": "Identificación", "ra": 1,
                     "fuente": {"archivo": deck or self.er, "diapositiva": slide, "figura": True},
                     "instruccion": "La figura es el modelo entidad-relación visto en clase. Escriba qué va en cada letra.",
                     "letras": letters if letters is not None else [
                         {"elemento": "CLIENTE", "forma": "caja"},
                         {"elemento": "realiza", "forma": "flecha", "respuesta": "Relación"},
                         {"elemento": "total"}]}, **extra)

    def exam_with(self, part):
        return exam(SELECCION, part, material_aprobado=[self.er, self.flow, self.engine])

    def problems(self, spec, wid):
        return [why for _, why, i in exam_docx.instrument_problems(spec) if i == wid]

    def test_the_figure_prints_with_letters_and_answer_lines_and_the_answer_sheet_shows_it_whole(self):
        from docx import Document
        spec = self.exam_with(self.part())
        self.assertEqual(spec["total"], 4)   # one point per letter, plus the multiple choice
        r, out = build(spec)
        self.assertEqual(r.returncode, 0, r.stderr)
        texts = paragraphs(out)
        sheet = texts.index("Hoja de respuestas")
        for letter in "ABC":
            self.assertTrue(any(t.startswith(f"{letter}: ____") for t in texts[:sheet]), letter)
        self.assertIn("A: CLIENTE", texts[sheet:])
        self.assertIn("B: Relación", texts[sheet:])
        self.assertIn("C: total", texts[sheet:])
        self.assertEqual(len(Document(str(out)).inline_shapes), 2)   # the student's figure and the teacher's

    def test_a_figure_built_by_the_plugins_deck_engine(self):
        spec = self.exam_with(self.part(self.engine, letters=[{"elemento": "Prototipo"}, {"elemento": "Validación"}]))
        r, out = build(spec)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("B: Validación", paragraphs(out))

    def test_a_missing_or_changed_figure_is_refused_never_invented(self):
        from pptx import Presentation
        from pptx.util import Inches
        cases = [(self.part(slide=9), "no hay diapositiva 9"),
                 (dict(self.part(), fuente={"archivo": self.er, "diapositiva": 1, "figura": 3}),
                  "tiene 0 grupo(s) de formas y no hay grupo 3")]
        for part, needle in cases:
            self.assertTrue(any(needle in w for w in self.problems(self.exam_with(part), "exseen")), needle)
        prs = Presentation(self.er)   # the teacher replaced the figure with a text
        tree = prs.slides[0].shapes._spTree
        for el in [e for e in tree if e.tag.endswith(("}sp", "}cxnSp"))]:
            tree.remove(el)
        prs.slides[0].shapes.add_textbox(Inches(1), Inches(1), Inches(4), Inches(1)).text_frame.text = "Texto"
        prs.save(self.er)
        problems = self.problems(self.exam_with(self.part()), "exseen")
        self.assertTrue(any("la diapositiva 1 no tiene una figura hecha con formas" in w for w in problems), problems)

    def test_exfigure_way_out(self):
        bad = self.exam_with(self.part(self.flow, 2))   # a curved connector, a freeform and a cloud

        def fix(spec):   # another figure of the approved deck that can be redrawn
            spec["partes"][1]["fuente"] = {"archivo": self.er, "diapositiva": 1, "figura": True}
            return spec
        WayOuts.assert_way_out(self, bad, fix, "exfigure", "un conector curvo")
        tight = self.exam_with(self.part(self.flow, 4, letters=[{"elemento": "Inicio"}]))
        self.assertTrue(any("no entra completo en su caja" in w for w in self.problems(tight, "exfigure")))

    def test_exletters_way_out(self):
        bad = self.exam_with(self.part(letters=[{"elemento": "FACTURA"}, {"elemento": "PEDIDO"}]))

        def fix(spec):   # a box the figure really has
            spec["partes"][1]["letras"][0]["elemento"] = "CLIENTE"
            return spec
        WayOuts.assert_way_out(self, bad, fix, "exletters", "no hay una caja con el texto «FACTURA»")

    def test_an_arrow_needs_no_answer_its_box_is_emptied_and_its_text_is_the_answer(self):
        self.assertEqual(self.problems(self.exam_with(self.part(letters=[{"elemento": "realiza", "forma": "flecha"}])),
                                       "exletters"), [])

    def test_each_wrong_letter_gets_its_own_message(self):
        cases = [([{"elemento": "PEDIDO"}, {"elemento": "pedido"}], "las letras A y B señalan la misma caja"),
                 ([{"elemento": "PEDIDO", "forma": "círculo"}], "tiene «forma» «círculo»"),
                 ([], "le faltan las letras")]
        for letters, needle in cases:
            problems = self.problems(self.exam_with(self.part(letters=letters)), "exletters")
            self.assertTrue(any(needle in w for w in problems), (needle, problems))
        marked = self.exam_with(self.part(marcas=[[0.3, 0.4]]))
        self.assertTrue(any("no lleva «marcas»" in w for w in self.problems(marked, "exletters")))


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
