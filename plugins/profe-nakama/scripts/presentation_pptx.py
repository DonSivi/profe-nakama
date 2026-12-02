"""Build a profe-nakama deck from the job's slide list and slide builders (spec S12, option A: the engine is
generic; each job composes its own slides for its chosen design).

A job's deck script (in the topic's hidden folder, written by nami) sets the design with pptx_engine.use_design(...),
defines one builder per slide key — fn(sl, c) composing that slide with the engine and listing its build steps in
reading order — and calls:

    build(slides, builders, salida, families=[...], fonts_dir=..., title_font=..., body_font=...,
              index_path=<images/index.json>, credits=<credits.md>, approximate=..., reasons=..., pending=...)

slides: [{"key", "tipo" ("portada"|"seccion"|"contenido"|"despedida"), "titulo", "clics", optional "auto",
"builds", …fields the builder reads}]. Each slide is checked: the builder lists exactly `builds` (or `clics`)
steps and the slide ends with the expected number of clicks. After saving, every language mark is set to Spanish,
the fonts are embedded, the plugin version is stamped and the image credits are written.
"""
import json
import re
import struct
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from pptx_engine import Deck, Sl  # noqa: E402
from language import spanish  # noqa: E402
from stamp import apply  # noqa: E402


# ------------------------------------------------------------------ embedded fonts (EOT in .fntdata)
def _ttf_tables(data):
    num = struct.unpack(">H", data[4:6])[0]
    tables = {}
    for i in range(num):
        tag, _cs, off, ln = struct.unpack(">4sIII", data[12 + 16 * i:28 + 16 * i])
        tables[tag.decode("latin1")] = data[off:off + ln]
    return tables


def _name_strings(name_table):
    """The names written into the embedded font's header, read in the plugin's one language order (font_files): the
    names the deck and the measuring use, never another language's («Normal», «Negreta»), and the Macintosh English
    record where Windows has none (Optima's family)."""
    import font_files
    return font_files.names_from_table(name_table)


def eot_wrap(ttf_bytes):
    """Envuelve un TrueType en un contenedor Embedded OpenType (v0x00020001) sin comprimir ni cifrar."""
    t = _ttf_tables(ttf_bytes)
    names = _name_strings(t["name"])
    os2, head = t["OS/2"], t["head"]
    panose = os2[32:42]
    weight = struct.unpack(">H", os2[4:6])[0]
    fs_type = struct.unpack(">H", os2[8:10])[0]
    ur = struct.unpack(">4I", os2[42:58])
    fs_sel = struct.unpack(">H", os2[62:64])[0]
    cp = struct.unpack(">2I", os2[78:86])
    checksum_adj = struct.unpack(">I", head[8:12])[0]

    def u16(s):
        b = s.encode("utf-16-le")
        return struct.pack("<H", len(b)) + b

    family, style_, version, full = names.get(1, ""), names.get(2, ""), names.get(5, ""), names.get(4, "")
    tail = (struct.pack("<H", 0) + u16(family) + struct.pack("<H", 0) + u16(style_) + struct.pack("<H", 0) + u16(version) +
            struct.pack("<H", 0) + u16(full) + struct.pack("<H", 0) + struct.pack("<H", 0))
    fixed = (struct.pack("<I", 0x00020001) + struct.pack("<I", 0) + panose + bytes([1, fs_sel & 1]) +
             struct.pack("<I", weight) + struct.pack("<H", fs_type) + struct.pack("<H", 0x504C) + struct.pack("<4I", *ur) +
             struct.pack("<2I", *cp) + struct.pack("<I", checksum_adj) + struct.pack("<4I", 0, 0, 0, 0))
    header_wo_sizes = fixed + tail
    total = 8 + len(header_wo_sizes) + len(ttf_bytes)
    return struct.pack("<II", total, len(ttf_bytes)) + header_wo_sizes + ttf_bytes



