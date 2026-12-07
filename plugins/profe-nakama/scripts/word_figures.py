"""Grayscale figures for Word documents (drawn with Pillow), printed at the full text width.

The canvas is 1700 px wide: placed at ~6.9 in, 34 px ≈ 10 pt, the book's caption size, so labels stay readable.
Every function returns the saved PNG path. Text that does not fit a box is wrapped, never shrunk below 30 px.
"""
import math

from PIL import Image, ImageDraw, ImageFont

import fonts  # noqa: E402  (macOS and Windows: fonts.py)

class FigureError(ValueError):
    """A figure whose texts do not fit its canvas: word_blocks refuses the component with its source line (row afig)."""


INK, DARK, MID, SOFT, LIGHT, WHITE = (31, 41, 55), (75, 85, 99), (156, 163, 175), (209, 213, 219), (243, 244, 246), (255, 255, 255)
W = 1700


def font(px, bold=False):
    return ImageFont.truetype(str(fonts.require("Arial", bold)), px)


def wrap(d, text, f, width):
    lines, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if d.textlength(t, font=f) <= width or not cur:
            cur = t
        else:
            lines.append(cur); cur = w
    lines.append(cur)
    return lines


def text_block(d, cx, cy, text, f, width, fill=INK, gap=8):
    lines = wrap(d, text, f, width)
    h = f.size + gap
    y = cy - len(lines) * h / 2 + gap / 2
    for ln in lines:
        d.text((cx - d.textlength(ln, font=f) / 2, y), ln, font=f, fill=fill)
        y += h


def card_text(d, area, title, text, tf, f, width, fill=INK, pad=16):
    """Draw a card's title (optional) and its text as one block, centred horizontally and vertically in `area`
    (x0, y0, x1, y1): the room above the title's capitals equals the room below the last line's baseline (creator,
    2026-12-07: «debes centrar verticalmente el contenido tambien»). A block taller than the area minus `pad` above and
    below is refused, never drawn over the edge nor cut."""
    x0, y0, x1, y1 = area
    lines = wrap(d, text, f, width) if text else []
    rows = ([(title, tf, tf.size + 10)] if title else []) + [(ln, f, f.size + 8) for ln in lines]
    first, last = rows[0][1], rows[-1][1]
    ink = sum(step for _, _, step in rows[:-1]) + last.getbbox("x")[3] - first.getbbox("H")[1]
    if ink > y1 - y0 - 2 * pad:
        # way-out: afig
        raise FigureError(f"el texto de «{title or text[:30]}» no entra en su caja de la figura: acórtelo a una o dos "
                          "líneas (la explicación larga va en el texto junto a la figura)")
    y = y0 + (y1 - y0 - ink) / 2 - first.getbbox("H")[1]
    cx = (x0 + x1) / 2
    for line, fnt, step in rows:
        d.text((cx - d.textlength(line, font=fnt) / 2, y), line, font=fnt, fill=fill)
        y += step


def box(d, x0, y0, x1, y1, text, fill=WHITE, ink=INK, f=None, r=22, width=4):
    d.rounded_rectangle((x0, y0, x1, y1), r, fill=fill, outline=INK, width=width)
    text_block(d, (x0 + x1) / 2, (y0 + y1) / 2, text, f or font(34, True), x1 - x0 - 36, fill=ink)


def arrow(d, p, q, w=5, head=24):
    d.line((p, q), fill=INK, width=w)
    a = math.atan2(q[1] - p[1], q[0] - p[0])
    d.polygon([q, (q[0] - head * math.cos(a - .4), q[1] - head * math.sin(a - .4)),
               (q[0] - head * math.cos(a + .4), q[1] - head * math.sin(a + .4))], fill=INK)


