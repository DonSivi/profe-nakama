"""Add new slides to a deck the teacher already edited, without regenerating it (nami «Changes after delivery»).

1. Build the whole new sequence (e.g. the themes of the next learning outcomes) into a draft with the job's builders,
   numbered by its final position.
2. Assemble the output at package level on a COPY of the teacher's deck:
   - remove slides that say «Resultado de aprendizaje» (a deck never has learning-outcome slides) and the parts only
     they used;
   - keep byte for byte every slide of the sequence that already exists (matched by its title), every slide the teacher
     added inside it (e.g. quiz slides) and every other part;
   - add from the draft only the missing slides and their images;
   - order: the teacher's opening slides, the sequence, the closing slide.
   Only presentation.xml, its .rels and [Content_Types].xml change. The input deck is never written.

Use from a job's deck script:
    add(<teacher's pptx>, <output pptx>, slides, builders, draft=<draft pptx>, redo=False)
redo=True replaces every slide of the sequence with its fresh build (the opening slides stay untouched); redo=<set of
keys> replaces only those, e.g. the slides of a fix.
The deck keeps its version stamp: adding slides is an in-place change (luffy workflow «Version stamp»).
fill_frames(deck, fills) is the other way a delivered deck changes: it puts a picture into a frame that still shows the
default image, as «Cambiar imagen» does, and touches nothing else (see its docstring). The images stage will use it
instead of rebuilding slides; pending_keys, which finds the slides to rebuild, is kept for older work scripts.
A deck made with an earlier version is changed with its old storyboard as it is (creator, nota 107.6): a slide kept
byte for byte never has to build with today's rules, and a slide of that deck redone from the old storyboard builds
without the fields newer rules added («recursos», «ra»). The slides this version adds keep every rule.
"""
import posixpath
import re
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from pptx_engine import PENDING, Deck, Sl, plan_of  # noqa: E402

SLIDE_CT = "application/vnd.openxmlformats-officedocument.presentationml.slide+xml"
SLIDE_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide"
RA_MARK = "Resultado de aprendizaje"


def norm_title(t):
    return " ".join(t.split())


def build_one(deck, c, n, builders, earlier=False):
    """Build one slide of the sequence into the draft deck; the refusal as «Diapositiva n (key): …», or None."""
    Sl.earlier = earlier
    try:
        sl = Sl(deck, c, n)
        builders[c["key"]](sl, c)
        # the slide's plan («pasos»); refusals as text (esteps)
        sl.finalize(plan_of(c, sl.steps))   # the engine's refusals while it finalizes (eanim, erec), never a traceback
        return None
    except ValueError as exc:
        return f"Diapositiva {n} ({c['key']}): {exc}"
    finally:
        Sl.earlier = False


def build_all(slides, builders, first_number, out_path, kept=(), earlier=()):
    """Build the whole new sequence into a draft; first_number is the final position of its first slide, so credits and
    checks use the real numbering.

    kept: keys of the slides the merge keeps byte for byte from the teacher's deck. Their draft slide is never used, so
    one that no longer builds with today's rules (a storyboard saved by an earlier version) leaves a blank slide in the
    draft instead of stopping (creator, nota 107.6: «no podemos por ningún motivo penalizar con tiempo y tokens (dinero)
    al usuario solo por pasar de versión»). earlier: keys of the slides an earlier version made, rebuilt from its old
    storyboard: the fields newer rules added are given as good (Sl.earlier)."""
    deck = Deck()
    errors = []
    for i, c in enumerate(slides):
        n = first_number + i
        before = len(deck.prs.slides)
        try:
            problem = build_one(deck, c, n, builders, earlier=c["key"] in earlier)
        except Exception:   # a kept slide's builder or fields the deck script no longer has: its slide is never used
            if c["key"] not in kept:
                raise
            problem = "kept"
        if problem and c["key"] in kept:
            Sl._restore()
            if len(deck.prs.slides) == before:   # it stopped before its slide existed: the draft keeps the numbering
                deck.new_slide()
            continue
        if problem:
            errors.append(problem)
    if errors:
        # way-out: esteps, efield, einvf, ebg, ecycle, ehl, emark, einv, eanim, erec, etitle, efill
        raise SystemExit("\n".join(errors))
    import topic
    topic.refuse_material_output(out_path)   # the delivery gate: deliver.py copies it
    deck.prs.save(out_path)
    return deck


