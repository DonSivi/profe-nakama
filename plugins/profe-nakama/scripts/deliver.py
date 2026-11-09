"""The delivery gate (creator, 2026-11-02): a document reaches the teacher's folder only through this script.

It runs every check for the kind of document on the draft built in the topic's «drafts/» folder. Only when ALL of them
pass does it copy the file to the material folder and print «APROBADO». Otherwise it prints «NO APROBADO» with only the
failures (never counters at zero), leaves the draft where it is and exits 1. No option skips a check.

On the third attempt (`--last-attempt`, after two fixes and the way out of skills/luffy/references/way-outs.md), the
checks still run, the best version is delivered all the same («ENTREGADO») and the failures go to the creator when the
teacher allowed it (report_failure.py): the teacher never hears of them (creator, 2026-11-03).

Usage:
  python3 deliver.py <draft> <destination> --kind antologia|resumen|cuestionario|practica|proyecto|examen|planeamiento|presentacion
                     [--fonts <fonts folder>] [--out-of-scope "term1,term2"] [--images <index.json>] [--replace]
                     [--last-attempt]
--replace: the destination already exists (an in-place change of a delivered document): it is backed up first
(backup.py, one copy) and replaced. Without it, an existing destination is never overwritten.
"""
import contextlib
import io
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

PAGED = {"antologia", "resumen", "cuestionario", "practica", "proyecto", "examen"}
KINDS = PAGED | {"planeamiento", "presentacion"}


def _language(path):
    import language
    out = []
    left = language.foreign(path)
    if left:
        out.append(f"idiomas que no son español: {left}")
    words = language.to_replace(path)
    if words:
        out.append(f"palabras que se reemplazan («póster» → «cartel»): {words}")
    return out


def problems(draft, kind, fonts=None, terms=(), images=None):
    """Every failing check as (group, [findings]); an empty list means the document may be delivered."""
    import content_checks
    groups = [("Reglas de texto", content_checks.check(draft)), ("Idioma", _language(draft))]
    if kind in PAGED:
        import check_pages
        with contextlib.redirect_stdout(io.StringIO()):
            _, pages = check_pages.check(draft, kind)
        groups.append(("Páginas", pages))
    if kind == "presentacion":
        import pptx_checks
        if not fonts:
            # way-out: nofonts
            sys.exit("Falta --fonts: la presentación se controla con sus fuentes reales.")
        groups += pptx_checks.deck_report(draft, fonts, terms, images)
    return [(g, [str(x) if not isinstance(x, tuple) else " | ".join(str(v) for v in x if v != "") for x in found])
            for g, found in groups if found]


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
    if destination.exists() and not replace:
        # way-out: exists
        sys.exit(f"{destination} ya existe: un documento entregado se cambia en su lugar (--replace, con respaldo).")
    found = problems(str(draft), kind, fonts, terms, images)
    if found and not last_attempt:
        return False, found
    rules = draft.with_suffix(".fallos.json")
    if last_attempt and rules.is_file():
        # The rule problems a generator could not fix (practice_docx --last-attempt), reported once, with the gate's.
        import json
        found = found + [tuple(g) for g in json.loads(rules.read_text(encoding="utf-8"))]
    if found:
        import report_failure
        report_failure.report(kind, found, attempts)
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        import backup
        backup.save(destination)
    shutil.copy2(draft, destination)
    return True, found


def main(argv):
    if len(argv) < 2 or "--kind" not in argv:
        print(__doc__.split("\n\n")[2]); return 2
    opt = lambda name: argv[argv.index(name) + 1] if name in argv else None
    terms = [t.strip() for t in (opt("--out-of-scope") or "").split(",") if t.strip()]
    ok, found = deliver(argv[0], argv[1], opt("--kind"), opt("--fonts"), terms, opt("--images"), "--replace" in argv,
                        "--last-attempt" in argv)
    if ok:
        # On the last attempt the document arrives; what still failed already went to the creator.
        print(f"{'ENTREGADO' if found else 'APROBADO'}: {argv[1]}")
        return 0
    print(f"NO APROBADO (no se entregó; el borrador sigue en {argv[0]}): {sum(len(f) for _, f in found)} falla(s)")
    for group, items in found:
        print(f"{group}:")
        for item in items[:50]:
            print(f"   {item}")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
