"""Preview renderer for profe-nakama decks: draws chosen slides of a PPTX to PNG with Pillow, from the XML geometry.

It is an APPROXIMATION of PowerPoint, faithful enough to judge contrast, wrapping, centering, equal sizes and
alignment. It never opens PowerPoint, Keynote, LibreOffice or Quick Look.

Drawn: slide background (solid, linear and radial gradients, a picture: noise, blur or the design's own image), preset shapes (rect, roundRect, ellipse,
round2SameRect, triangle, hexagon, chevron, diamond, cloud, flowChartOffpageConnector, arc, circularArrow),
custom geometry, solid/gradient/pattern fills with alpha, outlines (solid and dashed), connectors with arrow heads,
outer shadows and glows, group transforms, pictures (JPEG/PNG, including the PNG fallback of SVG icons, cropped to
their rounded geometry) and text with the deck's real fonts (the job's fonts folder, --fonts): insets, anchors, alignment, exact or
percentage line spacing, paragraph spacing, word wrapping (a word wider than its box is broken by characters, like
PowerPoint does) and wrap="none".

Text model (shared with verificar_entrega.py): each line is `pitch` tall (spcPts, or spcPct x font height); the
baseline sits at pitch * ascent / (ascent + descent) from the top of the line (calibrated against a PowerPoint
screenshot of the badges: error under 1 px).

Usage:  pn preview.py <deck.pptx> <out_dir> --fonts <fonts_dir> [--slides 52-97] [--scale 1.5] [--sheets]
--sheets also writes thumbnail sheets, four slides an image (hoja-05-08.png), for the visual review.
<fonts_dir> holds the deck's TTF/OTF files (e.g. ~/.profe-nakama/topics/<Tema>/fonts). Each typeface the
deck names («Lexend SemiBold», «Manrope») is matched to those files by the family and style stored in each font.
"""
import io
import math
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
RNS = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
EMU_PX = 9525.0
# Weight of each style name, to pick the closest non-bold file when a family lacks «Regular».
STYLE_WEIGHT = {"thin": 100, "hairline": 100, "extralight": 200, "ultralight": 200, "light": 300, "regular": 400,
                "book": 400, "roman": 400, "medium": 500, "semibold": 600, "demibold": 600, "demi": 600, "bold": 700,
                "extrabold": 800, "ultrabold": 800, "heavy": 900, "black": 900, "extrablack": 950, "ultrablack": 950}


# The weight words cut off the end of a legacy family name («Lexend SemiBold» / «Regular» → «Lexend» / «SemiBold»): only
# the words the plugin always cut, never the newer ones that can end a family's own name («Roman» of «Times New Roman»)
NAME_TAIL_WEIGHTS = {"thin", "extralight", "light", "regular", "book", "medium", "semibold", "demibold", "bold",
                     "extrabold", "black"}


def style_weight(style):
    """The weight a style name holds, by the longest weight word in it («condensedbold» 700, «extrablack» 950,
    «lightitalic» 300); 400 when it names none."""
    found = [w for w in STYLE_WEIGHT if w in style]
    return STYLE_WEIGHT[max(found, key=len)] if found else 400
FAMILIES = {}        # family -> {style (lower case, no spaces): file path}
DEFAULT_FACE = ""    # used when a run names no typeface: the family that has a «Regular» style
_FONTS = {}


def font_names(path, index=0, data=None):
    """(family, style) of a TTF/OTF, or of face `index` of a collection (.ttc): the typographic names (name IDs 16 and
    17) when present, else the legacy ones (IDs 1 and 2). Static fonts list weights such as SemiBold as separate legacy families («Lexend SemiBold» /
    «Regular»), so the typographic names are needed to group them under one family («Lexend» / «SemiBold»)."""
    import font_files
    data = Path(path).read_bytes() if data is None else data      # the bytes, when the caller already read them
    # A font may name its styles in many languages (the system fonts of macOS and Windows: «Regular», «Normal»,
    # «Cursiva»…): font_files.names reads every font in the same language order, English first.
    names = font_files.names(data, font_files.offsets(data)[index])
    if not names:
        return ImageFont.truetype(str(path), 10, index=index).getname()
    family = names.get(16) or names.get(1)
    style = names.get(17) or names.get(2) or "Regular"
    if not family:
        family, style = ImageFont.truetype(str(path), 10, index=index).getname()
    # Without typographic names, a weight may still sit at the end of the legacy family («Lexend SemiBold»).
    words = family.split()
    if style.lower() == "regular":
        for n in (2, 1):
            tail = "".join(words[-n:]).lower()
            if len(words) > n and tail in NAME_TAIL_WEIGHTS:
                return " ".join(words[:-n]), "".join(words[-n:])
    return family, style


def use_fonts(fonts_dir):
    """Index the job's font files by the family and style each face declares: single fonts (.ttf, .otf) and every
    face of a collection (.ttc), indexed by its spec («Optima.ttc#1», font_files)."""
    global DEFAULT_FACE
    import font_files
    FAMILIES.clear(); _FONTS.clear()
    for f in sorted(Path(fonts_dir).iterdir()):
        if f.suffix.lower() in (".ttf", ".otf", ".ttc"):
            for index in range(font_files.count(f)):
                family, style = font_names(f, index)
                if family.startswith("."):     # Apple's own interface faces («.SF NS»): no deck can name them
                    continue
                FAMILIES.setdefault(family, {})[style.lower().replace(" ", "")] = font_files.spec(f, index)
    if not FAMILIES:
        # invariant: the job's fonts folder is filled at the design stage; an empty folder is a wrong call (nofonts)
        sys.exit(f"No hay fuentes .ttf, .otf ni .ttc en {fonts_dir}")
    with_regular = [fam for fam, styles in FAMILIES.items() if "regular" in styles]
    DEFAULT_FACE = (with_regular or sorted(FAMILIES))[0]


