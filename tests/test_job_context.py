"""Tests for scripts/job_context.py: the session-start notice that a folder already holds a profe-nakama job.

Run: PYTHONPATH=<python components> python3 -m unittest discover -s tests
"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "plugins" / "profe-nakama" / "scripts" / "job_context.py"


def run(cwd):
    result = subprocess.run([sys.executable, str(SCRIPT)], input=json.dumps({"cwd": str(cwd)}),
                            capture_output=True, text=True)
    return result.returncode, result.stdout


def mark(folder, title):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / ".profe-nakama").write_text(json.dumps({"id": "t1", "topic": title}), encoding="utf-8")


class JobContext(unittest.TestCase):
    # creator, 2026-10-24: the name is needed only to start; a folder that already holds a job needs no name.
    def setUp(self):
        self.base = Path(tempfile.mkdtemp())

    def context(self, cwd):
        code, out = run(cwd)
        self.assertEqual(code, 0)
        return json.loads(out)["hookSpecificOutput"]["additionalContext"] if out.strip() else None

    def test_folder_without_a_job_gets_nothing(self):
        self.assertIsNone(self.context(self.base))

    def test_job_folder_tells_claude_to_use_luffy_without_the_name(self):
        mark(self.base, "Internet de todo")
        text = self.context(self.base)
        self.assertIn("Internet de todo", text)
        self.assertIn("profe-nakama:luffy", text)

    def test_subfolder_of_a_job_is_recognized(self):
        mark(self.base, "Redes")
        (self.base / "antología").mkdir()
        self.assertIn("Redes", self.context(self.base / "antología"))

    def test_folder_holding_job_folders_is_recognized(self):
        mark(self.base / "Unidad 1", "Redes")
        mark(self.base / "Unidad 2", "Bases de datos")
        text = self.context(self.base)
        self.assertIn("Redes", text)
        self.assertIn("Bases de datos", text)

    def test_broken_input_never_fails_the_session(self):
        result = subprocess.run([sys.executable, str(SCRIPT)], input="not json", capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)


if __name__ == "__main__":
    unittest.main()
