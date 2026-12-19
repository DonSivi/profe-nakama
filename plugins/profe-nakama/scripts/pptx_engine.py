"""Slide engine of profe-nakama decks (python-pptx + reviewed OOXML). Generic: it holds no design of its own.

Each job's design system (chosen in the Claude Design proposal, skills/nami/references/design-proposal.md) is set
once with `use_design(...)`: palette, fonts, background, accent, photo frame, images and their alt texts. The job's
slide builders then compose every slide for its idea with these primitives:
- shapes and lines: box, arrow, group, style, fill_xml/line_xml/effects_xml, linear;
- text that measures and fits with the deck's real fonts: R, P, body, text, measure, lines_of, t_w, balanced_lines;
- photos cropped to their frame, or a labelled replaceable frame when there is no image: photo, pending_frame;
- Deck and Sl: a slide, its title (auto-fit), and its build steps in reading order (click / then);
- motion: Sl.finalize groups every shape into steps (none left unanimated) and writes the transition and the timing
  XML: automatic steps first, then one click per group, each element on its own («after previous»), never «with previous».

Canvas: 1280x720 design px (1 px = 9525 EMU = 0.75 pt).
Effects per step: Sl.click(..., kind="fade"|"zoom"|"float-up"|"wipe-left"). Without an explicit kind, the effect is
inferred from the shape name (effect_kind), kept for older builders.
"""
import copy
import hashlib
import io
import itertools
import random
import math
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from lxml import etree
from xml.sax.saxutils import escape
from PIL import Image
from pptx import Presentation
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE, MSO_SHAPE_TYPE
from pptx.enum.text import MSO_AUTO_SIZE
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from pptx.oxml.ns import qn
from pptx.parts.image import ImagePart
from pptx.util import Emu

import job_paths
import pptx_checks as chk

PX = 9525
A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
P_NS = "http://schemas.openxmlformats.org/presentationml/2006/main"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"

# ------------------------------------------------------------------ design system of the job
class Design:
    """The job's design tokens. Neutral defaults; a job sets its own with use_design()."""

    def __init__(self):
        self.title_font, self.title_bold_font = "Arial", "Arial"       # font roles (typefaces as the deck names them)
        self.body_font, self.body_bold_font = "Arial", "Arial"
        self.ink, self.soft_ink = "111111", "333333"            # main and body text colours
        self.content_size = 22                                 # content text, the same on every slide (20 to 22 pt)
        self.accent = "444444"                                      # glow, arrows, frame dashes
        self.shadow_color = "141618"                                      # shadow colour
        self.background = "FFFFFF"                                       # base background of every slide (fill or background spec)
        self.inverted = None                       # inverted slides: the Design fields that change, e.g. {background, ink, soft_ink}
        self.backgrounds = {}                      # the background by kind of slide: {portada, seccion, contenido, despedida}: a spec or a list the slides of that kind take in turns
        self.photo_frame = "222222"                                  # photo bezel fill (fill spec)
        self.light = "F2F3F5"                                       # text on dark frames
        self.palette = []                                        # the design system's other colours (hex)
        self.images = Path(".")                                   # folder of <key>.jpg photos
        self.alt = {}                                               # key -> alt text
        self.pending = {}                                        # key -> description of a suggested image
        self.searches = {}               # key -> its 3 planned photo searches of 1-2 words, most precise first (images.md)
        self.color_fix = None                                  # optional fn(PIL image) -> image (e.g. cool balance)
        self.pending_frame = None                                 # optional fn(sl, parent, key, x, y, w, h, desc[, r])


D = Design()
JOB = None   # the topic's hidden folder, set by deck_job.run (otherwise found from the working folder)


def _job():
    return JOB or job_paths.hidden()


def design_file(name):
    """A file of the design named in a background spec (`("i", name)`): a relative name opens from the job's work area
    (<hidden>/presentation/), whatever the process folder is, so the file travels with the job (group 9 part 2a, 13.4)."""
    path = Path(name)
    job = _job()
    if not path.is_absolute() and job is not None and (job / "presentation").is_dir():
        return job / "presentation" / path
    return path


def use_design(fonts_dir=None, **tokens):
    """Set the job's design: any Design field (title_font, body_font, tinta, acento, fondo, marco_foto, imagenes, alt…).
    fuentes_dir: the job's font files, used to measure text exactly as PowerPoint will draw it.
    Inside a job (a topic.json above the work area) the program gives the fonts (<hidden>/fonts) and the photo folder
    (<hidden>/images): the files of a job travel to other computers, so whatever `fonts_dir` and `images` name is
    ignored (group 9 part 2a, 12.7); with no fonts there, it stops plainly as deck_job.run does."""
    job = _job()
    if job is not None:
        if not chk.preview.FAMILIES:
            import deck_job                  # the same rescue and plain stop as deck_job.run, naming the families (R3-001)
            deck_job._fonts_of_the_topic(job, job / "presentation", [], tokens.get("title_font"),
                                         tokens.get("body_font"))
        fonts_dir = job / "fonts" if not chk.preview.FAMILIES else None
        tokens["images"] = job / "images"
    for k, v in tokens.items():
        if not hasattr(D, k):
            # way-out: efield
            raise ValueError(f"campo de diseño desconocido: {k}")
        if k == "background":
            _check_background(v)
        if k == "backgrounds":
            _check_backgrounds(v)
        if k == "inverted" and v is not None:
            if "background" in v:
                _check_background(v["background"])
            if "backgrounds" in v:
                _check_backgrounds(v["backgrounds"])
        if k == "searches":
            import free_images
            for key, options in (v or {}).items():
                problem = free_images.words_problem(options)
                if problem:
                    # way-out: esearches
                    raise ValueError(f"búsquedas de la foto «{key}»: {problem}")
        if k == "inverted" and v is not None:
            unknown = [f for f in v if not hasattr(D, f) or f == "inverted"]
            if unknown or "background" not in v:
                # way-out: einvf
                raise ValueError(f"fondo invertido: necesita «background» y solo campos de diseño ({', '.join(unknown)})")
        setattr(D, k, Path(v) if k == "images" else v)
    if fonts_dir:
        chk.use_fonts(fonts_dir)
    return D


SLIDE_KINDS = ("portada", "seccion", "contenido", "despedida")


def _check_backgrounds(by_kind):
    """The backgrounds by kind of slide (creator, 2026-12-02: «deberia moverse dependiendo del tipo de diapositiva …
    que sea más dinámico, no todo igual»): each key a kind of slide, each value a background (cover, section and
    closing: one each, always the same) or, for content slides only, a non-empty list of them, taken in turns."""
    for kind, value in (by_kind or {}).items():
        if kind not in SLIDE_KINDS:
            # way-out: ebgs
            raise ValueError(f"fondos por tipo de diapositiva: «{kind}» no es un tipo de diapositiva "
                             f"({', '.join(SLIDE_KINDS)})")
        if isinstance(value, list) and not value:
            # way-out: ebgs
            raise ValueError(f"fondos por tipo de diapositiva: «{kind}» tiene una lista vacía: dele al menos un fondo "
                             "o quítelo")
        if isinstance(value, list) and value and value[0] in ("s", "l", "r", "n", "d", "f", "i"):
            # way-out: ebg
            raise ValueError(f"fondos por tipo de diapositiva: «{kind}» es una lista {value!r}: una lista solo va "
                             "cuando los fondos se turnan; un degradado, un ruido o una mancha se escriben entre "
                             "paréntesis (una tupla)")
        if isinstance(value, list) and kind != "contenido":
            # cover, section and closing keep one fixed design each (creator, 2026-12-02: «la portada tiene el
            # diseño A, la despedida el B y las de sección el C … ese diseño C lo llevarán todas las diapositivas
            # con titulo de sección»)
            # way-out: ebgs
            raise ValueError(f"fondos por tipo de diapositiva: «{kind}» es una lista, pero solo las de contenido "
                             f"turnan fondos: la portada, las secciones y la despedida llevan un solo fondo cada una, "
                             f"siempre el mismo")
        for one in value if isinstance(value, list) else [value]:
            _check_background(one)


def _check_background(spec):
    """A background spec the engine can draw, checked when the design is set, so a mistake never surfaces later as a
    bare error in the middle of a slide: a colour, ("l", angle, stops) / ("r", stops[, rect]) gradients, ("n", base,
    amount[, where]) noise, ("d", base, blobs, blur) blur, ("f", base, stains) stains, ("i", file) an image. A list is
    never a background (in `backgrounds` a list is the turns)."""
    def bad(why=""):
        # way-out: ebg
        raise ValueError(f"fondo desconocido: {spec!r}{': ' + why if why else ''}")
    if isinstance(spec, str):
        if not re.fullmatch(r"[0-9A-Fa-f]{6}", spec):
            bad("un color va en seis cifras hexadecimales")
        return
    if not isinstance(spec, tuple) or not spec or spec[0] not in ("s", "l", "r", "n", "d", "f", "i"):
        bad()
    kind = spec[0]
    if kind in ("n", "d", "f"):
        if len(spec) < 3:
            bad()
        _check_background(spec[1])
    if kind == "f":
        for stain in spec[2]:
            if len(stain) != 7:
                # way-out: ebg
                raise ValueError(f"mancha {stain!r}: lleva (x, y, radio, color, opacidad, desenfoque, forma)")
            if not isinstance(stain[6], int) or isinstance(stain[6], bool):
                # way-out: ebg
                raise ValueError(f"mancha {stain!r}: su forma es un número entero (el mismo número da siempre la misma "
                                 "mancha)")
            if not 0 < stain[4] <= 1:
                # way-out: ebg
                raise ValueError(f"mancha {stain!r}: la opacidad va de 0 a 1")


def image_names():
    """The files of the design the engine draws as backgrounds: every `("i", name)` in the design's background,
    backgrounds (by kind of slide, lists in turns) and inverted fields, also under the bases of noise, blur and stains.
    These are the only design files the program may shrink (design_images); the names are as the specs write them."""
    found = set()

    def walk(spec):
        if isinstance(spec, list):
            for one in spec:
                walk(one)
        elif isinstance(spec, tuple) and spec:
            if spec[0] == "i" and len(spec) > 1:
                found.add(str(spec[1]))
            elif spec[0] in ("n", "d", "f") and len(spec) > 1:
                walk(spec[1])

    for field in (D.background, *D.backgrounds.values(),
                  *(((D.inverted or {}).get("background"),) + tuple((D.inverted or {}).get("backgrounds", {}).values()))):
        walk(field)
    return sorted(found)


def E(px):
    return Emu(int(round(px * PX)))


# ------------------------------------------------------------------ XML helpers
def _clr(hex_, alpha=1.0):
    a = "" if alpha >= 1 else f'<a:alpha val="{int(alpha * 100000)}"/>'
    return f'<a:srgbClr val="{hex_}">{a}</a:srgbClr>'


def fill_xml(spec):
    if spec is None:
        return f'<a:noFill xmlns:a="{A_NS}"/>'
    if isinstance(spec, str):
        spec = ("s", spec)
    kind = spec[0]
    if kind == "s":
        alpha = spec[2] if len(spec) > 2 else 1.0
        return f'<a:solidFill xmlns:a="{A_NS}">{_clr(spec[1], alpha)}</a:solidFill>'
    if kind == "l":
        stops = "".join(f'<a:gs pos="{int(p * 1000)}">{_clr(h, a)}</a:gs>' for p, h, a in spec[2])
        return (f'<a:gradFill xmlns:a="{A_NS}" rotWithShape="1"><a:gsLst>{stops}</a:gsLst>'
                f'<a:lin ang="{int(spec[1] * 60000)}" scaled="0"/></a:gradFill>')
    if kind == "r":
        stops = "".join(f'<a:gs pos="{int(p * 1000)}">{_clr(h, a)}</a:gs>' for p, h, a in spec[1])
        l, t, r, b = spec[2] if len(spec) > 2 else (50000, 50000, 50000, 50000)
        return (f'<a:gradFill xmlns:a="{A_NS}" rotWithShape="1"><a:gsLst>{stops}</a:gsLst>'
                f'<a:path path="circle"><a:fillToRect l="{l}" t="{t}" r="{r}" b="{b}"/></a:path></a:gradFill>')
    if kind == "p":
        return (f'<a:pattFill xmlns:a="{A_NS}" prst="{spec[1]}"><a:fgClr>{_clr(spec[2])}</a:fgClr>'
                f'<a:bgClr>{_clr(spec[3])}</a:bgClr></a:pattFill>')
    # way-out: efill
    raise ValueError(spec)


# --------------------------------------------- backgrounds (slide-design.md, «A family of backgrounds, by design»)
BG_PX = (1920, 1080)          # rendered backgrounds: 1.5 pixels per design pixel
BG_IMAGE = ("n", "d", "f", "i")    # noise, soft blurred blobs or stains over a fill, the design's own image
_bg_cache = {}


def _rgb(hex_):
    return tuple(int(hex_[i:i + 2], 16) for i in (0, 2, 4))


def _ramp(spec, w, h):
    """Position 0-1 of every pixel along a linear ("l", angle, stops) or radial ("r", stops[, rect]) spec, and its stops."""
    import math
    import numpy as np
    y, x = np.mgrid[0:h, 0:w]
    if spec[0] == "l":
        a = math.radians(spec[1])
        t, stops = x / w * math.cos(a) + y / h * math.sin(a), spec[2]
    else:
        l, t_, _r, _b = spec[2] if len(spec) > 2 else (50000, 50000, 50000, 50000)
        t, stops = np.hypot(x / w - l / 100000, y / h - t_ / 100000), spec[1]
    return (t - t.min()) / max(t.max() - t.min(), 1e-9), [st[0] / 100 for st in stops], stops