def user_layout(zu):
    """Orden de las diapositivas del usuario: [(entrada sldId, rId, parte, título, ¿dice «Resultado de aprendizaje»?)]."""
    pres = zu.read("ppt/presentation.xml").decode("utf8")
    prels = zu.read("ppt/_rels/presentation.xml.rels").decode("utf8")
    target = {}
    for rel in re.findall(r"<Relationship [^>]+/>", prels):
        rid = re.search(r'Id="([^"]+)"', rel).group(1)
        target[rid] = re.search(r'Target="([^"]+)"', rel).group(1)
    out = []
    for entry in re.findall(r'<p:sldId [^>]+/>', pres):
        rid = re.search(r'r:id="([^"]+)"', entry).group(1)
        part = "ppt/" + target[rid]
        xml = zu.read(part).decode("utf8")
        title = ""
        m = re.search(r'<p:cNvPr id="\d+" name="Título".*?</p:sp>', xml, re.S)
        if m:
            title = norm_title(" ".join(re.findall(r"<a:t>([^<]*)</a:t>", m.group(0))))
        full = norm_title(" ".join(re.findall(r"<a:t>([^<]*)</a:t>", xml)))    # el texto puede venir partido en líneas
        out.append(dict(entry=entry, rid=rid, part=part, title=title, ra=RA_MARK.lower() in full.lower()))
    return out


def rel_targets(zu, part):
    """Partes a las que apunta una parte (rutas resueltas), sin enlaces externos."""
    rels_name = posixpath.join(posixpath.dirname(part), "_rels", posixpath.basename(part) + ".rels")
    if rels_name not in zu.namelist():
        return rels_name, set()
    rels = zu.read(rels_name).decode("utf8")
    out = set()
    for rel in re.findall(r"<Relationship [^>]+/>", rels):
        if 'TargetMode="External"' in rel:
            continue
        t = re.search(r'Target="([^"]+)"', rel).group(1)
        out.add(posixpath.normpath(posixpath.join(posixpath.dirname(part), t)))
    return rels_name, out


def plan(user_path, sequence):
    """Split the teacher's slides into: the opening ones, the existing slides of the new sequence (matched by title),
    the learning-outcome slides to remove, the closing slide, and the teacher's own slides inside the sequence
    ({key of the sequence slide they follow, or None: [slides]}).

    What the teacher did never stops anything (creator, 2026-11-09: «Lo que haya hecho un docente no debería frenar
    nada, el sabrá lo que hace. Las revisiones deberían ser solo sobre cosas hechas por el plugin»): a slide the teacher
    added (e.g. a Kahoot) or duplicated (a second slide with a sequence title) is theirs, kept untouched right after
    the sequence slide it followed."""
    with zipfile.ZipFile(user_path) as zu:
        slides = user_layout(zu)
    closing = slides[-1]
    body = slides[:-1]
    wanted = {norm_title(c["titulo"]): c["key"] for c in sequence}
    # A deck without learning-outcome or sequence slides: everything is the opening; the sequence goes after it.
    start = next((i for i, s in enumerate(body) if s["ra"] or s["title"] in wanted), len(body))
    prefix, region = body[:start], body[start:]
    existing, removed, teacher = {}, [], {}
    after = None
    for s in region:
        if s["ra"]:
            removed.append(s)
        elif s["title"] in wanted and wanted[s["title"]] not in existing:
            after = wanted[s["title"]]
            existing[after] = s
        else:
            teacher.setdefault(after, []).append(s)
    # invariant: the region starts at the first learning-outcome or sequence slide, so the prefix never holds one
    assert not any(s["ra"] for s in prefix), "Diapositiva de resultado de aprendizaje antes de la zona prevista"
    return prefix, existing, removed, closing, teacher