def save(img, out, margin=6):
    """Save, refusing any figure that touches the canvas edge (something would be cut in the document)."""
    g = img.convert("L"); w, h = g.size
    for box_ in ((0, 0, w, margin), (0, h - margin, w, h), (0, 0, margin, h), (w - margin, 0, w, h)):
        if g.crop(box_).getextrema()[0] < 245:
            # way-out: afig
            raise FigureError("el dibujo toca el borde del lienzo (quedaría cortado): acorte sus textos a una o dos "
                              "palabras o use menos elementos")
    img.save(out)
    return out


def canvas(h):
    img = Image.new("RGB", (W, h), WHITE)
    return img, ImageDraw.Draw(img)


def timeline(out, events):
    """events: [(date, text)] left to right, alternating above and below the axis."""
    n = len(events); img, d = canvas(620)
    y = 310
    cw = min((W - 80) / max(n, 1) + 120, 380)
    x0, x1 = 40 + cw / 2, W - 40 - cw / 2
    d.line((x0 - 30, y, x1 + 30, y), fill=INK, width=8)
    step = (x1 - x0) / (n - 1) if n > 1 else 0
    for i, (date, text) in enumerate(events):
        x = x0 + i * step
        d.ellipse((x - 22, y - 22, x + 22, y + 22), fill=INK)
        up = i % 2 == 0
        d.line((x, y - 22 if up else y + 22, x, y - 70 if up else y + 70), fill=INK, width=4)
        by = 40 if up else y + 80
        d.rounded_rectangle((x - cw / 2, by, x + cw / 2, by + 190), 18, fill=LIGHT, outline=MID, width=3)
        card_text(d, (x - cw / 2, by, x + cw / 2, by + 190), date, text, font(36, True), font(30), cw - 30)
    return save(img, out)


def concept_map(out, center, branches):
    """center concept and up to 6 branches: [(label, detail)]."""
    img, d = canvas(980); cx, cy = W / 2, 490
    n = len(branches); rx, ry = 600, 330
    pts = [(cx + rx * math.cos(-math.pi / 2 + 2 * math.pi * i / n), cy + ry * math.sin(-math.pi / 2 + 2 * math.pi * i / n)) for i in range(n)]
    for (x, y) in pts:
        d.line((cx, cy, x, y), fill=DARK, width=5)
    d.ellipse((cx - 210, cy - 95, cx + 210, cy + 95), fill=INK)
    text_block(d, cx, cy, center, font(40, True), 360, fill=WHITE)
    for (x, y), (label, detail) in zip(pts, branches):
        d.rounded_rectangle((x - 210, y - 85, x + 210, y + 85), 22, fill=LIGHT, outline=INK, width=4)
        card_text(d, (x - 210, y - 85, x + 210, y + 85), label, detail, font(34, True), font(30), 380, pad=12)
    return save(img, out)


def process(out, steps_):
    """Left-to-right process: numbered boxes joined by arrows; [(title, text)]."""
    n = len(steps_); img, d = canvas(460)
    gapw = 70; bw = (W - 80 - gapw * (n - 1)) / n
    for i, (title, text) in enumerate(steps_):
        x0 = 40 + i * (bw + gapw); x1 = x0 + bw
        d.rounded_rectangle((x0, 90, x1, 400), 24, fill=LIGHT if i % 2 else WHITE, outline=INK, width=4)
        d.ellipse(((x0 + x1) / 2 - 42, 40, (x0 + x1) / 2 + 42, 124), fill=INK)
        num = str(i + 1); f = font(44, True)
        bb = d.textbbox((0, 0), num, font=f)
        d.text(((x0 + x1) / 2 - (bb[2] - bb[0]) / 2 - bb[0], 82 - (bb[3] - bb[1]) / 2 - bb[1]), num, font=f, fill=WHITE)
        card_text(d, (x0, 124, x1, 400), title, text, font(34, True), font(30), bw - 36, pad=12)
        if i < n - 1:
            arrow(d, (x1 + 8, 245), (x1 + gapw - 8, 245))
    return save(img, out)


CYCLE_AIR = 24          # px between each arrow's ends and the cards: the same air at every arrow (note 21)
CYCLE_MIN_ARROW = 80    # px of curve an arrow needs to read as an arrow (its head is 30)


