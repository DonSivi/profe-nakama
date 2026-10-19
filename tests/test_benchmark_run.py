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
            (Path(cwd) / "antología").mkdir()
            (Path(cwd) / "antología" / "Antología.docx").write_text("x", encoding="utf-8")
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
        kept = self.output / "1.0.0" / "antologia-ra1-gentle-ai"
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

    def test_a_usage_limit_keeps_the_work_gives_the_folder_back_and_the_next_run_goes_on(self):
        calls = []

        def limited(args, cwd, timeout=3600):
            calls.append(args)
            if len(calls) == 1:
                (Path(cwd) / "borrador.md").write_text("hecho", encoding="utf-8")
                (self.hidden / "topics" / "Tema").mkdir(parents=True)
                return {"result": "Listo el RA 1."}
            raise benchmark_run.LimitReached("You've hit your session limit", None)

        with mock.patch.object(benchmark_run, "claude", limited), \
                mock.patch.object(benchmark_run, "teacher_reply", lambda *a: "Aprobado."), \
                contextlib.redirect_stderr(io.StringIO()):
            paused = benchmark_run.run("antologia-ra1", wait=False)
        kept = self.output / "1.0.0" / "antologia-ra1-gentle-ai"
        self.assertTrue(paused["paused"])
        self.assertEqual(self.real_profile(), {"teacher": "real"})
        self.assertFalse(self.aside.exists())
        self.assertEqual((kept / "material" / "borrador.md").read_text(encoding="utf-8"), "hecho")
        state = json.loads((kept / "state.json").read_text(encoding="utf-8"))
        self.assertEqual(state["turn"], 1)

        seen = {}

        def goes_on(args, cwd, timeout=3600):
            (Path(cwd) / "antología").mkdir(exist_ok=True)
            (Path(cwd) / "antología" / "Antología.docx").write_text("x", encoding="utf-8")
            seen["args"], seen["topic"] = args, (self.hidden / "topics" / "Tema").is_dir()
            seen["doc"] = (Path(cwd) / "borrador.md").exists()
            return {"result": "Todo listo."}

        with mock.patch.object(benchmark_run, "claude", goes_on), \
                mock.patch.object(benchmark_run, "teacher_reply", lambda *a: "FIN"), \
                mock.patch.object(benchmark_run.metrics, "record", lambda *a: {"mode": "clean", "session": {"cost_usd": 0}}), \
                mock.patch.object(benchmark_run, "session_file", lambda sid: Path("x")):
            done = benchmark_run.run("antologia-ra1")
        self.assertTrue(done["finished"])
        self.assertEqual(done["turns"], 2)
        self.assertIn("--resume", seen["args"])
        self.assertTrue(seen["topic"] and seen["doc"])
        self.assertFalse((kept / "state.json").exists())
        self.assertEqual(self.real_profile(), {"teacher": "real"})

    def test_the_run_ends_when_the_documents_exist_not_when_the_teacher_says_so(self):
        sent = []

        def plugin(args, cwd, timeout=3600):
            sent.append(args[1])
            if len(sent) == 3:
                (Path(cwd) / "antología").mkdir()
                (Path(cwd) / "antología" / "Antología.docx").write_text("x", encoding="utf-8")
            return {"result": "¿Aprueba?"}

        with mock.patch.object(benchmark_run, "claude", plugin), \
                mock.patch.object(benchmark_run, "teacher_reply", lambda *a: "FIN"), \
                mock.patch.object(benchmark_run.metrics, "record", lambda *a: {"mode": "clean", "session": {"cost_usd": 0}}), \
                mock.patch.object(benchmark_run, "session_file", lambda sid: Path("x")):
            result = benchmark_run.run("antologia-ra1")
        self.assertTrue(result["finished"])
        self.assertEqual(result["turns"], 3)
        self.assertNotIn("FIN", sent)

    def test_a_failed_run_keeps_what_it_made(self):
        def broken(args, cwd, timeout=3600):
            (Path(cwd) / "a.docx").write_text("x", encoding="utf-8")
            raise RuntimeError("claude terminó con 1")

        with mock.patch.object(benchmark_run, "claude", broken), self.assertRaises(RuntimeError):
            benchmark_run.run("antologia-ra1")
        self.assertTrue((self.output / "1.0.0" / "antologia-ra1-gentle-ai" / "material" / "a.docx").exists())


class ResetTime(unittest.TestCase):
    def test_the_reset_time_is_read_from_the_limit_message(self):
        from datetime import datetime
        from zoneinfo import ZoneInfo
        zone = ZoneInfo("America/Costa_Rica")
        at = benchmark_run.reset_time("You've hit your session limit · resets 3:20pm (America/Costa_Rica)",
                                      datetime(2026, 10, 18, 11, 47, tzinfo=zone))
        self.assertEqual(at, datetime(2026, 10, 18, 15, 20, tzinfo=zone))
        late = benchmark_run.reset_time("resets 9am (America/Costa_Rica)", datetime(2026, 10, 18, 22, 0, tzinfo=zone))
        self.assertEqual(late, datetime(2026, 10, 19, 9, 0, tzinfo=zone))
        self.assertIsNone(benchmark_run.reset_time("otro error"))


if __name__ == "__main__":
    unittest.main()
