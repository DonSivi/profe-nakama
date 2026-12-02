"""Tests for scripts/preview.py, the slide renderer nami reviews decks with.

Run: PYTHONPATH=<python components> python3 -m unittest discover -s tests
"""
import io
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "plugins" / "profe-nakama" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from lxml import etree  # noqa: E402
from PIL import Image  # noqa: E402
from pptx import Presentation  # noqa: E402
from pptx.opc.constants import RELATIONSHIP_TYPE as RT  # noqa: E402
from pptx.opc.package import Part  # noqa: E402
from pptx.opc.packuri import PackURI  # noqa: E402

import preview  # noqa: E402

FONTS = Path("/System/Library/Fonts/Supplemental")
SVG = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><rect width="24" height="24" fill="#c00000"/></svg>'
A = "http://schemas.openxmlformats.org/drawingml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
ASVG = "http://schemas.microsoft.com/office/drawing/2016/SVG/main"


@unittest.skipUnless(shutil.which("rsvg-convert") and FONTS.exists(), "needs rsvg-convert and the macOS fonts")
class SvgOnlyIcons(unittest.TestCase):
    """PowerPoint for Mac drops the PNG copy of an SVG icon when it saves a deck (Beta 2026-11-03: 48 of the 70 icons
    of the delivered deck), and the renderer crashed on «no relationship with key 'None'»."""

    def test_an_icon_saved_only_as_svg_is_drawn(self):
        prs = Presentation()
        prs.slide_width, prs.slide_height = 1280 * 9525, 720 * 9525
        slide = prs.slides.add_slide(prs.slide_layouts[6])
        png = io.BytesIO()
        Image.new("RGBA", (96, 96), (0, 0, 0, 0)).save(png, "PNG")
        png.seek(0)
        pic = slide.shapes.add_picture(png, 100 * 9525, 100 * 9525, 200 * 9525, 200 * 9525)
        svg_part = Part(PackURI("/ppt/media/image9.svg"), "image/svg+xml", slide.part.package, SVG)
        rid = slide.part.relate_to(svg_part, RT.IMAGE)
        blip = pic._element.find(".//{%s}blip" % A)
        del blip.attrib["{%s}embed" % R]   # what PowerPoint for Mac leaves: the SVG only
        ext = etree.SubElement(etree.SubElement(blip, "{%s}extLst" % A), "{%s}ext" % A,
                               uri="{96DAC541-7B7A-43D3-8B79-37D633B846F1}")
        etree.SubElement(ext, "{%s}svgBlip" % ASVG, nsmap={"asvg": ASVG}).set("{%s}embed" % R, rid)
        tmp = Path(tempfile.mkdtemp())
        prs.save(tmp / "deck.pptx")
        r = subprocess.run([sys.executable, str(SCRIPTS / "preview.py"), str(tmp / "deck.pptx"), str(tmp / "out"),
                            "--fonts", str(FONTS), "--scale", "1"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        im = Image.open(next((tmp / "out").glob("*.png"))).convert("RGB")
        self.assertEqual(im.getpixel((200, 200)), (192, 0, 0))   # the icon's red, in the middle of its box
        shutil.rmtree(tmp, ignore_errors=True)

class ThumbnailSheets(unittest.TestCase):
    """The visual review looks at sheets of four slides, each under its number (odd task presentacion-consumo, S3)."""

    def setUp(self):
        self.out = Path(tempfile.mkdtemp(prefix="pn-sheets-"))
        self.addCleanup(shutil.rmtree, self.out, True)

    def slide(self, colour):
        return Image.new("RGB", (1920, 1080), colour)

    def test_four_slides_a_sheet_named_by_its_slides_and_never_wider_than_1568_px(self):
        rendered = [(n, self.slide((40 * n, 90, 120))) for n in (3, 4, 5, 6, 7)]
        made = preview.sheets(rendered, self.out)
        self.assertEqual([(p.name, numbers) for p, numbers in made],
                         [("hoja-03-06.png", [3, 4, 5, 6]), ("hoja-07.png", [7])])
        first = Image.open(self.out / "hoja-03-06.png")
        self.assertLessEqual(first.width, 1568)
        self.assertEqual(Image.open(self.out / "hoja-07.png").height,
                         round(preview.SHEET_TILE * 9 / 16) + preview.SHEET_LABEL + 2 * preview.SHEET_GAP)
        tile = (preview.SHEET_GAP + preview.SHEET_TILE + preview.SHEET_GAP + 100,
                preview.SHEET_GAP + preview.SHEET_LABEL + 100)
        self.assertEqual(first.getpixel(tile), (160, 90, 120))   # slide 4 sits right of slide 3

    @unittest.skipUnless((FONTS / "Arial.ttf").exists(), "measured with the macOS Arial files")
    def test_the_command_writes_the_sheets_on_request(self):
        import pptx_engine as e
        import pptx_merge as mg
        e.use_design(fonts_dir=FONTS, title_font="Arial", title_bold_font="Arial", body_font="Arial",
                     body_bold_font="Arial")
        slides = [dict(key=f"k{n}", tipo="contenido", titulo=f"Diapositiva {n}", clics=0, auto="todo", ra=1,
                       recursos=[]) for n in range(3)]
        deck = self.out / "deck.pptx"
        mg.build_all(slides, {c["key"]: (lambda sl, c: sl.title(c["titulo"])) for c in slides}, 1, deck)
        run = subprocess.run([sys.executable, str(SCRIPTS / "preview.py"), str(deck), str(self.out / "p"), "--fonts",
                              str(FONTS), "--sheets"], capture_output=True, text=True, timeout=120)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("Hoja: hoja-01-03.png (diapositivas 1, 2, 3)", run.stdout)
        self.assertTrue((self.out / "p" / "diapositiva-02.png").is_file())
        run = subprocess.run([sys.executable, str(SCRIPTS / "preview.py"), str(deck), str(self.out / "q"), "--fonts",
                              str(FONTS)], capture_output=True, text=True, timeout=120)
        self.assertEqual(sorted(p.name for p in (self.out / "q").iterdir()),
                         ["diapositiva-01.png", "diapositiva-02.png", "diapositiva-03.png"])

    def test_slides_that_do_not_follow_each_other_are_all_named(self):
        self.assertEqual(preview.sheet_name([3, 9, 40, 77]), "hoja-03_09_40_77.png")
        self.assertEqual(preview.sheet_name([5, 6, 7, 8]), "hoja-05-08.png")
        self.assertEqual(preview.sheet_name([7]), "hoja-07.png")

    def test_only_the_thumbnail_is_kept_and_it_draws_the_same_sheet(self):
        image = self.slide((10, 120, 200))
        small = preview.thumbnail(image)
        self.assertEqual(small.size, (preview.SHEET_TILE, round(preview.SHEET_TILE * 9 / 16)))
        for folder, shown in (("a", image), ("b", small)):
            (self.out / folder).mkdir()
            preview.sheets([(1, shown)], self.out / folder)
        self.assertEqual(Image.open(self.out / "a" / "hoja-01.png").tobytes(),
                         Image.open(self.out / "b" / "hoja-01.png").tobytes())

    def test_no_slides_no_sheet(self):
        self.assertEqual(preview.sheets([], self.out), [])


if __name__ == "__main__":
    unittest.main()
