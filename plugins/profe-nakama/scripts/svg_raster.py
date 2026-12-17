"""Draws an icon SVG to a PNG with Pillow, numpy and lxml only: no outside program (rsvg-convert is never used, so it
works inside the launcher's cage and on Windows).

It covers what the five icon sets of pptx_icons use: path (every command, compact arc flags included), circle, ellipse,
rect (rx/ry), line, polyline, polygon and g, with transform; fill, stroke, stroke-width, stroke-linecap,
stroke-linejoin, fill-rule, opacity, fill-opacity, stroke-opacity (attributes, inherited, or in style="…").
clip-path is ignored (the sets clip to the whole canvas). Non-zero and even-odd fills are scanline winding on a
supersampled grid averaged down for anti-aliasing.

Anything else (gradients, filters, <style> classes, an element or command it does not know) is skipped, never an
exception: render() always returns a PNG, blank when the SVG cannot be read.
"""
import io
import math
import re

import numpy as np
from lxml import etree
from PIL import Image

SUPERSAMPLE = 4             # samples per pixel and axis
MAX_GRID = 3072             # the largest supersampled grid per axis (memory bound for big pictures)
NUM = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")
INHERIT = ("fill", "stroke", "stroke-width", "stroke-linecap", "stroke-linejoin", "fill-rule", "fill-opacity",
           "stroke-opacity")
SKIPPED = ("defs", "clipPath", "title", "desc", "mask", "style", "metadata", "linearGradient", "radialGradient",
           "pattern", "symbol", "marker", "filter", "foreignObject", "script")
NAMED = {"black": (0, 0, 0), "white": (255, 255, 255), "currentColor": (0, 0, 0), "red": (255, 0, 0),
         "green": (0, 128, 0), "blue": (0, 0, 255), "gray": (128, 128, 128), "grey": (128, 128, 128)}
IDENTITY = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)


def _color(v):
    """(r, g, b) of a paint, or None when there is no paint to draw (none, a gradient, something unknown)."""
    if v is None:
        return None
    v = v.strip()
    if v.startswith("#"):
        h = v[1:]
        if len(h) in (3, 4):
            h = "".join(c * 2 for c in h[:3])
        try:
            return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
        except ValueError:
            return None
    if v.startswith("rgb"):
        found = NUM.findall(v)
        return tuple(max(0, min(255, int(float(n)))) for n in found[:3]) if len(found) >= 3 else None
    return NAMED.get(v)


def _num(v, default=0.0):
    """A number with or without a unit («24», «24px»); the default when there is none."""
    found = NUM.match((v or "").strip())
    return float(found.group(0)) if found else default


# ---------------------------------------------------------------------------------------------------- transforms
def _mul(m, n):
    """The matrix that applies n first, then m (a, b, c, d, e, f as in SVG)."""
    return (m[0] * n[0] + m[2] * n[1], m[1] * n[0] + m[3] * n[1], m[0] * n[2] + m[2] * n[3], m[1] * n[2] + m[3] * n[3],
            m[0] * n[4] + m[2] * n[5] + m[4], m[1] * n[4] + m[3] * n[5] + m[5])


def _transform(text):
    """The matrix of a transform attribute (translate, scale, rotate, matrix, skewX, skewY); identity when unreadable."""
    m = IDENTITY
    for name, args in re.findall(r"(\w+)\s*\(([^)]*)\)", text or ""):
        v = [float(n) for n in NUM.findall(args)]
        if name == "translate" and v:
            t = (1, 0, 0, 1, v[0], v[1] if len(v) > 1 else 0)
        elif name == "scale" and v:
            t = (v[0], 0, 0, v[1] if len(v) > 1 else v[0], 0, 0)
        elif name == "rotate" and v:
            a = math.radians(v[0])
            c, s = math.cos(a), math.sin(a)
            t = (c, s, -s, c, 0, 0)
            if len(v) >= 3:
                t = _mul(_mul((1, 0, 0, 1, v[1], v[2]), t), (1, 0, 0, 1, -v[1], -v[2]))
        elif name == "matrix" and len(v) == 6:
            t = tuple(v)
        elif name == "skewX" and v:
            t = (1, 0, math.tan(math.radians(v[0])), 1, 0, 0)
        elif name == "skewY" and v:
            t = (1, math.tan(math.radians(v[0])), 0, 1, 0, 0)
        else:
            continue
        m = _mul(m, t)
    return m


def _apply(m, pts):
    return [(m[0] * x + m[2] * y + m[4], m[1] * x + m[3] * y + m[5]) for x, y in pts]


def _scale_of(m):
    return math.sqrt(abs(m[0] * m[3] - m[1] * m[2])) or 1.0


