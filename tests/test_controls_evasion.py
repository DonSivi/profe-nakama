"""Every control checks the idea in every form it can be written, and its test tries hard to slip past it (creator,
2026-11-20: «me preocupa eso de que se salten las reglas tan facil, que con un "tres" ya no valga para "3"... o sea,
eso no lo haría ni un niño bobo… hacés que sirva solo un único camino»; plan: «Cada control revisa la idea en todas
sus formas, y su prueba intenta esquivarlo.»).

For each control: a list of evasion attempts that must be caught (digits and number words, accents and none, capitals,
singular and plural, extra spaces, punctuation, line breaks, non-breaking and invisible spaces, the finite synonyms of
the idea), and correct texts that must still pass (no false rejections). The shared reading is text_forms.py.

Run: PROFE_NAKAMA_NO_REPORTS=1 PYTHONPATH=<python components> python3 -m unittest discover -s tests
"""
import os
os.environ["PROFE_NAKAMA_NO_REPORTS"] = "1"   # no test ever reaches the creator's form
import copy
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "plugins" / "profe-nakama" / "scripts"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(ROOT / "tests"))

from docx import Document  # noqa: E402
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT  # noqa: E402

import content_checks as cc  # noqa: E402
import practice_docx as pd  # noqa: E402
import text_forms as tf  # noqa: E402

NBSP, ZW, NL = " ", "​", "\n"


def decomposed(text):
    """The same text with its accents as separate marks, as macOS may store it."""
    import unicodedata
    return unicodedata.normalize("NFD", text)


class Evasion(unittest.TestCase):
    """Helpers: `caught(control, texts)` fails naming every text the control lets through; `clean(...)` fails naming
    every correct text it rejects."""

    def caught(self, control, texts):
        missed = [t for t in texts if not control(t)]
        self.assertEqual(missed, [], "evasions that slipped past the control")

    def clean(self, control, texts):
        wrong = [t for t in texts if control(t)]
        self.assertEqual(wrong, [], "correct texts the control rejects")


# ---------------------------------------------------------------- the shared reading
class Reading(unittest.TestCase):
    def test_every_spelling_folds_to_the_same_text(self):
        same = ["grupos de tres", "GRUPOS DE TRES", "Grupos  de   tres", f"grupos{NBSP}de{NBSP}tres",
                f"grupos{NL}de\ttres", f"gru{ZW}pos de tres", "grupos de trés", decomposed("grupos de trés"),
                "grupos de tres  "]
        self.assertEqual({tf.fold(t) for t in same}, {"grupos de tres"})

    def test_numbers_in_digits_and_words_have_one_value(self):
        for token, value in (("3", 3), ("tres", 3), ("TRÉS", 3), ("３", 3), ("veintitrés", 23), ("treinta y dos", 32),
                             ("un", 1), ("una", 1), ("diez", 10), ("dieciséis", 16), ("veinte", 20), ("cien", 100)):
            self.assertEqual(tf.number_value(token), value, token)
        self.assertIsNone(tf.number_value("grupo"))

    def test_ordinals_in_any_form(self):
        for token, value in (("undécimo", 11), ("Undecimo", 11), ("décimo segundo", 12), ("duodécima", 12),
                             ("sétimo", 7), ("séptimo", 7), ("11.°", 11), ("3er", 3), ("primera", 1)):
            self.assertEqual(tf.ordinal_value(token), value, token)

    def test_quote_returns_the_original_words(self):
        import re
        r = tf.Reading(f"Trabajo en GRUPOS{NBSP}de{NL}TRÉS")
        m = re.search(r"grupos[\W_]+de[\W_]+tres", r.text)
        self.assertEqual(r.quote(m), f"GRUPOS{NBSP}de{NL}TRÉS")

    def test_keys_ignore_accents_capitals_spaces_and_punctuation(self):
        self.assertEqual(tf.key("  Repostería,  por encargo! "), tf.key("reposteria por encargo"))
        self.assertNotEqual(tf.key("Repostería"), tf.key("Panadería"))