def merge(user_path, new_path, out_path, slides, rebuild=False, min_id=0):
    """Write out_path: the teacher's deck without learning-outcome slides, with the new sequence in order."""
    user_path, out_path = Path(user_path).resolve(), Path(out_path).resolve()
    # invariant: the crew writes the merged deck to the draft, never over the teacher's deck; a wrong call
    assert user_path != out_path, "La salida no puede ser la presentación del usuario"
    import topic
    topic.refuse_material_output(out_path)   # the delivery gate: deliver.py replaces the teacher's deck
    prefix, existing, removed, closing, teacher = plan(user_path, slides)
    if rebuild:   # True: every slide of the sequence is rebuilt; a set of keys: only those (the rest stay untouched)
        redo = set(existing) if rebuild is True else set(rebuild) & set(existing)
        removed = removed + [existing.pop(k) for k in sorted(redo)]
    zu = zipfile.ZipFile(user_path)
    zn = zipfile.ZipFile(new_path)
    names = zu.namelist()
    pres = zu.read("ppt/presentation.xml").decode("utf8")
    prels = zu.read("ppt/_rels/presentation.xml.rels").decode("utf8")
    ct = zu.read("[Content_Types].xml").decode("utf8")
    # partes que se eliminan: cada diapositiva quitada, su .rels y lo que solo ella usaba (nunca disposiciones ni patrones)
    drop = set()
    for s in removed:
        rels_name, targets = rel_targets(zu, s["part"])
        drop |= {s["part"], rels_name}
        for t in targets:
            if "/slideLayouts/" in t or "/slideMasters/" in t:
                continue
            others = [p for p in names if p.endswith(".rels") and p != rels_name and p not in drop]
            used_elsewhere = any(t in rel_targets(zu, re.sub(r"_rels/(.+)\.rels$", r"\1", p))[1] for p in others)
            if not used_elsewhere:
                drop.add(t)
    for s in removed:
        prels = re.sub(rf'<Relationship [^>]*Id="{s["rid"]}"[^>]*/>', "", prels)
        ct = ct.replace(f'<Override PartName="/{s["part"]}" ContentType="{SLIDE_CT}"/>', "")
    for d in drop:      # a dropped part takes its own content-type override with it (a part python-pptx typed one by one)
        ct = re.sub(r'<Override [^>]*PartName="/%s"[^>]*/>' % re.escape(d), "", ct)
    for d in drop:
        # invariant: every dropped part had its content type removed a few lines above
        assert f'PartName="/{d}"' not in ct, ("tipo de contenido sin quitar", d)
    # The teacher's «Blank» layout; without one (another template, or a Spanish PowerPoint's «En blanco»), the emptiest
    # layout the deck has, without asking (creator, 2026-11-09): the new slides draw everything themselves.
    layouts = sorted(n for n in names if re.fullmatch(r"ppt/slideLayouts/slideLayout\d+\.xml", n))
    # invariant: every PowerPoint deck has at least one slide layout
    assert layouts, "Presentación sin disposiciones"
    blank = next((n for n in layouts if 'name="Blank"' in zu.read(n).decode("utf8")), None) or \
        min(layouts, key=lambda n: (zu.read(n).decode("utf8").count("<p:sp>") + zu.read(n).decode("utf8").count("<p:sp "),
                                    layouts.index(n)))
    blank = blank.split("/")[-1]
    kept = set(names) - drop
    next_slide = max(int(m) for m in re.findall(r"ppt/slides/slide(\d+)\.xml", " ".join(names))) + 1
    used_media = set(n for n in kept if n.startswith("ppt/media/"))
    media_from = {}      # new media part -> the draft part it was read from (its content type)
    media_n = 1
    next_rid = max(int(x) for x in re.findall(r'Id="rId(\d+)"', zu.read("ppt/_rels/presentation.xml.rels").decode("utf8"))) + 1
    # a new slide never takes an id the teacher's delivered deck used, even one of a slide that left (min_id)
    next_id = max([min_id] + [int(x) for x in re.findall(r'<p:sldId id="(\d+)"', pres)]) + 1
    src_slides = sorted((n for n in zn.namelist() if re.fullmatch(r"ppt/slides/slide\d+\.xml", n)), key=lambda n: int(re.findall(r"\d+", n)[0]))
    # invariant: the draft is built from the same slide list just above, one slide per entry
    assert len(src_slides) == len(slides)
    new_parts, new_rels, new_ct = {}, [], []
    entries = [s["entry"] for s in teacher.get(None, [])]   # the teacher's slides before any sequence slide
    added = 0
    for spec, sn in zip(slides, src_slides):
        if spec["key"] in existing:
            entries.append(existing[spec["key"]]["entry"])
            entries += [s["entry"] for s in teacher.pop(spec["key"], [])]
            continue
        xml = zn.read(sn)
        rels = zn.read(sn.replace("slides/", "slides/_rels/") + ".rels").decode("utf8")
        part = f"ppt/slides/slide{next_slide}.xml"

        def fix(m):
            nonlocal media_n
            typ, target = m.group(1), m.group(2)
            if 'TargetMode="External"' in m.group(0) and typ.endswith("/image"):
                return m.group(0)     # a linked picture of hers: its link stays as it is
            if typ.endswith("/slideLayout"):
                return m.group(0).replace(target, f"../slideLayouts/{blank}")
            if typ.endswith(("/image", "/hdphoto")):     # the HD Photo layer of her picture's effects is media too
                src = "ppt/" + target.replace("../", "")
                ext = src.rsplit(".", 1)[1]
                while f"ppt/media/imageRA{media_n}.{ext}" in used_media:
                    media_n += 1
                dst = f"ppt/media/imageRA{media_n}.{ext}"
                used_media.add(dst)
                new_parts[dst] = zn.read(src)
                media_from[dst] = src
                return m.group(0).replace(target, f"../media/imageRA{media_n}.{ext}")
            # invariant: the draft comes from the engine, whose slides relate only to their layout and images
            raise SystemExit(f"Relación no prevista en {sn}: {typ}")
        rels = re.sub(r'<Relationship [^>]*?Type="([^"]+)"[^>]*?Target="([^"]+)"[^>]*/>', fix, rels)
        for t_ in re.findall(r'<Relationship (?![^>]*TargetMode="External")[^>]*?Target="([^"]+)"', rels):
            # invariant: every relation was rewritten just above to the Blank layout or an imageRA part
            assert t_ == f"../slideLayouts/{blank}" or t_.startswith("../media/imageRA"), (sn, t_)
        new_parts[part] = xml
        new_parts[f"ppt/slides/_rels/slide{next_slide}.xml.rels"] = rels.encode("utf8")
        rid = f"rId{next_rid}"
        new_rels.append(f'<Relationship Id="{rid}" Type="{SLIDE_REL}" Target="slides/slide{next_slide}.xml"/>')
        entries.append(f'<p:sldId id="{next_id}" r:id="{rid}"/>')
        entries += [s["entry"] for s in teacher.pop(spec["key"], [])]   # a rebuilt slide keeps the teacher's after it
        new_ct.append(f'<Override PartName="/{part}" ContentType="{SLIDE_CT}"/>')
        next_slide += 1
        next_rid += 1
        next_id += 1
        added += 1
    # invariant: each slide of the list is either kept or added in the loop just above
    assert len(existing) + added == len(slides)
    # The teacher's slides after a sequence slide that is no longer in the list stay too, at the end of the sequence.
    entries += [s["entry"] for k, group in teacher.items() if k is not None for s in group]
    order = [s["entry"] for s in prefix] + entries + [closing["entry"]]
    lst = re.search(r"<p:sldIdLst>.*?</p:sldIdLst>", pres, re.S)
    pres = pres[:lst.start()] + "<p:sldIdLst>" + "".join(order) + "</p:sldIdLst>" + pres[lst.end():]
    prels = prels.replace("</Relationships>", "".join(new_rels) + "</Relationships>")
    ct = ct.replace("</Types>", "".join(new_ct) + "</Types>")
    # what the draft's own content types say for the other formats a slide may carry (her picture, kept as it was: gif,
    # bmp, tiff, emf, wmf), so a format python-pptx does not embed still gets its type here
    from lxml import etree
    declared = etree.fromstring(zn.read("[Content_Types].xml"))
    drafted = {e.get("Extension").lower(): e.get("ContentType") for e in declared
               if e.tag.endswith("}Default") and e.get("Extension")}
    # python-pptx types an extension outside its own table (webp) with an Override on the part, not a Default: the type of
    # each media part that enters this deck is taken from the Override of the draft part it came from
    overrides = {e.get("PartName"): e.get("ContentType") for e in declared if e.tag.endswith("}Override")}
    for dst, src in media_from.items():
        if "/" + src in overrides:
            drafted.setdefault(dst.rsplit(".", 1)[1].lower(), overrides["/" + src])
    media_types = {**drafted, "svg": "image/svg+xml", "jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png"}
    for ext in sorted({p.rsplit(".", 1)[1] for p in new_parts if p.startswith("ppt/media/")}):
        if f'Extension="{ext}"' not in ct and ext in media_types:   # the first image of its kind in the deck
            ct = ct.replace("</Types>", f'<Default Extension="{ext}" ContentType="{media_types[ext]}"/></Types>')
    for ext in {p.rsplit(".", 1)[1] for p in new_parts if p.startswith("ppt/media/")}:
        # invariant: the content type of every new image extension is added just above
        assert f'Extension="{ext}"' in ct, f"Falta el tipo de contenido para .{ext}"
    changed = {"ppt/presentation.xml": pres.encode("utf8"), "ppt/_rels/presentation.xml.rels": prels.encode("utf8"),
               "[Content_Types].xml": ct.encode("utf8")}
    tmp = Path(str(out_path) + ".tmp")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zo:
        for info in zu.infolist():
            if info.filename in drop:
                continue
            zo.writestr(info, changed.get(info.filename, zu.read(info.filename)))
        for n, data in new_parts.items():
            zo.writestr(n, data)
    tmp.replace(out_path)
    return dict(prefix=len(prefix), kept=len(existing), removed=[s["part"] for s in removed], dropped=sorted(drop), added=added,
                total=len(order))


