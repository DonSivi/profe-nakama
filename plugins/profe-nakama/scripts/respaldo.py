"""One-step undo for delivered documents, without Git and without piling up copies.

Before every in-place edit of a delivered .docx/.pptx, `guardar` keeps ONE copy of the current
version in a hidden folder outside the user's job folder (~/.profe-nakama/respaldos/), replacing
the previous copy. `restaurar` puts it back when the user says «volvé a como estaba».

Usage: python3 respaldo.py guardar|restaurar <file>
"""
import hashlib
import shutil
import sys
from pathlib import Path

ROOT = Path.home() / ".profe-nakama" / "respaldos"


def slot(path):
    path = Path(path).resolve()
    return ROOT / hashlib.sha1(str(path).encode()).hexdigest()[:16] / path.name


def guardar(path):
    target = slot(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(path, target)  # replaces the previous copy: disk use never grows
    return target


def restaurar(path):
    source = slot(path)
    if not source.exists():
        sys.exit(f"No hay versión anterior guardada de {Path(path).name}.")
    shutil.copy2(source, path)
    return path


if __name__ == "__main__":
    action, file = sys.argv[1], sys.argv[2]
    print({"guardar": guardar, "restaurar": restaurar}[action](file))