# ---------------------------------------------------------------- stated: practice and project directions
class StatedGroups(Evasion):
    """practice_docx.stated_groups (used by practice and project): the directions never say how many groups, and say
    the members only as the teacher's distribution gives them (nota 82); without a distribution, no count at all.
    Note 82 also showed the evasion: «Trabajo en grupos de tres estudiantes» slipped past with the word."""

    def test_every_way_to_say_the_numbers_is_caught(self):
        self.caught(pd.stated_groups, [
            "Trabajo en grupos de 3 estudiantes.", "Trabajo en grupos de tres estudiantes.",
            "Trabajo en grupos de TRES estudiantes.", "Trabajo en grupos de trés estudiantes.",
            f"Trabajo en grupos{NBSP}de{NBSP}tres.", f"Trabajo en grupos de{NL}tres.", f"grupos de t{ZW}res",
            "Trabajen en grupos de: tres.", "Trabajen en grupos de (3).", "Trabajen en grupos de «tres».",
            "Trabajen en grupos de 3-4 personas.", "Trabajen en grupos de tres o cuatro.",
            "Trabajen en grupos de entre tres y cuatro estudiantes.", "Grupos de hasta cuatro integrantes.",
            "Grupos de máximo 4.", "Formen grupos de un máximo de cinco personas.", "Grupos de no más de cuatro.",
            "Trabajen en un grupo de cuatro.", "Equipos de cuatro.", "Subgrupos de 2.", "Trabajen en 3 grupos.",
            "Trabajen en tres grupos.", "Se forman cinco equipos.", "Cada grupo tiene 4 integrantes.",
            "Cada grupo tiene cuatro integrantes.", "Cada grupo con cuatro miembros.", "cuatro INTEGRANTES por grupo",
            "Tres estudiantes por grupo.", "3 personas por equipo.", "Tres alumnos en cada grupo.",
            "Cuatro por grupo.", "Grupos conformados por tres estudiantes.", "Equipos integrados por 4 personas.",
            "Grupos formados de cinco estudiantes.", "Trabajen en parejas.", "Trabajen en pareja.",
            "Trabajen en tríos.", "Trabajen en trios.", "Trabajen por parejas.", "Trabajen en ternas.",
            "Trabajen de a tres.", "Trabajen de a dos.", "Trabajen en grupos de dieciséis.",
            "Trabajen en grupos de veintiún estudiantes.", decomposed("Trabajen en grupos de trés."),
            "GRUPOS DE 3", "grupos de ３",
        ])

    def test_directions_without_the_numbers_pass(self):
        self.clean(pd.stated_groups, [
            "Trabajen en los grupos que indique la persona docente.",
            "La persona docente indica los grupos y sus integrantes.",
            "A cada grupo se le asignará un tema distinto.",
            "Cada grupo responde 2 preguntas de la persona docente.",
            "Un integrante del grupo presenta el trabajo.", "Una persona del grupo expone.",
            "Parte 1: el grupo investiga el negocio que le fue asignado.",
            "El grupo entrega el trabajo en 3 días.", "Cada grupo presenta en 10 minutos.",
            "Respondan las 4 preguntas en grupo.", "Asocien cada concepto con su pareja.",
            "Grupo 1: la soda.", "Lean el caso de su grupo y respondan los puntos 1.1 a 1.3.",
            "Entreguen el trabajo en grupo el día 3.",
            "Respondan los puntos 1 y 2. Grupos que terminen antes ayudan a otros.",
            "Respondan 3 preguntas por grupo.",
        ])

    def test_the_project_uses_the_same_control(self):
        import project_docx
        from test_way_outs import PROJECT   # distribution: one group of 3
        s = copy.deepcopy(PROJECT)
        for wrong in ("Trabajo en grupos de cuatro estudiantes.", "Trabajo en grupos de 4 estudiantes.",
                      "Trabajo en parejas.", "Trabajen en tres grupos."):
            s["indicaciones"] = [wrong]
            self.assertTrue(any("la persona docente" in p for p in project_docx.group_problems(s)), wrong)
        for right in ("Trabajo en grupos de 3 estudiantes.", "Trabajo en grupos de tres estudiantes.",
                      "Trabajen en los grupos que indique la persona docente."):
            s["indicaciones"] = [right]
            self.assertEqual(project_docx.group_problems(s), [], right)

    def test_the_distributions_member_count_passes_in_any_spelling(self):
        # creator, nota 82: «La primera indicación cámbiala a "Trabajo en grupos de 3 estudiantes" que fue lo que
        # definimos»
        for sizes, said in (
                ([3], "Trabajo en grupos de 3 estudiantes."), ([3], "Trabajo en grupos de tres estudiantes."),
                ([3, 3], "Trabajo en grupos de TRES estudiantes."), ([3], f"Trabajo en grupos{NBSP}de{NL}trés."),
                ([3], "Cada grupo tiene tres integrantes."), ([3], "Tres estudiantes por grupo."),
                ([3], "Trabajen en tríos."), ([2, 2, 2], "Trabajen en parejas."), ([2], "Trabajen de a dos."),
                ([3, 3, 4], "Trabajo en grupos de 3 o 4 estudiantes."), ([3, 3, 4], "Grupos de tres a cuatro."),
                ([4, 3], "Grupos de entre tres y cuatro integrantes.")):
            self.assertEqual(pd.stated_groups(said, sizes), [], (sizes, said))

    def test_a_count_that_differs_from_the_distribution_is_refused_in_any_spelling(self):
        for sizes, said in (
                ([3], "Trabajo en grupos de cuatro estudiantes."), ([3], "Trabajo en grupos de 4 estudiantes."),
                ([3], "Trabajo en grupos de CUATRO."), ([3], f"Trabajo en grupos de{NBSP}cuatro."),
                ([3], decomposed("Trabajo en grupos de dós.")), ([3], "Grupos de dos o tres."),
                ([3], "Trabajen en parejas."), ([3], "Cuatro integrantes por grupo."), ([3], "Trabajen de a dos."),
                ([3], "Grupos conformados por cuatro estudiantes."), ([3], "Trabajen en cuartetos."),
                ([3, 3, 4], "Trabajo en grupos de 3 estudiantes."), ([3, 3, 4], "Trabajo en grupos de cuatro."),
                ([3], "Trabajen en tres grupos."), ([3], "Formen 5 grupos de 3."), ([3], "Se forman cinco equipos.")):
            self.assertTrue(pd.stated_groups(said, sizes), (sizes, said))

    def test_stated_way_out(self):
        # the way out (way-outs.md «stated»): the distribution's member count, in any spelling, or the teacher gives them
        import project_docx
        from test_way_outs import PROJECT
        s = copy.deepcopy(PROJECT)
        s["indicaciones"] = ["Trabajo en grupos de cuatro estudiantes."]
        self.assertTrue(project_docx.group_problems(s))
        for way_out in ("Trabajo en grupos de 3 estudiantes.", "Trabajen en los grupos que indique la persona docente."):
            s["indicaciones"] = [way_out]
            self.assertEqual(project_docx.group_problems(s), [], way_out)
        from test_practice_checks import group_spec   # sizes 3, 3 and 4
        self.assertTrue(pd.group_problems(group_spec(said="Trabajo en grupos de tres estudiantes.")))
        self.assertEqual(pd.group_problems(group_spec(said="Trabajo en grupos de 3 o 4 estudiantes.")), [])

    def test_the_message_quotes_the_teachers_words(self):
        self.assertIn("«grupos de tres»", pd.stated_groups("Trabajo en grupos de tres estudiantes.")[0])


