"""Small ready-made pieces for slide builders (creator, 2026-12-01; odd task presentacion-consumo, S4): sibling cards, a
highlighted figure, a chip, a row of steps and an arrow between two elements. Photos keep pptx_engine.photo.

They are bricks, never whole-slide templates (creator: «me preocupa que las presentaciones se vuelvan una receta, una
maqueta que se repite en todas las presentaciones, yo no quiero eso, quiero creatividad»). A piece does only the
geometry the rules ask for and that every topic reinvented (slide-design.md): siblings of the same size, uniform inner
margins, text centred in its container, connectors behind what they join, every text measured with the deck's fonts.
The look is always the design's: colours, fonts and the card types come from use_design() and from the `look` the
builder passes (a card type of its design system), and where the piece sits on the slide is the builder's choice.

Each piece returns its elements in reading order, so the builder decides the build steps (Sl.click / Sl.then); it
refuses, with its way out, what does not fit instead of drawing it badly.
"""
import math

import pptx_engine as e

SLIDE_W, SLIDE_H = e.SLIDE_PX
MARGIN = 24          # nearest a piece may come to the slide's edge (px)
STEP_LABEL_LINES = 3
# the outline dashes PowerPoint knows (DrawingML ST_PresetLineDashVal); any other value leaves a file it must repair
DASHES = ("solid", "dot", "dash", "lgDash", "dashDot", "lgDashDot", "lgDashDotDot", "sysDash", "sysDot",
          "sysDashDot", "sysDashDotDot")


EDGES = ("left", "bottom", "top")
ICON = 40            # an icon at the top of a card (px), and the air under it
ICON_AIR = 14


def look(fill=None, line=None, shadow=None, r=16, kind="round", ink=None, title_ink=None, edge=None):
    """A card type of the design system: its fill and/or outline (fill_xml / line_xml specs), shadow, corner radius,
    shape and text colours (the design's ink by default; `title_ink` gives the card's title another colour). `edge`:
    a band of colour on one side, (side, colour, px) with side «left», «bottom» or «top» (it suits square or slightly
    rounded corners). A fill the same as the slide background needs an outline (slide-design.md, «Contrast with the
    background»)."""
    if edge is not None and (len(edge) != 3 or edge[0] not in EDGES or not edge[2] or edge[2] <= 0):
        # way-out: elook
        raise ValueError(f"tipo de tarjeta con un borde que no se entiende ({edge!r}): use (lado, color, grosor) con "
                         f"lado {', '.join(EDGES)} y un grosor mayor que 0")
    if fill is None and line is None:
        # way-out: elook
        raise ValueError("tipo de tarjeta sin relleno ni contorno: dele un relleno distinto del fondo o un contorno")
    if line is not None and len(line) > 2 and line[2] and line[2] not in DASHES:
        # way-out: elook
        raise ValueError(f"tipo de tarjeta con un trazo que PowerPoint no conoce ({line[2]!r}): use uno de "
                         f"{', '.join(DASHES)}")
    base = e._base_color(e.D.background)
    if line is None and isinstance(fill, str) and base and fill.upper() == base.upper():
        # way-out: elook
        raise ValueError(f"tipo de tarjeta con el mismo relleno que el fondo ({fill}): cambie el relleno o agregue "
                         "un contorno")
    return dict(fill=fill, line=line, shadow=shadow, r=r, kind=kind, ink=ink, title_ink=title_ink, edge=edge)


def _background():
    """The main colour of the slide being built (the inverted one on an inverted slide), or None."""
    return e._base_color(e.D.background)


def _near(a, b, most=12):   # the same colour, give or take a rounding; how near is too near is the visual review's call
    if not (a and b) or not isinstance(a, str) or not isinstance(b, str):
        return False
    ra, rb = e._rgb(a), e._rgb(b)
    return sum((x - y) ** 2 for x, y in zip(ra, rb)) ** 0.5 < most


def _visible(color, what, under=None, ink=None):
    """The colour a piece draws with on what lies under it (slide-design.md, «Contrast with the background»): the
    slide's background, or `under`, the fill of the card it sits on. The one the builder gives, refused when it is
    that colour; by default the design's accent, or `ink` (the design's ink) where the accent is that colour (an
    inverted slide in the accent, a card filled with the accent)."""
    under = under or _background()
    if color is not None:
        if _near(color, under):
            # way-out: ecolor
            raise ValueError(f"{what}: el color {color} es el del fondo que tiene detrás y no se vería: use otro "
                             "color del diseño")
        return color
    return (ink or e.D.ink) if _near(e.D.accent, under) else e.D.accent


