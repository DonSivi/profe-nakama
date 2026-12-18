"""Tests for scripts/free_images.py (free-licence images) and scripts/pptx_icons.py (one icon set per deck).

Run: PROFE_NAKAMA_NO_REPORTS=1 <the plugin's Python> -m unittest discover -s tests
"""
import os
os.environ["PROFE_NAKAMA_NO_REPORTS"] = "1"   # no test ever reaches the creator's form
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "plugins" / "profe-nakama" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from PIL import Image  # noqa: E402

import free_images as il  # noqa: E402


def local_jpg(w=3000, h=1500):
    path = Path(tempfile.mkdtemp()) / "foto.jpg"
    Image.new("RGB", (w, h), (120, 140, 160)).save(path)
    return path


class Licences(unittest.TestCase):
    def test_free_licences_are_accepted(self):
        for lic in ("CC0", "Public domain", "CC BY 4.0", "CC BY-SA 3.0", "Unsplash License"):
            self.assertTrue(il.free_license(lic), lic)

    def test_restricted_licences_are_refused(self):
        for lic in ("CC BY-NC 4.0", "CC BY-ND 2.0", "GFDL", "", "All rights reserved"):
            self.assertFalse(il.free_license(lic), lic)


class Direct(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, str(SCRIPTS / "free_images.py"), *args], capture_output=True, text=True)

    def test_direct_download_saves_resized_image_and_credit(self):
        src, folder = local_jpg(), Path(tempfile.mkdtemp())
        r = self.run_cli("direct", "semaforo", src.as_uri(), str(folder), "--page", "https://example.org/p",
                         "--author", "Ana Pérez", "--license", "CC0", "--title", "Semáforo",
                         "--category", "sin-personas")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(max(Image.open(folder / "semaforo.jpg").size), 2000)
        entry = json.loads((folder / "index.json").read_text())["semaforo"]
        self.assertEqual((entry["autor"], entry["licencia"], entry["pagina"]), ("Ana Pérez", "CC0", "https://example.org/p"))

    def test_unsplash_photos_are_never_downloaded_by_direct_link(self):
        folder = Path(tempfile.mkdtemp())
        r = self.run_cli("direct", "x", "https://images.unsplash.com/photo-1?w=2400", str(folder), "--license", "Unsplash License")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("Unsplash solo con la clave", r.stdout + r.stderr)
        self.assertFalse((folder / "x.jpg").exists())

    def test_restricted_licence_is_refused_and_nothing_saved(self):
        src, folder = local_jpg(), Path(tempfile.mkdtemp())
        r = self.run_cli("direct", "x", src.as_uri(), str(folder), "--license", "CC BY-NC 4.0")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("Licencia no admitida", r.stdout + r.stderr)
        self.assertFalse((folder / "x.jpg").exists())


class FakeOpenverse:
    """Answers like api.openverse.org plus the image host, without network."""

    def __init__(self, jpg):
        self.jpg = jpg

    def __call__(self, url, binary=False, headers=None):
        if url.startswith("https://api.openverse.org/v1/images/?"):
            assert "license=cc0%2Cpdm%2Cby%2Cby-sa" in url or "license=cc0,pdm,by,by-sa" in url, url
            return {"results": [{"id": "abc123", "title": "Sensor", "creator": "Ana Pérez", "license": "by-sa",
                                 "license_version": "4.0", "license_url": "https://creativecommons.org/licenses/by-sa/4.0/",
                                 "url": "https://img.example/sensor.jpg", "thumbnail": "https://img.example/thumb.jpg",
                                 "foreign_landing_url": "https://commons.wikimedia.org/x", "source": "wikimedia",
                                 "width": 2400, "height": 1350}]}
        return self.jpg.read_bytes() if binary else {}


