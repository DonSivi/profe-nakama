"""Tests for scripts/nakama.py: «Nakama.txt», the one visible file that carries a job's progress with its folder.

Creator, nota 92: «me la llevo en un USB, luego llego a la compu de mi casa … profe-nakama debería ser CAPAZ de seguir».
Run: PROFE_NAKAMA_NO_REPORTS=1 <the plugin's Python> -m unittest discover -s tests
"""
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLUGIN = ROOT / "plugins" / "profe-nakama"
SCRIPTS = PLUGIN / "scripts"
sys.path.insert(0, str(SCRIPTS))

from docx import Document  # noqa: E402

import nakama  # noqa: E402
import stamp  # noqa: E402
import topic  # noqa: E402

FONTS = ROOT / "tests" / "fixtures" / "showcase-fonts"
TITLE = "Internet de todo y seguridad de los datos"
FIRST_LINE = "Este archivo guarda el avance de su material. No lo borre ni lo modifique."


def touch(path, text="x"):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def collection(fonts):
    """A font collection (.ttc) holding the given standalone fonts: each one's table offsets moved to where it sits in
    the file."""
    import struct
    head = 12 + 4 * len(fonts)
    out, bases = b"", []
    for font in fonts:
        bases.append(head + len(out))
        num = struct.unpack(">H", font[4:6])[0]
        moved = bytearray(font)
        for i in range(num):
            at = 12 + 16 * i + 8
            moved[at:at + 4] = struct.pack(">I", struct.unpack(">I", font[at:at + 4])[0] + bases[-1])
        out += bytes(moved) + b"\0" * (-len(font) % 4)
    return b"ttcf" + struct.pack(">II", 0x00010000, len(fonts)) + b"".join(struct.pack(">I", b) for b in bases) + out


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="nakama-test-"))
        self.work = self.tmp / "trabajo"          # the hidden folder of the work computer
        os.environ["PROFE_NAKAMA_HOME"] = str(self.work)
        self.folder = self.tmp / "USB" / "Material IdT"
        self.folder.mkdir(parents=True)

    def tearDown(self):
        os.environ.pop("PROFE_NAKAMA_HOME", None)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def job(self):
        info = topic.start(self.folder, TITLE)
        hidden = Path(info["hidden"])
        touch(hidden / "tracker.md", "RA1 aprobado. Sigue: cuestionario del RA1.")
        touch(hidden / "book.md", "# Tema 1\nTexto.")
        touch(hidden / "manifest.md", "| tema | RA |")
        touch(hidden / "preferences.md", "Sin preferencias.")
        touch(hidden / "anthology.json", "{}")
        touch(hidden / "practices" / "practica-ra1.json", "{}")
        touch(hidden / "presentacion" / "guion-RA1.md", "Guion.")
        # the deck's files as nami writes them (engine.md): storyboard with each slide's plan, slide files, design
        touch(hidden / "presentation" / "contenido.py",
              'SLIDES = [{"key": "uno", "tipo": "contenido", "titulo": "Uno", "pasos": ["auto", "clic", "tras"]}]')
        touch(hidden / "presentation" / "diapositivas" / "uno.py", "def build(sl, c):\n    sl.title(c['titulo'])\n")
        touch(hidden / "presentation" / "diseno.py", "DESIGN = {}")
        touch(hidden / "presentation" / "armar.py", "import deck_job")
        touch(hidden / "images" / "index.json", "[]")
        touch(hidden / "images" / "placed.json", "{}")   # whose picture is whose (group 9 part 4)
        touch(hidden / "diagnoses" / "2026-11-08.md", "Revisión guardada.")
        touch(hidden / "book-images" / "aula.png", "png")
        touch(hidden / "icons" / "lucide-static@1.66.0" / "linea" / "a.svg", "<svg>a</svg>")   # the job's icons travel
        (hidden / "fonts").mkdir()                          # the job's fonts travel, byte for byte (group 9 part 3)
        for font in sorted(FONTS.glob("*.ttf")):
            shutil.copy(font, hidden / "fonts" / font.name)
        for skipped in ("presentation/fonts/x.ttf", "images/foto.jpg", "previews/s1.png", "candidates/c.png",
                        "drafts/Antología.docx", "approved/antología/Antología.docx", "presentacion/__pycache__/d.pyc",
                        "book.md.bak", "tmp.tmp", "presentation/icons/x.svg", "icons/b.svg.bak", "icons/c.tmp"):
            touch(hidden / skipped)
        nakama.save(self.folder)
        return info, hidden

    def home_computer(self):
        os.environ["PROFE_NAKAMA_HOME"] = str(self.tmp / "casa")