# ---------------------------------------------------------------- draw: practice, project and exam
class Drawing(Evasion):
    """practice_docx.drawing_requests: never an activity that depends on drawing; labelling a given diagram is
    allowed (creator, 2026-10-25)."""

    @staticmethod
    def asks(text):
        return pd.drawing_requests({"partes": [{"instruccion": text}]})

    def test_every_way_to_ask_to_draw_is_caught(self):
        self.caught(self.asks, [
            "Dibuje el plano.", "DIBUJE el plano.", "Dibújelo en su cuaderno.", "Dibújenlo.", "Dibujen la red.",
            "Debe dibujarlo.", "Van a dibujarla.", "Dibujá el plano.", "Dibujes el plano.", "Dibujemos el plano.",
            "Represéntelo dibujando la red.", decomposed("Dibújelo."), f"Di{ZW}buje el plano.",
            "Haga un boceto del local.", "Hagan bocetos.", "Bosqueje la red.", "Haga un bosquejo.",
            "Esboce el diagrama.", "Haga un esbozo.", "Haga un croquis del local.", "Complete las viñetas en blanco.",
            "Complete las viñetas vacías.", "Use un dibujo para explicarlo.",
            "Dibuje el diagrama y rotule sus partes.", "Dibuje y rotúlelo.", "Haga un dibujo y rotule cada parte.",
            "Realice un boceto rotulado.",
        ])

    def test_draw_way_out(self):
        # what is refused, then the way out (way-outs.md «draw»): label a given diagram instead
        for bad in ("Dibuje el plano del local y rotule sus partes.", "Haga un boceto del local.", "Bosqueje la red."):
            self.assertTrue(self.asks(bad), bad)
        from test_practice_checks import problems, spec_with
        self.assertTrue(problems(spec_with(pregunta="Dibuje el plano del local y rotule sus partes.")))
        self.assertEqual(problems(spec_with(pregunta="Rotule las partes del diagrama dado.")), [])

    def test_labelling_or_reading_a_given_diagram_passes(self):
        self.clean(self.asks, [
            "Rotule cada parte del dibujo dado.", "Rotule el diagrama.", "Rotúlelo.", "ROTULE las partes del dibujo.",
            "Observe el diagrama y responda.", "Trace una línea para unir cada concepto.", "Responda.",
            "Ilustre su respuesta con un ejemplo.",
        ])


# ---------------------------------------------------------------- inline: practice, exam, questionnaire answers
class InlineNumbering(Evasion):
    """practice_docx.inline_numbering: an answer numbered inline in one paragraph must be a list."""

    def test_every_inline_numbering_is_caught(self):
        self.caught(pd.inline_numbering, [
            "1. Plato 2. Cantidad", "1) Plato 2) Cantidad", "1- Plato 2- Cantidad", "1 - Plato 2 - Cantidad",
            "1– Plato 2– Cantidad", "1: Plato 2: Cantidad", "(1) Plato (2) Cantidad", f"1.{NBSP}Plato 2.{NBSP}Cantidad",
            "1.° Plato 2.° Cantidad", "1º Plato 2º Cantidad", "a) Plato b) Cantidad", "A) Plato B) Cantidad",
            "1. Plato; 2. Cantidad", "Son: 1. Plato, 2. Cantidad", "1. Plato\n2. Cantidad",
        ])

    def test_plain_answers_and_numbers_pass(self):
        self.clean(pd.inline_numbering, [
            "Plato, cantidad y precio.", "Pesa 1.5 kg y mide 2.3 m.", "Entre 1 y 2 horas.", "El 1-2 de marzo.",
            "Paso 1. Abrir el archivo.", ["1. Plato", "2. Cantidad"], "Respuesta a) del caso.",
        ])


# ---------------------------------------------------------------- asocie: a matching item as a table
class MatchingTable(Evasion):
    @staticmethod
    def refused(heads):
        table = {"encabezados": heads, "filas": [["1. Uno", "", "A. Uno"]], "anchos": [2.2, 0.7, 4.0],
                 "escribe": {h: "letra" for h in heads}}
        from test_practice_checks import spec_with
        return any("«correspondencia»" in w for _x, w in pd.check_practice(spec_with(lineas=0, tabla=table)))

    def test_matching_columns_in_any_spelling_are_caught(self):
        self.caught(self.refused, [["Columna A", "Letra", "Columna B"], ["COLUMNA A", "Letra", "COLUMNA B"],
                                   ["columna a", "Letra", "columna b"], [f"Columna{NBSP}A", "Letra", "Columna  B"],
                                   ["Columna A:", "Letra", "Columna B:"], ["Columna 1", "Letra", "Columna 2"],
                                   ["Columna I", "Letra", "Columna II"]])

    def test_other_tables_pass(self):
        self.clean(self.refused, [["Concepto", "Letra", "Definición"], ["Columna", "Letra", "Valor"]])


