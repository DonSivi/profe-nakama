"""Build the question bank of one learning outcome: cuestionarios/Cuestionario RA<n>.docx.

Usage: pn questionnaire_docx.py book.md out.docx <ra_number> "<ra text>" <theme numbers, e.g. 1,2,3>
       --school "<school name>" [--crest <crest image>]   (the school decides the crest, as in every document)
Refuses questions that read as cases or ask more than one thing (check_questions).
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

from practice_docx import C, J, L, add_runs, inline_numbering, keep, para, set_font
from language import spanish
from stamp import apply
from header import base_document, set_crest
import text_forms
import unicodedata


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


MAX_WORDS = 25
# Amounts, on the folded text (text_forms): currency signs and codes, the plural currency words, and a singular one
# after a number («5000 colón», «un dólar»); «Colón» alone is a person and «peso» alone a weight.
AMOUNT = re.compile(rf"[₡$€£¢]|(?<!\w)(?:colones|dolares|euros|usd|crc)(?!\w)"
                    rf"|{text_forms.NUMBER}(?: mil| millones?)? (?:colon|dolar|euro|pesos?)(?!\w)")
# A second question joined by «y» (or «e»), with «además» or «también» between: the interrogative keeps its accent,
# which tells it from the relative «que» («una empresa que produce y que vende»), but capitals, spaces and the way the
# accent is stored do not matter (the question is read composed, NFC). «e identifique» joins a second request.
# Joiners: «y», «e», «o», «;» and «,». «cual», «quien» and «cuanto» are interrogatives with or without the accent;
# «que es/son», «para que» and «por que» after a joiner too.
SECOND = re.compile(r"(?:(?<!\w)[yeo]\s+|[;,]\s*(?:[yeo]\s+)?)(?:(?:además|ademas|también|tambien)\s+)?"
                    r"(?:qué|cuál|cuáles|cual|cuales|cómo|dónde|cuándo|cuánt[oa]s?|cuant[oa]s?|quién|quiénes|quien|"
                    r"quienes|en qué|por qué|para qué|para que|por que|que (?:es|son))(?!\w)"
                    r"|(?<!\w)e\s+(?:identifique|indique|explique|mencione|describa|nombre|escriba)(?!\w)", re.I)
_WORD_SEP = re.compile(r"[\s\u200b\u200c\u200d\u2060\ufeff\u00ad]+|(?<=\w)[-\u2010\u2011](?=\w)")


def check_questions(questions, prose):
    """Review questions, never cases, one thing each (usopp, questions.md): [(question, problem)]. A case has more
    than 25 words, a person's name (a capitalised word mid-sentence that the theme's prose never uses) or amounts;
    a compound question has two question marks or «… y qué/cuáles/en qué/por qué…»."""
    out = []
    for qn in questions:
        words = qn.split()
        if len([w for w in _WORD_SEP.split(qn) if w.strip()]) > MAX_WORDS:   # glued words count one by one
            out.append((qn, f"parece un caso: más de {MAX_WORDS} palabras"))
        for prev, w in zip(words, words[1:]):
            name = w.strip("¿?¡!.,;:()«»\"")
            if (name[:1].isupper() and name[1:].islower() and not prev.endswith((".", "?", "!", ":"))
                    and not re.search(rf"\b{re.escape(name)}\b", prose)):
                out.append((qn, f"parece un caso: nombra a {name}"))
                break
        if AMOUNT.search(text_forms.fold(qn)):
            out.append((qn, "parece un caso: lleva montos"))
        composed = " ".join(unicodedata.normalize("NFKC", qn).split())   # «？» is «?», any space is one space
        if composed.count("?") > 1 or composed.count("¿") > 1 or SECOND.search(composed):
            out.append((qn, "pide más de una cosa"))
    return out


def theme_prose(md):
    """The book markdown without its question and answer lines."""
    lines = md.splitlines()
    return "\n".join(line for i, line in enumerate(lines) if "**Respuesta:**" not in line and not (
        re.match(r"\s*\d+\.\s", line) and i + 1 < len(lines) and "**Respuesta:**" in lines[i + 1]))


def build(md_path, out, ra, ra_text, wanted, air=21, school=None, crest=None):
    # Same institutional header as every document (the two logos; creator, 2026-10-16) and the school's crest.
    import identity
    school, crest = identity.school_crest(out, school, crest)   # the job's record decides them
    if not school:
        # way-out: qschool
        sys.exit("Falta --school: el colegio decide el escudo del encabezado.")
    doc = base_document()
    set_crest(doc.sections[0].header, school, crest)
    set_font(doc.styles["Normal"])
    doc.styles["Normal"].paragraph_format.space_after = Pt(0)

    md = open(md_path, encoding="utf-8").read()
    data = {n: (t, qs) for n, t, qs in themes(md)}
    bad = check_questions([qq for n in wanted for qq, _a in data[n][1]], theme_prose(md))
    bad += [(qq, "respuesta con numeración seguida en un solo párrafo: la pregunta pide una sola cosa")
            for n in wanted for qq, a in data[n][1] if inline_numbering(a)]
    if bad:
        # way-out: qcase, inline
        sys.exit("Preguntas que no son de repaso:\n" + "\n".join(f"- {qq} → {why}" for qq, why in bad))
    for k, n in enumerate(wanted):
        title, qs = data[n]
        if not qs:
            # way-out: qempty
            sys.exit(f"El tema {n} no tiene preguntas: escriba sus diez preguntas en el texto fuente.")
        keep(para(doc, f"{n}. {title}", bold=True, size=14, align=L, before=0 if k == 0 else 18, after=8))
        for q_n, (q, a) in enumerate(qs, 1):
            # Whole question in bold, with wide air above it (creator, 2026-10-14).
            keep(para(doc, f"{q_n}. {q}", bold=True, align=J, before=air, after=2))
            para(doc, f"**Respuesta:** {a}", align=J, after=4)
    # The RA opens the content with the summary's «Resultado de aprendizaje» banner (creator, 2026-10-16).
    from word_components import Kit
    from word_spacing import apply_air
    Kit(doc).outcome_box(doc.element.body[0], ra_text)
    apply_air(doc)
    doc.core_properties.title = f"Cuestionario RA{ra}"
    import topic
    topic.refuse_material_output(out)   # the delivery gate: deliver.py copies it
    from table_style import center_all
    center_all(doc)   # every table cell vertically centred (creator, 2026-11-02)
    doc.save(out)
    spanish(out)   # every language mark in Spanish (creator rule, 2026-10-15)
    apply(out, "cuestionario")   # plugin version and document kind (spec S6)


AIRS = (21, 22, 20, 23, 19, 24, 18)


def fit(build_at, problems):
    """Build with the first air between 18 and 24 pt that lays out cleanly and return it; when none does, leave the try
    with the fewest page problems built, for the delivery gate's last attempt, and return None."""
    import contextlib
    import io
    best = None
    for air in AIRS:
        build_at(air)
        with contextlib.redirect_stdout(io.StringIO()):
            found = problems()
        if not found:
            return air
        if best is None or len(found) < best[0]:
            best = (len(found), air)
    build_at(best[1])
    return None


if __name__ == "__main__":
    # Wide air before each question: 21 pt by default; when that leaves a gap or a near-empty last page, the
    # nearest value between 18 and 24 pt that lays out cleanly (visually the same; creator, 2026-10-14).
    from check_pages import check
    argv = sys.argv[1:]
    opts = {}
    for flag in ("--school", "--crest"):
        if flag in argv:
            k = argv.index(flag); opts[flag[2:]] = argv[k + 1]; del argv[k:k + 2]
    args = argv[0:4] + [[int(x) for x in argv[4].split(",")]]
    if not fit(lambda air: build(*args, air=air, **opts), lambda: check(sys.argv[2])[1]):
        # way-out: qspace
        sys.exit("El cuestionario no queda limpio con ningún espacio entre 18 y 24 pt: revise el contenido.")
    print(sys.argv[2])
