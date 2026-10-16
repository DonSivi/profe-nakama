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
