"""Build an exam DOCX from a JSON spec (skills/zoro/references/exam.md).

Usage: pn exam_docx.py spec.json out.docx
Clean header (no institutional block), parts titled «I Parte. <Instrumento> (N pts)», a distribution page
(instrument -> learning outcomes and points) and the solved answer sheet at the end.
Part types: seleccion, correspondencia, identificacion, ejercicios, caso, ejecucion.
Spec «modalidad»: «escrito» (default) or «ejecucion» (performance exam: tasks done in a tool, delivered as files;
skills/zoro/references/exam.md). «instrucciones_generales» (list) replaces the default general instructions;
the two «El examen consta de…» lines are always added.
"""
import json
import sys
from collections import Counter, defaultdict

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.oxml.ns import qn
from docx.shared import Inches, Pt

from docx_pages import SCALE, font
from page_footer import empty_footer, page_bar
from header import base_document, set_crest
from docx.enum.section import WD_SECTION
import datetime
from practice_docx import (C, HEADER_FILL, L, TABLE_AIR, add_runs, answer_lines, answer_table, answer_list, check_drawing, correspondence_table, inline_numbering, keep,
                           keep_table, new_page, page_break, para, set_font, shade, word_box)
from practice_docx import rubric_table as shared_rubric
from language import spanish
from table_style import center_all
from stamp import apply

# Spacing of multiple-choice items (MEP: generous space between items); tuned with check_pages.
SEL_BEFORE, OPT_AFTER = 14, 4

ROMAN = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII"]

# General instructions (MEP 10.1, creator's wording). The performance list is provisional until the creator's
# real performance exams arrive (creator, 2026-10-16).
WRITTEN_INSTRUCTIONS = ["Lea cuidadosamente las instrucciones de cada pregunta.",
                        "No se permite el uso de ningún dispositivo electrónico personal.",
                        "Utilizar lapicero de tinta negra o azul.",
                        "Si se equivoca en alguna respuesta debe colocar paréntesis y escribir «NO».",
                        "En caso de utilizar corrector, tachones o lápiz pierde el derecho a reclamos.",
                        "Se debe contestar de acuerdo con el material de clases y tareas del OneDrive."]
PERFORMANCE_INSTRUCTIONS = ["Lea cuidadosamente las instrucciones de cada parte antes de iniciar.",
                            "Utilice únicamente las herramientas y los archivos que indica cada parte.",
                            "No se permite el uso de ningún dispositivo electrónico personal.",
                            "Guarde su trabajo con frecuencia para no perder avances.",
                            "Entregue cada archivo con el nombre y en el lugar que indica cada parte.",
                            "Se debe contestar de acuerdo con el material de clases y tareas del OneDrive."]


def exam_answer(doc, label, answer):
    """One answer of the sheet: inline, or its label alone above a numbered list (creator, 2026-10-25)."""
    if isinstance(answer, list):
        if label:
            para(doc, label, after=2)
        answer_list(doc, answer, indent=0)
    else:
        para(doc, f"{label} {answer}".strip(), after=2)


def part_points(part):
    t = part["tipo"]
    if t == "seleccion":
        return len(part["items"])
    if t == "correspondencia":
        return len(part["filas"])
    if t == "identificacion":
        return len(part["respuestas"])
    if t == "ejecucion":
        return 3 * len(part["rubrica"])   # 3/2/0 per rubric row
    return sum(i["puntos"] for i in part["items"])


def ra_points(part):
    """Points per learning outcome inside one part."""
    pts = Counter()
    if part["tipo"] == "seleccion":
        for it in part["items"]:
            pts[it["ra"]] += 1
    elif part["tipo"] in ("ejercicios", "caso") and any("ra" in i for i in part["items"]):
        for it in part["items"]:
            pts[it.get("ra", part.get("ra"))] += it["puntos"]
    else:
        pts[part["ra"]] += part_points(part)
    return pts


def clean_header(doc):
    for sec in doc.sections:
        for hdr in (sec.header, sec.first_page_header, sec.even_page_header):
            el = hdr._element
            for child in list(el):
                el.remove(child)
            el.append(doc.element.body.makeelement(qn("w:p"), {}))