def _style(text):
    """{property: value} of a style attribute."""
    out = {}
    for part in (text or "").split(";"):
        key, sep, value = part.partition(":")
        if sep and key.strip():
            out[key.strip()] = value.strip()
    return out


# ---------------------------------------------------------------------------------------------------- geometry
def _bez(p0, p1, p2, p3, n):
    t = np.linspace(0, 1, n + 1)[1:, None]
    return list(map(tuple, (1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * p1 + 3 * (1 - t) * t ** 2 * p2 + t ** 3 * p3))


def _steps(pts, scale):
    length = sum(math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1)) * scale
    return max(4, min(200, int(length / 2)))


def _arc(p0, rx, ry, phi, fa, fs, p1, scale):
    x1, y1 = p0
    x2, y2 = p1
    if rx == 0 or ry == 0:
        return [p1]
    rx, ry = abs(rx), abs(ry)
    c, s = math.cos(math.radians(phi)), math.sin(math.radians(phi))
    dx, dy = (x1 - x2) / 2, (y1 - y2) / 2
    xp, yp = c * dx + s * dy, -s * dx + c * dy
    lam = xp ** 2 / rx ** 2 + yp ** 2 / ry ** 2
    if lam > 1:
        rx, ry = rx * math.sqrt(lam), ry * math.sqrt(lam)
    num = rx ** 2 * ry ** 2 - rx ** 2 * yp ** 2 - ry ** 2 * xp ** 2
    den = rx ** 2 * yp ** 2 + ry ** 2 * xp ** 2
    k = math.sqrt(max(0, num / den)) if den else 0
    if fa == fs:
        k = -k
    cxp, cyp = k * rx * yp / ry, -k * ry * xp / rx
    cx, cy = c * cxp - s * cyp + (x1 + x2) / 2, s * cxp + c * cyp + (y1 + y2) / 2

    def ang(ux, uy, vx, vy):
        return math.atan2(ux * vy - uy * vx, ux * vx + uy * vy)
    t1 = ang(1, 0, (xp - cxp) / rx, (yp - cyp) / ry)
    dt = ang((xp - cxp) / rx, (yp - cyp) / ry, (-xp - cxp) / rx, (-yp - cyp) / ry)
    if not fs and dt > 0:
        dt -= 2 * math.pi
    elif fs and dt < 0:
        dt += 2 * math.pi
    n = max(4, min(200, int(abs(dt) * max(rx, ry) * scale / 2)))
    out = []
    for i in range(1, n + 1):
        t = t1 + dt * i / n
        out.append((cx + rx * math.cos(t) * c - ry * math.sin(t) * s, cy + rx * math.cos(t) * s + ry * math.sin(t) * c))
    return out


FLAG = re.compile(r"\s*,?\s*([01])")
LETTER = re.compile(r"\s*,?\s*([MmZzLlHhVvCcSsQqTtAa])")
NUMBER = re.compile(r"\s*,?\s*(" + NUM.pattern + ")")
ARGS = {"M": 2, "L": 2, "H": 1, "V": 1, "C": 6, "S": 4, "Q": 4, "T": 2, "A": 7}


def _tokens(d):
    """Command letters and numbers; the two flags of an arc may be written without separators («a1 1 0 011 1»)."""
    out, i, cmd, count = [], 0, None, 0
    while i < len(d):
        m = LETTER.match(d, i)
        if m:
            cmd, count = m.group(1), 0
            out.append(cmd)
            i = m.end()
            continue
        if cmd in ("A", "a") and count % 7 in (3, 4):
            m = FLAG.match(d, i)
        else:
            m = NUMBER.match(d, i)
        if not m:
            if d[i:].strip(" ,\n\t\r") == "":
                break
            i += 1
            continue
        out.append(m.group(1))
        count += 1
        i = m.end()
    return out


