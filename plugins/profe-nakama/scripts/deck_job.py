"""One call that builds the deck, checks it and draws its previews, and says only what is wrong (creator, 2026-12-01:
«1, 2 y 4 me parece muy bien!»; odd/tasks/presentacion-consumo.md, S1).

nami's deck script (engine.md) is a short work script in the topic's hidden folder, `presentation/armar.py`, that
calls run(); the launcher runs it in the cage like any work script, so the slide code still writes only inside the
hidden folder. run() reads the job's own parts from the work area: contenido.py (SLIDES), diseno.py (imported by the
slide files) and diapositivas/ (one file per slide).

The deck's files travel inside Nakama.txt to other computers (group 9 part 2a), so they never name a folder or a file of
this computer. Inside a job (a topic.json beside the work area) run() gives the topic's own fonts (<hidden>/fonts),
photo folder (<hidden>/images), photo index and credits, ignoring any it is given; `teacher=True` is the delivered deck
and `redo="pendientes"` the photos stage: each frame that still shows the default image, on any slide, gets its
downloaded photo in place (_photo_stage), without rebuilding a slide. Before building, the code is scanned for a folder or
a file of this computer (way out jobpath), and a file it opens that is not here stops with its name (way out deckfile).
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


def pending_rows(deck, pending, frames=None):
    """The images stage handoff (images.md): one row per (slide, photo key) that still has a frame showing the plugin's
    default image, whichever slide it is on and whatever the teacher did to the slide around it; what to look for and the
    size of its picture as shown (groups opened, so a design's frame is one row, never the block of colour around it).
    A frame she filled or deleted, an old dashed frame and one whose size cannot be told give no row. `frames` is
    `_frames` of the deck; without it the deck is read as a fresh build."""
    import pptx_engine as pe
    frames = _frames(deck, {}, fresh=True) if frames is None else frames
    rows, seen = [], set()
    for f in frames:
        if (f["role"] != "marco" or f["verdict"] != "waiting" or f["kind"] != "pic" or not f["size"]
                or min(f["size"]) <= 0 or (f["n"], f["key"]) in seen):
            continue
        seen.add((f["n"], f["key"]))
        rows.append(dict(diapositiva=f["n"], clave=f["key"], buscar=(pending or {}).get(f["key"], f["key"]),
                         palabras=list(pe.D.searches.get(f["key"], [])),
                         ancho=round(f["size"][0]), alto=round(f["size"][1])))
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


def _blobs(slide, el, only=None, decode=False):
    """(sha256 of each picture, pixel fingerprint of each) of the pictures in `el`; of those named `only` when given (a
    design's group holds decoration pictures too, which are never the frame's). A linked or broken picture has no bytes:
    None, never the plugin's."""
    import hashlib
    from pptx.oxml.ns import qn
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
                out.append(None)
                prints.append(None)
    return out, prints


def _named(slide):
    """(photo key, role, element, picture name) for every element of the slide the engine's names mark, groups opened.
    Roles: «foto» (the plugin's photo, `Imagen: <key>`), «marco» (a frame waiting for its photo, PENDING<key>: its default
    image, or no picture at all for an old empty frame; `picture name` is the name of the pictures that are its own),
    «docente» (a picture carried as the teacher's) and «relleno» (an old frame the teacher filled as a shape with
    «Formato de forma ▸ Relleno»)."""
    import pptx_engine as pe
    from pptx.oxml.ns import qn

    def walk(parent):
        for el in parent:
            nv = el.find("./*/" + qn("p:cNvPr"))
            name = nv.get("name", "") if nv is not None else ""
            if name.startswith(pe.PENDING):
                key = name[len(pe.PENDING):]
                if el.tag == qn("p:sp"):
                    filled = el.find(qn("p:spPr") + "/" + qn("a:blipFill")) is not None
                    yield key, "relleno" if filled else "marco", el, None
                else:
                    yield key, "marco", el, name
            elif name.startswith("Imagen: ") and el.tag == qn("p:pic"):
                yield name[len("Imagen: "):], "foto", el, None
            elif name.startswith(TEACHER_PICTURE):
                yield name[len(TEACHER_PICTURE):], "docente", el, None
            elif el.tag == qn("p:grpSp"):
                yield from walk(el)
    yield from walk(slide.shapes._spTree)


def _slot_pictures(slide, pixels=False):
    """[(photo key, role, [sha256 of each picture])] for the slide's photos and frames, found by the names the engine
    gives them (`_named`). With `pixels=True` each item also carries, last, the pixel fingerprint of each picture
    (`_pixel_print`), decoded only for the frames' default images (role «marco»; None for the rest)."""
    from pptx.oxml.ns import qn
    found = []
    for key, role, el, only in _named(slide):
        hashed, prints = ([], []) if el.tag == qn("p:sp") else _blobs(slide, el, only, pixels and role == "marco")
        found.append((key, role, hashed, prints) if pixels else (key, role, hashed))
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


def _whose(role, hashes, known, stamped, untouched, prints=None):
    """«waiting» (the plugin's default image in a frame), «plugin» (its photo) or «teacher» for one picture. `known` is
    what placed.json holds for its photo key (None when nothing); `prints` (a function giving the pixel fingerprints of
    the pictures) is asked only when the bytes of a frame's image are not the recorded ones. The roles never mix: a
    frame is waiting only with a default image the plugin recorded, a photo is the plugin's only with a crop it recorded.
    A record that holds no frame fingerprint (an old job: only the photo its stage put in a draft) says nothing about a
    frame, which is judged as on an old job, by whether its slide is untouched."""
    if not stamped or role in ("docente", "relleno"):
        return "teacher"
    if role == "marco" and not hashes:
        return "waiting"     # an old empty frame: nothing of hers in it
    if not hashes or None in hashes:
        return "teacher"
    if known and (role != "marco" or known.get("marco") or known.get("marco_pixeles")):
        if role == "marco":
            if all(h in known.get("marco", []) for h in hashes):
                return "waiting"
            pixels = known.get("marco_pixeles", [])
            if pixels and prints is not None and all(p and p in pixels for p in prints()):
                return "waiting"
            return "teacher"
        return "plugin" if all(h in known.get("foto", []) for h in hashes) else "teacher"
    if not untouched:
        return "teacher"
    return "waiting" if role == "marco" else "plugin"


def _slide_parts(deck):
    """The part name of each slide of the deck, in the order of the deck, as the package names them («ppt/slides/
    slide3.xml»): python-pptx renames the parts when it loads a deck whose slides were moved, so its names are not the
    package's."""
    import posixpath
    import zipfile
    from lxml import etree
    from pptx.oxml.ns import qn
    with zipfile.ZipFile(deck) as z:
        order = [s.get(qn("r:id")) for s in etree.fromstring(z.read("ppt/presentation.xml")).iter(qn("p:sldId"))]
        rels = {r.get("Id"): r.get("Target") for r in etree.fromstring(z.read("ppt/_rels/presentation.xml.rels"))}
    return [rels[rid].lstrip("/") if rels[rid].startswith("/") else posixpath.normpath(posixpath.join("ppt", rels[rid]))
            for rid in order]


def _slide_title(slide):
    import pptx_checks as chk
    shape = chk._title(slide)
    return _clean(shape.text_frame.text) if shape is not None and shape.has_text_frame else ""


def _frames(deck, placed, fresh=False, built_after=None):
    """Every element of the delivered `deck` that the engine's names mark as a frame or a photo, one entry per picture
    (a design's group is opened: each of its pictures named after the frame is an entry, and the group itself only when
    it holds none, because she deleted the picture), in slide order: dicts with `n` (slide number), `part` (the slide's
    part name), `id` (the picture's cNvPr id), `key`, `role` (see `_named`), `kind` («pic», «sp» for an old dashed
    frame, «grp» for a frame group whose picture is gone), `sha` (sha256 of its image), `size` (displayed size in design
    px, or None), `styled` (its spPr carries a line or an effect), `title` (the slide's visible title) and `verdict`
    («waiting», «plugin», «teacher»; `_whose`, with the fingerprints of placed.json taken per photo key across every
    slide key, so it does not matter which slide key a delivered slide is). `fresh`: the deck is a build the plugin has
    just made (no stamp yet), all its own. `built_after`: the slides whose id is above it were built in this run (pptx_merge
    gives them ids above every slide of her deck), so they are the plugin's and untouched even in a deck without the
    stamp."""
    import hashlib
    import ownership
    import pptx_engine as pe
    import stamp
    from pptx import Presentation
    from pptx.oxml.ns import qn
    stamped = fresh or bool(stamp.read(deck)["version"])
    own = ownership.plugin_units(deck) if stamped and not fresh else set()
    union = {}
    for slots in (placed or {}).values():
        for photo, slot in slots.items():
            known = union.setdefault(photo, {"foto": [], "marco": [], "marco_pixeles": []})
            for role in known:
                known[role] += [h for h in slot.get(role, []) if h not in known[role]]
    entries, parts = [], _slide_parts(deck)
    for n, slide in enumerate(Presentation(str(deck)).slides, 1):
        built = built_after is not None and slide.slide_id > built_after
        mine = stamped or built
        untouched = fresh or built or ownership.slide_hash(slide) in own
        title = _slide_title(slide)
        part = parts[n - 1]
        for key, role, el, only in _named(slide):
            known = union.get(key)
            base = dict(n=n, part=part, key=key, role=role, title=title, size=None, styled=False, sha=None)
            if el.tag == qn("p:sp"):
                cnv = el.find("./*/" + qn("p:cNvPr"))
                entries.append(dict(base, kind="sp", id=int(cnv.get("id")),
                                    verdict=_whose(role, [], known, mine, untouched)))
                continue
            pics = [el] if role != "marco" else [
                p for p in el.iter(qn("p:pic")) if p.find("./*/" + qn("p:cNvPr")).get("name") == only]
            if not pics:
                cnv = el.find("./*/" + qn("p:cNvPr"))
                entries.append(dict(base, kind="grp", id=int(cnv.get("id")), verdict="teacher"))
                continue
            for pic in pics:
                cnv = pic.find("./*/" + qn("p:cNvPr"))
                hashes, _ = _blobs(slide, pic)
                sp = pic.find(qn("p:spPr"))
                entry = dict(base, kind="pic", id=int(cnv.get("id")), sha=hashes[0] if len(hashes) == 1 else None,
                             size=pe.displayed_size(pic) if role == "marco" else None,
                             styled=sp is not None and any(sp.find(qn(t)) is not None
                                                           for t in ("a:ln", "a:effectLst", "a:effectDag")))
                entry["verdict"] = _whose(role, hashes, known, mine, untouched,
                                          lambda pic=pic: _blobs(slide, pic, None, True)[1])
                entries.append(entry)
    return entries


def frame_pictures(deck, slide_keys, placed):
    """Whose is each photo and frame of the delivered `deck`: {(slide key, photo key): "waiting" | "plugin" |
    "teacher"}. `slide_keys` maps each slide key to its slide number in the deck; `placed` is images/placed.json.
    A picture whose bytes the plugin recorded for that photo (on any slide) is the plugin's (its photo, or the default
    image of a frame still waiting; a frame also by the pixels of its default image); any other picture there is the
    teacher's, and so is a frame whose picture she deleted. With nothing recorded for the photo (a job made before the
    record), a slide the plugin made and the teacher never touched is read by its names, and on a slide she touched the
    picture is hers. A deck without the plugin's stamp (re-saved by another program) is all hers. Every doubt keeps the
    teacher's picture."""
    rank = {"waiting": 0, "plugin": 1, "teacher": 2}
    keys = {n: k for k, n in slide_keys.items()}
    result = {}
    for f in _frames(deck, placed):
        if f["n"] in keys:
            slot = (keys[f["n"]], f["key"])
            if rank[f["verdict"]] > rank.get(result.get(slot), -1):
                result[slot] = f["verdict"]
    return result


def _merged_images(merged, built, built_path, frames=None):
    """The photos and pending frames of the whole merged deck, as write_credits reads them (`.images`: [(slide, key,
    kind)]): a photo is found by the names the engine gives it («Imagen: <key>» alone or «Foto: <key>» as a group of an
    older version), groups a builder named opened, and is credited by its name, never by `frames` (a credit is never lost
    on a doubt); a frame is pending only when `frames` (`_frames` of the merged deck) says it still waits, so a frame she
    filled or deleted is never credited. A photo of the outcome just built (`built`, None when nothing was built) that
    carries a name of its own keeps its place by its slide's title."""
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
                continue      # a frame: `frames` says whether it still waits
            elif sh.shape_type == pe.MSO_SHAPE_TYPE.GROUP:
                walk(sh.shapes, n)
    for n, slide in enumerate(Presentation(str(merged)).slides, 1):
        walk(slide.shapes, n)
    frames = _frames(merged, {}) if frames is None else frames
    keys = {k for _, k, _ in found} | {f["key"] for f in frames if f["role"] == "marco"}
    waiting = {(f["n"], f["key"]) for f in frames if f["role"] == "marco" and f["verdict"] == "waiting"}
    found += [(n, key, "pendiente") for n, key in sorted(waiting)]
    if built is not None:
        titles = _titles(merged)
        draft_titles = _titles(built_path)
        for n, key, kind in built.images:
            if key not in keys:
                title = draft_titles[n - 1] if n <= len(draft_titles) else None
                if title in titles:
                    found.append((titles.index(title) + 1, key, kind))
    return types.SimpleNamespace(images=found)


def _carry(teacher, hidden, redo_parts, dropped):
    """What the delivered deck showed, in memory (nothing is written), on the slides about to be rebuilt: those of
    `redo_parts` ({part name: slide key}) and those whose visible title is in `dropped` (the old version of a retitled
    slide, looked up by the photo's key). Returns ({(slide key or None, photo key): Carried}, {slide key or None:
    [Carried]}) for pptx_engine.CARRY and LOOSE. A picture of hers (a frame she filled, a photo she swapped, a picture
    she kept from an earlier fix, an old frame she filled as a shape) is kept as hers; the plugin's own photo is kept only
    as a copy for the computer that lost its file; a frame still waiting is rebuilt as a waiting frame. A picture no name
    tells (the deck was saved again by a program that drops names) is kept as hers when it fills a frame's place, unless
    its bytes are a photo placed.json records for the plugin (in a deck with the plugin's stamp): that is the plugin's.
    Each Carried knows its slide of the delivered deck (`at`: number and visible title), for _unkept."""
    import hashlib
    import pptx_engine as pe
    import stamp
    from pptx import Presentation
    from pptx.oxml.ns import qn
    placed = _read_placed(hidden)
    parts, shown = _slide_parts(teacher), _titles(teacher)
    targets = {n: redo_parts[part] if part in redo_parts else None
               for n, (part, title) in enumerate(zip(parts, shown), 1) if part in redo_parts or title in dropped}
    slides = list(Presentation(str(teacher)).slides)
    found, loose = {}, {}
    stamped = bool(stamp.read(teacher)["version"])
    recorded = {}      # sha256 of a photo the plugin placed -> the photo keys it was placed for (placed.json)
    for slots in placed.values():
        for photo, slot in slots.items():
            for sha in slot.get("foto", []):
                recorded.setdefault(sha, set()).add(photo)
    for f in _frames(teacher, placed):
        if f["n"] not in targets:
            continue
        kind = ("plugin" if f["verdict"] == "plugin" else "teacher") if f["role"] == "foto" else (
            "teacher" if f["role"] in ("docente", "relleno") or (f["role"] == "marco" and f["verdict"] == "teacher"
                                                                  and f["kind"] == "pic") else None)
        slot = (targets[f["n"]], f["key"])
        if f["role"] == "marco" and f["kind"] == "grp":
            continue        # a frame she deleted draws nothing, so it takes no place in the order of the key's frames
        if kind is None:
            found.setdefault(slot, []).append(None)      # a frame still waiting keeps its place in that order
            continue
        slide = slides[f["n"] - 1]
        el = next((e for e in slide.shapes._spTree.iter(qn("p:pic"), qn("p:sp"), qn("p:grpSp"))
                   if int(e.find("./*/" + qn("p:cNvPr")).get("id")) == f["id"]), None)
        if el is not None and el.tag == qn("p:grpSp"):          # a design's group she filled: the picture inside it
            el = next((p for p in el.iter(qn("p:pic")) if p.find("./*/" + qn("p:cNvPr")).get("name").startswith(
                (pe.TEACHER_PICTURE, pe.PENDING, "Imagen: "))), None)
        carried = pe.carried_from(slide.part, el, kind) if el is not None else None
        if carried is not None:
            carried.at = (f["n"], shown[f["n"] - 1])
        found.setdefault(slot, []).append(carried)
    named = (pe.TEACHER_PICTURE, pe.PENDING, "Imagen: ", "Ícono: ", "Foto: ")
    for n, slide_key in targets.items():
        for pic in slides[n - 1].shapes._spTree.iter(qn("p:pic")):
            names = [pic.find("./*/" + qn("p:cNvPr")).get("name", "")] + [
                g.find("./*/" + qn("p:cNvPr")).get("name", "") for g in pic.iterancestors(qn("p:grpSp"))]
            if not any(name.startswith(named) for name in names):
                carried = pe.carried_from(slides[n - 1].part, pic, "teacher")
                if carried is not None:
                    carried.at = (n, shown[n - 1])
                    entry = carried.parts.get(carried.main) if carried.main else None
                    keys = recorded.get(hashlib.sha256(entry[0]).hexdigest(), set()) if entry and len(entry) > 2 else set()
                    if stamped and keys:      # the plugin's own photo, its names lost: still its photo, credited as such
                        carried.kind, carried.photo_keys = "plugin", frozenset(keys)
                    loose.setdefault(slide_key, []).append(carried)
    return found, loose


def _undecodable_picture(slide):
    """True when a picture of the slide is in a format the drawing cannot read: Pillow does not know it (EMF, WMF off
    Windows, an unknown format), which is not the same as an image that is damaged (truncated) or any other failure."""
    import io
    from PIL import Image, UnidentifiedImageError
    from pptx.oxml.ns import qn
    for blip in slide._element.iter(qn("a:blip")):
        rid = blip.get(qn("r:embed"))
        try:
            blob = slide.part.related_part(rid).blob if rid else None
        except KeyError:
            blob = None
        if blob is None:
            continue
        try:
            with Image.open(io.BytesIO(blob)) as image:
                image.load()
        except UnidentifiedImageError:
            return True
        except OSError as exc:
            if "cannot find loader" in str(exc):      # Pillow knows the format's name but has no reader for it (WMF)
                return True
        except Exception:      # any other way an image fails is not a format the drawing does not know
            pass
    return False


def _unkept(carry, loose):
    """The lines to print (Spanish) for the pictures of hers that the rebuilt slides did not use (`carry`, `loose`: the
    engine's CARRY and LOOSE after the build): a frame whose key was changed or removed by the fix, a picture she added
    outside any frame that no rebuilt frame took. One line per slide of the delivered deck, with its number and visible
    title, so no picture of hers is ever lost without a word."""
    lost = {}
    for items in list(carry.values()) + list(loose.values()):
        for item in items if isinstance(items, list) else [items]:
            if item is not None and item.kind == "teacher" and not item.used and item.at:
                lost[item.at] = lost.get(item.at, 0) + 1
    lines = []
    for (n, title), count in sorted(lost.items()):
        what = ("una imagen que usted había puesto en esta diapositiva no se pudo conservar en la versión nueva; puede "
                "volver a ponerla" if count == 1 else
                f"{count} imágenes que usted había puesto en esta diapositiva no se pudieron conservar en la versión "
                "nueva; puede volver a ponerlas")
        lines.append(f"Diapositiva {n} («{title}»): {what} desde la copia entregada anterior.")
    return lines


def _photo_stage(teacher, draft, hidden, index_path, slides):
    """The photos stage (`redo="pendientes"`): `draft` becomes a byte copy of the delivered deck and each frame that still
    shows the plugin's default image gets the downloaded photo as «Cambiar imagen» would put it (pptx_merge.fill_frames),
    on any slide of the deck: nothing is rebuilt, merged, added, removed or reordered and no builder runs, so her text,
    layout, the frame's place, size, shape and animation, and any border or shadow she gave it, stay. A frame she filled
    or deleted is never touched (`_frames` judges each frame by the fingerprints in placed.json, never by its name). Each
    photo is cropped to the frame's proportions as it stands now, with the shot its build recorded (focus, colour fix of
    an inverted slide, alternative text, content mark; the centre and the design's base fix when none was recorded).
    `slides` is contenido.SLIDES. Returns the lines to print (Spanish: slide number and visible title, never a key)."""
    import shutil
    import ownership
    import pptx_checks as chk
    import pptx_engine as pe
    import pptx_merge as pm
    from pptx import Presentation
    tmp = Path(str(draft) + ".tmp")
    try:
        shutil.copyfile(teacher, tmp)
        os.replace(tmp, draft)
    except OSError as exc:
        # the copy is written aside, so a failed one never leaves the draft truncated (a work script never deletes: the
        # half-written .tmp is overwritten by the next run and kuma cleans it)
        # invariant: the computer (another program has the draft open, a full disk), not a document; nothing was changed
        raise SystemExit(
            "No se pudo guardar el borrador de la presentación: está abierto en otro programa. Ciérrelo y vuelva a "
            "correr." if isinstance(exc, PermissionError) else
            "No se pudo guardar el borrador de la presentación: el disco está lleno o la carpeta no deja escribir. "
            "Libere espacio o revise la carpeta y vuelva a correr.") from None
    placed = _read_placed(hidden)
    frames = _frames(draft, placed)
    images = Path(hidden) / "images"
    index = {}
    if index_path and Path(index_path).is_file():
        try:
            index = json.loads(Path(index_path).read_text(encoding="utf-8"))
        except ValueError:
            index = {}
    order = [c["key"] for c in slides]
    titles = {c["key"]: _clean(c.get("titulo", "")) for c in slides}
    fingerprinted = {photo for slots in placed.values() for photo in slots}

    def shot(key, title):
        """(slide key, shot) of the photo `key` for a frame on a slide with this visible title: the one recorded for the
        slide of the storyboard whose title it is, else the first in the storyboard's order; (None, None) without one."""
        found = sorted(((k, slots[key]["toma"]) for k, slots in placed.items() if "toma" in slots.get(key, {})),
                       key=lambda item: order.index(item[0]) if item[0] in order else len(order))
        return next((i for i in found if titles.get(i[0]) == title), found[0] if found else (None, None))

    def label(f):
        return f"Diapositiva {f['n']} («{f['title']}»)"

    def slides_of(items):
        return ", ".join(f"diapositiva {n} («{t}»)" for n, t in items)

    fills, meta, notes, hers, hers_text = [], {}, [], {}, {}
    for f in frames:
        if f["role"] != "marco" or f["kind"] == "grp":
            continue      # not a frame, or a frame she deleted: nothing to say
        key, there = f["key"], (images / f"{f['key']}.jpg").is_file()
        if f["verdict"] == "teacher":
            (hers if there else hers_text)[(f["n"], key)] = f["title"]
        elif f["kind"] == "sp":
            if there:
                notes.append(f"{label(f)}: el marco es de una versión anterior del plugin; la foto no se puede poner sola.")
        elif there:
            if not f["size"] or min(f["size"]) <= 0:
                notes.append(f"{label(f)}: el marco está dentro de un grupo sin tamaño; la foto no se puede poner sola.")
            elif key not in index:
                notes.append(f"{label(f)}: la foto descargada no tiene sus créditos; no se pone.")
            else:
                slide_key, toma = shot(key, f["title"])
                invert = bool(toma and toma["invertida"])
                fix = (pe.D.inverted or {}).get("color_fix", pe.D.color_fix) if invert else pe.D.color_fix
                focus = tuple(toma["foco"]) if toma else (0.5, 0.5)
                fills.append(dict(
                    part=f["part"], id=f["id"], key=key, sha256=f["sha"],
                    descr=toma["alt"] if toma else pe.D.alt.get(key, key), content=bool(toma and toma["contenido"]),
                    picture=lambda w, h, key=key, focus=focus, fix=fix: pe.crop_cover(key, w, h, focus, fix=fix)))
                meta[(f["part"], f["id"])] = (f, slide_key or "")
                if toma is None:
                    notes.append(f"{label(f)}: la foto se puso centrada y con el color del diseño, porque la diapositiva "
                                 "se hizo con una versión anterior del plugin.")
                if key not in fingerprinted and f["styled"]:
                    notes.append(f"{label(f)}: el marco se hizo con una versión anterior del plugin; si trae un borde o "
                                 "una sombra, quedó como estaba.")
    lines = []
    done, skipped = pm.fill_frames(draft, fills) if fills else ([], [])
    additions = {}
    for part, pid, key, sha, dw, dh, pw, ph in done:
        additions.setdefault(meta[(part, pid)][1], {}).setdefault(key, {"foto": []})["foto"].append(sha)
    if additions:
        _add_placed(hidden, additions)
    if done:
        seen = []
        for part, pid, *_ in done:
            f = meta[(part, pid)][0]
            if (f["n"], f["title"]) not in seen:
                seen.append((f["n"], f["title"]))
        lines.append("Fotos puestas en su marco: " + slides_of(sorted(seen)) + ".")
    if hers:
        lines.append("Marcos que ya tienen una imagen que no es la del plugin, sin tocar: " + slides_of(sorted(
            (n, t) for (n, _), t in hers.items())) + ".")
    if hers_text:
        count = len(hers_text)
        lines.append(f"{count} marcos ya tienen una imagen suya." if count > 1 else "1 marco ya tiene una imagen suya.")
    lines += notes
    for fill, why in skipped:
        f = meta[(fill["part"], fill["id"])][0]
        lines.append(f"{label(f)}: {why}; la foto no se pone.")
    if done:      # a slide of hers is not checked by the gate: say when the frame outgrew the photo
        own, scope = ownership.after_fix(teacher, draft)
        deck_slides = list(Presentation(str(draft)).slides)
        for part, pid, key, sha, dw, dh, pw, ph in done:
            f = meta[(part, pid)][0]
            if pw / dw < chk.MIN_PX_PER_DESIGN_PX and ownership.slide_hash(deck_slides[f["n"] - 1]) not in scope:
                lines.append(f"{label(f)}: la foto puede verse algo borrosa porque el marco se agrandó después de buscarla.")
    return lines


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
            _refuse('redo="pendientes" necesita teacher=True y outcome=<RA>: pone las fotos descargadas en los marcos que '
                    "siguen esperando su foto en la presentación entregada, sin rehacer ninguna diapositiva.")
        if changed or drop_titles:
            _refuse('redo="pendientes" no se combina con changed ni con drop_titles: esa etapa solo pone las fotos en sus '
                    "marcos, no cambia textos ni quita diapositivas. Para corregir una diapositiva usá redo=[claves] en otra "
                    "corrida.")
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
        base = Path(teacher)
        if drop_titles:
            base = hidden / "drafts" / f"{title}-sin-retituladas.pptx"
            missing = without_slides(teacher, drop_titles, base)
            if missing:
                _refuse(f"La presentación del docente no tiene diapositivas con estos títulos: {'; '.join(missing)}.")
        before = {ownership.slide_hash(s) for s in Presentation(str(base)).slides}
        built, outcome_draft = None, None
        if pending_redo:       # the photos go into the frames of her deck; nothing is built or merged
            with _net():
                for line in _photo_stage(base, draft, hidden, index_path, contenido.SLIDES):
                    print(line)
        else:
            # only this outcome's slides; `draft` is the merged deck
            outcome_draft = hidden / "drafts" / f"{title}-borrador.pptx"
            _, existing, _, _, _ = pm.plan(str(base), sequence)
            import pptx_engine as pe
            if redo or drop_titles:     # the rebuilt slides keep every picture they showed (taken from her deck)
                carried, loose = _carry(Path(teacher), hidden, {existing[k]["part"]: k for k in redo if k in existing},
                                        {_clean(t) for t in drop_titles})
                pe.CARRY.update(carried)
                pe.LOOSE.update(loose)
            min_id = max(s.slide_id for s in Presentation(str(teacher)).slides)
            unkept = []
            try:
                with _net():
                    report, built = pm.add(str(base), str(draft), sequence, builders, draft=str(outcome_draft), redo=set(redo),
                                           min_id=min_id)
                unkept = _unkept(pe.CARRY, pe.LOOSE)
            finally:
                pe.CARRY.clear()
                pe.LOOSE.clear()
            if (hidden / "topic.json").is_file():   # only the slides that enter the merged deck; never the merged deck
                kept = set(existing) - set(redo)
                record_placed(hidden, outcome_draft, [None if c["key"] in kept else c["key"] for c in sequence],
                              built.shots)
            print(report)   # the teacher's package keeps her embedded fonts, as with pptx_merge.add alone
            for line in unkept:     # a picture of hers the rebuilt slide could not keep
                print(line)
            kept_keys = set(existing) - set(redo)
            grown = [c for c in sequence if c["key"] not in kept_keys
                     and any(k == c["key"] for k, _ in dict.fromkeys(built.unplaced))]
            for c in grown:     # a copy of the delivered photo that cannot fill the frame as it is now
                merged = _titles(draft)
                at = merged.index(_clean(c["titulo"])) + 1 if _clean(c["titulo"]) in merged else "?"
                print(f"Diapositiva {at} («{_clean(c['titulo'])}»): el marco se agrandó o cambió de forma y la foto que tenía no "
                      "alcanza para llenarlo sin verse borrosa; su archivo no está en esta computadora, así que el marco "
                      "queda esperando una foto nueva.")
        frames = _frames(draft, _read_placed(hidden), built_after=None if pending_redo else min_id)
        if index_path and credits:   # every photo of the merged deck, the earlier outcomes' included (CC BY)
            images = _merged_images(merged=draft, built=built, built_path=outcome_draft, frames=frames)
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
        frames = _frames(draft, _read_placed(hidden), fresh=True)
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
    rows = pending_rows(draft, pending, frames)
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
            try:
                image = preview.render_slide(deck_slides[n - 1])
            except OSError:
                # a picture of hers in a format the drawing cannot read (EMF, WMF off Windows): the slide has no preview.
                # Any other error (a font that cannot be opened, a truncated image) is not that case and surfaces.
                if not _undecodable_picture(deck_slides[n - 1]):
                    raise
                print(f"Diapositiva {n}: no se pudo dibujar su vista previa porque trae una imagen en un formato que el "
                      "programa no sabe mostrar; está en la presentación y PowerPoint la muestra.")
                continue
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
