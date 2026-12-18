"""Comprobaciones de una presentación de profe-nakama: métricas reales de fuentes, ajuste de texto, solapes, tamaños
mínimos, centrado en contenedores, alcance, paquete, movimiento (transiciones y clics) y fuentes incrustadas; y las
reglas de la ronda de calidad (creador, 2026-10-20): portada solo con unidad y docente, número de sección centrado por su
glifo, filas de tabla de igual altura, sin puntos decorativos sueltos, imagen y tarjeta vecinas de igual altura, imágenes
sin baja resolución, ningún texto mayor que el título, sin el mismo cierre repetido, «Muchas gracias» solo con el nombre
de la persona docente y la cantidad de diapositivas por tema y por RA.

El ajuste usa las métricas reales de las fuentes del trabajo (Pillow/FreeType, +4% de margen por kerning); es una
APROXIMACIÓN y nunca abre Microsoft PowerPoint.

Convenciones de nombres del generador de presentaciones: una forma cuyo nombre empieza con «~» es decoración
deliberada (se omite en solapes y centrado); «Título…» marca los títulos (tamaño mínimo 30 pt); «Fondo de etiqueta»
y «~Pantalla…» marcan las píldoras sobre una pantalla.

Uso: pn pptx_checks.py <presentación.pptx> --fonts <carpeta de fuentes> [--out-of-scope "DNS,IP,…"] [--images <index.json>] [--slides 7,8]
  --out-of-scope  términos que esta unidad NO enseña (de la matriz de cobertura); se buscan en las diapositivas.
  --slides        solo las diapositivas recién cambiadas y sus vecinas, antes de entregar (la entrega revisa todas).
  --images        el index.json de la carpeta de imágenes: como máximo 2 fotos seguidas de la misma categoría.
Sale con 1 cuando encuentra problemas.

deck_report(…, scope, own) (deliver.py --replace, diagnosis.py; nota 106.3, lo que hizo la persona docente no se
revisa): las comprobaciones miran solo las diapositivas del plugin (`own` y `scope`, huellas de ownership.py) y cuentan
solo los hallazgos de las diapositivas de `scope`, con su número en la presentación entera.
"""
import json
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree

import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import preview  # noqa: E402  (fonts are resolved per job by the preview renderer)
import text_forms  # noqa: E402  (one reading of the text for every control)
EMU_PX = 9525            # 1 px del lienzo de diseño 1280x720
MIN_BODY_PT = 18
MIN_TITLE_PT = 30
D_CONTENT_MAX = 22       # content text is 20 to 22 pt (slide-design.md); anything larger is a highlight
# Every width the engine and the checks measure is this much wider than the preview's model draws it: PowerPoint wraps
# a line at most 2 % wider than the model (calibration deck in PowerPoint, 2026-12-06: six fonts, a line at 100 % of
# its box wrapped in two of them, at 102 % in all of them, at 98 % in none). So a text the checks pass always fits in
# PowerPoint, a word never breaks, and a box is never a whole line taller than its text (note 13 of the beta test).
SAFETY = 1.02


NS = {"a": "http://schemas.openxmlformats.org/drawingml/2006/main",
      "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
      "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships"}


def use_fonts(fonts_dir):
    """Index the job's fonts (same resolver as the preview renderer)."""
    preview.use_fonts(fonts_dir)


def text_width_pt(text, size, face, bold):
    """The width (pt) the engine and the checks give a text: the preview's model at its real size (the reference of the
    PowerPoint calibration) plus SAFETY."""
    return preview.text_w(text, face, bold, size / 0.75) * 0.75 * SAFETY


