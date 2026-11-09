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


if __name__ == "__main__":
    unittest.main()
