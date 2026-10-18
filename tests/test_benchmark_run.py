"""Tests for tools/benchmark_run.py: an unattended run never loses the teacher's real hidden folder.

Run: PYTHONPATH=<python-packages> python3 -m unittest discover -s tests
"""
import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import benchmark_run  # noqa: E402


class HiddenFolder(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.hidden, self.aside = self.tmp / ".profe-nakama", self.tmp / ".profe-nakama-aside"
        (self.hidden / "preferences").mkdir(parents=True)
        (self.hidden / "preferences" / "profile.json").write_text('{"teacher": "real"}', encoding="utf-8")
        self.output = self.tmp / "output"
        self.patches = [mock.patch.object(benchmark_run, "HIDDEN", self.hidden),
                        mock.patch.object(benchmark_run, "ASIDE", self.aside),
                        mock.patch.object(benchmark_run, "OUTPUT", self.output)]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def real_profile(self):
        return json.loads((self.hidden / "preferences" / "profile.json").read_text(encoding="utf-8"))

    def test_a_run_starts_with_a_placeholder_profile_and_gives_the_real_folder_back(self):
        seen = {}

        def fake_claude(args, cwd, timeout=3600):
            seen["profile"] = json.loads((self.hidden / "preferences" / "profile.json").read_text(encoding="utf-8"))
            (self.hidden / "topics" / "Tema").mkdir(parents=True)
            return {"result": "Listo."}

        with mock.patch.object(benchmark_run, "claude", fake_claude), \
                mock.patch.object(benchmark_run, "teacher_reply", lambda *a: "FIN"), \
                mock.patch.object(benchmark_run.metrics, "record", lambda *a: {"mode": "clean", "session": {"cost_usd": 0}}), \
                mock.patch.object(benchmark_run, "session_file", lambda sid: Path("x")):
            result = benchmark_run.run("antologia-ra1")
        self.assertEqual(seen["profile"]["teacher"], "Nombre del docente")
        self.assertEqual(self.real_profile(), {"teacher": "real"})
        self.assertFalse(self.aside.exists())
        self.assertTrue(result["finished"])
        kept = self.output / "1.0.0" / "antologia-ra1-clean"
        self.assertTrue((kept / "hidden" / "topics" / "Tema").is_dir())
        self.assertTrue((kept / "material" / "programa.md").exists())

    def test_a_failed_run_gives_the_real_folder_back(self):
        def broken(args, cwd, timeout=3600):
            raise RuntimeError("claude terminó con 1")

        with mock.patch.object(benchmark_run, "claude", broken), self.assertRaises(RuntimeError):
            benchmark_run.run("antologia-ra1")
        self.assertEqual(self.real_profile(), {"teacher": "real"})
        self.assertFalse(self.aside.exists())

    def test_a_folder_left_aside_by_a_killed_run_comes_back_and_the_other_goes_to_the_trash(self):
        self.hidden.rename(self.aside)
        (self.hidden / "topics").mkdir(parents=True)          # what the killed run left in its place
        trashed = []
        with mock.patch.dict(sys.modules, {"trash": mock.Mock(to_trash=lambda p: (trashed.append(p), shutil.rmtree(p)))}):
            with contextlib.redirect_stdout(io.StringIO()):
                benchmark_run.main(["antologia-ra1", "--dry-run"])
        self.assertEqual(self.real_profile(), {"teacher": "real"})
        self.assertEqual(trashed, [self.hidden])
        self.assertFalse(self.aside.exists())


if __name__ == "__main__":
    unittest.main()
