"""Text rules every profe-nakama document must meet, checked on a finished DOCX or PPTX without opening Office.

Usage: pn content_checks.py <file.docx|file.pptx> ...
Exit code 1 when a rule fails. Rules (creator's quality round, 2026-10-20, and earlier rules they enforce):
- no geographic names (Costa Rican provinces, cantons, districts and towns, regions, well-known cities) in examples,
  titles or card headers (Q8);
- case names a person would write: no «de don/doña X», «de los X», «<objeto> de(l) <lugar>», no redundant size or
  neighbourhood qualifiers, no individualised households, no «La X conectada»/«X inteligente» (Q3, Q19, Q20);
- rubrics: only «Logrado (3 pts)», «En proceso (2 pts)», «No logrado (0 pts)»; «Logrado» says it is correct,
  «No logrado» means nothing done or all wrong, «En proceso» covers every case in between; no repeated item numbers
  (Q4; chopper's pre-round findings);
- tables: a column of single data (a number, a letter, «Sí»/«No») is centred, header included; a scoring table ends
  with a «Total» row (Q21);
- no visible Markdown marks (asterisks, backticks, «#» headings, [links](…)); figure numbers without gaps or repeats;
  no «X no es Y» slogan titles; percentages written «94%», never «94 %»; no glossary section (creator, 2026-10-20);
- exam: a case part worth more than 5 points is reported (2 to 5 unless one very complex case).
Judgement rules (whether an image fits, whether a name sounds human beyond these patterns) stay with chopper.
check(path, scope) takes an optional set of unit hashes (ownership.py): only those paragraphs or slides are read; a
table counts when it holds one of them, the figure numbering when one of them is a caption, and the file name is
left out (what the teacher did is never checked, nota 106.3).
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import text_forms  # noqa: E402  (one reading of the text for every control, creator 2026-11-20)
from text_forms import Reading, fold  # noqa: E402

# ---------------------------------------------------------------- geography (Q8)
# Provinces, cantons and well-known districts/towns of Costa Rica, its regions, and widely known cities elsewhere.
# Names that are also ordinary words or common surnames in a teaching text (Flores, Limón as a fruit, Naranjo, Paraíso,
# La Unión, La Cruz, Cañas, Mora, Belén, Grecia, Atenas, Osa, Dota, Acosta, Carrillo, Jiménez, Alvarado, Central,
# Buenos Aires, Santa Ana…) are left out: they would raise false alarms. Chopper still reads for them.
PLACES = [
    # provinces
    "San José", "Alajuela", "Cartago", "Heredia", "Guanacaste", "Puntarenas", "Limón",
    # cantons
    "Escazú", "Desamparados", "Puriscal", "Tarrazú", "Aserrí", "Goicoechea", "Alajuelita", "Vázquez de Coronado",
    "Coronado", "Tibás", "Moravia", "Montes de Oca", "Turrubares", "Curridabat", "Pérez Zeledón", "León Cortés",
    "San Ramón", "Palmares", "Poás", "Orotina", "San Carlos", "Zarcero", "Sarchí", "Upala", "Los Chiles", "Guatuso",
    "Río Cuarto", "Turrialba", "Oreamuno", "El Guarco", "Paraíso de Cartago", "Barva", "Santo Domingo de Heredia",
    "San Isidro de Heredia", "San Pablo de Heredia", "Sarapiquí", "Liberia", "Nicoya", "Santa Cruz", "Bagaces",
    "Abangares", "Tilarán", "Nandayure", "Hojancha", "Esparza", "Montes de Oro", "Quepos", "Golfito", "Coto Brus",
    "Parrita", "Corredores", "Garabito", "Pococí", "Siquirres", "Talamanca", "Matina", "Guácimo",
    # districts, towns and places people name
    "Pavas", "Hatillo", "Zapote", "San Pedro de Montes de Oca", "Sabanilla", "Guadalupe", "Tres Ríos", "Ciudad Quesada",
    "Monteverde", "Puerto Viejo", "Tamarindo", "Jacó", "Manuel Antonio", "Tortuguero", "Fortuna", "La Fortuna",
    "Sámara", "Nosara", "Cahuita", "Uvita", "Dominical", "Montezuma", "Santa Teresa", "Playas del Coco", "Golfo de Nicoya",
    "Puerto Jiménez", "San Vito", "Ciudad Neily", "Guápiles", "Rohrmoser", "Santa Ana de San José", "Lindora", "Barrio Amón",
    "Barrio Escalante", "Paso Ancho", "San Francisco de Dos Ríos", "Moravia", "Cariari", "Atenas de Alajuela",
    # regions
    "Valle Central", "Gran Área Metropolitana", "Zona Norte", "Zona Sur", "Pacífico Central", "Pacífico Norte",
    "Pacífico Sur", "Caribe Sur", "Caribe Norte", "Huetar Norte", "Huetar Caribe", "Región Chorotega", "Región Brunca",
    # cities elsewhere
    "Managua", "Tegucigalpa", "San Salvador", "Ciudad de Guatemala", "Ciudad de Panamá", "Bogotá", "Medellín", "Caracas",
    "Quito", "Lima", "Santiago de Chile", "Ciudad de México", "Guadalajara", "Monterrey", "La Habana", "Miami", "Nueva York",
    "Los Ángeles", "Chicago", "Toronto", "Madrid", "Barcelona", "Londres", "París", "Berlín", "Roma", "Tokio", "Pekín",
    "Shanghái", "Seúl", "Sídney", "Montevideo", "Asunción", "La Paz", "Sao Paulo", "São Paulo", "Río de Janeiro",
]
SKIP_PREFIXES = ("colegio", "liceo", "ctp", "escuela ", "instituto ")   # the teacher's school is given data, not an example
# The school's name may also come after a label («Centro educativo: Colegio … de Pavas»): it runs to the end of
# its sentence (Beta 2026-11-02, the plan was rejected for the school's own name).
_SCHOOL_RX = re.compile(r"(?<!\w)(?:colegio|liceo|ctp|escuela|instituto)\b[^.;]*", re.I)
# A place is found in any spelling (accents or none, capitals, spaces, line breaks: creator, 2026-11-20). The names
# that are also ordinary words in lower case («limón», «la fortuna», «las pavas», «tres ríos», «la zona norte») count
# only as the place is written, with its capitals: «Jugo de limón» is not Limón.
AMBIGUOUS_PLACES = {
    "limon", "lima", "fortuna", "la fortuna", "roma", "guadalupe", "coronado", "sabanilla", "zapote", "hatillo",
    "pavas", "desamparados", "palmares", "corredores", "tamarindo", "uvita", "dominical", "asuncion", "la paz",
    "los angeles", "tres rios", "paso ancho", "montes de oro", "zona norte", "zona sur", "pacifico central",
    "pacifico norte", "pacifico sur", "caribe sur", "caribe norte", "valle central", "santa teresa", "montezuma",
    "esparza", "san pablo de heredia", "paraiso de cartago"}
_PLACE_FORMS = {fold(p, keep_case=True): fold(p) for p in PLACES}
_PLACE_RX = re.compile(r"(?<!\w)(" + "|".join(sorted((re.escape(p) for p in _PLACE_FORMS), key=len, reverse=True))
                       + r")(?!\w)", re.I)
_PLACE_CASE = {low: cased for cased, low in _PLACE_FORMS.items()}


def geography(texts, subject=()):
    """subject: the places the outcome itself teaches (creator, 2026-12-07: a topic that is the outcome's own subject,
    such as the regions of Costa Rica in tourism, is the exception to «no geographic names»)."""
    allowed = {fold(p) for p in subject}
    out = []
    for t in texts:
        r = Reading(t, keep_case=True)
        if r.text.lower().startswith(SKIP_PREFIXES):
            continue
        schools = [m.span() for m in _SCHOOL_RX.finditer(r.text)]
        for m in _PLACE_RX.finditer(r.text):
            if any(a <= m.start() < b for a, b in schools):
                continue
            low = m.group(1).lower()
            # A subject place in any of its forms: «Pacífico Central» inside «Región Pacífico Central», and «Región
            # Chorotega» when the list says «Chorotega» (whole words only).
            if any(re.search(rf"(?<!\w){re.escape(a)}(?!\w)", fold(low)) or
                   re.search(rf"(?<!\w){re.escape(fold(low))}(?!\w)", a) for a in allowed):
                continue
            if low in AMBIGUOUS_PLACES and m.group(1) != _PLACE_CASE[low] and not m.group(1).isupper():
                continue
            if low == "limon" and re.match(r" (?:mandarina|dulce|criollo|persa|agrio|real)(?!\w)", r.text[m.end():], re.I):
                continue   # a kind of lemon («Limón Mandarina»), not the province
            out.append(f"zona geográfica «{r.quote(m)}» en «{_short(t)}»: no se mencionan ciudades, cantones ni regiones")
    return out


def _short(t, n=70):
    t = " ".join(t.split())
    return t if len(t) <= n else t[:n - 1] + "…"


# ---------------------------------------------------------------- writing marks
def percent_space(texts):
    out = []
    for t in texts:
        r = Reading(t)   # every kind of space (non-breaking, thin, tab, line break, several) is one space
        for m in re.finditer(r"(\d+(?:[.,]\d+)?) %", r.text):
            out.append(f"porcentaje con espacio «{r.quote(m)}»: se escribe «{m.group(1)}%»")
    return out


_MD = [(re.compile(r"(?<![\w*])\*{1,3}[^\s*][^*\n]*?\*{1,3}(?![\w*])"), "asteriscos"),
       (re.compile(r"(?<![\w_])_{1,3}[^\s_][^_\n]*?_{1,3}(?![\w_])"), "guiones bajos"),
       (re.compile(r"~~[^~\n]+~~"), "tildes de tachado"),
       (re.compile(r"`[^`\n]+`"), "acentos graves"),
       # «# - Inversionistas» and «* - Confidencialidad» are a matching item's symbols (practice_docx.SYMBOLS)
       (re.compile(r"^\s*#{1,6}\s+(?!-\s)\S", re.M), "almohadillas de título"),
       (re.compile(r"^\s*\*\s+(?!-\s)\S", re.M), "asterisco de lista"),
       (re.compile(r"\[[^\]\n]+\]\([^)\n]+\)"), "enlace en formato Markdown")]


def markdown(texts):
    out = []
    for t in texts:
        t = "".join(c for c in t if c not in text_forms._INVISIBLE)   # an invisible character never hides a mark
        for rx, what in _MD:
            m = rx.search(t)
            if m:
                out.append(f"marcas de Markdown visibles ({what}): «{_short(m.group(0), 50)}»")
    return out


def final_periods(paragraphs):
    """Slide sentences that end with a final period (creator, 2026-12-02: «evitaramos que las oraciones tuviesen el
    "punto final" … El punto y seguido claramente si funciona, pero el punto final es totalmente innecesario»).
    paragraphs: [(slide number, text)], each a whole text (text_forms.whole_texts). The rule is text_forms.final_period,
    the one the engine applies when it removes the period by itself (pptx_engine, Sl.finalize); this check is only the
    gate's backstop."""
    out = []
    for n, t in paragraphs:
        t = " ".join(t.split())
        if text_forms.final_period(t) is not None:
            out.append(f"oración con punto final (diapositiva {n}): «{_short(t, 60)}»: en una diapositiva la "
                       "última oración va sin punto")
    return out


