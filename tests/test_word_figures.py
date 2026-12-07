"""Tests for the Antología figures drawn as pictures (scripts/word_figures.py).

Note 21 of the beta test (2026-11-12), the design-thinking cycle: «la de abajo quedó re justa. Pudo haber movido las
dos cards (Idear y Prototipar) un poco para darle un ligero aire, deberíamos intentar mantener un aire, asi sea minimo,
que no rompa la figura, pero que sea congruente, porque solo en ese espacio de abajo sucede.»

Run: PROFE_NAKAMA_NO_REPORTS=1 <the plugin's Python> -m unittest discover -s tests
"""
import math
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "plugins" / "profe-nakama" / "scripts"))

import word_figures as fw  # noqa: E402

DESIGN = [("Empatizar", "Entender a quien usa el servicio"), ("Definir", "Plantear el problema real"),
          ("Idear", "Generar muchas soluciones posibles"), ("Prototipar", "Construir una versión simple"),
          ("Evaluar", "Probar con usuarios y mejorar")]


def gap(p, box):
    """Distance from point p to the rectangle box (0 inside)."""
    dx = max(box[0] - p[0], 0, p[0] - box[2])
    dy = max(box[1] - p[1], 0, p[1] - box[3])
    return math.hypot(dx, dy)


class CycleArrowsKeepTheSameAir(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.d = fw.canvas(1120)[1]

    def test_every_arrow_ends_the_same_air_from_both_cards_the_bottom_one_included(self):
        for height in (1120, 1000):
            for stages in (DESIGN, DESIGN[:4], DESIGN + [("Iterar", "Volver a empezar con lo aprendido")]):
                _, _, boxes, arcs = fw.cycle_layout(self.d, stages, height)
                n = len(stages)
                for i, pts in enumerate(arcs):
                    a, b = boxes[i], boxes[(i + 1) % n]
                    start, end = gap(pts[0], a), gap(pts[-1], b)
                    self.assertAlmostEqual(start, fw.CYCLE_AIR, delta=4, msg=(height, n, i))
                    self.assertAlmostEqual(end, fw.CYCLE_AIR, delta=4, msg=(height, n, i))
                    # no point of the curve comes closer to any card than the air
                    self.assertGreaterEqual(min(gap(q, box) for q in pts for box in boxes), fw.CYCLE_AIR - 1, (height, n, i))
                    length = sum(math.dist(pts[k], pts[k + 1]) for k in range(len(pts) - 1))
                    self.assertGreaterEqual(length, fw.CYCLE_MIN_ARROW, (height, n, i))

    def test_the_arrows_come_out_even_the_bottom_one_included(self):
        """Creator, 2026-12-07: «debemos intentar que esa diferencia sea la menor posible, en este caso que me enseñas,
        la flecha de abajo es NOTABLEMENTE más pequeña que todas las demás, y eso se ve horrible, no es de calidad»."""
        mixed = [("Empatizar", "Entender"), ("Definir", "Plantear el problema real que vive la persona usuaria cada día"),
                 ("Idear", "Generar"), ("Prototipar", "Construir una versión simple"), ("Evaluar", "Probar")]
        for height in (1120, 1000):
            for stages in (DESIGN, DESIGN[:3], DESIGN[:4], mixed, DESIGN + [("Iterar", "Volver a empezar")]):
                _, _, boxes, arcs = fw.cycle_layout(self.d, stages, height)
                lengths = [sum(math.dist(a[k], a[k + 1]) for k in range(len(a) - 1)) for a in arcs]
                self.assertGreaterEqual(min(lengths) / max(lengths), 0.9, (height, len(stages), [round(x) for x in lengths]))
                # the cards keep their order around the cycle and never overlap the centre circle
                cx, cy = fw.W / 2, height / 2
                for b in boxes:
                    self.assertGreater(gap((cx, cy), b), 150 + fw.CYCLE_AIR)

    def test_every_card_has_the_same_size_whatever_its_text(self):
        """Creator, 2026-12-07: «idear tiene 2 lineas, lo que provoca que la caja tenga alto mayor al resto de cajas,
        eso es prohibido, todas deben tener mismo tamaño»."""
        for stages in (DESIGN, [("Uno", "Corto"), ("Dos", "Un texto bastante más largo que ocupa dos o tres líneas en la "
                                                         "tarjeta del ciclo"), ("Tres", "Medio largo"), ("Cuatro", "X")]):
            _, _, boxes, _ = fw.cycle_layout(self.d, stages, 1120)
            sizes = {(round(b[2] - b[0], 6), round(b[3] - b[1], 6)) for b in boxes}
            self.assertEqual(len(sizes), 1, sizes)

    def test_the_text_of_every_card_is_centred_vertically(self):
        """Creator, 2026-12-07: «al elevar el alto en tarjetas que solo tienen una linea luce raro el espacio inferior
        sobrante. debes centrar verticalmente el contenido tambien». Texts without descenders, so the ink ends at the
        baseline: the room above the capitals and below the last line is the same in every card."""
        from PIL import Image
        stages = [("Uno", "Corto"), ("Dos", "Un texto mucho más extenso, hecho entre muchas manos atentas, a fin "
                                           "de llenar varias líneas"), ("Tres", "Medio"), ("Cuatro", "Leve")]
        out = self.tmp / "c.png"
        fw.cycle(str(out), "Centro", stages)
        img = Image.open(out).convert("L")
        _, _, boxes, _ = fw.cycle_layout(self.d, stages, 1120)
        for (x0, y0, x1, y1), (title, _) in zip(boxes, stages):
            inner = img.crop((int(x0) + 30, int(y0) + 8, int(x1) - 30, int(y1) - 8))
            rows = [y for y in range(inner.height) if inner.crop((0, y, inner.width, y + 1)).getextrema()[0] < 120]
            above, below = rows[0], inner.height - 1 - rows[-1]
            self.assertLessEqual(abs(above - below), 3, (title, above, below))

    def test_the_design_thinking_cycle_draws(self):
        out = self.tmp / "ciclo.png"
        fw.cycle(str(out), "Pensamiento de diseño", DESIGN)
        self.assertTrue(out.is_file())

    def test_a_cycle_with_no_room_for_its_arrows_is_refused_with_its_way_out(self):
        crowded = [(f"Etapa {k}", "Una explicación de tres líneas que ocupa bastante lugar en la tarjeta del ciclo")
                   for k in range(8)]
        with self.assertRaises(fw.FigureError) as caught:
            fw.cycle(str(self.tmp / "x.png"), "Centro", crowded)
        self.assertIn("dele menos etapas o textos más cortos", str(caught.exception))


def ink_rows(img, area):
    """First and last rows with dark ink inside `area` (x0, y0, x1, y1), away from the card's outline."""
    x0, y0, x1, y1 = (int(v) for v in area)
    inner = img.crop((x0 + 30, y0 + 8, x1 - 30, y1 - 8))
    rows = [y for y in range(inner.height) if inner.crop((0, y, inner.width, y + 1)).getextrema()[0] < 120]
    return rows[0], inner.height - 1 - rows[-1]


class EveryFigureCentresItsText(unittest.TestCase):
    """Creator, 2026-12-07 (L57/L60): every card of a figure has the same size and its content centred vertically;
    the pyramid no longer cuts a level's text after its second line."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_a_card_block_is_centred_whatever_its_length(self):
        from PIL import Image
        for text in ("Corto", "Un texto bastante más extenso, hecho a fin de llenar dos líneas en el cuadro"):
            img, d = fw.canvas(400)
            d.rectangle((100, 50, 600, 330), outline=fw.INK, width=4)
            fw.card_text(d, (100, 50, 600, 330), "Tema", text, fw.font(34, True), fw.font(30), 440)
            above, below = ink_rows(img.convert("L"), (100, 50, 600, 330))
            self.assertLessEqual(abs(above - below), 3, (text, above, below))

    def test_a_block_taller_than_its_card_is_refused_never_drawn_over_the_edge(self):
        img, d = fw.canvas(400)
        with self.assertRaises(fw.FigureError) as caught:
            fw.card_text(d, (100, 50, 600, 170), "Tema", "Un texto larguísimo " * 12, fw.font(34, True), fw.font(30), 440)
        self.assertIn("no entra en su caja", str(caught.exception))

    def test_every_figure_draws_short_and_long_card_texts(self):
        long = "Un texto más extenso que ocupa dos líneas"
        fw.timeline(str(self.tmp / "t.png"), [("1990", "Inicio"), ("2000", long), ("2010", "Cambio"), ("2020", long)])
        fw.process(str(self.tmp / "p.png"), [("Uno", "Corto"), ("Dos", long), ("Tres", "Medio")])
        fw.quadrant(str(self.tmp / "q.png"), "Eje x", "Eje y", [("A", "Corto"), ("B", long), ("C", "Uno"), ("D", long)])
        fw.concept_map(str(self.tmp / "c.png"), "Centro", [("A", "Corto"), ("B", long), ("C", "Uno")])

    def test_the_pyramid_draws_a_whole_three_line_level_and_refuses_a_fourth_line(self):
        from PIL import Image
        three = "Un texto que ocupa tres líneas completas al lado del nivel de la pirámide sin que se pierda nada"
        out = self.tmp / "p.png"
        fw.pyramid(str(out), [("Cima", "Corto"), ("Medio", three), ("Base", "Corto")])
        img = Image.open(out).convert("L")
        column = img.crop((1230, 190, fw.W - 10, 310))   # the second level's text, beside its band
        rows = [y for y in range(column.height) if column.crop((0, y, column.width, y + 1)).getextrema()[0] < 120]
        self.assertGreater(rows[-1] - rows[0], 80, "the three lines are drawn")
        with self.assertRaises(fw.FigureError):
            fw.pyramid(str(self.tmp / "x.png"), [("Cima", three + " " + three), ("Base", "Corto")])

    def test_a_five_level_pyramid_fits_its_canvas(self):
        """Verifier 5c: every five-level pyramid ran off the canvas and was refused, whatever its labels."""
        fw.pyramid(str(self.tmp / "p5.png"), [("Cima", "Corto"), ("Dos", "Texto"), ("Tres", "Texto"), ("Cuatro", "Texto"),
                                              ("Base", "Texto")])

    def test_a_pyramid_label_wider_than_its_band_is_refused(self):
        with self.assertRaises(fw.FigureError) as caught:
            fw.pyramid(str(self.tmp / "x.png"), [("Conocimiento aplicado", "Corto"), ("Base", "Corto")])
        self.assertIn("no entra en su franja", str(caught.exception))
        fw.pyramid(str(self.tmp / "y.png"), [("Cima", "Corto"), ("Base", "Corto")])
