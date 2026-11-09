"""luffy's check before launching a crew subagent: nothing is spent on work that cannot run (creator, 2026-10-28).

A subagent loads its rules and context before it finds out that the presentation is open in PowerPoint or that a
file is missing, and then returns having done nothing. This check costs no model work: it runs first, and when it
fails luffy tells the teacher in one line what to do and launches nothing.

Usage:
  python3 preflight.py [--closed <document> …] [--exists <path> …] [--packages [<python components folder>]]
                       [--fonts <job fonts folder>] [--photos]
--closed: the documents the subagent will rewrite must not be open in Word or PowerPoint (their «~$» lock file).
--exists: the files and folders the subagent needs.
--packages: the Python components the generators import, in the running interpreter (the launcher's own
  environment holds them in its venv) plus the given folder, when it exists (the computer's own Python).
--fonts: the job's fonts folder holds the font files the deck and its checks use (creator, 2026-11-02).
--photos: the photo bank answers (a one-result search), before an image stage.
Prints one plain line per problem, in Spanish, and ends with 1; prints nothing and ends with 0 when all is ready.
"""
import argparse
import importlib.util
import sys
from pathlib import Path

PACKAGES = {"docx": "python-docx", "pptx": "python-pptx", "lxml": "lxml", "PIL": "Pillow", "numpy": "numpy"}


def is_open(document):
    """Word and PowerPoint keep a «~$» lock file next to an open document: «~$» plus the name, or plus its tail
    when the name is long (Word drops its first characters)."""
    document = Path(document)
    for lock in document.parent.glob("~$*"):
        tail = lock.name[2:]
        if tail and document.name.endswith(tail):
            return True
    return False


FONT_FILES = (".ttf", ".otf", ".ttc")


def bank_answers():
    """Whether the free photo bank answers a one-result search (Openverse, no account needed)."""
    import urllib.request
    import free_images
    try:
        req = urllib.request.Request(free_images.OPENVERSE + "?q=escuela&page_size=1", headers=free_images.UA)
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status == 200
    except Exception:
        return False


def problems(closed=(), exists=(), packages=None, fonts=None, photos=False):
    out = []
    for doc in closed:
        if is_open(doc):
            out.append(f"«{Path(doc).name}» está abierto: guardalo y cerralo, y avisame para seguir.")
    for path in exists:
        if not Path(path).exists():
            out.append(f"No encuentro «{Path(path).name}», que hace falta para este paso.")
    if packages is not None:
        if packages and Path(packages).is_dir():
            sys.path.insert(0, str(packages))
        missing = [name for module, name in PACKAGES.items() if importlib.util.find_spec(module) is None]
        if missing:
            out.append("Faltan componentes para armar los documentos (" + ", ".join(missing) + ").")
    if fonts is not None and not any(f.suffix.lower() in FONT_FILES for f in Path(fonts).glob("*")):
        out.append("Faltan las fuentes de la presentación: hay que descargarlas de nuevo antes de seguir.")
    if photos and not bank_answers():
        out.append("El banco de fotos no responde: revisá la conexión a internet y avisame para seguir.")
    return out


def main(argv):
    p = argparse.ArgumentParser(description="Check that a crew subagent can do its work before launching it.")
    p.add_argument("--closed", nargs="*", default=[])
    p.add_argument("--exists", nargs="*", default=[])
    p.add_argument("--packages", nargs="?", const="")
    p.add_argument("--fonts")
    p.add_argument("--photos", action="store_true")
    args = p.parse_args(argv)
    found = problems(args.closed, args.exists, args.packages, args.fonts, args.photos)
    for line in found:
        print(line)
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
