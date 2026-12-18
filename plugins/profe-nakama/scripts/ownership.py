"""What in a delivered document the plugin made (creator, nota 106.3, 2026-11-09): «Lo que haga el docente se da por
aprobado, no se revisa ni se alerta de errores de nada, no nos hacemos cargo de sus ajustes y/o cambios.»

A unit is a non-empty paragraph of a .docx (body, table cells, text boxes and the table of contents; headers and footers
are not units: the plugin writes them from the school profile and no check reads them as text) or a slide of a .pptx.
Its hash is the first 12 hexadecimal digits of the sha256 of its content:
- paragraph: its text with the whitespace collapsed (a change of format alone keeps the hash);
- slide: its layout, its background and, shape by shape in order, the kind, position, size, text, table text, picture
  bytes and colours. Any edit of the teacher changes it; saving the deck again without changes does not.

The record: deliver.py writes into the delivered document's custom properties (stamp.write, next to the stamp) the
hashes of every unit the plugin made, as «profe-nakama-registro», then «profe-nakama-registro-2», «-3»…: Office keeps
at most 255 characters per property, so each one holds 21 hashes written one after the other, without separators.
- First delivery: every unit is the plugin's.
- A change in place (deliver.py --replace): the units of the draft that were in the delivered document's record, plus
  the units the change made (not in the delivered document right before it). A unit the teacher edited or added never
  enters. A delivered document stamped without a record (made before the record existed) counts as wholly the
  plugin's; one without a stamp, as wholly the teacher's.
- A deck changed in place by the photo stage (pptx_merge.fill_frames): a slide the teacher had changed keeps its slide id
  through the swap, so after_fix leaves it hers (never changed, never in the new record); see after_fix for the rule and
  its limits (it needs the record; an edit slide_hash cannot see leaves the slide counted as the plugin's).
Nothing here refuses a document: it only tells which units the checks look at and which ones nothing may rewrite.
"""
import hashlib
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import stamp  # noqa: E402

RECORD = "profe-nakama-registro"
WIDTH = 12
PER_PROPERTY = 21   # 21 × 12 = 252 characters, under the 255 Office keeps


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:WIDTH]


# ---------------------------------------------------------------- Word
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def paragraph_text(p):
    """The visible text of a w:p element (tabs and breaks count as spaces), with the whitespace collapsed."""
    parts = []
    for el in p.iter():
        if el.tag == W + "t":
            parts.append(el.text or "")
        elif el.tag in (W + "tab", W + "br", W + "cr"):
            parts.append(" ")
    return " ".join("".join(parts).split())


def paragraph_hash(p):
    """The unit hash of a w:p element, or None for a paragraph without text (not a unit)."""
    text = paragraph_text(p)
    return digest(text) if text else None


def holds(el, hashes):
    """Whether the element (a paragraph, a table, a cell…) is or contains a paragraph whose hash is in `hashes`."""
    if el is None:
        return False
    return any(paragraph_hash(p) in hashes for p in el.iter(W + "p"))


# ---------------------------------------------------------------- PowerPoint
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
COLOURS = {A + "srgbClr", A + "schemeClr", A + "prstClr", A + "sysClr"}


def _colours(el):
    return ",".join(c.get("val", "") for c in el.iter() if c.tag in COLOURS)


def _shapes(shapes):
    for sh in shapes:
        yield sh
        if getattr(sh, "shape_type", None) == 6:   # a group: its own box, then what it holds
            yield from _shapes(sh.shapes)


def slide_hash(slide):
    rows = [slide.slide_layout.name or ""]
    bg = slide._element.find(P + "cSld/" + P + "bg")
    if bg is not None:
        rows.append(_colours(bg))
    for sh in _shapes(slide.shapes):
        try:
            kind = str(sh.shape_type)
        except NotImplementedError:
            kind = sh._element.tag
        row = [kind, str(sh.left), str(sh.top), str(sh.width), str(sh.height)]
        if sh.has_text_frame:
            row.append("\n".join(" ".join(p.text.split()) for p in sh.text_frame.paragraphs))
        if getattr(sh, "has_table", False) and sh.has_table:
            row.append("\n".join(" ".join(c.text.split()) for r in sh.table.rows for c in r.cells))
        try:
            row.append(hashlib.sha256(sh.image.blob).hexdigest())
        except (AttributeError, KeyError, ValueError):
            pass
        row.append(_colours(sh._element))
        rows.append("|".join(row))
    return digest("\n".join(rows))


