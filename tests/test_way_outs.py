"""Every control that can refuse a document has a way out (skills/luffy/references/way-outs.md) and a test that applies
it and shows the result passes (creator, 2026-11-03: «OJO, MUCHO OJO Y CUIDADO con dejar un control sin salida o salida
ambigua o salida errada que genera otro problema»).

`Registry` checks that every row of way-outs.md names a way out and an existing test; the other classes hold the
way-out tests that no other test file already had: each builds what the control refuses, checks it is refused, applies
the way out and checks the result passes.

Run: PROFE_NAKAMA_NO_REPORTS=1 <the plugin's Python> -m unittest discover -s tests
"""
import json
import os
os.environ["PROFE_NAKAMA_NO_REPORTS"] = "1"   # no test ever reaches the creator's form
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "plugins" / "profe-nakama" / "scripts"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(ROOT / "tests"))

from docx import Document  # noqa: E402
from docx.enum.text import WD_BREAK  # noqa: E402
from docx.shared import Inches, Pt  # noqa: E402

import check_pages  # noqa: E402
import content_checks as cc  # noqa: E402
from test_page_check import ARIAL, exact, lines_of  # noqa: E402

WAY_OUTS = ROOT / "plugins" / "profe-nakama" / "skills" / "luffy" / "references" / "way-outs.md"


def registry():
    """{id: (kind, way out, test)} from the table of way-outs.md."""
    rows = {}
    for line in WAY_OUTS.read_text(encoding="utf-8").splitlines():
        if not line.startswith("| "):
            continue
        cells = [c.strip().replace("\0", "|") for c in line.replace("\\|", "\0").strip().strip("|").split("|")]
        if cells[0] in ("id", "---"):
            continue
        # A row that does not split into its six cells is never silently left out (independent review, 2026-11-03).
        rows[cells[0]] = (cells[3], cells[4], cells[5].strip("`")) if len(cells) == 6 else ("malformed", "", "")
    return rows


class Registry(unittest.TestCase):
    def test_every_control_has_a_way_out_and_a_test_that_exists(self):
        rows = registry()
        self.assertGreater(len(rows), 100)
        sources = "\n".join(p.read_text(encoding="utf-8") for p in (ROOT / "tests").glob("test_*.py"))
        missing = [i for i, (kind, way, test) in rows.items()
                   if kind not in ("content", "input", "generator", "invariant") or len(way) < 15
                   or not re.search(rf"def {re.escape(test)}\(", sources)]
        self.assertEqual(missing, [], "controls without a way out or without its test")


def save(doc):
    path = Path(tempfile.mkdtemp()) / "doc.docx"
    doc.save(path)
    return path


def problems(doc, kind="antologia"):
    import contextlib
    import io
    with contextlib.redirect_stdout(io.StringIO()):
        return check_pages.check(save(doc), kind)[1]


@unittest.skipUnless(ARIAL.exists(), "the page model measures text with the macOS Arial files")
class WordPages(unittest.TestCase):
    """The page controls of every Word document (check_pages.py)."""

    def test_blank_way_out(self):
        def doc(empties):
            d = Document()
            lines_of(d, 25, 24)
            for _ in range(empties):
                exact(d.add_paragraph(""), 24)
            exact(d.add_paragraph(""), 2).add_run().add_break(WD_BREAK.PAGE)
            exact(d.add_paragraph("Siguiente sección"), 24)
            return d
        self.assertTrue(any("párrafos vacíos antes del salto" in p for p in problems(doc(2))))
        self.assertEqual(problems(doc(0)), [])   # the empty paragraphs removed

    def test_breakgap_way_out(self):
        def doc(forced):
            d = Document()
            lines_of(d, 54, 24)          # two full pages
            lines_of(d, 5, 24)           # a short third page
            p = exact(d.add_paragraph("Tema siguiente"), 24, before=12)
            p.paragraph_format.page_break_before = forced
            lines_of(d, 3, 24)
            return d
        self.assertTrue(any("por el salto de página" in p for p in problems(doc(True))))
        self.assertEqual(problems(doc(False)), [])   # the forced break removed: air before instead

    def test_emptytop_way_out(self):
        def doc(empty):
            d = Document()
            lines_of(d, 10, 24)
            exact(d.add_paragraph(""), 2).add_run().add_break(WD_BREAK.PAGE)
            if empty:
                exact(d.add_paragraph(""), 24)
            exact(d.add_paragraph("Texto de la página siguiente"), 24, before=12)
            lines_of(d, 10, 24)
            return d
        self.assertTrue(any("empieza con una línea vacía" in p for p in problems(doc(True))))
        self.assertEqual(problems(doc(False)), [])

    def chain(self, d, n, label="Bloque"):
        for k in range(n):
            p = exact(d.add_paragraph(f"{label} {k}"), 24)
            p.paragraph_format.keep_with_next = k < n - 1
            p.paragraph_format.keep_together = True

    def test_toobig_way_out(self):
        d = Document()
        self.chain(d, 30)
        self.assertTrue(any("no cabe entero" in p for p in problems(d)))
        d = Document()
        self.chain(d, 15, "Primera parte")   # split: the first part kept whole, the rest flows
        lines_of(d, 15, 24)
        self.assertEqual(problems(d), [])

    def test_risk_way_out(self):
        def doc(before):
            d = Document()
            lines_of(d, 10, 24)
            exact(d.add_paragraph("separación"), before)
            self.chain(d, 16)
            return d
        found = [p for p in problems(doc(23.5)) if "termina a menos de" in p]
        self.assertTrue(found)
        self.assertEqual(problems(doc(0)), [])   # one line less before: away from the edge

    def test_jumpgap_way_out(self):
        def doc(text_before):
            d = Document()
            lines_of(d, 12 + text_before, 24)
            self.chain(d, 18)
            return d
        self.assertTrue(any("pasa entero a la página siguiente" in p for p in problems(doc(0))))
        self.assertEqual(problems(doc(15)), [])   # real text before it: the block moves whole and fills nothing

    def test_lonestart_way_out(self):
        """Nota 13: one or two lines that start a paragraph stay alone at the foot of a page while their continuation (the
        lead-in of a component) moves with it to the next page. Way out: keep the short start with its continuation."""
        def doc(kept, heading=False):
            d = Document()
            lines_of(d, 22 if heading else 24, 24)
            if heading:
                exact(d.add_paragraph("relleno"), 26)   # the heading travels too: the gap it leaves stays under 15%
                h = exact(d.add_paragraph("Las fases"), 24)
                h.paragraph_format.keep_with_next = h.paragraph_format.keep_together = True
            head = exact(d.add_paragraph("Las fases del proceso."), 24)
            head.paragraph_format.keep_with_next = head.paragraph_format.keep_together = kept
            for k, text in enumerate(("El proceso tiene estas fases:", "Fase 1", "Fase 2", "Fase 3")):
                p = exact(d.add_paragraph(text), 24)
                p.paragraph_format.keep_with_next = k < 3
                p.paragraph_format.keep_together = True
            return d
        for heading in (False, True):
            found = [p for p in problems(doc(False, heading)) if "queda solo al pie" in p]
            self.assertEqual(len(found), 1, found)
            self.assertIn("«Las fases del proceso.»", found[0])
            self.assertEqual(problems(doc(True, heading)), [])   # kept with its continuation: it moves along

    def test_a_short_paragraph_that_does_not_continue_in_the_next_block_is_not_a_lone_start(self):
        """Not a start and its continuation: a block without a lead-in, or the last (indented) option of a question
        before the next numbered question (release check, 2026-11-10: the exams' «(     ) Tradición.»)."""
        def doc(lead_in, option):
            d = Document()
            lines_of(d, 24, 24)
            short = exact(d.add_paragraph("(     ) Tradición." if option else "Fin del tema anterior."), 24)
            if option:
                short.paragraph_format.left_indent = Inches(0.35)
            for k in range(4):
                p = exact(d.add_paragraph("3. Elemento de un proyecto:" if k == 0 and lead_in else f"Bloque {k}"), 24)
                p.paragraph_format.keep_with_next = k < 3
                p.paragraph_format.keep_together = True
            return d
        self.assertFalse(any("queda solo al pie" in p for p in problems(doc(False, False))))
        self.assertFalse(any("queda solo al pie" in p for p in problems(doc(True, True))))
        self.assertTrue(any("queda solo al pie" in p for p in problems(doc(True, False))))   # same format: it is one

    def test_glued_way_out(self):
        def doc(after):
            d = Document()
            exact(d.add_paragraph("Complete la tabla:"), 14, after=after)
            t = d.add_table(rows=2, cols=2)
            t.style = "Table Grid"
            exact(d.add_paragraph("Texto después"), 14, before=12)
            return d
        self.assertTrue(any("pegado al texto de arriba" in p for p in problems(doc(0))))
        self.assertFalse(any("pegado" in p for p in problems(doc(12))))   # TABLE_AIR, as the generators leave

    def test_glued2_way_out(self):
        def doc(spacer):
            d = Document()
            d.add_table(rows=1, cols=1).style = "Table Grid"
            if spacer:
                exact(d.add_paragraph(""), 12)
            d.add_table(rows=1, cols=1).style = "Table Grid"
            return d
        self.assertTrue(any("dos componentes pegados" in p for p in problems(doc(False))))
        self.assertFalse(any("dos componentes pegados" in p for p in problems(doc(True))))

    def rubric_doc(self, criterion):
        import practice_docx
        d = practice_docx.base_document()
        practice_docx.rubric_table(d, [("1.1. Datos", [criterion, "Escribe correctamente de 1 a 2 datos.",
                                                       "No escribe ningún dato o todos son erróneos."])], 3)
        return d

    def test_ambig_way_out(self):
        self.assertTrue(any("criterio ambiguo" in p for p in problems(self.rubric_doc("Escribe la mayoría de los datos."), "practica")))
        self.assertFalse(any("criterio ambiguo" in p for p in problems(self.rubric_doc("Escribe correctamente los 3 datos."), "practica")))

    def test_fixedcol_way_out(self):
        d = Document()
        t = d.add_table(rows=2, cols=2)
        t.rows[0].cells[0].text = "Aspectos para evaluar"
        self.assertTrue(any("columnas fijas" in p for p in problems(d, "practica")))
        self.assertFalse(any("columnas fijas" in p for p in problems(self.rubric_doc("Escribe correctamente los 3 datos."), "practica")))

    def test_cutword_way_out(self):
        def doc(width):
            d = Document()
            t = d.add_table(rows=1, cols=2)
            t.autofit = False
            for c, w in zip(t.rows[0].cells, (width, 6.5 - width)):
                c.width = Inches(w)
            t.rows[0].cells[0].text = "Financiamiento"
            return d
        self.assertTrue(any("palabra cortada" in p for p in problems(doc(0.6))))
        self.assertFalse(any("palabra cortada" in p for p in problems(doc(1.6))))   # the column as wide as its word

    def test_wide_way_out(self):
        from word_components import Kit
        d = Document()
        t = d.add_table(rows=1, cols=1)
        t._tbl.tblGrid.findall("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}gridCol")[0].set(
            "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}w", str(20 * 72 * 12))
        self.assertTrue(any("pulgadas de ancho" in p for p in problems(d)))
        d = Document()
        Kit(d).table(d.add_paragraph()._p, ["Elemento", "Uso"], [["Router", "Conecta la red"]])
        self.assertFalse(any("pulgadas de ancho" in p for p in problems(d)))


