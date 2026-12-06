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


class Search(unittest.TestCase):
    """One search per photo through the banks in order, never retried in silence, at most two per photo."""

    def setUp(self):
        self.folder, self.calls = Path(tempfile.mkdtemp()), []
        self.originals = {n: getattr(il, n) for n in ("unsplash_key", "unsplash_search", "openverse_search", "commons_search")}
        for bank in ("unsplash", "openverse", "commons"):
            setattr(il, f"{bank}_search", lambda key, q, folder, bank=bank: self.calls.append(bank))
        il.unsplash_key = lambda: None

    def tearDown(self):
        for n, f in self.originals.items():
            setattr(il, n, f)

    def failing(self, bank):
        def fail(key, q, folder):
            raise SystemExit("No se pudo descargar: https://api.example")
        setattr(il, f"{bank}_search", fail)

    def test_without_the_key_the_first_bank_is_openverse(self):
        self.assertEqual(il.search("plaza", "plaza", self.folder), 0)
        self.assertEqual(self.calls, ["openverse"])

    def test_with_the_key_the_first_bank_is_unsplash(self):
        il.unsplash_key = lambda: "clave"
        il.search("plaza", "plaza", self.folder)
        self.assertEqual(self.calls, ["unsplash"])

    def test_unsplash_without_the_key_is_refused(self):
        with self.assertRaisesRegex(SystemExit, "Unsplash solo con la clave"):
            il.search("plaza", "plaza", self.folder, "unsplash")

    def test_a_failing_bank_stops_and_names_the_next_one_without_trying_it(self):
        self.failing("openverse")
        with unittest.mock.patch("sys.stdout", new_callable=io.StringIO) as out:
            self.assertEqual(il.search("plaza", "plaza", self.folder), 3)
        self.assertIn("Openverse no respondió", out.getvalue())
        self.assertIn("buscá en Wikimedia Commons (--bank commons)", out.getvalue())   # the next bank, never the teacher
        self.assertEqual(self.calls, [])

    def test_when_the_last_bank_fails_the_image_stays_empty(self):
        self.failing("commons")
        with unittest.mock.patch("sys.stdout", new_callable=io.StringIO) as out:
            self.assertEqual(il.search("plaza", "plaza", self.folder, "commons"), 3)
        self.assertIn("fallaron todos los bancos: la imagen queda vacía", out.getvalue())

    def test_a_third_search_of_the_same_photo_is_refused(self):
        il.search("plaza", "plaza", self.folder)
        il.search("plaza", "plaza de pueblo", self.folder, "commons")
        with self.assertRaisesRegex(SystemExit, "Tope de 2 búsquedas para «plaza»"):
            il.search("plaza", "plaza central", self.folder)
        self.assertEqual(self.calls, ["openverse", "commons"])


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



@unittest.skipUnless(shutil.which("rsvg-convert"), "rsvg-convert not installed")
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


class IconsWithoutFolder(unittest.TestCase):
    def test_missing_icon_set_is_explained(self):
        import pptx_icons
        pptx_icons.FOLDER = pptx_icons.CHOSEN = None
        with self.assertRaises(SystemExit) as ctx:
            pptx_icons.svg_bytes("punto", "000000")
        self.assertIn("use_icon_set", str(ctx.exception))


LISTING = {"files": [{"name": f"/outlined/{n}.svg"} for n in ("lightbulb", "lightbulb-fill", "water_drop")]
           + [{"name": "/rounded/lightbulb.svg"}]}
MATERIAL = '<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 -960 960 960"><path d="M200-200h560v-560H200z"/></svg>'


@unittest.skipUnless(shutil.which("rsvg-convert"), "rsvg-convert not installed")
class IconSets(unittest.TestCase):
    """The five fixed sets: names fetched once, each icon fetched once into the shared folder, one set per deck."""

    def setUp(self):
        import pptx_icons
        self.ic, self.fetched = pptx_icons, []
        self.originals = pptx_icons._fetch, pptx_icons.CACHE
        pptx_icons.CACHE = Path(tempfile.mkdtemp())

        def fetch(url):
            self.fetched.append(url)
            return json.dumps(LISTING).encode() if "data.jsdelivr.com" in url else MATERIAL.encode()
        pptx_icons._fetch = fetch

    def tearDown(self):
        self.ic._fetch, self.ic.CACHE = self.originals
        self.ic.CHOSEN = None

    def test_names_are_searched_by_word_within_the_chosen_style(self):
        self.ic.use_icon_set("material", "contorno")
        self.assertEqual(self.ic.find("material", "contorno", "bulb"), ["lightbulb"])
        self.ic.find("material", "contorno", "water")
        self.assertEqual(sum("data.jsdelivr.com" in u for u in self.fetched), 1)

    def test_an_icon_is_fetched_once_coloured_and_tagged_with_its_set(self):
        self.ic.use_icon_set("material", "contorno")
        svg = self.ic.svg_bytes("lightbulb", "5B1A2E")
        self.ic.svg_bytes("lightbulb", "5B1A2E")
        self.assertEqual(self.fetched, ["https://cdn.jsdelivr.net/npm/@material-symbols/svg-400@0.48.2/outlined/lightbulb.svg"])
        self.assertIn(b'fill="#5B1A2E"', svg)
        self.assertIn(b'data-set="material"', svg)

    def test_an_unknown_set_or_style_is_refused(self):
        with self.assertRaisesRegex(SystemExit, "Juego de íconos desconocido"):
            self.ic.use_icon_set("otro", "linea")
        with self.assertRaisesRegex(SystemExit, "Estilo desconocido para lucide"):
            self.ic.use_icon_set("lucide", "relleno")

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


if __name__ == "__main__":
    unittest.main()
