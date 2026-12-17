"""Font collections (.ttc) as the plugin reads them (odd task presentacion-consumo, T5b): many system fonts of macOS
(Avenir Next, Didot, Baskerville, Optima, Helvetica…) and some of Windows keep several faces in one file. The plugin
finds each face by its English name, measures and previews with it, and embeds it in the deck as a standalone font;
it never embeds a font whose licence forbids embedding or would open the deck read-only on another computer.

Run: PROFE_NAKAMA_NO_REPORTS=1 <the plugin's Python> -m unittest tests.test_font_files
"""
import os
os.environ["PROFE_NAKAMA_NO_REPORTS"] = "1"   # no test ever reaches the creator's form
import re
import shutil
import struct
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "plugins" / "profe-nakama" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import font_files  # noqa: E402
import preview  # noqa: E402

SYSTEM = [Path("/System/Library/Fonts"), Path("/System/Library/Fonts/Supplemental"), Path("/Library/Fonts"),
          Path("C:/Windows/Fonts")]
COLLECTIONS = sorted(f for d in SYSTEM if d.is_dir() for f in d.iterdir() if f.suffix.lower() == ".ttc")
OPTIMA = next((f for f in COLLECTIONS if f.name == "Optima.ttc"), None)      # TrueType, but no Windows names
BASKERVILLE = next((f for f in COLLECTIONS if f.name == "Baskerville.ttc"), None)   # meets everything a deck needs


def checksum(data):
    data += b"\0" * (-len(data) % 4)
    return sum(struct.unpack(f">{len(data) // 4}I", data)) & 0xFFFFFFFF


def tables(font):
    num = struct.unpack(">H", font[4:6])[0]
    return {struct.unpack(">4s", font[12 + 16 * i:16 + 16 * i])[0]: struct.unpack(">III", font[16 + 16 * i:28 + 16 * i])
            for i in range(num)}


def keep_fonts(case):
    families, default = {k: dict(v) for k, v in preview.FAMILIES.items()}, preview.DEFAULT_FACE

    def restore():
        preview.FAMILIES.clear()
        preview.FAMILIES.update(families)
        preview.DEFAULT_FACE = default
        preview._FONTS.clear()
    case.addCleanup(restore)


@unittest.skipUnless(COLLECTIONS, "needs the system's font collections (.ttc)")
class Collections(unittest.TestCase):
    def test_every_face_of_every_collection_comes_out_as_a_valid_standalone_font(self):
        """Table checksums and the whole-file checksum are right, and the standalone font draws exactly as the face
        inside its collection."""
        from PIL import ImageFont
        sample = "Diseño ÁÉÍÓÚ ñ ¿Qué? 0123 IoT"
        checked = 0
        for path in COLLECTIONS:
            for index in range(font_files.count(path)):
                font = font_files.face_bytes(font_files.spec(path, index))
                self.assertIn(font[:4], (b"\0\1\0\0", b"OTTO", b"true"), (path, index))
                found = tables(font)
                for tag, (cs, off, ln) in found.items():
                    if tag != b"head":
                        self.assertEqual(checksum(font[off:off + ln]), cs, (path, index, tag))
                self.assertEqual(checksum(font), 0xB1B0AFBA, (path, index))
                inside = ImageFont.truetype(str(path), 40, index=index)
                alone = ImageFont.truetype(__import__("io").BytesIO(font), 40)
                self.assertEqual(alone.getname(), inside.getname(), (path, index))
                try:
                    expected = inside.getlength(sample)
                except OSError:      # a face the image library cannot draw even inside its collection (Courier #2)
                    with self.assertRaises(OSError):
                        alone.getlength(sample)
                    continue
                self.assertEqual(alone.getlength(sample), expected, (path, index))
                checked += 1
        self.assertGreater(checked, 0)

    def test_each_face_is_named_in_english(self):
        names = {font_files.spec(p, i): preview.font_names(p, i) for p in COLLECTIONS for i in range(font_files.count(p))}
        if OPTIMA:
            self.assertIn(("Optima", "Regular"), {names[font_files.spec(OPTIMA, i)] for i in range(font_files.count(OPTIMA))})
            self.assertIn(("Optima", "Bold"), {names[font_files.spec(OPTIMA, i)] for i in range(font_files.count(OPTIMA))})

    def test_a_single_font_file_is_its_own_bytes(self):
        single = next((f for d in SYSTEM if d.is_dir() for f in sorted(d.iterdir()) if f.suffix.lower() == ".ttf"), None)
        if single:
            self.assertEqual(font_files.face_bytes(str(single)), single.read_bytes())
            self.assertEqual(font_files.count(single), 1)


