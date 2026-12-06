"""Tests for the questionnaire checks in scripts/questionnaire_docx.py: review questions, never cases, and one
thing per question (usopp, questions.md).

Run: PROFE_NAKAMA_NO_REPORTS=1 <the plugin's Python> -m unittest discover -s tests
"""
import sys
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "plugins" / "profe-nakama" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import questionnaire_docx as q  # noqa: E402

PROSE = "El mercado de Costa Rica reúne la oferta y la demanda. La Cámara de Comercio orienta a las pymes."


def found(question):
    return [p for _q, p in q.check_questions([question], PROSE)]


class CaseQuestions(unittest.TestCase):
    def test_a_short_direct_question_passes(self):
        self.assertEqual(found("¿Qué es el mercado?"), [])
        self.assertEqual(found("¿Qué diferencia hay entre la oferta y la demanda?"), [])
        self.assertEqual(found("¿Por qué conviene a las pymes acudir a la Cámara de Comercio en Costa Rica?"), [])

    def test_a_long_statement_is_a_case(self):
        long = "¿" + " ".join(["palabra"] * 25) + " final?"
        self.assertEqual(found(long), ["parece un caso: más de 25 palabras"])

    def test_a_character_is_a_case(self):
        self.assertEqual(found("¿Qué debería hacer Andrea con su negocio?"), ["parece un caso: nombra a Andrea"])

    def test_an_amount_is_a_case(self):
        self.assertEqual(found("¿Cuánto gana si vende a ₡5000 cada producto?"), ["parece un caso: lleva montos"])


class CompoundQuestions(unittest.TestCase):
    def test_two_questions_in_one_are_reported(self):
        self.assertEqual(found("¿Qué es el mercado y cuáles son sus elementos?"), ["pide más de una cosa"])
        self.assertEqual(found("¿Qué es una necesidad? ¿Qué es un deseo?"), ["pide más de una cosa"])
        self.assertEqual(found("¿Qué es el entorno y en qué se diferencian sus niveles?"), ["pide más de una cosa"])

    def test_a_y_between_two_nouns_passes(self):
        self.assertEqual(found("¿En qué se diferencian la oferta y la demanda?"), [])


if __name__ == "__main__":
    unittest.main()