_FIGURE = re.compile(rf"(?:figura|fig\.?|imagen|ilustracion) ?({text_forms.INTEGER}|[ivxl]+) ?[.:)-]")


def figure_number(text):
    """The number of a caption («Figura 1.», «FIGURA 1:», «Figura uno.», «Fig. 1 –», «FIGURA III.», «Imagen 3.»), or
    None."""
    m = _FIGURE.match(fold(text))
    if not m:
        return None
    n = text_forms.number_value(m.group(1))
    return n if n is not None else text_forms.roman_value(m.group(1))


def figure_numbers(texts):
    nums = [n for n in map(figure_number, texts) if n is not None]
    out = []
    seen = set()
    for n in nums:
        if n in seen:
            out.append(f"el número de la Figura {n} se repite")
        seen.add(n)
    if nums:
        for n in range(1, max(nums) + 1):
            if n not in seen:
                out.append(f"falta la Figura {n}: la numeración salta")
    return out


# On the folded text: «X no es Y» with its synonyms («no significa», «no equivale a», «no siempre es»), «No es lo mismo
# X que Y», «X ≠ Y» and «X, no Y».
_SLOGAN = re.compile(r"^[^¿?]*\S no (?:siempre )?(?:es|son|significan?|equivalen?|implican?) (?:lo mismo que |igual a )?\S"
                     r"|^no (?:es|son) (?:lo mismo|igual)|^[^¿?,]+, no [^,]+$|^[^¿?:]+: no \S"
                     r"|^mas que [^,]+, \S|^no todo (?:es|son|lo que) ")


