"""Tests for scripts/job_context.py: the session-start notice that a folder already holds a profe-nakama job.

Run: PROFE_NAKAMA_NO_REPORTS=1 <the plugin's Python> -m unittest discover -s tests
"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "plugins" / "profe-nakama" / "scripts" / "job_context.py"


def run(cwd, source=None, home=None):
    import os
    payload = {"cwd": str(cwd), **({"source": source} if source else {})}
    env = dict(os.environ, PROFE_NAKAMA_HOME=str(home)) if home else None
    result = subprocess.run([sys.executable, str(SCRIPT)], input=json.dumps(payload),
                            capture_output=True, text=True, env=env)
    return result.returncode, result.stdout


def mark(folder, title):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / ".profe-nakama").write_text(json.dumps({"id": "t1", "topic": title}), encoding="utf-8")


def nakama(folder, title):
    """A «Nakama.txt» as nakama.py writes it (only its header matters here)."""
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "Nakama.txt").write_text(
        "Este archivo guarda el avance de su material. No lo borre ni lo modifique.\n\n"
        f"-----BEGIN PROFE-NAKAMA-----\nformat: 1\nid: t2\ntopic: {title}\nsaved: 2026-11-08T00:00:00.000000Z\n"
        "sha256: 00\n\nAAAA\n-----END PROFE-NAKAMA-----\n", encoding="utf-8")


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

    def test_a_folder_with_nakama_is_recognized(self):
        nakama(self.base / "Unidad 3", "Redes de computadoras")
        self.assertIn("Redes de computadoras", self.context(self.base / "Unidad 3"))
        self.assertIn("Redes de computadoras", self.context(self.base))

    def test_a_nakama_file_of_the_teacher_without_the_block_is_not_a_job(self):
        (self.base / "Nakama.txt").write_text("Mis apuntes sobre One Piece.", encoding="utf-8")
        self.assertIsNone(self.context(self.base))

    def test_broken_input_never_fails_the_session(self):
        result = subprocess.run([sys.executable, str(SCRIPT)], input="not json", capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)


class AfterCompaction(unittest.TestCase):
    """Creator, 2026-11-02: after Claude compacts the conversation, luffy gets the job's tracker back in full, so
    nothing depends on the automatic summary (teachers without Engram)."""

    def setUp(self):
        self.base = Path(tempfile.mkdtemp())
        self.home = self.base / "home"
        hidden = self.home / "topics" / "Internet de todo"
        hidden.mkdir(parents=True)
        (hidden / "topic.json").write_text(json.dumps({"id": "t1", "topic": "Internet de todo"}), encoding="utf-8")
        (hidden / "tracker.md").write_text("RA1 aprobado: Antología y cuestionario. Sigue: práctica del RA1.",
                                           encoding="utf-8")
        self.material = self.base / "material"
        mark(self.material, "Internet de todo")

    def context(self, source):
        code, out = run(self.material, source, self.home)
        self.assertEqual(code, 0)
        return json.loads(out)["hookSpecificOutput"]["additionalContext"]

    def test_after_a_compaction_the_tracker_comes_back(self):
        text = self.context("compact")
        self.assertIn("profe-nakama:luffy", text)
        self.assertIn("RA1 aprobado: Antología y cuestionario. Sigue: práctica del RA1.", text)

    def test_a_new_session_gets_only_the_notice(self):
        self.assertNotIn("RA1 aprobado", self.context("startup"))

    def test_a_material_without_antologia_creates_nothing(self):
        """Nota 128: once the teacher went on without an Antología, profe-nakama creates nothing in that folder: it stays
        off unless named, and a request to create gets the one fixed answer."""
        tracker = self.home / "topics" / "Internet de todo" / "tracker.md"
        tracker.write_text("Inicio del material.\n- no-anthology: 2026-11-10\n", encoding="utf-8")
        for source in ("startup", "compact"):
            text = self.context(source)
            self.assertIn("«No es posible crear documentos con profe-nakama sin una Antología que cubra sus temas.»", text)
            self.assertIn("Do not use profe-nakama for requests that do not name it", text)
        tracker.write_text("RA1 aprobado.\n", encoding="utf-8")
        self.assertNotIn("No es posible", self.context("startup"))   # a material with its Antología: as always

    def folders_line(self, text):
        hidden = self.home / "topics" / "Internet de todo"
        line = next((l for l in text.splitlines() if l.startswith("On this computer the material folder is ")), None)
        self.assertIsNotNone(line, text)
        self.assertIn(str(self.material.resolve()), line)
        self.assertTrue(str(hidden) in line or str(hidden.resolve()) in line, line)
        self.assertIn("take folders only from here or from topic.py find", line)
        return line

    def test_every_session_names_this_computers_folders(self):
        """Group 9 part 2a, unit E: a folder written in the tracker may be another computer's; the AI takes this
        computer's folders from the program, at every session start and after every compaction."""
        self.folders_line(self.context("startup"))
        text = self.context("compact")
        line = self.folders_line(text)
        self.assertLess(text.index(line), text.index("RA1 aprobado"))   # before the tracker

    def test_a_lost_hidden_folder_still_names_the_material_folder_and_how_to_rebuild_it(self):
        """The creator: «si la puta carpeta oculta desaparece … nakama.txt pueda rearmar lo que sea perfecto»."""
        import shutil
        shutil.move(str(self.home / "topics" / "Internet de todo"), str(self.base / "gone"))
        for source in ("startup", "compact"):
            text = self.context(source)
            line = next((l for l in text.splitlines() if l.startswith("On this computer the material folder is ")), None)
            self.assertIsNotNone(line, text)
            self.assertIn(str(self.material.resolve()), line)
            self.assertIn("topic.py find", line)

    def test_the_tracker_comes_back_for_a_folder_with_nakama(self):
        (self.material / ".profe-nakama").unlink()
        record = self.home / "topics" / "Internet de todo" / "topic.json"
        record.write_text(json.dumps({"id": "t2", "topic": "Internet de todo"}), encoding="utf-8")
        nakama(self.material, "Internet de todo")
        self.assertIn("RA1 aprobado", self.context("compact"))


if __name__ == "__main__":
    unittest.main()
