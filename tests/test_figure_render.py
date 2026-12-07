"""Tests for scripts/figure_render.py: a figure built with PowerPoint shapes, redrawn black on white for an exam.

creator, 2026-11-24: «puede ser una figura también, creada con formas, o un modelo entidad relacion, o UML… Eso puede
ser que lo cree el plugin pero tambien puede haber sido creado por el usuario»; «no tiene que armarse exactamente igual,
lo que si debe respetar es la representación de como se hizo en donde se impartió»; «el tipo de letra es un dato
menor, mientras sea legible… Ojalá arial para todo… Lo que si debe validar es que los textos entren completos en cada
caja».

The decks are synthetic, built here: an ER model, a UML class diagram, a flowchart, a teacher-style figure, one with
what cannot be redrawn, and one made by the plugin's own deck engine.

Run: PROFE_NAKAMA_NO_REPORTS=1 <the plugin's Python> -m unittest discover -s tests
"""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "plugins" / "profe-nakama" / "scripts"))

from lxml import etree  # noqa: E402
from PIL import Image  # noqa: E402
from pptx import Presentation  # noqa: E402
from pptx.dml.color import RGBColor  # noqa: E402
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE  # noqa: E402
from pptx.util import Inches, Pt  # noqa: E402

import figure_render as fr  # noqa: E402

A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"


# ---------------------------------------------------------------- synthetic decks
def new_deck():
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    return prs


def blank(prs):
    return prs.slides.add_slide(prs.slide_layouts[6])


def box(sl, kind, x, y, w, h, text, size=14, bold=False, color=None):
    s = sl.shapes.add_shape(kind, Inches(x), Inches(y), Inches(w), Inches(h))
    s.text_frame.text = text
    s.text_frame.word_wrap = True
    for p in s.text_frame.paragraphs:
        for r in p.runs:
            r.font.size, r.font.bold = Pt(size), bold
    if color:
        s.fill.solid()
        s.fill.fore_color.rgb = RGBColor.from_string(color)
    return s


def label(sl, x, y, text, size=14, w=0.6):
    tb = sl.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(0.4))
    tb.text_frame.text = text
    tb.text_frame.paragraphs[0].runs[0].font.size = Pt(size)
    return tb


def ends(conn, head=None, tail=None, dash=None):
    conn.line.color.rgb = RGBColor(0x1F, 0x4E, 0x79)
    conn.line.width = 12700
    ln = conn._element.spPr.find(f"{A}ln")
    if dash:
        etree.SubElement(ln, f"{A}prstDash").set("val", dash)
    for k, v in (("headEnd", head), ("tailEnd", tail)):
        if v:
            etree.SubElement(ln, f"{A}{k}").set("type", v)


def connect(sl, a, ai, b, bi, kind=MSO_CONNECTOR.STRAIGHT, **kw):
    c = sl.shapes.add_connector(kind, 0, 0, 1, 1)
    c.begin_connect(a, ai)
    c.end_connect(b, bi)
    ends(c, **kw)
    return c


def picture_file(folder):
    path = Path(folder) / "adorno.png"
    Image.new("RGB", (200, 120), (200, 120, 40)).save(path)
    return path


def er_deck(folder):
    """An ER model with a title above it, a decorative picture in a corner and the cardinalities in text boxes."""
    prs = new_deck()
    sl = blank(prs)
    t = sl.shapes.add_textbox(Inches(0.5), Inches(0.1), Inches(12), Inches(0.7))
    t.text_frame.text = "Modelo entidad-relación"
    sl.shapes.add_picture(str(picture_file(folder)), Inches(11.6), Inches(6.2), width=Inches(1.4))
    e1 = box(sl, MSO_SHAPE.RECTANGLE, 1, 3, 2.2, 1, "CLIENTE", 16, True)
    r1 = box(sl, MSO_SHAPE.DIAMOND, 4.6, 2.85, 2.4, 1.3, "realiza", 14)
    e2 = box(sl, MSO_SHAPE.RECTANGLE, 8.4, 3, 2.2, 1, "PEDIDO", 16, True)
    connect(sl, e1, 3, r1, 1)
    connect(sl, r1, 3, e2, 1)
    label(sl, 3.3, 3.0, "1")
    label(sl, 7.9, 3.0, "N")
    for a, x, y in [("id_cliente", 0.3, 1.3), ("nombre", 2.4, 1.3), ("teléfono", 1.3, 5.2)]:
        o = box(sl, MSO_SHAPE.OVAL, x, y, 1.6, 0.8, a, 12)
        connect(sl, e1, 0 if y < 3 else 2, o, 2 if y < 3 else 0)
    for a, x, y in [("id_pedido", 7.7, 1.3), ("fecha", 9.8, 1.3), ("total", 8.8, 5.2)]:
        o = box(sl, MSO_SHAPE.OVAL, x, y, 1.6, 0.8, a, 12)
        connect(sl, e2, 0 if y < 3 else 2, o, 2 if y < 3 else 0)
    path = Path(folder) / "er.pptx"
    prs.save(path)
    return path


