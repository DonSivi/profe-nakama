"""The version check when a job is resumed (creator, 2026-11-02): luffy runs it before anything else, at no model cost.

One version number for the whole project. The first two numbers (the rules level) change only with the core, for every
AI; the third one also with a change for one AI only. Each version of the CHANGELOG says whom it is for in its heading:
«## 1.0.2 (claude)», «(codex)», «(gemini)», or «(profe-nakama)» when it is for all. For each document of the material
folder it compares the stamp (stamp.py) with the current version:
- reglas: another rules level: luffy offers chopper's review;
- controles: the same rules level, with a later third number meant for this AI or for all: luffy runs the automatic
  checks silently (diagnosis.py) and speaks only if they find something;
- otherwise nothing changed for these documents and luffy says nothing.
A document without the stamp is the teacher's (or made outside the plugin): it is never offered for review (creator,
nota 106.3: what the teacher did is approved as it is).

Usage: pn versions.py <material folder>     prints JSON {"reglas": [...], "controles": [...]} (paths relative)
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import stamp  # noqa: E402

CHANGELOG = HERE.parent / "CHANGELOG.md"
DELIVERABLES = ("antología", "resumen", "cuestionarios", "practicas", "presentaciones", "proyecto", "examen", "planeamiento")


def numbers(v):
    """«1.2.3» → (1, 2, 3); None for anything that is not a version number («beta», no stamp)."""
    m = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)", (v or "").strip())
    return tuple(map(int, m.groups())) if m else None


def scopes(changelog):
    """{version: whom it is for} from the CHANGELOG headings."""
    return {m.group(1): m.group(2).strip().lower()
            for m in re.finditer(r"(?m)^##\s+(\d+\.\d+\.\d+)\s*\(([^)]+)\)", changelog)}


def what_changed(made, current, platform, changelog):
    """«reglas», «controles» or None for a document made with version `made` (None: no stamp, the teacher's)."""
    if made is None or made == current:
        return None
    old, new = numbers(made), numbers(current)
    if old is None or new is None or old[:2] != new[:2]:
        return "reglas"
    for version, whom in scopes(changelog).items():
        n = numbers(version)
        if n and n[:2] == old[:2] and old < n <= new and whom in (platform, "profe-nakama"):
            return "controles"
    return None


def check(material, current=None, platform=None, changelog=None):
    material = Path(material)
    current = current or stamp.plugin_version()
    platform = platform or stamp.platform()
    changelog = changelog if changelog is not None else CHANGELOG.read_text(encoding="utf-8")
    out = {"reglas": [], "controles": []}
    for folder in DELIVERABLES:
        for f in sorted((material / folder).rglob("*")):
            if f.suffix in (".docx", ".pptx") and not f.name.startswith("~$"):
                kind = what_changed(stamp.read(f)["version"], current, platform, changelog)
                if kind:
                    out[kind].append(f.relative_to(material).as_posix())
    return out


def main(argv):
    if len(argv) != 1:
        print(__doc__.split("\n\n")[-1]); return 2
    print(json.dumps(check(argv[0]), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