def slogan_titles(titles):
    return [f"título con forma de eslogan («X no es Y»): «{_short(t)}»" for t in titles if _SLOGAN.search(fold(t)) or "≠" in t]


# A glossary heading in any of its names: «Glosario…», «Vocabulario…», «Diccionario…», «Términos/Palabras/Conceptos
# clave…», with a short complement («Glosario técnico de redes») and no sentence after it.
_GLOSSARY = re.compile(r"(?:glosario|vocabulario|diccionario|(?:terminos|palabras|conceptos) clave)"
                       r"(?: (?:breve|basico|tecnico|clave|de terminos))?(?: (?:de|del|de la|de las|de los) \w+)? ?[.:]?")


def glossary(texts):
    return ["el documento tiene una sección «Glosario»: el glosario está prohibido" for t in texts
            if _GLOSSARY.fullmatch(fold(t))]


# ---------------------------------------------------------------- other documents (nota 73)
# Creator, 2026-11-19: «nunca debe mencionar la antología ni el resumen ni NADA! Nada le asegura al docente que le vaya
# a entregar alguno de esos documentos». «Antología» is the document's own name, never a common word; «resumen»,
# «presentación» or «cuestionario» are common words, so only the rule covers them. «El libro de la unidad» is the
# Antología under another name (the practice's default directions said it until 2026-12-01).
_OTHER_DOC = re.compile(r"\bantologias?\b|\blibro de (la|esta) unidad\b")


def other_documents(texts):
    return [f"menciona otro documento del plugin (la Antología): «{_short(t)}»" for t in texts
            if _OTHER_DOC.search(fold(t))]


