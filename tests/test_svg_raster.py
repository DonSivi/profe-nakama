"""Tests for scripts/svg_raster.py: the plugin draws icon SVGs itself (no rsvg-convert), so icons work inside the
launcher's cage and on every computer.

Expected bounds were taken once from rsvg-convert at 960 px and written here (units of the 24-unit grid).

Run: PROFE_NAKAMA_NO_REPORTS=1 <the plugin's Python> -m unittest discover -s tests -p 'test_svg_raster.py'
"""
import os
os.environ["PROFE_NAKAMA_NO_REPORTS"] = "1"   # no test ever reaches the creator's form
import io
import shutil
import subprocess
import sys
import unittest
import unittest.mock
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "plugins" / "profe-nakama" / "scripts"))

import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

import svg_raster  # noqa: E402

LUCIDE = ROOT / "tests" / "fixtures" / "showcase-icons" / "lucide"
NS = 'xmlns="http://www.w3.org/2000/svg"'
SMALL = {
    # a Material Symbols-style filled path in a viewBox that starts at y = -960
    "material": (f'<svg {NS} viewBox="0 -960 960 960" width="48" height="48"><path d="M480-80q-83 0-156-31.5T197-197q-54-54-85.500-127T80-480q0-83 31.500-156T197-763q54-54 127-85.500T480-880q83 0 156 31.500T763-763q54 54 85.500 127T880-480q0 83-31.500 156T763-197q-54 54-127 85.500T480-80Zm0-80q134 0 227-93t93-227q0-134-93-227t-227-93q-134 0-227 93t-93 227q0 134 93 227t227 93Z"/></svg>',
                 (2.0, 2.0, 22.0, 22.0)),
    # a Phosphor duotone: a faint layer under the glyph
    "duotone": (f'<svg {NS} viewBox="0 0 256 256" fill="currentColor"><path d="M216,128a88,88,0,1,1-88-88A88,88,0,0,1,216,128Z" opacity="0.2"/><path d="M128,24A104,104,0,1,0,232,128,104.11,104.11,0,0,0,128,24Zm0,192a88,88,0,1,1,88-88A88.1,88.1,0,0,1,128,216Z"/></svg>',
                (2.25, 2.25, 21.75, 21.75)),
    "ring": (f'<svg {NS} viewBox="0 0 24 24"><path fill-rule="evenodd" d="M3 3h18v18H3z M7 7v10h10V7z"/></svg>',
             (3.0, 3.0, 21.0, 21.0)),
    # the two flags of an arc written without separators
    "arc flags": (f'<svg {NS} viewBox="0 0 24 24" fill="none" stroke="#000" stroke-width="2" stroke-linecap="round"><path d="M4 12a8 8 0 018-8a8 8 0 011 15.9"/></svg>',
                  (3.0, 3.0, 20.775, 20.9)),
    "group transform": (f'<svg {NS} viewBox="0 0 24 24" fill="none" stroke="#000" stroke-width="1.5"><g transform="translate(4 6) scale(0.5) rotate(10 12 12)" style="stroke-linejoin:round"><rect x="2" y="2" width="20" height="14" rx="3"/><line x1="4" y1="20" x2="20" y2="20"/></g></svg>',
                        (4.575, 6.05, 15.95, 17.0)),
}
FIXTURES = {"book-open": (1.0, 2.0, 23.0, 22.0), "coins": (1.0, 1.0, 23.0, 23.0), "droplets": (2.0, 2.0, 22.0, 23.05),
            "flame": (4.0, 2.0, 20.0, 23.0), "globe": (1.0, 1.0, 23.0, 23.0), "languages": (1.0, 1.0, 23.0, 23.0),
            "mountain-snow": (1.0, 2.0, 23.0, 22.0), "mountain": (1.0, 2.0, 23.0, 22.0),
            "thermometer": (7.0, 1.0, 17.0, 23.025), "wind": (1.0, 3.0, 23.0, 21.0), "zap": (3.0, 1.0, 21.0, 23.0)}


