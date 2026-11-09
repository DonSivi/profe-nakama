"""The summary takes exactly 2 pages per learning outcome, always (creator, 2026-11-08, inventory S3/S4): never offered
more; only a teacher's preference (spec key «paginas», written from the preferences) gives an RA another number."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from test_page_check import ARIAL  # noqa: E402
from test_way_outs import run  # noqa: E402

TEXT = "Una red conecta equipos para compartir información y recursos entre las personas de una oficina. " * 6


def build(paragraphs, paginas=None):
    from test_anthology_docx import build as anthology
    r, base = anthology()
    assert r.returncode == 0, r.stderr
    outcome = {"numero": 1, "texto": "Describir las redes.", "bloques": [{"p": TEXT}] * paragraphs}
    if paginas:
        outcome["paginas"] = paginas
    tmp = Path(tempfile.mkdtemp())
    (tmp / "s.json").write_text(json.dumps({"unidad": "Redes de prueba", "resultados": [outcome]}, ensure_ascii=False),
                                encoding="utf-8")
    return run("summary_docx.py", base, tmp / "s.json", tmp / "Resumen.docx")


@unittest.skipUnless(ARIAL.exists(), "the page model measures text with the macOS Arial files")
class ExactlyTwoPages(unittest.TestCase):
    def test_an_outcome_on_exactly_two_pages_passes(self):
        r = build(8)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Páginas por RA: {1: 2}", r.stdout)

    def test_an_outcome_over_two_pages_is_refused(self):
        r = build(12)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("pasan de sus páginas", r.stderr)

    def test_sshort_way_out(self):
        """An outcome on one page is refused; the way out is adding more of the Antología's content."""
        r = build(3)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("no llenan sus páginas", r.stderr)
        self.assertEqual(build(8).returncode, 0)   # more of the Antología's content added

    def test_the_summary_never_proposes_more_pages(self):
        r = build(8)
        self.assertNotIn("impar", r.stdout)
        self.assertNotIn("ampliar", r.stdout)

    def test_a_teacher_preference_sets_the_pages_of_an_outcome(self):
        self.assertEqual(build(12, paginas=3).returncode, 0)
        self.assertIn("no llenan sus páginas", build(8, paginas=3).stderr)


if __name__ == "__main__":
    unittest.main()