def _layer_array(spec, w, h):
    """Any background spec drawn as an (h, w, 3) float array; noise and blur take any other spec as their base, so
    they mix (blur under noise, noise over a gradient)."""
    import numpy as np
    from PIL import ImageDraw, ImageFilter
    if isinstance(spec, str):
        spec = ("s", spec)
    kind = spec[0]
    if kind == "s":
        return np.ones((h, w, 3)) * np.array(_rgb(spec[1]), float)
    if kind in ("l", "r"):
        t, pos, stops = _ramp(spec, w, h)
        return np.stack([np.interp(t, pos, [_rgb(st[1])[ch] for st in stops]) for ch in range(3)], axis=-1)
    if kind == "n":
        arr = _layer_array(spec[1], w, h)
        grain = np.random.default_rng(7).normal(0, spec[2] * 255, (h, w, 1))
        if len(spec) > 3:                      # where the grain shows: a linear or radial ramp of strengths 0-1
            t, pos, stops = _ramp(spec[3], w, h)
            grain = grain * np.interp(t, pos, [st[1] for st in stops])[..., None]
        return np.clip(arr + grain, 0, 255)
    if kind == "d":
        k = w / 1280
        img = Image.fromarray(_layer_array(spec[1], w, h).astype("uint8"))
        for x, y, r, hex_, alpha in spec[2]:      # only the mask is blurred, so no dark halo creeps in
            mask = Image.new("L", (w, h), 0)
            ImageDraw.Draw(mask).ellipse([(x - r) * k, (y - r) * k, (x + r) * k, (y + r) * k], fill=int(alpha * 255))
            img = Image.composite(Image.new("RGB", (w, h), _rgb(hex_)), img, mask.filter(ImageFilter.GaussianBlur(spec[3] * k)))
        return np.asarray(img, float)
    if kind == "f":
        return _stains(spec, w, h)
    if kind == "i":
        return np.asarray(Image.open(design_file(spec[1])).convert("RGB").resize((w, h), Image.LANCZOS), float)
    # way-out: ebg
    raise ValueError(f"fondo desconocido: {spec}")


def _stains(spec, w, h):
    """("f", base, [(x, y, radius, hex, alpha, blur, seed)…]): blurred stains with a shape of their own over any base
    (creator, 2026-12-02: «la mancha debe verse radial, o deforme, o con formas libres extrañas»; «parece más un
    degrado que un desenfoque»). Each stain is an irregular closed outline around (x, y), about `radius` design px
    from its centre to its edge (twice that across), whose edge wanders with the seed (a whole number); it is filled at `alpha` and blurred `blur` px, little enough
    that its outline still shows. Several stains with different blurs make one ink stain with a sharper core."""
    import math
    import numpy as np
    from PIL import ImageDraw, ImageFilter
    k = w / 1280
    img = Image.fromarray(np.clip(_layer_array(spec[1], w, h), 0, 255).astype("uint8"))
    for x, y, size, hex_, alpha, blur, seed in spec[2]:     # size: the radius
        rnd = random.Random(seed)
        waves = [(n, rnd.uniform(0.05, 0.2) / (n - 1) ** 0.4, rnd.uniform(0, 2 * math.pi)) for n in range(2, 7)]
        points = []
        for i in range(240):
            t = 2 * math.pi * i / 240
            r = size * (1 + sum(a * math.sin(n * t + ph) for n, a, ph in waves))
            points.append(((x + r * math.cos(t)) * k, (y + r * math.sin(t) * rnd.uniform(0.97, 1.03)) * k))
        mask = Image.new("L", (w, h), 0)
        ImageDraw.Draw(mask).polygon(points, fill=int(alpha * 255))
        img = Image.composite(Image.new("RGB", (w, h), _rgb(hex_)), img, mask.filter(ImageFilter.GaussianBlur(blur * k)))
    return np.asarray(img, float)


def render_background(spec):
    """JPEG bytes of a background spec that is drawn as an image (BG_IMAGE). ("n", base, amount[, where]) grain of
    strength amount (0-1) over any base, optionally only where a ramp says, e.g. ("l", 0, [(0, 0), (100, 1)]) from
    clean to grainy, or ("r", [(0, 1), (60, 0)], (20000, 30000, 20000, 30000)) a grainy zone; ("d", base,
    [(x, y, r, hex, alpha)...], blur) soft colour blobs (design px) blurred over any base; ("i", path) the design's
    own image (texture, shapes), stretched to the slide. Bases nest: noise over blur over a gradient."""
    key = repr(spec)
    if key not in _bg_cache:
        import numpy as np
        buf = io.BytesIO()
        Image.fromarray(np.clip(_layer_array(spec, *BG_PX), 0, 255).astype("uint8")).save(buf, "JPEG", quality=92)
        _bg_cache[key] = buf.getvalue()
    return _bg_cache[key]


def background_xml(part, spec):
    """The <p:bg> of a slide or master part: a fill, or a rendered background embedded once per package."""
    if not isinstance(spec, str) and spec is not None and spec[0] in BG_IMAGE:
        _img, rid = part.get_or_add_image_part(io.BytesIO(render_background(spec)))
        fill = (f'<a:blipFill xmlns:a="{A_NS}" xmlns:r="{R_NS}" dpi="0" rotWithShape="1"><a:blip r:embed="{rid}"/>'
                f'<a:srcRect/><a:stretch><a:fillRect/></a:stretch></a:blipFill>')
    else:
        fill = fill_xml(spec)
    return etree.fromstring(f'<p:bg xmlns:p="{P_NS}"><p:bgPr>{fill}<a:effectLst xmlns:a="{A_NS}"/></p:bgPr></p:bg>')


def line_xml(spec, head=False):
    if spec is None:
        return f'<a:ln xmlns:a="{A_NS}"><a:noFill/></a:ln>'
    hex_, w_px = spec[0], spec[1]
    dash = f'<a:prstDash val="{spec[2]}"/>' if len(spec) > 2 and spec[2] else ""
    tail = '<a:tailEnd type="triangle" w="med" len="med"/>' if head else ""
    return (f'<a:ln xmlns:a="{A_NS}" w="{int(w_px * PX)}" cap="rnd"><a:solidFill>{_clr(hex_)}</a:solidFill>'
            f'{dash}<a:round/>{tail}</a:ln>')


def effects_xml(shadow=None, glow=None):
    parts = []
    if glow:
        parts.append(f'<a:glow rad="{int(glow[0] * PX)}">{_clr(D.accent, glow[1])}</a:glow>')
    if shadow == "card":
        parts.append(f'<a:outerShdw blurRad="{int(24 * PX)}" dist="{int(12 * PX)}" dir="5400000" algn="t" '
                     f'rotWithShape="0">{_clr(D.shadow_color, 0.30)}</a:outerShdw>')
    elif shadow == "device":
        parts.append(f'<a:outerShdw blurRad="{int(44 * PX)}" dist="{int(26 * PX)}" dir="5400000" algn="t" '
                     f'rotWithShape="0">{_clr(D.shadow_color, 0.38)}</a:outerShdw>')
    elif shadow == "soft":
        parts.append(f'<a:outerShdw blurRad="{int(14 * PX)}" dist="{int(6 * PX)}" dir="5400000" algn="t" '
                     f'rotWithShape="0">{_clr(D.shadow_color, 0.22)}</a:outerShdw>')
    if not parts:
        return None
    return f'<a:effectLst xmlns:a="{A_NS}">{"".join(parts)}</a:effectLst>'


def style(shape, fill=None, line=None, shadow=None, glow=None, head=False):
    sp = shape._element
    spPr = sp.find(qn("p:spPr"))
    for tag in ("a:noFill", "a:solidFill", "a:gradFill", "a:pattFill", "a:blipFill", "a:grpFill", "a:ln", "a:effectLst"):
        for el in spPr.findall(qn(tag)):
            spPr.remove(el)
    anchor = spPr.find(qn("a:prstGeom"))
    for xml in (fill_xml(fill), line_xml(line, head), effects_xml(shadow, glow)):
        if xml is None:
            continue
        el = etree.fromstring(xml)
        anchor.addnext(el)
        anchor = el
    st = sp.find(qn("p:style"))
    if st is not None:
        sp.remove(st)


def linear(angle_css, stops):
    return ("l", (angle_css - 90) % 360, stops)


def glow_fill(alpha, color=None):
    c = color or D.accent
    return ("r", [(0, c, alpha), (66, c, 0), (100, c, 0)])


SHAPES = {"rect": MSO_SHAPE.RECTANGLE, "round": MSO_SHAPE.ROUNDED_RECTANGLE, "ellipse": MSO_SHAPE.OVAL,
          "dome": MSO_SHAPE.ROUND_2_SAME_RECTANGLE, "chevron": MSO_SHAPE.CHEVRON, "arc": MSO_SHAPE.ARC,
          "hex": MSO_SHAPE.HEXAGON, "tri": MSO_SHAPE.ISOSCELES_TRIANGLE, "cloud": MSO_SHAPE.CLOUD,
          "diamond": MSO_SHAPE.DIAMOND, "cycle": MSO_SHAPE.CIRCULAR_ARROW}


def box(shapes, x, y, w, h, kind="rect", r=None, fill=None, line=None, shadow=None, glow=None, name="Forma", adj=None):
    shp = shapes.add_shape(SHAPES[kind], E(x), E(y), E(w), E(h))
    shp.name = name
    if kind == "round":
        shp.adjustments[0] = min(0.5, (r if r is not None else 12) / float(min(w, h)))
    elif kind == "dome":
        shp.adjustments[0] = min(0.5, r[0] / float(min(w, h)))
        shp.adjustments[1] = min(0.5, r[1] / float(min(w, h)))
    elif adj:
        for i, v in enumerate(adj):
            shp.adjustments[i] = v
    style(shp, fill, line, shadow, glow)
    return shp


def arrow(shapes, x1, y1, x2, y2, color=None, w=4, head=True, dash=None, name="~Flecha"):
    c = shapes.add_connector(MSO_CONNECTOR.STRAIGHT, E(x1), E(y1), E(x2), E(y2))
    c.name = name
    sp = c._element
    spPr = sp.find(qn("p:spPr"))
    for el in spPr.findall(qn("a:ln")):
        spPr.remove(el)
    spPr.append(etree.fromstring(line_xml((color or D.accent, w, dash), head)))
    st = sp.find(qn("p:style"))
    if st is not None:
        sp.remove(st)
    return c


MIN_ARROW = 28       # the shortest arrow of a cycle that still reads as one (px)


def edge_gap(b1, b2):
    """The space (px) between two boxes (x, y, w, h) along the line between their centres: where a cycle's arrow goes."""
    (x1, y1, w1, h1), (x2, y2, w2, h2) = b1, b2
    dx, dy = (x2 + w2 / 2) - (x1 + w1 / 2), (y2 + h2 / 2) - (y1 + h1 / 2)
    exit_ = lambda hw, hh: min(hw / abs(dx) if dx else 1e9, hh / abs(dy) if dy else 1e9)
    return math.hypot(dx, dy) * (1 - exit_(w1 / 2, h1 / 2) - exit_(w2 / 2, h2 / 2))


def cycle_boxes(n, x, y, w, h, box_w, box_h, start=-90):
    """Where the n boxes of a cycle go inside the area (x, y, w, h): round an ellipse as wide and tall as the boxes
    are, the first at the top, clockwise, each moved along it until the spaces between neighbours are the same, so the
    arrows come out alike (note 20 of the beta test). Returns the top-left corner of each box, in cycle order."""
    k = min((w - box_w) / 2 / box_w, (h - box_h) / 2 / box_h)
    if n < 3 or k <= 0:
        # way-out: ecycle
        raise ValueError("ciclo: hacen falta al menos 3 recuadros y un área mayor que ellos para repartirlos")
    cx, cy, rx, ry = x + w / 2, y + h / 2, k * box_w, k * box_h
    angles = [math.radians(start + 360 * i / n) for i in range(n)]
    place = lambda t: (cx + rx * math.cos(t) - box_w / 2, cy + ry * math.sin(t) - box_h / 2, box_w, box_h)
    step = 2 * math.pi / n
    for _ in range(400):    # the first box stays at the top; each other one slides towards the larger space
        boxes = [place(t) for t in angles]
        gaps = [edge_gap(boxes[i], boxes[(i + 1) % n]) for i in range(n)]
        top = max(max(gaps), 1.0)
        for i in range(1, n):     # a small move, never past half the way to a neighbour: the order stays clockwise
            lo, hi = angles[i - 1], (angles[i + 1] if i + 1 < n else angles[0] + 2 * math.pi)
            moved = angles[i] + 0.02 * step * (gaps[i] - gaps[i - 1]) / top
            angles[i] = min(max(moved, (angles[i] + lo) / 2), (angles[i] + hi) / 2)
    boxes = [place(t) for t in angles]
    apart = lambda a, b: a[0] + a[2] <= b[0] or b[0] + b[2] <= a[0] or a[1] + a[3] <= b[1] or b[1] + b[3] <= a[1]
    if not all(apart(boxes[i], boxes[j]) for i in range(n) for j in range(i + 1, n)):
        # way-out: ecycle
        raise ValueError(f"ciclo: {n} recuadros de {box_w:.0f}×{box_h:.0f} px no caben alrededor del área de "
                         f"{w:.0f}×{h:.0f} px sin encimarse: use un área mayor, recuadros más chicos o menos recuadros")
    return [b[:2] for b in boxes]


