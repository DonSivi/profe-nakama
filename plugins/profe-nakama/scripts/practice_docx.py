"""Build a practice DOCX from a JSON spec, following the blueprint in skills/brook/references/practice.md.

Usage: pn practice_docx.py spec.json output.docx
The spec must include «colegio» and «docente» (asked once when the job starts).
Layout follows skills/brook/references/practice.md: title «Práctica N – RA<n>», student data block,
Indicaciones generales, numbered parts (a part's case, untitled, right under its heading) with answer lines,
then «Rúbricas» on its own page and «Respuestas correctas» on another page.
Arial 12, justified text, no fields that make Word prompt on open.
The build refuses a practice that breaks the rules `check_practice` checks (creator, 2026-11-01): an instruction or
item that asks to draw, a case under 4 lines, a written question with no answer lines (or more than 5) and no declared
space to build («construir»: height in inches of a blank frame, for a diagram, a table or a chart), and a practice
whose «modalidad» is not individual or parejas (groups are only for the project: creator, nota 84) or whose directions
state the modality the program writes.
"""
import copy
import json
import random
import re
import sys
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT, WD_ROW_HEIGHT_RULE
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_LINE_SPACING, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

from page_footer import empty_footer, page_bar

from header import base_document, set_crest
from language import spanish
from table_style import center_all
from stamp import apply
import text_forms

FONT = "Arial"
J = WD_ALIGN_PARAGRAPH.JUSTIFY
C = WD_ALIGN_PARAGRAPH.CENTER
L = WD_ALIGN_PARAGRAPH.LEFT
HEADER_FILL = "D9D9D9"  # formal: bold text on light grey, no colours


def set_font(style):
    style.font.name = FONT
    style.font.size = Pt(12)
    rpr = style.element.get_or_add_rPr()
    fonts = rpr.find(qn("w:rFonts"))
    if fonts is None:
        fonts = OxmlElement("w:rFonts")
        rpr.append(fonts)
    for attr in ("ascii", "hAnsi", "eastAsia", "cs"):
        fonts.set(qn("w:" + attr), FONT)
    for attr in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):
        fonts.attrib.pop(qn("w:" + attr), None)


def para(doc, text="", bold=False, size=None, align=J, after=0, before=0):
    p = doc.add_paragraph()
    p.alignment = align
    p.paragraph_format.space_after = Pt(after)
    p.paragraph_format.space_before = Pt(before)
    if text:
        add_runs(p, text, bold, size)
    return p


def add_runs(p, text, bold=False, size=None):
    # «**label**» marks bold segments inside a line.
    parts = text.split("**")
    for i, part in enumerate(parts):
        if not part:
            continue
        r = p.add_run(part)
        r.bold = bold or (i % 2 == 1)
        if size:
            r.font.size = Pt(size)


BULLET_GAP = Pt(7.5)  # width of «•» plus a non-breaking space in Arial 12


def bullet(doc, text):
    # «•» + one non-breaking space: justified lines stretch ordinary spaces (and tabs jump),
    # which left a different gap after each bullet; the hanging indent aligns wrapped lines.
    p = para(doc, after=2)
    p.paragraph_format.left_indent = Inches(0.2) + BULLET_GAP
    p.paragraph_format.first_line_indent = -BULLET_GAP
    add_runs(p, "•\u00a0" + text)
    return p


LINES_AIR = 18  # points of air between the last answer line and the next question («hay que dejar aire siempre»)
MIN_LINES, MAX_LINES = 1, 5   # answer lines follow the expected answer: 1, 2, 3 to 5, never more (creator, nota 73)
MIN_CASE_LINES = 4
MAX_TABLE_ROWS = 15   # creator, 2026-11-02: «una tabla de más de 15 filas me parece obsceno»
CASE_PAD = 5     # points between the case's box and its text

# Asking to draw (creator, 2026-10-25): never an activity that depends on drawing; labelling a given diagram
# («Rotule…») stays allowed. Fields with answers or the case's own story are not instructions.
# Patterns for the folded text (text_forms.Reading: no accents, lower case, single spaces). What asks to draw is a
# closed set of making verbs, in any person, mood or with a pronoun («dibújelo», «dibujar», «bosqueje», «esboce»,
# «pinte», «coloree», «ilustre», «represente gráficamente»), or a verb that makes something plus a drawing noun
# («haga un boceto», «realice una ilustración», «use un dibujo», «trace el plano»). A drawing noun alone is a given
# figure: «Observe el dibujo y responda» and «Rotule las partes del diagrama dado» are allowed. A chart or a flow
# diagram built in its space («construir», brook practice.md) is not drawing: «grafique» and «trace el diagrama de
# flujo» stay allowed.
DRAW_VERB = re.compile(r"(?<!\w)(?:dibuj(?!os?(?!\w))\w*|bosquej(?!os?(?!\w))\w*|esboc\w*|esboz(?!os?(?!\w))\w*|"
                       r"ilustr(?:e|en|a|ar|ad|elo|ela|enlo|enla|arlo|arla)(?!\w)"
                       r"(?! (?:su respuesta |sus respuestas |la respuesta )?con (?:un |una |unos |unas )?ejemplos?)|"
                       r"(?:pint|colore)(?:e|en|a|ar|ad|elo|ela|enlo|enla|arlo|arla|en las|e las)(?!\w))")
DRAW_NOUN = r"(?:dibujos?|bocetos?|bosquejos?|esbozos?|croquis|ilustracion(?:es)?|planos?)"
DRAW_MAKE = re.compile(r"(?<!\w)(?:haga|hagan|haz|realice|realicen|realiza|elabore|elaboren|elabora|cree|creen|crea|"
                       r"trace|tracen|traza|use|usen|utilice|utilicen|emplee|empleen|incluya|incluyan|agregue|agreguen|"
                       r"disene|disenen|presente|presenten)(?: (?:un|una|unos|unas|el|la|los|las|su|sus))? "
                       rf"{DRAW_NOUN}(?!\w)(?! dad[oa]s?)")
DRAW_PHRASE = re.compile(r"(?<!\w)vinetas (?:en blanco|vacias)(?!\w)")
SPREADSHEET = re.compile(r"(?<!\w)(?:celdas?|hoja de calculo|relleno|filas?|columnas?)(?!\w)")   # «coloree las celdas»
# The general directions are always the program's, like the header (creator, 2026-12-01: «la IA NO PODRÁ ESCRIBIR
# indicaciones, prohibido terminantemente, y siempre usaremos las que el programa tiene»): a spec's «indicaciones» or
# «instrucciones» are never read. Each part's own directions are the AI's. No «Material de apoyo» (nota 73).
GENERAL_DIRECTIONS = ["Entregue el trabajo en la fecha y hora establecidas; si lo entrega después, se revisará de forma "
                      "formativa.",
                      "Lea con atención las indicaciones de cada parte antes de responder."]
# A practice's oral presentation always lasts 5 minutes, written by the program, never by the AI (creator, 2026-12-08:
# «en prácticas siempre serán exposiciones de 5 minutos, hardcodeado […] las prácticas son cortas en general, incluida
# la exposición»): an item with «exposicion»: true gets this line after its statement.
PRESENTATION_TIME = "Tiempo de exposición: 5 minutos."


def statement(item):
    """The item's statement as printed: the AI's question, plus the program's presentation time when it has one."""
    text = item["pregunta"]
    return f"{text.rstrip()} {PRESENTATION_TIME}" if item.get("exposicion") else text
NOT_INSTRUCTIONS = ("respuesta", "caso", "solucion", "clave", "correcta")
# A diagram or a map «de» something that is not a technical subject is a free drawing even in a space to build
# («Construya un diagrama de un perro»), and so is one «con dibujos».
_TECHNICAL = (r"(?:flujo|red(?:es)?|bloques|clases|entidad\w*|barras|pastel|sectores|lineas|dispersion|gantt|venn|arbol|"
              r"procesos?|casos de uso|secuencia|estados|actividades|bases? de datos|circuitos?|conexion\w*|topologia|"
              r"ishikawa|pareto|causa\w*|datos|tablas|componentes|capas|despliegue|contexto|objetos|paquetes)")
FREE_DRAWING = re.compile(r"(?<!\w)(?:diagramas?|esquemas?|mapas? (?:conceptual|conceptuales|mental|mentales|"
                          rf"cognitivos?)) de (?!{_TECHNICAL}(?!\w))(?:(?:un|una|el|la|los|las) )?\w+"
                          r"|(?<!\w)con (?:\w+ )?(?:dibujos?|ilustraciones|bocetos?)(?!\w)")
# Building a chart or a diagram («Grafique», «Represente gráficamente», «Dibuje el gráfico», «Trace el diagrama de
# flujo», «Construya un gráfico de barras», «Elabore un mapa conceptual»): allowed only in an item that declares its
# space to build («construir», brook practice.md); anywhere else it asks to draw. All of them are read the same way.
CHART_BUILD = re.compile(
    r"(?<!\w)(?:grafiqu\w*|graficar\w*|graficad[oa]s?|represent\w* graficamente|"
    r"(?:dibuj\w*|trac\w*|construy\w*|construir\w*|elabor\w*|hag\w*|haz|realic\w*|realiz\w*) "
    r"(?:(?:un|una|unos|unas|el|la|los|las|su|sus) )?(?:graficos?|diagramas?|esquemas?|lineas? de tiempo|"
    r"mapas? (?:conceptual|conceptuales|mental|mentales|cognitivos?)))(?!\w)")


def asks_to_draw(text, construir=False):
    """True when an instruction asks the student to draw, in any form it can be written. With `construir` (the item
    declares a space to build), building a chart or a diagram there is allowed."""
    t = text_forms.fold(text)
    if FREE_DRAWING.search(t):
        return True
    if CHART_BUILD.search(t):
        if not construir:
            return True
        t = CHART_BUILD.sub(" ", t)   # the chart is built in its space; anything else is still read
    verb = DRAW_VERB.search(t)
    if verb and verb.group(0).startswith(("pint", "colore")) and SPREADSHEET.search(t):
        verb = None   # colouring cells in a spreadsheet is not drawing
    return bool(verb or DRAW_MAKE.search(t) or DRAW_PHRASE.search(t))


def drawing_requests(spec, where=""):
    """[(where, text)] of every instruction or item in a spec (practice, project or exam) that asks to draw."""
    out = []
    building = isinstance(spec, dict) and bool(spec.get("construir"))
    items = spec.items() if isinstance(spec, dict) else enumerate(spec, 1) if isinstance(spec, list) else []
    for key, value in items:
        if isinstance(key, str) and text_forms.fold(key).startswith(NOT_INSTRUCTIONS):
            continue
        here = f"{where} > {key}" if where else str(key)
        if isinstance(value, str):
            if asks_to_draw(value, building):
                out.append((here, value))
        else:
            out.extend(drawing_requests(value, here))
    return out


def check_drawing(spec):
    """Stop the build when a spec asks to draw (practices, projects and exams)."""
    bad = drawing_requests(spec)
    if bad:
        # way-out: draw
        sys.exit("Consignas que piden dibujar (nunca una actividad que dependa de dibujar; rotular un diagrama dado "
                 "sí vale; un gráfico o un diagrama se construye solo en su espacio: declare «construir» en el punto y "
                 "escriba «Construya el gráfico en el espacio»):\n"
                 + "\n".join(f"- {w}: «{t}» → pide dibujar" for w, t in bad))


def case_box(p):
    """The case goes in a box, apart from the instructions and the questions (creator, 2026-11-01)."""
    p.paragraph_format.left_indent = Pt(CASE_PAD)
    p.paragraph_format.right_indent = Pt(CASE_PAD)
    pbdr = OxmlElement("w:pBdr")
    for side in ("top", "left", "bottom", "right"):
        edge = OxmlElement("w:" + side)
        for k, v in (("val", "single"), ("sz", "6"), ("space", "4"), ("color", "auto")):
            edge.set(qn("w:" + k), v)
        pbdr.append(edge)
    p._p.get_or_add_pPr().append(pbdr)
    return p