def bounds(png, px):
    """Ink bounds in the 24-unit grid, the way pptx_icons.visible_bounds reads them (alpha above 8 %)."""
    alpha = Image.open(io.BytesIO(png)).split()[3].point(lambda v: 255 if v > 20 else 0)
    return tuple(v * 24.0 / px for v in alpha.getbbox())


def png_of(svg, px, **kw):
    return svg_raster.render(svg, px, **kw)


class Positions(unittest.TestCase):
    def assertBounds(self, got, want, label):
        for g, w in zip(got, want):
            self.assertAlmostEqual(g, w, delta=0.05, msg=f"{label}: {got} != {want}")

    def test_every_lucide_fixture_lands_where_rsvg_convert_puts_it(self):
        self.assertEqual(sorted(FIXTURES), sorted(p.stem for p in LUCIDE.glob("*.svg")))
        for name, want in FIXTURES.items():
            self.assertBounds(bounds(png_of((LUCIDE / f"{name}.svg").read_bytes(), 960, supersample=1), 960), want, name)

    def test_the_small_icons_of_every_kind_land_where_rsvg_convert_puts_them(self):
        for label, (svg, want) in SMALL.items():
            self.assertBounds(bounds(png_of(svg, 960, supersample=1), 960), want, label)

    def test_with_the_sampling_the_decks_use_every_lucide_fixture_lands_where_rsvg_convert_puts_it(self):
        for name, want in FIXTURES.items():
            self.assertBounds(bounds(png_of((LUCIDE / f"{name}.svg").read_bytes(), 960), 960), want, name)

    def test_an_element_it_cannot_draw_is_left_out_and_counted(self):
        svg = f'<svg {NS} viewBox="0 0 24 24"><path d="M2 2L20 20" stroke="#000" stroke-width="2"/><circle cx="12" cy="12" r="5"/></svg>'
        skipped = []
        with unittest.mock.patch.object(svg_raster, "_stroke_polys", side_effect=RuntimeError("cannot")):
            im = Image.open(io.BytesIO(svg_raster.render(svg, 96, skipped=skipped)))
        self.assertEqual(len(skipped), 1)
        self.assertIsNotNone(im.split()[3].getbbox())                       # the circle is still drawn

    def test_the_picture_is_square_and_has_the_asked_size(self):
        im = Image.open(io.BytesIO(png_of(SMALL["ring"][0], 96)))
        self.assertEqual((im.size, im.mode), ((96, 96), "RGBA"))

    def test_a_viewbox_that_is_not_square_is_centred_like_rsvg_convert(self):
        svg = f'<svg {NS} viewBox="0 0 48 24"><rect width="48" height="24" fill="#c00000"/></svg>'
        im = Image.open(io.BytesIO(png_of(svg, 96))).convert("RGBA")
        self.assertEqual(im.getpixel((48, 48)), (192, 0, 0, 255))
        self.assertEqual(im.getpixel((48, 10))[3], 0)    # above the fitted picture: empty
        self.assertEqual(im.getpixel((48, 86))[3], 0)


