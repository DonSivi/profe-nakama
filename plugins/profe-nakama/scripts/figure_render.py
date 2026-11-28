"""Redraw a figure built with PowerPoint shapes as a black-on-white picture for an exam part
(skills/zoro/references/exam.md, «Identificación»).

The figure is read from the deck as it is, each time: nothing is copied or kept aside (creator, 2026-11-24: «lo que ya
existe se sabe que existe y se usa tal cual, nada de copias ni trucos raros que se borran»). It keeps how the figure was
drawn where it was taught, its boxes, lines, arrows and texts in their places, never its colours (creator: «lo que si
debe respetar es la representación de como se hizo en donde se impartió, no es que si tenia color rojo, debe ser rojo
en el examen»): black on white, every text in Arial, or in another legible sans when Arial is missing and the result
says so (creator: «Ojalá arial para todo»), and every text must fit whole in its box, shrunk at most to MIN_PT
(creator: «Lo que si debe validar es que los textos entren completos en cada caja»).

What it cannot draw faithfully is refused with a plain message, never approximated: curved connectors, connectors with
more than one bend, freeforms, SmartArt, tables, charts, pictures inside the figure, rotated groups, rotated or vertical
text and every shape outside SHAPES.

    figure(deck, slide, group=None) -> Figure       finds the figure of a slide (or of its N-th group)
    render(fig, out, letters=(), key=False, max_width=6.5, max_height=8.0) -> dict

Every message (FigureError) is in Spanish: it reaches the teacher through zoro.
"""
import math
import os
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
EMU = 914400        # EMU per inch
DPI, SS = 200, 2    # printed resolution, supersampling
MIN_PT = 8          # the smallest printed text: legible on paper
LETTER_PT = 11      # the letters the program writes (A, B, C…)
MIN_LINE_PT = 0.75  # the thinnest printed line
MAX_INSET_PT = 2    # the widest printed margin between a box's edge and its text
PAD_IN = 0.12       # white margin around the figure
ARROW_IN = 0.55     # room on each side for the arrows that point at a part
MIN_BOXES, MIN_LINES = 3, 2   # what makes a figure: boxes with text joined by lines

# The shapes drawn faithfully: DrawingML preset -> (drawn as, fixed adjustment or None).
SHAPES = {"rect": ("rect", None), "roundRect": ("roundRect", None), "round2DiagRect": ("round2DiagRect", None),
          "round2SameRect": ("round2SameRect", None), "ellipse": ("ellipse", None),
          "diamond": ("diamond", None), "triangle": ("triangle", None), "parallelogram": ("parallelogram", None),
          "can": ("can", None), "hexagon": ("hexagon", None), "flowChartProcess": ("rect", None),
          "flowChartAlternateProcess": ("roundRect", 0.16667), "flowChartDecision": ("diamond", None),
          "flowChartTerminator": ("roundRect", 0.5), "flowChartInputOutput": ("parallelogram", 0.2),
          "flowChartConnector": ("ellipse", None), "flowChartMagneticDisk": ("can", 0.25)}
LINES = {"line", "straightConnector1", "bentConnector2", "bentConnector3"}
HEAD = {"sm": 2.0, "med": 3.0, "lg": 5.0}   # arrowhead size per line width, as PowerPoint draws it


class FigureError(ValueError):
    """A figure the program cannot redraw faithfully (message in Spanish)."""


class MissingFigure(FigureError):
    """The slide, the group or the figure named is not in the deck (any more)."""


class LetterError(FigureError):
    """A letter that cannot be placed: a part not found, repeated, or a box too small for its letter."""


# ------------------------------------------------------------------ fonts
FONT_DIRS = ["/System/Library/Fonts/Supplemental", "/Library/Fonts", str(Path.home() / "Library" / "Fonts"),
             os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts"), str(Path.home() / ".fonts"),
             "/usr/share/fonts/truetype/msttcorefonts", "/usr/share/fonts/truetype/liberation",
             "/usr/share/fonts/truetype/dejavu", "/usr/share/fonts/TTF"]
FAMILIES = [("Arial", ("Arial.ttf", "arial.ttf"), ("Arial Bold.ttf", "arialbd.ttf")),
            ("Liberation Sans", ("LiberationSans-Regular.ttf",), ("LiberationSans-Bold.ttf",)),
            ("Verdana", ("Verdana.ttf", "verdana.ttf"), ("Verdana Bold.ttf", "verdanab.ttf")),
            ("DejaVu Sans", ("DejaVuSans.ttf",), ("DejaVuSans-Bold.ttf",))]