def cycle_arrows(shapes, boxes, gap=10, color=None, w=4, name="~Flecha del ciclo"):
    """The arrows of a cycle, drawn geometrically: each one goes from the edge of a box towards the edge of the next
    along the line between their centres, filling its own space with the same gap to both boxes, behind them (note 20
    of the beta test, replacing the rule of 2026-11-02 that gave every arrow the length of the shortest: «la de abajo,
    tiene un espacio enorme, pudo ser más grande»). Never shorter than MIN_ARROW. boxes: the shapes in cycle order
    (the last one points back to the first); place them with cycle_boxes so the spaces come out alike."""
    px = [(b.left / PX, b.top / PX, b.width / PX, b.height / PX) for b in boxes]
    segs = []
    for (x1, y1, w1, h1), (x2, y2, w2, h2) in zip(px, px[1:] + px[:1]):
        c1, c2 = (x1 + w1 / 2, y1 + h1 / 2), (x2 + w2 / 2, y2 + h2 / 2)
        dx, dy = c2[0] - c1[0], c2[1] - c1[1]
        exit_ = lambda hw, hh: min(hw / abs(dx) if dx else 1e9, hh / abs(dy) if dy else 1e9)
        t1, t2 = exit_(w1 / 2, h1 / 2), exit_(w2 / 2, h2 / 2)
        p1 = (c1[0] + dx * t1, c1[1] + dy * t1)
        p2 = (c2[0] - dx * t2, c2[1] - dy * t2)
        segs.append((p1, p2, (dx * dx + dy * dy) ** 0.5 * (1 - t1 - t2)))
    if min(L for _, _, L in segs) - 2 * gap < MIN_ARROW:
        # way-out: ecycle
        raise ValueError("los recuadros del ciclo están demasiado juntos para dibujar sus flechas")
    out = []
    tree = shapes._spTree
    for k, (p1, p2, L) in enumerate(segs, 1):
        length = L - 2 * gap
        mx, my = (p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2
        ux, uy = (p2[0] - p1[0]) / L, (p2[1] - p1[1]) / L
        a = arrow(shapes, mx - ux * length / 2, my - uy * length / 2, mx + ux * length / 2, my + uy * length / 2,
                  color=color, w=w, name=f"{name} {k}")
        tree.remove(a._element)
        tree.insert(2, a._element)      # behind the boxes
        out.append(a)
    return out


SLIDE_PX = (1280, 720)
FOOT_MARGIN = 24     # where a content slide's last element ends above the bottom edge: within the check's 16 to 32 px


def spread(rows, bottom=None):
    """Spreads a content slide's rows over its height (note 71 of the beta test: «no quiero que quede pegado al borde,
    pero que el margen sea chico … que todos los elementos puedan respirar mejor»): the first row keeps its top, the
    last ends at `bottom` (the slide's height minus FOOT_MARGIN), and the space between rows is the same. rows: one
    list of shapes (or groups) per row, top to bottom. A single row cannot spread: give it the height instead (the
    pieces take `h`). Returns the gap between rows (px)."""
    bottom = SLIDE_PX[1] - FOOT_MARGIN if bottom is None else bottom
    spans = [(min(s.top for s in r) / PX, max(s.top + s.height for s in r) / PX) for r in rows if r]
    rows = [r for r in rows if r]
    if len(rows) < 2:
        # way-out: espread
        raise ValueError("repartir: hacen falta al menos dos filas; a una sola dele el alto que ocupa")
    gap = (bottom - spans[0][0] - sum(b - t for t, b in spans)) / (len(rows) - 1)
    if gap < 0:
        # way-out: espread
        raise ValueError(f"repartir: las filas miden más que el espacio hasta {bottom:.0f} px: achique alguna o use menos")
    def move(sh, dy):     # a group moves its shapes, so every check reads them where they are drawn
        if sh.shape_type == MSO_SHAPE_TYPE.GROUP:
            for child in sh.shapes:
                move(child, dy)
            sh._element.recalculate_extents()
        else:
            sh.top = E(sh.top / PX + dy)

    y = spans[0][0]
    for r, (t, b) in zip(rows, spans):
        for sh in r:
            move(sh, y - t)
        y += (b - t) + gap
    return gap
TIMELINE_LABEL_LINES = 3   # an event's label: a short caption under its dot, never a paragraph


def _timeline_texts(e):
    return body(e["fecha"], bold=True, color=D.accent, align="c"), body(e["etiqueta"], color=D.ink, align="c")


def _timeline_fits(events, slot):
    """True when every date fits one line and every label TIMELINE_LABEL_LINES lines of a slot `slot` px wide, with
    no word wider than the slot."""
    for e in events:
        for para, most in zip(_timeline_texts(e), (1, TIMELINE_LABEL_LINES)):
            run = para["runs"][0]
            if lines_of([para], slot) > most or any(t_w((wd,) + run[1:]) > slot for wd in run[0].split()):
                return False
    return True


def timeline(shapes, events, x=72, y=220, w=1136, dot=22, gap=24, color=None, name="Línea de tiempo"):
    """A horizontal timeline: events [{"fecha", "etiqueta"}] in time order, evenly spaced from left to right, each a dot
    on the rail with its date above and its label below, at the content size. The rail is one segment per event (from
    the previous stop to its dot), all behind the dots (slide-design.md), so each stage enters with its segment.
    (x, y): top left; w: width. Returns [(segment, dot, date, label)] per event, for the slide's builds."""
    if not isinstance(events, list) or len(events) < 2 or not all(
            isinstance(e, dict) and str(e.get("fecha") or "").strip() and str(e.get("etiqueta") or "").strip()
            for e in events):
        # way-out: etimeline
        raise ValueError("línea de tiempo: necesita al menos 2 eventos, en orden, cada uno con «fecha» y «etiqueta»")
    if x < 0 or x + w > SLIDE_PX[0]:
        # way-out: etimeline
        raise ValueError(f"línea de tiempo: x={x} y w={w} salen del ancho de la diapositiva ({SLIDE_PX[0]} px)")
    events = [{"fecha": str(e["fecha"]).strip(), "etiqueta": str(e["etiqueta"]).strip()} for e in events]
    n = len(events)
    slot = w / n - gap
    if not _timeline_fits(events, slot):
        most = next((k for k in range(n - 1, 1, -1) if _timeline_fits(events, w / k - gap)), None)
        if most:
            # way-out: etimeline
            raise ValueError(f"línea de tiempo: {n} eventos no entran en {w} px (cada fecha en una línea, cada "
                             f"etiqueta en {TIMELINE_LABEL_LINES} líneas a lo sumo); con textos de este largo entran "
                             f"{most} eventos: use {most} o menos, o acorte las etiquetas")
        # way-out: etimeline
        raise ValueError(f"línea de tiempo: ni 2 eventos entran en {w} px: acorte las fechas a una línea y las "
                         f"etiquetas a {TIMELINE_LABEL_LINES} líneas de {w / 2 - gap:.0f} px")
    date_h = max(measure([_timeline_texts(e)[0]], slot) for e in events) + 3
    labels = even_texts([e["etiqueta"] for e in events], slot, color=D.ink)
    label_h = max(measure(paras, slot) for paras in labels) + 3
    air = 12
    need = date_h + air + dot + air + label_h
    if y < 0 or y + need > SLIDE_PX[1]:
        # way-out: etimeline
        raise ValueError(f"línea de tiempo: necesita {need:.0f} px de alto y desde y={y} quedan "
                         f"{SLIDE_PX[1] - y} px: súbala o acorte las etiquetas")
    rail_y = y + date_h + air + dot / 2
    tree = shapes._spTree
    out, prev = [], x
    for k, e in enumerate(events, 1):
        cx = x + (w / n) * (k - 0.5)
        seg = arrow(shapes, prev, rail_y, cx, rail_y, color=color, head=False, name=f"~Riel {k}")
        tree.remove(seg._element)
        tree.insert(1 + k, seg._element)   # behind every dot, in rail order
        prev = cx
        d = box(shapes, cx - dot / 2, rail_y - dot / 2, dot, dot, "ellipse", fill=color or D.accent, name=f"Hito {k}")
        date_para = _timeline_texts(e)[0]
        date, _ = text(shapes, cx - slot / 2, y, slot, [date_para], h=date_h, anchor="b", name=f"Fecha {k}")
        label, _ = text(shapes, cx - slot / 2, rail_y + dot / 2 + air, slot, labels[k - 1], h=label_h, anchor="t",
                        name=f"Evento {k}")
        out.append((seg, d, date, label))
    return out


# ------------------------------------------------------------------ text
# Office's own highlighter colours: never in a deck (slide-design.md, «Emphasis in the text»).
OFFICE_HIGHLIGHTS = {"FFFF00", "00FFFF", "FF00FF", "00FF00", "0000FF", "FF0000", "000080", "008080", "008000",
                     "800080", "800000", "808000", "808080", "C0C0C0", "000000"}


def palette_colors():
    """Every colour of the job's design system, as upper-case hex."""
    tokens = [D.ink, D.soft_ink, D.accent, D.shadow_color, D.light, D.background, D.photo_frame, *D.palette,
              *(D.inverted or {}).values()]
    return {t.upper() for t in tokens if isinstance(t, str) and re.fullmatch(r"[0-9A-Fa-f]{6}", t)}


def R(text, size, face=None, bold=False, color=None, highlight=None):
    """A run: (text, size pt, typeface, bold, colour[, highlight]). Bold body/title text uses the bold role of the
    design. A highlight is a colour of the design's palette, never one of Office's own highlighter colours."""
    face = face or D.body_font
    if bold and face == D.body_font:
        face = D.body_bold_font
    if bold and face == D.title_font:
        face = D.title_bold_font
    run = (text, size, face, bold, color or D.soft_ink)
    if highlight is None:
        return run
    if highlight.upper() in OFFICE_HIGHLIGHTS or highlight.upper() not in palette_colors():
        # way-out: ehl
        raise ValueError(f"resaltado {highlight}: solo colores de la paleta del diseño")
    return run + (highlight.upper(),)


def P(runs, align="l", pitch=None, after=0, before=0):
    if isinstance(runs, tuple):
        runs = [runs]
    return {"runs": runs, "align": align, "pitch": pitch, "after": after, "before": before}


def _pitch(par):
    if par["pitch"]:
        return par["pitch"]
    size = max(r[1] for r in par["runs"])
    return size * (1.22 if par["runs"][0][2] in (D.title_font, D.title_bold_font) else 1.4)


def _rr(run):
    return tuple(run[:4])


def measure(paras, width_px):
    total = 0.0
    for par in paras:
        lines = chk.wrap_count([_rr(r) for r in par["runs"]], width_px * 0.75)
        total += lines * _pitch(par) + par["after"] + par["before"]
    return total / 0.75


def lines_of(paras, width_px):
    return sum(chk.wrap_count([_rr(r) for r in par["runs"]], width_px * 0.75) for par in paras)


def t_w(run):
    """Ancho de una línea (px) del texto de un run."""
    return chk.line_width_pt([_rr(run)]) / 0.75


# A label inside a shape (a chip, a badge, a card's heading band, a number in its circle) is set at this line pitch:
# there the preview's model puts the baseline where PowerPoint does, within 0.7 px, for every font measured
# (calibration deck in PowerPoint, 2026-12-06: Archivo Condensed, Source Sans 3, Lexend, Manrope, Fraunces, Jost; at
# 1.0 and 1.5 times the size some fonts sit up to 4 px higher than the model). center_ink then centres it exactly.
LABEL_PITCH = 1.2


def _all_shapes(shapes):
    """Every shape, the ones inside groups included."""
    for sh in shapes:
        yield sh
        if sh.shape_type == MSO_SHAPE_TYPE.GROUP:
            yield from _all_shapes(sh.shapes)


def _clean_workbook(chart):
    """The final periods of the text cells of a chart's embedded data sheet (text_forms.sheet_texts), so «Editar datos»
    never brings back a period the slide lost (Sl.finalize). Parts with nothing to change keep their bytes."""
    import io
    import zipfile
    import text_forms
    book = getattr(chart.part.chart_workbook, "xlsx_part", None)
    if book is None:
        return
    source = zipfile.ZipFile(io.BytesIO(book.blob))
    out, changed = io.BytesIO(), False
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as target:
        for info in source.infolist():
            data = source.read(info.filename)
            if info.filename.endswith(".xml"):
                root = etree.fromstring(data)
                touched = False
                for group in text_forms.sheet_texts(info.filename, root):
                    touched |= text_forms.remove_final_period([(t, t.text or "") for t in group])
                if touched:
                    data, changed = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True), True
            target.writestr(info, data)
    if changed:
        book._blob = out.getvalue()


def drop_final_period(p):
    """Remove the final period of one <a:p> (text_forms.final_period), from the run that holds it: the engine does it
    by itself, so a slide never costs a rejection or a rebuild for it (creator, 2026-12-03: «quitar el punto y ya, no
    quiero gasto de tokens por un puto punto, se quita y YA»). A line break inside the paragraph reads as a space, so
    «tinta⏎etc.» is still an abbreviation. Returns True when a period was removed."""
    import text_forms
    return text_forms.remove_final_period([(el, el.text or "") if el.tag == qn("a:t") else (None, " ")
                                           for el in p.iter(qn("a:t"), qn("a:br"))])


