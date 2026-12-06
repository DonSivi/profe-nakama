"""Tests for scripts/proposal_checks.py (creator, 2026-11-02; notes L238-255): the three design directions differ in
colour, a new round never reuses a rejected direction's dominant colours, and the cover holds only the unit and the
teacher's name.

Run: PROFE_NAKAMA_NO_REPORTS=1 <the plugin's Python> -m unittest discover -s tests
"""
import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "plugins" / "profe-nakama" / "scripts"))

import proposal_checks as pc  # noqa: E402

BASE = {
    "unidad": "Oportunidades de negocios", "docente": "Nombre del docente",
    "direcciones": [
        {"nombre": "Noche", "paleta": {"fondo": "14213D", "texto": "F5F5F0", "acento": "FCA311", "apoyo": "4A90A4"},
         "portada": ["Oportunidades de negocios", "Nombre del docente"]},
        {"nombre": "Papel", "paleta": {"fondo": "FAF7F2", "texto": "1F1F1F", "acento": "D7263D", "apoyo": "1B998B"},
         "portada": ["Oportunidades de negocios", "Nombre del docente"]},
        {"nombre": "Lima", "paleta": {"fondo": "E8F5D0", "texto": "263238", "acento": "6A4C93", "apoyo": "FF8C42"},
         "portada": ["Oportunidades de negocios", "Nombre del docente"]},
    ],
    "rechazadas": [],
}


class Proposals(unittest.TestCase):
    def test_three_different_directions_pass(self):
        self.assertEqual(pc.problems(BASE), [])

    def test_two_directions_with_nearly_the_same_colours_fail(self):
        d = copy.deepcopy(BASE)
        d["direcciones"][1]["paleta"] = {"fondo": "16233F", "texto": "F2F2EE", "acento": "F9A51A", "apoyo": "4C8FA0"}
        self.assertEqual(pc.problems(d), ["«Noche» y «Papel» usan colores casi iguales: las direcciones deben diferir de verdad"])

    def test_reusing_a_rejected_dominant_colour_fails(self):
        d = copy.deepcopy(BASE)
        d["rechazadas"] = [{"nombre": "Verde viejo", "paleta": {"fondo": "5A3E36", "acento": "6B8E23"}}]
        d["direcciones"][2]["paleta"]["acento"] = "6E9025"
        self.assertEqual(pc.problems(d), ["«Lima» reusa el color dominante (acento) de «Verde viejo», que el docente rechazó"])

    def test_a_cover_with_the_course_or_school_fails(self):
        d = copy.deepcopy(BASE)
        d["direcciones"][0]["portada"].append("Undécimo año")
        self.assertEqual(pc.problems(d), ["la portada de «Noche» lleva datos de más: Undécimo año "
                                          "(solo la unidad y el nombre del docente)"])


if __name__ == "__main__":
    unittest.main()