# ---------------------------------------------------------------- narrow and pgroups: project cases
class ProjectCases(Evasion):
    @staticmethod
    def narrows(text):
        import project_docx
        from test_way_outs import PROJECT
        s = copy.deepcopy(PROJECT)
        s["grupos"][0]["descripcion"] = text
        return any("acota el contexto" in p for p in project_docx.group_problems(s))

    def test_every_narrowing_is_caught(self):
        self.caught(self.narrows, [
            "Meriendas para los estudiantes del barrio.", "Meriendas DEL BARRIO.", "Meriendas del  barrio.",
            f"Meriendas del{NBSP}barrio.", "Meriendas de barrio.", "Meriendas en el barrio.", "Meriendas del vecindario.",
            "Meriendas para los jóvenes.", "Meriendas para los jovenes.", "Meriendas para LAS JÓVENES.",
            "Meriendas para jóvenes.", "Meriendas para adolescentes.", "Meriendas para la juventud.",
            "Meriendas para estudiantes.", "Meriendas para las estudiantes.", "Meriendas para alumnos.",
            "Meriendas para niños.", "Meriendas para adultos mayores.", decomposed("Meriendas para los jóvenes."),
        ])

    def test_plain_cases_pass(self):
        self.clean(self.narrows, ["Un negocio que vende meriendas saludables.", "Repostería por encargo.",
                                  "Lavado de autos a domicilio.", "Venta de meriendas para oficinas."])

    def test_two_groups_with_the_same_topic_in_any_spelling_are_caught(self):
        import project_docx
        from test_way_outs import PROJECT
        s = copy.deepcopy(PROJECT)
        s["grupos"].append(dict(s["grupos"][0], numero=2, tema="Lavado de autos"))
        s["distribucion"] = {"integrantes": [3, 3], "seccion": 6}
        for other in (s["grupos"][0]["tema"].upper(), s["grupos"][0]["tema"] + ".", "  " + s["grupos"][0]["tema"],
                      decomposed(s["grupos"][0]["tema"])):
            s2 = copy.deepcopy(s)
            s2["grupos"][1]["tema"] = other
            self.assertTrue(any("mismo tema" in p for p in project_docx.group_problems(s2)), other)
        self.assertFalse(any("mismo tema" in p for p in project_docx.group_problems(s)))


# ---------------------------------------------------------------- geo
class Geography(Evasion):
    def test_every_spelling_of_a_place_is_caught(self):
        self.caught(lambda t: cc.geography([t]), [
            "Un hostal en San José", "Un hostal en San Jose", "Un hostal en SAN JOSÉ", "Un hostal en san josé",
            "Un hostal en San  José", f"Un hostal en San{NBSP}José", f"Un hostal en San{NL}José",
            decomposed("Un hostal en San José"), "Un hostal en Limon", "Una tienda en Escazu",
            "Una tienda en escazú", "Una tienda en Tibas", "Una tienda en Perez Zeledon", "Una tienda en pérez zeledón",
            "Una tienda en Puerto  Viejo", "Una oficina en madrid", "Una oficina en BOGOTA", "Un hotel en Cartago.",
            "Un hotel en (Heredia)", "Un hotel en «Alajuela»", "Un hotel en Guanacaste,",
        ])

    def test_ordinary_words_and_the_school_pass(self):
        self.clean(lambda t: cc.geography([t]), [
            "Jugo de limón", "Una lima para las uñas", "Tuvo la fortuna de vender", "Las pavas del corral",
            "Un batido de zapote", "La paz del lugar", "Tres ríos de la zona", "La zona norte del local",
            "Los corredores del edificio", "Personas desamparadas", "Colegio Técnico Profesional de Pavas",
            "COLEGIO TÉCNICO PROFESIONAL DE PAVAS", "colegio técnico profesional de pavas",
            "Centro educativo: Colegio Técnico Profesional de Pavas", "La familia Rodríguez Mora",
            "Una floristería vende flores y plantas", "El dominical del periódico", "Un tamarindo maduro",
        ])


# ---------------------------------------------------------------- pct
class Percent(Evasion):
    def test_every_space_before_the_sign_is_caught(self):
        self.caught(lambda t: cc.percent_space([t]), ["25 %", "25  %", f"25{NBSP}%", "25 %", "25 %", "25\t%", "25 ％",
                                       "25,5 %", "25.5 %", f"25{NL}%"])

    def test_the_sign_glued_to_the_number_passes(self):
        self.clean(lambda t: cc.percent_space([t]), ["25%", "25,5%", "25 por ciento", f"25{ZW}%"])


# ---------------------------------------------------------------- md
class Markdown(Evasion):
    def test_every_visible_mark_is_caught(self):
        self.caught(lambda t: cc.markdown([t]), ["Un **módem**", "Un *módem*", "Un ***módem***", "Un __módem__", "Un _módem_",
                                  "Un ~~módem~~", "el comando `ping`", "## Tema 1", "# Tema", "###### Tema",
                                  "Vea [la guía](https://ejemplo.org)", "* Primer punto", "Un **módem **"])

    def test_plain_text_passes(self):
        self.clean(lambda t: cc.markdown([t]), ["2 * 3 = 6", "Un texto normal", "nombre_de_archivo.txt", "Estudiante: ________",
                                 "# - 5. Inversionistas", "* - Confidencialidad", "Sección: ______ Fecha: ______",
                                 "Vea la guía (https://ejemplo.org)"])


