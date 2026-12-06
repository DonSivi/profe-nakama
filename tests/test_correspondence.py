"""Tests for the matching item of exams and practices (correspondencia / «Asocie»): concepts with a random symbol,
descriptions without letters, each with its parenthesis, and the answer as the symbols in description order
(creator, 2026-10-25 and 2026-11-01).

Run: PROFE_NAKAMA_NO_REPORTS=1 <the plugin's Python> -m unittest discover -s tests
"""
import copy
import random
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "plugins" / "profe-nakama" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import practice_docx as p  # noqa: E402
from test_exam_docx import BASE, build, paragraphs  # noqa: E402
from test_practice_checks import SPEC, RUBRIC  # noqa: E402

PAIRS = [["Confidencialidad", "Solo quien tiene permiso puede ver la información."],
         ["Integridad", "La información no se altera sin autorización."],
         ["Disponibilidad", "La información está accesible cuando se necesita."],
         ["Autenticación", "Comprueba que alguien es quien dice ser."]]


def solve(rows, answer):
    """Each description's concept, read back from the symbols of the answer."""
    by_symbol = {r[0].split(" - ", 1)[0]: r[0].split(" - ", 1)[1] for r in rows}
    return {r[2]: by_symbol[s] for r, s in zip(rows, answer.split(", "))}


class Matching(unittest.TestCase):
    def test_concepts_take_symbols_and_the_answer_matches_every_description(self):
        rows, answer = p.correspondence(PAIRS, random.Random(3))
        self.assertTrue(all(r[0][0] in "%$@*#" and r[0][1:4] == " - " for r in rows))
        self.assertEqual(len({r[0][0] for r in rows}), 4)
        self.assertTrue(all(r[1].strip() == "(       )".strip() for r in rows))
        self.assertEqual(solve(rows, answer), {d: c for c, d in PAIRS})

    def test_descriptions_carry_no_letters(self):
        rows, _ = p.correspondence(PAIRS, random.Random(5))
        self.assertFalse([r for r in rows if r[2][:2] in ("A.", "B.", "C.", "D.", "a)", "b)")])

    def test_symbols_and_order_change_from_one_build_to_another(self):
        builds = {tuple(map(tuple, p.correspondence(PAIRS, random.Random(s))[0])) for s in range(6)}
        self.assertGreater(len(builds), 1)

    def test_more_than_five_concepts_are_refused(self):
        with self.assertRaisesRegex(ValueError, "máximo 5"):
            p.correspondence(PAIRS + [["A", "a"], ["B", "b"]])


class InTheExam(unittest.TestCase):
    def test_the_exam_prints_symbols_no_letters_and_the_symbol_answer(self):
        from test_exam_short_answer import THEMES, antologia
        # Each correspondence names its one topic, checked against the approved Antología (creator, 2026-11-21).
        part = {"tipo": "correspondencia", "instrumento": "Correspondencia", "ra": 1,
                "tema": "Seguridad de la información",
                "instruccion": "Escriba en cada paréntesis el símbolo del concepto. Cada símbolo se usa una vez.",
                "filas": PAIRS}
        result, out = build(dict(BASE, modalidad="escrita", total=4, partes=[part],
                                 material_aprobado=[str(antologia(tempfile.mkdtemp(), THEMES))]))
        self.assertEqual(result.returncode, 0, result.stderr)
        texts = paragraphs(out)
        concepts = [t for t in texts if t[:1] in "%$@*#" and " - " in t]
        self.assertEqual(len(concepts), 4)
        answer = next(t for t in texts if t.count(",") == 3 and set(t.replace(", ", "").strip(".")) <= set("%$@*#"))
        rows = [[c, "", d] for c, d in zip(concepts, [t for t in texts if t in {d for _c, d in PAIRS}])]
        self.assertEqual(solve(rows, answer.rstrip(".")), {d: c for c, d in PAIRS})


class InThePractice(unittest.TestCase):
    def test_an_asocie_item_builds_its_table_and_its_answer(self):
        spec = copy.deepcopy(SPEC)
        spec["partes"].append({"titulo": "Parte 2 – Asocie", "items": [
            {"id": "2.1.", "pregunta": "Escriba en cada paréntesis el símbolo del concepto.", "correspondencia": PAIRS,
             "aspecto": "Asocie", "rubrica": RUBRIC}]})
        out = Path(tempfile.mkdtemp()) / "practica.docx"
        p.build(spec, out)
        texts = paragraphs(out)
        self.assertEqual(len([t for t in texts if t[:1] in "%$@*#" and " - " in t]), 4)
        self.assertTrue(any(t.startswith("Respuesta:") and t.count(",") == 3 for t in texts))


if __name__ == "__main__":
    unittest.main()