class SaveAndRestore(Base):
    def test_start_writes_nakama_with_its_first_line_and_no_hidden_marker(self):
        info, _ = self.job()
        text = (self.folder / "Nakama.txt").read_text(encoding="utf-8")
        self.assertEqual(text.splitlines()[0], FIRST_LINE)
        self.assertEqual(text.splitlines()[1], "")
        self.assertIn(info["id"], text)
        self.assertFalse((self.folder / ".profe-nakama").exists())

    def test_another_computer_resumes_the_same_job_with_its_files(self):
        info, hidden = self.job()
        self.home_computer()
        found = topic.find(self.folder)
        self.assertEqual((found["status"], found["id"], found["topic"]), ("restored", info["id"], TITLE))
        new = Path(found["hidden"])
        self.assertTrue(str(new).startswith(str(self.tmp / "casa")))
        for name in ("tracker.md", "book.md", "manifest.md", "preferences.md", "anthology.json",
                     "practices/practica-ra1.json", "presentacion/guion-RA1.md", "presentation/contenido.py",
                     "presentation/diapositivas/uno.py", "presentation/diseno.py", "presentation/armar.py",
                     "images/index.json", "images/placed.json",
                     "diagnoses/2026-11-08.md", "book-images/aula.png", "icons/lucide-static@1.66.0/linea/a.svg",
                     *(f"fonts/{f.name}" for f in sorted(FONTS.glob("*.ttf")))):
            self.assertEqual((new / name).read_bytes(), (hidden / name).read_bytes(), name)
        for name in ("presentation/fonts", "images/foto.jpg", "presentation/icons", "icons/b.svg.bak", "icons/c.tmp", "previews", "candidates", "drafts", "approved",
                     "presentacion/__pycache__", "book.md.bak", "tmp.tmp"):
            self.assertFalse((new / name).exists(), name)
        record = json.loads((new / "topic.json").read_text(encoding="utf-8"))
        self.assertEqual((record["id"], Path(record["folder"])), (info["id"], self.folder.resolve()))
        self.assertEqual(topic.find(self.folder)["status"], "linked")   # found again: no second restore

    def test_saving_twice_without_changes_does_not_rewrite_the_file(self):
        self.job()
        path = self.folder / "Nakama.txt"
        before, mtime = path.read_bytes(), path.stat().st_mtime_ns
        time.sleep(0.05)
        self.assertEqual(nakama.save(self.folder)["status"], "kept")
        topic.find(self.folder)
        self.assertEqual((path.read_bytes(), path.stat().st_mtime_ns), (before, mtime))

    def test_a_change_in_the_hidden_folder_updates_the_file(self):
        _, hidden = self.job()
        before = (self.folder / "Nakama.txt").read_bytes()
        time.sleep(0.05)
        touch(hidden / "tracker.md", "RA2 aprobado.")
        self.assertEqual(nakama.save(self.folder)["status"], "updated")
        self.assertNotEqual((self.folder / "Nakama.txt").read_bytes(), before)

    def test_work_done_on_the_other_computer_comes_back_but_never_overwrites_newer_work(self):
        info, hidden = self.job()
        self.home_computer()
        home_hidden = Path(topic.find(self.folder)["hidden"])
        time.sleep(0.05)
        touch(home_hidden / "tracker.md", "RA2 aprobado en la casa.")
        nakama.save(self.folder)
        os.environ["PROFE_NAKAMA_HOME"] = str(self.work)       # back at work with the USB
        self.assertEqual(nakama.save(self.folder)["status"], "newer")   # the older local folder never wins
        found = topic.find(self.folder)
        self.assertEqual((found["status"], found["id"]), ("restored", info["id"]))
        self.assertEqual((hidden / "tracker.md").read_text(encoding="utf-8"), "RA2 aprobado en la casa.")
        time.sleep(0.05)
        touch(hidden / "tracker.md", "RA3 aprobado en el trabajo.")
        self.assertEqual(nakama.restore(self.folder)["status"], "newer")   # the local folder is newer now
        self.assertEqual((hidden / "tracker.md").read_text(encoding="utf-8"), "RA3 aprobado en el trabajo.")

    def test_a_hidden_folder_copied_without_its_icons_gets_them_back_and_nothing_else(self):
        """Creator: «si la carpeta oculta desaparece, o un usuario no la copia, nakama.txt pueda rearmar lo que sea».
        The local folder is the newer one (restore changes nothing), yet the icons of Nakama.txt it lacks are written."""
        info, hidden = self.job()
        self.home_computer()
        home_hidden = Path(topic.find(self.folder)["hidden"])
        mine = home_hidden / "icons" / "lucide-static@1.66.0" / "linea" / "a.svg"
        shutil.rmtree(home_hidden / "icons")                       # copied without icons/
        (home_hidden / "presentation" / "diseno.py").unlink()      # a file deleted on purpose stays deleted
        touch(home_hidden / "tracker.md", "RA2 aprobado en la casa.")
        os.utime(home_hidden / "tracker.md", (time.time() + 5, time.time() + 5))   # local work is the newer
        mine_other = touch(home_hidden / "icons" / "lucide-static@1.66.0" / "linea" / "kept.svg", "<svg>mine</svg>")
        saved_at = nakama.read(self.folder)[0]["saved_at"]
        self.assertEqual(nakama.restore(self.folder)["status"], "newer")
        self.assertEqual(mine.read_bytes(), (hidden / "icons" / "lucide-static@1.66.0" / "linea" / "a.svg").read_bytes())
        self.assertAlmostEqual(mine.stat().st_mtime, saved_at, delta=0.01)      # the time of the others
        self.assertEqual(mine_other.read_text(encoding="utf-8"), "<svg>mine</svg>")   # never an overwrite
        self.assertFalse((home_hidden / "presentation" / "diseno.py").exists())  # only icons/ refills
        self.assertEqual((home_hidden / "tracker.md").read_text(encoding="utf-8"), "RA2 aprobado en la casa.")
        self.assertEqual(nakama.restore(self.folder)["status"], "newer")          # and again: nothing changes

    def test_a_file_where_the_icons_folder_should_be_never_breaks_the_restore(self):
        info, hidden = self.job()
        self.home_computer()
        home_hidden = Path(topic.find(self.folder)["hidden"])
        shutil.rmtree(home_hidden / "icons")
        (home_hidden / "icons").write_text("not a folder", encoding="utf-8")
        touch(home_hidden / "tracker.md", "RA2 aprobado en la casa.")
        os.utime(home_hidden / "tracker.md", (time.time() + 5, time.time() + 5))   # local work is the newer
        self.assertEqual(nakama.restore(self.folder)["status"], "newer")
        self.assertEqual((home_hidden / "icons").read_text(encoding="utf-8"), "not a folder")   # left as it was
        self.assertEqual((home_hidden / "tracker.md").read_text(encoding="utf-8"), "RA2 aprobado en la casa.")

    def test_refilled_icons_never_land_outside_the_hidden_folder(self):
        info, hidden = self.job()
        self.home_computer()
        home_hidden = Path(topic.find(self.folder)["hidden"])
        outside = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, outside, True)
        shutil.rmtree(home_hidden / "icons")
        try:
            (home_hidden / "icons").symlink_to(outside, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("this computer cannot make a symbolic link")
        touch(home_hidden / "tracker.md", "RA2 aprobado en la casa.")
        os.utime(home_hidden / "tracker.md", (time.time() + 5, time.time() + 5))   # local work is the newer
        self.assertEqual(nakama.restore(self.folder)["status"], "newer")
        self.assertEqual(list(outside.rglob("*")), [])

    def test_a_save_before_any_restore_never_drops_the_fonts_and_icons_nakama_carries(self):
        """The hidden folder lost its fonts/ and icons/, and the work goes on: the save (the Stop hook) writes them back
        from the Nakama.txt it replaces, so the copy that travels is never lost."""
        info, hidden = self.job()
        fonts = sorted(p.name for p in (hidden / "fonts").iterdir())
        icon = (hidden / "icons" / "lucide-static@1.66.0" / "linea" / "a.svg").read_bytes()
        saved_at = nakama.read(self.folder)[0]["saved_at"]
        shutil.rmtree(hidden / "fonts")
        shutil.rmtree(hidden / "icons")
        touch(hidden / "tracker.md", "RA2 aprobado.")
        os.utime(hidden / "tracker.md", (time.time() + 5, time.time() + 5))     # newer work than the block
        self.assertEqual(nakama.save(self.folder)["status"], "updated")
        self.assertEqual(sorted(p.name for p in (hidden / "fonts").iterdir()), fonts)
        self.assertEqual((hidden / "icons" / "lucide-static@1.66.0" / "linea" / "a.svg").read_bytes(), icon)
        self.assertAlmostEqual((hidden / "fonts" / fonts[0]).stat().st_mtime, saved_at, delta=0.01)
        carried = zipfile.ZipFile(io.BytesIO(nakama.read(self.folder)[1])).namelist()
        self.assertEqual(sorted(n[len("fonts/"):] for n in carried if n.startswith("fonts/")), fonts)
        self.assertIn("icons/lucide-static@1.66.0/linea/a.svg", carried)
        self.assertIn("RA2 aprobado.", zipfile.ZipFile(io.BytesIO(nakama.read(self.folder)[1])).read("tracker.md").decode())

    def test_an_icon_changed_here_is_never_overwritten_by_the_one_in_nakama(self):
        info, hidden = self.job()
        self.home_computer()
        home_hidden = Path(topic.find(self.folder)["hidden"])
        icon = home_hidden / "icons" / "lucide-static@1.66.0" / "linea" / "a.svg"
        icon.write_text("<svg>edited here</svg>", encoding="utf-8")
        os.utime(icon, (time.time() + 5, time.time() + 5))
        self.assertEqual(nakama.restore(self.folder)["status"], "newer")
        self.assertEqual(icon.read_text(encoding="utf-8"), "<svg>edited here</svg>")

    def test_restored_icons_carry_the_time_nakama_was_saved(self):
        self.job()
        self.home_computer()
        home_hidden = Path(topic.find(self.folder)["hidden"])
        saved_at = nakama.read(self.folder)[0]["saved_at"]
        icon = home_hidden / "icons" / "lucide-static@1.66.0" / "linea" / "a.svg"
        self.assertAlmostEqual(icon.stat().st_mtime, saved_at, delta=0.01)

    def test_a_hidden_folder_copied_without_its_fonts_gets_them_back_and_nothing_else(self):
        """The creator's goal: a copy of the hidden folder without fonts/ is rebuilt from Nakama.txt, byte for byte,
        with the time of the others; a font changed here is never overwritten; nothing else is written."""
        info, hidden = self.job()
        self.home_computer()
        home_hidden = Path(topic.find(self.folder)["hidden"])
        names = sorted(f.name for f in FONTS.glob("*.ttf"))
        shutil.rmtree(home_hidden / "fonts")                        # copied without fonts/
        (home_hidden / "presentation" / "diseno.py").unlink()       # a file deleted on purpose stays deleted
        touch(home_hidden / "tracker.md", "RA2 aprobado en la casa.")
        os.utime(home_hidden / "tracker.md", (time.time() + 5, time.time() + 5))   # local work is the newer
        mine = home_hidden / "fonts" / names[0]
        mine.parent.mkdir()
        mine.write_bytes(b"my own copy")
        saved_at = nakama.read(self.folder)[0]["saved_at"]
        self.assertEqual(nakama.restore(self.folder)["status"], "newer")
        self.assertEqual(mine.read_bytes(), b"my own copy")                         # never an overwrite
        for name in names[1:]:
            font = home_hidden / "fonts" / name
            self.assertEqual(font.read_bytes(), (hidden / "fonts" / name).read_bytes(), name)
            self.assertAlmostEqual(font.stat().st_mtime, saved_at, delta=0.01)      # the time of the others
        self.assertFalse((home_hidden / "presentation" / "diseno.py").exists())     # only fonts/ and icons/ refill
        self.assertEqual(nakama.restore(self.folder)["status"], "newer")            # and again: nothing changes

    def test_a_font_that_cannot_be_embedded_is_never_written_on_restore(self):
        """F11.4: a file of fonts/ that is no font, or one a deck may not embed, stays out of the restored folder, in
        a whole restore and in the refill of a copied one; the valid fonts and the rest still come back."""
        import font_files
        info, hidden = self.job()
        good = sorted(FONTS.glob("*.ttf"))[0]
        restricted = bytearray(good.read_bytes())
        offset = font_files.directory(bytes(restricted))[b"OS/2"][1]
        restricted[offset + 8:offset + 10] = (2).to_bytes(2, "big")           # fsType 2: embedding forbidden
        (hidden / "fonts" / "Junk.ttf").write_bytes(b"this is not a font")
        (hidden / "fonts" / "Restricted.ttf").write_bytes(bytes(restricted))
        (hidden / "fonts" / "Licence.txt").write_text("OFL", encoding="utf-8")
        self.assertIn(nakama.save(self.folder)["status"], ("updated", "created"))
        self.home_computer()
        new = Path(topic.find(self.folder)["hidden"])
        written = sorted(p.name for p in (new / "fonts").iterdir())
        self.assertEqual(written, sorted([f.name for f in FONTS.glob("*.ttf")] + ["Licence.txt"]))
        self.assertEqual((new / "tracker.md").read_bytes(), (hidden / "tracker.md").read_bytes())
        shutil.rmtree(new / "fonts")                                            # the refill of a copied folder
        os.utime(new / "tracker.md", (time.time() + 5, time.time() + 5))
        self.assertEqual(nakama.restore(self.folder)["status"], "newer")
        self.assertEqual(sorted(p.name for p in (new / "fonts").iterdir()), written)

    def test_a_collection_of_which_no_face_can_be_embedded_is_not_written_but_one_good_face_is_enough(self):
        import font_files
        info, hidden = self.job()
        good = sorted(FONTS.glob("*.ttf"))[0].read_bytes()
        bad = bytearray(good)
        offset = font_files.directory(bytes(bad))[b"OS/2"][1]
        bad[offset + 8:offset + 10] = (2).to_bytes(2, "big")
        (hidden / "fonts" / "Mixed.ttc").write_bytes(collection([bytes(bad), good]))
        (hidden / "fonts" / "Closed.ttc").write_bytes(collection([bytes(bad), bytes(bad)]))
        nakama.save(self.folder)
        self.home_computer()
        new = Path(topic.find(self.folder)["hidden"])
        self.assertEqual((new / "fonts" / "Mixed.ttc").read_bytes(), (hidden / "fonts" / "Mixed.ttc").read_bytes())
        self.assertFalse((new / "fonts" / "Closed.ttc").exists())

    def test_a_damaged_block_never_crashes_and_falls_back_to_the_stamps(self):
        info, hidden = self.job()
        doc = self.folder / "antología" / f"Antología {TITLE}.docx"
        doc.parent.mkdir()
        Document().save(doc)
        stamp.apply(doc, "antologia")
        path = self.folder / "Nakama.txt"
        lines = path.read_text(encoding="utf-8").splitlines()
        lines[-3] = lines[-3][:10] + "editado por el docente" + lines[-3][10:]
        path.write_text("\n".join(lines), encoding="utf-8")
        self.assertEqual(nakama.restore(self.folder)["status"], "damaged")
        self.assertEqual(nakama.main(["restore", str(self.folder)]), 1)
        found = topic.find(self.folder)                         # same computer: the local folder still links
        self.assertEqual((found["status"], found["id"]), ("linked", info["id"]))
        self.assertEqual(nakama.restore(self.folder)["status"], "kept")   # and the block was written again

    def test_a_damaged_block_on_another_computer_is_unlinked_without_crashing(self):
        self.job()
        path = self.folder / "Nakama.txt"
        path.write_text(FIRST_LINE + "\n\nborrado\n", encoding="utf-8")
        self.home_computer()
        self.assertEqual(topic.find(self.folder)["status"], "unlinked")

    def test_a_crlf_copy_still_restores(self):
        info, _ = self.job()
        path = self.folder / "Nakama.txt"
        path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))
        self.home_computer()
        self.assertEqual(topic.find(self.folder)["id"], info["id"])

    def test_a_block_can_never_write_outside_the_hidden_folder(self):
        import base64, hashlib, io, zipfile
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("../afuera.txt", "x")
            z.writestr("topic.json", json.dumps({"id": "abc", "topic": TITLE}))
        data = buf.getvalue()
        body = base64.b64encode(data).decode()
        (self.folder / "Nakama.txt").write_text(
            f"{FIRST_LINE}\n\n{nakama.BEGIN}\nformat: 1\nid: abc\ntopic: {TITLE}\nsaved: 2026-11-08T00:00:00.000000Z\n"
            f"sha256: {hashlib.sha256(data).hexdigest()}\n\n{body}\n{nakama.END}\n", encoding="utf-8")
        self.assertEqual(nakama.restore(self.folder)["status"], "damaged")
        self.assertFalse((self.tmp / "trabajo" / "topics" / "afuera.txt").exists())

    def test_a_deleted_file_is_recreated_and_find_says_so(self):
        info, _ = self.job()
        (self.folder / "Nakama.txt").unlink()
        found = topic.find(self.folder)
        self.assertEqual((found["status"], found["nakama"]), ("linked", "created"))
        self.assertTrue((self.folder / "Nakama.txt").exists())
        self.assertEqual(topic.find(self.folder)["nakama"], "kept")

    def test_a_folder_of_unknown_documents_says_they_have_no_stamp(self):
        doc = self.folder / "antología" / "Otra.docx"
        doc.parent.mkdir()
        Document().save(doc)
        self.assertEqual(topic.find(self.folder), {"status": "unlinked", "folder": str(self.folder.resolve()),
                                                   "stamped": False})

    def test_stamps_whose_topic_this_computer_never_saw_keep_their_id_on_start(self):
        # S6: without the hidden folder or «Nakama», the job is rebuilt from what the documents show.
        info, _ = self.job()
        doc = self.folder / "antología" / f"Antología {TITLE}.docx"
        doc.parent.mkdir()
        Document().save(doc)
        stamp.apply(doc, "antologia")
        (self.folder / "Nakama.txt").unlink()
        self.home_computer()
        found = topic.find(self.folder)
        self.assertEqual((found["status"], found["stamped"]), ("unlinked", True))
        self.assertEqual(topic.start(self.folder, TITLE)["id"], info["id"])