def case_lines(text):
    """Lines the case takes in the document, measured with the real Arial 12 metrics at the box's text width."""
    from docx_pages import paragraph_lines
    doc = base_document()
    set_font(doc.styles["Normal"])
    p = case_box(para(doc, f"**Caso:** {text}"))
    sec = doc.sections[0]
    width = (sec.page_width - sec.left_margin - sec.right_margin) / 12700 - CASE_PAD
    return len(paragraph_lines(p, width))


TOPIC_INDENT_PT = 0.3 * 72   # the left indent of a numbered list entry (Inches(0.3) in build)


def topic_lines(text, n):
    """Lines an assigned topic takes as entry `n` of the numbered list, measured with the real Arial 12 metrics."""
    from docx_pages import paragraph_lines
    doc = base_document()
    set_font(doc.styles["Normal"])
    p = para(doc, f"{n}. {text}", align=L)
    sec = doc.sections[0]
    width = (sec.page_width - sec.left_margin - sec.right_margin) / 12700 - TOPIC_INDENT_PT
    return len(paragraph_lines(p, width))


def topic_problems(item):
    """One document or one per student or pair (creator, nota 72: «Si cada tema del grupo hubiese entrado en una linea
    y las preguntas a responder son todas iguales, se podría haber manejadon en un mismo archivo. Pero en esta ocasión,
    el caso es ENORME, cuando no es un tema de una línea sino un caso de más de una línea, ya amerita que vaya en
    archivos separados»): the topics handed out in one practice («temas_asignados») each fit on one line."""
    topics = item.get("temas_asignados") or []
    out = []
    if topics and item.get("lista"):
        out.append((item["id"], "el ítem trae «lista» y «temas_asignados»: los temas que se reparten van solo en "
                                "«temas_asignados»"))
    for n, text in enumerate(topics, 1):
        lines = topic_lines(text, n)
        if lines > 1:
            out.append((item["id"], f"el tema asignado {n} ocupa {lines} líneas: un tema que no cabe en una línea es un "
                                    "caso, y cada estudiante o pareja lleva su propio documento: haga una "
                                    "especificación por estudiante o pareja, con su caso en «caso» de la parte"))
    answers = item.get("respuesta")
    if topics and (not isinstance(answers, list) or len(answers) != len(topics)):
        out.append((item["id"], f"el ítem reparte {len(topics)} temas y su «respuesta» no trae una respuesta por "
                                "tema: escriba «respuesta» como lista, con la respuesta de cada tema en el orden de "
                                "«temas_asignados»"))
    return out


def written(item):
    """A question answered on lines (no table, no options, not an activity done in class such as a presentation:
    «sin_escritura», Beta 2026-11-02: «acá no deben escribir nada, que hacen esas líneas ahi?»)."""
    return not item.get("tabla") and not item.get("opciones") and not item.get("correspondencia") \
        and not item.get("sin_escritura") and not puzzle_kind(item) and not figure_kind(item)


FIGURE_FIELDS = ("mapa_conceptual", "linea_tiempo", "diagrama_flujo", "espina_pescado", "arbol_problemas",
                 "cuadro_sinoptico", "diagrama_rotular")


def figure_kind(item):
    """The figure the item hands the student already made, to complete or label (word_figures_practice.py)."""
    return next((k for k in FIGURE_FIELDS if item.get(k) is not None), None)


# A figure named in an item is printed by the program (creator, 2026-11-20: «el programa debe hacer todo»).
FIGURE_WORD = re.compile(r"mapas?\s+(?:conceptual(?:es)?|cognitivos?|mental(?:es)?)|l[ií]neas?\s+de\s+tiempo|"
                         r"diagramas?\s+de\s+flujo|flujogramas?|espinas?\s+de\s+pescado|diagramas?\s+de\s+ishikawa|"
                         r"ishikawa|[aá]rbol(?:es)?\s+de\s+(?:problemas|ideas)|cuadros?\s+sin[oó]ptico|"
                         r"organizador(?:es)?\s+gr[aá]ficos?|telara[ñn]as?", re.I)


def puzzle_kind(item):
    """«crucigrama» or «sopa_letras» when the item hands the student a puzzle already made (word_puzzles.py)."""
    return next((k for k in ("crucigrama", "sopa_letras") if item.get(k) is not None), None)


def fold(text):
    """Lower case without accents: a check reads the idea however it is written."""
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", str(text).lower()) if not unicodedata.combining(c))


# A puzzle is always handed already made: the student solves it, never makes one (creator, note 84: «no quiero que el
# estudiante invente un crucigrama o una sopa de letras, debemos darselo ya hecho y el resolver el puzzle»). Read on
# folded text (no accents, lower case).
PUZZLE_WORD = re.compile(r"crucigramas?|sopas?\s+de\s+letras|pupiletras?|cuadricula\s+de\s+palabras|palabras?\s+cruzadas?|"
                         r"cruzad\w*\s+en\s+(?:una|la)\s+cuadricula|crosswords?|word\s?search")
MAKE_VERB = (r"(?<![a-z])(elabor|cre[ae]n?(?![a-z])|crear|constru|invent|disen|hag|hac|har[aá]n?(?![a-z])|arm[ae]n?(?![a-z])|"
             r"armar|prepar|redact|propong|propon|escrib|ubiqu|ubic|plante|gener|mont|organic|form[ae]n?(?![a-z])|"
             r"desarroll|realic|realiz|traz|dibuj)[a-z]*")
# A making verb, then (within the sentence) a puzzle introduced as something new: «un/una/su (propio) …».
MAKE_PUZZLE = re.compile(MAKE_VERB + r"(?:(?![.;:!?]).){0,80}?(?<![a-z])(?:un|una|su|sus|propio|propia|nuevo|nueva)\s+"
                         r"(?:propio\s+|propia\s+|nuevo\s+|nueva\s+)?(?:crucigrama|sopa\s+de\s+letras|pupiletras?)")
# Words laid crossed in a grid by the student, without naming the puzzle.
MAKE_GRID = re.compile(MAKE_VERB + r"(?:(?![.;!?]).){0,120}?(?:cruzad\w*\s+en\s+(?:una|la)\s+cuadricula|cuadricula(?:(?![.;!?]).){0,80}?cruz[a-z]*)")


def asks_to_make_puzzle(text):
    t = fold(text or "")
    return bool(MAKE_PUZZLE.search(t) or MAKE_GRID.search(t))


def puzzle_problems(spec):
    """[(where, problem)]: a direction or item that asks the student to make a puzzle, or that names one the practice
    does not bring in «crucigrama» or «sopa_letras» (the item itself, or for directions its part or the practice)."""
    out = []
    parts = spec["partes"]
    any_puzzle = any(puzzle_kind(it) for part in parts for it in part.get("items", []))
    for part in parts:
        items = part.get("items", [])
        text = part.get("consigna") or ""
        if asks_to_make_puzzle(text):
            out.append((part.get("titulo", ""), f"«{text}» pide que la persona estudiante haga el juego: désele hecho, "
                                                "para resolverlo"))
        elif PUZZLE_WORD.search(fold(text)) and not any(puzzle_kind(it) for it in items):
            out.append((part.get("titulo", ""), "la consigna nombra un crucigrama o una sopa de letras que la parte no "
                                                "trae: póngalo en «crucigrama» o «sopa_letras» del punto que lo resuelve"))
        for item in items:
            text = item.get("pregunta", "")
            if asks_to_make_puzzle(text):
                out.append((item["id"], f"«{text}» pide que la persona estudiante haga el juego: désele hecho, para "
                                        "resolverlo"))
            elif PUZZLE_WORD.search(fold(text)) and not puzzle_kind(item):
                out.append((item["id"], "nombra un crucigrama o una sopa de letras que el punto no trae: póngalo en "
                                        "«crucigrama» o «sopa_letras»"))
            if FIGURE_WORD.search(text) and not figure_kind(item):
                out.append((item["id"], f"nombra «{FIGURE_WORD.search(text).group(0)}» y el punto no la trae: el "
                                        "programa la imprime ya hecha para completar; póngala en su campo ("
                                        + ", ".join(f"«{k}»" for k in FIGURE_FIELDS) + ")"))
    return out


# On the folded text: «1.», «1)», «(1)», «1-», «1:», «1.°», «1º» (folded «1o»), letters «a)», Roman «i)», «Paso uno:»
# or «Punto 1.», and ordinals followed by a mark («Primero, …; segundo, …»), each followed by a space.
_MARK = r"(?:\.? ?°|\.?o(?!\w)|[.):-])"
_STEP = r"(?:paso|punto)"
INLINE_LIST = re.compile("|".join([
    rf"(?:^|[\s;,:])(?:\(1\)|1 ?{_MARK}) .+ (?:\(2\)|2 ?{_MARK})(?: |$)",
    r"(?:^|[;,:.] ?)\(?a\) .+ \(?b\)(?: |$)",   # «a) … b)» opening the answer or after a mark
    r"(?:^|[\s;,:])\(?i\) .+ \(?ii\)(?: |$)",
    rf"(?:^|[\s;,:(]){_STEP} (?:1|uno|primero) ?[.:)-]? .+ {_STEP} (?:2|dos|segundo)(?!\w)",
    r"(?:^|[\s;,:])(?:en )?primer(?:o|a|amente)?(?: lugar)?[,:.)] .+ (?:en )?segund(?:o|a|amente)?(?: lugar)?[,:.)] ",
]))
_CIRCLED = re.compile("[①-⑳⓵-⓾❶-➓].+[①-⑳⓵-⓾❶-➓]", re.S)
# Bullets written inside one paragraph («• abrir • cerrar», or «- abrir - cerrar» from its start) are an inline list.
_BULLETS = re.compile("[•▪◦‣●■⁃].+[•▪◦‣●■⁃]"
                      "|^\\s*[-–—] .+ [-–—] ", re.S)


def inline_numbering(answer):
    """True for an answer numbered inline inside one paragraph («1. … 2. …», «a) … b) …», «i) … ii) …», «Paso uno: …
    Paso dos: …», «Primero, …; segundo, …», «① … ②», «• … •»), which must be a list instead."""
    if not isinstance(answer, str):
        return False
    return bool(_CIRCLED.search(answer) or _BULLETS.search(answer) or INLINE_LIST.search(text_forms.fold(answer)))


def answer_list(doc, parts, indent=0.3):
    """A multi-part answer (creator, 2026-10-25): one numbered part per line with a hanging indent, left-aligned;
    a part given as [text, alternative, …] lists its other valid answers under it, one level deeper."""
    hang = Inches(0.3)
    last = None
    for k, part in enumerate(parts, 1):
        text, subs = (part[0], part[1:]) if isinstance(part, list) else (part, [])
        # The program numbers the list: a number written by hand in front would print «1. 1.».
        text = re.sub(rf"^\s*{k}\s*[.)]\s+", "", text)
        for level, line in [(0, f"{k}. {text}")] + [(1, f"– {s}") for s in subs]:
            last = para(doc, line, align=L, after=2)
            last.paragraph_format.left_indent = Inches(indent) + hang * (level + 1)
            last.paragraph_format.first_line_indent = -hang
    if last is not None:
        last.paragraph_format.space_after = Pt(8)


def answer_block(doc, answer, indent=0.3):
    """«Respuesta: …» on one paragraph, or «Respuestas:» in bold on its own line above the numbered list."""
    if isinstance(answer, list):
        head = para(doc, "**Respuestas:**", align=L, after=2)
        head.paragraph_format.left_indent = Inches(indent)
        answer_list(doc, answer, indent)
        return
    p = para(doc, f"**Respuesta:** {answer}", after=4)
    p.paragraph_format.left_indent = Inches(indent)


MAX_PARTS = 2

