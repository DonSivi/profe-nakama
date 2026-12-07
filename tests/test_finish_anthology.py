"""Tests for the Antología finishing steps (scripts/finish_anthology.py), run by anthology_docx.py after building.

Run: PROFE_NAKAMA_NO_REPORTS=1 <the plugin's Python> -m unittest discover -s tests
"""
import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_anthology_docx import SCRIPTS, SPEC, UNIT  # noqa: E402

from docx import Document  # noqa: E402
from docx.oxml.ns import qn  # noqa: E402

LONG = "Este párrafo desarrolla el tema con suficiente detalle para ocupar varias líneas de la página. " * 3

SOURCE = f"""# {UNIT}

# Conceptos de red

{LONG}

## Equipos y enlaces

{LONG}

Los enlaces más comunes se comparan en la siguiente tabla:

| Enlace | Medio |
| --- | --- |
| Cable | Cobre |

# Topologías

{LONG}

## Glosario

**Nodo:** equipo de la red.

## Fuentes

Ministerio de Educación Pública. Programa de estudio. https://www.mep.go.cr/programas
"""


def build(extra=()):
    folder = Path(tempfile.mkdtemp())
    (folder / "book.md").write_text(SOURCE, encoding="utf-8")
    (folder / "anthology.json").write_text(json.dumps(SPEC, ensure_ascii=False), encoding="utf-8")
    out = folder / "Antología.docx"
    result = subprocess.run([sys.executable, str(SCRIPTS / "anthology_docx.py"), str(folder / "book.md"),
                             str(folder / "anthology.json"), str(out), *extra], capture_output=True, text=True)
    return result, out


class ShortHeadOfALeadIn(unittest.TestCase):
    """Beta 2026-11-02: «Las fases. La d.school organiza…» stayed alone at the foot of a page while the rest of its
    paragraph moved to the next one with the table. A short head of a split lead-in travels with it."""

    def test_a_short_head_stays_with_the_sentence_that_introduces_the_table(self):
        sys.path.insert(0, str(SCRIPTS))
        import finish_anthology
        doc = Document()
        doc.add_paragraph("Las fases. La escuela organiza el pensamiento de diseño en cinco fases. El ejemplo siguiente "
                          "muestra cómo un servicio de transporte de estudiantes en buseta las aplica para mejorar su "
                          "propuesta de valor frente a las familias que la contratan cada mes del curso lectivo:")
        doc.add_table(rows=1, cols=1)
        heads = finish_anthology.lead_ins(doc)
        head, tail = doc.paragraphs[0], doc.paragraphs[1]
        self.assertTrue(tail.text.startswith("El ejemplo siguiente"), [q.text for q in doc.paragraphs])
        self.assertEqual(heads, [head.text])   # short_heads then decides, with the page model, whether it travels
        path = Path(tempfile.mkdtemp()) / "a.docx"
        doc.save(str(path))
        self.assertEqual(finish_anthology.short_heads(path, heads), [head.text])
        moved = Document(str(path)).paragraphs[0].paragraph_format
        self.assertTrue(moved.keep_with_next and moved.keep_together)


