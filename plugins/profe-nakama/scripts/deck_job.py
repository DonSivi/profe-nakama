"""One call that builds the deck, checks it and draws its previews, and says only what is wrong (creator, 2026-12-01:
«1, 2 y 4 me parece muy bien!»; odd/tasks/presentacion-consumo.md, S1).

nami's deck script (engine.md) is a short work script in the topic's hidden folder, `presentation/armar.py`, that
calls run(); the launcher runs it in the cage like any work script, so the slide code still writes only inside the
hidden folder. run() reads the job's own parts from the work area: contenido.py (SLIDES), diseno.py (imported by the
slide files) and diapositivas/ (one file per slide).

The deck's files travel inside Nakama.txt to other computers (group 9 part 2a), so they never name a folder or a file of
this computer. Inside a job (a topic.json beside the work area) run() gives the topic's own fonts (<hidden>/fonts),
photo folder (<hidden>/images), photo index and credits, ignoring any it is given; `teacher=True` is the delivered deck
and `redo="pendientes"` the slides still waiting for their photo. Before building, the code is scanned for a folder or a
file of this computer (way out jobpath), and a file it opens that is not here stops with its name (way out deckfile).
After the slides' code is loaded, the design files of presentation/ are kept within 2 MB by the program itself
(design_images.fit): it says what it shrank, and stops only for a background that cannot travel or be opened (way out
deckimage) or when not even JPEG quality 75 fits (way out deckweight); `heavy_backgrounds=True` is the teacher having
allowed the backgrounds to weigh more, and travels as code.

  - No delivered deck yet (first outcome): builds every slide of contenido.py into drafts/<title>.pptx. A deck
    already delivered is never rebuilt (nota 107): then `teacher` is required.
  - The teacher's deck (next outcomes, or a fix to a delivered deck): adds the slides of `outcome` to a copy of it
    with pptx_merge.add, her slides kept byte for byte. `redo` names the delivered slides of that outcome rebuilt;
    `drop_titles` the titles of delivered slides that leave the deck (the old version of a retitled slide).
  - `changed`: the keys of the slides a fix touched; only they are previewed.
  - `paused`: keys left out of this build until their builder is finished.

The checks are the delivery gate's own (deliver.py): the same checks, the same scope (the whole deck before the first
delivery; on the teacher's deck the slides this change made) and the controls the teacher forced left out, so
«APROBADO» here is what the gate will say. Delivering stays deliver.py's job, run as a plugin program on its own.
"""
import contextlib
import errno
import json
import os
import re
import string
import struct
import sys
from pathlib import Path, PureWindowsPath

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))


def outcomes(slides):
    """The learning outcome of each slide: a content slide's own «ra», a section slide the outcome of the next
    content slide (its theme opens there), the cover and the closing none."""
    found = [c.get("ra") if c.get("tipo") == "contenido" else None for c in slides]
    following = None
    for i in range(len(slides) - 1, -1, -1):
        if slides[i].get("tipo") == "contenido":
            following = found[i]
        elif slides[i].get("tipo") == "seccion":
            found[i] = following
    return found


def _clean(text):
    return " ".join(str(text).split())


def _titles(deck):
    """The visible title of every slide of a deck, spaces tidied."""
    import pptx_checks as chk
    from pptx import Presentation
    titles = []
    for slide in Presentation(str(deck)).slides:
        shape = chk._title(slide)
        titles.append(_clean(shape.text_frame.text) if shape is not None and shape.has_text_frame else "")
    return titles


def _span(numbers):
    """«3-8, 12» for the report."""
    parts, start = [], None
    for i, n in enumerate(numbers):
        if start is None:
            start = n
        if i + 1 == len(numbers) or numbers[i + 1] != n + 1:
            parts.append(str(start) if start == n else f"{start}-{n}")
            start = None
    return ", ".join(parts)


def pending_rows(deck, pending):
    """The images stage handoff (images.md): every pending frame left in the deck, with what to look for and its size."""
    import pptx_engine as pe
    from pptx import Presentation
    rows = []

    def walk(shapes, n):
        for sh in shapes:
            if sh.name.startswith(pe.PENDING):
                key = sh.name[len(pe.PENDING):]
                rows.append(dict(diapositiva=n, clave=key, buscar=(pending or {}).get(key, key),
                                 palabras=list(pe.D.searches.get(key, [])),
                                 ancho=round(sh.width / 9525), alto=round(sh.height / 9525)))
            elif sh.shape_type == pe.MSO_SHAPE_TYPE.GROUP:   # a frame a builder put in a group of its own
                walk(sh.shapes, n)
    for n, slide in enumerate(Presentation(str(deck)).slides, 1):
        walk(slide.shapes, n)
    return rows