def cycle_layout(d, stages, height):
    """(RX, RY, boxes, arcs) of a cycle: each card's box (x0, y0, x1, y1) and each arrow's points along the ellipse,
    from CYCLE_AIR outside one card to CYCLE_AIR outside the next, so every arrow keeps the same air to both cards
    (note 21 of the beta test: «deberíamos intentar mantener un aire, asi sea minimo, que no rompa la figura, pero que
    sea congruente»). The cards then slide along the ellipse (the first stays on top) until the arrows are as even as
    possible: «debemos intentar que esa diferencia sea la menor posible … la flecha de abajo es NOTABLEMENTE más pequeña
    que todas las demás, y eso se ve horrible». When an arrow is still left without room, the ellipse widens as far as
    the canvas allows; if it still has none, FigureError."""
    cx, cy, n = W / 2, height / 2, len(stages)
    RY = 380 - (1120 - height) / 2
    # sibling cards are identical: every card takes the height of the one with the most lines (cycle centres the text)
    heights = [60 + 38 * max(len(wrap(d, text, font(30), 410)) for _, text in stages)] * n

    def inside(p, r):   # closer to the card than the air (the true distance, corners included)
        return math.hypot(max(r[0] - p[0], 0, p[0] - r[2]), max(r[1] - p[1], 0, p[1] - r[3])) < CYCLE_AIR

    def layout(ang, RX, steps):
        boxes = [(cx + RX * math.cos(a) - 230, cy + RY * math.sin(a) - hh / 2,
                  cx + RX * math.cos(a) + 230, cy + RY * math.sin(a) + hh / 2) for a, hh in zip(ang, heights)]
        arcs = []
        for i in range(n):
            a0, a1 = ang[i], ang[(i + 1) % n] + (2 * math.pi if i == n - 1 else 0)
            pts = [(cx + RX * math.cos(a0 + (a1 - a0) * t / steps), cy + RY * math.sin(a0 + (a1 - a0) * t / steps))
                   for t in range(steps + 1)]
            arcs.append([q for q in pts if not inside(q, boxes[i]) and not inside(q, boxes[(i + 1) % n])])
        lengths = [sum(math.dist(a[k], a[k + 1]) for k in range(len(a) - 1)) for a in arcs]
        return boxes, arcs, lengths
    for RX in range(580, int(W / 2 - 230 - 12) + 1, 4):
        ang = [-math.pi / 2 + 2 * math.pi * i / n for i in range(n)]
        for _ in range(120):   # each card moves towards its longer arrow, the top one stays
            _, _, lengths = layout(ang, RX, 150)
            moved = [ang[0]] + [ang[i] + 0.0004 * (lengths[i] - lengths[i - 1]) for i in range(1, n)]
            if max(abs(a - b) for a, b in zip(moved, ang)) < 1e-4:
                break
            ang = moved
        boxes, arcs, lengths = layout(ang, RX, 400)
        if all(len(a) > 2 for a in arcs) and min(lengths) >= CYCLE_MIN_ARROW:
            return RX, RY, boxes, arcs
    # way-out: afig
    raise FigureError(f"las {n} etapas del ciclo no dejan lugar a sus flechas sin tocar las tarjetas: dele menos "
                      "etapas o textos más cortos (la explicación larga va en el texto junto a la figura)")


def cycle(out, center, stages, height=1120):
    """Circular process; arrows run clockwise between stages, each with the same air to both cards (cycle_layout).
    `height` (1000-1120) flattens the ellipse when the page needs a shorter figure; the edge guard still refuses
    anything that touches the border."""
    img, d = canvas(height); cx, cy = W / 2, height / 2
    d.ellipse((cx - 150, cy - 150, cx + 150, cy + 150), fill=INK)
    text_block(d, cx, cy, center, font(38, True), 250, fill=WHITE)
    _, _, boxes, arcs = cycle_layout(d, stages, height)
    for pts in arcs:
        d.line(pts[:-1], fill=DARK, width=7)
        arrow(d, pts[-8], pts[-1], w=7, head=30)
    for (x0, y0, x1, y1), (title, text) in zip(boxes, stages):
        d.rounded_rectangle((x0, y0, x1, y1), 24, fill=LIGHT, outline=INK, width=4)
        card_text(d, (x0, y0, x1, y1), title, text, font(34, True), font(30), 410, pad=8)
    return save(img, out)


