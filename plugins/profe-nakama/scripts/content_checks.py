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
SKIP_PREFIXES = ("Colegio", "Liceo", "CTP", "Escuela ", "Instituto ")   # the teacher's school is given data, not an example
# The school's name may also come after a label («Centro educativo: Colegio … de Pavas»): it runs to the end of
# its sentence (Beta 2026-11-02, the plan was rejected for the school's own name).
_SCHOOL_RX = re.compile(r"(?<![\wÁÉÍÓÚÑáéíóúñ])(?:Colegio|Liceo|CTP|Escuela|Instituto)\b[^.;\n]*")
_PLACE_RX = re.compile(r"(?<![\wÁÉÍÓÚÑáéíóúñ])(" + "|".join(sorted((re.escape(p) for p in set(PLACES)), key=len, reverse=True))
                       + r")(?![\wÁÉÍÓÚÑáéíóúñ])")


def geography(texts):
    out = []
    for t in texts:
        if t.strip().startswith(SKIP_PREFIXES):
            continue
        schools = [m.span() for m in _SCHOOL_RX.finditer(t)]
        for m in _PLACE_RX.finditer(t):
            if any(a <= m.start() < b for a, b in schools):
                continue
            out.append(f"zona geográfica «{m.group(1)}» en «{_short(t)}»: no se mencionan ciudades, cantones ni regiones")
    return out


def _short(t, n=70):
    t = " ".join(t.split())
    return t if len(t) <= n else t[:n - 1] + "…"


# ---------------------------------------------------------------- writing marks
def percent_space(texts):
    out = []
    for t in texts:
        for m in re.finditer(r"(\d+(?:[.,]\d+)?)[    ]%", t):
            out.append(f"porcentaje con espacio «{m.group(0)}»: se escribe «{m.group(1)}%»")
    return out


_MD = [(re.compile(r"(?<![\w*])\*{1,2}[^\s*][^*\n]*?\*{1,2}(?![\w*])"), "asteriscos"),
       (re.compile(r"`[^`\n]+`"), "acentos graves"),
       # «# - Inversionistas» is a matching item's symbol (practice_docx.SYMBOLS), not a heading
       (re.compile(r"^\s*#{1,6}\s+(?!-\s)\S"), "almohadillas de título"),
       (re.compile(r"\[[^\]\n]+\]\([^)\n]+\)"), "enlace en formato Markdown")]


def markdown(texts):
    out = []
    for t in texts:
        for rx, what in _MD:
            m = rx.search(t)
            if m:
                out.append(f"marcas de Markdown visibles ({what}): «{_short(m.group(0), 50)}»")
    return out


def figure_numbers(texts):
    nums = [int(m.group(1)) for t in texts for m in [re.match(r"\s*Figura (\d+)[.:]", t)] if m]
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


_SLOGAN = re.compile(r"^[^¿?]*\S\s+no (es|son)\s+(lo mismo que\s+)?\S", re.I)


def slogan_titles(titles):
    return [f"título con forma de eslogan («X no es Y»): «{_short(t)}»" for t in titles if _SLOGAN.search(t.strip())]


def glossary(texts):
    return ["el documento tiene una sección «Glosario»: el glosario está prohibido" for t in texts
            if re.fullmatch(r"glosario( breve)?", t.strip(), re.I)]


# ---------------------------------------------------------------- case names (Q3, Q19, Q20)
_ART = r"(?:El|La|Los|Las|Un|Una)"
CASE_RULES = [
    (re.compile(r"\bde (don|doña)\b", re.I), "«de don/doña X»: nombre el lugar o el caso, sin personajes"),
    (re.compile(r"\bde l[oa]s [A-ZÁÉÍÓÚÑ]"), "«de los X» (una familia por su apellido)"),
    (re.compile(rf"^{_ART}\s+\S+\s+(del|de la|de las|de los|de el|de un|de una)\s", re.I),
     "«<objeto> de(l) <lugar>»: un docente escribe el lugar mismo («El hostal», «La Agencia de Viajes»)"),
    (re.compile(r"\b(de barrio|de la esquina|pequeñ[oa]s?|grandes?|familiar|del pueblo)\b", re.I),
     "calificativo de más (tamaño, barrio): solo el lugar («Pulpería», «Gimnasio»)"),
    (re.compile(r"\bsala de belleza\b", re.I), "en Costa Rica se dice «Salón de belleza»"),
    (re.compile(r"\b(familia|casa|hogar|vivienda|apartamento)\b\s+(con|de)\b(?! huéspedes)", re.I),
     "hogar individualizado: si el caso es una casa, es «Una casa», sin describir a quién vive en ella"),
    (re.compile(r"\b(conectad[oa]s?|inteligentes?)$|\bmisterio de\b|\bdetectives? de\b", re.I), "título típico de IA"),
]