def exam_header(doc, school, crest=None):
    """The same header as every document: the MEP and government logos and the school crest, no text box
    (creator, 2026-10-16)."""
    set_crest(doc.sections[0].header, school, crest)


def start(spec):
    doc = base_document()
    exam_header(doc, spec["colegio"], spec.get("escudo"))
    set_font(doc.styles["Normal"])
    doc.styles["Normal"].paragraph_format.space_after = Pt(0)
    return doc


def rubric_table(doc, crit, levels):
    """Exercise rubric: one row, levels with their points (e.g. 3 / 2 / 0)."""
    heads = ["Criterio"] + [f"{name} ({p} pts)" if p != 1 else f"{name} (1 pt)" for name, p, _ in levels]
    table = doc.add_table(rows=2, cols=len(heads))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    widths = [Inches(1.5)] + [Inches(5.4 / len(levels))] * len(levels)
    for cell, h, w in zip(table.rows[0].cells, heads, widths):
        cell.width = w
        p = cell.paragraphs[0]; p.alignment = C
        add_runs(p, h, bold=True); shade(cell, HEADER_FILL)
    for cell, v, w in zip(table.rows[1].cells, [crit] + [d for _, _, d in levels], widths):
        cell.width = w
        p = cell.paragraphs[0]; p.alignment = L
        p.paragraph_format.space_before = Pt(3); p.paragraph_format.space_after = Pt(3)
        add_runs(p, v)
        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
    keep_table(table)


def figure_width(doc, part):
    """Inches for the identification figure: as wide as the text, so its labels can be read (Beta 2026-11-03: «la
    figura no está ocupando el 100% del ancho … casi no se lee esa letra de la figura»); narrower only as much as
    it takes for the figure, the instructions and the answer table to fit on one page, never under the width the
    spec gives."""
    from PIL import Image
    sec = doc.sections[0]
    text_width = (sec.page_width - sec.left_margin - sec.right_margin) / 914400
    text_height = (sec.page_height - sec.top_margin - sec.bottom_margin) / 914400
    with Image.open(part["imagen"]) as im:
        ratio = im.height / im.width
    # What shares the page with it: the part heading and its instructions (about 4 lines), the air around the
    # figure and the answer table (a heading row and one 0.35 in row per answer).
    others = (4 * 0.21 + 2 * TABLE_AIR / 72) + 0.3 + 0.35 * len(part["respuestas"]) + 0.3
    fits = (text_height - others) / ratio
    return max(part.get("ancho", text_width), min(text_width, fits))