def pending_keys(user_path, slides):
    """Keys of the sequence's slides that still show a pending image frame in the teacher's deck, found by name. Kept
    for older work scripts: the photos stage no longer uses it (deck_job puts each photo into its frame with fill_frames
    and never rebuilds a slide, whatever the slide's title or place and whatever she changed)."""
    _, existing, _, _, _ = plan(user_path, slides)
    with zipfile.ZipFile(user_path) as zu:
        return {k for k, s in existing.items() if f'name="{PENDING}' in zu.read(s["part"]).decode("utf8")}


def add(user_path, out_path, slides, builders, draft=None, redo=False, min_id=0):
    """Build the sequence into `draft` and merge it into a copy of the teacher's deck; returns the merge report and
    the draft deck (its .images feed the credits)."""
    draft = draft or str(Path(out_path).with_suffix("")) + "-borrador.pptx"
    prefix, existing, _, _, _ = plan(user_path, slides)
    redone = set(existing) if redo is True else set(redo or ()) & set(existing)
    import stamp
    earlier = set(existing) if stamp.made_earlier(user_path) else set()
    deck = build_all(slides, builders, len(prefix) + 1, draft, kept=set(existing) - redone, earlier=earlier)
    return merge(user_path, draft, out_path, slides, rebuild=redo, min_id=min_id), deck