def fonts(dirs=None):
    """(regular file, bold file, note): Arial when the computer has it; else the first legible sans found, and the
    note says which one was used (creator, 2026-11-24: «el tipo de letra es un dato menor, mientras sea legible»)."""
    dirs = FONT_DIRS if dirs is None else dirs

    def find(names):
        return next((os.path.join(d, n) for d in dirs for n in names if os.path.isfile(os.path.join(d, n))), None)
    for family, regular, bold in FAMILIES:
        r = find(regular)
        if r:
            note = "" if family == "Arial" else (f"no se encontró Arial en esta computadora: los textos de la figura se "
                                                 f"escribieron con {family}, que también se lee bien")
            return r, find(bold) or r, note
    return None, None, ("no se encontró Arial en esta computadora: los textos de la figura se escribieron con la letra "
                        "sencilla del programa, que también se lee bien")


@lru_cache(maxsize=256)
def _font(path, px):
    if path is None:
        return ImageFont.load_default(size=max(1, int(px)))
    return ImageFont.truetype(path, max(1, int(round(px))))


# ------------------------------------------------------------------ geometry
class Xf:
    """Child coordinates of nested groups -> slide EMU."""

    def __init__(self, ox=0.0, oy=0.0, sx=1.0, sy=1.0):
        self.ox, self.oy, self.sx, self.sy = ox, oy, sx, sy

    def pt(self, x, y):
        return self.ox + x * self.sx, self.oy + y * self.sy

    def child(self, xfrm):
        def num(tag, attr, default):
            el = xfrm.find(f"{A}{tag}")
            return int(el.get(attr, default)) if el is not None else default
        cx, cy = num("ext", "cx", 1), num("ext", "cy", 1)
        sx = cx / max(1, num("chExt", "cx", cx))
        sy = cy / max(1, num("chExt", "cy", cy))
        ox = num("off", "x", 0) - num("chOff", "x", num("off", "x", 0)) * sx
        oy = num("off", "y", 0) - num("chOff", "y", num("off", "y", 0)) * sy
        return Xf(self.ox + ox * self.sx, self.oy + oy * self.sy, self.sx * sx, self.sy * sy)


def _adj(geom, name, default):
    for g in geom.iter(f"{A}gd") if geom is not None else ():
        if g.get("name") == name and g.get("fmla", "").startswith("val "):
            return int(g.get("fmla")[4:]) / 100000.0
    return default


def _arc(cx, cy, rx, ry, a0, a1, n=24):
    return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
             cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def _outline(kind, w, h, geom, fixed):
    """[(points, closed)] of a shape in its own box (0..w, 0..h)."""
    ss = min(w, h)
    if kind == "rect":
        return [([(0, 0), (w, 0), (w, h), (0, h)], True)]
    if kind == "roundRect":
        r = ss * (fixed if fixed is not None else min(0.5, _adj(geom, "adj", 0.16667)))
        return [(_arc(w - r, r, r, r, -90, 0) + _arc(w - r, h - r, r, r, 0, 90) + _arc(r, h - r, r, r, 90, 180)
                 + _arc(r, r, r, r, 180, 270), True)]
    if kind in ("round2DiagRect", "round2SameRect"):
        r1, r2 = ss * min(0.5, _adj(geom, "adj1", 0.16667)), ss * min(0.5, _adj(geom, "adj2", 0.0))
        # corners clockwise from the top left: diagonal pairs (r1, r2, r1, r2) or top and bottom pairs (r1, r1, r2, r2)
        tl, tr_, br, bl = (r1, r2, r1, r2) if kind == "round2DiagRect" else (r1, r1, r2, r2)

        def corner(cx, cy, r, a0):
            return _arc(cx, cy, r, r, a0, a0 + 90) if r else [(cx, cy)]
        return [(corner(w - tr_, tr_, tr_, -90) + corner(w - br, h - br, br, 0) + corner(bl, h - bl, bl, 90)
                 + corner(tl, tl, tl, 180), True)]
    if kind == "ellipse":
        return [(_arc(w / 2, h / 2, w / 2, h / 2, 0, 360, 72), True)]
    if kind == "diamond":
        return [([(w / 2, 0), (w, h / 2), (w / 2, h), (0, h / 2)], True)]
    if kind == "triangle":
        a = w * _adj(geom, "adj", 0.5)
        return [([(a, 0), (w, h), (0, h)], True)]
    if kind == "parallelogram":
        a = w * fixed if fixed is not None else ss * _adj(geom, "adj", 0.25)
        return [([(a, 0), (w, 0), (w - a, h), (0, h)], True)]
    if kind == "hexagon":
        a = ss * _adj(geom, "adj", 0.25)
        return [([(a, 0), (w - a, 0), (w, h / 2), (w - a, h), (a, h), (0, h / 2)], True)]
    if kind == "can":
        ry = ss * (fixed if fixed is not None else _adj(geom, "adj", 0.25)) / 2
        silhouette = _arc(w / 2, ry, w / 2, ry, 180, 360) + _arc(w / 2, h - ry, w / 2, ry, 0, 180)
        return [(silhouette, True), (_arc(w / 2, ry, w / 2, ry, 0, 180), False)]
    return None


