import contextlib
import io
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugins" / "profe-nakama" / "scripts"))

import approved  # noqa: E402


class Approved(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.topic, self.material = self.tmp / "topic", self.tmp / "material"
        self.doc = self.material / "cuestionarios" / "Cuestionario RA1.docx"
        self.doc.parent.mkdir(parents=True)
        self.doc.write_bytes(b"v1")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_main(self, *argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = approved.main(list(argv))
        return code, out.getvalue()

    def test_save_keeps_one_copy_per_document_in_the_topic_folder(self):
        approved.save(self.topic, self.material, self.doc)
        self.doc.write_bytes(b"v2")
        copy = approved.save(self.topic, self.material, self.doc)
        self.assertEqual(copy, self.topic / "approved" / "cuestionarios" / "Cuestionario RA1.docx")
        self.assertEqual(copy.read_bytes(), b"v2")
        self.assertEqual(len(list((self.topic / "approved").rglob("*.docx"))), 1)

    def test_a_vanished_approved_document_is_restored(self):
        approved.save(self.topic, self.material, self.doc)
        self.doc.unlink()
        code, out = self.run_main("check", "--restore", str(self.topic), str(self.material))
        self.assertEqual(code, 1)
        self.assertEqual(out, "«Cuestionario RA1.docx» no estaba en la carpeta: lo repuse desde la copia aprobada.\n")
        self.assertEqual(self.doc.read_bytes(), b"v1")

    def test_drop_removes_the_copy_but_never_the_document(self):
        approved.save(self.topic, self.material, self.doc)
        self.assertEqual(self.run_main("drop", str(self.topic), str(self.material), str(self.doc)), (0, ""))
        self.assertFalse((self.topic / "approved" / "cuestionarios" / "Cuestionario RA1.docx").exists())
        self.assertTrue(self.doc.exists())

    def test_nothing_missing_prints_nothing(self):
        approved.save(self.topic, self.material, self.doc)
        self.assertEqual(self.run_main("check", str(self.topic), str(self.material)), (0, ""))


if __name__ == "__main__":
    unittest.main()
