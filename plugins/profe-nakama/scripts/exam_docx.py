"""Build an exam DOCX from a JSON spec (skills/zoro/references/exam.md).

Usage: pn exam_docx.py spec.json out.docx
Clean header (no institutional block), parts titled «I Parte. <Instrumento> (N pts)», a distribution page
(instrument -> learning outcomes and points) and the solved answer sheet at the end.
Part types: seleccion, correspondencia, identificacion, respuesta_corta, respuesta_restringida, ejercicios, caso,
ejecucion. «respuesta_corta» and «respuesta_restringida» are direct questions with answer lines, never a case. The short
answer has no rubric (creator, note 77: «nunca un caso para respuesta breve, ni rubricas ni nada, no corresponde en esa
sección»); the restricted answer prints its rubric («criterios») with the item, as the MEP defines it (creator, 2026-11-21).
Spec «modalidad»: «escrito» (default) or «ejecucion» (performance exam: tasks done in a tool, delivered as files;
skills/zoro/references/exam.md). The general instructions are always the program's (creator, 2026-12-01: «la IA NO PODRÁ ESCRIBIR
indicaciones»): a spec's «instrucciones_generales» is never read; the two «El examen consta de…» lines are always added.
"""
import json
import math
import re
import sys
import unicodedata
from pathlib import Path, PureWindowsPath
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
                           keep_table, new_page, page_break, para, set_font, shade)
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


PART_TYPES = ("seleccion", "correspondencia", "identificacion", "respuesta_corta", "respuesta_restringida", "ejercicios",
              "caso", "ejecucion")
WRITTEN_ANSWER = ("respuesta_corta", "respuesta_restringida")


def answer_count(item):
    """How many answers a short or restricted question expects: one per entry of its answer list (an entry given as
    [answer, alternative, …] is one answer with its other valid wordings), or one for a single answer."""
    answer = item.get("respuesta")
    return len(answer) if isinstance(answer, list) else 1


def plain(text):
    """Lower case without accents, for checks that read the idea in any spelling."""
    return "".join(c for c in unicodedata.normalize("NFD", str(text).lower()) if not unicodedata.combining(c))


COUNT_WORDS = {1: "una", 2: "dos", 3: "tres", 4: "cuatro", 5: "cinco", 6: "seis", 7: "siete", 8: "ocho", 9: "nueve",
               10: "diez"}
