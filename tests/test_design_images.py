"""The weight of the design images (group 9 part 2a; odd/tmp/g9-weight/plan-v2.md with its section 13). The design files
of `presentation/` travel inside Nakama.txt, so together they weigh 2 MB at most. The program shrinks the backgrounds the
design uses, by itself and with one fixed rule: JPEG quality 92 first, then 75 (never lower); nothing else is touched.
Only when even 75 does not fit does the build stop (way out deckweight), and the teacher decides.

Weights come from `os.urandom` noise at chosen sizes: its weight is real and predictable. The tests assert steps,
qualities, totals and «untouched byte for byte», never the exact bytes of a new encode (Pillow versions differ).

Run: PROFE_NAKAMA_NO_REPORTS=1 <the plugin's Python> -m unittest tests.test_design_images
"""
import io
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPTS = Path(__file__).resolve().parent.parent / "plugins" / "profe-nakama" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from PIL import Image  # noqa: E402

import design_images  # noqa: E402
import nakama  # noqa: E402
import pptx_engine  # noqa: E402

KB = 1024


def noise(size):
    return Image.frombytes("RGB", size, os.urandom(size[0] * size[1] * 3))


def read_quality(path):
    with Image.open(path) as image:
        return design_images.quality(image)


class Folder(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="pn-design-images-")).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.hidden = self.tmp / "Unidad"
        self.work = self.hidden / "presentation"
        self.work.mkdir(parents=True)

    def make(self, name, image, fmt="PNG", **options):
        path = self.work / name
        path.parent.mkdir(parents=True, exist_ok=True)
        image.save(path, fmt, **options)
        return path

    def total(self):
        return sum(path.stat().st_size for _, path in design_images.design_files(self.hidden))


