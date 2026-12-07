"""Tables of the Antología and the summary (grupo 5, 5b): the catalog «tabla» look for the Antología's Markdown tables
(nota 3), the measured column split (nota 66) and rows with as many cells as columns (nota 64).

Run: PROFE_NAKAMA_NO_REPORTS=1 <the plugin's Python> -m unittest discover -s tests
"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_anthology_docx import SCRIPTS, SPEC, UNIT  # noqa: E402

sys.path.insert(0, str(SCRIPTS))
from docx import Document  # noqa: E402
from docx.oxml.ns import qn  # noqa: E402
import docx_pages  # noqa: E402
from word_components import HEAD, ComponentError, Kit  # noqa: E402

TEXT_PT = 6.5 * 72   # the Kit's text width on a default Letter page with 1-inch margins

# Nota 66: the letter count gave the wordy column almost everything and squeezed the other one into many lines.
LOG = "Registro de cada conexión con su hora su equipo y lo que hizo dentro de la red durante la jornada " * 3
SQUEEZED = [["Elemento", "Descripción"]] + [["Enrutador inalámbrico de la oficina principal", "Sí"]] * 5 + [["Bitácora", LOG]]


def height(rows, fracs):
    """The table's height with these fractions, measured by the page model (docx_pages, calibrated against Word)."""
    doc = Document()
    kit = Kit(doc)
    anchor = doc.add_paragraph()._p
    kit.table(anchor, rows[0], rows[1:], fractions=fracs)
    return docx_pages.table_height(doc.tables[0], TEXT_PT)


class MeasuredSplit(unittest.TestCase):
    """Creator, nota 66: «dejó una columna super comprimida y la otra super ancha, cuando distribuyendo mejor los anchos
    cabian bien ambas columnas»."""

    def setUp(self):
        self.kit = Kit(Document())

    def test_the_split_gives_the_lowest_table(self):
        fracs = self.kit.auto_fracs(SQUEEZED)
        best = min(height(SQUEEZED, [f / 100, 1 - f / 100]) for f in range(15, 86, 5))
        self.assertLessEqual(height(SQUEEZED, fracs), best + 0.5, fracs)

    def test_random_tables_are_never_a_line_taller_than_the_lowest_split(self):
        """Verifier 5b: against the page model, the split must not lose a line to any other split (2 and 3 columns
        scanned on a grid, 4 columns sampled); [campo, nota] cells included. At most 1.5 pt: less than a line."""
        import itertools
        import random
        from word_components import CELL_PAD_PT, longest_word
        rnd = random.Random(7)
        words = ("análisis modelo negocio cliente valor propuesta de la el para con innovación sostenibilidad "
                 "estratégica canal ingresos relación segmentos actividades clave recursos").split()

        def text(n):
            return " ".join(rnd.choice(words) for _ in range(n))
        for n in (2, 3, 3, 4):
            head = [text(rnd.randint(1, 2)) for _ in range(n)]
            rows = [[text(rnd.choice([1, 3, 8, 20])) if rnd.random() > 0.2 else (text(2), text(6)) for _ in range(n)]
                    for _ in range(rnd.randint(3, 6))]
            flat = [[c if isinstance(c, str) else c[0] + "\n" + c[1] for c in r] for r in [head] + rows]
            fracs = self.kit.auto_fracs(flat)
            mine = height([head] + rows, fracs)
            floor = [max(longest_word(r[i]) for r in flat) + CELL_PAD_PT for i in range(n)]
            if n == 4:
                splits = []
                for _ in range(60):
                    w = [rnd.random() for _ in range(n)]
                    splits.append([x / sum(w) for x in w])
            else:
                g = 30
                splits = [[a / g, 1 - a / g] for a in range(1, g)] if n == 2 else \
                    [[a / g, b / g, 1 - (a + b) / g] for a, b in itertools.product(range(1, g), repeat=2) if a + b < g]
            ok = [sp for sp in splits if all(f * TEXT_PT >= floor[i] - 0.5 for i, f in enumerate(sp))]
            best = min([mine] + [height([head] + rows, sp) for sp in ok])
            self.assertLessEqual(mine, best + 1.5, (n, fracs))

    def test_a_long_table_splits_in_well_under_a_second(self):
        import time
        rows = [["Columna %d" % k for k in range(5)]] + [["texto de una celda con varias palabras " * (1 + (r + k) % 3)
                                                          for k in range(5)] for r in range(15)]
        start = time.time()
        self.kit.auto_fracs(rows)
        self.assertLess(time.time() - start, 1.0)

    def test_among_equally_low_splits_the_most_even_one(self):
        rows = [["Red", "Medio"], ["Cable", "Cobre"], ["Inalámbrica", "Radio"]]   # everything fits on one line
        fracs = self.kit.auto_fracs(rows)
        self.assertAlmostEqual(fracs[0], 0.5, delta=0.02, msg=fracs)

    def test_no_column_is_narrower_than_its_longest_word(self):
        from word_components import CELL_PAD_PT, longest_word
        rows = [["Concepto", "Explicación"], ["Interoperabilidad", "Que los equipos de distintas marcas se entiendan " * 4]]
        fracs = self.kit.auto_fracs(rows)
        self.assertGreaterEqual(fracs[0] * TEXT_PT, longest_word("Interoperabilidad") + CELL_PAD_PT - 0.5)

    def test_words_that_cannot_fit_are_still_refused(self):
        with self.assertRaises(ComponentError):
            self.kit.auto_fracs([["Anticonstitucionalidades"] * 6, ["Electroencefalografistas"] * 6])

    def test_given_proportions_are_kept(self):
        doc = Document()
        kit = Kit(doc)
        kit.table(doc.add_paragraph()._p, ["A", "B"], [["uno", "dos"]], fractions=[0.3, 0.7])
        widths = [int(g.get(qn("w:w"))) for g in doc.tables[0]._tbl.tblGrid.findall(qn("w:gridCol"))]
        self.assertAlmostEqual(widths[0] / sum(widths), 0.3, places=2)


