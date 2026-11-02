"""How many of the topic's cases fall in the specialty (creator, 2026-10-25; notes L116-118): «no quiero que sea lo
único». Each case in a practice, project or exam spec records its trade or field («oficio»): the spec's «oficios»
list, each «casos_grupo» entry and each project group. This script counts them across the topic's hidden folder and
warns when almost all of them (three out of four or more) are in the specialty.

Usage: python3 specialty_share.py <topic's hidden folder> "<specialty, as the specs write it>"
Prints one plain line and ends with 1 when almost all cases are in the specialty; prints the share and ends with 0.
"""
import json
import sys
import unicodedata
from pathlib import Path

ALMOST_ALL = 0.75
FOLDERS = ("practices", "project", "exam")


def norm(text):
    text = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode().lower()
    return " ".join(text.split())


def trades(spec):
    out = list(spec.get("oficios", []))
    for part in spec.get("partes", []):
        out += [c["oficio"] for c in part.get("casos_grupo", []) if c.get("oficio")]
    out += [g["oficio"] for g in spec.get("grupos", []) if isinstance(g, dict) and g.get("oficio")]
    return out


def share(hidden, specialty):
    found = [t for folder in FOLDERS for f in sorted((Path(hidden) / folder).glob("*.json"))
             for t in trades(json.loads(f.read_text(encoding="utf-8")))]
    inside = sum(1 for t in found if norm(t) == norm(specialty))
    return inside, len(found)


def main(argv):
    if len(argv) != 2:
        print(__doc__.split("\n\n")[-1]); return 2
    inside, total = share(*argv)
    if total and inside / total >= ALMOST_ALL:
        print(f"{inside} de {total} casos son de {argv[1]}: casi todos. Los próximos, de otras profesiones, oficios o "
              "situaciones de la vida diaria.")
        return 1
    print(f"{inside} de {total} casos son de {argv[1]}.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
