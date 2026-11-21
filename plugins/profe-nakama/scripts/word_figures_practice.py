"""Figures a practice hands the student already made, to complete or label (skills/brook/references/practice.md;
creator, 2026-11-20: «el programa debe hacer todo, eso reduce los errores cierto?»).

Each figure is a Word table the program lays out from the spec: boxes, connectors and blanks, grayscale, as wide as the
text, never split across pages. The student writes in the numbered blanks; nothing is drawn by the student. The answer
key repeats the figure with every blank filled (shaded) and lists the answers by number.

A text of a figure is given as a string (printed) or as {"texto": …, "hueco": true} (a numbered blank whose answer is
that text). Item fields (one per item):

- `mapa_conceptual`: {"centro", "ramas": [text or {"texto", "hueco", "enlace"}]} (2 to 8 branches); concept map,
  cognitive maps, mind map.
- `linea_tiempo`: {"eventos": [{"fecha", "texto", "hueco": "texto" | "fecha"}]} (3 to 7, in order).
- `diagrama_flujo`: {"pasos": [{"texto", "tipo": "inicio" | "proceso" | "decision" | "fin", "hueco", "no"}]} (3 to 8;
  a decision's «no» is the step taken on «No»).
- `espina_pescado`: {"efecto", "categorias": [{"nombre", "causas": [...]}]} (2 to 6 categories, 1 to 3 causes each).
- `arbol_problemas`: {"problema", "causas": [...], "efectos": [...]} (2 to 5 each).
- `cuadro_sinoptico`: {"tema", "ramas": [{"titulo", "detalles": [...]}]} (2 to 5 branches, 1 to 4 details each).
- `diagrama_rotular`: {"imagen": path of a picture with numbered parts, "rotulos": [name of part 1, …]} (2 to 8).
"""
import re
from pathlib import Path

from docx.enum.table import WD_ROW_HEIGHT_RULE, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt

KINDS = ("mapa_conceptual", "linea_tiempo", "diagrama_flujo", "espina_pescado", "arbol_problemas", "cuadro_sinoptico",
         "diagrama_rotular")
FILL = "D9D9D9"          # grayscale only (luffy components.md)
BLANK_HIGH = 0.62        # inches: room to write a short phrase by hand in a blank
BOX_HIGH = 0.45          # inches: a printed box


class FigureSpecError(ValueError):
    """A practice figure that cannot be built as the spec gives it (Spanish message with its way out)."""


def kind_of(item):
    """The figure field of an item, or None."""
    found = [k for k in KINDS if item.get(k) is not None]
    if len(found) > 1:
        # way-out: figure
        raise FigureSpecError(f"{item.get('id', '')} un punto lleva una sola figura: {', '.join(found)}")
    return found[0] if found else None


# ---------------------------------------------------------------- reading the spec
class Texts:
    """Numbers the blanks in reading order and keeps their answers."""

    def __init__(self, what):
        self.what, self.answers = what, []

    def node(self, value, where):
        """(text, blank number or None) of one text of the figure."""
        if isinstance(value, str):
            text, blank = value, False
        elif isinstance(value, dict):
            text, blank = value.get("texto", ""), value.get("hueco") is True
        else:
            text, blank = "", False
        if not isinstance(text, str) or not text.strip():
            # way-out: figure
            raise FigureSpecError(f"{self.what}: {where} no tiene texto (también un hueco lleva su respuesta en «texto»)")
        if not blank:
            return text.strip(), None
        self.answers.append(text.strip())
        return text.strip(), len(self.answers)

    def done(self, printed):
        if not self.answers:
            # way-out: figure
            raise FigureSpecError(f"{self.what}: no tiene ningún hueco para completar: marque con \"hueco\": true lo "
                                  "que escribe la persona estudiante")
        if not printed:
            # way-out: figure
            raise FigureSpecError(f"{self.what}: todo es hueco: deje impresos algunos textos para que la persona "
                                  "estudiante sepa qué completa")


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