def _line_path(prst, w, h, geom):
    if prst in ("line", "straightConnector1"):
        return [(0, 0), (w, h)]
    if prst == "bentConnector2":
        return [(0, 0), (w, 0), (w, h)]
    a = w * _adj(geom, "adj1", 0.5)
    return [(0, 0), (a, 0), (a, h), (w, h)]


def _text_area(kind, w, h, can_ry=0):
    """The part of a shape's box where PowerPoint writes its text."""
    if kind == "ellipse":
        return w * .146, h * .146, w * .708, h * .708
    if kind == "diamond":
        return w * .25, h * .25, w * .5, h * .5
    if kind == "triangle":
        return w * .25, h * .5, w * .5, h * .5
    if kind == "parallelogram":
        return w * .17, 0, w * .66, h
    if kind == "can":
        return 0, 2 * can_ry, w, h - 3 * can_ry
    return 0, 0, w, h


# ------------------------------------------------------------------ reading the slide
class Element:
    """One leaf of the slide, in slide EMU."""

    def __init__(self, kind, name, rect):
        self.kind, self.name, self.rect = kind, name, rect   # kind: box, line, label, other
        self.paths, self.paras = [], []                       # [(points, closed)], [(text, pt, bold, align)]
        self.text_rect, self.insets = rect, (91440, 45720, 91440, 45720)
        self.anchor, self.wrap, self.grows, self.scale = "ctr", True, False, 1.0
        self.line, self.line_w, self.dashed, self.filled = False, 12700, False, False
        self.ends, self.problem, self.placeholder = {}, None, False

    @property
    def text(self):
        return "\n".join(p[0] for p in self.paras).strip()


def _read_text(el, e, default_align):
    body = el.find(f"{P}txBody")
    if body is None:
        return
    bp = body.find(f"{A}bodyPr")
    if bp is not None:
        e.insets = tuple(int(bp.get(k, d)) for k, d in (("lIns", 91440), ("tIns", 45720), ("rIns", 91440),
                                                         ("bIns", 45720)))
        e.anchor = {"t": "t", "ctr": "ctr", "b": "b"}.get(bp.get("anchor"), e.anchor)
        e.wrap = bp.get("wrap") != "none"
        e.grows = bp.find(f"{A}spAutoFit") is not None
        fit = bp.find(f"{A}normAutofit")
        if fit is not None and fit.get("fontScale"):
            e.scale = int(fit.get("fontScale")) / 100000.0
        if bp.get("vert") not in (None, "horz"):
            e.problem = "un texto vertical"
    for p in body.findall(f"{A}p"):
        parts, size, bold = [], None, False
        for child in p:
            tag = child.tag.split("}")[-1]
            if tag in ("r", "fld"):
                parts.append(child.findtext(f"{A}t") or "")
                rpr = child.find(f"{A}rPr")
                if size is None and rpr is not None and rpr.get("sz"):
                    size, bold = int(rpr.get("sz")) / 100.0, rpr.get("b") in ("1", "true")
            elif tag == "br":
                parts.append("\n")
        end = p.find(f"{A}endParaRPr")
        if size is None and end is not None and end.get("sz"):
            size = int(end.get("sz")) / 100.0
        ppr = p.find(f"{A}pPr")
        algn = ppr.get("algn") if ppr is not None else None
        e.paras.append(("".join(parts), size or 18.0, bold, {"l": "l", "ctr": "ctr", "r": "r"}.get(algn, default_align)))
    if not e.text:
        e.paras = []


