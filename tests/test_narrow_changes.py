"""A change request is applied in its narrowest reading (plan sin fallas S4.4; notas 82 and 83 (B)).

Creator: «yo pido una cosa y vos y la otra sesión entienden otra». In the Beta 3 test luffy turned «en el texto de la
parte 1, de nuevo sobra, deja eso solo como "En esta parte el grupo investiga el negocio que le fue asignado"» into
erasing the whole introduction of Part 1, and then read «devolvé ese texto a como estaba» as an order to undo the first
request too. The rules now state the intent, and `deliver.py --removed` lists, before a fix is delivered, every paragraph
of the delivered document that the fix removes whole, so what the teacher did not name is put back.

Run: PYTHONPATH=<python components> python3 -m unittest discover -s tests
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


if __name__ == "__main__":
    unittest.main()