class Painting(unittest.TestCase):
    def pixel(self, svg, at, px=96):
        return Image.open(io.BytesIO(png_of(svg, px))).convert("RGBA").getpixel(at)

    def test_an_even_odd_ring_leaves_its_hole_empty_and_non_zero_fills_it(self):
        ring = SMALL["ring"][0]
        self.assertEqual(self.pixel(ring, (48, 48))[3], 0)
        self.assertEqual(self.pixel(ring, (20, 48)), (0, 0, 0, 255))
        filled = ring.replace('fill-rule="evenodd" ', "").replace("v10h10V7z", "h10v10H7z")
        self.assertEqual(self.pixel(filled, (48, 48)), (0, 0, 0, 255))

    def test_the_faint_layer_of_a_duotone_is_drawn_under_the_glyph(self):
        svg = SMALL["duotone"][0].replace("currentColor", "#0A84FF")
        r, g, b, a = self.pixel(svg, (48, 48))
        self.assertEqual((r, g, b), (10, 132, 255))
        self.assertAlmostEqual(a, 51, delta=2)    # opacity 0.2

    def test_the_colour_the_style_attribute_and_the_group_give_are_inherited(self):
        svg = f'<svg {NS} viewBox="0 0 24 24"><g style="fill:#00ff00;opacity:0.5"><rect width="24" height="24"/></g></svg>'
        r, g, b, a = self.pixel(svg, (48, 48))
        self.assertEqual((r, g, b), (0, 255, 0))
        self.assertAlmostEqual(a, 128, delta=1)

    def test_a_transform_moves_scales_and_rotates_what_it_wraps(self):
        svg = f'<svg {NS} viewBox="0 0 24 24"><rect width="12" height="12" fill="#ff0000" transform="translate(12 12)"/></svg>'
        self.assertEqual(self.pixel(svg, (72, 72)), (255, 0, 0, 255))
        self.assertEqual(self.pixel(svg, (24, 24))[3], 0)
        spun = f'<svg {NS} viewBox="0 0 24 24"><rect width="12" height="12" fill="#ff0000" transform="rotate(90 12 12)"/></svg>'
        self.assertEqual(self.pixel(spun, (72, 24)), (255, 0, 0, 255))    # the square turned about the centre

    def test_the_same_input_twice_gives_the_same_bytes(self):
        for svg, _ in SMALL.values():
            self.assertEqual(png_of(svg, 96), png_of(svg, 96))


class WhatItCannotDraw(unittest.TestCase):
    """An unsupported element or command is skipped, never an exception (preview draws decks saved by PowerPoint)."""

    def test_unknown_things_are_skipped_and_the_rest_is_drawn(self):
        svg = (f'<svg {NS} viewBox="0 0 24 24"><style>.a{{fill:red}}</style><defs><linearGradient id="g"/></defs>'
               '<foreignObject/><blink x="1"/><path d="M 1 1 L 5 Q"/><path d="Z Z X 9 9"/>'
               '<rect width="24" height="24" fill="url(#g)"/><circle cx="12" cy="12" r="6" fill="#0000ff" class="a"/></svg>')
        im = Image.open(io.BytesIO(png_of(svg, 96))).convert("RGBA")
        self.assertEqual(im.getpixel((48, 48)), (0, 0, 255, 255))
        self.assertEqual(im.getpixel((3, 3))[3], 0)    # the gradient fill draws nothing

    def test_a_svg_that_cannot_be_read_gives_a_blank_picture(self):
        for broken in (b"", b"not xml", b"<svg", b'<?xml version="1.0"?><!DOCTYPE s [<!ENTITY x SYSTEM "file:///etc/passwd">]><svg xmlns="http://www.w3.org/2000/svg">&x;</svg>'):
            im = Image.open(io.BytesIO(png_of(broken, 48)))
            self.assertEqual((im.size, im.getbbox() if im.mode == "L" else im.split()[3].getbbox()), ((48, 48), None))

    def test_no_program_is_started_to_draw(self):
        with unittest.mock.patch.object(subprocess, "Popen", side_effect=AssertionError("a program was started")):
            png_of(SMALL["ring"][0], 48)


@unittest.skipUnless(shutil.which("rsvg-convert"), "development machine only: needs rsvg-convert to compare against")
class AgainstRsvgConvert(unittest.TestCase):
    def rsvg(self, svg, px):
        return subprocess.run(["rsvg-convert", "-w", str(px), "-h", str(px), "-f", "png"], input=svg, capture_output=True,
                              check=True).stdout

    def test_the_mask_overlaps_and_the_bounds_agree(self):
        cases = [((LUCIDE / f"{n}.svg").read_bytes()) for n in FIXTURES] + [s.encode() for s, _ in SMALL.values()]
        for svg in cases:
            a = np.asarray(Image.open(io.BytesIO(png_of(svg, 96))).split()[3]) > 127
            b = np.asarray(Image.open(io.BytesIO(self.rsvg(svg, 96))).split()[3]) > 127
            self.assertGreaterEqual((a & b).sum() / (a | b).sum(), 0.95)
            for g, w in zip(bounds(png_of(svg, 960, supersample=1), 960), bounds(self.rsvg(svg, 960), 960)):
                self.assertAlmostEqual(g, w, delta=0.05)


if __name__ == "__main__":
    unittest.main()