def _shape(el, xf, tag):
    sppr = el.find(f"{P}spPr")
    xfrm = sppr.find(f"{A}xfrm") if sppr is not None else None
    if xfrm is None or xfrm.find(f"{A}off") is None or xfrm.find(f"{A}ext") is None:
        return None   # a placeholder that takes its place from the layout: slide text, never a figure
    off, ext = xfrm.find(f"{A}off"), xfrm.find(f"{A}ext")
    x0, y0 = xf.pt(int(off.get("x")), int(off.get("y")))
    w, h = int(ext.get("cx")) * xf.sx, int(ext.get("cy")) * xf.sy
    cnv = el.find(f".//{P}cNvPr")
    geom, cust = sppr.find(f"{A}prstGeom"), sppr.find(f"{A}custGeom")
    prst = geom.get("prst") if geom is not None else ("custom" if cust is not None else "rect")
    text_box = el.find(f"{P}nvSpPr/{P}cNvSpPr") is not None and el.find(f"{P}nvSpPr/{P}cNvSpPr").get("txBox") == "1"
    style = el.find(f"{P}style")
    ln = sppr.find(f"{A}ln")
    ln_ref = style.find(f"{A}lnRef") if style is not None else None
    fill_ref = style.find(f"{A}fillRef") if style is not None else None
    no_line = ln is not None and ln.find(f"{A}noFill") is not None
    painted = ln is not None and any(ln.find(f"{A}{t}") is not None for t in ("solidFill", "gradFill", "pattFill"))
    e = Element("box", cnv.get("name", "") if cnv is not None else "", (x0, y0, w, h))
    e.placeholder = el.find(f"{P}nvSpPr/{P}nvPr/{P}ph") is not None
    e.line = not no_line and (painted or (ln_ref is not None and ln_ref.get("idx", "0") != "0"))
    e.line_w = int(ln.get("w")) if ln is not None and ln.get("w") else (12700 if painted else 9525)
    dash = ln.find(f"{A}prstDash") if ln is not None else None
    e.dashed = dash is not None and dash.get("val") not in (None, "solid")
    e.filled = sppr.find(f"{A}noFill") is None and (
        any(sppr.find(f"{A}{t}") is not None for t in ("solidFill", "gradFill", "pattFill", "blipFill"))
        or (fill_ref is not None and fill_ref.get("idx", "0") != "0"))
    is_line = tag == "cxnSp" or prst in LINES or prst.startswith(("curvedConnector", "bentConnector"))
    if is_line:
        e.kind = "line"
    elif text_box or (not e.line and not e.filled):
        e.kind = "label"
    _read_text(el, e, "l" if e.kind == "label" else "ctr")
    if e.kind == "label" and not e.paras:
        return None   # an invisible shape without text draws nothing
    rot = int(xfrm.get("rot", 0)) / 60000.0
    flh, flv = xfrm.get("flipH") == "1", xfrm.get("flipV") == "1"
    if e.paras and rot % 360:
        e.problem = "un texto girado"
    if sppr.find(f"{A}blipFill") is not None:
        e.problem = "una forma rellena con una imagen"
    cx, cy = x0 + w / 2, y0 + h / 2
    r = math.radians(rot)

    def tr(p):
        px, py = p
        if flh:
            px = w - px
        if flv:
            py = h - py
        px, py = x0 + px - cx, y0 + py - cy
        return cx + px * math.cos(r) - py * math.sin(r), cy + px * math.sin(r) + py * math.cos(r)
    if prst == "custom":
        e.problem = "una forma libre"
    elif e.kind == "line":
        if prst.startswith("curvedConnector"):
            e.problem = "un conector curvo"
        elif prst not in LINES:
            e.problem = "un conector con varios quiebres"
        else:
            e.paths = [([tr(p) for p in _line_path(prst, w, h, geom)], False)]
            for end in ("headEnd", "tailEnd"):
                x = ln.find(f"{A}{end}") if ln is not None else None
                if x is not None and x.get("type", "none") != "none":
                    e.ends[end] = (x.get("type"), x.get("w", "med"), x.get("len", "med"))
    elif e.kind == "box":
        if prst not in SHAPES:
            e.problem = e.problem or "una forma que el programa no dibuja igual"
        else:
            kind, fixed = SHAPES[prst]
            e.paths = [([tr(p) for p in pts], closed) for pts, closed in _outline(kind, w, h, geom, fixed)]
            ry = min(w, h) * (fixed if fixed is not None else _adj(geom, "adj", 0.25)) / 2 if kind == "can" else 0
            tx, ty, tw, th = _text_area(kind, w, h, ry)
            e.text_rect = (x0 + tx, y0 + ty, tw, th)
    if rot % 360 and e.kind != "line":
        xs = [p[0] for pts, _ in e.paths for p in pts] or [x0, x0 + w]
        ys = [p[1] for pts, _ in e.paths for p in pts] or [y0, y0 + h]
        e.rect = (min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys))
    elif e.kind == "line" and e.paths:
        xs, ys = [p[0] for p in e.paths[0][0]], [p[1] for p in e.paths[0][0]]
        e.rect = (min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys))
    return e


OTHER = {"pic": "una imagen", "graphicFrame": "un objeto incrustado", "AlternateContent": "un elemento especial "
         "(SmartArt, ecuación o dibujo a mano)", "contentPart": "un dibujo a mano"}


def _other(el, xf, tag):
    problem = OTHER[tag]
    if tag == "graphicFrame":
        data = el.find(f".//{A}graphicData")
        uri = data.get("uri", "") if data is not None else ""
        problem = ("una tabla" if "table" in uri else "un gráfico" if "chart" in uri else "un SmartArt"
                   if "diagram" in uri else problem)
    xfrm = el.find(f"{P}xfrm") if tag == "graphicFrame" else next(el.iter(f"{A}xfrm"), None)
    if xfrm is None or xfrm.find(f"{A}off") is None:
        return None
    off, ext = xfrm.find(f"{A}off"), xfrm.find(f"{A}ext")
    x0, y0 = xf.pt(int(off.get("x")), int(off.get("y")))
    cnv = next(el.iter(f"{P}cNvPr"), None)
    e = Element("other", cnv.get("name", "") if cnv is not None else "",
                (x0, y0, int(ext.get("cx")) * xf.sx, int(ext.get("cy")) * xf.sy))
    e.problem = problem
    return e


