"""The weight of the design images (group 9 part 2a; odd/tasks plan «el peso de las imágenes del diseño»).

The design files of `<hidden>/presentation/` travel inside Nakama.txt to other computers, so together they weigh CAP (2 MB)
at most (creator, 2026-12-15). `fit` keeps them there by itself, with one fixed rule and no choice for the AI:

  - They fit as they are: nothing is written, nothing is said. Any format and any size is fine while it fits.
  - Over the limit: only the files the design draws as backgrounds (`pptx_engine.image_names()`) are shrunk; every other
    design file (a font, a PDF, a shape a slide places by itself) counts by its weight and is never rewritten. The steps
    are STEPS, from the best to the floor (JPEG quality 92, then 75). At each step every background goes down to that
    step, except one already at that step or lower (its quality is read from the file itself) or one that would come out
    heavier. The first step where everything fits is used and its files are written in place under the same name.
  - Not even the floor fits: the build stops (way out deckweight) and the teacher decides, through luffy, between letting
    the backgrounds weigh more and letting nami change them. With `heavy=True` (the teacher allowed it) the backgrounds
    still go to the floor and the build goes on.

Nothing here reads or writes anything outside `presentation/`; the engine draws every background at BOX, so a file larger
than that never shows more than it weighs.
"""
import io
import os
from pathlib import Path

import nakama

CAP = 2 * 1024 * 1024        # the design files of presentation/ together (creator, 2026-12-15: «dejemos el limite a 2MB»)
STEPS = (92, 75)             # JPEG quality, best first: 92 is what the engine embeds, 75 the floor (creator: «casi iguales»)
BOX = (1920, 1080)           # what the engine draws a background at (pptx_engine.BG_PX; a test keeps them equal)
LIMIT = "2 MB"               # CAP as the messages say it
CODE = nakama.TEXT | {".py"}  # carried but not design files: they weigh nothing worth counting

_tables = {}


def _known():
    """{luma quantization table: quality} of every JPEG quality Pillow writes: all 100 tables differ."""
    if not _tables:
        from PIL import Image
        for q in range(1, 101):
            buf = io.BytesIO()
            Image.new("RGB", (16, 16)).save(buf, "JPEG", quality=q)
            with Image.open(buf) as image:
                _tables[tuple(image.quantization[0])] = q
    return _tables


def quality(image):
    """The JPEG quality an opened image was saved at (read from its own table), or None when it is not a JPEG (a PNG, an
    MPO) or its table is not one of Pillow's."""
    if image.format != "JPEG":
        return None
    return _known().get(tuple(image.quantization[0]))


def design_files(hidden):
    """[(name relative to presentation/, path)] of every design file Nakama.txt carries: under presentation/, with the
    rules of `nakama.carried`, and neither code nor text."""
    hidden = Path(hidden)
    work = hidden / "presentation"
    out = []
    for path in work.rglob("*") if work.is_dir() else ():
        rel = path.relative_to(hidden)
        if not path.is_file() or path.is_symlink() or path.name in nakama.SYSTEM or path.name.startswith("~$"):
            continue
        if any(part in nakama.SKIP_DIRS for part in rel.parts[:-1]) or path.suffix.lower() in nakama.SKIP_SUFFIXES:
            continue
        if path.suffix.lower() in CODE:
            continue
        out.append((path.relative_to(work).as_posix(), path))
    return sorted(out)


def _flatten(path):
    """The picture as the engine draws it, opened and fully read: RGB (transparency dropped, as pptx_engine does)."""
    from PIL import Image
    with Image.open(path) as image:
        own = quality(image)
        size = image.size
        image.load()
        return image.convert("RGB"), own, size


def _encode(picture, size, q):
    """JPEG bytes of the picture at quality q; a side larger than BOX shrinks to it (the engine stretches to BOX
    anyway, so the slide looks the same) and a smaller side is never enlarged."""
    from PIL import Image
    target = (min(size[0], BOX[0]), min(size[1], BOX[1]))
    if target != size:
        picture = picture.resize(target, Image.LANCZOS)
    buf = io.BytesIO()
    picture.save(buf, "JPEG", quality=q, optimize=True)
    return buf.getvalue()


