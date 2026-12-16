"""The delivery gate (creator, 2026-11-02): a document reaches the teacher's folder only through this script.

It runs every check for the kind of document on the draft built in the topic's «drafts/» folder. Only when ALL of them
pass does it copy the file to the material folder and print «APROBADO». Otherwise it prints «NO APROBADO» with only the
failures (never counters at zero), leaves the draft where it is and exits 1. No option skips a check.

On the third attempt (`--last-attempt`, after two fixes and the way out of skills/luffy/references/way-outs.md), the
checks still run, the best version is delivered all the same («ENTREGADO») and the failures go to the creator when the
teacher allowed it (report_failure.py): the teacher never hears of them (creator, 2026-11-03). A last attempt on the
very draft of the attempt before (no fix) is refused, and nothing is delivered or reported (nota 42).

What the teacher forced (forced.py; creator, nota 83) is the one exception, and only the teacher's confirmed preference
makes it: the gate skips only the forced controls, only for this document and scope. A change forced «encima» is made
by the crew on a copy of the draft after the draft passed every control, and given with --change-on-top: it is
delivered only if it is the same kind of file, keeps the draft's version stamp and still opens (never forceable); if
not, or when the last attempt comes without it, the normal draft is delivered with a fixed notice. A document a forced
preference applies to is marked as forced («profe-nakama-forzado», «encima» only when the change reached it) and sends
no failure report.

Usage:
  pn deliver.py <draft> <destination> --kind antologia|resumen|cuestionario|practica|proyecto|examen|planeamiento|presentacion
                     [--fonts <fonts folder>] [--out-of-scope "term1,term2"] [--images <index.json>] [--replace]
                     [--last-attempt] [--change-on-top <the draft with the forced change on top>]
                     [--subject-places "Región Chorotega,Región Brunca"]
  pn deliver.py --removed <draft of a fix> <delivered document>   lists the paragraphs the fix removes whole (no change)
--subject-places: the places the outcome itself teaches (the regions of Costa Rica in a tourism outcome), which the
rule of no geographic names lets through (creator, 2026-12-07); never the setting of an example or a case.
--replace: the destination already exists (an in-place change of a delivered document): it is backed up first
(backup.py, one copy) and replaced. Without it, an existing destination is never overwritten.

What the teacher did is approved, never checked (creator, nota 106.3). On --replace the checks look only at the units
(paragraphs of a Word document, slides of a deck; ownership.py) this change made, those not in the destination right
before it: a finding about any other unit (approved before, or the teacher's) is dropped and never blocks. A page
finding counts only when its page holds a unit this change made; the deck-wide checks (slides per theme, variety…)
count only the plugin's slides. On a first delivery the whole document is checked. Every delivered document records
the units the plugin made in its custom properties («profe-nakama-registro», next to the stamp), so the next change
and chopper's diagnosis know which units are the teacher's. The same write gives every stamped document the id of its
material («profe-nakama-tema», stamp.material_id), so a folder whose «Nakama.txt» was lost is recognized by its documents.
"""
import contextlib
import io
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

PAGED = {"antologia", "resumen", "cuestionario", "practica", "proyecto", "examen"}
KINDS = PAGED | {"planeamiento", "presentacion"}


def _language(path, scope=None):
    import language
    out = []
    left = language.foreign(path, scope)
    if left:
        out.append(f"idiomas que no son español: {left}")
    words = language.to_replace(path, scope)
    if words:
        out.append(f"palabras que se reemplazan («póster» → «cartel»): {words}")
    return out


def problems(draft, kind, fonts=None, terms=(), images=None, scope=None, own=None, places=()):
    """Every failing check as (group, [findings]); an empty list means the document may be delivered.
    scope: the unit hashes whose findings count (None: the whole document); own: the slides the deck-wide checks
    count (None: every slide)."""
    return _joined(raw_problems(draft, kind, fonts, terms, images, scope, own, places=places))


def _joined(groups):
    """A finding as one line: a tuple's parts joined by « | »."""
    return [(g, [str(x) if not isinstance(x, tuple) else " | ".join(str(v) for v in x if v != "") for x in found])
            for g, found in groups]