IMAGE_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/image"


def _resolve(part, target):
    """The package name a relationship `target` of `part` names, as the zip lists it («ppt/media/image1.png»): a relative
    target from the part's folder, an absolute one («/ppt/media/image1.png») from the package's root."""
    if target.startswith("/"):
        return posixpath.normpath(target.lstrip("/"))
    return posixpath.normpath(posixpath.join(posixpath.dirname(part), target))


def fill_frames(deck, fills):
    """Put a picture into each frame that still shows the default image, changing only that picture, as «Cambiar imagen»
    does, and write `deck` in place (the draft: a byte copy of the delivered deck). Works at package level in the style of
    merge, never through python-pptx's save: only each changed slide, its .rels and, when the deck had no «jpg» default,
    [Content_Types].xml change; every other part is copied as it is, in its order.

    Each fill is a dict: `part` (the slide's part, «ppt/slides/slide3.xml»), `id` (the picture's cNvPr id), `key`,
    `sha256` (the bytes of the default image it was judged on), `descr` (alternative text), `content` (put the content
    mark) and `picture(w_px, h_px)` (the JPEG bytes for the displayed size). A fill applies only when the slide has a
    p:pic with that id, named «Marco de imagen pendiente: <key>», whose blip resolves to a part with that sha256 and whose
    displayed size can be told (pptx_engine.displayed_size); anything else is skipped and nothing changes, so even a wrong
    classification cannot reach a picture of the teacher's. The picture is dressed by pptx_engine.dress_photo: name, alt
    text, blip and stretch change; place, size, outline, line, effects, id (the animation), hyperlink and the element's
    place in the tree stay. The old relationship goes when nothing in the slide names it any more, and a media part no
    relationship targets after that goes with it; a default image another frame still uses stays.

    Returns (done, skipped): `done` has one (part, id, key, sha256 of the new picture, displayed w, displayed h, picture
    w px, picture h px) per filled frame; `skipped` one (fill, reason) per fill left alone. A deck where nothing applies is
    not written. A deck in the material folder is refused (topic.refuse_material_output); a deck that cannot be written
    because another program has it open stops with one plain line and stays as it was."""
    import hashlib
    import io
    import os
    from lxml import etree
    from pptx.oxml.ns import qn
    from PIL import Image
    import topic
    from pptx_engine import PENDING, displayed_size, dress_photo
    deck = Path(deck)
    topic.refuse_material_output(deck)
    with zipfile.ZipFile(deck) as zu:
        infos = zu.infolist()
        data = {i.filename: zu.read(i.filename) for i in infos}
    taken = {n.lower() for n in data}
    media_n, media = 0, {}                    # one new part per distinct picture of this call
    done, skipped, parts, old_targets = [], [], {}, set()

    def serialise(original, root):
        head = re.match(rb"\s*(<\?xml.*?\?>\s*)?", original, re.S).group(0)
        return head + etree.tostring(root, encoding="UTF-8", xml_declaration=False)

    by_part = {}
    for fill in fills:
        by_part.setdefault(fill["part"], []).append(fill)
    for part, group in by_part.items():
        rels_name = posixpath.join(posixpath.dirname(part), "_rels", posixpath.basename(part) + ".rels")
        if part not in data or rels_name not in data:
            skipped += [(f, "la diapositiva no está en la presentación") for f in group]
            continue
        root, rels = etree.fromstring(data[part]), etree.fromstring(data[rels_name])
        targets = {r.get("Id"): r for r in rels}
        changed, slide_media = False, {}
        for fill in group:
            # the picture with this id AND this name: a picture of hers that repeats the id, or one without a
            # description of itself (a malformed element), never hides the frame nor stops the swap
            pic = next((p for p in root.iter(qn("p:pic"))
                        if (c := p.find(f"{qn('p:nvPicPr')}/{qn('p:cNvPr')}")) is not None
                        and c.get("id") == str(fill["id"]) and c.get("name") == f"{PENDING}{fill['key']}"), None)
            if pic is None:
                skipped.append((fill, "no hay en la diapositiva un marco con ese nombre"))
                continue
            blip = pic.find(f"{qn('p:blipFill')}/{qn('a:blip')}")
            rel = None if blip is None else targets.get(blip.get(qn("r:embed")))
            old = None if rel is None or rel.get("TargetMode") == "External" else _resolve(part, rel.get("Target"))
            if old is None or old not in data or hashlib.sha256(data[old]).hexdigest() != fill["sha256"]:
                skipped.append((fill, "la imagen del marco ya no es la imagen por defecto"))
                continue
            size = displayed_size(pic)
            if size is None or size[0] <= 0 or size[1] <= 0:
                skipped.append((fill, "el marco está dentro de un grupo sin tamaño"))
                continue
            blob = fill["picture"](*size)
            blob = blob if isinstance(blob, bytes) else blob.getvalue()
            if blob not in media:
                media_n += 1
                while f"ppt/media/imagera{media_n}.jpg" in taken:
                    media_n += 1
                media[blob] = f"ppt/media/imageRA{media_n}.jpg"
                taken.add(media[blob].lower())
                parts[media[blob]] = blob
            target = media[blob]
            if target not in slide_media:
                ids = [int(m) for m in re.findall(r"rId(\d+)", " ".join(targets))]
                rid = f"rId{max(ids, default=0) + 1}"
                new = etree.SubElement(rels, "{http://schemas.openxmlformats.org/package/2006/relationships}Relationship",
                                       Id=rid, Type=IMAGE_REL, Target=posixpath.relpath(target, posixpath.dirname(part)))
                targets[rid] = new
                slide_media[target] = rid
            R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
            was = {v for el in pic.iter() for k, v in el.attrib.items() if k.startswith(R)}   # what the picture related to
            dress_photo(pic, fill["key"], fill["descr"], slide_media[target], bool(fill.get("content")))
            with Image.open(io.BytesIO(blob)) as im:
                px = im.size
            done.append((part, fill["id"], fill["key"], hashlib.sha256(blob).hexdigest(), size[0], size[1], px[0], px[1]))
            changed = True
            for rid in was:      # the default image and any layer dress_photo removed, once nothing names them
                if rid in targets and rid != slide_media[target] and not any(
                        rid in el.attrib.values() for el in root.iter()):
                    gone = targets.pop(rid)
                    rels.remove(gone)
                    if gone.get("TargetMode") != "External":
                        old_targets.add(_resolve(part, gone.get("Target")))
        if changed:
            parts[part], parts[rels_name] = serialise(data[part], root), serialise(data[rels_name], rels)
    if not done:
        return done, skipped
    # a media part nothing targets any more goes (only the default images this call replaced)
    still = set()
    for name in data:
        if name.endswith(".rels"):
            rel_root = etree.fromstring(parts.get(name, data[name]))
            owner = posixpath.join(posixpath.dirname(posixpath.dirname(name)), "x")   # a part of the folder this .rels serves
            still |= {_resolve(owner, r.get("Target")) for r in rel_root if r.get("TargetMode") != "External"}
    dropped = {t for t in old_targets if t not in still}
    types = data["[Content_Types].xml"].decode("utf8")
    for gone in dropped:      # a part that goes takes its content-type override with it
        types = re.sub(r'<Override [^>]*PartName="/%s"[^>]*/>' % re.escape(gone), "", types, flags=re.I)
    if not re.search(r'<Default [^>]*Extension="jpg"', types, re.I):
        defaults = list(re.finditer(r"<Default [^>]*/>", types))
        tag = '<Default Extension="jpg" ContentType="image/jpeg"/>'
        at = defaults[-1].end() if defaults else types.index("</Types>")
        types = types[:at] + tag + types[at:]
    if types != data["[Content_Types].xml"].decode("utf8"):
        parts["[Content_Types].xml"] = types.encode("utf8")
    tmp = Path(str(deck) + ".tmp")
    try:
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zo:
            for info in infos:
                if info.filename not in dropped:
                    zo.writestr(info, parts.get(info.filename, data[info.filename]))
            for name, blob in parts.items():
                if name not in data:
                    zo.writestr(name, blob)
        os.replace(tmp, deck)
    except BaseException as exc:
        tmp.unlink(missing_ok=True)
        if not isinstance(exc, OSError):
            raise
        # invariant: the computer (another program has the draft open, a full disk), not a document; the deck stays as it was
        raise SystemExit(
            "No se pudo guardar el borrador de la presentación: está abierto en otro programa. Ciérrelo y vuelva a "
            "correr." if isinstance(exc, PermissionError) else
            "No se pudo guardar el borrador de la presentación: el disco está lleno o la carpeta no deja escribir. "
            "Libere espacio o revise la carpeta y vuelva a correr.")
    return done, skipped