class Rule(Folder):
    def test_the_box_is_the_engines(self):
        self.assertEqual(design_images.BOX, pptx_engine.BG_PX)
        self.assertEqual(design_images.CAP, 2 * 1024 * 1024)
        self.assertEqual(design_images.STEPS, (92, 75))

    def test_quality_is_read_from_the_file(self):
        for q in (60, 75, 85, 92):
            path = self.make(f"q{q}.jpg", noise((64, 64)), "JPEG", quality=q)
            self.assertEqual(read_quality(path), q)
        self.assertIsNone(read_quality(self.make("a.png", noise((32, 32)))))
        with Image.open(self.work / "q75.jpg") as image:
            image.format = "MPO"   # a phone's multi-picture file: a JPEG inside, but it is never treated as one
            self.assertIsNone(design_images.quality(image))

    def test_the_files_that_count_are_the_ones_nakama_carries(self):
        """«Travels» is nakama.carried: the design files are exactly its entries under presentation/ that are not code or
        text, and a file it drops (drafts/, previews/, a .bak, a symlink) never counts."""
        self.make("fondos/a.png", noise((40, 40)))
        self.make("fondos/b.jpg", noise((40, 40)), "JPEG")
        self.make("drafts/c.png", noise((40, 40)))
        self.make("previews/d.png", noise((40, 40)))
        self.make("fondos/e.png.bak", noise((40, 40)), "PNG")
        (self.work / "diseno.py").write_text("x = 1\n", encoding="utf-8")
        (self.work / "nota.txt").write_text("x", encoding="utf-8")
        (self.work / "link.png").symlink_to(self.work / "fondos" / "a.png")
        (self.hidden / "images").mkdir()
        (self.hidden / "images" / "foto.jpg").write_bytes(b"x")
        expected = {name for name, path in nakama.carried(self.hidden)
                    if name.startswith("presentation/") and path.suffix.lower() not in nakama.TEXT | {".py"}}
        self.assertEqual({f"presentation/{rel}" for rel, _ in design_images.design_files(self.hidden)}, expected)
        self.assertEqual(sorted(rel for rel, _ in design_images.design_files(self.hidden)),
                         ["fondos/a.png", "fondos/b.jpg"])

    def test_what_fits_is_never_touched(self):
        png = self.make("fondos/a.png", noise((300, 300)))
        big = self.make("fondos/b.png", Image.new("RGB", (2500, 1500), "white"))
        before = {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in (png, big)}
        self.assertLess(self.total(), design_images.CAP)
        self.assertIsNone(design_images.fit(self.hidden, {"fondos/a.png", "fondos/b.png"}))
        self.assertEqual({p: (p.read_bytes(), p.stat().st_mtime_ns) for p in (png, big)}, before)
        self.assertEqual(sorted(p.name for p in (self.work / "fondos").iterdir()), ["a.png", "b.png"])

    def test_over_the_limit_all_go_to_the_same_step(self):
        names = ["fondos/a.png", "fondos/b.png", "fondos/c.png"]
        sizes = [(800, 600), (800, 600), (500, 400)]
        for name, size in zip(names, sizes):
            self.make(name, noise(size))
        self.assertGreater(self.total(), design_images.CAP)
        notice = design_images.fit(self.hidden, set(names))
        self.assertLessEqual(self.total(), design_images.CAP)
        self.assertEqual({read_quality(self.work / n) for n in names}, {92})   # the first step that fits
        self.assertEqual(sorted(p.name for p in (self.work / "fondos").iterdir()), ["a.png", "b.png", "c.png"])
        self.assertIn("calidad 92", notice)
        self.assertIn("«fondos/a.png»", notice)

    def test_the_second_step_is_used_only_when_the_first_does_not_fit(self):
        self.make("fondos/a.png", noise((1920, 1080)))
        self.make("fondos/b.png", noise((1000, 700)))
        notice = design_images.fit(self.hidden, {"fondos/a.png", "fondos/b.png"})
        self.assertEqual({read_quality(self.work / "fondos" / n) for n in ("a.png", "b.png")}, {75})
        self.assertLessEqual(self.total(), design_images.CAP)
        self.assertIn("calidad 75", notice)

    def test_an_image_already_at_the_step_is_untouched(self):
        old = self.make("fondos/vieja.jpg", noise((800, 600)), "JPEG", quality=92)
        self.make("fondos/nueva.png", noise((900, 700)))
        old_bytes = old.read_bytes()
        self.assertGreater(self.total(), design_images.CAP)
        design_images.fit(self.hidden, {"fondos/vieja.jpg", "fondos/nueva.png"})
        self.assertEqual(old.read_bytes(), old_bytes)              # step 92: the q92 one is not re-encoded
        self.assertEqual(read_quality(self.work / "fondos" / "nueva.png"), 92)
        # the same files with a third heavy image: the step goes to 75 and the q92 one goes down with the others
        self.make("fondos/otra.png", noise((1920, 1080)))
        design_images.fit(self.hidden, {"fondos/vieja.jpg", "fondos/nueva.png", "fondos/otra.png"})
        self.assertEqual({read_quality(self.work / "fondos" / n) for n in ("vieja.jpg", "nueva.png", "otra.png")},
                         {75})
        self.assertLessEqual(self.total(), design_images.CAP)

    def test_an_image_never_gets_heavier(self):
        flat = self.make("fondos/forma.png", Image.new("1", (1920, 1080), 1))   # a flat shape: its PNG is tiny
        flat_bytes = flat.read_bytes()
        self.make("fondos/a.png", noise((1920, 1080)))
        self.make("fondos/b.png", noise((1000, 700)))
        design_images.fit(self.hidden, {"fondos/forma.png", "fondos/a.png", "fondos/b.png"})
        self.assertEqual(flat.read_bytes(), flat_bytes)   # its JPEG would weigh more: it stays as it is at every step

    def test_never_below_75(self):
        low = self.make("fondos/baja.jpg", noise((500, 400)), "JPEG", quality=60)
        low_bytes = low.read_bytes()
        self.make("fondos/a.png", noise((1920, 1080)))
        self.make("fondos/b.png", noise((1000, 700)))
        design_images.fit(self.hidden, {"fondos/baja.jpg", "fondos/a.png", "fondos/b.png"})
        self.assertEqual(low.read_bytes(), low_bytes)
        for _, path in design_images.design_files(self.hidden):
            self.assertGreaterEqual(read_quality(path), 60)
        self.assertEqual(read_quality(self.work / "fondos" / "a.png"), 75)

    def test_a_larger_image_is_drawn_the_same_and_never_enlarged(self):
        from PIL import ImageFilter
        texture = noise((2500, 1500)).filter(ImageFilter.GaussianBlur(3))   # heavy as a PNG, like a real texture
        big = self.make("fondos/grande.png", texture)
        thin = self.make("fondos/alta.png", noise((600, 1200)))
        self.make("fondos/ruido.png", noise((1920, 1080)))
        pptx_engine.JOB = self.hidden
        self.addCleanup(setattr, pptx_engine, "JOB", None)
        pptx_engine._bg_cache.clear()
        before = pptx_engine.render_background(("i", "fondos/grande.png"))
        design_images.fit(self.hidden, {"fondos/grande.png", "fondos/alta.png", "fondos/ruido.png"})
        with Image.open(big) as image:
            self.assertEqual(image.size, (1920, 1080))
        with Image.open(thin) as image:
            self.assertEqual(image.size, (600, 1080))   # one side was larger: only that side shrinks
        pptx_engine._bg_cache.clear()
        after = pptx_engine.render_background(("i", "fondos/grande.png"))
        import numpy as np
        a = np.asarray(Image.open(io.BytesIO(before)).convert("RGB"), float)
        b = np.asarray(Image.open(io.BytesIO(after)).convert("RGB"), float)
        self.assertLess(np.abs(a - b).mean(), 3)

    def test_the_second_fit_does_nothing(self):
        self.make("fondos/a.png", noise((1920, 1080)))
        self.make("fondos/b.png", noise((1000, 700)))
        used = {"fondos/a.png", "fondos/b.png"}
        self.assertIsNotNone(design_images.fit(self.hidden, used))
        files = {p: (p.read_bytes(), p.stat().st_mtime_ns) for _, p in design_images.design_files(self.hidden)}
        self.assertIsNone(design_images.fit(self.hidden, used))
        self.assertEqual({p: (p.read_bytes(), p.stat().st_mtime_ns)
                          for _, p in design_images.design_files(self.hidden)}, files)

    def test_two_generations_cost_almost_nothing(self):
        """92 and then 75 over two builds weighs about what 75 from the start does (the creator's «casi iguales»)."""
        from PIL import ImageFilter
        texture = noise((1920, 1080)).filter(ImageFilter.GaussianBlur(1.2))
        direct = io.BytesIO()
        texture.save(direct, "JPEG", quality=75, optimize=True)
        path = self.make("fondos/a.png", texture)
        small = self.make("fondos/b.png", noise((300, 300)))
        # the first fit: a lighter set arrives at 92; the second: more images push the step to 75
        design_images.fit(self.hidden, {"fondos/a.png", "fondos/b.png"})
        self.assertEqual(read_quality(path), 92)
        self.make("fondos/c.png", noise((1920, 1080)))
        design_images.fit(self.hidden, {"fondos/a.png", "fondos/b.png", "fondos/c.png"})
        self.assertEqual(read_quality(path), 75)
        self.assertLessEqual(path.stat().st_size, 1.15 * len(direct.getvalue()))
        self.assertTrue(small.is_file())

    def test_the_floor_writes_nothing_and_says_every_file(self):
        a = self.make("fondos/a.png", noise((1920, 1080)))
        b = self.make("fondos/b.png", noise((1920, 1080)))
        font = self.work / "fondos" / "letra.otf"
        font.write_bytes(os.urandom(100 * KB))
        files = {p: p.read_bytes() for p in (a, b, font)}
        with self.assertRaises(SystemExit) as caught:
            design_images.fit(self.hidden, {"fondos/a.png", "fondos/b.png"})
        message = str(caught.exception)
        self.assertEqual({p: p.read_bytes() for p in (a, b, font)}, files)
        self.assertEqual(sorted(p.name for p in self.work.rglob("*") if p.is_file()), ["a.png", "b.png", "letra.otf"])
        self.assertIn("«fondos/a.png»", message)
        self.assertIn("«fondos/b.png»", message)
        self.assertIn("«fondos/letra.otf» 100 KB (no es un fondo del diseño)", message)
        self.assertIn("calidad 75", message)
        self.assertIn("2 MB", message)
        self.assertLess(message.index("«fondos/a.png»"), message.index("«fondos/letra.otf»"))   # heaviest first
        self.assertIn("heavy_backgrounds=True", message)
        self.assertIn("«Los fondos de la presentación pesan más de lo esperado. ¿Qué prefiere?»", message)
        self.assertIn("«Permitir que pesen más» / «Cambiarlos para aliviar el peso»", message)

    def test_a_heavy_background_the_teacher_allows_goes_to_75_and_the_build_goes_on(self):
        a = self.make("fondos/a.png", noise((1920, 1080)))
        b = self.make("fondos/b.png", noise((1920, 1080)))
        notice = design_images.fit(self.hidden, {"fondos/a.png", "fondos/b.png"}, heavy=True)
        self.assertEqual({read_quality(a), read_quality(b)}, {75})
        self.assertGreater(self.total(), design_images.CAP)
        self.assertIn("calidad 75", notice)
        self.assertIn("pesan más de lo esperado", notice)
        self.assertRegex(notice, r"\d,\d MB")
        files = {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in (a, b)}
        self.assertIsNone(design_images.fit(self.hidden, {"fondos/a.png", "fondos/b.png"}, heavy=True))   # never again
        self.assertEqual({p: (p.read_bytes(), p.stat().st_mtime_ns) for p in (a, b)}, files)

    def test_the_teachers_permission_covers_only_the_backgrounds(self):
        self.make("fondos/a.png", noise((1920, 1080)))
        self.make("fondos/b.png", noise((1920, 1080)))
        used = {"fondos/a.png", "fondos/b.png"}
        (self.work / "motivos").mkdir()
        (self.work / "motivos" / "icono.bin").write_bytes(os.urandom(20 * KB))
        self.assertIn("porque usted lo permitió", design_images.fit(self.hidden, used, heavy=True))
        pesada = self.work / "motivos" / "pesada.bin"
        pesada.write_bytes(os.urandom(2 * 1024 * KB + KB))
        before = {p: p.read_bytes() for p in self.work.rglob("*") if p.is_file()}
        with self.assertRaises(SystemExit) as caught:
            design_images.fit(self.hidden, used, heavy=True)
        message = str(caught.exception)
        self.assertIn("«motivos/pesada.bin»", message)
        self.assertIn("(no es un fondo del diseño)", message)
        self.assertIn("el permiso del docente es solo para los fondos", message)
        self.assertNotIn("¿Qué prefiere?", message)
        self.assertEqual({p: p.read_bytes() for p in self.work.rglob("*") if p.is_file()}, before)

    def test_a_write_that_fails_names_its_real_cause(self):
        a = self.make("fondos/a.png", noise((1000, 700)))
        self.make("fondos/b.png", noise((800, 600)))
        a_bytes = a.read_bytes()
        real = os.replace

        def replace(src, dst, *args, **kwargs):
            if Path(dst).name == "a.png":
                raise OSError(28, "No space left on device", str(dst))
            return real(src, dst, *args, **kwargs)

        with mock.patch.object(os, "replace", replace):
            notice = design_images.fit(self.hidden, {"fondos/a.png", "fondos/b.png"})
        self.assertEqual(a.read_bytes(), a_bytes)
        self.assertIn("no se pudo achicar «fondos/a.png» (No space left on device)", notice)
        self.assertNotIn("otro programa", notice)

    def test_a_file_the_design_does_not_use_is_never_rewritten(self):
        alpha = Image.new("RGBA", (400, 400), (255, 0, 0, 0))
        hoja = self.make("motivos/hoja.png", alpha)
        hoja_bytes = hoja.read_bytes()
        self.make("fondos/a.png", noise((1920, 1080)))
        self.make("fondos/b.png", noise((1000, 700)))
        notice = design_images.fit(self.hidden, {"fondos/a.png", "fondos/b.png"})
        self.assertEqual(hoja.read_bytes(), hoja_bytes)
        self.assertIn("No son fondos del diseño: «motivos/hoja.png»", notice)
        # the unused file counts by its weight: a heavy one that no fit can lighten stops the build
        (self.work / "motivos" / "pesada.bin").write_bytes(os.urandom(2 * 1024 * KB))
        with self.assertRaises(SystemExit) as caught:
            design_images.fit(self.hidden, {"fondos/a.png", "fondos/b.png"})
        self.assertIn("(no es un fondo del diseño)", str(caught.exception))

    def test_a_file_open_elsewhere_is_left_and_said(self):
        a = self.make("fondos/a.png", noise((1000, 700)))
        b = self.make("fondos/b.png", noise((800, 600)))
        a_bytes = a.read_bytes()
        real = os.replace

        def replace(src, dst, *args, **kwargs):
            if Path(dst).name == "a.png":
                raise PermissionError(13, "in use", str(dst))
            return real(src, dst, *args, **kwargs)

        with mock.patch.object(os, "replace", replace):
            notice = design_images.fit(self.hidden, {"fondos/a.png", "fondos/b.png"})
        self.assertEqual(a.read_bytes(), a_bytes)
        self.assertEqual(read_quality(b), 92)
        self.assertEqual([p.name for p in self.work.rglob("*.tmp")], [])
        self.assertIn("no se pudo achicar «fondos/a.png»", notice)
        self.assertIn("sigue pesando más de 2 MB hasta la próxima armada", notice)

    def test_a_background_that_does_not_travel_or_cannot_be_opened_is_refused(self):
        self.make("drafts/papel.png", noise((20, 20)))
        self.make("previews/x.png", noise((20, 20)))
        (self.hidden / "images").mkdir()
        (self.hidden / "images" / "x.jpg").write_bytes(b"x")
        (self.work / "cortada.jpg").write_bytes(b"\xff\xd8\xff\xe0 not really a picture")
        self.make("fondos/ok.png", noise((20, 20)))
        for name, why in (("drafts/papel.png", "no viaja"), ("previews/x.png", "no viaja"),
                          ("../images/x.jpg", "no viaja"), ("cortada.jpg", "no se puede abrir")):
            with self.assertRaises(SystemExit, msg=name) as caught:
                design_images.fit(self.hidden, {"fondos/ok.png", name})
            self.assertIn(f"«{name}»", str(caught.exception))
            self.assertIn(why, str(caught.exception))
            self.assertNotIn("Traceback", str(caught.exception))
        self.assertIsNone(design_images.fit(self.hidden, {"fondos/ok.png"}))

    def test_a_large_background_already_below_75_is_never_rewritten(self):
        low = self.make("fondos/grande.jpg", noise((3000, 2000)), "JPEG", quality=60)
        low_bytes = low.read_bytes()
        self.make("fondos/a.png", noise((1920, 1080)))
        design_images.fit(self.hidden, {"fondos/grande.jpg", "fondos/a.png"}, heavy=True)
        self.assertEqual(low.read_bytes(), low_bytes)
        self.assertEqual(read_quality(self.work / "fondos" / "a.png"), 75)

    def test_a_background_that_is_a_link_is_refused_because_it_does_not_travel(self):
        self.make("fondos/ok.png", noise((20, 20)))
        try:
            (self.work / "fondos" / "link.png").symlink_to(self.work / "fondos" / "ok.png")
        except (OSError, NotImplementedError):
            self.skipTest("this system cannot make links")
        self.assertNotIn("fondos/link.png", [rel for rel, _ in design_images.design_files(self.hidden)])
        with self.assertRaises(SystemExit) as caught:
            design_images.fit(self.hidden, {"fondos/link.png"})
        self.assertIn("«fondos/link.png»", str(caught.exception))
        self.assertIn("no viaja", str(caught.exception))

    def test_a_missing_background_is_left_to_the_build(self):
        self.make("fondos/ok.png", noise((20, 20)))
        self.assertIsNone(design_images.fit(self.hidden, {"fondos/ok.png", "fondos/falta.png"}))   # deckfile's case


class Names(unittest.TestCase):
    def test_image_names_walks_every_background(self):
        design = pptx_engine.Design()
        design.background = ("n", ("d", ("i", "a.png"), [(1, 2, 3, "FFFFFF", 0.5)], 4), 0.1)
        design.backgrounds = {"portada": ("i", "b.png"), "contenido": [("i", "c.png"), "FFFFFF", ("f", ("i", "d.png"), [])],
                              "seccion": ("l", 0, [(0, "FFFFFF"), (100, "000000")])}
        design.inverted = {"background": ("i", "e.png"), "backgrounds": {"despedida": ("r", [(0, "FFFFFF")])}}
        with mock.patch.object(pptx_engine, "D", design):
            self.assertEqual(sorted(pptx_engine.image_names()), ["a.png", "b.png", "c.png", "d.png", "e.png"])
        with mock.patch.object(pptx_engine, "D", pptx_engine.Design()):
            self.assertEqual(pptx_engine.image_names(), [])


if __name__ == "__main__":
    unittest.main()