@unittest.skipUnless(BASKERVILLE, "needs macOS Baskerville.ttc")
class CollectionsInADeck(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="pn-ttc-")).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.fonts = self.tmp / "fonts"
        self.fonts.mkdir()
        shutil.copy(BASKERVILLE, self.fonts / BASKERVILLE.name)
        keep_fonts(self)

    def regular_and_bold(self):
        faces = {preview.font_names(self.fonts / BASKERVILLE.name, i)[1]: i for i in range(font_files.count(BASKERVILLE))}
        return f"{BASKERVILLE.name}#{faces['Regular']}", f"{BASKERVILLE.name}#{faces['Bold']}"

    def test_the_faces_of_a_collection_in_the_fonts_folder_are_measured_with_their_own_glyphs(self):
        import pptx_checks as chk
        from PIL import ImageFont
        chk.use_fonts(self.fonts)
        regular, bold = self.regular_and_bold()
        self.assertEqual(preview.font_file("Baskerville", False), str(self.fonts / regular))
        self.assertEqual(preview.font_file("Baskerville", True), str(self.fonts / bold))
        text = "Las fuentes del sistema se miden con su propio archivo"
        index = int(regular.split("#")[1])
        expected = ImageFont.truetype(str(BASKERVILLE), 200, index=index).getlength(text) / 200 * 20 * chk.SAFETY
        self.assertAlmostEqual(chk.text_width_pt(text, 20, "Baskerville", False), expected, places=3)

    def test_a_collection_face_is_embedded_as_a_standalone_font_named_in_english(self):
        import pptx_engine as e
        import presentation_pptx as pp
        e.D.__init__()
        e.use_design(fonts_dir=self.fonts, title_font="Baskerville", title_bold_font="Baskerville", body_font="Baskerville",
                     body_bold_font="Baskerville")
        regular, bold = self.regular_and_bold()

        def cover(sl, c):
            sl.title(c["titulo"])
        out = self.tmp / "deck.pptx"
        pp.build([dict(key="portada", tipo="portada", titulo="Baskerville incrustada")], {"portada": cover}, out,
                 families=[("Baskerville", regular, bold)], fonts_dir=self.fonts, title_font="Baskerville", body_font="Baskerville")
        with zipfile.ZipFile(out) as z:
            pres = z.read("ppt/presentation.xml").decode("utf8")
            self.assertRegex(pres, r'<p:embeddedFont><p:font typeface="Baskerville"/><p:regular r:id="[^"]+"/><p:bold ')
            parts = sorted(n for n in z.namelist() if n.startswith("ppt/fonts/"))
            self.assertEqual(len(parts), 2)
            for part, face in zip(parts, (regular, bold)):
                eot = z.read(part)
                size = struct.unpack("<I", eot[4:8])[0]
                self.assertEqual(eot[-size:], font_files.face_bytes(str(self.fonts / face)))
                names = eot[8:-size].decode("utf-16-le", "ignore")
                self.assertIn("Baskerville", names)
                self.assertNotRegex(names, "Normal|Negreta|Cursiva")


class Licence(unittest.TestCase):
    """The font's own embedding permission (OS/2 fsType): installable (0) or editable (8) embed; restricted (2) never;
    preview and print only (4) would open the deck read-only on a computer without the font, so never either."""

    def test_only_installable_and_editable_fonts_embed(self):
        for fs, ok in ((0, True), (8, True), (2, False), (4, False), (6, False), (12, True), (0x200, False)):
            self.assertEqual(font_files.embeddable(fs), ok, fs)

    def test_efontembed_way_out(self):
        """A font that may not be embedded is refused with its way out; an embeddable one passes."""
        import presentation_pptx as pp
        from PIL import Image
        tmp = Path(tempfile.mkdtemp(prefix="pn-fsType-"))
        self.addCleanup(shutil.rmtree, tmp, True)
        source = next((f for d in SYSTEM if d.is_dir() for f in sorted(d.iterdir())
                       if f.suffix.lower() == ".ttf" and font_files.refusal(f.read_bytes()) is None), None)
        if source is None:
            self.skipTest("no embeddable system font")
        good = tmp / "buena.ttf"
        shutil.copy(source, good)
        data = bytearray(source.read_bytes())
        _, off, _ = tables(bytes(data))[b"OS/2"]
        data[off + 8:off + 10] = struct.pack(">H", 4)
        (tmp / "solo-ver.ttf").write_bytes(bytes(data))
        deck = tmp / "deck.pptx"
        from pptx import Presentation
        Presentation().save(deck)
        with self.assertRaises(SystemExit) as cm:
            pp.embed_fonts(deck, [("Muestra", "solo-ver.ttf", None)], tmp, "Muestra", "Muestra")
        self.assertIn("no permite incrustarla", str(cm.exception))
        pp.embed_fonts(deck, [("Muestra", "buena.ttf", None)], tmp, "Muestra", "Muestra")
        with zipfile.ZipFile(deck) as z:
            self.assertTrue(any(n.startswith("ppt/fonts/") for n in z.namelist()))


