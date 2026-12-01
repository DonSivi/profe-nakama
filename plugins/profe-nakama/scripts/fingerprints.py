"""Approved slides stay as they were (creator, 2026-10-26).

During the beta test, fixing one slide broke others the teacher had already approved. When the teacher approves an
outcome's slides, `save` keeps a fingerprint of every slide of the deck; after any later change, `check` names each
slide that changed although it was not one the teacher asked to fix (--allow, by slide number in the fixed deck, with
the slides the fix adds), and each approved slide that is gone although the approved plan did not remove it
(--removed, by its number in the approved deck). Slides are known by their content, never by their number inside the
file, which the engine renumbers on every build: a slide only moved is not named (nota 42). Luffy asks the teacher
about each one with its fixed text before the deck is shown (luffy rule 6).

Usage:
  pn fingerprints.py save <deck.pptx> <fingerprints.json>
  pn fingerprints.py check <deck.pptx> <fingerprints.json> [--allow 47,53] [--removed 9,12]
check prints one plain line per slide that changed, disappeared or appeared without being asked and ends with 1; nothing and 0 otherwise.
"""
import hashlib
from collections import Counter
import json
import sys
from pathlib import Path

from pptx import Presentation


def prints(deck):
    """The fingerprint of each slide in deck order: its XML and what it links to (pictures, charts). It depends only on
    the slide's content: the engine builds the deck again on every change and numbers the slides anew (nota 42)."""
    out = []
    for slide in Presentation(deck).slides:
        h = hashlib.sha256(slide.part.blob)
        for rel in sorted(slide.part.rels.values(), key=lambda r: r.rId):
            h.update(rel.rId.encode())
            h.update(rel.target_ref.encode() if rel.is_external else rel.target_part.blob)
        out.append(h.hexdigest())
    return out


def changed(deck, saved, allow=(), removed=()):
    """One line per approved slide changed without being asked or gone without the plan removing it. A slide whose
    content is one of the approved slides is unchanged wherever it is now, as many times as the approved deck has it. Each approved slide not found (and not
    removed by the plan) is paired with a new slide, first among those after the same unchanged slide, then in order:
    that slide changed. An approved slide left over is gone; a new one left over was added (the fix's added slides go
    in --allow with the asked ones)."""
    approved = list(saved.values()) if isinstance(saved, dict) else list(saved)
    now = prints(deck)

    def after(seq, other, k):   # the content of the nearest slide before k that is in both decks
        return next((seq[i] for i in range(k - 2, -1, -1) if seq[i] in other), None)

    def extra(seq, other):   # the slides of seq beyond the copies of their content that other has (the last ones)
        left, out = Counter(other), []
        for k, digest in enumerate(seq, 1):
            if left[digest]:
                left[digest] -= 1
            else:
                out.append(k)
        return out

    gone = [a for a in extra(approved, now) if a not in removed]
    new = extra(now, approved)
    pairs = []
    for a in list(gone):
        c = next((c for c in new if after(now, approved, c) == after(approved, now, a)), None)
        if c is not None:
            pairs.append(c), gone.remove(a), new.remove(c)
    pairs += new[:len(gone)]
    gone, new = gone[len(new):], new[len(gone):]
    out = [f"La diapositiva {c} estaba aprobada y cambió sin que se pidiera." for c in sorted(pairs) if c not in allow]
    out += [f"La diapositiva {a} estaba aprobada y desapareció sin que se pidiera." for a in gone]
    out += [f"La diapositiva {c} no estaba en lo aprobado y apareció sin que se pidiera." for c in new if c not in allow]
    return out


def main(argv):
    if len(argv) >= 3 and argv[0] == "save":
        Path(argv[2]).write_text(json.dumps(prints(argv[1])), encoding="utf-8")
        return 0
    if len(argv) >= 3 and argv[0] == "check":
        numbers = lambda name: ({int(n) for n in argv[argv.index(name) + 1].split(",") if n.strip()}
                                if name in argv else set())
        found = changed(argv[1], json.loads(Path(argv[2]).read_text(encoding="utf-8")), numbers("--allow"),
                        numbers("--removed"))
        for line in found:
            print(line)
        return 1 if found else 0
    print(__doc__.strip().split("Usage:")[1].strip())
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
