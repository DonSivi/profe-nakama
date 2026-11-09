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


class Extras(unittest.TestCase):
    """Creator, 2026-10-25 (notes L61-64): files and folders no rule names are reported."""

    def setUp(self):
        import tempfile
        self.tmp = Path(tempfile.mkdtemp())
        self.material, self.hidden = self.tmp / "material", self.tmp / "hidden"
        (self.material / "practicas" / "RA1").mkdir(parents=True)
        (self.material / "practicas" / "RA1" / "Práctica 1 RA1 - La soda.docx").write_bytes(b"x")
        (self.material / "programa.pdf").write_bytes(b"x")          # the teacher's own file, beside the folders
        (self.hidden / "practices").mkdir(parents=True)
        (self.hidden / "book.md").write_text("x", encoding="utf-8")

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_a_clean_job_has_no_extras(self):
        self.assertEqual(catalog.extras(self.material, self.hidden), [])

    def test_nakama_is_never_an_extra(self):
        # G2 (S11): «Nakama.txt» carries the job's progress; it is never offered to the Trash.
        (self.material / "Nakama.txt").write_text("x", encoding="utf-8")
        (self.material / "practicas" / "Nakama.txt").write_text("x", encoding="utf-8")
        self.assertEqual(catalog.extras(self.material, self.hidden), [])

    def test_copies_and_improvised_folders_are_reported(self):
        (self.material / "practicas" / "RA1" / "Práctica 1 RA1 - La soda (copia).docx").write_bytes(b"x")
        (self.hidden / "respaldo").mkdir()
        (self.hidden / "book.md.old").write_text("x", encoding="utf-8")
        self.assertEqual(catalog.extras(self.material, self.hidden), [
            "«practicas/RA1/Práctica 1 RA1 - La soda (copia).docx» no es un documento de profe-nakama",
            "«book.md.old» en la carpeta oculta del tema: ninguna regla lo pide",
            "«respaldo» en la carpeta oculta del tema: ninguna regla lo pide"])


if __name__ == "__main__":
    unittest.main()
