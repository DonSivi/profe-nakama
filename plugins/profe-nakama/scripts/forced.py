"""What the teacher forced (creator, nota 83; plan sin fallas S7).

Creator: «todo lo que pidan o cambios de encabezados o cosas asi fuerzan el plugin!». A request against a rule of the
plugin is saved, only with the teacher's answer to the fixed forcing question (preferences.py force), as one line of a
preference file:

  [<document>] Forzado (<control>) «<the teacher's words>» (<date>)

<control> is either the id of one control of the delivery gate (its row in skills/luffy/references/way-outs.md),
which the gate then skips for that document and that scope only, or «encima»: a change the programs cannot make (a
font, a colour, a header, a part the generator always builds), which the crew applies on top of the document after it
passed every control (deliver.py --change-on-top). A document a forced line applies to is marked as forced and sends
no failure report.

Never forceable (creator, L149): that the document opens (the «zip» package check, and the final check of a forced
change), that only kuma deletes, that preferences are saved and removed only with the teacher's confirmation, and the
version stamp. Those are not gate controls, so no forced line can name them.

Reading never breaks a delivery: a file that cannot be read, a malformed line or an unknown control counts as no
preference.
"""
import re
import unicodedata
from pathlib import Path

ON_TOP = "encima"
NEVER = {"zip"}   # the package check of the deck: the document must open
LINE = re.compile(r"^\[([^\]]+)\]\s+Forzado\s+\(([^)]+)\)\s+«(.+)»\s+\(\d{4}-\d{2}-\d{2}\)$")
# The mark of each kind the gate receives (deliver.py KINDS), as the preference lines write it.
MARKS = {"antologia": "antología", "resumen": "resumen", "cuestionario": "cuestionario", "practica": "práctica",
         "proyecto": "proyecto", "examen": "examen", "presentacion": "presentación", "planeamiento": "planeamiento"}
WORD = "word"   # every Word document: all but the deck (creator, L155: «los word deben ser en letra calibri»)
DECK = "presentacion"


def canonical(kind):
    """The kind as deliver.py names it («presentacion»), from any spelling of it or of its mark («Presentación»), or
    None for an unknown kind."""
    k = key(kind)
    return next((name for name, mark in MARKS.items() if k in (key(name), key(mark))), None)


def is_word(kind):
    """Whether the kind is a Word document: a known kind that is not the deck (verifier, L156: never an unknown or
    accented spelling of the deck)."""
    name = canonical(kind)
    return name is not None and name != DECK


def applies(mark, kind):
    """Whether a line with this mark is for this kind: its own mark, «todos», or «word» for every Word document."""
    name = canonical(kind)
    own = key(MARKS[name]) if name else key(kind)
    return mark in (own, "todos") or (mark == WORD and is_word(kind))


def key(text):
    """Comparison form: accents, capitals and spacing do not matter."""
    text = unicodedata.normalize("NFKD", str(text or ""))
    return " ".join("".join(c for c in text if not unicodedata.combining(c)).lower().split())


def gate_controls():
    """The ids of every control of the delivery gate that may be forced: the text, language and page findings
    (way_outs.FINDINGS) and the deck groups (pptx_checks.WAY_OUTS), without the ones that are never forceable."""
    import way_outs
    import pptx_checks
    ids = {rid for _, rid in way_outs.FINDINGS} | set(pptx_checks.WAY_OUTS.values())
    return ids - NEVER


def control(name):
    """The forceable control a name stands for (any capitals, accents or spacing), «encima», or None: an unknown
    name, a wildcard or «all the controls» never stands for one."""
    k = key(name).replace(" ", "")
    if k == ON_TOP:
        return ON_TOP
    return next((rid for rid in sorted(gate_controls()) if key(rid) == k), None)


def files(folder=None):
    """[(scope, preference file)]: the material's (the one holding `folder`) first, then the general one."""
    out = []
    try:
        import nakama
        import topic
        here = nakama.material_of(Path(folder or Path.cwd()).resolve())
        hidden = nakama.hidden_of(here) if here else None
        if hidden:
            out.append(("material", Path(hidden) / "preferences.md"))
        out.append(("todos", topic.home() / "preferences" / "preferences.md"))
    except Exception:
        pass
    return out