def whole_words(paras, width_px, name=""):
    """The paragraphs with every word whole in `width_px` (measured as the fit check measures it): a short paragraph
    (a label, a heading, fewer than 15 words) whose longest word is wider steps down 1 pt at a time, never under the
    minimum size of its role (MIN_TITLE_PT for a title, MIN_BODY_PT otherwise); a word is never broken (notes 48 and
    52 of the beta test: «Estrategia / s», the «r» cut). What still does not fit is refused, with its way out."""
    floor = chk.MIN_TITLE_PT if name.startswith("Título") else chk.MIN_BODY_PT
    out = []
    for par in paras:
        words = [w for r in par["runs"] for w in r[0].split()]
        widest = lambda pr: max((chk.text_width_pt(w, r[1], r[2], r[3]) / 0.75 for r in pr["runs"]
                                 for w in r[0].split()), default=0.0)
        size = max((r[1] for r in par["runs"]), default=0)
        while widest(par) > width_px + 0.01 and len(words) < 15 and size - 1 >= floor:
            k = (size - 1) / size
            par = dict(par, runs=[(r[0], r[1] * k) + tuple(r[2:]) for r in par["runs"]],
                       pitch=par["pitch"] * k if par["pitch"] else None)
            size -= 1
        if widest(par) > width_px + 0.01:
            word = max(words, key=lambda w: max(chk.text_width_pt(w, r[1], r[2], r[3]) for r in par["runs"]))
            # way-out: eword
            raise ValueError(f"{name or 'texto'}: «{word}» no entra entera en {width_px:.0f} px: ensanche la forma, "
                             "acorte la palabra o póngala en otra línea; una palabra nunca se corta")
        out.append(par)
    return out


def write_text(shape, paras, anchor="t", insets=(0, 0, 0, 0)):
    """The text of an engine text box. A paragraph marked `joined` is a line of one text split over several paragraphs
    (a title, a sibling label): its period stays, the text goes on in the next paragraph; it carries the mark
    text_forms.mark_joined, which the delivery gate reads too, and Sl.finalize removes the final period of every other
    paragraph (drop_final_period). A word too wide for the box steps its paragraph down first (whole_words)."""
    paras = whole_words(paras, shape.width / PX - insets[0] - insets[2], shape.name or "")
    tf = shape.text_frame
    tf.word_wrap = True
    tf.auto_size = MSO_AUTO_SIZE.NONE
    txb = tf._txBody
    bp = txb.find(qn("a:bodyPr"))
    for name, v in zip(("lIns", "tIns", "rIns", "bIns"), insets):
        bp.set(name, str(int(v * PX)))
    bp.set("anchor", {"t": "t", "m": "ctr", "b": "b"}[anchor])
    bp.set("wrap", "square")
    for p in txb.findall(qn("a:p")):
        txb.remove(p)
    for par in paras:
        p = etree.SubElement(txb, qn("a:p"))
        ppr = etree.SubElement(p, qn("a:pPr"), algn={"l": "l", "c": "ctr", "r": "r"}[par["align"]])
        ln = etree.SubElement(ppr, qn("a:lnSpc"))
        etree.SubElement(ln, qn("a:spcPts"), val=str(int(round(_pitch(par) * 100))))
        bf = etree.SubElement(ppr, qn("a:spcBef"))
        etree.SubElement(bf, qn("a:spcPts"), val=str(int(par["before"] * 100)))
        af = etree.SubElement(ppr, qn("a:spcAft"))
        etree.SubElement(af, qn("a:spcPts"), val=str(int(par["after"] * 100)))
        etree.SubElement(ppr, qn("a:buNone"))
        for run in par["runs"]:
            text, size, face, bold, color = run[:5]
            r = etree.SubElement(p, qn("a:r"))
            rpr = etree.SubElement(r, qn("a:rPr"), lang="es-CR", sz=str(int(round(size * 100))), b="1" if bold else "0", dirty="0")
            sf = etree.SubElement(rpr, qn("a:solidFill"))
            etree.SubElement(sf, qn("a:srgbClr"), val=color)
            if len(run) > 5:
                hl = etree.SubElement(rpr, qn("a:highlight"))
                etree.SubElement(hl, qn("a:srgbClr"), val=run[5])
            etree.SubElement(rpr, qn("a:latin"), typeface=face)
            etree.SubElement(rpr, qn("a:cs"), typeface=face)
            t = etree.SubElement(r, qn("a:t"))
            t.text = text
        if par.get("joined"):
            import text_forms
            text_forms.mark_joined(p)


def text(shapes, x, y, w, paras, h=None, anchor="m", name="Texto", pad=3):
    """Cuadro de texto editable; alto = texto medido + holgura. Devuelve (forma, alto)."""
    paras = whole_words(paras, w, name)
    if h is None:
        h = measure(paras, w) + pad
    tb = shapes.add_textbox(E(x), E(y), E(w), E(h))
    tb.name = name
    write_text(tb, paras, anchor)
    return tb, h


# ------------------------------------------------------------------ centring on the visible letters
def center_ink(tb, rounds=2):
    """Moves the visible letters of a text box onto the centre of the box, horizontally and vertically, through its
    insets: for a number in its circle or a label in its chip, give the text box the container's own position and
    size, and set the label at LABEL_PITCH. Measured on the real glyphs (use_design(fonts_dir=…) first), by the box
    check_label_centering measures (preview.label_bbox: the letters without their accents, down to the baseline)."""
    tf = tb.text_frame
    w, h = tb.width / PX, tb.height / PX
    for _ in range(rounds):
        ink = chk.preview.label_bbox(chk.preview.layout(tb._element.find(qn("p:txBody")), w, h))
        if ink is None:
            return tb
        dx, dy = w / 2 - (ink[0] + ink[2]) / 2, h / 2 - (ink[1] + ink[3]) / 2
        hor = (tf.margin_left - tf.margin_right) / PX + 2 * dx
        ver = (tf.margin_top - tf.margin_bottom) / PX + 2 * dy
        tf.margin_left, tf.margin_right = E(max(hor, 0)), E(max(-hor, 0))
        tf.margin_top, tf.margin_bottom = E(max(ver, 0)), E(max(-ver, 0))
    return tb


def numbered_disc(shapes, cx, cy, n, d, size, fill, color, face=None, line=None, name=None):
    """A number in a circle of diameter d centred on (cx, cy), the digit centred by its visible glyph.
    Returns (circle, number)."""
    name = name or f"Marcador {n}"
    disc = box(shapes, cx - d / 2, cy - d / 2, d, d, "ellipse", fill=fill, line=line, name=name)
    nb, _ = text(shapes, cx - d / 2, cy - d / 2, d, [P(R(str(n), size, face, False, color), "c", pitch=size * LABEL_PITCH)],
                 h=d, anchor="m", name=f"Número {n}")
    return disc, center_ink(nb)


def first_line_middle(tb):
    """The y (px) of the middle of the first line's capitals of a text box, from the baseline to the capital height,
    on the real glyphs: where a marker (bullet, number circle, icon) beside the text puts its centre."""
    lay = chk.preview.layout(tb._element.find(qn("p:txBody")), tb.width / PX, tb.height / PX)
    runs = [r for r in (lay["lines"][0]["runs"] if lay["lines"] else []) if r[0].strip()]
    if not runs:
        # way-out: emark
        raise ValueError(f"{tb.name}: sin texto para alinear el marcador")
    _, size, face, bold = runs[0][:4]
    cap = chk.preview.ink_bbox("H", face, bold, size / 0.75)[1]
    return tb.top / PX + lay["lines"][0]["baseline"] + cap / 2


def align_marker(marker, tb):
    """Moves a marker shape (or group) so its centre sits on the middle of the first line's capitals of tb."""
    marker.top = E(first_line_middle(tb) - marker.height / PX / 2)
    return marker


def align_badge(badge, tb):
    """Moves a badge with words (a label for the whole row, such as «Soda» beside its text) so its centre sits on the
    middle of the text beside it, from the top of its first line's capitals to its last baseline (note 19 of the beta
    test, creator: «Si lo apruebo como decis»). A bullet, number or icon goes with align_marker instead."""
    lay = chk.preview.layout(tb._element.find(qn("p:txBody")), tb.width / PX, tb.height / PX)
    band = chk.preview.label_bbox(lay)
    if band is None:
        # way-out: emark
        raise ValueError(f"{tb.name}: sin texto para alinear la insignia")
    badge.top = E(tb.top / PX + (band[1] + band[3]) / 2 - badge.height / PX / 2)
    return badge


def body(text_, size=None, color=None, bold=False, align="l", pitch=None, after=0):
    """A content paragraph, at the design's content size unless a role of another importance asks otherwise."""
    return P(R(text_, size or D.content_size, D.body_font, bold, color), align=align, pitch=pitch, after=after)


def even_texts(texts, w, color=None, align="c"):
    """Sibling labels (a timeline's events, a row of steps) at the content size in `w` px each, every one on as many
    lines as the longest (creator, 2026-12-02: «si la ultima va a ser a dos lineas, se ve raro que las otras sean a
    una, en ese caso, prefiero todas a 2 lineas, congruencia, homogenidad»), each split evenly, one paragraph per
    line; a label with fewer words than that keeps one word per line. Returns one list of paragraphs per text."""
    room = w      # t_w carries the fit check's safety margin: a line that fits here is one line, measured and drawn

    def width(words):
        return t_w(R(" ".join(words), D.content_size, D.body_font, False, color))

    def split(words, k):
        """The split of `words` into k lines with the narrowest widest line, or None when one does not fit."""
        best = None

        def rec(start, left, acc, widest):
            nonlocal best
            if left == 1:
                m = max(widest, width(words[start:]))
                if m <= room and (best is None or m < best[0]):
                    best = (m, acc + [" ".join(words[start:])])
                return
            for cut in range(start + 1, len(words) - left + 2):
                wd = width(words[start:cut])
                if wd > room:
                    break
                rec(cut, left - 1, acc + [" ".join(words[start:cut])], max(widest, wd))

        rec(0, k, [], 0)
        return best and best[1]

    def fewest(words):
        return next((k for k in range(1, len(words) + 1) if split(words, k)), len(words))

    words = [str(t).split() for t in texts]
    n = max(fewest(ws) for ws in words)
    out = []
    for ws in words:
        lines = [body(line, color=color, align=align) for line in (split(ws, min(n, len(ws))) or [" ".join(ws)])]
        for line in lines[:-1]:
            line["joined"] = True   # one label over several lines: its final period is only the last line's
        out.append(lines)
    return out


def group(shapes, name):
    g = shapes.add_group_shape()
    g.name = name
    return g


# ------------------------------------------------------------------ photos
def cool_correct(im, target=1.08, power=0.7):
    """Gentle white balance for a cool palette: warm (yellowish, vintage) photos move towards it. A design may set
    D.color_fix = cool_correct; the default leaves photos untouched."""
    import numpy as np
    a = np.asarray(im.resize((120, 120))).astype(float).reshape(-1, 3).mean(0)
    ratio = a[0] / max(a[2], 1.0)
    if ratio <= 1.12:
        return im
    k = (target / ratio) ** power
    gr, gb = min(1.0, max(0.78, k ** 0.5)), min(1.28, max(1.0, k ** -0.5))
    arr = np.asarray(im).astype(float)
    arr[..., 0] *= gr
    arr[..., 2] *= gb
    return Image.fromarray(arr.clip(0, 255).astype("uint8"))


_DESIGN_FIX = object()


def crop_cover(key, w_px, h_px, focus=(0.5, 0.5), scale=2.0, fix=_DESIGN_FIX):
    """The photo `key` cropped to cover a box of w_px by h_px (twice its size, never enlarged), centred on `focus`, as a
    JPEG. `fix` is the colour correction applied first: the design's D.color_fix unless another is given (None: none)."""
    fix = D.color_fix if fix is _DESIGN_FIX else fix
    im = Image.open(D.images / f"{key}.jpg").convert("RGB")
    if fix:
        im = fix(im)
    iw, ih = im.size
    tw, th = int(w_px * scale), int(h_px * scale)
    ar = w_px / h_px
    if iw / ih > ar:
        ch, cw = ih, int(round(ih * ar))
    else:
        cw, ch = iw, int(round(iw / ar))
    x0 = int(min(max(focus[0] * iw - cw / 2, 0), iw - cw))
    y0 = int(min(max(focus[1] * ih - ch / 2, 0), ih - ch))
    im = im.crop((x0, y0, x0 + cw, y0 + ch))
    if cw > tw:
        im = im.resize((tw, th), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=86, optimize=True)
    buf.seek(0)
    return buf


CONTENT_MARK = "Imagen de contenido"   # the picture's title attribute: it teaches the subject (exam_docx reads it)


_placing = None   # (photo key, where its frame is drawn, True when the photo's file exists) while photo() draws a frame
_PLACEHOLDER = None


def _placeholder():
    """A one-pixel picture that stands in for the default image while a frame is drawn for a photo that exists (the
    default image is never drawn for it)."""
    global _PLACEHOLDER
    if _PLACEHOLDER is None:
        buf = io.BytesIO()
        Image.new("RGB", (1, 1), (255, 255, 255)).save(buf, "PNG")
        _PLACEHOLDER = buf.getvalue()
    return io.BytesIO(_PLACEHOLDER)