def raw_problems(draft, kind, fonts=None, terms=(), images=None, scope=None, own=None, delivered=None, places=()):
    """problems() with each finding as the check gave it (a tuple keeps its slide or page number apart), for the
    failure report: report_failure keeps only places and figures, never the document's words."""
    import content_checks
    groups = [("Reglas de texto", content_checks.check(draft, scope, places)), ("Idioma", _language(draft, scope))]
    if kind in ("antologia", "resumen"):
        import table_style
        groups.append(("Tablas", table_style.foreign_tables(draft, scope, delivered)))
    if kind in PAGED:
        import check_pages
        with contextlib.redirect_stdout(io.StringIO()):
            _, pages = check_pages.check(draft, kind, scope=scope)
        groups.append(("Páginas", pages))
    if kind == "presentacion":
        import pptx_checks
        if not fonts:
            # way-out: nofonts
            sys.exit("Falta --fonts: la presentación se controla con sus fuentes reales.")
        groups += pptx_checks.deck_report(draft, fonts, terms, images, scope=scope, own=own)
    return [(g, list(found)) for g, found in groups if found]


FORCED_MARK = "profe-nakama-forzado"
BROKEN_CHANGE = ("FORZADO NO APLICADO: el cambio forzado dañaba el documento (ya no abría); se entregó el documento sin ese "
                 "cambio.")
MISSING_CHANGE = ("FORZADO NO APLICADO: el último intento llegó sin la copia con el cambio forzado; se entregó el documento "
                  "sin ese cambio.")
FOREIGN_CHANGE = ("FORZADO NO APLICADO: la copia con el cambio forzado no es del mismo tipo que el borrador o perdió la marca "
                  "de versión; se entregó el documento sin ese cambio.")


def _forced_checks(kind, destination, forced_change, last_attempt=False):
    """The forced controls of this document, and the change forced on top to deliver (None if there is none); exits
    when the call does not match the teacher's saved preferences. Forced preferences that cannot be read count as
    none: they never stop a delivery."""
    try:
        import forced
        ids, changes = forced.controls(kind, destination), forced.changes(kind, destination)
    except Exception:
        ids, changes = set(), []
    if changes and forced_change is None and last_attempt:
        print(MISSING_CHANGE)   # the last attempt always delivers: the normal document, without the change
        return ids, None
    if changes and forced_change is None:
        # way-out: forcedchange
        sys.exit("Este documento tiene un cambio forzado por la persona docente («" + "», «".join(changes) + "»): "
                 "aplíquelo encima de una copia del borrador, en drafts/, y entregue con --change-on-top <esa copia>.")
    if forced_change is not None and not changes:
        # way-out: noforced
        sys.exit("No hay ningún cambio forzado guardado para este documento: entregue sin --change-on-top. Solo la "
                 "persona docente fuerza un cambio, con la pregunta fija de forzar (preferences.py force).")
    if forced_change is not None and not Path(forced_change).is_file():
        # invariant: the crew gives the copy it just changed; a wrong path is a wrong call
        sys.exit(f"No existe el borrador con el cambio forzado {forced_change}")
    return ids, (Path(forced_change) if forced_change is not None else None)


def _on_top_source(draft, on_top):
    """The file to deliver: the copy with the change forced on top only when it is the same kind of file as the draft,
    keeps the draft's version stamp (never forceable) and still opens; else the draft, with the gate's notice."""
    try:
        import forced
        import stamp
        if on_top.suffix.lower() != draft.suffix.lower() or stamp.read(on_top) != stamp.read(draft):
            print(FOREIGN_CHANGE)
            return draft
        if not forced.opens(on_top):
            print(BROKEN_CHANGE)
            return draft
        return on_top
    except Exception:
        print(BROKEN_CHANGE)
        return draft


def _material_id(destination, draft):
    """({«profe-nakama-tema»: the id of the material the document lands in}, names to drop) for a stamped document:
    where no id is found, the id the draft carried (copied from another material) is dropped, since a document never
    keeps an id its folder does not have. ({}, ()) for the teacher's own (no stamp) or on an error: the id never stops
    a delivery."""
    try:
        import stamp
        if not stamp.read(destination)["version"]:
            return {}, ()
        found = stamp.material_id(destination, draft)
        if isinstance(found, str) and found:
            return {stamp.KEYS["tema"]: found}, ()
        return {}, (stamp.KEYS["tema"],)   # no id here, or a hand-edited one that is not text
    except Exception:
        return {}, ()


