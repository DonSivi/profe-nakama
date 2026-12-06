"""The font census for nami (creator, 2026-12-02; odd task presentacion-consumo, T5c): in one call, the system fonts of
this computer a deck can really use, with the traits a designer chooses by. The program decides which system fonts
exist for nami (creator: «la lista de fuentes de sistema las damos nosotros, no la IA … el programa debería mandar»):
only fonts PowerPoint can embed and show on any computer (font_files.refusal) and that write Spanish.

Run: PROFE_NAKAMA_NO_REPORTS=1 <the plugin's Python> -m unittest tests.test_font_census
"""
import os
os.environ["PROFE_NAKAMA_NO_REPORTS"] = "1"   # no test ever reaches the creator's form
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "plugins" / "profe-nakama" / "scripts"
sys.path.insert(0, str(SCRIPTS))

MAC = Path("/System/Library/Fonts")
FILES = {"Baskerville.ttc": MAC / "Supplemental" / "Baskerville.ttc", "Helvetica.ttc": MAC / "Helvetica.ttc",
         "Arial.ttf": MAC / "Supplemental" / "Arial.ttf", "Arial Bold.ttf": MAC / "Supplemental" / "Arial Bold.ttf",
         "Courier New.ttf": MAC / "Supplemental" / "Courier New.ttf", "Futura.ttc": MAC / "Supplemental" / "Futura.ttc",
         "NotoSansAdlam-Regular.ttf": MAC / "Supplemental" / "NotoSansAdlam-Regular.ttf"}


