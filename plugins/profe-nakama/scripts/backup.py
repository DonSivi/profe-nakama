"""One-step undo for delivered documents, without Git and without piling up copies.

Before every in-place edit of a delivered .docx/.pptx, `save` keeps ONE copy of the current
version in a hidden folder outside the material folder (~/.profe-nakama/backups/), replacing
the previous copy, with an «origin.txt» naming the file it belongs to (kuma removes copies whose file is gone). `restore` puts it back when the user says «volvé a como estaba».

Usage: python3 backup.py save|restore <file>
"""
import hashlib
import os
import shutil
import sys
from pathlib import Path

ORIGIN = "origin.txt"


def root():
    return Path(os.environ.get("PROFE_NAKAMA_HOME") or Path.home() / ".profe-nakama") / "backups"


def slot(path):
    path = Path(path).resolve()
    return root() / hashlib.sha1(str(path).encode()).hexdigest()[:16] / path.name


def save(path):
    target = slot(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(path, target)  # replaces the previous copy: disk use never grows
    (target.parent / ORIGIN).write_text(str(Path(path).resolve()), encoding="utf-8")
    return target


def restore(path):
    source = slot(path)
    if not source.exists():
        # invariant: a restore asked with no saved copy: the message is the answer to the teacher, no document is refused
        sys.exit(f"No hay versión anterior guardada de {Path(path).name}.")
    shutil.copy2(source, path)
    return path


if __name__ == "__main__":
    action, file = sys.argv[1], sys.argv[2]
    print({"save": save, "restore": restore}[action](file))
