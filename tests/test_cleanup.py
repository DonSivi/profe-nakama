"""Tests for scripts/cleanup.py, kuma's sweep of what profe-nakama leaves on the teacher's computer.

Run: PROFE_NAKAMA_NO_REPORTS=1 <the plugin's Python> -m unittest discover -s tests
"""
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "plugins" / "profe-nakama" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import backup  # noqa: E402
import cleanup  # noqa: E402
import topic  # noqa: E402

TITLE = "Redes de prueba"


def touch(path, size=10):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x" * size)
    return path


class Sweep(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.home = self.tmp / "hidden"
        os.environ["PROFE_NAKAMA_HOME"] = str(self.home)
        self.material = self.tmp / "Material"
        self.material.mkdir()
        self.hidden = Path(topic.start(self.material, TITLE)["hidden"])
        self.keep = [
            touch(self.material / "antología" / f"Antología {TITLE}.docx"),
            self.material / topic.LINK,
            touch(self.home / "preferences" / "profile.json"),
            touch(self.home / "preferences" / "configuracion.txt"),
            touch(self.hidden / "book.md"),
            touch(self.hidden / "practices" / "practica-1.json"),
            touch(self.hidden / "fonts" / "Inter.ttf"),
            touch(self.hidden / "images" / "huerto.jpg"),
            touch(self.hidden / "images" / "index.json"),
            touch(self.hidden / "diagnoses" / "2026-10-17.md"),
        ]
        self.safe = [
            touch(self.hidden / "previews" / "slide-01.png", 500),
            touch(self.hidden / "images" / "candidates" / "huerto.png", 300),
            touch(self.hidden / "presentation" / "__pycache__" / "diseno.cpython-39.pyc"),
            touch(self.hidden / "presentation" / "diseno.py.bak"),
        ]

    def tearDown(self):
        os.environ.pop("PROFE_NAKAMA_HOME", None)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def paths(self, items, safe=None):
        return {Path(i["path"]) for i in items if safe is None or i["safe"] == safe}

    def test_review_lists_the_temporary_files_as_safe_and_changes_nothing(self):
        items = cleanup.review(topic_dir=self.hidden)
        self.assertEqual(self.paths(items, safe=True), {self.hidden / "previews", self.hidden / "images" / "candidates",
                                                        self.hidden / "presentation" / "__pycache__",
                                                        self.hidden / "presentation" / "diseno.py.bak"})
        for path in self.safe:
            self.assertTrue(path.exists())

    def test_review_never_lists_deliverables_preferences_or_work_files(self):
        listed = self.paths(cleanup.review())
        for path in self.keep:
            self.assertFalse(any(path == p or p in path.parents for p in listed), path)

    def test_clean_safe_removes_only_the_temporary_files(self):
        result = cleanup.clean_safe(self.hidden)
        self.assertEqual(result, {"files": 4, "bytes": 500 + 300 + 10 + 10, "trash": False})
        for path in self.safe:
            self.assertFalse(path.exists(), path)
        for path in self.keep:
            self.assertTrue(path.exists(), path)

    def test_delivered_drafts_are_cleaned_too(self):
        # Beta 2026-11-02: with a drafts/ folder present, clean-safe crashed with KeyError: 'drafts'.
        draft = touch(self.hidden / "drafts" / f"Antología {TITLE}.docx", 200)
        names = {i["path"]: i["kind"] for i in cleanup.review(topic_dir=self.hidden)}
        self.assertEqual(names[str(self.hidden / "drafts")], "borradores ya entregados")
        result = cleanup.clean_safe(self.hidden)
        self.assertEqual(result["files"], 5)
        self.assertFalse(draft.exists())

    def test_backup_of_a_file_that_is_gone_is_offered_and_a_live_one_is_not(self):
        live = self.keep[0]
        gone = touch(self.material / "practicas" / "RA1" / "Práctica 1 RA1 - Vieja.docx")
        backup.save(live)
        old_copy = backup.save(gone).parent
        gone.unlink()
        items = cleanup.review()
        self.assertIn(old_copy, self.paths(items, safe=True))   # K2: goes without a question
        self.assertNotIn(backup.slot(live).parent, self.paths(items))

    def test_topic_whose_material_folder_vanished_is_offered_but_never_removed_by_the_topic_sweep(self):
        shutil.rmtree(self.material)
        items = cleanup.review()
        self.assertIn(self.hidden, self.paths(items, safe=True))
        cleanup.clean_safe(self.hidden)
        self.assertTrue((self.hidden / "book.md").exists())

    def test_copies_of_a_topic_untouched_for_30_days_are_offered(self):
        # creator, 2026-11-02: a topic left half done keeps its approved copies; kuma lists them after 30 days.
        copy = touch(self.hidden / "approved" / "antología" / f"Antología {TITLE}.docx")
        self.assertNotIn(copy.parent.parent, self.paths(cleanup.review()))
        old = cleanup.time.time() - 31 * 86400
        for f in [*self.hidden.rglob("*"), *self.material.rglob("*")]:
            os.utime(f, (old, old))
        items = [i for i in cleanup.review() if Path(i["path"]) == copy.parent.parent]
        self.assertEqual([(i["safe"], i["kind"]) for i in items],
                         [(True, "copias de un tema sin cambios hace más de 30 días")])

    def test_leftovers_of_older_versions_are_offered(self):
        old_jobs = touch(self.home / "trabajos" / "x" / "soporte" / "libro.md").parents[2]
        stray = touch(self.home / "practica_docx.py")
        data = self.tmp / "plugin-data"
        touch(data / "python-packages" / "docx" / "__init__.py")
        old_deps = touch(data / "deps" / "docx" / "__init__.py").parents[1]
        listed = self.paths(cleanup.review(data_dir=data), safe=True)
        self.assertTrue({old_jobs, stray, old_deps} <= listed)

    def test_the_old_shared_icon_folder_is_offered(self):
        """Icons now come from the packs inside the plugin and the job's own icons/; the shared folder is unused."""
        shared = touch(self.home / "icons" / "lucide-static@0.400.0" / "icons" / "sun.svg").parents[2]
        self.assertIn(shared, self.paths(cleanup.review(), safe=True))
        self.assertTrue(all(p.exists() for p in self.keep if p != self.material / topic.LINK))

    def test_remove_refuses_anything_the_review_did_not_offer(self):
        with self.assertRaises(cleanup.NotOffered):
            cleanup.remove([self.home / "preferences"])
        self.assertTrue((self.home / "preferences" / "profile.json").exists())

    def test_remove_deletes_what_the_teacher_approved(self):
        gone = touch(self.material / "Vieja.docx")
        copy = backup.save(gone).parent
        gone.unlink()
        cleanup.remove([copy])
        self.assertFalse(copy.exists())

    def test_clean_safe_refuses_any_folder_that_is_not_a_hidden_topic_folder(self):
        own = touch(self.material / "presentaciones" / "previews" / "mia.png")
        notes = touch(self.material / "notas.bak")
        pref = touch(self.home / "preferences" / "viejo.bak")
        for wrong in (self.material, self.home, self.home / "topics"):
            with self.assertRaises(cleanup.NotOffered):
                cleanup.clean_safe(wrong)
        for path in (own, notes, pref):
            self.assertTrue(path.exists(), path)
        self.assertTrue(all(i["topic_dir"] == str(self.hidden) for i in cleanup.review() if i["safe"]))

    def test_removing_an_offered_symlink_never_removes_its_target(self):
        outside = touch(self.tmp / "afuera" / "importante.png").parent
        shutil.rmtree(self.hidden / "previews")
        (self.hidden / "previews").symlink_to(outside, target_is_directory=True)
        for i in cleanup.review():
            if i["safe"]:
                cleanup.remove([i["path"]])
        self.assertTrue((outside / "importante.png").exists())
        self.assertFalse((self.hidden / "previews").is_symlink())

    def test_manual_cleaning_sends_everything_to_the_trash_and_counts_it(self):
        bin_ = self.tmp / "papelera"
        bin_.mkdir()
        moved = []
        original = cleanup.trash.to_trash
        cleanup.trash.to_trash = lambda p: (moved.append(Path(p).name), shutil.move(str(p), str(bin_ / Path(p).name)))
        try:
            gone = touch(self.material / "Vieja.docx", 40)
            copy = backup.save(gone).parent
            gone.unlink()
            safe = cleanup.clean_safe(self.hidden, to_trash=True)
            asked = cleanup.remove([copy], to_trash=True)
        finally:
            cleanup.trash.to_trash = original
        self.assertEqual(safe, {"files": 4, "bytes": 820, "trash": True})
        self.assertEqual(asked["files"], 2)          # the copy and its origin note
        self.assertEqual(sorted(moved), sorted(["previews", "candidates", "__pycache__", "diseno.py.bak", copy.name]))
        self.assertTrue((bin_ / "previews" / "slide-01.png").exists())

    def test_a_refused_item_stays_and_the_rest_still_goes_counting_only_what_went(self):
        # K4 (creator, 2026-11-08): what the Trash refuses stays where it was, is never deleted for good, and is
        # retried next time; the rest still goes, and only what went is counted, with exit 0 and no message.
        import contextlib, io, json
        bin_ = self.tmp / "papelera"
        bin_.mkdir()
        original = cleanup.trash.to_trash

        def refuse_previews(p):
            if Path(p).name == "previews":
                raise cleanup.trash.TrashError(str(p))
            shutil.move(str(p), str(bin_ / Path(p).name))
        cleanup.trash.to_trash = refuse_previews
        out = io.StringIO()
        try:
            with contextlib.redirect_stdout(out):
                code = cleanup.main(["clean-safe", "--trash", str(self.hidden)])
        finally:
            cleanup.trash.to_trash = original
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out.getvalue()), {"files": 3, "bytes": 320, "trash": True})
        self.assertTrue((self.hidden / "previews" / "slide-01.png").exists())
        self.assertFalse((self.hidden / "diseno.py.bak").exists())
        self.assertEqual(sum(1 for i in cleanup.review(str(self.hidden)) if i["safe"]), 1)   # retried next time

    def test_kuma_never_touches_nakama(self):
        # S4: «Kuma tampoco deberá borrarlo nunca.»
        nakama = self.material / "Nakama.txt"
        self.assertTrue(nakama.is_file())
        shutil.rmtree(self.material / "antología")
        for i in cleanup.review():
            self.assertNotEqual(Path(i["path"]), nakama)
        with self.assertRaises(cleanup.NotOffered):
            cleanup.remove([nakama])
        self.assertTrue(nakama.is_file())

    def test_every_leftover_goes_without_a_question(self):
        # K2 (S9): kuma cleans everything without asking; the review never says «preguntar».
        import contextlib, io
        gone = touch(self.material / "Vieja.docx")
        backup.save(gone)
        gone.unlink()
        touch(self.home / "trabajos" / "x.md")
        data = self.tmp / "plugin-data"
        touch(data / "deps" / "docx" / "__init__.py")
        items = cleanup.review(data_dir=data)
        self.assertTrue(items and all(i["safe"] for i in items))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            cleanup.main(["review", "--data", str(data)])
        self.assertNotIn("preguntar", out.getvalue())
        for d in {i["topic_dir"] for i in items if "topic_dir" in i}:
            cleanup.clean_safe(d)
        cleanup.remove([i["path"] for i in cleanup.review(data_dir=data)], data_dir=data)
        self.assertEqual(cleanup.review(data_dir=data), [])
        for path in self.keep:
            self.assertTrue(path.exists(), path)

    def test_cli_prints_the_count_as_json(self):
        import contextlib, io, json
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(cleanup.main(["clean-safe", str(self.hidden)]), 0)
        self.assertEqual(json.loads(out.getvalue()), {"files": 4, "bytes": 820, "trash": False})


if __name__ == "__main__":
    unittest.main()
