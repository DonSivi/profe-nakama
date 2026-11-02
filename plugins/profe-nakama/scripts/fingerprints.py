"""Approved slides stay as they were (creator, 2026-10-26).

During the beta test, fixing one slide broke others the teacher had already approved. When the teacher approves an
outcome's slides, `save` keeps a fingerprint of every slide of the deck; after any later change, `check` names each
slide that changed although it was not one the teacher asked to fix (--allow, by slide number). Such a change is
undone or, if it is really needed, asked of the teacher before the deck is shown.

Usage:
  python3 fingerprints.py save <deck.pptx> <fingerprints.json>
  python3 fingerprints.py check <deck.pptx> <fingerprints.json> [--allow 47,53]
check prints one plain line per approved slide that changed or disappeared and ends with 1; nothing and 0 otherwise.
"""
import hashlib
import json
import sys
from pathlib import Path

from pptx import Presentation


def prints(deck):
    """{slide id: hash of its XML and its relationships}; the id survives slides added or moved around it."""
    out = {}
    for slide in Presentation(deck).slides:
        h = hashlib.sha256(slide.part.blob)
        for rel in sorted(slide.part.rels.values(), key=lambda r: r.rId):
            h.update(rel.rId.encode())
            h.update(rel.target_ref.encode() if rel.is_external else rel.target_part.blob)
        out[str(slide.slide_id)] = h.hexdigest()
    return out


def changed(deck, saved, allow=()):
    now, numbers = prints(deck), {str(s.slide_id): n for n, s in enumerate(Presentation(deck).slides, 1)}
    out = []
    for sid, digest in saved.items():
        if sid not in now:
            out.append("Una diapositiva aprobada desapareció.")
        elif now[sid] != digest and numbers[sid] not in allow:
            out.append(f"La diapositiva {numbers[sid]} estaba aprobada y cambió sin que se pidiera.")
    return out


def main(argv):
    if len(argv) >= 3 and argv[0] == "save":
        Path(argv[2]).write_text(json.dumps(prints(argv[1])), encoding="utf-8")
        return 0
    if len(argv) >= 3 and argv[0] == "check":
        allow = set()
        if "--allow" in argv:
            allow = {int(n) for n in argv[argv.index("--allow") + 1].split(",") if n.strip()}
        found = changed(argv[1], json.loads(Path(argv[2]).read_text(encoding="utf-8")), allow)
        for line in found:
            print(line)
        return 1 if found else 0
    print(__doc__.strip().split("Usage:")[1].strip())
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