def uml_deck(folder):
    """A UML class diagram: each class is a group of three compartments; elbow connectors with hollow heads."""
    prs = new_deck()
    sl = blank(prs)

    def cls(x, y, name, attrs, ops):
        n = box(sl, MSO_SHAPE.RECTANGLE, x, y, 3, 0.5, name, 14, True)
        a = box(sl, MSO_SHAPE.RECTANGLE, x, y + 0.5, 3, 1.0, "\n".join(attrs), 12)
        o = box(sl, MSO_SHAPE.RECTANGLE, x, y + 1.5, 3, 0.8, "\n".join(ops), 12)
        sl.shapes.add_group_shape([n, a, o])
        return n, o
    pn, po = cls(5, 0.6, "Persona", ["- nombre: String", "- cédula: String"], ["+ getNombre(): String"])
    en, eo = cls(1.5, 4.2, "Estudiante", ["- carné: String"], ["+ matricular(): void"])
    dn, do = cls(8.5, 4.2, "Docente", ["- especialidad: String"], ["+ calificar(): void"])
    connect(sl, en, 0, po, 2, MSO_CONNECTOR.ELBOW, tail="triangle")
    connect(sl, dn, 0, po, 2, MSO_CONNECTOR.ELBOW, tail="triangle")
    connect(sl, eo, 3, dn, 1, dash="dash", tail="arrow")
    path = Path(folder) / "uml.pptx"
    prs.save(path)
    return path


def flow_deck(folder):
    """Slide 1: a flowchart. Slide 2: what cannot be redrawn faithfully (a curved connector, a freeform, a cloud).
    Slide 3: a figure with a picture inside. Slide 4: a text that cannot fit its box."""
    prs = new_deck()
    sl = blank(prs)
    st = box(sl, MSO_SHAPE.FLOWCHART_TERMINATOR, 1, 0.4, 2.4, 0.8, "Inicio")
    io = box(sl, MSO_SHAPE.FLOWCHART_DATA, 0.9, 1.7, 2.6, 0.9, "Leer nota")
    dc = box(sl, MSO_SHAPE.FLOWCHART_DECISION, 0.7, 3.1, 3.0, 1.5, "¿nota ≥ 70?")
    ap = box(sl, MSO_SHAPE.FLOWCHART_PROCESS, 5, 3.4, 2.6, 0.9, 'Mostrar "Aprobado"')
    rp = box(sl, MSO_SHAPE.FLOWCHART_PROCESS, 1, 5.3, 2.4, 0.9, 'Mostrar "Reprobado"')
    db = box(sl, MSO_SHAPE.CAN, 9, 3.2, 1.8, 1.4, "Registro")
    en = box(sl, MSO_SHAPE.FLOWCHART_TERMINATOR, 5.1, 5.3, 2.4, 0.8, "Fin")
    connect(sl, st, 2, io, 0, tail="triangle")
    connect(sl, io, 2, dc, 0, tail="triangle")
    connect(sl, dc, 3, ap, 1, tail="triangle")
    connect(sl, dc, 2, rp, 0, tail="triangle")
    connect(sl, ap, 3, db, 1, tail="triangle")
    connect(sl, ap, 2, en, 0, tail="triangle")
    connect(sl, rp, 3, en, 1, MSO_CONNECTOR.ELBOW, tail="triangle")
    label(sl, 3.7, 3.4, "Sí")
    label(sl, 2.3, 4.6, "No")
    sl2 = blank(prs)
    a = box(sl2, MSO_SHAPE.RECTANGLE, 1, 1, 2, 1, "Entrada")
    b = box(sl2, MSO_SHAPE.RECTANGLE, 6, 3, 2, 1, "Proceso")
    c = box(sl2, MSO_SHAPE.RECTANGLE, 6, 5.5, 2, 1, "Salida")
    connect(sl2, a, 3, b, 1, MSO_CONNECTOR.CURVE, tail="triangle")
    connect(sl2, b, 2, c, 0, tail="triangle")
    ff = sl2.shapes.build_freeform(Inches(3), Inches(2.5))
    ff.add_line_segments([(Inches(4), Inches(3.5)), (Inches(5), Inches(2.6))])
    ff.convert_to_shape()
    box(sl2, MSO_SHAPE.CLOUD, 1, 4.5, 3, 1.5, "Nube")
    sl3 = blank(prs)
    a = box(sl3, MSO_SHAPE.RECTANGLE, 1, 1, 2, 1, "Teclado")
    b = box(sl3, MSO_SHAPE.RECTANGLE, 5, 1, 2, 1, "CPU")
    c = box(sl3, MSO_SHAPE.RECTANGLE, 9, 1, 2, 1, "Monitor")
    connect(sl3, a, 3, b, 1, tail="triangle")
    connect(sl3, b, 3, c, 1, tail="triangle")
    sl3.shapes.add_picture(str(picture_file(folder)), Inches(7.3), Inches(1.1), width=Inches(1.4))
    sl4 = blank(prs)
    a = box(sl4, MSO_SHAPE.RECTANGLE, 1, 1, 2, 1, "Inicio")
    b = box(sl4, MSO_SHAPE.RECTANGLE, 5, 1, 0.9, 0.4, "Un texto demasiado largo para caber en esta caja tan pequeña")
    c = box(sl4, MSO_SHAPE.RECTANGLE, 9, 1, 2, 1, "Fin")
    connect(sl4, a, 3, b, 1, tail="triangle")
    connect(sl4, b, 3, c, 1, tail="triangle")
    path = Path(folder) / "flujo.pptx"
    prs.save(path)
    return path