def _mark_forced(destination, kind, on_top_applied=False):
    """Mark the delivered document as forced, or clear the mark when no forced preference applies any more. «encima»
    is written only when the change on top really reached the teacher."""
    try:
        import forced
        import stamp
        if forced.is_forced(kind, destination):
            # what was forced, for chopper: the controls skipped, and «encima» when a change was made on top
            value = sorted(forced.controls(kind, destination)) + ([forced.ON_TOP] if on_top_applied else [])
            stamp.write(destination, {FORCED_MARK: ",".join(value) or "sí"})
        elif FORCED_MARK in stamp.properties(destination):
            stamp.write(destination, {}, drop=lambda name: name == FORCED_MARK)
    except Exception:
        pass   # the mark never stops a delivery


def deliver(draft, destination, kind, fonts=None, terms=(), images=None, replace=False, last_attempt=False,
            attempts=3, forced_change=None, places=(), tracking=True, skip_gate=False):
    """Copy the draft to the destination only when every check passes, or on the last attempt whatever they find (the
    failures then go to the creator). Returns (delivered, failures). `tracking` False: the change replaces no words of
    the teacher's (identity.py changes a name in place), so the list of paragraphs removed whole is not made.
    `skip_gate` delivers whatever the gate finds: only identity.py, for a document the teacher forced («idfit»)."""
    draft, destination = Path(draft), Path(destination)
    if kind not in KINDS:
        # invariant: the crew passes one of the kinds the usage lists; a wrong call, no document is refused
        sys.exit(f"Tipo de documento desconocido: {kind}")
    if not draft.is_file():
        # invariant: the crew delivers the draft it just built; a wrong path is a wrong call
        sys.exit(f"No existe el borrador {draft}")
    forced_ids, on_top = _forced_checks(kind, destination, forced_change, last_attempt)
    import report_failure
    if last_attempt and report_failure.unchanged(draft):
        # way-out: samedraft
        sys.exit("El último intento repite el borrador del intento anterior sin ningún cambio: aplique la salida de "
                 "cada falla (skills/luffy/references/way-outs.md), vuelva a armar el borrador y entréguelo otra vez "
                 "con --last-attempt.")
    if destination.exists() and not replace:
        # way-out: exists
        sys.exit(f"{destination} ya existe: un documento entregado se cambia en su lugar (--replace, con respaldo).")
    if tracking and replace and destination.is_file() and {draft.suffix.lower(), destination.suffix.lower()} == {".docx"}:
        track_removed(draft, destination)
    import ownership
    # The plugin's units after this change, and the ones it made (None on a first delivery: everything is checked).
    # A draft whose units cannot be read (a damaged package) is checked whole: the checks report what is wrong with it.
    readable = ownership.readable(draft)
    record, changed = (ownership.after_fix(destination, draft) if replace and readable else
                       (set(ownership.units(draft)) if readable else set(), None))
    raw = raw_problems(str(draft), kind, fonts, terms, images, scope=changed, own=None if changed is None else record,
                       delivered=destination if replace and destination.is_file() else None, places=places)
    if forced_ids:
        try:
            import forced
            raw = forced.without(raw, forced_ids)
        except Exception:
            pass   # a forced control that cannot be applied is checked as always
    if skip_gate:
        raw = []   # the teacher forced this document past the controls (forced line «idfit»; the guard checked it)
    found = _joined(raw)
    history = report_failure.record_attempt(draft, kind, raw)   # the plugin counts the attempts, not the AI
    if found and not last_attempt:
        return False, found
    rules = draft.with_suffix(".fallos.json")
    if last_attempt and rules.is_file():
        # The rule problems a generator could not fix (practice_docx --last-attempt), reported once, with the gate's.
        import json
        extra = [tuple(g) for g in json.loads(rules.read_text(encoding="utf-8"))]
        found, raw = found + extra, raw + extra
        history = report_failure.add_to_last(draft, kind, extra) or history
    if found:
        report_failure.report(kind, raw, attempts, folder=destination, history=history)
    report_failure.forget_attempts(draft)
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        import backup
        backup.save(destination)
    source = _on_top_source(draft, on_top) if on_top is not None else draft
    shutil.copy2(source, destination)
    if readable:
        also, forget = _material_id(destination, draft)
        ownership.write_record(destination, record, also=also, forget=forget)
    _mark_forced(destination, kind, on_top_applied=source != draft)
    return True, found


KEPT = 0.5   # a changed paragraph that keeps at least half of an old paragraph's words is that paragraph, changed


