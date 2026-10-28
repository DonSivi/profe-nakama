"""One copy of each approved document, so approved work is never lost (creator, 2026-10-25).

During the beta test an approved questionnaire vanished from the material folder and had no copy. Now, when the
teacher approves a document, `save` keeps ONE copy of it in the topic's hidden folder (`<topic>/approved/`, the same
path it has in the material folder), replacing the previous one. Never a copy in the teacher's folders. On resuming a
job and before each stage, `check` finds every approved document missing from the material folder and, with
--restore, puts its copy back (so the teacher's own touches made before the approval are kept).

Usage:
  python3 approved.py save <topic folder> <material folder> <document>
  python3 approved.py check [--restore] <topic folder> <material folder>
check prints one plain line per missing document (restored or not) and ends with 1 when one was missing.
"""
import shutil
import sys
from pathlib import Path

FOLDER = "approved"


def save(topic, material, document):
    rel = Path(document).resolve().relative_to(Path(material).resolve())
    target = Path(topic) / FOLDER / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(document, target)          # replaces the previous copy: one per document
    return target


def missing(topic, material):
    base = Path(topic) / FOLDER
    if not base.is_dir():
        return []
    return [(copy, Path(material) / copy.relative_to(base)) for copy in sorted(base.rglob("*"))
            if copy.is_file() and not (Path(material) / copy.relative_to(base)).exists()]


def main(argv):
    if argv[:1] == ["save"] and len(argv) == 4:
        save(*argv[1:])
        return 0
    if argv[:1] == ["check"]:
        restore = "--restore" in argv
        args = [a for a in argv[1:] if a != "--restore"]
        gone = missing(*args)
        for copy, place in gone:
            if restore:
                place.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(copy, place)
                print(f"«{place.name}» no estaba en la carpeta: lo repuse desde la copia aprobada.")
            else:
                print(f"«{place.name}» no está en la carpeta.")
        return 1 if gone else 0
    print(__doc__.strip().split("Usage:")[1].strip())
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
