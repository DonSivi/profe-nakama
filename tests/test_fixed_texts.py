"""Only the plugin's fixed texts reach the teacher, and none offers what the teacher did not ask for (plan sin fallas S4.3,
nota 85).

Creator: «me propuso hacer una revisión final, creo que eso mejor que nunca lo diga… ya tenemos cubierto que cuando se
actualiza profe-nakama y se retoma un trabajo viejo se propone revisarlos, entonces dejemos por fuera esos textos
finales». At the end of the Beta 3 test luffy improvised «Si quiere, puedo hacer una revisión final de todo el trabajo
contra las reglas del plugin», from chopper's row «whenever the teacher asks for a review». These tests read luffy's
rule files: the closing of a material is one fixed text that offers nothing, chopper is offered only by the version
notice, and every «say exactly» is followed by its fixed text.

Run: PROFE_NAKAMA_NO_REPORTS=1 <the plugin's Python> -m unittest discover -s tests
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



SKILLS = ROOT / "plugins" / "profe-nakama" / "skills"
ALL_RULES = {str(p.relative_to(SKILLS)): p.read_text(encoding="utf-8") for p in sorted(SKILLS.rglob("*.md"))}
NAMI_APPROVAL = (SKILLS / "nami" / "references" / "content-and-approval.md").read_text(encoding="utf-8")
NAMI_DESIGN = (SKILLS / "nami" / "references" / "design-proposal.md").read_text(encoding="utf-8")
CREW = r"\b(luffy|robin|nami|usopp|brook|sanji|zoro|franky|chopper|clover|kuma)\b"


def teacher_texts(text):
    """The «…» texts a rule gives to the teacher: after «exactly», as options, or as a quoted block («> «…»»); a rule's
    other quotes (section names, the creator's words, messages for the AI) are not shown to the teacher."""
    quote = r"«[^«»]*(?:«[^«»]*»[^«»]*)*»"
    for m in re.finditer(quote, text):
        before = text[max(0, m.start() - 60):m.start()]
        line_start = text.rfind("\n", 0, m.start()) + 1
        block = text[line_start:m.start()].strip() in (">", "> -", "-")
        if block or re.search(r"\bexactly\b|\boptions?\b|\bthe text\b|\bgets\b", before):
            if not re.search(r"creator|[Cc]reador", before[-25:]):
                yield m.group()


class Group4aTexts(unittest.TestCase):
    """Grupo 4 4a (creator, 2026-12-03, approved list; odd/tasks/grupo4.md S1, L6–L8): the script and approval texts of
    the deck, the fixed notices while working, and no crew name or machinery word in anything the teacher sees."""

    def test_the_teacher_never_reads_a_crew_name_or_machinery_words(self):
        # nota 1 and plan L98: «claude NO DEBE mencionarlas, no tiene por qué hacerlo, se lo prohibo»
        for name, text in ALL_RULES.items():
            for quoted in teacher_texts(text):
                with self.subTest(file=name, text=quoted[:80]):
                    self.assertNotRegex(quoted.lower(), CREW)
                    self.assertNotRegex(quoted.lower(), r"\b(subagentes?|agentes?|herramientas?|tokens?)\b")
        self.assertRegex(LUFFY, r"never names the crew")

    def test_the_fixed_notices_while_working_exist(self):
        for text in ("«Estoy creando <documento> del <RA>. Le aviso cuando esté lista.»",       # nota 1
                     "«Estoy armando diez diapositivas de muestra con el diseño «<diseño>». Le aviso cuando estén listas.»",
                     "«Se acabó el uso disponible por ahora. <Documento> del <RA> quedó a medias y su archivo no cambió. "
                     "Cuando pueda seguir, escriba «seguí».»"):                                   # notas 7 and 69
            with self.subTest(text=text[:60]):
                self.assertIn(text, LUFFY + NAMI_DESIGN)

    def test_the_design_and_content_questions_name_their_step(self):
        # nota 5 and L6: «diseño de la presentación», «contenido de las diapositivas», «presentación» only for the PPTX
        self.assertIn("«¿Comenzamos con las propuestas de diseño de la presentación?»", LUFFY)
        self.assertIn("«Preparo tres propuestas de diseño para toda la presentación.»", LUFFY)
        self.assertIn("«Lo dejamos para otro momento.»", LUFFY)
        self.assertIn("«¿Comenzamos con el contenido de las diapositivas del RA <n>?»", LUFFY)
        self.assertNotIn("Comenzamos con la presentación", LUFFY + NAMI_APPROVAL + NAMI_DESIGN)
        self.assertNotIn("«Ahora es turno de la presentación", NAMI_APPROVAL + NAMI_DESIGN)

    def test_every_start_question_has_fixed_option_descriptions(self):
        # nota 5 and L13 (creator «si», 2026-12-05): the line under each button is fixed, never improvised
        for text in ("«Le propongo el contenido de cada diapositiva del RA <n>.»",
                     "«Empiezo a preparar <documento> del <RA>.»",
                     "«No se crea el material.»"):
            with self.subTest(text=text):
                self.assertIn(text, LUFFY)
        self.assertEqual(LUFFY.count("«Lo dejamos para otro momento.»"), 4)

    def test_the_script_is_one_condensed_message_per_outcome(self):
        # notas 9, 10, L7: one opener, one line per slide, one question per RA, no «El hilo», no theme-by-theme approval
        for text in ("«Esta es la propuesta de contenido de las diapositivas del RA <n>.»",
                     "«Portada: tema <t>, «<tema>»»", "«Diapositiva <k>: ",
                     "«¿Aprueba el contenido de las diapositivas del RA <n>?»"):
            with self.subTest(text=text):
                self.assertIn(text, NAMI_APPROVAL)
        for gone in ("El hilo", "¿Aprueba el contenido de «<tema>»?", "in the conversation, theme by theme"):
            with self.subTest(gone=gone):
                self.assertNotIn(gone, NAMI_APPROVAL)

    def test_the_count_question_asks_about_the_count(self):
        # nota 27: «"Aprueba 19 diapositivas para el RA XXX"»
        self.assertEqual(NAMI_APPROVAL.count("¿Aprueba <x> diapositivas para el RA <n>?»"), 2)
        self.assertEqual(NAMI_APPROVAL.count("«Sí, aprobar <x> diapositivas»"), 2)
        self.assertNotIn("Aprobar (<x> diapositivas)", NAMI_APPROVAL)

    def test_the_proposals_open_by_themselves_with_the_tool_that_published_them(self):
        # nota 8: «si es posible que se abra solo … no quiero que abrirlos automáticamente sea una necesidad de permisos»
        rule = NAMI_DESIGN[NAMI_DESIGN.index("**On Claude"):]
        rule = rule[:rule.index("\n")]
        self.assertIn("open", rule)
        self.assertIn("never a new permission", rule)
        self.assertIn("auto_open", rule)


if __name__ == "__main__":
    unittest.main()
