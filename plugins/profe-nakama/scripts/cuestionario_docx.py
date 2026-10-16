"""Build the question bank of one learning outcome: cuestionarios/Cuestionario RA<n>.docx.

Usage: PYTHONPATH=<python-docx deps> python3 cuestionario_docx.py book.md out.docx <ra_number> "<ra text>" <theme numbers, e.g. 1,2,3>
       --colegio "<school name>" [--escudo <crest image>]   (the school decides the crest, as in every document)
Takes the «### Preguntas del tema N» lists (question + «**Respuesta:**») of the book markdown, segmented by theme.
Same text format as the book (Arial 12, justified), the institutional header (logos) and the RA in a
«Resultado de aprendizaje» banner at the top of the content.
"""
import re
import sys

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Pt

from practica_docx import C, J, L, TEMPLATE, add_runs, keep, para, set_font
from idioma import spanish
from sello import sellar
from encabezado import set_crest


def themes(md):
    """[(number, title, [(question, answer), ...])] from the book markdown (first «# » is the unit)."""
    out, n, cur = [], 0, None
    lines = md.splitlines()
    for i, line in enumerate(lines):
        if line.startswith("# ") and not line.startswith("## "):
            n += 1
            if n > 1:
                cur = (n - 1, line[2:].strip(), []); out.append(cur)
        m = re.match(r"\s*\d+\.\s+(.*)", line)
        if cur and m and i + 1 < len(lines) and "**Respuesta:**" in lines[i + 1]:
            cur[2].append((m.group(1).strip(), lines[i + 1].split("**Respuesta:**", 1)[1].strip()))
    return out


def build(md_path, out, ra, ra_text, wanted, air=21, colegio=None, escudo=None):
    # Same institutional header as every document (the two logos; creator, 2026-10-16) and the school's crest.
    if not colegio:
        sys.exit("Falta --colegio: el colegio decide el escudo del encabezado.")
    doc = Document(str(TEMPLATE))
    set_crest(doc.sections[0].header, colegio, escudo)
    body = doc.element.body
    for child in list(body):
        if child.tag != qn("w:sectPr"):
            body.remove(child)
    set_font(doc.styles["Normal"])
    doc.styles["Normal"].paragraph_format.space_after = Pt(0)

    data = {n: (t, qs) for n, t, qs in themes(open(md_path, encoding="utf-8").read())}
    for k, n in enumerate(wanted):
        title, qs = data[n]
        assert qs, (n, "tema sin preguntas")
        keep(para(doc, f"{n}. {title}", bold=True, size=14, align=L, before=0 if k == 0 else 18, after=8))
        for q_n, (q, a) in enumerate(qs, 1):
            # Whole question in bold, with wide air above it (creator, 2026-10-14).
            keep(para(doc, f"{q_n}. {q}", bold=True, align=J, before=air, after=2))
            para(doc, f"**Respuesta:** {a}", align=J, after=4)
    # The RA opens the content with the summary's «Resultado de aprendizaje» banner (creator, 2026-10-16).
    from componentes_word import Kit
    from aire_word import aplicar_aire
    Kit(doc).outcome_box(body[0], ra_text)
    aplicar_aire(doc)
    doc.core_properties.title = f"Cuestionario RA{ra}"
    doc.save(out)
    spanish(out)   # every language mark in Spanish (creator rule, 2026-10-15)
    sellar(out, "cuestionario")   # plugin version and document kind (spec S6)


if __name__ == "__main__":
    # Wide air before each question: 21 pt by default; when that leaves a gap or a near-empty last page, the
    # nearest value between 18 and 24 pt that lays out cleanly (visually the same; creator, 2026-10-14).
    import contextlib, io
    from revisar_paginas import check
    argv = sys.argv[1:]
    opts = {}
    for flag in ("--colegio", "--escudo"):
        if flag in argv:
            k = argv.index(flag); opts[flag[2:]] = argv[k + 1]; del argv[k:k + 2]
    args = argv[0:4] + [[int(x) for x in argv[4].split(",")]]
    for air in (21, 22, 20, 23, 19, 24, 18):
        build(*args, air=air, **opts)
        with contextlib.redirect_stdout(io.StringIO()):
            _, problems = check(sys.argv[2])
        if not problems:
            break
    else:
        sys.exit("El cuestionario no queda limpio con ningún espacio entre 18 y 24 pt: revise el contenido.")
    print(sys.argv[2])