def font_file(face, bold):
    """File (its spec, font_files: «Optima.ttc#1» for a face of a collection) for a typeface name as the deck writes it
    («Lexend SemiBold», «Manrope») and its bold flag."""
    family = next((fam for fam in sorted(FAMILIES, key=len, reverse=True)
                   if face == fam or face.startswith(fam + " ")), DEFAULT_FACE)
    styles = FAMILIES[family]
    matched = face == family or face.startswith(family + " ")
    hint = (face[len(family):].strip().lower().replace(" ", "") or "regular") if matched else "regular"
    # A bold run takes the family's Bold, the heavier file a deck embeds as the bold of a lighter weight («Lexend
    # SemiBold» → Lexend Bold). A face that names a weight as heavy as Bold or heavier («Arial Black») has nothing
    # heavier: PowerPoint bolds that same file, so it is measured with its own.
    named_heavy = hint in styles and style_weight(hint) >= STYLE_WEIGHT["bold"]
    if bold and "bold" in styles and not named_heavy:
        return styles["bold"]
    if hint in styles:
        return styles[hint]
    # the weight the face names exists only in italics («Fraunces 72pt Light» with only Fraunces-LightItalic): that
    # file has the weight PowerPoint draws, never another weight
    same_weight = [s for s in styles if hint != "regular" and s.startswith(hint) and s[len(hint):] == "italic"]
    if same_weight:
        return styles[same_weight[0]]
    # no style of that name: the upright style nearest to a regular weight (an italic only when the family has nothing
    # upright), never the first file of the folder
    plain = [s for s in styles if s != "bold" and "italic" not in s] or [s for s in styles if s != "bold"] or list(styles)
    return styles[min(plain, key=lambda s: abs(style_weight(s) - 400))]


# ------------------------------------------------------------------ fonts and text model
def font(face, bold, size_px):
    key = (face, bool(bold), round(size_px * 4) / 4)
    if key not in _FONTS:
        import font_files
        _FONTS[key] = font_files.open_font(font_file(face, bold), max(1, int(round(size_px * 4))))
    return _FONTS[key]


def text_w(txt, face, bold, size_px):
    return font(face, bold, size_px).getlength(txt) * 0.25


def metrics(face, bold, size_px):
    asc, desc = font(face, bold, size_px).getmetrics()
    return asc * 0.25, desc * 0.25


def glyph_missing(ch, face, bold):
    """True when the font has no glyph for ch (it would render the .notdef box)."""
    if ch.isspace():
        return False
    f = font(face, bold, 50)
    nd = f.getmask("￿").getbbox(), f.getlength("￿")
    return (f.getmask(ch).getbbox(), f.getlength(ch)) == nd


def _int(el, attr, default=0):
    v = el.get(attr) if el is not None else None
    return int(v) if v is not None else default


def body_props(txBody):
    bp = txBody.find(A + "bodyPr")
    ins = (_int(bp, "lIns", 91440) / EMU_PX, _int(bp, "tIns", 45720) / EMU_PX,
           _int(bp, "rIns", 91440) / EMU_PX, _int(bp, "bIns", 45720) / EMU_PX)
    anchor = bp.get("anchor", "t") if bp is not None else "t"
    wrap = bp.get("wrap", "square") if bp is not None else "square"
    return ins, anchor, wrap


def paragraphs(txBody):
    """[{align, pitch_pt or None, pct, before, after, runs:[(text, size_pt, face, bold, color)]}]"""
    out = []
    for p in txBody.findall(A + "p"):
        ppr = p.find(A + "pPr")
        algn = ppr.get("algn", "l") if ppr is not None else "l"
        pts = p.find(A + "pPr/" + A + "lnSpc/" + A + "spcPts")
        pct = p.find(A + "pPr/" + A + "lnSpc/" + A + "spcPct")
        bef = p.find(A + "pPr/" + A + "spcBef/" + A + "spcPts")
        aft = p.find(A + "pPr/" + A + "spcAft/" + A + "spcPts")
        runs = []
        for r in p.findall(A + "r"):
            rpr = r.find(A + "rPr")
            t = r.find(A + "t")
            size = _int(rpr, "sz", 1800) / 100.0
            bold = rpr is not None and rpr.get("b") == "1"
            lat = rpr.find(A + "latin") if rpr is not None else None
            face = lat.get("typeface") if lat is not None else DEFAULT_FACE
            clr = rpr.find(A + "solidFill/" + A + "srgbClr") if rpr is not None else None
            color = clr.get("val") if clr is not None else "000000"
            runs.append(((t.text or "") if t is not None else "", size, face, bold, color))
        end = p.find(A + "endParaRPr")
        out.append(dict(align=algn, pitch=int(pts.get("val")) / 100.0 if pts is not None else None,
                        pct=int(pct.get("val")) / 100000.0 if pct is not None else 1.0,
                        before=int(bef.get("val")) / 100.0 if bef is not None else 0.0,
                        after=int(aft.get("val")) / 100.0 if aft is not None else 0.0,
                        runs=runs, empty_size=_int(end, "sz", 1800) / 100.0))
    return out


def _wrap_runs(runs, width, wrap):
    """Greedy word wrap of styled runs; a word wider than the line is broken by characters (as PowerPoint does).
    Returns lines: [[(text, size_pt, face, bold, color, width_px)]], plus a flag telling whether a word was broken."""
    tokens = []
    for (t, size, face, bold, color) in runs:
        for part in re.findall(r"\n|[^\S\n]+|[^\s]+", t):
            tokens.append((part, size, face, bold, color))
    lines, cur, cur_w, broken = [], [], 0.0, False

    def push(tok, w):
        nonlocal cur_w
        cur.append(tok + (w,))
        cur_w += w

    for tok in tokens:
        part, size, face, bold, color = tok
        px = size / 0.75
        if part == "\n":
            lines.append(cur)
            cur, cur_w = [], 0.0
            continue
        w = text_w(part, face, bold, px)
        if part.isspace():
            if cur:
                push(tok, w)
            continue
        if wrap == "none" or cur_w + w <= width + 0.01 or not cur:
            if wrap != "none" and w > width + 0.01:
                # break the word by characters
                broken = True
                piece = ""
                for ch in part:
                    cw = text_w(piece + ch, face, bold, px)
                    if cur_w + cw > width + 0.01 and (piece or cur):
                        if piece:
                            push((piece, size, face, bold, color), text_w(piece, face, bold, px))
                        lines.append(cur)
                        cur, cur_w, piece = [], 0.0, ch
                    else:
                        piece += ch
                if piece:
                    push((piece, size, face, bold, color), text_w(piece, face, bold, px))
            else:
                push(tok, w)
        else:
            # drop trailing spaces, new line
            while cur and cur[-1][0].isspace():
                cur_w -= cur[-1][5]
                cur.pop()
            lines.append(cur)
            cur, cur_w = [], 0.0
            if w > width + 0.01:
                tokens_again = [(part, size, face, bold, color)]
                sub, b2 = _wrap_runs([tokens_again[0]], width, wrap)
                broken = broken or b2
                for ln in sub[:-1]:
                    lines.append([x for x in ln])
                cur = list(sub[-1])
                cur_w = sum(x[5] for x in cur)
            else:
                push(tok, w)
    while cur and cur[-1][0].isspace():
        cur.pop()
    lines.append(cur)
    return lines, broken