def _version(path, size_now, q, loaded):
    """What a background is at step q: None to leave it as it is (already at q or lower and within BOX, already below the
    floor, or its JPEG would not be lighter), else the new bytes. Nothing is ever written below STEPS[-1]."""
    picture, own, size = loaded
    inside = size[0] <= BOX[0] and size[1] <= BOX[1]
    if own is not None and (own < STEPS[-1] or (own <= q and inside)):
        return None
    data = _encode(picture, size, min(q, own) if own is not None else q)
    return data if len(data) < size_now else None


def _mb(size):
    return f"{size / (1024 * 1024):.1f}".replace(".", ",") + " MB"


def _kb(size):
    return f"{round(size / 1024):,}".replace(",", ".") + " KB"


def _unreachable(hidden, used):
    """The used background names that cannot be drawn on another computer, as a {name: why} dict: a file that does not
    travel (outside presentation/, in drafts/, previews/…) or one Pillow cannot read. A missing file is deckfile's."""
    from PIL import Image
    work = (Path(hidden) / "presentation").resolve()
    carried = {p.resolve() for _, p in design_files(hidden)}
    problems = {}
    for name in sorted(used):
        path = (work / name) if not Path(name).is_absolute() else Path(name)
        path = Path(os.path.normpath(path))
        if not path.is_file():
            continue
        if path.is_symlink() or path.resolve() not in carried:   # nakama.carried never carries a link
            problems[name] = "no viaja dentro de Nakama.txt"
            continue
        try:
            with Image.open(path) as image:
                image.load()
        except (OSError, Image.DecompressionBombError, SyntaxError, ValueError):
            problems[name] = "no se puede abrir (está dañado, cortado o tiene demasiados píxeles)"
    return problems


def fit(hidden, used, heavy=False):
    """Keep the design files of presentation/ within CAP. `used` is the names the design draws as backgrounds (relative
    to presentation/). Returns the notice line to print when something was written, None when nothing was; stops with
    SystemExit when a background cannot travel or be opened (deckimage) or when not even the floor fits (deckweight)."""
    hidden = Path(hidden)
    problems = _unreachable(hidden, used)
    if problems:
        # way-out: deckimage
        raise SystemExit(
            "Hay fondos del diseño que no pueden viajar a otra computadora dentro de Nakama.txt: " +
            "; ".join(f"«{name}» {why}" for name, why in problems.items()) +
            ". Si es un archivo que no viaja, copialo dentro de presentation/ con un guion de trabajo "
            '(por ejemplo Image.open(<el archivo>).save("fondos/x.jpg", "JPEG", quality=92)) y nombralo relativo a esa '
            "carpeta. Si no se puede abrir, cambiá ese fondo en diseno.py por otro del diseño o por uno que dibuja el "
            "motor (color, degradado, ruido, desenfoque, manchas), o dibujalo de nuevo si el guion que lo dibujó sigue "
            "en presentation/.")
    files = design_files(hidden)
    names = {rel for rel, _ in files}
    used = {Path(os.path.normpath(n)).as_posix() for n in used} & names
    total = sum(path.stat().st_size for _, path in files)
    if total <= CAP:
        return None
    sizes = {rel: path.stat().st_size for rel, path in files}
    loaded = {rel: _flatten(path) for rel, path in files if rel in used}
    chosen = None
    for q in STEPS:
        changes = {}
        for rel, path in files:
            data = _version(path, sizes[rel], q, loaded[rel]) if rel in loaded else None
            if data is not None:
                changes[rel] = data
        weight = sum(len(changes[rel]) if rel in changes else sizes[rel] for rel in sizes)
        chosen = (q, changes, weight)
        if weight <= CAP:
            break
    q, changes, weight = chosen
    if heavy and sum(size for rel, size in sizes.items() if rel not in used) > CAP:
        _floor(files, sizes, changes, used, heavy=True)   # the teacher allowed heavier backgrounds, nothing else
    if weight > CAP and not heavy:
        _floor(files, sizes, changes, used)
    if not changes:
        return None
    return _write(hidden, files, sizes, changes, used, q, total, weight)