# ---------------------------------------------------------------- units and record
def units(path):
    """The unit hashes of the document, in order (a hash appears again when two units are equal)."""
    path = Path(path)
    if path.suffix.lower() == ".pptx":
        from pptx import Presentation
        return [slide_hash(s) for s in Presentation(str(path)).slides]
    from docx import Document
    return [h for h in (paragraph_hash(p) for p in Document(str(path)).element.body.iter(W + "p")) if h]


def readable(path):
    """Whether the file is a package the units can be read from (a damaged or non-Office file is not)."""
    try:
        units(path)
        return True
    except Exception:   # any reading error: the caller treats the file as having no known units
        return False


def _record_names(props):
    return [RECORD] + [f"{RECORD}-{k}" for k in range(2, len(props) + 2) if f"{RECORD}-{k}" in props]


def read_record(path):
    """The set of hashes of the record, or None when the document has no record."""
    props = stamp.properties(path)
    if RECORD not in props:
        return None
    joined = "".join(props[name] for name in _record_names(props))
    return {joined[k:k + WIDTH] for k in range(0, len(joined), WIDTH) if len(joined[k:k + WIDTH]) == WIDTH}


def write_record(path, hashes, also=None, forget=()):
    """Write the record (replacing any previous one) into the document's custom properties. `also` (a dict of other
    custom properties, as the material's id) goes into the same write, so a big package is rewritten once; the custom
    properties named in `forget` are removed in that same write."""
    joined = "".join(sorted(set(hashes)))
    size = WIDTH * PER_PROPERTY
    chunks = [joined[k:k + size] for k in range(0, len(joined), size)] or [""]
    values = {(RECORD if n == 1 else f"{RECORD}-{n}"): chunk for n, chunk in enumerate(chunks, 1)}
    values.update(also or {})
    stamp.write(path, values, drop=lambda name: name == RECORD or name.startswith(RECORD + "-") or name in forget)


def plugin_units(path):
    """The hashes the plugin made in a delivered document: its record; every unit when it is stamped without a record
    (made before the record existed); none when it has no stamp (the teacher's own document)."""
    record = read_record(path)
    if record is not None:
        return record
    return set(units(path)) if stamp.read(path)["version"] else set()


def _slide_units(path):
    """[(slide id, hash)] of a deck's slides in order: the id PowerPoint keeps for a slide through every edit and move."""
    from pptx import Presentation
    return [(s.slide_id, slide_hash(s)) for s in Presentation(str(path)).slides]


def after_fix(delivered, draft):
    """(record, changed) for a change in place: `changed` holds the draft's units that were not in the delivered
    document right before the change; `record` the draft's units the plugin made. When the delivered document cannot
    be read (or does not exist), it is a first delivery: changed is None and every unit is the plugin's.

    One rule for decks (group 9 part 4, Unit 2): a draft slide whose slide id the delivered deck also has, and whose
    delivered version the plugin did not make (its hash is not in plugin_units), never counts as changed, whatever
    changed in it. So when the program puts a photo into a frame of a slide the teacher had changed, the slide stays hers:
    the gate does not check it and the record does not adopt it. A swapped slide the plugin made enters `changed` as
    always (the gate checks its photo), and so does a rebuilt or added slide, which `merge` gives a new id. The rule needs
    the record: a deck stamped without one (made before the record existed) counts as wholly the plugin's, and a deck
    with none at all as the teacher's, so both keep their sets; and when her only edit is one slide_hash cannot see (an
    animation, the frame's shape, an effect without colour) the slide still hashes as the plugin's. Word documents have
    no slide ids and keep their sets."""
    if Path(draft).suffix.lower() == ".pptx" and Path(delivered).is_file() and readable(delivered) \
            and read_record(delivered) is not None:
        before = set(units(delivered))
        was = dict(_slide_units(delivered))
        mine = plugin_units(delivered)
        slides = _slide_units(draft)
        now = {h for _, h in slides}
        changed = {h for i, h in slides if h not in before and not (i in was and was[i] not in mine)}
        return (now & mine) | changed, changed
    now = set(units(draft))
    if not Path(delivered).is_file() or not readable(delivered):
        return now, None
    before = set(units(delivered))
    changed = now - before
    return (now & plugin_units(delivered)) | changed, changed


def protected(path, delivered=None):
    """The hashes nothing may rewrite in `path`: the teacher's units. With `delivered` (the document as the teacher has
    it, before the change) they are its units outside what the plugin made; without it, the units of `path` outside its
    own record (none when it has no record, as a fresh build)."""
    if delivered is not None:
        if not readable(delivered):
            return set()
        return set(units(delivered)) - plugin_units(delivered)
    record = read_record(path)
    return set() if record is None else set(units(path)) - record
