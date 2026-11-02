"""The only documents profe-nakama makes, with their folders and names (creator, 2026-10-28).

During the beta test a session invented an «Actividad RA2 - ….docx» that no rule asks for. Before luffy tells the
teacher a document is ready, it checks every new file against this catalog; a file outside it is not delivered.
A different name, format or document that the teacher asks for goes to the teacher's preferences instead.

Usage: python3 catalog.py <material folder> <new file> [<new file> …]
Prints one plain line per file outside the catalog and ends with 1; prints nothing and ends with 0 otherwise.
"""
import re
import sys
import unicodedata
from pathlib import Path

CATALOG = [re.compile(p) for p in (
    r"antología/Antología .+\.docx",
    r"resumen/Resumen .+\.docx",
    r"cuestionarios/Cuestionario RA\d+\.docx",
    r"practicas/RA(\d+)/Práctica \d+ RA\1 - .+\.docx",
    r"presentaciones/[^/]+\.pptx",
    r"proyecto/Proyecto Grupo \d+ - .+\.docx",
    r"examen/Examen .+\.docx",
    r"planeamiento/Plan de práctica pedagógica\.docx",
)]


def nfc(text):
    return unicodedata.normalize("NFC", text)          # macOS may store «á» as «a» plus an accent


def outside(folder, files):
    folder = Path(folder).resolve()
    out = []
    for f in files:
        try:
            rel = nfc(Path(f).resolve().relative_to(folder).as_posix())
        except ValueError:
            rel = None
        if rel is None or not any(p.fullmatch(rel) for p in CATALOG):
            out.append(f"«{Path(f).name}» no es un documento de profe-nakama: no se entrega.")
    return out


def main(argv):
    if len(argv) < 2:
        print(__doc__.strip().splitlines()[-2])
        return 2
    found = outside(argv[0], argv[1:])
    for line in found:
        print(line)
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
