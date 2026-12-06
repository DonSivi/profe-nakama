"""Tests for scripts/specialty_share.py (creator, 2026-10-25; notes L116-118): warn when almost all cases are in the
specialty.

Run: PROFE_NAKAMA_NO_REPORTS=1 <the plugin's Python> -m unittest discover -s tests
"""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "plugins" / "profe-nakama" / "scripts"))

import specialty_share as ss  # noqa: E402


class Share(unittest.TestCase):
    def setUp(self):
        self.hidden = Path(tempfile.mkdtemp())
        (self.hidden / "practices").mkdir()
        (self.hidden / "project").mkdir()

    def tearDown(self):
        shutil.rmtree(self.hidden, ignore_errors=True)

    def write(self, folder, name, spec):
        (self.hidden / folder / name).write_text(json.dumps(spec), encoding="utf-8")

    def test_almost_all_cases_in_the_specialty_warn(self):
        self.write("practices", "p1.json", {"oficios": ["Informática y redes", "Informática y redes"]})
        self.write("project", "pr.json", {"grupos": [{"oficio": "informatica y redes"}, {"oficio": "Turismo"}]})
        self.assertEqual(ss.share(self.hidden, "Informática y redes"), (3, 4))
        self.assertEqual(ss.main([str(self.hidden), "Informática y redes"]), 1)

    def test_a_varied_topic_passes(self):
        self.write("practices", "p1.json", {"oficios": ["Informática y redes", "Agricultura"], "partes": [
            {"casos_grupo": [{"oficio": "Salud"}, {"oficio": "Comercio"}]}]})
        self.assertEqual(ss.main([str(self.hidden), "Informática y redes"]), 0)


if __name__ == "__main__":
    unittest.main()
