"""Font files as the plugin reads them: single fonts (.ttf, .otf) and collections (.ttc), where several faces share one
file (creator, 2026-12-02; odd task presentacion-consumo, T5b). Many system fonts of macOS (Avenir Next, Didot,
Baskerville, Optima, Helvetica…) and some of Windows come as collections; system fonts are as valid a source for a
deck as downloaded ones, so the plugin measures, previews and embeds them like any other.

A face is named by a spec: the file's path, and for a collection «#» and the face's index («Optima.ttc#1»). The
deck's `families` list and the fonts folder index use the same specs.
"""
import io
import struct
from pathlib import Path

SEP = "#"


def split(spec):
    """(path, index) of a spec: «Optima.ttc#1» → (Path("Optima.ttc"), 1); a plain path → (path, 0)."""
    text = str(spec)
    head, sep, tail = text.rpartition(SEP)
    if sep and tail.isascii() and tail.isdigit() and head.lower().endswith((".ttc", ".otc")):
        return Path(head), int(tail)
    return Path(text), 0


def spec(path, index=0):
    """The spec of a face: the plain path for a single font, «path#index» for a face of a collection."""
    return f"{path}{SEP}{index}" if is_collection(Path(path).read_bytes()[:4]) else str(path)


def is_collection(data):
    return data[:4] == b"ttcf"


def offsets(data):
    """Where each face's table directory starts: every face of a collection, or [0] for a single font."""
    if not is_collection(data):
        return [0]
    count = struct.unpack(">I", data[8:12])[0]
    return list(struct.unpack(f">{count}I", data[12:12 + 4 * count]))


def count(path):
    """How many faces the file holds (1 for a single font)."""
    return len(offsets(Path(path).read_bytes()))


def directory(data, base=0):
    """{tag: (checksum, offset, length)} of the face whose table directory starts at `base`; offsets count from the
    start of the file, in a single font and in a collection alike."""
    num = struct.unpack(">H", data[base + 4:base + 6])[0]
    out = {}
    for i in range(num):
        tag, cs, off, ln = struct.unpack(">4sIII", data[base + 12 + 16 * i:base + 28 + 16 * i])
        out[tag] = (cs, off, ln)
    return out


def _checksum(data):
    data += b"\0" * (-len(data) % 4)
    return sum(struct.unpack(f">{len(data) // 4}I", data)) & 0xFFFFFFFF


def face_bytes(face):
    """The bytes of a standalone font for a spec: a single font is its file as it is; a face of a collection is
    rebuilt as a font of its own (its tables copied, each table's checksum and the head's whole-file adjustment
    computed again), so it embeds in a deck like any other font."""
    path, index = split(face)
    return face_from(path.read_bytes(), index, path.name)


def face_from(data, index=0, name="la fuente"):
    """face_bytes for a file's bytes already read: the font itself, or face `index` of a collection rebuilt."""
    if not is_collection(data):
        return data
    faces = offsets(data)
    if index >= len(faces):
        # invariant: specs come from the fonts folder index or the font census, never typed by hand
        raise ValueError(f"{name} tiene {len(faces)} estilos (del 0 al {len(faces) - 1}); no existe el {index}")
    base = faces[index]
    found = directory(data, base)
    tags = sorted(t for t in found if t != b"DSIG")     # a collection's signature never belongs to one face
    n = len(tags)
    power = 1 << (n.bit_length() - 1)
    header = data[base:base + 4] + struct.pack(">HHHH", n, power * 16, power.bit_length() - 1, n * 16 - power * 16)
    records, body = [], b""
    offset = 12 + 16 * n
    head_at = None
    for tag in tags:
        _, off, ln = found[tag]
        table = data[off:off + ln]
        if tag == b"head":
            table = table[:8] + b"\0\0\0\0" + table[12:]      # the adjustment is computed on the whole font below
            head_at = offset + len(body)
        records.append(struct.pack(">4sIII", tag, _checksum(table), offset + len(body), ln))
        body += table + b"\0" * (-ln % 4)
    font = bytearray(header + b"".join(records) + body)
    if head_at is not None:
        font[head_at + 8:head_at + 12] = struct.pack(">I", (0xB1B0AFBA - _checksum(bytes(font))) & 0xFFFFFFFF)
    return bytes(font)


def open_font(face, size):
    """A PIL font for a spec, the face of a collection included."""
    from PIL import ImageFont
    path, index = split(face)
    return ImageFont.truetype(str(path), size, index=index)


def fs_type(font):
    """The embedding permission (OS/2 fsType) of a standalone font's bytes; None when the font has no OS/2 table,
    so its licence cannot be known (Courier.ttc of macOS)."""
    found = directory(font)
    if b"OS/2" not in found:
        return None
    _, off, _ = found[b"OS/2"]
    return struct.unpack(">H", font[off + 8:off + 10])[0]


def embeddable(fs):
    """True when the font's licence lets a deck embed it and stay editable on any computer: installable (0) or
    editable (8). Restricted (2) forbids embedding; preview and print only (4) opens the deck read-only where the font
    is not installed; bitmap-only embedding (0x200) loses the outlines. A font without its licence table never."""
    if fs is None or fs & 0x2 or fs & 0x200:
        return False
    if fs & 0x4 and not fs & 0x8:
        return False
    return True


def outlines(font):
    """«TrueType» or «CFF»: the kind of outlines of a standalone font's bytes (PowerPoint embeds TrueType ones)."""
    return "CFF" if b"CFF " in directory(font) or b"CFF2" in directory(font) else "TrueType"


