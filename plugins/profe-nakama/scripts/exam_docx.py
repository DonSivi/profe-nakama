"""Build an exam DOCX from a JSON spec (skills/zoro/references/exam.md).

Usage: pn exam_docx.py spec.json out.docx
Clean header (no institutional block), parts titled «I Parte. <Instrumento> (N pts)», a distribution page
(instrument -> learning outcomes and points) and the solved answer sheet at the end.
Part types: seleccion, correspondencia, identificacion, respuesta_corta, respuesta_restringida, ejercicios, caso,
ejecucion. «respuesta_corta» and «respuesta_restringida» are direct questions with answer lines, never a case. The short
answer has no rubric (creator, note 77: «nunca un caso para respuesta breve, ni rubricas ni nada, no corresponde en esa
sección»); the restricted answer prints its rubric («criterios») with the item, as the MEP defines it (creator, 2026-11-21).
Spec «modalidad»: «escrito» (default) or «ejecucion» (performance exam: tasks done in a tool, delivered as files;
skills/zoro/references/exam.md). «instrucciones_generales» (list) replaces the default general instructions;
the two «El examen consta de…» lines are always added.
"""
import json
import math
import re
import sys
import unicodedata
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
ITEM_FIELDS = {"respuesta_corta": {"pregunta", "respuesta", "ra", "lineas", "completar"},
               "respuesta_restringida": {"pregunta", "respuesta", "ra", "lineas", "puntos", "criterios"}}
# One direct sentence, short enough to read at once: a longer statement is a situation or a case in disguise.
MAX_WORDS = {"respuesta_corta": 30, "respuesta_restringida": 45}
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
    """The job's approved files the spec lists in «material_aprobado» (the Antología, the deck, the practices)."""
    from pathlib import Path
    return [Path(p) for p in spec.get("material_aprobado") or [] if isinstance(p, str)]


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


def class_images(spec):
    """{dhash: path} of every picture of the approved deck and practices: what the students already saw in class."""
    import io
    import zipfile
    from PIL import Image
    out = {}
    for path in material_files(spec):
        if not path.is_file():
            continue
        if path.suffix.lower() == ".pptx":
            media = "ppt/media/"
        elif path.suffix.lower() == ".docx" and _docx_kind(path) == "practica":
            media = "word/media/"
        else:
            continue
        with zipfile.ZipFile(path) as z:
            for name in z.namelist():
                if name.startswith(media):
                    try:
                        with Image.open(io.BytesIO(z.read(name))) as im:
                            out[fingerprint(im)] = path.name
                    except OSError:   # an EMF or another format Pillow cannot read: it cannot match a picture
                        continue
    return out