def build(spec, out, narrower=0.0):
    check_drawing(spec)   # never an item that depends on drawing (creator, 2026-10-25)
    inline = [it.get("respuesta") for part in spec["partes"] for it in part.get("items", [])] + \
        [part.get("respuesta") for part in spec["partes"] if part["tipo"] == "ejecucion"]
    if any(inline_numbering(a) for a in inline):
        # way-out: inline
        sys.exit("Respuesta con numeración seguida en un solo párrafo: escríbala como lista (creator, 2026-10-25).")
    no_case = [p_.get("instrumento", "?") for p_ in spec["partes"]
               if p_["tipo"] == "caso"   # a blank title or text is no title or text
               and not (str(p_.get("titulo") or "").strip() and str(p_.get("texto") or "").strip())]
    if no_case:
        # way-out: exnocase
        sys.exit("Partes de casos sin caso (les falta «titulo» o «texto»): " + ", ".join(f"«{x}»" for x in no_case)
                 + ". Dé a la parte el título del caso y el texto del caso con todos sus datos; si no hay un caso, las "
                   "preguntas van en la parte de su propio instrumento (zoro exam.md, Bloque 2), nunca en una de casos.")
    doc = start(spec)
    total = sum(part_points(p) for p in spec["partes"])
    if total != spec["total"]:
        # way-out: extotal
        sys.exit(f"El total del examen ({spec['total']}) no es la suma de los puntos de sus partes ({total}): "
                 f"ponga «total»: {total}.")
    # The percentage of the grade is the teacher's answer (creator, note 87); a spec made before it was asked
    # was always worth 25%.
    percent = spec.get("porcentaje", 25)
    percent = int(percent) if float(percent).is_integer() else percent
    # Administrative part (MEP 10.1), creator's format (2026-10-13).
    para(doc, spec["colegio"], bold=True, size=14, align=C, after=8)
    left = [f"Especialidad: {spec['especialidad']}", f"Subárea: {spec['subarea']}", f"Docente: {spec['docente']}",
            "Estudiante: ______________________________", "Sección: ________________________________",
            "Nombre y firma encargado legal:", "______________________________________", "______________________________________"]
    right = [f"__ Semestre-__ Prueba Parcial {datetime.date.today().year}", f"Nivel: {spec['nivel']}",
             "Duración de la prueba: 80 minutos", f"Puntuación: {total} puntos", f"Valor porcentual: {percent}%",
             "Puntos obtenidos: ____________", "Porcentaje obtenido: ____________", "Calificación obtenida: ____________"]
    # Every administrative line fits ONE line of its column (measured with the real font).
    # The specialty, the subarea and the teacher's name may take two lines: a long name cannot be shortened.
    wide = [ln for lines, w in ((left, 3.9), (right, 3.0)) for ln in lines
            if not ln.startswith(("Especialidad", "Subárea", "Docente"))
            and font(12, False).getlength(ln) / SCALE > w * 72 - 11]
    if wide:
        # way-out: exadmin
        sys.exit("Líneas administrativas que no caben en una línea: " + " | ".join(wide)
                 + ". Escriba el nivel como lo nombra el programa («Undécimo»).")
    adm = doc.add_table(rows=1, cols=2)
    for cell, lines, w in zip(adm.rows[0].cells, (left, right), (3.9, 3.0)):
        cell.width = Inches(w)
        for k, ln in enumerate(lines):
            p = cell.paragraphs[0] if k == 0 else cell.add_paragraph()
            add_runs(p, ln); p.alignment = L
            p.paragraph_format.space_after = Pt(1)
    keep_table(adm)
    parts = [p_["instrumento"][:1].lower() + p_["instrumento"][1:] for p_ in spec["partes"]]
    parts_txt = ", ".join(parts[:-1]) + " y " + parts[-1] if len(parts) > 1 else parts[0]
    n_words = ["una", "dos", "tres", "cuatro", "cinco", "seis", "siete", "ocho"]
    default = PERFORMANCE_INSTRUCTIONS if spec.get("modalidad") == "ejecucion" else WRITTEN_INSTRUCTIONS
    instr = list(spec.get("instrucciones_generales", default)) + [
        f"El examen consta de {n_words[len(parts) - 1]} partes: {parts_txt}.",
        f"El examen consta de {spec.get('paginas', '__')} páginas."]
    para(doc, "Instrucciones generales:", bold=True, align=L, before=14, after=6)
    for k, line in enumerate(instr, 1):
        para(doc, f"{k}- {line}", align=L, after=2)

    # Multiple-choice options must fit on ONE line (creator, 2026-10-12): measured with the real font.
    sec = doc.sections[0]
    avail = (sec.page_width - sec.left_margin - sec.right_margin) / 12700 - 0.35 * 72
    long_opts = [o for p in spec["partes"] if p["tipo"] == "seleccion" for it in p["items"] for o in it["opciones"]
                 if font(12, False).getlength(f"(     ) {o}") / SCALE > avail]
    if long_opts:
        # way-out: exopts
        sys.exit("Opciones que no caben en una línea (acórtelas): " + " | ".join(long_opts))

    q = 0
    for n, part in enumerate(spec["partes"]):
        pts = part_points(part)
        keep(para(doc, f"{ROMAN[n]} Parte. {part['instrumento']} ({pts}pts)", bold=True, size=14, before=16, after=6))
        instruction = part["instruccion"]
        if part["tipo"] in ("seleccion", "correspondencia", "identificacion") and "1 punto" not in instruction:
            # Block 1: the instructions always state the value of each correct answer.
            instruction = instruction.rstrip() + " Cada respuesta correcta vale 1 punto."
        keep(para(doc, f"**Instrucciones:** {instruction}", after=TABLE_AIR if part["tipo"] in ("correspondencia", "identificacion") else 6))
        t = part["tipo"]
        if t == "seleccion":
            for it in part["items"]:
                q += 1
                keep(para(doc, f"**{q}.** {it['pregunta']}", before=SEL_BEFORE, after=4))
                for k, opt in enumerate(it["opciones"]):
                    p = para(doc, f"(     ) {opt}", align=L, after=OPT_AFTER)
                    p.paragraph_format.left_indent = Inches(0.35)
                    if k < len(it["opciones"]) - 1:
                        keep(p)
        elif t == "correspondencia":
            # Concepts with a random symbol, descriptions without letters (creator, 2026-10-25).
            try:
                part["respuesta"] = correspondence_table(doc, part["filas"], part.get("columnas", ["Columna A", "", "Columna B"]))
            except ValueError as exc:
                # way-out: asocie
                sys.exit(str(exc))
        elif t == "identificacion":
            picture = keep(para(doc, align=C, after=0))
            width = max(part.get("ancho", 0), figure_width(doc, part) - narrower)
            picture.add_run().add_picture(part["imagen"], width=Inches(width))
            if part.get("lista"):   # only at easy difficulty (exam.md)
                keep(para(doc, part["pregunta_lista"], before=6, after=6))
                word_box(doc, part["lista"])
            else:
                keep(para(doc, after=TABLE_AIR))
            answer_table(doc, {"encabezados": ["N.°", "Nombre del elemento"],
                               "filas": [[str(i), ""] for i in range(1, len(part["respuestas"]) + 1)],
                               "anchos": [0.8, 6.1], "alto_fila": 0.35})
        elif t == "ejercicios":
            for k, it in enumerate(part["items"], 1):
                keep(para(doc, f"**Ejercicio {k}.** ({it['puntos']} pts) {it['enunciado']}", before=8, after=2))
                answer_lines(doc, it.get("lineas", 4))
                # The exercise, its answer lines and its rubric stay on one page.
                doc.paragraphs[-1].paragraph_format.keep_with_next = True
                keep(para(doc, "**Rúbrica de evaluación**", before=8, after=8))
                rubric_table(doc, it["criterio"], [tuple(x) for x in it["niveles"]])
        elif t == "caso":
            keep(para(doc, part["titulo"], bold=True, align=C, before=6, after=4))
            # The case text never splits and its rubric follows it (the student sees what is graded before
            # answering); the questions may continue on the next page, each one whole.
            p = keep(para(doc, f"**Caso:** {part['texto']}", after=6))
            p.paragraph_format.keep_together = True
            if part.get("rubrica"):
                keep(para(doc, "**Rúbrica de evaluación del caso**", before=8, after=8))
                answer_table(doc, {"encabezados": ["Criterio", "Puntos"],
                                   "filas": [[c_, str(p_)] for c_, p_ in part["rubrica"]], "anchos": [6.0, 0.9]})
            for it in part["items"]:
                pt = "1 pt" if it["puntos"] == 1 else f"{it['puntos']} pts"
                keep(para(doc, f"**{it['letra']})** {it['pregunta']} ({pt})", before=12, after=2))
                answer_lines(doc, it.get("lineas", 2))
        elif t == "ejecucion":
            # Performance part: the student does the tasks in a tool and delivers a file (exam.md).
            if part.get("contexto"):
                keep(para(doc, part["contexto"], after=6))
            if part.get("archivos"):
                keep(para(doc, "**Archivos que recibe:** " + ", ".join(part["archivos"]), after=6))
            for k, task in enumerate(part["tareas"], 1):
                p = para(doc, f"{k}. {task}", align=L, after=4)
                p.paragraph_format.left_indent = Inches(0.35)
            para(doc, f"**Entrega:** {part['entrega']}", before=6, after=8)
            keep(para(doc, "**Rúbrica de evaluación**", before=8, after=8))
            shared_rubric(doc, [(r["aspecto"], r["rubrica"]) for r in part["rubrica"]], part_points(part))

    # Distribution and answer sheet live in their own section: they are not counted as exam pages.
    page_bar(doc.sections[0])
    teacher = doc.add_section(WD_SECTION.NEW_PAGE)
    empty_footer(teacher)
    para(doc, "Distribución de puntos", bold=True, size=14, align=C, after=8)
    rows, per_ra = [], Counter()
    for n, part in enumerate(spec["partes"]):
        rp = ra_points(part)
        per_ra.update(rp)
        ras = ", ".join(f"RA {r} ({v} pts)" for r, v in sorted(rp.items()))
        rows.append([f"{ROMAN[n]} Parte", part["instrumento"], ras, str(part_points(part))])
    rows.append(["**Total**", "", "", f"**{total}**"])
    answer_table(doc, {"encabezados": ["Parte", "Instrumento", "Resultados de aprendizaje", "Puntos"], "filas": rows,
                       "anchos": [1.0, 2.0, 3.0, 0.9]})
    para(doc, after=6)
    answer_table(doc, {"encabezados": ["Resultado de aprendizaje", "Puntos"],
                       "filas": [[f"RA {r}", str(v)] for r, v in sorted(per_ra.items())] + [["**Total**", f"**{total}**"]],
                       "anchos": [4.0, 1.5]})

    # Answer sheet.
    new_page(doc, "Hoja de respuestas", bold=True, size=14, align=C, after=8)
    q = 0
    for n, part in enumerate(spec["partes"]):
        keep(para(doc, f"{ROMAN[n]} Parte. {part['instrumento']}", bold=True, before=8, after=4))
        t = part["tipo"]
        if t == "seleccion":
            for it in part["items"]:
                q += 1
                para(doc, f"**{q}.** {it['opciones'][it['correcta']]}", after=2)
        elif t == "correspondencia":
            para(doc, part["respuesta"], after=2)
        elif t == "identificacion":
            answer_list(doc, part["respuestas"], indent=0)
        elif t == "ejercicios":
            for k, it in enumerate(part["items"], 1):
                exam_answer(doc, f"**Ejercicio {k}.**", it["respuesta"])
        elif t == "caso":
            for it in part["items"]:
                exam_answer(doc, f"**{it['letra']})**", it["respuesta"])
        elif t == "ejecucion":
            exam_answer(doc, "", part["respuesta"])
    doc.core_properties.title = f"Examen - {spec['unidad']}"
    center_all(doc)
    import topic
    topic.refuse_material_output(out)   # the delivery gate: deliver.py copies it
    doc.save(out)
    spanish(out)   # every language mark in Spanish (creator rule, 2026-10-15)
    apply(out, "examen")   # plugin version and document kind (spec S6)
    return rows, per_ra