def path_points(d, scale):
    """[(points, closed)] of a path's subpaths, curves flattened. A command it cannot read ends the path there."""
    toks = _tokens(d)
    subs, cur, start = [], [], (0.0, 0.0)
    x = y = 0.0
    cmd, prev_c, prev_q = None, None, None
    i = 0

    def nums(k):
        nonlocal i
        raw = toks[i:i + k]
        if len(raw) < k or any(re.match(r"[A-Za-z]", t) for t in raw):
            # invariant: caught inside path_points: an unreadable command ends the path, no document is refused
            raise ValueError("path")
        i += k
        return [float(v) for v in raw]
    try:
        while i < len(toks):
            t = toks[i]
            if re.match(r"[A-Za-z]", t):
                cmd = t
                i += 1
                if cmd in "Zz":
                    if cur:
                        subs.append((cur, True))
                    cur = []
                    x, y = start
                    prev_c = prev_q = None
                    continue
            if cmd is None:
                break
            rel = cmd.islower()
            C = cmd.upper()
            ox, oy = (x, y) if rel else (0.0, 0.0)
            if C not in ARGS:
                break
            if C == "M":
                a, b = nums(2)
                if cur:
                    subs.append((cur, False))
                x, y = ox + a, oy + b
                start = (x, y)
                cur = [(x, y)]
                cmd = "l" if rel else "L"
                prev_c = prev_q = None
                continue
            if not cur:
                cur = [(x, y)]
            if C == "L":
                a, b = nums(2)
                x, y = ox + a, oy + b
                cur.append((x, y))
                prev_c = prev_q = None
            elif C == "H":
                (a,) = nums(1)
                x = ox + a
                cur.append((x, y))
                prev_c = prev_q = None
            elif C == "V":
                (b,) = nums(1)
                y = oy + b
                cur.append((x, y))
                prev_c = prev_q = None
            elif C in "CS":
                if C == "C":
                    x1, y1, x2, y2, ex, ey = nums(6)
                    c1 = (ox + x1, oy + y1)
                else:
                    x2, y2, ex, ey = nums(4)
                    c1 = (2 * x - prev_c[0], 2 * y - prev_c[1]) if prev_c else (x, y)
                c2, e = (ox + x2, oy + y2), (ox + ex, oy + ey)
                pts = [(x, y), c1, c2, e]
                cur += _bez(*(np.array(p) for p in pts), _steps(pts, scale))
                prev_c, prev_q = c2, None
                x, y = e
            elif C in "QT":
                if C == "Q":
                    qx, qy, ex, ey = nums(4)
                    q = (ox + qx, oy + qy)
                else:
                    ex, ey = nums(2)
                    q = (2 * x - prev_q[0], 2 * y - prev_q[1]) if prev_q else (x, y)
                e = (ox + ex, oy + ey)
                c1 = (x + 2 / 3 * (q[0] - x), y + 2 / 3 * (q[1] - y))
                c2 = (e[0] + 2 / 3 * (q[0] - e[0]), e[1] + 2 / 3 * (q[1] - e[1]))
                pts = [(x, y), c1, c2, e]
                cur += _bez(*(np.array(p) for p in pts), _steps(pts, scale))
                prev_q, prev_c = q, None
                x, y = e
            elif C == "A":
                rx, ry, phi, fa, fs, ex, ey = nums(7)
                e = (ox + ex, oy + ey)
                cur += _arc((x, y), rx, ry, phi, int(fa), int(fs), e, scale)
                x, y = e
                prev_c = prev_q = None
    except ValueError:
        pass    # an unreadable command: what was read stays, the rest is skipped
    if cur:
        subs.append((cur, False))
    return subs


def _ellipse(cx, cy, rx, ry, scale):
    n = max(16, min(256, int(2 * math.pi * max(rx, ry) * scale / 2)))
    return [(cx + rx * math.cos(2 * math.pi * k / n), cy + ry * math.sin(2 * math.pi * k / n)) for k in range(n)]


def shape_points(el, scale):
    """[(points, closed)] of a basic shape in its own units; [] for an element it does not draw."""
    tag = etree.QName(el).localname

    def f(k, d=0.0):
        return _num(el.get(k), d)
    if tag == "path":
        return path_points(el.get("d", ""), scale)
    if tag == "circle":
        return [(_ellipse(f("cx"), f("cy"), f("r"), f("r"), scale), True)]
    if tag == "ellipse":
        return [(_ellipse(f("cx"), f("cy"), f("rx"), f("ry"), scale), True)]
    if tag == "line":
        return [([(f("x1"), f("y1")), (f("x2"), f("y2"))], False)]
    if tag in ("polyline", "polygon"):
        v = [float(n) for n in NUM.findall(el.get("points", ""))]
        return [(list(zip(v[0::2], v[1::2])), tag == "polygon")]
    if tag == "rect":
        x, y, w, h = f("x"), f("y"), f("width"), f("height")
        rx = _num(el.get("rx"), -1)
        ry = _num(el.get("ry"), -1)
        rx = rx if rx >= 0 else (ry if ry >= 0 else 0)
        ry = ry if ry >= 0 else rx
        rx, ry = min(rx, w / 2), min(ry, h / 2)
        if rx <= 0:
            return [([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], True)]
        d = (f"M{x + rx},{y} H{x + w - rx} A{rx},{ry} 0 0 1 {x + w},{y + ry} V{y + h - ry} A{rx},{ry} 0 0 1 {x + w - rx},{y + h} "
             f"H{x + rx} A{rx},{ry} 0 0 1 {x},{y + h - ry} V{y + ry} A{rx},{ry} 0 0 1 {x + rx},{y} Z")
        return path_points(d, scale)
    return []


