"""Figures a practice hands the student already made, to complete or label (skills/brook/references/practice.md;
creator, 2026-11-20: «el programa debe hacer todo, eso reduce los errores cierto?»).

Each figure is a Word table the program lays out from the spec: boxes, connectors and numbered blanks, grayscale, as wide
as the text, never split across pages. The student writes in the numbered blanks; nothing is drawn by the student. The
answer key repeats the figure with every blank filled (shaded) and lists the answers by number. Before anything is
built, every text is measured in the box it goes to: a text that would not fit is refused with the limit to shorten it
to, and each blank is as tall as its expected answer needs written by hand.

A text of a figure is given as a string (printed) or as {"texto": …, "hueco": true} (a numbered blank whose answer is
that text). Item fields (one per item):

- `mapa_conceptual`: {"centro", "ramas": [text, or {"texto", "hueco", "enlace": text}]} (2 to 8 branches, one level);
  concept map, cognitive or mind map. A link («enlace») may be a blank too.
- `linea_tiempo`: {"eventos": [{"fecha", "texto", "hueco": "texto" | "fecha"}]} (3 to 7, in order).
- `diagrama_flujo`: {"pasos": [{"texto", "tipo": "inicio" | "proceso" | "decision" | "fin", "hueco", "no"}]} (3 to 8;
  a decision is a question, never the last step, and its «no» is the step taken on «No»).
- `espina_pescado`: {"efecto", "categorias": [{"nombre", "causas": [...]}]} (2 to 6 categories, 1 to 3 causes each).
- `arbol_problemas`: {"problema", "causas": [...], "efectos": [...]} (2 to 5 each).
- `cuadro_sinoptico`: {"tema", "ramas": [{"titulo", "detalles": [...]}]} (2 to 5 branches, 1 to 4 details each).
- `diagrama_rotular`: {"imagen": path of a picture, "pedido_docente": the teacher's own words asking for it,
  "rotulos": [{"nombre", "x", "y"}]} (2 to 8): the program draws a
  numbered marker on the picture at each (x, y), given as fractions of its width and height from the top left.
"""
import math
import re
import tempfile
import unicodedata
from pathlib import Path

from docx.enum.table import WD_ROW_HEIGHT_RULE, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt

KINDS = ("mapa_conceptual", "linea_tiempo", "diagrama_flujo", "espina_pescado", "arbol_problemas", "cuadro_sinoptico",
         "diagrama_rotular")
NAMES = {"mapa_conceptual": "mapa conceptual", "linea_tiempo": "línea de tiempo", "diagrama_flujo": "diagrama de flujo",
         "espina_pescado": "espina de pescado", "arbol_problemas": "árbol de problemas",
         "cuadro_sinoptico": "cuadro sinóptico", "diagrama_rotular": "diagrama para rotular"}
FIELDS = {"mapa_conceptual": {"centro", "ramas"}, "linea_tiempo": {"eventos"}, "diagrama_flujo": {"pasos"},
          "espina_pescado": {"efecto", "categorias"}, "arbol_problemas": {"problema", "causas", "efectos"},
          "cuadro_sinoptico": {"tema", "ramas"}, "diagrama_rotular": {"imagen", "rotulos", "pedido_docente"}}
FILL = "D9D9D9"          # grayscale only (luffy components.md)
TEXT_W = 6.92            # inches: the text width of every practice page (scripts/header.py)
BLANK_HIGH = 0.62        # inches: the least room to write a short phrase by hand in a blank
BOX_HIGH = 0.45          # inches: a printed box
PAD = 0.12               # inches of cell padding left and right
MAX_LINES = 4            # a box holds at most this many lines of print or of handwriting
HAND = 1.6               # handwriting takes about 1.6 times the printed width (as the exam's answer lines)
LINE_IN = 0.2            # inches per line in a box (11 pt print or handwriting)


class FigureSpecError(ValueError):
    """A practice figure that cannot be built as the spec gives it (Spanish message with its way out)."""


def kind_of(item):
    """The figure field of an item, or None."""
    found = [k for k in KINDS if item.get(k) is not None]
    if len(found) > 1:
        # way-out: figure
        raise FigureSpecError(f"un punto lleva una sola figura: {', '.join(found)}; ponga cada "
                              "una en su propio punto")
    return found[0] if found else None


def fold(text):
    return "".join(c for c in unicodedata.normalize("NFD", str(text).lower()) if not unicodedata.combining(c))


# ---------------------------------------------------------------- measuring
def _width(text, bold=False):
    """Inches the text takes printed at 11 pt."""
    try:
        from docx_pages import SCALE, font
        return font(11, bold).getlength(text) / SCALE / 72
    except OSError:   # without the page model's font: a safe average of 0.09 in per character
        return len(text) * 0.09


