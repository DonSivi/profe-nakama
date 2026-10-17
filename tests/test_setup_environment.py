"""Tests for scripts/setup_environment.py: checking and installing the plugin's Python dependencies.

Run: python3 -m unittest discover -s tests
"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "plugins" / "profe-nakama" / "scripts" / "setup_environment.py"


def run(*args, env=None):
    return subprocess.run([sys.executable, "-I", str(SCRIPT), *args], capture_output=True, text=True, env=env)


class CheckOnly(unittest.TestCase):
    def test_empty_folder_reports_every_missing_component_and_fails(self):
        result = run("--revisar", tempfile.mkdtemp())
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        for name in ("python-docx", "python-pptx", "lxml", "Pillow", "numpy"):
            self.assertIn(name, result.stdout)

    def test_check_never_installs(self):
        target = Path(tempfile.mkdtemp())
        run("--revisar", str(target))
        self.assertEqual(list(target.iterdir()), [])

    def test_missing_folder_argument_explains_usage(self):
        result = run()
        self.assertEqual(result.returncode, 2)
        self.assertIn("Uso:", result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
