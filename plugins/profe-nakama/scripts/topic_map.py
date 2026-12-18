"""The map of a topic's deck in one call: where each thing is and in what state (creator, 2026-12-01: «1, 2 y 4 me
parece muy bien!»; odd/tasks/presentacion-consumo.md, S2). In the creator's test sessions a fifth of nami's cost went
to looking around: listing the hidden folder, searching one long slide file for its functions, reading the tracker's
end and the plugin's code for a signature. This prints all of that at once and changes nothing.

Usage: pn topic_map.py <topic's hidden folder> [--ra N] [--engine]
  --ra N     only the storyboard rows of that learning outcome
  --engine   also the engine's functions (pptx_engine, pptx_pieces, presentation_pptx, pptx_merge, deck_job), one line each with
             its first doc line, so no plugin code is read to find a call
"""
import ast
import json
import re
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
ENGINE = ("pptx_engine.py", "pptx_pieces.py", "presentation_pptx.py", "pptx_merge.py", "deck_job.py")


def _when(path):
    return datetime.fromtimestamp(path.stat().st_mtime).strftime("%Y-%m-%d %H:%M")


def functions(path, limit=None):
    """[(name, line)] of the top-level functions and classes of a Python file (none when it does not parse)."""
    try:
        tree = ast.parse(Path(path).read_text(encoding="utf-8"))
    except (OSError, SyntaxError, ValueError):
        return []
    found = [(n.name, n.lineno) for n in tree.body if isinstance(n, (ast.FunctionDef, ast.ClassDef))]
    return found[:limit] if limit else found


def signatures(path):
    """One line per public top-level function: «name(args) — first doc line»."""
    try:
        tree = ast.parse(Path(path).read_text(encoding="utf-8"))
    except (OSError, SyntaxError, ValueError):
        return []
    rows = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and not node.name.startswith("_"):
            doc = (ast.get_docstring(node) or "").strip().split("\n")[0]
            rows.append(f"{node.name}({ast.unparse(node.args)})" + (f" — {doc}" if doc else ""))
    return rows


UNREADABLE = "sin leer"


def _literal(node, names):
    """The value of a node of contenido.py without running it; «…» for what only running would give."""
    if isinstance(node, ast.Name) and node.id in names:
        node = names[node.id]
    try:
        return ast.literal_eval(node)
    except (ValueError, TypeError, SyntaxError, MemoryError, RecursionError):
        return "…"


def _pairs(item, names):
    """The (key, value node) pairs of one storyboard row, a «{…}» or a «dict(…)», with «**BASE» unpacked when BASE is
    a literal dict of the file."""
    if isinstance(item, ast.Dict):
        raw = list(zip(item.keys, item.values))
    elif isinstance(item, ast.Call) and getattr(item.func, "id", "") == "dict" and not item.args:
        raw = [(ast.Constant(k.arg) if k.arg else None, k.value) for k in item.keywords]
    else:
        return None
    pairs = []
    for k, v in raw:
        if k is None:                         # «**BASE»
            base = _literal(v, names)
            if not isinstance(base, dict):
                return None
            pairs += [(key, ast.Constant(value)) for key, value in base.items()]
        elif isinstance(k, ast.Constant):
            pairs.append((k.value, v))
    return pairs


def storyboard(work):
    """The SLIDES of contenido.py read without running it: a list of rows; UNREADABLE when SLIDES is built by code
    (a comprehension, a sum of lists) or a row cannot be read; None when there is no storyboard."""
    path = work / "contenido.py"
    if not path.is_file():
        return None
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except (SyntaxError, ValueError):
        return UNREADABLE
    names = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            names[node.targets[0].id] = node.value
    if "SLIDES" not in names:
        return UNREADABLE
    if not isinstance(names["SLIDES"], ast.List):
        return UNREADABLE
    slides = []
    for item in names["SLIDES"].elts:
        pairs = _pairs(item, names)
        if pairs is None:
            return UNREADABLE
        row = {}
        for key, value in pairs:
            if key in ("key", "tipo", "titulo", "pasos", "ra"):
                row[key] = _literal(value, names)
        slides.append(row)
    return slides


def deck_titles(path):
    """The visible title of every slide of a deck, in order."""
    import pptx_checks as chk
    from pptx import Presentation
    titles = []
    for slide in Presentation(str(path)).slides:
        shape = chk._title(slide)
        titles.append(" ".join(shape.text_frame.text.split()) if shape is not None and shape.has_text_frame else "")
    return titles