WORD_COUNTS = {"dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7, "ocho": 8, "nueve": 9, "diez": 10}
# The fields each part and question may carry (creator, 2026-11-19: «nunca un caso para respuesta breve, ni rubricas ni
# nada, no corresponde en esa sección»): anything else, a case or a rubric by whatever name, is refused.
PART_FIELDS = {"tipo", "instrumento", "ra", "instruccion", "items"}
MAX_LINES = 5   # answer lines never pass 5 (creator, nota 73)
ITEM_FIELDS = {"respuesta_corta": {"pregunta", "respuesta", "ra", "lineas", "completar", "mide", "diapositivas", "temas"},
               "respuesta_restringida": {"pregunta", "respuesta", "ra", "lineas", "puntos", "criterios", "mide",
                                         "diapositivas", "temas"}}
# One direct sentence, short enough to read at once: a longer statement is a situation or a case in disguise.
MAX_WORDS = {"respuesta_corta": 30, "respuesta_restringida": 45}
MARK_LOW, MARK_HIGH = 0.03, 0.97   # a marker this far from the edge stays inside the picture
LETTER_LINE = 60   # underscores of the answer line of each letter of a figure
MAX_POINTS = 5   # every block-2 item of exam.md stays within 1 to 5 points (short answer 1–5, a case 2–5)
# «en caso de» / «en todo caso» are not a case.
CASE_WORDS = re.compile(r"(?<![a-z])(?<!en )(?<!todo )(casos?|rubricas?|escalas? de desempeno)(?![a-z])")
# A completion statement never ends in an article, «ser»/«estar» or an ambiguous preposition (exam.md, MEP 11.4).
BAD_ENDINGS = {"el", "la", "los", "las", "un", "una", "unos", "unas", "lo", "al", "del", "es", "son", "era", "eran", "fue",
               "fueron", "sera", "seran", "ser", "esta", "estan", "estaba", "estaban", "estar", "a", "de", "en", "por",
               "para", "con", "sin", "sobre", "entre", "hacia", "desde", "hasta", "segun", "ante", "bajo", "tras", "y",
               "o", "que"}
SHORT_VERBS = re.compile(r"(?<![a-z])(cite|citen|mencione|mencionen|enumere|enumeren|nombre|nombren|liste|listen|indique|"
                         r"indiquen|identifique|identifiquen|escriba|escriban|defina|definan)(?![a-z])")
HIGH_VERBS = re.compile(r"(?<![a-z])(explique|expliquen|justifique|justifiquen|argumente|argumenten|compare|comparen|"
                        r"contraste|contrasten|analice|analicen|fundamente|fundamenten)(?![a-z])")
OPINION = re.compile(r"que piensan? (?:usted|ustedes)|(?:segun|en) su opinion|que opinan?|cual es su opinion|que le parece")


NOT_NOUNS = {"de", "del", "la", "el", "los", "las", "en", "y", "o", "a", "por", "para", "con", "que", "mas", "menos"}


def stated_count(text):
    """The number of answers a statement asks for: the number right before a plural noun («cite dos clases», «Explique
    3 razones»), not any number of the sentence («la capa 7», «la versión 4 del protocolo»); None when it names none."""
    t = plain(text)
    for m in re.finditer(r"(?<![\w,.])(10|[2-9]|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez)\)?\s+([a-z]+)", t):
        noun = m.group(2)
        if noun not in NOT_NOUNS and noun.endswith("s"):
            return int(m.group(1)) if m.group(1).isdigit() else WORD_COUNTS[m.group(1)]
    return None


def states_count(text, n):
    """True when the statement says how many answers it expects, in digits or in words."""
    return stated_count(text) == n


ABBREVIATIONS = re.compile(r"\b(p\. ?ej|etc|sr|sra|srta|dr|dra|lic|ing|prof|n\.?º|aprox|pág|cap)\.", re.I)


def sentences(text):
    """How many sentences a statement has: a sentence ends in «.», «?», «!» or «;» followed by more text, with or
    without a space («Vende almuerzos.Anota…»); «p. ej.», «etc.», «Sr.» and decimals («255.255») are not ends."""
    t = ABBREVIATIONS.sub(lambda m: m.group(0).replace(".", "§"), str(text).strip())
    t = re.sub(r"(?<=\d)\.(?=\d)", "§", t)
    return len([x for x in re.split(r"(?<=[.?!…;])\s*(?=\S)", t) if x.strip()])


MAX_LEAD = 7   # words before the question or the instruction verb: more is a situation told first


def situation_before(text):
    """The words a statement says before what it asks, when they tell a situation: a lead of more than MAX_LEAD words
    before the inner «¿» or the instruction verb («Una soda anota sus ventas en un cuaderno, pierde dinero, ¿qué…?»).
    A short lead-in («En la versión 4 del protocolo IP, cite…») and a sentence to complete are direct questions."""
    t = str(text).strip()
    ask = t.find("¿")
    if ask <= 0:
        verb = re.search(SHORT_VERBS.pattern + "|" + HIGH_VERBS.pattern, plain(t))
        ask = verb.start() if verb and ask < 0 else 0
    lead = t[:ask].strip(" ,;:")
    return lead if len(lead.split()) > MAX_LEAD and not studied_reference(lead) else ""


# A lead-in that only points at what was studied («De acuerdo con lo estudiado en la unidad sobre…», «Según lo visto
# en clase…») tells no situation (independent recheck at 6500069).
STUDIED = re.compile(r"(de acuerdo con|de acuerdo a|segun|con base en|basandose en|tomando en cuenta|a partir de|"
                     r"considerando|en relacion con|respecto a|respecto de)\s+(lo\s+)?(estudiado|visto|aprendido|"
                     r"revisado|trabajado|analizado|el tema|la unidad|la clase|la leccion|la antologia|"
                     r"la presentacion|el material|el contenido)(?![a-z])")


def studied_reference(lead):
    """True when a lead-in only refers to what was studied: it starts by pointing at it and is one clause (no comma),
    with no number and no name of a person or place (a capitalized word that is not an acronym), so it tells no
    situation, no characters and no data."""
    if not STUDIED.match(plain(lead)) or re.search(r"[,;:.\d]", lead):
        return False
    return not any(w[:1].isupper() and not w.isupper() for w in lead.split()[1:])


def points_value(value):
    """An integer number of points (never a boolean or a fraction), or None."""
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def written_answer_problems(spec):
    """[(where, problem, way-out id)] of the short and restricted answer parts (exam.md «Respuesta corta» and
    «Respuesta restringida»)."""
    out = []
    for n, part in enumerate(spec["partes"]):
        t = part.get("tipo")
        if t not in WRITTEN_ANSWER:
            continue
        name = f"{ROMAN[n]} Parte ({part.get('instrumento', t)})"
        extra = sorted(k for k in part if k not in PART_FIELDS)
        if extra:
            out.append((name, "trae " + ", ".join(f"«{k}»" for k in extra) + ": quítelo; la parte solo lleva «tipo», "
                              "«instrumento», «ra», «instruccion» e «items», sin caso, situación ni rúbrica", "shortcase"))
        items = part.get("items")
        if not isinstance(items, list) or not items:
            out.append((name, "no tiene preguntas: «items» es una lista de preguntas", "shortfields"))
            items = []
        m = CASE_WORDS.search(plain(part.get("instruccion", "")))
        if m:
            out.append((name, f"la instrucción dice «{m.group(0)}»: esta parte son preguntas directas, sin caso ni "
                              "rúbrica", "shortcase"))
        for k, it in enumerate(items, 1):
            where = f"{name}, pregunta {k}"
            if not isinstance(it, dict):
                out.append((where, "cada pregunta va como {\"pregunta\": …, \"respuesta\": …}, no como texto suelto",
                            "shortfields"))
                continue
            extra = sorted(f for f in it if f not in ITEM_FIELDS[t])
            if extra:
                out.append((where, "trae " + ", ".join(f"«{f}»" for f in extra) + ": quítelo; la pregunta solo lleva "
                                   + ", ".join(f"«{f}»" for f in sorted(ITEM_FIELDS[t])) + ", sin caso, situación ni "
                                   "rúbrica", "shortcase"))
            q = it.get("pregunta")
            if not isinstance(q, str) or not q.strip():
                out.append((where, "no tiene «pregunta»", "shortfields"))
                continue
            answer = it.get("respuesta")
            if answer in (None, "", []) or (isinstance(answer, list) and not all(answer)):
                out.append((where, "no tiene «respuesta»: escriba la respuesta esperada (una entrada por respuesta)",
                            "shortfields"))
                continue
            m = CASE_WORDS.search(plain(q))
            if m:
                out.append((where, f"dice «{m.group(0)}»: esta parte son preguntas directas, sin caso ni rúbrica",
                            "shortcase"))
            words = len(q.split())
            if sentences(q) > 1 or words > MAX_WORDS[t]:
                out.append((where, f"tiene {sentences(q)} oración(es) y {words} palabras: reescríbala como una sola "
                                   f"pregunta directa de {MAX_WORDS[t]} palabras o menos, sin contar una situación antes",
                            "shortlong"))
            elif situation_before(q):
                out.append((where, f"cuenta una situación antes de lo que pregunta («{situation_before(q)}»): una "
                                   "situación no va en esta parte, ni separada con comas; deje solo la pregunta directa",
                            "shortlong"))
            count = answer_count(it)
            if t == "respuesta_corta":
                if count > 5:
                    out.append((where, f"pide {count} respuestas: como máximo 5 (1 a 5 puntos, uno por respuesta)",
                                "shortpoints"))
                tail = plain(q.rstrip(" .…_:")).split()
                if it.get("completar") and tail and tail[-1] in BAD_ENDINGS:
                    out.append((where, f"la frase para completar termina en «{q.rstrip(' .…_:').split()[-1]}»: "
                                       "termínela en la idea que precede al espacio", "shortend"))
                if it.get("completar") and (count > 1 or q.rstrip().endswith("?")):
                    out.append((where, "una frase para completar es una oración sin terminar con un solo espacio al "
                                       "final: una sola respuesta; para varias respuestas, haga una pregunta",
                                "shortend"))
            else:
                pts = points_value(it.get("puntos"))
                if pts is None or not count <= pts <= MAX_POINTS:
                    out.append((where, f"vale {it.get('puntos')!r} pts y pide {count} respuestas: «puntos» es un número "
                                       f"entero de {count} a {MAX_POINTS} (al menos 1 por respuesta)", "shortpoints"))
                p = plain(q)
                if SHORT_VERBS.search(p) and HIGH_VERBS.search(p):
                    out.append((where, f"junta «{SHORT_VERBS.search(p).group(0)}» con «{HIGH_VERBS.search(p).group(0)}»: "
                                       "la respuesta restringida pide solo explicar, justificar, comparar…", "restrverbs"))
                if OPINION.search(p):
                    out.append((where, f"pide una opinión («{OPINION.search(p).group(0)}»): pida explicar o justificar "
                                       "con lo estudiado", "restrverbs"))
                crit = it.get("criterios")
                if not isinstance(crit, list) or not crit or not all(
                        isinstance(c, list) and len(c) == 2 and str(c[0]).strip() and (points_value(c[1]) or 0) > 0
                        for c in crit):
                    out.append((where, "sus criterios de calificación van como «criterios»: [[criterio, puntos]…], "
                                       "cada uno con su texto y un número entero de puntos mayor que 0; se imprimen con la "
                                       "pregunta como su rúbrica", "restrcriteria"))
                elif pts is not None and sum(c[1] for c in crit) != pts:
                    out.append((where, f"sus criterios suman {sum(c[1] for c in crit)} pts y la pregunta vale {pts}",
                                "restrcriteria"))
            said = stated_count(q)
            if count > 1 and said is None:
                out.append((where, f"espera {count} respuestas y el enunciado no dice cuántas: escriba el número "
                                   f"(«{COUNT_WORDS.get(count, count)}»)", "shortcount"))
            elif said is not None and said != count and count > 1:
                out.append((where, f"el enunciado pide {COUNT_WORDS.get(said, said)} y «respuesta» trae {count}: "
                                   "iguale el número del enunciado y el de las respuestas", "shortcount"))
    return out


def material_files(spec):
    """The job's approved files (the Antología, the deck, the practices): inside a job, those the program found in this
    computer's material folder (`job_spec`); outside a job, those the spec lists in «material_aprobado»."""
    from pathlib import Path
    if "_aprobados" in spec:
        return list(spec["_aprobados"])
    return [Path(p) for p in spec.get("material_aprobado") or [] if isinstance(p, str)]


def job_spec(spec, out):
    """The spec with the approved documents of its job, in memory only (never written back to the spec): the program
    lists them from the material folder, plus every entry of an old spec's «material_aprobado» that exists as written on
    this computer, so an old spec on the computer that wrote it behaves as today. The job comes from `out` or, for a
    delivery into the material folder, from the working folder. Outside a job the spec decides (plan 5, unit C)."""
    import job_paths
    hidden = job_paths.hidden(out)
    if hidden is None:   # a delivery into the material folder of the job that holds the working folder
        here = job_paths.hidden()
        folder = job_paths.material(here) if here else None
        if folder is not None and folder.resolve() in [Path(out).resolve(), *Path(out).resolve().parents]:
            hidden = here
    if hidden is None:   # a scratch folder (tools/release_check.py) is outside a job: the spec decides
        return spec
    written = [Path(p) for p in spec.get("material_aprobado") or [] if isinstance(p, str) and Path(p).is_file()]
    found = job_paths.approved(hidden)
    if found is None and not written:
        # invariant: a correct call on a complete job never reaches this (luffy runs `find` first)
        sys.exit("No se encuentra la carpeta del material de este trabajo en esta computadora: abra profe-nakama en la "
                 "carpeta del material.")
    files = list(found.files) if found else []
    ambiguous = dict(found.ambiguous) if found else {}
    # a deck or an Antología the spec names where it was written fills its slot, as today; the program's list fills only
    # the slots the spec does not name
    if any(p.suffix.lower() == ".pptx" for p in written):
        files = [f for f in files if f.suffix.lower() != ".pptx"]
        ambiguous.pop("presentaciones", None)
    if any(p.suffix.lower() == ".docx" and _docx_kind(p) == "antologia" for p in written):
        files = [f for f in files if not (f.suffix.lower() == ".docx" and _docx_kind(f) == "antologia")]
        ambiguous.pop("antología", None)
    for path in written:
        if not any(path.resolve() == f.resolve() for f in files):
            files.append(path)
    spec = dict(spec)
    spec["_aprobados"], spec["_ambiguos"] = files, ambiguous
    spec["_unica"] = [f for f in (found.lone if found else []) if any(f.resolve() == g.resolve() for g in files)]
    return spec


def display_name(ref):
    """The file name a spec's reference ends with, as written (either separator)."""
    from pathlib import PureWindowsPath
    return PureWindowsPath(str(ref)).name


def approved_path(spec, ref):
    """The file a spec's reference means: as written outside a job; inside a job, the approved file at that path or,
    failing that, the one approved file with that name (`..` never escapes: a name is only matched against the list).
    None when it is none of them."""
    if "_aprobados" not in spec:
        return Path(str(ref))
    import job_paths
    files = spec["_aprobados"]
    try:
        given = Path(str(ref)).resolve()
        for f in files:
            if f.resolve() == given:
                return f
    except (OSError, ValueError):
        pass
    return job_paths.by_name(ref, files)


def ambiguity(top, candidates):
    """Why the stamp cannot choose among the documents of one folder of the material, and which one to keep."""
    names = ", ".join(f"«{c.name}»" for c in candidates)
    if top == "presentaciones":
        return (f"presentaciones/ trae {len(candidates)} presentaciones ({names}) y no se sabe cuál es la de la clase: "
                "deje en presentaciones/ solo la presentación que se usó en clase y arme el examen de nuevo")
    return (f"antología/ trae {len(candidates)} documentos ({names}) y no se sabe cuál es la Antología aprobada: deje en "
            "antología/ solo las Antologías de este material y arme el examen de nuevo")


def not_approved(spec, ref):
    """Why a reference is no approved document of the job (message in Spanish): the folder is ambiguous, or the file is
    not one of the approved ones."""
    import job_paths
    wanted = job_paths.name_of(ref)
    for top, candidates in spec.get("_ambiguos", {}).items():
        if any(job_paths.name_of(c.name) == wanted for c in candidates):
            return ambiguity(top, candidates)
    return (f"«{display_name(ref)}» no es un documento aprobado de este material (la Antología, la presentación o una "
            "práctica entregadas)")


def _docx_kind(path):
    """«antologia», «practica» or None for a Word file, from its title and its headings."""
    try:
        doc = Document(str(path))
    except Exception:   # not a Word file: it is reported as unreadable by the caller
        return None
    title = plain(doc.core_properties.title or "")
    if title.startswith("practica"):
        return "practica"
    if title.startswith(("resumen", "cuestionario", "examen", "proyecto", "plan")):
        return None
    if any(p.style is not None and p.style.name.lower().startswith("heading") for p in doc.paragraphs):
        return "antologia"
    return None


class SourceError(ValueError):
    """An identification picture the program cannot take from the approved material (message in Spanish)."""


def _deck_pictures(slide):
    """The pictures of a slide in reading order (the order of the shapes, groups opened)."""
    out = []

    def walk(shapes):
        for sh in shapes:
            if sh.shape_type == 6:      # a group
                walk(sh.shapes)
            elif sh.shape_type == 13:   # a picture
                out.append(sh)
    walk(slide.shapes)
    return out


def source_kind(part):
    """«figura» (a figure made with shapes in a slide), «imagen» (a deck picture) or «punto» (a practice's figure), from
    what the part's «fuente» names; None when it names none of them."""
    src = part.get("fuente") if isinstance(part.get("fuente"), dict) else {}
    return next((k for k in ("figura", "imagen", "punto") if k in src), None)


def practice_figure(path, item):
    """(picture bytes, answers) of the figure to label of a practice's point `item`, read from the practice as it is:
    the picture exactly as the students had it, with its numbers, and the names of its answer key (creator,
    2026-11-24: «lo que ya existe se sabe que existe y se usa tal cual, nada de copias ni trucos raros que se
    borran»). Raises SourceError."""
    import word_figures_practice
    from docx.table import Table
    doc = Document(str(path))
    found = {}
    for pr in doc.element.body.iter(qn("wp:docPr")):
        fields = (pr.get("name") or "").split("|")
        if pr.get("title") == word_figures_practice.FIGURE_MARK and len(fields) >= 2:
            found.setdefault(fields[1].rstrip("."), []).append(pr)
    marks = found.get(str(item).strip().rstrip("."))
    if not marks:
        listed = ", ".join(sorted(found)) or "ninguno"
        # way-out: exseen
        raise SourceError(f"el punto {item} de «{Path(path).name}» no tiene una figura para rotular (puntos con figura "
                          f"para rotular: {listed}); use uno de esos o la presentación")

    def blob(pr):
        blip = pr.getparent().find(".//" + qn("a:blip"))
        rid = blip.get(qn("r:embed")) if blip is not None else None
        return doc.part.related_parts[rid].blob if rid in doc.part.related_parts else None
    picture = blob(marks[0])
    answers = []
    if len(marks) > 1:   # the answer key: the same figure, then its table with the names
        node = next(a for a in marks[-1].iterancestors() if a.getparent() is doc.element.body)
        table = next((t for t in node.itersiblings() if t.tag == qn("w:tbl")), None)
        if table is not None:
            answers = [row.cells[-1].text.strip() for row in Table(table, doc._body).rows[1:]]
    if picture is None or not answers or not all(answers):
        # way-out: exseen
        raise SourceError(f"la figura del punto {item} de «{Path(path).name}» ya no está completa (su imagen o sus "
                          "respuestas en «Respuestas correctas»): elija otra figura o quite la parte y pase sus puntos "
                          "a otra")
    return picture, answers


def page_area():
    """(width, height) in inches of the exam page's text area."""
    sec = base_document().sections[0]
    return ((sec.page_width - sec.left_margin - sec.right_margin) / 914400,
            (sec.page_height - sec.top_margin - sec.bottom_margin) / 914400)


def figure_room(answers):
    """Inches of the page the figure shares with the part heading, its instructions and its answer table or lines."""
    return (4 * 0.21 + 2 * TABLE_AIR / 72) + 0.3 + 0.35 * answers + 0.3


ORDINALS = {"primer": 1, "primera": 1, "primero": 1, "segunda": 2, "segundo": 2, "tercer": 3, "tercera": 3, "tercero": 3,
            "cuarta": 4, "cuarto": 4, "quinta": 5, "quinto": 5, "sexta": 6, "sexto": 6, "septima": 7, "septimo": 7,
            "setima": 7, "setimo": 7, "octava": 8, "octavo": 8, "novena": 9, "noveno": 9, "decima": 10, "decimo": 10}
NUMBER = r"(\d+|uno|" + "|".join(WORD_COUNTS) + ")"
SLIDE = r"(?:diapositivas?|laminas?|slides?|filminas?)"
PICTURE = r"(?:imagen|imagenes|fotos?|fotografias?|figuras?|dibujos?|graficos?|diagramas?|esquemas?)"


def named_numbers(text, noun):
    """The numbers the teacher's words give to `noun` (a regex): «diapositiva 5», «diapositiva n.º 5», «diapositiva
    cinco», «la quinta diapositiva»."""
    t = plain(text)
    out = set()
    for m in re.finditer(noun + r"\s*(?:n\.?\s*[o°º]\.?\s*|numero\s*|#\s*)?" + NUMBER + r"(?![a-z\d])", t):
        out.add(int(m.group(1)) if m.group(1).isdigit() else 1 if m.group(1) == "uno" else WORD_COUNTS[m.group(1)])
    for m in re.finditer(r"(?<![a-z])(" + "|".join(ORDINALS) + r")\s+" + noun, t):
        out.add(ORDINALS[m.group(1)])
    return out


def request_problem(request, n, k=None):
    """The problem of the teacher's explicit request for a picture or figure (`pedido_docente`), or "": their own words,
    naming slide `n` (and, when they give a picture its number, picture `k`). Creator, 2026-11-26: «las imágenes que el
    docente sube solo se toman en cuenta para práctica o examen si lo pide explícitamente»."""
    if not isinstance(request, str) or not request.strip():
        return ("«pedido_docente» va con las palabras del docente que piden esta imagen, tal cual las dijo; si el "
                "docente no la pidió, quítelo y elija una imagen marcada como contenido")
    slides = named_numbers(request, SLIDE)
    if not slides:
        return (f"«pedido_docente» («{request.strip()}») no dice de qué diapositiva es la imagen: pregunte al docente "
                "qué diapositiva e imagen quiere evaluar y escriba su respuesta tal cual")
    if n not in slides:
        asked = ", ".join(str(x) for x in sorted(slides))
        return (f"«pedido_docente» pide la diapositiva {asked} y «fuente» usa la {n}: use la imagen que el docente "
                "pidió, o pregúntele cuál quiere y escriba su respuesta tal cual")
    pictures = named_numbers(request, PICTURE)
    if k is not None and pictures and k not in pictures:
        asked = ", ".join(str(x) for x in sorted(pictures))
        return (f"«pedido_docente» pide la imagen {asked} y «fuente» usa la imagen {k} de la diapositiva {n}: use la "
                "imagen que el docente pidió, o pregúntele cuál quiere y escriba su respuesta tal cual")
    return ""


def opens(blob):
    """True when the program can open a picture to put it in the exam (PNG, JPG, GIF, BMP, TIFF…; not EMF or WMF)."""
    import io
    from PIL import Image
    try:
        with Image.open(io.BytesIO(blob)) as im:
            im.load()
        return True
    except Exception:   # any picture PIL cannot read is one the exam cannot print
        return False


def resolve_source(spec, part):
    """Take the part's picture from where its «fuente» says, as it is there today: a deck picture nami marked as content,
    a practice's figure to label (with its numbers and answers), or a figure made with shapes in a slide, redrawn by
    figure_render. An exam never brings a picture of its own (creator, 2026-11-24: «no se la debe sacar de los
    huevos»). Sets part["_picture"] (and for a figure, part["_key"], part["_width"], part["_letters"]); for a practice
    and a figure, part["_answers"]. Returns [(problem, way-out id)]."""
    import tempfile
    src = part.get("fuente")
    if not isinstance(src, dict) or not isinstance(src.get("archivo"), str) or not src["archivo"].strip():
        # way-out: exseen
        return [("no dice de dónde sale su imagen: «fuente» es {\"archivo\": la presentación aprobada, \"diapositiva\": "
                 "N, \"imagen\": N} o {\"archivo\": la presentación, \"diapositiva\": N, \"figura\": true} o "
                 "{\"archivo\": la práctica aprobada, \"punto\": \"N.N.\"}", "exseen")]
    if "_aprobados" in spec:
        path = approved_path(spec, src["archivo"])
        if path is None:
            # way-out: exseen
            return [(not_approved(spec, src["archivo"]), "exseen")]
    else:
        path = Path(src["archivo"])
    approved = {Path(f).resolve() for f in material_files(spec)}
    if path.resolve() not in approved:
        # way-out: exseen
        return [(f"«{path.name}» no está en «material_aprobado»: la imagen sale solo de la presentación o de una "
                 "práctica aprobadas de este trabajo; agregue ese archivo a «material_aprobado» o use uno que ya esté",
                 "exseen")]
    if not path.is_file():
        # way-out: exseen
        return [(f"no se encuentra «{path}»" + ("" if "_aprobados" in spec else ": dé la ruta del archivo aprobado"),
                 "exseen")]
    out = Path(tempfile.mkdtemp())
    kind = source_kind(part)
    if path.suffix.lower() == ".pptx" and kind == "figura":
        return figure_source(part, path, src, out)
    if path.suffix.lower() == ".pptx":
        from pptx import Presentation
        import pptx_engine
        slides = Presentation(str(path)).slides
        n, k = src.get("diapositiva"), src.get("imagen")
        if not all(isinstance(v, int) and not isinstance(v, bool) for v in (n, k)):
            # way-out: exseen
            return [("«fuente» de una presentación lleva «diapositiva» y, o bien «imagen» (dos números enteros; la "
                     "imagen se cuenta en el orden de la diapositiva, desde 1), o bien «figura» (una figura hecha con "
                     "formas)", "exseen")]
        if not 1 <= n <= len(slides):
            # way-out: exseen
            return [(f"la presentación tiene {len(slides)} diapositivas y no hay diapositiva {n}", "exseen")]
        pictures = _deck_pictures(slides[n - 1])
        if not 1 <= k <= len(pictures):
            # way-out: exseen
            return [(f"la diapositiva {n} tiene {len(pictures)} imagen(es) y no hay imagen {k}", "exseen")]
        pic = pictures[k - 1]
        request = src.get("pedido_docente")
        if request is not None and request_problem(request, n, k):
            # way-out: exrequest
            return [(request_problem(request, n, k), "exrequest")]
        if pic._element.nvPicPr.cNvPr.get("title") != pptx_engine.CONTENT_MARK and request is None:
            # Never by default: a picture nami did not mark (decorative, or one the teacher put in) is used only when
            # the teacher asks for it (creator, 2026-11-26).
            # way-out: exseen
            return [(f"la imagen {k} de la diapositiva {n} es decorativa o la puso el docente: no está marcada como "
                     "contenido y el examen no la usa salvo que el docente la pida; elija una imagen marcada como "
                     "contenido, tome la figura de una práctica, o quite la parte y pase sus puntos a otra. Solo si el "
                     "docente pidió esta imagen, y después de mirarla y comprobar que enseña el tema, escriba sus "
                     "palabras tal cual en «pedido_docente» de «fuente»", "exseen")]
        if not opens(pic.image.blob):
            # way-out: expicture
            return [(f"la imagen {k} de la diapositiva {n} está en un formato que el programa no puede abrir para "
                     "ponerla en el examen (por ejemplo, un dibujo vectorial EMF o WMF): si el docente la pidió, "
                     "dígale cuál es y por qué no se puede usar, y pregúntele si elige otra; si no, elija otra imagen "
                     "marcada como contenido, tome la figura de una práctica, o quite la parte y pase sus puntos a "
                     "otra", "expicture")]
        part["_picture"] = str(out / "imagen_fuente")
        Path(part["_picture"]).write_bytes(pic.image.blob)
        return [(why, "exmarks") for why in marker_problems(part)]
    if path.suffix.lower() == ".docx" and _docx_kind(path) == "practica":
        item = src.get("punto")
        if not isinstance(item, str) or not item.strip():
            # way-out: exseen
            return [("«fuente» de una práctica lleva «punto»: el número del punto con la figura para rotular", "exseen")]
        try:
            picture, answers = practice_figure(path, item)
        except SourceError as exc:
            return [(str(exc), "exseen")]
        given = [k for k in ("marcas", "respuestas") if k in part]
        if given:
            # way-out: exmarks
            return [("la figura de la práctica ya trae sus números y sus respuestas: quite "
                     + " y ".join(f"«{k}»" for k in given) + " de la parte", "exmarks")]
        part["_picture"] = str(out / "figura_practica")
        Path(part["_picture"]).write_bytes(picture)
        part["_answers"] = answers
        return []
    # way-out: exseen
    return [(f"«{path.name}» no es la presentación ni una práctica: la imagen sale solo de una de ellas", "exseen")]


def figure_source(part, path, src, out):
    """A figure made with shapes in a slide (creator, 2026-11-24: «puede ser una figura también, creada con formas, o un
    modelo entidad relacion, o UML… Eso puede ser que lo cree el plugin pero tambien puede haber sido creado por el
    usuario»), redrawn black on white; its parts are named by letters (A, B, C…): a box emptied with its letter inside,
    or an arrow with a letter pointing at a part, which is printed empty too, since its text would give the answer away (creator: «no en la figura, sino en lineas abajo o
    con letras que hagan mención a cada caja, o con flechas que apunten a algo»)."""
    import figure_render
    n, group = src.get("diapositiva"), src.get("figura")
    if not isinstance(n, int) or isinstance(n, bool) or not (group is True or (isinstance(group, int)
                                                                               and not isinstance(group, bool))):
        # way-out: exseen
        return [("«fuente» de una figura lleva «diapositiva» (un número entero) y «figura»: true (la figura de la "
                 "diapositiva) o el número del grupo de formas, desde 1", "exseen")]
    if src.get("pedido_docente") is not None and request_problem(src["pedido_docente"], n):
        # way-out: exrequest
        return [(request_problem(src["pedido_docente"], n), "exrequest")]
    if "imagen" in src:
        # way-out: exseen
        return [("«fuente» dice «imagen» y «figura» a la vez: deje «imagen» para una imagen de la diapositiva o "
                 "«figura» para una figura hecha con formas", "exseen")]
    try:
        fig = figure_render.figure(path, n, None if group is True else group)
    except figure_render.MissingFigure as exc:
        # way-out: exseen
        return [(str(exc), "exseen")]
    except figure_render.FigureError as exc:
        # way-out: exfigure
        return [(str(exc), "exfigure")]
    letters, bad = [], []
    given = [k for k in ("marcas", "respuestas") if k in part]
    if given:
        bad.append("una figura hecha con formas no lleva " + " ni ".join(f"«{k}»" for k in given)
                   + ": cada letra dice su parte y su respuesta en «letras»")
    entries = part.get("letras")
    if not isinstance(entries, list) or not entries:
        bad.append("le faltan las letras: «letras» [{\"elemento\": el texto de una caja de la figura, \"forma\": "
                   "\"caja\" (la caja queda vacía con su letra) o \"flecha\" (una flecha con su letra señala la caja, "
                   "que conserva su texto), \"respuesta\": lo que escribe el estudiante (en una caja, su texto si "
                   "no se da)}…]")
        entries = []
    answers, used = [], {}
    for k, entry in enumerate(entries):
        letter = chr(ord("A") + k)
        if not isinstance(entry, dict) or not isinstance(entry.get("elemento"), str) or not entry["elemento"].strip():
            bad.append(f"la letra {letter} no dice qué parte señala: «elemento» es el texto de una caja de la figura")
            continue
        form = entry.get("forma", "caja")
        if form not in ("caja", "flecha"):
            bad.append(f"la letra {letter} tiene «forma» «{form}»: es «caja» o «flecha»")
            continue
        try:
            index = fig.find(entry["elemento"], entry.get("vez"))
        except figure_render.FigureError as exc:
            bad.append(f"la letra {letter}: {exc}")
            continue
        if index in used:
            bad.append(f"las letras {used[index]} y {letter} señalan la misma caja («{entry['elemento']}»): cada "
                       "letra señala una parte distinta")
            continue
        used[index] = letter
        answer = entry.get("respuesta", fig.elements[index].text)
        if not answer or not (isinstance(answer, str) or (isinstance(answer, list) and all(
                isinstance(a, str) and a.strip() for a in answer))):
            bad.append(f"la letra {letter} no tiene respuesta: la parte que señala no tiene texto; escriba «respuesta» "
                       "con lo que el estudiante debe escribir")
            continue
        letters.append((letter, index, form))
        answers.append(answer.replace("\n", " ") if isinstance(answer, str) else answer)
    if bad:
        # way-out: exletters
        return [(why, "exletters") for why in bad]
    width, height = page_area()
    room = height - figure_room(len(letters))
    try:
        student = figure_render.render(fig, out / "figura.png", letters, max_width=width, max_height=room)
        key = figure_render.render(fig, out / "figura_respuestas.png", letters, key=True, max_width=width,
                                   max_height=room)
    except figure_render.LetterError as exc:
        # way-out: exletters
        return [(str(exc), "exletters")]
    except figure_render.FigureError as exc:
        # way-out: exfigure
        return [(str(exc), "exfigure")]
    if student["note"]:
        print(f"Aviso: {student['note']}.")
    part.update(_picture=student["path"], _key=key["path"], _width=student["width"], _key_width=key["width"],
                _letters=[x[0] for x in letters], _answers=answers)
    return []


STOPWORDS = {"de", "del", "la", "el", "los", "las", "y", "o", "en", "un", "una", "a", "por", "para", "con", "al", "se"}


def forms(text):
    """Every word of a text with its singular forms («redes» → «redes», «rede», «red»): plurals match either way."""
    out = set()
    for w in re.findall(r"[a-z0-9ñ]+", plain(text)):
        out.add(w)
        if w.endswith("s") and len(w) > 3:
            out.add(w[:-1])
        if w.endswith("es") and len(w) > 4:
            out.add(w[:-2])
    return out


def content_words(text):
    return [w for w in re.findall(r"[a-z0-9ñ]+", plain(text)) if w not in STOPWORDS]


def closest(words, section):
    """The section's words closest to the missing ones, to show how the Antología names the concept."""
    import difflib
    pool = sorted(set(re.findall(r"[a-z0-9ñ]{3,}", section)))
    return sorted({m for w in words for m in difflib.get_close_matches(w, pool, n=2, cutoff=0.6)})


def antologia_sections(spec):
    """{folded theme title without its number: folded text} of the approved Antología in «material_aprobado»."""
    for path in material_files(spec):
        if path.suffix.lower() == ".docx" and path.is_file() and _docx_kind(path) == "antologia":
            sections, current = {}, None
            for p in Document(str(path)).paragraphs:
                heading = p.style is not None and p.style.name.lower().startswith("heading")
                if heading and re.match(r"\s*\d+\.\s", p.text):
                    current = plain(re.sub(r"^\s*\d+\.\s*", "", p.text)).strip()
                    sections[current] = ""
                elif heading and (p.text.strip() == "Fuentes" or plain(p.text).startswith("resultado de aprendizaje")):
                    current = None
                elif current is not None:
                    sections[current] += " " + plain(p.text)
            return sections
    return None


# The parts whose questions carry «mide»: what each one checks, the task its answer proves (never the theme nor the
# tools it uses; creator, note 78: the exam is planned as a table of specifications, one line per question, all
# different).
PLANNED = ("seleccion", "respuesta_corta", "respuesta_restringida", "caso", "ejercicios")
MIN_NEEDLE = 5   # a one-word answer shorter than this is common vocabulary, never a leak by itself
MAX_SOURCES = 3   # a question rests on one to three slides; more is several questions in one


def same_root(a, b):
    """Two folded words of one family («interesen» and «interes», «socias» and «sociedad»): a common start of at least 4
    letters that is at least two thirds of the shorter word."""
    n = 0
    for x, y in zip(a, b):
        if x != y:
            break
        n += 1
    return n >= 4 and n * 3 >= 2 * min(len(a), len(b))


def roots(text):
    """The content words of a text of at least 4 letters, folded, numbers left out."""
    return [w for w in content_words(text) if len(w) >= 4 and not w.isdigit()]


def main_answers(item, kind):
    """The answers of a question that another question must never show: the correct option of a selección, the answers
    of a short or restricted question (never their alternative wordings). Long answers (caso, ejercicios) are left out."""
    if kind == "seleccion":
        try:
            return [item["opciones"][item["correcta"]]]
        except (KeyError, IndexError, TypeError):
            return []
    if kind in WRITTEN_ANSWER:
        answer = item.get("respuesta")
        entries = answer if isinstance(answer, list) else [answer]
        return [e[0] if isinstance(e, list) and e else e for e in entries if isinstance(e, (str, list)) and e]
    return []


def shows(text, answer):
    """Whether a text writes an answer: its words in order, whole, each also in its plural."""
    words = re.findall(r"[a-z0-9ñ]+", plain(answer))
    if not words or (len(words) == 1 and len(words[0]) < MIN_NEEDLE):
        return False
    pattern = r"\b" + r"\W+".join(re.escape(w) + r"(?:e?s)?" for w in words) + r"\b"
    return re.search(pattern, plain(text)) is not None


def slide_title(slide):
    """A slide's visible title, spaces tidied: nami's «Título» box, else the layout's title; empty when it has none (its
    body text is never taken for a title: the answer sheet then shows the number alone)."""
    import pptx_checks
    shape = pptx_checks._title(slide) or slide.shapes.title
    text = shape.text_frame.text if shape is not None and shape.has_text_frame else ""
    return " ".join(text.split())


def theme_key(title):
    """A theme title without its number, folded: «2. Formas jurídicas» and «Formas juridicas» are the same theme."""
    return plain(re.sub(r"^\s*\d+\.\s*", "", str(title))).strip()


def taught(spec):
    """What the students saw, as the questions name it (creator, 2026-12-09: «el único recurso valido es la
    presentación»; 2026-11-03: without one, «Vale la Antología»): {"kind": "deck", "decks": [(path, [(title, hidden,
    closing) per slide])]}, {"kind": "antologia", "themes": {theme key: title}}, or {"kind": None, "problem": why}."""
    from pptx import Presentation
    decks = [p for p in material_files(spec) if p.suffix.lower() == ".pptx"]
    job = "_aprobados" in spec
    if job and not decks and "presentaciones" in spec["_ambiguos"]:   # never «no deck» when the stamp cannot choose
        return {"kind": None, "problem": ambiguity("presentaciones", spec["_ambiguos"]["presentaciones"])}
    if decks:
        out = []
        for path in decks:
            if not path.is_file():
                return {"kind": None, "problem": f"no se encuentra la presentación «{path}»"
                                                 + ("" if job else ": dé la ruta de la presentación aprobada en "
                                                    "«material_aprobado»")}
            try:
                import pptx_checks
                slides = [(slide_title(sl), sl._element.get("show") in ("0", "false"), pptx_checks._is_thanks(sl))
                          for sl in Presentation(str(path)).slides]
            except Exception:   # a damaged or foreign file: refused with its way out, never a crash
                return {"kind": None, "problem": f"no se puede abrir la presentación «{path.name}»: guárdela de "
                                                 "nuevo desde PowerPoint" + ("" if job else ", o ponga en "
                                                 "«material_aprobado» la presentación aprobada del trabajo")}
            out.append((path, slides))
        return {"kind": "deck", "decks": out, "job": job}
    titles = {}
    for path in material_files(spec):
        if path.suffix.lower() == ".docx" and path.is_file() and _docx_kind(path) == "antologia":
            for p in Document(str(path)).paragraphs:
                if p.style is not None and p.style.name.lower().startswith("heading") and re.match(r"\s*\d+\.\s", p.text):
                    titles.setdefault(theme_key(p.text), re.sub(r"^\s*\d+\.\s*", "", p.text).strip())
            break
    if titles:
        return {"kind": "antologia", "themes": titles}
    if job:
        if "antología" in spec["_ambiguos"]:
            return {"kind": None, "problem": ambiguity("antología", spec["_ambiguos"]["antología"])}
        return {"kind": None, "problem": "el material no tiene todavía su presentación ni su Antología entregadas: cada "
                                         "pregunta dice de dónde sale lo que pregunta; entregue la presentación primero"}
    return {"kind": None, "problem": "«material_aprobado» no lista la presentación aprobada del trabajo (ni la "
                                     "Antología, si el trabajo no tiene presentación): cada pregunta dice de dónde "
                                     "sale lo que pregunta; agréguela"}


def deck_index(decks, path, job):
    """The index in `decks` [(path, slides)] of the deck a reference names: the same file; inside a job, also the deck
    with that name (an old full path of another computer)."""
    import job_paths
    index = next((k for k, (p, _) in enumerate(decks) if p.resolve() == path.resolve()), None)
    if index is None and job:
        found = job_paths.by_name(path, [p for p, _ in decks])
        index = next((k for k, (p, _) in enumerate(decks) if p == found), None) if found else None
    return index


def sources(unit, source, count=None, rows=False):
    """([(deck index, slide number) or theme key], [labels for the answer sheet], [problems]) of what one question
    (or one correspondence, `rows`) names as the place it was taught: «diapositivas» with a presentation, «temas»
    without one. `count`: how many it must name (one per option or per row); else one to three."""
    if source["kind"] is None:
        return [], [], []   # said once for the whole exam
    deck = source["kind"] == "deck"
    field, other = ("diapositivas", "temas") if deck else ("temas", "diapositivas")
    each = "una por fila, en el orden de las filas" if rows else (
        "una por opción, en el orden de las opciones: la de la respuesta correcta y la de cada opción incorrecta, "
        "porque las incorrectas también salen de lo que enseña la unidad" if count else
        f"de 1 a {MAX_SOURCES}")
    refs = unit.get(field)
    if not isinstance(refs, list) or not refs:
        if deck:
            why = ("no dice de qué diapositiva sale: «diapositivas» lista las diapositivas de la presentación aprobada "
                   f"donde se enseñó lo que pregunta ({each}), con el número que muestra PowerPoint")
        else:
            why = ("no dice de qué tema de la Antología sale: el trabajo no tiene presentación, así que «temas» lista "
                   f"los títulos de los temas de la Antología donde se enseña lo que pregunta ({each})")
        if unit.get(other) is not None:
            why += f"; «{other}» es para un trabajo " + ("sin presentación" if deck else "con presentación")
        return [], [], [why]
    if (count and len(refs) != count) or (not count and len(refs) > MAX_SOURCES):
        return [], [], [f"«{field}» trae {len(refs)}: van {each}"]
    found, labels, problems = [], [], []
    if not deck:
        for ref in refs:
            key = theme_key(ref) if isinstance(ref, str) else None
            if key not in source["themes"]:
                problems.append(f"«{ref}» no es un tema de la Antología: escriba el título tal como está ("
                                + ", ".join(source["themes"].values()) + ")")
            else:
                found.append(key)
                labels.append(f"tema «{source['themes'][key]}» de la Antología")
        return found, labels, problems
    decks = source["decks"]
    for ref in refs:
        if isinstance(ref, dict):
            path = Path(str(ref.get("archivo") or ""))
            index = deck_index(decks, path, source.get("job"))
            n = ref.get("diapositiva")
            if index is None:
                what = (f"«{display_name(path)}» no es la presentación aprobada de este material: use " if source.get("job")
                        else f"«{path.name}» no es una presentación de «material_aprobado»: use ")
                problems.append(what + ", ".join(f"«{p.name if source.get('job') else p}»" for p, _ in decks))
                continue
        elif len(decks) > 1:
            problems.append(("este material trae" if source.get("job") else "«material_aprobado» trae")
                            + f" {len(decks)} presentaciones: cada diapositiva dice de cuál es, "
                            "{\"archivo\": la presentación, \"diapositiva\": N}")
            continue
        else:
            index, n = 0, ref
        path, slides = decks[index]
        if not isinstance(n, int) or isinstance(n, bool):
            problems.append(f"«{n}» no es un número de diapositiva: escriba el número que muestra PowerPoint")
        elif not slides:
            problems.append(f"la presentación «{path.name}» no tiene diapositivas: "
                            + ("entregue la presentación aprobada con sus diapositivas" if source.get("job") else
                               "ponga en «material_aprobado» la presentación aprobada del trabajo"))
        elif not 1 <= n <= len(slides):
            problems.append(f"la diapositiva {n} no existe: la presentación «{path.name}» tiene {len(slides)} "
                            "diapositivas")
        elif slides[n - 1][1]:
            problems.append(f"la diapositiva {n} está oculta: no se mostró en clase; nombre una que se vea")
        else:
            found.append((index, n))
            title = slides[n - 1][0]
            labels.append(f"diapositiva {n}" + (f" de «{path.name}»" if len(decks) > 1 else "")
                          + (f", «{title}»" if title else ""))
    return found, labels, list(dict.fromkeys(problems))   # one refusal per question, never one per option


def picture_source(part, source):
    """«Sale de: …» of an identification: the slide its picture or figure was taken from, or the practice's point."""
    src = part.get("fuente") if isinstance(part.get("fuente"), dict) else {}
    path = Path(str(src.get("archivo") or ""))
    label = PureWindowsPath(str(src.get("archivo") or ""))   # its name, of either separator, whatever path the spec wrote
    if "punto" in src:
        point = str(src["punto"]).strip()
        return f"Sale de: «{label.stem}», punto {point}" + ("" if point.endswith(".") else ".")
    n = src.get("diapositiva")
    decks = source.get("decks") or []
    index = deck_index(decks, path, source.get("job")) if decks else None
    slides = decks[index][1] if index is not None else []
    title = slides[n - 1][0] if isinstance(n, int) and 1 <= n <= len(slides) else ""
    return (f"Sale de: diapositiva {n}" + (f" de «{label.name}»" if len(decks) > 1 else "")
            + (f", «{title}»" if title else "") + ".")


def source_units(spec):
    """[(where, unit, count, rows, (part index, item index or None))] of everything that names where it was taught: each
    question of the planned parts (in selección, one per option) and, with a presentation, each correspondence (one per
    row)."""
    out = []
    for n, part in enumerate(spec.get("partes", [])):
        kind = part.get("tipo")
        name = f"{ROMAN[n]} Parte ({part.get('instrumento', kind)})"
        if kind == "correspondencia":
            rows = part.get("filas") if isinstance(part.get("filas"), list) else []
            out.append((name, part, len(rows), True, (n, None)))
        if kind not in PLANNED:
            continue
        for k, item in enumerate(part.get("items") or [], 1):
            if isinstance(item, dict):
                count = len(item.get("opciones") or []) if kind == "seleccion" else None
                out.append((f"{name}, pregunta {k}", item, count, False, (n, k - 1)))
    return out


def source_labels(spec):
    """{(part index, item index or None): [labels]} for the answer sheet: where each answer was taught, so the teacher
    checks each question at a glance and can answer an appeal (creator, 2026-12-09, L24)."""
    source = taught(spec)
    out = {}
    for _, unit, count, rows, key in source_units(spec):
        if rows and source["kind"] != "deck":
            out[key] = [f"tema «{unit.get('tema')}» de la Antología"] if unit.get("tema") else []
            continue
        out[key] = sources(unit, source, count, rows)[1]
    return out


def question_problems(spec):
    """[(where, problem, way-out id)] across the exam's questions (creator, notes 78 and 80), checked at once with what
    the spec already carries, never by re-reading the exam: every question says in «mide» what it checks (the task its
    answer proves, never the theme nor the tools it uses) and no two lines are the same; no question writes another's answer in its statement or options; a selección statement carries no word of its
    answer's family unless a wrong option carries it too; every question names where it was taught (the slides of the
    presentation, or the Antología theme when the job has none: creator, 2026-12-09, L15-L24), never by comparing its
    words with the slides."""
    import text_forms
    out, questions = [], []   # questions: (where, kind, item, text it shows)
    for n, part in enumerate(spec.get("partes", [])):
        kind = part.get("tipo")
        name = f"{ROMAN[n]} Parte ({part.get('instrumento', kind)})"
        if kind == "caso" and part.get("texto"):
            questions.append((name, kind, None, part["texto"]))
        if kind not in PLANNED:
            continue
        for k, item in enumerate(part.get("items") or [], 1):
            if not isinstance(item, dict):
                continue
            where = f"{name}, pregunta {k}"
            shown = " ".join([str(item.get("pregunta") or item.get("enunciado") or "")]
                             + [str(o) for o in item.get("opciones") or []])
            questions.append((where, kind, item, shown))

    measured = {}
    for where, kind, item, _ in questions:
        if item is None:
            continue
        mide = item.get("mide")
        if not isinstance(mide, str) or not mide.strip():
            out.append((where, "no dice qué mide: cada pregunta lleva en «mide» lo que comprueba (la tarea que prueba su "
                               "respuesta, un verbo y sobre qué actúa; nunca el tema ni las herramientas que usa), "
                               "planificado antes de redactarla y distinto del de las demás", "exmide"))
            continue
        key = text_forms.key(mide)
        if key in measured:
            out.append((where, f"mide lo mismo que {measured[key]} («{mide}»): dos preguntas nunca comprueban la misma "
                               "tarea; cambie esta para que compruebe otra tarea de la tabla", "exmide"))
        else:
            measured[key] = where

    for where, kind, item, _ in questions:
        for answer in main_answers(item, kind) if item is not None else []:
            for other, _, other_item, shown in questions:
                if other_item is not item and shows(shown, str(answer)):
                    out.append((other, f"escribe «{answer}», la respuesta de {where}: quien lee una pregunta saca la "
                                       "respuesta de la otra; reescriba esta sin esa palabra", "exleak"))

    choices = [(w, it) for w, kind, it, _ in questions if kind == "seleccion"]
    for where, item in choices:
        answer = main_answers(item, "seleccion")
        if not answer:
            continue
        wrong = [w for i, o in enumerate(item.get("opciones") or []) if i != item.get("correcta") for w in roots(o)]
        hits = list(dict.fromkeys(w for w in roots(item.get("pregunta", ""))
                                  if any(same_root(w, a) for a in roots(answer[0]))
                                  and not any(same_root(w, x) for x in wrong)))
        if hits:
            words = ", ".join(f"«{w}»" for w in hits)
            out.append((where, f"el enunciado dice {words}, de la misma familia que la respuesta «{answer[0]}»: la "
                               "pregunta se responde sola; reescriba el enunciado sin esas palabras, o póngalas también "
                               "en las opciones incorrectas para que ninguna opción se destaque", "exstem"))

    source = taught(spec)
    units = source_units(spec)
    if units and source["kind"] is None:
        out.append(("Todo el examen", source["problem"], "exbase"))
    for where, unit, count, rows, _ in units:
        if rows and source["kind"] != "deck":
            continue   # without a presentation a correspondence names its theme in «tema» (instrument_problems)
        out += [(where, why, "exbase") for why in sources(unit, source, count, rows)[2]]
    return out


def marked_picture(part):
    """The identification picture as the student sees it: a deck picture with the program's numbered markers at
    «marcas» (the practice's drawing); a practice's figure exactly as printed there, with its numbers; a figure made
    with shapes, redrawn with its letters."""
    import word_figures_practice
    if source_kind(part) in ("punto", "figura"):
        return part["_picture"]
    return word_figures_practice.marked_picture({"imagen": part["_picture"], "partes": [tuple(m) for m in part["marcas"]]})


def identification_answers(part):
    """The answers of an identification part: the spec's «respuestas» for a deck picture, one per letter for a figure
    made with shapes, and the practice's own answers for a practice's figure (read from the practice)."""
    if "_answers" in part:
        return part["_answers"]
    if source_kind(part) not in ("punto", "figura"):
        return part.get("respuestas") or []
    if source_kind(part) == "figura":
        return part.get("letras") if isinstance(part.get("letras"), list) else []
    try:
        return practice_figure(part["fuente"]["archivo"], part["fuente"]["punto"])[1]
    except Exception:   # a source that cannot be read: the build reports it (exseen)
        return []


def line_problems(spec):
    """[(where, problem, way-out id)] of answer lines outside 1 to 5 (creator, nota 73: «nunca más»; it applies to
    practices, exams and questionnaires)."""
    out = []
    for n, part in enumerate(spec["partes"]):
        for k, it in enumerate(part.get("items") or [], 1):
            lines = it.get("lineas") if isinstance(it, dict) else None
            if lines is not None and not (isinstance(lines, int) and 1 <= lines <= MAX_LINES):
                out.append((f"{ROMAN[n]} Parte, pregunta {k}", f"pide {lines!r} líneas de respuesta: van de 1 a "
                            f"{MAX_LINES}, las que ocupa la respuesta esperada", "exlines"))
    return out


def instrument_problems(spec):
    """[(where, problem, way-out id)] of the exam's mix of instruments: at most two correspondences (ideally one), each
    of at most 5 points and built on one topic (creator, 2026-11-21); at most one case or development part, with short
    answer instead of a second one (creator, note 77); every picture taken by the program from the deck or a practice (creator,
    2026-11-21)."""
    out = []
    parts = spec["partes"]
    corr = [n for n, p in enumerate(parts) if p.get("tipo") == "correspondencia"]
    if len(corr) > 2:
        out.append((", ".join(f"{ROMAN[n]} Parte" for n in corr), f"hay {len(corr)} correspondencias: como máximo 2 "
                    "(lo ideal es una); deje las que mejor miden su contenido y quite las demás (si un resultado de "
                    "aprendizaje queda sin cubrir, páselo a otra parte que ya exista)", "excorr"))
    sections = antologia_sections(spec) if corr else None
    source = taught(spec) if corr else None
    for n in corr:
        part, where = parts[n], f"{ROMAN[n]} Parte (correspondencia)"
        rows = part.get("filas") or []
        if len(rows) > 5:
            out.append((where, f"tiene {len(rows)} conceptos: como máximo 5 (5 puntos); quite pares hasta que sean 5 o "
                               "menos", "excorr"))
        topic = part.get("tema")
        if not isinstance(topic, str) or not topic.strip():
            out.append((where, "no dice de qué tema es («tema»): cada correspondencia se basa en un solo tema; escriba "
                               "en «tema» el título del tema de la Antología", "excorrtema"))
            continue
        if sections is None:
            if "_aprobados" in spec:
                why = (ambiguity("antología", spec["_ambiguos"]["antología"]) if "antología" in spec["_ambiguos"]
                       else "no se puede comprobar su tema: la Antología aprobada de este material no está entregada")
            else:
                why = "no se puede comprobar su tema: agregue la Antología aprobada a «material_aprobado»"
            out.append((where, why, "excorrtema"))
            continue
        key = plain(re.sub(r"^\s*\d+\.\s*", "", topic)).strip()
        if key not in sections:
            out.append((where, f"«{topic}» no es un tema de la Antología: escriba en «tema» el título tal como está en la "
                               "Antología (" + ", ".join(sorted(sections)) + ")", "excorrtema"))
            continue
        if source["kind"] == "deck":
            out += [(where, why, "excorrtema") for why in theme_range_problems(part, topic, key, sections, source)]
            continue
        known = forms(sections[key])
        for row in rows:
            concept = row[0] if isinstance(row, list) and row else ""
            missing = [w for w in content_words(concept) if not forms(w) & known]
            if missing:
                near = closest(missing, sections[key])
                out.append((where, f"«{concept}» no aparece en el tema «{topic}» de la Antología"
                                   + (f" (la Antología dice: {', '.join(near)})" if near else "")
                                   + ": use el concepto con las palabras del tema, cámbielo por uno de ese tema, o pase "
                                   "los conceptos de otro tema a una segunda correspondencia (como máximo 2 por examen)",
                            "excorrtema"))
    cases = [n for n, p in enumerate(parts) if p.get("tipo") == "caso"]
    if len(cases) > 1:
        out.append((", ".join(f"{ROMAN[n]} Parte" for n in cases), f"hay {len(cases)} partes de caso: el examen lleva "
                    "como máximo un caso o desarrollo; deje uno y pase lo demás a una parte de respuesta corta "
                    "(«respuesta_corta»); si el contenido es muy práctico, corresponde un examen de ejecución", "excases"))
    for n in [n for n, p in enumerate(parts) if p.get("tipo") == "identificacion"]:
        part, where = parts[n], f"{ROMAN[n]} Parte (identificación)"
        if "imagen" in part:
            out.append((where, "trae «imagen»: el examen no trae imágenes propias; diga en «fuente» de qué diapositiva "
                               "o de qué práctica aprobada sale y el programa la toma de ahí", "exseen"))
        out += [(where, why, wid) for why, wid in resolve_source(spec, part)]
    return out


def theme_range_problems(part, topic, key, sections, source):
    """With a presentation, a correspondence is of one theme when every row comes from that theme's slides: from the
    section slide with its title to the next section slide (creator, 2026-11-21: «nunca mezclar 2 o mas temas en un
    asocie»). Rows that do not name valid slides are left to question_problems (exbase)."""
    found, _, problems = sources(part, source, len(part.get("filas") or []), rows=True)
    if problems or not found:
        return []
    out = []
    for index in sorted({i for i, _ in found}):
        path, slides = source["decks"][index]
        # Each theme opens at the first slide with its title (its section slide); a content slide that repeats the
        # title stays inside it. The theme runs to the next theme's opening, or to the closing «Muchas gracias».
        opens = {}
        for k, (title, _, _) in enumerate(slides, 1):
            if theme_key(title) in sections:
                opens.setdefault(theme_key(title), k)
        first = opens.get(key)
        if first is None:
            return [f"la presentación «{path.name}» no tiene una diapositiva de sección con el título «{topic}»: "
                    "escriba en «tema» el título del tema tal como lo muestran su diapositiva de sección y la Antología"]
        ends = [k for k in opens.values() if k > first] + [k for k, sl in enumerate(slides, 1) if sl[2] and k > first]
        last = min(ends) - 1 if ends else len(slides)
        for (i, n), row in zip(found, part.get("filas") or []):
            if i == index and not first <= n <= last:
                concept = row[0] if isinstance(row, list) and row else row
                out.append(f"la fila «{concept}» sale de la diapositiva {n}, fuera del tema «{topic}» (diapositivas "
                           f"{first} a {last}): cada correspondencia es de un solo tema; cámbiela por un concepto de "
                           "ese tema, o pase los conceptos del otro tema a una segunda correspondencia (como máximo 2 "
                           "por examen)")
    return out


def marker_problems(part):
    """The problems of «marcas»: one marker per answer, each inside the picture (creator, 2026-11-24)."""
    marks, answers = part.get("marcas"), part.get("respuestas") or []
    if not isinstance(marks, list) or not marks:
        return ["le faltan las posiciones de sus partes: «marcas» [[x, y], …], una por respuesta, con x e y de 0,03 a "
                "0,97 desde la esquina de arriba a la izquierda de la imagen; el programa dibuja los números"]
    out = []
    if len(marks) != len(answers):
        out.append(f"tiene {len(marks)} marcas y {len(answers)} respuestas: ponga una marca por respuesta, en el mismo "
                   "orden")
    for k, m in enumerate(marks, 1):
        if not (isinstance(m, list) and len(m) == 2 and all(isinstance(v, (int, float)) and not isinstance(v, bool)
                                                            for v in m)):
            out.append(f"la marca {k} no es una posición [x, y]: escriba dos números de 0,03 a 0,97")
        elif not all(MARK_LOW <= v <= MARK_HIGH for v in m):
            out.append(f"la marca {k} ({m[0]}, {m[1]}) queda fuera de la imagen: x e y van de 0,03 a 0,97 desde la "
                       "esquina de arriba a la izquierda, para que el número quede dentro de la imagen")
    return out


def written_answer(doc, k, answer):
    """A short or restricted answer on the sheet, numbered once: «1. Herbívoro (también se acepta: …)» for one answer,
    or the number alone above «a) …», «b) …» for several (no number inside another number)."""
    def one(entry):
        text, alts = (entry[0], entry[1:]) if isinstance(entry, list) else (entry, [])
        return text + (f" (también se acepta: {', '.join(alts)})" if alts else "")
    entries = answer if isinstance(answer, list) else [answer]
    if len(entries) == 1:
        para(doc, f"**{k}.** {one(entries[0])}", align=L, after=2)
        return
    para(doc, f"**{k}.**", align=L, after=2)
    for letter, entry in zip("abcdefghij", entries):
        p = para(doc, f"{letter}) {one(entry)}", align=L, after=2)
        p.paragraph_format.left_indent = Inches(0.3)


def written_lines(answer):
    """Answer lines for a short or restricted question: what the expected answers take written by hand (about 1.6
    times the printed width), at least one line per answer and never more than 5 (creator, nota 73: «si es una
    pregunta que se responde en una línea, con una línea basta. Si es de dos, dos, y si es algo muy elaborado podés
    pensar de 3 a 4, incluso 5, nunca más»)."""
    entries = answer if isinstance(answer, list) else [answer]
    lines = 0
    for entry in entries:
        text = entry[0] if isinstance(entry, list) else entry
        lines += max(1, math.ceil(font(12, False).getlength(str(text)) / SCALE * 1.6 / (6.9 * 72)))
    return min(MAX_LINES, lines)


def blank_length(answer):
    """Underscores of a completion blank: the longest expected answer written by hand (about 1.6 times its printed
    width), never under 16 nor over a line."""
    entries = answer if isinstance(answer, list) else [answer]
    widest = max(font(12, False).getlength(str(e[0] if isinstance(e, list) else e)) / SCALE for e in entries)
    underscore = font(12, False).getlength("_") / SCALE
    return max(16, min(60, math.ceil(widest * 1.6 / underscore)))


def part_points(part):
    t = part["tipo"]
    if t == "respuesta_corta":
        return sum(answer_count(i) for i in part["items"])
    if t == "seleccion":
        return len(part["items"])
    if t == "correspondencia":
        return len(part["filas"])
    if t == "identificacion":
        return len(identification_answers(part))
    if t == "ejecucion":
        return 3 * len(part["rubrica"])   # 3/2/0 per rubric row
    return sum(i["puntos"] for i in part["items"])


def ra_points(part):
    """Points per learning outcome inside one part."""
    pts = Counter()
    if part["tipo"] == "seleccion":
        for it in part["items"]:
            pts[it["ra"]] += 1
    elif part["tipo"] in ("ejercicios", "caso") + WRITTEN_ANSWER and any("ra" in i for i in part["items"]):
        for it in part["items"]:
            pts[it.get("ra", part.get("ra"))] += answer_count(it) if part["tipo"] == "respuesta_corta" else it["puntos"]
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
    if "_width" in part:   # a figure made with shapes: drawn for its printed size, its texts legible at it
        return part["_width"]
    with Image.open(part["_picture"]) as im:
        ratio = im.height / im.width
    # What shares the page with it: the part heading and its instructions (about 4 lines), the air around the
    # figure and the answer table (a heading row and one 0.35 in row per answer).
    others = figure_room(len(identification_answers(part)))
    fits = (text_height - others) / ratio
    return max(part.get("ancho", text_width), min(text_width, fits))


# The first page's names (name_fit.py measures them with these): the school's line, the «Docente:» line and the width of
# the administrative table's two columns (inches; a cell loses ADMIN_PAD points to its margins).
SCHOOL_PT, DOCENTE_PT = 14, 12
ADMIN_LEFT_IN, ADMIN_RIGHT_IN, ADMIN_PAD = 3.9, 3.0, 11


def build(spec, out, narrower=0.0):
    import identity
    import name_fit
    spec = identity.applied(spec, out)   # the job's record decides the teacher, school and crest
    spec = job_spec(spec, out)   # inside a job the program lists the approved documents (plan 5, unit C)
    if narrower == 0.0:
        for path in spec.get("_unica", []):
            print(f"Usé «{path.name}» como " + ("la presentación" if path.suffix.lower() == ".pptx" else "la Antología")
                  + " aprobada del material: es la única de su carpeta y no trae la marca de profe-nakama.")
    name_fit.require(spec.get("docente"), spec.get("colegio"), spec.get("forzado"))   # one line each, or forced
    check_drawing(spec)   # never an item that depends on drawing (creator, 2026-10-25)
    unknown = [p_.get("tipo") for p_ in spec["partes"] if p_.get("tipo") not in PART_TYPES]
    if unknown:
        # way-out: extipo
        sys.exit("Tipo de parte que el programa no arma: " + ", ".join(f"«{u}»" for u in unknown)
                 + ". Los tipos son: " + ", ".join(PART_TYPES) + ".")
    bad = written_answer_problems(spec) + instrument_problems(spec) + line_problems(spec) + question_problems(spec)
    if bad:
        # way-out: shortcase, shortfields, shortlong, shortpoints, shortend, shortcount, restrverbs, restrcriteria, excorr, excases, excorrtema, exseen, exmarks, exfigure, exletters, exrequest, expicture, exlines, exmide, exleak, exstem, exbase
        sys.exit("El examen no cumple las reglas de sus partes:\n"
                 + "\n".join(f"- {w}: {why}" for w, why, _ in bad))
    inline = [it.get("respuesta") for part in spec["partes"] for it in part.get("items", [])] + \
        [part.get("respuesta") for part in spec["partes"] if part["tipo"] == "ejecucion"]
    if any(inline_numbering(a) for a in inline):
        # way-out: inline
        sys.exit("Respuesta con numeración seguida en un solo párrafo: escríbala como lista (creator, 2026-10-25).")
    no_case = [p_.get("instrumento", "?") for p_ in spec["partes"]
               if p_["tipo"] == "caso" and not str(p_.get("texto") or "").strip()]   # a blank text is no text
    if no_case:
        # way-out: exnocase
        sys.exit("Partes de casos sin caso (les falta «texto»): " + ", ".join(f"«{x}»" for x in no_case)
                 + ". Dé a la parte el texto del caso con todos sus datos; si no hay un caso, las preguntas van en la "
                   "parte de su propio instrumento (zoro exam.md, Bloque 2), nunca en una de casos.")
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
    # One line each (creator, 2026-12-10): a name that does not fit at the normal size goes 1 point smaller.
    school_pt = name_fit.reduced_pt("examen", "colegio", spec["colegio"]) or SCHOOL_PT
    docente_pt = name_fit.reduced_pt("examen", "docente", spec["docente"])
    para(doc, spec["colegio"], bold=True, size=school_pt, align=C, after=8)
    left = [f"Especialidad: {spec['especialidad']}", f"Subárea: {spec['subarea']}", f"Docente: {spec['docente']}",
            "Estudiante: ______________________________", "Sección: ________________________________",
            "Nombre y firma encargado legal:", "______________________________________", "______________________________________"]
    right = [f"__ Semestre-__ Prueba Parcial {datetime.date.today().year}", f"Nivel: {spec['nivel']}",
             "Duración de la prueba: 80 minutos", f"Puntuación: {total} puntos", f"Valor porcentual: {percent}%",
             "Puntos obtenidos: ____________", "Porcentaje obtenido: ____________", "Calificación obtenida: ____________"]
    # Every administrative line fits ONE line of its column (measured with the real font).
    # The specialty, the subarea and the teacher's name are not measured here: the name has its own cap and size
    # (name_fit.py), the specialty and the subarea may take two lines.
    wide = [ln for lines, w in ((left, ADMIN_LEFT_IN), (right, ADMIN_RIGHT_IN)) for ln in lines
            if not ln.startswith(("Especialidad", "Subárea", "Docente"))
            and font(12, False).getlength(ln) / SCALE > w * 72 - ADMIN_PAD]
    if wide:
        # way-out: exadmin
        sys.exit("Líneas administrativas que no caben en una línea: " + " | ".join(wide)
                 + ". Escriba el nivel como lo nombra el programa («Undécimo»).")
    adm = doc.add_table(rows=1, cols=2)
    for cell, lines, w in zip(adm.rows[0].cells, (left, right), (ADMIN_LEFT_IN, ADMIN_RIGHT_IN)):
        cell.width = Inches(w)
        for k, ln in enumerate(lines):
            p = cell.paragraphs[0] if k == 0 else cell.add_paragraph()
            add_runs(p, ln, size=docente_pt if ln.startswith("Docente: ") else None); p.alignment = L
            p.paragraph_format.space_after = Pt(1)
    keep_table(adm)
    parts = [p_["instrumento"][:1].lower() + p_["instrumento"][1:] for p_ in spec["partes"]]
    parts_txt = ", ".join(parts[:-1]) + " y " + parts[-1] if len(parts) > 1 else parts[0]
    n_words = ["una", "dos", "tres", "cuatro", "cinco", "seis", "siete", "ocho"]
    default = PERFORMANCE_INSTRUCTIONS if spec.get("modalidad") == "ejecucion" else WRITTEN_INSTRUCTIONS
    instr = list(default) + [   # always the program's, never the spec's (creator, 2026-12-01)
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
            width = part["_width"] if "_width" in part else max(part.get("ancho", 0), figure_width(doc, part) - narrower)
            picture.add_run().add_picture(str(marked_picture(part)), width=Inches(width))
            # Never a list of names to choose from: every exam is of medium complexity, with no difficulty to pick
            # (creator, note 81); a spec's «lista» is ignored.
            keep(para(doc, after=TABLE_AIR))
            if "_letters" in part:
                # One line per letter, below the figure: the student writes there, never on the figure (creator,
                # 2026-11-24: «no en la figura, sino en lineas abajo»).
                for k, letter in enumerate(part["_letters"]):
                    p = para(doc, f"{letter}: " + "_" * LETTER_LINE, align=L, after=8)
                    if k < len(part["_letters"]) - 1:
                        keep(p)
            else:
                answer_table(doc, {"encabezados": ["N.°", "Nombre del elemento"],
                                   "filas": [[str(i), ""] for i in range(1, len(identification_answers(part)) + 1)],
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
            # No title over the case (creator, 2026-12-07: «creo que el título del caso sobra […] Y esto aplica para
            # todo, examenes o proyectos que usen casos»); an old spec's «titulo» is not printed.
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
        elif t in WRITTEN_ANSWER:
            # Direct questions with lines sized for the expected answers, never a case (creator, 2026-11-19); the
            # restricted answer carries its rubric (creator, 2026-11-21, below).
            for k, it in enumerate(part["items"], 1):
                pts_ = answer_count(it) if t == "respuesta_corta" else it["puntos"]
                question = it["pregunta"].rstrip()
                if t == "respuesta_corta" and it.get("completar"):
                    # An incomplete sentence: the blank at its end is the answer space (MEP 11.4), as long as the
                    # expected answer written by hand.
                    question = question.rstrip(".…_ ") + " " + "_" * blank_length(it["respuesta"]) + "."
                    keep(para(doc, f"**{k}.** {question} ({'1 pt' if pts_ == 1 else f'{pts_} pts'})", before=12, after=8))
                    continue
                keep(para(doc, f"**{k}.** {question} ({'1 pt' if pts_ == 1 else f'{pts_} pts'})", before=12, after=2))
                answer_lines(doc, min(MAX_LINES, max(it.get("lineas", 0), written_lines(it["respuesta"]))))
                if t == "respuesta_restringida":
                    # Its rubric goes with the item, as the MEP defines it (creator, 2026-11-21: «La respuesta
                    # restringida debe llevar su rubrica en efecto! como dice el MEP! Hazlo asi!»).
                    doc.paragraphs[-1].paragraph_format.keep_with_next = True
                    keep(para(doc, "**Rúbrica de evaluación**", before=8, after=TABLE_AIR))
                    answer_table(doc, {"encabezados": ["Criterio", "Puntos"],
                                       "filas": [[c_, str(p_)] for c_, p_ in it["criterios"]]
                                       + [["**Total**", f"**{it['puntos']}**"]], "anchos": [6.0, 0.9]})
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

    # Answer sheet: each answer, then where it was taught (creator, 2026-12-09, L24: the teacher checks at a glance
    # that nothing was asked beyond the class, and can answer an appeal).
    new_page(doc, "Hoja de respuestas", bold=True, size=14, align=C, after=8)
    taught_in = source_labels(spec)
    source = taught(spec)

    def taught_line(key, wrong=None):
        labels = taught_in.get(key) or []
        if not labels:
            return
        if wrong is not None:   # selección: the right option's slide, then the wrong options'
            right = labels[wrong] if wrong < len(labels) else labels[0]
            others = [lb for k, lb in enumerate(labels) if k != wrong]
            text = f"Sale de: {right}." + (f" Opciones incorrectas: {'; '.join(others)}." if others else "")
        else:
            text = f"Sale de: {'; '.join(labels)}."
        para(doc, text, size=10, align=L, after=4)

    q = 0
    for n, part in enumerate(spec["partes"]):
        keep(para(doc, f"{ROMAN[n]} Parte. {part['instrumento']}", bold=True, before=8, after=4))
        t = part["tipo"]
        if t == "seleccion":
            for k, it in enumerate(part["items"]):
                q += 1
                para(doc, f"**{q}.** {it['opciones'][it['correcta']]}", after=2)
                taught_line((n, k), wrong=it["correcta"])
        elif t == "correspondencia":
            para(doc, part["respuesta"], after=2)
            labels = taught_in.get((n, None)) or []
            if labels and len(labels) == len(part["filas"]) and "diapositivas" in part:
                para(doc, "Sale de: " + "; ".join(f"{row[0]}, {lb}" for row, lb in zip(part["filas"], labels)) + ".",
                     size=10, align=L, after=4)
            else:
                taught_line((n, None))
        elif t == "identificacion" and "_letters" in part:
            # The whole figure with its texts and its letters, then what each letter is.
            keep(para(doc, align=C, after=6)).add_run().add_picture(part["_key"], width=Inches(part["_key_width"]))
            for letter, answer in zip(part["_letters"], identification_answers(part)):
                text, subs = (answer[0], answer[1:]) if isinstance(answer, list) else (answer, [])
                para(doc, f"**{letter}:** {text}", align=L, after=2)
                for alt in subs:
                    p = para(doc, f"– {alt}", align=L, after=2)
                    p.paragraph_format.left_indent = Inches(0.6)
        elif t == "identificacion":
            answer_list(doc, identification_answers(part), indent=0)
        elif t == "ejercicios":
            for k, it in enumerate(part["items"], 1):
                exam_answer(doc, f"**Ejercicio {k}.**", it["respuesta"])
                taught_line((n, k - 1))
        elif t == "caso":
            for k, it in enumerate(part["items"]):
                exam_answer(doc, f"**{it['letra']})**", it["respuesta"])
                taught_line((n, k))
        elif t in WRITTEN_ANSWER:
            for k, it in enumerate(part["items"], 1):
                written_answer(doc, k, it["respuesta"])
                taught_line((n, k - 1))
        elif t == "ejecucion":
            exam_answer(doc, "", part["respuesta"])
        if t == "identificacion":   # where the picture or figure was taken from
            para(doc, picture_source(part, source), size=10, align=L, after=4)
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