# ---------------------------------------------------------------- presentation time (nota 75)
# Creator, 2026-11-19: «el tiempo de exposición debe ser 5 o 10 minutos segun lo que se pida, no más, no menos. para
# prácticas usualmente 5 minutos debería bastar, para proyectos 10 minutos es suficiente». Only a time attached to the
# act of presenting counts: «presenten en 2 minutos», «una exposición de 15 minutos», «tiempo de exposición: 3
# minutos», «3 minutos para exponer». Other times pass: reading, preparing, the whole practice, a case's own data
# («el caso presenta una cafetería donde cada pedido tarda 15 minutos»: «presenta» there means «shows»).
_NUM_WORDS = {"un": 1, "uno": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7, "ocho": 8,
              "nueve": 9, "diez": 10, "once": 11, "doce": 12, "trece": 13, "catorce": 14, "quince": 15,
              "dieciseis": 16, "diecisiete": 17, "dieciocho": 18, "diecinueve": 19, "veinte": 20, "veinticinco": 25,
              "treinta": 30, "cuarenta": 40, "sesenta": 60, "media": 0.5}
_N = r"(?:\d+(?:[.,]\d+)?|" + "|".join(sorted(_NUM_WORDS, key=len, reverse=True)) + r")"
_SPAN = (rf"(?P<span>(?:(?:de|entre)\s+)?{_N}(?:\s*(?:a|y|o|-)\s*{_N})?\s*"
         r"(?:minutos?|min\b\.?|horas?|segundos?)(?:\s+y\s+medio)?)")
_LINK = (r"(?:(?:en|durante|de|por|con|hasta|un maximo de|como maximo|maximo)\s+(?:un\s+maximo\s+de\s+|unos\s+|"
         r"apenas\s+)?|(?=entre\s))")
# a verb or noun of presenting to others, then its time within a short reach (never across a full stop)
_ACT = (r"\b(?:presenten|presente|presentar|presentaran|presentara|presentarlo|presentarla|presentenlo|presentenla|"
        r"expongan|exponga|exponer|expondran|expondra|exponerlo|exponerla|expongalo|expongala|expongamos|"
        r"exposicion(?:es)?|presentacion(?:es)?(?: oral(?:es)?)?)\b")
_AFTER_ACT = re.compile(_ACT + r"[^.;!?]{0,45}?\b" + _LINK + _SPAN)
# «presenta» and «presentan» also mean «shows»: only right before the time («cada grupo presenta en 5 minutos»)
_AFTER_SHOWS = re.compile(r"\b(?:presenta|presentan|expone|exponen)\s+" + _LINK + _SPAN)
_BEFORE_ACT = re.compile(_SPAN + r"\s+(?:mas\s+)?(?:para|de)\s+(?:la\s+|su\s+|cada\s+)?"
                         r"(?:presentar|exponer|exposicion|presentacion)\b")
_TIME_OF = re.compile(r"\btiempo\s+(?:de|para)\s+(?:la\s+)?(?:exposicion|presentacion|exponer|presentar)\b"
                      r"[^.;!?]{0,20}?" + _SPAN)
_NOT_ORAL = re.compile(r"\b(?:prepar|elabor|redact|escrib|disen)\w*\s+(?:\w+\s+){0,2}$")
PRESENT_MINUTES = (5, 10)   # a project: the teacher's 5 or 10; a practice: always 5 (creator, 2026-12-08)


def _minutes(span):
    """Every time the span gives, in minutes ([3, 5] for «de 3 a 5 minutos»)."""
    unit = 60 if re.search(r"\bhoras?\b", span) else 1 / 60 if re.search(r"\bsegundos?\b", span) else 1
    half = 0.5 if re.search(r"\by\s+medio\b", span) else 0
    out = []
    for n in re.findall(_N, span):
        v = float(n.replace(",", ".")) if n[0].isdigit() else _NUM_WORDS[n]
        out.append(v * unit)
    if out:
        out[-1] += half
    return out


def presentation_time(texts, allowed=PRESENT_MINUTES):
    """Every time attached to presenting is one of «allowed» and the same all through the document: the program writes
    the time (practice_docx.PRESENTATION_TIME, project_docx «minutos_exposicion»), so a different one in the AI's text
    contradicts it."""
    out, seen = [], None
    for t in texts:
        text = fold(t)
        spans = []
        for rx in (_AFTER_ACT, _AFTER_SHOWS, _BEFORE_ACT, _TIME_OF):
            for m in rx.finditer(text):
                if rx is _AFTER_ACT and _NOT_ORAL.search(text[:m.start()]):
                    continue   # «prepare su exposición en 15 minutos»: preparing, not presenting
                if rx is _AFTER_ACT and re.search(r"\bpor escrito\b", m.group(0)):
                    continue   # «presenten sus respuestas por escrito en 30 minutos»: written, not presented
                spans.append((m.start("span"), m.group("span")))
        for _, span in sorted(dict(spans).items()):
            values = _minutes(span)
            if len(values) > 1 or values[0] not in allowed:   # a range is not one time: «de 5 a 10» holds 7
                rule = ("en una práctica la exposición lleva siempre 5 minutos" if allowed == (5,) else
                        "una exposición lleva 5 o 10 minutos, según lo que se pida")
                out.append(f"tiempo de exposición de «{span.strip()}»: {rule}, nunca otro tiempo ni un rango "
                           f"(«{_short(t)}»)")
                return out
            if seen is not None and values[0] != seen[0]:
                out.append(f"tiempo de exposición de «{seen[1]}» y de «{span.strip()}» en el mismo documento: una "
                           f"exposición tiene un solo tiempo, el que escribe el programa; quite el otro («{_short(t)}»)")
                return out
            seen = seen or (values[0], span.strip())
    return out