def case_names(names):
    out = []
    for n in names:
        for rx, why in CASE_RULES:
            if rx.search(n.strip()):
                out.append(f"nombre de caso «{_short(n)}»: {why}")
    return out


def title_from_filename(path):
    m = re.match(r"(?:Práctica \d+ RA\d+|Proyecto Grupo \d+) - (.+)$", Path(path).stem)
    return m.group(1) if m else None


# ---------------------------------------------------------------- exam
def exam_cases(texts):
    out = []
    for t in texts:
        m = re.match(r"\s*([IVXL]+) Parte\. Resolución de casos \((\d+)\s*pts?\)", t)
        if m and int(m.group(2)) > 5:
            out.append(f"la {m.group(1)} Parte (casos) vale {m.group(2)} puntos: un caso vale de 2 a 5, "
                       "salvo un único caso muy complejo")
    return out


# ---------------------------------------------------------------- tables (Q4, Q21)
LEVELS = ["Logrado (3 pts)", "En proceso (2 pts)", "No logrado (0 pts)"]
_CORRECT = re.compile(r"correct|sin errores", re.I)
_NONE = re.compile(r"\bning[uú]n[oa]?\b|\bnada\b|err[óo]ne|incorrect|\bno (\w+)\b", re.I)
_SOME_NOT_NONE = re.compile(r"\b(1|uno|una|un|2|dos)\b[^.]*\bo (menos|ning[uú]n[oa]?)\b|\bsolo (1|uno|una)\b", re.I)


def _norm_level(t):
    return re.sub(r"\s+", " ", t.replace("puntos", "pts").replace("punto", "pt")).strip()


def _cell_texts(row):
    seen, out = set(), []
    for c in row.cells:   # merged cells repeat in python-docx
        if id(c._tc) in seen:
            continue
        seen.add(id(c._tc))
        out.append(c)
    return out


def _numbers(t):
    words = {"uno": 1, "una": 1, "un": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7, "ocho": 8,
             "nueve": 9, "diez": 10}
    return [int(x) if x.isdigit() else words[x.lower()] for x in re.findall(r"\b(\d+|uno|una|un|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez)\b", t, re.I)]


def _rubric(table, out):
    rows = list(table.rows)
    head = [c.text.strip() for c in _cell_texts(rows[0])]
    levels = [h for h in head if re.search(r"logrado|en proceso|inicial|excelente|bueno|regular", h, re.I)]
    if [_norm_level(h) for h in levels] != LEVELS:
        out.append("la rúbrica tiene los niveles «" + " | ".join(levels) + "»; los únicos niveles son «Logrado (3 pts)», "
                   "«En proceso (2 pts)» y «No logrado (0 pts)»")
        return
    col = {h: head.index(h) for h in levels}
    numbers = {}
    for r in rows[1:]:
        cells = [c.text.strip() for c in _cell_texts(r)]
        if not cells or cells[0].startswith("Total") or len(cells) < len(head):
            continue
        num = re.match(r"(\d+(?:\.\d+)*\.)\s", cells[0])
        if num:
            numbers.setdefault(num.group(1), 0)
            numbers[num.group(1)] += 1
        logr, proc, nolo = cells[col[levels[0]]], cells[col[levels[1]]], cells[col[levels[2]]]
        aspect = _short(cells[0], 40)
        counted = re.search(r"\d|\b(dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez)\b", logr, re.I)
        if logr and counted and not _CORRECT.search(logr):
            out.append(f"rúbrica, «{aspect}»: «Logrado» debe decir que todo está bien hecho «correctamente» («{_short(logr, 50)}»)")
        if nolo and (not _NONE.search(nolo) or _SOME_NOT_NONE.search(nolo)):
            out.append(f"rúbrica, «{aspect}»: «No logrado» (0 pts) es solo cuando no hace nada de lo pedido o todo es erróneo "
                       f"(«{_short(nolo, 50)}»)")
        total = re.search(r"\b(?:l[oa]s|sus)\s+(\d+)\b|\b(\d+) de (?:l[oa]s )?\2\b", logr)
        if total:
            n = int(total.group(1) or total.group(2))
            got = _numbers(re.sub(rf"\bde (?:l[oa]s )?{n}\b", "", proc))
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
    if any(re.fullmatch(r"(puntos|puntaje|pts\.?|valor)", h, re.I) for h in head) and \
            not any(re.search(r"logrado", h, re.I) for h in head):
        body_scores = [c.text.strip() for r in rows[1:] for c in _cell_texts(r)[-1:] if c.text.strip()]
        last = next((c.text.strip() for c in _cell_texts(rows[-1]) if c.text.strip()), "")
        if body_scores and not last.lower().startswith("total"):
            out.append(f"la tabla de puntos «{_short(' | '.join(head), 40)}» no termina con una fila «Total» con la suma")
    width = len(head)
    for k in range(width):
        cells = [_cell_texts(r)[k] for r in rows[1:] if len(_cell_texts(r)) == width]
        cells = [c for c in cells if c.text.strip() and not c.text.strip().lower().startswith("total")]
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
        head = " ".join(c.text for c in rows[0].cells)
        if re.search(r"\blogrado\b", head, re.I):
            _rubric(t, out)
        _tables(t, out)
    from docx.oxml.ns import qn
    # creator, 2026-11-02: «en todos los documentos te pido alineacion vertical al centro»
    cells = (doc.element.body.iter(qn("w:tc")) if scope is None else
             (tc for t in tables for tc in t._tbl.iter(qn("w:tc"))))
    loose = [tc for tc in cells
             if (tc.find(qn("w:tcPr") + "/" + qn("w:vAlign")) is None
                 or tc.find(qn("w:tcPr") + "/" + qn("w:vAlign")).get(qn("w:val")) != "center")]
    if loose:
        text = "".join(x.text or "" for x in loose[0].iter(qn("w:t"))).strip()
        out.append(f"{len(loose)} celda(s) de tabla sin alineación vertical al centro (la primera: «{text[:40]}»)")
    return out