def _leaves(parent, xf, rotated, out):
    for el in parent:
        tag = el.tag.split("}")[-1]
        if tag == "grpSp":
            xfrm = el.find(f"{P}grpSpPr/{A}xfrm")
            turned = rotated or (xfrm is not None and int(xfrm.get("rot", 0)) % 21600000 != 0)
            _leaves(el, xf.child(xfrm) if xfrm is not None else xf, turned, out)
        elif tag in ("sp", "cxnSp"):
            e = _shape(el, xf, tag)
            if e is not None:
                if rotated:
                    e.problem = "un grupo girado"
                out.append(e)
        elif tag in OTHER:
            e = _other(el, xf, tag)
            if e is not None:
                out.append(e)
    return out


def _inside(point, rect, margin=0):
    x, y = point
    return rect[0] - margin <= x <= rect[0] + rect[2] + margin and rect[1] - margin <= y <= rect[1] + rect[3] + margin


def _center(rect):
    return rect[0] + rect[2] / 2, rect[1] + rect[3] / 2


def _union(rects):
    return (min(r[0] for r in rects), min(r[1] for r in rects), max(r[0] + r[2] for r in rects) - min(r[0] for r in rects),
            max(r[1] + r[3] for r in rects) - min(r[1] for r in rects))


def _contains(outer, inner):
    return (outer[0] <= inner[0] and outer[1] <= inner[1] and inner[0] + inner[2] <= outer[0] + outer[2]
            and inner[1] + inner[3] <= outer[1] + outer[3])


def _plain(text):
    return " ".join(str(text).split()).casefold()


class Figure:
    def __init__(self, elements, where):
        self.elements, self.where = elements, where

    def parts(self):
        """[(index, text)] of every element with text, in the slide's order."""
        return [(i, e.text) for i, e in enumerate(self.elements) if e.text]

    def find(self, text, nth=None):
        """The index of the element whose text is `text` (spaces and capitals do not matter); `nth` (from 1) picks one
        of several with the same text."""
        hits = [i for i, t in self.parts() if _plain(t) == _plain(text)]
        if not hits:
            listed = "; ".join(f"«{t}»" for _, t in self.parts()[:20])
            # way-out: exletters
            raise LetterError(f"en {self.where} no hay una caja con el texto «{text}»: escriba el texto de una caja tal "
                              f"como está en la figura ({listed})")
        if len(hits) > 1 and nth is None:
            # way-out: exletters
            raise LetterError(f"el texto «{text}» está en {len(hits)} cajas de {self.where}: agregue «vez» (de 1 a "
                              f"{len(hits)}, en el orden de la diapositiva) para decir cuál")
        if nth is not None and not (isinstance(nth, int) and 1 <= nth <= len(hits)):
            # way-out: exletters
            raise LetterError(f"el texto «{text}» está en {len(hits)} caja(s) de {self.where}: «vez» va de 1 a "
                              f"{len(hits)}")
        return hits[(nth or 1) - 1]