def _fill(lk):
    """The plain colour of a card type's fill, or None (no card, no fill, or a gradient)."""
    return lk["fill"] if lk and isinstance(lk["fill"], str) else None


def _readable(color, lk, what):
    """Text of a card keeps its contrast with the card: refused when it is the colour of the card's fill (the design's
    ink on a card filled with it, an inverted slide's ink on a light card)."""
    if _near(color, _fill(lk)):
        # way-out: ecolor
        raise ValueError(f"{what}: el texto es del color de su relleno ({color}) y no se vería: dele al tipo de "
                         "tarjeta su color de texto (ink, title_ink) o use otro tipo de tarjeta del diseño")
    return color


def _shows(lk, what):
    """A card type keeps its contrast on this slide: an inverted background may be the colour of its fill."""
    if lk and lk["line"] is None and isinstance(lk["fill"], str) and _near(lk["fill"], _background()):
        # way-out: ecolor
        raise ValueError(f"{what}: el relleno {lk['fill']} es el del fondo de esta diapositiva y la tarjeta no se "
                         "vería: use otro tipo de tarjeta del diseño o uno con contorno")


def _inside_slide(what, x, y, w, h):
    if x < MARGIN or y < MARGIN or x + w > SLIDE_W - MARGIN or y + h > SLIDE_H - MARGIN:
        # way-out: eplace
        raise ValueError(f"{what}: ocupa x={x:.0f}..{x + w:.0f}, y={y:.0f}..{y + h:.0f} y sale del área de la "
                         f"diapositiva ({MARGIN} px de margen en {SLIDE_W}x{SLIDE_H}): súbalo, achíquelo o use menos "
                         "elementos")


def _longest_word_fits(what, paras, width):
    for par in paras:
        for run in par["runs"]:
            for word in run[0].split():
                if e.t_w((word,) + tuple(run[1:])) > width:
                    # way-out: eword
                    raise ValueError(f"{what}: la palabra «{word}» no entra en {width:.0f} px: dé más ancho o use "
                                     "menos columnas")


def _band_room(kinds):
    """The room the bands of these card types take inside the cards: (left, top, bottom) px, the thickest of each, so
    siblings keep one layout and no text or icon is drawn over a band."""
    def most(side):
        return max((k["edge"][2] for k in kinds if k and k.get("edge") and k["edge"][0] == side), default=0)
    return most("left"), most("top"), most("bottom")


def _band(shapes, kk, x, y, w, h, name):
    """The band of colour of a card type on its side; on a rounded card it starts and ends where the curve does."""
    if not kk or not kk.get("edge"):
        return
    where, colour, t = kk["edge"]
    r = min(kk["r"] or 0, min(w, h) / 2) if kk["kind"] == "round" else 0
    band = {"left": (x, y + r, t, h - 2 * r), "bottom": (x + r, y + h - t, w - 2 * r, t),
            "top": (x + r, y, w - 2 * r, t)}[where]
    e.box(shapes, *band, "rect", fill=_visible(colour, "borde de la tarjeta", under=_fill(kk)), name=f"{name}: borde")


def _card_paras(item, lk):
    if isinstance(item, str):
        item = {"texto": item}
    paras = []
    if str(item.get("titulo") or "").strip():
        paras.append(e.body(item["titulo"].strip(), bold=True,
                            color=_readable(lk["title_ink"] or e.D.ink, lk, "tarjetas"), after=6))
    if not str(item.get("texto") or "").strip():
        # way-out: ecards
        raise ValueError("tarjeta sin «texto»: cada tarjeta lleva su texto (y si quiere, un «titulo»)")
    paras.append(e.body(item["texto"].strip(), color=_readable(lk["ink"] or e.D.soft_ink, lk, "tarjetas")))
    return paras


def _drawn(sl, paras, width):
    """The height (px) of `paras` laid out in `width` as the preview's model of PowerPoint draws them."""
    tb = sl.sh.add_textbox(e.E(0), e.E(0), e.E(width), e.E(100))
    e.write_text(tb, paras, "t")
    height = e.chk.preview.layout(tb._element.find(e.qn("p:txBody")), width, 10 ** 5)["height"]
    sl.sh._spTree.remove(tb._element)
    return height