def build_fitted(spec, out):
    """Build the exam with its identification figures as wide as possible: from the text width down, 0.25 in at a
    time and never under the spec's width, the first width whose pages pass check_pages (Beta 2026-11-03: the
    figure grows so it can be read, and shrinks only as much as it takes to fit). Else the widest, for the delivery
    gate to report."""
    import contextlib, copy, io, random
    from check_pages import check
    shuffle = random.getstate()   # every try shuffles the matching columns the same way
    figures = [p for p in spec["partes"] if p["tipo"] == "identificacion"]
    # Enough steps to reach the narrowest given width from any text width (a Letter page is at most 8.5 in wide).
    steps = 1 + int((8.5 - min((p.get("ancho", 0) for p in figures), default=8.5)) / 0.25) if figures else 1
    for k in range(steps):
        random.setstate(shuffle)
        result = build(copy.deepcopy(spec), out, narrower=0.25 * k)
        if not figures:
            return result
        with contextlib.redirect_stdout(io.StringIO()):
            _, problems = check(out, "examen")
        if not problems:
            return result
    random.setstate(shuffle)
    return build(spec, out)


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8") as fh:
        spec = json.load(fh)
    rows, per_ra = build_fitted(spec, sys.argv[2])
    for r in rows:
        print(" | ".join(r))
    print("Por RA: " + ", ".join(f"RA {r}: {v}" for r, v in sorted(per_ra.items())))