# A label over the lines that asks only for the assigned topic: the student writes «Región Central» and not the answer
# (creator, 2026-12-07: «yo escribiría "región central" o la que me haya correspondido y no la respuesta a lo que decía
# la instrucción superior … eso es ambiguo y puede confundir»).
ASSIGNED_ONLY = re.compile(r"^\s*(?:escrib|anot|indiqu|pong)\w*\s+(?:aqu[ií]\s+)?"
                           r"(?:el\s+nombre\s+(?:de\s+(?:el|la|los|las|su|sus)|del)|el|la|los|las|su|sus)\s+(?:(?!para\b|sobre\b|acerca\b|de\b|del\b|con\b)\w+\s+){0,2}?"
                           r"(?!para\b|sobre\b|acerca\b|de\b|del\b|con\b)\w+\s+"
                           r"(?:que\s+(?:se\s+)?(?:les?\s+)?(?:asign\w*|correspond\w*|toc[oó]\w*)|asignad\w*)"
                           r"\s*[:.]?\s*$", re.IGNORECASE)


def parts_problems(spec):
    """A practice is short (creator, 2026-12-07): «practicas de 1 parte o maximo 2 justificado! 3 nunca! si ya necesita
    3 es porque eso es otra practica!»."""
    n = len(spec.get("partes") or [])
    if n > MAX_PARTS:
        return [("partes", f"la práctica tiene {n} partes: una práctica lleva una parte, o dos como máximo; lo que "
                           "necesitaría otra parte es otra práctica: deje las partes de lo más importante que el "
                           "estudiante debe aprender y ofrezca otra práctica para lo demás")]
    return []


def case_problems(spec):
    """A case answers one part of a practice (creator, 2026-12-07: «salvo en proyectos donde un caso podría ser para
    responder todas las partes, en ningun otro documento debería salir como en esta práctica. Es decir, un caso solo
    responde una parte de una práctica»): a practice-wide «caso» is refused; the other parts need not use the case."""
    if spec.get("caso"):
        return [("caso", "un caso responde una sola parte de la práctica: páselo a «caso» de la parte que lo usa; las "
                         "demás partes no necesitan basarse en él, y la práctica puede tener una sola parte")]
    return []


def group_problems(spec):
    """The modality of a practice (creator, nota 84, confirmed 2026-11-23: «Las prácticas prefiero que sean
    individuales o a lo mucho en parejas. Los grupos dejemoslo solo para proyectos»): «modalidad» is individual or
    parejas, one case per part (no case per group), and the directions never talk about the modality: the program
    writes its line."""
    out = [("modalidad", x) for x in modality_problems(spec, PRACTICE_MODALITIES)]
    for part in spec["partes"]:
        # a part's directions never talk about the modality either (final review, N1); the leading "" keeps the
        # rules only meant for the first line of the general directions off the part's text
        if part.get("consigna"):
            out += [(part.get("titulo", "parte"), x) for x in stated_groups(["", part["consigna"]])]
        if part.get("casos_grupo"):
            out.append((part["titulo"], "hay casos por grupo y las prácticas son individuales o en parejas (los grupos "
                                        "son solo para el proyecto): escriba un solo caso para la parte («caso») y "
                                        "quite «casos_grupo»"))
    return out


# What states a number of groups or members, on the folded text (text_forms): any number written as digits or words,
# the synonyms of «grupo» and «integrante», the qualifiers between them («de entre», «de hasta», «de un máximo de»),
# a range («de 3 a 4», «de tres o cuatro»), and the nouns that are a number themselves («parejas», «tríos»).
_G = text_forms.GAP
_GROUP = r"(?:sub)?(?:grupos?|equipos?)(?: (?:pequen[oa]s|reducidos|grandes|median[oa]s|mixtos))?"
_MEMBER = r"(?:integrantes?|miembros?|estudiantes?|personas?|alumn[oa]s?|companer[oa]s?|participantes?)"
_UP_TO = r"(?:(?:entre|hasta|maximo|minimo|al menos|aproximadamente|como maximo|como minimo|no mas de|un maximo de|" \
         r"un minimo de|maximo de|minimo de|mas o menos|alrededor de|cerca de|como mucho|como poco)" + _G + r")?"
_PLURAL = text_forms.PLURAL_NUMBER
# A count of members: two or more in digits or words, a Roman numeral, or «un/una/uno» only right before a member
# noun («grupos de un estudiante»; «grupos con un tema distinto» and «grupos de una misma sección» say no count).
_N = rf"(?:{_PLURAL}|{text_forms.ROMAN}(?= {_MEMBER})|(?:un|una|uno)(?= {_MEMBER}))"
_RANGE = rf"(?P<n>{_N}(?:(?: ?- ?| a | o | y ){_N})?)"
# Short words that may follow «grupos de tres» when it does count students («… de tres para resolver», «… de 3 y …»).
_LINK = (r"(?:para|y|e|o|u|que|en|cada|con|a|al|durante|por|sobre|segun|se|si|cuando|mientras|hasta|desde|"
         r"resuelvan|trabajen|respondan|lean|entreguen|analicen|hagan|elaboren|realicen|estudiantes)")
_COLLECTIVE = {"pareja": 2, "dupla": 2, "duo": 2, "bina": 2, "par": 2, "trio": 3, "terna": 3, "cuarteto": 4,
               "quinteto": 5}
# (what is stated, pattern): «members» says how many students each group has; «groups» says how many groups there are.
STATED = [
    # «un grupo de tres variables» counts things, not students: after the count only a member noun or a short word
    ("members", re.compile(rf"{_GROUP}{_G}(?:de|con){_G}{_UP_TO}{_RANGE}(?!\w)(?! (?!{_MEMBER}(?!\w)|{_LINK}(?!\w))\w)")),
    ("members", re.compile(rf"{_GROUP}{_G}(?:conformad|formad|integrad|compuest)[oa]s?{_G}(?:por|de){_G}{_UP_TO}{_RANGE}")),
    ("members", re.compile(rf"{_GROUP}{_G}{_RANGE} {_MEMBER}(?!\w)")),                  # grupos (2 personas)
    # a count and its noun go together, with a space only: «Respondan 1 y 2. Grupos que…» is not «2 grupos»
    # «tres grupos de datos» counts data: «de» after the groups goes on only to a count or a member noun
    ("groups", re.compile(rf"{_PLURAL} {_GROUP}(?!\w)(?! de (?!(?:\w+ ){{0,3}}?{_N}(?!\w)|{_MEMBER}(?!\w))\w)")),
    ("members", re.compile(rf"(?P<n>{_PLURAL}) (?:integrantes?|miembros?)(?!\w)")),    # cuatro integrantes
    ("members", re.compile(rf"(?P<n>{_PLURAL}) (?:{_MEMBER} )?(?:por|en cada|para cada|/) ?{_GROUP}(?!\w)")),
    # «una por pareja», «una hoja por pareja» say how many sheets are handed in, not how the pairs are formed
    ("members", re.compile(r"(?<!\w)(?<!una )(?<!uno )(?<!un )(?<!hoja )(?<!hojas )(?<!documento )(?<!entrega )"
                           r"(?<!informe )(?:en|por)(?: (?:una|un|unos|unas))? (?P<c>parejas?|duplas?|duos?|binas?|pares|par|"
                           r"trios?|ternas?|cuartetos?|quintetos?)(?!\w)")),
    ("members", re.compile(rf"(?<!\w)de a (?P<n>{_PLURAL})")),                          # de a tres
    ("members", re.compile(rf"(?<!\w)de (?P<n>{_PLURAL}) en {_PLURAL}(?!\w)")),         # de dos en dos
]


def _count(token):
    """The value of one count token: digits, a number word or a Roman numeral."""
    v = text_forms.number_value(token)
    return v if v is not None else text_forms.roman_value(token)


def _stated(text):
    """[(kind, start, end, {numbers})] of every statement of groups or members in a folded text, without overlaps."""
    found = []
    for kind, rx in STATED:
        for m in rx.finditer(text):
            d = m.groupdict()
            if d.get("c"):
                nums = {_COLLECTIVE["par" if d["c"] == "pares" else d["c"].rstrip("s")]}
            elif d.get("n"):
                nums = {_count(x.group(0)) for x in re.finditer(rf"{_PLURAL}|{text_forms.ROMAN}|un[oa]?(?!\w)", d["n"])}
            else:
                nums = set()
            found.append((kind, m.start(), m.end(), nums))
    found.sort(key=lambda f: (f[1], -f[2]))
    out, end = [], -1
    for f in found:
        if f[1] >= end:
            out.append(f)
            end = f[2]
    return out


# The modality is the program's (creator, «el programa debe hacer todo»): the spec says «modalidad» (individual,
# parejas or grupos, with the teacher's distribution for groups) and the generator writes its line in the directions
# («Trabajo en grupos de 3 estudiantes»: creator, 2026-11-21, «solo se dice cuantos son los integrantes definidos»).
# The AI's own directions never talk about how the groups are formed, their size, or that they may change.
MODALITIES = ("individual", "parejas", "grupos")
PRACTICE_MODALITIES = ("individual", "parejas")   # creator, nota 84: «Los grupos dejemoslo solo para proyectos»
_ASK = ("luffy le pregunta a la persona docente cómo trabajan los estudiantes (en una práctica, individual o en "
        "parejas; en el proyecto, cuántos integrantes tiene cada grupo) y lo agrega a la especificación; el programa "
        "escribe la línea de la modalidad")


def modality_line(spec, dist_key="grupos"):
    """The modality line the generator writes first in the directions."""
    m = modality(spec)
    if m == "individual":
        return "Trabajo individual."
    if m == "parejas":
        return "Trabajo en parejas."
    sizes = sorted(set((spec.get(dist_key) or {}).get("integrantes") or []))
    if not sizes:
        return "Trabajo en grupos."
    return f"Trabajo en grupos de {' o '.join(str(n) for n in sizes)} estudiantes."


def modality(spec):
    """The spec's «modalidad» folded («Individual», « parejas ») or None when it is missing or empty."""
    m = spec.get("modalidad")
    return text_forms.key(str(m)) or None if m is not None else None


def modality_problems(spec, allowed=MODALITIES):
    """The spec's «modalidad» is missing (a spec from an older version has none) or not one of `allowed`."""
    m = modality(spec)
    if m is None:
        return [f"falta «modalidad» ({', '.join(allowed)}) en la especificación: {_ASK}"]
    if m not in allowed:
        why = ""
        if m == "grupos" and "grupos" not in allowed:
            why = "las prácticas son individuales o en parejas y los grupos son solo para el proyecto; "
        elif m != "grupos" and allowed == ("grupos",):
            why = "el proyecto es en grupos, con la distribución que dio la persona docente; "
        return [f"«modalidad» «{spec.get('modalidad')}» no es válida: {why}escriba «modalidad» con uno de estos valores: "
                f"{', '.join(allowed)}"]
    return []


# How the groups are formed («Trabajen en grupos…», «Formen equipos de…», «Organícense en parejas»).
_FORMING = re.compile(r"(?<!\w)(?:formen|conformen|armen|hagan|organicen) (?:(?:los|sus|unos|unas) )?"
                      r"(?:grupos|equipos|subgrupos|parejas|trios|ternas)(?!\w)|(?<!\w)(?:trabaj\w*|form(?:en|an|aran|ar)(?! parte)|conform\w*|organic\w*|organiz\w*|reun\w*|junt\w*|"
                      r"agrup\w*se|se agrup\w*|divid\w*se|se divid\w*|se form\w*) (?:\w+ ){0,2}?(?:en|de|por) "
                      r"(?:(?:los|las|sus|unos|unas) )?(?:grupos|equipos|equipo(?! de)|subgrupos|parejas|trios|ternas|pares)(?!\w)")
# The modality said in other words: «Trabajo grupal», «Trabajo personal», «Reúnanse con dos compañeros», «Elijan un
# compañero», «Los equipos los arma la persona docente», «Es una práctica individual», «Cada estudiante trabaja solo».
_SAID = re.compile(r"(?<!\w)trabaj\w* (?:\w+ )?(?:grupal|colaborativ\w*|cooperativ\w*|personal|en equipo)(?!\w)"
                   r"|(?<!\w)(?:reun\w*|junt\w*|elij\w*|escoj\w*|busqu\w*|seleccion\w*|trabaj\w*|asoci\w*) "
                   r"(?:\w+ ){0,2}?companer[oa]s?(?!\w)|(?<!\w)sin companer[oa]s?(?!\w)"
                   r"|(?<!\w)trabaj\w* (?:sol[oa]s?|por su cuenta)(?!\w)"
                   r"|(?<!\w)(?:los|las) (?:grupos|equipos|parejas|trios) (?:los|las) (?:arm|form|defin|asign|organiz|"
                   r"conform|elig|escog)\w*"
                   r"|(?<!\w)(?:docente|profesor\w*) (?:\w+ ){0,2}?(?:arm|form|asign|defin|organiz|conform)\w* "
                   r"(?:los|las) (?:grupos|equipos|parejas)(?!\w)"
                   r"|(?<!\w)(?:es|sera) (?:una |un )?(?:practica|actividad|tarea|trabajo) (?:individual|personal|grupal|"
                   r"en (?:parejas|grupos?|equipos?))(?!\w)")
