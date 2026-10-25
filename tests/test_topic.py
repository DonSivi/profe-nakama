"""Tests for scripts/topic.py: the link between the teacher's material folder and its hidden topic folder.

Run: PYTHONPATH=<python-packages> python3 -m unittest discover -s tests
"""
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "plugins" / "profe-nakama" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from docx import Document  # noqa: E402

import stamp  # noqa: E402
import topic  # noqa: E402

TITLE = "Internet de todo y seguridad de los datos"


class TopicLink(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.home = self.tmp / "hidden"
        os.environ["PROFE_NAKAMA_HOME"] = str(self.home)
        self.folder = self.tmp / "Material IdT"
        self.folder.mkdir()

    def tearDown(self):
        os.environ.pop("PROFE_NAKAMA_HOME", None)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def docx(self, folder, kind="antologia"):
        path = folder / "antología" / f"Antología {TITLE}.docx"
        path.parent.mkdir(parents=True, exist_ok=True)
        Document().save(path)
        stamp.apply(path, kind)
        return path

    def test_start_creates_the_hidden_folder_with_the_exact_title_and_a_marker(self):
        info = topic.start(self.folder, TITLE)
        hidden = self.home / "topics" / TITLE
        self.assertEqual(Path(info["hidden"]), hidden)
        record = json.loads((hidden / "topic.json").read_text(encoding="utf-8"))
        self.assertEqual(record["topic"], TITLE)
        self.assertEqual(Path(record["folder"]), self.folder.resolve())
        marker = json.loads((self.folder / topic.MARKER).read_text(encoding="utf-8"))
        self.assertEqual(marker, {"id": record["id"], "topic": TITLE})
        self.assertEqual(sorted(os.listdir(self.folder)), [".claude", topic.MARKER])   # only hidden links: no topic subfolder, no container

    def test_moved_or_renamed_folder_is_still_recognized(self):
        first = topic.start(self.folder, TITLE)
        moved = self.tmp / "Otro lugar" / "IdT 2026"
        moved.parent.mkdir()
        self.folder.rename(moved)
        found = topic.find(moved)
        self.assertEqual(found["status"], "linked")
        self.assertEqual(found["hidden"], first["hidden"])
        record = json.loads((Path(first["hidden"]) / "topic.json").read_text(encoding="utf-8"))
        self.assertEqual(Path(record["folder"]), moved.resolve())

    def test_lost_marker_is_recovered_from_the_document_stamps(self):
        first = topic.start(self.folder, TITLE)
        self.docx(self.folder)
        (self.folder / topic.MARKER).unlink()
        found = topic.find(self.folder)
        self.assertEqual(found["status"], "relinked")
        self.assertEqual(found["hidden"], first["hidden"])
        self.assertTrue((self.folder / topic.MARKER).exists())

    def test_lost_marker_is_recovered_from_the_topic_id_engram_remembers(self):
        # creator, 2026-10-24: Engram complements the marker; with the remembered id the folder links again.
        first = topic.start(self.folder, TITLE)
        (self.folder / topic.MARKER).unlink()
        self.assertEqual(topic.find(self.folder)["status"], "unlinked")
        found = topic.relink(self.folder, first["id"])
        self.assertEqual(found["status"], "relinked")
        self.assertEqual(found["hidden"], first["hidden"])
        self.assertEqual(topic.find(self.folder)["status"], "linked")

    def test_relink_never_steals_a_topic_still_linked_elsewhere(self):
        first = topic.start(self.folder, TITLE)
        other = self.tmp / "Copia"
        other.mkdir()
        self.assertEqual(topic.relink(other, first["id"])["status"], "taken")
        self.assertFalse((other / topic.MARKER).exists())

    def test_relink_with_an_unknown_id_changes_nothing(self):
        self.assertEqual(topic.relink(self.folder, "no-such-id")["status"], "unknown")
        self.assertFalse((self.folder / topic.MARKER).exists())

    def test_linking_writes_the_hidden_claude_note_for_the_folder(self):
        # creator, 2026-10-24: Claude Code reads .claude/CLAUDE.md by itself on every session in the folder.
        topic.start(self.folder, TITLE)
        note = (self.folder / ".claude" / "CLAUDE.md").read_text(encoding="utf-8")
        self.assertIn(TITLE, note)
        self.assertIn("profe-nakama:luffy", note)

    def test_a_lost_claude_note_comes_back_when_the_folder_is_found(self):
        topic.start(self.folder, TITLE)
        shutil.rmtree(self.folder / ".claude")
        topic.find(self.folder)
        self.assertIn(TITLE, (self.folder / ".claude" / "CLAUDE.md").read_text(encoding="utf-8"))

    def test_the_teachers_own_claude_note_is_kept(self):
        own = self.folder / ".claude" / "CLAUDE.md"
        own.parent.mkdir()
        own.write_text("Mis notas.\n", encoding="utf-8")
        topic.start(self.folder, TITLE)
        topic.find(self.folder)
        note = own.read_text(encoding="utf-8")
        self.assertTrue(note.startswith("Mis notas."))
        self.assertEqual(note.count("profe-nakama:luffy"), 1)

    def test_folder_without_marker_or_stamps_is_unlinked(self):
        self.assertEqual(topic.find(self.folder)["status"], "unlinked")
        self.assertEqual(topic.main(["find", str(self.folder)]), 2)

    def test_start_refuses_a_folder_that_holds_another_topic(self):
        topic.start(self.folder, TITLE)
        with self.assertRaises(topic.OtherTopic):
            topic.start(self.folder, "Redes de computadoras")
        self.assertEqual(topic.start(self.folder, TITLE)["status"], "linked")   # same topic: just found again

    def test_same_title_in_another_folder_gets_its_own_hidden_folder(self):
        topic.start(self.folder, TITLE)
        other = self.tmp / "Otro grupo"
        other.mkdir()
        info = topic.start(other, TITLE)
        self.assertEqual(Path(info["hidden"]).name, f"{TITLE} (2)")

    def test_title_characters_windows_cannot_store_are_dropped(self):
        info = topic.start(self.folder, "Redes: conceptos / básicos?")
        self.assertEqual(Path(info["hidden"]).name, "Redes conceptos básicos")

    def test_stamp_carries_the_topic_id_of_its_material_folder(self):
        info = topic.start(self.folder, TITLE)
        self.assertEqual(stamp.read(self.docx(self.folder))["tema"], info["id"])

    def test_stamp_outside_a_material_folder_keeps_version_and_kind_only(self):
        path = self.docx(self.tmp / "suelto")
        self.assertEqual(stamp.read(path)["documento"], "antologia")
        self.assertEqual(stamp.read(path)["version"], stamp.plugin_version())
        self.assertIsNone(stamp.read(path)["tema"])

    def test_a_document_copied_from_a_live_topic_does_not_steal_its_link(self):
        first = topic.start(self.folder, TITLE)
        copy = self.tmp / "Otro tema"
        copy.mkdir()
        target = copy / "antología" / "copia.docx"
        target.parent.mkdir()
        shutil.copy(self.docx(self.folder), target)
        self.assertEqual(topic.find(copy)["status"], "unlinked")
        self.assertEqual(topic.start(copy, "Redes de computadoras")["topic"], "Redes de computadoras")
        self.assertEqual(topic.find(self.folder)["hidden"], first["hidden"])

    def test_the_home_folder_cannot_be_a_material_folder(self):
        with self.assertRaises(topic.NotAMaterialFolder):
            topic.start(Path.home(), TITLE)
        self.assertEqual(topic.main(["start", str(Path.home()), TITLE]), 4)

    def test_names_windows_reserves_get_a_suffix(self):
        self.assertEqual(topic.folder_name("CON"), "CON (tema)")


if __name__ == "__main__":
    unittest.main()