def wrap_count(runs, width_pt):
    """runs: [(texto, tamaño pt, tipografía, negrita)]. Ajuste de palabras voraz; devuelve número de líneas."""
    tokens = []
    for text, size, face, bold in runs:
        for part in re.findall(r"\n|[^\S\n]+|[^\s]+", text):
            if part == "\n":
                tokens.append(("n", 0.0))
            elif part.isspace():
                tokens.append(("s", text_width_pt(part, size, face, bold)))
            else:
                tokens.append(("w", text_width_pt(part, size, face, bold)))
    lines, cur, started = 1, 0.0, False
    for kind, w in tokens:
        if kind == "n":
            lines += 1
            cur, started = 0.0, False
        elif kind == "s":
            if started:
                cur += w
        else:
            if started and cur + w > width_pt:
                lines += 1
                cur = 0.0
            if w > width_pt:
                lines += int(w // width_pt)
                cur = w % width_pt
            else:
                cur += w
            started = True
    return lines


def line_width_pt(runs):
    return sum(text_width_pt(t, s, f, b) for t, s, f, b in runs)


# ---------------------------------------------------------------- lectura de formas
def iter_shapes(shapes):
    for sh in shapes:
        if sh.shape_type == 6:
            yield from iter_shapes(sh.shapes)
        else:
            yield sh


def _emu_pt(v):
    return v / 12700.0


def paragraph_runs(p):
    runs = []
    for r in p.runs:
        rpr = r._r.find("a:rPr", NS)
        size = int(rpr.get("sz")) / 100.0 if rpr is not None and rpr.get("sz") else 18.0
        bold = rpr is not None and rpr.get("b") == "1"
        latin = rpr.find("a:latin", NS) if rpr is not None else None
        runs.append((r.text, size, latin.get("typeface") if latin is not None else preview.DEFAULT_FACE, bold))
    return runs


def paragraph_pitch(p, runs):
    ln = p._p.find("a:pPr/a:lnSpc/a:spcPts", NS)
    if ln is not None:
        return int(ln.get("val")) / 100.0
    return max((r[1] for r in runs), default=18.0) * 1.4


def paragraph_spacing(p):
    b = p._p.find("a:pPr/a:spcBef/a:spcPts", NS)
    a = p._p.find("a:pPr/a:spcAft/a:spcPts", NS)
    return (int(b.get("val")) / 100.0 if b is not None else 0.0) + (int(a.get("val")) / 100.0 if a is not None else 0.0)


def frame_need_pt(tf, width_pt):
    total = 0.0
    for p in tf.paragraphs:
        runs = paragraph_runs(p)
        pitch = paragraph_pitch(p, runs or [("", 18.0, preview.DEFAULT_FACE, False)])
        if not runs or not "".join(r[0] for r in runs).strip():
            total += pitch
            continue
        total += wrap_count(runs, width_pt) * pitch + paragraph_spacing(p)
    return total


def _insets(tf):
    bp = tf._txBody.find("a:bodyPr", NS)
    g = lambda n: int(bp.get(n, 0)) if bp is not None else 0
    return g("lIns"), g("tIns"), g("rIns"), g("bIns")


def check_fit(prs):
    problems = []
    for idx, slide in enumerate(prs.slides, 1):
        for sh in iter_shapes(slide.shapes):
            if sh.has_text_frame and sh.text_frame.text.strip():
                l, t, r, b = _insets(sh.text_frame)
                width = _emu_pt(sh.width - l - r)
                height = _emu_pt(sh.height - t - b)
                need = frame_need_pt(sh.text_frame, width)
                if need > height + 0.5:
                    problems.append((idx, sh.name, f"texto necesita {need:.0f} pt, caja {height:.0f} pt", sh.text_frame.text[:40]))
                for p in sh.text_frame.paragraphs:
                    for text, size, face, bold in paragraph_runs(p):
                        for word in text.split():
                            if text_width_pt(word, size, face, bold) > width:
                                problems.append((idx, sh.name, f"palabra más ancha que la caja: {word!r}", ""))
    return problems


def check_font_sizes(prs):
    problems = []
    for idx, slide in enumerate(prs.slides, 1):
        for sh in iter_shapes(slide.shapes):
            if sh.has_text_frame and sh.text_frame.text.strip():
                for p in sh.text_frame.paragraphs:
                    for text, size, face, bold in paragraph_runs(p):
                        if not text.strip():
                            continue
                        limit = MIN_TITLE_PT if sh.name.startswith("Título") else MIN_BODY_PT
                        if size + 1e-6 < limit:
                            problems.append((idx, sh.name, f"{size} pt < {limit} pt", text[:30]))
            if getattr(sh, "has_chart", False) and sh.has_chart:
                pass
    return problems


def bbox(sh):
    return (sh.left, sh.top, sh.left + sh.width, sh.top + sh.height)


def _contains(a, b, tol=2 * EMU_PX):
    return a[0] - tol <= b[0] and a[1] - tol <= b[1] and a[2] + tol >= b[2] and a[3] + tol >= b[3]


def _has_text(sh):
    return bool(sh.has_text_frame and sh.text_frame.text.strip())


def check_overlap(prs):
    """Solapes no intencionados: intersecciones parciales o texto dentro de otra forma con texto.
    Las formas con nombre '~...' son decoración deliberada (resplandores, conectores, sombras) y se omiten."""
    problems = []
    W, H = prs.slide_width, prs.slide_height
    for idx, slide in enumerate(prs.slides, 1):
        leaves = list(iter_shapes(slide.shapes))
        real = [s for s in leaves if not s.name.startswith("~")]
        for sh in real:
            b = bbox(sh)
            if b[0] < 0 or b[1] < 0 or b[2] > W + 1 or b[3] > H + 1:
                problems.append((idx, sh.name, "fuera de la diapositiva", ""))
        for i in range(len(real)):
            for j in range(i + 1, len(real)):
                a, c = real[i], real[j]
                ba, bc = bbox(a), bbox(c)
                ix = min(ba[2], bc[2]) - max(ba[0], bc[0])
                iy = min(ba[3], bc[3]) - max(ba[1], bc[1])
                if ix <= 2 * EMU_PX or iy <= 2 * EMU_PX:
                    continue
                if _contains(ba, bc) or _contains(bc, ba):
                    if _has_text(a) and _has_text(c):
                        problems.append((idx, f"{a.name} / {c.name}", "texto dentro de otro cuadro con texto", ""))
                    continue
                problems.append((idx, f"{a.name} / {c.name}", f"solape {ix / EMU_PX:.0f}x{iy / EMU_PX:.0f} px", ""))
    return problems


# ---------------------------------------------------------------- centrado en contenedores
SKIP_PANELS = ("Marco de foto", "Pantalla del marco", "Tabla: fondo", "Plano", "Cuerpo", "Pantalla de la app", "Pantalla de ajustes",
               "Tarjeta del gráfico", "Fondo del subtítulo", "Disco")


def _inside(a, b, tol=2 * EMU_PX):
    return a[0] - tol <= b[0] and a[1] - tol <= b[1] and a[2] + tol >= b[2] and a[3] + tol >= b[3]


def containers(slide):
    """Contenedores (tarjetas, píldoras, paneles) con texto propio: [(panel, [textos], [contenido], [formas internas])]."""
    leaves = list(iter_shapes(slide.shapes))
    texts = [s for s in leaves if _has_text(s) and not s.name.startswith(("Título", "~"))]
    autos = [s for s in leaves if not _has_text(s) and s.shape_type == 1 and not s.name.startswith("~")
             and s.width > 40 * EMU_PX and s.height > 28 * EMU_PX]
    pics = [s for s in leaves if s.shape_type == 13 or getattr(s, "has_chart", False)]
    owner = {}
    for t in texts:
        bt = bbox(t)
        cands = [p for p in autos if _inside(bbox(p), bt)]
        if cands:
            best = min(cands, key=lambda p: p.width * p.height)
            owner.setdefault(id(best), (best, []))[1].append(t)
    out = []
    for p, ts in owner.values():
        if p.name.startswith(SKIP_PANELS):
            continue
        bp = bbox(p)
        if any(_inside(bp, bbox(x)) for x in pics if x.shape_type == 13):
            continue
        inner = [s for s in leaves if s is not p and _inside(bp, bbox(s)) and s.name != "Barra LED"]
        content = [s for s in inner if not s.name.startswith("~") and s.shape_type != 13]
        out.append((p, ts, content, inner))
    return out


def _union(shapes):
    return min(s.top for s in shapes), max(s.top + s.height for s in shapes)


def check_centering(prs, tol_px=4):
    """Todo texto en un contenedor tiene ancla vertical media y el contenido del contenedor queda centrado
    verticalmente (márgenes superior e inferior iguales, tol_px)."""
    problems = []
    for idx, slide in enumerate(prs.slides, 1):
        for p, ts, content, inner in containers(slide):
            for t in ts:
                bp_ = t._element.find(".//a:bodyPr", NS)
                if bp_ is None or bp_.get("anchor") != "ctr":
                    problems.append((idx, t.name, "texto en contenedor sin ancla vertical media", t.text_frame.text[:30]))
            top, bot = _union(content)
            gt, gb = (top - p.top) / EMU_PX, (p.top + p.height - bot) / EMU_PX
            if abs(gt - gb) > tol_px:
                problems.append((idx, p.name, f"contenido no centrado: arriba {gt:.0f}px, abajo {gb:.0f}px", ts[0].text_frame.text[:30]))
            if gt < 0 or gb < 0:
                problems.append((idx, p.name, "contenido fuera del contenedor", ts[0].text_frame.text[:30]))
    return problems


def check_pills_inset(prs, clearance_px=16):
    """Las etiquetas (píldoras) que se apoyan sobre una pantalla quedan dentro de su borde interior con holgura uniforme mínima."""
    problems = []
    for idx, slide in enumerate(prs.slides, 1):
        leaves = list(iter_shapes(slide.shapes))
        screens = [s for s in leaves if s.name.startswith("~Pantalla")]
        pills = [s for s in leaves if s.name == "Fondo de etiqueta"]
        for sc in screens:
            b = bbox(sc)
            for p in pills:
                bp = bbox(p)
                if not (bp[0] < b[2] and bp[2] > b[0] and bp[1] < b[3] and bp[3] > b[1]):
                    continue
                gaps = [(bp[0] - b[0]) / EMU_PX, (b[2] - bp[2]) / EMU_PX, (bp[1] - b[1]) / EMU_PX, (b[3] - bp[3]) / EMU_PX]
                if min(gaps) < clearance_px:
                    problems.append((idx, "etiqueta fuera del borde interior de la pantalla", [round(g) for g in gaps], ""))
    return problems


def recenter_slide(slide):
    """Centra verticalmente el contenido de cada contenedor (de fuera adentro) y recalcula los grupos."""
    for _ in range(2):
        conts = sorted(containers(slide), key=lambda c: -c[0].width * c[0].height)
        for p, ts, content, inner in conts:
            top, bot = _union(content)
            delta = ((p.top + p.height - bot) - (top - p.top)) / 2
            if abs(delta) / EMU_PX > 0.8:
                for s in inner:
                    s.top = int(s.top + delta)
    def walk(shapes):
        for sh in shapes:
            if sh.shape_type == 6:
                walk(sh.shapes)
                sh._element.recalculate_extents()
    walk(slide.shapes)


# ---------------------------------------------------------------- reglas de la ronda de calidad (creador, 2026-10-20)
def _texts(slide):
    return [sh for sh in iter_shapes(slide.shapes) if _has_text(sh)]


def _max_size(sh):
    return max((r[1] for p in sh.text_frame.paragraphs for r in paragraph_runs(p) if r[0].strip()), default=0)


def _is_section(slide):
    """A section slide shows the theme number alone in big type (1 or 2 digits, 60 pt or more)."""
    return any(re.fullmatch(r"\d{1,2}", sh.text_frame.text.strip()) and _max_size(sh) >= 60 for sh in _texts(slide))


def _title(slide):
    return next((sh for sh in _texts(slide) if sh.name.startswith("Título")), None)


_THANKS = re.compile(r"[¡!¿?.\s]*(?:muchas )?gracias[¡!.\s]*")


def _thanks_words(text):
    """True for the thanks themselves in any spelling («Muchas gracias», «¡Muchas gracias!», «MUCHAS GRACIAS»)."""
    return bool(_THANKS.fullmatch(text_forms.fold(text)))


def _is_thanks(slide):
    """A closing slide: one of its texts is, or starts with, the thanks («Gracias por su atención» too)."""
    return any(_thanks_words(sh.text_frame.text) or re.match(r"[¡!\s]*(?:muchas )?gracias(?!\w)",
                                                            text_forms.fold(sh.text_frame.text))
               for sh in _texts(slide))


# Data a cover never shows, on the folded text (text_forms): the labels, the level by name or number, the school year.
COVER_EXTRA = re.compile(r"(?<!\w)(?:especialidad|nivel|subarea|seccion|grado|ano lectivo|curso lectivo|ciclo lectivo|"
                         r"periodo lectivo|setimo|septimo|octavo|noveno|decimo|undecimo|duodecimo|decimo (?:primero|"
                         r"segundo)|1[0-2] ?\.? ?° ano|[7-9] ?\.? ?° ano|(?:ano|curso) 20\d\d|"
                         r"(?:grupo |seccion )?\d{1,2} ?- ?\d{1,2})(?!\w)")


def check_cover(prs):
    """Q5: the cover holds only the unit of study and the teacher's name; never «Especialidad» or «Nivel»."""
    if not len(prs.slides):
        return []
    out = []
    for sh in _texts(prs.slides[0]):
        m = COVER_EXTRA.search(text_forms.fold(sh.text_frame.text))
        if m:
            out.append((1, sh.name, f"la portada muestra «{sh.text_frame.text.strip()[:40]}»: solo van la unidad de estudio y "
                        "el nombre de la persona docente", ""))
    return out


def check_thanks(prs, teacher=None):
    """Q16: the «Muchas gracias» slide shows only «Muchas gracias» and the teacher's name."""
    out = []
    for idx, slide in enumerate(prs.slides, 1):
        if not _is_thanks(slide):
            continue
        others = [sh.text_frame.text.strip() for sh in _texts(slide) if not _thanks_words(sh.text_frame.text)]
        allowed = [teacher] if teacher else others[:1] if len(others) == 1 else []
        allowed = {text_forms.key(a) for a in allowed}   # the name in any capitals or spacing is the name
        extra = [t for t in others if text_forms.key(t) not in allowed]
        if extra:
            out.append((idx, "Muchas gracias", "además de «Muchas gracias» y el nombre de la persona docente muestra: "
                        + " / ".join("«" + t.replace("\n", " ")[:30] + "»" for t in extra), ""))
        if teacher and text_forms.key(teacher) not in {text_forms.key(t) for t in others}:
            out.append((idx, "Muchas gracias", f"falta el nombre de la persona docente («{teacher}»)", ""))
    return out


def _cells(slide):
    """Cells of shape-built tables (shapes named «Celda…»/«Fila…») grouped by column, and native tables."""
    cols = {}
    for sh in iter_shapes(slide.shapes):
        if sh.name.startswith(("Celda", "Fila")) and not _has_text(sh):
            cols.setdefault(round(sh.left / EMU_PX), []).append(sh)
    return [sorted(v, key=lambda s: s.top) for v in cols.values() if len(v) >= 3]


def check_table_rows(prs, tol_px=2):
    """Q10: every body row of a table has the same height (shorten the text or give every row the same height)."""
    out = []
    for idx, slide in enumerate(prs.slides, 1):
        bad = None
        for col in _cells(slide):
            hs = [round(c.height / EMU_PX) for c in col[1:]]
            if max(hs) - min(hs) > tol_px:
                bad = hs
        for sh in iter_shapes(slide.shapes):
            if getattr(sh, "has_table", False) and sh.has_table:
                hs = [round(r.height / EMU_PX) for r in list(sh.table.rows)[1:]]
                if len(hs) >= 2 and max(hs) - min(hs) > tol_px:
                    bad = hs
        if bad:
            out.append((idx, "tabla", f"filas de alturas distintas ({', '.join(str(h) for h in bad)} px): todas las filas "
                        "miden lo mismo, con el texto centrado verticalmente", ""))
    return out


def check_stray_dots(prs, max_px=24, near_px=30):
    """Q13: no decorative dot inside a table that the other rows do not have (the yellow dot on the last row)."""
    out = []
    for idx, slide in enumerate(prs.slides, 1):
        cols = _cells(slide)
        if not cols:
            continue
        cells = [c for col in cols for c in col]
        x0, y0 = min(c.left for c in cells) - near_px * EMU_PX, min(c.top for c in cells) - near_px * EMU_PX
        x1 = max(c.left + c.width for c in cells) + near_px * EMU_PX
        y1 = max(c.top + c.height for c in cells) + near_px * EMU_PX
        rows = max(len(col) for col in cols)
        dots = [sh for sh in iter_shapes(slide.shapes) if not sh.name.startswith("~") and not _has_text(sh)
                and sh.width <= max_px * EMU_PX and sh.height <= max_px * EMU_PX
                and x0 <= sh.left <= x1 and y0 <= sh.top <= y1]
        if 0 < len(dots) < rows - 1:
            out.append((idx, dots[0].name, f"{len(dots)} punto(s) decorativo(s) suelto(s) en una tabla de {rows} filas", ""))
    return out


HOLDER_AREA = 1.3   # a shape that holds a photo is its frame only up to this many times the photo's area


def _frame_of(slide, pic):
    """The shape that frames a picture: the smallest autoshape that contains it, but only when the picture fills it,
    leaving a thin margin (the bezel of photos delivered before 2026-12-17: a 360x240 box holding its picture 7 px
    inside). A card or panel with room for text or other shapes around the photo is never its frame, and then the
    picture is its own frame. 1.3 times the picture's area is only where the line falls between those two cases (every
    old bezel around a photo wider than 150 px, the size check_image_card looks at, is under 1.25), not a rule to tune."""
    holders = [s for s in iter_shapes(slide.shapes) if s.shape_type == 1 and s is not pic and _inside(bbox(s), bbox(pic))
               and s.width * s.height <= HOLDER_AREA * pic.width * pic.height]
    return min(holders, key=lambda s: s.width * s.height) if holders else pic


def check_image_card(prs, tol_px=3):
    """Q15: an image and a single card side by side have the same height (and start at the same height)."""
    out = []
    H = prs.slide_height
    for idx, slide in enumerate(prs.slides, 1):
        leaves = list(iter_shapes(slide.shapes))
        for pic in [s for s in leaves if s.shape_type == 13 and s.width > 150 * EMU_PX]:
            fr = _frame_of(slide, pic)
            fb = bbox(fr)
            side = [s for s in leaves if s.shape_type == 1 and s is not fr and not s.name.startswith("~")
                    and s.width > 150 * EMU_PX and s.height > 80 * EMU_PX and s.height < 0.9 * H
                    and (s.left >= fb[2] - 2 * EMU_PX or s.left + s.width <= fb[0] + 2 * EMU_PX)
                    and min(fb[3], s.top + s.height) - max(fb[1], s.top) > 40 * EMU_PX]
            side = [s for s in side if not any(o is not s and _inside(bbox(o), bbox(s)) for o in side)]
            if len(side) == 1:
                card = side[0]
                if abs(card.top - fr.top) > tol_px * EMU_PX or abs(card.height - fr.height) > tol_px * EMU_PX:
                    out.append((idx, card.name, f"la imagen mide {fr.height / EMU_PX:.0f} px de alto y la tarjeta de al lado "
                                f"{card.height / EMU_PX:.0f} px: deben medir lo mismo", ""))
    return out


MIN_PX_PER_DESIGN_PX = 1.5   # the 1280-wide design canvas is projected at 1920 px: fewer pixels look blurry


def check_image_resolution(prs, minimum=MIN_PX_PER_DESIGN_PX):
    """Q7: no low-resolution photo (it looks pixelated on the projector)."""
    import io
    from PIL import Image
    out = []
    for idx, slide in enumerate(prs.slides, 1):
        for sh in iter_shapes(slide.shapes):
            if sh.shape_type != 13 or sh.width < 100 * EMU_PX or sh.name.startswith(("Marco de imagen pendiente", "Imagen del docente")):
                continue
            try:
                w, h = Image.open(io.BytesIO(sh.image.blob)).size
            except Exception:
                continue
            vw, vh = w * (1 - sh.crop_left - sh.crop_right), h * (1 - sh.crop_top - sh.crop_bottom)
            ratio = min(vw / (sh.width / EMU_PX), vh / (sh.height / EMU_PX))
            if ratio < minimum:
                out.append((idx, sh.name, f"imagen de baja resolución ({w}×{h} px para {sh.width / EMU_PX:.0f}×"
                            f"{sh.height / EMU_PX:.0f} del diseño): se ve pixelada al proyectar", ""))
    return out


def check_image_sharpness(prs, minimum=4.0):
    """No blurry or enlarged photo (creator, 2026-10-28: «escogió una imagen de mala calidad pixelada»), even with enough
    pixels. At its size on the slide, the photo is compared with itself halved and enlarged back: a sharp photo loses
    detail somewhere (its sharpest 1% of 16 px blocks); one enlarged from a smaller photo loses almost nothing. The
    threshold sits between the least sharp approved photo of the beta test (5.45) and copies enlarged three times (2.65)."""
    import io
    import numpy as np
    from PIL import Image
    out = []
    for idx, slide in enumerate(prs.slides, 1):
        for sh in iter_shapes(slide.shapes):
            if sh.shape_type != 13 or sh.width < 100 * EMU_PX or sh.name.startswith(("Marco de imagen pendiente", "Imagen del docente")):
                continue
            try:
                im = Image.open(io.BytesIO(sh.image.blob)).convert("L")
            except Exception:
                continue
            W, H = im.size
            w, h = int(sh.width / EMU_PX), int(sh.height / EMU_PX)
            im = im.crop((int(W * sh.crop_left), int(H * sh.crop_top), int(W * (1 - sh.crop_right)),
                          int(H * (1 - sh.crop_bottom)))).resize((w, h), Image.LANCZOS)
            a = np.asarray(im, float)
            if a.std() < 2:             # a flat fill has no detail to lose
                continue
            back = np.asarray(im.resize((w // 2, h // 2), Image.LANCZOS).resize((w, h), Image.LANCZOS), float)
            e = np.abs(a - back)[:h // 16 * 16, :w // 16 * 16]
            sharpest = np.percentile(e.reshape(h // 16, 16, w // 16, 16).mean(axis=(1, 3)), 99)
            if sharpest < minimum:
                out.append((idx, sh.name, f"foto borrosa o agrandada desde una más chica (nitidez {sharpest:.1f}, "
                            f"mínimo {minimum:g}): se ve pixelada al proyectar", ""))
    return out


def check_emphasis(prs):
    """Q11: a highlighted sentence is never larger than the slide's title (emphasise with a shape instead)."""
    out = []
    for idx, slide in enumerate(prs.slides, 1):
        title = _title(slide)
        if title is None or _is_section(slide) or _is_thanks(slide) or (idx == 1 and len(prs.slides) > 1):
            continue
        top = _max_size(title)
        for sh in _texts(slide):
            if sh is title:
                continue
            for p in sh.text_frame.paragraphs:
                for t, size, face, bold in paragraph_runs(p):
                    figure = re.fullmatch(r"[\d\s.,%+×x-]+", t.strip() or "0") is not None
                    if t.strip() and not figure and size > top + 0.01:
                        out.append((idx, sh.name, f"texto de {size:.0f} pt, mayor que el título ({top:.0f} pt)", t[:40]))
                        break
    return out


WEIGHT = re.compile(r"\s+(?:Thin|ExtraLight|Light|Book|Regular|Medium|SemiBold|Semibold|Bold|ExtraBold|Black)\b.*$")


def check_type_scale(prs, max_styles=4, highlight_share=0.8):
    """A fixed type scale (creator, 2026-11-02, «tipografía caótica»): few fixed levels, so a slide holds at most four
    text styles, counted as font family and size (title, highlight, text, and a label or card text). Bold or a
    highlighter inside a text is not another style, and figures aside. A highlighted text is clearly smaller than the
    title: at most 80% of its size."""
    out = []
    for idx, slide in enumerate(prs.slides, 1):
        title = _title(slide)
        styles = set()
        top = _max_size(title) if title is not None else 0
        flagged = False
        for sh in _texts(slide):
            for p in sh.text_frame.paragraphs:
                for t, size, face, bold in paragraph_runs(p):
                    if len(t.strip()) <= 3 or re.fullmatch(r"[\d\s.,%+×x#-]+", t.strip()):
                        continue    # figures, letters and badges are graphic elements, not a level of text
                    styles.add((WEIGHT.sub("", face), round(size)))
                    if top and sh.shape_id != title.shape_id and not flagged and not _is_section(slide) \
                            and not _is_thanks(slide) and not (idx == 1 and len(prs.slides) > 1) \
                            and size > D_CONTENT_MAX and size > highlight_share * top + 0.01:
                        out.append((idx, sh.name, f"texto destacado de {size:.0f} pt junto a un título de {top:.0f} pt: "
                                                  f"debe ser claramente más chico (hasta {highlight_share * top:.0f} pt)", t[:40]))
                        flagged = True
        if len(styles) > max_styles:
            out.append((idx, "", f"{len(styles)} estilos de letra en la diapositiva (máximo {max_styles}): " +
                        ", ".join(f"{f} {z}" for f, z in sorted(styles)), ""))
    return out


def check_card_numbers(prs, tol_px=2):
    """The numbers of sibling cards sit at the same height (slide-design.md, identical siblings; creator, 2026-11-02):
    cards of the same size side by side, each with a number, keep the number at the same place inside the card."""
    out = []
    for idx, slide in enumerate(prs.slides, 1):
        leaves = list(iter_shapes(slide.shapes))
        nums = [sh for sh in leaves if _has_text(sh) and re.fullmatch(r"\d{1,2}", sh.text_frame.text.strip())
                and _max_size(sh) < 40]
        placed = {}
        for n in nums:
            cards = [s for s in leaves if s is not n and s.shape_type == 1 and not _has_text(s)
                     and _contains(bbox(s), bbox(n)) and s.width > 2 * n.width]
            if not cards:
                continue
            card = min(cards, key=lambda s: s.width * s.height)
            key = next((k for k in placed if abs(k[0] - card.width) <= 2 * EMU_PX and abs(k[1] - card.height) <= 2 * EMU_PX
                        and abs(k[2] - card.top) <= 2 * EMU_PX), (card.width, card.height, card.top))
            placed.setdefault(key, []).append((n, (n.top - card.top) / EMU_PX))
        for row in placed.values():
            if len(row) > 1 and max(o for _, o in row) - min(o for _, o in row) > tol_px:
                low = max(row, key=lambda r: r[1])[0]
                out.append((idx, low.name, "los números de las tarjetas hermanas no están a la misma altura", ""))
    return out


def check_repeated_closing(prs, share=1 / 4):
    """Q9: the same closing element (a full-width bar at the foot) is not repeated slide after slide."""
    W, H = prs.slide_width, prs.slide_height
    content, with_bar = 0, []
    for idx, slide in enumerate(prs.slides, 1):
        if _title(slide) is None or _is_section(slide) or _is_thanks(slide) or idx == 1:
            continue
        content += 1
        if any(sh.shape_type == 1 and not sh.name.startswith("~") and sh.width >= 0.85 * W and sh.top >= 0.5 * H
               for sh in iter_shapes(slide.shapes)):
            with_bar.append(idx)
    if content >= 3 and len(with_bar) > max(2, content * share):
        return [(with_bar[0], "barra de cierre", f"la misma barra a todo lo ancho al pie se repite en {len(with_bar)} de "
                 f"{content} diapositivas: cada presentación es única, varíe formas y composiciones", "")]
    return []


THEME_MIN = 2   # creator, nota 127: every theme at least 2 content slides; no ceiling per theme, only its outcome's
# The content slides an outcome may have without asking, by how many themes it has (creator, nota 127, the table).
OUTCOME_ROWS = {1: (8, 16), 2: (8, 16), 3: (8, 18), 4: (8, 22), 5: (10, 26), 6: (12, 30), 7: (14, 34), 8: (16, 38)}
UNIT_AIM, UNIT_MAX = 100, 110   # the whole deck aims at 100; up to 110 only justified in the tracker; never more


def outcome_range(themes):
    """(min, max) content slides an outcome with `themes` themes has without asking; past 8 themes the table grows the
    same way (2 per theme at least, 4 more per theme at most)."""
    return OUTCOME_ROWS.get(themes) or (THEME_MIN * themes, 4 * themes + 6)
COPIED = 6   # every theme at exactly this many slides means the size was copied


def theme_slide_counts(prs, only=None):
    """Content slides per theme: the slides after each section slide, without the closing «Muchas gracias». only: the
    deck numbers (from 1) of the slides that count; the themes always come from every section slide."""
    counts, current = [], None
    for n, slide in enumerate(prs.slides, 1):
        if _is_section(slide):
            counts.append(0); current = len(counts) - 1
        elif current is not None and not _is_thanks(slide) and (only is None or n in only):
            counts[current] += 1
    return counts


def check_slide_counts(prs, outcomes=None, only=None):
    """Q17: at least 2 content slides per theme, no per-theme ceiling, and per learning outcome the range of its row by
    how many themes it has (approved without asking; outside it only with the count the teacher approved, recorded in the
    job's tracker: N7); with the outcomes known, the whole deck aims at 100 and never passes 110 (creator, nota 127).
    Every theme at the same 6 slides means the size was copied, not analysed. outcomes: {RA: [theme numbers]}.
    only: the deck numbers of the plugin's slides (nota 130): whether slides are missing counts every slide, the
    teacher's too; whether there are too many (or a copied size) counts only these. None: every slide is the plugin's."""
    counts = theme_slide_counts(prs)
    mine = counts if only is None else theme_slide_counts(prs, only)
    out = []
    for n, k in enumerate(counts, 1):
        if k < THEME_MIN:
            out.append((n, f"tema {n}", f"{k} diapositivas de contenido; cada tema lleva al menos {THEME_MIN}", ""))
    for ra, themes in sorted((outcomes or {}).items()):
        low, high = outcome_range(len(themes))
        every = sum(counts[t - 1] for t in themes if 0 < t <= len(counts))
        plugin = sum(mine[t - 1] for t in themes if 0 < t <= len(mine))
        if every < low or plugin > high:   # missing counts every slide; too many, only the plugin's
            k = every if every < low else plugin
            out.append((ra, f"RA{ra}", f"{k} diapositivas de contenido, fuera de {low} a {high} para {len(themes)} "
                        "tema(s): vale solo si la persona docente aprobó esa cantidad (anotada en el seguimiento del material)", ""))
    counts = mine
    total = sum(counts)
    if outcomes and total > UNIT_MAX:
        out.append((0, "presentación", f"{total} diapositivas de contenido en toda la presentación: nunca más de {UNIT_MAX}", ""))
    elif outcomes and total > UNIT_AIM:
        out.append((0, "presentación", f"{total} diapositivas de contenido en toda la presentación, más de {UNIT_AIM}: vale "
                    "solo si el seguimiento del material anota qué contenido no se puede quitar", ""))
    if len(counts) >= 3 and len(set(counts)) == 1 and counts[0] == COPIED:
        out.append((0, "presentación", f"los {len(counts)} temas tienen exactamente {counts[0]} diapositivas de contenido: el "
                    "tamaño sale del análisis del contenido de cada tema, nunca de copiar el de otra presentación", ""))
    return out


def _filled(sh):
    """True when an autoshape is drawn: a fill or an outline of its own."""
    sp = sh._element.find(".//p:spPr", NS)
    if sp is None:
        return False
    if sp.find("a:noFill", NS) is not None and (sp.find("a:ln", NS) is None or sp.find("a:ln/a:noFill", NS) is not None):
        return False
    return sp.find("a:solidFill", NS) is not None or sp.find("a:gradFill", NS) is not None \
        or (sp.find("a:ln", NS) is not None and sp.find("a:ln/a:noFill", NS) is None) or sh._element.find(".//p:style", NS) is not None


def _lines(sh, lay=None):
    """The lines with text a text shape shows, as the preview's model lays it out."""
    lay = lay or preview.layout(sh._element.find(".//p:txBody", NS), sh.width / EMU_PX, sh.height / EMU_PX)
    return sum(1 for ln in lay["lines"] if any(r[0].strip() for r in ln["runs"]))


def check_label_centering(prs, tol_px=4):
    """A label inside its shape (a number in its circle, a word in its chip or badge, a card's heading band: one line
    of text) is centred by its visible letters (preview.label_bbox: without accents, down to the baseline), vertically
    and horizontally when its paragraph is centred (notes 12 and 19 of the beta test). A large number with no frame is
    centred in its own box. A one-line text among sibling frames of the same size where another holds more lines keeps
    its place at the top (slide-design.md, «Equalizing siblings»). Needs use_fonts(). Returns (slide, name, message,
    (px to move down, px to move right))."""
    out = []
    for idx, slide in enumerate(prs.slides, 1):
        leaves = list(iter_shapes(slide.shapes))
        drawn = [s for s in leaves if s.shape_type == 1 and not _has_text(s) and _filled(s)]
        for sh in leaves:
            if not _has_text(sh) or sh.name.startswith("~"):
                continue
            lay = preview.layout(sh._element.find(".//p:txBody", NS), sh.width / EMU_PX, sh.height / EMU_PX)
            if _lines(sh, lay) != 1:
                continue
            number = re.fullmatch(r"\d{1,3}", sh.text_frame.text.strip()) is not None
            cx, cy = sh.left + sh.width / 2, sh.top + sh.height / 2
            frames = [s for s in drawn if s.left <= cx <= s.left + s.width and s.top <= cy <= s.top + s.height
                      and s.width < 4 * sh.width and s.height < 4 * sh.height
                      and not any(t is not sh and _has_text(t) and s.left <= t.left + t.width / 2 <= s.left + s.width
                                  and s.top <= t.top + t.height / 2 <= s.top + s.height for t in leaves)]
            # a card that also holds its own body text is not the heading's frame (verifier of 4c)
            if sh.shape_type == 1 and _filled(sh):
                frames.append(sh)
            if not frames and not (number and _max_size(sh) >= 40):
                continue
            fr = min(frames, key=lambda s: s.width * s.height) if frames else sh
            twins = [s for s in drawn if s is not fr and abs(s.width - fr.width) <= 2 * EMU_PX
                     and abs(s.height - fr.height) <= 2 * EMU_PX]
            if any(_lines(t) > 1 for tw in twins for t in leaves if t is not sh and _has_text(t)
                   and tw.left <= t.left + t.width / 2 <= tw.left + tw.width
                   and tw.top <= t.top + t.height / 2 <= tw.top + tw.height):
                continue
            ink = preview.label_bbox(lay)
            if ink is None:
                continue
            top = (sh.top - fr.top) / EMU_PX + ink[1]
            bottom = fr.height / EMU_PX - ((sh.top - fr.top) / EMU_PX + ink[3])
            left = (sh.left - fr.left) / EMU_PX + ink[0]
            right = fr.width / EMU_PX - ((sh.left - fr.left) / EMU_PX + ink[2])
            centred = number or all((p._p.find("a:pPr", NS) is not None and p._p.find("a:pPr", NS).get("algn") == "ctr")
                                    for p in sh.text_frame.paragraphs if p.text.strip())
            tol = tol_px if fr.height / EMU_PX >= 80 else min(tol_px, 2)   # a small frame shows even 3 px (creator, 2026-10-27)
            if abs(top - bottom) > tol or (centred and abs(left - right) > tol):
                what = "número" if number else "texto"
                out.append((idx, sh.name, f"{what} «{sh.text_frame.text.strip()[:30]}» no centrado en su forma: arriba {top:.0f} px, "
                            f"abajo {bottom:.0f} px, izquierda {left:.0f} px, derecha {right:.0f} px",
                            ((bottom - top) / 2, (right - left) / 2 if centred else 0.0)))
    return out


def check_marker_alignment(prs, tol_px=2, gap_px=60, max_px=56, badge_px=90):
    """A list marker (bullet, step circle, icon) sits level with the FIRST line of its text: its centre on the centre
    of that line's capitals, from the baseline to the capital height, measured on the real glyphs (creator,
    2026-10-28). A badge with words (a label for the whole row, «Soda» beside its text) sits instead on the middle of
    the whole text, from its first capitals to its last baseline (note 19 of the beta test). Needs use_fonts().
    Returns (slide, name, message, px to move the marker down)."""
    out = []
    for idx, slide in enumerate(prs.slides, 1):
        leaves = list(iter_shapes(slide.shapes))
        texts = [s for s in leaves if _has_text(s) and len(s.text_frame.text.strip()) > 3]
        for mk in leaves:
            if mk.name.startswith("~") or mk.shape_type not in (1, 13):
                continue
            mcx, mcy = mk.left + mk.width / 2, mk.top + mk.height / 2
            words = mk.text_frame.text.strip() if _has_text(mk) else next(
                (t.text_frame.text.strip() for t in texts if t is not mk and mk.left <= t.left + t.width / 2 <= mk.left + mk.width
                 and mk.top <= t.top + t.height / 2 <= mk.top + mk.height and _lines(t) == 1), "")
            badge = len(words) > 3
            if badge and (mk.height > badge_px * EMU_PX or mk.shape_type != 1):
                continue
            if not badge and (mk.width > max_px * EMU_PX or mk.height > max_px * EMU_PX
                              or (_has_text(mk) and len(mk.text_frame.text.strip()) > 3)):
                continue
            right, cy = mk.left + mk.width, mcy
            near = [t for t in texts if 0 <= t.left - right <= gap_px * EMU_PX and t.top <= cy <= t.top + t.height
                    and t.text_frame.text.strip() != words]
            if not near:
                continue
            t = min(near, key=lambda x: x.left - right)
            lay = preview.layout(t._element.find(".//p:txBody", NS), t.width / EMU_PX, t.height / EMU_PX)
            runs = [r for r in (lay["lines"][0]["runs"] if lay["lines"] else []) if r[0].strip()]
            if not runs:
                continue
            if badge:
                band = preview.label_bbox(lay)
                want = t.top / EMU_PX + (band[1] + band[3]) / 2
                what = f"insignia «{words[:20]}» no centrada con el texto de «{t.text_frame.text.strip()[:30]}»"
            else:
                _, size, face, bold = runs[0][:4]
                cap = preview.ink_bbox("H", face, bold, size / 0.75)[1]          # negative: above the baseline
                want = t.top / EMU_PX + lay["lines"][0]["baseline"] + cap / 2
                what = f"marcador no alineado con la primera línea de «{t.text_frame.text.strip()[:30]}»"
            got = cy / EMU_PX
            if abs(got - want) > tol_px:
                out.append((idx, mk.name, f"{what}: {got - want:+.0f} px", want - got))
    return out


def check_arrows_over_text(prs, samples=60):
    """No arrow or connector crosses the visible letters of any text (creator, 2026-10-27). Connectors are named
    «~…» and the overlap check skips them, so they are checked here, along their real path. Needs use_fonts()."""
    out = []
    for idx, slide in enumerate(prs.slides, 1):
        leaves = list(iter_shapes(slide.shapes))
        inks = []
        for t in leaves:
            if not _has_text(t):
                continue
            lay = preview.layout(t._element.find(".//p:txBody", NS), t.width / EMU_PX, t.height / EMU_PX)
            ink = preview.visible_text_bbox(lay)
            if ink:
                x, y = t.left / EMU_PX, t.top / EMU_PX
                inks.append((t, (x + ink[0], y + ink[1], x + ink[2], y + ink[3])))
        for ln in leaves:
            if not hasattr(ln, "begin_x"):
                continue
            x0, y0, x1, y1 = (v / EMU_PX for v in (ln.begin_x, ln.begin_y, ln.end_x, ln.end_y))
            for t, (a, b, c2, d) in inks:
                if any(a + 1 < x0 + (x1 - x0) * k / samples < c2 - 1 and b + 1 < y0 + (y1 - y0) * k / samples < d - 1
                       for k in range(samples + 1)):
                    out.append((idx, f"{ln.name} / {t.name}", "flecha encima del texto «" + t.text_frame.text.strip()[:30] + "»", ""))
    return out


def check_subtitle_air(prs, min_px=10, reach_px=60, max_words=6):
    """A short heading over a figure, a table or a set of boxes keeps air below its letters: never glued to what it
    heads (creator, 2026-10-28). Measured from the bottom of the visible letters. Needs use_fonts()."""
    out = []
    for idx, slide in enumerate(prs.slides, 1):
        leaves = list(iter_shapes(slide.shapes))
        for t in leaves:
            if not _has_text(t) or not 0 < len(t.text_frame.text.split()) <= max_words:
                continue
            lay = preview.layout(t._element.find(".//p:txBody", NS), t.width / EMU_PX, t.height / EMU_PX)
            ink = preview.visible_text_bbox(lay)
            if not ink:
                continue
            bottom, x0, x1 = t.top / EMU_PX + ink[3], t.left / EMU_PX + ink[0], t.left / EMU_PX + ink[2]
            below = [s for s in leaves if s is not t and not s.name.startswith("~") and not _contains(bbox(s), bbox(t))
                     and s.left / EMU_PX < x1 and (s.left + s.width) / EMU_PX > x0
                     and -2 < s.top / EMU_PX - bottom < reach_px and s.top > t.top]
            if below:
                gap = min(s.top / EMU_PX for s in below) - bottom
                if gap < min_px:
                    out.append((idx, t.name, f"subtítulo «{t.text_frame.text.strip()[:30]}» sin aire abajo: {gap:.0f} px", ""))
    return out


def check_flow_order(prs):
    """The animation follows the flow (creator, 2026-10-28): each arrow enters after the box it leaves and before the
    box it points to, and an arrow between animated boxes is animated too (every element on its own)."""
    out = []
    for idx, slide in enumerate(prs.slides, 1):
        seq = slide._element.find(".//p:cTn[@nodeType='mainSeq']", NS)
        order = []
        for e in (seq.iter("{%s}spTgt" % NS["p"]) if seq is not None else []):
            if e.get("spid") not in order:
                order.append(e.get("spid"))
        if not order:
            continue
        tops = list(slide.shapes)
        boxes = [s for s in tops if not hasattr(s, "begin_x")]

        def at(x, y):
            hit = [s for s in boxes if s.left <= x <= s.left + s.width and s.top <= y <= s.top + s.height]
            return min(hit, key=lambda s: s.width * s.height) if hit else None
        for ln in tops:
            if not hasattr(ln, "begin_x"):
                continue
            src, dst = at(ln.begin_x, ln.begin_y), at(ln.end_x, ln.end_y)
            pos = {str(s.shape_id): order.index(str(s.shape_id)) for s in (ln, src, dst) if s is not None and str(s.shape_id) in order}
            me = pos.get(str(ln.shape_id))
            ends = [pos.get(str(s.shape_id)) for s in (src, dst) if s is not None]
            if me is None:
                if any(v is not None for v in ends):
                    out.append((idx, ln.name, "flecha sin animación propia entre elementos animados", ""))
                continue
            if src is not None and pos.get(str(src.shape_id)) is not None and pos[str(src.shape_id)] > me:
                out.append((idx, ln.name, f"la flecha entra antes que «{src.name}», de donde sale", ""))
            if dst is not None and pos.get(str(dst.shape_id)) is not None and pos[str(dst.shape_id)] < me:
                out.append((idx, ln.name, f"la flecha entra después de «{dst.name}», a donde apunta", ""))
    return out


def check_block_motion(prs):
    """Every element on its own animation (creator, 2026-10-28: «animar cada elemento individualmente»): an animated
    group must not hold an arrow between two of its boxes, nor two or more boxes of the same size with their text side
    by side (steps). A composite element (a number, its name and its text; a rule over its text; labels inside a card;
    a chart's axes) is one element."""
    out = []
    for idx, slide in enumerate(prs.slides, 1):
        seq = slide._element.find(".//p:cTn[@nodeType='mainSeq']", NS)
        animated = {e.get("spid") for e in seq.iter("{%s}spTgt" % NS["p"])} if seq is not None else set()
        for g in slide.shapes:
            if g.shape_type != 6 or str(g.shape_id) not in animated or g.name.startswith("Foto:"):
                continue
            leaves = list(iter_shapes(g.shapes))
            texts = [bbox(sh) for sh in leaves if _has_text(sh)]
            framed = [sh for sh in leaves if sh.shape_type == 1 and not hasattr(sh, "begin_x")
                      and (_has_text(sh) or any(_contains(bbox(sh), t) for t in texts))]
            framed = [sh for sh in framed if not any(o is not sh and o.width * o.height > sh.width * sh.height
                                                     and _contains(bbox(o), bbox(sh)) for o in leaves)]

            def near(x, y, gap=24 * EMU_PX):     # the box an arrow's end touches (arrows stop short of their boxes)
                return next((i for i, sh in enumerate(framed) if sh.left - gap <= x <= sh.left + sh.width + gap
                             and sh.top - gap <= y <= sh.top + sh.height + gap), None)

            def links(ln):
                a, b = near(ln.begin_x, ln.begin_y), near(ln.end_x, ln.end_y)
                return a is not None and b is not None and a != b
            arrows = [sh for sh in leaves if hasattr(sh, "begin_x") and links(sh)]
            sizes = {}
            for sh in framed:
                key = next((k for k in sizes if abs(k[0] - sh.width) <= 2 * EMU_PX and abs(k[1] - sh.height) <= 2 * EMU_PX),
                           (sh.width, sh.height))
                sizes.setdefault(key, []).append(sh)
            repeated = max((len(v) for v in sizes.values()), default=0)
            n = len(arrows) + (repeated if repeated > 1 else 0)
            if arrows or repeated > 1:
                out.append((idx, g.name, f"{max(n, 2)} elementos entran juntos, con una sola animación", ""))
    return out


def check_intro_alone(prs):
    """Never the title and intro alone (animation-and-review.md, «Never leave the title and intro alone»): when the last
    automatic element is a text ending in «:», what it announces (a table's heading and first row, the first card, the
    diagram) enters automatically too, not on a click."""
    out = []
    for idx, slide in enumerate(prs.slides, 1):
        seq = slide._element.find(".//p:cTn[@nodeType='mainSeq']", NS)
        if seq is None:
            continue
        pars = seq.find("p:childTnLst", NS).findall("p:par", NS)
        auto = [p for p in pars if p.find("p:cTn/p:stCondLst/p:cond[@evt='onBegin']", NS) is not None]
        if not auto or len(pars) == len(auto):
            continue
        ids = [e.get("spid") for e in auto[-1].iter("{%s}spTgt" % NS["p"])]
        last = next((sh for sh in slide.shapes if ids and str(sh.shape_id) == ids[-1]), None)
        if last is not None and _has_text(last) and last.text_frame.text.strip().endswith(":"):
            out.append((idx, last.name, "la introducción termina en «:» y lo que anuncia espera un clic", ""))
    return out


def _groups(slide):
    """The build of a slide as groups in playing order: (trigger, [(spid, start ms, duration ms)]), trigger «auto»
    for the opening that starts with the slide and «click» for each click group."""
    seq = slide._element.find(".//p:cTn[@nodeType='mainSeq']", NS)
    if seq is None or seq.find("p:childTnLst", NS) is None:
        return []
    out = []
    for par in seq.find("p:childTnLst", NS).findall("p:par", NS):
        trig = "auto" if par.find("p:cTn/p:stCondLst/p:cond[@evt='onBegin']", NS) is not None else "click"
        effects = []
        inner = par.find("p:cTn/p:childTnLst", NS)
        for child in (inner.findall("p:par", NS) if inner is not None else []):
            cond = child.find("p:cTn/p:stCondLst/p:cond", NS)
            start = int(cond.get("delay", "0")) if cond is not None and cond.get("delay", "0").isdigit() else 0
            durs = [int(c.get("dur")) for c in child.iter("{%s}cTn" % NS["p"]) if (c.get("dur") or "").isdigit()]
            for t in child.iter("{%s}spTgt" % NS["p"]):
                if not effects or effects[-1][0] != t.get("spid"):
                    effects.append((t.get("spid"), start, max(durs, default=0)))
        out.append((trig, effects))
    return out


def _visible(sh):
    """A shape the audience sees: text, a picture, a filled or outlined shape, a line, a table or chart, a group."""
    if sh.shape_type in (6, 13) or hasattr(sh, "begin_x") or getattr(sh, "has_table", False) \
            or getattr(sh, "has_chart", False) or _has_text(sh):
        return True
    el = sh._element
    sp = el.find(".//p:spPr", {"p": "http://schemas.openxmlformats.org/presentationml/2006/main"})
    if sp is None:
        return False
    a = "{%s}" % NS["a"]
    fill = sp.find(a + "solidFill") is not None or sp.find(a + "gradFill") is not None or sp.find(a + "blipFill") is not None
    ln = sp.find(a + "ln")
    line = ln is not None and ln.find(a + "noFill") is None and (ln.find(a + "solidFill") is not None)
    return fill or line


def check_unanimated(prs):
    """Every element is animated (animation-and-review.md; creator, 2026-11-02: «ninguna forma visible puede quedar sin
    animación (ni suelta ni dentro de un grupo animado)»): every visible shape on the slide, or the group holding it,
    has an entrance."""
    out = []
    for idx, slide in enumerate(prs.slides, 1):
        animated = {spid for _, effects in _groups(slide) for spid, _, _ in effects}
        for sh in slide.shapes:
            if _visible(sh) and str(sh.shape_id) not in animated:
                out.append((idx, sh.name, "forma visible sin animación", ""))
    return out


# The planned way in of each listed element (pptx_engine.plan_of, grupo4 4b): an extension on its cNvPr, holding one
# element with the word (an extension is never empty in the file format). The
# first shape of a step carries the step's word; the other shapes of the same step (a timeline's dot, date and label)
# carry «parte»: they follow it in its group, and they still count as siblings of their own step.
PLAN_NS = "urn:profe-nakama:plan"
STEP_URIS = {"auto": "{5C1D7E2A-3B4F-4A6E-8D9C-1F2E3A4B5C61}", "clic": "{5C1D7E2A-3B4F-4A6E-8D9C-1F2E3A4B5C62}",
             "tras": "{5C1D7E2A-3B4F-4A6E-8D9C-1F2E3A4B5C63}", "parte": "{5C1D7E2A-3B4F-4A6E-8D9C-1F2E3A4B5C64}"}


def _cnvpr(el):
    return next(iter(el.iterfind("./*/{%s}cNvPr" % NS["p"])), None)


def mark_step(el, word):
    """Mark a top-level shape element with its planned way in («auto», «clic», «tras» or «parte»)."""
    from lxml import etree
    c = _cnvpr(el)
    if c is None:
        return
    ext_list = c.find("{%s}extLst" % NS["a"])
    if ext_list is None:
        ext_list = etree.SubElement(c, "{%s}extLst" % NS["a"])
    for ext in list(ext_list):
        if ext.get("uri") in STEP_URIS.values():
            ext_list.remove(ext)
    ext = etree.SubElement(ext_list, "{%s}ext" % NS["a"], uri=STEP_URIS[word])
    etree.SubElement(ext, "{%s}paso" % PLAN_NS, nsmap={"pn": PLAN_NS}).text = word


def step_mark(sh):
    """The planned way in of a top-level shape, or None for a shape the plan does not list."""
    c = _cnvpr(sh._element)
    uris = {v: k for k, v in STEP_URIS.items()}
    if c is None:
        return None
    return next((uris[e.get("uri")] for e in c.iterfind("{%s}extLst/{%s}ext" % (NS["a"], NS["a"])) if e.get("uri") in uris),
                None)


def check_build_plan(prs):
    """The build follows the slide's plan (creator, 2026-12-05, grupo4 4b point 8; notas 14, 48, 52 and 57: «el plan dice
    qué entra, en qué orden y con qué disparo, el motor lo arma y un control lo compara»): an «auto» element enters on
    slide entry, a «clic» one starts its own click, and a «tras» one follows the element before it in the same group.
    A shape the plan does not list is never judged here: the engine refuses an unlisted text in a click while building
    (way out eanim), so an unlisted shape on a delivered slide is the teacher's own, and what the teacher adds is
    approved («Lo que haga el docente se da por aprobado»)."""
    out = []
    for idx, slide in enumerate(prs.slides, 1):
        marks = {str(sh.shape_id): step_mark(sh) for sh in slide.shapes}
        if not any(marks.values()):
            continue   # a slide built without a plan (the teacher's, an earlier version's)
        by_id = {str(sh.shape_id): sh for sh in slide.shapes}
        for g, (trig, effects) in enumerate(_groups(slide)):
            for j, (spid, _, _) in enumerate(effects):
                word, sh = marks.get(spid), by_id.get(spid)
                if sh is None:
                    continue
                name = sh.name
                if word == "auto" and trig != "auto":
                    out.append((idx, name, "el plan la hace entrar sola al empezar y entra con un clic", ""))
                elif word == "clic" and not (trig == "click" and j == 0):
                    out.append((idx, name, "el plan le da su propio clic y no lo tiene", ""))
                elif word in ("tras", "parte") and j == 0:
                    out.append((idx, name, "el plan la hace entrar sola tras la anterior y pide un clic propio", ""))
    return out


def _step_of(slide):
    """spid → index of its group (0 = the automatic opening when there is one)."""
    return {spid: k for k, (_, effects) in enumerate(_groups(slide)) for spid, _, _ in effects}


def _nearest_box(boxes, x, y, reach=40 * EMU_PX, skip=None, towards=None):
    """The box an arrow's end touches: the nearest edge within reach (arrows stop short of their boxes); with towards
    (the arrow's direction), the box straight ahead wins over one beside the tip."""
    def score(s):
        px, py = min(max(x, s.left), s.left + s.width), min(max(y, s.top), s.top + s.height)
        d = ((px - x) ** 2 + (py - y) ** 2) ** 0.5
        if towards is None or d == 0:
            return d
        n = (towards[0] ** 2 + towards[1] ** 2) ** 0.5 or 1
        cos = ((px - x) * towards[0] + (py - y) * towards[1]) / (d * n)
        return d / cos if cos > 0.3 else None
    cands = [(score(s), s) for s in boxes if s is not skip]
    cands = [c for c in cands if c[0] is not None and c[0] <= 2 * reach]
    return min(cands, key=lambda c: c[0])[1] if cands else None


def check_connector_step(prs):
    """A connector enters in the same step as the element it leads to (creator, 2026-11-02: «cada conector entra en el
    mismo paso que el elemento al que lleva»). An arrow back to an element already on screen (the one that closes a
    cycle) enters with the element it leaves."""
    out = []
    for idx, slide in enumerate(prs.slides, 1):
        step = _step_of(slide)
        if not step:
            continue
        boxes = [s for s in slide.shapes if not hasattr(s, "begin_x") and str(s.shape_id) in step]
        for ln in slide.shapes:
            me = step.get(str(ln.shape_id))
            if not hasattr(ln, "begin_x") or me is None:
                continue
            src = _nearest_box(boxes, ln.begin_x, ln.begin_y)
            dst = _nearest_box(boxes, ln.end_x, ln.end_y, skip=src,
                               towards=(ln.end_x - ln.begin_x, ln.end_y - ln.begin_y))
            if dst is None:
                continue
            d, s_ = step[str(dst.shape_id)], step.get(str(src.shape_id)) if src is not None else None
            if me != d and not (s_ is not None and d < s_ and me == s_):
                out.append((idx, ln.name, f"el conector entra en otro paso que «{dst.name}», a donde lleva", ""))
    return out


def _segment_hits(box, x1, y1, x2, y2, inset=4 * EMU_PX):
    """Whether the segment crosses the inside of the box (shrunk by inset)."""
    l, t, r, b = box.left + inset, box.top + inset, box.left + box.width - inset, box.top + box.height - inset
    if r <= l or b <= t:
        return False
    for k in range(1, 20):
        x, y = x1 + (x2 - x1) * k / 20, y1 + (y2 - y1) * k / 20
        if l <= x <= r and t <= y <= b:
            return True
    return False


def check_hub_first(prs, length_tol=0.15):
    """A scheme around a centre (creator, 2026-12-05, grupo4 4b point 5; nota 48: «el centro debería ser lo primero que se
    anima, y de inmediado la primera card» and «lineas de diferentes tamaños … Sacá las lineas»): the centre, a shape
    three or more lines join to shapes all around it, enters before every shape it joins, and its lines are all of one
    length. Around it means no half of the slide around the centre is left empty of its shapes (the widest gap between
    their directions is at most a half turn): a result the inputs converge on from one side, or the root of a tree,
    is not a centre. Only slides built from a plan are judged: a slide made before plans is kept as it is."""
    import math
    out = []
    for idx, slide in enumerate(prs.slides, 1):
        when = {spid: (g, start) for g, (_, effects) in enumerate(_groups(slide)) for spid, start, _ in effects}
        if not when or not any(step_mark(sh) for sh in slide.shapes):
            continue
        boxes = [s for s in slide.shapes if not hasattr(s, "begin_x") and s.shape_type != 13 and s.width * s.height > 0]
        joins = {}
        for ln in slide.shapes:
            if not hasattr(ln, "begin_x"):
                continue
            a = _nearest_box(boxes, ln.begin_x, ln.begin_y)
            b = _nearest_box(boxes, ln.end_x, ln.end_y, skip=a)
            if a is None or b is None:
                continue
            length = ((ln.end_x - ln.begin_x) ** 2 + (ln.end_y - ln.begin_y) ** 2) ** 0.5
            for hub, other in ((a, b), (b, a)):
                joins.setdefault(hub.shape_id, []).append((other, length))
        by_id = {s.shape_id: s for s in boxes}
        for hid, linked in joins.items():
            if len(linked) < 3:
                continue
            hub = by_id[hid]
            cx, cy = hub.left + hub.width / 2, hub.top + hub.height / 2
            turns = sorted(math.atan2(o.top + o.height / 2 - cy, o.left + o.width / 2 - cx) for o, _ in linked)
            gaps = [b - a for a, b in zip(turns, turns[1:])] + [turns[0] + 2 * math.pi - turns[-1]]
            if max(gaps) > math.pi * 1.06:
                continue   # not surrounded: a convergence or a tree, not a centre
            mine = when.get(str(hid))
            earlier = [o for o, _ in linked if mine is not None and str(o.shape_id) in when and when[str(o.shape_id)] < mine]
            if earlier:
                first = min(earlier, key=lambda o: when[str(o.shape_id)])
                out.append((idx, hub.name, f"el centro entra después de «{first.name}»: entra primero, y enseguida la "
                                           "primera tarjeta", ""))
            lengths = [n for _, n in linked]
            if min(lengths) > 0 and max(lengths) / min(lengths) > 1 + length_tol:
                out.append((idx, hub.name, "las líneas hacia el centro son de distinto largo: iguales, o ninguna", ""))
    return out


def check_cycle_arrows(prs, spread_tol=0.6, gap_tol_px=8, min_px=28):
    """The arrows of a cycle are geometric: from edge to edge with the same gap to their boxes, never across another box,
    and the boxes are spread evenly round the cycle, so no arrow is much shorter than another (note 20 of the beta
    test; small differences from the direction are fine: the shortest is at least `spread_tol` of the longest), and
    none shorter than `min_px`. A cycle is three or more arrows that link boxes so that each box is left by one arrow
    and reached by another."""
    out = []
    for idx, slide in enumerate(prs.slides, 1):
        boxes = [s for s in slide.shapes if not hasattr(s, "begin_x") and s.shape_type != 13 and s.width * s.height > 0]
        links = []
        for ln in slide.shapes:
            if not hasattr(ln, "begin_x"):
                continue
            src = _nearest_box(boxes, ln.begin_x, ln.begin_y)
            dst = _nearest_box(boxes, ln.end_x, ln.end_y, skip=src, towards=(ln.end_x - ln.begin_x, ln.end_y - ln.begin_y))
            if src is not None and dst is not None:
                links.append((ln, src, dst))
        srcs, dsts = [l[1] for l in links], [l[2] for l in links]
        cyc = [l for l in links if l[1] in dsts and l[2] in srcs]
        if len(cyc) < 3:
            continue
        lengths = [((l[0].end_x - l[0].begin_x) ** 2 + (l[0].end_y - l[0].begin_y) ** 2) ** 0.5 for l in cyc]
        if max(lengths) and min(lengths) / max(lengths) < spread_tol:
            out.append((idx, cyc[lengths.index(min(lengths))][0].name, "los recuadros del ciclo no están repartidos parejo: "
                        "una flecha es mucho más corta que otra", ""))
        if min(lengths) / EMU_PX < min_px - 1:
            out.append((idx, cyc[lengths.index(min(lengths))][0].name, f"flecha del ciclo de menos de {min_px} px", ""))

        def gap(box, x, y):
            dx = max(box.left - x, 0, x - (box.left + box.width))
            dy = max(box.top - y, 0, y - (box.top + box.height))
            return (dx * dx + dy * dy) ** 0.5 / EMU_PX
        gaps = [g for ln, s_, d_ in cyc for g in (gap(s_, ln.begin_x, ln.begin_y), gap(d_, ln.end_x, ln.end_y))]
        if max(gaps) - min(gaps) > gap_tol_px:
            out.append((idx, cyc[0][0].name, "las flechas del ciclo no dejan la misma separación con sus recuadros", ""))
        for ln, s_, d_ in cyc:
            for other in boxes:
                if other not in (s_, d_) and _has_text(other) and _segment_hits(other, ln.begin_x, ln.begin_y, ln.end_x, ln.end_y):
                    out.append((idx, ln.name, f"la flecha del ciclo cruza «{other.name}»", ""))
    return out


# PowerPoint's own clip-art shapes, never a card, chip or figure of an approved design (note 18 of the beta test: two
# «Se indica» boxes drawn as speech bubbles, «figuras mal hechas, mejor usa cards normales»).
FOREIGN_SHAPES = re.compile(r"Callout|^wedge|Seal|[rR]ibbon|[sS]croll|smileyFace|heart|lightningBolt|[wW]ave$")


def check_foreign_shapes(prs):
    """The slides use only the shapes of the approved design (its cards, chips, figures, the engine's arrows): never a
    speech bubble, an explosion, a ribbon or another of PowerPoint's clip-art shapes."""
    out = []
    for idx, slide in enumerate(prs.slides, 1):
        for sh in iter_shapes(slide.shapes):
            geom = sh._element.find(".//a:prstGeom", NS)
            if geom is not None and FOREIGN_SHAPES.search(geom.get("prst", "")):
                out.append((idx, sh.name, f"forma «{geom.get('prst')}» de PowerPoint, que no es del diseño: use una "
                                          "tarjeta del diseño", ""))
    return out


def check_arrow_pairs(prs, tol_px=2):
    """An arrow between sibling cards means that one comes after the other: in a row (or a column) of three or more
    sibling cards, either every neighbour is joined to the next or none is (note 48 of the beta test: «por qué unas
    cards tienen flecha y las otras no? quiere decir que para abrir un local es secuencial y lo otro no?»)."""
    out = []
    tol = tol_px * EMU_PX
    for idx, slide in enumerate(prs.slides, 1):
        leaves = list(iter_shapes(slide.shapes))
        cards = [s for s in leaves if s.shape_type == 1 and not s.name.startswith("~") and _filled(s)
                 and s.width > 60 * EMU_PX and s.height > 40 * EMU_PX]
        links = set()
        for ln in leaves:
            if not hasattr(ln, "begin_x"):
                continue
            a = _nearest_box(cards, ln.begin_x, ln.begin_y)
            b = _nearest_box(cards, ln.end_x, ln.end_y, skip=a, towards=(ln.end_x - ln.begin_x, ln.end_y - ln.begin_y))
            if a is not None and b is not None:
                links.add(frozenset((id(a), id(b))))
        seen = set()
        for c0 in cards:
            for axis in ("row", "column"):
                same = [s for s in cards if abs(s.width - c0.width) <= tol and abs(s.height - c0.height) <= tol
                        and (abs(s.top - c0.top) <= tol if axis == "row" else abs(s.left - c0.left) <= tol)]
                key = (axis, frozenset(id(s) for s in same))
                if len(same) < 3 or key in seen:
                    continue
                seen.add(key)
                same.sort(key=lambda s: s.left if axis == "row" else s.top)
                joined = [frozenset((id(x), id(y))) in links for x, y in zip(same, same[1:])]
                if any(joined) and not all(joined):
                    loose = same[joined.index(False)]
                    out.append((idx, loose.name, "flechas entre unas tarjetas hermanas y entre otras no: una flecha dice que "
                                                 "una va después de la otra; únalas todas o ninguna", ""))
    return out


def check_chain_pause(prs, gap_ms=0):
    """An automatic chain is never «all at once» (creator, 2026-11-02; 2026-12-06: «solamente permito las animaciones con
    ENTER o las animaciones UNA DESPUÉS DE LA OTRA»): inside a group, each element starts once the previous one has
    finished entering, with no pause added."""
    out = []
    names = {}
    for idx, slide in enumerate(prs.slides, 1):
        names = {str(s.shape_id): s.name for s in iter_shapes(slide.shapes)}
        for _, effects in _groups(slide):
            for (a, sa, da), (b, sb, _) in zip(effects, effects[1:]):
                if sb - sa < da + gap_ms:
                    out.append((idx, names.get(b, b), f"entra {sb - sa} ms después del anterior, antes de que "
                                                      f"termine de entrar (mínimo {da + gap_ms} ms)", ""))
    return out


def _siblings(shapes, min_words=4):
    """Sets of sibling text boxes: shapes of the same size (±2 px) holding a text of more than a few words."""
    groups = []
    for sh in shapes:
        if not _has_text(sh) or len(sh.text_frame.text.split()) < min_words or sh.name.startswith("Título"):
            continue
        g = next((g for g in groups if abs(g[0].width - sh.width) <= 2 * EMU_PX and abs(g[0].height - sh.height) <= 2 * EMU_PX), None)
        if g is None:
            groups.append([sh])
        else:
            g.append(sh)
    return [g for g in groups if len(g) > 1]


def _top_of(slide):
    """id of every shape → id of the top-level shape that holds it (itself, or its group)."""
    out = {}
    for top in slide.shapes:
        for sh in ([top] + (list(iter_shapes(top.shapes)) if top.shape_type == 6 else [])):
            out[str(sh.shape_id)] = str(top.shape_id)
    return out


def check_siblings_per_click(prs):
    """Click or chain, one criterion (animation-and-review.md; creator, 2026-12-05, grupo4 4b, replacing 2026-11-02): each
    new idea enters on its own, so two sibling boxes with text never share a step: not a click, and not the slide's entry
    either (nota 57: «entran "preparación" y "escucha activa" de entrada»). A sibling the plan chains («tras»: the
    practice after its error, the next chip) depends on the one before and may follow it in the same group."""
    out = []
    for idx, slide in enumerate(prs.slides, 1):
        groups = _groups(slide)
        if not groups:
            continue
        top, step = _top_of(slide), _step_of(slide)
        by_id = {str(x.shape_id): x for x in slide.shapes}
        # the plan word of each shape's step: a «parte» (a shape after the first of its step, e.g. the card after its
        # arrow) takes the word of the step it belongs to
        step_word = {}
        for _, effects in groups:
            current = None
            for spid, _, _ in effects:
                mark = step_mark(by_id[spid]) if spid in by_id else None
                current = current if mark == "parte" else mark
                step_word[spid] = current
        for sibs in _siblings(list(iter_shapes(slide.shapes))):
            seen = {}
            for sh in sibs:
                tid = top.get(str(sh.shape_id))
                k = step.get(tid)
                word = step_word.get(tid)
                if k is None or word == "tras" or (groups[k][0] == "auto" and word is None):
                    continue
                if k in seen and tid != top[str(seen[k].shape_id)]:
                    where = "al entrar a la diapositiva" if groups[k][0] == "auto" else "en el mismo clic"
                    out.append((idx, sh.name, f"entra {where} que «{seen[k].name}»: cada idea nueva va en su clic", ""))
                seen.setdefault(k, sh)
    return out


def check_note_in_series(prs):
    """Side notes go right after the text they complement or at the end, never in the middle of a series (creator,
    2026-11-02). A series is three or more top-level shapes of the same size, each on its own step; a note is a click
    step between two of them whose shapes are all of another width and carry text."""
    out = []
    for idx, slide in enumerate(prs.slides, 1):
        groups = _groups(slide)
        if not groups:
            continue
        step = _step_of(slide)
        tops = [sh for sh in slide.shapes if str(sh.shape_id) in step and not hasattr(sh, "begin_x")]
        sizes = []
        for sh in tops:
            if not any(abs(w - sh.width) <= 2 * EMU_PX and abs(h - sh.height) <= 2 * EMU_PX for w, h in sizes):
                sizes.append((sh.width, sh.height))
        by_id = {str(sh.shape_id): sh for sh in slide.shapes}
        for w, h in sizes:
            series = [sh for sh in tops if abs(sh.width - w) <= 2 * EMU_PX and abs(sh.height - h) <= 2 * EMU_PX]
            ks = sorted({step[str(sh.shape_id)] for sh in series})
            if len(series) < 3 or len(ks) < 3:
                continue
            for k in range(ks[0] + 1, ks[-1]):
                if k in ks or groups[k][0] != "click":
                    continue
                shapes = [by_id[e[0]] for e in groups[k][1] if e[0] in by_id and not hasattr(by_id[e[0]], "begin_x")]
                if shapes and all(abs(sh.width - w) > 2 * EMU_PX and abs(sh.height - h) > 2 * EMU_PX for sh in shapes) \
                        and any(_has_text(x) for sh in shapes for x in ([sh] + (list(iter_shapes(sh.shapes)) if sh.shape_type == 6 else []))):
                    out.append((idx, shapes[0].name, "una nota interrumpe la serie: va después del texto que "
                                                     "complementa o al final", ""))
    return out


def _listed_items(text, max_words=5):
    """How many items a sentence lists («a, b, c y d»): short comma-separated parts closed by «y», «e», «o» or «u»."""
    most = 0
    text = text_forms.fold(text)   # capitals, accents and every kind of space read the same
    for sentence in re.split(r"[.;:!?]", text):
        parts = [x.strip() for x in sentence.split(",")]
        if len(parts) > 2 and re.match(r"(?:y|e|o|u)\s", parts[-1]):   # «a, b, c, y d»: the comma before «y»
            parts[-2:] = [parts[-2] + " " + parts[-1]]
        tail = re.split(r"\s+(?:y|e|o|u)\s+", parts[-1])
        if len(parts) < 2 or len(tail) != 2 or any(re.search(r"\s(?:y|e|o|u)$", x) for x in parts[:-1]):
            continue
        items = [x for x in tail if x]
        for part in reversed(parts[:-1]):
            if not part or len(part.split()) > max_words:
                break
            items.append(part)
        if all(len(x.split()) <= max_words for x in tail):
            most = max(most, len(items))
    return most


def check_listed_items(prs):
    """Up to three items, in the text (slide-design.md): a paragraph that lists more than three items shows them in
    another form (chips, cards or another resource of the design system)."""
    out = []
    for idx, slide in enumerate(prs.slides, 1):
        for sh in _texts(slide):
            for p in sh.text_frame.paragraphs:
                n = _listed_items("".join(r.text for r in p.runs))
                if n > 3:
                    out.append((idx, sh.name, f"un párrafo enumera {n} elementos: más de tres van en otra forma "
                                              "(chips, tarjetas u otro recurso)", ""))
    return out


OFFICE_HIGHLIGHTS = {"FFFF00", "00FFFF", "FF00FF", "00FF00", "0000FF", "FF0000", "000080", "008080", "008000",
                     "800080", "800000", "808000", "808080", "C0C0C0", "000000"}


def check_highlight(prs):
    """Emphasis in the text (slide-design.md): a highlighter uses only colours of the design system, the ones the deck
    paints with elsewhere; Office's own highlighter colours (yellow, cyan, magenta and the rest) never."""
    a = NS["a"]
    paint = {c.get("val", "").upper() for slide in prs.slides
             for c in slide._element.iterfind(".//{%s}solidFill/{%s}srgbClr" % (a, a))}
    out = []
    for idx, slide in enumerate(prs.slides, 1):
        for sh in _texts(slide):
            for hl in sh._element.iterfind(".//{%s}highlight" % a):
                clr = hl.find("{%s}srgbClr" % a)
                val = clr.get("val", "").upper() if clr is not None else ""
                if not val or val in OFFICE_HIGHLIGHTS or val not in paint:
                    out.append((idx, sh.name, f"resaltado con un color que no es de la paleta ({val or 'de Office'})", ""))
    return out


def _italic(run):
    rpr = run._r.find("a:rPr", NS)
    latin = rpr.find("a:latin", NS) if rpr is not None else None
    return (rpr is not None and rpr.get("i") == "1") or (latin is not None and "italic" in latin.get("typeface", "").lower())


def check_long_italic(prs, title_words=6):
    """Italics, short (slide-design.md): an italic text takes one line at most; never a paragraph of two or more lines
    in italics, which does not read well on a slide. A title or subtitle (up to six words) may set itself apart."""
    out = []
    for idx, slide in enumerate(prs.slides, 1):
        for sh in _texts(slide):
            l, _t, r, _b = _insets(sh.text_frame)
            width = _emu_pt(sh.width - l - r)
            for p in sh.text_frame.paragraphs:
                chars = lambda runs: sum(len(x.text.strip()) for x in runs)
                if chars([x for x in p.runs if _italic(x)]) * 2 <= chars(p.runs) or len(p.text.split()) <= title_words:
                    continue
                lines = wrap_count(paragraph_runs(p), width)
                if lines > 1:
                    out.append((idx, sh.name, f"párrafo en cursiva de {lines} líneas: la cursiva ocupa una línea como máximo",
                                p.text[:40]))
    return out


def slide_resources(slide):
    """The resources a slide declared when it was built (pptx_engine «recursos»), or None for a slide without them
    (one the teacher added, or an older deck)."""
    name = slide._element.find("p:cSld", NS).get("name", "")
    if not name.startswith("recursos: "):
        return None
    return [r for r in name[len("recursos: "):].split("; ") if r]


def check_resource_rotation(prs):
    """Resources rotate (slide-design.md): no resource repeats on consecutive slides (text aside); cards and chips
    never repeat the design they used last; after a slide with chips, the next two chip candidates take another form."""
    out, last_design, since_chips = [], {}, None
    prev = None
    for idx, slide in enumerate(prs.slides, 1):
        res = slide_resources(slide)
        if res is None:
            prev = None
            continue
        kinds = {r.split(":")[0] for r in res} - {"candidato", "ra", "fondo"}
        if prev is not None:
            for kind in sorted(kinds & prev):
                out.append((idx, "", f"repite {kind} de la diapositiva anterior", ""))
        prev = kinds
        for r in res:
            kind, _, design = r.partition(":")
            if kind in ("tarjetas", "chips"):
                if last_design.get(kind) == design:
                    out.append((idx, "", f"{kind} con el mismo diseño que la última vez ({design})", ""))
                last_design[kind] = design
        if "chips" in kinds or "candidato" in res:
            if "chips" in kinds and since_chips is not None and since_chips < 2:
                out.append((idx, "", "chips otra vez antes de dos candidatos mostrados de otra forma", ""))
            since_chips = 0 if "chips" in kinds else (None if since_chips is None else since_chips + 1)
    return out


def check_outcome_variety(prs):
    """Each learning outcome (slide-design.md, «Each outcome, varied»): at least one content slide with an image and
    one with the inverted background. Judged on the slides that recorded their outcome («ra:N»)."""
    seen = {}
    for slide in prs.slides:
        res = slide_resources(slide) or []
        ra = next((r.split(":", 1)[1] for r in res if r.startswith("ra:")), None)
        if ra is not None:
            seen.setdefault(ra, set()).update(r.split(":")[0] if r.startswith("imagen") else r for r in res)
    out = []
    for ra, res in seen.items():
        if "imagen" not in res:
            out.append((ra, f"RA{ra}", "ninguna diapositiva con imagen", ""))
        if "fondo:invertido" not in res:
            out.append((ra, f"RA{ra}", "ninguna diapositiva con el fondo invertido", ""))
    return out


def _slide_words(slide, tables=True):
    """Words on the slide without its title; with tables=False, the words outside the tables."""
    boxes = _table_boxes(slide)
    n = 0
    for sh in iter_shapes(slide.shapes):
        if getattr(sh, "has_table", False):
            n += sum(len(cell.text.split()) for row in sh.table.rows for cell in row.cells) if tables else 0
        elif sh.has_text_frame and not sh.name.startswith("Título"):
            if tables or not any(_inside(b, bbox(sh)) for b in boxes):
                n += len(sh.text_frame.text.split())
    return n


def check_text_load(prs, max_words=90):
    """Text per slide (slide-design.md): at most 90 words on a slide, its title aside; a ceiling, never a target
    (creator, nota 32)."""
    return [(idx, "", f"{n} palabras sin contar el título: máximo {max_words}", "")
            for idx, slide in enumerate(prs.slides, 1) if (n := _slide_words(slide)) > max_words]


def check_text_beside_table(prs, half=40):
    """Text per slide: when the text already takes half the slide (40 words), no table goes beside it,
    unless a table of one row; the content goes in two slides."""
    out = []
    for idx, slide in enumerate(prs.slides, 1):
        native = [sh for sh in iter_shapes(slide.shapes) if getattr(sh, "has_table", False) and len(sh.table.rows) > 2]
        if (native or _cells(slide)) and (n := _slide_words(slide, tables=False)) >= half:
            out.append((idx, "", f"{n} palabras de texto y una tabla: va en dos diapositivas", ""))
    return out


def check_content_size(prs, min_pt=20, min_words=15):
    """One size for the content (slide-design.md): every content paragraph (15 words or more, outside titles and
    shapes named «Nota…») takes the same size through the deck, never under 20 pt."""
    paras = []
    for idx, slide in enumerate(prs.slides, 1):
        for sh in iter_shapes(slide.shapes):
            if not sh.has_text_frame or sh.name.startswith(("Título", "Nota")):
                continue
            for p in sh.text_frame.paragraphs:
                runs = [r for r in paragraph_runs(p) if r[0].strip()]
                if runs and len(" ".join(r[0] for r in runs).split()) >= min_words:
                    paras.append((idx, sh.name, max(r[1] for r in runs), runs[0][0][:30]))
    sizes = [z for _i, _n, z, _t in paras if z >= min_pt]
    usual = max(set(sizes), key=lambda z: (sizes.count(z), z)) if sizes else None
    out = []
    for idx, name, z, t in paras:
        if z < min_pt:
            out.append((idx, name, f"texto de contenido a {z:g} pt: mínimo {min_pt}", t))
        elif z != usual:
            out.append((idx, name, f"texto de contenido a {z:g} pt; el resto va a {usual:g} pt", t))
    return out


def _table_boxes(slide):
    """The boxes (left, top, right, bottom) of the slide's tables: native ones and shape-built ones (_cells)."""
    boxes = [bbox(sh) for sh in iter_shapes(slide.shapes) if getattr(sh, "has_table", False)]
    cells = [sh for col in _cells(slide) for sh in col]
    if cells:
        boxes.append((min(s.left for s in cells), min(s.top for s in cells),
                      max(s.left + s.width for s in cells), max(s.top + s.height for s in cells)))
    return boxes


def check_table_text(prs, max_lines=2, max_words=60):
    """Tables, without abuse (slide-design.md): every cell takes two lines at most and the whole table holds about
    60 words at most, headings included; otherwise the content goes in another component."""
    out = []
    for idx, slide in enumerate(prs.slides, 1):
        for box in _table_boxes(slide):
            frames = []
            for sh in iter_shapes(slide.shapes):
                if getattr(sh, "has_table", False) and bbox(sh) == box:
                    frames += [(cell.text_frame, _emu_pt(col.width - cell.margin_left - cell.margin_right))
                               for row in sh.table.rows
                               for cell, col in zip(row.cells, sh.table.columns)]
                elif _has_text(sh) and _inside(box, bbox(sh)):
                    l, _t, r, _b = _insets(sh.text_frame)
                    frames.append((sh.text_frame, _emu_pt(sh.width - l - r)))
            words = sum(len(tf.text.split()) for tf, _w in frames)
            lines = max((sum(wrap_count(paragraph_runs(p), w) for p in tf.paragraphs if p.text.strip())
                         for tf, w in frames), default=0)
            if lines > max_lines:
                out.append((idx, "Tabla", f"una celda ocupa {lines} líneas (máximo {max_lines}): va en otro componente", ""))
            if words > max_words:
                out.append((idx, "Tabla", f"la tabla tiene {words} palabras (máximo {max_words}): va en otro componente", ""))
    return out


def check_photo_balance(prs, index, max_run=2):
    """Balance of the photos (nami images.md): the same category (man, woman, group, no people) on at most 2 photos in
    a row, in deck order; index: the image folder's index.json (key -> its record with «categoria»)."""
    out, run, last = [], 0, None
    for idx, slide in enumerate(prs.slides, 1):
        for sh in iter_shapes(slide.shapes):
            if sh.shape_type != 13 or not sh.name.startswith(("Imagen: ", "Imagen del docente: ")):
                continue
            # her picture in a photo's place (a rebuilt slide keeps it) is still a photo of the deck for the balance
            cat = index.get(sh.name.split(": ", 1)[1], {}).get("categoria")
            if cat is None:
                continue
            run = run + 1 if cat == last else 1
            last = cat
            if run > max_run:
                out.append((idx, sh.name, f"{run} fotos seguidas de la misma categoría ({cat}): máximo {max_run}", ""))
    return out


def check_icon_set(prs):
    """One icon set per deck (nami images.md, creator 2026-11-01): every icon carries its set (data-set in its SVG);
    a deck mixing sets is reported on the first slide of each set after the first."""
    rel = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}embed"
    out, first = [], None
    for idx, slide in enumerate(prs.slides, 1):
        for sh in iter_shapes(slide.shapes):
            svg = sh._element.find(".//{http://schemas.microsoft.com/office/drawing/2016/SVG/main}svgBlip")
            if sh.shape_type != 13 or svg is None:
                continue
            m = re.search(rb'data-set="([^"]+)"', slide.part.related_part(svg.get(rel)).blob)
            if not m:
                continue
            name = m.group(1).decode()
            if first is None:
                first = name
            elif name != first:
                out.append((idx, sh.name, f"ícono de otro juego ({name}): la presentación usa {first}", ""))
    return out


def _chips(slide):
    """Rows of chips: three or more short pill shapes (up to 56 px high, wider than high, one short line) sharing their
    vertical centre, as lists of shapes from left to right, top row first. A card's own header or tag is not a chip."""
    texts = [sh for sh in iter_shapes(slide.shapes) if _has_text(sh)]

    def label(sh):              # the chip's own text, or the text box laid over it
        own = [sh] if _has_text(sh) else [t for t in texts if t is not sh and _contains(bbox(sh), bbox(t))]
        return own[0].text_frame.text.strip() if len(own) == 1 else None
    pills = [sh for sh in iter_shapes(slide.shapes) if sh.shape_type == 1 and not hasattr(sh, "begin_x")
             and sh.height <= 56 * EMU_PX and sh.width > sh.height and label(sh)
             and "\n" not in label(sh) and len(label(sh).split()) <= 4]
    shapes = [sh for sh in iter_shapes(slide.shapes) if sh.shape_type == 1]

    def own_card(p):            # a card's header or tag: a bigger shape holds this pill and no other pill beside it
        beside = [q for q in pills if q is not p and abs(q.top + q.height / 2 - p.top - p.height / 2) <= 3 * EMU_PX]
        return any(o is not p and o.width * o.height > p.width * p.height and _contains(bbox(o), bbox(p))
                   and not any(_contains(bbox(o), bbox(q)) for q in beside) for o in shapes)
    pills = [p for p in pills if not own_card(p)]
    rows = []
    for sh in sorted(pills, key=lambda s: (s.top + s.height / 2, s.left)):
        mid = sh.top + sh.height / 2
        if rows and abs(rows[-1][0].top + rows[-1][0].height / 2 - mid) <= 3 * EMU_PX:
            rows[-1].append(sh)
        else:
            rows.append([sh])
    kept = []
    for i, r in enumerate(rows):        # a row of three or more, and the shorter row right under it
        if len(r) >= 3 or (kept and kept[-1] is rows[i - 1]):
            kept.append(r)
    return [sorted(r, key=lambda s: s.left) for r in kept]


def _chip_style(sh):
    fill = None
    try:
        if sh.fill.type == 1:
            fill = str(sh.fill.fore_color.rgb)
    except Exception:
        pass
    return (sh.auto_shape_type if sh.shape_type == 1 else None, fill, bool(sh.line.fill.type))


def check_chip_rows(prs, tol_px=8):
    """Chip rows (slide-design.md, «Chip rows»): a row spans the full width of its container with even gaps; a last row
    with one chip under a fuller row is an orphan; the same chip style does not repeat on consecutive slides."""
    out, before = [], None
    for idx, slide in enumerate(prs.slides, 1):
        rows = _chips(slide)
        title = _title(slide)
        styles = set()
        for r, row in enumerate(rows):
            styles.update(_chip_style(sh) for sh in row)
            left, right = row[0].left, row[-1].left + row[-1].width
            boxes = [sh for sh in iter_shapes(slide.shapes) if sh not in row and sh.shape_type == 1
                     and _contains(bbox(sh), (left, row[0].top, right, row[0].top + row[0].height))]
            if boxes:
                cont = min(boxes, key=lambda s: s.width * s.height)
                inset = min(left - cont.left, cont.left + cont.width - right)
                span = (cont.left + inset, cont.left + cont.width - inset)
            elif title is not None:
                span = (title.left, prs.slide_width - title.left)
            else:
                continue
            if r == 0 or len(row) > 1:
                if abs(left - span[0]) > tol_px * EMU_PX or abs(right - span[1]) > tol_px * EMU_PX:
                    out.append((idx, row[0].name, "la fila de chips no ocupa el ancho del contenedor", ""))
                gaps = [b.left - (a.left + a.width) for a, b in zip(row, row[1:])]
                if gaps and max(gaps) - min(gaps) > 4 * EMU_PX:
                    out.append((idx, row[0].name, "chips repartidos con espacios desparejos", ""))
            if r > 0 and len(row) == 1 and len(rows[r - 1]) > 1:
                out.append((idx, row[0].name, "un chip huérfano en la última fila", ""))
        if styles and before and styles & before:
            out.append((idx, rows[0][0].name, "el mismo estilo de chip que la diapositiva anterior", ""))
        before = styles
    return out


# The largest empty area a content slide may leave below its title, as a share of that area (creator, 2026-11-03:
# «son demasiado vacías, no tienen suficiente contenido … esto no tiene valor!»). Calibrated on the two approved
# Alfa decks (their 167 content slides leave at most 0.19) against the thin slides of a test deck (0.38 to 0.44).
MAX_EMPTY = 0.30
EMPTY_GRID = (32, 16)


def _ink_boxes(slide, W, H):
    """What a slide visibly shows, as (left, top, right, bottom) in EMU: a picture, chart or table by its frame, a
    filled or outlined shape by its outline, and a text by the lines it really takes (not its whole box)."""
    out = []
    for sh in iter_shapes(slide.shapes):
        if sh.width is None or (sh.width >= 0.98 * W and sh.height >= 0.98 * H):
            continue   # the background
        box = (sh.left, sh.top, sh.left + sh.width, sh.top + sh.height)
        if sh.shape_type in (13, 3) or getattr(sh, "has_chart", False) or getattr(sh, "has_table", False):
            out.append(box)
            continue
        visible = False
        try:
            # A fill or outline of its own, or none of its own but the theme's (an autoshape with a style); 5 is
            # «no fill».
            styled = sh._element.find("{http://schemas.openxmlformats.org/presentationml/2006/main}style") is not None
            visible = (sh.fill.type not in (None, 5) or (sh.fill.type is None and styled)
                       or (sh.line.fill.type not in (None, 5) and (sh.line.width or 0) > 0))
        except (AttributeError, TypeError, ValueError):
            pass
        if visible:
            out.append(box)
        elif sh.has_text_frame and sh.text_frame.text.strip():
            l, t, r, b = _insets(sh.text_frame)
            need = frame_need_pt(sh.text_frame, _emu_pt(sh.width - l - r)) * 12700
            room = sh.height - t - b
            bpr = sh.text_frame._txBody.find("a:bodyPr", NS)
            anchor = bpr.get("anchor", "t") if bpr is not None else "t"
            y = sh.top + t + {"ctr": (room - need) / 2, "b": room - need}.get(anchor, 0)
            out.append((sh.left, max(sh.top, y), sh.left + sh.width, min(sh.top + sh.height, y + need)))
    return out


def empty_share(slide, W, H):
    """The largest empty rectangle below the title, as a share of the area below the title."""
    titles = [sh for sh in slide.shapes if sh.name.startswith("Título") or sh.is_placeholder and "title" in sh.name.lower()]
    top = max((sh.top + sh.height for sh in titles), default=int(0.17 * H))
    gx, gy = EMPTY_GRID
    boxes = _ink_boxes(slide, W, H)
    cell_w, cell_h = W / gx, (H - top) / gy
    empty = [[not any(a < (i + 1) * cell_w and c > i * cell_w and b < top + (j + 1) * cell_h and d > top + j * cell_h
                      for a, b, c, d in boxes) for i in range(gx)] for j in range(gy)]
    best, heights = 0, [0] * gx
    for row in empty:
        heights = [heights[i] + 1 if row[i] else 0 for i in range(gx)]
        stack = []
        for i, v in enumerate(heights + [0]):
            start = i
            while stack and stack[-1][1] >= v:
                start, hv = stack.pop()
                best = max(best, hv * (i - start))
            stack.append((start, v))
    return best / (gx * gy)


def check_empty(prs):
    """A content slide never leaves a large part empty: it carries enough content to explain its theme."""
    W, H = prs.slide_width, prs.slide_height
    out = []
    for idx, slide in enumerate(prs.slides, 1):
        res = slide_resources(slide)
        if not res or not any(r.startswith("ra:") for r in res):
            continue   # cover, section, closing, or a slide the teacher added
        share = empty_share(slide, W, H)
        if share > MAX_EMPTY:
            out.append((idx, "", f"{share:.0%} de la diapositiva vacío: más contenido que explique el tema, o otro recurso "
                                 f"que ocupe el espacio (como máximo {MAX_EMPTY:.0%})", ""))
    return out


FOOT_PX = (16, 32)   # the bottom margin of a content slide (creator, plan L98: «debe ser muy pequeño ese margen inferior»)


def check_bottom_margin(prs, low=FOOT_PX[0], high=FOOT_PX[1]):
    """A content slide uses its height: what it shows ends between `low` and `high` px from the bottom edge (of 720),
    so the elements breathe instead of bunching up over an empty foot, and nothing touches the edge (note 71 of the
    beta test: «que el margen sea chico, para aprovechar bien la diapositiva y que todos los elementos puedan respirar
    mejor»). A photo or band that runs off the bottom edge is part of the design: what stands above it is measured to
    its top, and what stands beside it (a photo panel at one side) to the bottom edge. Cover, section and closing
    slides, and the teacher's own, are not judged."""
    W, H = prs.slide_width, prs.slide_height
    out = []
    for idx, slide in enumerate(prs.slides, 1):
        res = slide_resources(slide)
        if not res or not any(r.startswith("ra:") for r in res):
            continue
        boxes = _ink_boxes(slide, W, H)
        bleed = [b for b in boxes if b[3] >= H - 2 * EMU_PX]
        inside = [b for b in boxes if b[3] < H - 2 * EMU_PX]

        def floor(b):    # the top of what runs off the edge under this box, or the edge itself
            under = [f[1] for f in bleed if f[0] < b[2] and b[0] < f[2] and f[1] >= b[3] - 2 * EMU_PX]
            return min(under + [H])
        inside = [b for b in inside if not any(f[0] < b[2] and b[0] < f[2] and f[1] < b[3] - 2 * EMU_PX
                                               and b[1] >= f[1] for f in bleed)]    # drawn over a photo: part of it
        if not inside:
            continue
        margin = min((floor(b) - b[3]) for b in inside) / EMU_PX
        if margin > high:
            out.append((idx, "", f"lo último termina a {margin:.0f} px del borde de abajo: el margen inferior va de {low} "
                                 f"a {high} px; reparta el espacio que sobra entre los elementos", ""))
        elif margin < low:
            out.append((idx, "", f"lo último termina a {margin:.0f} px del borde de abajo, casi pegado: el margen inferior "
                                 f"va de {low} a {high} px", ""))
    return out


def check_text_foot(prs):
    """A text box is as tall as its text: no more than half a line left empty at its foot (note 13 of the beta test:
    a paragraph box a whole line taller than its two lines pushed everything under it to the bottom edge). Measured
    with the fit check's own model; titles and boxes anchored in the middle (a label in its shape) are not judged."""
    out = []
    for idx, slide in enumerate(prs.slides, 1):
        for sh in iter_shapes(slide.shapes):
            if sh.shape_type != 17 or not _has_text(sh) or sh.name.startswith(("Título", "~")):
                continue
            bpr = sh.text_frame._txBody.find("a:bodyPr", NS)
            if bpr is not None and bpr.get("anchor", "t") != "t":
                continue
            l, t, r, b = _insets(sh.text_frame)
            need = frame_need_pt(sh.text_frame, _emu_pt(sh.width - l - r))
            paras = [p for p in sh.text_frame.paragraphs if p.text.strip()]
            last = paragraph_pitch(paras[-1], paragraph_runs(paras[-1])) if paras else 0
            spare = _emu_pt(sh.height - t - b) - need
            if last and spare > last / 2:
                out.append((idx, sh.name, f"el cuadro deja {spare:.0f} pt vacíos al pie (más de media línea): dele el alto "
                                          "de su texto", sh.text_frame.text[:40]))
    return out


def quality_round(prs, outcomes=None, teacher=None, fonts=False):
    """Every quality-round deck check, as (title, problems) groups."""
    groups = [("portada con datos de más", check_cover(prs)),
              ("diapositiva final con datos de más", check_thanks(prs, teacher)),
              ("tabla con filas de alturas distintas", check_table_rows(prs)),
              ("punto decorativo suelto", check_stray_dots(prs)),
              ("imagen y tarjeta de alturas distintas", check_image_card(prs)),
              ("imagen de baja resolución", check_image_resolution(prs)),
              ("foto borrosa o pixelada", check_image_sharpness(prs)),
              ("animación fuera del orden del flujo", check_flow_order(prs)),
              ("elementos animados en bloque", check_block_motion(prs)),
              ("introducción sola esperando un clic", check_intro_alone(prs)),
              ("forma visible sin animación", check_unanimated(prs)),
              ("conector en otro paso que su elemento", check_connector_step(prs)),
              ("cadena automática sin pausa", check_chain_pause(prs)),
              ("hermanos con texto en un mismo clic", check_siblings_per_click(prs)),
              ("animación distinta del plan", check_build_plan(prs)),
              ("centro que no entra primero o líneas desparejas", check_hub_first(prs)),
              ("nota en medio de una serie", check_note_in_series(prs)),
              ("flechas del ciclo desparejas o cruzadas", check_cycle_arrows(prs)),
              ("forma de powerpoint que no es del diseño", check_foreign_shapes(prs)),
              ("flechas entre unas tarjetas hermanas y entre otras no", check_arrow_pairs(prs)),
              ("chips desalineados, huérfanos o repetidos", check_chip_rows(prs)),
              ("más de tres elementos enumerados en un párrafo", check_listed_items(prs)),
              ("resaltado fuera de la paleta", check_highlight(prs)),
              ("recursos repetidos", check_resource_rotation(prs)),
              ("RA sin imagen o sin fondo invertido", check_outcome_variety(prs)),
              ("diapositiva con más de 90 palabras", check_text_load(prs)),
              ("tabla junto a media diapositiva de texto", check_text_beside_table(prs)),
              ("texto de contenido de otro tamaño o menor a 20 pt", check_content_size(prs)),
              ("íconos de más de un juego", check_icon_set(prs)),
              ("texto mayor que el título", check_emphasis(prs)),
              ("escala tipográfica", check_type_scale(prs)),
              ("números de tarjetas a distinta altura", check_card_numbers(prs)),
              ("elemento de cierre repetido", check_repeated_closing(prs)),
              ("cantidad de diapositivas", check_slide_counts(prs, outcomes))]
    if fonts:   # the checks that measure text need the job's fonts (diagnosis may run without them)
        groups.append(("diapositiva de contenido con mucho espacio vacío", check_empty(prs)))
        groups.append(("margen de abajo fuera de medida", check_bottom_margin(prs)))
        groups.append(("cuadro de texto con aire vacío al pie", check_text_foot(prs)))
        groups.append(("texto no centrado en su forma", check_label_centering(prs)))
        groups.append(("marcador no alineado con su texto", check_marker_alignment(prs)))
        groups.append(("flecha encima de un texto", check_arrows_over_text(prs)))
        groups.append(("subtítulo sin aire abajo", check_subtitle_air(prs)))
        groups.append(("párrafo largo en cursiva", check_long_italic(prs)))
        groups.append(("tabla con mucho texto", check_table_text(prs)))
    return groups


# ---------------------------------------------------------------- texto
def slide_texts(prs):
    out = []
    for slide in prs.slides:
        parts = []
        for sh in iter_shapes(slide.shapes):
            if sh.has_text_frame:
                parts.append(sh.text_frame.text)
            if getattr(sh, "has_chart", False) and sh.has_chart:
                ch = sh.chart
                for pl in ch.plots:
                    parts.extend(str(c) for c in pl.categories)
                    parts.extend(s.name for s in pl.series)
        out.append("\n".join(parts))
    return out


def norm(s):
    s = s.lower()
    s = re.sub(r"[«»“”\"'‘’]", "", s)
    s = re.sub(r"[^\wáéíóúüñ%:→/.,;?¿!¡()-]+", " ", s)
    s = re.sub(r"[;,.:?¿!¡()]", "", s)
    return re.sub(r"\s+", " ", s).strip()


def scope_re(terms):
    """Regex for out-of-scope terms (each term is a regular expression, e.g. «direcci[oó]n(?:es)? IP»), read on the
    folded text (text_forms): the term's own accents are folded too and a space in it is any run of spaces."""
    folded = [text_forms.fold(t, keep_case=True).replace(" ", r"\s+") for t in terms]   # «\S» stays «\S»
    return re.compile(r"(?<![\w])(?:" + "|".join(folded) + r")(?![\w])", re.I) if terms else None


def check_scope(texts, terms=()):
    rx = scope_re(list(terms))
    if rx is None:
        return []
    out = []
    for i, t in enumerate(texts, 1):
        r = text_forms.Reading(t)
        found = sorted({r.quote(m) for m in rx.finditer(r.text)})
        if found:
            out.append((i, found))
    return out


# ---------------------------------------------------------------- paquete, movimiento, fuentes
def package_ok(path):
    with zipfile.ZipFile(path) as z:
        if z.testzip() is not None:
            # way-out: zip
            raise ValueError(f"ZIP dañado: {Path(path).name}")
        names = set(z.namelist())
        if "[Content_Types].xml" not in names or "_rels/.rels" not in names:
            # way-out: zip
            raise ValueError(f"{Path(path).name}: faltan [Content_Types].xml o _rels/.rels")
        for n in names:
            if n.endswith((".xml", ".rels")):
                ElementTree.fromstring(z.read(n))
        return names


def motion_report(path):
    """Por diapositiva: transición, velocidad, secuencia automática (lista de objetivos, uno por elemento), grupos de clic
    (lista de listas de objetivos) y nodos «con anterior» (deben ser 0)."""
    rep = []
    with zipfile.ZipFile(path) as z:
        slides = sorted((n for n in z.namelist() if re.fullmatch(r"ppt/slides/slide\d+\.xml", n)),
                        key=lambda n: int(re.findall(r"\d+", n)[0]))
        for n in slides:
            root = ElementTree.fromstring(z.read(n))
            tr = root.find("p:transition", NS)
            spd = tr.get("spd") if tr is not None else None
            fade = tr is not None and tr.find("p:fade", NS) is not None
            autos, clicks, kinds = [], [], []
            with_prev = len(root.findall(".//p:cTn[@nodeType='withEffect']", NS))
            seq = root.find(".//p:cTn[@nodeType='mainSeq']", NS)
            if seq is not None:
                for par in seq.find("p:childTnLst", NS).findall("p:par", NS):
                    cond = par.find("p:cTn/p:stCondLst", NS)
                    is_auto = cond is not None and cond.find("p:cond[@evt='onBegin']", NS) is not None
                    effs = []
                    for sub in par.find("p:cTn/p:childTnLst", NS).findall("p:par", NS):
                        node = sub.find(".//p:cTn[@nodeType]", NS)
                        tg = sorted({e.get("spid") for e in sub.iter("{%s}spTgt" % NS["p"])})
                        effs.append((node.get("nodeType") if node is not None else None, node.get("presetID") if node is not None else None, tg))
                        kinds.append(node.get("presetID") if node is not None else None)
                    if is_auto:
                        autos.extend(t for _, _, t in effs)
                    else:
                        # invariant: the engine and PowerPoint always open a click group with its click effect
                        assert effs and effs[0][0] == "clickEffect", (n, "el primer elemento de un grupo de clic arranca con el clic")
                        clicks.append([t for _, _, t in effs])
            rep.append(dict(slide=n, fade=fade, spd=spd, autos=autos, clicks=clicks, with_prev=with_prev, presets=kinds))
    return rep


def fonts_report(path):
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        parts = [n for n in names if n.startswith("ppt/fonts/")]
        pres = z.read("ppt/presentation.xml").decode("utf8")
        fams = re.findall(r'<p:embeddedFont><p:font typeface="([^"]+)"', pres)
        return dict(parts=len(parts), families=fams, embed_flag='embedTrueTypeFonts="1"' in pres)


DECK_WIDE = {"cantidad de diapositivas", "ra sin imagen o sin fondo invertido"}


def keep_slides(prs, numbers):
    """Leave in `prs` (in memory, never saved) only the slides whose number (from 1) is in `numbers`; returns those
    numbers in order, so the findings of the remaining slides can be renumbered as in the whole deck."""
    ids = prs.slides._sldIdLst
    kept = []
    for n, sid in enumerate(list(ids), 1):
        if n in numbers:
            kept.append(n)
        else:
            ids.remove(sid)
    return kept


def _deck_wide_slides(prs, finding, outcomes):
    """Positions (from 1, in `prs`) of the slides a deck-wide finding is about: a theme's, an outcome's, or all."""
    themes, current, ras = [], None, []
    for slide in prs.slides:
        if _is_section(slide):
            current = (current or 0) + 1
        themes.append(current)
        res = slide_resources(slide) or []
        ras.append(next((r.split(":", 1)[1] for r in res if r.startswith("ra:")), None))
    label = str(finding[1])
    m = re.fullmatch(r"tema (\d+)", label)
    if m:
        return {k for k, t in enumerate(themes, 1) if t == int(m.group(1))}
    m = re.fullmatch(r"RA(\S+)", label)
    if m:
        wanted = set((outcomes or {}).get(int(m.group(1)), [])) if m.group(1).isdigit() and outcomes else set()
        return {k for k, (t, ra) in enumerate(zip(themes, ras), 1) if ra == m.group(1) or t in wanted}
    return set(range(1, len(themes) + 1))


def whole_deck(deck, mine, flag, outcomes=None):
    """The deck-wide groups (DECK_WIDE) of a deck whose slides are not all the plugin's (nota 130): judged on every
    slide, so a slide the teacher changed or added still counts toward a theme, an outcome or its variety; too many
    slides counts only `mine` (deck numbers of the plugin's slides). A finding counts when its theme or outcome holds a
    slide in `flag` (None: always). {title in lower case: findings, with deck numbers}."""
    from pptx import Presentation
    full = Presentation(deck)
    groups = [("cantidad de diapositivas", check_slide_counts(full, outcomes, only=mine)),
              ("ra sin imagen o sin fondo invertido", check_outcome_variety(full))]
    return dict(renumber(groups, full, list(range(1, len(full.slides) + 1)), flag, outcomes))


def renumber(groups, prs, kept, flag=None, outcomes=None):
    """The findings of the slides keep_slides left, with their number in the whole deck; with `flag` (deck numbers),
    only the findings about those slides. A deck-wide finding counts when one of its slides is flagged."""
    out = []
    for title, problems in groups:
        found = []
        for pr in problems:
            if title.lower() in DECK_WIDE:
                slides = {kept[k - 1] for k in _deck_wide_slides(prs, pr, outcomes)}
                if flag is None or slides & flag:
                    found.append(pr)
            elif isinstance(pr, tuple) and isinstance(pr[0], int) and 0 < pr[0] <= len(kept):
                if flag is None or kept[pr[0] - 1] in flag:
                    found.append((kept[pr[0] - 1],) + pr[1:])
            elif flag is None:
                found.append(pr)
        out.append((title, found))
    return out


# The row of skills/luffy/references/way-outs.md of every group deck_report can print (nota 43: the crew learns what a
# control wants from its way out, never from this code). A new group fails tests/test_slide_files.py until it is here.
WAY_OUTS = dict(zip(
    ["texto que no entra en su caja", "tamaño de letra menor al mínimo", "formas encimadas o fuera de la diapositiva",
     "contenido no centrado en su contenedor", "etiquetas fuera del borde de la pantalla",
     "términos fuera del alcance de la unidad", "fotos de la misma categoría seguidas",
     "elementos que entran «con anterior»", "paquete que no está como lo escribe office",
     "diapositiva de contenido con mucho espacio vacío", "margen de abajo fuera de medida",
     "cuadro de texto con aire vacío al pie", "portada con datos de más",
     "diapositiva final con datos de más", "tabla con filas de alturas distintas", "punto decorativo suelto",
     "imagen y tarjeta de alturas distintas", "imagen de baja resolución", "foto borrosa o pixelada",
     "animación fuera del orden del flujo", "elementos animados en bloque", "introducción sola esperando un clic",
     "forma visible sin animación", "conector en otro paso que su elemento", "cadena automática sin pausa",
     "hermanos con texto en un mismo clic", "animación distinta del plan",
     "centro que no entra primero o líneas desparejas", "nota en medio de una serie", "flechas del ciclo desparejas o cruzadas",
     "forma de powerpoint que no es del diseño", "flechas entre unas tarjetas hermanas y entre otras no",
     "chips desalineados, huérfanos o repetidos", "más de tres elementos enumerados en un párrafo",
     "resaltado fuera de la paleta", "recursos repetidos", "ra sin imagen o sin fondo invertido",
     "diapositiva con más de 90 palabras", "tabla junto a media diapositiva de texto",
     "texto de contenido de otro tamaño o menor a 20 pt", "íconos de más de un juego", "texto mayor que el título",
     "escala tipográfica", "números de tarjetas a distinta altura", "elemento de cierre repetido",
     "cantidad de diapositivas", "texto no centrado en su forma", "marcador no alineado con su texto",
     "flecha encima de un texto", "subtítulo sin aire abajo", "párrafo largo en cursiva", "tabla con mucho texto"],
    ["fit", "minsize", "overlap", "centring", "pills", "scope", "photobal", "withprev", "zip", "empty", "footmargin", "foot", "cover",
     "thanks", "tablerows", "dots", "imgcard", "resolution", "sharpness", "flow", "block", "intro", "unanim",
     "connector", "chain", "siblings", "plan", "hub", "note", "cycle", "foreign", "arrowpairs", "chips", "listed", "highlight", "rotation", "variety",
     "words80", "besidetable", "contentsize", "icons", "emphasis", "typescale", "cardnums", "closing", "counts",
     "labelcentre", "marker", "arrowtext", "subtitle", "italic", "tabletext"]))


def way_out(title):
    """(row id, way out) of way-outs.md for one group title of deck_report, or None when it has no row."""
    import way_outs
    row = WAY_OUTS.get(title.lower())
    return way_outs.row(row) if row else None


def way_out_line(title):
    """The line the check and the delivery gate print under a group: its way out, so no code is read to learn it."""
    found = way_out(title)
    return f"   salida «{found[0]}» (way-outs.md): {found[1]}" if found else None


def deck_report(deck, fonts, terms=(), images=None, scope=None, own=None):
    """Every deck check as (title, problems), in the order the report prints them. scope: the slide hashes
    (ownership.py) whose findings count; own: the other slides of the plugin the deck-wide checks also count (None for
    both: every slide)."""
    from pptx import Presentation
    use_fonts(fonts)
    try:
        package_ok(deck)
    except (zipfile.BadZipFile, ValueError, ElementTree.ParseError) as exc:
        # A damaged package is a finding of the gate (row zip), never a traceback: nothing else can be read in it.
        return [("Paquete que no está como lo escribe Office", [str(exc)])]
    prs = Presentation(deck)
    part_number = {s.part.partname.lstrip("/"): n for n, s in enumerate(prs.slides, 1)}
    kept = flag = None
    if scope is not None or own is not None:
        import ownership
        hashes = [ownership.slide_hash(s) for s in prs.slides]
        mine = set(scope or ()) | set(own or ())
        flag = {n for n, h in enumerate(hashes, 1) if scope is None or h in scope}
        mine = {n for n, h in enumerate(hashes, 1) if h in mine}
        wide = whole_deck(deck, mine, flag)
        kept = keep_slides(prs, mine)
    report = [("Texto que no entra en su caja", check_fit(prs)), ("Tamaño de letra menor al mínimo", check_font_sizes(prs)),
              ("Formas encimadas o fuera de la diapositiva", check_overlap(prs)), ("Contenido no centrado en su contenedor", check_centering(prs)),
              ("Etiquetas fuera del borde de la pantalla", check_pills_inset(prs)),
              ("Términos fuera del alcance de la unidad", check_scope(slide_texts(prs), list(terms)))]
    report += [(t[0].upper() + t[1:], pr) for t, pr in quality_round(prs, fonts=True)]
    if images:
        index = json.loads(Path(images).read_text(encoding="utf8"))
        report.append(("Fotos de la misma categoría seguidas", check_photo_balance(prs, index)))
    motion = motion_report(deck)
    if kept is None:
        report.append(("Elementos que entran «con anterior»", [(i, m["slide"], f'{m["with_prev"]} nodo(s)', "")
                                                             for i, m in enumerate(motion, 1) if m["with_prev"]]))
        return report
    report = [(title, wide.get(title.lower(), found)) for title, found in renumber(report, prs, kept, flag)]
    report.append(("Elementos que entran «con anterior»", [(part_number[m["slide"]], m["slide"], f'{m["with_prev"]} nodo(s)', "")
                                                         for m in motion if m["with_prev"] and part_number.get(m["slide"]) in flag]))
    return report


def slides_scope(deck, numbers):
    """The slide hashes (ownership.py) of the slides just changed and of their neighbours, for deck_report's scope:
    a fix is checked before delivery without the rest of the deck (creator, nota 68). The neighbours count because the
    rotation of resources compares each slide with the ones beside it; the deck-wide groups still judge every slide."""
    import ownership
    from pptx import Presentation
    hashes = [ownership.slide_hash(s) for s in Presentation(deck).slides]
    wrong = [n for n in numbers if not 1 <= n <= len(hashes)]
    if wrong:
        # invariant: a wrong slide number from the crew, refused before any check runs; it refuses no document
        raise ValueError(f"La presentación tiene {len(hashes)} diapositivas: no existe la {', '.join(map(str, wrong))}.")
    return {hashes[k - 1] for n in numbers for k in (n - 1, n, n + 1) if 1 <= k <= len(hashes)}


def main(argv):
    if not argv or "--fonts" not in argv:
        print(__doc__.split("\n\n")[3]); return 2
    deck = argv[0]
    scope = None
    if "--slides" in argv:   # only the slides just changed and their neighbours (nota 68); deliver.py checks all
        try:
            numbers = [int(n) for n in argv[argv.index("--slides") + 1].split(",") if n.strip()]
            scope = slides_scope(deck, numbers)
        except (ValueError, IndexError) as exc:
            print(exc if str(exc).startswith("La presentación") else "--slides lleva números de diapositiva: 7 o 7,8.")
            return 2
    terms = []
    if "--out-of-scope" in argv:
        terms = [t.strip() for t in argv[argv.index("--out-of-scope") + 1].split(",") if t.strip()]
    images = argv[argv.index("--images") + 1] if "--images" in argv else None
    report = deck_report(deck, argv[argv.index("--fonts") + 1], terms, images, scope=scope)
    total = 0
    for title, problems in report:    # only the failures, never counters at zero (creator, 2026-11-02)
        if not problems:
            continue
        total += len(problems)
        print(f"{title}: {len(problems)}")
        for pr in problems[:50]:
            print("   diapositiva " + " | ".join(str(x) for x in pr if x != ""))
        if way_out_line(title):
            print(way_out_line(title))
    fonts = fonts_report(deck)
    print(f"Fuentes incrustadas: {fonts['families'] or 'ninguna'}")
    print("APROBADO" if not total else f"NO APROBADO: {total} falla(s)")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