def _lines(text, width, bold=False):
    """Lines the text takes in a box of `width` inches (greedy wrap), and the widest word."""
    room = width - PAD
    lines, cur = 1, 0.0
    space = _width(" ", bold)
    widest = 0.0
    for word in text.split():
        w = _width(word, bold)
        widest = max(widest, w)
        if cur and cur + space + w > room:
            lines, cur = lines + 1, w
        else:
            cur = cur + space + w if cur else w
    return lines, widest


def hand_lines(answer, width):
    """Lines the expected answer takes written by hand in a box of `width` inches."""
    return max(1, math.ceil(_width(answer) * HAND / (width - PAD)))


def need(node, width):
    """Inches of height a box needs: a printed text's lines, or a blank's handwriting, never under the defaults."""
    text, n = node
    if n is None:
        return max(BOX_HIGH, 0.14 + _lines(text, width)[0] * LINE_IN)
    return max(BLANK_HIGH, 0.3 + hand_lines(text, width) * LINE_IN)


# ---------------------------------------------------------------- reading the spec
class Texts:
    """Numbers the blanks in reading order, keeps their answers and the width of the box each text goes to."""

    def __init__(self, what):
        self.what, self.answers, self.printed, self.boxes = what, [], [], []

    def node(self, value, where, width, extra=()):
        """(text, blank number or None) of one text of the figure."""
        if isinstance(value, dict):
            unknown = sorted(set(value) - {"texto", "hueco"} - set(extra))
            if unknown:
                # way-out: figure
                raise FigureSpecError(f"{self.what}: {where} trae " + ", ".join(f"«{k}»" for k in unknown)
                                      + ": un texto de la figura solo lleva «texto» y, si es hueco, \"hueco\": true")
            if value.get("hueco") not in (None, True, False):
                # way-out: figure
                raise FigureSpecError(f"{self.what}: en {where}, «hueco» es true (sin comillas) o se quita")
            text, blank = value.get("texto", ""), value.get("hueco") is True
        elif isinstance(value, str):
            text, blank = value, False
        else:
            text, blank = "", False
        if not isinstance(text, str) or not text.strip():
            # way-out: figure
            raise FigureSpecError(f"{self.what}: {where} no tiene texto (también un hueco lleva su respuesta en «texto»)")
        text = text.strip()
        self.boxes.append((where, text, blank, width))
        if not blank:
            self.printed.append(text)
            return text, None
        self.answers.append(text)
        return text, len(self.answers)

    def done(self):
        if not self.answers:
            # way-out: figure
            raise FigureSpecError(f"{self.what}: no tiene ningún hueco para completar: marque con \"hueco\": true lo "
                                  "que escribe la persona estudiante")
        if not self.printed:
            # way-out: figure
            raise FigureSpecError(f"{self.what}: todo es hueco: deje impresos algunos textos para que la persona "
                                  "estudiante sepa qué completa")
        seen = {}
        for _, text, _, _ in self.boxes:
            if fold(text) in seen:
                # way-out: figure
                raise FigureSpecError(f"{self.what}: «{text}» se repite: cada casilla lleva un texto distinto")
            seen[fold(text)] = True
        for where, text, blank, width in self.boxes:
            if width is None:
                continue
            if blank:
                widest = max(_width(w, True) for w in text.split())   # the answer key prints it in bold
                if widest > width - PAD:
                    # way-out: figure
                    raise FigureSpecError(f"{self.what}: en {where}, una palabra de la respuesta «{text}» es más ancha "
                                          f"que su casilla ({width:.1f} pulgadas): use palabras de unos "
                                          f"{int((width - PAD) / _width('m', True) * 1.4)} letras o menos, o menos "
                                          "elementos en esa fila")
                lines = hand_lines(text, width)
                if lines > MAX_LINES:
                    keep = int(len(text) * MAX_LINES / lines)
                    # way-out: figure
                    raise FigureSpecError(f"{self.what}: la respuesta de {where} («{text}») no cabe escrita a mano en "
                                          f"su casilla: acórtela a unos {keep} caracteres")
                continue
            lines, widest = _lines(text, width, bold=True)
            if widest > width - PAD:
                # way-out: figure
                raise FigureSpecError(f"{self.what}: en {where}, una palabra de «{text}» es más ancha que su casilla "
                                      f"({width:.1f} pulgadas): use palabras más cortas o menos elementos en esa fila")
            if lines > MAX_LINES:
                keep = int(len(text) * MAX_LINES / lines)
                # way-out: figure
                raise FigureSpecError(f"{self.what}: «{text}» ({where}) ocupa {lines} líneas en su casilla: acórtelo a "
                                      f"unos {keep} caracteres ({MAX_LINES} líneas como máximo)")


def _count(values, low, high, what, name):
    if not isinstance(values, list) or not low <= len(values) <= high:
        n = len(values) if isinstance(values, list) else 0
        # way-out: figure
        raise FigureSpecError(f"{what}: «{name}» tiene {n} elementos y debe tener de {low} a {high}"
                              f"{' (más no caben a lo ancho de la hoja)' if n > high else ''}")
    return values


