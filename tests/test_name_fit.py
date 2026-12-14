"""The names of the teacher and the school: one line in every Word document, capped at 36 and 68 characters (grupo 9,
odd/tmp/g9-names/plan.md, decisions D1-D11): the program normalises the capitals, checks the cap, asks a fixed
question, records a forced name, and sizes the line 1 pt smaller where a name within its cap does not fit it.

Names here are invented, never a real person's.

Run: PROFE_NAKAMA_NO_REPORTS=1 <the plugin's Python> -m unittest tests.test_name_fit
"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_identity_support import ANA, LICEO_A, SCRIPTS, Sandbox, run_script, write_profile  # noqa: E402

from docx import Document  # noqa: E402
from docx.shared import Pt  # noqa: E402


def nf():
    import name_fit
    return name_fit


def norm(field, text, **answers):
    return nf().normalise(field, text, **answers)["value"]


class Normalise(unittest.TestCase):
    def test_a_name_in_capitals_becomes_upper_and_lower_case(self):
        self.assertEqual(norm("docente", "ANA MENA MORA"), "Ana Mena Mora")

    def test_a_school_keeps_its_known_acronym_and_lowercases_its_small_words(self):
        self.assertEqual(norm("colegio", "CTP DE PAVAS"), "CTP de Pavas")
        for raw in ("IPEC DE HEREDIA", "CINDEA DE LA SABANA", "CAIPAD DE LIBERIA", "UNESCO DEL VALLE"):
            with self.subTest(raw=raw):
                self.assertTrue(norm("colegio", raw).split(" ")[0].isupper())

    def test_the_small_words_stay_lowercase_except_as_the_first_word(self):
        for raw, expected in (("liceo de la sabana", "Liceo de la Sabana"),
                              ("COLEGIO DEL VALLE Y EL MAR", "Colegio del Valle y el Mar"),
                              ("de los santos", "De los Santos"), ("Liceo Con Sobre Sin", "Liceo con sobre sin")):
            with self.subTest(raw=raw):
                self.assertEqual(norm("colegio", raw), expected)

    def test_an_initial_is_a_capital_with_or_without_a_period(self):
        self.assertEqual(norm("docente", "MARÍA J. CORRALES"), "María J. Corrales")
        self.assertEqual(norm("docente", "maria j corrales"), "Maria J Corrales")
        self.assertEqual(norm("docente", "Maria j. Corrales"), "Maria J. Corrales")

    def test_a_lone_capital_in_a_teachers_name_is_an_initial_even_a_e_o_u_y(self):
        for raw in ("Luis A Mora", "María E. Solís", "Rosa Y Mora", "Ana O Mena"):
            with self.subTest(raw=raw):
                self.assertEqual(norm("docente", raw), raw)
        self.assertEqual(norm("docente", "LUIS A MORA"), "Luis A Mora")
        self.assertEqual(norm("docente", "luis a mora"), "Luis a Mora", "written in lowercase it is the small word")
        self.assertEqual(norm("colegio", "COLEGIO DEL VALLE Y EL MAR"), "Colegio del Valle y el Mar")

    def test_the_cli_confirms_an_all_caps_name_with_a_lone_initial(self):
        result = run_script("name_fit.py", "check", "--field", "docente", "--value", "LUIS A MORA")
        out = json.loads(result.stdout)
        self.assertEqual((out["kind"], out["value"]), ("confirm", "Luis A Mora"))

    def test_a_word_in_mixed_case_is_kept_as_written(self):
        self.assertEqual(norm("docente", "Juan McDonald DeLeón"), "Juan McDonald DeLeón")

    def test_the_accents_are_never_added_nor_removed(self):
        self.assertEqual(norm("docente", "JOSE MARIA PENA"), "Jose Maria Pena")
        self.assertEqual(norm("docente", "josé maría peña"), "José María Peña")

    def test_spaces_are_collapsed(self):
        self.assertEqual(norm("docente", "  Ana   Mena  "), "Ana Mena")

    def test_an_unknown_acronym_among_normal_words_is_asked_about_and_the_answer_decides(self):
        result = nf().normalise("colegio", "Liceo IPQ de Heredia")
        self.assertEqual(result["ask"], "acronym")
        self.assertEqual(result["sigla"], "IPQ")
        self.assertEqual(result["question"], "¿«IPQ» es una sigla que va en mayúscula?")
        self.assertEqual(result["options"], ["Sí, en mayúscula", "No, como palabra normal"])
        self.assertEqual(norm("colegio", "Liceo IPQ de Heredia", mayuscula=["IPQ"]), "Liceo IPQ de Heredia")
        self.assertEqual(norm("colegio", "Liceo IPQ de Heredia", palabra=["IPQ"]), "Liceo Ipq de Heredia")

    def test_a_name_in_capitals_asks_no_acronym_question_even_for_a_word_without_vowels(self):
        result = nf().normalise("docente", "ANA XYZ MENA")
        self.assertEqual(result, {"value": "Ana Xyz Mena"})

    def test_a_text_written_all_in_capitals_asks_nothing_about_ordinary_words(self):
        self.assertNotIn("ask", nf().normalise("docente", "ANA MENA MORA"))


class Caps(unittest.TestCase):
    def test_the_caps_count_the_spaces(self):
        self.assertEqual(nf().CAPS, {"docente": 36, "colegio": 68})
        self.assertEqual(nf().over("docente", "x" * 36), 0)
        self.assertEqual(nf().over("docente", "x" * 40), 4)
        self.assertEqual(nf().over("colegio", "y" * 69), 1)

    def test_the_fixed_texts_of_the_questions(self):
        n = nf()
        self.assertEqual(n.Q_DOCENTE, "¿Cuál es su nombre completo, tal como debe aparecer en los documentos? Para no "
                         "afectar la estructura de los documentos, puede tener como máximo 36 caracteres, contando "
                         "los espacios.")
        self.assertEqual(n.Q_COLEGIO, "¿Cuál es el nombre del colegio? Puede tener como máximo 68 caracteres, "
                         "contando los espacios.")
        self.assertEqual(n.Q_FORCE, "Si deja el nombre así, queda forzado: profe-nakama lo pone tal cual y no se hace "
                         "responsable de cómo se vean los documentos. ¿Lo deja así?")
        self.assertEqual(n.Q_CONFIRM, "Su nombre quedaría así: «{valor}». ¿Está bien escrito?")
        self.assertEqual(n.Q_CONFIRM_SCHOOL, "El nombre del colegio quedaría así: «{valor}». ¿Está bien escrito?")
        self.assertEqual((n.ANS_CONFIRM_YES, n.ANS_CONFIRM_NO), ("Sí", "No, lo corrijo"))
        self.assertEqual(n.ANS_FORCE, "Sí, dejarlo así (forzado)")
        self.assertEqual(n.ANS_SHORTER, "No, lo escribo más corto")


class Verb(Sandbox, unittest.TestCase):
    def setUp(self):
        self.make_sandbox()

    def run_check(self, field, value, *flags):
        result = run_script("name_fit.py", "check", "--field", field, "--value", value, *flags, home=self.home)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout.strip().splitlines()[-1])

    def test_a_name_within_the_cap_prints_its_normalised_value(self):
        out = self.run_check("docente", "ANA MENA MORA", "--confirmado")
        self.assertEqual((out["status"], out["value"]), ("ok", "Ana Mena Mora"))

    def test_a_name_over_the_cap_prints_the_question_with_how_much_it_goes_over(self):
        name = "Ana María de los Ángeles Mena Mora Solís"       # 40 characters
        self.assertEqual(len(name), 40)
        out = self.run_check("docente", name)
        self.assertEqual(out["status"], "ask")
        self.assertEqual(out["kind"], "long")
        self.assertEqual(out["over"], 4)
        self.assertEqual(out["question"], f"El nombre «{name}» se pasa por 4 caracteres del máximo de 36. "
                                          "¿Cómo desea escribirlo, más corto?")
        self.assertEqual(out["force"]["question"], nf().Q_FORCE)
        self.assertEqual(out["force"]["options"], [nf().ANS_FORCE, nf().ANS_SHORTER])

    def test_a_name_written_in_capitals_is_confirmed_before_ok(self):
        out = self.run_check("colegio", "COLEGIO IPC DE PAVAS")
        self.assertEqual((out["status"], out["kind"], out["value"]), ("ask", "confirm", "Colegio Ipc de Pavas"))
        self.assertEqual(out["question"], "El nombre del colegio quedaría así: «Colegio Ipc de Pavas». ¿Está bien escrito?")
        self.assertEqual(out["options"], ["Sí", "No, lo corrijo"])
        out = self.run_check("colegio", "COLEGIO IPC DE PAVAS", "--confirmado")
        self.assertEqual((out["status"], out["value"]), ("ok", "Colegio Ipc de Pavas"))
        out = self.run_check("docente", "ANA MENA MORA")
        self.assertEqual(out["question"], "Su nombre quedaría así: «Ana Mena Mora». ¿Está bien escrito?")

    def test_a_name_in_mixed_case_is_never_asked_to_confirm(self):
        for field, value in (("docente", "Ana Mena Mora"), ("colegio", "Liceo de Heredia"), ("docente", "ana mena mora")):
            self.assertEqual(self.run_check(field, value)["status"], "ok")

    def test_the_cap_still_applies_to_a_confirmed_capitals_name(self):
        out = self.run_check("docente", "ANA MARÍA DE LOS ÁNGELES MENA MORA SOLÍS", "--confirmado")
        self.assertEqual((out["status"], out["kind"], out["over"]), ("ask", "long", 4))

    def test_a_school_over_the_cap_has_its_own_question(self):
        school = "Colegio Técnico Profesional Agropecuario Nocturno de Santa Rosa de Pocosol"
        out = self.run_check("colegio", school)
        self.assertEqual(out["question"], f"El nombre del colegio «{school}» se pasa por {len(school) - 68} caracteres "
                                          "del máximo de 68. ¿Cómo desea escribirlo, más corto?")

    def test_the_cli_asks_the_acronym_and_takes_its_answer(self):
        out = self.run_check("colegio", "Liceo IPQ de Heredia")
        self.assertEqual((out["status"], out["kind"], out["sigla"]), ("ask", "acronym", "IPQ"))
        out = self.run_check("colegio", "Liceo IPQ de Heredia", "--mayuscula", "IPQ")
        self.assertEqual(out["value"], "Liceo IPQ de Heredia")

    def long_profile(self):
        name = "Ana María de los Ángeles Mena Mora Solís"
        write_profile(self.home, name, LICEO_A)
        return name

    def force(self, field="docente", answer="Sí, dejarlo así (forzado)"):
        return run_script("name_fit.py", "force", "--field", field, "--answer", answer, home=self.home)

    def test_the_forced_name_is_recorded_as_its_exact_value_in_the_profile(self):
        name = self.long_profile()
        result = self.force()
        self.assertEqual(result.returncode, 0, result.stderr)
        raw = json.loads((self.home / "preferences" / "profile.json").read_text(encoding="utf-8"))
        self.assertEqual(raw["forzado"], {"docente": name})
        import identity
        self.assertEqual(identity.read_profile()["forzado"], {"docente": name})

    def test_the_forced_value_is_recorded_without_outer_spaces(self):
        name = self.long_profile()
        path = self.home / "preferences" / "profile.json"
        raw = json.loads(path.read_text(encoding="utf-8"))
        raw["docente"] = "  " + name + " "
        path.write_text(json.dumps(raw, ensure_ascii=False), encoding="utf-8")
        result = self.force()
        self.assertEqual(result.returncode, 0, result.stderr)
        raw = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(raw["forzado"], {"docente": name})
        import identity
        self.assertEqual(identity.read_profile()["forzado"], {"docente": name})

    def test_changing_the_name_clears_the_forced_value_naturally(self):
        self.long_profile()
        self.force()
        write_profile(self.home, "Ana Mena Mora", LICEO_A, forzado={"docente": "Ana María de los Ángeles Mena Mora Solís"})
        import identity
        self.assertEqual(identity.read_profile()["forzado"], {})

    def test_the_force_verb_refuses_any_other_answer_and_a_name_within_its_cap(self):
        name = self.long_profile()
        bad = self.force(answer="No, lo escribo más corto")
        self.assertEqual(bad.returncode, 2)
        raw = json.loads((self.home / "preferences" / "profile.json").read_text(encoding="utf-8"))
        self.assertNotIn("forzado", raw)
        write_profile(self.home, ANA, LICEO_A)
        self.assertEqual(self.force().returncode, 2)
        self.assertEqual(name, "Ana María de los Ángeles Mena Mora Solís")


def edge(kind, field):
    """The shortest invented name that needs the 1 pt reduction in its place (built from wide letters)."""
    n = nf()
    for k in range(1, 30):
        text = " ".join(["Mw"] * k)
        if len(text) > n.CAPS[field]:
            break
        if n.reduced_pt(kind, field, text):
            return text
    raise AssertionError(f"no name within the cap needs the reduction in {kind} {field}")


class Sizing(unittest.TestCase):
    def test_a_short_name_keeps_the_normal_size_everywhere(self):
        for kind, field in (("examen", "docente"), ("examen", "colegio"), ("planeamiento", "docente"),
                            ("antologia", "docente")):
            with self.subTest(kind=kind, field=field):
                self.assertIsNone(nf().reduced_pt(kind, field, "Ana Mena"))

    def test_a_name_that_does_not_fit_one_line_goes_one_point_smaller(self):
        n = nf()
        for kind, field, normal in (("examen", "docente", 12), ("examen", "colegio", 14),
                                    ("planeamiento", "docente", 12)):
            with self.subTest(kind=kind, field=field):
                text = edge(kind, field)
                self.assertEqual(n.reduced_pt(kind, field, text), normal - 1)
                shorter = text[:-3]
                self.assertIsNone(n.reduced_pt(kind, field, shorter))


def exam_spec(**more):
    from test_exam_docx import BASE, EJECUCION, SELECCION
    return dict(BASE, modalidad="ejecucion", total=7, partes=[SELECCION, EJECUCION], **more)


def build(script, spec, *tail):
    folder = Path(tempfile.mkdtemp())
    spec_path = folder / "spec.json"
    spec_path.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
    out = folder / "out.docx"
    result = subprocess.run([sys.executable, str(SCRIPTS / script), str(spec_path), str(out), *tail],
                            capture_output=True, text=True)
    return result, out


def exam_runs(path):
    """(school paragraph runs' sizes, 'Docente:' paragraph runs' sizes) of an exam, in points (None: not set)."""
    doc = Document(str(path))
    first = next(p for p in doc.paragraphs if p.text.strip())
    teacher = next(p for p in doc.tables[0].rows[0].cells[0].paragraphs if p.text.startswith("Docente: "))
    size = lambda p: [r.font.size.pt if r.font.size else None for r in p.runs]  # noqa: E731
    return size(first), size(teacher)


class Generators(unittest.TestCase):
    def test_the_exam_with_short_names_is_built_as_before(self):
        result, out = build("exam_docx.py", exam_spec())
        self.assertEqual(result.returncode, 0, result.stderr)
        school, teacher = exam_runs(out)
        self.assertEqual(school, [14.0])
        self.assertEqual(teacher, [None])

    def test_the_exam_puts_a_name_that_does_not_fit_one_point_smaller_label_included(self):
        spec = exam_spec(docente=edge("examen", "docente"), colegio=edge("examen", "colegio"))
        result, out = build("exam_docx.py", spec)
        self.assertEqual(result.returncode, 0, result.stderr)
        school, teacher = exam_runs(out)
        self.assertEqual(school, [13.0])
        self.assertEqual(teacher, [11.0])
        self.assertEqual(Document(str(out)).tables[0].rows[0].cells[0].paragraphs[2].text, "Docente: " + spec["docente"])

    def test_the_exam_refuses_a_name_over_its_cap_that_is_not_forced_idlong(self):
        name = "Ana María de los Ángeles Mena Mora Solís"
        result, _ = build("exam_docx.py", exam_spec(docente=name))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("se pasa por 4 caracteres del máximo de 36", result.stderr)

    def test_a_forced_value_written_in_a_spec_is_ignored_outside_a_job(self):
        name = "Ana María de los Ángeles Mena Mora Solís"
        result, _ = build("exam_docx.py", exam_spec(docente=name, forzado={"docente": name}))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("se pasa por 4 caracteres del máximo de 36", result.stderr)

    def test_the_plan_writes_its_label_on_its_own_line_and_the_name_below(self):
        from test_identity_support import FIXTURE
        plan = json.loads((FIXTURE / "plan" / "plan.json").read_text(encoding="utf-8"))
        plan["datos"].update(docente=ANA)
        result, out = build("teaching_plan_docx.py", plan)
        self.assertEqual(result.returncode, 0, result.stderr)
        doc = Document(str(out))
        cell = doc.tables[0].cell(2, 0)
        self.assertEqual(cell.paragraphs[0].text, f"Nombre de la persona docente:\n{ANA}")
        runs = cell.paragraphs[0].runs
        self.assertEqual([r.text for r in runs], ["Nombre de la persona docente:", "\n", ANA])
        self.assertTrue(runs[0].bold)
        self.assertEqual(runs[2].font.size, Pt(12))

    def test_the_plan_puts_the_name_run_one_point_smaller_where_it_does_not_fit(self):
        from test_identity_support import FIXTURE
        plan = json.loads((FIXTURE / "plan" / "plan.json").read_text(encoding="utf-8"))
        name = edge("planeamiento", "docente")
        plan["datos"].update(docente=name)
        result, out = build("teaching_plan_docx.py", plan)
        self.assertEqual(result.returncode, 0, result.stderr)
        runs = Document(str(out)).tables[0].cell(2, 0).paragraphs[0].runs
        self.assertEqual((runs[0].font.size, runs[2].font.size), (Pt(12), Pt(11)))

    def test_the_plan_and_the_anthology_refuse_a_name_over_its_cap_that_is_not_forced(self):
        from test_identity_support import FIXTURE
        plan = json.loads((FIXTURE / "plan" / "plan.json").read_text(encoding="utf-8"))
        plan["datos"].update(docente="Ana María de los Ángeles Mena Mora Solís")
        result, _ = build("teaching_plan_docx.py", plan)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("se pasa por 4 caracteres del máximo de 36", result.stderr)
        from test_anthology_docx import SPEC, build as build_anthology
        result, _ = build_anthology(dict(SPEC, docente="Ana María de los Ángeles Mena Mora Solís"))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("se pasa por 4 caracteres del máximo de 36", result.stderr)

    def test_the_idlong_message_is_matched_to_its_way_out_row(self):
        import way_outs
        message = "El nombre «x» se pasa por 4 caracteres del máximo de 36. ¿Cómo desea escribirlo, más corto?"
        self.assertEqual(way_outs.of_finding(message), "idlong")


if __name__ == "__main__":
    unittest.main()