# ---------------------------------------------------------------- reading documents
def _docx_items(doc, scope=None):
    """Every paragraph of the body (cells included) as (text, is_title). A title is a heading, or a short bold
    centred line (practice, case and exam titles), or the title of a «CASO» box. With `scope`, only those units."""
    import ownership
    from docx.oxml.ns import qn
    from docx.text.paragraph import Paragraph
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    items = []
    for el in doc.element.body.iter(qn("w:p")):
        p = Paragraph(el, doc)
        t = p.text
        if not t.strip():
            continue
        if t.strip() == "Fuentes":
            break   # sources list publishers and cities: not teaching text
        if scope is not None and ownership.paragraph_hash(el) not in scope:
            continue
        runs = [r for r in p.runs if r.text.strip()]
        bold = bool(runs) and all(r.bold for r in runs)
        heading = (p.style is not None and p.style.name.lower().startswith(("heading", "title", "título")))
        title = heading or (bold and _alignment(p) == WD_ALIGN_PARAGRAPH.CENTER and len(t.split()) <= 10)
        items.append((t, title))
        m = re.match(r"\s*CASO\s+(.+)", t)
        if m:
            items.append((m.group(1).split("\n")[0], "case"))
    return items


CASE_TITLE_SKIP = re.compile(r"^(Práctica|Proyecto|Examen|Rúbrica|Respuestas|Hoja de respuestas|Distribución|Contenido|"
                             r"Fuentes|Resultado de aprendizaje|Parte|Colegio|Liceo|Grupo \d+$|[IVXL]+ Parte|\d+\.)")


def check(path, scope=None):
    """Every text rule that fails; with `scope` (unit hashes), only in those units."""
    import ownership
    path = Path(path)
    out = []
    if path.suffix == ".pptx":
        from pptx import Presentation
        prs = Presentation(str(path))
        texts, titles = [], []
        for sl in prs.slides:
            if scope is not None and ownership.slide_hash(sl) not in scope:
                continue
            for sh in _pptx_shapes(sl.shapes):
                if sh.has_text_frame and sh.text_frame.text.strip():
                    texts.append(sh.text_frame.text)
                    if sh.name.startswith("Título"):
                        titles.append(sh.text_frame.text.replace("\n", " "))
        out += slogan_titles(titles)
        out += case_names([t for t in titles if t.startswith("Ejemplo:")])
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
        elif any(re.match(r"\s*Figura (\d+)[.:]", t) for t in texts):   # a caption of these units: the whole numbering
            out += figure_numbers([t for t, _ in _docx_items(doc)])
        out += glossary(texts)
        out += exam_cases(texts)
        out += table_rules(doc, scope)
        name and texts.append(name)
    out += geography(texts)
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