def dhash(im, size=8):
    """A difference hash of size×size bits: the same picture resized or re-encoded keeps (almost) the same hash."""
    g = im.convert("L").resize((size + 1, size))
    px = list(g.getdata())
    return sum(1 << i for i in range(size * size)
               if px[(i // size) * (size + 1) + i % size] < px[(i // size) * (size + 1) + i % size + 1])


SAME_PICTURE = 6      # of 64 bits: two pictures this close are candidates
SAME_PICTURE_BIG = 30  # of 256 bits: the larger hash that confirms the match
SAME_RATIO = 0.03     # the same picture keeps its width/height ratio


def fingerprint(im):
    return dhash(im), dhash(im, 16), im.width / im.height


def same_picture(a, b):
    return (bin(a[0] ^ b[0]).count("1") <= SAME_PICTURE and bin(a[1] ^ b[1]).count("1") <= SAME_PICTURE_BIG
            and abs(a[2] - b[2]) <= SAME_RATIO * max(a[2], b[2]))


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


def marked_picture(part):
    """The identification picture with the program's numbered markers at «marcas» (the practice's drawing)."""
    import word_figures_practice
    return word_figures_practice.marked_picture({"imagen": part["imagen"], "partes": [tuple(m) for m in part["marcas"]]})


def instrument_problems(spec):
    """[(where, problem, way-out id)] of the exam's mix of instruments: at most two correspondences (ideally one), each
    of at most 5 points and built on one topic (creator, 2026-11-21); at most one case or development part, with short
    answer instead of a second one (creator, note 77); every picture already seen in the deck or a practice (creator,
    2026-11-21)."""
    out = []
    parts = spec["partes"]
    corr = [n for n, p in enumerate(parts) if p.get("tipo") == "correspondencia"]
    if len(corr) > 2:
        out.append((", ".join(f"{ROMAN[n]} Parte" for n in corr), f"hay {len(corr)} correspondencias: como máximo 2 "
                    "(lo ideal es una); deje las que mejor miden su contenido y quite las demás (si un resultado de "
                    "aprendizaje queda sin cubrir, páselo a otra parte que ya exista)", "excorr"))
    sections = antologia_sections(spec) if corr else None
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
            out.append((where, "no se puede comprobar su tema: agregue la Antología aprobada a «material_aprobado»",
                        "excorrtema"))
            continue
        key = plain(re.sub(r"^\s*\d+\.\s*", "", topic)).strip()
        if key not in sections:
            out.append((where, f"«{topic}» no es un tema de la Antología: escriba en «tema» el título tal como está en la "
                               "Antología (" + ", ".join(sorted(sections)) + ")", "excorrtema"))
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
    pictures = [n for n, p in enumerate(parts) if p.get("tipo") == "identificacion"]
    if pictures:
        seen = class_images(spec)
        from PIL import Image
        for n in pictures:
            part, where = parts[n], f"{ROMAN[n]} Parte (identificación)"
            try:
                with Image.open(part["imagen"]) as im:
                    plain_print = fingerprint(im)
            except (OSError, KeyError):
                out.append((where, "su imagen no se puede abrir: dé la ruta de la imagen sin números («imagen»)", "exseen"))
                continue
            marks = part.get("marcas")
            if not isinstance(marks, list) or len(marks) != len(part.get("respuestas") or []) or not all(
                    isinstance(m, list) and len(m) == 2 and all(isinstance(v, (int, float)) and not isinstance(v, bool)
                                                                 and 0.03 <= v <= 0.97 for v in m) for m in marks):
                out.append((where, "le faltan las posiciones de sus partes: «marcas» [[x, y], …], una por respuesta, con x e "
                                   "y de 0,03 a 0,97 desde la esquina de arriba a la izquierda de la imagen sin números; el "
                                   "programa dibuja los números", "exseen"))
                continue
            ones = bin(plain_print[0]).count("1")
            if ones < 6 or ones > 58:
                out.append((where, "su imagen es casi lisa y no se puede comprobar que se vio en clase: use una figura con "
                                   "contenido visible, la misma de la presentación o de una práctica", "exseen"))
                continue
            with Image.open(marked_picture(part)) as im:
                marked_print = fingerprint(im)
            if not any(same_picture(plain_print, s_) or same_picture(marked_print, s_) for s_ in seen):
                out.append((where, "su imagen no aparece en la presentación ni en las prácticas aprobadas de este trabajo "
                                   "(«material_aprobado»): el examen solo usa figuras que se vieron tal cual en clase; "
                                   "use la misma imagen de la presentación o de una práctica, o quite la parte y pase sus "
                                   "puntos a otra", "exseen"))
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
    times the printed width), at least one line per answer and never fewer than 2."""
    entries = answer if isinstance(answer, list) else [answer]
    lines = 0
    for entry in entries:
        text = entry[0] if isinstance(entry, list) else entry
        lines += max(1, math.ceil(font(12, False).getlength(str(text)) / SCALE * 1.6 / (6.9 * 72)))
    return max(2, lines)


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
    with Image.open(part["imagen"]) as im:
        ratio = im.height / im.width
    # What shares the page with it: the part heading and its instructions (about 4 lines), the air around the
    # figure and the answer table (a heading row and one 0.35 in row per answer).
    others = (4 * 0.21 + 2 * TABLE_AIR / 72) + 0.3 + 0.35 * len(part["respuestas"]) + 0.3
    fits = (text_height - others) / ratio
    return max(part.get("ancho", text_width), min(text_width, fits))


def build(spec, out, narrower=0.0):
    check_drawing(spec)   # never an item that depends on drawing (creator, 2026-10-25)
    unknown = [p_.get("tipo") for p_ in spec["partes"] if p_.get("tipo") not in PART_TYPES]
    if unknown:
        # way-out: extipo
        sys.exit("Tipo de parte que el programa no arma: " + ", ".join(f"«{u}»" for u in unknown)
                 + ". Los tipos son: " + ", ".join(PART_TYPES) + ".")
    bad = written_answer_problems(spec) + instrument_problems(spec)
    if bad:
        # way-out: shortcase, shortfields, shortlong, shortpoints, shortend, shortcount, restrverbs, restrcriteria, excorr, excases, excorrtema, exseen
        sys.exit("El examen no cumple las reglas de sus partes:\n"
                 + "\n".join(f"- {w}: {why}" for w, why, _ in bad))
    inline = [it.get("respuesta") for part in spec["partes"] for it in part.get("items", [])] + \
        [part.get("respuesta") for part in spec["partes"] if part["tipo"] == "ejecucion"]
    if any(inline_numbering(a) for a in inline):
        # way-out: inline
        sys.exit("Respuesta con numeración seguida en un solo párrafo: escríbala como lista (creator, 2026-10-25).")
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
            picture.add_run().add_picture(str(marked_picture(part)), width=Inches(width))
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
        elif t in WRITTEN_ANSWER:
            # Direct questions with lines sized for the expected answers: no case, no rubric (creator, 2026-11-19).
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
                answer_lines(doc, max(it.get("lineas", 0), written_lines(it["respuesta"])))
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
        elif t in WRITTEN_ANSWER:
            for k, it in enumerate(part["items"], 1):
                written_answer(doc, k, it["respuesta"])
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