def face_named(path, family, style):
    """The spec of the face of a system collection with this English family and style, or None."""
    if not path or not Path(path).exists():
        return None
    return next((font_files.spec(path, i) for i in range(font_files.count(path))
                 if preview.font_names(path, i) == (family, style)), None)


def system(name):
    return next((f for f in COLLECTIONS if f.name == name), None)


class WhatEmbeds(unittest.TestCase):
    """Only a font PowerPoint can embed and show on any computer: TrueType outlines, an OS/2 table whose licence allows
    editable embedding, and the Windows character map and names (macOS-only fonts would be swapped on Windows)."""

    def refused(self, face, words):
        import presentation_pptx as pp
        from pptx import Presentation
        tmp = Path(tempfile.mkdtemp(prefix="pn-embed-"))
        self.addCleanup(shutil.rmtree, tmp, True)
        deck = tmp / "deck.pptx"
        Presentation().save(deck)
        before = deck.read_bytes()
        with self.assertRaises(SystemExit) as cm:
            pp.embed_fonts(deck, [("Muestra", str(face), None)], tmp, "Muestra", "Muestra")
        self.assertIn(words, str(cm.exception))
        self.assertNotIn(str(Path(font_files.split(face)[0]).parent), str(cm.exception))   # the file's name, never a path
        self.assertEqual(deck.read_bytes(), before)

    def test_a_face_without_the_windows_character_map_is_refused(self):
        face = face_named(system("Helvetica.ttc"), "Helvetica", "Regular")
        if not face:
            self.skipTest("needs macOS Helvetica.ttc")
        self.assertFalse(font_files.windows_ready(font_files.face_bytes(face)))
        self.refused(face, "Windows")

    def test_a_face_without_windows_names_is_refused(self):
        face = face_named(system("Optima.ttc"), "Optima", "Regular")
        if not face:
            self.skipTest("needs macOS Optima.ttc")
        self.assertFalse(font_files.windows_ready(font_files.face_bytes(face)))

    def test_a_windows_ready_collection_face_passes(self):
        face = face_named(system("Baskerville.ttc"), "Baskerville", "Regular")
        if not face:
            self.skipTest("needs macOS Baskerville.ttc")
        self.assertTrue(font_files.windows_ready(font_files.face_bytes(face)))

    def test_cff_outlines_are_refused(self):
        cff = next((font_files.spec(p, i) for p in COLLECTIONS for i in range(font_files.count(p))
                    if font_files.outlines(font_files.face_bytes(font_files.spec(p, i))) == "CFF"
                    and font_files.embeddable(font_files.fs_type(font_files.face_bytes(font_files.spec(p, i))))), None)
        if not cff:
            self.skipTest("no CFF collection face here")
        self.refused(cff, "TrueType")

    def test_a_font_without_its_licence_table_is_refused_with_its_way_out(self):
        courier = system("Courier.ttc")
        if not courier:
            self.skipTest("needs macOS Courier.ttc")
        self.assertIsNone(font_files.fs_type(font_files.face_bytes(font_files.spec(courier, 0))))
        self.refused(font_files.spec(courier, 0), "licencia")


class Specs(unittest.TestCase):
    def test_only_ascii_digits_name_a_face(self):
        self.assertEqual(font_files.split("Fuente.ttc#2"), (Path("Fuente.ttc"), 2))
        self.assertEqual(font_files.split("Fuente.ttc#²"), (Path("Fuente.ttc#²"), 0))
        self.assertEqual(font_files.split("Fuente.ttc#٣"), (Path("Fuente.ttc#٣"), 0))

    def test_a_face_out_of_range_says_how_many_the_file_has(self):
        if not OPTIMA:
            self.skipTest("needs macOS Optima.ttc")
        with self.assertRaises(ValueError) as cm:
            font_files.face_bytes(f"{OPTIMA}#99")
        self.assertIn(f"{font_files.count(OPTIMA)} estilos", str(cm.exception))


