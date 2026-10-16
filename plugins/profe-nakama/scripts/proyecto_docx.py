"""Build one project DOCX per group from a JSON spec (skills/sanji/references/project.md).

Usage: PYTHONPATH=<python-docx deps> python3 proyecto_docx.py spec.json output_dir/
Every group gets the same document (instructions, guiding questions, rubric); only the topic
changes. Guiding questions may use {campo}, replaced by each group's «campo» phrase.
Same institutional header and page layout as the practices (assets/plantilla-practica.docx).
"""
import json
import re
import sys
import unicodedata
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt

from encabezado import set_crest
from practica_docx import C, HEADER_FILL, L, TEMPLATE, add_runs, bullet, keep, page_break, para, rubric_table, set_font, shade, student_block
from idioma import spanish
from sello import sellar


# Fixed, logical order of a project's parts (creator, 2026-10-14): research, written document, presentation,
# and last any extra hand-made or digital product the teacher asks for (prototype, model, poster, infographic...).
PART_ORDER = ["investigacion", "documento", "presentacion", "elaboracion"]


def slug(text):
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Za-z0-9]+", "_", text).strip("_")


def start(spec):
    doc = Document(str(TEMPLATE))
    for t in doc.sections[0].header._element.iter(qn("w:t")):
        # Each name appears twice: the DrawingML text box and its VML fallback.
        t.text = t.text.replace("{{COLEGIO}}", spec["colegio"]).replace("{{DOCENTE}}", spec["docente"])
    set_crest(doc.sections[0].header, spec["colegio"], spec.get("escudo"))
    body = doc.element.body
    for child in list(body):
        if child.tag != qn("w:sectPr"):
            body.remove(child)
    set_font(doc.styles["Normal"])
    doc.styles["Normal"].paragraph_format.space_after = Pt(0)
    return doc


def build(spec, grupo, out):
    doc = start(spec)
    total = 3 * len(spec["rubrica"])
    para(doc, "Proyecto", bold=True, size=16, align=C, after=8)
    student_block(doc, spec["unidad"], total)

    # Short general indications: what belongs to one component is explained inside its own part (creator, 2026-10-14).
    para(doc, "Indicaciones generales", align=L, after=4)
    for line in spec["indicaciones"]:
        bullet(doc, line)
    para(doc, after=6)
    para(doc, f"Grupo {grupo['numero']}: {grupo['tema']}", bold=True, size=14, align=C, after=4)
    para(doc, grupo["descripcion"], align=C, after=10)

    # One part per component the user chose (research, written document, presentation, model...), titled like
    # the practices' parts. A part may carry an intro, requirement bullets and guiding questions grouped by theme.
    n = 0
    for k, parte in enumerate(sorted(spec["partes"], key=lambda x: PART_ORDER.index(x["tipo"])), 1):
        keep(para(doc, f"Parte {k} – {parte['titulo']}", bold=True, size=14, before=8, after=6))
        # Mandatory in projects: context and orientation before the part's instructions (creator, 2026-10-14).
        if not parte.get("intro"):
            sys.exit(f"La parte «{parte['titulo']}» no tiene texto introductorio: en un proyecto es obligatorio.")
        para(doc, parte["intro"].format(campo=grupo["campo"]), after=4)
        for line in parte.get("indicaciones", []):
            bullet(doc, line.format(campo=grupo["campo"]))
        # Requirements as short labelled paragraphs, easier to read than a bare list of bullets.
        for sec in parte.get("secciones", []):
            para(doc, f"**{sec['titulo']}.** {sec['texto'].format(campo=grupo['campo'])}", after=6)
        for bloque in parte.get("preguntas", []):
            # Theme titles without numbers: only the questions are numbered (creator, 2026-10-14).
            keep(para(doc, re.sub(r"^\d+\.\s*", "", bloque["titulo"]), bold=True, before=12, after=2))
            for q in bloque["items"]:
                n += 1
                p = para(doc, f"**{n}.** {q.format(campo=grupo['campo'])}", after=6)
                p.paragraph_format.left_indent = Inches(0.3)
        para(doc, after=6)

    page_break(doc)
    para(doc, "Rúbrica", bold=True, size=14, align=C, after=8)
    rubric_table(doc, [(f"**{n}.** {r['aspecto']}", r["rubrica"]) for n, r in enumerate(spec["rubrica"], 1)],
                 3 * len(spec["rubrica"]))
    doc.core_properties.title = f"Proyecto - Grupo {grupo['numero']} - {grupo['tema']}"
    doc.core_properties.subject = spec["unidad"]
    doc.save(out)
    spanish(out)   # every language mark in Spanish (creator rule, 2026-10-15)
    sellar(out, "proyecto")   # plugin version and document kind (spec S6)


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8") as fh:
        spec = json.load(fh)
    for key in ("colegio", "docente"):
        if not spec.get(key):
            sys.exit(f"Falta «{key}» en la especificación: se pregunta al iniciar el trabajo.")
    out_dir = Path(sys.argv[2])
    out_dir.mkdir(exist_ok=True)
    for grupo in spec["grupos"]:
        out = out_dir / f"Proyecto Grupo {grupo['numero']} - {grupo['tema']}.docx"
        build(spec, grupo, out)
        print(out)
