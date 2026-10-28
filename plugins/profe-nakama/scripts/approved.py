"""A copy of the Antología and the presentation while they grow outcome by outcome (creator, 2026-10-28).

Only these two are approved one learning outcome at a time, so they are not finished until the last one. While they
grow, `save` keeps ONE copy of each in the topic's hidden folder (`<topic>/approved/`, the same path it has in the
material folder), replacing the previous one, and `check --restore` puts it back if it goes missing. When the last
outcome is approved, `drop` removes the copy. Every other document is finished when it is approved and gets no copy:
documents are never duplicated just in case, and a document the teacher deletes is the teacher's call.

Usage:
  python3 approved.py save <topic folder> <material folder> <document>
  python3 approved.py check [--restore] <topic folder> <material folder>
  python3 approved.py drop <topic folder> <material folder> <document>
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


def drop(topic, material, document):
    rel = Path(document).resolve().relative_to(Path(material).resolve())
    copy = Path(topic) / FOLDER / rel
    if copy.exists():
        copy.unlink()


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
    if argv[:1] == ["drop"] and len(argv) == 4:
        drop(*argv[1:])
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