PLACED = "placed.json"   # images/placed.json: the fingerprints of the pictures the plugin put in its slides (travels)
TEACHER_PICTURE = "Imagen del docente: "


def _pixel_print(blob):
    """The fingerprint of what a picture shows: the sha256 of its width, height and decoded RGB pixels, so a program that
    re-encodes a PNG without changing its pixels leaves it recognised. None when the bytes are not an image."""
    import hashlib
    import io
    from PIL import Image
    try:
        with Image.open(io.BytesIO(blob)) as im:
            rgb = im.convert("RGB")
            return hashlib.sha256(f"{rgb.width}x{rgb.height}:".encode() + rgb.tobytes()).hexdigest()
    except Exception:   # an unreadable picture has no fingerprint, never a failure
        return None


def _slot_pictures(slide, pixels=False):
    """[(photo key, role, [sha256 of each picture])] for the slide's photos and frames, found by the names the engine
    gives them. Roles: «foto» (the plugin's photo, `Imagen: <key>`), «marco» (a frame waiting for its photo,
    PENDING<key>: its default image, or no picture at all for an old empty frame), «docente» (a picture carried as
    the teacher's) and «relleno» (an old frame the teacher filled as a shape with «Formato de forma ▸ Relleno»).
    With `pixels=True` each item also carries, last, the pixel fingerprint of each picture (`_pixel_print`), decoded only for
    the frames' default images (role «marco»; None for the rest)."""
    import hashlib
    import pptx_engine as pe
    from pptx.oxml.ns import qn

    def hashes(el, only=None, decode=False):
        """(sha256 of each picture, pixel fingerprint of each) of the pictures in `el`; of those named `only` when given
        (a design's group holds decoration pictures too, which are never the frame's)."""
        out, prints = [], []
        for pic in el.iter(qn("p:pic")):
            if only is not None and pic.find("./*/" + qn("p:cNvPr")).get("name") != only:
                continue
            for blip in pic.iter(qn("a:blip")):
                try:
                    blob = slide.part.related_part(blip.get(qn("r:embed"))).blob
                    out.append(hashlib.sha256(blob).hexdigest())
                    prints.append(_pixel_print(blob) if decode else None)
                except (KeyError, AttributeError, TypeError):
                    out.append(None)   # a linked or broken picture: unknown bytes, never the plugin's
                    prints.append(None)
        return out, prints

    found = []

    def add(key, role, el=None, only=None):
        hashed, prints = hashes(el, only, pixels and role == "marco") if el is not None else ([], [])
        found.append((key, role, hashed, prints) if pixels else (key, role, hashed))

    def walk(parent):
        for el in parent:
            nv = el.find("./*/" + qn("p:cNvPr"))
            name = nv.get("name", "") if nv is not None else ""
            if name.startswith(pe.PENDING):
                key = name[len(pe.PENDING):]
                if el.tag == qn("p:sp"):
                    filled = el.find(qn("p:spPr") + "/" + qn("a:blipFill")) is not None
                    add(key, "relleno" if filled else "marco")
                else:
                    add(key, "marco", el, name)
            elif name.startswith("Imagen: ") and el.tag == qn("p:pic"):
                add(name[len("Imagen: "):], "foto", el)
            elif name.startswith(TEACHER_PICTURE):
                add(name[len(TEACHER_PICTURE):], "docente", el)
            elif el.tag == qn("p:grpSp"):
                walk(el)
    walk(slide.shapes._spTree)
    return found


def _valid_shot(toma):
    return (isinstance(toma, dict) and isinstance(toma.get("foco"), list) and len(toma["foco"]) == 2
            and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in toma["foco"])
            and isinstance(toma.get("invertida"), bool) and isinstance(toma.get("alt"), str)
            and isinstance(toma.get("contenido"), bool))