def figure(deck, slide_no, group=None):
    """The figure of a slide: at least MIN_BOXES boxes with text and MIN_LINES lines or connectors, with what lies on
    and around them (the texts written over a box, the labels of the lines); the title, text boxes and decoration
    away from it, and a card behind it, are left out. `group` (from 1, in the slide's order) takes only that group of
    shapes. Raises FigureError."""
    from pptx import Presentation
    prs = Presentation(str(deck))
    slides = prs.slides
    if not (isinstance(slide_no, int) and 1 <= slide_no <= len(slides)):
        # way-out: exseen
        raise MissingFigure(f"la presentación tiene {len(slides)} diapositivas y no hay diapositiva {slide_no}")
    tree = slides[slide_no - 1].shapes._spTree
    where = f"la diapositiva {slide_no}"
    if group is not None:
        groups = [el for el in tree if el.tag == f"{P}grpSp"]
        if not (isinstance(group, int) and 1 <= group <= len(groups)):
            # way-out: exseen
            raise MissingFigure(f"{where} tiene {len(groups)} grupo(s) de formas y no hay grupo {group}")
        where = f"el grupo {group} de la diapositiva {slide_no}"
        g = groups[group - 1]
        xfrm = g.find(f"{P}grpSpPr/{A}xfrm")
        turned = xfrm is not None and int(xfrm.get("rot", 0)) % 21600000 != 0
        leaves = _leaves(g, Xf().child(xfrm) if xfrm is not None else Xf(), turned, [])
    else:
        leaves = _leaves(tree, Xf(), False, [])
    area = prs.slide_width * prs.slide_height
    els = [e for e in leaves if not e.placeholder and e.rect[2] * e.rect[3] <= 0.5 * area]
    boxes = [e for e in els if e.kind == "box"]
    for lab in [e for e in els if e.kind == "label"]:
        # The deck engine writes the text of a box in a text box on top of it: that text is the box's.
        holders = [b for b in boxes if not b.paras and _inside(_center(lab.rect), b.rect)]
        if holders:
            b = min(holders, key=lambda b: b.rect[2] * b.rect[3])
            b.paras, b.insets, b.wrap, b.scale = lab.paras, lab.insets, lab.wrap, lab.scale
            b.text_rect = (lab.rect[0], b.rect[1], lab.rect[2], b.rect[3])
            b.anchor = "ctr"
            b.problem = b.problem or lab.problem
            lab.kind = "merged"
    textual = [b for b in boxes if b.paras]
    lines = [e for e in els if e.kind == "line"]
    if len(textual) < MIN_BOXES or len(lines) < MIN_LINES:
        # way-out: exseen
        raise MissingFigure(f"{where} no tiene una figura hecha con formas: una figura lleva al menos {MIN_BOXES} cajas "
                          f"con texto unidas por al menos {MIN_LINES} líneas o conectores (tiene {len(textual)} caja(s) "
                          f"con texto y {len(lines)} línea(s))")
    core = _union([e.rect for e in textual + lines])
    margin = 0.03 * prs.slide_width
    chosen = []
    for e in els:
        if e.kind == "merged":
            continue
        if e in textual or e in lines:
            chosen.append(e)
        elif not _inside(_center(e.rect), core, 0 if e.kind == "label" else margin):
            continue   # a title, a caption, a text box or a decoration away from the figure
        elif e.kind == "box" and not e.paras and sum(_contains(e.rect, b.rect) for b in textual) >= 2:
            continue   # a card behind the figure
        else:
            chosen.append(e)
    problems = []
    for e in chosen:
        if e.problem:
            item = e.problem + (f" («{e.text}»)" if e.text else "")
            if item not in problems:
                problems.append(item)
    if problems:
        listed = ", ".join(problems[:-1]) + " y " + problems[-1] if len(problems) > 1 else problems[0]
        # way-out: exfigure
        raise FigureError(f"{where} tiene {listed}: el programa no puede redibujar eso tal como se enseñó. Elija otra "
                          "figura (o un grupo de esta que no lo tenga), una imagen marcada como contenido, o quite la "
                          "parte y pase sus puntos a otra")
    return Figure(chosen, where)


# ------------------------------------------------------------------ drawing
def _wrap(draw, text, font, width):
    """The lines of a paragraph wrapped at `width` px (None: no wrapping), or None when one word is wider."""
    out = []
    for chunk in text.replace("\v", "\n").split("\n"):
        if width is None:
            out.append(chunk)
            continue
        cur = ""
        for word in chunk.split(" "):
            trial = (cur + " " + word).strip() if cur else word
            if cur and draw.textlength(trial, font=font) > width:
                out.append(cur)
                cur = word
            else:
                cur = trial
            if draw.textlength(cur, font=font) > width:
                return None
        out.append(cur)
    return out


def _layout(draw, e, s, k, at, regular, bold):
    """The text of an element laid out in its box: [(line, font, px height, align)], its printed size, its area in px.
    Starts at the deck's size (printed: size × s), never under MIN_PT, and shrinks to MIN_PT at the least."""
    x, y, w, h = e.text_rect
    # The deck's margins inside the box, printed at most MAX_INSET_PT: the text uses the box, not its margins.
    gap = MAX_INSET_PT / 72 * EMU / s
    left, top, right, bottom = (min(v, gap) for v in e.insets)
    if e.kind == "box":   # a text written over a box keeps the same small margin from the box's edges
        left = max(left, e.rect[0] + gap - x)
        right = max(right, x + w - (e.rect[0] + e.rect[2] - gap))
    w_px, h_px = max(1.0, (w - left - right) * k), max(1.0, (h - top - bottom) * k)
    printed = [size * e.scale * s for _, size, _, _ in e.paras]
    f = max(1.0, MIN_PT / min(printed))
    wide = e.kind == "label" and not e.wrap
    tall = e.kind == "label"   # a text box grows with its text: only its width binds
    while True:
        lines, fits = [], True
        for (text, size, b, align), pt in zip(e.paras, printed):
            px = pt * f / 72 * DPI * SS
            font = _font(bold if b else regular, px)
            wrapped = _wrap(draw, text, font, None if wide else w_px + SS)
            if wrapped is None:
                fits = False
                break
            lines += [(ln, font, px * 1.2, align) for ln in wrapped]
        if fits and (tall or sum(ln[2] for ln in lines) <= h_px + 2 * SS):
            return lines, min(printed) * f, (*at(x + left, y + top), w_px, h_px)
        f *= 0.95
        if min(printed) * f < MIN_PT - 1e-9:
            # way-out: exfigure
            raise FigureError(f"el texto «{e.text}» no entra completo en su caja ni con letra de {MIN_PT} puntos "
                              f"(en la figura impresa en el examen): elija otra figura o un grupo de "
                              "esta cuyos textos entren, o quite la parte y pase sus puntos a otra")


