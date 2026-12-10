"""Build one project DOCX per group from a JSON spec (skills/sanji/references/project.md).

Usage: pn project_docx.py spec.json output_dir/
Every group gets the same document (instructions, guiding questions, rubric); only the topic
changes. Guiding questions may use {campo}, replaced by each group's «campo» phrase.
Same institutional header and page layout as the practices (scripts/header.py).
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

from header import base_document, set_crest
from practice_docx import C, HEADER_FILL, L, TABLE_AIR, add_runs, answer_table, bullet, check_drawing, keep, new_page, page_break, para, rubric_table, set_font, shade, stated_groups, student_block, modality_line, modality_problems
from language import spanish
from table_style import center_all
from stamp import apply
import text_forms


# Fixed, logical order of a project's parts (creator, 2026-10-14): research, written document, the product (anything
# tangible or digital the groups hand in: a database, a manual, a prototype…), and the presentation last, where the
# product is shown (creator, 2026-12-09: «pueden ser presentados en la propia presentacion, no van "despues" o
# "antes" […] lo que si debe quedar claro es que es una parte del proyecto y que vale puntos»).
PART_ORDER = ["investigacion", "documento", "elaboracion", "presentacion"]

# The project's shape, chosen with the proposal the teacher approved (creator, 2026-12-08, S6): one case per group
# (the default, and every project made before), one topic shared by every group (each group may get its own
# questions, «siempre la misma cantidad de preguntas»), or no case at all.
SHAPES = ("por_grupo", "comun", "sin_caso")



# The general directions are always the program's, like the header (creator, 2026-12-01: «la IA NO PODRÁ ESCRIBIR
# indicaciones [...] Igual aplica para los otros documentos, proyecto, examen»): a spec's «indicaciones» is never read;
# each part's own «indicaciones» stay the AI's.
GENERAL_DIRECTIONS = ["Lean con atención las indicaciones de cada parte antes de empezar.",
                      "Entreguen el trabajo en la fecha y hora establecidas; si lo entregan después, se revisará de "
                      "forma formativa."]


def section_table(doc, table, campo):
    """An optional table in a part's section (S8): Word's default table, like the practices' tables, with the measured
    column split (nota 66), one cell per column (nota 64; a row given as [] stays blank to fill in), never cut across
    pages; the page check moves it whole to the next page like any other table."""
    heads = [h.format(campo=campo) for h in table["encabezados"]]
    rows = [[c.format(campo=campo) for c in r] for r in table["filas"]]
    for k, r in enumerate(rows, 1):
        if r and len(r) != len(heads):
            # way-out: rowcells
            sys.exit(f"La tabla de la sección tiene en la fila {k}, sin contar los encabezados, {len(r)} celdas y {len(heads)} columnas "
                     f"(encabezados: {' | '.join(heads)}): cada fila lleva una celda por columna, en el orden de los "
                     "encabezados.")
    from word_components import ComponentError, Kit
    kit = Kit(doc)
    try:
        fracs = kit.auto_fracs([heads] + [r for r in rows if r], size=12)
    except ComponentError as exc:
        # way-out: rowcells
        sys.exit(f"La tabla de la sección no entra en el ancho de la página: {exc}.")
    answer_table(doc, {"encabezados": heads, "filas": rows, "anchos": [f * kit.text_w for f in fracs]})
    Kit.unbreakable(doc.tables[-1])   # the heading row too: no row breaks across pages

def slug(text):
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Za-z0-9]+", "_", text).strip("_")


def start(spec):
    doc = base_document()
    set_crest(doc.sections[0].header, spec["colegio"], spec.get("escudo"))
    set_font(doc.styles["Normal"])
    doc.styles["Normal"].paragraph_format.space_after = Pt(0)
    return doc


def build(spec, group, out):
    import identity
    spec = identity.applied(spec, out)   # the job's record decides the teacher, school and crest
    check_drawing(spec)   # never an activity that depends on drawing (creator, 2026-10-25)
    doc = start(spec)
    total = 3 * len(spec["rubrica"])
    para(doc, "Proyecto", bold=True, size=16, align=C, after=8)
    student_block(doc, spec["unidad"], total)

    # Short general indications: what belongs to one component is explained inside its own part (creator, 2026-10-14).
    para(doc, "Indicaciones generales", align=L, after=4)
    for line in [modality_line(spec, "distribucion")] + GENERAL_DIRECTIONS:   # always the program's, never the spec's
        bullet(doc, line)
    para(doc, after=6)
    if spec.get("asignacion") == "sin_caso":   # no case: only the group's number
        para(doc, f"Grupo {group['numero']}", bold=True, size=14, align=C, after=10)
    else:
        para(doc, f"Grupo {group['numero']}: {group['tema']}", bold=True, size=14, align=C, after=4)
        para(doc, group["descripcion"], align=C, after=10)
    campo = group.get("campo", "")

    # One part per component the user chose (research, written document, presentation, model...), titled like
    # the practices' parts. A part may carry an intro, requirement bullets and guiding questions grouped by theme.
    n = 0
    for k, part in enumerate(sorted(spec["partes"], key=lambda x: PART_ORDER.index(x["tipo"])), 1):
        keep(para(doc, f"Parte {k} – {part['titulo']}", bold=True, size=14, before=8, after=6))
        # Mandatory in projects: context and orientation before the part's instructions (creator, 2026-10-14).
        if not part.get("intro"):
            # way-out: pintro
            sys.exit(f"La parte «{part['titulo']}» no tiene texto introductorio: en un proyecto es obligatorio.")
        para(doc, part["intro"].format(campo=campo), after=4)
        if part["tipo"] == "presentacion" and spec.get("minutos_exposicion"):
            # The teacher's answer (sanji project.md step 8), written by the program, never by the AI (nota 75).
            para(doc, f"**Tiempo de exposición.** Cada grupo tiene {spec['minutos_exposicion']} minutos para exponer.",
                 after=6)
        for line in part.get("indicaciones", []):
            bullet(doc, line.format(campo=campo))
        # Requirements as short labelled paragraphs, easier to read than a bare list of bullets.
        after_table = False
        for sec in part.get("secciones", []):
            lead = para(doc, f"**{sec['titulo']}.** {sec['texto'].format(campo=campo)}", after=6,
                        before=TABLE_AIR if after_table else 0)
            after_table = bool(sec.get("tabla"))
            if after_table:
                lead.paragraph_format.space_after = Pt(TABLE_AIR)
                keep(lead)
                section_table(doc, sec["tabla"], campo)
        own = (part.get("preguntas_por_grupo") or {}).get(str(group["numero"]), [])   # a shared topic, own questions
        for block in part.get("preguntas", []) + own:
            # Theme titles without numbers: only the questions are numbered (creator, 2026-10-14).
            keep(para(doc, re.sub(r"^\d+\.\s*", "", block["titulo"]), bold=True, before=12, after=2))
            for q in block["items"]:
                n += 1
                p = para(doc, f"**{n}.** {q.format(campo=campo)}", after=6)
                p.paragraph_format.left_indent = Inches(0.3)
        para(doc, after=6)

    new_page(doc, "Rúbrica", bold=True, size=14, align=C, after=8)
    rubric_table(doc, [(f"**{n}.** {r['aspecto']}", r["rubrica"]) for n, r in enumerate(spec["rubrica"], 1)],
                 3 * len(spec["rubrica"]))
    doc.core_properties.title = " - ".join(["Proyecto", f"Grupo {group['numero']}"] + ([topic] if (topic := shown_topic(spec, group)) else []))
    doc.core_properties.subject = spec["unidad"]
    center_all(doc)
    import topic
    topic.refuse_material_output(out)   # the delivery gate: deliver.py copies it
    doc.save(out)
    spanish(out)   # every language mark in Spanish (creator rule, 2026-10-15)
    apply(out, "proyecto")   # plugin version and document kind (spec S6)


# Phrases that narrow a case more than it needs (creator, 2026-11-01: «sin acotar el contexto de más ("del barrio",
# "los jóvenes")»).
# On the folded text (text_forms): the neighbourhood, the age and the audience, with their finite synonyms.
NARROWING = re.compile(r"(?<!\w)(?:(?:del|de|en el|en la) (?:barrio|vecindario|barriada)"
                       r"|l[oa]s (?:jovenes|adolescentes)|(?:para|de) (?:la )?(?:jovenes|adolescentes|juventud)"
                       r"|para (?:l[oa]s )?(?:estudiantes|alumn[oa]s|colegiales|ninos|ninas|adultos mayores)"
                       r"|(?:la )?tercera edad)(?!\w)")


def group_problems(spec):
    """The teacher's distribution for this project («distribucion»: members of each group, which may differ, and the
    section size when known; creator, 2026-11-01): one topic per group, no group beyond the distribution, the groups
    cover the section, and the directions say the same numbers."""
    out = modality_problems(spec, ("grupos",))
    shape = spec.get("asignacion", "por_grupo")
    if shape not in SHAPES:
        return out + [f"la forma del proyecto «{shape}» no existe: es «por_grupo» (un caso por grupo), «comun» (el mismo "
                      "tema para todos) o «sin_caso»"]
    out += shape_problems(spec, shape)
    for part in spec.get("partes", []):   # a part's intro and directions never talk about the groups (final review, N1)
        out += stated_groups([""] + [str(part.get("intro", ""))] + [str(x) for x in part.get("indicaciones", [])])
    dist = spec.get("distribucion")
    if not dist or not dist.get("integrantes"):
        return out + ["falta la distribución de los grupos que dio el docente para este proyecto («distribucion»)"]
    sizes = dist["integrantes"]
    if dist.get("seccion") and sum(sizes) != dist["seccion"]:
        out.append(f"los grupos suman {sum(sizes)} estudiantes y la sección tiene {dist['seccion']}")
    for g in spec["grupos"]:
        if not 1 <= g["numero"] <= len(sizes):
            out.append(f"el grupo {g['numero']} no está en la distribución de {len(sizes)} grupos")
    for g in spec["grupos"] if shape != "sin_caso" else []:
        text = " ".join(str(g.get(k, "")) for k in ("tema", "descripcion", "campo"))
        r = text_forms.Reading(text)
        hits = [r.quote(m) for m in NARROWING.finditer(r.text)]
        if hits:
            out.append(f"el caso del grupo {g['numero']} acota el contexto de más ({', '.join(f'«{h}»' for h in hits)}): "
                       "sin barrio, edad ni público")
    topics = [text_forms.key(g.get("tema", "")) for g in spec["grupos"]]   # «Repostería» and «reposteria.» are one topic
    if shape != "sin_caso" and any(not t.strip() for t in topics):
        out.append("hay un grupo sin tema: en un proyecto con casos cada grupo lleva su tema")
    if shape == "por_grupo" and len(set(topics)) != len(topics):
        out.append("dos grupos tienen el mismo tema: un tema por grupo")
    if shape == "comun" and len(set(topics)) > 1:
        out.append("los grupos tienen temas distintos y el proyecto es de un mismo tema para todos: el mismo tema en cada grupo")
    return out


def shown_topic(spec, group):
    """The topic the document, its title and its file name show: none in a project without a case, even when the
    group still carries one."""
    return "" if spec.get("asignacion") == "sin_caso" else group.get("tema", "")


def shape_problems(spec, shape):
    """What the project's shape demands (S6): questions of their own only with a shared topic, one block list per group
    with the same number of questions, and no «{campo}» left to fill when there is no case."""
    out = []
    numbers = {str(g["numero"]) for g in spec.get("grupos", [])}
    for part in spec.get("partes", []):
        own = part.get("preguntas_por_grupo")
        if not own:
            continue
        if shape != "comun":
            out.append(f"la parte «{part.get('titulo')}» tiene preguntas por grupo y solo un proyecto de un mismo tema "
                       "para todos las lleva")
            continue
        if set(own) - numbers:
            out.append(f"en la parte «{part.get('titulo')}» hay preguntas para el grupo "
                       + ", ".join(sorted(set(own) - numbers)) + ", que no existe")
        if not numbers <= set(own):
            out.append(f"en la parte «{part.get('titulo')}» faltan las preguntas del grupo "
                       + ", ".join(sorted(numbers - set(own), key=int)))
        counts = {sum(len(b.get("items", [])) for b in blocks) for blocks in own.values()}
        if len(counts) > 1:
            out.append(f"en la parte «{part.get('titulo')}» los grupos tienen distinta cantidad de preguntas "
                       f"({', '.join(str(c) for c in sorted(counts))}): todos la misma cantidad")
    if shape == "sin_caso" and "{campo}" in json.dumps(spec.get("partes", []), ensure_ascii=False):
        out.append("el proyecto no tiene caso y un texto todavía dice «{campo}»: escríbalo sin caso")
    return out


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8") as fh:
        spec = json.load(fh)
    import identity
    spec = identity.applied(spec, sys.argv[2])
    for key in ("colegio", "docente"):
        if not spec.get(key):
            # way-out: key
            sys.exit(f"Falta «{key}» en la especificación: se pregunta al iniciar el trabajo.")
    if spec.get("minutos_exposicion", 10) not in (5, 10):
        # way-out: presenttime
        sys.exit(f"Tiempo de exposición de «{spec['minutos_exposicion']}» minutos: en un proyecto es 5 o 10, el que "
                 "eligió el docente («minutos_exposicion»).")
    bad = group_problems(spec)
    if bad:
        # way-out: pgroups, pshape, narrow, stated
        sys.exit("El proyecto no cumple las reglas de los grupos:\n" + "\n".join(f"- {b}" for b in bad))
    out_dir = Path(sys.argv[2])
    out_dir.mkdir(exist_ok=True)
    for group in spec["grupos"]:
        topic = shown_topic(spec, group)   # none in a project without a case
        out = out_dir / (f"Proyecto Grupo {group['numero']} - {topic}.docx" if topic
                         else f"Proyecto Grupo {group['numero']}.docx")
        build(spec, group, out)
        print(out)