def embed_fonts(path, families, fonts_dir, title_font, body_font):
    """Embed the job's fonts (ppt/fonts/fontN.fntdata + embeddedFontLst), so the deck looks the same on any classroom
    computer, and set the theme fonts. familias: [(typeface, regular file or None, bold file or None[, italic file or
    None, bold italic file or None])]; a file is a
    font of the fonts folder, or a face of a collection by its spec («Optima.ttc#1», font_files), embedded as a
    standalone font. A font PowerPoint could not embed and show on any computer (font_files.refusal: CFF outlines,
    a licence that forbids editable embedding, no Windows character map or names) is refused before the deck
    changes."""
    import font_files
    faces = {}
    families = [tuple(f) + (None,) * (5 - len(f)) for f in families]   # the italic slots are optional
    for family, *files in families:
        for fname in files:
            if fname and fname not in faces:
                faces[fname] = font_files.face_bytes(Path(fonts_dir) / fname)
                why = font_files.refusal(faces[fname])
                if why:
                    # way-out: efontembed
                    sys.exit(f"La fuente {Path(fname).name} no se puede incrustar en la presentación: {why}. Elegí "
                             "otra fuente que cumpla.")
    with zipfile.ZipFile(path) as z:
        items = {n: z.read(n) for n in z.namelist()}
        order = z.namelist()
    ct = items["[Content_Types].xml"].decode("utf8")
    if 'Extension="fntdata"' not in ct:
        ct = ct.replace("<Default ", '<Default Extension="fntdata" ContentType="application/x-fontdata"/><Default ', 1)
    rels = items["ppt/_rels/presentation.xml.rels"].decode("utf8")
    pres = items["ppt/presentation.xml"].decode("utf8")
    entries, n, new_parts = [], 0, {}
    for family, reg, bold, italic, bold_italic in families:
        slots = []
        for slot, fname in (("regular", reg), ("bold", bold), ("italic", italic), ("boldItalic", bold_italic)):
            if not fname:
                continue
            n += 1
            part = f"ppt/fonts/font{n}.fntdata"
            new_parts[part] = eot_wrap(faces[fname])
            rid = f"rIdFont{n}"
            rels = rels.replace("</Relationships>", f'<Relationship Id="{rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/font" Target="fonts/font{n}.fntdata"/></Relationships>')
            slots.append(f'<p:{slot} r:id="{rid}"/>')
        entries.append(f'<p:embeddedFont><p:font typeface="{family}"/>{"".join(slots)}</p:embeddedFont>')
    lst = f'<p:embeddedFontLst>{"".join(entries)}</p:embeddedFontLst>'
    pres = re.sub(r"(<p:notesSz[^>]*/>)", lambda m: m.group(1) + lst, pres, count=1)
    if "embedTrueTypeFonts" not in pres:
        pres = pres.replace("<p:presentation ", '<p:presentation embedTrueTypeFonts="1" ', 1)
    items["[Content_Types].xml"] = ct.encode("utf8")
    items["ppt/_rels/presentation.xml.rels"] = rels.encode("utf8")
    items["ppt/presentation.xml"] = pres.encode("utf8")
    theme = items["ppt/theme/theme1.xml"].decode("utf8")
    theme = re.sub(r"(<a:majorFont>\s*<a:latin typeface=)\"[^\"]*\"", lambda m: m.group(1) + f'"{title_font}"', theme)
    theme = re.sub(r"(<a:minorFont>\s*<a:latin typeface=)\"[^\"]*\"", lambda m: m.group(1) + f'"{body_font}"', theme)
    items["ppt/theme/theme1.xml"] = theme.encode("utf8")
    items.update(new_parts)
    tmp = Path(str(path) + ".tmp")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for name in order + list(new_parts):
            z.writestr(name, items[name])
    tmp.replace(path)