# ---------------------------------------------------------------- case names (Q3, Q19, Q20)
# On the name folded with its capitals kept (text_forms: no accents, single spaces).
_ART = r"(?:El|La|Los|Las|Un|Una)"
CASE_RULES = [
    (re.compile(r"\bde (don|dona)\b", re.I), "«de don/doña X»: nombre el lugar o el caso, sin personajes"),
    (re.compile(r"\bde l[oa]s [A-Z]"), "«de los X» (una familia por su apellido)"),
    (re.compile(rf"^{_ART}\s+\S+\s+(del|de la|de las|de los|de el|de un|de una)\s", re.I),
     "«<objeto> de(l) <lugar>»: un docente escribe el lugar mismo («Hostal», «Agencia de viajes»)"),
    (re.compile(r"\b(de barrio|del barrio|del vecindario|de la esquina|pequen[oa]s?|pequenit[oa]s?|chiquit[oa]s?|"
                r"grandes?|median[oa]s?|familiar|"
                r"del pueblo)\b", re.I),
     "calificativo de más (tamaño, barrio): solo el lugar («Pulpería», «Gimnasio»)"),
    (re.compile(r"\bsala de belleza\b", re.I), "en Costa Rica se dice «Salón de belleza»"),
    (re.compile(r"\b(familia|casa|hogar|vivienda|apartamento|departamento|residencia)\b\s+(con|de)\b(?! huespedes)",
                re.I),
     "hogar individualizado: si el caso es una casa, es «Una casa», sin describir a quién vive en ella"),
    (re.compile(r"\b(conectad[oa]s?|inteligentes?)[\W_]*$|\bmisterios? del?\b|\bdetectives?\b", re.I),
     "título típico de IA"),
]


def case_names(names):
    out = []
    for n in names:
        folded = fold(n, keep_case=True)
        for rx, why in CASE_RULES:
            if rx.search(folded):
                out.append(f"nombre de caso «{_short(n)}»: {why}")
    return out


def title_from_filename(path):
    m = re.match(r"(?:Práctica \d+ RA\d+|Proyecto Grupo \d+) - (.+)$", Path(path).stem)
    return m.group(1) if m else None


# ---------------------------------------------------------------- exam
def exam_cases(texts):
    out = []
    for t in texts:
        # any name of a case part («Resolución de caso», «Análisis de casos», «Casos»), points in any spelling
        m = re.match(rf"([ivxl]+|{text_forms.ORDINAL}) parte ?[.:-] ?(.*?) ?[(:] ?(\d+|{text_forms.INTEGER}) ?"
                     r"(?:pts?|puntos?)\.? ?\)?", fold(t))
        n = text_forms.number_value(m.group(3)) if m else None
        if m and re.search(r"(?<!\w)(?:casos?|situacion(?:es)? problemas?)(?!\w)", m.group(2)) and n and n > 5:
            out.append(f"la {m.group(1).upper()} Parte (casos) vale {n} puntos: un caso vale de 2 a 5, "
                       "salvo un único caso muy complejo")
    return out


# ---------------------------------------------------------------- tables (Q4, Q21)
LEVELS = ["Logrado (3 pts)", "En proceso (2 pts)", "No logrado (0 pts)"]
WORD_LEVELS = ["Logrado (1 pt)", "No logrado (0 pts)"]   # a crossword's rubric: one row per word (practice_docx.LEVELS)
# On the folded text (text_forms): «correctamente» but never «incorrectamente» nor «no correctamente».
_CORRECT = re.compile(r"(?<!no )(?<!\w)correct|sin errores?")
_NONE = re.compile(r"\bningun[oa]?\b|\bnada\b|errone|incorrect|\bno (\w+)\b")
_SOME_NOT_NONE = re.compile(rf"(?!cero\b){text_forms.NUMBER}[^.]*\bo (?:menos|ningun[oa]?)\b"
                            rf"|\b(?:solo|solamente|unicamente|apenas) {text_forms.NUMBER}")
_COUNT = re.compile(rf"(?:l[oa]s|sus) ({text_forms.PLURAL_NUMBER})|({text_forms.PLURAL_NUMBER}) de (?:l[oa]s )?\2(?!\w)")
_POINTS = re.compile(r"\( ?\d+ ?(?:pts?|puntos?)\.? ?\)")
_LEVEL_WORDS = re.compile(r"logrado|en proceso|inicial|excelente|bueno|regular|destacado|satisfactorio|insuficiente|"
                          r"deficiente|intermedio|avanzado|basico")


