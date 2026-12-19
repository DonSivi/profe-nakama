"""Tests for the images stage on scripts/pptx_merge.py and presentation_pptx.write_pending: the deck goes out with
pending frames, then only the slides still waiting are rebuilt with their photos (plan, stage 4).

Run: PROFE_NAKAMA_NO_REPORTS=1 <the plugin's Python> -m unittest discover -s tests
"""
import json
import re
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "plugins" / "profe-nakama" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from PIL import Image  # noqa: E402

import pptx_engine as e  # noqa: E402
import pptx_merge as mg  # noqa: E402
import presentation_pptx as pp  # noqa: E402

FONTS = Path("/System/Library/Fonts/Supplemental")


def slide_xml(path, title):
    """The XML of the slide whose title is `title`."""
    with zipfile.ZipFile(path) as z:
        part = next(s["part"] for s in mg.user_layout(z) if s["title"] == title)
        return z.read(part).decode("utf8")


@unittest.skipUnless((FONTS / "Arial.ttf").exists(), "measured with the macOS Arial files")
class ImagesStage(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        e.use_design(fonts_dir=FONTS, title_font="Arial", title_bold_font="Arial", body_font="Arial",
                     body_bold_font="Arial", images=self.dir / "imagenes")
        self.seq = [dict(key="plaza", tipo="contenido", titulo="La plaza", pasos=[], ra=1, recursos=["imagen"]),
                    dict(key="texto", tipo="contenido", titulo="Sin foto", pasos=[], ra=1, recursos=[])]
        ends = [dict(key="portada", tipo="portada", titulo="Portada")]
        closing = [dict(key="gracias", tipo="despedida", titulo="Muchas gracias")]
        self.builders = {c["key"]: (lambda sl, c: sl.title(c["titulo"])) for c in ends + self.seq + closing}
        self.builders["plaza"] = lambda sl, c: (sl.title(c["titulo"]), e.photo(sl, sl.sh, "plaza", 600, 150, 500, 400))
        self.teacher = self.dir / "docente.pptx"
        self.deck = mg.build_all(ends + self.seq + closing, self.builders, 1, self.teacher)

    def test_the_handoff_lists_each_pending_frame_with_what_to_look_for_and_its_size(self):
        rows = pp.write_pending(self.deck, self.dir / "pendientes.json", {"plaza": "plaza de un pueblo con árboles"})
        self.assertEqual(rows, [dict(diapositiva=2, clave="plaza", buscar="plaza de un pueblo con árboles", palabras=[],
                                     ancho=500, alto=400)])
        self.assertEqual(json.loads((self.dir / "pendientes.json").read_text()), rows)

    def test_only_the_slides_still_waiting_are_rebuilt_with_their_photo(self):
        self.assertEqual(mg.pending_keys(self.teacher, self.seq), {"plaza"})
        (self.dir / "imagenes").mkdir()
        Image.new("RGB", (2400, 1600), (90, 120, 150)).save(self.dir / "imagenes" / "plaza.jpg")
        out = self.dir / "con-fotos.pptx"
        mg.add(self.teacher, out, self.seq, self.builders, redo=mg.pending_keys(self.teacher, self.seq))
        self.assertIn('name="Imagen: plaza"', slide_xml(out, "La plaza"))
        self.assertNotIn(e.PENDING, slide_xml(out, "La plaza"))
        self.assertEqual(slide_xml(out, "Sin foto"), slide_xml(self.teacher, "Sin foto"))
        self.assertEqual(mg.pending_keys(out, self.seq), set())


    def test_a_rebuilt_slide_whose_media_python_pptx_typed_one_by_one_leaves_no_content_type_behind(self):
        """Group 9 part 4, Unit 3: a vector twin (or any part whose type is not a default) has its own Override; the part
        goes with the slide that was rebuilt and its Override with it."""
        from pptx import Presentation
        from pptx.opc.constants import RELATIONSHIP_TYPE as RT
        from pptx.opc.package import Part
        from pptx.opc.packuri import PackURI
        prs = Presentation(str(self.teacher))
        slide = prs.slides[1]
        twin = Part(PackURI(slide.part.package.next_partname("/ppt/media/image%d.svg")), "image/svg+xml",
                    slide.part.package, b"<svg xmlns='http://www.w3.org/2000/svg'/>")
        slide.part.relate_to(twin, RT.IMAGE)
        with_svg = self.dir / "con-svg.pptx"
        prs.save(str(with_svg))
        with zipfile.ZipFile(with_svg) as z:
            self.assertIn('PartName="/ppt/media/image', z.read("[Content_Types].xml").decode("utf8"))
            self.assertTrue(any(n.endswith(".svg") for n in z.namelist()))
        out = self.dir / "rehecha.pptx"
        mg.add(with_svg, out, self.seq, self.builders, redo={"plaza"})
        with zipfile.ZipFile(out) as z:
            types = z.read("[Content_Types].xml").decode("utf8")
            self.assertFalse(any(n.endswith(".svg") for n in z.namelist()))
            self.assertNotIn(".svg", types)

    HDPHOTO = "http://schemas.microsoft.com/office/2007/relationships/hdphoto"

    def hers(self, ext="png", content_type="image/png", layer=False):
        """The Carried of a picture of hers: its own image in the given format and, with `layer`, an a14:imgLayer pointing
        to an HD Photo (.wdp) part through Microsoft's hdphoto relationship (artistic effects, background removal)."""
        import io
        from lxml import etree
        from pptx import Presentation
        from pptx.opc.constants import RELATIONSHIP_TYPE as RT
        from pptx.opc.package import Part
        from pptx.opc.packuri import PackURI
        from pptx.parts.image import ImagePart
        prs = Presentation()
        slide = prs.slides.add_slide(prs.slide_layouts[6])
        out, png = io.BytesIO(), io.BytesIO()
        Image.new("RGB", (640, 480), (10, 200, 30)).save(out, ext.upper())
        Image.new("RGB", (640, 480), (10, 200, 30)).save(png, "PNG")
        pic = slide.shapes.add_picture(io.BytesIO(png.getvalue()), 0, 0, e.E(400), e.E(300))
        blip = pic._element.find(".//" + e.qn("a:blip"))
        image = ImagePart(PackURI(f"/ppt/media/image9.{ext}"), content_type, slide.part.package, out.getvalue())
        blip.set(e.qn("r:embed"), slide.part.relate_to(image, RT.IMAGE))
        if layer:
            a14 = "http://schemas.microsoft.com/office/drawing/2010/main"
            wdp = Part(PackURI("/ppt/media/hdphoto1.wdp"), "image/vnd.ms-photo", slide.part.package, b"wdp-layer-bytes")
            ext_ = etree.SubElement(etree.SubElement(blip, e.qn("a:extLst")), e.qn("a:ext"),
                                    uri="{BEBA8EAE-BF5A-486C-A8C5-ECC9F3942E4B}")
            etree.SubElement(etree.SubElement(ext_, f"{{{a14}}}imgProps", nsmap={"a14": a14}), f"{{{a14}}}imgLayer",
                             {e.qn("r:embed"): slide.part.relate_to(wdp, self.HDPHOTO)})
        return e.carried_from(slide.part, pic._element, "teacher"), out.getvalue()

    def rebuilt_with(self, carried):
        e.CARRY[("plaza", "plaza")] = carried
        self.addCleanup(e.CARRY.clear)
        out = self.dir / "rehecha-con-suya.pptx"
        mg.add(self.teacher, out, self.seq, self.builders, redo={"plaza"})
        with zipfile.ZipFile(out) as z:
            return {n: z.read(n) for n in z.namelist()}

    def test_the_hd_photo_layer_of_her_picture_enters_the_merged_deck_with_its_relationship(self):
        """Review R3-003 / R4-003, the merge side: the relationship to the HD Photo layer is not an image relationship, and
        the merge takes it in with the rest of the slide's media instead of refusing the slide."""
        carried, _ = self.hers(layer=True)
        package = self.rebuilt_with(carried)
        slide = next(n for n in package if n.startswith("ppt/slides/_rels/") and b"hdphoto" in package[n])
        rels = package[slide].decode("utf8")
        target = re.search(r'Type="' + re.escape(self.HDPHOTO) + r'"[^>]*Target="\.\./media/(imageRA\d+\.wdp)"', rels) or \
            re.search(r'Target="\.\./media/(imageRA\d+\.wdp)"[^>]*Type="' + re.escape(self.HDPHOTO) + '"', rels)
        self.assertIsNotNone(target, rels)
        self.assertEqual(package["ppt/media/" + target.group(1)], b"wdp-layer-bytes")
        self.assertIn(b'ContentType="image/vnd.ms-photo"', package["[Content_Types].xml"])

    def test_a_carried_picture_in_a_format_python_pptx_types_with_an_override_gets_its_content_type_in_the_merge(self):
        """Review R4-004: python-pptx writes an Override (not a Default) for an extension outside its own table, such as
        webp; the merge takes the draft's Override for the media part that enters the deck."""
        carried, blob = self.hers("webp", "image/webp")
        package = self.rebuilt_with(carried)
        media = [n for n in package if n.startswith("ppt/media/imageRA") and n.endswith(".webp")]
        self.assertEqual([package[n] for n in media], [blob])
        types = package["[Content_Types].xml"].decode("utf8")
        self.assertRegex(types, r'<(Default Extension="webp"|Override PartName="/' + re.escape(media[0]) +
                         r'") ContentType="image/webp"')

    def titles(self, path):
        with zipfile.ZipFile(path) as z:
            return [s["title"] for s in mg.user_layout(z)]

    def teacher_deck(self, middle):
        """A delivered deck whose sequence region holds `middle` (keys), as the teacher left it."""
        extra = {"kahoot": dict(key="kahoot", tipo="contenido", titulo="Kahoot", pasos=[], ra=1, recursos=[]),
                 "copia": dict(key="copia", tipo="contenido", titulo="Sin foto", pasos=[], ra=1, recursos=[])}
        specs = {c["key"]: c for c in self.seq} | extra
        deck = [dict(key="portada", tipo="portada", titulo="Portada")] + [specs[k] for k in middle] + \
            [dict(key="gracias", tipo="despedida", titulo="Muchas gracias")]
        builders = {**self.builders, **{k: (lambda sl, c: sl.title(c["titulo"])) for k in extra}}
        path = self.dir / f"docente-{'-'.join(middle)}.pptx"
        mg.build_all(deck, builders, 1, path)
        return path

    def test_a_slide_the_teacher_added_inside_the_themes_stays_where_it_was(self):
        # creator, 2026-11-09: «Lo que haya hecho un docente no debería frenar nada, el sabrá lo que hace».
        teacher = self.teacher_deck(["plaza", "kahoot", "texto"])
        out = self.dir / "con-kahoot.pptx"
        mg.add(teacher, out, self.seq, self.builders, redo={"plaza"})
        self.assertEqual(self.titles(out), ["Portada", "La plaza", "Kahoot", "Sin foto", "Muchas gracias"])

    def test_two_teacher_slides_with_one_title_are_both_kept(self):
        teacher = self.teacher_deck(["plaza", "texto", "copia"])
        out = self.dir / "con-copia.pptx"
        mg.add(teacher, out, self.seq, self.builders)
        self.assertEqual(self.titles(out), ["Portada", "La plaza", "Sin foto", "Sin foto", "Muchas gracias"])

    def test_a_deck_without_any_theme_slide_gets_the_sequence_after_its_opening(self):
        teacher = self.teacher_deck(["kahoot"])
        out = self.dir / "sin-temas.pptx"
        mg.add(teacher, out, self.seq, self.builders)
        self.assertEqual(self.titles(out), ["Portada", "Kahoot", "La plaza", "Sin foto", "Muchas gracias"])

    def test_a_deck_without_a_blank_layout_uses_its_emptiest_layout(self):
        teacher = self.teacher_deck(["plaza"])
        renamed = self.dir / "en-blanco.pptx"
        with zipfile.ZipFile(teacher) as zi, zipfile.ZipFile(renamed, "w", zipfile.ZIP_DEFLATED) as zo:
            for info in zi.infolist():
                data = zi.read(info.filename)
                if info.filename.startswith("ppt/slideLayouts/slideLayout"):
                    data = data.replace(b'name="Blank"', b'name="En blanco"')
                zo.writestr(info, data)
        out = self.dir / "sin-blank.pptx"
        mg.add(renamed, out, self.seq, self.builders)
        self.assertEqual(self.titles(out), ["Portada", "La plaza", "Sin foto", "Muchas gracias"])

    def test_slides_added_later_keep_a_rendered_base_background(self):
        e.use_design(background=("n", "F4F1EA", 0.06), inverted=dict(background="203040", ink="FFFFFF"))
        try:
            teacher = self.dir / "ruido.pptx"
            first = [dict(key="portada", tipo="portada", titulo="Portada")] + self.seq[1:] + \
                [dict(key="ra2", tipo="seccion", titulo="Resultado de aprendizaje 2"),
                 dict(key="gracias", tipo="despedida", titulo="Muchas gracias")]
            mg.build_all(first, {**self.builders, "ra2": lambda sl, c: sl.title(c["titulo"])}, 1, teacher)
            later = [dict(key="nueva", tipo="contenido", titulo="Nueva", pasos=[], ra=2, recursos=["tabla"],
                          fondo="invertido"),
                     dict(key="otra", tipo="contenido", titulo="Otra", pasos=[], ra=2, recursos=["diagrama"])]
            builders = {c["key"]: (lambda sl, c: sl.title(c["titulo"])) for c in later}
            out = self.dir / "ruido-2.pptx"
            mg.add(teacher, out, later, builders)
            from pptx import Presentation
            slides = list(Presentation(out).slides)
            self.assertEqual([s.shapes.title.text if s.shapes.title else e.chk._title(s).text_frame.text
                              for s in slides[2:4]], ["Nueva", "Otra"])
            self.assertEqual(e.chk.preview.bg_color_at(slides[2], 600, 300), (32, 48, 64))
            self.assertIsNotNone(e.chk.preview.bg_image(slides[3]))
        finally:
            e.use_design(background="FFFFFF", inverted=None)


def restamp(path, version):
    """Stamp the deck as made by `version` (an earlier one): the custom property part is rewritten in place."""
    import shutil
    import stamp
    stamp.apply(path, "presentacion")
    tmp = Path(str(path) + ".tmp")
    with zipfile.ZipFile(path) as zi, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zo:
        for info in zi.infolist():
            data = zi.read(info.filename)
            if info.filename == "docProps/custom.xml":
                data = data.replace(f">{stamp.plugin_version()}<".encode(), f">{version}<".encode())
            zo.writestr(info, data)
    shutil.move(tmp, path)


@unittest.skipUnless((FONTS / "Arial.ttf").exists(), "measured with the macOS Arial files")
class EarlierStoryboard(unittest.TestCase):
    """Creator, nota 107.6: «no podemos por ningún motivo penalizar con tiempo y tokens (dinero) al usuario solo por pasar
    de versión». A deck made with an earlier version is changed with its old storyboard as it is: a slide kept byte for
    byte never has to build with today's rules, and a slide redone from the old storyboard builds without the fields
    newer rules added («recursos», «ra»)."""

    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        e.use_design(fonts_dir=FONTS, title_font="Arial", title_bold_font="Arial", body_font="Arial",
                     body_bold_font="Arial", images=self.dir / "imagenes")
        ends = [dict(key="portada", tipo="portada", titulo="Portada")]
        closing = [dict(key="gracias", tipo="despedida", titulo="Muchas gracias")]
        # The deck as the earlier version delivered it.
        made = [dict(key=k, tipo="contenido", titulo=t, pasos=[], ra=1, recursos=[])
                for k, t in (("uno", "Primera idea"), ("dos", "Segunda idea"), ("tres", "Tercera idea"))]
        title = lambda sl, c: sl.title(c["titulo"])
        self.teacher = self.dir / "docente.pptx"
        mg.build_all(ends + made + closing, {c["key"]: title for c in ends + made + closing}, 1, self.teacher)
        restamp(self.teacher, "Alfa")
        # Its storyboard, saved by the earlier version: no «recursos» nor «ra» on its content slides, and no plan
        # («pasos», grupo4 4b): its kept slides are copied as they are; a slide redone gets its plan first.
        self.old = [dict(key=c["key"], tipo="contenido", titulo=c["titulo"]) for c in made]

        def breaks_a_newer_rule(sl, c):
            raise ValueError("resaltado F00: solo colores de la paleta del diseño")
        self.builders = {"uno": breaks_a_newer_rule, "tres": breaks_a_newer_rule,
                         "dos": lambda sl, c: (sl.title(c["titulo"]), e.photo(sl, sl.sh, "dos", 600, 150, 500, 400))}

    def test_redo_rebuilds_only_the_named_slide_and_keeps_the_others_byte_for_byte(self):
        out = self.dir / "ajustada.pptx"
        with self.assertRaises(SystemExit) as ctx:   # creator, 2026-12-06: the redone slide is built with today's plan
            mg.add(self.teacher, out, self.old, self.builders, redo={"dos"})
        self.assertIn("dos: falta «pasos»", str(ctx.exception))
        self.old[1]["pasos"] = []                    # way out esteps: its plan written, one word per listed step
        mg.add(self.teacher, out, self.old, self.builders, redo={"dos"})
        self.assertEqual([s for s in TITLES(out)], ["Portada", "Primera idea", "Segunda idea", "Tercera idea", "Muchas gracias"])
        self.assertNotEqual(slide_xml(out, "Segunda idea"), slide_xml(self.teacher, "Segunda idea"))
        self.assertIn(f'name="{e.PENDING}', slide_xml(out, "Segunda idea"))   # the frame its new builder adds
        for title in ("Portada", "Primera idea", "Tercera idea", "Muchas gracias"):
            self.assertEqual(slide_xml(out, title), slide_xml(self.teacher, title))

    def test_adding_the_next_outcome_never_rebuilds_the_old_slides(self):
        new = dict(key="cuatro", tipo="contenido", titulo="Cuarta idea", pasos=[], ra=2, recursos=[])
        out = self.dir / "siguiente.pptx"
        mg.add(self.teacher, out, self.old + [new], {**self.builders, "cuatro": lambda sl, c: sl.title(c["titulo"])})
        self.assertEqual(TITLES(out), ["Portada", "Primera idea", "Segunda idea", "Tercera idea", "Cuarta idea",
                                       "Muchas gracias"])
        for title in ("Primera idea", "Segunda idea", "Tercera idea"):
            self.assertEqual(slide_xml(out, title), slide_xml(self.teacher, title))

    def test_a_new_slide_still_needs_its_resources(self):
        # Only what the earlier version made is given as good: a slide this version adds keeps today's rules.
        new = dict(key="cuatro", tipo="contenido", titulo="Cuarta idea", pasos=[])
        with self.assertRaises(SystemExit) as ctx:
            mg.add(self.teacher, self.dir / "x.pptx", self.old + [new],
                   {**self.builders, "cuatro": lambda sl, c: sl.title(c["titulo"])})
        self.assertIn("cuatro: falta «recursos»", str(ctx.exception))
        new = dict(key="cuatro", tipo="contenido", titulo="Cuarta idea", ra=2, recursos=[])
        with self.assertRaises(SystemExit) as ctx:
            mg.add(self.teacher, self.dir / "x.pptx", self.old + [new],
                   {**self.builders, "cuatro": lambda sl, c: sl.title(c["titulo"])})
        self.assertIn("cuatro: falta «pasos»", str(ctx.exception))

    def test_a_slide_redone_in_a_deck_of_this_version_still_needs_its_resources(self):
        import stamp
        current = self.dir / "actual.pptx"
        current.write_bytes(self.teacher.read_bytes())
        restamp(current, stamp.plugin_version())
        with self.assertRaises(SystemExit) as ctx:
            mg.add(current, self.dir / "y.pptx", self.old, self.builders, redo={"dos"})
        self.assertIn("dos: falta «pasos»", str(ctx.exception))   # today's rules: the plan is asked first
        old = [dict(c, pasos=[]) for c in self.old]
        with self.assertRaises(SystemExit) as ctx:
            mg.add(current, self.dir / "y.pptx", old, self.builders, redo={"dos"})
        self.assertIn("dos: falta «recursos»", str(ctx.exception))


def TITLES(path):
    with zipfile.ZipFile(path) as z:
        return [s["title"] for s in mg.user_layout(z)]


@unittest.skipUnless((FONTS / "Arial.ttf").exists(), "measured with the macOS Arial files")
class FillFrames(unittest.TestCase):
    """group 9 part 4, Unit 2: the images stage puts each photo into its frame as «Cambiar imagen» does and never
    rebuilds a slide; fill_frames is that swap, at package level, on the draft."""

    def setUp(self):
        import hashlib
        import io
        import re
        from lxml import etree
        self.hashlib, self.io, self.re, self.etree = hashlib, io, re, etree
        self.dir = Path(tempfile.mkdtemp())
        e.use_design(fonts_dir=FONTS, title_font="Arial", title_bold_font="Arial", body_font="Arial",
                     body_bold_font="Arial", images=self.dir / "imagenes")
        self.calls = []

    # -- helpers
    def make(self, slides, name="d.pptx"):
        """A deck of the engine: each slide is a list of (key, x, y, w, h, kwargs) frames, with the default image."""
        deck = e.Deck()
        for n, frames in enumerate(slides, 1):
            sl = e.Sl(deck, {"key": f"s{n}", "tipo": "contenido", "ra": 1, "recursos": ["imagen"]}, n)
            sl.title(f"Diapositiva {n}")
            made = [e.photo(sl, sl.sh, key, x, y, w, h, **kw) for key, x, y, w, h, kw in frames]
            for m in made:
                sl.click(m)
            sl.finalize(auto=1)
        path = self.dir / name
        deck.prs.save(path)
        return path

    def edit(self, path, **changes):
        """Rewrite parts of the package: {part: fn(bytes) -> bytes}."""
        with zipfile.ZipFile(path) as z:
            items = [(i, z.read(i.filename)) for i in z.infolist()]
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
            for info, blob in items:
                z.writestr(info, changes.get(info.filename, lambda b: b)(blob))

    def pictures(self, path, part="ppt/slides/slide1.xml"):
        """[(id, name, rId, sha256 of its image part)] of the pictures of a slide."""
        with zipfile.ZipFile(path) as z:
            root = self.etree.fromstring(z.read(part))
            rels = {r.get("Id"): r.get("Target") for r in self.etree.fromstring(
                z.read(part.replace("slides/", "slides/_rels/") + ".rels"))}
            out = []
            for pic in root.iter("{http://schemas.openxmlformats.org/presentationml/2006/main}pic"):
                cnv = next(pic.iter("{http://schemas.openxmlformats.org/presentationml/2006/main}cNvPr"))
                blip = next(pic.iter("{http://schemas.openxmlformats.org/drawingml/2006/main}blip"))
                rid = blip.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}embed")
                target = "ppt/" + rels[rid].replace("../", "")
                out.append((cnv.get("id"), cnv.get("name"), rid, self.hashlib.sha256(z.read(target)).hexdigest()))
            return out

    def fill(self, path, key, part="ppt/slides/slide1.xml", descr="Una foto", content=False, colour=(30, 90, 150)):
        found = next(p for p in self.pictures(path, part) if p[1] == f"{e.PENDING}{key}")

        def picture(w, h):
            self.calls.append((w, h))
            out = self.io.BytesIO()
            Image.new("RGB", (max(1, int(w * 2)), max(1, int(h * 2))), colour).save(out, "JPEG")
            return out.getvalue()
        return dict(part=part, id=int(found[0]), key=key, sha256=found[3], descr=descr, content=content, picture=picture)

    def parts(self, path):
        with zipfile.ZipFile(path) as z:
            return {n: z.read(n) for n in z.namelist()}

    # -- 13
    def test_only_the_targeted_picture_changes_and_the_rest_of_the_package_stays(self):
        from pptx import Presentation
        import pptx_checks
        path = self.make([[("lago", 100, 160, 400, 200, {}), ("rio", 600, 160, 300, 300, {})]])
        self.edit(path, **{"ppt/slides/slide1.xml": lambda b: b.replace(
            b"<p:sld ", b'<p:sld xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" '
                        b'xmlns:a14="http://schemas.microsoft.com/office/drawing/2010/main" mc:Ignorable="a14" ', 1)})
        before = self.parts(path)
        done, skipped = mg.fill_frames(path, [self.fill(path, "lago", descr="Un lago", content=True)])
        after = self.parts(path)
        self.assertEqual(skipped, [])
        self.assertEqual(len(done), 1)
        part, pid, key, sha, dw, dh, pw, ph = done[0]
        self.assertEqual((part, key, round(dw), round(dh)), ("ppt/slides/slide1.xml", "lago", 400, 200))
        self.assertEqual((pw, ph), (800, 400))
        self.assertEqual(self.calls, [(400.0, 200.0)])
        changed = {n for n in after if n in before and after[n] != before[n]}
        self.assertEqual(changed, {"ppt/slides/slide1.xml", "ppt/slides/_rels/slide1.xml.rels", "[Content_Types].xml"})
        self.assertEqual([n for n in after if n in before], [n for n in before if n in after])        # order kept
        xml = after["ppt/slides/slide1.xml"]
        self.assertTrue(xml.startswith(before["ppt/slides/slide1.xml"].split(b"<p:sld")[0]))   # its own declaration
        self.assertIn(b'mc:Ignorable="a14"', xml)
        self.assertIn(b'xmlns:a14=', xml)
        old, new = self.etree.fromstring(before["ppt/slides/slide1.xml"]), self.etree.fromstring(xml)
        ns = {"p": "http://schemas.openxmlformats.org/presentationml/2006/main",
              "a": "http://schemas.openxmlformats.org/drawingml/2006/main"}
        pic_old, pic_new = (r.xpath(f"//p:pic[p:nvPicPr/p:cNvPr[@id='{pid}']]", namespaces=ns)[0] for r in (old, new))
        cnv = pic_new.xpath("p:nvPicPr/p:cNvPr", namespaces=ns)[0]
        self.assertEqual((cnv.get("name"), cnv.get("descr"), cnv.get("title")), ("Imagen: lago", "Un lago", e.CONTENT_MARK))
        self.assertEqual(pic_new.xpath("p:spPr", namespaces=ns)[0].xpath("string(a:prstGeom/@prst)", namespaces=ns),
                         pic_old.xpath("p:spPr", namespaces=ns)[0].xpath("string(a:prstGeom/@prst)", namespaces=ns))
        for tag in ("a:xfrm", "a:prstGeom"):
            self.assertEqual(self.etree.tostring(pic_new.xpath(f"p:spPr/{tag}", namespaces=ns)[0]),
                             self.etree.tostring(pic_old.xpath(f"p:spPr/{tag}", namespaces=ns)[0]))
        self.assertEqual(pic_new.xpath("count(p:blipFill/a:srcRect)", namespaces=ns), 0)
        self.assertEqual(pic_new.xpath("count(p:blipFill/a:stretch/a:fillRect)", namespaces=ns), 1)
        self.assertEqual(self.etree.tostring(old.xpath("//p:timing", namespaces=ns)[0]),
                         self.etree.tostring(new.xpath("//p:timing", namespaces=ns)[0]))
        layouts = [n for n in before if n.startswith("ppt/slideLayouts")]
        self.assertTrue(layouts and all(after[n] == before[n] for n in layouts))
        old_default = next(n for n in before if n.startswith("ppt/media/") and self.hashlib.sha256(
            before[n]).hexdigest() == next(p[3] for p in self.pictures_of(before) if p[1] == f"{e.PENDING}lago"))
        for name in (n for n in before if n.startswith("ppt/media/") and n != old_default):
            self.assertEqual(after[name], before[name], name)                # every other media part, as it was
        self.assertEqual({n for n in after if n.startswith("ppt/media/")} - {n for n in before}, {
            n for n in after if n.startswith("ppt/media/imageRA")})        # the only new one is the swapped photo
        prs = Presentation(path)
        self.assertEqual(len(prs.slides), 1)
        pptx_checks.package_ok(path)
        rio = next(p for p in self.pictures(path) if p[1] == f"{e.PENDING}rio")
        self.assertEqual(rio[3], next(p for p in self.pictures_of(before) if p[1] == f"{e.PENDING}rio")[3])

    def pictures_of(self, parts):
        """pictures() for a dict of parts (the deck as it was)."""
        tmp = self.dir / "was.pptx"
        with zipfile.ZipFile(tmp, "w") as z:
            for n, b in parts.items():
                z.writestr(n, b)
        return self.pictures(tmp)

    # -- 14
    def test_a_picture_that_is_not_the_frame_the_fill_names_is_never_changed(self):
        path = self.make([[("lago", 100, 160, 400, 200, {})]])
        good = self.fill(path, "lago")
        before = path.read_bytes()
        wrong = [dict(good, sha256="0" * 64), dict(good, key="otro"), dict(good, id=good["id"] + 50),
                 dict(good, part="ppt/slides/slide9.xml")]
        done, skipped = mg.fill_frames(path, wrong)
        self.assertEqual(done, [])
        self.assertEqual([f for f, _ in skipped], wrong)
        self.assertTrue(all(isinstance(reason, str) and reason for _, reason in skipped))
        self.assertEqual(path.read_bytes(), before)      # no fill applied: byte for byte
        self.assertEqual(self.calls, [])

    # -- 15
    def test_a_default_image_another_frame_still_uses_stays(self):
        path = self.make([[("lago", 100, 160, 400, 200, {}), ("rio", 600, 400, 400, 200, {})],
                          [("mar", 100, 160, 400, 200, {})]])
        shared = {p[3] for p in self.pictures(path) if p[1].startswith(e.PENDING)}
        self.assertEqual(len(shared), 1)       # one default image part for the three frames
        before = self.parts(path)
        done, _ = mg.fill_frames(path, [self.fill(path, "lago")])
        after = self.parts(path)
        self.assertEqual(len(done), 1)
        pics = {p[1]: p[3] for p in self.pictures(path)}
        self.assertEqual(pics[f"{e.PENDING}rio"], next(iter(shared)))
        self.assertEqual({p[1]: p[3] for p in self.pictures(path, "ppt/slides/slide2.xml")}[f"{e.PENDING}mar"],
                         next(iter(shared)))
        self.assertEqual(after["ppt/slides/slide2.xml"], before["ppt/slides/slide2.xml"])
        media = [n for n in after if n.startswith("ppt/media/")]
        targets = set()
        for n in after:
            if n.endswith(".rels") and n.startswith("ppt/slides/"):
                targets |= {"ppt/" + t.decode().replace("../", "") for t in self.re.findall(rb'Target="([^"]+)"', after[n])}
        self.assertTrue(all(m in targets for m in media), (media, targets))     # no orphan media part

    def test_the_old_default_image_goes_when_nothing_uses_it_any_more(self):
        path = self.make([[("lago", 100, 160, 400, 200, {})]])
        old = {n for n in self.parts(path) if n.startswith("ppt/media/")}
        mg.fill_frames(path, [self.fill(path, "lago")])
        now = {n for n in self.parts(path) if n.startswith("ppt/media/")}
        self.assertEqual(len(now), 1)
        self.assertTrue(next(iter(now)).lower().endswith(".jpg"))
        self.assertFalse(old & now)                          # the default image is gone
        self.assertTrue(all("imageRA" in n for n in now))

    # -- 16
    def test_content_types_get_a_jpg_default_only_when_there_is_none(self):
        path = self.make([[("lago", 100, 160, 400, 200, {})]])
        with zipfile.ZipFile(path) as z:
            had = z.read("[Content_Types].xml").decode()
        self.edit(path, **{"[Content_Types].xml": lambda b: self.re.sub(
            rb'<Default Extension="jpe?g"[^>]*/>', b"", b)})
        mg.fill_frames(path, [self.fill(path, "lago")])
        types = self.parts(path)["[Content_Types].xml"].decode()
        self.assertEqual(len(self.re.findall(r'Extension="jpg"', types, self.re.I)), 1)
        path = self.make([[("lago", 100, 160, 400, 200, {})]], name="d2.pptx")
        self.edit(path, **{"[Content_Types].xml": lambda b: self.re.sub(
            rb'<Default Extension="jpe?g"[^>]*/>', b'<Default Extension="JPG" ContentType="image/jpeg"/>', b)})
        mg.fill_frames(path, [self.fill(path, "lago")])
        types = self.parts(path)["[Content_Types].xml"].decode()
        self.assertEqual(len(self.re.findall(r'Extension="jpg"', types, self.re.I)), 1)
        self.assertNotIn('Extension="jpg"', types)

    # -- 17
    def test_what_the_teacher_put_on_the_frame_stays_and_a_stale_layer_goes(self):
        path = self.make([[("lago", 100, 160, 400, 200, {})]])
        rels = "ppt/slides/_rels/slide1.xml.rels"
        media = self.re.search(rb'Target="(\.\./media/[^"]+)"', self.parts(path)[rels]).group(1)

        def slide(b):
            b = b.replace(b'<a:blip r:embed="rId2"/>', (
                b'<a:blip r:embed="rId2"><a:grayscl/><a:lum bright="10000"/><a:extLst><a:ext uri="{A}">'
                b'<asvg:svgBlip xmlns:asvg="http://schemas.microsoft.com/office/drawing/2016/SVG/main" r:embed="rId9"/>'
                b'</a:ext><a:ext uri="{B}"><a14:useLocalDpi xmlns:a14="http://schemas.microsoft.com/office/drawing/2010/main" '
                b'val="0"/></a:ext></a:extLst></a:blip>'))
            b = self.re.sub(rb"(<p:pic>.*?)(</p:spPr>)", lambda m: m.group(1) + (
                b'<a:ln w="38100"><a:solidFill><a:srgbClr val="FF0000"/></a:solidFill></a:ln>'
                b'<a:effectLst><a:outerShdw blurRad="50800"><a:srgbClr val="000000"/></a:outerShdw></a:effectLst>')
                + m.group(2), b, count=1, flags=self.re.S)
            return b

        def relsfn(b):
            return b.replace(b"</Relationships>", (
                b'<Relationship Id="rId9" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" '
                b'Target="' + media + b'"/><Relationship Id="rId8" Type="http://schemas.openxmlformats.org/officeDocument/'
                b'2006/relationships/hyperlink" Target="https://example.org" TargetMode="External"/></Relationships>'))
        self.edit(path, **{"ppt/slides/slide1.xml": slide, rels: relsfn})
        with zipfile.ZipFile(path) as z:
            xml = z.read("ppt/slides/slide1.xml").decode()
        self.assertIn('r:embed="rId2"', xml)
        self.edit(path, **{"ppt/slides/slide1.xml": lambda b: self.re.sub(
            rb'(<p:cNvPr [^>]*name="Marco de imagen pendiente: lago"[^>]*?)/>',
            rb'\1><a:hlinkClick r:id="rId8"/></p:cNvPr>', b, count=1)})
        done, skipped = mg.fill_frames(path, [self.fill(path, "lago")])
        self.assertEqual((len(done), skipped), (1, []), skipped)
        after = self.parts(path)
        out = after["ppt/slides/slide1.xml"].decode()
        self.assertNotIn("svgBlip", out)
        self.assertNotIn('r:embed="rId9"', out)
        for kept in ("<a:grayscl", "<a:lum", "useLocalDpi", "<a:ln ", "<a:effectLst", 'r:id="rId8"'):
            self.assertIn(kept, out)
        self.assertIn(b'Id="rId8"', after["ppt/slides/_rels/slide1.xml.rels"])          # the hyperlink stays
        self.assertNotIn(b'Id="rId9"', after["ppt/slides/_rels/slide1.xml.rels"])
        self.assertTrue(all(n.endswith(".jpg") for n in after if n.startswith("ppt/media/")))

    # -- 18
    def test_a_group_without_a_child_extent_is_reported_and_a_flipped_group_is_filled(self):
        for flip, expect_done in ((' chExt0', False), ("flip", True)):
            path = self.make([[("lago", 100, 160, 400, 200, {"name": "Tarjeta"})]], name=f"g{flip.strip()}.pptx")

            def slide(b):
                if flip == "flip":
                    return self.re.sub(rb"(<p:grpSpPr><a:xfrm)", rb'\1 flipH="1"', b, count=1)
                return self.re.sub(rb'<a:chExt cx="\d+" cy="\d+"/>', b'<a:chExt cx="0" cy="0"/>', b, count=1)
            self.edit(path, **{"ppt/slides/slide1.xml": slide})
            before = path.read_bytes()
            done, skipped = mg.fill_frames(path, [self.fill(path, "lago")])
            self.assertEqual(len(done), 1 if expect_done else 0, flip)
            self.assertEqual(len(skipped), 0 if expect_done else 1, flip)
            if not expect_done:
                self.assertEqual(path.read_bytes(), before)

    # -- 19
    def test_a_rotated_frame_is_cropped_to_the_proportions_of_its_extent(self):
        path = self.make([[("lago", 100, 160, 400, 200, {})]])
        self.edit(path, **{"ppt/slides/slide1.xml": lambda b: self.re.sub(
            rb'(<p:pic>.*?<a:xfrm)', rb'\1 rot="5400000"', b, count=1, flags=self.re.S)})
        done, _ = mg.fill_frames(path, [self.fill(path, "lago")])
        self.assertEqual((round(done[0][4]), round(done[0][5])), (400, 200))
        self.assertEqual(self.calls, [(400.0, 200.0)])

    # -- 20
    def test_the_content_mark_goes_only_where_asked_and_never_over_a_title(self):
        path = self.make([[("lago", 100, 160, 400, 200, {}), ("rio", 600, 160, 300, 300, {}),
                           ("mar", 600, 480, 100, 100, {})]])
        self.edit(path, **{"ppt/slides/slide1.xml": lambda b: b.replace(
            f'name="{e.PENDING}rio"'.encode(), f'name="{e.PENDING}rio" title="Su título"'.encode())})
        mg.fill_frames(path, [self.fill(path, "lago", content=True), self.fill(path, "rio", content=True),
                              self.fill(path, "mar", content=False)])
        xml = self.parts(path)["ppt/slides/slide1.xml"].decode()
        titles = {n: t for n, t in self.re.findall(r'name="Imagen: (\w+)"(?: descr="[^"]*")?(?: title="([^"]*)")?', xml)}
        self.assertEqual(titles, {"lago": e.CONTENT_MARK, "rio": "Su título", "mar": ""})

    # -- 21
    def test_a_deck_in_the_material_folder_is_refused_and_a_locked_deck_gets_one_plain_line(self):
        from unittest import mock
        import topic
        path = self.make([[("lago", 100, 160, 400, 200, {})]])
        before = path.read_bytes()
        with mock.patch.object(topic, "material_folder_of", return_value=Path("material")):
            with self.assertRaises(SystemExit) as refused:
                mg.fill_frames(path, [self.fill(path, "lago")])
        self.assertIn("No se escribe directo en la carpeta del material", str(refused.exception))
        self.assertEqual(path.read_bytes(), before)
        with mock.patch("os.replace", side_effect=PermissionError("locked")):
            with self.assertRaises(SystemExit) as locked:
                mg.fill_frames(path, [self.fill(path, "lago")])
        self.assertEqual(str(locked.exception), "No se pudo guardar el borrador de la presentación: está abierto en otro "
                                                "programa. Ciérrelo y vuelva a correr.")
        self.assertEqual(path.read_bytes(), before)
        self.assertFalse(Path(str(path) + ".tmp").exists())


    # -- review of commit 2 (R4-001, R3-001, R3-003)
    def test_any_error_while_writing_leaves_the_deck_as_it_was_with_one_plain_line(self):
        import errno
        from unittest import mock
        path = self.make([[("lago", 100, 160, 400, 200, {})]])
        before = path.read_bytes()
        plain = "No se pudo guardar el borrador de la presentación: "
        for patched in (mock.patch("os.replace", side_effect=OSError(errno.ENOSPC, "No space left on device")),
                        mock.patch.object(zipfile.ZipFile, "writestr", side_effect=OSError(errno.ENOSPC, "No space left"))):
            with patched:
                with self.assertRaises(SystemExit) as stopped:
                    mg.fill_frames(path, [self.fill(path, "lago")])
            self.assertTrue(str(stopped.exception).startswith(plain), str(stopped.exception))
            self.assertNotIn("Traceback", str(stopped.exception))
            self.assertEqual(path.read_bytes(), before)
            self.assertFalse(Path(str(path) + ".tmp").exists())

    def test_a_dropped_media_part_leaves_no_content_type_override_behind(self):
        path = self.make([[("lago", 100, 160, 400, 200, {})]])
        old = next(n for n in self.parts(path) if n.startswith("ppt/media/"))
        self.edit(path, **{"[Content_Types].xml": lambda b: self.re.sub(rb'<Default Extension="jpe?g"[^>]*/>', b"", b).replace(
            b"</Types>", f'<Override PartName="/{old}" ContentType="image/png"/></Types>'.encode())})
        mg.fill_frames(path, [self.fill(path, "lago")])
        after = self.parts(path)
        self.assertNotIn(old, after)
        self.assertNotIn(old.encode(), after["[Content_Types].xml"])
        self.assertRegex(after["[Content_Types].xml"].decode(), r'<Default Extension="jpe?g" ContentType="image/jpeg"')

    def test_a_shared_default_image_named_by_an_absolute_target_stays(self):
        path = self.make([[("lago", 100, 160, 400, 200, {})], [("mar", 100, 160, 400, 200, {})]])
        shared = next(n for n in self.parts(path) if n.startswith("ppt/media/"))
        self.edit(path, **{"ppt/slides/_rels/slide2.xml.rels": lambda b: b.replace(
            f"../media/{shared.split('/')[-1]}".encode(), f"/{shared}".encode())})
        mg.fill_frames(path, [self.fill(path, "lago")])
        self.assertIn(shared, self.parts(path))

    def test_a_malformed_picture_or_a_repeated_id_never_hides_the_frame(self):
        path = self.make([[("lago", 100, 160, 400, 200, {})]])
        fill = self.fill(path, "lago")
        ns = ('xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
              'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
              'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"')
        ahead = (f'<p:pic {ns}><p:blipFill/><p:spPr/></p:pic>'                                       # no nvPicPr at all
                 f'<p:pic {ns}><p:nvPicPr><p:cNvPr id="{fill["id"]}" name="Dibujo de la docente"/><p:cNvPicPr/><p:nvPr/>'
                 '</p:nvPicPr><p:blipFill><a:blip r:embed="rId99"/></p:blipFill><p:spPr/></p:pic>')  # her id repeated
        self.edit(path, **{"ppt/slides/slide1.xml": lambda b: b.replace(b"<p:grpSpPr/>", b"<p:grpSpPr/>" + ahead.encode(), 1)})
        self.assertIn(b"Dibujo de la docente", self.parts(path)["ppt/slides/slide1.xml"])
        done, skipped = mg.fill_frames(path, [fill])
        self.assertEqual((len(done), skipped), (1, []))


    def test_the_temporary_file_goes_whatever_the_error_and_a_foreign_error_is_raised_again(self):
        from unittest import mock
        path = self.make([[("lago", 100, 160, 400, 200, {})]])
        before = path.read_bytes()
        with mock.patch.object(zipfile.ZipFile, "writestr", side_effect=ValueError("boom")):
            with self.assertRaises(ValueError):
                mg.fill_frames(path, [self.fill(path, "lago")])
        self.assertEqual(path.read_bytes(), before)
        self.assertFalse(Path(str(path) + ".tmp").exists())


if __name__ == "__main__":
    unittest.main()