class WordContent(unittest.TestCase):
    """The text controls of every document (content_checks.py and the language marks)."""

    def test_total_way_out(self):
        def doc(total):
            d = Document()
            rows = [["Parte", "Puntos"], ["Selección", "10"], ["Casos", "5"]] + ([["Total", "15"]] if total else [])
            t = d.add_table(rows=len(rows), cols=2)
            for r, vals in zip(t.rows, rows):
                for c, v in zip(r.cells, vals):
                    c.text = v
            return d
        self.assertTrue(any("«Total»" in p for p in cc.table_rules(doc(False))))
        self.assertFalse(any("«Total»" in p for p in cc.table_rules(doc(True))))

    def test_geo_way_out(self):
        self.assertTrue(cc.geography(["Una soda en Cartago vende almuerzos."]))
        self.assertEqual(cc.geography(["Una soda de un barrio vende almuerzos."]), [])
        # The outcome's own subject (creator, 2026-12-07): the regions of a tourism outcome pass with --subject-places.
        self.assertEqual(cc.geography(["1. Región Chorotega", "2. Region Brunca"],
                                      ["Región Chorotega", "Región Brunca"]), [])

    def test_the_unit_book_is_another_document(self):
        """Creator, nota 73: the Antología under another name («el libro de la unidad») is refused too."""
        import way_outs
        found = cc.other_documents(["Material de apoyo: el libro de la unidad y los apuntes de clase."])
        self.assertEqual(len(found), 1)
        self.assertEqual(way_outs.of_finding(found[0]), "otherdoc")
        self.assertEqual(cc.other_documents(["Material de apoyo: los apuntes de clase."]), [])
        self.assertEqual(cc.other_documents(["Busque el libro de cocina de la biblioteca."]), [])

    def test_presenttime_way_out(self):
        """Nota 75 and creator, 2026-12-08: a practice's presentation always lasts 5 minutes («en prácticas siempre serán
        exposiciones de 5 minutos, hardcodeado»), a project's 5 or 10, and one document gives one time: another time,
        or two different times, is refused; removing the AI's time passes."""
        import way_outs
        tmp = Path(tempfile.mkdtemp())
        cases = {"Práctica 1 RA1 - Mercado.docx": (["Presenten el cartel al grupo en 10 minutos.",
                                                    "Cada estudiante expone durante quince minutos."],
                                                   "siempre 5 minutos",
                                                   ["Presenten el cartel al grupo. Tiempo de exposición: 5 minutos.",
                                                    "Lean el caso durante 15 minutos y respondan."]),
                 "Proyecto Grupo 1 - Mercado.docx": (["Presenten el cartel al grupo en 2 minutos.",
                                                      "Cada grupo expone durante quince minutos."],
                                                     "lleva 5 o 10 minutos",
                                                     ["Cada grupo tiene 10 minutos para exponer.",
                                                      "Cada grupo expone durante cinco minutos."])}
        for name, (bads, why, goods) in cases.items():
            for text in bads:
                with self.subTest(document=name, text=text):
                    d = Document()
                    d.add_paragraph(text)
                    d.save(str(tmp / name))
                    found = [f for f in cc.check(tmp / name) if way_outs.of_finding(f) == "presenttime"]
                    self.assertEqual(len(found), 1, cc.check(tmp / name))
                    self.assertIn(why, found[0])
            for text in goods:
                d = Document()
                d.add_paragraph(text)
                d.save(str(tmp / name))
                self.assertFalse([f for f in cc.check(tmp / name) if way_outs.of_finding(f) == "presenttime"], text)
        # The program's time and a different one in the AI's text contradict each other.
        d = Document()
        d.add_paragraph("Tiempo de exposición. Cada grupo tiene 5 minutos para exponer.")
        d.add_paragraph("Expongan su campaña en 10 minutos.")
        d.save(str(tmp / "Proyecto Grupo 1 - Mercado.docx"))
        found = [f for f in cc.check(tmp / "Proyecto Grupo 1 - Mercado.docx") if way_outs.of_finding(f) == "presenttime"]
        self.assertEqual(len(found), 1)
        self.assertIn("un solo tiempo", found[0])
        self.assertIn("quite el otro", found[0])

    def test_the_program_writes_a_practice_presentation_time(self):
        """Creator, 2026-12-08: a practice item that asks for a presentation («exposicion»: true) gets the program's
        «Tiempo de exposición: 5 minutos.» after its statement; an item without it is printed as written."""
        import practice_docx
        item = {"pregunta": "Presenten su cartel al grupo.", "exposicion": True}
        self.assertEqual(practice_docx.statement(item), "Presenten su cartel al grupo. Tiempo de exposición: 5 minutos.")
        self.assertEqual(practice_docx.statement({"pregunta": "Escriba tres datos."}), "Escriba tres datos.")

    def test_only_a_time_attached_to_presenting_counts(self):
        """Recheck of nota 75's control: the minutes must belong to the act of presenting; a case's data, reading,
        preparing or a written answer pass, and a range, «min», a decimal or «y medio» are refused."""
        bad = ["Cada grupo presenta de 3 a 5 minutos.", "Presenten entre 5 y 10 minutos.", "Expongan su trabajo en 7 min.",
               "Presenten en 2,5 minutos.", "Presenten en cinco minutos y medio.", "Expongan durante veinticinco minutos.",
               "Presentación: tiempo de 3 minutos por grupo.", "Las dos presentaciones de 3 minutos cada una.",
               "Tienen 3 minutos para exponer.", "Tiempo de exposición: 15 minutos.", "Presenten en 1 hora."]
        good = ["Presenten sus respuestas por escrito en 30 minutos.",
                "Lean el caso durante 15 minutos y presenten sus respuestas.",
                "Prepare su exposición en 15 minutos y expóngala en 5 minutos.",
                "Tiempo: 30 minutos (presentación del producto incluida).",
                "El caso presenta una cafetería donde cada pedido tarda 15 minutos en llegar.",
                "El negocio presenta pérdidas durante 3 minutos al día.",
                "La presentación del producto dura en la tienda 20 minutos.",
                "Cada estudiante presenta en 5 minutos, y 3 minutos más para preguntas."]
        for text in bad:
            self.assertTrue(cc.presentation_time([text]), text)
        for text in good:
            self.assertEqual(cc.presentation_time([text]), [], text)

    def test_no_document_names_another(self):
        """Creator, nota 73: «nunca debe mencionar la antología ni el resumen ni NADA!»: «Antología» is refused in
        every document but the Antología itself; the way out (remove the mention) passes."""
        import way_outs
        from pptx import Presentation
        tmp = Path(tempfile.mkdtemp())
        for name in ("Práctica RA1.docx", "Examen.docx", "Resumen RA1.docx", "Proyecto Grupo 1.docx"):
            with self.subTest(document=name):
                d = Document()
                d.add_paragraph("Lean el caso completo y respondan con la antología de la unidad.")
                d.save(str(tmp / name))
                found = [f for f in cc.check(tmp / name) if f.startswith("menciona otro documento")]
                self.assertEqual(len(found), 1)
                self.assertEqual(way_outs.of_finding(found[0]), "otherdoc")
                d = Document()
                d.add_paragraph("Lean el caso completo y respondan en esta hoja.")
                d.save(str(tmp / name))
                self.assertFalse([f for f in cc.check(tmp / name) if f.startswith("menciona otro documento")])
        d = Document()
        d.add_paragraph("Antología de Modelos de negocios")
        d.save(str(tmp / "Antología RA1.docx"))
        self.assertFalse([f for f in cc.check(tmp / "Antología RA1.docx") if f.startswith("menciona otro documento")])
        d.save(str(tmp / "Plan de práctica pedagógica.docx"))
        self.assertFalse([f for f in cc.check(tmp / "Plan de práctica pedagógica.docx")
                          if f.startswith("menciona otro documento")])
        prs = Presentation()
        sl = prs.slides.add_slide(prs.slide_layouts[5])
        sl.shapes.title.text = "Repaso de las ANTOLOGÍAS"
        prs.save(str(tmp / "Presentación.pptx"))
        self.assertTrue([f for f in cc.check(tmp / "Presentación.pptx") if f.startswith("menciona otro documento")])
        shutil.rmtree(tmp, ignore_errors=True)

    def test_md_way_out(self):
        self.assertTrue(cc.markdown(["El **router** conecta la red."]))
        self.assertEqual(cc.markdown(["El router conecta la red."]), [])

    def test_foreign_way_out(self):
        import deliver
        import language
        d = Document()
        p = d.add_paragraph("Hola")
        p.runs[0]._r.get_or_add_rPr().append(
            __import__("docx.oxml", fromlist=["parse_xml"]).parse_xml(
                '<w:lang xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" w:val="en-US"/>'))
        path = save(d)
        self.assertTrue(deliver._language(path))
        language.spanish(path)
        self.assertEqual(deliver._language(path), [])

    def test_nofonts_way_out(self):
        import deliver
        from pptx import Presentation
        path = Path(tempfile.mkdtemp()) / "deck.pptx"
        Presentation().save(path)
        with self.assertRaises(SystemExit):
            deliver.problems(path, "presentacion")
        self.assertIsInstance(deliver.problems(path, "presentacion", fonts="/System/Library/Fonts/Supplemental"), list)


FONTS = Path("/System/Library/Fonts/Supplemental")