def _norm_level(t):
    return " ".join(t.replace("puntos", "pts").replace("punto", "pt").split())


def is_rubric_head(head):
    """A rubric's first row: it names «Logrado», or two of its columns give points («Excelente (3 pts)»)."""
    folded = [fold(h) for h in head]
    return any("logrado" in h for h in folded) or sum(bool(_POINTS.search(h)) for h in folded) >= 2


def _cell_texts(row):
    seen, out = set(), []
    for c in row.cells:   # merged cells repeat in python-docx
        if id(c._tc) in seen:
            continue
        seen.add(id(c._tc))
        out.append(c)
    return out


def _rubric(table, out):
    rows = list(table.rows)
    head = [c.text.strip() for c in _cell_texts(rows[0])]
    levels = [h for h in head if _LEVEL_WORDS.search(fold(h)) or _POINTS.search(fold(h))]
    aspects = [_cell_texts(r)[0].text.strip() for r in rows[1:]]
    aspects = [a for a in aspects if a and not fold(a).startswith("total")]
    if ([_norm_level(h) for h in levels] == WORD_LEVELS and aspects
            and all(re.search(r"\d+ (horizontal|vertical)$", a) for a in aspects)):
        # A crossword's rubric: one row per word of the crossword, right or wrong (creator, 2026-12-07: «cada acierto
        # debe valer 1pto, y solo habrá logrado y no logrado»). Any other rubric keeps the three levels.
        return
    if [_norm_level(h) for h in levels] != LEVELS:
        out.append("la rúbrica tiene los niveles «" + " | ".join(levels) + "»; los únicos niveles son «Logrado (3 pts)», "
                   "«En proceso (2 pts)» y «No logrado (0 pts)»")
        return
    col = {h: head.index(h) for h in levels}
    numbers = {}
    for r in rows[1:]:
        cells = [c.text.strip() for c in _cell_texts(r)]
        if not cells or fold(cells[0]).startswith("total") or len(cells) < len(head):
            continue
        # «1.1.», «1.1» and «1.1 » are one number; «2.» and «2)» too; «3 ejemplos» is not a number of the rubric
        num = re.match(r"\s*(\d+(?:\.\d+)+)\.?\s|\s*(\d+)[.)]\s", cells[0])
        if num:
            k = (num.group(1) or num.group(2)) + "."
            numbers[k] = numbers.get(k, 0) + 1
        logr, proc, nolo = cells[col[levels[0]]], cells[col[levels[1]]], cells[col[levels[2]]]
        flogr, fproc, fnolo = fold(logr), fold(proc), fold(nolo)
        aspect = _short(cells[0], 40)
        counted = re.search(rf"\d|{text_forms.PLURAL_NUMBER}", flogr)
        if logr and counted and not _CORRECT.search(flogr):
            out.append(f"rúbrica, «{aspect}»: «Logrado» debe decir que todo está bien hecho «correctamente» («{_short(logr, 50)}»)")
        if nolo and (not _NONE.search(fnolo) or _SOME_NOT_NONE.search(fnolo)):
            out.append(f"rúbrica, «{aspect}»: «No logrado» (0 pts) es solo cuando no hace nada de lo pedido o todo es erróneo "
                       f"(«{_short(nolo, 50)}»)")
        total = _COUNT.search(flogr)
        n = text_forms.number_value(total.group(1) or total.group(2)) if total else None
        if isinstance(n, int):
            # «de los 3» / «de los tres» in «En proceso» is the whole, not a count of it
            rest = re.sub(rf"\bde (?:l[oa]s )?({text_forms.NUMBER})",
                          lambda m: "" if text_forms.number_value(m.group(1)) == n else m.group(0), fproc)
            got = [x for x in text_forms.numbers_in(rest) if isinstance(x, int)]
            if n >= 2 and got and (min(got) != 1 or max(got) != n - 1):
                out.append(f"rúbrica, «{aspect}»: «En proceso» debe cubrir de 1 a {n - 1} (entre ninguno y los {n}); "
                           f"dice «{_short(proc, 50)}»")
    for k, v in numbers.items():
        if v > 1:
            out.append(f"la numeración «{k}» se repite en la rúbrica")


def _alignment(p):
    a = p.alignment
    if a is None and p.style is not None:
        st = p.style
        while st is not None and a is None:
            a = st.paragraph_format.alignment
            st = st.base_style
    return a


from table_style import is_datum  # noqa: E402  (one definition for the generators and the checks)