def _field(data, key, what):
    if not isinstance(data, dict) or key not in data:
        # way-out: figure
        raise FigureSpecError(f"{what}: falta «{key}»")
    return data[key]


ROMAN = {"i": 1, "v": 5, "x": 10, "l": 50, "c": 100}


def _roman(text):
    total, prev = 0, 0
    for ch in reversed(text):
        v = ROMAN[ch]
        total, prev = (total - v, prev) if v < prev else (total + v, v)
    return total


def date_value(text):
    """A comparable number for a timeline date: a year («1848», «año 1848», «300 a. C.») or a century («Siglo XV»),
    else None."""
    t = fold(text).strip()
    before = re.search(r"\ba\.? ?c\.?$|antes de cristo$", t)
    t = re.sub(r"\s*(a\.? ?c\.?|d\.? ?c\.?|antes de cristo|despues de cristo)$", "", t).strip()
    months = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "setiembre", "septiembre",
              "octubre", "noviembre", "diciembre")
    m = re.fullmatch(r"(?:(\d{1,2}) de )?(" + "|".join(months) + r")(?: (?:de|del) (\d{4}))?", t)
    if m:   # «marzo», «15 de marzo», «marzo de 2020»: in calendar order (setiembre and septiembre are the same month)
        month = [x for x in months if x != "septiembre"].index(m.group(2).replace("septiembre", "setiembre")) + 1
        return int(m.group(3) or 0) * 10000 + month * 100 + int(m.group(1) or 0)
    m = re.fullmatch(r"(?:ano |año )?(\d{1,4})", t)
    if m:
        value = int(m.group(1))
    else:
        m = re.fullmatch(r"siglo ([ivxlc]+)", t)
        if not m:
            return None
        value = (_roman(m.group(1)) - 1) * 100 + 50
    return -value if before else value