# ---------------------------------------------------------------------------------------------------- painting
def _fill_mask(polys, n, evenodd, ss):
    """Coverage (n x n, 0..1) of polygons in pixel units, sampled on an ss-times finer grid."""
    N = n * ss
    diff = np.zeros((N, N + 1), np.int32)
    for pts in polys:
        if len(pts) < 3:
            continue
        p = np.asarray(pts, float) * ss
        q = np.roll(p, -1, axis=0)
        for (x0, y0), (x1, y1) in zip(p, q):
            if y0 == y1 or not all(map(math.isfinite, (x0, y0, x1, y1))):
                continue
            w = 1 if y1 > y0 else -1
            ya, yb = (y0, y1) if y0 < y1 else (y1, y0)
            r0, r1 = int(math.ceil(ya - 0.5)), int(math.ceil(yb - 0.5))
            r0, r1 = max(r0, 0), min(r1, N)
            if r0 >= r1:
                continue
            rows = np.arange(r0, r1)
            yc = rows + 0.5
            xs = x0 + (yc - y0) * (x1 - x0) / (y1 - y0)
            cols = np.clip(np.ceil(xs - 0.5), 0, N).astype(int)
            np.add.at(diff, (rows, cols), w)
    wind = np.cumsum(diff[:, :N], axis=1)
    inside = (wind % 2 != 0) if evenodd else (wind != 0)
    return inside.reshape(n, ss, n, ss).mean(axis=(1, 3))


def _ccw(pts):
    a = sum(pts[i][0] * pts[i - 1][1] - pts[i - 1][0] * pts[i][1] for i in range(len(pts)))
    return pts if a > 0 else pts[::-1]


def _stroke_polys(subs, w, cap, join, k):
    """Polygons (user units) whose union is the stroke, all oriented alike so non-zero gives the union."""
    out = []
    r = w / 2
    for pts, closed in subs:
        pts = [p for i, p in enumerate(pts) if i == 0 or math.dist(p, pts[i - 1]) > 1e-9]
        if closed and len(pts) > 1 and math.dist(pts[0], pts[-1]) > 1e-9:
            pts = pts + [pts[0]]
        if len(pts) == 1:
            if cap == "round":
                out.append(_ccw(_ellipse(pts[0][0], pts[0][1], r, r, k)))
            continue
        for (x0, y0), (x1, y1) in zip(pts[:-1], pts[1:]):
            length = math.hypot(x1 - x0, y1 - y0)
            nx, ny = -(y1 - y0) / length * r, (x1 - x0) / length * r
            out.append(_ccw([(x0 + nx, y0 + ny), (x1 + nx, y1 + ny), (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)]))
        joints = pts[1:-1] + ([pts[0]] if closed else [])
        if join == "round":
            for p in joints:
                out.append(_ccw(_ellipse(p[0], p[1], r, r, k)))
        else:   # miter (limit 4) or bevel: fill the outer wedge between consecutive segment edges
            for i, p in enumerate(joints, 1):
                a = pts[i - 1] if i < len(pts) - 1 or not closed else pts[-2]
                b = pts[i + 1] if i < len(pts) - 1 else pts[1]
                d1 = np.subtract(p, a)
                d2 = np.subtract(b, p)
                if np.hypot(*d1) == 0 or np.hypot(*d2) == 0:
                    continue
                d1 = d1 / np.hypot(*d1)
                d2 = d2 / np.hypot(*d2)
                n1, n2 = np.array([-d1[1], d1[0]]) * r, np.array([-d2[1], d2[0]]) * r
                for s in (1, -1):
                    wedge = [tuple(p), tuple(p + s * n1), tuple(p + s * n2)]
                    if join == "miter":
                        cos = float(np.dot(d1, d2))
                        miter = 1 / math.sqrt(max(1e-9, (1 + cos) / 2))
                        if miter <= 4:
                            m = n1 + n2
                            m = m / (np.hypot(*m) or 1) * r * miter
                            wedge = [tuple(p), tuple(p + s * n1), tuple(p + s * m), tuple(p + s * n2)]
                    out.append(_ccw(wedge))
        if not closed:
            for p, q in ((pts[0], pts[1]), (pts[-1], pts[-2])):
                if cap == "round":
                    out.append(_ccw(_ellipse(p[0], p[1], r, r, k)))
                elif cap == "square":
                    d = np.subtract(p, q)
                    d = d / np.hypot(*d) * r
                    n_ = np.array([-d[1], d[0]])
                    out.append(_ccw([tuple(p + n_), tuple(p + n_ + d), tuple(p - n_ + d), tuple(p - n_)]))
    return out