# The individual modality restated by the AI («Trabajo individual.», «Trabajen individualmente», «Modalidad: individual»):
# the program already writes that line, so the AI writing it too prints it twice.
# Only manner words go between («El trabajo escrito es individual» describes a deliverable, not the modality).
_INDIVIDUAL = re.compile(r"(?<!\w)(?:trabaj\w*|modalidad:?)(?: (?:es|sera|se|de|en|forma|manera|modo|realiza|hace|"
                         r"totalmente|completamente|una|un|la|el))*? individual(?:mente)?(?!\w)")
_SIZE_NOUN = (r"(?:(?:l[oa]s|el|la|cada|sus?) )(?:grupos?|equipos?|subgrupos?|integrantes|"
              r"cantidad(?! de (?!integrantes|estudiantes|personas|miembros))(?: de (?:integrantes|estudiantes|personas|"
              r"miembros))?|numero de (?:integrantes|estudiantes|personas|grupos|miembros)|"
              r"(?:tamano|conformacion|distribucion|organizacion)(?: de (?:los|cada) grupos?)?)")
_STEM = r"(?:vari|cambi|modific|ajust|reorganiz|reagrup|redistribu)\w*"
# The groups or their size change, in any tense or voice («La cantidad varía», «Los grupos se ajustarán», «fueron
# modificados», «se ajusta el grupo», «puede variar los grupos»); «Cada grupo puede cambiar de tema» is not the size.
_CHANGES = re.compile(rf"(?<!\w){_SIZE_NOUN}(?: \w+){{0,3}}? (?:se )?{_STEM}(?!\w)(?! de )"
                      rf"|(?<!\w){_STEM} (?:\w+ ){{0,2}}?{_SIZE_NOUN}(?!\w)(?! de )"
                      r"|(?<!\w)(?:docente|profesor\w*) (?:\w+ ){0,2}(?:decid\w*|har\w*|indicar\w*|podr\w*|"
                      r"realizar\w*) (?:\w+ )?cambios?(?!\w)"
                      r"|(?<!\w)(?:los|las) (?:grupos|equipos|parejas) que (?:indique|defina|asigne|determine|forme)")
# No sentence of any direction softens or reopens the program's line («Esto puede cambiar.», «Lo anterior es
# orientativo.»); «Esto puede cambiar el resultado» talks about something else.
_SOFTEN = re.compile(r"^(?:esto|eso|lo anterior|esta (?:cantidad|modalidad|distribucion)|la modalidad)"
                     rf"(?: \w+){{0,2}} {_STEM}(?=\s*(?:[,;:)]|$| segun| si | cuando| durante))"
                     r"|^(?:esto|eso|lo anterior|la modalidad) es (?:orientativ|referencial|aproximad|flexible|"
                     r"provisional|tentativ|sugerid)\w*")
# Right after the program's modality line, the first sentence may not hedge it («De preferencia…», «Normalmente…»).
_AFTER_LINE = re.compile(r"^(?:de preferencia|preferiblemente|normalmente|generalmente|en principio|como referencia|"
                         r"sugerid\w*|aproximadamente|o segun lo indique)(?!\w)")


def stated_groups(said, *_old):
    """What the AI's directions say about how the groups are formed or how many members they have, which the program
    writes itself: [message] for every such phrase, each with its way out («quiten esa frase: la modalidad la escribe
    el programa»). `said` is the list of directions (a single text is one direction). Ordinary uses of «grupo» pass:
    «Lea el grupo de datos», «Ordene los equipos de red», «compartan con el grupo»."""
    directions = [said] if isinstance(said, str) else list(said)
    out = []
    for k, text in enumerate(directions):
        r = text_forms.Reading(str(text))
        spans = [(a, b) for _kind, a, b, _nums in _stated(r.text)]
        spans += [m.span() for rx in (_FORMING, _CHANGES, _INDIVIDUAL, _SAID) for m in rx.finditer(r.text)]
        for n, sentence in enumerate(re.finditer(r"[^.!?]+", r.text)):
            body = sentence.group(0)
            lead = sentence.start() + len(body) - len(body.lstrip())
            for rx in (_SOFTEN, _AFTER_LINE) if k == 0 and n == 0 else (_SOFTEN,):
                m = rx.search(body.strip())
                if m:
                    spans.append((lead + m.start(), lead + m.end()))
        seen = []
        for a, b in sorted(spans):
            if any(a < y and x < b for x, y in seen):
                continue
            seen.append((a, b))
            out.append(f"las indicaciones dicen «{r.quote(a, b)}»: quiten esa frase: la modalidad la escribe el "
                       "programa")
    return out


def check_practice(spec):
    """[(where, problem)] of the practice rules the build enforces (creator, 2026-11-01)."""
    out = [(w, f"«{t}» pide dibujar: rotule una figura dada o, para un gráfico o un diagrama, declare «construir» y "
               "escriba «Construya el gráfico en el espacio»") for w, t in drawing_requests(spec)]
    cases = [("caso", spec.get("caso"))] + [(f"{part['titulo']}, caso", part.get("caso")) for part in spec["partes"]] \
        + [(f"{part['titulo']}, caso del grupo {c.get('grupo')}", c.get("caso"))
           for part in spec["partes"] for c in part.get("casos_grupo", [])]
    for where, text in cases:
        if text:
            n = case_lines(text)
            if n < MIN_CASE_LINES:
                out.append((where, f"el caso ocupa {n} líneas en el documento: necesita al menos {MIN_CASE_LINES}, "
                                   "con todos los datos para responder"))
    out += parts_problems(spec) + group_problems(spec) + case_problems(spec)
    out += puzzle_problems(spec)
    for part in spec["partes"]:
        heads = [(item.get("tabla") or {}).get("encabezados") for item in part["items"]]
        for item, before, now in zip(part["items"][1:], heads, heads[1:]):
            if now and now == before:
                # Beta 2026-11-02: «Cuando se dividen tablas deberán ser para enunciados distintos que evaluan otras
                # cosas, JAMÁS una continuación de tabla así»
                out.append((item["id"], "sigue la misma tabla del punto anterior: júntelas en una sola tabla, con "
                                        "«rubrica_grupos» si se califica por partes"))
        for item in part["items"]:
            if item.get("tabla"):
                for c, kind in write_columns(item["tabla"]).items():
                    if kind not in WRITE:
                        out.append((item["id"], f"la columna «{item['tabla']['encabezados'][c]}» no dice qué escribe el "
                                                "estudiante: «escribe» con letra, palabra, frase o frases"))
            heads = (item.get("tabla") or {}).get("encabezados", [])
            keys = {text_forms.key(h) for h in heads}
            if keys & {"columna a", "columna 1", "columna i"} and keys & {"columna b", "columna 2", "columna ii"}:
                out.append((item["id"], "un «Asocie» va en «correspondencia», con el formato del examen, no en una tabla"))
            pairs = len(item.get("correspondencia") or [])
            if pairs > len(SYMBOLS):
                out.append((item["id"], f"«Asocie» de {pairs} pares: como máximo {len(SYMBOLS)}"))
            table = item.get("tabla") or {}
            entries = item.get("lista") or item.get("temas_asignados") or []
            if entries and table and not item.get("correspondencia") and not item.get("opciones") \
                    and all(not r for r in table.get("filas", [])):
                # Sorting table: every listed item must have a cell (none is left out).
                cells = len(table.get("filas", [])) * len(table.get("encabezados", []))
                if cells < len(entries):
                    out.append((item["id"], f"la tabla para ordenar tiene {cells} casillas para {len(entries)} elementos "
                                            "de la lista: agregue filas para que cada elemento tenga su casilla, o "
                                            "divida la lista"))
            rows = len((item.get("tabla") or {}).get("filas", []))
            if rows > MAX_TABLE_ROWS:
                out.append((item["id"], f"la tabla tiene {rows} filas: como máximo {MAX_TABLE_ROWS}"))
            if inline_numbering(item.get("respuesta")):
                out.append((item["id"], "respuesta con numeración seguida en un solo párrafo: escríbala como lista"))
            out += topic_problems(item)
            if written(item) and (item.get("lista") or item.get("temas_asignados")) and not item.get("construir") \
                    and not item.get("rotulo_lineas"):
                # Beta 2026-11-02: «los estudiantes no tienen por qué saber a que responden esas 2 lineas debajo de
                # la lista de temas»
                out.append((item["id"], "líneas de respuesta debajo de una lista sin rótulo: agregue «rotulo_lineas» "
                                        "con lo que se escribe en ellas"))
            if ASSIGNED_ONLY.match(item.get("rotulo_lineas") or ""):
                # way-out: topiclabel
                out.append((item["id"], f"el rótulo «{item['rotulo_lineas']}» pide solo escribir lo asignado, y "
                                        "entonces se responde con el nombre del tema y no con lo que pide el punto: "
                                        "deje en «pregunta» solo cómo se reparte la lista («De la siguiente lista, a "
                                        "cada pareja le corresponde una región.») y escriba en «rotulo_lineas» la "
                                        "consigna completa, terminada en dos puntos («Anoten el nombre de la región "
                                        "que se les asignó y escriban …:»)"))
            if written(item) and item.get("lineas", 3) < MIN_LINES and not item.get("construir"):
                out.append((item["id"], "pregunta escrita sin líneas de respuesta: ponga las líneas que ocupa la "
                                        "respuesta esperada (de 1 a 5), o declare un espacio para construir («construir»)"))
            if written(item) and item.get("lineas", 3) > MAX_LINES:
                # Beta nota 73: «si es algo muy elaborado podés pensar de 3 a 4, incluso 5, nunca más»
                out.append((item["id"], f"pregunta escrita con {item['lineas']} líneas de respuesta: como máximo "
                                        f"{MAX_LINES}; deje las que ocupa la respuesta esperada"))
    return out


def build_space(doc, height):
    """A blank frame to build a diagram, a database table or a chart: lines would get in the way."""
    table = doc.add_table(rows=1, cols=1)
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.rows[0].cells[0].width = Inches(6.9)
    table.rows[0].height = Inches(height)
    keep_table(table)


def answer_lines(doc, n, before=10):
    for i in range(n):
        p = para(doc, " ", after=0, before=before)
        # A question and its answer lines stay on one page (short-answer questions may flow, whole).
        p.paragraph_format.keep_with_next = i < n - 1
        pbdr = OxmlElement("w:pBdr")
        # Word merges consecutive paragraphs with equal borders into one box, so a lone bottom
        # border draws a single line; the «between» border draws the lines in between.
        for side in ("bottom", "between"):
            edge = OxmlElement("w:" + side)
            for k, v in (("val", "single"), ("sz", "6"), ("space", "1"), ("color", "808080")):
                edge.set(qn("w:" + k), v)
            pbdr.append(edge)
        p._p.get_or_add_pPr().append(pbdr)


def shade(cell, color):
    tcpr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), color)
    tcpr.append(shd)