class RowCells(unittest.TestCase):
    """Nota 64: «mira esa tabla, la práctica honesta en realidad es la deshonesta y la deshonesta no dice nada?» A row
    with more or fewer cells than the table's columns shifted its text under the wrong heading."""

    def setUp(self):
        self.doc = Document()
        self.kit = Kit(self.doc)

    def test_a_row_with_more_cells_than_columns_is_refused(self):
        with self.assertRaises(ComponentError) as caught:
            self.kit.table(self.doc.add_paragraph()._p, ["✗  Débil", "✓  Recomendada"],
                           [["Copiar", "Citar la fuente"], ["", "Inventar datos", "Medir de verdad"]])
        self.assertIn("fila 2", str(caught.exception))
        self.assertIn("3 celdas", str(caught.exception))
        self.assertIn("2 columnas", str(caught.exception))

    def test_a_row_with_fewer_cells_than_columns_is_refused(self):
        with self.assertRaises(ComponentError) as caught:
            self.kit.table(self.doc.add_paragraph()._p, ["Enlace", "Medio", "Alcance"], [["Cable", "Cobre"]])
        self.assertIn("2 celdas", str(caught.exception))

    def test_a_comparison_block_with_a_shifted_row_is_refused(self):
        import word_blocks
        with self.assertRaises(word_blocks.BlockError) as caught:
            word_blocks.render(self.kit, self.doc.add_paragraph()._p, "tabla-comparacion",
                               {"debil": "Práctica deshonesta", "recomendado": "Práctica honesta",
                                "filas": [["", "Copiar sin citar", "Citar la fuente"]]}, ".")
        self.assertIn("3 celdas", str(caught.exception))


def build(source):
    folder = Path(tempfile.mkdtemp())
    (folder / "book.md").write_text(source, encoding="utf-8")
    (folder / "anthology.json").write_text(json.dumps(SPEC, ensure_ascii=False), encoding="utf-8")
    out = folder / "Antología.docx"
    r = subprocess.run([sys.executable, str(SCRIPTS / "anthology_docx.py"), str(folder / "book.md"),
                        str(folder / "anthology.json"), str(out)], capture_output=True, text=True)
    return r, out


SOURCE = f"""# {UNIT}

# Conceptos de red

Una red conecta equipos para compartir información y recursos entre las personas de una oficina.

Los enlaces más comunes se comparan en la siguiente tabla:

| Enlace | Medio |
| --- | --- |
| **Cable** | Cobre, el más *estable* |
| Wi-Fi | Radio |

## Fuentes

Ministerio de Educación Pública. Programa de estudio. https://www.mep.go.cr/programas
"""