class Finishing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result, cls.out = build()
        cls.doc = Document(str(cls.out)) if cls.result.returncode == 0 else None

    def test_builds_and_reports(self):
        self.assertEqual(self.result.returncode, 0, self.result.stderr)

    def test_themes_do_not_force_a_page_break(self):
        for p in self.doc.paragraphs:
            if p.style.name == "Heading 2":
                self.assertFalse(p.paragraph_format.page_break_before, p.text)

    def test_second_outcome_continues_when_the_page_has_room(self):
        ra2 = next(p for p in self.doc.paragraphs if p.text == "Resultado de aprendizaje 2")
        self.assertFalse(ra2.paragraph_format.page_break_before)

    def test_no_glossary_anywhere(self):
        xml = zipfile.ZipFile(self.out).read("word/document.xml").decode()
        self.assertNotIn("Glosario", xml)
        self.assertNotIn("equipo de la red", xml)

    def test_sources_start_a_page_and_show_links_not_urls(self):
        fuentes = next(p for p in self.doc.paragraphs if p.text == "Fuentes")
        self.assertTrue(fuentes.paragraph_format.page_break_before)
        xml = zipfile.ZipFile(self.out).read("word/document.xml").decode()
        self.assertIn("Ir a la fuente", xml)
        self.assertNotIn(">https://www.mep.go.cr", xml)
        rels = zipfile.ZipFile(self.out).read("word/_rels/document.xml.rels").decode()
        self.assertIn("https://www.mep.go.cr/programas", rels)

    def test_lead_in_travels_with_its_table(self):
        lead = next(p for p in self.doc.paragraphs if p.text.endswith("en la siguiente tabla:"))
        self.assertTrue(lead.paragraph_format.keep_with_next)

    def test_toc_has_page_numbers(self):
        xml = zipfile.ZipFile(self.out).read("word/document.xml").decode()
        sdt = xml[xml.index("<w:sdt>"):xml.index("</w:sdt>")]
        self.assertNotIn("Glosario", sdt)
        entries = [p for p in self.doc.element.body.iter(qn("w:p")) if p.getparent().tag == qn("w:sdtContent")]
        numbered = [p for p in entries if "".join(t.text or "" for t in p.iter(qn("w:t"))).rstrip()[-1:].isdigit()]
        self.assertGreaterEqual(len(numbered), 4)

    def test_without_finishing_flag_keeps_the_base(self):
        result, out = build(("--no-finish",))
        self.assertEqual(result.returncode, 0, result.stderr)
        ra2 = next(p for p in Document(str(out)).paragraphs if p.text == "Resultado de aprendizaje 2")
        self.assertTrue(ra2.paragraph_format.page_break_before)   # the base breaks every outcome; finishing decides



ROWS = "\n".join(f"| Elemento {i} con un nombre algo largo | Descripción del elemento {i} que ocupa dos líneas en la celda "
                 f"de la tabla |" for i in range(12))
MOVING_TABLE = SOURCE.replace(
    "Los enlaces más comunes se comparan en la siguiente tabla:\n\n| Enlace | Medio |\n| --- | --- |\n| Cable | Cobre |",
    "\n\n".join([LONG] * 4) + "\n\nLos elementos se comparan en la siguiente tabla:\n\n| Elemento | Descripción |\n"
    "| --- | --- |\n" + ROWS)


def check_pages_of_headings(path):
    """{heading text: page} where the page check (check_pages, calibrated against Word) puts each paragraph."""
    import contextlib
    import io
    sys.path.insert(0, str(SCRIPTS))
    import check_pages
    from docx_pages import blocks
    with contextlib.redirect_stdout(io.StringIO()):
        check_pages.check(str(path))
    flat = [b._p if getattr(b, "_p", None) is not None else b._tbl for b in blocks(check_pages.LAST_DOC)]
    pos = {el: i for i, el in enumerate(flat)}
    starts = sorted((pos[el], page) for page, _, el in check_pages.STARTS if el in pos)
    out = {}
    for i, el in enumerate(flat):
        if el.tag == qn("w:p") and el.getparent().tag != qn("w:sdtContent"):
            text = "".join(t.text or "" for t in el.iter(qn("w:t"))).strip()
            if text and text not in out:
                out[text] = ([page for j, page in starts if j <= i] or [1])[-1]
    return out