def cards(sl, items, x, y, w, lk, cols=None, gap=24, pad=24, h=None, last=None, name="Tarjeta"):
    """Sibling cards for parallel ideas: items [{"titulo" (optional), "texto"}] or plain texts, in reading order,
    `cols` a row (all in one row up to 4; more go in rows of half). Every card has the same width and height, the
    same inner margins and the same layout; a shorter text keeps its place at the top and leaves the spare space at
    the end (slide-design.md, «Equalizing siblings»). A single card centres its text. `h`: the height the cards should
    fill (all rows), when the slide asks for more than their text needs; the cards grow and the text keeps its place.
    `last`: another card type of the design for the last card, the same size as its siblings (a closing idea set apart
    from the others, only when the slide needs one). An item may carry an «icono» (a name of the deck's icon set,
    pptx_icons), drawn at the top of the card in the card's accent; then every sibling carries one, so all keep one
    layout. Returns ([card group], height):
    each card is one element, for its own build step."""
    if not isinstance(items, list) or not items:
        # way-out: ecards
        raise ValueError("tarjetas: dé al menos una, cada una con «texto»")
    _shows(lk, "tarjetas")
    n = len(items)
    kinds = [lk] * n
    if last is not None:
        _shows(last, "tarjetas")
        kinds[-1] = last
    icons = [str(it.get("icono") or "").strip() if isinstance(it, dict) else "" for it in items]
    if any(icons) and not all(icons):
        # way-out: ecards
        raise ValueError("tarjetas: si una lleva «icono», todas llevan el suyo (las tarjetas hermanas comparten el "
                         "mismo diseño)")
    if any(icons):
        import pptx_icons
        colours = {_visible(None, "ícono", under=_fill(k), ink=k["title_ink"] or k["ink"]) for k in kinds}
        if not all(pptx_icons.drawable(icons, c) for c in colours):
            icons = [""] * n          # one icon cannot be drawn: no card carries one, nor its space
    head = ICON + ICON_AIR if any(icons) else 0
    side, over, under = _band_room(kinds)
    cols = cols or (n if n <= 4 else math.ceil(n / 2))
    rows = math.ceil(n / cols)
    cw = (w - gap * (cols - 1)) / cols
    iw = cw - 2 * pad - side
    paras = [_card_paras(it, k) for it, k in zip(items, kinds)]
    for p in paras:
        _longest_word_fits("tarjetas", p, iw)
    # room: what measure() gives each text (its safety margin included, as the fit check measures it); drawn: the
    # height of its lines as the preview's model of PowerPoint draws them. Siblings line up by the drawn lines, never
    # by measure(), which can count one line more for one card.
    area = [e.measure(p, iw) + 3 for p in paras]
    heights = list(area)
    drawn = [_drawn(sl, p, iw) for p in paras]
    offset = max((a - d) / 2 for a, d in zip(area, drawn))
    need = max(heights) if n == 1 else max(offset - (a - d) / 2 + hk for a, d, hk in zip(area, drawn, heights))
    ch = need + 2 * pad + head + over + under
    if h is not None:
        ch = max(ch, (h - (rows - 1) * gap) / rows)
    inner = ch - 2 * pad - head - over - under
    total = rows * ch + (rows - 1) * gap
    _inside_slide("tarjetas", x, y, w, total)
    out = []
    for k, p in enumerate(paras):
        r, c = divmod(k, cols)
        cx, cy = x + c * (cw + gap), y + r * (ch + gap)
        g = e.group(sl.sh, f"{name} {k + 1}")
        kk = kinds[k]
        e.box(g.shapes, cx, cy, cw, ch, kk["kind"], r=kk["r"], fill=kk["fill"], line=kk["line"],
              shadow=kk["shadow"], name=f"{name} {k + 1}: fondo")
        _band(g.shapes, kk, cx, cy, cw, ch, f"{name} {k + 1}")
        if icons[k]:
            accent = _visible(None, "ícono", under=_fill(kk), ink=kk["title_ink"] or kk["ink"])
            pptx_icons.add_icon(g.shapes, icons[k], cx + pad + side + ICON / 2, cy + pad + over + ICON / 2, ICON,
                                accent, alt=f"Ícono {icons[k]}")
        tb = g.shapes.add_textbox(e.E(cx + pad + side), e.E(cy + pad + over + head), e.E(iw), e.E(inner))
        tb.name = f"{name} {k + 1}: texto"
        # anchored in the middle, as the checks ask of text in a container; every text keeps the room measure() gives
        # it (what the fit check asks), and among siblings the insets place that room so the first line is drawn at
        # the same height in every card: a shorter text starts where the others do
        top = 0 if n == 1 else offset - (area[k] - drawn[k]) / 2
        bottom = 0 if n == 1 else inner - top - heights[k]
        e.write_text(tb, p, "m", (0, top, 0, bottom))
        out.append(g)
    return out, total