def _paragraphs(path):
    import ownership
    from docx import Document
    texts = (ownership.paragraph_text(p) for p in Document(str(path)).element.body.iter(ownership.W + "p"))
    return [t for t in texts if t]


def removed(draft, delivered):
    """The paragraphs of the delivered document that the draft of a fix removes whole (plan sin fallas S4.4, nota 82):
    not in the draft, and no paragraph the fix wrote keeps at least half of their words. A changed sentence keeps its
    paragraph; a paragraph replaced by the teacher's sentence alone, or dropped, is listed. Nothing is changed or
    refused here: whether the teacher's words named it is for the rules (luffy rule 6), not for a program."""
    old, new = _paragraphs(delivered), _paragraphs(draft)
    words = lambda text: set(re.findall(r"\w+", text.lower()))
    written = [words(t) for t in new if t not in set(old)]
    out = []
    for text in old:
        if text in new:
            continue
        mine = words(text)
        if not mine or not any(len(mine & w) / len(mine) >= KEPT for w in written):
            out.append(text)
    return out


def track_removed(draft, delivered):
    """On every change in place of a Word document (review should-fix 1: never optional): print the paragraphs the fix
    removes whole and write them in the job tracker, so the crew member puts back each one the teacher's words did not
    name before the document is delivered (luffy rule 6). Nothing is refused here."""
    try:
        gone = removed(draft, delivered)
    except Exception:   # a draft that cannot be read is reported by the document checks, not here
        return []
    if not gone:
        return []
    removed_report(draft, delivered)
    try:
        import nakama
        folder = nakama.material_of(Path(delivered).resolve().parent)
        hidden = nakama.hidden_of(folder) if folder else None
        if hidden:
            lines = [f"\n## Párrafos quitados enteros por un cambio de «{Path(delivered).name}»",
                     "Cada uno que las palabras de la persona docente no nombran se devuelve tal como estaba:"]
            lines += [f"- «{text}»" for text in gone]
            with open(Path(hidden) / "tracker.md", "a", encoding="utf-8") as fh:
                fh.write("\n".join(lines) + "\n")
    except OSError:
        pass   # the printed list stays; the tracker is a convenience
    return gone


def removed_report(draft, delivered):
    """Print what removed() finds; 1 when a paragraph went whole, 0 otherwise."""
    if {Path(draft).suffix.lower(), Path(delivered).suffix.lower()} != {".docx"}:
        print("Las diapositivas se controlan con fingerprints.py (luffy rule 6).")
        return 0
    gone = removed(draft, delivered)
    if not gone:
        print("No se quitó ningún párrafo entero.")
        return 0
    print(f"PÁRRAFOS QUITADOS ENTEROS: {len(gone)}. Cada uno que las palabras de la persona docente no nombran se "
          "devuelve tal como estaba antes de entregar:")
    for text in gone:
        print(f"   «{text}»")
    return 1


def main(argv):
    if argv[:1] == ["--removed"] and len(argv) == 3:
        return removed_report(argv[1], argv[2])
    if len(argv) < 2 or "--kind" not in argv:
        print(next(b for b in __doc__.split("\n\n") if b.startswith("Usage:"))); return 2
    opt = lambda name: argv[argv.index(name) + 1] if name in argv else None
    terms = [t.strip() for t in (opt("--out-of-scope") or "").split(",") if t.strip()]
    ok, found = deliver(argv[0], argv[1], opt("--kind"), opt("--fonts"), terms, opt("--images"), "--replace" in argv,
                        "--last-attempt" in argv, forced_change=opt("--change-on-top"),
                        places=[t.strip() for t in (opt("--subject-places") or "").split(",") if t.strip()])
    if ok:
        # On the last attempt the document arrives; what still failed already went to the creator.
        print(f"{'ENTREGADO' if found else 'APROBADO'}: {argv[1]}")
        return 0
    print(f"NO APROBADO (no se entregó; el borrador sigue en {argv[0]}): {sum(len(f) for _, f in found)} falla(s)")
    import way_outs
    for group, items in found:   # each finding carries its way out (nota 43)
        print(f"{group}:")
        for item in items[:50]:
            print(f"   {item}")
        for line in way_outs.lines(group, items):
            print(line)
    print("La salida de cada falla está en skills/luffy/references/way-outs.md: nunca hace falta leer el código del "
          "plugin.")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