def teacher_deck(folder):
    """What a teacher draws: coloured boxes without an outline and white text, a card behind the figure, a title
    placeholder, a rotated group on slide 2, and two figures in two groups on slide 3."""
    prs = Presentation()
    sl = prs.slides.add_slide(prs.slide_layouts[5])   # title only
    sl.shapes.title.text = "Ciclo de vida del software"
    card = sl.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.3), Inches(1.4), Inches(9.4), Inches(5.6))
    card.fill.solid()
    card.fill.fore_color.rgb = RGBColor(0xEE, 0xEE, 0xF8)
    names = ["Análisis", "Diseño", "Programación", "Pruebas"]
    shapes = []
    for k, n in enumerate(names):
        s = box(sl, MSO_SHAPE.ROUNDED_RECTANGLE, 0.6 + k * 2.3, 3.0, 1.9, 0.9, n, 14, True, color="C0392B")
        s.line.fill.background()
        s.text_frame.paragraphs[0].runs[0].font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        shapes.append(s)
    for a, b in zip(shapes, shapes[1:]):
        connect(sl, a, 3, b, 1, tail="triangle")
    sl2 = blank(prs)
    parts = [box(sl2, MSO_SHAPE.RECTANGLE, 1 + k * 2.5, 2, 2, 1, n) for k, n in enumerate(["A1", "B1", "C1"])]
    lines = [connect(sl2, a, 3, b, 1) for a, b in zip(parts, parts[1:])]
    g = sl2.shapes.add_group_shape(parts + lines)
    g._element.grpSpPr.find(f"{A}xfrm").set("rot", str(15 * 60000))
    sl3 = blank(prs)
    for gx, words in ((0.3, ["Hardware", "Software", "Usuario"]), (5.2, ["Emisor", "Mensaje", "Receptor"])):
        parts = [box(sl3, MSO_SHAPE.RECTANGLE, gx, 1 + k * 1.6, 2, 0.8, w) for k, w in enumerate(words)]
        lines = [connect(sl3, a, 2, b, 0, tail="triangle") for a, b in zip(parts, parts[1:])]
        sl3.shapes.add_group_shape(parts + lines)
    path = Path(folder) / "docente.pptx"
    prs.save(path)
    return path