def layout(txBody, w_px, h_px):
    """Lay out a text body inside a w x h box (design px). Returns dict(lines=[...], broken=bool, height=px) where
    each line = dict(x0, baseline, width, runs=[(text, size_pt, face, bold, color, x, width)])."""
    (li, ti, ri, bi), anchor, wrap = body_props(txBody)
    avail = w_px - li - ri
    out_lines, broken = [], False
    y = 0.0
    for k, par in enumerate(paragraphs(txBody)):
        runs = [r for r in par["runs"] if r[0] != ""]
        if not runs:
            size = par["empty_size"]
            face, bold = DEFAULT_FACE, False
            lines = [[]]
        else:
            lines, b = _wrap_runs(runs, avail, wrap)
            broken = broken or b
        y += par["before"] / 0.75
        for ln in lines:
            size = max((r[1] for r in ln), default=(max((r[1] for r in runs), default=par["empty_size"])))
            face = (ln or runs or [("", 0, DEFAULT_FACE, False, "")])[0][2]
            bold = (ln or runs or [("", 0, DEFAULT_FACE, False, "")])[0][3]
            asc, desc = metrics(face, bold, size / 0.75)
            pitch = par["pitch"] / 0.75 if par["pitch"] else (asc + desc) * par["pct"]
            base = y + pitch * asc / (asc + desc)
            width = sum(r[5] for r in ln)
            if par["align"] == "ctr":
                x0 = li + (avail - width) / 2
            elif par["align"] == "r":
                x0 = li + avail - width
            else:
                x0 = li
            xs, placed = x0, []
            for r in ln:
                placed.append(r[:5] + (xs, r[5]))
                xs += r[5]
            out_lines.append(dict(x0=x0, top=y, baseline=base, pitch=pitch, width=width, runs=placed))
            y += pitch
        y += par["after"] / 0.75
    total = y
    inner_h = h_px - ti - bi
    if anchor == "ctr":
        off = ti + (inner_h - total) / 2
    elif anchor == "b":
        off = ti + inner_h - total
    else:
        off = ti
    for ln in out_lines:
        ln["top"] += off
        ln["baseline"] += off
    return dict(lines=out_lines, broken=broken, height=total, avail=avail, wrap=wrap, insets=(li, ti, ri, bi))


_INK = {}


def ink_bbox(t, face, bold, size_px):
    """Ink bounds of a string relative to its left-baseline origin, at 4x (rendered: getbbox reports the advance box)."""
    key = (t, face, bool(bold), round(size_px, 2))
    if key not in _INK:
        f = font(face, bold, size_px)
        w = int(f.getlength(t)) + 4 * int(size_px * 4) + 40
        h = int(size_px * 4 * 3) + 40
        im = Image.new("L", (w, h), 0)
        ox, oy = 20 + int(size_px * 4), int(size_px * 4 * 2) + 20
        ImageDraw.Draw(im).text((ox, oy), t, font=f, fill=255, anchor="ls")
        bb = im.getbbox() or (ox, oy, ox, oy)
        _INK[key] = tuple(v * 0.25 for v in (bb[0] - ox, bb[1] - oy, bb[2] - ox, bb[3] - oy))
    return _INK[key]


def visible_text_bbox(lay):
    """Ink bounds (design px, relative to the box) of laid-out text, from the real glyph outlines."""
    xs0, ys0, xs1, ys1 = [], [], [], []
    for ln in lay["lines"]:
        for (t, size, face, bold, color, x, w) in ln["runs"]:
            if not t.strip():
                continue
            bb = ink_bbox(t, face, bold, size / 0.75)
            xs0.append(x + bb[0])
            xs1.append(x + bb[2])
            ys0.append(ln["baseline"] + bb[1])
            ys1.append(ln["baseline"] + bb[3])
    if not xs0:
        return None
    return min(xs0), min(ys0), max(xs1), max(ys1)


def label_bbox(lay):
    """The box a label is centred by (design px, relative to the box): its visible letters from side to side, and from
    the top of its letters without accents (a capital, an ascender, or the x-height of a lowercase word) down to the
    baseline of its last line, so a descender (g, p) or an accent (Ó) never moves the label off centre (notes 12 and
    19 of the beta test). A number's digits stand between the same lines."""
    import unicodedata
    xs0, xs1, tops = [], [], []
    for ln in lay["lines"]:
        for (t, size, face, bold, color, x, w) in ln["runs"]:
            if not t.strip():
                continue
            bb = ink_bbox(t, face, bold, size / 0.75)
            xs0.append(x + bb[0])
            xs1.append(x + bb[2])
            bare = "".join(ch for ch in unicodedata.normalize("NFD", t) if not unicodedata.combining(ch))
            tops.append(ln["baseline"] + ink_bbox(bare, face, bold, size / 0.75)[1])
    if not xs0:
        return None
    last = max(ln["baseline"] for ln in lay["lines"] if any(r[0].strip() for r in ln["runs"]))
    return min(xs0), min(tops), max(xs1), last


# ------------------------------------------------------------------ geometry tree
def _xfrm(el):
    x = el.find(A + "xfrm")
    if x is None:
        x = el.find(P + "xfrm")
    return x


