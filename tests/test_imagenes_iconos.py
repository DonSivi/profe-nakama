"""Tests for scripts/imagenes_libres.py (free-licence images) and scripts/pptx_iconos.py (one icon set per deck).

Run: PYTHONPATH=<python components> python3 -m unittest discover -s tests
"""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "plugins" / "profe-nakama" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from PIL import Image  # noqa: E402

import imagenes_libres as il  # noqa: E402


def local_jpg(w=3000, h=1500):
    path = Path(tempfile.mkdtemp()) / "foto.jpg"
    Image.new("RGB", (w, h), (120, 140, 160)).save(path)
    return path


class Licences(unittest.TestCase):
    def test_free_licences_are_accepted(self):
        for lic in ("CC0", "Public domain", "CC BY 4.0", "CC BY-SA 3.0", "Unsplash License"):
            self.assertTrue(il.licencia_libre(lic), lic)

    def test_restricted_licences_are_refused(self):
        for lic in ("CC BY-NC 4.0", "CC BY-ND 2.0", "GFDL", "", "All rights reserved"):
            self.assertFalse(il.licencia_libre(lic), lic)


class Direct(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, str(SCRIPTS / "imagenes_libres.py"), *args], capture_output=True, text=True)

    def test_direct_download_saves_resized_image_and_credit(self):
        src, folder = local_jpg(), Path(tempfile.mkdtemp())
        r = self.run_cli("directa", "semaforo", src.as_uri(), str(folder), "--pagina", "https://example.org/p",
                         "--autor", "Ana Pérez", "--licencia", "CC0", "--titulo", "Semáforo")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(max(Image.open(folder / "semaforo.jpg").size), 2000)
        entry = json.loads((folder / "indice.json").read_text())["semaforo"]
        self.assertEqual((entry["autor"], entry["licencia"], entry["pagina"]), ("Ana Pérez", "CC0", "https://example.org/p"))

    def test_restricted_licence_is_refused_and_nothing_saved(self):
        src, folder = local_jpg(), Path(tempfile.mkdtemp())
        r = self.run_cli("directa", "x", src.as_uri(), str(folder), "--licencia", "CC BY-NC 4.0")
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
                                 "width": 1600, "height": 900}]}
        return self.jpg.read_bytes() if binary else {}


class Openverse(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.original = il.get
        il.get = FakeOpenverse(local_jpg())

    def tearDown(self):
        il.get = self.original

    def test_search_saves_candidates_and_contact_sheet(self):
        il.openverse_buscar("sensor", "sensor de temperatura", self.folder)
        cands = json.loads((self.folder / "candidatos" / "sensor.json").read_text())
        self.assertEqual(cands[0]["id"], "abc123")
        self.assertTrue((self.folder / "candidatos" / "sensor.png").exists())

    def test_download_records_author_and_licence(self):
        il.openverse_buscar("sensor", "sensor", self.folder)
        il.openverse_bajar("sensor", "abc123", self.folder)
        entry = json.loads((self.folder / "indice.json").read_text())["sensor"]
        self.assertEqual((entry["autor"], entry["licencia"], entry["origen"]), ("Ana Pérez", "CC BY-SA 4.0", "openverse"))
        self.assertTrue((self.folder / "sensor.jpg").exists())


class UnsplashKey(unittest.TestCase):
    """The teacher's Unsplash key lives in a plain settings file the agent opens for them (creator, 2026-10-10)."""

    def setUp(self):
        import os
        self.home = Path(tempfile.mkdtemp())
        self.env = dict(os.environ, HOME=str(self.home))
        self.env.pop("UNSPLASH_ACCESS_KEY", None)
        self.file = self.home / ".profe-nakama" / "preferencias" / "configuracion.txt"

    def run_tool(self, *args):
        return subprocess.run([sys.executable, str(SCRIPTS / "clave_unsplash.py"), *args],
                              capture_output=True, text=True, env=self.env)

    def test_prepare_creates_the_settings_file_with_an_empty_key_line(self):
        r = self.run_tool("preparar", "--sin-abrir")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("UNSPLASH_KEY=", self.file.read_text())

    def test_prepare_never_overwrites_a_saved_key(self):
        self.file.parent.mkdir(parents=True)
        self.file.write_text("UNSPLASH_KEY=clave-de-prueba\n")
        self.run_tool("preparar", "--sin-abrir")
        self.assertIn("UNSPLASH_KEY=clave-de-prueba", self.file.read_text())

    def test_check_reports_the_state_without_showing_the_key(self):
        self.assertIn("no está configurada", self.run_tool("revisar", "--sin-verificar").stdout)
        self.file.parent.mkdir(parents=True)
        self.file.write_text("# comentario\nUNSPLASH_KEY=clave-de-prueba\n")
        r = self.run_tool("revisar", "--sin-verificar")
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


@unittest.skipUnless(shutil.which("rsvg-convert"), "rsvg-convert not installed")
class Icons(unittest.TestCase):
    def test_icon_is_embedded_as_svg_with_png_fallback(self):
        import pptx_iconos
        from pptx import Presentation
        folder = Path(tempfile.mkdtemp())
        (folder / "punto.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" '
                                          'fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="6"/></svg>')
        pptx_iconos.usar_iconos(folder)
        prs = Presentation(); slide = prs.slides.add_slide(prs.slide_layouts[6])
        pic = pptx_iconos.add_icon(slide.shapes, "punto", 100, 100, 48, "0A84FF")
        self.assertEqual(pic.name, "Ícono: punto")
        self.assertIn("svgBlip", pic._element.xml)


class IconsWithoutFolder(unittest.TestCase):
    def test_missing_icon_folder_is_explained(self):
        import pptx_iconos
        pptx_iconos.CARPETA = None
        with self.assertRaises(SystemExit) as ctx:
            pptx_iconos.svg_bytes("punto", "000000")
        self.assertIn("usar_iconos", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