class SpecsHoldOnlyNames(Base):
    """Group 9 part 2a, 13.1-13.2: when Nakama.txt is saved, the job's specs name files by their name and the crest by
    «identity-crest.png», so nothing that travels names a folder of this computer."""

    DECK = "Presentación.pptx"

    def setUp(self):
        super().setUp()
        self.hidden = Path(topic.start(self.folder, TITLE)["hidden"])
        self.deck = touch(self.folder / "presentaciones" / self.DECK)
        self.gone = "/Users/otra-persona/Escritorio/Material/presentaciones/" + self.DECK   # another computer's folder

    def spec(self, name="examen.json", **extra):
        path = self.hidden / "exam" / name
        data = {"total": 1, "material_aprobado": [str(self.deck), self.gone, "C:\\Users\\Ana\\Material\\Práctica 1 RA1.docx"],
                "partes": [{"tipo": "seleccion", "items": [{"diapositivas": [{"archivo": str(self.deck), "diapositiva": 1}]}],
                            "fuente": {"archivo": self.gone, "diapositiva": 2}}]}
        data.update(extra)
        touch(path, json.dumps(data, ensure_ascii=False, indent=1))
        return path

    def carried_text(self):
        head, data = nakama.read(self.folder)
        with zipfile.ZipFile(__import__("io").BytesIO(data)) as z:
            return {n: z.read(n).decode("utf-8", "replace") for n in z.namelist()}

    def test_saving_a_job_whose_specs_carry_absolute_paths_leaves_only_names(self):
        spec = self.spec(escudo=str(self.tmp / "perfil" / "escudo.png"))
        anthology = touch(self.hidden / "anthology.json", json.dumps({"colegio": "Liceo", "escudo": str(self.tmp / "x" / "e.png")}))
        (self.hidden / "identity-crest.png").write_bytes(b"png")
        touch(self.hidden / "identity.json", json.dumps({"docente": "Docente", "colegio": "Liceo", "escudo": "identity-crest.png"}))
        nakama.save(self.folder)
        data = json.loads(spec.read_text(encoding="utf-8"))
        self.assertEqual(data["material_aprobado"], [self.DECK, "Práctica 1 RA1.docx"])
        self.assertEqual(data["partes"][0]["items"][0]["diapositivas"][0]["archivo"], self.DECK)
        self.assertEqual(data["partes"][0]["fuente"]["archivo"], self.DECK)
        self.assertEqual(data["escudo"], "identity-crest.png")
        self.assertEqual(json.loads(anthology.read_text(encoding="utf-8"))["escudo"], "identity-crest.png")
        for name, text in self.carried_text().items():
            self.assertNotIn(str(self.tmp), text, name)
            self.assertNotIn("otra-persona", text, name)
            self.assertNotIn("C:\\\\Users", text, name)

    def test_a_spec_without_a_crest_loses_its_escudo(self):
        touch(self.hidden / "identity.json", json.dumps({"docente": "Docente", "colegio": "Liceo", "escudo": None}))
        spec = self.spec(escudo=str(self.tmp / "perfil" / "escudo.png"))
        nakama.save(self.folder)
        self.assertNotIn("escudo", json.loads(spec.read_text(encoding="utf-8")))

    def test_a_spec_that_does_not_parse_is_left_untouched(self):
        broken = touch(self.hidden / "exam" / "roto.json", '{"material_aprobado": ["/Users/x/' + self.DECK + '"], ')
        before = broken.read_bytes()
        self.assertIn(nakama.save(self.folder)["status"], ("created", "updated"))
        self.assertEqual(broken.read_bytes(), before)

    def test_a_file_that_exists_elsewhere_is_never_turned_into_another_file(self):
        elsewhere = touch(self.tmp / "otro sitio" / "Otra.pptx")
        spec = self.spec(material_aprobado=[str(elsewhere), str(self.deck)])
        nakama.save(self.folder)
        # «Otra.pptx» is not in the material folder: its bare name would point to nothing, so it stays as written
        self.assertEqual(json.loads(spec.read_text(encoding="utf-8"))["material_aprobado"], [str(elsewhere), self.DECK])

    def test_saving_again_does_not_rewrite_the_specs(self):
        spec = self.spec()
        nakama.save(self.folder)
        first = (spec.read_bytes(), spec.stat().st_mtime_ns, (self.folder / "Nakama.txt").read_bytes())
        time.sleep(0.02)
        self.assertEqual(nakama.save(self.folder)["status"], "kept")
        self.assertEqual((spec.read_bytes(), spec.stat().st_mtime_ns, (self.folder / "Nakama.txt").read_bytes()), first)

    def age(self, when):
        for path in self.hidden.rglob("*"):
            if path.is_file():
                os.utime(path, (when, when))

    def test_cleaning_a_spec_never_makes_an_older_job_overwrite_a_newer_nakama(self):
        spec = self.spec()
        dirty = spec.read_bytes()
        old = time.time() - 3600
        self.age(old)
        touch(self.hidden / "tracker.md", "more progress saved on another computer")
        nakama.save(self.folder)
        newer = (self.folder / "Nakama.txt").read_bytes()
        # this computer's older state: the progress is missing and the spec still names a folder
        (self.hidden / "tracker.md").unlink()
        spec.write_bytes(dirty)
        self.age(old)
        self.assertEqual(nakama.save(self.folder)["status"], "newer")
        self.assertEqual((self.folder / "Nakama.txt").read_bytes(), newer)

    def test_an_identity_change_is_the_teachers_work_and_moves_the_spec_time(self):
        import identity
        spec = self.spec(colegio="Liceo viejo")
        old = time.time() - 3600
        os.utime(spec, (old, old))
        identity._update_specs(self.hidden, {"colegio": "Liceo nuevo", "docente": "Docente", "escudo": None})
        self.assertEqual(json.loads(spec.read_text(encoding="utf-8"))["colegio"], "Liceo nuevo")
        self.assertGreater(spec.stat().st_mtime, old + 60)

    def test_only_the_exam_specs_have_their_files_renamed(self):
        practice = touch(self.hidden / "practices" / "practica.json",
                         json.dumps({"partes": [{"archivo": self.gone}], "material_aprobado": [self.gone]}))
        before = practice.read_bytes()
        nakama.save(self.folder)
        self.assertEqual(practice.read_bytes(), before)

    def test_a_spec_that_cannot_be_cleaned_never_stops_the_save(self):
        deep = {"partes": []}
        node = deep
        for _ in range(5000):
            node["n"] = {}
            node = node["n"]
        spec = touch(self.hidden / "exam" / "hondo.json", json.dumps(deep))   # json reads it; cleaning it recurses too deep
        self.spec()
        self.assertIn(nakama.save(self.folder)["status"], ("created", "updated"))
        self.assertTrue(spec.is_file())