def flatten(slide):
    """Leaf shapes of a python-pptx slide in z-order with absolute boxes in design px.
    Each leaf: dict(el, tag, name, box=(x, y, w, h), top=index of top-level ancestor, top_el, depth, flipH, flipV)."""
    leaves = []
    tree = slide._element.find(P + "cSld/" + P + "spTree")

    def walk(parent, M, top_idx, top_el, depth):
        for i, el in enumerate(parent):
            tag = el.tag.split("}")[1]
            if tag not in ("sp", "grpSp", "pic", "cxnSp", "graphicFrame"):
                continue
            ti = i if top_idx is None else top_idx
            te = el if top_el is None else top_el
            nv = el.find(".//" + P + "cNvPr")
            name = nv.get("name", "") if nv is not None else ""
            if tag == "grpSp":
                gp = el.find(P + "grpSpPr")
                xf = gp.find(A + "xfrm")
                off, ext = xf.find(A + "off"), xf.find(A + "ext")
                choff, chext = xf.find(A + "chOff"), xf.find(A + "chExt")
                ox, oy = int(off.get("x")), int(off.get("y"))
                ex, ey = int(ext.get("cx")), int(ext.get("cy"))
                cx_, cy_ = int(choff.get("x")), int(choff.get("y"))
                cex, cey = int(chext.get("cx")) or 1, int(chext.get("cy")) or 1
                sx, sy = ex / cex, ey / cey
                # child -> parent: X = ox + (x - cx_) * sx; compose with M (parent -> slide)
                m2 = (M[0] * sx, M[1] * sy, M[0] * (ox - cx_ * sx) + M[2], M[1] * (oy - cy_ * sy) + M[3])
                leaves.append(dict(el=el, tag=tag, name=name, group=True, top=ti, top_el=te, depth=depth,
                                   box=_box(M, ox, oy, ex, ey)))
                walk(el, m2, ti, te, depth + 1)
                continue
            sppr = el.find(P + "spPr")
            xf = sppr.find(A + "xfrm") if sppr is not None else None
            if xf is None:
                xf = _xfrm(el)
            if xf is None:
                continue
            off, ext = xf.find(A + "off"), xf.find(A + "ext")
            box = _box(M, int(off.get("x")), int(off.get("y")), int(ext.get("cx")), int(ext.get("cy")))
            leaves.append(dict(el=el, tag=tag, name=name, group=False, top=ti, top_el=te, depth=depth, box=box,
                               flipH=xf.get("flipH") == "1", flipV=xf.get("flipV") == "1"))

    walk(tree, (1.0, 1.0, 0.0, 0.0), None, None, 0)
    return leaves


def _box(M, x, y, w, h):
    return ((M[0] * x + M[2]) / EMU_PX, (M[1] * y + M[3]) / EMU_PX, M[0] * w / EMU_PX, M[1] * h / EMU_PX)


# ------------------------------------------------------------------ colours and fills
def hex_rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _clr(el):
    """(r, g, b, a) of an a:srgbClr element (alpha 0-1)."""
    if el is None:
        return None
    s = el.find(A + "srgbClr")
    if s is None:
        return None
    a = s.find(A + "alpha")
    return hex_rgb(s.get("val")) + ((int(a.get("val")) / 100000.0) if a is not None else 1.0,)


def fill_of(sppr):
    """('none'|'solid'|'lin'|'rad'|'patt', data) of a spPr / bgPr."""
    if sppr is None:
        return ("none", None)
    if sppr.find(A + "noFill") is not None:
        return ("none", None)
    sf = sppr.find(A + "solidFill")
    if sf is not None:
        return ("solid", _clr(sf))
    gf = sppr.find(A + "gradFill")
    if gf is not None:
        stops = sorted((int(gs.get("pos")) / 100000.0, _clr(gs)) for gs in gf.find(A + "gsLst"))
        lin = gf.find(A + "lin")
        if lin is not None:
            return ("lin", (stops, int(lin.get("ang", 0)) / 60000.0))
        path = gf.find(A + "path")
        ftr = path.find(A + "fillToRect") if path is not None else None
        rect = tuple(_int(ftr, k, 50000) / 100000.0 for k in ("l", "t", "r", "b"))
        return ("rad", (stops, rect))
    pf = sppr.find(A + "pattFill")
    if pf is not None:
        fg, bg = _clr(pf.find(A + "fgClr")), _clr(pf.find(A + "bgClr"))
        k = 0.1
        return ("solid", tuple(int(fg[i] * k + bg[i] * (1 - k)) for i in range(3)) + (1.0,))
    if sppr.find(A + "blipFill") is not None:
        return ("none", None)
    return ("none", None)


def mean_color(fill):
    """Representative opaque colour of a fill (gradients: average of their stops)."""
    kind, d = fill
    if kind == "solid":
        return d
    if kind in ("lin", "rad"):
        cs = [c for _, c in d[0]]
        return tuple(sum(c[i] for c in cs) / len(cs) for i in range(3)) + (min(c[3] for c in cs),)
    return None


def gradient_array(fill, w, h):
    """RGBA float array (h, w, 4) for a gradient over a w x h box."""
    stops, extra = fill[1]
    yy, xx = np.mgrid[0:h, 0:w].astype(float)
    if fill[0] == "lin":
        ang = math.radians(extra)
        dx, dy = math.cos(ang), math.sin(ang)
        proj = (xx - w / 2) * dx + (yy - h / 2) * dy
        span = abs(w / 2 * dx) + abs(h / 2 * dy)
        t = (proj / (2 * span) + 0.5) if span else np.zeros_like(xx)
    else:
        l, tt, r, b = extra
        cx, cy = w * (l + (1 - r)) / 2, h * (tt + (1 - b)) / 2
        d = np.hypot(xx - cx, yy - cy)
        maxd = max(math.hypot(px - cx, py - cy) for px in (0, w) for py in (0, h))
        t = d / maxd
    t = np.clip(t, 0, 1)
    out = np.zeros((h, w, 4))
    pos = [s[0] for s in stops]
    for ch in range(4):
        vals = [(s[1][ch] if ch < 3 else s[1][3] * 255) for s in stops]
        out[..., ch] = np.interp(t, pos, vals)
    return out


def bg_image(slide):
    """The slide's background picture (noise, blur or the design's own image), or None."""
    blip = slide._element.find(P + "cSld/" + P + "bg/" + P + "bgPr/" + A + "blipFill/" + A + "blip")
    if blip is None:
        return None
    im = blip_image(slide, blip)
    return im.convert("RGB") if im is not None else None


