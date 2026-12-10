"""The only documents profe-nakama makes, with their folders and names (creator, 2026-10-28).

During the beta test a session invented an «Actividad RA2 - ….docx» that no rule asks for. Before luffy tells the
teacher a document is ready, it checks every new file against this catalog; a file outside it is not delivered.
A different name, format or document that the teacher asks for goes to the teacher's preferences instead.

Usage: pn catalog.py <material folder> <new file> [<new file> …]
       pn catalog.py --extras <material folder> [<topic's hidden folder>]   files and folders no rule names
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


# What the rules place in a topic's hidden folder (luffy workflow «Folder layout»; creator, 2026-10-25: «nunca crear
# archivos ni carpetas que ninguna regla pide»). Anything else at its top level is reported.
HIDDEN_FILES = {"book.md", "anthology.json", "summary.json", "manifest.md", "preferences.md", "topic.json", "tracker.md",
                "identity.json", "identity-crest.png"}   # the material's identity record and its crest copy (identity.py)
HIDDEN_DIRS = {"practices", "project", "exam", "plan", "presentacion", "presentation", "fonts", "images", "icons",
               "previews", "diagnoses", "drafts", "approved", "candidates"}
DELIVERABLE_DIRS = {"antología", "resumen", "cuestionarios", "practicas", "presentaciones", "proyecto", "examen",
                    "planeamiento"}
SYSTEM = {".DS_Store", "Thumbs.db", "desktop.ini"}
NAKAMA = "Nakama.txt"   # carries the job's progress (nakama.py): never an extra, wherever it is (G2)
# A copy the computer or a session made of a document: «… copia.docx», «… (copia).docx», «… (1).docx», «… copy.docx».
COPY = re.compile(r"(?: \(\d+\)| \(?cop(?:ia|y)\)?(?: \d+)?)\.(?:docx|pptx)$", re.I)


def extras(material, hidden=None, material_files=True):
    """Files and folders no rule names: inside the deliverable folders of the material folder (unless
    `material_files` is False: chopper's diagnosis never lists the teacher's files, nota 106.3), and at the top of the
    topic's hidden folder. The teacher's own files beside the deliverable folders, and «Nakama.txt», are left alone."""
    material = Path(material).resolve()
    out = []
    folders = sorted(p for p in material.iterdir() if p.is_dir() and nfc(p.name) in DELIVERABLE_DIRS) if material_files else []
    for folder in folders:
        for f in sorted(folder.rglob("*")):
            if f.is_file() and f.name not in SYSTEM and f.name != NAKAMA and not f.name.startswith("~$") \
                    and (COPY.search(f.name) or not any(p.fullmatch(nfc(f.relative_to(material).as_posix())) for p in CATALOG)):
                out.append(f"«{f.relative_to(material).as_posix()}» no es un documento de profe-nakama")
    if hidden and Path(hidden).is_dir():
        for e in sorted(Path(hidden).iterdir()):
            if e.name in SYSTEM:
                continue
            if (e.is_dir() and e.name not in HIDDEN_DIRS) or (e.is_file() and e.name not in HIDDEN_FILES):
                out.append(f"«{e.name}» en la carpeta oculta del tema: ninguna regla lo pide")
    return out


def main(argv):
    if argv[:1] == ["--extras"] and len(argv) in (2, 3):
        found = extras(*argv[1:])
        for line in found:
            print(line)
        return 1 if found else 0
    if len(argv) < 2:
        print(__doc__.strip().splitlines()[-2])
        return 2
    found = outside(argv[0], argv[1:])
    for line in found:
        print(line)
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