def figure(sl, value, label, x, y, w, lk=None, size=60, color=None, pad=24, h=None, name="Cifra"):
    """A highlighted figure: the number large (`size` pt, in the accent unless `color`) over its short label, centred
    as one block; inside a card when `lk` is a card type, `h` its height when the slide asks for more than the text
    needs (the block stays centred). Returns (element, height)."""
    if not str(value).strip() or not str(label).strip():
        # way-out: efigure
        raise ValueError("cifra: necesita el número («value») y su etiqueta («label»)")
    _shows(lk, "cifra")
    ink = _readable((lk or {}).get("ink") or e.D.soft_ink, lk, "cifra")
    number = _visible(color, "cifra", under=_fill(lk), ink=(lk or {}).get("title_ink") or (lk or {}).get("ink"))
    big = e.P(e.R(str(value).strip(), size, e.D.title_font, False, _readable(number, lk, "cifra")), "c",
              pitch=size * 1.1)
    small = e.body(str(label).strip(), color=ink, align="c")
    side, over, under = _band_room([lk])
    inner_w = w - 2 * pad - side if lk else w
    _longest_word_fits("cifra", [big, small], inner_w)
    big_h = e.measure([big], inner_w)
    if big_h > size * 1.1 / 0.75 + 1:
        # way-out: efigure
        raise ValueError(f"cifra: «{value}» no entra en una línea de {inner_w:.0f} px a {size} pt: acórtela, dé más "
                         "ancho o baje el tamaño")
    inner_h = big_h + e.measure([small], inner_w) + 3
    need = inner_h + (2 * pad + over + under if lk else 0)
    h = max(need, h) if (h and lk) else need
    _inside_slide("cifra", x, y, w, h)
    g = e.group(sl.sh, name)
    if lk:
        e.box(g.shapes, x, y, w, h, lk["kind"], r=lk["r"], fill=lk["fill"], line=lk["line"], shadow=lk["shadow"],
              name=f"{name}: fondo")
        _band(g.shapes, lk, x, y, w, h, name)
    top = y + over + (h - over - under - inner_h) / 2
    tb = g.shapes.add_textbox(e.E(x + (pad + side if lk else 0)), e.E(top), e.E(inner_w), e.E(inner_h))
    tb.name = f"{name}: texto"
    e.write_text(tb, [big, small], "m")
    return g, h


def chip(sl, label, x, y, lk, size=None, bold=False, pad_x=16, pad_y=8, w=None, h=None, name="Etiqueta"):
    """A short label in its own shape, a chip, badge or heading band of the design (`lk`, a card type): the label on
    one line, set at pptx_engine.LABEL_PITCH and centred by its visible letters (center_ink), never by eye (notes 12
    and 19 of the beta test). Its width and height fit the label plus `pad_x`/`pad_y` unless `w`/`h` give more; the
    content size unless `size`. To sit beside a text of several lines, place it with pptx_engine.align_badge. Returns
    (element, width, height)."""
    if not str(label or "").strip():
        # way-out: echip
        raise ValueError("etiqueta: necesita su texto")
    _shows(lk, "etiqueta")
    size = size or e.D.content_size
    ink = _readable(lk.get("ink") or e.D.ink, lk, "etiqueta")
    par = e.P(e.R(str(label).strip(), size, e.D.body_font, bold, ink), "c", pitch=size * e.LABEL_PITCH)
    need_w = e.t_w(par["runs"][0]) + 2 * pad_x
    need_h = size * e.LABEL_PITCH / 0.75 + 2 * pad_y
    if w is not None and w < need_w:
        # way-out: echip
        raise ValueError(f"etiqueta: «{label}» necesita {need_w:.0f} px de ancho y tiene {w:.0f}: dele más ancho o "
                         "acorte el texto; una etiqueta va en una línea")
    w, h = max(w or 0, need_w), max(h or 0, need_h)
    _inside_slide("etiqueta", x, y, w, h)
    g = e.group(sl.sh, name)
    e.box(g.shapes, x, y, w, h, lk["kind"], r=lk["r"], fill=lk["fill"], line=lk["line"], shadow=lk["shadow"],
          name=f"{name}: fondo")
    tb = g.shapes.add_textbox(e.E(x), e.E(y), e.E(w), e.E(h))
    tb.name = f"{name}: texto"
    e.write_text(tb, [par], "m")
    e.center_ink(tb)
    return g, w, h