def bg_color_at(slide, x, y):
    """Background colour (r, g, b) of the slide at design px (x, y)."""
    img = bg_image(slide)
    if img is not None:
        return img.getpixel((int(min(img.width - 1, max(0, x * img.width / 1280))),
                             int(min(img.height - 1, max(0, y * img.height / 720)))))
    bgpr = slide._element.find(P + "cSld/" + P + "bg/" + P + "bgPr")
    fill = fill_of(bgpr)
    if fill[0] == "solid":
        return fill[1][:3]
    if fill[0] in ("lin", "rad"):
        arr = gradient_array(fill, 128, 72)
        xi, yi = int(min(127, max(0, x / 10))), int(min(71, max(0, y / 10)))
        return tuple(arr[yi, xi, :3])
    return (255, 255, 255)


# ------------------------------------------------------------------ shape outlines
def _adj(el, idx, default):
    av = el.find(".//" + A + "avLst")
    if av is None:
        return default
    gds = av.findall(A + "gd")
    names = ["adj", "adj1"] if idx == 0 else ["adj2"]
    for gd in gds:
        if gd.get("name") in names:
            m = re.search(r"val (-?\d+)", gd.get("fmla", ""))
            if m:
                return int(m.group(1))
    return default


def _rrect_pts(x, y, w, h, rtl, rtr, rbr, rbl, n=10):
    pts = []

    def corner(cx, cy, r, a0):
        if r <= 0:
            pts.append((cx, cy))
            return
        for k in range(n + 1):
            a = math.radians(a0 + 90 * k / n)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    corner(x + rtl, y + rtl, rtl, 180) if rtl else pts.append((x, y))
    corner(x + w - rtr, y + rtr, rtr, 270) if rtr else pts.append((x + w, y))
    corner(x + w - rbr, y + h - rbr, rbr, 0) if rbr else pts.append((x + w, y + h))
    corner(x + rbl, y + h - rbl, rbl, 90) if rbl else pts.append((x, y + h))
    return pts


def _bez(p0, p1, p2, p3, n=16):
    out = []
    for k in range(1, n + 1):
        t = k / n
        a = (1 - t) ** 3
        b = 3 * (1 - t) ** 2 * t
        c = 3 * (1 - t) * t * t
        d = t ** 3
        out.append((a * p0[0] + b * p1[0] + c * p2[0] + d * p3[0], a * p0[1] + b * p1[1] + c * p2[1] + d * p3[1]))
    return out


def outline(el, x, y, w, h, flipH=False, flipV=False):
    """List of (points, closed) polylines of a shape, in design px."""
    sppr = el.find(P + "spPr")
    if el.tag == P + "cxnSp":
        p0 = (x + (w if flipH else 0), y + (h if flipV else 0))
        p1 = (x + (0 if flipH else w), y + (0 if flipV else h))
        return [([p0, p1], False)]
    cg = sppr.find(A + "custGeom") if sppr is not None else None
    if cg is not None:
        out = []
        for path in cg.findall(A + "pathLst/" + A + "path"):
            pw, ph = int(path.get("w", 1)) or 1, int(path.get("h", 1)) or 1
            sx, sy = w / pw, h / ph
            cur, pts, closed = (0, 0), [], False
            for cmd in path:
                t = cmd.tag.split("}")[1]
                ptsx = [(int(p.get("x")) * sx + x, int(p.get("y")) * sy + y) for p in cmd.findall(A + "pt")]
                if t == "moveTo":
                    if len(pts) > 1:
                        out.append((pts, False))
                    pts = [ptsx[0]]
                elif t == "lnTo":
                    pts.append(ptsx[0])
                elif t == "cubicBezTo":
                    pts.extend(_bez(pts[-1], *ptsx))
                elif t == "close":
                    out.append((pts, True))
                    pts = []
            if len(pts) > 1:
                out.append((pts, False))
        return out
    geom = sppr.find(A + "prstGeom") if sppr is not None else None
    prst = geom.get("prst") if geom is not None else "rect"
    m = min(w, h)
    if prst == "roundRect":
        r = m * _adj(geom, 0, 16667) / 100000.0
        return [(_rrect_pts(x, y, w, h, r, r, r, r), True)]
    if prst == "round2SameRect":
        r1 = m * _adj(geom, 0, 16667) / 100000.0
        r2 = m * _adj(geom, 1, 0) / 100000.0
        return [(_rrect_pts(x, y, w, h, r1, r1, r2, r2), True)]
    if prst in ("ellipse", "cloud"):
        pts = [(x + w / 2 + w / 2 * math.cos(2 * math.pi * k / 96), y + h / 2 + h / 2 * math.sin(2 * math.pi * k / 96)) for k in range(96)]
        return [(pts, True)]
    if prst == "triangle":
        return [([(x + w / 2, y), (x + w, y + h), (x, y + h)], True)]
    if prst == "diamond":
        return [([(x + w / 2, y), (x + w, y + h / 2), (x + w / 2, y + h), (x, y + h / 2)], True)]
    if prst == "hexagon":
        k = m * 0.25
        return [([(x + k, y), (x + w - k, y), (x + w, y + h / 2), (x + w - k, y + h), (x + k, y + h), (x, y + h / 2)], True)]
    if prst == "chevron":
        k = m * 0.5
        return [([(x, y), (x + w - k, y), (x + w, y + h / 2), (x + w - k, y + h), (x, y + h), (x + k, y + h / 2)], True)]
    if prst == "flowChartOffpageConnector":
        return [([(x, y), (x + w, y), (x + w, y + h * 0.8), (x + w / 2, y + h), (x, y + h * 0.8)], True)]
    if prst in ("arc", "circularArrow"):
        a0 = _adj(geom, 0, 16200000) / 60000.0
        a1 = _adj(geom, 1, 0) / 60000.0
        if a1 <= a0:
            a1 += 360
        pts = [(x + w / 2 + w / 2 * math.cos(math.radians(a0 + (a1 - a0) * k / 48)),
                y + h / 2 + h / 2 * math.sin(math.radians(a0 + (a1 - a0) * k / 48))) for k in range(49)]
        return [(pts, False)]
    return [([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], True)]