def layout(kind, data, what):
    """The figure's boxes with the width each text goes to (the same widths the drawing uses)."""
    t = Texts(what)
    if kind == "mapa_conceptual":
        branches = _count(_field(data, "ramas", what), 2, 8, what, "ramas")
        cols = (len(branches) + 1) // 2
        box = (TEXT_W - 0.12 * (cols - 1)) / cols
        center = t.node(_field(data, "centro", what), "el centro", TEXT_W)
        out = []
        for k, b in enumerate(branches, 1):
            if isinstance(b, dict) and b.get("ramas") is not None:
                # way-out: figure
                raise FigureSpecError(f"{what}: la rama {k} trae sus propias «ramas»: el mapa tiene un solo nivel de "
                                      "ramas; ponga las subideas en un cuadro sinóptico («cuadro_sinoptico») o en otro "
                                      "punto")
            node = t.node(b, f"la rama {k}", box, extra=("enlace",))
            link = b.get("enlace") if isinstance(b, dict) else None
            out.append((node, t.node(link, f"el enlace de la rama {k}", box) if link not in (None, "") else None))
        fig = {"centro": center, "ramas": out}
    elif kind == "linea_tiempo":
        events = _count(_field(data, "eventos", what), 3, 7, what, "eventos")
        width = TEXT_W / len(events)
        out = []
        for k, e in enumerate(events, 1):
            if not isinstance(e, dict):
                # way-out: figure
                raise FigureSpecError(f"{what}: el evento {k} va como {{\"fecha\": …, \"texto\": …}}")
            unknown = sorted(set(e) - {"fecha", "texto", "hueco"})
            if unknown:
                # way-out: figure
                raise FigureSpecError(f"{what}: el evento {k} trae " + ", ".join(f"«{u}»" for u in unknown)
                                      + ": lleva solo «fecha», «texto» y «hueco»")
            gap = e.get("hueco")
            if gap not in (None, False, "texto", "fecha"):
                # way-out: figure
                raise FigureSpecError(f"{what}: en el evento {k}, «hueco» es \"texto\" o \"fecha\"")
            date = t.node({"texto": e.get("fecha", ""), "hueco": gap == "fecha"}, f"la fecha del evento {k}", width)
            text = t.node({"texto": e.get("texto", ""), "hueco": gap == "texto"}, f"el evento {k}", width)
            out.append((date, text))
        values = [date_value(d) for (d, _), _ in out]
        if all(v is not None for v in values) and values != sorted(values):
            # way-out: figure
            raise FigureSpecError(f"{what}: las fechas no van en orden ({', '.join(d for (d, _), _ in out)}): ordene "
                                  "los eventos de la fecha más antigua a la más reciente")
        fig = {"eventos": out}
    elif kind == "diagrama_flujo":
        steps = _count(_field(data, "pasos", what), 3, 8, what, "pasos")
        side = (TEXT_W - 3.0) / 2
        out = []
        for k, s in enumerate(steps, 1):
            kind_ = s.get("tipo", "proceso") if isinstance(s, dict) else "proceso"
            if kind_ not in ("inicio", "proceso", "decision", "fin"):
                # way-out: figure
                raise FigureSpecError(f"{what}: el paso {k} tiene «tipo» «{kind_}»: use inicio, proceso, decision o fin")
            text = t.node(s, f"el paso {k}", 3.0, extra=("tipo", "no"))
            no = None
            if kind_ == "decision":
                if k == len(steps):
                    # way-out: figure
                    raise FigureSpecError(f"{what}: el paso {k} es una decisión y es el último: después de una "
                                          "decisión sigue el paso del «Sí»; agregue ese paso (o el «Fin») después")
                if s.get("no") is None:
                    # way-out: figure
                    raise FigureSpecError(f"{what}: la decisión del paso {k} no dice qué pasa con «No» («no»)")
                if not text[0].rstrip().endswith("?"):
                    # way-out: figure
                    raise FigureSpecError(f"{what}: la decisión del paso {k} se escribe como pregunta, con «¿…?»")
                no = t.node(s["no"], f"el «No» del paso {k}", side - 0.5)
            out.append((kind_, text, no))
        fig = {"pasos": out}
    elif kind == "espina_pescado":
        cats = _count(_field(data, "categorias", what), 2, 6, what, "categorias")
        cols = (len(cats) + 1) // 2
        width = (TEXT_W - 1.5) / cols
        effect = t.node(_field(data, "efecto", what), "el efecto", 1.5)
        out = []
        for k, c in enumerate(cats, 1):
            if not isinstance(c, dict) or set(c) - {"nombre", "causas"}:
                # way-out: figure
                raise FigureSpecError(f"{what}: la categoría {k} va como {{\"nombre\": …, \"causas\": […]}}")
            name = t.node(_field(c, "nombre", f"{what}, categoría {k}"), f"la categoría {k}", width)
            causes = [t.node(x, f"una causa de la categoría {k}", width)
                      for x in _count(_field(c, "causas", what), 1, 3, what, f"causas de la categoría {k}")]
            out.append((name, causes))
        fig = {"efecto": effect, "categorias": out}
    elif kind == "arbol_problemas":
        effects_ = _count(_field(data, "efectos", what), 2, 5, what, "efectos")
        causes_ = _count(_field(data, "causas", what), 2, 5, what, "causas")
        width = (TEXT_W - 1.1) / max(len(effects_), len(causes_))
        effects = [t.node(x, "un efecto", width) for x in effects_]
        problem = t.node(_field(data, "problema", what), "el problema", TEXT_W - 1.1)
        causes = [t.node(x, "una causa", width) for x in causes_]
        fig = {"efectos": effects, "problema": problem, "causas": causes}
    elif kind == "cuadro_sinoptico":
        topic = t.node(_field(data, "tema", what), "el tema", 1.6)
        out = []
        for k, b in enumerate(_count(_field(data, "ramas", what), 2, 5, what, "ramas"), 1):
            if not isinstance(b, dict) or set(b) - {"titulo", "detalles"}:
                # way-out: figure
                raise FigureSpecError(f"{what}: la rama {k} va como {{\"titulo\": …, \"detalles\": […]}}")
            title = t.node(_field(b, "titulo", f"{what}, rama {k}"), f"la rama {k}", 1.9)
            details = [t.node(x, f"un detalle de la rama {k}", TEXT_W - 3.9)
                       for x in _count(_field(b, "detalles", what), 1, 4, what, f"detalles de la rama {k}")]
            out.append((title, details))
        fig = {"tema": topic, "ramas": out}
    else:
        fig = labelled_picture(data, what, t)
    t.done()
    tall = figure_height(kind, fig)
    if tall > MAX_FIG_H:
        # way-out: figure
        raise FigureSpecError(f"{what}: mide unas {tall:.1f} pulgadas de alto y en una hoja, con su consigna, caben "
                              f"{MAX_FIG_H:.1f}: quite elementos o acorte los textos más largos hasta bajar unas "
                              f"{tall - MAX_FIG_H:.1f} pulgadas")
    fig["respuestas"] = t.answers
    fig["tipo"] = kind
    return fig


MAX_FIG_H = 7.6   # inches: a page's text height (8.99 in) less the part heading and its question