def displayed_size(el):
    """The size (design px) a picture shows at on its slide: its own extent times the scale of every group around it
    (a group's extent over its child extent). Rotation and flips are ignored: the crop is for the unrotated box. None
    when it cannot be told (no extent, or a group whose child extent is 0)."""
    ext = el.find(f"{qn('p:spPr')}/{qn('a:xfrm')}/{qn('a:ext')}")
    if ext is None:
        return None
    w, h = int(ext.get("cx")) / PX, int(ext.get("cy")) / PX
    parent = el.getparent()
    while parent is not None and parent.tag == qn("p:grpSp"):
        xfrm = parent.find(f"{qn('p:grpSpPr')}/{qn('a:xfrm')}")
        gext = None if xfrm is None else xfrm.find(qn("a:ext"))
        chext = None if xfrm is None else xfrm.find(qn("a:chExt"))
        if gext is None or chext is None or not int(chext.get("cx")) or not int(chext.get("cy")):
            return None
        w *= int(gext.get("cx")) / int(chext.get("cx"))
        h *= int(gext.get("cy")) / int(chext.get("cy"))
        parent = parent.getparent()
    return w, h


def dress_photo(pic, key, descr, rid, content=False):
    """The one definition of «a photo in its frame»: the frame's picture `pic` (a p:pic) shows the image `rid` of its
    slide, as the photo `key`. Its name becomes «Imagen: <key>», its alternative text `descr`, and the content mark goes
    on it only when `content` is true and the frame has no title (a title already there is never touched). The image is
    stretched to the frame (the crop already has its proportions): no srcRect, and no extension layer of the blip that
    names another image (a vector twin, a background-removal layer) so none shows over the photo; the blip keeps its own
    colour effects. The place, size, outline, line and effects, id, animation target and hyperlink are kept. A group
    named after the waiting frame that encloses it becomes «Foto: <key>» once none of its pictures is still waiting."""
    cnv = pic.find(f"{qn('p:nvPicPr')}/{qn('p:cNvPr')}")
    cnv.set("name", f"Imagen: {key}")
    cnv.set("descr", descr)
    if content and not cnv.get("title"):
        cnv.set("title", CONTENT_MARK)
    fill = pic.find(qn("p:blipFill"))
    blip = fill.find(qn("a:blip"))
    blip.set(qn("r:embed"), rid)
    for lst in blip.findall(qn("a:extLst")):
        for ext in lst.findall(qn("a:ext")):
            if any(qn("r:embed") in el.attrib or qn("r:link") in el.attrib for el in ext.iter()):
                lst.remove(ext)
        if not len(lst):
            blip.remove(lst)
    for el in fill.findall(qn("a:srcRect")) + fill.findall(qn("a:tile")) + fill.findall(qn("a:stretch")):
        fill.remove(el)
    stretch = etree.SubElement(fill, qn("a:stretch"))
    etree.SubElement(stretch, qn("a:fillRect"))
    waiting = f"{PENDING}{key}"
    parent = pic.getparent()
    while parent is not None and parent.tag == qn("p:grpSp"):
        gcnv = parent.find(f"{qn('p:nvGrpSpPr')}/{qn('p:cNvPr')}")
        if gcnv.get("name") == waiting and not any(
                p.find(f"{qn('p:nvPicPr')}/{qn('p:cNvPr')}").get("name") == waiting for p in parent.iter(qn("p:pic"))):
            gcnv.set("name", f"Foto: {key}")
        parent = parent.getparent()


def _rel_named(slide_el, rid):
    """True when any attribute of the slide's XML names the relationship `rid`."""
    return any(rid in el.attrib.values() for el in slide_el.iter())


# ------------------------------------------------------------------ pictures a rebuilt slide keeps (group 9 part 4, Unit 3)
TEACHER_PICTURE = "Imagen del docente: "   # a picture of hers kept in a rebuilt slide (deck_job._named reads the same name)
CARRY = {}   # (slide key or None, photo key) -> [Carried or None] in the order of the frames of that key on the slide (a
#              Carried alone counts as a list of one): what the delivered deck showed there; deck_job sets it around a fix
LOOSE = {}   # slide key or None -> [Carried]: pictures of a delivered slide no name tells, matched by their rectangle
SAME_SHAPE = 0.005      # a copy whose proportions are this close to its frame's is not cropped again
CONTAIN_BEYOND = 0.03   # a picture that cannot be cropped (no pixels to read) is shown whole inside a frame this different
_GEOMETRY = (qn("a:prstGeom"), qn("a:custGeom"), qn("a:ln"), qn("a:effectLst"), qn("a:effectDag"))


class Carried:
    """A picture of a delivered slide that the rebuilt slide keeps, read in memory from the delivered deck (nothing is
    written): `kind` «plugin» (the copy of the plugin's photo; used only when the photo's own file is not on this
    computer) or «teacher» (hers: copied byte for byte); `fill` the picture's p:blipFill (crop, colour effects, vector
    twin) and `parts` {rId: (bytes, content type, extension, relationship type)} the images it relates to; `geometry` her outline, line
    and effects (a p:pic only); `attrs` her alternative text and title; `size` the size she saw it at (design px) and
    `rect` its place on the slide."""

    at = None                  # (number, visible title) of its slide in the delivered deck (set by deck_job._carry)
    used = False               # a rebuilt frame took it (photo() sets it), so deck_job reports the pictures nobody took
    photo_keys = frozenset()   # an unnamed copy of the plugin's photo: the photo keys placed.json records its bytes for

    def __init__(self, kind, fill, parts, geometry, attrs, size, rect):
        self.kind, self.fill, self.parts, self.geometry, self.attrs, self.size, self.rect = (
            kind, fill, parts, geometry, attrs, size, rect)

    @property
    def main(self):
        """The rId of the picture's own image, None for a linked picture (it lives in another file)."""
        return self.fill.find(qn("a:blip")).get(qn("r:embed"))

    @property
    def crop(self):
        src = self.fill.find(qn("a:srcRect"))
        return tuple(int(src.get(k, 0)) / 100000 if src is not None else 0.0 for k in "ltrb")


def abs_rect(el):
    """(x, y, w, h) in design px of a picture or shape on its slide, groups opened; None when it cannot be told."""
    xfrm = el.find(f"{qn('p:spPr')}/{qn('a:xfrm')}")
    if xfrm is None or xfrm.find(qn("a:off")) is None or xfrm.find(qn("a:ext")) is None:
        return None
    x, y = int(xfrm.find(qn("a:off")).get("x")), int(xfrm.find(qn("a:off")).get("y"))
    w, h = int(xfrm.find(qn("a:ext")).get("cx")), int(xfrm.find(qn("a:ext")).get("cy"))
    parent = el.getparent()
    while parent is not None and parent.tag == qn("p:grpSp"):
        gx = parent.find(f"{qn('p:grpSpPr')}/{qn('a:xfrm')}")
        got = None if gx is None else [gx.find(qn(t)) for t in ("a:off", "a:ext", "a:chOff", "a:chExt")]
        if got is None or None in got or not int(got[3].get("cx")) or not int(got[3].get("cy")):
            return None
        sx, sy = int(got[1].get("cx")) / int(got[3].get("cx")), int(got[1].get("cy")) / int(got[3].get("cy"))
        x = int(got[0].get("x")) + (x - int(got[2].get("x"))) * sx
        y = int(got[0].get("y")) + (y - int(got[2].get("y"))) * sy
        w, h = w * sx, h * sy
        parent = parent.getparent()
    return x / PX, y / PX, w / PX, h / PX


def carried_from(slide_part, el, kind):
    """The Carried of the picture `el` (a p:pic, or a p:sp filled with a picture) of a slide of the delivered deck, or None
    when it holds no picture. A linked picture is carried with its link (an external relationship, kept as it is).
    Hyperlinks, the animation and the picture's place are not carried: the rebuilt slide has its own."""
    fill = el.find(qn("p:blipFill"))
    if fill is None:
        fill = el.find(f"{qn('p:spPr')}/{qn('a:blipFill')}")
    blip = None if fill is None else fill.find(qn("a:blip"))
    if blip is None or not (blip.get(qn("r:embed")) or blip.get(qn("r:link"))):
        return None
    parts = {}
    for sub in fill.iter():
        for attr in (qn("r:embed"), qn("r:link")):
            rid = sub.get(attr)
            rel = slide_part.rels.get(rid) if rid else None
            if rid and rel is None:
                return None
            if rid and rel.is_external:       # a linked picture: its link travels as it is, (reltype, address)
                parts[rid] = (rel.reltype, rel.target_ref)
            elif rid:
                target = rel.target_part
                parts[rid] = (target.blob, target.content_type, str(target.partname).rsplit(".", 1)[-1].lower(), rel.reltype)
    fill = copy.deepcopy(fill)
    if fill.tag != qn("p:blipFill"):          # an old frame she filled as a shape: its fill, as a picture's
        moved = etree.Element(qn("p:blipFill"))
        moved.extend(list(fill))
        fill = moved
    sp = el.find(qn("p:spPr"))
    geometry = [copy.deepcopy(c) for c in sp if c.tag in _GEOMETRY] if el.tag == qn("p:pic") else []
    cnv = el.find(f"./*/{qn('p:cNvPr')}")
    attrs = {k: cnv.get(k) for k in ("descr", "title") if cnv.get(k) is not None}
    return Carried(kind, fill, parts, geometry, attrs, displayed_size(el), abs_rect(el))


def _image_size(blob):
    """(width, height) in pixels of an image the program can read, else None (a vector picture, bytes it cannot read)."""
    try:
        with Image.open(io.BytesIO(blob)) as im:
            return im.size
    except Exception:   # PIL raises a different error for each kind of unreadable bytes; all mean «size unknown»
        return None


def _cover(size, crop, frame):
    """((l, t, r, b), (visible w, visible h) in px): the crop, as fractions of the whole image, that makes the part of an
    image of `size` px left visible by `crop` cover a frame of `frame` proportions, trimming the longer side from both
    ends; the crop is unchanged when the proportions already agree."""
    pw, ph = size
    l, t, r, b = crop
    vw, vh = pw * (1 - l - r), ph * (1 - t - b)
    want = frame[0] / frame[1]
    if abs(vw / vh / want - 1) > SAME_SHAPE:
        if vw / vh > want:
            cut = (vw - vh * want) / pw
            l, r, vw = l + cut / 2, r + cut / 2, vh * want
        else:
            cut = (vh - vw / want) / ph
            t, b, vh = t + cut / 2, b + cut / 2, vw / want
    return (l, t, r, b), (vw, vh)


def _set_crop(fill, crop):
    """The picture's srcRect from (l, t, r, b), fractions of the image; a negative one (PowerPoint's «Recortar ›
    Ajustar», a picture fitted whole inside its frame) is a margin and is kept, so the picture is never stretched."""
    for old in fill.findall(qn("a:srcRect")):
        fill.remove(old)
    if any(abs(v) > 1e-6 for v in crop):
        src = etree.Element(qn("a:srcRect"))
        for name, v in zip("ltrb", crop):
            if abs(v) > 1e-6:
                src.set(name, str(int(round(v * 100000))))
        fill.find(qn("a:blip")).addnext(src)


def _image_rel(sl, blob, content_type, ext, reltype=RT.IMAGE):
    """The relationship of `sl`'s slide to a part holding exactly these bytes with this content type (made once per deck):
    an image part of its own, never converted and never passed through add_picture, so a format python-pptx does not
    embed (EMF, WMF, a vector twin, the HD Photo layer of an artistic effect) is kept as she had it, related with the
    relationship type it had in her deck (`reltype`)."""
    pkg = sl.s.part.package
    made = sl.deck.carried_parts
    key = (hashlib.sha256(blob).hexdigest(), content_type)
    if key not in made:
        made[key] = ImagePart(pkg.next_image_partname(ext), content_type, pkg, blob)
    return sl.s.part.relate_to(made[key], reltype)


def _recut(carried, size):
    """The copy of the plugin's photo that the delivered slide showed, fitted to a frame of `size` design px: its own bytes
    (never corrected or compressed again) cropped with srcRect to the frame's proportions. (bytes, crop), or None when
    the copy cannot cover the frame at the gate's own minimum (pptx_checks.MIN_PX_PER_DESIGN_PX) or cannot be read."""
    blob = carried.parts[carried.main][0] if carried.main else None
    px = None if blob is None else _image_size(blob)
    if px is None:
        return None
    crop, (vw, vh) = _cover(px, carried.crop, size)
    if vw / size[0] < chk.MIN_PX_PER_DESIGN_PX or vh / size[1] < chk.MIN_PX_PER_DESIGN_PX:
        return None
    return blob, crop