def lines(path):
    try:
        text = Path(path).read_text(encoding="utf-8")
    except (OSError, ValueError, TypeError):
        return []
    return [line.strip() for line in text.splitlines() if line.strip() and not line.strip().startswith("#")]


def parse(line):
    """(mark, control, words) of a forced line, or None (any other preference, or a malformed line)."""
    m = LINE.match(line.strip())
    if not m:
        return None
    name = control(m.group(2))
    return (key(m.group(1)), name, m.group(3)) if name else None


def entries(kind, folder=None):
    """[(scope, control, words, line)] of every forced line that applies to this kind: its mark, «todos», or «word»
    for every Word document."""
    out = []
    try:
        for scope, path in files(folder):
            for line in lines(path):
                found = parse(line)
                if found and applies(found[0], kind):
                    out.append((scope, found[1], found[2], line))
    except Exception:
        return []
    return out


def controls(kind, folder=None):
    """The gate controls forced for this kind, in this folder's material or in every material."""
    return {c for _, c, _, _ in entries(kind, folder) if c != ON_TOP}


def changes(kind, folder=None):
    """The teacher's words of every change forced on top for this kind."""
    return [w for _, c, w, _ in entries(kind, folder) if c == ON_TOP]


def is_forced(kind, folder=None):
    return bool(entries(kind, folder))


def finding_control(group, item):
    """The control id of one finding of the gate (a deck group by its title; a text, language or page finding by its
    message, whole or any part of it), or None."""
    import way_outs
    import pptx_checks
    found = pptx_checks.WAY_OUTS.get(str(group).lower())
    if found:
        return found
    parts = list(item) if isinstance(item, tuple) else [item]
    for text in [" | ".join(str(p) for p in parts)] + [str(p) for p in parts]:
        found = way_outs.of_finding(text)
        if found:
            return found
    return None


def without(groups, forced):
    """The gate's groups without the findings of the forced controls (a group left empty goes too)."""
    if not forced:
        return groups
    out = []
    for group, found in groups:
        kept = [item for item in found if finding_control(group, item) not in forced]
        if kept:
            out.append((group, kept))
    return out


def opens(path):
    """Whether a document opens: a sound package that python-docx or python-pptx loads (never forceable)."""
    import zipfile
    path = Path(path)
    try:
        with zipfile.ZipFile(path) as z:
            if z.testzip() is not None:
                return False
        if path.suffix.lower() == ".docx":
            from docx import Document
            Document(str(path))
        elif path.suffix.lower() == ".pptx":
            from pptx import Presentation
            Presentation(str(path))
        else:
            return False
        return True
    except Exception:
        return False


def marked(path):
    """What a delivered document was forced with (deliver.py writes it): a set of control ids, «encima» among them
    when a change was made on top; empty when it is not forced or cannot be read."""
    try:
        import stamp
        value = stamp.properties(path).get("profe-nakama-forzado", "")
    except Exception:
        return set()
    return {v.strip() for v in value.split(",") if v.strip()}


def diagnosis_kept(findings, forced):
    """chopper's findings of a forced document (diagnosis.py): a change made on top leaves only the package findings
    (the plugin no longer answers for that document); forced controls drop only their own findings."""
    if not forced:
        return findings
    if ON_TOP in forced:
        return [f for f in findings if f.get("tipo") == "paquete"]
    import pptx_checks
    import way_outs
    out = []
    for f in findings:
        detail = str(f.get("detalle", ""))
        if f.get("tipo") == "idioma":
            rid = "foreign"
        elif f.get("tipo") == "presentacion":
            rid = pptx_checks.WAY_OUTS.get(detail.split(":", 1)[0].strip().lower())
        else:
            rid = way_outs.of_finding(detail)
        if rid not in forced:
            out.append(f)
    return out