# ------------------------------------------------------------------ image credits
def write_credits(deck, index_path, output, approximate=None, reasons=None, pending=None):
    """Teacher-only credits of every photo (source, author, licence) and of every pending frame, from the image
    index the download scripts write. aproximadas: key -> how the photo differs from the script; motivos: key -> why
    a frame is pending; pendientes: key -> the suggested image."""
    approximate, reasons, pending = approximate or {}, reasons or {}, pending or {}
    index = json.loads(Path(index_path).read_text(encoding="utf8"))
    real = [(n, k) for n, k, kind in deck.images if kind == "foto"]
    pend = [(n, k) for n, k, kind in deck.images if kind == "pendiente"]
    rows = ["# Créditos de imágenes de la presentación (solo docente)", "",
            "Las fotos proceden de Unsplash (Unsplash License: uso libre con crédito recomendado) y de Wikimedia Commons / Openverse (CC0, dominio público, CC BY, CC BY-SA). "
            "CC BY y CC BY-SA exigen atribución: esta lista es esa atribución. Los archivos están en la carpeta de imágenes del trabajo "
            "(originales reducidos a 2000 px) y la presentación lleva copias recortadas. Se evitó mostrar rostros reconocibles.", "",
            "## Imágenes usadas", "", "| Diapositiva | Archivo | Fuente | Autoría | Licencia | Observación |", "|---|---|---|---|---|---|"]
    for n, k in sorted(real):
        m = index[k]
        lic = m["licencia"]
        if m.get("licencia_url"):
            lic = f"[{lic}]({m['licencia_url']})"
        if m.get("origen") == "unsplash":
            source = f"[Foto de {m['autor']} en Unsplash]({m['pagina']})"
            lic = "[Unsplash License](https://unsplash.com/license)"
            author = f"[{m['autor']}]({m['autor_url']})"
        else:
            source = f"[{m['titulo'].replace('File:', '')}]({m['pagina']})"
            author = m['autor'].replace('|', '/')
        rows.append(f"| {n} | `imagenes/{m['archivo']}` | {source} | {author} | {lic} | {approximate.get(k, 'Coincide con el guion.')} |")
    rows += ["", "## Marcos de imagen pendientes (sin imagen libre adecuada)", "",
             "Cada marco es un recuadro editable de borde azul discontinuo con el rótulo «Imagen sugerida: …». "
             "Para reemplazarlo: clic en el marco, *Formato de forma ▸ Relleno ▸ Imagen o textura ▸ Insertar*, y elija un archivo de proporción similar.", "",
             "| Diapositiva | Imagen sugerida | Motivo |", "|---|---|---|"]
    for n, k in sorted(pend):
        rows.append(f"| {n} | «{pending.get(k, k)}» | {reasons.get(k, 'Sin imagen libre adecuada.')} |")
    rows += ["", f"Totales: {len(real)} imágenes reales colocadas ({len({k for _, k in real})} archivos distintos) y {len(pend)} marcos pendientes."]
    Path(output).write_text("\n".join(rows) + "\n", encoding="utf8")



# ------------------------------------------------------------------ images still to find (images stage handoff)
def write_pending(deck, path, pending=None):
    """The images stage handoff: one entry per pending frame (slide, key, what to look for, frame size), the only
    thing the images subagent needs besides the deck's path. pending: key -> the suggested image."""
    pending = pending or {}
    rows = [dict(diapositiva=n, clave=k, buscar=pending.get(k, k), ancho=deck.frames.get(k, (0, 0))[0],
                 alto=deck.frames.get(k, (0, 0))[1]) for n, k, kind in sorted(deck.images) if kind == "pendiente"]
    Path(path).write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf8")
    return rows