def prepare(kind, data):
    """The laid-out figure: a dict with the cells to draw and the numbered answers. Raises FigureSpecError."""
    what = {"mapa_conceptual": "mapa conceptual", "linea_tiempo": "línea de tiempo", "diagrama_flujo": "diagrama de flujo",
            "espina_pescado": "espina de pescado", "arbol_problemas": "árbol de problemas",
            "cuadro_sinoptico": "cuadro sinóptico", "diagrama_rotular": "diagrama para rotular"}[kind]
    t = Texts(what)
    printed = []

    def node(value, where):
        text, n = t.node(value, where)
        if n is None:
            printed.append(text)
        return text, n

    if kind == "mapa_conceptual":
        center = node(_field(data, "centro", what), "el centro")
        branches = []
        for k, b in enumerate(_count(_field(data, "ramas", what), 2, 8, what, "ramas"), 1):
            link = b.get("enlace", "") if isinstance(b, dict) else ""
            branches.append((node(b, f"la rama {k}"), str(link or "").strip()))
        out = {"centro": center, "ramas": branches}
    elif kind == "linea_tiempo":
        events = []
        for k, e in enumerate(_count(_field(data, "eventos", what), 3, 7, what, "eventos"), 1):
            if not isinstance(e, dict):
                # way-out: figure
                raise FigureSpecError(f"{what}: el evento {k} va como {{\"fecha\": …, \"texto\": …}}")
            gap = e.get("hueco")
            if gap not in (None, False, "texto", "fecha"):
                # way-out: figure
                raise FigureSpecError(f"{what}: en el evento {k}, «hueco» es \"texto\" o \"fecha\"")
            date = node({"texto": e.get("fecha", ""), "hueco": gap == "fecha"}, f"la fecha del evento {k}")
            text = node({"texto": e.get("texto", ""), "hueco": gap == "texto"}, f"el evento {k}")
            events.append((date, text))
        years = [re.fullmatch(r"\s*(\d{1,4})\s*", d) for (d, _), _ in events]
        if all(years):
            values = [int(y.group(1)) for y in years]
            if values != sorted(values):
                # way-out: figure
                raise FigureSpecError(f"{what}: las fechas no van en orden ({', '.join(map(str, values))}): ordénelas "
                                      "de la más antigua a la más reciente")
        out = {"eventos": events}
    elif kind == "diagrama_flujo":
        steps = []
        for k, s in enumerate(_count(_field(data, "pasos", what), 3, 8, what, "pasos"), 1):
            kind_ = s.get("tipo", "proceso") if isinstance(s, dict) else "proceso"
            if kind_ not in ("inicio", "proceso", "decision", "fin"):
                # way-out: figure
                raise FigureSpecError(f"{what}: el paso {k} tiene «tipo» «{kind_}»: use inicio, proceso, decision o fin")
            text = node(s, f"el paso {k}")
            no = None
            if kind_ == "decision":
                if not isinstance(s, dict) or s.get("no") is None:
                    # way-out: figure
                    raise FigureSpecError(f"{what}: la decisión del paso {k} no dice qué pasa con «No» («no»)")
                if not text[0].rstrip().endswith("?"):
                    # way-out: figure
                    raise FigureSpecError(f"{what}: la decisión del paso {k} se escribe como pregunta, con «¿…?»")
                no = node(s["no"], f"el «No» del paso {k}")
            steps.append((kind_, text, no))
        out = {"pasos": steps}
    elif kind == "espina_pescado":
        effect = node(_field(data, "efecto", what), "el efecto")
        cats = []
        for k, c in enumerate(_count(_field(data, "categorias", what), 2, 6, what, "categorias"), 1):
            name = node(_field(c, "nombre", f"{what}, categoría {k}"), f"la categoría {k}")
            causes = [node(x, f"una causa de la categoría {k}")
                      for x in _count(_field(c, "causas", what), 1, 3, what, f"causas de la categoría {k}")]
            cats.append((name, causes))
        out = {"efecto": effect, "categorias": cats}
    elif kind == "arbol_problemas":
        effects = [node(x, "un efecto") for x in _count(_field(data, "efectos", what), 2, 5, what, "efectos")]
        problem = node(_field(data, "problema", what), "el problema")
        causes = [node(x, "una causa") for x in _count(_field(data, "causas", what), 2, 5, what, "causas")]
        out = {"efectos": effects, "problema": problem, "causas": causes}
    elif kind == "cuadro_sinoptico":
        topic = node(_field(data, "tema", what), "el tema")
        branches = []
        for k, b in enumerate(_count(_field(data, "ramas", what), 2, 5, what, "ramas"), 1):
            title = node(_field(b, "titulo", f"{what}, rama {k}"), f"la rama {k}")
            details = [node(x, f"un detalle de la rama {k}")
                       for x in _count(_field(b, "detalles", what), 1, 4, what, f"detalles de la rama {k}")]
            branches.append((title, details))
        out = {"tema": topic, "ramas": branches}
    else:   # diagrama_rotular
        image = _field(data, "imagen", what)
        if not isinstance(image, str) or not Path(image).is_file():
            # way-out: figure
            raise FigureSpecError(f"{what}: no se encuentra la imagen «{image}»: dé la ruta de la imagen con sus partes "
                                  "numeradas")
        try:
            from PIL import Image
            with Image.open(image) as im:
                ratio = im.height / im.width
        except OSError:
            # way-out: figure
            raise FigureSpecError(f"{what}: «{image}» no es una imagen que se pueda abrir (PNG o JPG)") from None
        names = [node({"texto": x if isinstance(x, str) else "", "hueco": True}, f"el rótulo {k}")
                 for k, x in enumerate(_count(_field(data, "rotulos", what), 2, 8, what, "rotulos"), 1)]
        out = {"imagen": image, "ratio": ratio, "rotulos": names}
        printed.append(image)
    t.done(printed)
    out["respuestas"] = t.answers
    out["tipo"] = kind
    return out