def engine_deck(folder):
    """A process built by the plugin's own deck engine: boxes, their texts in text boxes on top, straight arrows."""
    import pptx_engine as m
    # the engine measures every label on the job's fonts, as nami always loads them; the repository's own fonts keep
    # this helper working when its test module runs alone (KeyError '' in preview.font_file otherwise)
    m.use_design(fonts_dir=Path(__file__).resolve().parent / "fixtures" / "showcase-fonts")
    prs = new_deck()
    sl = blank(prs)
    steps = ["Idea", "Prototipo", "Validación", "Lanzamiento"]
    for k, s in enumerate(steps):
        x = 60 + k * 300
        m.box(sl.shapes, x, 260, 220, 120, kind="round", fill="1F4E79", line=None, name=f"Paso {k + 1}")
        m.text(sl.shapes, x + 10, 290, 200, [m.body(s, size=22, color="FFFFFF", bold=True, align="c")], h=60)
        if k:
            m.arrow(sl.shapes, x - 76, 320, x - 4, 320, color="1F4E79")
    path = Path(folder) / "motor.pptx"
    prs.save(path)
    return path


def dark(img, box_):
    """Number of dark pixels inside box_ (x0, y0, x1, y1) of a grey picture."""
    crop = img.convert("L").crop(tuple(int(v) for v in box_))
    return sum(1 for v in crop.getdata() if v < 128)


