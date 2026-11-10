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
keys> replaces only those, e.g. pending_keys(...) in the images stage, once the photos are in the image folder.
The deck keeps its version stamp: adding slides is an in-place change (luffy workflow «Version stamp»).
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

from pptx_engine import PENDING, Deck, Sl  # noqa: E402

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
        auto = c.get("auto", "todo" if c["tipo"] in ("portada", "seccion", "despedida") else 1)
        want = c.get("builds", c["clics"])
        if auto != "todo" and len(sl.steps) != want:
            return f"Diapositiva {n} ({c['key']}): {len(sl.steps)} pasos construidos, se esperaban {want}"
        sl.finalize(auto)   # the engine's refusals while it finalizes (eanim, erec), never a traceback
        clicks = sum(1 for st in sl.final_steps if st["trig"] == "click")
        exp = 0 if auto == "todo" else want - auto - c.get("tras", 0)
        if clicks != exp:
            return f"Diapositiva {n} ({c['key']}): {clicks} clics, se esperaban {exp}"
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


def merge(user_path, new_path, out_path, slides, rebuild=False):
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
    media_n = 1
    next_rid = max(int(x) for x in re.findall(r'Id="rId(\d+)"', zu.read("ppt/_rels/presentation.xml.rels").decode("utf8"))) + 1
    next_id = max(int(x) for x in re.findall(r'<p:sldId id="(\d+)"', pres)) + 1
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
            if typ.endswith("/slideLayout"):
                return m.group(0).replace(target, f"../slideLayouts/{blank}")
            if typ.endswith("/image"):
                src = "ppt/" + target.replace("../", "")
                ext = src.rsplit(".", 1)[1]
                while f"ppt/media/imageRA{media_n}.{ext}" in used_media:
                    media_n += 1
                dst = f"ppt/media/imageRA{media_n}.{ext}"
                used_media.add(dst)
                new_parts[dst] = zn.read(src)
                return m.group(0).replace(target, f"../media/imageRA{media_n}.{ext}")
            # invariant: the draft comes from the engine, whose slides relate only to their layout and images
            raise SystemExit(f"Relación no prevista en {sn}: {typ}")
        rels = re.sub(r'<Relationship [^>]*?Type="([^"]+)"[^>]*?Target="([^"]+)"[^>]*/>', fix, rels)
        for t_ in re.findall(r'Target="([^"]+)"', rels):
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
    media_types = {"svg": "image/svg+xml", "jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png"}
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
    """Keys of the sequence's slides that still show a pending image frame in the teacher's deck: the only slides
    the images stage rebuilds (one the teacher already changed has no pending frame left)."""
    _, existing, _, _, _ = plan(user_path, slides)
    with zipfile.ZipFile(user_path) as zu:
        return {k for k, s in existing.items() if f'name="{PENDING}' in zu.read(s["part"]).decode("utf8")}


def add(user_path, out_path, slides, builders, draft=None, redo=False):
    """Build the sequence into `draft` and merge it into a copy of the teacher's deck; returns the merge report and
    the draft deck (its .images feed the credits)."""
    draft = draft or str(Path(out_path).with_suffix("")) + "-borrador.pptx"
    prefix, existing, _, _, _ = plan(user_path, slides)
    redone = set(existing) if redo is True else set(redo or ()) & set(existing)
    import stamp
    earlier = set(existing) if stamp.made_earlier(user_path) else set()
    deck = build_all(slides, builders, len(prefix) + 1, draft, kept=set(existing) - redone, earlier=earlier)
    return merge(user_path, draft, out_path, slides, rebuild=redo), deck