def prepare_all(spec):
    """{item id: laid-out figure} of every figure item of a practice spec. Raises FigureSpecError with the item."""
    out = {}
    for part in spec.get("partes", []):
        for item in part.get("items", []):
            try:
                kind = kind_of(item)
                if kind:
                    out[item["id"]] = prepare(kind, item[kind])
            except FigureSpecError as exc:
                # way-out: figure
                raise FigureSpecError(f"{item.get('id', '')} {exc}") from None
    return out


# ---------------------------------------------------------------- drawing
def _text_width(doc):
    sec = doc.sections[0]
    return (sec.page_width - sec.left_margin - sec.right_margin) / 914400


def _table(doc, widths):
    """A fixed-layout table with no borders of its own: each cell draws the borders it needs."""
    table = doc.add_table(rows=0, cols=len(widths))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    tblpr = table._tbl.tblPr
    lay = OxmlElement("w:tblLayout")
    lay.set(qn("w:type"), "fixed")
    tblpr.append(lay)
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


def _connector(cell, text="│"):
    _put(cell, text, size=11)


def concept_map(doc, fig, solved):
    branches = fig["ramas"]
    top = branches[:(len(branches) + 1) // 2]
    bottom = branches[len(top):]
    cols = len(top)
    width = _text_width(doc)
    gap = 0.12
    box = (width - gap * (cols - 1)) / cols
    widths = []
    for k in range(cols):
        widths += [box] + ([gap] if k < cols - 1 else [])
    table = _table(doc, widths)

    def branch_row(group):
        row = _row(table, BLANK_HIGH)
        for k, (node, _) in enumerate(group):
            _node(row.cells[2 * k], node, solved)

    def link_row(group):
        row = _row(table, 0.3)
        for k, (_, link) in enumerate(group):
            _connector(row.cells[2 * k], f"│ {link}" if link else "│")

    branch_row(top)
    link_row(top)
    center = _row(table, BOX_HIGH)
    merged = center.cells[0].merge(center.cells[len(widths) - 1])
    _node(merged, fig["centro"], solved, strong=True)
    if bottom:
        link_row(bottom)
        branch_row(bottom)
    return table


def timeline(doc, fig, solved):
    events = fig["eventos"]
    width = _text_width(doc)
    table = _table(doc, [width / len(events)] * len(events))
    dates = _row(table, BOX_HIGH)
    axis = _row(table, 0.3)
    texts = _row(table, BLANK_HIGH)
    for k, (date, text) in enumerate(events):
        _node(dates.cells[k], date, solved, bold=True)
        _borders(axis.cells[k], {"bottom": 24})
        _connector(axis.cells[k], "●")
        _node(texts.cells[k], text, solved)
    return table


def flowchart(doc, fig, solved):
    width = _text_width(doc)
    side = (width - 3.0) / 2
    table = _table(doc, [side, 3.0, side])
    steps = fig["pasos"]
    for k, (kind, text, no) in enumerate(steps):
        row = _row(table, BLANK_HIGH if text[1] else BOX_HIGH)
        border = {s: 18 for s in ALL} if kind == "decision" else ALL
        _node(row.cells[1], text, solved, strong=kind in ("inicio", "fin"), border=border)
        if no is not None:
            _put(row.cells[2], "", size=11)
            p = row.cells[2].paragraphs[0]
            p.add_run("No → ").bold = True
            n_row = row.cells[2]
            label, number = no
            if number is None:
                p.add_run(label)
            elif solved:
                p.add_run(f"({number}) {label}").bold = True
            else:
                p.add_run(f"({number}) ________________")
            _borders(n_row, {"left": 8})
        if k < len(steps) - 1:
            arrow = _row(table, 0.3)
            _connector(arrow.cells[1], "↓ Sí" if kind == "decision" else "↓")
    return table


def fishbone(doc, fig, solved):
    cats = fig["categorias"]
    top = cats[:(len(cats) + 1) // 2]
    bottom = cats[len(top):]
    cols = len(top)
    width = _text_width(doc)
    effect_w = 1.5
    widths = [(width - effect_w) / cols] * cols + [effect_w]
    table = _table(doc, widths)
    deepest = max(len(c) for _, c in cats)
    rows = []

    def names(group):
        row = _row(table, BOX_HIGH)
        rows.append(row)
        for k, (name, _) in enumerate(group):
            _node(row.cells[k], name, solved, bold=True, strong=name[1] is None)

    def causes(group, reverse):
        order = range(deepest - 1, -1, -1) if reverse else range(deepest)
        for i in order:
            row = _row(table, BLANK_HIGH)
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
        _connector(spine.cells[k], "→" if k == cols - 1 else "")
    if bottom:
        causes(bottom, True)
        names(bottom)
    effect = rows[0].cells[cols].merge(rows[-1].cells[cols])
    _node(effect, fig["efecto"], solved, strong=True)
    return table


def problem_tree(doc, fig, solved):
    width = _text_width(doc)
    label = 1.1
    cols = max(len(fig["causas"]), len(fig["efectos"]))
    table = _table(doc, [label] + [(width - label) / cols] * cols)

    def group(title, nodes):
        row = _row(table, BLANK_HIGH)
        _put(row.cells[0], title, bold=True)
        for k, n in enumerate(nodes):
            _node(row.cells[1 + k], n, solved)

    def arrows():
        row = _row(table, 0.3)
        for k in range(cols):
            _connector(row.cells[1 + k], "↑")
    group("Efectos", fig["efectos"])
    arrows()
    middle = _row(table, BOX_HIGH)
    _put(middle.cells[0], "Problema", bold=True)
    _node(middle.cells[1].merge(middle.cells[cols]), fig["problema"], solved, strong=True)
    arrows()
    group("Causas", fig["causas"])
    return table


def synoptic(doc, fig, solved):
    width = _text_width(doc)
    table = _table(doc, [1.6, 0.2, 1.9, 0.2, width - 3.9])
    first = None
    for title, details in fig["ramas"]:
        rows = [_row(table, BLANK_HIGH if d[1] else BOX_HIGH) for d in details]
        first = first or rows[0]
        for row, d in zip(rows, details):
            _node(row.cells[4], d, solved)
        head = rows[0].cells[2].merge(rows[-1].cells[2]) if len(rows) > 1 else rows[0].cells[2]
        _node(head, title, solved, bold=True)
        brace = rows[0].cells[3].merge(rows[-1].cells[3]) if len(rows) > 1 else rows[0].cells[3]
        _borders(brace, {"left": 18, "top": 18, "bottom": 18})
    last = table.rows[-1]
    topic = first.cells[0].merge(last.cells[0])
    _node(topic, fig["tema"], solved, strong=True)
    brace = first.cells[1].merge(last.cells[1])
    _borders(brace, {"left": 18, "top": 18, "bottom": 18})
    return table


def label_diagram(doc, fig, solved, para, answer_table):
    """The given picture as wide as fits (never taller than a third of the page), then the table to write the names."""
    width = min(_text_width(doc), 3.0 * SCALE_NOW / fig["ratio"])
    p = para(doc, align=WD_ALIGN_PARAGRAPH.CENTER, after=0)
    p.paragraph_format.keep_with_next = True
    p.add_run().add_picture(fig["imagen"], width=Inches(width))
    gap = para(doc, after=0)   # exactly 12 pt between the picture and the table (luffy components.md «Air»)
    gap.paragraph_format.keep_with_next = True
    gap.paragraph_format.line_spacing = Pt(12)
    from docx.enum.text import WD_LINE_SPACING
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


def draw(doc, fig, solved, para, answer_table, scale=1.0):
    """Draws the figure for the student (solved=False) or for the answer key (solved=True). `scale` (the practice's
    air, 0.75 at the least) shortens the rows when the page needs it."""
    global SCALE_NOW
    SCALE_NOW = max(0.75, min(1.0, scale))
    if fig["tipo"] == "diagrama_rotular":
        label_diagram(doc, fig, solved, para, answer_table)
        return
    keep_whole(DRAW[fig["tipo"]](doc, fig, solved))


SCALE_NOW = 1.0
