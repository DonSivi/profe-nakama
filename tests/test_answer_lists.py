"""Tests for answers in lists (creator, 2026-10-25): a multi-part answer is a numbered list, one part per line, and
an answer numbered inline inside one paragraph is refused (practices, exams, questionnaires).

Run: PROFE_NAKAMA_NO_REPORTS=1 <the plugin's Python> -m unittest discover -s tests
"""
import copy
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "plugins" / "profe-nakama" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from docx import Document  # noqa: E402

import practice_docx as p  # noqa: E402
from test_exam_docx import BASE, build as build_exam  # noqa: E402
from test_practice_checks import SPEC  # noqa: E402

INLINE = "1. Producto o servicio: una mejora. 2. Proceso: otra forma de hacerlo. 3. Mercado: clientes nuevos."
PARTS = ["Producto o servicio: una mejora.", "Proceso: otra forma de hacerlo.",
         ["Mercado: clientes nuevos.", "También se acepta: un canal de venta nuevo."]]


def practice(answer):
    spec = copy.deepcopy(SPEC)
    spec["partes"][0]["items"][0]["respuesta"] = answer
    return spec


class InlineNumbering(unittest.TestCase):
    def test_an_answer_numbered_inside_one_paragraph_is_refused(self):
        self.assertIn(("1.1.", "respuesta con numeración seguida en un solo párrafo: escríbala como lista"),
                      p.check_practice(practice(INLINE)))

    def test_a_list_or_a_plain_answer_passes(self):
        self.assertEqual(p.check_practice(practice(PARTS)), [])
        self.assertEqual(p.check_practice(practice("El paso 1.5 de la guía explica el proceso.")), [])


class ListLayout(unittest.TestCase):
    def test_a_list_answer_prints_one_part_per_line_with_a_hanging_indent(self):
        out = Path(tempfile.mkdtemp()) / "practica.docx"
        p.build(practice(PARTS), out)
        paras = Document(out).paragraphs
        head = next(i for i, q in enumerate(paras) if q.text == "Respuestas:")
        lines = paras[head + 1:head + 5]
        self.assertEqual([q.text for q in lines],
                         ["1. Producto o servicio: una mejora.", "2. Proceso: otra forma de hacerlo.",
                          "3. Mercado: clientes nuevos.", "– También se acepta: un canal de venta nuevo."])
        self.assertTrue(all(q.paragraph_format.first_line_indent < 0 for q in lines))
        self.assertGreater(lines[3].paragraph_format.left_indent, lines[2].paragraph_format.left_indent)


class InTheExam(unittest.TestCase):
    def test_the_exam_refuses_an_answer_numbered_inline(self):
        part = {"tipo": "caso", "instrumento": "Resolución de casos", "instruccion": "Lea el caso y responda.",
                "caso": "Una tienda vende ropa.", "items": [
                    {"ra": 1, "mide": "innovaciones de la tienda", "letra": "a", "pregunta": "¿Qué innovaciones aplica?", "puntos": 3, "respuesta": INLINE,
                     "diapositivas": [1]}]}
        result, _ = build_exam(dict(BASE, modalidad="escrita", total=3, partes=[part]))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("numeración seguida", result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
