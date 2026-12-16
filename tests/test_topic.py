"""Tests for scripts/topic.py: the link between the teacher's material folder and its hidden topic folder.

Run: PROFE_NAKAMA_NO_REPORTS=1 <the plugin's Python> -m unittest discover -s tests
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

sys.path.insert(0, str(Path(__file__).resolve().parent))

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

    def test_teacher_photos_marks_every_frame_still_waiting_and_keeps_earlier_marks(self):
        info = topic.start(self.folder, TITLE)
        hidden = Path(info["hidden"])
        (hidden / "presentacion").mkdir()
        (hidden / "images").mkdir()
        (hidden / "presentacion" / "pending-images.json").write_text(json.dumps(
            [{"clave": "local"}, {"clave": "plaza"}, {"clave": "feria"}]), encoding="utf-8")
        (hidden / "images" / "index.json").write_text(json.dumps({"feria": {"archivo": "feria.jpg"}}), encoding="utf-8")
        (hidden / "images" / "teacher-photos.json").write_text(json.dumps(["vieja"]), encoding="utf-8")
        self.assertEqual(topic.teacher_photos(self.folder), ["local", "plaza", "vieja"])
        self.assertEqual(json.loads((hidden / "images" / "teacher-photos.json").read_text()), ["local", "plaza", "vieja"])

    def test_teacher_photos_outside_a_job_changes_nothing(self):
        with self.assertRaisesRegex(SystemExit, "no está vinculada a un material"):
            topic.teacher_photos(self.folder)
        self.assertFalse(self.home.exists() and any(self.home.rglob("teacher-photos.json")))

    def test_find_names_this_computers_folders(self):
        """Group 9 part 2a, unit E: luffy takes this computer's folders from `find`, never from the tracker."""
        hidden = topic.start(self.folder, TITLE)["hidden"]
        found = topic.find(self.folder)
        self.assertEqual(found["folders"],
                         f"On this computer the material folder is {self.folder.resolve()} and the topic's hidden folder "
                         f"is {hidden}; a folder written in the tracker may be another computer's: take folders only "
                         "from here or from topic.py find.")

    def test_start_creates_the_hidden_folder_with_the_exact_title_and_nakama(self):
        info = topic.start(self.folder, TITLE)
        hidden = self.home / "topics" / TITLE
        self.assertEqual(Path(info["hidden"]), hidden)
        record = json.loads((hidden / "topic.json").read_text(encoding="utf-8"))
        self.assertEqual(record["topic"], TITLE)
        self.assertEqual(Path(record["folder"]), self.folder.resolve())
        self.assertEqual(topic.read_marker(self.folder), {"id": record["id"], "topic": TITLE})
        self.assertEqual(topic.LINK, "Nakama.txt")
        self.assertEqual(sorted(os.listdir(self.folder)), [topic.LINK])   # only «Nakama.txt»: nothing hidden, no container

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
        (self.folder / topic.LINK).unlink()
        moved = self.tmp / "Movida"
        self.folder.rename(moved)
        found = topic.find(moved)
        self.assertEqual((found["status"], found["nakama"]), ("relinked", "created"))
        self.assertEqual(found["hidden"], first["hidden"])
        self.assertTrue((moved / topic.LINK).exists())

    def test_lost_nakama_in_the_folder_this_computer_knows_is_written_again(self):
        # S6: «si el archivo falta y es un proyecto de profe-nakama debería crearlo de nuevo».
        first = topic.start(self.folder, TITLE)
        (self.folder / topic.LINK).unlink()
        found = topic.find(self.folder)
        self.assertEqual((found["status"], found["id"], found["nakama"]), ("linked", first["id"], "created"))

    def test_lost_marker_is_recovered_from_the_topic_id_engram_remembers(self):
        # creator, 2026-10-24: Engram complements the marker; with the remembered id the folder links again.
        first = topic.start(self.folder, TITLE)
        (self.folder / topic.LINK).unlink()
        moved = self.tmp / "Movida"
        self.folder.rename(moved)               # moved and without «Nakama.txt»: nothing links it by itself
        self.assertEqual(topic.find(moved)["status"], "unlinked")
        found = topic.relink(moved, first["id"])
        self.assertEqual(found["status"], "relinked")
        self.assertEqual(found["hidden"], first["hidden"])
        self.assertEqual(topic.find(moved)["status"], "linked")

    def test_relink_never_steals_a_topic_still_linked_elsewhere(self):
        first = topic.start(self.folder, TITLE)
        other = self.tmp / "Copia"
        other.mkdir()
        self.assertEqual(topic.relink(other, first["id"])["status"], "taken")
        self.assertFalse((other / topic.LINK).exists())

    def test_relink_with_an_unknown_id_changes_nothing(self):
        self.assertEqual(topic.relink(self.folder, "no-such-id")["status"], "unknown")
        self.assertFalse((self.folder / topic.LINK).exists())

    def test_linking_writes_no_hidden_claude_note(self):
        # creator, 2026-11-09 («si sacala»): no hidden folder in the teacher's folder; the session hook reads «Nakama.txt».
        topic.start(self.folder, TITLE)
        topic.find(self.folder)
        self.assertFalse((self.folder / ".claude").exists())

    def test_an_old_claude_note_is_removed_when_the_folder_is_found(self):
        old = self.folder / ".claude" / "CLAUDE.md"
        old.parent.mkdir()
        old.write_text(f"{topic.NOTE_START}\nThis folder is the profe-nakama job.\n{topic.NOTE_END}\n", encoding="utf-8")
        topic.start(self.folder, TITLE)
        self.assertFalse((self.folder / ".claude").exists())

    def test_the_teachers_own_claude_note_is_kept(self):
        own = self.folder / ".claude" / "CLAUDE.md"
        own.parent.mkdir()
        own.write_text(f"Mis notas.\n\n{topic.NOTE_START}\nprofe-nakama:luffy\n{topic.NOTE_END}\n", encoding="utf-8")
        topic.start(self.folder, TITLE)
        topic.find(self.folder)
        self.assertEqual(own.read_text(encoding="utf-8"), "Mis notas.\n")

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

    def named(self, folder, topic_id, subfolder, name):
        """A stamped document in `folder` that names `topic_id` (the id a delivered document carries)."""
        path = folder / subfolder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        Document().save(path)
        stamp.apply(path, "practica")
        stamp.write(path, {stamp.KEYS["tema"]: topic_id})
        return path

    def lost_nakama(self, folder):
        (folder / topic.LINK).unlink()
        moved = folder.parent / (folder.name + " movida")
        folder.rename(moved)
        return moved

    def test_a_lost_nakama_relinks_when_every_document_names_one_material(self):
        first = topic.start(self.folder, TITLE)
        for n in range(3):
            self.named(self.folder, first["id"], "practicas", f"P{n}.docx")
        found = topic.find(self.lost_nakama(self.folder))
        self.assertEqual((found["status"], found["nakama"], found["hidden"]), ("relinked", "created", first["hidden"]))

    def test_a_foreign_document_stops_the_relink_instead_of_deciding_it(self):
        first = topic.start(self.folder, TITLE)
        gone = self.tmp / "Otra"
        gone.mkdir()
        second = topic.start(gone, "Redes de computadoras")
        shutil.rmtree(gone)                     # the second topic is no longer linked: its id would be eligible
        for n in range(3):
            self.named(self.folder, first["id"], "practicas", f"P{n}.docx")
        self.named(self.folder, second["id"], "antología", "ajeno.docx")   # sorts before the others
        moved = self.lost_nakama(self.folder)
        found = topic.find(moved)
        self.assertEqual(found["status"], "unlinked")
        self.assertTrue(found["stamped"])
        self.assertFalse((moved / topic.LINK).exists())
        self.assertEqual(topic.main(["find", str(moved)]), 2)

    def test_a_majority_that_is_still_linked_is_never_replaced_by_a_minority(self):
        live = topic.start(self.folder, TITLE)           # still linked to its folder
        gone = self.tmp / "Otra"
        gone.mkdir()
        second = topic.start(gone, "Redes de computadoras")
        shutil.rmtree(gone)
        copy = self.tmp / "Copia"
        for n in range(3):
            self.named(copy, live["id"], "practicas", f"P{n}.docx")
        self.named(copy, second["id"], "antología", "viejo.docx")
        found = topic.find(copy)
        self.assertEqual(found["status"], "unlinked")
        self.assertTrue(found["stamped"])
        self.assertFalse((copy / topic.LINK).exists())

    def test_two_materials_named_by_documents_are_not_guessed(self):
        first = topic.start(self.folder, TITLE)
        gone = self.tmp / "Otra"
        gone.mkdir()
        second = topic.start(gone, "Redes de computadoras")
        shutil.rmtree(gone)
        self.named(self.folder, first["id"], "practicas", "uno.docx")
        self.named(self.folder, second["id"], "antología", "dos.docx")
        moved = self.lost_nakama(self.folder)
        found = topic.find(moved)
        self.assertEqual(found["status"], "unlinked")
        self.assertTrue(found["stamped"])
        self.assertFalse((moved / topic.LINK).exists())

    def test_start_adopts_the_one_id_the_documents_name(self):
        self.named(self.folder, "B", "practicas", "uno.docx")
        self.named(self.folder, "B", "practicas", "dos.docx")
        info = topic.start(self.folder, TITLE)
        self.assertEqual(info["id"], "B")
        self.assertEqual(topic.read_marker(self.folder)["id"], "B")

    def test_start_makes_a_new_id_when_the_documents_name_several(self):
        self.named(self.folder, "A", "antología", "uno.docx")
        self.named(self.folder, "B", "practicas", "dos.docx")
        self.named(self.folder, "B", "practicas", "tres.docx")
        info = topic.start(self.folder, TITLE)
        self.assertNotIn(info["id"], ("A", "B"))
        self.assertEqual(topic.read_marker(self.folder)["id"], info["id"])

    def test_start_makes_a_new_id_when_the_one_id_has_a_hidden_folder_here(self):
        first = topic.start(self.folder, TITLE)
        copy = self.tmp / "Copia"
        self.named(copy, first["id"], "practicas", "uno.docx")
        info = topic.start(copy, "Redes de computadoras")
        self.assertNotEqual(info["id"], first["id"])
        self.assertEqual(topic.find(self.folder)["hidden"], first["hidden"])

    def test_a_delivered_document_relinks_a_folder_whose_nakama_was_lost(self):
        # The creator's case: a real practice built in the hidden folder, delivered, then «Nakama.txt» lost.
        import json as _json
        import subprocess
        from test_practice_checks import SPEC
        first = topic.start(self.folder, TITLE)
        hidden = Path(first["hidden"])
        (hidden / "drafts").mkdir()
        (self.tmp / "spec.json").write_text(_json.dumps(SPEC), encoding="utf-8")
        draft = hidden / "drafts" / "Práctica 1 RA1 - La soda.docx"
        run = lambda *a: subprocess.run([sys.executable, *map(str, a)], capture_output=True, text=True)
        built = run(SCRIPTS / "practice_docx.py", self.tmp / "spec.json", draft)
        self.assertEqual(built.returncode, 0, built.stderr)
        dest = self.folder / "practicas" / draft.name
        done = run(SCRIPTS / "deliver.py", draft, dest, "--kind", "practica")
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertEqual(stamp.read(dest)["tema"], first["id"])
        found = topic.find(self.lost_nakama(self.folder))
        self.assertEqual((found["status"], found["nakama"], found["hidden"]), ("relinked", "created", first["hidden"]))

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