class AnthologyMarkdownTables(unittest.TestCase):
    """Nota 3, creator 2026-12-07: «ese diseño de tabla lo quiero solo en la antologia y en el resumen! el resto de
    documentos llevan la tabla por defecto de word!»"""

    @classmethod
    def setUpClass(cls):
        cls.result, cls.out = build(SOURCE)

    def table(self):
        self.assertEqual(self.result.returncode, 0, self.result.stderr)
        return next(t for t in Document(str(self.out)).tables if "Enlace" in t.rows[0].cells[0].text)

    def test_a_markdown_table_has_the_catalog_table_look(self):
        t = self.table()
        style = t._tbl.tblPr.find(qn("w:tblStyle"))
        self.assertTrue(style is None or style.get(qn("w:val")) != "TableGrid")
        fill = t.rows[0].cells[0]._tc.tcPr.find(qn("w:shd")).get(qn("w:fill"))
        self.assertEqual(fill.upper(), HEAD.upper())

    def test_bold_and_italic_marks_become_formatting(self):
        t = self.table()
        cell = t.rows[1].cells[0].paragraphs[0]
        self.assertEqual(cell.text, "Cable")
        self.assertTrue(cell.runs[0].bold)
        other = t.rows[1].cells[1].paragraphs[0]
        self.assertEqual(other.text, "Cobre, el más estable")
        self.assertTrue(any(r.italic and r.text == "estable" for r in other.runs))

    def test_the_table_never_splits_and_spans_the_text(self):
        t = self.table()
        for row in t.rows:
            self.assertIsNotNone(row._tr.trPr.find(qn("w:cantSplit")))
        widths = sum(int(g.get(qn("w:w"))) for g in t._tbl.tblGrid.findall(qn("w:gridCol")))
        sec = Document(str(self.out)).sections[0]
        self.assertAlmostEqual(widths / 1440, (sec.page_width - sec.left_margin - sec.right_margin) / 914400, delta=0.02)

    def test_a_shifted_markdown_row_is_refused_with_its_line(self):
        r, _ = build(SOURCE.replace("| Wi-Fi | Radio |", "| Wi-Fi | Radio | Corto |"))
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("3 celdas", r.stderr)
        self.assertNotIn("Traceback", r.stderr)


TABLE = {"encabezados": ["Producto", "Precio de venta", "Cómo se calcula"],
         "filas": [["Merienda de frutas", "₡1 500", "Costo de los ingredientes más la ganancia que el grupo decida, "
                    "redondeado a la centena más cercana"],
                   ["Refresco natural", "₡800", "Costo del vaso y la fruta más la ganancia"]]}


def project(table):
    import copy
    from test_way_outs import PROJECT, run
    spec = copy.deepcopy(PROJECT)
    spec["partes"][0]["secciones"] = [{"titulo": "Precios", "texto": "Organicen los precios como en este ejemplo:",
                                       "tabla": table}]
    tmp = Path(tempfile.mkdtemp())
    (tmp / "p.json").write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
    r = run("project_docx.py", tmp / "p.json", tmp / "out")
    return r, next((tmp / "out").glob("*.docx"), None)


class ProjectTables(unittest.TestCase):
    """S8, creator: «una tabla puede contener informacion, puede mostrar el ejemplo de como deben montar los datos a
    exponer […] no estoy obligando a usarlas pero tampoco quiero que haya una restriccion que no permita usarlas!» and
    «todas las reglas de una tabla se deben cumplir, lo de no cortarse, pasar a otra pagina, reparto de anchos, etc!»"""

    @classmethod
    def setUpClass(cls):
        cls.result, cls.out = project(TABLE)

    def table(self):
        self.assertEqual(self.result.returncode, 0, self.result.stderr)
        doc = Document(str(self.out))
        return doc, next(t for t in doc.tables if t.rows[0].cells[0].text == "Producto")

    def test_a_section_prints_its_table_in_words_default_style(self):
        doc, t = self.table()
        self.assertEqual(t.style.name, "Table Grid")
        self.assertEqual([c.text for c in t.rows[1].cells], TABLE["filas"][0])
        self.assertTrue(all(r.bold for r in t.rows[0].cells[0].paragraphs[0].runs))

    def test_the_table_never_splits_and_travels_with_its_lead_in(self):
        doc, t = self.table()
        for row in t.rows:
            self.assertIsNotNone(row._tr.trPr.find(qn("w:cantSplit")))
        lead = t._tbl.getprevious()
        self.assertIn("Organicen los precios", "".join(x.text or "" for x in lead.iter(qn("w:t"))))
        self.assertIsNotNone(lead.find(qn("w:pPr")).find(qn("w:keepNext")))

    def test_the_widths_are_measured_and_span_the_text(self):
        doc, t = self.table()
        widths = [int(g.get(qn("w:w"))) for g in t._tbl.tblGrid.findall(qn("w:gridCol"))]
        sec = doc.sections[0]
        self.assertAlmostEqual(sum(widths) / 1440, (sec.page_width - sec.left_margin - sec.right_margin) / 914400, delta=0.02)
        self.assertGreater(widths[2], widths[0])   # the wordy column gets the room

    def test_the_project_with_a_table_passes_the_delivery_gate(self):
        import deliver
        self.table()
        self.assertEqual(deliver.problems(self.out, "proyecto"), [])

    def test_a_row_with_the_wrong_number_of_cells_is_refused(self):
        r, _ = project({"encabezados": ["Producto", "Precio"], "filas": [["Merienda", "₡1 500", "extra"]]})
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("3 celdas", r.stderr)
        self.assertNotIn("Traceback", r.stderr)