def _carry_hers(sl, pic, key, carried, frame):
    """The frame's picture `pic` shows her picture instead of the default image: her image part, byte for byte with its
    own content type, her crop, colour effects and vector twin, her outline, line and effects, her alternative text and
    title; the frame keeps its place, size and animation. Named «Imagen del docente: <key>» so nothing credits or searches
    it. Her picture is never stretched: it is cropped to the frame's proportions, or, when it has no pixels the program can
    read (a vector picture), shown whole inside the frame."""
    cnv = pic.find(f"{qn('p:nvPicPr')}/{qn('p:cNvPr')}")
    cnv.set("name", f"{TEACHER_PICTURE}{key}")
    for attr in ("descr", "title"):
        if attr in carried.attrs:
            cnv.set(attr, carried.attrs[attr])
        else:
            cnv.attrib.pop(attr, None)
    old = pic.find(qn("p:blipFill"))
    was = {el.get(a) for el in old.iter() for a in (qn("r:embed"), qn("r:link")) if el.get(a)}
    fill = copy.deepcopy(carried.fill)
    for el in fill.iter():
        for attr in (qn("r:embed"), qn("r:link")):
            if el.get(attr):
                entry = carried.parts[el.get(attr)]
                el.set(attr, sl.s.part.relate_to(entry[1], entry[0], is_external=True) if len(entry) == 2
                       else _image_rel(sl, *entry))
    pic.replace(old, fill)
    if carried.geometry:
        sp = pic.find(qn("p:spPr"))
        for el in [c for c in sp if c.tag in _GEOMETRY]:
            sp.remove(el)
        at = sp.find(qn("a:xfrm"))
        for el in reversed(carried.geometry):
            at.addnext(copy.deepcopy(el))
    px = _image_size(carried.parts[carried.main][0]) if carried.main else None
    if px is not None:
        _set_crop(fill, _cover(px, carried.crop, frame)[0])
    elif carried.size and abs(carried.size[0] / carried.size[1] / (frame[0] / frame[1]) - 1) > CONTAIN_BEYOND:
        xfrm = pic.find(f"{qn('p:spPr')}/{qn('a:xfrm')}")
        off, ext = xfrm.find(qn("a:off")), xfrm.find(qn("a:ext"))
        w, h = int(ext.get("cx")), int(ext.get("cy"))
        ratio = carried.size[0] / carried.size[1]
        nw, nh = (h * ratio, h) if w / h > ratio else (w, w / ratio)
        off.set("x", str(int(int(off.get("x")) + (w - nw) / 2)))
        off.set("y", str(int(int(off.get("y")) + (h - nh) / 2)))
        ext.set("cx", str(int(nw)))
        ext.set("cy", str(int(nh)))
    for rid in was:
        if not _rel_named(sl.s._element, rid):
            sl.s.part.drop_rel(rid)
    group = pic.getparent()
    while group is not None and group.tag == qn("p:grpSp"):     # a design's group is no bank photo to credit
        gcnv = group.find(f"{qn('p:nvGrpSpPr')}/{qn('p:cNvPr')}")
        if gcnv.get("name") == f"{PENDING}{key}":
            gcnv.set("name", f"{TEACHER_PICTURE}{key}")
        group = group.getparent()


def _loose(slide_key, rect, key=None):
    """The Carried of an unnamed picture of the delivered slide whose rectangle is `rect` (within 2 px), taken out of
    the list so it is kept once; None when there is none. A copy of the plugin's photo (kind «plugin») fits only a frame
    of the photo it was placed for."""
    for lists in (LOOSE.get(slide_key, []), LOOSE.get(None, [])):
        for item in lists:
            if item.kind == "plugin" and key not in item.photo_keys:
                continue
            if item.rect and rect and all(abs(a - b) <= 2 for a, b in zip(item.rect, rect)):
                lists.remove(item)
                return item
    return None


def photo(sl, parent, key, x, y, w, h, r=20, pad=7, focus=(0.5, 0.5), alt="", name=None, shadow="card", bezel=True,
          content=False):
    """A photo goes alone in its frame's shape, at the box (x, y, w, h): the frame is built first (the design's
    D.pending_frame, or the neutral pending_frame in a rounded outline of `r` px, a square one for r=0, a photo that
    reaches the slide's edge) and the photo fills it, so a photo and the frame that waits for it have the same shape and
    place (creator, 2026-12-17: «sin borde ni sombra»). The photo never carries a border or a shadow, whatever the
    design's frame drew on its picture or group; a design may decorate around it (a block of colour, a strip, shapes that
    peek). Without the image file the frame stays with the default image, waiting for «Cambiar imagen».
    `name` puts the frame in a group of that name. `pad`, `shadow` and `bezel` are accepted and do nothing (builders
    already written still run). content=True marks a picture that teaches the subject (its parts can be identified in an
    exam: a motherboard, the organs of the body); a decorative picture never carries the mark (creator, 2026-11-24). The
    mark is the picture's title attribute (CONTENT_MARK); PowerPoint removes it, with the alternative text, when the
    teacher uses «Cambiar imagen». Each photo's shot is recorded in `deck.shots` (see deck_job.record_placed).
    A slide of a delivered deck that is rebuilt keeps every picture it showed (CARRY, set by deck_job.run from the
    delivered deck): a picture of hers (a frame she filled, a photo she swapped) is carried byte for byte into the frame,
    named «Imagen del docente: <key>», and the photo's own file is not used; the plugin's photo comes from its file when
    the file is on this computer, else the delivered copy is used as it is (cropped to the frame, never corrected twice),
    and when that copy cannot cover the frame the frame waits (`deck.unplaced`)."""
    global _placing
    key_slide = sl.spec["key"]
    sl.deck.shots[(key_slide, key)] = dict(focus=list(focus), inverted=sl.spec.get("fondo") == "invertido",
                                           alt=alt or D.alt.get(key, key), content=bool(content))
    seen = sl.deck.seen_photos
    seen[(key_slide, key)] = nth = seen.get((key_slide, key), 0) + 1
    carried = None       # the frames of one key on a slide take, in their order, what the frames showed
    for slot in ((key_slide, key), (None, key)):
        items = CARRY.get(slot)
        items = items if isinstance(items, list) else [items]
        if nth <= len(items) and items[nth - 1] is not None:
            carried = items[nth - 1]
            break
    exists = (D.images / f"{key}.jpg").exists() and not (carried and carried.kind == "teacher")
    holder = group(parent, name) if name else None
    target = holder.shapes if holder is not None else parent
    before = len(sl.deck.images)
    _placing = (key, target, exists or carried is not None)
    try:
        if D.pending_frame:
            import inspect
            params = inspect.signature(D.pending_frame).parameters
            extra = {"r": r} if "r" in params or any(p.kind == p.VAR_KEYWORD for p in params.values()) else {}
            g = D.pending_frame(sl, target, key, x, y, w, h, D.pending.get(key, key), **extra)
        else:
            g = pending_frame(sl, target, key, x, y, w, h, D.pending.get(key, key), shapes=target, r=r)
    finally:
        _placing = None
    g.name = f"{PENDING}{key}"          # the images stage finds the frames still waiting by this name
    waiting = f"{PENDING}{key}"
    pics = [el for el in g._element.iter(qn("p:pic"))
            if el.find(f"{qn('p:nvPicPr')}/{qn('p:cNvPr')}").get("name") == waiting]
    for el in pics + ([g._element.find(qn("p:grpSpPr"))] if g._element.tag == qn("p:grpSp") else []):
        sp = el if el.tag == qn("p:grpSpPr") else el.find(qn("p:spPr"))
        for tag in ("a:ln", "a:effectLst", "a:effectDag"):     # never a border or a shadow on the photo
            for old in sp.findall(qn(tag)):
                sp.remove(old)
    if holder is not None and g._element.getparent() is not holder._element:
        holder._element.append(g._element)       # the design drew its frame at slide level: the named group holds it
        holder._element.recalculate_extents()
    if carried is None and pics and LOOSE:      # a picture with no name of the delivered slide, in the frame's own place
        carried = _loose(key_slide, abs_rect(pics[0]), key)
    part = sl.s.part
    if carried is not None and carried.kind == "teacher":
        carried.used = bool(pics)
        for el in pics:
            _carry_hers(sl, el, key, carried, displayed_size(el) or (w, h))
        sl.deck.images[before:] = [e for e in sl.deck.images[before:] if e != (sl.n, key, "pendiente")]
        return holder if holder is not None else g
    cuts = None            # the picture of each frame's picture: (bytes, crop), from the file or from the delivered copy
    if exists:
        cuts = [(crop_cover(key, *(displayed_size(el) or (w, h)), focus).getvalue(), None) for el in pics]
    elif carried is not None and pics:
        cuts = [_recut(carried, displayed_size(el) or (w, h)) for el in pics]
        if None in cuts:
            sl.deck.unplaced.append((key_slide, key))
            cuts = None
    if cuts is None:
        if content:   # PowerPoint removes the mark with the alternative text when the teacher changes the image
            for el in pics:
                el.find(f"{qn('p:nvPicPr')}/{qn('p:cNvPr')}").set("title", CONTENT_MARK)
        if len(sl.deck.images) == before:
            sl.deck.images.append((sl.n, key, "pendiente"))
        sl.deck.frames[key] = (w, h)
        return holder if holder is not None else g
    placeholders = set()
    for el, (blob, crop) in zip(pics, cuts):
        _, rid = part.get_or_add_image_part(io.BytesIO(blob))
        placeholders.add(el.find(f"{qn('p:blipFill')}/{qn('a:blip')}").get(qn("r:embed")))
        dress_photo(el, key, alt or D.alt.get(key, key), rid, content)
        if crop is not None:
            _set_crop(el.find(qn("p:blipFill")), crop)
    for rid in placeholders:
        if not _rel_named(sl.s._element, rid):
            part.drop_rel(rid)
    sl.deck.images[before:] = [e for e in sl.deck.images[before:] if e != (sl.n, key, "pendiente")]
    sl.deck.images.append((sl.n, key, "foto"))
    return holder if holder is not None else g


PENDING = "Marco de imagen pendiente: "


LOGOS = Path(__file__).resolve().parent.parent / "assets" / "logos"
FILLER_TEXT = ("Dé clic derecho sobre esta imagen", "y elija «Cambiar imagen › Desde un archivo»")


def _base_color(spec):
    """The main colour of a background spec (a colour, a gradient or a rendered background): its first hex colour."""
    if isinstance(spec, str):
        return spec if re.fullmatch(r"[0-9A-Fa-f]{6}", spec) else None
    for part in spec or ():
        if isinstance(part, (list, tuple, str)):
            hit = _base_color(part)
            if hit:
                return hit
    return None