# ---------------------------------------------------------------- fignum
class FigureNumbers(Evasion):
    def test_gaps_and_repeats_are_caught_in_any_caption_form(self):
        gaps = lambda caps: any("falta la Figura" in x or "se repite" in x for x in cc.figure_numbers(caps))
        self.caught(gaps, [
            ["Figura 1. A", "Figura 3. C"], ["Figura 1. A", "FIGURA 1. B"], ["Figura 1. A", "figura 1: B"],
            ["Figura 1. A", f"Figura{NBSP}1. B"], ["Figura 1. A", "Figura  1. B"], ["Figura 1. A", "Figura 1 - B"],
            ["Figura 1. A", "Figura 1 – B"], ["Figura 1. A", "Figura uno. B"], ["Figura 1. A", "Figura 1) B"],
            ["Figura 1. A", "Fig. 1. B"],
        ])

    def test_a_good_numbering_passes(self):
        gaps = lambda caps: cc.figure_numbers(caps)
        self.clean(gaps, [["Figura 1. A", "Figura 2. B", "Vea la Figura 1."], ["Figura 1. A", "figura 2: B"],
                          ["Figura 1 - A", "Figura dos. B"]])


# ---------------------------------------------------------------- slogan
class Slogans(Evasion):
    def test_every_slogan_shape_is_caught(self):
        self.caught((lambda t: cc.slogan_titles([t])), [
            "Reiniciar no es restablecer", "Reiniciar NO ES restablecer", f"Reiniciar no{NBSP}es restablecer",
            "Reiniciar  no  es restablecer", "Usar la red no es lo mismo que administrarla",
            "No es lo mismo reiniciar que restablecer", "Reiniciar no significa restablecer",
            "Reiniciar no equivale a restablecer", "Reiniciar no es igual a restablecer", "Datos no son información",
            "Reiniciar ≠ restablecer", "Reiniciar no siempre es restablecer", "Reiniciar, no restablecer",
        ])

    def test_plain_and_question_titles_pass(self):
        self.clean((lambda t: cc.slogan_titles([t])), ["¿Qué es el enrutador?", "Tipos de mercado", "¿Por qué no es seguro?",
                                          "Cuándo no conviene reiniciar", "Reiniciar y restablecer"])


# ---------------------------------------------------------------- glossary
class Glossary(Evasion):
    def test_every_glossary_heading_is_caught(self):
        self.caught(lambda t: cc.glossary([t]), ["Glosario", "GLOSARIO", "Glosario:", "Glosario breve", "Glosario.",
                                                  f"Glosario{NBSP}breve", "  glosario  ", "Glosario de términos",
                                                  "Glosario del tema", "Vocabulario", "Vocabulario clave",
                                                  "Vocabulario técnico"])

    def test_text_that_names_a_glossary_passes(self):
        self.clean(lambda t: cc.glossary([t]), ["El glosario de la red es útil", "Contenido", "Fuentes",
                                                 "Un vocabulario técnico ayuda a entender el tema."])


# ---------------------------------------------------------------- casename
class CaseNames(Evasion):
    def test_every_ai_pattern_is_caught(self):
        self.caught(lambda n: cc.case_names([n]), [
            "El enrutador de doña Lucía", "El enrutador de dona Lucía", "El enrutador DE DON Mario",
            f"El enrutador de{NBSP}don Mario", "Una pulpería de barrio", "Una pulpería del barrio",
            "Una pulpería DE BARRIO", "Un gimnasio pequeño", "Un gimnasio pequeno", "Un gimnasio PEQUEÑO",
            "Un gimnasio mediano", "La casa conectada.", "La casa inteligente!", "La casa CONECTADA",
            "El misterio del enrutador", "Los detectives del dato", "Una sala de belleza", "Una sala  de belleza",
            "Una familia con abuelos", "Un apartamento de estudiantes", "La red del hostal",
        ])

    def test_plain_names_pass(self):
        self.clean(lambda n: cc.case_names([n]), ["La veterinaria", "Pulpería", "Salón de belleza", "Gimnasio",
                                                   "Una óptica", "La Agencia de Viajes", "El hostal", "Casa de huéspedes"])


# ---------------------------------------------------------------- examcase
class ExamCases(Evasion):
    def test_a_case_part_over_five_points_is_caught_whatever_its_name(self):
        self.caught((lambda t: cc.exam_cases([t])), [
            "VII Parte. Resolución de casos (6pts)", "VII Parte. Resolución de caso (6pts)",
            "VII Parte. RESOLUCIÓN DE CASOS (6pts)", "VII Parte. Resolucion de casos (6 pts)",
            "VII Parte. Análisis de casos (6pts)", "VII Parte. Estudio de caso (6pts)", "VII Parte. Casos (6pts)",
            "VII Parte. Resolución de casos (6 puntos)", f"VII Parte. Resolución{NBSP}de casos (6pts)",
            "VII Parte. Resolución de casos (10pts)",
        ])

    def test_a_case_part_up_to_five_points_and_other_parts_pass(self):
        self.clean((lambda t: cc.exam_cases([t])), ["VII Parte. Resolución de casos (5pts)", "I Parte. Selección única (10pts)",
                                       "II Parte. Correspondencia (6pts)"])