def rubric_table(doc, rows, total):
    """Rubric text at 12 pt like the rest of the document; only when it does not fit on one page it drops to
    11 pt, which is the floor (creator, 2026-10-14). If it does not fit at 11 pt either, the descriptions must be
    shortened or rewritten: building stops instead of shrinking further or splitting the table."""
    from docx_pages import table_height
    sec = doc.sections[0]
    width = (sec.page_width - sec.left_margin - sec.right_margin) / 12700
    room = (sec.page_height - sec.top_margin - sec.bottom_margin) / 12700 - 40   # the «Rúbrica» title above it
    groups = [[r for r in rows if len(r[1]) == 3], [r for r in rows if len(r[1]) == 2]]
    groups = [g for g in groups if g]
    for size in (12, 11):
        tables, gaps = [], []
        for k, g in enumerate(groups):
            if k:
                # Air between the two rubric tables of a practice with a crossword (two tables never touch).
                gap = para(doc, after=0)
                gap.paragraph_format.line_spacing = Pt(TABLE_AIR)
                gap.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
                gap.paragraph_format.keep_with_next = True
                gaps.append(gap)
            tables.append(_rubric(doc, g, total if k == len(groups) - 1 else None, size))
        if sum(table_height(t, width) for t in tables) + TABLE_AIR * len(gaps) <= room:
            return tables[-1]
        for el in [t._tbl for t in tables] + [g._p for g in gaps]:
            el.getparent().remove(el)
    # way-out: rubricfit, onepage
    sys.exit("La rúbrica no entra en una página ni a 11 pt: acorte o replantee las descripciones.")


def _rubric(doc, rows, total, size):
    """Rubric shared by practices and projects (creator, 2026-10-14): it ALWAYS fits on one page, never split.
    Fixed column layout across the full text width, so Word cannot redistribute the columns; «Puntos» gets only
    the width of its own word (the teacher writes a single number from 0 to 3) and the rest goes to the text
    columns. `rows` is [(aspect, [logrado, en proceso, no logrado])]."""
    from docx_pages import SCALE, font
    sec = doc.sections[0]
    text_w = (sec.page_width - sec.left_margin - sec.right_margin) / 12700          # points
    points_w = font(12, True).getlength("Puntos") / SCALE + 2 * 5.4 + 3              # word + cell padding + slack
    rest = text_w - points_w
    # The aspects column is at least as wide as its longest word (measured bold, the safe side), and the
    # three descriptor columns share the rest equally.
    longest = max(font(size or 12, True).getlength(w.strip("*")) / SCALE
                  for a, _ in rows for w in a.split()) + 2 * 5.4 + 3
    aspect_w = max(rest * 0.22, longest)
    levels = LEVELS[len(rows[0][1])]
    widths = [aspect_w, *[(rest - aspect_w) / len(levels)] * len(levels), points_w]
    heads = ["Aspectos para evaluar", *levels, "Puntos"]
    table = doc.add_table(rows=1, cols=len(heads))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    tblPr = table._tbl.tblPr
    lay = OxmlElement("w:tblLayout"); lay.set(qn("w:type"), "fixed"); tblPr.append(lay)
    for gc, w in zip(table._tbl.tblGrid.findall(qn("w:gridCol")), widths):
        gc.set(qn("w:w"), str(int(w * 20)))
    for cell, h, w in zip(table.rows[0].cells, heads, widths):
        cell.width = Pt(w)
        p = cell.paragraphs[0]; p.alignment = C
        add_runs(p, h, bold=True)
        shade(cell, HEADER_FILL)
        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
    th = OxmlElement("w:tblHeader"); th.set(qn("w:val"), "true")
    table.rows[0]._tr.get_or_add_trPr().append(th)
    for aspecto, rubrica in rows:
        row = table.add_row()
        cant = OxmlElement("w:cantSplit"); cant.set(qn("w:val"), "true"); row._tr.get_or_add_trPr().append(cant)
        for cell, v, w in zip(row.cells, [aspecto, *rubrica, ""], widths):
            cell.width = Pt(w)
            p = cell.paragraphs[0]; p.alignment = L
            add_runs(p, v, size=size)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
    if total is not None:
        row = table.add_row()
        merged = row.cells[0].merge(row.cells[len(levels)])
        p = merged.paragraphs[0]; p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        add_runs(p, f"**Total: {total} puntos**")
    # Every row keeps with the next one: the rubric moves as one block and can never be split across pages.
    for row in list(table.rows)[:-1]:
        for c in row.cells:
            for cp in c.paragraphs:
                cp.paragraph_format.keep_with_next = True
    return table


SYMBOLS = "%$@*#"


def correspondence(pairs, rng=random):
    """A matching item from its correct pairs [[concept, description], ...] (creator, 2026-10-25): column A shows each
    concept with a random symbol («* - Confidencialidad»), column B the descriptions shuffled and without letters,
    each with its parenthesis right next to it. Returns (rows, answer): the answer is the symbols in description
    order («$, %, #»). At most 5 concepts, one per symbol."""
    if len(pairs) > len(SYMBOLS):
        # way-out: asocie
        raise ValueError(f"correspondencia de {len(pairs)} conceptos: máximo {len(SYMBOLS)}, uno por símbolo")
    symbols = rng.sample(SYMBOLS, len(pairs))
    order = list(range(len(pairs)))
    rng.shuffle(order)
    rows = [[f"{symbols[i]} - {pairs[i][0]}", "(       )", pairs[order[i]][1]] for i in range(len(pairs))]
    return rows, ", ".join(symbols[j] for j in order)


def correspondence_table(doc, pairs, heads=("Columna A", "", "Columna B")):
    """Draws a matching item and returns its answer; the parentheses sit right-aligned, next to column B."""
    rows, answer = correspondence(pairs)
    answer_table(doc, {"encabezados": list(heads), "filas": rows, "anchos": [1.9, 0.7, 4.3], "alinear": "lrl",
                       "escribe": {heads[1]: "letra"}})
    return answer


def answer_table(doc, spec):
    """Table to complete: given columns filled, the remaining columns left blank for the student
    (rows given as [] are fully blank, e.g. a sorting table with one column per category).

    spec = {"encabezados": [...], "filas": [[...], ...], "anchos": [inches, ...], optional "alinear": "lrl"}
    """
    heads = spec["encabezados"]
    table = doc.add_table(rows=1, cols=len(heads))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    widths = [Inches(w) for w in fit_columns(spec)]
    table.autofit = False   # Word keeps these widths, the ones the page model measures
    for g, w in zip(table._tbl.tblGrid.findall(qn("w:gridCol")), widths):
        g.set(qn("w:w"), str(round(w.inches * 1440)))
    for cell, h, w in zip(table.rows[0].cells, heads, widths):
        cell.width = w
        p = cell.paragraphs[0]; p.alignment = C
        add_runs(p, h, bold=True)
        shade(cell, HEADER_FILL)
    trpr = table.rows[0]._tr.get_or_add_trPr()
    th = OxmlElement("w:tblHeader"); th.set(qn("w:val"), "true"); trpr.append(th)
    for values in spec["filas"]:
        row = table.add_row()
        cant = OxmlElement("w:cantSplit"); cant.set(qn("w:val"), "true"); row._tr.get_or_add_trPr().append(cant)
        high = spec.get("alto_fila") or row_height(spec)   # the build passes it already fitted to the air
        if high:
            # Room to write by hand in cells the student completes.
            row.height = Inches(high)
        align = spec.get("alinear", "l" * len(heads))     # per column: l, r or c
        for col, (cell, v, w) in enumerate(zip(row.cells, list(values) + [""] * (len(heads) - len(values)), widths)):
            cell.width = w
            p = cell.paragraphs[0]
            p.alignment = {"l": L, "r": WD_ALIGN_PARAGRAPH.RIGHT, "c": C}[align[col]]
            p.paragraph_format.space_before = Pt(4); p.paragraph_format.space_after = Pt(4)
            add_runs(p, v)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
    even_rows(doc, table)
    keep_table(table)
    # No empty spacer paragraph after a table: it can land at the top of the next page as a blank line.
    # The next heading or question carries its own space before.


MIN_ROW_HEIGHT = 0.45   # inches: the least room to write a phrase by hand in a table row
# What the student writes in a column to complete → (least width, row height) in inches, for handwriting: just what
# goes in it (Beta 2026-11-02: «si solo tiene que escribir una letra, puede ser del ancho de una letra … si es una o
# mas frases, pues quiza un ancho mayor que junto con el alto alcance para escribir»). The column also gets the room
# the columns with given text leave (fit_columns). Never narrower than the longest word of its heading.
WRITE = {"letra": (0.45, 0.35), "palabra": (1.4, 0.35), "frase": (2.4, 0.6), "frases": (3.2, 0.9)}


def write_columns(spec):
    """{column: what the student writes} for the columns with no given text, from «escribe» ({heading: kind})."""
    heads, rows = spec["encabezados"], spec["filas"]
    if not any(rows):
        return {}   # a sorting table: every cell takes the numbers of the list above
    kinds = spec.get("escribe", {})
    return {c: kinds.get(h) for c, h in enumerate(heads) if not any(len(r) > c and str(r[c]).strip() for r in rows)}


def row_height(spec):
    """Inches of room to write in each row: what its columns to complete need, else the declared «alto_fila»."""
    kinds = [k for k in write_columns(spec).values() if k in WRITE]
    return max(WRITE[k][1] for k in kinds) if kinds else spec.get("alto_fila")



def fit_columns(spec):
    """Column widths in inches, the table as wide as given. The columns with given text get just what puts their
    text on one line, and everything left goes to the columns the student writes in (Beta 2026-11-02: «si la columna
    de las ERRE no usa nada de espacio, porque no ledas el 20% a esa columna y 80% a lo que escribe el
    estudiante???»). When the given text cannot be on one line that way, a column to write in keeps just the width of
    what goes in it (WRITE) and the given text takes the rest («si al comprimir haces que algo pase a 2 lineas,
    entonces no, ahi si debes tratar de que la columna del estudiante sea la justa para escribir su respuesta»). No
    column is narrower than the longest word of its heading or its text («cuidar el titulo de cada columna»).
    Without the page model's font, the widths as given."""
    widths, heads, rows = list(spec["anchos"]), spec["encabezados"], spec["filas"]
    write = write_columns(spec)
    if not write or any(k not in WRITE for k in write.values()):
        return widths
    cols = range(len(heads))
    given = [c for c in cols if c not in write]
    try:
        from docx_pages import SCALE, font
        pad = 2 * 5.4 + 2   # cell padding + slack, in points

        def width(text, bold, words=False):
            text = str(text).replace("**", "")
            return max((font(12, bold).getlength(t) / SCALE for t in (text.split() if words else text.split("\n"))),
                       default=0) + pad
        cells = {c: [r[c] for r in rows if len(r) > c] for c in cols}
        floor = {c: max([width(heads[c], True, True)] + [width(t, False, True) for t in cells[c]]) for c in cols}
        need = {c: max([width(heads[c], True)] + [width(t, False) for t in cells[c]]) for c in given}
    except OSError:
        return widths
    total = sum(widths) * 72
    least = {c: max(WRITE[k][0] * 72, floor[c]) for c, k in write.items()}   # just what goes in it
    room = total - sum(least.values())
    if sum(need.values()) <= room:
        # Every given text on one line; what is left goes to the columns to write in, by their least width.
        spare = room - sum(need.values())
        out = dict(need)
        out.update({c: w + spare * w / sum(least.values()) for c, w in least.items()})
    elif sum(floor[c] for c in given) <= room:
        # Not all on one line: each given column gets its longest word and the rest by how much more its text needs.
        rest, more = room - sum(floor[c] for c in given), sum(need[c] - floor[c] for c in given) or 1
        out = dict(least)
        out.update({c: floor[c] + rest * (need[c] - floor[c]) / more for c in given})
    else:
        return widths
    return [out[c] / 72 for c in cols]


def even_rows(doc, table):
    """Every row below the headings as tall as the tallest one (Beta 2026-11-02: «no me gusta es que las tablas tengan
    diferente tamaño de altura en las filas … o bien, hacer más altas todas»). Without the page model's font the
    table keeps Word's own heights."""
    from docx_pages import row_heights
    sec = doc.sections[0]
    try:
        heights = row_heights(table, (sec.page_width - sec.left_margin - sec.right_margin) / 12700)[1:]
    except OSError:
        return
    if len(heights) > 1 and max(heights) - min(heights) >= 0.5:
        for row in table.rows[1:]:
            # The measured height counts the 0.5 pt border on the row's top edge; Word adds it to the row's own.
            row.height = Pt(max(heights) - 0.5)
            row.height_rule = WD_ROW_HEIGHT_RULE.AT_LEAST