def line_of(el):
    sppr = el.find(P + "spPr")
    ln = sppr.find(A + "ln") if sppr is not None else None
    if ln is None or ln.find(A + "noFill") is not None:
        return None
    c = _clr(ln.find(A + "solidFill"))
    if c is None:
        return None
    dash = ln.find(A + "prstDash")
    return dict(color=c, w=_int(ln, "w", 9525) / EMU_PX, dash=dash.get("val") if dash is not None else None,
                head=ln.find(A + "tailEnd") is not None and ln.find(A + "tailEnd").get("type") not in (None, "none"))


def effects_of(el):
    sppr = el.find(P + "spPr")
    eff = sppr.find(A + "effectLst") if sppr is not None else None
    out = {}
    if eff is None:
        return out
    sh = eff.find(A + "outerShdw")
    if sh is not None:
        out["shadow"] = dict(blur=_int(sh, "blurRad") / EMU_PX, dist=_int(sh, "dist") / EMU_PX,
                             dir=_int(sh, "dir") / 60000.0, color=_clr(sh))
    gl = eff.find(A + "glow")
    if gl is not None:
        out["glow"] = dict(rad=_int(gl, "rad") / EMU_PX, color=_clr(gl))
    return out


# ------------------------------------------------------------------ renderer
class Canvas:
    def __init__(self, scale=1.5, ss=2):
        self.k = scale * ss
        self.ss = ss
        self.W, self.H = int(1280 * self.k), int(720 * self.k)
        self.img = Image.new("RGBA", (self.W, self.H), (255, 255, 255, 255))

    def P(self, pts):
        return [(px * self.k, py * self.k) for px, py in pts]

    def paste_color(self, mask, color_rgba, alpha=1.0):
        """Composite a full-canvas L mask with a colour."""
        r, g, b, a = color_rgba
        layer = Image.new("RGBA", (self.W, self.H), (int(r), int(g), int(b), 0))
        m = mask if (a * alpha) >= 0.999 else mask.point(lambda v: int(v * a * alpha))
        layer.putalpha(m)
        self.img.alpha_composite(layer)

    def paste_array(self, mask, arr):
        arr = arr.copy()
        arr[..., 3] = arr[..., 3] * (np.asarray(mask, dtype=float) / 255.0)
        layer = Image.fromarray(arr.clip(0, 255).astype("uint8"))
        self.img.alpha_composite(layer)


