"""Comprobaciones de una presentación de profe-nakama: métricas reales de fuentes, ajuste de texto, solapes, tamaños
mínimos, centrado en contenedores, alcance, paquete, movimiento (transiciones y clics) y fuentes incrustadas.

El ajuste usa las métricas reales de las fuentes del trabajo (Pillow/FreeType, +4 % de margen por kerning); es una
APROXIMACIÓN y nunca abre Microsoft PowerPoint.

Convenciones de nombres del generador de presentaciones: una forma cuyo nombre empieza con «~» es decoración
deliberada (se omite en solapes y centrado); «Título…» marca los títulos (tamaño mínimo 30 pt); «Fondo de etiqueta»
y «~Pantalla…» marcan las píldoras sobre una pantalla.

Uso: python3 pptx_checks.py <presentación.pptx> --fuentes <carpeta de fuentes> [--fuera-de-alcance "DNS,IP,…"]
  --fuera-de-alcance  términos que esta unidad NO enseña (de la matriz de cobertura); se buscan en las diapositivas.
Sale con 1 cuando encuentra problemas.
"""
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree

import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import previsualizar  # noqa: E402  (fonts are resolved per job by the preview renderer)
EMU_PX = 9525            # 1 px del lienzo de diseño 1280x720
MIN_BODY_PT = 18
MIN_TITLE_PT = 30
SAFETY = 1.04


NS = {"a": "http://schemas.openxmlformats.org/drawingml/2006/main",
      "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
      "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships"}

_CACHE = {}


def usar_fuentes(fonts_dir):
    """Index the job's fonts (same resolver as the preview renderer)."""
    previsualizar.use_fonts(fonts_dir)
    _CACHE.clear()


def _font(face, bold):
    from PIL import ImageFont
    key = (face, bool(bold))
    if key not in _CACHE:
        _CACHE[key] = ImageFont.truetype(previsualizar.font_file(face, bold), 200)
    return _CACHE[key]


def text_width_pt(text, size, face, bold):
    return _font(face, bold).getlength(text) / 200.0 * size * SAFETY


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
        runs.append((r.text, size, latin.get("typeface") if latin is not None else previsualizar.DEFAULT_FACE, bold))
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
        pitch = paragraph_pitch(p, runs or [("", 18.0, previsualizar.DEFAULT_FACE, False)])
        if not runs or not "".join(r[0] for r in runs).strip():
            total += pitch
            continue
        total += wrap_count(runs, width_pt) * pitch + paragraph_spacing(p)
    return total


def _insets(tf):
    bp = tf._txBody.find("a:bodyPr", NS)
    g = lambda n: int(bp.get(n, 0)) if bp is not None else 0
    return g("lIns"), g("tIns"), g("rIns"), g("bIns")


NUDGE_EM = 0.06   # igual que gadget_lib.NUDGE_EM: compensación visual del texto centrado (no consume espacio)


def check_fit(prs):
    problems = []
    for idx, slide in enumerate(prs.slides, 1):
        for sh in iter_shapes(slide.shapes):
            if sh.has_text_frame and sh.text_frame.text.strip():
                l, t, r, b = _insets(sh.text_frame)
                bpr = sh.text_frame._txBody.find("a:bodyPr", NS)
                if bpr is not None and bpr.get("anchor") == "ctr":
                    big = max((run[1] for p in sh.text_frame.paragraphs for run in paragraph_runs(p)), default=18.0)
                    if any(ch.islower() for ch in sh.text_frame.text):
                        b = max(0, b - 2 * 0.085 * big / 0.75 * EMU_PX)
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
    """Regex for out-of-scope terms (each term is a regular expression, e.g. «direcci[oó]n(?:es)? IP»)."""
    return re.compile(r"(?<![\w])(?:" + "|".join(terms) + r")(?![\w])", re.I) if terms else None


def check_scope(texts, terms=()):
    rx = scope_re(list(terms))
    if rx is None:
        return []
    return [(i, sorted({m.group(0) for m in rx.finditer(t)})) for i, t in enumerate(texts, 1) if rx.search(t)]


# ---------------------------------------------------------------- paquete, movimiento, fuentes
def package_ok(path):
    with zipfile.ZipFile(path) as z:
        assert z.testzip() is None, f"ZIP dañado: {path}"
        names = set(z.namelist())
        assert "[Content_Types].xml" in names and "_rels/.rels" in names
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


def main(argv):
    from pptx import Presentation
    if not argv or "--fuentes" not in argv:
        print(__doc__.split("\n\n")[3]); return 2
    deck = argv[0]
    usar_fuentes(argv[argv.index("--fuentes") + 1])
    terms = []
    if "--fuera-de-alcance" in argv:
        terms = [t.strip() for t in argv[argv.index("--fuera-de-alcance") + 1].split(",") if t.strip()]
    package_ok(deck)
    prs = Presentation(deck)
    report = [("Texto que no entra en su caja", check_fit(prs)), ("Tamaño de letra menor al mínimo", check_font_sizes(prs)),
              ("Formas encimadas o fuera de la diapositiva", check_overlap(prs)), ("Contenido no centrado en su contenedor", check_centering(prs)),
              ("Etiquetas fuera del borde de la pantalla", check_pills_inset(prs)),
              ("Términos fuera del alcance de la unidad", check_scope(slide_texts(prs), terms))]
    motion = motion_report(deck)
    report.append(("Elementos que entran «con anterior»", [(i, m["slide"], f'{m["with_prev"]} nodo(s)', "")
                                                         for i, m in enumerate(motion, 1) if m["with_prev"]]))
    fonts = fonts_report(deck)
    total = 0
    for title, problems in report:
        total += len(problems)
        print(f"{title}: {len(problems)}")
        for pr in problems[:50]:
            print("   diapositiva " + " | ".join(str(x) for x in pr if x != ""))
    print(f"Fuentes incrustadas: {fonts['families'] or 'ninguna'}")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