@unittest.skipUnless(all(f.exists() for f in FILES.values()), "measured with macOS system fonts")
class Census(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="pn-census-")).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.system = self.tmp / "Fuentes del sistema"
        self.system.mkdir()
        for name, source in FILES.items():
            shutil.copy(source, self.system / name)

    def census(self):
        import font_census
        return font_census.census([self.system])

    def test_only_fonts_a_deck_can_use_are_listed(self):
        families = {f["family"] for f in self.census()}
        self.assertIn("Baskerville", families)          # a collection that meets everything
        self.assertIn("Arial", families)
        self.assertNotIn("Helvetica", families)         # no Windows character map
        self.assertNotIn("Futura", families)            # licence forbids embedding
        self.assertFalse(any("Adlam" in f for f in families))   # does not write Spanish

    def test_each_family_says_its_kind_weights_and_files(self):
        by = {f["family"]: f for f in self.census()}
        self.assertEqual(by["Baskerville"]["kind"], "con serifa")
        self.assertEqual(by["Arial"]["kind"], "sin serifa")
        self.assertEqual(by["Courier New"]["kind"], "monoespaciada")
        self.assertIn((400, False), by["Arial"]["faces"])
        self.assertIn((700, False), by["Arial"]["faces"])
        self.assertTrue(any(italic for _, italic in by["Baskerville"]["faces"]))
        self.assertNotIn((600, False), by["Baskerville"]["faces"])     # «SemiBold»: no slot a deck can ask for
        self.assertTrue(all(spec.startswith(str(self.system)) for spec in by["Baskerville"]["specs"].values()))

    def test_each_weight_says_the_typeface_name_a_deck_writes(self):
        """PowerPoint names a face by its legacy family and its regular/bold/italic slot: «Arial Black» is not
        «Arial» in bold, so the census gives the name to write for every weight, and --copy the families entries."""
        by = {f["family"]: f for f in self.census()}
        self.assertEqual(sorted(by["Arial"]["typefaces"]), ["Arial"])
        self.assertEqual(set(by["Arial"]["typefaces"]["Arial"]), {"regular", "bold"})
        line = next(line for line in __import__("font_census").report([self.system]) if line.startswith("Arial |"))
        self.assertIn("Arial", line.split(" | ")[4])

    def test_georgia_like_square_cove_serifs_are_serif_not_slab(self):
        import font_census
        georgia = MAC / "Supplemental" / "Georgia.ttf"
        if not georgia.exists():
            self.skipTest("needs macOS Georgia.ttf")
        self.assertEqual(font_census.kind(georgia.read_bytes()), "con serifa")

    def test_a_file_in_two_folders_is_listed_once(self):
        other = self.tmp / "Otra carpeta"
        other.mkdir()
        shutil.copy(FILES["Arial.ttf"], other / "Arial.ttf")
        import font_census
        arial = next(f for f in font_census.census([self.system, other]) if f["family"] == "Arial")
        self.assertEqual([p.name for p in arial["files"]].count("Arial.ttf"), 1)

    def test_generic_office_fonts_are_marked_as_plan_b_only(self):
        """Calibri, Arial, Times New Roman and the like are never plan A (creator, 2026-12-02: «esas que mencionas
        están prohibidas como plan A … esas aparecerán como plan B cuando tenga problemas de descarga»)."""
        import font_census
        by_family = {e["family"]: e for e in self.census()}
        self.assertTrue(by_family["Arial"]["generic"])
        self.assertFalse(by_family["Baskerville"]["generic"])
        lines = font_census.report([self.system])
        self.assertIn("genérica: solo plan B", next(line for line in lines if line.startswith("Arial |")))
        self.assertNotIn("genérica", next(line for line in lines if line.startswith("Baskerville |")))
        self.assertTrue(font_census.generic("Arial Narrow") and font_census.generic("Calibri Light"))
        self.assertFalse(font_census.generic("Arialish") or font_census.generic("Bodoni 72"))
        # the two most common of each further row the creator was shown (2026-12-03), and no others
        for family in ("Verdana", "Georgia", "Cambria", "Garamond", "Courier New", "Palatino", "Palatino Linotype"):
            self.assertTrue(font_census.generic(family), family)
        for family in ("Tahoma", "Segoe UI", "Helvetica", "Candara", "Corbel", "Constantia", "Gill Sans"):
            self.assertFalse(font_census.generic(family), family)

    @unittest.skipUnless((MAC / "Supplemental" / "Comic Sans MS.ttf").exists(), "a macOS Comic Sans file")
    def test_comic_sans_is_never_listed(self):
        """Creator, 2026-12-03: «Comic Sans del todo queda prohibida, esa nunca se usará»: not even as plan B."""
        import font_census
        shutil.copy(MAC / "Supplemental" / "Comic Sans MS.ttf", self.system / "Comic Sans MS.ttf")
        self.assertFalse([e for e in self.census() if e["family"].startswith("Comic Sans")])
        self.assertIsNone(font_census.copy("Comic Sans MS", [self.system], self.tmp))
        self.assertFalse(font_census.generic("Comic Sans MS"))   # banned, never a plan B

    def test_the_report_is_one_line_per_family(self):
        import font_census
        lines = font_census.report([self.system])
        family_lines = [line for line in lines if " | " in line]
        self.assertEqual(len(family_lines), len(self.census()))
        line = next(line for line in family_lines if line.startswith("Arial |"))
        self.assertIn("sin serifa", line)
        self.assertIn("400", line)
        self.assertIn("700", line)

    def test_copy_brings_the_family_files_into_the_fonts_folder_and_nothing_else(self):
        fonts = self.tmp / "fonts"
        fonts.mkdir()
        before = {p.name: p.read_bytes() for p in self.system.iterdir()}
        run = subprocess.run([sys.executable, str(SCRIPTS / "font_census.py"), "--folders", str(self.system),
                              "--copy", "Baskerville", str(fonts)], capture_output=True, text=True, timeout=120)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(sorted(p.name for p in fonts.iterdir()), ["Baskerville.ttc"])
        self.assertIn('("Baskerville", "Baskerville.ttc#', run.stdout)    # the families entry for build(…)
        self.assertEqual({p.name: p.read_bytes() for p in self.system.iterdir()}, before)

    def test_copy_works_straight_from_the_system_folder(self):
        """System files carry flags of their own (macOS): the copy takes the font's bytes, never those flags."""
        fonts = self.tmp / "fonts"
        fonts.mkdir()
        run = subprocess.run([sys.executable, str(SCRIPTS / "font_census.py"), "--folders", str(MAC / "Supplemental"),
                              "--copy", "Georgia", str(fonts)], capture_output=True, text=True, timeout=300)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("Georgia.ttf", sorted(p.name for p in fonts.iterdir()))
        self.assertEqual((fonts / "Georgia.ttf").read_bytes(), (MAC / "Supplemental" / "Georgia.ttf").read_bytes())

    def test_a_family_that_is_not_listed_is_never_copied(self):
        fonts = self.tmp / "fonts"
        fonts.mkdir()
        run = subprocess.run([sys.executable, str(SCRIPTS / "font_census.py"), "--folders", str(self.system),
                              "--copy", "Helvetica", str(fonts)], capture_output=True, text=True, timeout=120)
        self.assertEqual(run.returncode, 2)
        self.assertIn("no está en la lista", run.stdout)
        self.assertEqual(list(fonts.iterdir()), [])