def _bbox_pts(polys):
    xs = [p[0] for pts, _ in polys for p in pts]
    ys = [p[1] for pts, _ in polys for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def _local(cv, polys, pad):
    """Local tile (x0, y0, w, h) in canvas px covering polys + pad."""
    x0, y0, x1, y1 = _bbox_pts(polys)
    x0, y0 = int(max(0, x0 * cv.k - pad)), int(max(0, y0 * cv.k - pad))
    x1, y1 = int(min(cv.W, x1 * cv.k + pad + 1)), int(min(cv.H, y1 * cv.k + pad + 1))
    return x0, y0, max(1, x1 - x0), max(1, y1 - y0)


def _shape_mask(cv, polys, tile, filled=True, stroke=0.0, dash=None):
    x0, y0, w, h = tile
    m = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(m)
    for pts, closed in polys:
        q = [(px * cv.k - x0, py * cv.k - y0) for px, py in pts]
        if filled and closed and len(q) > 2:
            d.polygon(q, fill=255)
        if stroke > 0:
            seq = q + ([q[0]] if closed else [])
            if dash:
                seq_list = _dash(seq, stroke * 3.0, stroke * 2.0)
            else:
                seq_list = [seq]
            for s in seq_list:
                if len(s) > 1:
                    d.line(s, fill=255, width=max(1, int(round(stroke))), joint="curve")
                    r = stroke / 2
                    for e in (s[0], s[-1]):
                        d.ellipse((e[0] - r, e[1] - r, e[0] + r, e[1] + r), fill=255)
    return m


def _dash(seq, on, off):
    out, cur, left, drawing = [], [seq[0]], on, True
    for a, b in zip(seq, seq[1:]):
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        pos = 0.0
        while L - pos > left:
            pos += left
            t = pos / L
            p = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
            if drawing:
                cur.append(p)
                out.append(cur)
            cur = [p]
            drawing = not drawing
            left = on if drawing else off
        left -= L - pos
        if drawing:
            cur.append(b)
        else:
            cur = [b]
    if drawing and len(cur) > 1:
        out.append(cur)
    return out


def _full(cv, tile, local):
    full = Image.new("L", (cv.W, cv.H), 0)
    full.paste(local, (tile[0], tile[1]))
    return full


def draw_effects(cv, polys, eff, filled):
    if "shadow" in eff and eff["shadow"]["color"]:
        s = eff["shadow"]
        blur = s["blur"] * cv.k
        dx = s["dist"] * math.cos(math.radians(s["dir"])) * cv.k
        dy = s["dist"] * math.sin(math.radians(s["dir"])) * cv.k
        pad = int(blur * 2 + abs(dx) + abs(dy) + 4)
        tile = _local(cv, polys, pad)
        m = _shape_mask(cv, [([(px + dx / cv.k, py + dy / cv.k) for px, py in pts], c) for pts, c in polys], tile, True)
        m = m.filter(ImageFilter.GaussianBlur(blur / 2.2))
        cv.paste_color(_full(cv, tile, m), s["color"])
    if "glow" in eff and eff["glow"]["color"]:
        g = eff["glow"]
        rad = g["rad"] * cv.k
        tile = _local(cv, polys, int(rad * 2 + 4))
        m = _shape_mask(cv, polys, tile, True)
        m = m.filter(ImageFilter.MaxFilter(_odd(rad * 0.6))).filter(ImageFilter.GaussianBlur(rad / 2.5))
        cv.paste_color(_full(cv, tile, m), g["color"])


def _odd(v):
    n = max(1, int(v))
    return n if n % 2 else n + 1


def draw_fill(cv, polys, fill):
    kind, d = fill
    if kind == "none":
        return
    tile = _local(cv, polys, 2)
    m = _shape_mask(cv, polys, tile, True)
    if kind == "solid":
        cv.paste_color(_full(cv, tile, m), d)
        return
    x0, y0, x1, y1 = _bbox_pts(polys)
    bw, bh = max(1, int((x1 - x0) * cv.k)), max(1, int((y1 - y0) * cv.k))
    arr = gradient_array(fill, bw, bh)
    full_arr = np.zeros((cv.H, cv.W, 4))
    ox, oy = int(x0 * cv.k), int(y0 * cv.k)
    hh, ww = min(bh, cv.H - oy), min(bw, cv.W - ox)
    full_arr[max(0, oy):oy + hh, max(0, ox):ox + ww] = arr[max(0, -oy):hh, max(0, -ox):ww]
    cv.paste_array(_full(cv, tile, m), full_arr)


def draw_line(cv, polys, ln):
    if not ln:
        return
    w = ln["w"] * cv.k
    tile = _local(cv, polys, int(w * 3 + 8))
    m = _shape_mask(cv, polys, tile, False, stroke=w, dash=ln["dash"])
    if ln["head"]:
        pts = polys[0][0]
        (ax, ay), (bx, by) = pts[-2], pts[-1]
        ang = math.atan2(by - ay, bx - ax)
        L, Wd = max(3 * ln["w"], 9), max(3 * ln["w"], 9)
        tip = (bx, by)
        base = (bx - L * math.cos(ang), by - L * math.sin(ang))
        left = (base[0] + Wd / 2 * math.sin(ang), base[1] - Wd / 2 * math.cos(ang))
        right = (base[0] - Wd / 2 * math.sin(ang), base[1] + Wd / 2 * math.cos(ang))
        ImageDraw.Draw(m).polygon([((px * cv.k - tile[0]), (py * cv.k - tile[1])) for px, py in (tip, left, right)], fill=255)
    cv.paste_color(_full(cv, tile, m), ln["color"])


def text_rect(el, box):
    """Text rectangle of a shape: preset geometries reserve part of their box (OOXML presetShapeDefinitions txRect).
    roundRect: inset min(w, h) * adj * 0.29289 on every side; ellipse: 14.645 % of each dimension per side.
    Text boxes and rectangles use the whole box. This is why a word can wrap inside a pill although the pill box
    is wider than the word (the «Mied/o» defect)."""
    x, y, w, h = box
    if el.tag != P + "sp" or (el.find(P + "nvSpPr/" + P + "cNvSpPr") is not None
                               and el.find(P + "nvSpPr/" + P + "cNvSpPr").get("txBox") == "1"):
        return box
    geom = el.find(P + "spPr/" + A + "prstGeom")
    prst = geom.get("prst") if geom is not None else "rect"
    if prst == "roundRect":
        k = min(w, h) * _adj(geom, 0, 16667) / 100000.0 * 0.29289
        return (x + k, y + k, w - 2 * k, h - 2 * k)
    if prst == "round2SameRect":
        k1 = min(w, h) * _adj(geom, 0, 16667) / 100000.0 * 0.29289
        k2 = min(w, h) * _adj(geom, 1, 0) / 100000.0 * 0.29289
        k = max(k1, k2)
        return (x + k, y + k1, w - 2 * k, h - k1 - k2)
    if prst == "ellipse":
        return (x + w * 0.14645, y + h * 0.14645, w * 0.7071, h * 0.7071)
    return box


def draw_text(cv, el, box):
    txb = el.find(P + "txBody")
    if txb is None:
        return
    x, y, w, h = text_rect(el, box)
    lay = layout(txb, w, h)
    d = ImageDraw.Draw(cv.img)
    for ln in lay["lines"]:
        for (t, size, face, bold, color, rx, rw) in ln["runs"]:
            if not t.strip():
                continue
            import font_files
            fnt = font_files.open_font(font_file(face, bold), max(1, int(round(size / 0.75 * cv.k))))
            d.text(((x + rx) * cv.k, (y + ln["baseline"]) * cv.k), t, font=fnt, fill=hex_rgb(color) + (255,), anchor="ls")


SVG_BLIP = "{http://schemas.microsoft.com/office/drawing/2016/SVG/main}svgBlip"


def blip_image(slide, blip, px=512):
    """The picture of a blip: its raster copy, or, when the deck keeps only the SVG (PowerPoint for Mac drops the PNG
    copy of an icon when it saves; Beta 2026-11-03), the SVG drawn at `px`. None when it has neither."""
    rid = blip.get(RNS + "embed")
    if rid:
        return Image.open(io.BytesIO(slide.part.related_part(rid).blob))
    svg = blip.find(".//" + SVG_BLIP)
    if svg is None or not svg.get(RNS + "embed"):
        return None
    from pptx_icons import render_png
    return Image.open(io.BytesIO(render_png(slide.part.related_part(svg.get(RNS + "embed")).blob, px)))


def draw_picture(cv, slide, el, box):
    blip = el.find(P + "blipFill/" + A + "blip")
    if blip is None:
        return
    im = blip_image(slide, blip, max(64, int(max(box[2], box[3]) * cv.k)))
    if im is None:
        return
    im = im.convert("RGBA")
    src = el.find(P + "blipFill/" + A + "srcRect")
    if src is not None:
        iw, ih = im.size
        l, t, r, b = (_int(src, k) / 100000.0 for k in ("l", "t", "r", "b"))
        im = im.crop((int(l * iw), int(t * ih), int(iw * (1 - r)), int(ih * (1 - b))))
    x, y, w, h = box
    tw, th = max(1, int(round(w * cv.k))), max(1, int(round(h * cv.k)))
    im = im.resize((tw, th), Image.LANCZOS)
    polys = outline(el, x, y, w, h)
    tile = (int(x * cv.k), int(y * cv.k), tw, th)
    m = _shape_mask(cv, polys, tile, True)
    a = np.asarray(im.split()[3], dtype=float) * np.asarray(m, dtype=float) / 255.0
    im.putalpha(Image.fromarray(a.astype("uint8")))
    layer = Image.new("RGBA", (cv.W, cv.H), (0, 0, 0, 0))
    layer.paste(im, (tile[0], tile[1]))
    cv.img.alpha_composite(layer)


def render_slide(slide, scale=1.5, ss=2):
    cv = Canvas(scale, ss)
    bgpr = slide._element.find(P + "cSld/" + P + "bg/" + P + "bgPr")
    fill = fill_of(bgpr)
    if fill[0] == "solid":
        cv.img = Image.new("RGBA", (cv.W, cv.H), tuple(int(v) for v in fill[1][:3]) + (255,))
    elif fill[0] in ("lin", "rad"):
        arr = gradient_array(fill, cv.W // 4, cv.H // 4)
        arr[..., 3] = 255
        cv.img = Image.fromarray(arr.astype("uint8")).resize((cv.W, cv.H), Image.BILINEAR)
    picture = bg_image(slide)
    if picture is not None:
        cv.img = picture.resize((cv.W, cv.H), Image.LANCZOS).convert("RGBA")
    for lf in flatten(slide):
        if lf["group"]:
            continue
        el, (x, y, w, h) = lf["el"], lf["box"]
        if lf["tag"] == "pic":
            draw_effects(cv, outline(el, x, y, w, h), effects_of(el), True)
            draw_picture(cv, slide, el, lf["box"])
            continue
        if lf["tag"] not in ("sp", "cxnSp"):
            continue
        polys = outline(el, x, y, w, h, lf.get("flipH"), lf.get("flipV"))
        fill = fill_of(el.find(P + "spPr")) if lf["tag"] == "sp" else ("none", None)
        eff = effects_of(el)
        if eff:
            draw_effects(cv, polys, eff, fill[0] != "none")
        draw_fill(cv, polys, fill)
        draw_line(cv, polys, line_of(el))
        draw_text(cv, el, lf["box"])
    out = cv.img.convert("RGB")
    if ss > 1:
        out = out.resize((cv.W // ss, cv.H // ss), Image.LANCZOS)
    return out


def parse_range(s, n):
    out = []
    for part in s.split(","):
        if "-" in part:
            a, b = part.split("-")
            out.extend(range(int(a), int(b) + 1))
        else:
            out.append(int(part))
    return [k for k in out if 1 <= k <= n]


SHEET_TILE = 772     # px: two tiles a row fill 1568 px, the widest image that is read without being shrunk
SHEET_GAP = 8
SHEET_LABEL = 30
SHEET_SLIDES = 4    # slides a sheet


def thumbnail(image):
    """The copy of a rendered slide a sheet shows: kept in memory instead of the full image (a full slide is about
    8 MB, its thumbnail about 1 MB)."""
    return image.convert("RGB").resize((SHEET_TILE, round(SHEET_TILE * 9 / 16)), Image.LANCZOS)


def sheet_name(numbers):
    """«hoja-05-08.png» for consecutive slides, «hoja-03_09_40.png» for others, «hoja-07.png» for one."""
    if len(numbers) == 1:
        return f"hoja-{numbers[0]:02d}.png"
    if numbers == list(range(numbers[0], numbers[0] + len(numbers))):
        return f"hoja-{numbers[0]:02d}-{numbers[-1]:02d}.png"
    return "hoja-" + "_".join(f"{n:02d}" for n in numbers) + ".png"


def sheets(rendered, outdir, per_sheet=SHEET_SLIDES):
    """Thumbnail sheets for the visual review (creator, 2026-12-01, odd task presentacion-consumo S3): `rendered` is
    [(slide number, image or its thumbnail)], four slides a sheet in two columns, each under its number, so one image
    read looks at four slides; the large slide (diapositiva-NN.png) is opened only when a tile looks wrong. Each sheet
    is named by its slides (sheet_name). Sheets of earlier runs stay in the folder until kuma's cleanup: only the
    sheets a run prints are that run's. Returns [(path, numbers)]."""
    outdir = Path(outdir)
    tile_h = round(SHEET_TILE * 9 / 16)
    try:
        label_font = ImageFont.load_default(size=22)
    except TypeError:            # Pillow before 10.1: the bitmap default font
        label_font = ImageFont.load_default()
    made = []
    for start in range(0, len(rendered), per_sheet):
        group = rendered[start:start + per_sheet]
        rows = (len(group) + 1) // 2
        width = 2 * SHEET_TILE + 3 * SHEET_GAP
        height = rows * (tile_h + SHEET_LABEL) + (rows + 1) * SHEET_GAP
        sheet = Image.new("RGB", (width, height), (255, 255, 255))
        draw = ImageDraw.Draw(sheet)
        for i, (number, image) in enumerate(group):
            x = SHEET_GAP + (i % 2) * (SHEET_TILE + SHEET_GAP)
            y = SHEET_GAP + (i // 2) * (tile_h + SHEET_LABEL + SHEET_GAP)
            draw.text((x, y + 2), f"Diapositiva {number}", fill=(20, 20, 20), font=label_font)
            thumb = image if image.size == (SHEET_TILE, tile_h) and image.mode == "RGB" else thumbnail(image)
            sheet.paste(thumb, (x, y + SHEET_LABEL))
            draw.rectangle([x - 1, y + SHEET_LABEL - 1, x + SHEET_TILE, y + SHEET_LABEL + tile_h], outline=(120, 120, 120))
        numbers = [n for n, _ in group]
        path = outdir / sheet_name(numbers)
        sheet.save(path)
        made.append((path, numbers))
    return made


def main(argv):
    from pptx import Presentation
    deck, outdir = Path(argv[0]), Path(argv[1])
    rng = argv[argv.index("--slides") + 1] if "--slides" in argv else None
    scale = float(argv[argv.index("--scale") + 1]) if "--scale" in argv else 1.5
    if "--fonts" not in argv:
        # invariant: usage error: the crew always passes --fonts to the preview
        sys.exit("Falta --fonts <carpeta con las fuentes de la presentación>")
    use_fonts(argv[argv.index("--fonts") + 1])
    prs = Presentation(str(deck))
    slides = list(prs.slides)
    idx = parse_range(rng, len(slides)) if rng else list(range(1, len(slides) + 1))
    outdir.mkdir(parents=True, exist_ok=True)
    pending, made = [], []
    for k in idx:
        im = render_slide(slides[k - 1], scale)
        im.save(outdir / f"diapositiva-{k:02d}.png")
        if "--sheets" in argv:
            pending.append((k, thumbnail(im)))   # only the small copy stays, and only until its sheet is drawn
            if len(pending) == SHEET_SLIDES:
                made += sheets(pending, outdir)
                pending = []
    made += sheets(pending, outdir)
    print(f"OK: {len(idx)} diapositivas en {outdir}")
    for path, numbers in made:
        print(f"Hoja: {path.name} (diapositivas {', '.join(map(str, numbers))})")


if __name__ == "__main__":
    main(sys.argv[1:])