# ------------------------------------------------------------------ build
def slide_builders(folder):
    """{slide key: builder} from a folder with one file per slide (creator, nota 68): «<key>.py» defines
    build(sl, c) for that slide, so a fix opens only that file. Files starting with «_» are helpers, never slides; the
    design's shared components live beside the folder (e.g. presentacion/componentes.py) and are imported by name."""
    import importlib.util
    folder = Path(folder)
    if str(folder.parent) not in sys.path:
        sys.path.insert(0, str(folder.parent))
    builders = {}
    for path in sorted(folder.glob("*.py")):
        if path.name.startswith("_"):
            continue
        spec = importlib.util.spec_from_file_location("slide_" + re.sub(r"\W", "_", path.stem), path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        if not callable(getattr(module, "build", None)):
            # invariant: a slide file written wrong by nami stops its own build with the file's name; it refuses no document
            raise ValueError(f"{path.name} no define build(sl, c): cada archivo de diapositiva define su build.")
        builders[path.stem] = module.build
    return builders


def own_checks(builders):
    """[(file, line, what)] of every check a job's slide code makes by itself (creator, nota 59: «necesitamos evitar
    que una sesión se INVENTE límites … todas las reglas y controles estan en el plugin»): an assert, a raise or an
    exit that approves or refuses. The job's code designs freely; only the plugin decides what is wrong."""
    import ast
    import inspect
    found, seen, files = [], set(), []
    for fn in builders.values():
        try:
            path = inspect.getsourcefile(fn)
        except TypeError:
            continue
        if not path or Path(path).resolve().parent == HERE:
            continue
        here = Path(path).resolve().parent
        # the slide's own file, the helpers beside it («_…py») and the design they share: diseno.py beside an old
        # single diapositivas.py, or one folder up from diapositivas/
        files += [Path(path)] + sorted(here.glob("_*.py")) + [d for d in (here / "diseno.py", here.parent / "diseno.py")
                                                               if d.is_file()]
    for path in files:
        path = str(path.resolve())
        if path in seen:
            continue
        seen.add(path)
        try:
            tree = ast.parse(Path(path).read_text(encoding="utf-8"))
        except (OSError, SyntaxError):
            continue
        for node in ast.walk(tree):
            what = "assert" if isinstance(node, ast.Assert) else "raise" if isinstance(node, ast.Raise) else \
                "exit" if isinstance(node, ast.Call) and getattr(node.func, "attr", getattr(node.func, "id", "")) \
                in ("exit", "_exit") else None
            if what:
                found.append((Path(path).name, node.lineno, what))
    return found


def build(slides, builders, output, families=(), fonts_dir=None, title_font=None, body_font=None,
              index_path=None, credits=None, approximate=None, reasons=None, pending=None, partial=False, replace=False):
    output = Path(output).expanduser()
    if output.exists() and not replace:
        # A delivered deck carries the teacher's own edits (quiz slides, photos): never regenerate over it.
        # way-out: dexists
        sys.exit(f"{output} ya existe: la presentación entregada se cambia en el archivo del docente, no se rehace.")
    checks = own_checks(builders)
    if checks:
        # way-out: owncheck
        raise SystemExit("El código de las diapositivas no controla nada por su cuenta: quitá " + "; ".join(
            f"{f} línea {n} ({w})" for f, n, w in checks) + ". Los controles son del plugin y valen para todo.")
    deck = Deck()
    for i, c in enumerate(slides, 1):
        sl = Sl(deck, c, i)
        fn = builders.get(c["key"])
        if fn is None:
            if not partial:
                # way-out: esteps
                raise SystemExit(f"Falta el constructor de {c['key']}")
            sl.title(c["titulo"])
            continue
        auto = c.get("auto", "todo" if c["tipo"] in ("portada", "seccion", "despedida") else 1)
        try:
            fn(sl, c)
            n_listed = len(sl.steps)
            if auto != "todo" and n_listed != c.get("builds", c["clics"]):
                # way-out: esteps
                raise SystemExit(f"Diapositiva {i} ({c['key']}): {n_listed} pasos construidos, se esperaban {c.get('builds', c['clics'])}")
            sl.finalize(auto)   # the engine's refusals while it finalizes (eanim, erec) carry the slide, never a traceback
        except ValueError as exc:
            # way-out: efield, einvf, ebg, ecycle, ehl, emark, einv, eanim, erec, etitle, efill
            raise SystemExit(f"Diapositiva {i} ({c['key']}): {exc}")
        clicks = sum(1 for st in sl.final_steps if st["trig"] == "click")
        want = 0 if auto == "todo" else c.get("builds", c["clics"]) - auto
        if clicks != want:
            # way-out: esteps
            raise SystemExit(f"Diapositiva {i} ({c['key']}): {clicks} clics, se esperaban {want}")
    import topic
    topic.refuse_material_output(output)   # the delivery gate: deliver.py copies it
    output.parent.mkdir(parents=True, exist_ok=True)
    deck.prs.save(output)
    spanish(output)   # every language mark in Spanish (creator rule, 2026-10-15)
    if families:
        embed_fonts(output, families, fonts_dir, title_font, body_font)
    apply(output, "presentacion")   # plugin version and document kind (spec S6)
    if index_path and credits and not partial:
        write_credits(deck, index_path, credits, approximate, reasons, pending)
    return deck
