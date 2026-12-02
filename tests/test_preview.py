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
        with Image.open(self.out / "hoja-07.png") as last:
            self.assertEqual(last.height,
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


def keep_fonts(case):
    """Put the font index back as the test found it, so no later test measures with this test's fonts."""
    families, default = {k: dict(v) for k, v in preview.FAMILIES.items()}, preview.DEFAULT_FACE

    def restore():
        preview.FAMILIES.clear()
        preview.FAMILIES.update(families)
        preview.DEFAULT_FACE = default
        preview._FONTS.clear()
    case.addCleanup(restore)


# A system font whose style names come in many languages (odd task presentacion-consumo, T5a): the macOS copy of
# Verdana, or the Windows one. Its first name record is not the English one.
VERDANA = next((d for d in (Path("/System/Library/Fonts/Supplemental"), Path("C:/Windows/Fonts"))
                if (d / "Verdana.ttf").exists() or (d / "verdana.ttf").exists()), None)


@unittest.skipUnless(VERDANA, "needs the system's Verdana (macOS or Windows)")
class LocalizedFontNames(unittest.TestCase):
    """A font names its styles in many languages; the plugin always reads the English name, so it measures, centres
    and previews with the same file PowerPoint draws (creator, 2026-12-02: «no podés medir con un idioma y luego
    aplicar otro, debería ser parejo, siempre»)."""

    def setUp(self):
        self.fonts = Path(tempfile.mkdtemp(prefix="pn-fontnames-"))
        self.addCleanup(shutil.rmtree, self.fonts, True)
        for f in sorted(VERDANA.iterdir()):
            if f.name.lower().startswith("verdana") and f.suffix.lower() == ".ttf":
                shutil.copy(f, self.fonts / f.name)
        keep_fonts(self)

    def file_of(self, style):
        """The copied file whose English style name is `style` (its PIL name, which reads the English record)."""
        from PIL import ImageFont
        return next(f for f in self.fonts.iterdir() if ImageFont.truetype(str(f), 10).getname()[1] == style)

    def test_the_style_name_is_read_in_english(self):
        self.assertEqual(preview.font_names(self.file_of("Regular")), ("Verdana", "Regular"))
        self.assertEqual(preview.font_names(self.file_of("Bold Italic")), ("Verdana", "Bold Italic"))

    def test_the_regular_and_bold_runs_take_their_own_files(self):
        preview.use_fonts(self.fonts)
        self.assertEqual(Path(preview.font_file("Verdana", False)), self.file_of("Regular"))
        self.assertEqual(Path(preview.font_file("Verdana", True)), self.file_of("Bold"))


def name_only_font(path, records):
    """A file holding only a font's name table: what preview.font_names reads. records: [(platform, encoding,
    language, name id, text)]."""
    import struct
    strings, entries = b"", []
    for plat, enc, lang, nid, text in records:
        raw = text.encode("mac_roman" if plat == 1 else "utf-16-be")
        entries.append(struct.pack(">6H", plat, enc, lang, nid, len(raw), len(strings)))
        strings += raw
    table = struct.pack(">HHH", 0, len(records), 6 + 12 * len(records)) + b"".join(entries) + strings
    head = struct.pack(">IHHHH", 0x00010000, 1, 16, 0, 0) + struct.pack(">4sIII", b"name", 0, 28, len(table))
    Path(path).write_bytes(head + table)
    return Path(path)


class NameRecordOrder(unittest.TestCase):
    """Windows English first, then the Macintosh English record, then any Windows record."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="pn-names-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_the_macintosh_english_record_wins_over_a_windows_record_in_another_language(self):
        f = name_only_font(self.tmp / "a.ttf", [(3, 1, 0x0403, 1, "Muestra"), (3, 1, 0x0403, 2, "Normal"),
                                                (1, 0, 0, 1, "Muestra"), (1, 0, 0, 2, "Regular")])
        self.assertEqual(preview.font_names(f), ("Muestra", "Regular"))

    def test_the_windows_english_record_wins_over_the_macintosh_one(self):
        f = name_only_font(self.tmp / "b.ttf", [(1, 0, 0, 1, "Muestra"), (1, 0, 0, 2, "Book"),
                                                (3, 1, 0x0409, 1, "Muestra"), (3, 1, 0x0409, 2, "Regular")])
        self.assertEqual(preview.font_names(f), ("Muestra", "Regular"))

    def test_without_an_english_record_the_first_windows_one_is_read(self):
        f = name_only_font(self.tmp / "c.ttf", [(3, 1, 0x0403, 1, "Muestra"), (3, 1, 0x0403, 2, "Negreta")])
        self.assertEqual(preview.font_names(f), ("Muestra", "Negreta"))


ARIAL_BLACK = next((f for f in (Path("/System/Library/Fonts/Supplemental/Arial Black.ttf"),
                                Path("C:/Windows/Fonts/ariblk.ttf")) if f.exists()), None)


@unittest.skipUnless(ARIAL_BLACK, "needs the system's Arial Black (macOS or Windows)")
class OneWeightFamilies(unittest.TestCase):
    """A bold run takes the family's Bold, the heavier file a deck embeds as the bold of a lighter weight; a face that
    names a weight as heavy as Bold or heavier («Arial Black») has nothing heavier, and PowerPoint bolds that same file."""

    def setUp(self):
        self.fonts = Path(tempfile.mkdtemp(prefix="pn-oneweight-"))
        self.addCleanup(shutil.rmtree, self.fonts, True)
        keep_fonts(self)
        for f in sorted(ARIAL_BLACK.parent.iterdir()):
            if f.suffix.lower() == ".ttf" and f.stem.lower().replace(" ", "") in (
                    "arial", "arialbold", "arialblack", "arialbd", "ariblk"):
                shutil.copy(f, self.fonts / f.name)
        preview.use_fonts(self.fonts)

    def test_arial_black_keeps_its_file_with_bold_on_and_off(self):
        for bold in (False, True):
            self.assertEqual(Path(preview.font_file("Arial Black", bold)).name, ARIAL_BLACK.name, bold)

    def test_plain_arial_still_takes_its_bold_file_when_bold(self):
        self.assertNotEqual(Path(preview.font_file("Arial", True)).name, ARIAL_BLACK.name)
        self.assertNotEqual(preview.font_file("Arial", True), preview.font_file("Arial", False))


class LighterNamedWeight(unittest.TestCase):
    """Settled in PowerPoint for Mac (odd task presentacion-consumo, L35): in a deck built as nami builds it, a bold run
    in «Lexend SemiBold» is drawn as wide as Lexend Bold (656 vs 658 px; SemiBold without bold 642 px)."""

    def test_a_lighter_named_weight_takes_the_family_bold_in_a_bold_run(self):
        keep_fonts(self)
        preview.FAMILIES.clear()
        preview.FAMILIES["Lexend"] = {"semibold": "Lexend-SemiBold.ttf", "bold": "Lexend-Bold.ttf"}
        self.assertEqual(preview.font_file("Lexend SemiBold", True), "Lexend-Bold.ttf")
        self.assertEqual(preview.font_file("Lexend SemiBold", False), "Lexend-SemiBold.ttf")


TIMES = next((f for f in (Path("/System/Library/Fonts/Supplemental/Times New Roman.ttf"),
                          Path("C:/Windows/Fonts/times.ttf")) if f.exists()), None)


@unittest.skipUnless(TIMES, "needs the system's Times New Roman (macOS or Windows)")
class WordsOfTheName(unittest.TestCase):
    """A word that belongs to a family's name («Roman» in «Times New Roman») is never cut off as a weight."""

    def test_times_new_roman_keeps_its_name_and_its_regular_file(self):
        self.assertEqual(preview.font_names(TIMES), ("Times New Roman", "Regular"))
        keep_fonts(self)
        fonts = Path(tempfile.mkdtemp(prefix="pn-times-"))
        self.addCleanup(shutil.rmtree, fonts, True)
        for f in TIMES.parent.iterdir():
            if f.name.lower().startswith(("times new roman", "times")) and f.suffix.lower() == ".ttf":
                shutil.copy(f, fonts / f.name)
        preview.use_fonts(fonts)
        self.assertEqual(Path(preview.font_file("Times New Roman", False)).name, TIMES.name)


class StyleWithoutRegular(unittest.TestCase):
    def test_an_upright_style_is_preferred_to_an_italic_one(self):
        keep_fonts(self)
        preview.FAMILIES.clear()
        preview.FAMILIES["Muestra"] = {"lightitalic": "a-light-italic.ttf", "medium": "a-medium.ttf"}
        self.assertEqual(preview.font_file("Muestra", False), "a-medium.ttf")

    def test_a_weight_that_exists_only_in_italics_keeps_its_file(self):
        keep_fonts(self)
        preview.FAMILIES.clear()
        preview.FAMILIES["Fraunces 72pt"] = {"lightitalic": "Fraunces-LightItalic.ttf", "regular": "Fraunces-Regular.ttf"}
        self.assertEqual(preview.font_file("Fraunces 72pt Light", False), "Fraunces-LightItalic.ttf")
        self.assertEqual(preview.font_file("Fraunces 72pt", False), "Fraunces-Regular.ttf")


if __name__ == "__main__":
    unittest.main()
