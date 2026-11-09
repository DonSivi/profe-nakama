import contextlib
import io
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugins" / "profe-nakama" / "scripts"))

import preflight  # noqa: E402


class Preflight(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_main(self, *argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = preflight.main(list(argv))
        return code, out.getvalue()

    def test_an_open_presentation_stops_the_launch(self):
        deck = self.tmp / "Presentación.pptx"
        deck.write_bytes(b"x")
        (self.tmp / "~$Presentación.pptx").write_bytes(b"x")
        code, out = self.run_main("--closed", str(deck))
        self.assertEqual(code, 1)
        self.assertEqual(out, "«Presentación.pptx» está abierto: guardalo y cerralo, y avisame para seguir.\n")

    def test_word_lock_with_the_first_letters_dropped_counts_as_open(self):
        doc = self.tmp / "Cuestionario RA1.docx"
        doc.write_bytes(b"x")
        (self.tmp / "~$estionario RA1.docx").write_bytes(b"x")
        self.assertTrue(preflight.is_open(doc))

    def test_a_closed_document_and_existing_inputs_pass_silently(self):
        doc = self.tmp / "Antología.docx"
        doc.write_bytes(b"x")
        (self.tmp / "~$otro.docx").write_bytes(b"x")              # another document's lock
        self.assertEqual(self.run_main("--closed", str(doc), "--exists", str(doc)), (0, ""))

    def test_a_missing_input_is_named(self):
        code, out = self.run_main("--exists", str(self.tmp / "book.md"))
        self.assertEqual((code, out), (1, "No encuentro «book.md», que hace falta para este paso.\n"))

    def test_missing_components_are_named(self):
        code, out = self.run_main("--packages", str(self.tmp))
        if code == 0:
            self.skipTest("the components are installed system-wide")
        self.assertIn("Faltan componentes para armar los documentos", out)

    def test_components_without_a_folder_are_checked_in_the_running_python(self):
        """The launcher's environment holds the components inside its own venv: `--packages` alone checks them
        there, and an absent folder is never added to the search path."""
        from unittest import mock
        found = {"docx", "pptx", "lxml", "PIL", "numpy"}
        spec = lambda name: object() if name in found else None  # noqa: E731
        with mock.patch.object(preflight.importlib.util, "find_spec", side_effect=spec):
            before = list(sys.path)
            self.assertEqual(self.run_main("--packages"), (0, ""))
            self.assertEqual(self.run_main("--packages", str(self.tmp / "absent")), (0, ""))
            self.assertEqual(sys.path, before)
            found.discard("numpy")
            self.assertEqual(self.run_main("--packages"),
                             (1, "Faltan componentes para armar los documentos (numpy).\n"))


class FontsAndPhotos(unittest.TestCase):
    """Creator, 2026-11-02 (notes L597): the preflight also checks the fonts and that the photo bank answers."""

    def test_a_fonts_folder_without_font_files_is_named(self):
        import tempfile
        empty = tempfile.mkdtemp()
        self.assertEqual(preflight.problems(fonts=empty),
                         ["Faltan las fuentes de la presentación: hay que descargarlas de nuevo antes de seguir."])
        Path(empty, "Jost-Regular.ttf").write_bytes(b"x")
        self.assertEqual(preflight.problems(fonts=empty), [])

    def test_a_photo_bank_that_does_not_answer_is_named(self):
        from unittest import mock
        with mock.patch.object(preflight, "bank_answers", return_value=False):
            self.assertEqual(preflight.problems(photos=True),
                             ["El banco de fotos no responde: revisá la conexión a internet y avisame para seguir."])
        with mock.patch.object(preflight, "bank_answers", return_value=True):
            self.assertEqual(preflight.problems(photos=True), [])


if __name__ == "__main__":
    unittest.main()