def names_from_table(table):
    """{name id: text} of a font's name table, each id read in the same language order the plugin uses everywhere
    (creator, 2026-12-02: «no podés medir con un idioma y luego aplicar otro, debería ser parejo, siempre»): the
    Windows English (US) record, then the Macintosh English one, then any Windows record."""
    _, count, strings = struct.unpack(">HHH", table[:6])
    out, rank = {}, {}
    for k in range(count):
        plat, enc, lang, nid, length, off = struct.unpack(">6H", table[6 + 12 * k:18 + 12 * k])
        order = 0 if (plat, lang) == (3, 0x409) else 1 if (plat, enc, lang) == (1, 0, 0) else 2 if plat == 3 else None
        if order is None or order >= rank.get(nid, 3):
            continue
        raw = table[strings + off:strings + off + length]
        out[nid], rank[nid] = raw.decode("mac_roman" if plat == 1 else "utf-16-be", "ignore"), order
    return out


def names(data, base=0):
    """{name id: text} of the face whose table directory starts at `base` (names_from_table); {} without a name table."""
    found = directory(data, base)
    if b"name" not in found:
        return {}
    _, off, ln = found[b"name"]
    return names_from_table(data[off:off + ln])


def windows_ready(font):
    """True when a standalone font's bytes carry what Windows needs to load it from a deck: a Windows character map
    (platform 3) and its family, style and full names in Windows records. Many macOS fonts carry only Macintosh ones
    (Helvetica, Times, Didot, Optima…), and PowerPoint on Windows would show another font in their place."""
    found = directory(font)
    if b"cmap" not in found or b"name" not in found:
        return False
    _, off, _ = found[b"cmap"]
    count = struct.unpack(">H", font[off + 2:off + 4])[0]
    platforms = {struct.unpack(">H", font[off + 4 + 8 * i:off + 6 + 8 * i])[0] for i in range(count)}
    if 3 not in platforms:
        return False
    _, noff, _ = found[b"name"]
    _, ncount, _ = struct.unpack(">HHH", font[noff:noff + 6])
    windows = {struct.unpack(">6H", font[noff + 6 + 12 * k:noff + 18 + 12 * k])[3] for k in range(ncount)
               if struct.unpack(">H", font[noff + 6 + 12 * k:noff + 8 + 12 * k])[0] == 3}
    return {1, 2, 4} <= windows


def refusal(font):
    """Why a deck may not embed this standalone font, or None: TrueType outlines (what PowerPoint embeds), a licence
    that allows editable embedding, and what Windows needs to show it."""
    if outlines(font) != "TrueType":
        return "tiene contornos CFF y PowerPoint solo incrusta fuentes TrueType"
    if not embeddable(fs_type(font)):
        return ("su licencia no permite incrustarla de forma editable (lo prohíbe, la deja solo para ver e imprimir o no "
                "la declara)")
    if not windows_ready(font):
        return "no trae lo que Windows necesita para mostrarla (su tabla de letras y sus nombres para Windows)"
    return None


# ------------------------------------------------------------------------- the faces a delivered deck holds (EOT)
EOT_COMPRESSED, EOT_XOR = 0x4, 0x10000000
SLOTS = ("regular", "bold", "italic", "boldItalic")


def from_eot(blob):
    """The font inside an Embedded OpenType file (a deck's `.fntdata`), exactly as it was embedded, or None when it
    cannot be read back whole: compressed (MicroType Express), cut, or not an EOT. The XOR mask some writers apply is
    undone."""
    if len(blob) < 82:
        return None
    total, size, _version, flags = struct.unpack("<IIII", blob[:16])
    if struct.unpack("<H", blob[34:36])[0] != 0x504C or flags & EOT_COMPRESSED:
        return None
    if not 0 < size <= total <= len(blob):
        return None
    font = blob[total - size:total]
    if flags & EOT_XOR:
        font = bytes(b ^ 0x50 for b in font)
    return font if font[:4] in (b"\0\1\0\0", b"true") else None


def from_deck(path):
    """[(typeface, slot, font bytes)] of every face a deck embeds that can be read back whole (from_eot), in the order
    the deck lists them; [] for a deck that cannot be opened or embeds none."""
    import zipfile
    from lxml import etree
    p = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
    r = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
    try:
        with zipfile.ZipFile(path) as z:
            pres = etree.fromstring(z.read("ppt/presentation.xml"), etree.XMLParser(resolve_entities=False,
                                                                                    no_network=True))
            rels = etree.fromstring(z.read("ppt/_rels/presentation.xml.rels"),
                                    etree.XMLParser(resolve_entities=False, no_network=True))
            targets = {rel.get("Id"): rel.get("Target") for rel in rels}
            found = []
            for entry in pres.iter(p + "embeddedFont"):
                typeface = entry.find(p + "font")
                if typeface is None or not typeface.get("typeface"):
                    continue
                for slot in SLOTS:
                    ref = entry.find(p + slot)
                    target = targets.get(ref.get(r + "id")) if ref is not None else None
                    if not target:
                        continue
                    try:
                        font = from_eot(z.read("ppt/" + target.lstrip("/").removeprefix("ppt/")))
                    except (KeyError, OSError, zipfile.BadZipFile, struct.error):
                        continue    # a part the deck lists but no longer holds whole: the other faces still come back
                    if font is not None:
                        found.append((typeface.get("typeface"), slot, font))
            return found
    except (OSError, KeyError, ValueError, zipfile.BadZipFile, etree.XMLSyntaxError, struct.error):
        return []
