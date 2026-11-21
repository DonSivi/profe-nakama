"""Only the plugin's fixed texts reach the teacher, and none offers what the teacher did not ask for (plan sin fallas S4.3,
nota 85).

Creator: «me propuso hacer una revisión final, creo que eso mejor que nunca lo diga… ya tenemos cubierto que cuando se
actualiza profe-nakama y se retoma un trabajo viejo se propone revisarlos, entonces dejemos por fuera esos textos
finales». At the end of the Beta 3 test luffy improvised «Si quiere, puedo hacer una revisión final de todo el trabajo
contra las reglas del plugin», from chopper's row «whenever the teacher asks for a review». These tests read luffy's
rule files: the closing of a material is one fixed text that offers nothing, chopper is offered only by the version
notice, and every «say exactly» is followed by its fixed text.

Run: PYTHONPATH=<python components> python3 -m unittest discover -s tests
"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LUFFY_DIR = ROOT / "plugins" / "profe-nakama" / "skills" / "luffy"
LUFFY = (LUFFY_DIR / "SKILL.md").read_text(encoding="utf-8")
RULES = {p.name: p.read_text(encoding="utf-8") for p in [LUFFY_DIR / "SKILL.md", *sorted((LUFFY_DIR / "references").glob("*.md"))]}

CLOSING = "«Listo, el material quedó completo en la carpeta «<carpeta>».»"
VERSION_NOTICE = ("«Algunos documentos de este material se hicieron con una versión anterior de profe-nakama, y desde "
                  "entonces cambiaron algunas reglas. ¿Desea que los revise?»")
# The fixed texts that may speak of reviewing, and why none of them is an offer at the end of a material.
REVIEW_TEXTS = {
    VERSION_NOTICE,                               # the version notice, the one place chopper is offered (luffy SKILL.md)
    "«Sí, revisarlos»",                           # its option
    "«Por partes, revisando cada una»",           # an option of «A big task»: the teacher reviews each part
    "«Lo que haga el docente se da por aprobado, no se revisa ni se alerta de errores de nada, no nos hacemos cargo de "
    "sus ajustes y/o cambios.»",                  # the creator's words, quoted in a rule
}
# Longer fixed texts that speak of the teacher reviewing, or answer a request; none offers a review.
REVIEW_TEXT_STARTS = (
    "«Profe-nakama está pensado para que su criterio experto se aplique al revisar",   # «No me pregunte más»
    "«La Antología es la base de los demás documentos",                                # dropping the Antología
)


def sentences(text):
    return re.split(r"(?<=[.;:])\s+|\n", text)


class FixedTexts(unittest.TestCase):
    def test_the_closing_of_a_material_is_one_fixed_text_that_offers_nothing(self):
        self.assertEqual(LUFFY.count(CLOSING), 1)
        self.assertNotIn("?", CLOSING)
        rule = LUFFY[LUFFY.index("**Closing the material"):]
        rule = rule[:rule.index("\n")]
        self.assertIn(CLOSING, rule)
        self.assertIn("nothing else", rule)

    def test_no_fixed_text_offers_a_final_review(self):
        for name, text in RULES.items():
            for m in re.finditer(r"«[^«»]*(?:«[^«»]*»[^«»]*)*»", text):
                quoted = m.group()
                if "creator" in text[max(0, m.start() - 80):m.start()]:
                    continue      # the creator's own words, quoted as the source of a rule
                if re.search(r"revis(?!ar»)|diagn[oó]s", quoted, re.I) and quoted.upper() != quoted and \
                        name != "way-outs.md":
                    with self.subTest(file=name, text=quoted[:80]):
                        self.assertTrue(quoted in REVIEW_TEXTS or quoted.startswith(REVIEW_TEXT_STARTS), quoted)
                with self.subTest(file=name, text=quoted[:80]):
                    self.assertNotRegex(quoted.lower(), r"revisión final|si (quiere|desea|gusta), puedo")

    def test_no_rule_tells_luffy_to_offer_chopper_or_a_review(self):
        for name, text in RULES.items():
            for s in sentences(text):
                if re.search(r"\b(offer|propose|suggest)\w*\b", s, re.I) and re.search(r"review|chopper|diagnos", s, re.I):
                    with self.subTest(file=name, sentence=s[:120]):
                        self.assertRegex(s, r"\bonly\b|\bnever\b|\bnothing\b|\bno\b")

    def test_chopper_is_launched_only_from_the_version_notice_or_when_the_teacher_asks(self):
        for s in sentences(LUFFY):
            if re.search(r"launch chopper|chopper\*\*:|\| chopper \|", s):
                with self.subTest(sentence=s[:120]):
                    self.assertTrue("Sí, revisarlos" in s or "teacher asks" in s, s)
        rule = LUFFY[LUFFY.index("**Nothing offered"):]
        rule = rule[:rule.index("\n")]
        for idea in ("version notice", "when the teacher asks", "never"):
            self.assertIn(idea, rule)

    def test_every_say_exactly_is_followed_by_its_fixed_text(self):
        for name, text in RULES.items():
            for m in re.finditer(r"\b(?:say|says|ask|asks)\s+exactly\b", text):
                with self.subTest(file=name, at=text[m.start():m.start() + 60]):
                    self.assertIn("«", text[m.end():m.end() + 200])

    def test_the_only_free_question_has_a_fixed_shape(self):
        self.assertIn("«Puedo hacerlo de dos formas: <forma 1> o <forma 2>. ¿Cuál prefiere?»", LUFFY)


if __name__ == "__main__":
    unittest.main()