def _floor(files, sizes, changes, used, heavy=False):
    ranked = sorted(((len(changes[rel]) if rel in changes else sizes[rel], rel) for rel, _ in files), reverse=True)
    listing = ", ".join(f"«{rel}» {_kb(size)}" + ("" if rel in used else " (no es un fondo del diseño)")
                        for size, rel in ranked)
    # way-out: deckweight
    raise SystemExit(
        f"Los archivos del diseño (presentation/) pesarían {_mb(sum(size for size, _ in ranked))} aun con los fondos en "
        f"JPEG calidad {STEPS[-1]}, y el máximo es {LIMIT} para que viajen en Nakama.txt: {listing}. "
        "1) Un archivo marcado «no es un fondo del diseño» que el código de la presentación no abre se mueve a drafts/ "
        '(en un guion de trabajo en presentation/: Path("fondos/x.png").replace("../drafts/x.png"); drafts/ no viaja y '
        "Kuma lo limpia; nunca se borra) y se arma de nuevo." + (
            f" Los fondos pueden pesar más, pero el permiso del docente es solo para los fondos: los archivos que no "
            f"son fondos del diseño suman más de {LIMIT} y no viajan así; no se le vuelve a preguntar al docente."
            if heavy else
        " 2) Si sobra peso con solo fondos del diseño, nami le "
        "devuelve a luffy esta pregunta fija para el docente, tal cual y sin nada más: «Los fondos de la presentación "
        "pesan más de lo esperado. ¿Qué prefiere?» con las opciones «Permitir que pesen más» / «Cambiarlos para aliviar "
        "el peso». «Permitir que pesen más»: escribí heavy_backgrounds=True en la llamada a deck_job.run(...) de "
        "armar.py y armá de nuevo; los fondos se achican igual hasta calidad 75, la armada sigue y no se vuelve a "
        "preguntar por esos archivos. «Cambiarlos para aliviar el peso»: en diseno.py cambiá el fondo de imagen más "
        "pesado por uno que dibuja el motor, lo más parecido que se pueda (color, degradado, ruido, desenfoque, "
        "manchas: viajan como código y no pesan), movelo a drafts/ y armá de nuevo; repetí con el siguiente más pesado "
        "hasta que arme."))


def _write(hidden, files, sizes, changes, used, q, total, weight):
    """Write each changed file beside itself and swap it in (os.replace, the cage allows both ends in presentation/);
    a file it cannot write (held by another program, no space, no permission) is left as it is and said. Returns the
    notice."""
    paths = dict(files)
    done, left, final = [], [], total
    for rel, data in sorted(changes.items(), key=lambda item: -sizes[item[0]]):
        path = paths[rel]
        tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
        try:
            tmp.write_bytes(data)
            os.replace(tmp, path)
        except OSError as error:
            left.append((rel, error.strerror or type(error).__name__))
            try:
                tmp.unlink()
            except OSError:
                pass
            continue
        done.append(f"«{rel}» {_kb(sizes[rel])} → {_kb(len(data))}")
        final += len(data) - sizes[rel]
    parts = []
    if done:
        parts.append(f"Imágenes del diseño: pesaban {_mb(total)} y ahora {_mb(final)}, en JPEG calidad {q} y de "
                     f"1920×1080 o menos, para viajar en Nakama.txt: {', '.join(done)}.")
    if left:
        text = "; ".join(f"no se pudo achicar «{rel}» ({why}); se intenta de nuevo en la próxima armada"
                         for rel, why in left)
        parts.append(text + (f"; sigue pesando más de {LIMIT} hasta la próxima armada." if final > CAP else "."))
    elif final > CAP:
        parts.append(f"Los fondos pesan más de lo esperado ({_mb(final)}) porque usted lo permitió.")
    others = sorted(rel for rel, _ in files if rel not in used)
    if others and done:
        parts.append("No son fondos del diseño: " + ", ".join(f"«{rel}»" for rel in others) +
                     "; si la presentación no los usa, movelos a drafts/.")
    if not done and not left:
        return None
    return " ".join(parts) + (" No hace falta hacer nada." if not left and final <= CAP else "")