class FindsTheFigure(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.mkdtemp()

    def test_an_er_model_keeps_its_boxes_and_cardinalities_and_skips_the_title_and_the_decoration(self):
        fig = fr.figure(er_deck(self.folder), 1)
        texts = [t for _, t in fig.parts()]
        for t in ("CLIENTE", "realiza", "PEDIDO", "id_cliente", "teléfono", "1", "N"):
            self.assertIn(t, texts)
        self.assertNotIn("Modelo entidad-relación", texts)
        out = Path(self.folder) / "er.png"
        result = fr.render(fig, out)
        with Image.open(out) as img:
            self.assertEqual(img.mode, "L")
        self.assertIn("CLIENTE", result["texts"])
        self.assertLessEqual(result["width"], 6.5 + 1e-6)

    def test_a_uml_class_diagram_in_groups_with_elbow_and_dashed_connectors(self):
        fig = fr.figure(uml_deck(self.folder), 1)
        texts = [t for _, t in fig.parts()]
        self.assertIn("Persona", texts)
        self.assertIn("- carné: String", texts)
        fr.render(fig, Path(self.folder) / "uml.png")

    def test_a_flowchart_with_its_decision_terminators_and_cylinder(self):
        fig = fr.figure(flow_deck(self.folder), 1)
        self.assertIn("¿nota ≥ 70?", [t for _, t in fig.parts()])
        self.assertIn("Sí", [t for _, t in fig.parts()])
        fr.render(fig, Path(self.folder) / "flujo.png")

    def test_a_teacher_figure_drops_colours_the_card_behind_and_the_title(self):
        fig = fr.figure(teacher_deck(self.folder), 1)
        texts = [t for _, t in fig.parts()]
        self.assertEqual(texts, ["Análisis", "Diseño", "Programación", "Pruebas"])
        out = Path(self.folder) / "docente.png"
        fr.render(fig, out)
        img = Image.open(out)
        self.assertEqual(set(img.getdata()) - set(range(256)), set())   # grey levels only
        self.assertEqual(img.getpixel((2, 2)), 255)                      # white, no card behind

    def test_a_figure_made_by_the_plugins_deck_engine_takes_the_texts_written_on_its_boxes(self):
        fig = fr.figure(engine_deck(self.folder), 1)
        self.assertEqual([t for _, t in fig.parts()], ["Idea", "Prototipo", "Validación", "Lanzamiento"])
        fr.render(fig, Path(self.folder) / "motor.png")

    def test_a_group_of_the_slide_can_be_chosen(self):
        deck = teacher_deck(self.folder)
        self.assertEqual([t for _, t in fr.figure(deck, 3, group=2).parts()], ["Emisor", "Mensaje", "Receptor"])
        with self.assertRaises(fr.FigureError) as e:
            fr.figure(deck, 3, group=3)
        self.assertIn("tiene 2 grupo(s) de formas y no hay grupo 3", str(e.exception))

    def test_a_slide_without_a_figure_is_refused(self):
        deck = er_deck(self.folder)
        prs = Presentation(str(deck))
        blank(prs).shapes.add_textbox(Inches(1), Inches(1), Inches(5), Inches(1)).text_frame.text = "Solo texto"
        prs.save(str(deck))
        with self.assertRaises(fr.FigureError) as e:
            fr.figure(deck, 2)
        self.assertIn("la diapositiva 2 no tiene una figura hecha con formas", str(e.exception))
        with self.assertRaises(fr.FigureError) as e:
            fr.figure(deck, 9)
        self.assertIn("no hay diapositiva 9", str(e.exception))


class RefusesWhatItCannotDraw(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.mkdtemp()
        cls.flow = flow_deck(cls.folder)

    def test_curved_connectors_freeforms_and_unknown_shapes_are_refused_with_a_plain_message(self):
        with self.assertRaises(fr.FigureError) as e:
            fr.figure(self.flow, 2)
        msg = str(e.exception)
        for needle in ("un conector curvo", "una forma libre", "una forma que el programa no dibuja igual («Nube»)",
                       "no puede redibujar"):
            self.assertIn(needle, msg)

    def test_a_picture_inside_the_figure_is_refused(self):
        with self.assertRaises(fr.FigureError) as e:
            fr.figure(self.flow, 3)
        self.assertIn("una imagen", str(e.exception))

    def test_a_rotated_group_is_refused(self):
        with self.assertRaises(fr.FigureError) as e:
            fr.figure(teacher_deck(self.folder), 2)
        self.assertIn("un grupo girado", str(e.exception))

    def test_a_text_that_does_not_fit_its_box_even_shrunk_is_refused(self):
        fig = fr.figure(self.flow, 4)
        with self.assertRaises(fr.FigureError) as e:
            fr.render(fig, Path(self.folder) / "x.png")
        self.assertIn("«Un texto demasiado largo para caber en esta caja tan pequeña» no entra completo en su caja",
                      str(e.exception))


class TextsFitAndLetters(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.mkdtemp()
        cls.fig = fr.figure(er_deck(cls.folder), 1)

    def test_every_text_is_printed_at_a_legible_size_and_fits_its_box(self):
        result = fr.render(self.fig, Path(self.folder) / "er.png")
        self.assertTrue(all(size >= fr.MIN_PT for size in result["sizes"].values()), result["sizes"])
        with self.assertRaises(fr.FigureError) as e:   # printed 3 inches wide, its texts no longer fit legibly
            fr.render(self.fig, Path(self.folder) / "er.png", max_width=3.0)
        self.assertIn("no entra completo en su caja ni con letra de 8 puntos", str(e.exception))

    def test_boxes_emptied_with_letters_and_an_arrow_with_a_letter(self):
        letters = [("A", self.fig.find("CLIENTE"), "caja"), ("B", self.fig.find("realiza"), "flecha")]
        out = Path(self.folder) / "letras.png"
        student = fr.render(self.fig, out, letters)
        self.assertNotIn("CLIENTE", student["texts"])
        self.assertNotIn("realiza", student["texts"])   # an arrow points at it: its text would give the answer away
        self.assertIn("PEDIDO", student["texts"])
        img = Image.open(out)
        for x, y in student["letters"].values():   # a black disc with the letter
            self.assertGreater(dark(img, (x - 8, y - 8, x + 8, y + 8)), 20)
        key = fr.render(self.fig, Path(self.folder) / "clave.png", letters, key=True)
        self.assertIn("CLIENTE", key["texts"])
        self.assertIn("realiza", key["texts"])
        self.assertEqual(sorted(key["letters"]), ["A", "B"])

    def test_a_part_is_found_by_its_text_and_an_unknown_or_repeated_text_is_explained(self):
        with self.assertRaises(fr.FigureError) as e:
            self.fig.find("FACTURA")
        self.assertIn("no hay una caja con el texto «FACTURA»", str(e.exception))
        self.assertEqual(self.fig.find("cliente"), self.fig.find("CLIENTE"))

    def test_arrow_heads_are_drawn_at_the_end_of_a_connector(self):
        fig = fr.figure(flow_deck(self.folder), 1)
        result = fr.render(fig, Path(self.folder) / "f.png")
        self.assertTrue(result["heads"] >= 7, result["heads"])


class Fonts(unittest.TestCase):
    def test_arial_when_present_and_a_legible_fallback_said_otherwise(self):
        regular, bold, note = fr.fonts()
        if "arial" in str(regular).lower():
            self.assertEqual(note, "")
        _, _, note = fr.fonts(dirs=[tempfile.mkdtemp()])
        self.assertIn("no se encontró Arial", note)


if __name__ == "__main__":
    unittest.main()