def layers(out, items):
    """Concentric protection layers; items from the inside out: [(label, text)]."""
    n = len(items); img, d = canvas(760)
    cx, cy = 430, 380
    shades = [INK, DARK, MID, SOFT, LIGHT, WHITE]
    for i in reversed(range(n)):
        r = 90 + i * 70
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=shades[min(i, 5)], outline=INK, width=3)
    for i, (label, text) in enumerate(items):
        r = 90 + i * 70
        y = 110 + i * 120
        d.line((cx + (r - 35 if i else 0), cy - (0 if i else 0), 860, y + 30), fill=MID, width=3)
        d.ellipse((842, y + 12, 878, y + 48), fill=INK)
        d.text((900, y), label, font=font(36, True), fill=INK)
        for k, ln in enumerate(wrap(d, text, font(30), 740)):
            d.text((900, y + 44 + k * 36), ln, font=font(30), fill=DARK)
    return save(img, out)


def pyramid(out, levels):
    """Levels from the top: [(label, text)]."""
    n = len(levels); img, d = canvas(140 + 130 * n)
    top, h = 60, 130; cx = 610
    # the widest band (the base) ends 550 px from the centre at most, leaving room for its leader line to the text
    # column (x 1205): a five-level pyramid is narrower instead of running off the canvas
    sc = min(1.6, 2 * 550 / (120 + n * 140))
    for i, (label, text) in enumerate(levels):
        y0, y1 = top + i * h, top + (i + 1) * h - 10
        w0, w1 = 120 + i * 140, 120 + (i + 1) * 140
        shade = [INK, DARK, MID, SOFT, LIGHT][min(i, 4)]
        d.polygon([(cx - w0 / 2 * sc, y0), (cx + w0 / 2 * sc, y0), (cx + w1 / 2 * sc, y1), (cx - w1 / 2 * sc, y1)], fill=shade, outline=INK)
        tf = WHITE if i < 2 else INK
        # the label must fit the band where its capitals start (a third of the way down the trapezoid), 12 px each side
        if d.textlength(label, font=font(34, True)) > (w0 + (w1 - w0) / 3) * sc - 24:
            # way-out: afig
            raise FigureError(f"el nombre del nivel «{label}» de la pirámide no entra en su franja: acórtelo a una o "
                              "dos palabras")
        card_text(d, (cx - w0 / 2 * sc, y0, cx + w0 / 2 * sc, y1), label, "", font(34, True), font(30), 0, fill=tf, pad=4)
        lines = wrap(d, text, font(30), W - 1230 - 20)
        if len(lines) > 3:   # a fourth line would run into the next level's text (levels are 130 apart)
            # way-out: afig
            raise FigureError(f"el texto del nivel «{label}» de la pirámide ocupa {len(lines)} líneas y caben 3: "
                              "acórtelo (la explicación larga va en el texto junto a la figura)")
        ink_h = 36 * (len(lines) - 1) + font(30).getbbox("x")[3] - font(30).getbbox("H")[1]
        ty = (y0 + y1) / 2 - ink_h / 2 - font(30).getbbox("H")[1]
        for k, ln in enumerate(lines):
            d.text((1230, ty + k * 36), ln, font=font(30), fill=INK)
        d.line((cx + (w0 + w1) / 4 * sc + 16, (y0 + y1) / 2, 1205, (y0 + y1) / 2), fill=MID, width=3)
    return save(img, out)