def steps(sl, items, x, y, w, disc=56, gap=24, color=None, number_color=None, name="Paso"):
    """A row of ordered steps spread evenly across `w`: each a numbered disc with its short text centred below (every
    text on as many lines as the longest, pptx_engine.even_texts), and a
    rail segment from the previous disc, behind the discs (slide-design.md: lines behind the nodes they join).
    Returns ([(segment or None, disc, number, text)] per step, height), for one build step per stage."""
    if not isinstance(items, list) or len(items) < 2 or not all(str(t or "").strip() for t in items):
        # way-out: esteprow
        raise ValueError("pasos: dé al menos 2, cada uno con su texto, en orden")
    n = len(items)
    slot = w / n - gap
    paras = [e.body(str(t).strip(), color=e.D.ink, align="c") for t in items]
    for p in paras:
        _longest_word_fits("pasos", [p], slot)
    if any(e.lines_of([p], slot) > STEP_LABEL_LINES for p in paras):
        # way-out: esteprow
        raise ValueError(f"pasos: con {n} pasos cada texto tiene {slot:.0f} px y alguno pasa de {STEP_LABEL_LINES} "
                         "líneas: acorte los textos o use menos pasos")
    air = 14
    paras = e.even_texts([str(t).strip() for t in items], slot, color=e.D.ink)
    text_h = max(e.measure(p, slot) for p in paras) + 3
    h = disc + air + text_h
    _inside_slide("pasos", x, y, w, h)
    fill = _visible(color, "pasos")
    ink = number_color or _background() or e.D.light     # the number cut out of its disc in the background's colour
    num_size = round(disc * 0.75 * 0.5)
    out, prev = [], None
    cy = y + disc / 2
    for k, p in enumerate(paras, 1):
        cx = x + (w / n) * (k - 0.5)
        seg = None
        if prev is not None:
            seg = e.arrow(sl.sh, prev + disc / 2, cy, cx - disc / 2, cy, color=fill, head=False, name=f"~{name}: riel {k}")
            out[0][1]._element.addprevious(seg._element)   # behind every disc, in rail order
        d, num = e.numbered_disc(sl.sh, cx, cy, k, disc, num_size, fill, ink, face=e.D.title_font,
                                 name=f"{name} {k}: disco")
        tb, _ = e.text(sl.sh, cx - slot / 2, y + disc + air, slot, p, h=text_h, anchor="t", name=f"{name} {k}")
        out.append((seg, d, num, tb))
        prev = cx
    return out, h


def link(sl, a, b, gap=12, color=None, width=4, head=True, name="~Flecha"):
    """An arrow from shape `a` to shape `b` along the line between their centres, leaving `gap` px to each edge, and
    behind both (slide-design.md). Returns the arrow (its own build step, or with `b`)."""
    ax, ay, aw, ah = (v / e.PX for v in (a.left, a.top, a.width, a.height))
    bx, by, bw, bh = (v / e.PX for v in (b.left, b.top, b.width, b.height))
    c1, c2 = (ax + aw / 2, ay + ah / 2), (bx + bw / 2, by + bh / 2)
    dx, dy = c2[0] - c1[0], c2[1] - c1[1]
    dist = math.hypot(dx, dy)

    def leave(hw, hh):
        return min(hw / abs(dx) if dx else 1e9, hh / abs(dy) if dy else 1e9)

    t1, t2 = leave(aw / 2, ah / 2), leave(bw / 2, bh / 2)
    length = dist * (1 - t1 - t2) - 2 * gap
    if dist == 0 or length < 16:
        # way-out: elink
        raise ValueError(f"flecha entre «{a.name}» y «{b.name}»: quedan {max(length, 0):.0f} px entre ellas; sepárelas "
                         "al menos 16 px más el espacio a cada lado")
    ux, uy = dx / dist, dy / dist
    p1 = (c1[0] + dx * t1 + ux * gap, c1[1] + dy * t1 + uy * gap)
    p2 = (c2[0] - dx * t2 - ux * gap, c2[1] - dy * t2 - uy * gap)
    arr = e.arrow(sl.sh, p1[0], p1[1], p2[0], p2[1], color=_visible(color, "flecha"), w=width, head=head, name=name)
    tree = sl.sh._spTree
    tree.remove(arr._element)
    # just behind the lower of the two it joins, so a panel drawn before them stays behind the arrow
    joined = [el for el in (a._element, b._element) if el.getparent() is tree]
    if joined:
        min(joined, key=list(tree).index).addprevious(arr._element)
    else:
        tree.insert(2, arr._element)
    return arr