MORE = {"Bodoni 72.ttc": MAC / "Supplemental" / "Bodoni 72.ttc", "Galvji.ttc": MAC / "Supplemental" / "Galvji.ttc",
        "Shree714.ttc": MAC / "Supplemental" / "Shree714.ttc", "EuphemiaCAS.ttc": MAC / "Supplemental" / "EuphemiaCAS.ttc",
        "STIXTwoText.ttf": MAC / "Supplemental" / "STIXTwoText.ttf", "SFNS.ttf": MAC / "SFNS.ttf"}


def keep_fonts(case):
    import preview
    families, default = {k: dict(v) for k, v in preview.FAMILIES.items()}, preview.DEFAULT_FACE

    def restore():
        preview.FAMILIES.clear()
        preview.FAMILIES.update(families)
        preview.DEFAULT_FACE = default
        preview._FONTS.clear()
    case.addCleanup(restore)


@unittest.skipUnless(all(f.exists() for f in list(FILES.values()) + list(MORE.values())), "measured with macOS fonts")
class ReviewFindings(unittest.TestCase):
    """The independent review of the census (odd task presentacion-consumo, L40)."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="pn-census2-")).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.system = self.tmp / "sistema"
        self.system.mkdir()
        for name, source in {**FILES, **MORE}.items():
            shutil.copy(source, self.system / name)

    def census(self):
        import font_census
        return {f["family"]: f for f in font_census.census([self.system])}

    def copy(self, family, fonts):
        return subprocess.run([sys.executable, str(SCRIPTS / "font_census.py"), "--folders", str(self.system), "--copy",
                               family, str(fonts)], capture_output=True, text=True, timeout=120)

    def test_a_regular_named_book_or_an_oblique_keeps_its_slot(self):
        """The slot comes from the font's own regular/bold/italic marks, never from the word of its style name."""
        by = self.census()
        self.assertIn((400, False), by["Bodoni 72"]["faces"])
        self.assertIn("regular", by["Bodoni 72"]["typefaces"]["Bodoni 72"])
        self.assertIn("bolditalic", next(iter(by["Galvji"]["typefaces"].values())))
        self.assertNotIn((600, False), by["Baskerville"]["faces"])     # SemiBold: its slot is taken by the regular
        fonts = self.tmp / "fonts"
        fonts.mkdir()
        run = self.copy("Bodoni 72", fonts)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertRegex(run.stdout, r'\("Bodoni 72", "Bodoni 72\.ttc#\d+", ')

    def test_every_name_the_census_gives_is_measured_with_the_file_it_embeds(self):
        """Measure = draw: each typeface and slot --copy prints resolves through the fonts folder index to that file."""
        import font_census
        import preview
        keep_fonts(self)
        for family, entry in self.census().items():
            fonts = self.tmp / f"fonts-{family}"
            fonts.mkdir()
            specs = font_census.copy(family, [self.system], fonts)
            preview.use_fonts(fonts)
            for typeface, slots in specs.items():
                for slot in ("regular", "bold"):
                    if slot in slots:
                        self.assertEqual(preview.font_file(typeface, slot == "bold"), str(fonts / slots[slot]),
                                         (family, typeface, slot))

    def test_copy_never_keeps_another_file_of_the_same_name(self):
        fonts = self.tmp / "fonts"
        fonts.mkdir()
        shutil.copy(self.system / "Arial.ttf", fonts / "Baskerville.ttc")
        run = self.copy("Baskerville", fonts)
        self.assertEqual(run.returncode, 2)
        self.assertIn("ya tiene otro archivo", run.stdout)
        self.assertEqual((fonts / "Baskerville.ttc").read_bytes(), (self.system / "Arial.ttf").read_bytes())
        (fonts / "Baskerville.ttc").write_bytes((self.system / "Baskerville.ttc").read_bytes())
        self.assertEqual(self.copy("Baskerville", fonts).returncode, 0)     # the same file already there is fine

    def test_fonts_made_for_other_scripts_variable_fonts_and_apple_interface_fonts_are_left_out(self):
        families = set(self.census())
        for name in ("Shree Devanagari 714", "Euphemia UCAS", "STIX Two Text", "System Font"):
            self.assertNotIn(name, families)
        self.assertIn("Baskerville", families)

    def test_a_missing_fonts_folder_is_said(self):
        run = self.copy("Baskerville", self.tmp / "no-existe")
        self.assertEqual(run.returncode, 2)
        self.assertIn("No existe la carpeta de fuentes", run.stdout)

    def test_the_report_says_the_weights_of_each_typeface(self):
        import font_census
        line = next(l for l in font_census.report([self.system]) if l.startswith("Arial |"))
        self.assertIn("Arial (400, 700)", line)          # the folder holds Arial and Arial Bold only

    def test_italics_are_embedded_in_their_own_slots(self):
        import presentation_pptx as pp
        import zipfile
        from pptx import Presentation
        fonts = self.tmp / "fonts"
        fonts.mkdir()
        run = self.copy("Baskerville", fonts)
        self.assertRegex(run.stdout, r'\("Baskerville", "Baskerville\.ttc#\d", "Baskerville\.ttc#\d", '
                                     r'"Baskerville\.ttc#\d", "Baskerville\.ttc#\d"\)')
        import font_census
        slots = font_census.copy("Baskerville", [self.system], fonts)["Baskerville"]
        deck = self.tmp / "deck.pptx"
        Presentation().save(deck)
        pp.embed_fonts(deck, [("Baskerville", slots["regular"], slots["bold"], slots["italic"], slots["bolditalic"])],
                       fonts, "Baskerville", "Baskerville")
        with zipfile.ZipFile(deck) as z:
            pres = z.read("ppt/presentation.xml").decode("utf8")
            self.assertRegex(pres, r'<p:font typeface="Baskerville"/><p:regular [^>]*/><p:bold [^>]*/>'
                                   r'<p:italic [^>]*/><p:boldItalic [^>]*/>')
            self.assertEqual(len([n for n in z.namelist() if n.startswith("ppt/fonts/")]), 4)


