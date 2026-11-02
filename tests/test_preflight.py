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


if __name__ == "__main__":
    unittest.main()