class OnlyTheComponentInNewTables(unittest.TestCase):
    """Creator, 2026-12-07: «las tablas a nivel de diseño, no se corrigen retroactivamente […] A futuro, alarmas sobre
    tablas será sobre sus propias reglas y si por algun motivo no se usara el componente, que sería prohibido.»"""

    def doc(self):
        doc = Document()
        doc.add_paragraph("Texto del tema.")
        kit = Kit(doc)
        kit.table(doc.add_paragraph()._p, ["Enlace", "Medio"], [["Cable", "Cobre"]])
        plain = doc.add_table(rows=2, cols=2)
        plain.style = "Table Grid"
        for row, values in zip(plain.rows, (["Red", "Alcance"], ["Local", "Un edificio"])):
            for c, v in zip(row.cells, values):
                c.text = v
        path = Path(tempfile.mkdtemp()) / "a.docx"
        doc.save(path)
        return path

    def test_a_new_table_that_is_not_the_component_is_refused(self):
        import table_style
        found = table_style.foreign_tables(self.doc(), None)
        self.assertEqual(len(found), 1, found)
        self.assertIn("«Red | Alcance»", found[0])

    def test_an_old_table_is_left_as_it_is_even_when_a_cell_changes(self):
        import ownership
        import table_style
        path = self.doc()
        d = Document(path)
        old = d.tables[1]
        changed = old.rows[1].cells[1].paragraphs[0]._p   # a fix touches one cell of the old table
        scope = {ownership.paragraph_hash(changed)}
        self.assertEqual(table_style.foreign_tables(path, scope), [])

    def test_an_old_table_rewritten_whole_is_still_old(self):
        import ownership
        import table_style
        delivered = self.doc()
        d = Document(delivered)
        for row, values in zip(d.tables[1].rows, (["Tipo de red", "Hasta dónde llega"], ["Personal", "Unos metros"])):
            for c, v in zip(row.cells, values):
                c.paragraphs[0].runs[0].text = v   # a fix rewrites every cell of the old table
        draft = delivered.with_name("b.docx")
        d.save(draft)
        _, changed = ownership.after_fix(delivered, draft)
        self.assertEqual(table_style.foreign_tables(draft, changed, delivered), [])

    def test_a_hand_table_added_to_an_old_document_is_refused(self):
        import ownership
        import table_style
        delivered = self.doc()
        d = Document(delivered)
        hand = d.add_table(rows=1, cols=2)
        hand.style = "Table Grid"
        hand.rows[0].cells[0].text, hand.rows[0].cells[1].text = "Nueva", "Tabla a mano"
        draft = delivered.with_name("b.docx")
        d.save(draft)
        _, changed = ownership.after_fix(delivered, draft)
        found = table_style.foreign_tables(draft, changed, delivered)
        self.assertEqual(len(found), 1, found)
        self.assertIn("Nueva | Tabla a mano", found[0])

    def test_the_gate_refuses_it_for_the_antologia_and_the_summary_only(self):
        import deliver
        path = self.doc()
        for kind in ("antologia", "resumen"):
            self.assertTrue(any("no es el componente" in m for _, ms in deliver.raw_problems(path, kind) for m in ms), kind)
        self.assertFalse(any("no es el componente" in m for _, ms in deliver.raw_problems(path, "practica") for m in ms))

    def test_chopper_never_sees_it(self):
        import diagnosis
        self.assertNotIn("foreign_tables", Path(diagnosis.__file__).read_text(encoding="utf-8"))

    def test_every_catalog_component_passes(self):
        import table_style
        r, out = build(SOURCE)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(table_style.foreign_tables(out, None), [])
        with tempfile.TemporaryDirectory() as tmp:
            figure = Path(tmp) / "f.png"
            from PIL import Image
            Image.new("RGB", (40, 20), "white").save(figure)
            base = Path(tmp) / "base.docx"
            Document().save(base)
            done = subprocess.run([sys.executable, str(SCRIPTS / "word_catalog.py"), str(base), str(Path(tmp) / "c.docx"),
                                   str(figure)], capture_output=True, text=True)
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertEqual(table_style.foreign_tables(Path(tmp) / "c.docx", None), [])


if __name__ == "__main__":
    unittest.main()