class Names(unittest.TestCase):
    def test_the_macintosh_english_name_wins_over_a_windows_name_in_another_language(self):
        import presentation_pptx as pp
        sys.path.insert(0, str(ROOT / "tests"))
        from test_preview import name_only_font
        tmp = Path(tempfile.mkdtemp(prefix="pn-names-"))
        self.addCleanup(shutil.rmtree, tmp, True)
        f = name_only_font(tmp / "geeza.ttf", [(3, 1, 0x0401, 1, "گیزا پرو"), (1, 0, 0, 1, "Geeza Pro")])
        self.assertEqual(font_files.names(f.read_bytes())[1], "Geeza Pro")
        table = f.read_bytes()[28:]
        self.assertEqual(pp._name_strings(table)[1], "Geeza Pro")


class Weights(unittest.TestCase):
    def setUp(self):
        sys.path.insert(0, str(ROOT / "tests"))
        from test_preview import keep_fonts as keep
        keep(self)
        preview.FAMILIES.clear()

    def test_heavy_named_weights_keep_their_file_in_a_bold_run(self):
        preview.FAMILIES["Optima"] = {"regular": "r", "bold": "b", "extrablack": "xb"}
        preview.FAMILIES["Helvetica Neue"] = {"regular": "r", "bold": "b", "condensedbold": "cb", "condensedblack": "ck"}
        self.assertEqual(preview.font_file("Optima ExtraBlack", True), "xb")
        self.assertEqual(preview.font_file("Helvetica Neue Condensed Bold", True), "cb")
        self.assertEqual(preview.font_file("Helvetica Neue Condensed Black", True), "ck")
        self.assertEqual(preview.font_file("Helvetica Neue", True), "b")


class HiddenFaces(unittest.TestCase):
    def test_apple_interface_faces_starting_with_a_dot_are_not_indexed(self):
        sys.path.insert(0, str(ROOT / "tests"))
        from test_preview import keep_fonts as keep, name_only_font
        keep(self)
        tmp = Path(tempfile.mkdtemp(prefix="pn-dot-"))
        self.addCleanup(shutil.rmtree, tmp, True)
        if not OPTIMA:
            self.skipTest("needs a real font next to the hidden one")
        shutil.copy(OPTIMA, tmp / OPTIMA.name)
        name_only_font(tmp / "aaa.ttf", [(3, 1, 0x409, 1, ".SF Numeric"), (3, 1, 0x409, 2, "Regular")])
        preview.use_fonts(tmp)
        self.assertFalse(any(f.startswith(".") for f in preview.FAMILIES))
        self.assertEqual(preview.DEFAULT_FACE, "Optima")


SHOWCASE = ROOT / "tests" / "fixtures" / "showcase-fonts"


class EmbeddedFaces(unittest.TestCase):
    """The faces a delivered deck holds, read back as the rescue of a job whose fonts/ folder is gone (group 9 part 3)."""

    def setUp(self):
        import presentation_pptx
        self.font = (SHOWCASE / "AtkinsonHyperlegible-700.ttf").read_bytes()
        self.eot = presentation_pptx.eot_wrap(self.font)

    def test_an_uncompressed_eot_gives_back_the_font_byte_for_byte(self):
        self.assertEqual(font_files.from_eot(self.eot), self.font)

    def test_a_compressed_eot_is_not_read(self):
        flags = struct.unpack("<I", self.eot[12:16])[0] | 0x4
        self.assertIsNone(font_files.from_eot(self.eot[:12] + struct.pack("<I", flags) + self.eot[16:]))

    def test_an_xor_encrypted_eot_is_undone(self):
        size = struct.unpack("<I", self.eot[4:8])[0]
        flags = struct.unpack("<I", self.eot[12:16])[0] | 0x10000000
        body = bytes(b ^ 0x50 for b in self.eot[-size:])
        scrambled = self.eot[:12] + struct.pack("<I", flags) + self.eot[16:-size] + body
        self.assertEqual(font_files.from_eot(scrambled), self.font)

    def test_what_is_not_an_eot_gives_nothing(self):
        for blob in (b"", b"font", self.eot[:60], self.eot[:-5], b"\0" * 200):
            self.assertIsNone(font_files.from_eot(blob), len(blob))


if __name__ == "__main__":
    unittest.main()