def _read_placed(hidden):
    """images/placed.json as {slide key: {photo key: {"foto": [...], "marco": [...]}}}, each slot with its
    «marco_pixeles» (the pixel fingerprints of the default images) and «toma» (the photo's shot: «foco» [x, y],
    «invertida», «alt», «contenido») when it has them; {} when missing or damaged (every picture is then judged by the
    slide-level record, which errs towards the teacher). A «marco_pixeles» or «toma» that is damaged is ignored for its
    slot alone, never making the whole file unreadable."""
    try:
        placed = json.loads((Path(hidden) / "images" / PLACED).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    ok = isinstance(placed, dict) and all(
        isinstance(slots, dict) and all(isinstance(slot, dict) and all(
            isinstance(slot.get(role, []), list) for role in ("foto", "marco")) for slot in slots.values())
        for slots in placed.values())
    if not ok:
        return {}
    for slots in placed.values():
        for slot in slots.values():
            if not (isinstance(slot.get("marco_pixeles", []), list)
                    and all(isinstance(h, str) for h in slot.get("marco_pixeles", []))):
                del slot["marco_pixeles"]
            if "toma" in slot and not _valid_shot(slot["toma"]):
                del slot["toma"]
    return placed


def _add_placed(hidden, additions):
    """Add `additions` ({slide key: {photo key: {"foto": [...], "marco": [...], "marco_pixeles": [...], "toma": {...}}}})
    to images/placed.json: the lists are additive (older fingerprints stay, so a picture of an earlier build is still
    known), a «toma» replaces the earlier one. Written whole through a temporary file, only when something changed."""
    placed = _read_placed(hidden)
    changed = False
    for key, slots in additions.items():
        for photo, new in slots.items():
            slot = placed.setdefault(key, {}).setdefault(photo, {"foto": [], "marco": []})
            for role in ("foto", "marco", "marco_pixeles"):
                for h in new.get(role, []):
                    if h and h not in slot.setdefault(role, []):
                        slot[role].append(h)
                        changed = True
            if "toma" in new and slot.get("toma") != new["toma"]:
                slot["toma"] = new["toma"]
                changed = True
    if changed:
        path = Path(hidden) / "images" / PLACED
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(PLACED + ".tmp")
        tmp.write_text(json.dumps(placed, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
        os.replace(tmp, path)


def record_placed(hidden, deck, keys, shots=None):
    """Add to images/placed.json what the engine just built into `deck`, whose slides are `keys` in order (None for a
    slide not to record: one the merge keeps from the teacher's deck): the fingerprints of its photos (`foto`) and
    waiting frames (`marco`, with the `marco_pixeles` of their default images, which survive a program that re-encodes
    the PNG), and each photo's shot (`toma`, from `shots`: the built deck's `.shots`, {(slide key, photo key): {focus,
    inverted, alt, content}}). Additive: older fingerprints stay."""
    from pptx import Presentation
    additions = {}
    for key, slide in zip(keys, Presentation(str(deck)).slides):
        if key is None:
            continue
        for photo, role, hashes, prints in _slot_pictures(slide, pixels=True):
            if role not in ("foto", "marco"):
                continue
            slot = additions.setdefault(key, {}).setdefault(photo, {})
            slot.setdefault(role, []).extend(hashes)
            if role == "marco":
                slot.setdefault("marco_pixeles", []).extend(prints)
        for (slide_key, photo), shot in (shots or {}).items():
            if slide_key == key:
                additions.setdefault(key, {}).setdefault(photo, {})["toma"] = dict(
                    foco=list(shot["focus"]), invertida=bool(shot["inverted"]), alt=shot["alt"],
                    contenido=bool(shot["content"]))
    _add_placed(hidden, additions)


def _whose(role, hashes, known, stamped, untouched):
    if not stamped or role in ("docente", "relleno"):
        return "teacher"
    if role == "marco" and not hashes:
        return "waiting"     # an old empty frame: nothing of hers in it
    if None in hashes:
        return "teacher"
    if known:
        if all(h in known.get("marco", []) for h in hashes):
            return "waiting"
        if all(h in known.get("foto", []) for h in hashes):
            return "plugin"
        return "teacher"
    if not untouched:
        return "teacher"
    return "waiting" if role == "marco" else "plugin"


def frame_pictures(deck, slide_keys, placed):
    """Whose is each photo and frame of the delivered `deck`: {(slide key, photo key): "waiting" | "plugin" |
    "teacher"}. `slide_keys` maps each slide key to its slide number in the deck; `placed` is images/placed.json.
    A picture whose bytes the plugin recorded for that slide and photo is the plugin's (its photo, or the default
    image of a frame still waiting); any other picture there is the teacher's. With nothing recorded for it (a job
    made before the record), a slide the plugin made and the teacher never touched is read by its names, and on a
    slide she touched the picture is hers. A deck without the plugin's stamp (re-saved by another program) is all
    hers. Every doubt keeps the teacher's picture."""
    import ownership
    import stamp
    from pptx import Presentation
    rank = {"waiting": 0, "plugin": 1, "teacher": 2}
    stamped = bool(stamp.read(deck)["version"])
    own = ownership.plugin_units(deck) if stamped else set()
    slides = list(Presentation(str(deck)).slides)
    result = {}
    for slide_key, n in slide_keys.items():
        slide = slides[n - 1]
        untouched = ownership.slide_hash(slide) in own
        for photo, role, hashes in _slot_pictures(slide):
            known = (placed or {}).get(slide_key, {}).get(photo)
            kind = _whose(role, hashes, known, stamped, untouched)
            if rank[kind] > rank.get(result.get((slide_key, photo)), -1):
                result[(slide_key, photo)] = kind
    return result


def _merged_images(merged, built, built_path):
    """The photos and pending frames of the whole merged deck, as write_credits reads them (`.images`: [(slide, key,
    kind)]): found by the names the engine gives them («Imagen: <key>» alone or «Foto: <key>» as a group of an older
    version, PENDING<key>), groups a builder named opened; a photo of the outcome just
    built that carries a name of its own keeps its place by its slide's title."""
    import types
    import pptx_engine as pe
    from pptx import Presentation
    found = []

    def walk(shapes, n):
        # not pptx_engine._all_shapes: a matched photo or pending frame is a group whose inner parts are no photos,
        # so the walk stops there and descends only into other groups
        for sh in shapes:
            if sh.name.startswith("Foto: "):
                found.append((n, sh.name[len("Foto: "):], "foto"))
            elif sh.name.startswith("Imagen: ") and sh.shape_type == pe.MSO_SHAPE_TYPE.PICTURE:
                found.append((n, sh.name[len("Imagen: "):], "foto"))   # a photo alone in its frame
            elif sh.name.startswith(pe.PENDING):
                found.append((n, sh.name[len(pe.PENDING):], "pendiente"))
            elif sh.shape_type == pe.MSO_SHAPE_TYPE.GROUP:
                walk(sh.shapes, n)
    for n, slide in enumerate(Presentation(str(merged)).slides, 1):
        walk(slide.shapes, n)
    keys = {k for _, k, _ in found}
    titles = _titles(merged)
    draft_titles = _titles(built_path)
    for n, key, kind in built.images:
        if key not in keys:
            title = draft_titles[n - 1] if n <= len(draft_titles) else None
            if title in titles:
                found.append((titles.index(title) + 1, key, kind))
    return types.SimpleNamespace(images=found)


def without_slides(deck, titles, out):
    """A copy of `deck` without the slides whose visible title is in `titles` (the old version of a retitled slide),
    written to `out`: only presentation.xml and its relationships change, every other byte is kept. Returns the
    titles not found."""
    import zipfile
    wanted = {_clean(t) for t in titles}
    found = _titles(deck)
    with zipfile.ZipFile(deck) as zin:
        rels = zin.read("ppt/_rels/presentation.xml.rels").decode("utf8")
        pres = zin.read("ppt/presentation.xml").decode("utf8")
        ids = re.findall(r'<p:sldId [^>]*r:id="(rId\d+)"', pres)
        dropped = set()
        for rid, title in zip(ids, found):
            if title in wanted:
                pres = re.sub(r'<p:sldId [^>]*r:id="%s"\s*/>' % rid, "", pres, count=1)
                rels = re.sub(r'<Relationship [^>]*?Id="%s"[^>]*/>' % rid, "", rels, count=1)
                dropped.add(title)
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zout:
            for item in zin.infolist():
                data = zin.read(item.filename)
                if item.filename == "ppt/presentation.xml":
                    data = pres.encode("utf8")
                elif item.filename == "ppt/_rels/presentation.xml.rels":
                    data = rels.encode("utf8")
                zout.writestr(item, data)
    return sorted(wanted - dropped)


def _refuse(message):
    # invariant: a wrong call of the crew's work script, refused before anything is built; it refuses no document
    raise SystemExit(message)


def _short(text, limit=100):
    """The text shortened in the middle past `limit` characters, so the end of a path stays visible."""
    text = " ".join(str(text).split())
    keep = limit // 2 - 1
    return text if len(text) <= limit else text[:keep] + "…" + text[-keep:]


def _machine_paths(work, hidden):
    """Stop before building when the deck's code names a folder or a file of this computer (way out jobpath)."""
    import job_paths
    main = sys.argv[0] if sys.argv and sys.argv[0] and Path(sys.argv[0]).resolve().parent == work.resolve() else None
    found = job_paths.scan(job_paths.loaded_files(work, main), job_paths.roots(hidden))
    if found:
        # way-out: jobpath
        raise SystemExit(
            "El código de la presentación nombra carpetas o archivos de esta computadora; en otra computadora el "
            "material no podría seguir: " + "; ".join(f"{name} línea {line}: «{_short(text)}» ({why})"
                                                      for name, line, text, why in found) +
            ". Escribí teacher=True para la presentación entregada, guardá cualquier otro archivo del diseño en "
            'presentation/ nombrándolo relativo a esa carpeta (por ejemplo "fondos/papel.png") y, en un texto que '
            "muestre una carpeta, usá una genérica («C:\\Users\\Estudiante\\Documentos»); el programa da las "
            "fuentes, las fotos, el índice y los créditos del tema.")


def _covers(family, name):
    """True when a font family serves a typeface name the way preview.font_file matches it: the name is the family or
    starts with the family and a space («Lexend» serves «Lexend SemiBold»)."""
    return name == family or name.startswith(family + " ")


def _families_in(fonts):
    """The families of the font files (.ttf, .otf, .ttc faces) of a folder, as preview.use_fonts indexes them; a file
    that cannot be read has none."""
    import font_files
    import preview
    found = set()
    folder = Path(fonts)
    for path in sorted(folder.iterdir()) if folder.is_dir() else []:
        if path.suffix.lower() not in (".ttf", ".otf", ".ttc") or not _readable_font(path):
            continue    # a file cut short serves no family either, so the rescue writes it again
        try:
            for index in range(font_files.count(path)):
                found.add(preview.font_names(path, index)[0])
        except (OSError, ValueError, KeyError, IndexError, struct.error):
            continue    # a damaged file serves no family; the stop below names what is missing
    return found


def _rescue_fonts_from_the_deck(hidden, fonts, missing):
    """An older Nakama.txt carried no fonts: write into `fonts` the faces the delivered deck embeds for a family the
    design declares and the folder lacks (a face written whole, uncompressed, with every letter a Spanish text needs,
    and one a deck may embed), named «<typeface> <slot>.ttf»; never replacing a file. The deck is a rescue and no more:
    the teacher may have saved it again with another program, so what it does not hold whole is never taken."""
    import font_census
    import font_files
    import job_paths
    import preview
    approved = job_paths.approved(hidden)
    decks = [p for p in (approved.files if approved else []) if p.suffix.lower() == ".pptx"]
    decks += [p for p in (approved.ambiguous.get("presentaciones", []) if approved else []) if p not in decks]
    needed = set(map(ord, string.ascii_letters + string.digits + font_census.SPANISH))
    for deck in decks:
        for typeface, slot, font in font_files.from_deck(deck):
            try:
                family = preview.font_names(Path(typeface), 0, font)[0]
                if (font_files.refusal(font) or not any(_covers(family, name) for name in missing)
                        or not _covers(family, typeface) or not needed <= font_census.characters(font)):
                    continue
            except (OSError, ValueError, KeyError, IndexError, struct.error):
                continue    # bytes that are no usable font are not taken
            name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", f"{typeface} {slot}").strip(" .") + ".ttf"
            target = fonts / name
            if target.exists() and _readable_font(target):
                continue        # never replacing a whole file; one cut short (a rescue interrupted) is written again
            fonts.mkdir(parents=True, exist_ok=True)
            part = target.with_name(target.name + ".tmp")
            try:
                part.write_bytes(font)      # whole or nothing: a rescue cut short never leaves half a font behind
                os.replace(part, target)
            except OSError:
                part.unlink(missing_ok=True)


def _readable_font(path):
    """True when a font file is whole: every table of every face lies inside the file (a copy cut short does not),
    and every face can be read the way _families_in reads them."""
    import font_files
    import preview
    try:
        data = Path(path).read_bytes()
        for base in font_files.offsets(data):
            if any(off + ln > len(data) for _cs, off, ln in font_files.directory(data, base).values()):
                return False
        for index in range(font_files.count(path)):
            preview.font_names(path, index)
        return True
    except (OSError, ValueError, KeyError, IndexError, struct.error):
        return False


def _builds_the_delivered_deck(files):
    """True when the job's `files` call run with `teacher` (the delivered deck's own build): a design loaded before
    run then rescues its fonts as run would."""
    import ast
    for path in files:
        try:
            tree = ast.parse(Path(path).read_text(encoding="utf-8"))
        except (OSError, SyntaxError, UnicodeDecodeError):
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and any(
                    k.arg == "teacher" and not (isinstance(k.value, ast.Constant) and not k.value.value)
                    for k in node.keywords):
                return True
    return False


def _fonts_of_the_topic(hidden, work, families, title_font, body_font, rescue=None):
    """The topic's own fonts folder, with a face for every family the deck's files declare (the four `*_font`
    arguments and `families`). Nakama.txt carries the folder and restore refills it; when a family is still missing the
    delivered deck is the rescue (an older Nakama.txt), only where `rescue` (the delivered deck's own build: a new deck
    embeds the files its design names, which the rescue does not write; with `rescue` None, as use_design calls it, the
    job's files tell: a call with `teacher`); else a plain stop naming the families (way out fontsgone)."""
    import job_paths
    fonts = hidden / "fonts"
    declared = [f[0] for f in families if f] + [f for f in (title_font, body_font) if f]
    main = sys.argv[0] if sys.argv and sys.argv[0] and Path(sys.argv[0]).resolve().parent == work.resolve() else None
    files = job_paths.loaded_files(work, main)
    if rescue is None:
        rescue = _builds_the_delivered_deck(files)
    for name in job_paths.declared_families(files):
        if name not in declared:
            declared.append(name)
    declared = list(dict.fromkeys(declared))

    def missing():
        have = _families_in(fonts)
        return [name for name in declared if not any(_covers(fam, name) for fam in have)]

    gone = missing()
    if gone and rescue:
        _rescue_fonts_from_the_deck(hidden, fonts, gone)
        gone = missing()
    if gone or not job_paths.has_fonts(fonts):
        # way-out: fontsgone
        _refuse("Faltan en esta computadora las fuentes del diseño" + (f" ({', '.join(gone or declared)})" if gone or declared else "")
                + " y ni Nakama.txt ni la presentación entregada las traen completas. Copiá las del sistema con "
                f'font_census.py --copy "<familia>" "{fonts}" si la lista las tiene, descargá de nuevo esa misma familia '
                "en esa carpeta, o elegí otra familia con los criterios del diseño (workflow.md, fila «The deck's fonts "
                "(download)») y cambiala en el diseño: las diapositivas ya entregadas conservan la fuente anterior. "
                "Después volvé a armar.")
    return fonts


def _missing_name(exc):
    """The file or folder a missing-file error names, or None when the error is something else."""
    from pptx.exc import PackageNotFoundError
    if isinstance(exc, PackageNotFoundError):
        found = re.search(r"'([^']+)'", str(exc))
        return found.group(1) if found else str(exc)
    if isinstance(exc, OSError) and exc.errno == errno.ENOENT:
        return str(exc.filename) if exc.filename else str(exc)
    return None


def _environment(name):
    """True when a missing file is the plugin's or the Python's own, never the deck's: under the plugin folder, the
    Python's folders (sys.prefix, sys.base_prefix) or the plugin's data folder. A program the plugin launches is told
    apart by where the error comes from (`_launched`). A relative name (`fonts/x.ttf`, `papel.png`, `fondos`) is the
    deck's."""
    if not (Path(name).is_absolute() or PureWindowsPath(name).is_absolute()):
        return False
    homes = [HERE.parent, Path(sys.prefix), Path(sys.base_prefix)]
    if os.environ.get("CLAUDE_PLUGIN_DATA"):
        homes.append(Path(os.environ["CLAUDE_PLUGIN_DATA"]))
    try:
        target = Path(name)
        resolved = target.resolve()
        return any(target.is_relative_to(h) or resolved.is_relative_to(h.resolve()) for h in homes)
    except (OSError, ValueError):
        return False


def _launched(exc):
    """True when the missing-file error comes from starting a program (subprocess, e.g. a missing `soffice`): that
    is the computer's, never the deck's, whatever the program is called."""
    tb = exc.__traceback__
    while tb is not None:
        if Path(tb.tb_frame.f_code.co_filename).name == "subprocess.py":
            return True
        tb = tb.tb_next
    return False


@contextlib.contextmanager
def _net():
    """The deck's code opens a file or a folder that is not on this computer: stop with its name, never a traceback.
    A missing file of the plugin itself is a plugin defect and is raised as it is."""
    from pptx.exc import PackageNotFoundError
    try:
        yield
    except (OSError, PackageNotFoundError) as exc:
        name = _missing_name(exc)
        if name is None:
            raise
        if _launched(exc) or _environment(name):
            raise
        # way-out: deckfile
        raise SystemExit(
            f"No se encuentra «{name}», que el código de la presentación abre (un archivo o una carpeta). El material "
            "lleva solo lo que está en la carpeta del tema: guardá ese archivo en presentation/ y nombralo relativo a "
            "esa carpeta, o usá otro recurso del diseño; las fuentes, las fotos, el índice, los créditos y la "
            "presentación entregada los da el programa (teacher=True).") from None


def _the_delivered_deck(hidden, destination):
    """`teacher=True`: the deck named like the unit in presentaciones/, else the one deck the folder holds (a deck the
    teacher renamed, or re-saved from Google Slides or Keynote, which drops the stamp)."""
    import job_paths
    if destination is not None and destination.is_file():
        return destination
    found = job_paths.approved(hidden)
    decks = [p for p in (found.files if found else []) if p.suffix.lower() == ".pptx"]
    if decks:
        return decks[0]
    if found and found.ambiguous.get("presentaciones"):
        names = "; ".join(p.name for p in found.ambiguous["presentaciones"])
        _refuse(f"Hay varias presentaciones en presentaciones/ ({names}) y ninguna es la del tema: dejá solo esa en la "
                'carpeta, o escribí teacher="<nombre>.pptx" con la que es.')
    _refuse("teacher=True es la presentación ya entregada, y todavía no hay ninguna en presentaciones/: el primer RA "
            "se arma sin teacher.")


def run(title, families=(), fonts_dir=None, title_font=None, body_font=None, index_path=None, credits=None,
        teacher=None, outcome=None, redo=(), changed=(), paused=(), drop_titles=(), out_of_scope=(), pending=None,
        approximate=None, reasons=None, work=None, heavy_backgrounds=False):
    """Build, check and preview; print only what is wrong. Returns 0 on «APROBADO», 1 otherwise (the work script
    passes it to sys.exit)."""
    import ownership
    import presentation_pptx as pp
    import preview
    from pptx import Presentation
    name = str(title)
    if (not name.strip() or re.search(r'[<>:"/\\|?*\x00-\x1f]', name) or name.startswith(".")
            or name[-1] in ". "):   # what Windows refuses in a file name, on every system alike
        _refuse(f"El título «{title}» no puede ser el nombre de un archivo: sin < > : \" / \\ | ? *, sin punto al "
                "inicio y sin punto ni espacio al final.")
    work = Path(work or Path.cwd())
    hidden = work.parent
    if isinstance(redo, str):
        if redo != "pendientes":
            _refuse('redo es una lista de claves o "pendientes".')
        if not teacher:
            _refuse('redo="pendientes" necesita teacher=True y outcome=<RA>: son las diapositivas de ese RA que siguen '
                    "esperando su foto en la presentación entregada.")
        redo, pending_redo = (), True
    else:
        pending_redo = False
    record = {}
    if (hidden / "topic.json").is_file():
        try:
            record = json.loads((hidden / "topic.json").read_text(encoding="utf-8"))
        except ValueError:
            record = {}
        # Inside a job the program gives the topic's own folders and the deck's files name none of this computer's
        import pptx_engine
        _machine_paths(work, hidden)
        fonts_dir = _fonts_of_the_topic(hidden, work, families, title_font, body_font, rescue=bool(teacher))
        if not preview.FAMILIES:
            import pptx_checks
            pptx_checks.use_fonts(fonts_dir)
        pptx_engine.JOB = hidden
        pptx_engine.D.images = hidden / "images"
        index_path = hidden / "images" / "index.json"
        index_path, credits = (index_path, hidden / "presentacion" / "image-credits.md") if index_path.is_file() \
            else (None, None)
        if credits:
            credits.parent.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, str(work))
    import importlib
    with _net():
        contenido = importlib.import_module("contenido")
    del sys.path[0]       # the plugin's modules below are never the job's files of the same name
    slides = [c for c in contenido.SLIDES if c["key"] not in set(paused)]
    keys = [c["key"] for c in contenido.SLIDES]
    unknown = sorted(k for k in set(redo) | set(changed) | set(paused) if k not in keys)
    if unknown:
        _refuse(f"Estas claves no están en contenido.py: {', '.join(unknown)}.")
    both = sorted(set(paused) & (set(redo) | set(changed)))
    if both:
        _refuse(f"{', '.join(both)} está en paused y también en redo o changed: una diapositiva en pausa no se arma; "
                "quitala de una de las dos listas.")
    with _net():
        builders = pp.slide_builders(work / "diapositivas")
    if (hidden / "topic.json").is_file():   # the design files travel inside Nakama.txt: 2 MB at most, kept by the program
        import design_images
        notice = design_images.fit(hidden, pptx_engine.image_names(), heavy=heavy_backgrounds)
        if notice:
            print(notice)
    if pending is None:   # what to look for, as the design gave it to use_design (images.md handoff)
        import pptx_engine
        pending = dict(pptx_engine.D.pending)
    draft = hidden / "drafts" / f"{title}.pptx"
    fonts = str(fonts_dir) if fonts_dir else None
    destination = Path(record["folder"]) / "presentaciones" / f"{title}.pptx" if record.get("folder") else None
    draft.parent.mkdir(parents=True, exist_ok=True)
    if teacher is True:
        teacher = _the_delivered_deck(hidden, destination)
    elif isinstance(teacher, str) and teacher:
        given = Path(teacher)
        if not given.is_absolute() and record.get("folder"):    # a name: from the material folder or its presentaciones/
            given = next((c for c in (Path(record["folder"]) / teacher,
                                      Path(record["folder"]) / "presentaciones" / teacher) if c.is_file()), given)
        teacher = given
    if teacher and not Path(teacher).is_file():
        _refuse(f"La presentación del docente «{Path(teacher).name}» no se encuentra en esta computadora: "
                "teacher=True es la ya entregada en presentaciones/.")
    if teacher:
        if outcome is None:
            _refuse("Con la presentación del docente hace falta outcome=<número del RA que se agrega o se corrige>.")
        import pptx_merge as pm
        sequence = [c for c, ra in zip(slides, outcomes(slides)) if ra == outcome]
        if not sequence:
            _refuse(f"contenido.py no tiene diapositivas del RA {outcome}.")
        outside = sorted(k for k in set(redo) | set(changed) if k not in {c["key"] for c in sequence})
        if outside:
            _refuse(f"Solo se rehacen diapositivas del RA {outcome}: {', '.join(outside)} es de otro. Corregí cada "
                    "RA con su propio outcome.")
        if pending_redo:
            redo = sorted(pm.pending_keys(str(teacher), sequence))
        base = Path(teacher)
        if drop_titles:
            base = hidden / "drafts" / f"{title}-sin-retituladas.pptx"
            missing = without_slides(teacher, drop_titles, base)
            if missing:
                _refuse(f"La presentación del docente no tiene diapositivas con estos títulos: {'; '.join(missing)}.")
        before = {ownership.slide_hash(s) for s in Presentation(str(base)).slides}
        # only this outcome's slides; `draft` is the merged deck
        outcome_draft = hidden / "drafts" / f"{title}-borrador.pptx"
        _, existing, _, _, _ = pm.plan(str(base), sequence)
        with _net():
            report, built = pm.add(str(base), str(draft), sequence, builders, draft=str(outcome_draft), redo=set(redo))
        if (hidden / "topic.json").is_file():   # only the slides that enter the merged deck; never the merged deck
            kept = set(existing) - set(redo)
            record_placed(hidden, outcome_draft, [None if c["key"] in kept else c["key"] for c in sequence], built.shots)
        print(report)   # the teacher's package keeps her embedded fonts, as with pptx_merge.add alone
        if index_path and credits:   # every photo of the merged deck, the earlier outcomes' included (CC BY)
            images = _merged_images(merged=draft, built=built, built_path=outcome_draft)
            pp.write_credits(images, index_path, credits, approximate, reasons, pending)
    else:
        if destination is not None and destination.is_file():
            _refuse(f"La presentación ya está entregada ({destination.name}): nunca se rehace (nota 107). Agregá o "
                    "corregí con teacher=True y outcome=<RA>.")
        before = None
        with _net():
            built = pp.build(slides, builders, draft, families=families, fonts_dir=fonts, title_font=title_font,
                     body_font=body_font, index_path=index_path, credits=credits, approximate=approximate,
                     reasons=reasons, pending=pending, replace=True)
        if (hidden / "topic.json").is_file():
            record_placed(hidden, draft, [c["key"] for c in slides], built.shots)
    deck_slides = list(Presentation(str(draft)).slides)
    titles = _titles(draft)
    wanted = {_clean(c["titulo"]) for c in slides if c["key"] in set(changed)}
    if teacher and changed:
        numbers = [n for n, t in enumerate(titles, 1) if t in wanted]
    elif teacher:
        numbers = [n for n, s in enumerate(deck_slides, 1) if ownership.slide_hash(s) not in before]
    elif changed:
        numbers = [n for n, c in enumerate(slides, 1) if c["key"] in set(changed)]
    else:
        numbers = list(range(1, len(deck_slides) + 1))
    print(f"Armada: {draft.name} ({len(deck_slides)} diapositivas; vista previa: {_span(numbers) or 'ninguna'})")
    rows = pending_rows(draft, pending)
    handoff = hidden / "presentacion" / "pending-images.json"
    handoff.parent.mkdir(parents=True, exist_ok=True)
    handoff.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf8")

    import deliver
    import way_outs
    own, scope = ownership.after_fix(teacher, draft) if teacher else (None, None)
    raw = deliver.raw_problems(str(draft), "presentacion", fonts, list(out_of_scope), index_path, scope=scope, own=own)
    if destination is not None:
        try:
            import forced
            raw = forced.without(raw, forced.controls("presentacion", destination))
        except Exception:
            pass   # as in deliver.py: forced preferences that cannot be read count as none
    found = deliver._joined(raw)
    total = sum(len(items) for _, items in found)
    for group, items in found:   # only the failures, each with its way out (nota 43)
        print(f"{group}: {len(items)}")
        for item in items[:50]:
            print(f"   {item}")
        for line in way_outs.lines(group, items):
            print(line)
    if numbers:
        previews = hidden / "previews"
        previews.mkdir(parents=True, exist_ok=True)
        preview.use_fonts(fonts)
        thumbs, made = [], []
        for n in numbers:
            image = preview.render_slide(deck_slides[n - 1])
            image.save(previews / f"diapositiva-{n:02d}.png")
            thumbs.append((n, preview.thumbnail(image)))   # only the small copy, until its sheet is drawn
            if len(thumbs) == preview.SHEET_SLIDES:
                made += preview.sheets(thumbs, previews)
                thumbs = []
        made += preview.sheets(thumbs, previews)
        print(f"Vista previa en {previews}: mirar las hojas de esta corrida; abrir diapositiva-NN.png solo si una "
              "se ve mal")
        for path, shown in made:
            print(f"   {path.name} (diapositivas {_span(shown)})")
    print("APROBADO" if not total else f"NO APROBADO: {total} falla(s)")
    return 1 if total else 0