def report(hidden, ra=None, engine=False):
    """The map as lines of text."""
    hidden = Path(hidden).expanduser()
    # the deck's code lives in presentation/ (engine.md); topics of earlier versions kept it in presentacion/
    folders = [hidden / name for name in ("presentation", "presentacion") if any((hidden / name).glob("*.py"))
               or (hidden / name / "diapositivas").is_dir()]
    work = next((f for f in folders if (f / "contenido.py").is_file()), folders[0] if folders else
                hidden / "presentation")
    lines = []
    record = {}
    try:
        record = json.loads((hidden / "topic.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        record = {}
    if not isinstance(record, dict):
        record = {}
    lines.append(f"Tema: {record.get('topic', hidden.name)}")
    material = Path(record["folder"]) if record.get("folder") else None
    lines.append(f"Carpeta del material: {material or 'sin registrar'}")
    delivered = None
    decks = []
    if material and (material / "presentaciones").is_dir():
        decks = sorted((material / "presentaciones").glob("*.pptx"))
        delivered = decks[0] if len(decks) == 1 else None
        for deck in decks:
            import stamp
            made = (stamp.read(deck) or {}).get("version")
            lines.append(f"Presentación entregada: presentaciones/{deck.name} ({len(deck_titles(deck))} diapositivas, "
                         f"guardada {_when(deck)}" + (f", versión {made}" if made else "") + ")")
    if material and not decks:
        lines.append("Presentación entregada: ninguna")
    if len(decks) > 1:
        lines.append("Hay más de una presentación en presentaciones/: el guion no se compara con ninguna")
    for draft in sorted((hidden / "drafts").glob("*.pptx")):
        lines.append(f"Borrador: drafts/{draft.name} ({_when(draft)})")

    slides = storyboard(work)
    where = f"{work.name}/contenido.py"
    if slides is None:
        lines.append(f"Guion: {where} no existe")
    elif slides == UNREADABLE:
        lines.append(f"Guion: {where} arma SLIDES con código (o tiene un error): el mapa no lo lee sin correrlo")
    else:
        import deck_job
        owners = deck_job.outcomes(slides)
        by_title = {}
        if delivered:
            for n, title in enumerate(deck_titles(delivered), 1):
                by_title.setdefault(title, n)
        files = {p.stem for p in (work / "diapositivas").glob("*.py") if not p.name.startswith("_")}
        single = (work / "diapositivas.py").is_file() and not files
        counts = {}
        for owner in owners:
            counts[owner] = counts.get(owner, 0) + 1
        lines.append(f"Guion: {where}, {len(slides)} diapositivas ("
                     + ", ".join(f"RA {k}: {v}" for k, v in counts.items() if k) + ")")
        lines.append("   n | clave | tipo | pasos | título | RA | entregada | constructor")
        for n, (c, owner) in enumerate(zip(slides, owners), 1):
            if ra is not None and owner != ra:
                continue
            title = " ".join(str(c.get("titulo", "")).split())
            builder = "diapositivas.py" if single else ("sí" if c.get("key") in files else "FALTA")
            lines.append(f"   {n} | {c.get('key')} | {c.get('tipo')} | {' '.join(c['pasos']) if isinstance(c.get('pasos'), list) else ''} | {title} | "
                         f"{owner or ''} | {by_title.get(title, '')} | {builder}")
        if files:
            keys = {c.get("key") for c in slides}
            extra = sorted(files - keys)
            if extra:
                lines.append(f"Archivos de diapositiva sin fila en el guion: {', '.join(extra)}")
        if delivered:
            mine = {" ".join(str(c.get("titulo", "")).split()) for c in slides}
            own = [f"{n} «{t}»" for n, t in enumerate(deck_titles(delivered), 1) if t not in mine]
            if own:
                lines.append(f"Diapositivas entregadas que no están en el guion (del docente o retituladas): "
                             f"{'; '.join(own)}")
    if (work / "diseno.py").is_file():
        found = functions(work / "diseno.py")
        lines.append(f"Diseño: {work.name}/diseno.py" + (": " + ", ".join(f"{n} (l. {k})" for n, k in found)
                                                        if found else ""))
    helpers = sorted((work / "diapositivas").glob("_*.py"))
    for helper in helpers:
        found = functions(helper)
        lines.append(f"Ayuda: diapositivas/{helper.name}: " + ", ".join(f"{n} (l. {k})" for n, k in found))
    if (work / "diapositivas.py").is_file():
        found = functions(work / "diapositivas.py")
        lines.append(f"Constructores en un solo archivo: {work.name}/diapositivas.py, {len(found)} funciones: "
                     + ", ".join(f"{n} (l. {k})" for n, k in found))
    for folder in folders:
        others = sorted(p.name for p in folder.glob("*.py") if folder != work or p.name not in
                        ("contenido.py", "diseno.py", "diapositivas.py"))
        if others:
            lines.append(f"Otros guiones en {folder.name}/: {', '.join(others)}")

    index = hidden / "images" / "index.json"
    if index.is_file():
        try:
            photos = json.loads(index.read_text(encoding="utf-8"))
            # Nakama.txt carries the credits, never the photos: a credit without its file is searched again
            missing = sorted(k for k in photos if isinstance(k, str) and not (index.parent / f"{k}.jpg").is_file())
            lines.append(f"Imágenes: images/index.json, {len(photos)} fotos" + (
                f"; {len(missing)} sin su archivo en images/ (se busca de nuevo): {', '.join(missing)}" if missing else ""))
        except (OSError, ValueError, TypeError):
            lines.append("Imágenes: images/index.json no se puede leer")
    pending = hidden / "presentacion" / "pending-images.json"
    if pending.is_file():
        try:
            rows = json.loads(pending.read_text(encoding="utf-8"))
            rows = [r for r in rows if isinstance(r, dict)] if isinstance(rows, list) else None
        except (OSError, ValueError):
            rows = None
        try:
            teacher = set(json.loads((hidden / "images" / "teacher-photos.json").read_text(encoding="utf-8")))
        except (OSError, ValueError, TypeError):
            teacher = set()
        if rows is not None and teacher:
            own = [r for r in rows if r.get("clave") in teacher]
            rows = [r for r in rows if r.get("clave") not in teacher]
            if own:
                lines.append(f"Marcos que pone el docente («No, las busco yo»): {len(own)}: "
                             + ", ".join(f"{r.get('clave')} (diap. {r.get('diapositiva')})" for r in own))
        if rows is not None:
            lines.append(f"Imágenes pendientes: presentacion/pending-images.json, {len(rows)}"
                         + (": " + ", ".join(f"{r.get('clave')} (diap. {r.get('diapositiva')})" for r in rows)
                            if rows else ""))
        else:
            lines.append("Imágenes pendientes: presentacion/pending-images.json no se puede leer")
    fonts = sorted(p.name for p in (hidden / "fonts").glob("*") if p.suffix.lower() in (".ttf", ".otf", ".ttc"))
    lines.append(f"Fuentes: fonts/ " + (", ".join(fonts) if fonts else "ninguna"))
    previews = sorted((hidden / "previews").glob("*.png"))
    if previews:
        lines.append(f"Vistas previas: previews/, {len(previews)} imágenes (la más nueva {_when(max(previews, key=lambda p: p.stat().st_mtime))})")
    for name in ("storyboard.md", "image-credits.md"):
        if (hidden / "presentacion" / name).is_file():
            lines.append(f"presentacion/{name} ({_when(hidden / 'presentacion' / name)})")
    tracker = hidden / "tracker.md"
    if tracker.is_file():
        heads = [line for line in tracker.read_text(encoding="utf-8", errors="replace").splitlines()
                 if line.startswith("#")]
        lines.append(f"Seguimiento: tracker.md ({_when(tracker)}); últimos títulos: " + " / ".join(heads[-3:]))
    if engine:
        lines.append("Funciones del motor (scripts/):")
        for name in ENGINE:
            for row in signatures(HERE / name):
                lines.append(f"   {name[:-3]}.{row}")
    return lines


def main(argv):
    if not argv or argv[0].startswith("--"):
        print(__doc__.split("\n\n")[1])
        return 2
    ra = None
    if "--ra" in argv:
        try:
            ra = int(argv[argv.index("--ra") + 1])
        except (IndexError, ValueError):
            print("--ra lleva el número del resultado de aprendizaje: --ra 2")
            return 2
    hidden = Path(argv[0]).expanduser()
    if not hidden.is_dir():
        print(f"No existe la carpeta oculta del tema: {hidden}")
        return 2
    print("\n".join(report(hidden, ra, "--engine" in argv)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