def is_dark(spec):
    hex_ = _base_color(spec) or "FFFFFF"
    r, g, b = (int(hex_[i:i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b < 128


def filler_image(w, h, dark_slide):
    """The default image of a frame whose photo is missing (creator, 2026-11-04): «Papel» (light, dark apple) on a dark
    slide and «Tinta» (dark, light apple) on a light one, so it stands out; profe-nakama's apple and name and the hint to
    change it. Drawn at the frame's own proportions, twice its size, the content centred."""
    from PIL import Image, ImageDraw, ImageFont
    W, H = int(w * 2), int(h * 2)
    ground, ink, soft, mark = (("#fbfbf9", "#141414", "#4f4f4c", "profe-nakama-mark-dark.png") if dark_slide else
                               ("#141414", "#fbfbf9", "#cfcfcb", "profe-nakama-mark-light.png"))
    im = Image.new("RGB", (W, H), ground)
    d = ImageDraw.Draw(im)
    unit = min(W, H * 1.2)
    side = int(unit * 0.22)
    logo = Image.open(LOGOS / mark).convert("RGBA").resize((side, side))

    def font(size, bold):
        for name in (("Arial Bold.ttf", "arialbd.ttf") if bold else ("Arial.ttf", "arial.ttf")):
            for folder in ("/System/Library/Fonts/Supplemental", "/Library/Fonts", "C:/Windows/Fonts"):
                try:
                    return ImageFont.truetype(str(Path(folder) / name), size)
                except OSError:
                    continue
        return ImageFont.load_default()
    # The hint at a size that reads well (creator, 2026-11-04: «el texto de las instrucciones si es muy pequeño»), in
    # as many lines as the frame's width needs.
    name_f, hint_f = font(int(unit * 0.065), True), font(int(unit * 0.05), False)
    # The menu's names stay whole on one line: «Cambiar imagen ›» and «Desde un archivo».
    words = FILLER_TEXT[0].split() + "y elija".split() + ["«Cambiar\u00a0imagen\u00a0›", "Desde\u00a0un\u00a0archivo»"]
    lines = [""]
    for word in words:
        trial = f"{lines[-1]} {word}".strip()
        if lines[-1] and d.textlength(trial, font=hint_f) > W * 0.8:
            lines.append(word)
        else:
            lines[-1] = trial
    gap = int(unit * 0.035)
    pitch = int(hint_f.size * 1.35)
    block = side + gap + name_f.size + gap + pitch * len(lines)
    y = (H - block) // 2
    im.paste(logo, ((W - side) // 2, y), logo)
    y += side + gap
    d.text(((W - d.textlength("profe-nakama", font=name_f)) / 2, y), "profe-nakama", font=name_f, fill=ink)
    y += name_f.size + gap
    for line in lines:
        d.text(((W - d.textlength(line, font=hint_f)) / 2, y), line, font=hint_f, fill=soft)
        y += pitch
    buf = io.BytesIO()
    im.save(buf, "PNG")
    buf.seek(0)
    return buf


def picture_slot(sl, key, x, y, w, h, desc, geom="roundRect", adj=None, line=None, shapes=None):
    """A picture where an image is missing: the default image (filler_image), in the design's outline, with its own
    animation step like any element (creator, 2026-11-03/04: «que al cargar la imagen tenga la forma de la figura
    donde debe ir incrustada y con las animaciones y orden establecido»). The teacher changes it with «Cambiar imagen ›
    Desde un archivo»: PowerPoint keeps its place, size, outline and animation. `geom` is a preset outline
    («roundRect», «round2SameRect» for an arch, «snip1Rect» for a diagonal cut, «round1Rect» for one round corner…) with
    its `adj` values; `desc` goes in its alternative text. `shapes` is where to draw it (a group's shapes; by default
    where photo() is drawing the frame, else the slide). `line` is accepted and ignored: the picture never carries a
    border or a shadow (creator, 2026-12-17); a design decorates around it with other shapes."""
    if shapes is None:
        shapes = _placing[1] if _placing and _placing[0] == key else sl.s.shapes
    image = _placeholder() if _placing and _placing[0] == key and _placing[2] else filler_image(w, h, is_dark(D.background))
    pic = shapes.add_picture(image, E(x), E(y), E(w), E(h))
    pic.name = f"{PENDING}{key}"
    pic._element.nvPicPr.cNvPr.set("descr", desc)
    prst = pic._element.spPr.find(qn("a:prstGeom"))
    prst.set("prst", geom)
    av = prst.find(qn("a:avLst"))
    if av is None:
        av = etree.SubElement(prst, qn("a:avLst"))
    for n, v in (adj or {}).items():
        etree.SubElement(av, qn("a:gd"), name=n, fmla=f"val {v}")
    sl.deck.images.append((sl.n, key, "pendiente"))
    return pic


def pending_frame(sl, parent, key, x, y, w, h, desc, shapes=None, r=20):
    """Neutral pending frame: the default image in a rounded outline (picture_slot) whose corner is `r` px on any
    frame (a fixed radius, not PowerPoint's default that grows with the frame); r=0 gives square corners. A design may
    draw its own by setting D.pending_frame with the signature fn(sl, parent, key, x, y, w, h, desc[, r]): `r` (the
    corner radius in px, 0 for square) is passed only when the signature has it, so older designs keep working; it builds the
    clickable part with picture_slot (any PowerPoint preset outline) and may add decoration around it. `shapes` and `r`
    are the ones photo() passes."""
    if r == 0:
        return picture_slot(sl, key, x, y, w, h, desc, geom="rect", shapes=shapes)
    return picture_slot(sl, key, x, y, w, h, desc, adj={"adj": int(min(50000, r / min(w, h) * 100000))}, shapes=shapes)


# ------------------------------------------------------------------ slide scaffolding
class Deck:
    def __init__(self):
        self.prs = Presentation()
        self.prs.slide_width = Emu(12192000)
        self.prs.slide_height = Emu(6858000)
        sz = self.prs._element.find(qn("p:sldSz"))
        if "type" in sz.attrib:
            del sz.attrib["type"]
        k = 12192000 / 9144000.0
        for part in [self.prs.slide_master] + list(self.prs.slide_layouts):
            for sh in part.shapes:
                try:
                    sh.left, sh.width = int(sh.left * k), int(sh.width * k)
                except Exception:
                    pass
        cSld = self.prs.slide_master._element.find(qn("p:cSld"))
        for bg in cSld.findall(qn("p:bg")):
            cSld.remove(bg)
        cSld.insert(0, background_xml(self.prs.slide_master.part, D.background))
        self.images = []      # (n diapositiva, clave, 'foto'|'pendiente')
        self.shots = {}       # (clave de la diapositiva, clave de la foto) -> la toma: foco, fondo invertido, alt, contenido
        self.frames = {}      # clave pendiente -> (ancho, alto) del marco en px de diseño
        self.unplaced = []    # (clave de la diapositiva, clave de la foto): la copia de la entrega no cubre el marco nuevo
        self.seen_photos = {}     # (clave de la diapositiva, clave de la foto) -> cuántas veces se llamó a photo()
        self.carried_parts = {}   # (sha256, content type) -> the image part a carried picture already made in this deck
        self.records = []

    def new_slide(self):
        """A blank slide on the current background (D.background: the base one, or the inverted one while an
        inverted slide is being built)."""
        s = self.prs.slides.add_slide(self.prs.slide_layouts[6])
        s._element.find(qn("p:cSld")).insert(0, background_xml(s.part, D.background))
        return s


def balanced_lines(text_, size, face, bold, w, align_color=None):
    """Parte el texto en el mismo número de líneas que el ajuste natural, equilibrando los anchos (sin huérfanas)."""
    words = text_.split(" ")
    n = lines_of([P(R(text_, size, face, bold, align_color), pitch=size * 1.2)], w)
    if n == 1:
        return [text_]
    best, best_w = None, 1e9

    def width(a, b):
        return t_w(R(" ".join(words[a:b]), size, face, bold, align_color))

    def rec(start, left, acc, cur_max):
        nonlocal best, best_w
        if left == 1:
            m = max(cur_max, width(start, len(words)))
            if m < best_w and m <= w * 0.97:
                best, best_w = acc + [" ".join(words[start:])], m
            return
        for k in range(start + 1, len(words) - left + 2):
            wd = width(start, k)
            if wd > w * 0.97:
                break
            rec(k, left - 1, acc + [" ".join(words[start:k])], max(cur_max, wd))

    rec(0, n, [], 0)
    return best or [text_]


STEP_KINDS = ("auto", "clic", "tras")


def plan_of(spec, steps):
    """The build plan of a slide (storyboard «pasos», creator 2026-12-05, grupo4 4b): one word per listed step, in reading
    order. «auto»: the first element, entering with the title and the intro on slide entry; «clic»: a new idea, on its
    own click; «tras»: what depends on the step before (its arrow, its explanation, the next chip, the closing message),
    entering by itself right after it. Cover, section and closing slides enter whole by themselves («todo»). A slide
    redone from a storyboard written before plans existed gets its plan written first (way out esteps); slides that are
    only kept are copied as they are and never need one (creator, 2026-12-06, L44-L46)."""
    key = spec.get("key")
    if spec.get("tipo") in ("portada", "seccion", "despedida"):
        return "todo"
    plan = spec.get("pasos")
    if plan is None:
        # way-out: esteps
        raise ValueError(f"{key}: falta «pasos» (el plan de animación: «auto», «clic» o «tras» por cada paso)")
    bad = [w for w in plan if w not in STEP_KINDS]
    if bad:
        # way-out: esteps
        raise ValueError(f"{key}: «{bad[0]}» no es un paso: cada paso es «auto», «clic» o «tras»")
    if len(plan) != len(steps):
        # way-out: esteps
        raise ValueError(f"{key}: {len(steps)} pasos construidos, el plan tiene {len(plan)}")
    if plan and plan[0] != "auto":
        # way-out: esteps
        raise ValueError(f"{key}: el primer paso entra solo («auto»), con el título y la introducción")
    if "auto" in plan[1:]:
        # way-out: esteps
        raise ValueError(f"{key}: solo el primer paso es «auto»: al entrar se ven el título, la introducción y el primer "
                         "elemento; lo que depende de él va «tras» y cada idea nueva, «clic»")
    return list(plan)


RESOURCES = "recursos: "   # prefix of a slide's internal name that lists its resources (pptx_checks reads it)


class Sl:
    """Una diapositiva: formas, título, grupos de clic."""

    _saved = None    # the design tokens an inverted slide replaced, until its finalize (or the next slide)
    # True while a slide made by an earlier version is rebuilt from its old storyboard (pptx_merge.add): the fields newer
    # rules added («recursos», «ra») may be missing and are given as good (creator, nota 107.6).
    earlier = False

    def __init__(self, deck, spec, n):
        self.deck, self.spec, self.n = deck, spec, n
        Sl._restore()
        inverted = spec.get("fondo") == "invertido"
        if inverted:
            if not D.inverted:
                # way-out: einv
                raise ValueError(f"{spec['key']}: fondo invertido sin «inverted» en el diseño")
            Sl._saved = {k: getattr(D, k) for k in D.inverted}
            for k, v in D.inverted.items():
                setattr(D, k, v)
        # the background of this kind of slide, when the design moves it (the slides of a kind take a list in turns)
        own = not inverted or "backgrounds" in D.inverted     # an inverted slide never takes the base's variants
        variant = (D.backgrounds or {}).get(spec.get("tipo")) if own else None
        if variant is not None:
            if isinstance(variant, list):
                turns = deck.__dict__.setdefault("turns", {})
                key = (inverted, spec.get("tipo"))
                variant, turns[key] = variant[turns.get(key, 0) % len(variant)], turns.get(key, 0) + 1
            Sl._saved = Sl._saved or {}
            Sl._saved.setdefault("background", D.background)
            D.background = variant
        self.s = deck.new_slide()
        self.sh = self.s.shapes
        self.steps = []      # pasos listados, en orden de lectura
        self.final_steps = []
        self.title_shape = None

    def click(self, *objs, kind=None, after=False):
        """Registra un paso de construcción (en orden de lectura). Qué pasos son automáticos lo decide finalize().
        after=True: the step enters by itself right after the previous one (After Previous), never behind a click."""
        flat = []
        for o in objs:
            if isinstance(o, (list, tuple)):
                flat.extend(o)
            elif o is not None:
                flat.append(o)
        if flat:   # an icon that could not be drawn (None) leaves no empty step
            self.steps.append(dict(kind=kind, shapes=flat, after=after))

    def then(self, *objs, kind=None):
        """An explanatory step that appears automatically after the element it explains."""
        self.click(*objs, kind=kind, after=True)

    @staticmethod
    def _restore():
        if Sl._saved:
            for k, v in Sl._saved.items():
                setattr(D, k, v)
        Sl._saved = None

    @property
    def clicks(self):
        return self.steps

    @staticmethod
    def _has_text(el):
        return any((t.text or "").strip() for t in el.iter(qn("a:t")))

    # ------------------------------------------------------------------ construcciones
    PHOTO = ("Foto", "Marco de imagen pendiente", "Imagen: ", "Imagen del docente: ")

    def _is_decor(self, sh):
        """Forma suelta sin texto (vector, conector, resplandor): parte de un elemento, nunca un elemento por sí sola."""
        el = sh._element
        tag = el.tag.split("}")[1]
        if tag in ("grpSp", "pic", "graphicFrame"):
            return False
        return not self._has_text(el)

    def finalize(self, auto):
        """Reparte TODAS las formas de nivel superior en pasos y las ordena de una en una (ningún «con anterior»).
        auto: the plan of plan_of (a list of «auto», «clic», «tras», one per listed step), 'todo', or (older builders and
        tests) the number of listed steps that enter by themselves after the title."""
        plan = auto if isinstance(auto, list) else None
        if plan is not None:
            for st, word in zip(self.steps, plan):
                st["after"] = word == "tras"
            auto = len(plan) - len(list(itertools.dropwhile(lambda w: w == "auto", plan)))
        # every paragraph of the slide loses its final period here, line by line: the engine's text, text a builder
        # wrote or edited by hand, table cells and the slide's charts; a joined line (text_forms.joined) keeps its period
        parts = [self.s._element] + [sh.chart._chartSpace for sh in _all_shapes(self.s.shapes)
                                     if getattr(sh, "has_chart", False) and sh.has_chart]
        import text_forms
        for sh in _all_shapes(self.s.shapes):   # the chart's data sheet («Editar datos») keeps the same names
            if getattr(sh, "has_chart", False) and sh.has_chart:
                _clean_workbook(sh.chart)
        for part in parts[1:]:   # a chart's text values: categories, series names, trendline names
            for v in text_forms.chart_values(part):
                text_forms.remove_final_period([(v, v.text or "")])
        for part in parts:
            for p in part.iter(qn("a:p")):
                # a joined line goes on in the next paragraph; one left last in its box ends its text after all
                if not text_forms.joined(p) or p.getnext() is None or p.getnext().tag != qn("a:p"):
                    drop_final_period(p)
        chk.recenter_slide(self.s)
        top = list(self.s.shapes)
        pos = {sh.shape_id: i for i, sh in enumerate(top)}
        by_id = {sh.shape_id: sh for sh in top}
        title = self.title_shape
        step_of = {}
        for k, st in enumerate(self.steps):
            for sh in st["shapes"]:
                if sh.shape_id not in pos:
                    # way-out: eanim
                    raise ValueError(f"forma animada que no es de nivel superior: {sh.name} (anime el grupo que la "
                                     "contiene)")
                step_of[sh.shape_id] = k
        first_listed = min((pos[i] for i in step_of), default=10 ** 6)
        # a shape made before the first listed one is part of the opening too, even when a listed one was sent behind
        # it (a connector behind what it joins): creator, 2026-12-02, «anima primero el texto de la izquierda y luego
        # la caja». Shape ids grow in the order the slide was built.
        first_made = min(step_of, default=10 ** 9)
        INTRO = -1
        if title is not None:
            step_of[title.shape_id] = INTRO
        last_k = INTRO
        riders = []   # unlisted shapes with text that ride in a listed step
        for sh in top:
            if sh.shape_id in step_of:
                if step_of[sh.shape_id] >= 0:
                    last_k = step_of[sh.shape_id]
                continue
            p = pos[sh.shape_id]
            if p < first_listed or sh.shape_id < first_made or self._is_photo(sh):
                step_of[sh.shape_id] = INTRO
            else:
                step_of[sh.shape_id] = last_k
                if last_k >= 0 and self._has_text(sh._element):
                    riders.append(sh)
        # los pasos en orden: intro, luego los listados
        order = [INTRO] + list(range(len(self.steps)))
        members = {k: [sh for sh in top if step_of[sh.shape_id] == k] for k in order}
        # formas sueltas contiguas del mismo paso -> un único grupo (un elemento)
        for k in order:
            mem = members[k]
            runs, cur = [], []
            for sh in mem:
                if self._is_decor(sh) and (not cur or pos[sh.shape_id] == pos[cur[-1].shape_id] + 1):
                    cur.append(sh)
                else:
                    if cur:
                        runs.append(cur)
                    cur = [sh] if self._is_decor(sh) else []
            if cur:
                runs.append(cur)
            for run in runs:
                if len(run) < 2:
                    continue
                first_idx = list(self.s.shapes._spTree).index(run[0]._element)
                grp = self.s.shapes.add_group_shape(shapes=run)
                grp.name = "Elemento gráfico"
                tree = self.s.shapes._spTree
                tree.remove(grp._element)
                tree.insert(first_idx, grp._element)
                mem = [grp if x is run[0] else x for x in mem if x not in run[1:]]
            members[k] = mem
        # orden de lectura dentro de cada paso: título, textos y elementos por orden de capa; las fotos tras el primer texto
        def zkey(sh):
            return list(self.s.shapes._spTree).index(sh._element)
        steps_out = []
        for k in order:
            mem = sorted(members[k], key=zkey)
            if k == INTRO and title is not None:
                mem = [title] + [x for x in mem if x.shape_id != title.shape_id]
            photos = [x for x in mem if self._is_photo(x)]
            rest = [x for x in mem if not self._is_photo(x)]
            if photos:
                ti = next((i for i, x in enumerate(rest) if x is not title and self._has_text(x._element)), None)
                if ti is None:
                    rest = rest + photos
                else:
                    rest = rest[:ti + 1] + photos + rest[ti + 1:]
            mem = rest
            if mem:
                steps_out.append((k, mem))
        n_auto = 10 ** 6 if auto == "todo" else auto
        out, seen_listed = [], 0
        for k, mem in steps_out:
            if k == INTRO:
                trig = "auto"
            elif self.steps[k].get("after"):
                trig = "after" if out and out[-1]["trig"] != "auto" else "auto"
            else:
                trig = "auto" if seen_listed < n_auto else "click"
                seen_listed += 1
            kind = None if k == INTRO else self.steps[k]["kind"]
            out.append(dict(trig=trig, kind=kind, shapes=mem))
        # nota 14: a text nobody listed never enters with a click (it entered with an arrow and «Definir»)
        trig_of = {k: o["trig"] for (k, _), o in zip(steps_out, out)}
        for sh in riders:
            if trig_of.get(step_of[sh.shape_id]) != "auto":
                # way-out: eanim
                raise ValueError(f"«{sh.name}»: texto sin paso que entraría con un clic; listalo en su paso del plan")
        if plan is not None:   # each listed element keeps its planned way in, for check_build_plan
            for (k, _), o in zip(steps_out, out):
                if k >= 0:
                    for j, sh in enumerate(o["shapes"]):
                        chk.mark_step(sh._element, plan[k] if j == 0 else "parte")
        covered = {sh.shape_id for st in out for sh in st["shapes"]}
        missing = [sh.name for sh in self.s.shapes if sh.shape_id not in covered]
        # invariant: finalize itself places every top-level shape in one step, listed or not (unanim, eanim)
        assert not missing, f"{self.spec['key']}: formas sin animar {missing}"
        seen = [sh.shape_id for st in out for sh in st["shapes"]]
        # invariant: each shape keeps only its last listed step (step_of), so none can sit in two steps
        assert len(seen) == len(set(seen)), f"{self.spec['key']}: forma en dos pasos"
        self.final_steps = out
        self._record_resources()
        Sl._restore()
        add_transition(self.s, "med" if self.spec["tipo"] in ("portada", "seccion", "despedida") else "fast")
        if out:
            add_builds(self.s, out)

    def _record_resources(self):
        """Writes the slide's declared resources (spec «recursos») where the deck checks read them: the slide's
        internal name, which the teacher never sees. A content slide must declare them; cards and chips name their
        design («tarjetas:invertida», «chips:contorno»), and «candidato» marks content that could have gone in chips.
        The learning outcome («ra:N») and an inverted background («fondo:invertido») go first. A slide of an earlier
        version's storyboard (Sl.earlier) records what it has and needs neither field: the deck checks skip a slide
        without them, as they skip the teacher's."""
        res = self.spec.get("recursos")
        content = self.spec["tipo"] == "contenido"
        if res is None:
            if content and not Sl.earlier:
                # way-out: erec
                raise ValueError(f"{self.spec['key']}: falta «recursos» (los recursos que usa la diapositiva)")
            return
        if content and not self.spec.get("ra") and not Sl.earlier:
            # way-out: erec
            raise ValueError(f"{self.spec['key']}: falta «ra» (el número del resultado de aprendizaje)")
        res = ([f"ra:{self.spec['ra']}"] if content and self.spec.get("ra") else []) + \
            (["fondo:invertido"] if self.spec.get("fondo") == "invertido" else []) + [r.strip().lower() for r in res]
        bare = [r for r in res if r in ("tarjetas", "chips")]
        if bare:
            # way-out: erec
            raise ValueError(f"{self.spec['key']}: {bare[0]} sin diseño (p. ej. «{bare[0]}:invertida»)")
        self.s._element.find(qn("p:cSld")).set("name", RESOURCES + "; ".join(res))

    def _is_photo(self, sh):
        return sh.name.startswith(self.PHOTO)

    def title(self, text_, x=72, y=44, w=1136, max_lines=2, sizes=(34, 30), color=None, face=None, align="l", pitch_k=1.22):
        """Título visible desde el inicio. Prefiere una línea; si no cabe, elige el mayor tamaño (pt) que cabe en `max_lines`."""
        color, face = color or D.ink, face or D.title_font
        longest = max(text_.split(), key=len)
        chosen = None
        for L in sorted({1, max_lines}):
            for sz in range(sizes[0], sizes[1] - 1, -1):
                if t_w(R(longest, sz, face, False, color)) > w * 0.97:
                    continue
                if lines_of([P(R(text_, sz, face, False, color), pitch=sz * pitch_k)], w) <= L:
                    chosen = sz
                    break
            if chosen:
                break
        if not chosen:
            # way-out: etitle
            raise ValueError(f"Título demasiado largo para {w}px: {text_!r}")
        sz = chosen
        lines = balanced_lines(text_, sz, face, False, w, color)
        paras = [P(R(t_, sz, face, False, color), align, pitch=sz * pitch_k) for t_ in lines]
        for par in paras[:-1]:
            par["joined"] = True   # one title over several lines
        tb, h = text(self.sh, x, y, w, paras, name="Título")
        self.title_shape = tb
        return tb, h, sz


def stack(ys, heights, gaps):
    """Posiciones y consecutivas."""
    out, y = [], ys
    for i, h in enumerate(heights):
        out.append(y)
        y += h + (gaps[i] if isinstance(gaps, (list, tuple)) and i < len(gaps) else (gaps if not isinstance(gaps, (list, tuple)) else 0))
    return out


# ------------------------------------------------------------------ motion
def add_transition(slide, speed="fast"):
    sld = slide._element
    el = etree.fromstring(f'<p:transition xmlns:p="{P_NS}" spd="{speed}"><p:fade/></p:transition>')
    clr = sld.find(qn("p:clrMapOvr"))
    (clr if clr is not None else sld.find(qn("p:cSld"))).addnext(el)


# Every effect lasts the same; nami never sets a duration (creator, 2026-12-06: «la duración es lo de menos, lo que no
# quiero son animaciones extensas adrede»). In a group each element starts when the one before has finished entering
# (After Previous), with no added pause: never two at once (creator, 2026-11-02 and 2026-12-06).
EFFECT_MS = 450


def effect_kind(sh, section=False):
    """Fallback when a step names no effect (older builders): brief, sober variety inferred from the shape name —
    zoom for key figures, float-up for arriving steps, wipe for charts and lines, fade by default."""
    n = sh.name
    tag = sh._element.tag.split("}")[1]
    if tag == "graphicFrame":
        return "wipe-left"
    if n.startswith(("Número de tema", "Cifra", "~Cifra", "Unidad")):
        return "zoom"
    if n.startswith(("Idea clave", "Pie del gráfico", "Subtítulo", "Pregunta")):
        return "wipe-left"
    if n.startswith(("Paso", "Etapa", "Fila", "Tarjeta", "Elemento:", "Objetivo", "Caso", "Pieza", "Nivel", "Trabajo", "Habilidad",
                     "Ejemplo", "Platillo", "Decisión", "Objeto", "Tramo", "Medida", "Rol", "Ajuste", "Etiqueta", "Regla", "Aviso",
                     "Alerta", "Dispositivo", "Recorrido", "Servicios", "Dos casas", "Candado", "Tanque del ciclo")):
        return "float-up"
    if n.startswith(("Elemento gráfico",)):
        return "wipe-left"
    return "fade"


def _effect(spid, node, kind, start_ms):
    """Un elemento: «tras el anterior» (o clic para el primero de un grupo de clic). Duración breve."""
    dur = EFFECT_MS
    vis = (f'<p:set><p:cBhvr><p:cTn id="@" dur="1" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst></p:cTn>'
           f'<p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl><p:attrNameLst><p:attrName>style.visibility</p:attrName></p:attrNameLst></p:cBhvr>'
           f'<p:to><p:strVal val="visible"/></p:to></p:set>')
    tgt = f'<p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl>'

    def anim(attr, frm, to):
        return (f'<p:anim calcmode="lin" valueType="num"><p:cBhvr additive="base"><p:cTn id="@" dur="{dur}" fill="hold"/>{tgt}'
                f'<p:attrNameLst><p:attrName>{attr}</p:attrName></p:attrNameLst></p:cBhvr><p:tavLst>'
                f'<p:tav tm="0"><p:val>{frm}</p:val></p:tav><p:tav tm="100000"><p:val>{to}</p:val></p:tav></p:tavLst></p:anim>')

    fade = f'<p:animEffect transition="in" filter="fade"><p:cBhvr><p:cTn id="@" dur="{dur}"/>{tgt}</p:cBhvr></p:animEffect>'
    if kind == "zoom":
        preset, sub = 53, 16
        body = (vis + anim("ppt_w", '<p:fltVal val="0.7"/>', '<p:strVal val="#ppt_w"/>') +
                anim("ppt_h", '<p:fltVal val="0.7"/>', '<p:strVal val="#ppt_h"/>') + fade)
    elif kind == "float-up":
        preset, sub = 42, 0
        body = vis + anim("ppt_y", '<p:strVal val="#ppt_y+0.06"/>', '<p:strVal val="#ppt_y"/>') + fade
    elif kind == "wipe-left":
        preset, sub = 22, 8
        body = vis + f'<p:animEffect transition="in" filter="wipe(left)"><p:cBhvr><p:cTn id="@" dur="{dur}"/>{tgt}</p:cBhvr></p:animEffect>'
    else:
        preset, sub = 10, 0
        body = vis + fade
    return (f'<p:par><p:cTn id="@" fill="hold"><p:stCondLst><p:cond delay="{start_ms}"/></p:stCondLst><p:childTnLst>'
            f'<p:par><p:cTn id="@" presetID="{preset}" presetClass="entr" presetSubtype="{sub}" fill="hold" nodeType="{node}">'
            f'<p:stCondLst><p:cond delay="0"/></p:stCondLst><p:childTnLst>{body}</p:childTnLst></p:cTn></p:par>'
            f'</p:childTnLst></p:cTn></p:par>')


def add_builds(slide, steps):
    """steps = [dict(trig='auto'|'click', shapes)]. Cada elemento entra solo, uno tras otro. Los pasos automáticos van en un
    único grupo que arranca al entrar la diapositiva (todos «tras el anterior»); cada paso de clic arranca con el clic en su
    primer elemento y los demás van «tras el anterior». Nunca hay «con el anterior»."""
    autos = [s_ for s_ in steps if s_["trig"] == "auto"]
    # invariant: finalize gives «auto» only to the intro and the first listed steps, before any click (row eauto)
    assert all(steps[i]["trig"] == "auto" for i in range(len(autos))), "los pasos automáticos van primero"
    # «after» steps continue the previous click group (After Previous), so they never need their own click
    clicks = []
    for s_ in steps[len(autos):]:
        if s_["trig"] == "after":
            clicks[-1] = dict(clicks[-1], shapes=list(clicks[-1]["shapes"]) + list(s_["shapes"]))
        else:
            clicks.append(s_)
    pars = []
    if autos:
        seq = [sh for st in autos for sh in st["shapes"]]
        kinds = [st["kind"] or effect_kind(sh) for st in autos for sh in st["shapes"]]
        inner = "".join(_effect(sh.shape_id, "afterEffect", kd, k * EFFECT_MS) for k, (sh, kd) in enumerate(zip(seq, kinds)))
        pars.append('<p:par><p:cTn id="@" fill="hold"><p:stCondLst><p:cond delay="indefinite"/>'
                    '<p:cond evt="onBegin" delay="0"><p:tn val="2"/></p:cond></p:stCondLst><p:childTnLst>' + inner + '</p:childTnLst></p:cTn></p:par>')
    for st in clicks:
        inner = "".join(_effect(sh.shape_id, "clickEffect" if j == 0 else "afterEffect", st["kind"] or effect_kind(sh), j * EFFECT_MS)
                        for j, sh in enumerate(st["shapes"]))
        pars.append(f'<p:par><p:cTn id="@" fill="hold"><p:stCondLst><p:cond delay="indefinite"/></p:stCondLst><p:childTnLst>{inner}</p:childTnLst></p:cTn></p:par>')
    xml = (f'<p:timing xmlns:p="{P_NS}"><p:tnLst><p:par><p:cTn id="@" dur="indefinite" restart="never" nodeType="tmRoot"><p:childTnLst>'
           f'<p:seq concurrent="1" nextAc="seek"><p:cTn id="@" dur="indefinite" nodeType="mainSeq"><p:childTnLst>{"".join(pars)}</p:childTnLst></p:cTn>'
           f'<p:prevCondLst><p:cond evt="onPrev" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:prevCondLst>'
           f'<p:nextCondLst><p:cond evt="onNext" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:nextCondLst></p:seq>'
           f'</p:childTnLst></p:cTn></p:par></p:tnLst></p:timing>')
    counter = iter(range(1, 100000))
    xml = re.sub(r'id="@"', lambda m: f'id="{next(counter)}"', xml)
    slide._element.append(etree.fromstring(xml))