class Classes(unittest.TestCase):
    def test_ibm_class_5_is_slab_and_4_is_clarendon(self):
        import font_census
        import struct
        arial = MAC / "Supplemental" / "Arial.ttf"
        if not arial.exists():
            self.skipTest("needs a TrueType font to patch")
        data = bytearray(arial.read_bytes())
        import font_files
        _, off, _ = font_files.directory(bytes(data))[b"OS/2"]
        data[off + 32:off + 42] = bytes(10)                  # no PANOSE: the IBM class decides
        for cls, expected in ((5, "serifa cuadrada"), (4, "con serifa")):
            data[off + 30:off + 32] = struct.pack(">BB", cls, 0)
            self.assertEqual(font_census.kind(bytes(data)), expected, cls)


class Folders(unittest.TestCase):
    def test_the_system_font_folders_of_each_platform(self):
        import font_census
        mac = [str(p) for p in font_census.system_folders("darwin", Path("/Users/x"), {})]
        self.assertIn("/System/Library/Fonts", mac)
        self.assertIn("/Users/x/Library/Fonts", mac)
        win = [str(p).replace("\\", "/") for p in font_census.system_folders(
            "win32", Path("C:/Users/x"), {"WINDIR": "C:/Windows", "LOCALAPPDATA": "C:/Users/x/AppData/Local"})]
        self.assertIn("C:/Windows/Fonts", win)
        self.assertIn("C:/Users/x/AppData/Local/Microsoft/Windows/Fonts", win)


if __name__ == "__main__":
    unittest.main()