# ---------------------------------------------------------------- rubric and total
class RubricTables(Evasion):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def rules(self, head, rows):
        doc = Document()
        t = doc.add_table(rows=1 + len(rows), cols=len(head))
        for c, h in zip(t.rows[0].cells, head):
            c.text = h
        for r, row in zip(t.rows[1:], rows):
            for c, v in zip(r.cells, row):
                c.text = v
        for cell in t._cells:
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        path = self.tmp / "doc.docx"
        doc.save(path)
        return cc.table_rules(Document(str(path)))

    HEAD = ["Aspectos para evaluar", "Logrado (3 pts)", "En proceso (2 pts)", "No logrado (0 pts)", "Puntos"]
    GOOD = ["1.1. Datos", "Escribe correctamente los 3 datos", "Escribe correctamente de 1 a 2 datos",
            "No escribe ningún dato o todos son erróneos", ""]

    def row(self, **cells):
        r = list(self.GOOD)
        for k, v in cells.items():
            r[{"logrado": 1, "proceso": 2, "nologrado": 3, "aspecto": 0}[k]] = v
        return r

    def test_a_good_rubric_in_any_spelling_passes(self):
        for row in (self.GOOD, self.row(logrado="Escribe CORRECTAMENTE los tres datos",
                                        proceso="Escribe correctamente de uno a dos datos"),
                    self.row(nologrado="No escribe ningun dato o todos son erroneos"),
                    self.row(nologrado=decomposed("No escribe ningún dato o todos son erróneos")),
                    self.row(logrado=f"Escribe correctamente los 3{NBSP}datos")):
            self.assertEqual(self.rules(self.HEAD, [row]), [], row)

    def test_logrado_without_correct_is_caught(self):
        for logr in ("Escribe los 3 datos", "Escribe los tres datos", "Escribe los once datos",
                     "Escribe incorrectamente los 3 datos", "Escribe los 3 datos de forma incorrecta",
                     "Escribe los 3 datos no correctamente"):
            self.assertTrue(any("«correctamente»" in x for x in self.rules(self.HEAD, [self.row(logrado=logr)])), logr)

    def test_no_logrado_with_some_done_is_caught(self):
        for nolo in ("Escribe 1 dato correcto o ninguno", "Escribe un dato correcto o ninguno",
                     "Escribe UNO o ninguno", "Escribe dos datos o menos", "Escribe tres datos o menos",
                     "Escribe solo 1 dato", "Escribe sólo un dato", "Escribe solamente un dato",
                     "Escribe únicamente un dato", "Escribe apenas un dato", "Escribe 2 datos o menos"):
            self.assertTrue(any("No logrado" in x for x in self.rules(self.HEAD, [self.row(nologrado=nolo)])), nolo)

    def test_en_proceso_range_in_words_is_checked(self):
        for logr, proc in (("Escribe correctamente los tres datos", "Escribe correctamente de dos a tres datos"),
                           ("Escribe correctamente los 3 datos", "Escribe correctamente de dos a tres datos"),
                           ("Escribe correctamente los tres datos", "Escribe correctamente 2 datos"),
                           ("Escribe correctamente los cinco datos", "Escribe correctamente de 1 a 3 datos"),
                           ("Escribe correctamente los 3 de los 3 datos", "Escribe correctamente 2 datos")):
            found = self.rules(self.HEAD, [self.row(logrado=logr, proceso=proc)])
            self.assertTrue(any("«En proceso» debe cubrir" in x for x in found), (logr, proc))

    def test_repeated_item_numbers_in_any_form_are_caught(self):
        for a, b in (("1.1. Uno", "1.1. Dos"), ("1.1. Uno", "1.1 Dos"), ("1.1 Uno", "1.1 Dos"), ("2. Uno", "2) Dos")):
            rows = [self.row(aspecto=a), self.row(aspecto=b)]
            self.assertTrue(any("se repite" in x for x in self.rules(self.HEAD, rows)), (a, b))
        rows = [self.row(aspecto="3 ejemplos de mercado"), self.row(aspecto="3 ejemplos de oferta")]
        self.assertFalse(any("se repite" in x for x in self.rules(self.HEAD, rows)))

    def test_a_rubric_with_other_level_names_is_still_a_rubric(self):
        for head in (["Aspectos para evaluar", "Excelente (3 pts)", "Bueno (2 pts)", "Deficiente (0 pts)", "Puntos"],
                     ["Criterio", "Destacado (3 puntos)", "Satisfactorio (2 puntos)", "Insuficiente (0 puntos)"],
                     ["Aspectos", "LOGRADO (3 PTS)", "En proceso (2 pts)", "No logrado (0 pts)"]):
            found = self.rules(head, [self.GOOD[:len(head)]])
            self.assertTrue(any("niveles" in x for x in found), head)

    def test_the_levels_with_odd_spacing_still_pass(self):
        head = ["Aspectos para evaluar", f"Logrado{NBSP}(3 pts)", "En proceso  (2 pts)", "No logrado (0 pts)", "Puntos"]
        self.assertEqual(self.rules(head, [self.GOOD]), [])

    def test_a_scoring_table_without_total_is_caught_in_any_spelling(self):
        for head in (["Criterio", "Puntos"], ["Criterio", "PUNTOS"], ["Criterio", "Puntos:"], ["Criterio", "Puntaje"],
                     ["Criterio", "Puntuación"], ["Criterio", "Pts."], ["Criterio", f"Puntos{NBSP}"]):
            found = self.rules(head, [["Nombra el equipo", "1"], ["Explica la causa", "2"]])
            self.assertTrue(any("Total" in x for x in found), head)
        for last in ("Total", "TOTAL", "Total:", "total", f"{NBSP}Total"):
            found = self.rules(["Criterio", "Puntos"], [["Nombra el equipo", "1"], [last, "1"]])
            self.assertFalse(any("Total" in x for x in found), last)