def figure_height(kind, fig):
    """Inches the drawn figure takes at full size: the sum of its rows as the drawing makes them."""
    def row(pairs, default):
        return max([default] + [need(n, w) for n, w in pairs if n is not None])
    if kind == "mapa_conceptual":
        top = fig["ramas"][:(len(fig["ramas"]) + 1) // 2]
        bottom = fig["ramas"][len(top):]
        box = (TEXT_W - 0.12 * (len(top) - 1)) / len(top)
        h = row([(fig["centro"], TEXT_W)], BOX_HIGH)
        for group in (top, bottom):
            if group:
                h += row([(n, box) for n, _ in group], BOX_HIGH) + row([(lk, box) for _, lk in group], 0.3)
        return h
    if kind == "linea_tiempo":
        width = TEXT_W / len(fig["eventos"])
        return row([(d, width) for d, _ in fig["eventos"]], BOX_HIGH) + 0.3 + \
            row([(x, width) for _, x in fig["eventos"]], BLANK_HIGH)
    if kind == "diagrama_flujo":
        side = (TEXT_W - 3.0) / 2
        return sum(row([(x, 3.0), (no, side - 0.5)], BOX_HIGH) for _, x, no in fig["pasos"]) + \
            0.3 * (len(fig["pasos"]) - 1)
    if kind == "espina_pescado":
        cats = fig["categorias"]
        top = cats[:(len(cats) + 1) // 2]
        bottom = cats[len(top):]
        width = (TEXT_W - 1.5) / len(top)
        deepest = max(len(c) for _, c in cats)
        h = 0.3
        for group in (top, bottom):
            if group:
                h += row([(n, width) for n, _ in group], BOX_HIGH)
                h += sum(row([(cs[i], width) for _, cs in group if i < len(cs)], BOX_HIGH) for i in range(deepest))
        return h
    if kind == "arbol_problemas":
        width = (TEXT_W - 1.1) / max(len(fig["causas"]), len(fig["efectos"]))
        return row([(n, width) for n in fig["efectos"]], BOX_HIGH) + row([(n, width) for n in fig["causas"]], BOX_HIGH) \
            + row([(fig["problema"], TEXT_W - 1.1)], BOX_HIGH) + 0.6
    if kind == "cuadro_sinoptico":
        return sum(row([(d, TEXT_W - 3.9)], BOX_HIGH) for _, ds in fig["ramas"] for d in ds)
    return 3.0 + 0.35 * (len(fig["partes"]) + 1)   # the picture (a third of the page) and its table


MARKER_GAP = 0.08   # the least distance between two markers, as a fraction of the picture's width


def labelled_picture(data, what, t):
    """The picture with its parts' positions: the program draws the numbered markers itself."""
    request = data.get("pedido_docente")
    if not isinstance(request, str) or not request.strip():
        # A picture the teacher uploaded or put in the deck is never used by default, only on their explicit request
        # (creator, 2026-11-26; final review, N2); the guard checks these are words the teacher really wrote.
        # way-out: figrequest
        raise FigureSpecError(f"{what}: la imagen la subió o la puso el docente y se usa solo si la pidió: copie en "
                              "«pedido_docente» las palabras del docente que piden esta imagen, tal cual las "
                              "escribió; si no la pidió, use otra figura que arme el programa")
    image = _field(data, "imagen", what)
    if not isinstance(image, str) or not Path(image).is_file():
        # way-out: figure
        raise FigureSpecError(f"{what}: no se encuentra la imagen «{image}»: dé la ruta de la imagen")
    try:
        from PIL import Image
        with Image.open(image) as im:
            ratio = im.height / im.width
    except OSError:
        # way-out: figure
        raise FigureSpecError(f"{what}: «{image}» no es una imagen que se pueda abrir (PNG o JPG)") from None
    parts = []
    for k, p in enumerate(_count(_field(data, "rotulos", what), 2, 8, what, "rotulos"), 1):
        if not isinstance(p, dict) or set(p) - {"nombre", "x", "y"} or not all(
                isinstance(p.get(c), (int, float)) and not isinstance(p.get(c), bool) for c in ("x", "y")):
            # way-out: figure
            raise FigureSpecError(f"{what}: el rótulo {k} va como {{\"nombre\": …, \"x\": …, \"y\": …}}, con la "
                                  "posición de la parte en la imagen: x e y de 0 a 1 desde la esquina de arriba a la "
                                  "izquierda; el programa dibuja el número")
        if not (0.03 <= p["x"] <= 0.97 and 0.03 <= p["y"] <= 0.97):
            # way-out: figure
            raise FigureSpecError(f"{what}: el rótulo {k} está en ({p['x']}, {p['y']}): x e y van de 0,03 a 0,97 "
                                  "para que el número quede dentro de la imagen")
        t.node({"texto": p.get("nombre", ""), "hueco": True}, f"el rótulo {k}", 6.1)
        parts.append((p["x"], p["y"]))
    for i, a in enumerate(parts):
        for j, b in enumerate(parts[:i]):
            if math.hypot(a[0] - b[0], (a[1] - b[1]) * ratio) < MARKER_GAP:
                # way-out: figure
                raise FigureSpecError(f"{what}: los rótulos {j + 1} y {i + 1} están tan cerca que sus números se "
                                      "tapan: sepárelos o deje uno solo")
    t.printed.append(image)
    return {"imagen": image, "ratio": ratio, "partes": parts}


def prepare(kind, data):
    """The laid-out figure: a dict with what to draw and the numbered answers. Raises FigureSpecError."""
    what = NAMES[kind]
    if not isinstance(data, dict):
        # way-out: figure
        raise FigureSpecError(f"{what}: va como un objeto con " + ", ".join(f"«{f}»" for f in sorted(FIELDS[kind])))
    unknown = sorted(set(data) - FIELDS[kind])
    if unknown:
        # way-out: figure
        raise FigureSpecError(f"{what}: trae " + ", ".join(f"«{u}»" for u in unknown) + ": lleva solo "
                              + ", ".join(f"«{f}»" for f in sorted(FIELDS[kind])))
    return layout(kind, data, what)


def prepare_all(spec):
    """{item id: laid-out figure} of every figure item of a practice spec. Raises FigureSpecError with the item."""
    out = {}
    for part in spec.get("partes", []):
        for item in part.get("items", []):
            try:
                kind = kind_of(item)
                if kind:
                    out[item["id"]] = dict(prepare(kind, item[kind]), id=item["id"])
            except FigureSpecError as exc:
                # way-out: figure
                raise FigureSpecError(f"{item.get('id', '')} {exc}") from None
    return out


# ---------------------------------------------------------------- drawing
def _table(doc, widths):
    """A fixed-layout table with no borders of its own: each cell draws the borders it needs."""
    from word_puzzles import fixed_width
    table = doc.add_table(rows=0, cols=len(widths))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    fixed_width(table, widths)
    for g, w in zip(table._tbl.tblGrid.findall(qn("w:gridCol")), widths):
        g.set(qn("w:w"), str(round(w * 1440)))
    table._widths = widths
    return table


def _row(table, high):
    row = table.add_row()
    row.height = Inches(round(high * SCALE_NOW, 3))
    row.height_rule = WD_ROW_HEIGHT_RULE.AT_LEAST
    cant = OxmlElement("w:cantSplit")
    cant.set(qn("w:val"), "true")
    row._tr.get_or_add_trPr().append(cant)
    for cell, w in zip(row.cells, table._widths):
        cell.width = Inches(w)
        _borders(cell, {})
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after = Pt(2)
    return row


def _borders(cell, sides):
    """sides: {side: size in eighths of a point}; the other sides get no border."""
    tcpr = cell._tc.get_or_add_tcPr()
    old = tcpr.find(qn("w:tcBorders"))
    if old is not None:
        tcpr.remove(old)
    box = OxmlElement("w:tcBorders")
    for side in ("top", "left", "bottom", "right"):
        e = OxmlElement("w:" + side)
        if side in sides:
            for k, v in (("val", "single"), ("sz", str(sides[side])), ("space", "0"), ("color", "000000")):
                e.set(qn("w:" + k), v)
        else:
            e.set(qn("w:val"), "nil")
        box.append(e)
    tcpr.append(box)


def _shade(cell):
    shd = OxmlElement("w:shd")
    for k, v in (("val", "clear"), ("color", "auto"), ("fill", FILL)):
        shd.set(qn("w:" + k), v)
    cell._tc.get_or_add_tcPr().append(shd)


ALL = {"top": 8, "left": 8, "bottom": 8, "right": 8}


def _put(cell, text, bold=False, size=11, after=2):
    p = cell.paragraphs[0]
    p.paragraph_format.space_after = Pt(after)
    run = p.add_run(text)
    run.bold = bold
    run.font.size = Pt(size)


def _node(cell, node, solved, bold=False, strong=False, border=ALL):
    """A box: the printed text, or a numbered blank (the answer, shaded, in the answer key)."""
    text, n = node
    _borders(cell, border)
    if strong:
        _shade(cell)
    if n is None:
        _put(cell, text, bold=bold or strong)
    elif solved:
        _shade(cell)
        _put(cell, f"({n}) {text}", bold=True)
    else:
        # The number sits high in the blank so the answer is written below it.
        _put(cell, f"({n})", size=11, after=16)


def _inline(paragraph, node, solved, room):
    """A text inside a sentence (a link of a concept map, the «No» of a decision): printed, or a numbered blank line as
    long as the expected answer and never longer than the `room` (inches) left on its line, so no line is cut."""
    text, n = node
    if n is None:
        paragraph.add_run(text).font.size = Pt(11)
    elif solved:
        r = paragraph.add_run(f"({n}) {text}")
        r.bold = True
        r.font.size = Pt(11)
    else:
        fits = int((room - _width(f"({n}) ")) / _width("_"))
        paragraph.add_run(f"({n}) " + "_" * max(4, min(fits, len(text) + 4))).font.size = Pt(11)


def high(pairs, default):
    """The height a row needs: the tallest of its boxes."""
    return max([default] + [need(node, width) for node, width in pairs if node is not None])


def concept_map(doc, fig, solved):
    branches = fig["ramas"]
    top = branches[:(len(branches) + 1) // 2]
    bottom = branches[len(top):]
    cols = len(top)
    gap = 0.12
    box = (TEXT_W - gap * (cols - 1)) / cols
    widths = []
    for k in range(cols):
        widths += [box] + ([gap] if k < cols - 1 else [])
    table = _table(doc, widths)

    def branch_row(group):
        row = _row(table, high([(n, box) for n, _ in group], BOX_HIGH))
        for k, (node, _) in enumerate(group):
            _node(row.cells[2 * k], node, solved)

    def link_row(group):
        row = _row(table, high([(link, box) for _, link in group], 0.3) if any(link for _, link in group) else 0.3)
        for k, (_, link) in enumerate(group):
            p = row.cells[2 * k].paragraphs[0]
            p.add_run("│ ").font.size = Pt(11)
            if link is not None:
                _inline(p, link, solved, box - PAD - _width("│ "))

    branch_row(top)
    link_row(top)
    center = _row(table, high([(fig["centro"], TEXT_W)], BOX_HIGH))
    merged = center.cells[0].merge(center.cells[len(widths) - 1])
    _node(merged, fig["centro"], solved, strong=fig["centro"][1] is None)
    if bottom:
        link_row(bottom)
        branch_row(bottom)
    return table


def timeline(doc, fig, solved):
    events = fig["eventos"]
    width = TEXT_W / len(events)
    table = _table(doc, [width] * len(events))
    dates = _row(table, high([(d, width) for d, _ in events], BOX_HIGH))
    axis = _row(table, 0.3)
    texts = _row(table, high([(x, width) for _, x in events], BLANK_HIGH))
    for k, (date, text) in enumerate(events):
        _node(dates.cells[k], date, solved, bold=True)
        _borders(axis.cells[k], {"bottom": 24})
        _put(axis.cells[k], "●")
        _node(texts.cells[k], text, solved)
    return table


def flowchart(doc, fig, solved):
    side = (TEXT_W - 3.0) / 2
    table = _table(doc, [side, 3.0, side])
    steps = fig["pasos"]
    for k, (kind, text, no) in enumerate(steps):
        row = _row(table, high([(text, 3.0), (no, side - 0.5)], BOX_HIGH))
        border = {s: 18 for s in ALL} if kind == "decision" else ALL
        _node(row.cells[1], text, solved, strong=kind in ("inicio", "fin") and text[1] is None, border=border)
        if no is not None:
            p = row.cells[2].paragraphs[0]
            p.add_run("No → ").bold = True
            _inline(p, no, solved, side - PAD - _width("No → ", True))
            _borders(row.cells[2], {"left": 8})
        if k < len(steps) - 1:
            arrow = _row(table, 0.3)
            _put(arrow.cells[1], "↓ Sí" if kind == "decision" else "↓")
    return table


def fishbone(doc, fig, solved):
    cats = fig["categorias"]
    top = cats[:(len(cats) + 1) // 2]
    bottom = cats[len(top):]
    cols = len(top)
    width = (TEXT_W - 1.5) / cols
    table = _table(doc, [width] * cols + [1.5])
    deepest = max(len(c) for _, c in cats)
    rows = []

    def names(group):
        row = _row(table, high([(n, width) for n, _ in group], BOX_HIGH))
        rows.append(row)
        for k, (name, _) in enumerate(group):
            _node(row.cells[k], name, solved, bold=True, strong=name[1] is None)

    def causes(group, reverse):
        for i in (range(deepest - 1, -1, -1) if reverse else range(deepest)):
            row = _row(table, high([(cs[i], width) for _, cs in group if i < len(cs)], BOX_HIGH))
            rows.append(row)
            for k, (_, cs) in enumerate(group):
                if i < len(cs):
                    _node(row.cells[k], cs[i], solved, border={"left": 18, "top": 8, "bottom": 8, "right": 8})
    names(top)
    causes(top, False)
    spine = _row(table, 0.3)
    rows.append(spine)
    for k in range(cols):
        _borders(spine.cells[k], {"bottom": 24})
        if k == cols - 1:
            _put(spine.cells[k], "→")
    if bottom:
        causes(bottom, True)
        names(bottom)
    effect = rows[0].cells[cols].merge(rows[-1].cells[cols])
    _node(effect, fig["efecto"], solved, strong=fig["efecto"][1] is None)
    return table


def problem_tree(doc, fig, solved):
    label = 1.1
    cols = max(len(fig["causas"]), len(fig["efectos"]))
    width = (TEXT_W - label) / cols
    table = _table(doc, [label] + [width] * cols)

    def group(title, nodes):
        row = _row(table, high([(n, width) for n in nodes], BOX_HIGH))
        _put(row.cells[0], title, bold=True)
        for k, n in enumerate(nodes):
            _node(row.cells[1 + k], n, solved)

    def arrows():
        row = _row(table, 0.3)
        for k in range(cols):
            _put(row.cells[1 + k], "↑")
    group("Efectos", fig["efectos"])
    arrows()
    middle = _row(table, high([(fig["problema"], TEXT_W - label)], BOX_HIGH))
    _put(middle.cells[0], "Problema", bold=True)
    _node(middle.cells[1].merge(middle.cells[cols]), fig["problema"], solved, strong=fig["problema"][1] is None)
    arrows()
    group("Causas", fig["causas"])
    return table


def synoptic(doc, fig, solved):
    table = _table(doc, [1.6, 0.2, 1.9, 0.2, TEXT_W - 3.9])
    first = None
    for title, details in fig["ramas"]:
        rows = [_row(table, high([(d, TEXT_W - 3.9)], BOX_HIGH)) for d in details]
        first = first or rows[0]
        for row, d in zip(rows, details):
            _node(row.cells[4], d, solved)
        head = rows[0].cells[2].merge(rows[-1].cells[2]) if len(rows) > 1 else rows[0].cells[2]
        _node(head, title, solved, bold=True)
        brace = rows[0].cells[3].merge(rows[-1].cells[3]) if len(rows) > 1 else rows[0].cells[3]
        _borders(brace, {"left": 18, "top": 18, "bottom": 18})
    last = table.rows[-1]
    topic = first.cells[0].merge(last.cells[0])
    _node(topic, fig["tema"], solved, strong=fig["tema"][1] is None)
    brace = first.cells[1].merge(last.cells[1])
    _borders(brace, {"left": 18, "top": 18, "bottom": 18})
    return table


def marked_picture(fig):
    """A copy of the picture with a numbered black marker at each part's position (drawn by the program)."""
    from PIL import Image, ImageDraw, ImageFont
    with Image.open(fig["imagen"]) as im:
        img = im.convert("RGB")
    w, h = img.size
    d = ImageDraw.Draw(img)
    r = max(14, int(w * 0.025))
    try:
        import fonts
        f = ImageFont.truetype(str(fonts.require("Arial", True)), int(r * 1.2))
    except OSError:
        f = ImageFont.load_default()
    for n, (x, y) in enumerate(fig["partes"], 1):
        cx, cy = x * w, y * h
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(0, 0, 0), outline=(255, 255, 255), width=max(2, r // 6))
        label = str(n)
        box = d.textbbox((0, 0), label, font=f)
        d.text((cx - (box[2] - box[0]) / 2 - box[0], cy - (box[3] - box[1]) / 2 - box[1]), label, font=f,
               fill=(255, 255, 255))
    out = Path(tempfile.mkdtemp()) / "figura_rotulada.png"
    img.save(out)
    return out


FIGURE_MARK = "Figura para rotular"   # docPr title of a figure to label; an exam may take its picture (exam_docx.py)


def label_diagram(doc, fig, solved, para, answer_table):
    """The picture with the program's numbered markers, as wide as fits (never taller than a third of the page), then
    the table to write the names. Both pictures, the student's and the answer key's, carry FIGURE_MARK with the
    point's number, so an exam takes that figure as it is printed, with its numbers, and its answers from the key
    table that follows the key's picture (creator, 2026-11-24: «lo que ya existe se sabe que existe y se usa tal cual,
    nada de copias ni trucos raros que se borran»)."""
    width = min(TEXT_W, 3.0 * SCALE_NOW / fig["ratio"])
    p = para(doc, align=WD_ALIGN_PARAGRAPH.CENTER, after=0)
    p.paragraph_format.keep_with_next = True
    shape = p.add_run().add_picture(str(marked_picture(fig)), width=Inches(width))
    if fig.get("id"):
        pr = shape._inline.docPr
        pr.set("title", FIGURE_MARK)
        pr.set("name", f"{FIGURE_MARK}|{fig['id']}")
    gap = para(doc, after=0)   # exactly 12 pt between the picture and the table (luffy components.md «Air»)
    gap.paragraph_format.keep_with_next = True
    gap.paragraph_format.line_spacing = Pt(12)
    gap.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    rows = [[str(k), name if solved else ""] for k, name in enumerate(fig["respuestas"], 1)]
    answer_table(doc, {"encabezados": ["N.°", "Nombre de la parte"], "filas": rows, "anchos": [0.8, 6.1],
                       "alto_fila": 0.35})


DRAW = {"mapa_conceptual": concept_map, "linea_tiempo": timeline, "diagrama_flujo": flowchart,
        "espina_pescado": fishbone, "arbol_problemas": problem_tree, "cuadro_sinoptico": synoptic}


def keep_whole(table):
    """Every row but the last keeps with the next, reading the cells each row really holds: a cell merged down several
    rows keeps its text in its first row, so it never ends up marked as the table's last row."""
    from docx.text.paragraph import Paragraph
    rows = table._tbl.tr_lst
    for i, tr in enumerate(rows):
        for tc in tr.tc_lst:
            for p in tc.iter(qn("w:p")):
                Paragraph(p, None).paragraph_format.keep_with_next = i < len(rows) - 1


SCALE_NOW = 1.0


def draw(doc, fig, solved, para, answer_table, scale=1.0):
    """Draws the figure for the student (solved=False) or for the answer key (solved=True). `scale` (the practice's
    air, 0.75 at the least) shortens the rows when the page needs it."""
    global SCALE_NOW
    SCALE_NOW = max(0.75, min(1.0, scale))
    if fig["tipo"] == "diagrama_rotular":
        label_diagram(doc, fig, solved, para, answer_table)
        return
    keep_whole(DRAW[fig["tipo"]](doc, fig, solved))