def quadrant(out, x_label, y_label, cells):
    """2x2 matrix: cells = [(title, text)] in order top-left, top-right, bottom-left, bottom-right."""
    img, d = canvas(980); x0, y0, s = 260, 40, 640
    for k, (title, text) in enumerate(cells):
        cx0 = x0 + (k % 2) * (s + 20); cy0 = y0 + (k // 2) * (s // 1.6 + 20)
        hh = s // 1.6
        d.rounded_rectangle((cx0, cy0, cx0 + s, cy0 + hh), 22, fill=[LIGHT, SOFT, WHITE, LIGHT][k], outline=INK, width=4)
        card_text(d, (cx0, cy0, cx0 + s, cy0 + hh), title, text, font(36, True), font(30), s - 80, pad=24)
    bottom = y0 + 2 * (s // 1.6) + 40
    arrow(d, (x0, bottom + 30), (x0 + 2 * s + 20, bottom + 30))
    d.text((x0 + s + 10 - d.textlength(x_label, font=font(32, True)) / 2, bottom + 50), x_label, font=font(32, True), fill=INK)
    arrow(d, (x0 - 40, bottom), (x0 - 40, y0))
    lbl = Image.new("RGBA", (int(d.textlength(y_label, font=font(32, True))) + 10, 44), (255, 255, 255, 0))
    ImageDraw.Draw(lbl).text((0, 0), y_label, font=font(32, True), fill=INK)
    lbl = lbl.rotate(90, expand=True)
    img.paste(lbl, (x0 - 110, int((y0 + bottom) / 2 - lbl.size[1] / 2)), lbl)
    return save(img, out)


def venn(out, a, b, a_items, both, b_items):
    img, d = canvas(800); r = 340; ca, cb, cy = (W / 2 - 240, 430), (W / 2 + 240, 430), 430
    over = Image.new("RGBA", img.size, (0, 0, 0, 0)); o = ImageDraw.Draw(over)
    o.ellipse((ca[0] - r, cy - r, ca[0] + r, cy + r), fill=(156, 163, 175, 90), outline=INK, width=5)
    o.ellipse((cb[0] - r, cy - r, cb[0] + r, cy + r), fill=(156, 163, 175, 90), outline=INK, width=5)
    img.paste(over, (0, 0), over); d = ImageDraw.Draw(img)
    d.text((ca[0] - d.textlength(a, font=font(38, True)) / 2, 6), a, font=font(38, True), fill=INK)
    d.text((cb[0] - d.textlength(b, font=font(38, True)) / 2, 6), b, font=font(38, True), fill=INK)
    for k, t in enumerate(a_items): d.text((ca[0] - 250, 330 + k * 60), "• " + t, font=font(32), fill=INK)
    for k, t in enumerate(b_items): d.text((cb[0] + 60, 330 + k * 60), "• " + t, font=font(32), fill=INK)
    for k, t in enumerate(both):
        d.text((W / 2 - d.textlength(t, font=font(32, True)) / 2, 360 + k * 60), t, font=font(32, True), fill=INK)
    return save(img, out)


def bars(out, title, data, unit=""):
    """Horizontal bar chart: data = [(label, value)]."""
    n = len(data); img, d = canvas(140 + 90 * n)
    d.text((40, 20), title, font=font(36, True), fill=INK)
    mx = max(v for _, v in data); x0 = 520; x1 = W - 200
    for i, (label, v) in enumerate(data):
        y = 100 + i * 90
        d.text((x0 - 24 - d.textlength(label, font=font(32)), y + 14), label, font=font(32), fill=INK)
        w = (x1 - x0) * v / mx
        d.rectangle((x0, y + 6, x0 + w, y + 64), fill=[INK, DARK, MID][i % 3])
        d.text((x0 + w + 16, y + 14), f"{v:g}{unit}", font=font(32, True), fill=INK)
    d.line((x0, 90, x0, 100 + 90 * n), fill=INK, width=4)
    return save(img, out)
