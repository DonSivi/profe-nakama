"""A change request is applied in its narrowest reading (plan sin fallas S4.4; notas 82 and 83 (B)).

Creator: «yo pido una cosa y vos y la otra sesión entienden otra». In the Beta 3 test luffy turned «en el texto de la
parte 1, de nuevo sobra, deja eso solo como "En esta parte el grupo investiga el negocio que le fue asignado"» into
erasing the whole introduction of Part 1, and then read «devolvé ese texto a como estaba» as an order to undo the first
request too. The rules now state the intent, and `deliver.py --removed` lists, before a fix is delivered, every paragraph
of the delivered document that the fix removes whole, so what the teacher did not name is put back.

Run: PROFE_NAKAMA_NO_REPORTS=1 <the plugin's Python> -m unittest discover -s tests
"""
import contextlib
import io
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLUGIN = ROOT / "plugins" / "profe-nakama"
sys.path.insert(0, str(PLUGIN / "scripts"))

from docx import Document  # noqa: E402

import deliver  # noqa: E402

LUFFY = (PLUGIN / "skills" / "luffy" / "SKILL.md").read_text(encoding="utf-8")
CREW = ["robin", "clover", "usopp", "brook", "nami", "sanji", "zoro", "franky"]

INTRO = ("En esta parte el grupo investiga el negocio que le asignó la persona docente: su historia, los productos o "
         "servicios que ofrece, quiénes son sus clientes y cómo se comunica con ellos.")
SOURCES = "Para la investigación se usan fuentes confiables, como el sitio del negocio o una entrevista con su dueño."
ASKED = "En esta parte el grupo investiga el negocio que le fue asignado"


def build(path, paragraphs):
    doc = Document()
    for text in paragraphs:
        doc.add_paragraph(text)
    doc.save(str(path))
    return path


class Rules(unittest.TestCase):
    def test_luffy_states_the_narrowest_reading_as_intent(self):
        rule = LUFFY[LUFFY.index("**The narrowest reading"):]
        rule = rule[:rule.index("\n")]
        for idea in ("narrowest reading that fulfils the teacher's words", "adds to the earlier ones",
                     "verbatim", "not named", "«Puedo hacerlo de dos formas: <forma 1> o <forma 2>. ¿Cuál prefiere?»"):
            with self.subTest(idea=idea):
                self.assertIn(idea, rule)

    def test_the_old_literal_reading_and_free_doubts_are_gone(self):
        self.assertNotIn("most literal reading of what the teacher wrote", LUFFY)
        self.assertNotIn("in luffy's own words", LUFFY)

    def test_every_crew_member_applies_the_teachers_words_verbatim_and_nothing_else(self):
        for name in CREW:
            text = (PLUGIN / "agents" / f"{name}.md").read_text(encoding="utf-8")
            with self.subTest(name=name):
                self.assertIn("narrowest reading", text)
                self.assertIn("verbatim", text)

    def test_the_small_fix_rule_runs_the_removed_report(self):
        self.assertIn("deliver.py --removed", LUFFY)

    def test_a_question_or_a_discussion_changes_nothing(self):
        """Nota 42: «no te estoy pidiendo que lo hagas así, solamente quiero que debatamos»; luffy dropped the new slide
        from the plan and asked to approve a plan it had not shown again."""
        rule = LUFFY[LUFFY.index("**A question or a discussion is not a request"):]
        rule = rule[:rule.index("\n")]
        for idea in ("solamente quiero que debatamos", "changes nothing", "launches nothing",
                     "shows the whole plan again"):
            with self.subTest(idea=idea):
                self.assertIn(idea, rule)

    def test_a_slide_changed_without_being_asked_is_told_with_a_fixed_text(self):
        """Nota 42: luffy showed the deck without saying the check had named changed and missing slides."""
        for idea in ("--removed <the slide numbers the approved plan removes>",
                     "«Al hacer lo que pidió también cambió la diapositiva <N>, que ya estaba aprobada. ¿Desea mantener "
                     "ese cambio?»", "«Cambiar también la diapositiva <N>»", "«Solo cambiar lo que pedí»",
                     "«Al hacer lo que pidió también se agregó la diapositiva <N>, que no pidió. ¿Desea mantenerla?»",
                     "«Mantener la diapositiva <N>»", "the ones the fix adds"):
            with self.subTest(idea=idea):
                self.assertIn(idea, LUFFY)


class StepLimits(unittest.TestCase):
    """Creator (nota 45; 2026-11-21): «el menor gasto posible, con la mejor calidad posible… con los limites de pasos,
    con los subagentes lanzados SIEMPRE». Every agent file carries the step limit Claude Code enforces (maxTurns),
    calibrated on the Beta 3 runs, and luffy's rules say what happens at the limit and that big changes are split."""

    # The largest single run of each crew member in Beta 3 (assistant turns), and the limit set above it.
    LIMITS = {"kuma": 10, "usopp": 25, "franky": 30, "chopper": 30, "sanji": 45, "brook": 45, "zoro": 50,
              "clover": 50, "robin": 90, "nami": 100}

    def test_every_agent_has_its_step_limit(self):
        agents = sorted(p.stem for p in (PLUGIN / "agents").glob("*.md"))
        self.assertEqual(agents, sorted(self.LIMITS))
        for name, limit in self.LIMITS.items():
            head = (PLUGIN / "agents" / f"{name}.md").read_text(encoding="utf-8").split("---")[1]
            with self.subTest(agent=name):
                self.assertRegex(head, rf"(?m)^maxTurns: {limit}$")

    def test_luffy_says_what_happens_at_the_limit(self):
        rule = LUFFY[LUFFY.index("**Step limits and small tasks"):]
        rule = rule[:rule.index("\n")]
        for idea in ("maxTurns", "small tasks", "own new subagent", "what is done and what is missing",
                     "never resumes", "always launches"):
            with self.subTest(idea=idea):
                self.assertIn(idea, rule)

    def test_every_crew_member_leaves_its_progress_written(self):
        for name in self.LIMITS:
            text = (PLUGIN / "agents" / f"{name}.md").read_text(encoding="utf-8")
            with self.subTest(name=name):
                self.assertIn("**Step limit", text)

    def test_a_change_costs_the_least(self):
        rule = LUFFY[LUFFY.index("**The narrowest reading"):]
        rule = rule[:rule.index("\n")]
        self.assertIn("only what must change", rule)
        self.assertIn("rebuilding the whole document", rule)
        for name in CREW:
            with self.subTest(name=name):
                self.assertIn("only what must change", (PLUGIN / "agents" / f"{name}.md").read_text(encoding="utf-8"))