def _blank(px):
    out = io.BytesIO()
    Image.new("RGBA", (px, px), (0, 0, 0, 0)).save(out, "PNG")
    return out.getvalue()


def render(svg, px, supersample=SUPERSAMPLE, skipped=None):
    """PNG bytes of the SVG drawn at px x px, its viewBox fitted to the square (the way rsvg-convert -w -h does).
    Never raises for what it cannot draw: that is skipped (and its tag added to `skipped` when a list is given); an SVG
    that cannot be read gives a blank picture."""
    px = max(1, int(px))
    try:
        parser = etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False, huge_tree=False)
        root = etree.fromstring(svg if isinstance(svg, bytes) else svg.encode("utf-8"), parser)
        box = [float(v) for v in NUM.findall(root.get("viewBox", ""))]
        if len(box) != 4 or box[2] <= 0 or box[3] <= 0:
            box = [0.0, 0.0, _num(root.get("width"), 24.0) or 24.0, _num(root.get("height"), 24.0) or 24.0]
    except (etree.XMLSyntaxError, ValueError, TypeError):
        return _blank(px)
    mx, my, vw, vh = box
    k = px / max(vw, vh)
    base = (k, 0.0, 0.0, k, (px - vw * k) / 2 - mx * k, (px - vh * k) / 2 - my * k)
    ss = max(1, min(int(supersample), MAX_GRID // px))
    canvas = np.zeros((px, px, 4), float)

    def paint(layers):
        for col, a in layers:
            src = np.dstack([np.full((px, px), c / 255.0) for c in col] + [a])
            da = canvas[..., 3]
            out_a = a + da * (1 - a)
            for ch in range(3):
                canvas[..., ch] = np.where(out_a > 0, (src[..., ch] * a + canvas[..., ch] * da * (1 - a)) / np.maximum(out_a, 1e-9), 0)
            canvas[..., 3] = out_a

    def walk(el, style, opacity, matrix):
        if not isinstance(el.tag, str):
            return
        tag = etree.QName(el).localname
        if tag in SKIPPED:
            return
        st = dict(style)
        own = dict(el.attrib)
        own.update(_style(el.get("style")))
        for a in INHERIT:
            if own.get(a) is not None:
                st[a] = own[a]
        if own.get("display") == "none" or own.get("visibility") == "hidden":
            return
        m = _mul(matrix, _transform(own.get("transform")))
        op = opacity * _num(own.get("opacity"), 1.0)
        if tag in ("svg", "g"):
            for child in el:
                guarded(child, st, op, m)
            return
        scale = _scale_of(m)
        subs = shape_points(el, scale)
        if not subs:
            return
        layers = []
        fill = _color(st.get("fill", "#000"))
        if fill is not None:
            polys = [_apply(m, p) for p, _ in subs]
            layers.append((fill, _fill_mask(polys, px, st.get("fill-rule") == "evenodd", ss) * _num(st.get("fill-opacity"), 1.0)))
        stroke = _color(st.get("stroke"))
        sw = _num(st.get("stroke-width"), 1.0)
        if stroke is not None and sw > 0:
            polys = [_apply(m, p) for p in _stroke_polys(subs, sw, st.get("stroke-linecap", "butt"),
                                                         st.get("stroke-linejoin", "miter"), scale)]
            layers.append((stroke, _fill_mask(polys, px, False, ss) * _num(st.get("stroke-opacity"), 1.0)))
        paint([(col, a * op) for col, a in layers])

    def guarded(el, style, opacity, matrix):
        try:
            walk(el, style, opacity, matrix)
        except Exception:  # noqa: BLE001 - whatever one element throws, the rest is drawn
            if skipped is not None:     # an element it cannot draw is left out, the rest is drawn
                skipped.append(str(el.tag))

    top_style = {"fill": "#000"}
    own = dict(root.attrib)
    own.update(_style(root.get("style")))
    for a in INHERIT:
        if own.get(a) is not None:
            top_style[a] = own[a]
    top_op = _num(own.get("opacity"), 1.0)
    for child in root:
        guarded(child, top_style, top_op, base)
    img = Image.fromarray(np.round(canvas * 255).astype(np.uint8), "RGBA")
    buf = io.BytesIO()
    img.save(buf, "PNG", optimize=False)
    return buf.getvalue()