class TocNumbersFollowThePageCheck(unittest.TestCase):
    """Nota 2 (Beta 3): the «Contenido» said page 32 for the RA 3 that Word puts on page 33, because the numbers came
    from a simpler estimate that splits a table row by row. They come from the page check, which matches Word."""

    def test_every_entry_shows_the_page_where_its_heading_lands_after_a_table_moves_whole(self):
        global SOURCE
        saved, SOURCE = SOURCE, MOVING_TABLE
        try:
            result, out = build()
        finally:
            SOURCE = saved
        self.assertEqual(result.returncode, 0, result.stderr)
        real = check_pages_of_headings(out)
        entries = {}
        for p in Document(str(out)).element.body.iter(qn("w:p")):
            link = p.find(qn("w:hyperlink"))
            if p.getparent().tag == qn("w:sdtContent") and link is not None:
                texts = [t.text or "" for t in p.iter(qn("w:t"))]
                entries["".join(t.text or "" for t in link.iter(qn("w:t"))).strip()] = texts[-1].strip()
        self.assertGreaterEqual(len(entries), 4)
        self.assertEqual(entries, {label: str(real[label]) for label in entries})


    def test_a_subtheme_named_like_the_back_matter_does_not_steal_its_page(self):
        """Verifier 5a: a subtheme titled «Fuentes » (trailing space) came before the back-matter «Fuentes»; the entry
        matched the first paragraph with that text and showed the subtheme's page. Each entry follows its own link."""
        global SOURCE
        saved = SOURCE
        SOURCE = MOVING_TABLE.replace("# Topologías", "## Fuentes \n\n" + "\n\n".join([LONG] * 6) + "\n\n# Topologías")
        try:
            result, out = build()
        finally:
            SOURCE = saved
        self.assertEqual(result.returncode, 0, result.stderr)
        import contextlib
        import io
        sys.path.insert(0, str(SCRIPTS))
        import check_pages
        from docx_pages import blocks
        with contextlib.redirect_stdout(io.StringIO()):
            check_pages.check(str(out))
        flat = [b._p if getattr(b, "_p", None) is not None else b._tbl for b in blocks(check_pages.LAST_DOC)]
        pos = {el: i for i, el in enumerate(flat)}
        starts = sorted((pos[el], page) for page, _, el in check_pages.STARTS if el in pos)
        mark = next(b for b in check_pages.LAST_DOC.element.body.iter(qn("w:bookmarkStart"))
                    if b.get(qn("w:name")) == "seccion_fuentes").getparent()
        i = next(k for k, el in enumerate(flat) if el is mark or mark in el.iter(qn("w:p")))
        real = ([page for j, page in starts if j <= i] or [1])[-1]
        subtheme = next(el for el in flat if el.tag == qn("w:p") and "".join(t.text or "" for t in el.iter(qn("w:t"))) == "Fuentes ")
        self.assertLess(pos[subtheme], i)
        for p in Document(str(out)).element.body.iter(qn("w:p")):
            link = p.find(qn("w:hyperlink"))
            if p.getparent().tag == qn("w:sdtContent") and link is not None and link.get(qn("w:anchor")) == "seccion_fuentes":
                self.assertEqual([t.text for t in p.iter(qn("w:t"))][-1].strip(), str(real))
                break
        else:
            self.fail("no «Fuentes» entry in the table of contents")


class TeacherParagraphs(unittest.TestCase):
    """Nota 106.3: run on a copy of a delivered Antología, the finishing steps leave the teacher's paragraphs alone."""

    def make(self, record):
        import shutil
        sys.path.insert(0, str(SCRIPTS))
        import ownership
        path = Path(tempfile.mkdtemp()) / "Antología.docx"
        self.addCleanup(shutil.rmtree, path.parent, True)
        doc = Document()
        doc.add_paragraph(LONG)
        doc.save(str(path))
        if record:
            ownership.write_record(path, ownership.units(path))   # delivered: the plugin's text
        doc = Document(str(path))
        doc.add_paragraph("Glosario", style="Heading 1")   # the teacher's own section
        doc.add_paragraph("Red: conjunto de equipos conectados.")
        doc.add_paragraph("Fuentes", style="Heading 1")
        doc.save(str(path))
        return path

    def run_finish(self, path):
        r = subprocess.run([sys.executable, str(SCRIPTS / "finish_anthology.py"), str(path)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return [p.text for p in Document(str(path)).paragraphs]

    def test_the_teachers_glossary_is_not_removed(self):
        self.assertIn("Red: conjunto de equipos conectados.", self.run_finish(self.make(record=True)))

    def test_a_fresh_build_still_loses_its_glossary(self):
        self.assertNotIn("Glosario", self.run_finish(self.make(record=False)))


if __name__ == "__main__":
    unittest.main()