class RemovedReport(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.delivered = build(self.tmp / "Proyecto Grupo 1 - Lavacar.docx",
                               ["Parte 1", INTRO, SOURCES, "Parte 2", "Las preguntas las hace la persona docente."])

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_report(self, draft):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = deliver.main(["--removed", str(draft), str(self.delivered)])
        return code, out.getvalue()

    def test_the_second_delivery_of_the_beta_test_is_caught(self):
        # nota 82: the whole introduction and the sources line went; only the teacher's sentence stayed
        draft = build(self.tmp / "draft.docx", ["Parte 1", ASKED + ".", "Parte 2",
                                                 "Las preguntas las hace la persona docente."])
        code, out = self.run_report(draft)
        self.assertEqual(code, 1)
        self.assertIn(SOURCES[:40], out)
        self.assertEqual(deliver.removed(str(draft), str(self.delivered)), [INTRO, SOURCES])

    def test_changing_only_the_named_phrase_reports_nothing(self):
        narrow = INTRO.replace("que le asignó la persona docente", "que le fue asignado")
        draft = build(self.tmp / "draft.docx", ["Parte 1", narrow, SOURCES, "Parte 2",
                                                 "Las preguntas las hace la persona docente."])
        code, out = self.run_report(draft)
        self.assertEqual((code, out.strip()), (0, "No se quitó ningún párrafo entero."))

    def test_moving_a_paragraph_is_not_removing_it(self):
        draft = build(self.tmp / "draft.docx", ["Parte 1", SOURCES, INTRO, "Parte 2",
                                                 "Las preguntas las hace la persona docente."])
        self.assertEqual(deliver.removed(str(draft), str(self.delivered)), [])

    def test_a_deck_is_left_to_fingerprints(self):
        code, out = self.run_report(self.tmp / "x.pptx")
        self.assertEqual(code, 0)
        self.assertIn("fingerprints.py", out)

    def test_the_report_never_changes_a_file(self):
        draft = build(self.tmp / "draft.docx", ["Parte 1", ASKED])
        before = (draft.read_bytes(), self.delivered.read_bytes())
        self.run_report(draft)
        self.assertEqual(before, (draft.read_bytes(), self.delivered.read_bytes()))


class AutomaticOnReplace(unittest.TestCase):
    """Review should-fix 1: the check is not optional. deliver.py --replace runs it on every change of a Word document,
    prints what went whole and writes it in the job tracker, so the crew member puts back what was not named."""

    def setUp(self):
        import os
        import topic
        self.tmp = Path(tempfile.mkdtemp())
        os.environ["PROFE_NAKAMA_HOME"] = str(self.tmp / ".profe-nakama")
        self.material = self.tmp / "Material"
        (self.material / "proyecto").mkdir(parents=True)
        self.hidden = Path(topic.start(self.material, "Lavacar")["hidden"])
        (self.hidden / "drafts").mkdir()
        self.delivered = build(self.material / "proyecto" / "Proyecto Grupo 1 - Lavacar.docx",
                               ["Parte 1", INTRO, SOURCES, "Parte 2"])

    def tearDown(self):
        import os
        os.environ.pop("PROFE_NAKAMA_HOME", None)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def replace(self, paragraphs):
        draft = build(self.hidden / "drafts" / "Proyecto Grupo 1 - Lavacar.docx", paragraphs)
        original = deliver.problems
        deliver.problems = lambda *a, **k: []        # the document checks are tested elsewhere
        out = io.StringIO()
        try:
            with contextlib.redirect_stdout(out):
                deliver.deliver(str(draft), str(self.delivered), "proyecto", replace=True)
        finally:
            deliver.problems = original
        return out.getvalue()

    def test_a_fix_that_removes_paragraphs_is_reported_and_tracked(self):
        out = self.replace(["Parte 1", ASKED + ".", "Parte 2"])
        self.assertIn("PÁRRAFOS QUITADOS ENTEROS: 2", out)
        tracker = (self.hidden / "tracker.md").read_text(encoding="utf-8")
        self.assertIn("Proyecto Grupo 1 - Lavacar.docx", tracker)
        self.assertIn(SOURCES, tracker)

    def test_a_narrow_fix_adds_nothing_to_the_tracker(self):
        narrow = INTRO.replace("que le asignó la persona docente", "que le fue asignado")
        out = self.replace(["Parte 1", narrow, SOURCES, "Parte 2"])
        self.assertNotIn("PÁRRAFOS QUITADOS", out)
        self.assertFalse((self.hidden / "tracker.md").exists() and
                         "quitados" in (self.hidden / "tracker.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