def _polyline(draw, pts, width, dashed):
    if not dashed:
        draw.line(pts, fill=0, width=width, joint="curve")
        return
    dash = width * 4
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        length = math.hypot(bx - ax, by - ay)
        for i in range(0, int(length // dash) + 1, 2):
            t0, t1 = i * dash / max(length, 1), min(1, (i + 1) * dash / max(length, 1))
            draw.line([(ax + (bx - ax) * t0, ay + (by - ay) * t0), (ax + (bx - ax) * t1, ay + (by - ay) * t1)],
                      fill=0, width=width)


def _head(draw, a, b, kind, w, ln, width):
    """An arrowhead at b, coming from a, sized as PowerPoint sizes it (w, len: sm, med, lg times the line width)."""
    ang = math.atan2(b[1] - a[1], b[0] - a[0])
    least = 4.5 / 72 * DPI * SS   # a head never smaller than 4.5 pt
    length = max(width * HEAD.get(ln, 3.0), least)
    half = max(width * HEAD.get(w, 3.0), least * 0.8) / 2

    def p(dl, dw):
        return (b[0] - dl * math.cos(ang) - dw * math.sin(ang), b[1] - dl * math.sin(ang) + dw * math.cos(ang))
    if kind in ("triangle", "stealth"):
        draw.polygon([b, p(length, half), p(length * (0.7 if kind == "stealth" else 1), 0), p(length, -half)], fill=0)
    elif kind == "arrow":
        draw.line([p(length, half), b, p(length, -half)], fill=0, width=width, joint="curve")
    elif kind == "diamond":
        draw.polygon([b, p(length / 2, half), p(length, 0), p(length / 2, -half)], fill=0)
    elif kind == "oval":
        draw.ellipse([b[0] - half, b[1] - half, b[0] + half, b[1] + half], fill=0)
    return length if kind in ("triangle", "stealth", "diamond", "oval") else 0


def _disc(draw, center, r, letter, font):
    x, y = center
    draw.ellipse((x - r, y - r, x + r, y + r), fill=255, outline=0, width=max(2, int(r / 6)))
    box = draw.textbbox((0, 0), letter, font=font)
    draw.text((x - (box[2] - box[0]) / 2 - box[0], y - (box[3] - box[1]) / 2 - box[1]), letter, font=font, fill=0)


def _crossings(a, b, rects):
    hit = set()
    for n in range(1, 40):
        t = n / 40
        pt = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
        hit |= {i for i, r in enumerate(rects) if _inside(pt, r)}
    return len(hit)


def render(fig, out, letters=(), key=False, max_width=6.5, max_height=8.0):
    """Draw the figure black on white in `out` (PNG at DPI), at most max_width × max_height printed inches.
    letters: [(letter, element index, "caja" | "flecha")]: «caja» empties the box and writes its letter inside;
    «flecha» points at the part with an arrow from outside the figure, with the letter at its start, and the part is
    printed empty too. key=True is the teacher's answer sheet: every text, each letter beside its box or at its arrow.
    Returns {path, width, height (inches), note (the font used when not Arial), texts (the texts drawn), letters
    ({letter: (x, y) px}), sizes ({index: printed pt}), heads (arrowheads drawn)}. Raises FigureError."""
    regular, bold, note = fonts()
    els = fig.elements
    x0, y0, fw, fh = _union([e.rect for e in els])
    side = ARROW_IN if any(form == "flecha" for _, _, form in letters) else 0.0
    s = min(1.0, (max_width - 2 * (PAD_IN + side)) * EMU / max(fw, 1), (max_height - 2 * (PAD_IN + side)) * EMU / max(fh, 1))
    k = s * DPI * SS / EMU
    pad = (PAD_IN + side) * DPI * SS
    W, H = int(fw * k + 2 * pad), int(fh * k + 2 * pad)
    img = Image.new("L", (W, H), 255)
    d = ImageDraw.Draw(img)

    def at(x, y):
        return (x - x0) * k + pad, (y - y0) * k + pad
    layouts, sizes = {}, {}
    for i, e in enumerate(els):
        if e.paras:
            layouts[i] = _layout(d, e, s, k, at, regular, bold)
            sizes[i] = round(layouts[i][1], 2)
    # A part named by a letter is always printed empty for the student, also when an arrow points at it: its text
    # would give the answer away (creator review, 2026-11-24).
    emptied = set() if key else {i for _, i, _form in letters}
    heads = 0
    for i, e in enumerate(els):
        width = max(1, int(round(max(MIN_LINE_PT, e.line_w / 12700 * s) / 72 * DPI * SS)))
        for pts, closed in e.paths:
            q = [at(*p) for p in pts]
            if closed and e.filled:
                d.polygon(q, fill=255)
            if e.kind == "line" or e.line or e.filled:   # a filled box without an outline gets its edge
                seq = list(q)
                if e.kind == "line":
                    for end, idx, nxt in (("headEnd", 0, 1), ("tailEnd", -1, -2)):
                        if end in e.ends:
                            cut = _head(d, q[nxt], q[idx], *e.ends[end], width)
                            heads += 1
                            ax, ay = q[nxt]
                            bx, by = q[idx]
                            length = math.hypot(bx - ax, by - ay) or 1
                            t = max(0.0, 1 - cut * 0.8 / length)
                            seq[idx] = (ax + (bx - ax) * t, ay + (by - ay) * t)
                _polyline(d, seq + [seq[0]] if closed else seq, width, e.dashed)
        if i in layouts and i not in emptied:
            lines, _, (tx, ty, tw, th) = layouts[i]
            total = sum(ln[2] for ln in lines)
            y = ty + {"t": 0, "ctr": (th - total) / 2, "b": th - total}[e.anchor]
            for text, font, lh, align in lines:
                lw = d.textlength(text, font=font)
                x = tx + {"l": 0, "ctr": (tw - lw) / 2, "r": tw - lw}[align]
                d.text((x, y + (lh - font.size) / 2), text, fill=0, font=font)
                y += lh
    texts = [e.text for i, e in enumerate(els) if i in layouts and i not in emptied]
    r = LETTER_PT * 0.8 / 72 * DPI * SS
    letter_font = _font(bold, LETTER_PT / 72 * DPI * SS)
    rects = [(*at(e.rect[0], e.rect[1]), e.rect[2] * k, e.rect[3] * k) for e in els]
    marks = {}
    for letter, i, form in letters:
        e = els[i]
        bx, by, bw, bh = rects[i]
        if form == "caja":
            if key:
                pos = (bx, by)
            else:
                tx, ty, tw, th = (*at(e.text_rect[0], e.text_rect[1]), e.text_rect[2] * k, e.text_rect[3] * k)
                if min(bw, bh) < 2 * r + 2 * SS:
                    # way-out: exletters
                    raise LetterError(f"la caja «{e.text}» es muy pequeña para escribir su letra dentro: señálela con "
                                      "una flecha («forma»: «flecha»)")
                pos = (tx + tw / 2, ty + th / 2)
        else:
            gap = 3 * SS
            cx, cy = bx + bw / 2, by + bh / 2
            options = [((r + gap, cy), (bx - gap, cy)), ((W - r - gap, cy), (bx + bw + gap, cy)),
                       ((cx, r + gap), (cx, by - gap)), ((cx, H - r - gap), (cx, by + bh + gap))]
            others = [rc for n, rc in enumerate(rects) if n != i and els[n].kind != "line"]
            start, end = min(options, key=lambda o: (_crossings(o[0], o[1], others),
                                                     math.hypot(o[1][0] - o[0][0], o[1][1] - o[0][1])))
            width = max(2, int(round(1.0 / 72 * DPI * SS)))
            ang = math.atan2(end[1] - start[1], end[0] - start[0])
            begin = (start[0] + r * math.cos(ang), start[1] + r * math.sin(ang))
            cut = _head(d, begin, end, "triangle", "med", "med", width)
            length = math.hypot(end[0] - begin[0], end[1] - begin[1]) or 1
            t = max(0.0, 1 - cut * 0.8 / length)
            d.line([begin, (begin[0] + (end[0] - begin[0]) * t, begin[1] + (end[1] - begin[1]) * t)], fill=0,
                   width=width)
            pos = start
        _disc(d, pos, r, letter, letter_font)
        marks[letter] = (pos[0] / SS, pos[1] / SS)
    ink = img.point(lambda v: 255 - v).getbbox() or (0, 0, W, H)   # crop the unused room around the figure
    edge = int(PAD_IN * DPI * SS)
    crop = (max(0, ink[0] - edge), max(0, ink[1] - edge), min(W, ink[2] + edge), min(H, ink[3] + edge))
    img = img.crop(crop)
    marks = {m: (x - crop[0] / SS, y - crop[1] / SS) for m, (x, y) in marks.items()}
    img = img.resize((img.width // SS, img.height // SS), Image.LANCZOS)
    img.save(str(out), dpi=(DPI, DPI))
    return {"path": str(out), "width": img.width / DPI, "height": img.height / DPI, "note": note, "texts": texts,
            "letters": marks, "sizes": sizes, "heads": heads}