# ---------------------------------------------------------------- ambig: rubric criteria
class VagueCriteria(Evasion):
    @staticmethod
    def vague(text):
        import check_pages
        return check_pages.vague_words(text)

    def test_every_vague_quantity_is_caught(self):
        self.caught(self.vague, [
            "Escribe la mayoría de los datos", "Escribe la MAYORÍA de los datos", "Escribe la mayoria de los datos",
            decomposed("Escribe la mayoría de los datos"), "Escribe la mayor parte de los datos",
            "Escribe gran parte de los datos", "Escribe buena parte de los datos", "Escribe algunos datos",
            "Escribe algunas ideas", "Escribe algún dato", "Escribe varios datos", "Escribe pocos datos",
            "Escribe muchos datos", "Escribe casi todos los datos", "Escribe los datos adecuadamente",
            "Escribe los datos adecuados", "Escribe datos suficientes", "Escribe los datos suficientemente",
            "Escribe los datos bien", "Escribe los datos parcialmente", "Escribe bastantes datos",
            "Escribe los datos apropiadamente", "Escribe los datos medianamente", "Escribe los datos más o menos",
        ])

    def test_checkable_criteria_pass(self):
        self.clean(self.vague, ["Escribe correctamente los 3 datos", "Escribe correctamente de 1 a 2 datos",
                                "No escribe ningún dato o todos son erróneos", "Escribe también los datos",
                                "Escribe los datos en la tabla", "Expresiones regulares correctas"])

    def test_a_rubric_is_recognised_in_any_spelling(self):
        import check_pages
        for first in ("Aspectos para evaluar", "ASPECTOS PARA EVALUAR", "Aspectos a evaluar", f"Aspectos{NBSP}para evaluar",
                      " Aspectos para evaluar"):
            d = Document()
            t = d.add_table(rows=2, cols=4)
            t.rows[0].cells[0].text = first
            self.assertTrue(check_pages.is_rubric(t), first)
        d = Document()
        t = d.add_table(rows=2, cols=4)
        t.rows[0].cells[0].text = "Equipo"
        self.assertFalse(check_pages.is_rubric(t))


# ---------------------------------------------------------------- qcase: questionnaire
class Questions(Evasion):
    PROSE = "El mercado de Costa Rica reúne la oferta y la demanda. La Cámara de Comercio orienta a las pymes."

    def problems(self, question, what):
        import questionnaire_docx as q
        return any(what in p for _q, p in q.check_questions([question], self.PROSE))

    def test_every_amount_is_caught(self):
        self.caught(lambda t: self.problems(t, "montos"), [
            "¿Cuánto gana si vende a ₡5000?", "¿Cuánto cuesta en dólares?", "¿Cuánto cuesta en dolares?",
            "¿Cuánto cuesta en DÓLARES?", "¿Cuánto cuesta un dólar?", "¿Cuánto son 5000 colones?",
            "¿Cuánto son 5000 colón?", "¿Cuánto vale en euros?", "¿Cuánto vale un euro?", "¿Cuánto vale en USD?",
            "¿Cuánto vale en CRC?", "¿Cuánto vale a 5000 ¢?", "¿Cuánto son cinco mil colones?", "¿Cuánto son $5?",
            "¿Cuánto son 5 pesos?", "¿Cuánto vale a 5000 €?",
        ])

    def test_questions_without_amounts_pass(self):
        self.clean(lambda t: self.problems(t, "montos"), ["¿Qué es el mercado?", "¿Quién fue Colón?",
                                                           "¿Qué mide el peso de un paquete?", "¿Qué es una moneda?"])

    def test_every_double_question_is_caught(self):
        self.caught(lambda t: self.problems(t, "más de una cosa"), [
            "¿Qué es el mercado y cuáles son sus tipos?", "¿Qué es el mercado Y CUÁLES son sus tipos?",
            f"¿Qué es el mercado y{NBSP}cuáles son sus tipos?", "¿Qué es el mercado  y  cuáles son sus tipos?",
            decomposed("¿Qué es el mercado y cuáles son sus tipos?"), "¿Qué es el mercado y además cuáles son sus tipos?",
            "¿Qué es el mercado y también por qué existe?", "¿Qué es el mercado? ¿Para qué sirve?",
            "¿Qué es el mercado？ ¿Para qué sirve？", "¿Qué es el mercado e identifique sus tipos?",
        ])

    def test_single_questions_pass(self):
        self.clean(lambda t: self.problems(t, "más de una cosa"), [
            "¿Qué diferencia hay entre la oferta y la demanda?", "¿Qué es una empresa que produce y que vende?",
            "¿Qué es la oferta y la demanda?",
        ])