TABLE_AIR = 12  # points between a question or list and the table below it


def options_row(doc, options):
    """Multiple-choice options side by side in one bordered row, the letter inside each cell («K) Texto»)."""
    table = doc.add_table(rows=1, cols=len(options))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    for cell, (letter, text) in zip(table.rows[0].cells, options):
        cell.width = Inches(6.9 / len(options))
        p = cell.paragraphs[0]; p.alignment = L
        p.paragraph_format.space_before = Pt(4); p.paragraph_format.space_after = Pt(4)
        add_runs(p, f"**{letter})** {text}")
        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
    keep_table(table)


BOX_FILL = 0.88   # the share of the box's width a line of words may take (Word measures a little wider)


def word_box(doc, words):
    """Words to choose from, in a bordered box, centered and well spaced (never inline in the question).
    The dot is glued to the word before it so a line never starts with «·»."""
    table = doc.add_table(rows=1, cols=1)
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    cell = table.rows[0].cells[0]
    cell.width = Inches(6.9)
    p = cell.paragraphs[0]; p.alignment = C
    p.paragraph_format.space_before = Pt(6); p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.line_spacing = 1.2
    # The box breaks its own lines with room to spare: a line measured at 475 of 486 pt went to two lines in Word and
    # pushed the box to the next page (creator, 2026-12-07: «las palabras quedaron en otra página»).
    import docx_pages
    f = docx_pages.font(12, False)
    room = BOX_FILL * (6.9 * 72 - 10.8)
    lines, line = [], []
    for w in words:
        trial = "\u00a0\u00a0\u00a0·    ".join(line + [w])
        if line and f.getlength(trial) / docx_pages.SCALE > room:
            lines.append(line); line = [w]
        else:
            line.append(w)
    lines.append(line)
    for k, line in enumerate(lines):
        if k:
            p.runs[-1].add_break()
        add_runs(p, "\u00a0\u00a0\u00a0·    ".join(line) + ("\u00a0\u00a0\u00a0·" if k < len(lines) - 1 else ""))
    keep_table(table)
    for par in cell.paragraphs:
        par.paragraph_format.keep_with_next = True
    # Exactly TABLE_AIR points of air: an empty paragraph would otherwise take a full line at 1.08 spacing
    # plus its space after (about 21 pt in Word; RA2 PDF, 2026-10-14).
    gap = keep(para(doc, after=0))
    gap.paragraph_format.line_spacing = Pt(TABLE_AIR)
    gap.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY


def keep(p):
    """Keep this paragraph on the same page as the next one (question → list → table), and never split it
    (creator, 2026-11-02: an exam exercise was cut across two pages)."""
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.keep_together = True
    return p


def keep_table(table):
    """A table never splits across pages: rows can't break and every row but the last keeps
    with the next, so Word moves the whole table (and its question) to the next page."""
    rows = table.rows
    for i, row in enumerate(rows):
        for cell in row.cells:
            for p in cell.paragraphs:
                p.paragraph_format.keep_with_next = i < len(rows) - 1


def page_break(doc):
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


def new_page(doc, text, **kw):
    """A heading that starts a new page, with no empty paragraph before it: empty paragraphs before a page
    break on a nearly full page spill over and leave a blank page (creator, 2026-10-20). Answer lines are blank
    paragraphs with a border: they stay (creator, 2026-10-25)."""
    body = doc.element.body
    while True:
        tail = [e for e in body if e.tag != qn("w:sectPr")]
        el = tail[-1] if tail else None
        if el is None or el.tag != qn("w:p") or "".join(el.itertext()).strip() \
                or el.findall(".//" + qn("w:drawing")) or el.findall(".//" + qn("w:br")) \
                or el.findall(".//" + qn("w:pBdr")):
            break
        body.remove(el)
    p = para(doc, text, **kw)
    p.paragraph_format.page_break_before = True
    return p


def item_label(part, item):
    """«**1.1.** » before an item, or nothing when its part has a single item: numbering one thing is noise
    (creator, 2026-10-14). Non-numeric labels (e.g. «Clave final.») are always kept."""
    alone = len(part["items"]) == 1 and re.fullmatch(r"\d+(\.\d+)*\.?", item["id"].strip())
    return "" if alone else f"**{item['id']}** "


def rubric_rows(spec, puzzles=None):
    """One rubric row per item; an item with `rubrica_grupos` (e.g. a 12-row table graded in
    groups of 4) gets one row per group instead of a single all-or-nothing row."""
    for part in spec["partes"]:
        for item in part["items"]:
            # An empty list means the item is graded together with another item's rubric row.
            groups = item.get("rubrica_grupos")
            if puzzle_kind(item) == "crucigrama":
                # One row per word, 1 point each, only right or wrong: no «En proceso» (creator, 2026-12-07: «debe
                # ser una línea por cada paalabra … esa columna de en proceso la suprimes del todo»).
                import word_puzzles
                cw = (puzzles or {}).get(item["id"]) or word_puzzles.crossword(item["crucigrama"])
                for title, clues in word_puzzles._clue_lines(cw):
                    for n, _, _ in clues:
                        yield (f"{item_label(part, item)}{n} {title[:-2].lower()}",
                               [WORD_RIGHT, WORD_WRONG])
                continue
            for group in [item] if groups is None else groups:
                yield f"{item_label(part, item)}{group['aspecto']}", group["rubrica"]


WORD_RIGHT = "Escribe correctamente la palabra."
WORD_WRONG = "No escribe la palabra o la escribe de forma errónea."
LEVELS = {3: ["Logrado\n(3 pts)", "En proceso\n(2 pts)", "No logrado\n(0 pts)"],
          2: ["Logrado\n(1 pt)", "No logrado\n(0 pts)"]}   # a crossword's words: right or wrong


def rubric_points(spec):
    """The most points of the practice: 3 per rubric row, and 1 per word for a crossword."""
    total = 0
    for part in spec["partes"]:
        for item in part["items"]:
            if puzzle_kind(item) == "crucigrama":
                total += len(item["crucigrama"])
            elif item.get("rubrica_grupos") is not None:
                total += 3 * len(item["rubrica_grupos"])
            else:
                total += 3
    return total


def student_block(doc, unit, total):
    """Student data block (creator, 2026-10-13), shared by practices and projects:
    two aligned columns, long blanks drawn with underscore tab leaders across the full text width,
    no «Valor», no learning outcome, no objective."""
    sec = doc.sections[0]
    text_w = (sec.page_width - sec.left_margin - sec.right_margin) / 914400
    mid, right_col = text_w * 0.47, text_w * 0.47 + 0.25
    def form_line(left, left_value=None, right=None, after=6):
        p = para(doc, align=L, after=after)
        ts = p.paragraph_format.tab_stops
        add_runs(p, f"**{left}** " + (left_value or ""))
        if left_value is None:
            ts.add_tab_stop(Inches(mid), WD_TAB_ALIGNMENT.LEFT, WD_TAB_LEADER.LINES); p.add_run("\t")
        if right:
            ts.add_tab_stop(Inches(right_col)); p.add_run("\t")
            add_runs(p, f"**{right}** ")
            ts.add_tab_stop(Inches(text_w), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.LINES); p.add_run("\t")
        return p
    para(doc, f"**Unidad de estudio:** {unit}", align=L, after=6)
    form_line("Total de puntos:", f"{total} puntos", "Puntos obtenidos:")
    form_line("Porcentaje obtenido:", None, "Nota obtenida:")
    form_line("Fecha de entrega:", after=12)


# Invisible layout adjustment (creator, 2026-11-02: «al usuario le llegue un documento terminado, que cumpla las
# reglas»): the air between blocks and between answer lines is scaled until the page check passes, so a gap is
# never handed back to brook to fix by changing the content. 1.0 is the normal layout.
AIRS = (1.0, 0.9, 1.1, 0.85, 1.15, 0.8, 1.2, 0.75, 1.25, 0.7, 1.3)
CROSSWORD_LAYOUTS = 3   # grid layouts tried for a crossword that does not fit where it starts
CROSSWORD_AIRS = 5      # the first airs tried with each of them
SEARCH_AIRS = (1.0, 0.85, 0.7)   # the airs tried with fewer words of a puzzle that does not fit (they shrink its cells)


BESIDE = 1   # the word search's other layout: the grid on the left and its words listed on its right


def widest_first(item, variants):
    """A crossword's layouts with the widest board first: with smaller cells the board still spans the page (creator,
    2026-12-07: «no me gusta que no tenga el ancho total de la página»). A word search keeps its order."""
    if puzzle_kind(item) != "crucigrama":
        return variants
    import word_puzzles
    return sorted(variants, key=lambda v: -word_puzzles.crossword(item["crucigrama"], v).cols)


def crossword_layouts(item):
    """The first CROSSWORD_LAYOUTS board shapes, the most compact first."""
    import word_puzzles
    return list(range(min(word_puzzles.layouts(item["crucigrama"]), CROSSWORD_LAYOUTS)))


def word_search_layouts(item):
    """[0] or [0, BESIDE]: the layouts a word search item can take, the usual one first."""
    import word_puzzles
    words = [s.strip().upper() for s in item["sopa_letras"]]
    try:
        ws = word_puzzles.word_search(item["sopa_letras"])
    except word_puzzles.PuzzleError:
        return [0]
    return [0, BESIDE] if word_puzzles.beside_cell(ws, words) else [0]


