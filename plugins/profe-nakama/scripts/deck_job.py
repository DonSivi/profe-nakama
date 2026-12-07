"""One call that builds the deck, checks it and draws its previews, and says only what is wrong (creator, 2026-12-01:
«1, 2 y 4 me parece muy bien!»; odd/tasks/presentacion-consumo.md, S1).

nami's deck script (engine.md) is a short work script in the topic's hidden folder, `presentation/armar.py`, that
calls run(); the launcher runs it in the cage like any work script, so the slide code still writes only inside the
hidden folder. run() reads the job's own parts from the work area: contenido.py (SLIDES), diseno.py (imported by the
slide files) and diapositivas/ (one file per slide).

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
import json
import re
import sys
from pathlib import Path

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
    for n, slide in enumerate(Presentation(str(deck)).slides, 1):
        for sh in slide.shapes:
            if sh.name.startswith(pe.PENDING):
                key = sh.name[len(pe.PENDING):]
                rows.append(dict(diapositiva=n, clave=key, buscar=(pending or {}).get(key, key),
                                 palabras=list(pe.D.searches.get(key, [])),
                                 ancho=round(sh.width / 9525), alto=round(sh.height / 9525)))
    return rows


def _merged_images(merged, built, built_path):
    """The photos and pending frames of the whole merged deck, as write_credits reads them (`.images`: [(slide, key,
    kind)]): found by the names the engine gives them («Foto: <key>», PENDING<key>); a photo of the outcome just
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


def run(title, families=(), fonts_dir=None, title_font=None, body_font=None, index_path=None, credits=None,
        teacher=None, outcome=None, redo=(), changed=(), paused=(), drop_titles=(), out_of_scope=(), pending=None,
        approximate=None, reasons=None, work=None):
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
    sys.path.insert(0, str(work))
    import importlib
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
    builders = pp.slide_builders(work / "diapositivas")
    if pending is None:   # what to look for, as the design gave it to use_design (images.md handoff)
        import pptx_engine
        pending = dict(pptx_engine.D.pending)
    draft = hidden / "drafts" / f"{title}.pptx"
    fonts = str(fonts_dir) if fonts_dir else None
    record = {}
    if (hidden / "topic.json").is_file():
        try:
            record = json.loads((hidden / "topic.json").read_text(encoding="utf-8"))
        except ValueError:
            record = {}
    destination = Path(record["folder"]) / "presentaciones" / f"{title}.pptx" if record.get("folder") else None
    draft.parent.mkdir(parents=True, exist_ok=True)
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
        # only this outcome's slides; `draft` is the merged deck
        outcome_draft = hidden / "drafts" / f"{title}-borrador.pptx"
        report, built = pm.add(str(base), str(draft), sequence, builders, draft=str(outcome_draft), redo=set(redo))
        print(report)   # the teacher's package keeps her embedded fonts, as with pptx_merge.add alone
        if index_path and credits:   # every photo of the merged deck, the earlier outcomes' included (CC BY)
            images = _merged_images(merged=draft, built=built, built_path=outcome_draft)
            pp.write_credits(images, index_path, credits, approximate, reasons, pending)
    else:
        if destination is not None and destination.is_file():
            _refuse(f"La presentación ya está entregada ({destination.name}): nunca se rehace (nota 107). Agregá o "
                    "corregí con teacher=<ese archivo> y outcome=<RA>.")
        before = None
        pp.build(slides, builders, draft, families=families, fonts_dir=fonts, title_font=title_font,
                 body_font=body_font, index_path=index_path, credits=credits, approximate=approximate,
                 reasons=reasons, pending=pending, replace=True)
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
