import sys
import unicodedata
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugins" / "profe-nakama" / "scripts"))

import catalog  # noqa: E402

M = Path("/tmp/material")


class Catalog(unittest.TestCase):
    def test_every_catalog_document_passes(self):
        files = ["antología/Antología Oportunidades.docx", "resumen/Resumen Oportunidades.docx",
                 "cuestionarios/Cuestionario RA1.docx", "practicas/RA2/Práctica 1 RA2 - El cartel.docx",
                 "presentaciones/Oportunidades de negocios.pptx", "proyecto/Proyecto Grupo 3 - Feria.docx",
                 "examen/Examen Oportunidades.docx", "planeamiento/Plan de práctica pedagógica.docx"]
        self.assertEqual(catalog.outside(M, [M / f for f in files]), [])

    def test_an_invented_document_is_refused(self):
        self.assertEqual(catalog.outside(M, [M / "practicas/RA2/Actividad RA2 - Las clases de repaso.docx"]),
                         ["«Actividad RA2 - Las clases de repaso.docx» no es un documento de profe-nakama: no se entrega."])

    def test_a_practice_in_another_outcome_folder_is_refused(self):
        self.assertEqual(len(catalog.outside(M, [M / "practicas/RA1/Práctica 1 RA2 - X.docx"])), 1)

    def test_decomposed_accents_from_macos_still_match(self):
        name = unicodedata.normalize("NFD", "planeamiento/Plan de práctica pedagógica.docx")
        self.assertEqual(catalog.outside(M, [M / name]), [])

    def test_the_command_ends_with_1_on_a_refusal(self):
        self.assertEqual(catalog.main([str(M), str(M / "approved/Antología.docx")]), 1)


if __name__ == "__main__":
    unittest.main()