def build(spec, out, air=1.0, last_attempt=False, puzzle_layout=None, search_scale=1.0):
    """`puzzle_layout`: {item id: crossword layout} for a crossword that does not fit where it starts with its first
    layout, or {item id: BESIDE} for a word search whose grid and words go side by side. `search_scale` shrinks a word
    search's cells, only when build_fitted tries it with fewer words: the air never does (creator, 2026-12-07: «que cada
    celda crezca un poco más»). A puzzle is never moved to the next page: that leaves a hole (creator, 2026-11-26, L87)."""
    puzzle_layout = puzzle_layout or {}
    import identity
    spec = identity.applied(spec, out)   # the job's record decides the school and crest

    def a(points, floor=0):
        return max(floor, round(points * air, 1))
    for key in ("colegio", "docente"):
        if not spec.get(key):
            # way-out: key
            sys.exit(f"Falta «{key}» en la especificación: se pregunta al iniciar el trabajo.")
    bad = check_practice(spec)
    if bad and not last_attempt:
        # way-out: draw, caselines, maxparts, topiclabel, pcase, pairfile, topicanswers, groups, modalidad, stated, sametable, escribe, asocie, cells, rows15, inline, label, minlines, puzzlemake, puzzlemissing, figuremissing
        sys.exit("La práctica no cumple las reglas:\n" + "\n".join(f"- {w}: {why}" for w, why in bad))
    both = [it["id"] for part in spec["partes"] for it in part["items"] if puzzle_kind(it) and figure_kind(it)]
    if both:
        # way-out: figpuzzle
        sys.exit("Puntos con un juego y una figura a la vez: " + ", ".join(both) + ". Cada punto lleva una sola cosa "
                 "para resolver: deje el juego o la figura en ese punto y pase la otra a un punto nuevo.")
    import word_puzzles
    try:
        puzzles = word_puzzles.prepare(spec, puzzle_layout)
    except word_puzzles.PuzzleError as exc:
        # way-out: puzzle
        sys.exit(f"Juego que no se puede armar: {exc}.")
    import word_figures_practice
    try:
        figures = word_figures_practice.prepare_all(spec)
    except word_figures_practice.FigureSpecError as exc:
        # way-out: figure
        sys.exit(f"Figura que no se puede armar: {exc}.")
    doc = base_document()
    set_crest(doc.sections[0].header, spec["colegio"], spec.get("escudo"))
    core = doc.core_properties
    core.title = f"Práctica {spec['numero']}" + (f" – RA{spec['ra']}" if spec.get("ra") else "")
    core.subject = spec["unidad"]
    set_font(doc.styles["Normal"])
    doc.styles["Normal"].paragraph_format.space_after = Pt(0)

    total = rubric_points(spec)
    ra = f" – RA{spec['ra']}" if spec.get("ra") else ""
    para(doc, f"Práctica {spec['numero']}{ra}", bold=True, size=16, align=C, after=10)
    student_block(doc, spec["unidad"], total)

    # General indications, adapted to the practice: delivery, modality and what each practice needs.
    para(doc, "Indicaciones generales", align=L, after=4)
    lines = [modality_line(spec)] + GENERAL_DIRECTIONS          # always the program's, never the spec's
    if any(puzzle_kind(it) == "crucigrama" for part in spec["partes"] for it in part["items"]):
        # A crossword practice gets one bullet, so its board and clues have room on the first page (creator,
        # 2026-12-07: «Únicamente para la práctica de crucigrama, deja las indicaciones generales así»).
        lines = [f"{lines[0]} {lines[1]}"]
    for line in lines:
        bullet(doc, line)
    blank = para(doc, after=6)
    if len(lines) == 1:
        blank.paragraph_format.line_spacing = Pt(6)   # a crossword's board needs the room
        blank.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    # The practice's «titulo» names the file only: printed over «Parte 1» it says nothing the part's own title does not
    # (creator, 2026-12-07: «no sé que valor tiene ese titulo "atractivos de una región"»).
    if spec.get("caso"):   # refused by case_problems; only a --last-attempt delivery still prints it
        case_box(para(doc, f"**Caso:** {spec['caso']}", after=8))

    lines_before = False   # the previous item ended with answer lines: the next block leaves air after them
    table_before = False   # the previous item ended with a table: the next part heading leaves the same air
    for part in spec["partes"]:
        # After answer lines or a table, a part heading gets the same air (Beta 2026-11-02: «no veo el suficiente aire
        # entre la tabla y el titulo de "Parte 3"»).
        keep(para(doc, part["titulo"], bold=True, size=14, before=a(LINES_AIR, 12) if lines_before or table_before
                  else a(8), after=a(6)))
        lines_before = table_before = False
        if part.get("caso"):
            # The part's heading, then its case, then its questions, with no title over the case (creator,
            # 2026-12-07: «primero Parte 1, luego el Caso, y finalmente las preguntas … creo que el título del caso
            # sobra»). The case is never split and travels with its part heading and first question block.
            p = keep(case_box(para(doc, f"**Caso:** {part['caso']}", after=8)))
            p.paragraph_format.keep_together = True
        for c in part.get("casos_grupo", []):
            # Cases per group are refused (group_problems: practices are individual or in pairs); only a --last-attempt
            # delivery still prints them, so nothing the spec carried is lost.
            keep(para(doc, f"Caso del grupo {c['grupo']}: {c['titulo']}", bold=True, before=6, after=4))
            p = case_box(para(doc, c["caso"], after=8))
            p.paragraph_format.keep_together = True
        if part.get("consigna"):
            # Directions for every item of the part, under its heading and case, never inside one item (Beta
            # 2026-11-02: «Si hay instrucciones generales, no deberían ir como parte de un ítem en particular»).
            keep(para(doc, part["consigna"], before=a(2), after=0))
        for item in part["items"]:
            entries = item.get("lista") or item.get("temas_asignados") or []
            # Real air (12 pt) between the text and the table under it (user, 2026-10-12).
            words = item.get("palabras", [])
            keep(para(doc, f"{item_label(part, item)}{statement(item)}", before=a(LINES_AIR, 12) if lines_before else a(8),
                      after=a(6) if entries else a(TABLE_AIR, 8)))
            if words:
                word_box(doc, words)
            for n, text in enumerate(entries, 1):
                # Numbered list the student sorts into the table below (by number).
                p = para(doc, f"{n}. {text}", align=L, after=a(TABLE_AIR, 8) if n == len(entries) else 2)
                keep(p)
                p.paragraph_format.left_indent = Inches(0.3)
            if item.get("correspondencia"):
                pairs = item["correspondencia"]
                if last_attempt:
                    # The third attempt always delivers: the «asocie» way out applied by itself, the first 5 pairs
                    # (the rule problem already went to the creator with the gate's report).
                    pairs = pairs[:len(SYMBOLS)]
                item["respuesta"] = correspondence_table(doc, pairs)
            elif item.get("opciones"):
                options_row(doc, item["opciones"])
            elif item.get("tabla"):
                table = item["tabla"]   # a sorting table with fewer cells than entries: check_practice refuses it
                high = row_height(table)
                if high:
                    # The room to write in each row follows the air, never under MIN_ROW_HEIGHT inches.
                    table = dict(table, alto_fila=max(min(high, MIN_ROW_HEIGHT), round(high * air, 2)))
                answer_table(doc, table)
            elif puzzle_kind(item) == "crucigrama":
                # Handed already made: the grid with its clue numbers, then the clues (word_puzzles.py).
                # The clues in two columns, then the whole board centred under them, kept together on one page
                # (creator, 2026-12-07).
                word_puzzles.crossword_clues(doc, puzzles[item["id"]])
                word_puzzles.crossword_grid(doc, puzzles[item["id"]], scale=search_scale)
            elif puzzle_kind(item) == "sopa_letras":
                # The grid, then the words to find in the bordered word box.
                words = [s.strip().upper() for s in item["sopa_letras"]]
                if puzzle_layout.get(item["id"]) == BESIDE \
                        and word_puzzles.beside_cell(puzzles[item["id"]], words, search_scale):
                    # Only when the grid centred with its words below does not fit (build_fitted).
                    word_puzzles.word_search_beside(doc, puzzles[item["id"]], words, search_scale)
                else:
                    word_puzzles.word_search_grid(doc, puzzles[item["id"]], scale=search_scale)
                    keep(para(doc, "**Palabras para buscar:**", align=L, before=TABLE_AIR, after=TABLE_AIR))
                    word_box(doc, words)
            elif figure_kind(item):
                # Printed already made; the student completes the numbered blanks (word_figures_practice.py).
                word_figures_practice.draw(doc, figures[item["id"]], False, para, answer_table, air)
            elif item.get("construir") and not item.get("lineas"):
                build_space(doc, item["construir"])
            elif item.get("sin_escritura"):
                pass
            else:
                if item.get("rotulo_lineas"):
                    # What goes on the lines, right above them, when a list or more directions stand in between.
                    keep(para(doc, item["rotulo_lineas"], align=L, before=a(8), after=0))
                answer_lines(doc, item.get("lineas", 3), before=a(10, 8))
            lines_before = written(item) and not (item.get("construir") and not item.get("lineas"))
            table_before = not written(item) and not item.get("sin_escritura")

    new_page(doc, "Rúbricas", bold=True, size=14, align=C, after=8)
    rubric_table(doc, list(rubric_rows(spec, puzzles)), total)

    # «Página X | Y» like the exams: it counts the practice and the rubric; the answers are the teacher's,
    # in their own section without numbering (creator, 2026-10-13).
    page_bar(doc.sections[0])
    teacher = doc.add_section(WD_SECTION.NEW_PAGE)
    empty_footer(teacher)
    para(doc, "Respuestas correctas", bold=True, size=14, align=C, after=8)
    for part in spec["partes"]:
        if part.get("casos_grupo"):
            # Refused by group_problems; only a --last-attempt delivery prints these blocks.
            for c in part["casos_grupo"]:
                para(doc, f"Grupo {c['grupo']}: {c['titulo']}", bold=True, before=10, after=2)
                for item in part["items"]:
                    label = item_label(part, item) or f"**{part['titulo'].split(' – ')[0]}.** "
                    para(doc, f"{label}{item['pregunta']}", before=6, after=2)
                    answer_block(doc, c["respuestas"][item["id"]])
            continue
        for item in part["items"]:
            # On the teacher's page a lone item is named by its part, so each answer is easy to find.
            label = item_label(part, item) or f"**{part['titulo'].split(' – ')[0]}.** "
            para(doc, f"{label}{item['pregunta']}", before=8,
                 after=TABLE_AIR if puzzle_kind(item) or figure_kind(item) else 2)
            if figure_kind(item):
                # The figure with every blank filled, then the answers by blank number.
                figure = figures[item["id"]]
                word_figures_practice.draw(doc, figure, True, para, answer_table)
                gap = para(doc, after=0)   # exactly TABLE_AIR points between the figure and the list
                gap.paragraph_format.line_spacing = Pt(TABLE_AIR)
                gap.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
                answer_block(doc, figure["respuestas"])
                continue
            if puzzle_kind(item):
                # The solved grid, then where each word goes (word_puzzles.py).
                puzzle = puzzles[item["id"]]
                if puzzle_kind(item) == "crucigrama":
                    word_puzzles.crossword_grid(doc, puzzle, solved=True, size=word_puzzles.ANSWER_CELL)
                    lines = word_puzzles.crossword_answer_lines(puzzle)
                else:
                    word_puzzles.word_search_grid(doc, puzzle, solved=True)
                    lines = word_puzzles.word_search_answer_lines(puzzle)
                gap = para(doc, after=0)   # exactly TABLE_AIR points between the grid and the list
                gap.paragraph_format.line_spacing = Pt(TABLE_AIR)
                gap.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
                answer_block(doc, lines)
                continue
            if item.get("temas_asignados"):
                # One answer per topic handed out, named by its topic (creator, 2026-12-07: the answers page never says
                # only «depende del tema»).
                answer_block(doc, [f"{t}: {a}" for t, a in zip(item["temas_asignados"], item["respuesta"])])
                continue
            answer_block(doc, item["respuesta"])
    doc.core_properties.title = f"Práctica {spec['numero']} - {spec['titulo']}"
    center_all(doc)
    import topic
    topic.refuse_material_output(out)   # the delivery gate: deliver.py copies it
    doc.save(out)
    spanish(out)   # every language mark in Spanish (creator rule, 2026-10-15)
    apply(out, "practica")   # plugin version and document kind (spec S6)


LONE_FILL = 0.5   # a last page holding one exercise and less than this share of content is wasted


PUZZLE_OF = {"crucigrama": "del crucigrama", "sopa_letras": "de la sopa de letras"}


def reordered(spec, at, later):
    """A copy of the spec with part `later` moved right before part `at`, and every part renumbered in its new order:
    «Parte N» in its title, «N.M.» in its items' ids and in the group answers keyed by them. Each item keeps its old id
    in «_was»."""
    trial = json.loads(json.dumps(spec))
    parts = trial["partes"]
    parts.insert(at, parts.pop(later))
    for n, part in enumerate(parts, 1):
        part["titulo"] = re.sub(r"^Parte\s+\d+", f"Parte {n}", part["titulo"])
        renamed = {}
        for item in part["items"]:
            item["_was"] = item["id"]
            item["id"] = re.sub(r"^\d+", str(n), item["id"])
            renamed[item["_was"]] = item["id"]
        for case in part.get("casos_grupo", []):
            case["respuestas"] = {renamed.get(k, k): v for k, v in (case.get("respuestas") or {}).items()}
    return trial


def lone_exercise(fills, starts):
    """The id of the one exercise alone on the practice's last page when that page is under LONE_FILL, else None.
    `fills` and `starts` are check_pages.check's pages and POS."""
    pages = [n for n, (_, section) in enumerate(fills, 1) if section == "práctica"]
    if len(pages) < 2 or fills[pages[-1] - 1][0] >= LONE_FILL:
        return None
    on_page = [(y, label) for page, y, label in starts if page == pages[-1]]
    if not on_page or min(on_page)[0] > 2:
        return None   # lines of an earlier exercise open the page: it is not alone
    labels = [label for _, label in on_page]
    items = [m.group(1) for m in (re.match(r"(\d+\.\d+\.)", x) for x in labels) if m]
    others = [x for x in labels if not re.match(r"\d+\.\d+\.|Parte \d+", x)]   # a part heading may come with it
    return items[0] if len(items) == 1 and not others else None