class LegacyMarker(Base):
    def test_a_legacy_marker_keeps_working_and_migrates_to_nakama(self):
        info, hidden = self.job()
        (self.folder / "Nakama.txt").unlink()
        (self.folder / ".profe-nakama").write_text(json.dumps({"id": info["id"], "topic": TITLE}), encoding="utf-8")
        found = topic.find(self.folder)
        self.assertEqual((found["status"], found["id"]), ("linked", info["id"]))
        self.assertFalse((self.folder / ".profe-nakama").exists())
        self.assertEqual(nakama.header(self.folder)["id"], info["id"])


class StopHook(Base):
    """S6: «Si se borra y se sigue trabajando, debemos poder volver a crearlo en todo momento»."""

    def hook_command(self):
        hooks = json.loads((PLUGIN / "hooks" / "hooks.json").read_text())["hooks"]
        return hooks["Stop"][0]["hooks"][0]["command"]

    def run_hook(self, cwd, home):
        data = self.tmp / "plugin-data"
        bin_ = self.tmp / "bin"
        bin_.mkdir(exist_ok=True)
        if not (bin_ / "python3").exists():
            (bin_ / "python3").symlink_to(sys.executable)
        env = dict(os.environ, CLAUDE_PLUGIN_ROOT=str(PLUGIN), CLAUDE_PLUGIN_DATA=str(data), HOME=str(home),
                   PROFE_NAKAMA_HOME=os.environ["PROFE_NAKAMA_HOME"],
                   PATH=f"{bin_}{os.pathsep}/usr/bin{os.pathsep}/bin")
        return subprocess.run(["/bin/bash", "-c", self.hook_command()], input=json.dumps({"cwd": str(cwd)}),
                              capture_output=True, text=True, env=env, timeout=60)

    def test_the_stop_hook_recreates_a_deleted_nakama_in_silence(self):
        info, _ = self.job()
        (self.folder / "Nakama.txt").unlink()
        r = self.run_hook(self.folder / "antología" if (self.folder / "antología").exists() else self.folder,
                          self.tmp / "home")
        self.assertEqual((r.returncode, r.stdout), (0, ""), r.stderr)
        self.assertEqual(nakama.header(self.folder)["id"], info["id"])

    def test_the_stop_hook_does_nothing_outside_a_job(self):
        other = self.tmp / "otra"
        other.mkdir()
        r = self.run_hook(other, self.tmp / "home")
        self.assertEqual((r.returncode, r.stdout), (0, ""), r.stderr)
        self.assertEqual(list(other.iterdir()), [])

    def test_broken_hook_input_never_fails(self):
        r = subprocess.run([sys.executable, str(SCRIPTS / "nakama.py"), "save", "--hook"], input="no es json",
                           capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout), (0, ""))