def _tables(table, out):
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    rows = list(table.rows)
    if len(rows) < 2:
        return
    head = [c.text.strip() for c in _cell_texts(rows[0])]
    if any(re.fullmatch(r"puntos|puntaje|puntuacion|pts|valor", text_forms.key(h)) for h in head) and \
            not any("logrado" in fold(h) for h in head):
        body_scores = [c.text.strip() for r in rows[1:] for c in _cell_texts(r)[-1:] if c.text.strip()]
        last = next((c.text.strip() for c in _cell_texts(rows[-1]) if c.text.strip()), "")
        if body_scores and not fold(last).startswith("total"):
            out.append(f"la tabla de puntos «{_short(' | '.join(head), 40)}» no termina con una fila «Total» con la suma")
    width = len(head)
    for k in range(width):
        cells = [_cell_texts(r)[k] for r in rows[1:] if len(_cell_texts(r)) == width]
        cells = [c for c in cells if c.text.strip() and not fold(c.text).startswith("total")]
        if len(cells) < 2 or not all(is_datum(c.text) for c in cells):
            continue
        if any(_alignment(p) != WD_ALIGN_PARAGRAPH.CENTER for c in cells for p in c.paragraphs if p.text.strip()):
            out.append(f"la columna «{_short(head[k], 30)}» tiene datos cortos (números, letras, «Sí»/«No») y no está centrada")


def table_rules(doc, scope=None):
    import ownership
    out = []
    tables = [t for t in doc.tables if scope is None or ownership.holds(t._tbl, scope)]
    for t in tables:
        rows = list(t.rows)
        if not rows:
            continue
        if is_rubric_head([c.text for c in rows[0].cells]):
            _rubric(t, out)
        _tables(t, out)
    from docx.oxml.ns import qn
    # creator, 2026-11-02: «en todos los documentos te pido alineacion vertical al centro»
    cells = (doc.element.body.iter(qn("w:tc")) if scope is None else
             (tc for t in tables for tc in t._tbl.iter(qn("w:tc"))))
    from table_style import top_aligned
    loose = [tc for tc in cells if not top_aligned(tc)
             if (tc.find(qn("w:tcPr") + "/" + qn("w:vAlign")) is None
                 or tc.find(qn("w:tcPr") + "/" + qn("w:vAlign")).get(qn("w:val")) != "center")]
    if loose:
        text = "".join(x.text or "" for x in loose[0].iter(qn("w:t"))).strip()
        out.append(f"{len(loose)} celda(s) de tabla sin alineación vertical al centro (la primera: «{text[:40]}»)")
    return out


# ---------------------------------------------------------------- reading documents
# What a source entry of «Fuentes» looks like: a year, a link, «Recuperado de», a publisher or the programme.
_SOURCE = re.compile(r"(?<!\d)(?:19|20)\d\d(?!\d)|https?:|www\.|ir a la fuente|recuperado|editorial|ministerio|"
                     r"programa de estudio|\bmep\b|isbn|\bpp?\.|s\. ?f\.")


def paragraph_text(el):
    """The text of a paragraph as the reader sees it: its runs, and also those inside content controls (w:sdt), smart
    tags, tracked insertions, fields and links; tabs and line breaks as spaces; never deleted text, field codes,
    tab-stop definitions or the text of a text box, which is a paragraph of its own."""
    from docx.oxml.ns import qn
    skip = {qn("w:pPr"), qn("w:rPr"), qn("w:txbxContent"), qn("w:del"), qn("w:instrText"),
            "{http://schemas.openxmlformats.org/markup-compatibility/2006}Fallback"}
    out = []

    def walk(e):
        for c in e:
            if c.tag in skip:
                continue
            if c.tag == qn("w:t"):
                out.append(c.text or "")
            elif c.tag == qn("w:tab"):
                out.append("\t")
            elif c.tag in (qn("w:br"), qn("w:cr")):
                out.append("\n")
            else:
                walk(c)
    walk(el)
    return "".join(out)


def _all_paragraphs(doc, scope=None):
    """The body's paragraphs (tables, content controls and text boxes included) and, for a whole document, those of
    every header and footer."""
    from docx.oxml.ns import qn
    yield from doc.element.body.iter(qn("w:p"))
    if scope is not None:
        return   # a scoped review reads only the plugin's units, which are in the body
    seen = set()
    for sec in doc.sections:
        for part in (sec.header, sec.first_page_header, sec.even_page_header,
                     sec.footer, sec.first_page_footer, sec.even_page_footer):
            if part.is_linked_to_previous or id(part._element) in seen:
                continue
            seen.add(id(part._element))
            yield from part._element.iter(qn("w:p"))