def build_fitted(spec, out, last_attempt=False):
    """Build the practice so its pages pass check_pages, changing only the layout, never the content: first the air
    (AIRS), with the room to write in table rows. No table or list is ever split nor continued (Beta 2026-11-02:
    «JAMÁS una continuación de tabla así. es aberrante, NUNCA hagas eso!»). A try with one exercise alone on a last
    page under LONE_FILL does not pass either. When nothing passes, nothing is saved and brook is told how to fix it;
    on the last attempt (luffy workflow «Delivery gate») the try with the fewest problems is saved instead and the rule
    problems go to the creator (report_failure.py). Returns the air."""
    import contextlib, io
    import check_pages
    check = check_pages.check
    best = lone = None
    side = Path(out).with_suffix(".fallos.json")
    side.unlink(missing_ok=True)
    if last_attempt and check_practice(spec):
        # Reported once, by the delivery gate's last attempt, together with what the gate finds.
        side.write_text(json.dumps([["Reglas de la práctica", [f"{w}: {why}" for w, why in check_practice(spec)]]],
                                   ensure_ascii=False), encoding="utf-8")
    # Every try shuffles the matching columns the same way, so the document saved is the one the check passed.
    shuffle = random.getstate()

    for air in AIRS:
        random.setstate(shuffle)
        build(json.loads(json.dumps(spec)), out, air, last_attempt)
        with contextlib.redirect_stdout(io.StringIO()):
            fills, problems = check(out, "practica")
        alone = lone_exercise(fills, check_pages.POS)
        last = max(n for n, (_, section) in enumerate(fills, 1) if section == "práctica")
        # A lone exercise on a last page that is also too empty: the fix is the same, remove it.
        if alone and not [q for q in problems if not q.startswith(f"página {last}: solo")]:
            lone = lone or alone
            if best is None:
                best = (len(problems) + 1, problems, air)   # still a try the last attempt can deliver
            continue
        if not problems:
            return air
        if best is None or len(problems) < best[0]:
            best = (len(problems), problems, air)
    if last_attempt:
        # The third attempt: the best try reaches the delivery gate, which delivers it and reports what still fails.
        random.setstate(shuffle)
        build(json.loads(json.dumps(spec)), out, best[2], True)
        return best[2]
    if lone:
        # Beta 2026-11-02: «noto que en varias prácticas queda un solo ejercicio en una hoja desperdiciada, si eso va
        # a pasar prefiero que se suprima ese ejercicio, es un desperdicio total».
        Path(out).unlink(missing_ok=True)
        # way-out: lone
        sys.exit(f"El punto {lone.rstrip('.')} queda solo en la última hoja de la práctica. Sin avisar al docente: "
                 "suprímalo, con su respuesta y su fila de la rúbrica; si es el único punto de su parte, suprima la "
                 "parte. Nunca lo rellene.")
    # A puzzle that is built but does not fit where it starts (its grid and its clues or words are never split) is
    # never moved to the next page: that leaves a hole (creator, 2026-11-26, L87: «La práctica o el examen deben
    # completar ese espacio, ya sea con otro ejercicio o con otra sección, pero nunca por un tema de espacio, deberá
    # dejar un hueco en una página»). First a crossword tries its other grid layouts where it is; then a later part
    # that fits goes before the puzzle's part to fill the space, the parts renumbered in their new order; only as a last
    # resort brook is told the exact number of words that fit, never under word_puzzles.MIN_WORDS (creator, 2026-11-24:
    # «entre 5 y 10 todo es aceptable, pero ni menos ni más»; a crossword, 6 to 10 since 2026-12-07).
    import word_puzzles

    def fits(trial, item, airs, variants=(0,), shrink=False):
        """The air at which `trial` builds with no page problem (the puzzle in one of `variants`), else None. With
        `shrink`, the air also shrinks a word search's cells, never under word_puzzles.SEARCH_MIN_CELL."""
        for v in variants:
            for air in airs:
                random.setstate(shuffle)
                build(json.loads(json.dumps(trial)), out, air, puzzle_layout={item["id"]: v},
                      search_scale=air if shrink else 1.0)
                with contextlib.redirect_stdout(io.StringIO()):
                    fills, problems = check(out, "practica")
                if not problems and not lone_exercise(fills, check_pages.POS):
                    return air
        return None

    puzzles = [item for part in spec["partes"] for item in part["items"] if puzzle_kind(item)]
    variants = {item["id"]: crossword_layouts(item) if puzzle_kind(item) == "crucigrama" else word_search_layouts(item)
                for item in puzzles}
    for item in puzzles:
        # A crossword tries its other grid layouts; a word search, its grid with the words beside it (creator,
        # 2026-12-07: «la opción vertical te la doy como alternativa cuando no entra en la hoja y si cambia a vertical
        # si entra»).
        if len(variants[item["id"]]) > 1:
            airs = AIRS[:CROSSWORD_AIRS] if puzzle_kind(item) == "crucigrama" else AIRS
            air = fits(spec, item, airs, variants[item["id"]][1:])
            if air is not None:
                return air
        if puzzle_kind(item):
            # Only then smaller cells, in any layout, never under the word search's cell before 2026-12-07 (creator,
            # 2026-12-07: «Podrías hacer que cada celda crezca un poco más»; a crossword's cell is the word search's).
            air = fits(spec, item, SEARCH_AIRS[1:], widest_first(item, variants[item["id"]]), True)
            if air is not None:
                return air
    for item in puzzles:
        at = next(k for k, part in enumerate(spec["partes"]) if item in part["items"])
        for later in range(at + 1, len(spec["partes"])):
            trial = reordered(spec, at, later)
            moved = next(t for p_ in trial["partes"] for t in p_["items"] if t["_was"] == item["id"])
            for t in (t for p_ in trial["partes"] for t in p_["items"]):
                del t["_was"]
            air = fits(trial, moved, AIRS, variants[item["id"]])
            if air is not None:
                order = ", ".join(f"«{p_['titulo']}»" for p_ in trial["partes"])
                print(f"Aviso: para no dejar un hueco antes {PUZZLE_OF[puzzle_kind(item)]} del punto "
                      f"{item['id'].rstrip('.')}, la parte «{spec['partes'][later]['titulo']}» va antes que la suya; la "
                      f"práctica quedó en este orden, con sus puntos, su rúbrica y sus respuestas numerados así: {order}. "
                      "Sin avisar al docente: deje la especificación en ese mismo orden.")
                return air
    for item in puzzles:
        kind = puzzle_kind(item)
        n = len(item[kind])
        for k in range(n - 1, word_puzzles.min_words(kind) - 1, -1):
            trial = json.loads(json.dumps(spec))
            cut = next(t for p_ in trial["partes"] for t in p_["items"] if t["id"] == item["id"])
            cut[kind] = cut[kind][:k]
            try:
                grid = (word_puzzles.crossword(cut[kind]) if kind == "crucigrama"
                        else word_puzzles.word_search(cut[kind]))
            except word_puzzles.PuzzleError:
                continue   # those k words cannot be laid out: fewer words may
            # Tries build_fitted also makes with the k words, so the number told always builds.
            if fits(trial, cut, SEARCH_AIRS, widest_first(cut, crossword_layouts(cut)) if kind == "crucigrama" else word_search_layouts(cut),
                    True) is None:
                continue
            Path(out).unlink()
            if kind == "crucigrama":
                # way-out: crosswordfit
                sys.exit(f"El crucigrama del punto {item['id'].rstrip('.')} no entra donde empieza con ninguna forma de "
                         "su cuadrícula ni con otra parte delante que llene el espacio: entran sus primeras "
                         f"{k} de sus {n} palabras (una cuadrícula de {grid.rows} × {grid.cols} casillas con sus "
                         f"pistas). Sin avisar al docente: déjelo con esas {k} palabras, en ese orden, y ajuste su "
                         f"respuesta y su rúbrica (nunca menos de {word_puzzles.MIN_CROSS_WORDS}, con al menos "
                         f"{word_puzzles.MIN_PER_AXIS} horizontales y {word_puzzles.MIN_PER_AXIS} verticales); si sus "
                         "palabras son un "
                         "conjunto que solo funciona completo, pregunte de otra forma que entre con todo su contenido.")
            # way-out: wordsearchfit
            sys.exit(f"La sopa de letras del punto {item['id'].rstrip('.')} no entra donde empieza ni con otra parte "
                     f"delante que llene el espacio: entran sus primeras {k} de sus {n} palabras (una cuadrícula de "
                     f"{grid.side} × {grid.side} casillas). Sin avisar al docente: déjela con esas {k} palabras, en ese "
                     f"orden, y ajuste su respuesta y su rúbrica (nunca menos de {word_puzzles.MIN_WORDS}); si sus "
                     "palabras son un conjunto que solo funciona completo, pregunte de otra forma que entre con todo su "
                     "contenido.")
    # A table that does not fit whole: brook cuts it to the rows that fit, unless they are a set that only works
    # complete (creator, 2026-11-02: «siempre sea recortar la primera opción (con excepciones como la de SCAMPER …)»).
    # Nothing is saved.
    for part in spec["partes"]:
        for item in part["items"]:
            n = len((item.get("tabla") or {}).get("filas", []))
            for k in range(n - 1, 1, -1):
                trial = json.loads(json.dumps(spec))
                cut = next(t for p_ in trial["partes"] for t in p_["items"] if t["id"] == item["id"])
                cut["tabla"]["filas"] = cut["tabla"]["filas"][:k]
                if check_practice(trial):
                    continue   # those rows break a rule (an ordering table with fewer cells than its list): no fit
                random.setstate(shuffle)
                build(trial, out, 1.0)
                with contextlib.redirect_stdout(io.StringIO()):
                    _, problems = check(out, "practica")
                if not problems:
                    Path(out).unlink()
                    # way-out: rowsfit
                    sys.exit(f"La tabla del punto {item['id'].rstrip('.')} no entra entera donde empieza: entran {k} "
                             f"de sus {n} filas. Sin avisar al docente: recórtela a {k} filas o menos y ajuste su "
                             "respuesta y su rúbrica; si sus filas son un conjunto que solo funciona completo (las letras "
                             "de una técnica, los pasos de un proceso), no la recorte: pregunte de otra forma que entre "
                             "con todo su contenido. Nunca la parta ni la continúe en otra tabla.")
    if puzzles:
        # Nothing fills the space before the puzzle, and not even its five first words fit there: what fills it is
        # content brook writes, never a hole.
        Path(out).unlink(missing_ok=True)
        names = ", ".join(f"{PUZZLE_OF[puzzle_kind(t)]} del punto {t['id'].rstrip('.')}" for t in puzzles)
        # way-out: puzzlegap
        sys.exit(f"La práctica no entra sin huecos: ni otro orden de las partes ni menos palabras (nunca menos de "
                 f"{min(word_puzzles.min_words(puzzle_kind(t)) for t in puzzles)}) dejan sin hueco la página antes {names}. Nunca se pasa el juego a la "
                 "página siguiente dejando un hueco. Sin avisar al docente: use palabras más cortas (y, en un crucigrama, "
                 "pistas más cortas), que achican el juego; si no alcanza, agrande lo que la práctica "
                 "ya tiene con más de lo mismo (una fila más de su tabla, un enunciado más del mismo tipo en la misma "
                 "tarea), solo si vale la pena aprenderlo y la práctica sigue en unos 30 minutos; si tampoco, pregunte de "
                 "otra forma que entre con todo su contenido. Nunca agregue una parte nueva ni una tarea distinta para "
                 "llenar el espacio (creator, 2026-12-07). "
                 "Lo que falla:\n" + "\n".join(f"- {q}" for q in best[1]))
    # Nothing fits: nothing is saved, so a practice with gaps never looks built.
    Path(out).unlink(missing_ok=True)
    # way-out: nofit
    sys.exit("La práctica no entra sin huecos con ningún espacio. Sin avisar al docente: recorte filas o puntos que "
             "sean ejemplos sueltos; si no alcanza, o si son un conjunto que solo funciona completo, pregunte de otra "
             "forma que entre con todo su contenido. Nunca parta ni continúe una tabla. Lo que falla:\n"
             + "\n".join(f"- {q}" for q in best[1]))


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8") as fh:
        build_fitted(json.load(fh), sys.argv[2], "--last-attempt" in sys.argv)
    print(sys.argv[2])