class Openverse(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.original = il.get
        il.get = FakeOpenverse(local_jpg())

    def tearDown(self):
        il.get = self.original

    def test_search_saves_candidates_and_contact_sheet(self):
        il.openverse_search("sensor", "sensor de temperatura", self.folder)
        cands = json.loads((self.folder / "candidates" / "sensor.json").read_text())
        self.assertEqual(cands[0]["id"], "abc123")
        self.assertTrue((self.folder / "candidates" / "sensor.png").exists())

    def test_download_records_author_and_licence(self):
        il.openverse_search("sensor", "sensor", self.folder)
        il.openverse_download("sensor", "abc123", self.folder, "sin-personas")
        entry = json.loads((self.folder / "index.json").read_text())["sensor"]
        self.assertEqual((entry["autor"], entry["licencia"], entry["origen"], entry["categoria"]),
                         ("Ana Pérez", "CC BY-SA 4.0", "openverse", "sin-personas"))
        self.assertTrue((self.folder / "sensor.jpg").exists())

    def test_a_download_without_its_category_is_refused_and_nothing_saved(self):
        il.openverse_search("sensor", "sensor", self.folder)
        with self.assertRaisesRegex(SystemExit, "Falta la categoría de sensor"):
            il.openverse_download("sensor", "abc123", self.folder)
        self.assertFalse((self.folder / "sensor.jpg").exists())


class FakeUnsplash:
    """Answers like api.unsplash.com (search and download registration) plus the image host, without network."""

    def __init__(self, jpg):
        self.jpg, self.registered = jpg, []

    def api(self, path, params=None, full=False):
        if full:
            self.registered.append(path)
            return {}, "48"
        return {"results": [{"id": "u1", "description": "Taller", "width": 4000, "height": 2600,
                             "user": {"name": "Luis Mora", "links": {"html": "https://unsplash.com/@luis"}},
                             "links": {"html": "https://unsplash.com/photos/u1",
                                       "download_location": "https://api.unsplash.com/photos/u1/download"},
                             "urls": {"raw": "https://images.unsplash.com/u1", "small": "https://images.unsplash.com/u1s"}}]}, "49"

    def get(self, url, binary=False, headers=None):
        return self.jpg.read_bytes() if binary else {}


class Unsplash(unittest.TestCase):
    def setUp(self):
        self.folder, self.fake = Path(tempfile.mkdtemp()), FakeUnsplash(local_jpg())
        self.originals = il._unsplash, il.get
        il._unsplash, il.get = self.fake.api, self.fake.get

    def tearDown(self):
        il._unsplash, il.get = self.originals

    def test_search_then_download_records_the_author_and_registers_the_download(self):
        il.unsplash_search("taller", "taller mecánico", self.folder)
        il.unsplash_download("taller", "u1", self.folder, "hombre")
        entry = json.loads((self.folder / "index.json").read_text())["taller"]
        self.assertEqual((entry["autor"], entry["pagina"], entry["licencia"]),
                         ("Luis Mora", "https://unsplash.com/photos/u1", "Unsplash License"))
        self.assertEqual(self.fake.registered, ["https://api.unsplash.com/photos/u1/download"])


class Commons(unittest.TestCase):
    def setUp(self):
        self.folder, self.original, jpg = Path(tempfile.mkdtemp()), il.get, local_jpg()
        info = {"query": {"pages": {"1": {"imageinfo": [{
            "url": "https://upload.wikimedia.org/a.jpg", "thumburl": "https://upload.wikimedia.org/a2000.jpg",
            "descriptionurl": "https://commons.wikimedia.org/wiki/File:A.jpg",
            "extmetadata": {"Artist": {"value": "<a>Eva Ruiz</a>"}, "LicenseShortName": {"value": "CC BY-SA 4.0"},
                            "LicenseUrl": {"value": "https://creativecommons.org/licenses/by-sa/4.0"}}}]}}}}
        il.get = lambda url, binary=False, headers=None: jpg.read_bytes() if binary else info

    def tearDown(self):
        il.get = self.original

    def test_search_by_words_keeps_only_free_licences_in_a_contact_sheet(self):
        page = lambda i, title, lic: {"index": i, "title": title, "imageinfo": [{
            "url": "https://upload.wikimedia.org/x.jpg", "thumburl": "https://upload.wikimedia.org/x300.jpg",
            "descriptionurl": f"https://commons.wikimedia.org/wiki/{title}", "width": 3000, "height": 2000,
            "extmetadata": {"LicenseShortName": {"value": lic}}}]}
        jpg = local_jpg()
        il.get = lambda url, binary=False, headers=None: jpg.read_bytes() if binary else {"query": {"pages": {
            "7": page(1, "File:Plaza.jpg", "CC BY 4.0"), "8": page(2, "File:Feria.jpg", "CC BY-NC 2.0")}}}
        il.commons_search("plaza", "plaza de pueblo", self.folder)
        cands = json.loads((self.folder / "candidates" / "plaza.json").read_text())
        self.assertEqual([c["id"] for c in cands], ["File:Plaza.jpg"])
        self.assertTrue((self.folder / "candidates" / "plaza.png").exists())

    def test_download_by_name_records_author_and_licence(self):
        il.commons("plaza", "File:A.jpg", self.folder, "grupo")
        entry = json.loads((self.folder / "index.json").read_text())["plaza"]
        self.assertEqual((entry["autor"], entry["licencia"]), ("Eva Ruiz", "CC BY-SA 4.0"))


WORDS = ["shop owner", "small business", "shop"]


def job(words=WORDS, frame=(280, 394), key="local"):
    """A topic's hidden folder whose handoff plans one photo: its frame and its three searches."""
    hidden = Path(tempfile.mkdtemp()) / "Tema"
    (hidden / "presentacion").mkdir(parents=True)
    (hidden / "topic.json").write_text("{}")
    row = {"diapositiva": 39, "clave": key, "buscar": "una tienda", "ancho": frame[0], "alto": frame[1]}
    if words is not None:
        row["palabras"] = words
    (hidden / "presentacion" / "pending-images.json").write_text(json.dumps([row]))
    return hidden


class Search(unittest.TestCase):
    """Each planned search goes through every bank before the next one (creator, 2026-12-06, grupo4 L101)."""

    def setUp(self):
        self.hidden, self.calls = job(), []
        self.folder = self.hidden / "images"
        self.originals = {n: getattr(il, n) for n in ("unsplash_key", "unsplash_search", "openverse_search", "commons_search")}
        for bank in ("unsplash", "openverse", "commons"):
            setattr(il, f"{bank}_search", lambda key, q, folder, bank=bank, **kw: self.calls.append((q, bank)))
        il.unsplash_key = lambda: None
        self.out = unittest.mock.patch("sys.stdout", new_callable=io.StringIO)
        self.stdout = self.out.start()
        self.addCleanup(self.out.stop)

    def tearDown(self):
        for n, f in self.originals.items():
            setattr(il, n, f)

    def failing(self, bank):
        def fail(key, q, folder, **kw):
            raise SystemExit("No se pudo descargar: https://api.example")
        setattr(il, f"{bank}_search", fail)

    def test_each_search_goes_through_every_bank_before_the_next(self):
        for _ in range(6):
            self.assertEqual(il.search("local", self.folder), 0)
        self.assertEqual(self.calls, [("shop owner", "openverse"), ("shop owner", "commons"),
                                      ("small business", "openverse"), ("small business", "commons"),
                                      ("shop", "openverse"), ("shop", "commons")])

    def test_with_the_key_unsplash_comes_first_for_every_search(self):
        il.unsplash_key = lambda: "clave"
        for _ in range(4):
            il.search("local", self.folder)
        self.assertEqual(self.calls, [("shop owner", "unsplash"), ("shop owner", "openverse"),
                                      ("shop owner", "commons"), ("small business", "unsplash")])

    def test_after_every_search_in_every_bank_the_image_stays_empty(self):
        for _ in range(6):
            il.search("local", self.folder)
        with self.assertRaisesRegex(SystemExit, "Se probaron las 3 búsquedas de «local» en todos los bancos: la imagen "
                                                "queda vacía"):
            il.search("local", self.folder)
        self.assertEqual(len(self.calls), 6)

    def test_a_failing_bank_is_not_counted_and_is_skipped_for_the_rest_of_the_photo(self):
        self.failing("openverse")
        self.assertEqual(il.search("local", self.folder), 3)
        self.assertIn("Openverse no respondió", self.stdout.getvalue())
        self.assertIn("la próxima búsqueda sigue con «shop owner» en Wikimedia Commons", self.stdout.getvalue())
        il.search("local", self.folder)
        il.search("local", self.folder)
        self.assertEqual(self.calls, [("shop owner", "commons"), ("small business", "commons")])

    def test_when_every_bank_fails_the_image_stays_empty(self):
        self.failing("openverse")
        self.failing("commons")
        il.search("local", self.folder)
        self.assertEqual(il.search("local", self.folder), 3)
        self.assertIn("fallaron todos los bancos: la imagen queda vacía", self.stdout.getvalue())

    def test_a_photo_that_serves_ends_its_search(self):
        il.search("local", self.folder)
        self.folder.mkdir(parents=True, exist_ok=True)
        (self.folder / "index.json").write_text(json.dumps({"local": {"archivo": "local.jpg"}}))
        (self.folder / "local.jpg").write_bytes(b"jpg")
        with self.assertRaisesRegex(SystemExit, "«local» ya tiene su foto: la búsqueda terminó"):
            il.search("local", self.folder)
        self.assertEqual(self.calls, [("shop owner", "openverse")])

    def test_a_photo_whose_file_stayed_on_another_computer_is_searched_again(self):
        # Nakama.txt carries images/index.json but never the photos: on the other computer the photo can be found again
        self.folder.mkdir(parents=True, exist_ok=True)
        (self.folder / "index.json").write_text(json.dumps({"local": {"archivo": "local.jpg"}}))
        il.search("local", self.folder)
        self.assertEqual(self.calls, [("shop owner", "openverse")])

    def test_a_frame_the_teacher_fills_is_never_searched(self):
        self.folder.mkdir(parents=True, exist_ok=True)
        (self.folder / "teacher-photos.json").write_text(json.dumps(["local"]))
        with self.assertRaisesRegex(SystemExit, "«local» la pone el docente"):
            il.search("local", self.folder)
        self.assertEqual(self.calls, [])

    def test_a_corrupt_image_index_does_not_stop_the_search(self):
        self.folder.mkdir(parents=True, exist_ok=True)
        (self.folder / "index.json").write_text("{roto")
        self.assertEqual(il.search("local", self.folder), 0)

    def test_planned_words_given_as_one_string_are_refused(self):
        hidden = job(words="abc")
        with self.assertRaisesRegex(SystemExit, "3 búsquedas planeadas"):
            il.search("local", hidden / "images")
        self.assertEqual(self.calls, [])

    def test_searches_of_an_earlier_version_still_count_toward_the_cap(self):
        hidden = job(words=None)
        (hidden / "images" / "candidates").mkdir(parents=True)
        (hidden / "images" / "candidates" / "searches.json").write_text(json.dumps(
            {"local": [{"bank": "openverse", "query": f"vieja {i}"} for i in range(5)]}))
        il.plan("local", WORDS, hidden / "images")
        log = json.loads((hidden / "images" / "candidates" / "searches.json").read_text())["local"]
        self.assertEqual(len(log["hechas"]), 5)
        self.assertEqual(il.search("local", hidden / "images"), 0)
        with self.assertRaisesRegex(SystemExit, "Se probaron las 3 búsquedas"):
            il.search("local", hidden / "images")
        self.assertEqual(self.calls, [("shop owner", "openverse")])

    def test_unsplash_is_searched_in_the_frames_orientation(self):
        il.unsplash_key = lambda: "clave"
        seen = []
        il.unsplash_search = lambda key, q, folder, orient="landscape", **kw: seen.append(orient)
        il.search("local", self.folder)            # frame 280 × 394: portrait
        wide = job(frame=(900, 400))
        il.search("local", wide / "images")
        self.assertEqual(seen, ["portrait", "landscape"])

    def test_a_photo_without_planned_searches_is_refused(self):
        hidden = job(words=None)
        with self.assertRaisesRegex(SystemExit, "no trae sus 3 búsquedas planeadas"):
            il.search("local", hidden / "images")
        self.assertEqual(self.calls, [])

    def test_planned_searches_with_more_than_two_words_are_refused(self):
        hidden = job(words=["woman opening store", "small business", "shop"])
        with self.assertRaisesRegex(SystemExit, "1 o 2 palabras"):
            il.search("local", hidden / "images")
        self.assertEqual(self.calls, [])

    def test_plan_records_the_searches_once_for_a_deck_without_them(self):
        hidden = job(words=None)
        self.assertEqual(il.plan("local", ["family cleaning", "cleaning home", "family"], hidden / "images"), 0)
        il.search("local", hidden / "images")
        self.assertEqual(self.calls, [("family cleaning", "openverse")])
        with self.assertRaisesRegex(SystemExit, "ya tiene sus 3 búsquedas planeadas"):
            il.plan("local", ["a", "b", "c"], hidden / "images")

    def test_plan_never_changes_the_storyboards_searches(self):
        with self.assertRaisesRegex(SystemExit, "ya tiene sus 3 búsquedas planeadas"):
            il.plan("local", ["family cleaning", "cleaning home", "family"], self.folder)

    def test_plan_refuses_a_wrong_number_of_searches_or_long_ones(self):
        hidden = job(words=None)
        with self.assertRaisesRegex(SystemExit, "3 búsquedas planeadas"):
            il.plan("local", ["shop owner", "shop"], hidden / "images")
        with self.assertRaisesRegex(SystemExit, "1 o 2 palabras"):
            il.plan("local", ["hardware store employee", "shop", "store"], hidden / "images")
        self.assertFalse((hidden / "images" / "candidates" / "searches.json").exists())


class FrameSize(unittest.TestCase):
    """The minimum size comes from the photo's frame: 1.5 photo pixels per design pixel (creator, nota 55)."""

    def setUp(self):
        self.sizes, jpg, self.original, self.key = [], local_jpg(), il.get, il.unsplash_key
        il.unsplash_key = lambda: None

        def fake(url, binary=False, headers=None):
            if url.startswith(il.OPENVERSE):
                return {"results": [{"id": f"f{w}x{h}", "title": "x", "license": "cc0", "url": "https://img.example/a.jpg",
                                     "width": w, "height": h} for w, h in self.sizes]}
            return jpg.read_bytes() if binary else {}
        il.get = fake

    def tearDown(self):
        il.get, il.unsplash_key = self.original, self.key

    def found(self, hidden, key):
        return [c["id"] for c in json.loads((hidden / "images" / "candidates" / f"{key}.json").read_text())]

    def test_a_photo_that_covers_its_frame_is_kept_and_a_smaller_one_is_not(self):
        hidden, self.sizes = job(), [(420, 591), (419, 900), (2000, 590)]
        with unittest.mock.patch("sys.stdout", new_callable=io.StringIO):
            self.assertEqual(il.search("local", hidden / "images"), 0)
        self.assertEqual(self.found(hidden, "local"), ["f420x591"])

    def test_a_photo_without_a_known_frame_must_cover_the_whole_slide(self):
        hidden, self.sizes = job(frame=(0, 0), key="portada"), [(1920, 1080), (1900, 1300), (4000, 1000)]
        with unittest.mock.patch("sys.stdout", new_callable=io.StringIO):
            il.search("portada", hidden / "images")
        self.assertEqual(self.found(hidden, "portada"), ["f1920x1080"])

    def test_the_image_folder_is_the_jobs_own_whatever_the_name_given(self):
        hidden = job()
        r = subprocess.run([sys.executable, "-c", "import sys, free_images; free_images.get = lambda *a, **k: "
                            "{'results': []}; free_images.unsplash_key = lambda: None; "
                            "sys.exit(free_images.main(sys.argv[1:]))", "search", "local", str(hidden / "imagenes")],
                           capture_output=True, text=True, cwd=SCRIPTS)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue((hidden / "images" / "candidates" / "searches.json").is_file())
        self.assertFalse((hidden / "imagenes").exists())

    def test_the_density_is_the_one_the_deck_check_uses(self):
        import pptx_checks
        self.assertEqual(il.PX_PER_DESIGN_PX, pptx_checks.MIN_PX_PER_DESIGN_PX)


class PlannedInTheDesign(unittest.TestCase):
    """The storyboard plans each photo's three searches in the design; the handoff carries them (L101)."""

    def setUp(self):
        import pptx_engine
        self.pe, self.saved = pptx_engine, dict(pptx_engine.D.searches)
        self.addCleanup(setattr, pptx_engine.D, "searches", self.saved)

    def test_the_handoff_carries_each_photos_planned_searches(self):
        import types
        import presentation_pptx
        self.pe.use_design(searches={"local": WORDS})
        deck = types.SimpleNamespace(images=[(39, "local", "pendiente")], frames={"local": (280, 394)})
        path = Path(tempfile.mkdtemp()) / "pending-images.json"
        rows = presentation_pptx.write_pending(deck, path, {"local": "una tienda"})
        self.assertEqual(rows[0]["palabras"], WORDS)
        self.assertEqual(json.loads(path.read_text())[0]["palabras"], WORDS)

    def test_esearches_way_out(self):
        with self.assertRaisesRegex(ValueError, "búsquedas de la foto «local».*1 o 2 palabras"):
            self.pe.use_design(searches={"local": ["woman opening store", "shop", "store"]})
        self.pe.use_design(searches={"local": WORDS})   # the way out: three searches of 1 or 2 words
        self.assertEqual(self.pe.D.searches["local"], WORDS)


class Retry(unittest.TestCase):
    """A bank that times out or answers broken JSON gets one short retry before it counts as failed (nota 55)."""

    def answer(self, body):
        r = unittest.mock.MagicMock()
        r.__enter__.return_value.read.return_value = body
        return r

    def test_a_504_then_an_answer_returns_the_answer(self):
        import urllib.error
        busy = urllib.error.HTTPError("https://api.example", 504, "Gateway Timeout", {}, None)
        with unittest.mock.patch("urllib.request.urlopen", side_effect=[busy, self.answer(b'{"results": []}')]), \
                unittest.mock.patch("time.sleep"):
            self.assertEqual(il.get("https://api.example/x"), {"results": []})

    def test_broken_json_then_an_answer_returns_the_answer(self):
        with unittest.mock.patch("urllib.request.urlopen",
                                 side_effect=[self.answer(b'{"a": "\\q"}'), self.answer(b'{"ok": 1}')]), \
                unittest.mock.patch("time.sleep"):
            self.assertEqual(il.get("https://api.example/x"), {"ok": 1})


class UnsplashKey(unittest.TestCase):
    """The teacher's Unsplash key lives in a plain settings file the agent opens for them (creator, 2026-10-10)."""

    def setUp(self):
        import os
        self.home = Path(tempfile.mkdtemp())
        self.env = dict(os.environ, HOME=str(self.home))
        self.env.pop("UNSPLASH_ACCESS_KEY", None)
        self.file = self.home / ".profe-nakama" / "preferences" / "configuracion.txt"

    def run_tool(self, *args):
        return subprocess.run([sys.executable, str(SCRIPTS / "unsplash_key.py"), *args],
                              capture_output=True, text=True, env=self.env)

    def test_prepare_creates_the_settings_file_with_an_empty_key_line(self):
        r = self.run_tool("prepare", "--no-open")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("UNSPLASH_KEY=", self.file.read_text())

    def test_prepare_never_overwrites_a_saved_key(self):
        self.file.parent.mkdir(parents=True)
        self.file.write_text("UNSPLASH_KEY=clave-de-prueba\n")
        self.run_tool("prepare", "--no-open")
        self.assertIn("UNSPLASH_KEY=clave-de-prueba", self.file.read_text())

    def test_check_reports_the_state_without_showing_the_key(self):
        self.assertIn("no está configurada", self.run_tool("check", "--no-verify").stdout)
        self.file.parent.mkdir(parents=True)
        self.file.write_text("# comentario\nUNSPLASH_KEY=clave-de-prueba\n")
        r = self.run_tool("check", "--no-verify")
        self.assertIn("Hay una clave guardada", r.stdout)
        self.assertNotIn("clave-de-prueba", r.stdout + r.stderr)

    def test_image_tool_reads_the_key_from_the_settings_file(self):
        import os
        self.file.parent.mkdir(parents=True)
        self.file.write_text("# Pegue su clave después del signo =\nUNSPLASH_KEY= clave-de-prueba \n")
        old_home, old_env = os.environ.get("HOME"), os.environ.pop("UNSPLASH_ACCESS_KEY", None)
        os.environ["HOME"] = str(self.home)
        try:
            self.assertEqual(il.unsplash_key(), "clave-de-prueba")
        finally:
            os.environ["HOME"] = old_home
            if old_env is not None:
                os.environ["UNSPLASH_ACCESS_KEY"] = old_env

    def test_only_the_official_file_counts_never_the_environment(self):
        # creator, 2026-11-02: «solo el archivo oficial que profe-nakama define, sino, es como si no existiera».
        import os
        old_home, old_env = os.environ.get("HOME"), os.environ.get("UNSPLASH_ACCESS_KEY")
        os.environ["HOME"], os.environ["UNSPLASH_ACCESS_KEY"] = str(self.home), "clave-del-entorno"
        try:
            self.assertIsNone(il.unsplash_key())
        finally:
            os.environ["HOME"] = old_home
            if old_env is None:
                os.environ.pop("UNSPLASH_ACCESS_KEY", None)
            else:
                os.environ["UNSPLASH_ACCESS_KEY"] = old_env



class Icons(unittest.TestCase):
    def test_icon_is_embedded_as_svg_with_png_fallback(self):
        import pptx_icons
        from pptx import Presentation
        folder = Path(tempfile.mkdtemp())
        (folder / "punto.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" '
                                          'fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="6"/></svg>')
        pptx_icons.use_icons(folder)
        prs = Presentation(); slide = prs.slides.add_slide(prs.slide_layouts[6])
        pic = pptx_icons.add_icon(slide.shapes, "punto", 100, 100, 48, "0A84FF")
        self.assertEqual(pic.name, "Ícono: punto")
        self.assertIn("svgBlip", pic._element.xml)

    def test_an_icon_is_drawn_on_a_computer_without_rsvg_convert_and_without_starting_any_program(self):
        """The plugin draws the icon itself: no program is started (the launcher's cage refuses them)."""
        import pptx_icons
        from pptx import Presentation
        folder = Path(tempfile.mkdtemp())
        (folder / "punto.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
                                          'stroke="currentColor"><circle cx="12" cy="12" r="6"/></svg>')
        pptx_icons.use_icons(folder)
        prs = Presentation(); slide = prs.slides.add_slide(prs.slide_layouts[6])
        refuse = AssertionError("a program was started")
        with unittest.mock.patch.object(subprocess, "run", side_effect=refuse), \
                unittest.mock.patch.object(subprocess, "Popen", side_effect=refuse), \
                unittest.mock.patch.object(shutil, "which", return_value=None):
            pic = pptx_icons.add_icon(slide.shapes, "punto", 100, 100, 48, "0A84FF")
        self.assertIsNotNone(pic)
        self.assertIn("svgBlip", pic._element.xml)


class IconsWithoutFolder(unittest.TestCase):
    def test_missing_icon_set_is_explained(self):
        import pptx_icons
        pptx_icons.FOLDER = pptx_icons.CHOSEN = None
        with self.assertRaises(SystemExit) as ctx:
            pptx_icons.svg_bytes("punto", "000000")
        self.assertIn("use_icon_set", str(ctx.exception))


SHARED_MARK = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><rect width="24" height="24"/></svg>'


class IconSets(unittest.TestCase):
    """The five fixed sets ship inside the plugin: names and icons come from the packs, never from the network; the job
    keeps a copy of each icon it uses in its own icons/ folder (group 9 part 3)."""

    def setUp(self):
        import pptx_engine
        import pptx_icons
        self.ic, self.engine = pptx_icons, pptx_engine
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.old_home = os.environ.get("PROFE_NAKAMA_HOME")
        os.environ["PROFE_NAKAMA_HOME"] = str(self.tmp / "home")
        self.saved = pptx_engine.JOB, pptx_icons.CHOSEN, pptx_icons.FOLDER
        pptx_engine.JOB = None
        net = unittest.mock.patch("urllib.request.urlopen", side_effect=AssertionError("the network was used"))
        net.start()
        self.addCleanup(net.stop)

    def tearDown(self):
        self.engine.JOB, self.ic.CHOSEN, self.ic.FOLDER = self.saved
        if self.old_home is None:
            os.environ.pop("PROFE_NAKAMA_HOME", None)
        else:
            os.environ["PROFE_NAKAMA_HOME"] = self.old_home

    def job(self):
        job = self.tmp / "job"
        job.mkdir(exist_ok=True)
        (job / "topic.json").write_text("{}")
        self.engine.JOB = job
        return job

    def test_names_are_searched_by_word_within_the_chosen_style(self):
        self.ic.use_icon_set("material", "contorno")
        found = self.ic.find("material", "contorno", "bulb")
        self.assertIn("lightbulb", found)
        self.assertFalse([n for n in found if n.endswith("-fill")])
        self.assertIn("water_drop", self.ic.find("material", "contorno", "water"))
        self.assertIn("lightbulb", self.ic.find("material", "contorno-relleno", "bulb"))

    def test_an_icon_comes_coloured_and_tagged_with_its_set_without_the_network(self):
        self.ic.use_icon_set("material", "contorno")
        svg = self.ic.svg_bytes("lightbulb", "5B1A2E")
        self.assertIn(b'fill="#5B1A2E"', svg)
        self.assertIn(b'data-set="material"', svg)

    def test_an_unknown_set_or_style_is_refused(self):
        with self.assertRaisesRegex(SystemExit, "Juego de íconos desconocido"):
            self.ic.use_icon_set("otro", "linea")
        with self.assertRaisesRegex(SystemExit, "Estilo desconocido para lucide"):
            self.ic.use_icon_set("lucide", "relleno")

    def test_a_name_the_set_does_not_have_says_how_to_search_for_one(self):
        self.ic.use_icon_set("lucide", "linea")
        with self.assertRaises(ValueError) as ctx:
            self.ic.svg_bytes("no-existe-este-icono", "000000")
        self.assertIn("no existe en lucide linea", str(ctx.exception))
        self.assertIn("pptx_icons.py find lucide linea", str(ctx.exception))

    def test_a_deck_mixing_icon_sets_is_reported(self):
        import pptx_checks
        from pptx import Presentation
        prs = Presentation()
        slide = prs.slides.add_slide(prs.slide_layouts[6])
        self.ic.use_icon_set("material", "contorno")
        self.ic.add_icon(slide.shapes, "lightbulb", 100, 100, 48, "0A84FF")
        self.assertEqual(pptx_checks.check_icon_set(prs), [])
        folder = Path(tempfile.mkdtemp()) / "lucide"
        folder.mkdir()
        (folder / "punto.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
                                          'stroke="currentColor"><circle cx="12" cy="12" r="6"/></svg>')
        self.ic.use_icons(folder)
        self.ic.add_icon(slide.shapes, "punto", 300, 100, 48, "0A84FF")
        self.assertEqual([f[2] for f in pptx_checks.check_icon_set(prs)], ["ícono de otro juego (lucide): la presentación usa material"])

    def test_each_icon_a_job_uses_is_copied_into_its_icons_folder(self):
        job = self.job()
        self.ic.use_icon_set("lucide", "linea")
        svg = self.ic.svg_bytes("flame", "5B1A2E")
        saved = job / "icons" / "lucide-static@1.66.0" / "linea" / "flame.svg"
        self.assertEqual(saved.read_bytes(), (Path(__file__).parent / "fixtures" / "showcase-icons" / "lucide" / "flame.svg").read_bytes())
        self.assertIn(b"#5B1A2E", svg)    # the copy is the original, the colour is applied on use
        self.assertEqual(sorted(p.name for p in (job / "icons").rglob("*") if p.is_file()), ["flame.svg"])

    def test_the_job_s_own_icon_comes_before_the_pack(self):
        job = self.job()
        self.ic.use_icon_set("lucide", "linea")
        mine = job / "icons" / "lucide-static@1.66.0" / "linea" / "flame.svg"
        mine.parent.mkdir(parents=True)
        mine.write_bytes(b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><circle cx="12" cy="12" r="3" data-mine="1"/></svg>')
        self.assertIn(b'data-mine="1"', self.ic.svg_bytes("flame", "000000"))

    def test_icons_kept_from_an_earlier_pinned_version_are_used_first(self):
        job = self.job()
        self.ic.use_icon_set("lucide", "linea")
        old = job / "icons" / "lucide-static@0.9.0" / "linea" / "flame.svg"
        old.parent.mkdir(parents=True)
        old.write_bytes(b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><circle cx="12" cy="12" r="3" data-old="1"/></svg>')
        self.assertIn(b'data-old="1"', self.ic.svg_bytes("flame", "000000"))
        # an icon the job never had comes from the pack of the pinned version
        self.assertNotIn(b"data-old", self.ic.svg_bytes("zap", "000000"))
        self.assertTrue((job / "icons" / "lucide-static@1.66.0" / "linea" / "zap.svg").is_file())

    def test_find_offers_only_icons_the_build_can_open(self):
        job = self.job()
        self.ic.use_icon_set("lucide", "linea")
        old = job / "icons" / "lucide-static@0.9.0" / "linea" / "old-flame.svg"
        old.parent.mkdir(parents=True)
        old.write_bytes(b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><circle cx="12" cy="12" r="3"/></svg>')
        found = self.ic.find("lucide", "linea", "flame")
        self.assertIn("old-flame", found)
        self.assertIn("flame", found)
        for style in ("linea",):
            for name in self.ic.find("lucide", style, "flame", "wind", "zap"):
                self.ic.visible_bounds(self.ic.svg_bytes(name, "000000"))    # every offered name draws
        # another topic's icons, and the shared folder, are not offered: the build does not read them
        other = self.tmp / "home" / "icons" / "lucide-static@1.66.0" / "linea"
        other.mkdir(parents=True)
        (other / "only-in-the-shared-folder.svg").write_bytes(SHARED_MARK)
        self.assertNotIn("only-in-the-shared-folder", self.ic.find("lucide", "linea", "shared"))
        with self.assertRaises(ValueError):
            self.ic.svg_bytes("only-in-the-shared-folder", "000000")

    def test_the_shared_folder_of_other_versions_is_no_longer_read(self):
        shared = self.tmp / "home" / "icons" / "lucide-static@1.66.0" / "linea"
        shared.mkdir(parents=True)
        (shared / "flame.svg").write_bytes(b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><circle cx="1" cy="1" r="1" data-shared="1"/></svg>')
        self.ic.use_icon_set("lucide", "linea")
        self.assertNotIn(b"data-shared", self.ic.svg_bytes("flame", "000000"))

    def test_a_job_never_gets_the_name_lists(self):
        job = self.job()
        self.ic.use_icon_set("material", "contorno")
        self.ic.find("material", "contorno", "bulb")
        self.ic.svg_bytes("lightbulb", "000000")
        self.assertEqual(sorted(p.name for p in (job / "icons").rglob("*") if p.is_file()), ["lightbulb.svg"])

    def test_a_damaged_pack_or_a_broken_job_icon_leaves_the_slide_without_icons(self):
        """Icons are complementary (creator, 2026-11-03): a damaged plugin pack or an icon of the job edited by hand
        and left broken drops the icons, it never stops the deck."""
        from pptx import Presentation
        slide = Presentation().slides.add_slide(Presentation().slide_layouts[6])
        damaged = self.tmp / "packs"
        damaged.mkdir()
        good = (self.ic.PACKS / "lucide.pack").read_bytes()
        (damaged / "lucide.pack").write_bytes(good[:len(good) // 2])     # truncated: the lzma stream breaks
        cases = {"truncated pack": ("lucide", "linea", "flame", damaged)}
        job = self.job()
        broken = job / "icons" / "lucide-static@1.66.0" / "linea" / "flame.svg"
        broken.parent.mkdir(parents=True)
        broken.write_bytes(b"<svg xmlns=")                                 # not XML
        empty = job / "icons" / "lucide-static@1.66.0" / "linea" / "zap.svg"
        empty.write_bytes(b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"></svg>')   # draws nothing
        cases["broken job icon"] = ("lucide", "linea", "flame", self.ic.PACKS)
        cases["blank job icon"] = ("lucide", "linea", "zap", self.ic.PACKS)
        for label, (name, style, icon, packs) in cases.items():
            with self.subTest(label), unittest.mock.patch.object(self.ic, "PACKS", packs), \
                    unittest.mock.patch.dict(self.ic._PACKS, clear=True), unittest.mock.patch.object(self.ic, "_BOUNDS", {}):
                if label == "truncated pack":
                    self.engine.JOB = None
                else:
                    self.engine.JOB = job
                self.ic.use_icon_set(name, style)
                self.assertIsNone(self.ic.add_icon(slide.shapes, icon, 100, 100, 48, "000000"), label)
                self.assertFalse(self.ic.drawable([icon], "000000"), label)

    def test_a_copy_cut_short_never_stays_in_the_job(self):
        """The job's copy is written whole or not at all: a copy cut short (disk full, the build killed) would be read
        before the pack in every later build, and the icon would never come back."""
        job = self.job()
        self.ic.use_icon_set("lucide", "linea")
        with unittest.mock.patch("os.replace", side_effect=OSError("disk full")):
            svg = self.ic.svg_bytes("flame", "000000")
        self.assertIn(b"<svg", svg)                                        # the picture is still drawn
        folder = job / "icons" / "lucide-static@1.66.0" / "linea"
        self.assertEqual(sorted(p.name for p in folder.iterdir()) if folder.is_dir() else [], [])   # nothing half-written
        self.ic.svg_bytes("flame", "000000")
        self.assertEqual((folder / "flame.svg").read_bytes(), self.ic.pack_file("lucide", "icons/flame.svg"))

    def test_among_older_versions_the_newest_one_is_used(self):
        job = self.job()
        self.ic.use_icon_set("lucide", "linea")
        for version in ("0.8.0", "0.9.0"):
            old = job / "icons" / f"lucide-static@{version}" / "linea" / "flame.svg"
            old.parent.mkdir(parents=True)
            old.write_bytes(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><circle cx="12" cy="12" r="3" data-v="{version}"/></svg>'.encode())
        self.assertIn(b'data-v="0.9.0"', self.ic.svg_bytes("flame", "000000"))

    def test_a_part_of_an_icon_that_cannot_be_drawn_is_reported(self):
        """The icon is placed by the ink the plugin draws; a part it leaves out moves it, so the creator is told."""
        import report_failure
        import svg_raster
        from pptx import Presentation
        slide = Presentation().slides.add_slide(Presentation().slide_layouts[6])
        self.ic.use_icon_set("lucide", "linea")
        with unittest.mock.patch.object(svg_raster, "_stroke_polys", side_effect=RuntimeError("cannot")), \
                unittest.mock.patch.object(report_failure, "notice") as notice, \
                unittest.mock.patch.object(self.ic, "_BOUNDS", {}), unittest.mock.patch.object(self.ic, "_PARTIAL", []):
            self.ic.add_icon(slide.shapes, "flame", 100, 100, 48, "000000")
            self.ic.add_icon(slide.shapes, "wind", 200, 100, 48, "000000")
        self.assertEqual(notice.call_count, 1)                              # once per build
        self.assertEqual(notice.call_args[0][0], "presentacion")
        self.assertIn("no se pudo dibujar", notice.call_args[0][1])

    def test_outside_a_job_nothing_is_written(self):
        self.ic.use_icon_set("lucide", "linea")
        self.ic.svg_bytes("flame", "000000")
        self.assertFalse((self.tmp / "home" / "icons").exists())


if __name__ == "__main__":
    unittest.main()