@unittest.skipUnless(ARIAL.exists(), "the deck checks measure text with the macOS Arial files")
class DeckChecks(unittest.TestCase):
    """The deck controls of the delivery gate that had no way-out test (pptx_checks.py)."""

    def setUp(self):
        import pptx_checks
        pptx_checks.use_fonts(FONTS)
        self.c = pptx_checks

    def test_fit_way_out(self):
        from test_deck_checks import deck, slide, text
        def prs(h):
            p = deck()
            text(slide(p), "Explicación", "Una buena atención hace que el cliente vuelva y recomiende el negocio a otras "
                                          "personas de su comunidad.", 72, 200, 400, h)
            return p
        self.assertTrue(self.c.check_fit(prs(20)))
        self.assertEqual(self.c.check_fit(prs(200)), [])   # the box enlarged, the text and its size unchanged

    def test_minsize_way_out(self):
        from test_deck_checks import deck, slide, text
        def prs(size):
            p = deck()
            text(slide(p), "Explicación", "Texto de contenido.", 72, 200, 800, 80, size)
            return p
        self.assertTrue(self.c.check_font_sizes(prs(12)))
        self.assertEqual(self.c.check_font_sizes(prs(20)), [])

    def test_overlap_way_out(self):
        from test_deck_checks import box, deck, slide
        def prs(x2):
            p = deck()
            sl = slide(p)
            box(sl, "Tarjeta 1", 72, 200, 400, 200)
            box(sl, "Tarjeta 2", x2, 200, 400, 200)
            return p
        self.assertTrue(self.c.check_overlap(prs(300)))
        self.assertEqual(self.c.check_overlap(prs(520)), [])   # moved apart, inside the slide

    def test_centring_way_out(self):
        from pptx.enum.text import MSO_ANCHOR
        from test_deck_checks import box, deck, slide, text
        def prs(anchored):
            p = deck()
            sl = slide(p)
            box(sl, "Tarjeta", 72, 200, 400, 200)
            t = text(sl, "Texto de la tarjeta", "Escuchar", 92, 210 if not anchored else 220, 360, 160)
            if anchored:   # what the engine's center_ink leaves: middle anchor, equal margins
                t.text_frame.vertical_anchor = MSO_ANCHOR.MIDDLE
            return p
        self.assertTrue(self.c.check_centering(prs(False)))
        self.assertEqual(self.c.check_centering(prs(True)), [])

    def test_pills_way_out(self):
        from test_deck_checks import box, deck, slide
        def prs(inset):
            p = deck()
            sl = slide(p)
            box(sl, "~Pantalla", 100, 100, 600, 400)
            box(sl, "Fondo de etiqueta", 100 + inset, 100 + inset, 200, 40)
            return p
        self.assertTrue(self.c.check_pills_inset(prs(4)))
        self.assertEqual(self.c.check_pills_inset(prs(16)), [])

    def test_scope_way_out(self):
        self.assertTrue(self.c.check_scope(["El servidor DNS traduce nombres."], ["DNS"]))
        self.assertEqual(self.c.check_scope(["Internet conecta computadoras."], ["DNS"]), [])

    def engine_deck(self):
        import pptx_engine as m
        from test_pptx_engine import Design
        Design.setUp(self)
        deck = m.Deck()
        sl = m.Sl(deck, {"key": "prueba", "tipo": "contenido", "ra": 1, "recursos": []}, 1)
        sl.title("Una diapositiva de prueba")
        a, _ = m.text(sl.sh, 72, 200, 500, [m.body("Primer bloque")], name="Bloque A")
        b, _ = m.text(sl.sh, 72, 300, 500, [m.body("Segundo bloque")], name="Bloque B")
        sl.click(a)
        sl.click(b)
        sl.finalize(auto=1)
        out = Path(tempfile.mkdtemp()) / "d.pptx"
        deck.prs.save(out)
        return out

    def test_a_damaged_package_is_a_gate_finding(self):
        good = self.engine_deck()
        bad = good.parent / "bad.pptx"
        bad.write_bytes(good.read_bytes()[: len(good.read_bytes()) // 2])
        report = dict(self.c.deck_report(bad, FONTS))   # a finding of the gate, never a traceback
        self.assertTrue(report["Paquete que no está como lo escribe Office"])
        self.assertNotIn("Paquete que no está como lo escribe Office", dict(self.c.deck_report(good, FONTS)))

    def test_withprev_way_out(self):
        import zipfile
        good = self.engine_deck()
        self.assertEqual([m["with_prev"] for m in self.c.motion_report(good)], [0])
        bad = good.parent / "bad.pptx"
        with zipfile.ZipFile(good) as zin, zipfile.ZipFile(bad, "w") as zout:
            for n in zin.namelist():
                data = zin.read(n)
                if n == "ppt/slides/slide1.xml":
                    data = data.replace(b'nodeType="afterEffect"', b'nodeType="withEffect"', 1)
                zout.writestr(n, data)
        self.assertEqual([m["with_prev"] for m in self.c.motion_report(bad)], [1])

    def test_zip_way_out(self):
        good = self.engine_deck()
        self.assertTrue(self.c.package_ok(good))
        bad = good.parent / "bad.pptx"
        bad.write_bytes(good.read_bytes()[: len(good.read_bytes()) // 2])
        with self.assertRaises(Exception):
            self.c.package_ok(bad)


@unittest.skipUnless((FONTS / "Arial.ttf").exists(), "measured with the macOS Arial files")
class DeckBuild(unittest.TestCase):
    """The refusals of presentation_pptx.build: the slide's builder against its plan, and the engine's own refusals
    while it finalizes (once tracebacks, census of note 104)."""

    def setUp(self):
        import pptx_engine as m
        from test_pptx_engine import Design
        Design.setUp(self)
        self.m = m
        self.out = Path(tempfile.mkdtemp()) / "d.pptx"
        self.slides = [dict(key="uno", tipo="contenido", titulo="Uno", pasos=["auto", "clic"], ra=1, recursos=[])]

    def build(self, builder):
        import presentation_pptx
        return presentation_pptx.build(self.slides, {"uno": builder}, self.out)

    def blocks(self, sl):
        a, _ = self.m.text(sl.sh, 72, 200, 500, [self.m.body("Primer bloque")], name="Bloque A")
        b, _ = self.m.text(sl.sh, 72, 300, 500, [self.m.body("Segundo bloque")], name="Bloque B")
        return a, b

    def test_esteps_way_out(self):
        def short(sl, c):
            sl.title(c["titulo"])
            sl.click(self.blocks(sl)[0])
        with self.assertRaises(SystemExit) as refused:
            self.build(short)
        self.assertIn("1 pasos construidos, el plan tiene 2", str(refused.exception))

        def full(sl, c):   # one step per word of «pasos», as the plan says
            sl.title(c["titulo"])
            a, b = self.blocks(sl)
            sl.click(a)
            sl.click(b)
        self.build(full)
        self.assertTrue(self.out.is_file())

    def checks(self):
        import pptx_checks
        from pptx import Presentation
        return pptx_checks, Presentation(str(self.out))

    def test_plan_way_out(self):
        def two(sl, c):
            sl.title(c["titulo"])
            a, b = self.blocks(sl)
            sl.click(a)
            sl.click(b)
        self.build(two)
        c, prs = self.checks()
        self.assertEqual(c.check_build_plan(prs), [])
        # the animation edited by hand: «Bloque B», planned «clic», now enters with the opening
        import pptx_engine
        slide = prs.slides[0]
        shapes = {sh.name: sh for sh in slide.shapes}
        timing = slide._element.find("{http://schemas.openxmlformats.org/presentationml/2006/main}timing")
        timing.getparent().remove(timing)
        opening = [sh for sh in slide.shapes if sh.name != "Bloque B"]
        pptx_engine.add_builds(slide, [dict(trig="auto", kind=None, shapes=opening + [shapes["Bloque B"]])])
        self.assertEqual([(f[1], f[2]) for f in c.check_build_plan(prs)],
                         [("Bloque B", "el plan le da su propio clic y no lo tiene")])
        # the way out: rebuild the slide with the engine from its «pasos», never edit the animation by hand
        self.out.unlink()
        self.build(two)
        c, prs = self.checks()
        self.assertEqual(c.check_build_plan(prs), [])

    def scheme(self, sl, below):
        from pptx_pieces import link
        m = self.m
        centre, _ = m.text(sl.sh, 560, 300, 160, [m.body("Centro")], h=60, name="Centro")
        cards = [m.text(sl.sh, x, y, 160, [m.body(t)], h=60, name=t)[0]
                 for x, y, t in ((200, 300, "Izquierda"), (920, 300, "Derecha"), (560, 360 + below, "Abajo"))]
        return centre, cards, [link(sl, centre, card) for card in cards]

    def test_hub_way_out(self):
        self.slides = [dict(key="uno", tipo="contenido", titulo="Uno", pasos=["auto", "clic", "clic", "clic"], ra=1,
                            recursos=[])]

        def centre_last(sl, c):
            sl.title(c["titulo"])
            centre, cards, lines = self.scheme(sl, below=260)
            sl.click(lines[0], cards[0])
            sl.click(lines[1], cards[1])
            sl.click(lines[2], cards[2])
            sl.click(centre)
        self.build(centre_last)
        c, prs = self.checks()
        self.assertEqual([f[2] for f in c.check_hub_first(prs)], [
            "el centro entra después de «Izquierda»: entra primero, y enseguida la primera tarjeta",
            "las líneas hacia el centro son de distinto largo: iguales, o ninguna"])

        # the way out: the centre first in the plan, the first card right after it («tras»), lines of one length
        self.slides[0]["pasos"] = ["auto", "tras", "clic", "clic"]

        def centre_first(sl, c):
            sl.title(c["titulo"])
            centre, cards, lines = self.scheme(sl, below=200)
            sl.click(centre)
            sl.click(lines[0], cards[0])
            sl.click(lines[1], cards[1])
            sl.click(lines[2], cards[2])
        self.out.unlink()
        self.build(centre_first)
        c, prs = self.checks()
        self.assertEqual(c.check_hub_first(prs), [])
        self.assertEqual(c.check_build_plan(prs), [])

    def test_eanim_way_out(self):
        def inner(sl, c):
            sl.title(c["titulo"])
            a, _ = self.blocks(sl)
            g = self.m.group(sl.sh, "Grupo")
            part, _ = self.m.text(g.shapes, 72, 400, 300, [self.m.body("Dentro del grupo")], name="Parte")
            sl.click(a)
            sl.click(part)
        with self.assertRaises(SystemExit) as refused:
            self.build(inner)
        self.assertIn("Diapositiva 1 (uno)", str(refused.exception))
        self.assertIn("no es de nivel superior", str(refused.exception))

        def top(sl, c):   # the group itself, the top-level shape, listed once
            sl.title(c["titulo"])
            a, _ = self.blocks(sl)
            g = self.m.group(sl.sh, "Grupo")
            self.m.text(g.shapes, 72, 400, 300, [self.m.body("Dentro del grupo")], name="Parte")
            sl.click(a)
            sl.click(g)
        self.build(top)
        self.assertTrue(self.out.is_file())

        def unlisted(sl, c):   # «Nota», a text no step lists, would ride in the click of «Bloque B»
            sl.title(c["titulo"])
            a, b = self.blocks(sl)
            sl.click(a)
            sl.click(b)
            self.m.text(sl.sh, 72, 400, 500, [self.m.body("Una nota sin paso")], name="Nota")
        self.out.unlink()
        with self.assertRaises(SystemExit) as refused:
            self.build(unlisted)
        self.assertIn("«Nota»: texto sin paso", str(refused.exception))

        def listed(sl, c):     # the way out: the text goes in the step it belongs to
            sl.title(c["titulo"])
            a, b = self.blocks(sl)
            note, _ = self.m.text(sl.sh, 72, 400, 500, [self.m.body("Una nota sin paso")], name="Nota")
            sl.click(a)
            sl.click(b, note)
        self.build(listed)
        self.assertTrue(self.out.is_file())


@unittest.skipUnless(ARIAL.exists(), "the page model measures text with the macOS Arial files")
class DeckFormat(unittest.TestCase):
    """The format controls of group 4c (notes 12, 13, 19, 20, 30, 48, 52 and 71 of the beta test): each refused case,
    then its way out applied, and the result passes."""

    def setUp(self):
        import pptx_checks
        import pptx_engine as m
        import pptx_pieces
        from test_pptx_engine import Design
        Design.setUp(self)
        self.m, self.p, self.c = m, pptx_pieces, pptx_checks

    def slide(self, resources="ra:1; tarjetas:banda"):
        from test_deck_checks import deck, slide
        prs = deck()
        sl = slide(prs)
        sl._element.find("{http://schemas.openxmlformats.org/presentationml/2006/main}cSld").set("name", "recursos: " + resources)
        return prs, type("S", (), {"sh": sl.shapes})()

    def test_label_centring_way_out(self):
        lk = self.p.look(fill="FFE0B2")
        prs, sl = self.slide()
        g = self.m.group(sl.sh, "Etiqueta")      # by hand: the label at the top of its chip
        self.m.box(g.shapes, 100, 100, 220, 60, "round", fill="FFE0B2", name="Etiqueta: fondo")
        self.m.text(g.shapes, 100, 100, 220, [self.m.body("Producción", align="c")], h=60, anchor="t", name="Etiqueta: texto")
        self.assertTrue([f for f in self.c.check_label_centering(prs) if "Producción" in f[2]])
        prs, sl = self.slide()
        self.p.chip(sl, "Producción", 100, 100, lk)
        self.assertEqual(self.c.check_label_centering(prs), [])

    def test_chip_way_out(self):
        lk = self.p.look(fill="FFE0B2")
        prs, sl = self.slide()
        for label, w in (("", None), ("Resolución de problemas", 60)):
            with self.assertRaises(ValueError):
                self.p.chip(sl, label, 100, 100, lk, w=w)
        _, w, h = self.p.chip(sl, "Resolución de problemas", 100, 100, lk)
        self.assertGreater(w, 60)

    def test_bottom_margin_way_out(self):
        def card(height):
            prs, sl = self.slide()
            self.m.box(sl.sh, 72, 150, 1136, height, "round", fill="FFE0B2", name="Tarjeta")
            return prs
        self.assertIn("reparta", self.c.check_bottom_margin(card(450))[0][2])      # ends at 600: a wide empty foot
        self.assertIn("pegado", self.c.check_bottom_margin(card(560))[0][2])       # ends at 710: on the edge
        self.assertEqual(self.c.check_bottom_margin(card(546)), [])                 # ends 24 px above the edge

    def test_text_foot_way_out(self):
        prs, sl = self.slide()
        self.m.text(sl.sh, 72, 150, 600, [self.m.body("Dos ideas cortas para empezar")], h=200, anchor="t", name="Texto")
        self.assertTrue(self.c.check_text_foot(prs))
        prs, sl = self.slide()
        self.m.text(sl.sh, 72, 150, 600, [self.m.body("Dos ideas cortas para empezar")], anchor="t", name="Texto")
        self.assertEqual(self.c.check_text_foot(prs), [])

    def test_foreign_shape_way_out(self):
        lk = self.p.look(fill="FFE0B2")
        prs, sl = self.slide()
        from pptx.enum.shapes import MSO_SHAPE
        sl.sh.add_shape(MSO_SHAPE.ROUNDED_RECTANGULAR_CALLOUT, *(v * self.m.PX for v in (100, 100, 400, 120))).name = "Se indica"
        self.assertTrue(self.c.check_foreign_shapes(prs))
        prs, sl = self.slide()
        self.p.cards(sl, ["Se indica: el nombre del curso"], 100, 100, 400, lk)
        self.assertEqual(self.c.check_foreign_shapes(prs), [])

    def test_arrow_pairs_way_out(self):
        lk = self.p.look(fill="FFE0B2")
        def row(joined):
            prs, sl = self.slide()
            made, _ = self.p.cards(sl, ["Abrir el local", "Facturar", "Contratar personal"], 72, 200, 1136, lk, gap=80)
            shapes = [list(g.shapes)[0] for g in made]
            for a, b in list(zip(shapes, shapes[1:]))[:joined]:
                self.p.link(sl, a, b)
            return prs
        self.assertTrue(self.c.check_arrow_pairs(row(1)))
        self.assertEqual(self.c.check_arrow_pairs(row(2)), [])
        self.assertEqual(self.c.check_arrow_pairs(row(0)), [])

    def test_spread_way_out(self):
        prs, sl = self.slide()
        a, _ = self.m.text(sl.sh, 72, 150, 600, [self.m.body("Primera fila")], anchor="t", name="Fila 1")
        b = self.m.box(sl.sh, 72, 260, 1136, 200, "round", fill="FFE0B2", name="Fila 2")
        with self.assertRaises(ValueError):
            self.m.spread([[a]])
        self.m.spread([[a], [b]])
        self.assertEqual(round((b.top + b.height) / self.m.PX), 720 - self.m.FOOT_MARGIN)
        self.assertEqual(self.c.check_bottom_margin(prs), [])


class PracticeBuild(unittest.TestCase):
    """The practice generator's refusals that had no way-out test (practice_docx.py)."""

    def setUp(self):
        import practice_docx
        from test_practice_checks import ROW, SPEC, long_spec
        self.p, self.SPEC, self.long_spec, self.ROW = practice_docx, SPEC, long_spec, ROW
        self.out = Path(tempfile.mkdtemp()) / "out.docx"

    def fitted(self, spec):
        import contextlib
        import copy
        import io
        with contextlib.redirect_stdout(io.StringIO()):
            return self.p.build_fitted(copy.deepcopy(spec), str(self.out))

    def test_sametable_way_out(self):
        import copy
        table = {"encabezados": ["Letra", "Idea"], "filas": [["S", ""]], "anchos": [3.4, 3.4], "escribe": {"Idea": "frase"}}
        s = copy.deepcopy(self.SPEC)
        for item in s["partes"][0]["items"]:
            item.pop("lineas")
            item["tabla"] = copy.deepcopy(table)
        self.assertTrue(any("misma tabla" in why for _, why in self.p.check_practice(s)))
        one, two = s["partes"][0]["items"]
        one["tabla"]["filas"] += two["tabla"]["filas"]      # joined in one table, graded by parts
        one["rubrica_grupos"] = [{"aspecto": one.pop("aspecto"), "rubrica": one.pop("rubrica")},
                                 {"aspecto": two["aspecto"], "rubrica": two["rubrica"]}]
        s["partes"][0]["items"] = [one]
        self.assertEqual(self.p.check_practice(s), [])

    def test_key_way_out(self):
        import copy
        s = copy.deepcopy(self.SPEC)
        del s["colegio"]
        with self.assertRaises(SystemExit):
            self.p.build(copy.deepcopy(s), str(self.out))
        s["colegio"] = self.SPEC["colegio"]   # taken from the teacher's profile
        self.assertEqual(self.fitted(s), 1.0)

    def test_cells_way_out(self):
        s = self.long_spec(entries=6)
        s["partes"][0]["items"][0]["tabla"]["filas"] = [[]]     # 3 cells for 6 entries
        with self.assertRaises(SystemExit) as refused:
            self.p.build(s, str(self.out))
        self.assertIn("3 casillas para 6 elementos", str(refused.exception))   # a refusal, never a traceback
        self.assertIn("agregue filas", str(refused.exception))
        self.assertIsInstance(self.fitted(self.long_spec(entries=6)), float)   # as many rows as the list needs

    def test_rubricfit_way_out(self):
        doc = self.p.base_document()
        long = "Escribe correctamente " + "cada uno de los datos pedidos en el punto " * 6
        rows = [(f"1.{k}. Datos", [long, "Escribe correctamente de 1 a 2 datos.", "No escribe ningún dato."]) for k in range(1, 26)]
        with self.assertRaises(SystemExit):
            self.p.rubric_table(doc, rows, 75)
        short = [(f"1.{k}. Datos", ["Escribe correctamente los 3 datos.", "Escribe correctamente de 1 a 2 datos.",
                                     "No escribe ningún dato o todos son erróneos."]) for k in range(1, 7)]
        self.assertIsNotNone(self.p.rubric_table(self.p.base_document(), short, 18))   # graded together, shorter

    def test_lone_way_out(self):
        import copy
        s = copy.deepcopy(self.SPEC)
        # a frame to build fills the page (8 answer lines did before nota 73 set the ceiling at 5)
        s["partes"][0]["items"][0].pop("lineas", None)
        s["partes"][0]["items"][0]["construir"] = 2.8
        with self.assertRaises(SystemExit) as raised:
            self.fitted(s)
        self.assertIn("queda solo", str(raised.exception))
        s["partes"][0]["items"] = s["partes"][0]["items"][:1]   # the lone exercise removed with its rubric row
        self.assertIsInstance(self.fitted(s), float)

    def test_rowsfit_way_out(self):
        s = self.long_spec(rows=15)
        with self.assertRaises(SystemExit) as raised:
            self.fitted(s)
        k = int(re.search(r"entran (\d+) de", str(raised.exception)).group(1))
        s["partes"][0]["items"][0]["tabla"]["filas"] = s["partes"][0]["items"][0]["tabla"]["filas"][:k]
        self.assertIsInstance(self.fitted(s), float)

    def test_nofit_way_out(self):
        import copy
        s = copy.deepcopy(self.SPEC)
        item = s["partes"][0]["items"][1]
        item.pop("lineas")
        item["construir"] = 9.5   # a frame taller than what is left of any page
        with self.assertRaises(SystemExit):
            self.fitted(s)
        item["construir"] = 1.5   # a frame that fits where the item starts
        self.assertIsInstance(self.fitted(s), float)


@unittest.skipUnless(ARIAL.exists(), "the deck engine measures text with the macOS Arial files")
class EngineTitle(unittest.TestCase):
    def test_etitle_way_out(self):
        import pptx_engine as m
        from test_pptx_engine import Design
        Design.setUp(self)
        sl = m.Sl(m.Deck(), {"key": "prueba", "tipo": "contenido", "ra": 1, "recursos": []}, 1)
        with self.assertRaises(ValueError):
            sl.title("Un título tan largo que no entra en dos líneas a ningún tamaño de título " * 3)
        sl.title("Un título que entra")   # shortened to two lines at the title size


def run(script, *args):
    import subprocess
    return subprocess.run([sys.executable, str(SCRIPTS / script), *map(str, args)], capture_output=True, text=True)


PROJECT = {
    "colegio": "Colegio Técnico Profesional de Pavas", "docente": "Nombre del docente", "unidad": "Oportunidades de prueba",
    "modalidad": "grupos", "indicaciones": ["Lean las indicaciones de cada parte."],
    "partes": [{"tipo": "investigacion", "titulo": "Investigación",
                "intro": "En esta parte el grupo investiga qué necesita un negocio de {campo}.",
                "preguntas": [{"titulo": "Emprendimiento", "items": ["¿Qué trámites requiere un negocio de {campo}?"]}]}],
    "rubrica": [{"aspecto": "Investigación", "rubrica": ["Responde correctamente la pregunta guía.",
                                                         "Responde la pregunta guía con errores.",
                                                         "No responde la pregunta guía."]}],
    "grupos": [{"numero": 1, "tema": "Meriendas saludables", "descripcion": "Un negocio que vende meriendas.",
                "campo": "las meriendas saludables"}],
    "distribucion": {"integrantes": [3], "seccion": 3},
}


class ProjectShapes(unittest.TestCase):
    """S6 (creator, 2026-12-08): the project's shape comes from the approved proposal: a case per group (default), one
    topic for every group (questions of its own per group, «siempre la misma cantidad de preguntas»), or no case."""

    def problems(self, **changes):
        import copy
        import project_docx
        s = copy.deepcopy(PROJECT)
        s["distribucion"] = {"integrantes": [3, 3], "seccion": 6}
        s["grupos"] = [dict(PROJECT["grupos"][0], numero=1),
                       dict(PROJECT["grupos"][0], numero=2, tema="Repostería", campo="la repostería")]
        for key, value in changes.items():
            if key == "own":
                s["partes"][0]["preguntas_por_grupo"] = value
            elif key == "same_topic":
                s["grupos"][1].update(tema=s["grupos"][0]["tema"], campo=s["grupos"][0]["campo"])
            else:
                s[key] = value
        return project_docx.group_problems(s)

    def test_a_case_per_group_stays_the_default(self):
        self.assertEqual(self.problems(), [])
        self.assertTrue(any("mismo tema" in p for p in self.problems(same_topic=True)))

    def test_a_shared_topic_is_the_same_in_every_group(self):
        self.assertEqual(self.problems(asignacion="comun", same_topic=True), [])
        self.assertTrue(any("temas distintos" in p for p in self.problems(asignacion="comun")))

    def test_questions_per_group_only_with_a_shared_topic_and_the_same_count(self):
        one = [{"titulo": "A", "items": ["¿Uno?"]}]
        two = [{"titulo": "B", "items": ["¿Uno?", "¿Dos?"]}]
        self.assertEqual(self.problems(asignacion="comun", same_topic=True, own={"1": one, "2": one}), [])
        self.assertTrue(any("misma cantidad" in p for p in
                            self.problems(asignacion="comun", same_topic=True, own={"1": one, "2": two})))
        self.assertTrue(any("faltan las preguntas del grupo 2" in p for p in
                            self.problems(asignacion="comun", same_topic=True, own={"1": one})))
        self.assertTrue(any("preguntas por grupo" in p for p in self.problems(own={"1": one, "2": one})))

    def test_questions_for_a_group_that_does_not_exist_are_refused(self):
        one = [{"titulo": "A", "items": ["¿Uno?"]}]
        found = self.problems(asignacion="comun", same_topic=True, own={"1": one, "2": one, "3": one})
        self.assertTrue(any("grupo 3" in p and "no existe" in p for p in found), found)

    def test_a_group_without_its_topic_is_refused_when_the_project_has_cases(self):
        for shape in ("por_grupo", "comun"):
            import copy
            import project_docx
            s = copy.deepcopy(PROJECT)
            s["asignacion"] = shape
            s["grupos"][0]["tema"] = " "
            found = project_docx.group_problems(s)
            self.assertTrue(any("sin tema" in p for p in found), (shape, found))

    def test_no_case_leaves_no_field_to_fill_and_an_unknown_shape_is_refused(self):
        import project_docx
        self.assertTrue(any("{campo}" in p for p in self.problems(asignacion="sin_caso")))
        self.assertTrue(any("no existe" in p for p in self.problems(asignacion="mixto")))
        import copy
        s = copy.deepcopy(PROJECT)
        s["asignacion"] = "sin_caso"
        s["partes"][0]["intro"] = "En esta parte el grupo investiga cómo se organiza una feria."
        s["partes"][0]["preguntas"] = [{"titulo": "Feria", "items": ["¿Qué necesita una feria?"]}]
        s["grupos"] = [{"numero": 1}]
        self.assertEqual(project_docx.group_problems(s), [])


@unittest.skipUnless(ARIAL.exists(), "the page model measures text with the macOS Arial files")
class PracticePresentationTime(unittest.TestCase):
    def test_a_built_practice_carries_the_programs_time_and_refuses_another(self):
        """Creator, 2026-12-08: a real practice with «exposicion»: true prints «Tiempo de exposición: 5 minutos.», and
        the control lets the program's line pass; a different time the AI wrote in the statement is refused."""
        import copy
        import practice_docx
        import way_outs
        from test_practice_checks import SPEC
        tmp = Path(tempfile.mkdtemp())
        for statement, findings in (("Presenten su respuesta al grupo.", 0),
                                    ("Presenten su respuesta al grupo en 10 minutos.", 1)):
            with self.subTest(statement=statement):
                s = copy.deepcopy(SPEC)
                s["partes"][0]["items"][0].update({"pregunta": statement, "exposicion": True})
                out = tmp / "Práctica 1 RA1 - La soda.docx"
                practice_docx.build(s, str(out))
                text = " ".join(p.text for p in Document(str(out)).paragraphs)
                self.assertIn("Tiempo de exposición: 5 minutos.", text)
                found = [f for f in cc.check(out) if way_outs.of_finding(f) == "presenttime"]
                self.assertEqual(len(found), findings, found)


@unittest.skipUnless(ARIAL.exists(), "the page model measures text with the macOS Arial files")
class ProjectBuild(unittest.TestCase):
    def build(self, spec):
        import json
        tmp = Path(tempfile.mkdtemp())
        (tmp / "p.json").write_text(json.dumps(spec), encoding="utf-8")
        return run("project_docx.py", tmp / "p.json", tmp / "out"), tmp / "out"

    def test_the_program_always_writes_the_general_directions(self):
        # Creator, 2026-12-01: the AI never writes general directions, in the project either; the spec's are ignored
        import copy
        from docx import Document
        s = copy.deepcopy(PROJECT)
        s["indicaciones"] = ["Material de apoyo: la antología de la unidad."]
        r, out = self.build(s)
        self.assertEqual(r.returncode, 0, r.stderr)
        lines = [p.text for p in Document(str(next(out.glob("*.docx")))).paragraphs]
        start = lines.index("Indicaciones generales")
        self.assertEqual([t.lstrip("•\xa0 ") for t in lines[start + 2:start + 4]],
                         ["Lean con atención las indicaciones de cada parte antes de empezar.",
                          "Entreguen el trabajo en la fecha y hora establecidas; si lo entregan después, se revisará "
                          "de forma formativa."])
        self.assertNotIn("antología", " ".join(lines))
        s.pop("indicaciones")
        self.assertEqual(self.build(s)[0].returncode, 0)

    def test_the_program_writes_the_project_presentation_time(self):
        """Nota 75: the teacher's 5 or 10 minutes («minutos_exposicion») are written by the program in the presentation
        part; another value is refused, and a spec without it builds as before."""
        import copy
        from docx import Document
        s = copy.deepcopy(PROJECT)
        s["partes"].append({"tipo": "presentacion", "titulo": "Presentación",
                            "intro": "En esta parte el grupo presenta lo que investigó sobre {campo}."})
        s["rubrica"].append({"aspecto": "Exposición oral", "rubrica": ["Expone con claridad.", "Expone con dudas.",
                                                                       "No expone."]})
        s["minutos_exposicion"] = 10
        r, out = self.build(s)
        self.assertEqual(r.returncode, 0, r.stderr)
        text = " ".join(p.text for p in Document(str(next(out.glob("*.docx")))).paragraphs)
        self.assertIn("Tiempo de exposición. Cada grupo tiene 10 minutos para exponer.", text)
        s["minutos_exposicion"] = 12
        r, _ = self.build(s)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("Tiempo de exposición de «12» minutos", r.stderr)
        s.pop("minutos_exposicion")
        r, out = self.build(s)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("Tiempo de exposición", " ".join(p.text for p in Document(str(next(out.glob("*.docx")))).paragraphs))

    def test_the_product_is_its_own_part_and_the_presentation_comes_last(self):
        """Creator, 2026-12-09: the product (here a database) is a part of the project worth points, shown in the
        presentation, which comes last."""
        import copy
        from docx import Document
        s = copy.deepcopy(PROJECT)
        s["partes"] += [{"tipo": "presentacion", "titulo": "Presentación", "intro": "El grupo presenta su base de datos."},
                        {"tipo": "elaboracion", "titulo": "Base de datos", "intro": "El grupo crea la base de datos."}]
        r, out = self.build(s)
        self.assertEqual(r.returncode, 0, r.stderr)
        heads = [p.text for p in Document(str(next(out.glob("*.docx")))).paragraphs if p.text.startswith("Parte ")]
        self.assertEqual(heads, ["Parte 1 – Investigación", "Parte 2 – Base de datos", "Parte 3 – Presentación"])

    def test_a_project_without_a_case_and_one_with_a_shared_topic_build(self):
        """S6: a project may have no case (only «Grupo n») or one topic for every group, each group with its own
        questions."""
        import copy
        from docx import Document
        s = copy.deepcopy(PROJECT)
        s["asignacion"] = "sin_caso"
        s["partes"][0]["intro"] = "En esta parte el grupo investiga cómo se organiza una feria de emprendimiento."
        s["partes"][0]["preguntas"] = [{"titulo": "Emprendimiento", "items": ["¿Qué necesita una feria?"]}]
        s["grupos"] = [{"numero": 1}]
        r, out = self.build(s)
        self.assertEqual(r.returncode, 0, r.stderr)
        doc = out / "Proyecto Grupo 1.docx"
        self.assertTrue(doc.exists(), list(out.iterdir()))
        self.assertIn("Grupo 1", [p.text for p in Document(str(doc)).paragraphs])
        s = copy.deepcopy(PROJECT)
        s["asignacion"] = "comun"
        s["distribucion"] = {"integrantes": [3, 3], "seccion": 6}
        s["grupos"] = [dict(PROJECT["grupos"][0], numero=n) for n in (1, 2)]
        s["partes"][0]["preguntas_por_grupo"] = {
            "1": [{"titulo": "Clientes", "items": ["¿Quiénes compran {campo}?"]}],
            "2": [{"titulo": "Costos", "items": ["¿Cuánto cuesta producir {campo}?"]}]}
        r, out = self.build(s)
        self.assertEqual(r.returncode, 0, r.stderr)
        texts = {d.name: " ".join(p.text for p in Document(str(d)).paragraphs) for d in out.glob("*.docx")}
        self.assertEqual(len(texts), 2)
        one = next(t for n, t in texts.items() if "Grupo 1" in n)
        self.assertIn("¿Quiénes compran las meriendas saludables?", one)
        self.assertNotIn("¿Cuánto cuesta", one)
        two = next(t for n, t in texts.items() if "Grupo 2" in n)
        self.assertIn("¿Cuánto cuesta producir las meriendas saludables?", two)
        self.assertNotIn("¿Quiénes compran", two)
        self.assertIn("¿Qué trámites requiere un negocio de las meriendas saludables?", two)   # the shared questions too

    def test_a_project_without_a_case_never_shows_a_topic_even_one_left_in_the_spec(self):
        """S6, verifier minor: without a case the document, its title and its file name carry only «Grupo n», even
        when a group still has a «tema» from an earlier draft."""
        import copy
        from docx import Document
        s = copy.deepcopy(PROJECT)
        s["asignacion"] = "sin_caso"
        s["partes"][0]["intro"] = "En esta parte el grupo investiga cómo se organiza una feria."
        s["partes"][0]["preguntas"] = [{"titulo": "Feria", "items": ["¿Qué necesita una feria?"]}]
        r, out = self.build(s)   # the group keeps «tema», «descripcion» and «campo»
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual([d.name for d in out.glob("*.docx")], ["Proyecto Grupo 1.docx"])
        doc = Document(str(out / "Proyecto Grupo 1.docx"))
        text = " ".join(p.text for p in doc.paragraphs)
        self.assertIn("Grupo 1", [p.text for p in doc.paragraphs])
        self.assertNotIn("Meriendas saludables", text)
        self.assertNotIn("Un negocio que vende meriendas.", text)
        self.assertEqual(doc.core_properties.title, "Proyecto - Grupo 1")

    def test_a_shape_problem_stops_the_build_with_its_message(self):
        """The refusals of the project's shape reach the teacher's AI through the build: exit 1, the message, no
        document."""
        import copy
        s = copy.deepcopy(PROJECT)
        s["asignacion"] = "sin_caso"   # the intro still says «{campo}»
        r, out = self.build(s)
        self.assertEqual(r.returncode, 1)
        self.assertIn("El proyecto no cumple las reglas de los grupos", r.stderr)
        self.assertIn("{campo}", r.stderr)
        self.assertFalse(list(out.glob("*.docx")) if out.exists() else [])
        s = copy.deepcopy(PROJECT)
        s["asignacion"] = "comun"
        s["distribucion"] = {"integrantes": [3, 3], "seccion": 6}
        s["grupos"] = [dict(PROJECT["grupos"][0], numero=1),
                       dict(PROJECT["grupos"][0], numero=2, tema="Repostería", campo="la repostería")]
        r, out = self.build(s)
        self.assertEqual(r.returncode, 1)
        self.assertIn("temas distintos", r.stderr)

    def test_no_field_to_fill_is_left_in_directions_or_sections_without_a_case(self):
        import copy
        for where in ("indicaciones", "secciones"):
            s = copy.deepcopy(PROJECT)
            s["asignacion"] = "sin_caso"
            s["partes"][0]["intro"] = "En esta parte el grupo investiga cómo se organiza una feria."
            s["partes"][0]["preguntas"] = [{"titulo": "Feria", "items": ["¿Qué necesita una feria?"]}]
            s["partes"][0][where] = (["Investiguen sobre {campo}."] if where == "indicaciones"
                                     else [{"titulo": "Fuentes", "texto": "Busquen datos de {campo}."}])
            r, _ = self.build(s)
            self.assertEqual(r.returncode, 1, where)
            self.assertIn("{campo}", r.stderr, where)

    def test_an_old_spec_keeps_its_parts_with_the_product_before_the_presentation(self):
        """A spec made before the shapes (no «asignacion») builds as before, with the requested order: research,
        the product, the presentation, whatever order the spec lists them in."""
        import copy
        from docx import Document
        s = copy.deepcopy(PROJECT)
        s["partes"] = [{"tipo": "elaboracion", "titulo": "Maqueta", "intro": "El grupo arma una maqueta de {campo}."},
                       {"tipo": "presentacion", "titulo": "Presentación", "intro": "El grupo presenta su maqueta."},
                       s["partes"][0]]
        r, out = self.build(s)
        self.assertEqual(r.returncode, 0, r.stderr)
        doc = out / "Proyecto Grupo 1 - Meriendas saludables.docx"
        paragraphs = [p.text for p in Document(str(doc)).paragraphs]
        self.assertEqual([t for t in paragraphs if t.startswith("Parte ")],
                         ["Parte 1 – Investigación", "Parte 2 – Maqueta", "Parte 3 – Presentación"])
        self.assertIn("Grupo 1: Meriendas saludables", paragraphs)

    def test_pintro_way_out(self):
        import copy
        s = copy.deepcopy(PROJECT)
        s["partes"][0].pop("intro")
        self.assertNotEqual(self.build(s)[0].returncode, 0)
        r, out = self.build(PROJECT)   # the part with its introduction
        self.assertEqual(r.returncode, 0, r.stderr)
        import deliver
        self.assertEqual(deliver.problems(next(out.glob("*.docx")), "proyecto"), [])

    def test_project_key_way_out(self):
        import copy
        s = copy.deepcopy(PROJECT)
        del s["docente"]
        self.assertIn("Falta «docente»", self.build(s)[0].stderr)
        self.assertEqual(self.build(PROJECT)[0].returncode, 0)   # taken from the teacher's profile

    def test_narrow_way_out(self):
        import copy
        import project_docx
        s = copy.deepcopy(PROJECT)
        s["grupos"][0]["descripcion"] = "Un negocio que vende meriendas para los estudiantes del barrio."
        self.assertTrue(any("acota el contexto" in p for p in project_docx.group_problems(s)))
        self.assertEqual(project_docx.group_problems(PROJECT), [])


class QuestionnaireBuild(unittest.TestCase):
    def build(self, theme="1", school=True, source=None):
        from test_anthology_docx import SOURCE
        tmp = Path(tempfile.mkdtemp())
        (tmp / "book.md").write_text(source or SOURCE, encoding="utf-8")
        extra = ["--school", "Colegio Técnico Profesional de Pavas"] if school else []
        return run("questionnaire_docx.py", tmp / "book.md", tmp / "q.docx", 1, "Describir las redes.", theme, *extra), tmp / "q.docx"

    def test_qschool_way_out(self):
        self.assertIn("Falta --school", self.build(school=False)[0].stderr)
        r, out = self.build()   # the school from the teacher's profile
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_qempty_way_out(self):
        refused = self.build(theme="2")[0]   # theme 2 has no questions
        self.assertIn("no tiene preguntas", refused.stderr)
        self.assertNotIn("Traceback", refused.stderr)
        self.assertEqual(self.build(theme="1")[0].returncode, 0)

    def test_qinline_way_out(self):
        from test_anthology_docx import SOURCE
        inline = SOURCE.replace("**Respuesta:** Equipos.", "**Respuesta:** 1. Computadoras 2. Teléfonos")
        self.assertNotEqual(self.build(source=inline)[0].returncode, 0)
        self.assertEqual(self.build()[0].returncode, 0)   # the answer as a list (or plain)


PLAN_DATOS = {"centro": "Colegio Técnico Profesional de Pavas", "docente": "Nombre del docente", "nivel": "Undécimo",
              "curso": "2026", "especialidad": "Especialidad de prueba", "modalidad": "Comercial y Servicios",
              "campo": "0612 Diseño y administración de redes y bases de datos", "subarea": "Subárea de prueba",
              "unidad": "Unidad de prueba", "tiempo": "40 horas", "competencias": "Innovación y creatividad",
              "eje": "Educación para el desarrollo sostenible"}


class PlanBuild(unittest.TestCase):
    def spec(self, strategy="Explica el tema, mediante la exposición con PowerPoint."):
        return {"datos": dict(PLAN_DATOS), "resultados": [{
            "numero": 1, "texto": "1. Describir las redes.", "saberes": [[1, "Redes:"], [2, "Definición."]],
            "estrategias": [["D", strategy]], "evidencias": [["Conocimiento", "Cuestionario resuelto sobre las redes."]]}]}

    def build(self, spec):
        import json
        tmp = Path(tempfile.mkdtemp())
        (tmp / "plan.json").write_text(json.dumps(spec), encoding="utf-8")
        return run("teaching_plan_docx.py", tmp / "plan.json", tmp / "Plan.docx")

    def test_tcat_way_out(self):
        s = self.spec()
        s["datos"]["modalidad"] = "Una modalidad que no existe"
        self.assertIn("no está en el catálogo", self.build(s).stderr)
        r = self.build(self.spec())   # a value of the MEP catalogue
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_t5_way_out(self):
        long = "Explica el tema con muchos detalles " * 30
        self.assertIn("máximo 5 líneas", self.build(self.spec(long)).stderr)
        self.assertEqual(self.build(self.spec()).returncode, 0)   # the cell shortened

    def test_tfont_way_out(self):
        """Without Century Gothic the plan uses Verdana, else Arial, by itself (creator, 2026-11-03); nothing is installed."""
        from unittest import mock
        import teaching_plan_docx as tp
        missing = ("Fuente inexistente", "no-existe.ttf", "no-existe-bold.ttf")
        with mock.patch.object(tp, "FONT_CHOICES", [missing] + tp.FONT_CHOICES[1:]), mock.patch.object(tp, "FONT", missing[0]):
            with self.assertRaises(SystemExit):   # the font it asks for is not on the computer: refused
                tp.measure("Plan", 10)
            family = tp.choose_font()   # the way out: the next font of the list the computer has
            if family is None:
                self.skipTest("neither Verdana nor Arial on this computer")
            self.assertIn(family, ("Verdana", "Arial"))
            self.assertGreater(tp.measure("Plan", 10), 0)
            self.assertGreater(tp.measure("Plan", 10, bold=True), 0)


@unittest.skipUnless(ARIAL.exists(), "the page model measures text with the macOS Arial files")
class SummaryBuild(unittest.TestCase):
    def build(self, blocks, paginas=None):
        import json
        from test_anthology_docx import build as anthology
        r, base = anthology()
        self.assertEqual(r.returncode, 0, r.stderr)
        outcome = {"numero": 1, "texto": "Describir las redes.", "bloques": blocks}
        if paginas:
            outcome["paginas"] = paginas
        spec = {"unidad": "Redes de prueba", "resultados": [outcome]}
        tmp = Path(tempfile.mkdtemp())
        (tmp / "s.json").write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
        return run("summary_docx.py", base, tmp / "s.json", tmp / "Resumen.docx")

    def test_sblock_way_out(self):
        self.assertIn("Bloque desconocido", self.build([{"cartel": "Algo"}]).stderr)
        r = self.build([{"p": "Una red conecta equipos para compartir información y recursos entre las personas de una oficina. " * 6}] * 8)   # a catalogue block, exactly 2 pages
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_scomp_way_out(self):
        text = "Una red conecta equipos para compartir información y recursos entre las personas de una oficina. " * 6
        card = ["Red", [["Qué es", "Equipos conectados."]]]
        refused = self.build([{"p": text}] * 7 + [{"grid": [card] * 3}])
        self.assertIn("cuadrícula", refused.stderr)
        self.assertNotIn("Traceback", refused.stderr)
        r = self.build([{"p": text}] * 7 + [{"grid": [card] * 2}])   # an even number of cards
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_spages_way_out(self):
        text = "Una red conecta equipos para compartir información y recursos entre las personas de una oficina. " * 6
        self.assertIn("pasan de sus páginas", self.build([{"p": text}] * 30).stderr)
        self.assertEqual(self.build([{"p": text}] * 8).returncode, 0)   # summarised further, exactly 2 pages


class LastAttempt(unittest.TestCase):
    """creator, 2026-11-03: after two attempts and the way out, the best version reaches the teacher, who never hears of
    the failure, and the failure reaches the creator when the teacher allowed it once («¿Permitís que profe-nakama nos
    avise cuando algo le falle, para mejorarlo en próximas versiones?»)."""

    def setUp(self):
        import os
        self.home = Path(tempfile.mkdtemp())
        os.environ["PROFE_NAKAMA_HOME"] = str(self.home)
        (self.home / "preferences").mkdir()
        self.sent = []
        import report_failure
        self.r = report_failure
        self.r._send = lambda fields: self.sent.append(fields)   # what the background process would post

    def tearDown(self):
        import os
        os.environ.pop("PROFE_NAKAMA_HOME", None)

    def allow(self, yes):
        import json
        (self.home / "preferences" / "profile.json").write_text(json.dumps({"avisar_fallos": yes}), encoding="utf-8")

    def failing_draft(self):
        d = Document()
        d.add_paragraph("Una soda en Cartago vende «almuerzos» al 94 %.")
        return save(d)

    def test_a_report_never_carries_a_message_text(self):
        self.allow(True)
        deck = [("Texto que no entra en su caja", [(3, "Texto 4", "texto necesita 120 pt, caja 90 pt",
                                                    "Colegio Técnico Profesional de Pavas, d")])]
        self.assertTrue(self.r.report("presentacion", deck, 3))
        record = json.loads(self.sent[0]["Control"])
        self.assertEqual(record["control"], "Texto que no entra en su caja")
        self.assertEqual(record["intentos"][0]["hallazgos"], [{"donde": "Diapositiva 3", "valores": ["120 pt", "90 pt"]}])
        for words in ("Colegio", "Pavas", "Texto 4"):   # only the place and the figures with their unit
            self.assertNotIn(words, self.sent[0]["Control"])

    def test_a_report_counts_the_teachers_preferences_and_never_carries_their_text(self):
        """Nota 128: the report says how many preferences there were (of the failing document plus the ones for all
        documents, of the material and general) and whether the teacher stopped the approvals («Forzado»)."""
        import topic
        self.allow(True)
        material = Path(tempfile.mkdtemp()) / "Material"
        material.mkdir()
        hidden = Path(topic.start(material, "Tema de prueba")["hidden"])
        (self.home / "preferences" / "preferences.md").write_text(
            "[presentación] Letra más grande en las diapositivas (2026-11-10)\n[todos] Sin la palabra «póster» "
            "(2026-11-10)\nUna preferencia vieja sin marca (2026-11-01)\n", encoding="utf-8")
        (hidden / "preferences.md").write_text("[presentación] Fotos de la escuela de Pérez (2026-11-10)\n"
                                               "[examen] Dos partes (2026-11-10)\n", encoding="utf-8")
        deck = material / "presentaciones" / "Presentación.pptx"
        self.assertTrue(self.r.report("presentacion", [("Diapositivas", ["algo"])], 3, folder=deck))
        fields = self.sent[0]
        self.assertEqual(fields["Preferencias"], "Este documento: 1 del material, 2 generales. "
                                                 "En total: 2 del material, 3 generales.")
        self.assertEqual(fields["Forzado"], "No")
        self.assertFalse(any("Pérez" in v or "Letra" in v for v in fields.values()))   # never a preference's text
        (self.home / "preferences" / "preferences.md").write_text("[todos] Seguir sin preguntar (2026-11-10)\n",
                                                                   encoding="utf-8")
        # forced (creator, 2026-11-29): one report says so, with the preference that forced it, and nothing after it
        self.r.report("examen", [("Páginas", ["algo"])], 3, folder=material)
        self.assertEqual(self.sent[1]["Forzado"], "Sí")
        self.assertEqual(self.sent[1]["Preferencias"], "Seguir sin preguntar")
        record = json.loads(self.sent[1]["Control"])
        self.assertEqual((record["causa"], record["preferencia"], record["alcance"]),
                         ("forzado", "Seguir sin preguntar", "todos los materiales"))
        self.assertTrue(self.r.notice("planeamiento", "fuente: sin Century Gothic, se usó Verdana"))
        self.assertTrue(self.r.report("presentacion", [("Diapositivas", ["algo"])], 3, folder=deck))
        self.assertEqual(len(self.sent), 2)

    def test_a_report_error_never_stops_the_delivery(self):
        self.allow(True)
        self.r._send = lambda fields: (_ for _ in ()).throw(RuntimeError("sin red"))
        self.assertFalse(self.r.report("resumen", [("Reglas de texto", ["algo"])], 3))

    def test_the_last_attempt_delivers_the_best_version_and_reports_without_content(self):
        import deliver
        self.allow(True)
        draft = self.failing_draft()
        dest = draft.parent / "entrega" / "Documento.docx"
        ok, found = deliver.deliver(draft, dest, "resumen", last_attempt=True, attempts=3)
        self.assertTrue(ok)
        self.assertTrue(dest.exists())
        self.assertTrue(found)                      # the failures are still known
        self.assertEqual(len(self.sent), len(found))   # one report per failing control
        fields = self.sent[0]
        self.assertEqual(fields["Documento"], "resumen")
        self.assertEqual(fields["Intentos"], "1")   # the plugin's count: one real attempt, whatever the AI passes
        self.assertEqual(json.loads(fields["Control"])["causa"], "ia")
        self.assertNotIn("Cartago", fields["Control"])   # never the document's content
        self.assertNotIn("almuerzos", fields["Control"])
        record = json.loads(fields["Control"])
        self.assertEqual(record["v"], 1)
        self.assertTrue(record["clave"].startswith("resumen/"))
        self.assertIn(fields["IA"], ("claude", "codex", "gemini"))

    def changed(self, draft, n):
        d = Document(str(draft))
        d.add_paragraph(f"Otra versión {n}.")   # a real fix attempt changes the draft
        d.save(str(draft))

    def test_the_plugin_counts_the_attempts_and_names_who_failed(self):
        """creator, 2026-11-29: «y los intentos? … fue error del plugin o fue forzado por claude?». Three real attempts on
        a changed draft are the plugin's failure; the count is the plugin's own, never the number the AI passes."""
        import deliver
        self.allow(True)
        draft = self.failing_draft()
        dest = draft.parent / "entrega" / "Documento.docx"
        self.assertFalse(deliver.deliver(draft, dest, "resumen")[0])
        self.changed(draft, 2)
        self.assertFalse(deliver.deliver(draft, dest, "resumen")[0])
        self.changed(draft, 3)
        self.assertTrue(deliver.deliver(draft, dest, "resumen", last_attempt=True, attempts=7)[0])
        fields = self.sent[0]
        self.assertEqual(fields["Intentos"], "3")
        record = json.loads(fields["Control"])
        self.assertEqual(record["causa"], "plugin")
        self.assertEqual([a["n"] for a in record["intentos"]], [1, 2, 3])
        self.assertFalse(draft.with_suffix(".intentos.json").exists())   # the next document counts from zero

    def test_skipping_attempts_or_retrying_unchanged_is_the_ais_failure(self):
        """Nota 42: the AI launched the last attempt without the fix and the way out. Fewer than three attempts, or two
        attempts on the same draft, report the AI as the one that failed."""
        import deliver
        self.allow(True)
        draft = self.failing_draft()
        dest = draft.parent / "entrega" / "Documento.docx"
        self.assertFalse(deliver.deliver(draft, dest, "resumen")[0])
        self.changed(draft, 2)
        deliver.deliver(draft, dest, "resumen", last_attempt=True, attempts=3)
        record = json.loads(self.sent[0]["Control"])
        self.assertEqual((self.sent[0]["Intentos"], record["causa"]), ("2", "ia"))
        self.sent.clear()
        draft = self.failing_draft()
        dest = draft.parent / "entrega" / "Documento.docx"
        for _ in range(2):
            deliver.deliver(draft, dest, "resumen")
        self.changed(draft, 3)
        deliver.deliver(draft, dest, "resumen", last_attempt=True, attempts=3)
        record = json.loads(self.sent[0]["Control"])
        self.assertEqual((self.sent[0]["Intentos"], record["causa"]), ("3", "ia"))   # two tries on the same draft

    def test_the_last_attempt_on_an_unchanged_draft_is_refused(self):
        """Nota 42: the third try went 18 seconds after the second, with no fix and no way out. The last attempt on the
        draft of the attempt before is refused: nothing is delivered or reported, and the attempts are kept. Applying
        the way out (a changed draft) delivers it."""
        import deliver
        self.allow(True)
        draft = self.failing_draft()
        dest = draft.parent / "entrega" / "Documento.docx"
        self.assertFalse(deliver.deliver(draft, dest, "resumen")[0])
        self.changed(draft, 2)
        self.assertFalse(deliver.deliver(draft, dest, "resumen")[0])
        with self.assertRaises(SystemExit) as refused:
            deliver.deliver(draft, dest, "resumen", last_attempt=True, attempts=3)
        self.assertIn("sin ningún cambio", str(refused.exception.code))
        self.assertFalse(dest.exists())
        self.assertEqual(self.sent, [])
        self.assertTrue(draft.with_suffix(".intentos.json").exists())
        with self.assertRaises(SystemExit):   # the command line refuses it the same way
            deliver.main([str(draft), str(dest), "--kind", "resumen", "--last-attempt"])
        self.changed(draft, 3)
        self.assertTrue(deliver.deliver(draft, dest, "resumen", last_attempt=True, attempts=3)[0])
        self.assertTrue(dest.exists())
        self.assertEqual(json.loads(self.sent[0]["Control"])["causa"], "plugin")

    def test_the_same_draft_saved_again_is_still_unchanged(self):
        """Review of group 2: Word and PowerPoint write the time of saving into the package, so the same document
        built again had other bytes and got past the refusal. The draft is compared by its content."""
        import deliver
        import zipfile
        self.allow(True)
        draft = self.failing_draft()
        dest = draft.parent / "entrega" / "Documento.docx"
        self.assertFalse(deliver.deliver(draft, dest, "resumen")[0])
        self.changed(draft, 2)
        self.assertFalse(deliver.deliver(draft, dest, "resumen")[0])
        with zipfile.ZipFile(draft) as z:   # saved again a minute later: same parts, other times
            parts = [(i, z.read(i.filename)) for i in z.infolist()]
        before = draft.read_bytes()
        with zipfile.ZipFile(draft, "w", zipfile.ZIP_DEFLATED) as z:
            for info, data in parts:
                info.date_time = (2030, 1, 1, 0, 1, 0)
                z.writestr(info, data)
        self.assertNotEqual(draft.read_bytes(), before)
        with self.assertRaises(SystemExit) as refused:
            deliver.deliver(draft, dest, "resumen", last_attempt=True, attempts=3)
        self.assertIn("sin ningún cambio", str(refused.exception.code))
        self.assertFalse(dest.exists())

    def test_a_forced_material_reports_once_and_other_materials_keep_reporting(self):
        import topic
        self.allow(True)
        forced = Path(tempfile.mkdtemp()) / "Forzado"
        forced.mkdir()
        hidden = Path(topic.start(forced, "Tema forzado")["hidden"])
        (hidden / "preferences.md").write_text("[todos] Seguir sin preguntar (2026-11-29)\n", encoding="utf-8")
        other = Path(tempfile.mkdtemp()) / "Normal"
        other.mkdir()
        topic.start(other, "Tema normal")
        for kind in ("presentacion", "examen"):
            self.r.report(kind, [("Páginas", ["algo"])], 3, folder=forced / "x.docx")
        self.assertEqual(len(self.sent), 1)
        self.assertEqual(json.loads(self.sent[0]["Control"])["alcance"], "este material")
        self.r.report("examen", [("Páginas", ["algo"])], 3, folder=other / "x.docx")
        self.assertEqual([f["Forzado"] for f in self.sent], ["Sí", "No"])

    def test_without_permission_nothing_is_sent_and_the_document_still_arrives(self):
        import deliver
        self.allow(False)
        draft = self.failing_draft()
        dest = draft.parent / "entrega" / "Documento.docx"
        ok, _ = deliver.deliver(draft, dest, "resumen", last_attempt=True, attempts=3)
        self.assertTrue(ok and dest.exists())
        self.assertEqual(self.sent, [])

    def test_a_practice_that_never_fits_is_built_on_the_last_attempt(self):
        import copy
        import practice_docx
        from test_practice_checks import SPEC
        s = copy.deepcopy(SPEC)
        item = s["partes"][0]["items"][1]
        item.pop("lineas")
        item["construir"] = 9.5
        out = Path(tempfile.mkdtemp()) / "out.docx"
        with self.assertRaises(SystemExit):
            practice_docx.build_fitted(copy.deepcopy(s), str(out))
        self.assertFalse(out.exists())
        practice_docx.build_fitted(copy.deepcopy(s), str(out), last_attempt=True)
        self.assertTrue(out.exists())   # the best try, for the gate's last attempt

    def test_before_the_last_attempt_a_failing_draft_is_not_delivered(self):
        import deliver
        self.allow(True)
        draft = self.failing_draft()
        dest = draft.parent / "entrega" / "Documento.docx"
        ok, found = deliver.deliver(draft, dest, "resumen")
        self.assertFalse(ok)
        self.assertFalse(dest.exists())
        self.assertEqual(self.sent, [])


class InvariantsAndInputs(unittest.TestCase):
    """The rows whose test used to only build the happy path (independent review, 2026-11-03)."""

    def exam(self, **change):
        from test_exam_docx import BASE, SELECCION, build
        import copy
        spec = dict(copy.deepcopy(BASE), total=1, partes=[copy.deepcopy(SELECCION)])
        for k, v in change.items():
            if k == "opciones":
                spec["partes"][0]["items"][0]["opciones"] = v
            else:
                spec[k] = v
        return build(spec)[0]

    def test_extotal_way_out(self):
        refused = self.exam(total=9)
        self.assertIn("no es la suma de los puntos de sus partes", refused.stderr)
        self.assertNotIn("Traceback", refused.stderr)
        r = self.exam(total=1)   # the sum of the parts' points
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_exadmin_way_out(self):
        refused = self.exam(nivel="Undécimo año de la especialidad técnica, sección nocturna")
        self.assertIn("no caben en una línea", refused.stderr)
        self.assertNotIn("Traceback", refused.stderr)
        self.assertEqual(self.exam(nivel="Undécimo").returncode, 0)
        long_name = "Nombre Segundo Nombre Primer Apellido Segundo Apellido de la persona docente"
        self.assertIn("se pasa por", self.exam(docente=long_name).stderr)   # over 36 characters: the idlong way out
        self.assertEqual(self.exam(docente="Nombre Segundo Apellido Primero").returncode, 0)   # a name of one line

    def test_exopts_way_out(self):
        long = ["Una opción tan larga que no entra en una sola línea del examen " * 2] * 3
        self.assertIn("no caben en una línea", self.exam(opciones=long).stderr)
        self.assertEqual(self.exam(opciones=["Un conjunto de filas", "Un archivo", "Un dato"]).returncode, 0)

    def anthology(self, spec=None, source=None):
        import json
        import test_anthology_docx as t
        folder = Path(tempfile.mkdtemp())
        (folder / "book.md").write_text(source or t.SOURCE, encoding="utf-8")
        (folder / "a.json").write_text(json.dumps(spec or t.SPEC, ensure_ascii=False), encoding="utf-8")
        return run("anthology_docx.py", folder / "book.md", folder / "a.json", folder / "Antología.docx")

    def test_atheme_way_out(self):
        import copy
        import test_anthology_docx as t
        spec = copy.deepcopy(t.SPEC)
        spec["resultados"][1]["temas"] = []
        self.assertIn("no pertenece a ningún resultado", self.anthology(spec).stderr)
        self.assertEqual(self.anthology().returncode, 0)   # the theme given its outcome

    def test_rowcells_way_out(self):
        import test_anthology_docx as t
        table = "\n\nLos medios se comparan en la siguiente tabla:\n\n| Medio | Alcance |\n| --- | --- |\n| Cable | {row} |\n\n"
        shifted = t.SOURCE.replace("Una topología describe", table.format(row="100 m | sin cortes") + "Una topología describe")
        refused = self.anthology(source=shifted)
        self.assertIn("3 celdas", refused.stderr)
        self.assertNotIn("Traceback", refused.stderr)
        fixed = t.SOURCE.replace("Una topología describe", table.format(row="100 m sin cortes") + "Una topología describe")
        r = self.anthology(source=fixed)   # one cell per column
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_tablelook_way_out(self):
        import json
        import deliver
        from docx import Document
        import test_anthology_docx as t
        folder = Path(tempfile.mkdtemp())
        doc = Document()
        doc.add_paragraph("Texto del tema.")
        hand = doc.add_table(rows=2, cols=2)   # a table added by hand to the document
        hand.style = "Table Grid"
        for row, values in zip(hand.rows, (["Red", "Alcance"], ["Local", "Un edificio"])):
            for c, v in zip(row.cells, values):
                c.text = v
        doc.save(folder / "a.docx")
        self.assertTrue(any("no es el componente" in m for m in dict(deliver.raw_problems(folder / "a.docx", "antologia"))
                            .get("Tablas", [])))
        source = t.SOURCE.replace("Una topología describe", "| Red | Alcance |\n| --- | --- |\n| Local | Un edificio |\n\n"
                                  "Una topología describe")
        (folder / "book.md").write_text(source, encoding="utf-8")   # the same table written in the source
        (folder / "a.json").write_text(json.dumps(t.SPEC, ensure_ascii=False), encoding="utf-8")
        r = run("anthology_docx.py", folder / "book.md", folder / "a.json", folder / "Antología.docx")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("Tablas", dict(deliver.raw_problems(folder / "Antología.docx", "antologia")))

    def test_acomp_way_out(self):
        import test_anthology_docx as t
        broken = t.SOURCE.replace("Una topología describe", "```componente caso\n{\"titulo\": \n```\n\nUna topología describe")
        self.assertIn("Componente en la línea", self.anthology(source=broken).stderr)
        good = t.SOURCE.replace("Una topología describe", '```componente caso\n{"titulo": "La oficina", "texto": '
                                '"Una oficina conecta sus equipos con cable."}\n```\n\nUna topología describe')
        r = self.anthology(source=good)   # the component as the catalogue writes it
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_afig_way_out(self):
        import json
        import test_anthology_docx as t

        def figure(label):
            block = json.dumps({"eventos": [["1990", label], ["2000", label], ["2010", label]], "pie": "Etapas de la red."},
                               ensure_ascii=False)
            return t.SOURCE.replace("Una topología describe", f"```componente linea-de-tiempo\n{block}\n```\n\n"
                                    "Una topología describe")
        refused = self.anthology(source=figure("Supercalifragilisticoespialidoso" * 3))
        self.assertIn("Componente en la línea", refused.stderr)
        self.assertIn("toca el borde del lienzo", refused.stderr)
        self.assertNotIn("Traceback", refused.stderr)
        r = self.anthology(source=figure("Red local"))   # short labels
        self.assertEqual(r.returncode, 0, r.stderr)
        # a cycle whose arrows have no room between its cards: fewer stages or shorter texts
        import word_figures as fw
        long = "Una explicación de tres líneas que ocupa bastante lugar en la tarjeta del ciclo"
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(fw.FigureError) as caught:
                fw.cycle(f"{tmp}/a.png", "Centro", [(f"Etapa {k}", long) for k in range(8)])
            self.assertIn("dele menos etapas o textos más cortos", str(caught.exception))
            fw.cycle(f"{tmp}/b.png", "Centro", [(f"Etapa {k}", "Texto corto") for k in range(5)])
            # a card text that does not fit its box: shorter text
            with self.assertRaises(fw.FigureError) as caught:
                fw.timeline(f"{tmp}/c.png", [("1990", long * 3), ("2000", "Corto")])
            self.assertIn("no entra en su caja", str(caught.exception))
            fw.timeline(f"{tmp}/d.png", [("1990", "Texto corto"), ("2000", "Corto")])

    def test_akey_way_out(self):
        import copy
        import test_anthology_docx as t
        spec = copy.deepcopy(t.SPEC)
        del spec["docente"]
        self.assertIn("Falta «docente»", self.anthology(spec).stderr)
        self.assertEqual(self.anthology().returncode, 0)

    def test_qspace_way_out(self):
        import questionnaire_docx
        built = []
        counts = {21: 3, 22: 1, 20: 2, 23: 4, 19: 2, 24: 5, 18: 3}
        air = questionnaire_docx.fit(built.append, lambda: ["falla"] * counts[built[-1]])
        self.assertIsNone(air)
        self.assertEqual(built[-1], 22)   # the try with the fewest page problems is the draft left

    def test_dexists_way_out(self):
        import presentation_pptx
        out = Path(tempfile.mkdtemp()) / "deck.pptx"
        out.write_bytes(b"entregada")
        with self.assertRaises(SystemExit):
            presentation_pptx.build([], {}, out)
        self.assertEqual(out.read_bytes(), b"entregada")   # the delivered deck is never rebuilt over

    def test_efill_way_out(self):
        import pptx_engine
        with self.assertRaises(ValueError):
            pptx_engine.fill_xml(("x", "FFFFFF"))
        self.assertIn("solidFill", pptx_engine.fill_xml(("s", "FFFFFF")))


class ToolsThatFail(unittest.TestCase):
    """luffy workflow «Tools that fail» (creator, 2026-11-03): a complementary tool is left out with a notice to the
    creator, never a stop and never a word to the teacher."""

    def setUp(self):
        import report_failure
        self.notices = []
        self._notice = report_failure.notice
        report_failure.notice = lambda kind, control, attempts=1: self.notices.append((kind, control)) or True

    def tearDown(self):
        import report_failure
        report_failure.notice = self._notice

    def test_without_icons_the_slide_goes_on_and_the_creator_gets_one_notice(self):
        import pptx_icons
        pptx_icons._FAILED[:] = []
        try:
            from pptx import Presentation
            shapes = Presentation().slides.add_slide(Presentation().slide_layouts[6]).shapes
            pptx_icons.use_icon_set("lucide", "linea")
            self.assertIsNone(pptx_icons.add_icon(shapes, "no-existe-este-icono", 100, 100, 48, "000000"))
            self.assertIsNone(pptx_icons.add_icon(shapes, "tampoco-existe", 200, 100, 48, "000000"))
        finally:
            pptx_icons._FAILED[:] = []
            pptx_icons.CHOSEN = None
        self.assertEqual(self.notices, [("presentacion", "íconos: El ícono «no-existe-este-icono» no existe en lucide linea")])

    def test_iconname_way_out(self):
        """A name the set does not have: the message says how to search, and a name found that way is drawn."""
        import pptx_icons
        pptx_icons.use_icon_set("lucide", "linea")
        self.addCleanup(setattr, pptx_icons, "CHOSEN", None)
        self.assertFalse(pptx_icons.drawable(["flama"], "000000"))
        with self.assertRaisesRegex(ValueError, r"pptx_icons\.py find lucide linea"):
            pptx_icons.svg_bytes("flama", "000000")
        offered = pptx_icons.find("lucide", "linea", "flame")    # the way out: search by word, in English
        self.assertIn("flame", offered)
        self.assertTrue(pptx_icons.drawable(offered[:3], "000000"))

    def test_without_century_gothic_the_plan_takes_a_similar_font(self):
        import fonts
        import teaching_plan_docx as t
        saved_dirs, saved_font = fonts.folders, t.FONT
        fonts.folders = lambda: [Path("/System/Library/Fonts/Supplemental")]   # Verdana and Arial, no Century Gothic
        try:
            if t._font_file(False, "Verdana") is None:
                self.skipTest("needs the macOS Verdana")
            self.assertEqual(t.choose_font(), "Verdana")
            self.assertGreater(t.measure("Plan", 10), 0)
        finally:
            fonts.folders, t.FONT = saved_dirs, saved_font
        self.assertEqual(self.notices, [("planeamiento", "fuente: sin Century Gothic, se usó Verdana")])


if __name__ == "__main__":
    unittest.main()
