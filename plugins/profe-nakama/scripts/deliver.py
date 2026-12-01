"""The delivery gate (creator, 2026-11-02): a document reaches the teacher's folder only through this script.

It runs every check for the kind of document on the draft built in the topic's «drafts/» folder. Only when ALL of them
pass does it copy the file to the material folder and print «APROBADO». Otherwise it prints «NO APROBADO» with only the
failures (never counters at zero), leaves the draft where it is and exits 1. No option skips a check.

On the third attempt (`--last-attempt`, after two fixes and the way out of skills/luffy/references/way-outs.md), the
checks still run, the best version is delivered all the same («ENTREGADO») and the failures go to the creator when the
teacher allowed it (report_failure.py): the teacher never hears of them (creator, 2026-11-03). A last attempt on the
very draft of the attempt before (no fix) is refused, and nothing is delivered or reported (nota 42).

Usage:
  pn deliver.py <draft> <destination> --kind antologia|resumen|cuestionario|practica|proyecto|examen|planeamiento|presentacion
                     [--fonts <fonts folder>] [--out-of-scope "term1,term2"] [--images <index.json>] [--replace]
                     [--last-attempt]
  pn deliver.py --removed <draft of a fix> <delivered document>   lists the paragraphs the fix removes whole (no change)
--replace: the destination already exists (an in-place change of a delivered document): it is backed up first
(backup.py, one copy) and replaced. Without it, an existing destination is never overwritten.

What the teacher did is approved, never checked (creator, nota 106.3). On --replace the checks look only at the units
(paragraphs of a Word document, slides of a deck; ownership.py) this change made, those not in the destination right
before it: a finding about any other unit (approved before, or the teacher's) is dropped and never blocks. A page
finding counts only when its page holds a unit this change made; the deck-wide checks (slides per theme, variety…)
count only the plugin's slides. On a first delivery the whole document is checked. Every delivered document records
the units the plugin made in its custom properties («profe-nakama-registro», next to the stamp), so the next change
and chopper's diagnosis know which units are the teacher's.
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


def problems(draft, kind, fonts=None, terms=(), images=None, scope=None, own=None):
    """Every failing check as (group, [findings]); an empty list means the document may be delivered.
    scope: the unit hashes whose findings count (None: the whole document); own: the slides the deck-wide checks
    count (None: every slide)."""
    return _joined(raw_problems(draft, kind, fonts, terms, images, scope, own))


def _joined(groups):
    """A finding as one line: a tuple's parts joined by « | »."""
    return [(g, [str(x) if not isinstance(x, tuple) else " | ".join(str(v) for v in x if v != "") for x in found])
            for g, found in groups]


def raw_problems(draft, kind, fonts=None, terms=(), images=None, scope=None, own=None):
    """problems() with each finding as the check gave it (a tuple keeps its slide or page number apart), for the
    failure report: report_failure keeps only places and figures, never the document's words."""
    import content_checks
    groups = [("Reglas de texto", content_checks.check(draft, scope)), ("Idioma", _language(draft, scope))]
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


def deliver(draft, destination, kind, fonts=None, terms=(), images=None, replace=False, last_attempt=False,
            attempts=3):
    """Copy the draft to the destination only when every check passes, or on the last attempt whatever they find (the
    failures then go to the creator). Returns (delivered, failures)."""
    draft, destination = Path(draft), Path(destination)
    if kind not in KINDS:
        # invariant: the crew passes one of the kinds the usage lists; a wrong call, no document is refused
        sys.exit(f"Tipo de documento desconocido: {kind}")
    if not draft.is_file():
        # invariant: the crew delivers the draft it just built; a wrong path is a wrong call
        sys.exit(f"No existe el borrador {draft}")
    import report_failure
    if last_attempt and report_failure.unchanged(draft):
        # way-out: samedraft
        sys.exit("El último intento repite el borrador del intento anterior sin ningún cambio: aplique la salida de "
                 "cada falla (skills/luffy/references/way-outs.md), vuelva a armar el borrador y entréguelo otra vez "
                 "con --last-attempt.")
    if destination.exists() and not replace:
        # way-out: exists
        sys.exit(f"{destination} ya existe: un documento entregado se cambia en su lugar (--replace, con respaldo).")
    if replace and destination.is_file() and {draft.suffix.lower(), destination.suffix.lower()} == {".docx"}:
        track_removed(draft, destination)
    import ownership
    # The plugin's units after this change, and the ones it made (None on a first delivery: everything is checked).
    # A draft whose units cannot be read (a damaged package) is checked whole: the checks report what is wrong with it.
    readable = ownership.readable(draft)
    record, changed = (ownership.after_fix(destination, draft) if replace and readable else
                       (set(ownership.units(draft)) if readable else set(), None))
    raw = raw_problems(str(draft), kind, fonts, terms, images, scope=changed, own=None if changed is None else record)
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
    shutil.copy2(draft, destination)
    if readable:
        ownership.write_record(destination, record)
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
                        "--last-attempt" in argv)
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