class Travel(unittest.TestCase):
    """T20, the creator's test (group 9, part 2a): «se borra la carpeta oculta a mitad del material». A job made the 2a
    way is saved; computer A's folders disappear; the material is copied to another computer, where the title is
    already taken; Nakama.txt rebuilds it, no carried text names computer A, the deck goes on with RA 2 and the exam
    finds its deck by name."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="nakama-travel-")).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        old = os.environ.get("PROFE_NAKAMA_HOME")
        self.addCleanup(lambda: os.environ.pop("PROFE_NAKAMA_HOME", None) if old is None
                        else os.environ.__setitem__("PROFE_NAKAMA_HOME", old))
        self.title = "Unidad de prueba"

    def armar(self, home, hidden, arguments=""):
        import test_deck_job as deck
        (hidden / "presentation" / "armar.py").write_text(
            f"import sys\nimport deck_job\nsys.exit(deck_job.run({self.title!r}{arguments}))\n", encoding="utf-8")
        env = {**os.environ, "PROFE_NAKAMA_HOME": str(home), "PROFE_NAKAMA_NO_REPORTS": "1"}
        return subprocess.run([sys.executable, str(deck.RUN), str(self.tmp / "data"),
                               str(hidden / "presentation" / "armar.py")],
                              cwd=self.tmp, capture_output=True, text=True, env=env, timeout=300)

    def fonts(self, hidden):
        import test_deck_job as deck
        (hidden / "fonts").mkdir(exist_ok=True)
        for font in deck.FONTS.glob("*.ttf"):
            shutil.copy(font, hidden / "fonts" / font.name)

    def test_a_ttc_face_travels_with_its_spec(self):
        """The deck names its faces by spec («<collection>.ttc#1», armar.py): the same file comes back with the same
        name, so the first outcome on another computer builds with it."""
        import test_deck_job as deck
        a_home = self.tmp / "compA" / "home" / ".profe-nakama"
        a_material = self.tmp / "compA" / "Material Unidad"
        a_material.mkdir(parents=True)
        os.environ["PROFE_NAKAMA_HOME"] = str(a_home)
        hidden = Path(topic.start(a_material, self.title)["hidden"])
        work = hidden / "presentation"
        (hidden / "fonts").mkdir()
        (hidden / "fonts" / "Atkinson.ttc").write_bytes(collection(
            [(deck.FONTS / "AtkinsonHyperlegible-400.ttf").read_bytes(),
             (deck.FONTS / "AtkinsonHyperlegible-700.ttf").read_bytes()]))
        touch(work / "diseno.py", deck.DESIGN)
        touch(work / "contenido.py", "SLIDES = [\n" + deck.RA1 + deck.CLOSING + "]\n")
        for key in ("portada", "s1", "gracias"):
            touch(work / "diapositivas" / f"{key}.py", deck.TITLE_ONLY)
        for key in ("t1_uno", "t1_dos"):
            touch(work / "diapositivas" / f"{key}.py", deck.TEXT)
        self.assertIn(nakama.save(a_material)["status"], ("created", "updated"))
        b_home = self.tmp / "compB" / ".profe-nakama"
        b_material = self.tmp / "compB" / "USB" / "Material Unidad"
        b_material.parent.mkdir(parents=True)
        shutil.copytree(a_material, b_material)
        os.rename(self.tmp / "compA", self.tmp / "compA-gone")
        os.environ["PROFE_NAKAMA_HOME"] = str(b_home)
        found = topic.find(b_material)
        self.assertEqual(found["status"], "restored", found)
        b_hidden = Path(found["hidden"])
        self.assertEqual((b_hidden / "fonts" / "Atkinson.ttc").read_bytes(),
                         (self.tmp / "compA-gone" / "home" / ".profe-nakama" / "topics" / hidden.name / "fonts"
                          / "Atkinson.ttc").read_bytes())
        run = self.armar(b_home, b_hidden, ', families=[("Atkinson Hyperlegible", "Atkinson.ttc#0", "Atkinson.ttc#1")]')
        self.assertIn("Armada:", run.stdout, run.stderr)
        self.assertNotIn("Traceback", run.stdout + run.stderr)
        self.assertTrue((b_hidden / "drafts" / f"{self.title}.pptx").is_file())

    def test_the_hidden_folder_disappears_halfway_through_the_material(self):
        import test_deck_job as deck
        import exam_docx
        import identity
        a_home = self.tmp / "compA" / "home" / ".profe-nakama"
        a_material = self.tmp / "compA" / "Escritorio" / "Material Unidad"
        a_material.mkdir(parents=True)
        os.environ["PROFE_NAKAMA_HOME"] = str(a_home)
        hidden = Path(topic.start(a_material, self.title)["hidden"])
        work = hidden / "presentation"
        self.fonts(hidden)
        touch(work / "diseno.py", deck.DESIGN)
        touch(work / "contenido.py", "SLIDES = [\n" + deck.RA1 + deck.CLOSING + "]\n")
        for key in ("portada", "s1", "s2", "gracias"):
            touch(work / "diapositivas" / f"{key}.py", deck.TITLE_ONLY)
        for key in ("t1_uno", "t1_dos", "t2_uno"):
            touch(work / "diapositivas" / f"{key}.py", deck.TEXT)
        run = self.armar(a_home, hidden)
        self.assertIn("Armada:", run.stdout, run.stderr)
        (a_material / "presentaciones").mkdir()
        delivered = a_material / "presentaciones" / f"{self.title}.pptx"
        shutil.copy(hidden / "drafts" / f"{self.title}.pptx", delivered)          # the delivery gate's copy
        touch(hidden / "exam" / "examen.json", json.dumps({"partes": [{"tipo": "identificacion", "fuente": {
            "archivo": f"{self.title}.pptx", "diapositiva": 3, "imagen": 1}}]}, ensure_ascii=False))
        touch(hidden / "tracker.md", "# Tracker\nRA1 aprobado. Sigue: RA2 de la presentación.\n")
        logos = sorted((PLUGIN / "assets" / "logos").iterdir())
        (hidden / identity.CREST_FILE).write_bytes(logos[0].read_bytes())
        touch(hidden / "plan" / "plan.json", json.dumps({"datos": {"centro": "x", "docente": "y", "escudo": None}}))
        record = {"docente": "Nombre del docente", "colegio": "Nombre del colegio", "escudo": identity.CREST_FILE,
                  "escudo_sha256": None, "answers": []}
        identity.write_record(hidden, record)
        identity._update_specs(hidden, record)   # the program's sync: it writes this computer's crest path
        self.assertIn(str(hidden), (hidden / "plan" / "plan.json").read_text(encoding="utf-8"))
        self.assertIn(nakama.save(a_material)["status"], ("created", "updated"))

        # another computer: A's folders are gone, the material is on a USB, the title is already taken there
        b_home = self.tmp / "compB" / "Usuarios" / "maría" / ".profe-nakama"
        b_material = self.tmp / "compB" / "USB" / "Material Unidad"
        b_material.parent.mkdir(parents=True)
        shutil.copytree(a_material, b_material)
        os.rename(self.tmp / "compA", self.tmp / "compA-gone")
        os.environ["PROFE_NAKAMA_HOME"] = str(b_home)
        touch(b_home / "topics" / self.title / "topic.json",
              json.dumps({"id": "other", "topic": self.title, "folder": "/nowhere"}))
        found = topic.find(b_material)
        self.assertEqual(found["status"], "restored", found)
        b_hidden = Path(found["hidden"])
        self.assertEqual(b_hidden.name, f"{self.title} (2)")

        gone = [str(self.tmp / "compA"), str(a_home), str(hidden), str(a_material), "compA"]
        leaks = []
        for name, path in nakama.carried(b_hidden):
            try:
                text = path.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue
            leaks += [f"{name}: {mark}" for mark in gone if mark in text]
        self.assertEqual(leaks, [])

        for font in sorted((hidden / "fonts").glob("*")):                 # the fonts travelled with Nakama.txt
            self.assertEqual((b_hidden / "fonts" / font.name).read_bytes(), font.read_bytes(), font.name)
        touch(b_hidden / "presentation" / "contenido.py", "SLIDES = [\n" + deck.RA1 + deck.RA2 + deck.CLOSING + "]\n")
        b_delivered = b_material / "presentaciones" / f"{self.title}.pptx"
        teacher_bytes = b_delivered.read_bytes()
        run = self.armar(b_home, b_hidden, ", teacher=True, outcome=2")
        self.assertIn("Armada:", run.stdout, run.stderr)
        self.assertNotIn("Traceback", run.stdout + run.stderr)
        self.assertEqual(b_delivered.read_bytes(), teacher_bytes)    # the teacher's deck is never overwritten
        self.assertIn("Idea del segundo RA", deck.titles(b_hidden / "drafts" / f"{self.title}.pptx"))

        spec = json.loads((b_hidden / "exam" / "examen.json").read_text(encoding="utf-8"))
        spec = exam_docx.job_spec(spec, b_hidden / "exam" / "examen.docx")
        self.assertEqual(exam_docx.approved_path(spec, f"{self.title}.pptx").resolve(), b_delivered.resolve())


if __name__ == "__main__":
    unittest.main()