def _docx_items(doc, scope=None):
    """Every paragraph of the body (cells included) as (text, is_title). A title is a heading, or a short bold
    centred line (practice, case and exam titles), or the title of a «CASO» box. With `scope`, only those units."""
    import ownership
    from docx.oxml.ns import qn
    from docx.text.paragraph import Paragraph
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    items = []
    in_sources = False
    for el in _all_paragraphs(doc, scope):
        p = Paragraph(el, doc)
        t = paragraph_text(el)
        if not t.strip():
            continue
        heading = (p.style is not None and p.style.name.lower().startswith(("heading", "title", "título")))
        if t.strip() == "Fuentes":
            in_sources = True   # the sources list publishers and cities: not teaching text
            continue
        if in_sources and not heading and _SOURCE.search(fold(t)):
            continue            # a source entry; anything else after «Fuentes» is read
        in_sources = in_sources and not heading
        if scope is not None and ownership.paragraph_hash(el) not in scope:
            continue
        runs = [r for r in p.runs if r.text.strip()]
        bold = bool(runs) and all(r.bold for r in runs)
        title = heading or (bold and _alignment(p) == WD_ALIGN_PARAGRAPH.CENTER and len(t.split()) <= 10)
        items.append((t, title))
        m = re.match(r"\s*CASO\s+(.+)", t)
        if m:
            items.append((m.group(1).split("\n")[0], "case"))
    return items


CASE_TITLE_SKIP = re.compile(r"^(Práctica|Proyecto|Examen|Rúbrica|Respuestas|Hoja de respuestas|Distribución|Contenido|"
                             r"Fuentes|Resultado de aprendizaje|Parte|Colegio|Liceo|Grupo \d+$|[IVXL]+ Parte|\d+\.)")


def check(path, scope=None, subject_places=()):
    """Every text rule that fails; with `scope` (unit hashes), only in those units; `subject_places`: the places the
    outcome itself teaches, which the geography rule lets through."""
    import ownership
    path = Path(path)
    out = []
    if path.suffix == ".pptx":
        from pptx import Presentation
        from pptx.oxml.ns import qn
        prs = Presentation(str(path))
        texts, titles, paragraphs = [], [], []
        for n, sl in enumerate(prs.slides, 1):
            if scope is not None and ownership.slide_hash(sl) not in scope:
                continue
            for sh in _pptx_shapes(sl.shapes):
                if sh.has_text_frame and sh.text_frame.text.strip():
                    texts.append(sh.text_frame.text)
                    paragraphs += [(n, t) for t in text_forms.whole_texts(sh.text_frame._txBody) if t.strip()]
                    if sh.name.startswith("Título"):
                        titles.append(sh.text_frame.text.replace("\n", " "))
                if getattr(sh, "has_chart", False) and sh.has_chart:   # the chart's own part (text_forms.chart_values)
                    space = sh.chart._chartSpace
                    paragraphs += [(n, t) for body in space.iter(qn("c:rich"), qn("c:txPr"))
                                   for t in text_forms.whole_texts(body)]
                    paragraphs += [(n, v.text or "") for v in text_forms.chart_values(space)]
                if getattr(sh, "has_table", False) and sh.has_table:
                    paragraphs += [(n, t) for row in sh.table.rows for cell in row.cells
                                   for t in text_forms.whole_texts(cell.text_frame._txBody) if t.strip()]
        out += slogan_titles(titles)
        out += case_names([t for t in titles if t.startswith("Ejemplo:")])
        out += final_periods(paragraphs)
    else:
        from docx import Document
        doc = Document(str(path))
        items = _docx_items(doc, scope)
        texts = [t for t, _ in items]
        titles = [t for t, k in items if k is True]
        book = any(p.style is not None and p.style.name.lower().startswith("heading") for p in doc.paragraphs)
        cases = [t for t, k in items if k == "case"]
        if not book:   # in the Antología and the summary, bold centred lines are card titles; cases are the «CASO» boxes
            cases += [t for t in titles if not CASE_TITLE_SKIP.match(t.strip())]
        name = title_from_filename(path) if scope is None else None
        if name:
            cases.append(name)
        out += slogan_titles(titles)
        out += case_names(dict.fromkeys(cases))
        if scope is None:
            out += figure_numbers(texts)
        elif any(figure_number(t) is not None for t in texts):   # a caption of these units: the whole numbering
            out += figure_numbers([t for t, _ in _docx_items(doc)])
        out += glossary(texts)
        out += exam_cases(texts)
        out += table_rules(doc, scope)
        name and texts.append(name)
    out += geography(texts, subject_places)
    stem = fold(path.stem)
    # the Antología names itself; the plan is the teacher's document, never a student's (nota 73)
    if "antologia" not in stem and "plan de practica pedagogica" not in stem:
        out += other_documents(texts)
    if stem.startswith("practica"):
        out += presentation_time(texts, (5,))
    elif stem.startswith("proyecto"):
        out += presentation_time(texts)
    out += percent_space(texts)
    out += markdown(texts)
    return list(dict.fromkeys(out))


def _pptx_shapes(shapes):
    for sh in shapes:
        if sh.shape_type == 6:
            yield from _pptx_shapes(sh.shapes)
        else:
            yield sh


def main(argv):
    if not argv:
        print(__doc__.split("\n\n")[1]); return 2
    total = 0
    for f in argv:
        found = check(f)
        total += len(found)
        print(f"{Path(f).name}: " + ("PASS" if not found else f"{len(found)} falla(s)"))
        for x in found:
            print("  FALLA " + x)
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