# ---------------------------------------------------------------- deck: cover, thanks, scope, listed
class Deck(Evasion):
    def deck_with(self, *texts):
        from test_deck_checks import deck, slide, text
        prs = deck()
        sl = slide(prs)
        for k, t in enumerate(texts):
            text(sl, "Título" if k == 0 else "Campo", t, 100, 100 + 90 * k, 600, 80, 24)
        return prs

    def test_every_extra_datum_on_the_cover_is_caught(self):
        import pptx_checks as c
        cover = lambda t: c.check_cover(self.deck_with("Redes domésticas seguras", t))
        self.caught(cover, ["ESPECIALIDAD", "Especialidad: Informática", "especialidad", "NIVEL", "Nivel: undécimo",
                            "SUBÁREA", "Subarea", "SECCIÓN 11-2", "Seccion", "Año lectivo 2026", "Ano lectivo",
                            "Curso lectivo", f"Año{NBSP}lectivo", "Undécimo año", "UNDÉCIMO", "Décimo", "Duodécimo",
                            "Sétimo año", "Séptimo", "Octavo año", "Noveno", "11.° año", "Ciclo lectivo 2026",
                            decomposed("Subárea"), "Grado: undécimo"])

    def test_a_cover_with_the_unit_and_the_teacher_passes(self):
        import pptx_checks as c
        cover = lambda t: c.check_cover(self.deck_with("Redes domésticas seguras", t))
        self.clean(cover, ["Nombre del docente", "DOCENTE", "Persona docente: Nombre del docente"])

    def thanks(self, *texts, teacher=None):
        import pptx_checks as c
        from test_deck_checks import deck, slide, text
        prs = deck()
        slide(prs)
        sl = slide(prs)
        for k, t in enumerate(texts):
            text(sl, "Título" if k == 0 else "Subtítulo", t, 100, 100 + 120 * k, 600, 100, 40)
        return c.check_thanks(prs, teacher)

    def test_extra_data_on_any_form_of_the_thanks_slide_is_caught(self):
        for words in ("Muchas gracias", "¡Muchas gracias!", "MUCHAS GRACIAS", "Muchas  gracias", f"Muchas{NBSP}gracias",
                      "Muchas\ngracias", "Gracias", "¡Gracias!", "Muchas gracias.", "Gracias por su atención"):
            self.assertTrue(self.thanks(words, "Redes domésticas seguras", "Fin de la sesión"), words)

    def test_a_thanks_slide_with_only_the_teacher_passes(self):
        for words in ("Muchas gracias", "¡Muchas gracias!", "MUCHAS GRACIAS", f"Muchas{NBSP}gracias", "Muchas gracias."):
            self.assertEqual(self.thanks(words, "Nombre del docente"), [], words)
        for name in ("Nombre del docente", "NOMBRE DEL DOCENTE", f"Nombre{NBSP}del docente", "Nombre  del docente "):
            self.assertEqual(self.thanks("Muchas gracias", name, teacher="Nombre del docente"), [], name)
        self.assertTrue(self.thanks("Muchas gracias", "Otra persona", teacher="Nombre del docente"))

    def test_an_out_of_scope_term_in_any_spelling_is_caught(self):
        import pptx_checks as c
        out = lambda t: c.check_scope([t], ["direcci[oó]n(?:es)? IP", "DNS"])
        self.caught(out, ["La dirección IP del equipo", "La direccion IP", "La DIRECCIÓN IP", "Las direcciones IP",
                          f"La dirección{NBSP}IP", "La dirección  IP", "La dirección\nIP", decomposed("La dirección IP"),
                          "El servidor dns", "El servidor D​NS"])
        self.clean(out, ["Internet conecta computadoras", "Una dirección postal", "Los DNSSEC"])

    def test_a_list_of_more_than_three_items_is_caught_in_any_punctuation(self):
        import pptx_checks as c
        many = lambda t: c._listed_items(t) > 3
        self.caught(many, ["Rasgos: creatividad, iniciativa, liderazgo y visión.",
                           "Rasgos: creatividad, iniciativa, liderazgo, y visión.",
                           "Rasgos: creatividad, iniciativa, liderazgo Y visión.",
                           f"Rasgos: creatividad, iniciativa, liderazgo y{NBSP}visión.",
                           "Rasgos: creatividad,iniciativa,liderazgo y visión.",
                           "Rasgos: creatividad, iniciativa, liderazgo o visión."])
        self.clean(many, ["Busca clientes, socios y proveedores.", "Busca clientes, socios, y proveedores."])


# ---------------------------------------------------------------- tcat and the deck proposal cover: lists of allowed values
class AllowedValues(Evasion):
    def test_a_catalogue_value_in_any_spelling_is_found(self):
        import teaching_plan_docx as tp
        name, entries = next(iter(tp.CATALOGS.items()))
        entry = entries[0]
        import re
        plain = re.sub(r"^\d+\.\s*", "", entry)
        for value in (entry, plain, plain.upper(), "  " + plain + "  ", plain.replace(" ", NBSP), decomposed(plain)):
            self.assertEqual(tp.catalog_value(name, value), entry, value)
        with self.assertRaises(SystemExit):
            tp.catalog_value(name, "Un valor que no está en ningún catálogo")

    def test_the_proposal_cover_accepts_the_unit_and_teacher_in_any_spelling(self):
        import proposal_checks as pc
        from test_proposal_checks import BASE
        d = copy.deepcopy(BASE)
        d["direcciones"][0]["portada"] = ["OPORTUNIDADES DE NEGOCIOS", f"Nombre{NBSP}del docente"]
        self.assertEqual(pc.problems(d), [])
        d["direcciones"][0]["portada"].append("Undécimo año")
        self.assertTrue(pc.problems(d))


# ---------------------------------------------------------------- exnocase: an exam case part without its case
class ExamCasePart(unittest.TestCase):
    """A «caso» part without «titulo» or «texto» (the release check's old exam: short-answer questions written as a
    case part) is refused with what to change, never a crash (KeyError: 'titulo')."""

    def test_exnocase_way_out(self):
        from test_exam_docx import BASE, SELECCION, build
        part = {"tipo": "caso", "instrumento": "Resolución de casos", "ra": 1,
                "instruccion": "Lea el caso y responda en los renglones.",
                "items": [{"letra": "a", "puntos": 2, "lineas": 2, "pregunta": "¿Qué tabla falta en la base de datos?",
                           "respuesta": "La tabla de clientes."}]}
        spec = dict(BASE, total=3, partes=[SELECCION, part])
        refused, out = build(spec)
        self.assertNotEqual(refused.returncode, 0)
        self.assertNotIn("Traceback", refused.stderr)
        self.assertIn("sin caso", refused.stderr)
        self.assertFalse(out.exists())
        # the way out: the part gets the case's title and its text with every datum
        fixed = dict(spec, partes=[SELECCION, dict(part, titulo="La ferretería",
                                                   texto="Una ferretería anota en una hoja de cálculo los productos, "
                                                         "los proveedores y las ventas de cada día, pero no guarda los "
                                                         "datos de los clientes que compran a crédito.")])
        built, out = build(fixed)
        self.assertEqual(built.returncode, 0, built.stderr)
        self.assertTrue(out.exists())

if __name__ == "__main__":
    unittest.main()
