"""The system fonts a deck can use on this computer, in one call (creator, 2026-12-02; odd task presentacion-consumo,
T5c). The program decides which system fonts exist for nami (creator: «la lista de fuentes de sistema las damos
nosotros, no la IA … las de sistema son las que son y con esas debe jugar … el programa debería mandar»): only fonts
PowerPoint can embed and show on any computer (font_files.refusal: TrueType outlines, a licence that allows editable
embedding, the Windows character map and names) and that write Spanish (ñ, tildes, ü, ¿, ¡). nami chooses among them
and the free downloadable fonts by design criteria, wherever the best one comes from (creator, 2026-12-02). Each
family comes with what a designer chooses by: its kind, its weights and italics, its width and its x-height. Reads
only; with --copy it copies one listed family's files into the topic's fonts folder.

Usage: pn font_census.py [--folders <folder> …] [--copy "<family>" <topic's fonts folder>]
  --folders  read these folders instead of the system's font folders (macOS and Windows: font_census.system_folders)
  --copy     copy the files of a listed family into the fonts folder and print the specs for build(families=…)
"""
import os
import shutil
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import font_files  # noqa: E402

SPANISH = "ñÑáéíóúÁÉÍÓÚüÜ¿¡"
FONT_SUFFIXES = (".ttf", ".otf", ".ttc")
# Office's default and generic faces: never plan A for a deck, only the closest replacement when a download fails
# (creator, 2026-12-02: «esas que mencionas están prohibidas como plan A … esas aparecerán como plan B cuando tenga
# problemas de descarga, pero deberá responder a un análisis, de la letra que habia elegido vs la que más se parece»)
GENERIC = ("Calibri", "Aptos", "Arial", "Times New Roman", "Rockwell", "Franklin Gothic", "Century Gothic",
           # the two most common of each further row the creator was shown (2026-12-03)
           "Verdana", "Georgia", "Cambria", "Garamond", "Courier New", "Palatino")
# never listed, not even as plan B (creator, 2026-12-03: «Comic Sans del todo queda prohibida, esa nunca se usará»)
BANNED = ("Comic Sans",)


def generic(family):
    """Whether a family is one of Office's default or generic faces (GENERIC), its variants included («Arial
    Narrow», «Calibri Light»)."""
    return any(family == g or family.startswith(g + " ") for g in GENERIC)


def system_folders(platform=None, home=None, env=None):
    """The folders where the system and the user keep fonts: macOS and Windows (creator, 2026-11-30: «ojo con todo lo
    que hacés que no esté hardcodeado para macos nomás»)."""
    platform, home, env = platform or sys.platform, Path(home or Path.home()), os.environ if env is None else env
    if platform.startswith("win"):
        folders = [Path(env.get("WINDIR", "C:/Windows")) / "Fonts"]
        if env.get("LOCALAPPDATA"):
            folders.append(Path(env["LOCALAPPDATA"]) / "Microsoft" / "Windows" / "Fonts")
        return folders
    if platform == "darwin":
        return [Path("/System/Library/Fonts"), Path("/System/Library/Fonts/Supplemental"), Path("/Library/Fonts"),
                home / "Library" / "Fonts"]
    return [Path("/usr/share/fonts"), Path("/usr/local/share/fonts"), home / ".local" / "share" / "fonts",
            home / ".fonts"]


def _table(font, tag):
    found = font_files.directory(font)
    if tag not in found:
        return None
    _, off, ln = found[tag]
    return font[off:off + ln]


def characters(font):
    """The characters a standalone font's Windows Unicode character map holds (formats 4 and 12)."""
    cmap = _table(font, b"cmap")
    if cmap is None:
        return set()
    found = set()
    count = struct.unpack(">H", cmap[2:4])[0]
    for i in range(count):
        plat, enc, off = struct.unpack(">HHI", cmap[4 + 8 * i:12 + 8 * i])
        if plat != 3 or enc not in (1, 10):
            continue
        fmt = struct.unpack(">H", cmap[off:off + 2])[0]
        if fmt == 4:
            segs = struct.unpack(">H", cmap[off + 6:off + 8])[0] // 2
            ends = struct.unpack(f">{segs}H", cmap[off + 14:off + 14 + 2 * segs])
            starts = struct.unpack(f">{segs}H", cmap[off + 16 + 2 * segs:off + 16 + 4 * segs])
            for s, e in zip(starts, ends):
                if s != 0xFFFF:
                    found.update(range(s, e + 1))
        elif fmt == 12:
            groups = struct.unpack(">I", cmap[off + 12:off + 16])[0]
            for g in range(groups):
                s, e, _ = struct.unpack(">III", cmap[off + 16 + 12 * g:off + 28 + 12 * g])
                if e - s < 0x110000:
                    found.update(range(s, e + 1))
    return found


def kind(font):
    """The family's kind, from its PANOSE and IBM class: «con serifa», «serifa cuadrada», «sin serifa», «redondeada»,
    «monoespaciada», «manuscrita», «decorativa», or «sin clasificar»."""
    os2, post = _table(font, b"OS/2"), _table(font, b"post")
    if post is not None and len(post) >= 16 and struct.unpack(">I", post[12:16])[0]:
        return "monoespaciada"
    panose = os2[32:42] if os2 is not None and len(os2) >= 42 else bytes(10)
    family, serif, proportion = panose[0], panose[1], panose[3]
    if family == 2:
        if proportion == 9:
            return "monoespaciada"
        if serif in (11, 12, 13, 14):
            return "sin serifa"
        if serif == 15:
            return "redondeada"
        if serif == 6:          # «square»: slab serifs; square cove serifs (4, 5: Georgia) are ordinary serifs
            return "serifa cuadrada"
        if 2 <= serif <= 10:
            return "con serifa"
    if family == 3:
        return "manuscrita"
    if family == 4:
        return "decorativa"
    cls = os2[30] if os2 is not None and len(os2) > 30 else 0
    return {1: "con serifa", 2: "con serifa", 3: "con serifa", 4: "con serifa", 5: "serifa cuadrada", 7: "con serifa",
            8: "sin serifa", 9: "decorativa", 10: "manuscrita"}.get(cls, "sin clasificar")


def _face(font):
    """(weight, italic, width, x-height share) of a standalone font."""
    os2, head = _table(font, b"OS/2"), _table(font, b"head")
    weight = struct.unpack(">H", os2[4:6])[0] if os2 is not None and len(os2) >= 6 else 400
    width = struct.unpack(">H", os2[6:8])[0] if os2 is not None and len(os2) >= 8 else 5
    italic = bool(os2 is not None and len(os2) >= 64 and struct.unpack(">H", os2[62:64])[0] & 1)
    upem = struct.unpack(">H", head[18:20])[0] if head is not None and len(head) >= 20 else 1000
    x = struct.unpack(">h", os2[86:88])[0] if os2 is not None and len(os2) >= 88 and struct.unpack(">H", os2[:2])[0] >= 2 \
        else 0
    return weight, italic, width, (x / upem if upem else 0)


# Script blocks a font made for another writing system covers widely (Latin fonts such as Times New Roman or Tahoma also
# carry Greek, Cyrillic, Arabic, Hebrew or Thai, and Galvji Cherokee, so those blocks never decide): Indic, Sinhala,
# Tibetan, Myanmar, Ethiopic, Canadian syllabics, Khmer, Mongolian, Kana, CJK and Hangul
OTHER_SCRIPTS = [(0x0900, 0x0DFF), (0x0F00, 0x109F), (0x1200, 0x139F), (0x1400, 0x167F), (0x1780, 0x18AF),
                 (0x3040, 0x30FF), (0x4E00, 0x9FFF), (0xAC00, 0xD7AF)]
SLOT_WEIGHT = {"regular": 400, "italic": 400, "bold": 700, "bolditalic": 700}


def other_script(chars):
    """True when a font was made for another writing system: it covers one of OTHER_SCRIPTS widely (64 or more
    characters), as fonts with a few borrowed signs never do."""
    return any(sum(1 for c in chars if lo <= c <= hi) >= 64 for lo, hi in OTHER_SCRIPTS)


def _slot(font):
    """The face's place in its typeface as PowerPoint asks for it, from the font's own marks (OS/2 fsSelection: bold,
    italic), never from the word of its style name («Book», «Oblique»)."""
    os2 = _table(font, b"OS/2")
    sel = struct.unpack(">H", os2[62:64])[0] if os2 is not None and len(os2) >= 64 else 0
    return ("bold" if sel & 0x20 else "") + ("italic" if sel & 0x1 else "") or "regular"


def census(folders=None):
    """[{family, kind, faces: [(weight, italic)], specs: {(weight, italic): spec}, files, typefaces: {typeface: {slot:
    spec}}, narrow, xheight}] of the usable fonts in `folders` (the system's by default), one entry per family, in
    name order. Left out: what PowerPoint cannot embed and show anywhere (font_files.refusal), what does not write
    Spanish, fonts made for another writing system, variable fonts (how PowerPoint embeds them is not settled) and the
    system's own interface fonts. A font file that cannot be read is left out, never a stop."""
    import preview
    candidates, seen = [], set()
    for folder in folders or system_folders():
        folder = Path(folder)
        if not folder.is_dir():
            continue
        for path in sorted(folder.rglob("*")):
            if path.suffix.lower() not in FONT_SUFFIXES or path.resolve() in seen:
                continue
            seen.add(path.resolve())        # a folder inside another one (Supplemental) is read once
            try:
                data = path.read_bytes()
                total = len(font_files.offsets(data))
            except (OSError, struct.error, ValueError):
                continue
            for index in range(total):
                try:
                    font = font_files.face_from(data, index, path.name)
                    if font_files.refusal(font) or b"fvar" in font_files.directory(font):
                        continue
                    chars = characters(font)
                    if not set(map(ord, SPANISH)) <= chars or other_script(chars):
                        continue
                    family, _ = preview.font_names(path, index, data)
                    legacy = font_files.names(font)
                    typeface = legacy.get(1, family)
                    if family.startswith((".", "System Font")) or typeface.startswith((".", "System Font")):
                        continue        # the system's own interface fonts: no document names them
                    if family.startswith(BANNED) or typeface.startswith(BANNED):
                        continue        # banned outright (BANNED)
                    weight, italic, width, xheight = _face(font)
                    candidates.append(dict(family=family, typeface=typeface, slot=_slot(font), weight=weight,
                                           italic=italic, width=width, xheight=xheight, kind=kind(font), path=path,
                                           spec=f"{path}{font_files.SEP}{index}" if font_files.is_collection(data)
                                           else str(path)))
                except (OSError, struct.error, ValueError, KeyError, IndexError):
                    continue
    # One face per typeface and slot, the one nearest the slot's weight: «Baskerville» «SemiBold» never takes the
    # regular's place; the first found wins among equals (another folder, another copy)
    chosen = {}
    for c in candidates:
        key = (c["typeface"], c["slot"])
        if key not in chosen or abs(c["weight"] - SLOT_WEIGHT[c["slot"]]) < abs(chosen[key]["weight"] - SLOT_WEIGHT[c["slot"]]):
            chosen[key] = c
    families = {}
    for c in candidates:
        if chosen[(c["typeface"], c["slot"])] is not c:
            continue
        e = families.setdefault(c["family"], dict(family=c["family"], kind="sin clasificar", specs={}, files={},
                                                  typefaces={}, widths=set(), xheights=[]))
        if c["path"].name in e["files"] and e["files"][c["path"].name] != c["path"]:
            continue        # another file of the same name: copied into the fonts folder they would clash
        if e["kind"] == "sin clasificar":
            e["kind"] = c["kind"]   # the first face that declares its kind
        e["specs"][(c["weight"], c["italic"])] = c["spec"]
        e["files"][c["path"].name] = c["path"]
        e["typefaces"].setdefault(c["typeface"], {})[c["slot"]] = c["spec"]
        e["widths"].add(c["width"])
        if c["xheight"] and not c["italic"]:
            e["xheights"].append(c["xheight"])
    out = []
    for family in sorted(families, key=str.lower):
        e = families[family]
        out.append(dict(family=family, kind=e["kind"], faces=sorted(e["specs"]), specs=e["specs"],
                        generic=generic(family), files=sorted(e["files"].values()), typefaces=e["typefaces"], narrow=min(e["widths"]) < 5,
                        xheight=round(sum(e["xheights"]) / len(e["xheights"]), 2) if e["xheights"] else None))
    return out


def report(folders=None):
    """The census as text for nami: one line per family, «family | kind | each typeface a deck writes with its weights
    (i = italic) | traits | files»."""
    found = census(folders)
    lines = [f"Fuentes del sistema que una presentación puede usar en esta computadora: {len(found)} familias "
             "(se incrustan, se ven en Windows y escriben en español)"]
    for e in found:
        face_of = {spec: face for face, spec in e["specs"].items()}
        typefaces = ", ".join(
            f"{t} ({', '.join(f'{w}{chr(105) if i else chr(32)}'.strip() for w, i in sorted(face_of[s] for s in slots.values()))})"
            for t, slots in sorted(e["typefaces"].items(), key=lambda kv: min(face_of[s] for s in kv[1].values())))
        traits = [t for t in ("genérica: solo plan B" if e["generic"] else "", "angosta" if e["narrow"] else "",
                              f"x {e['xheight']}" if e["xheight"] else "") if t]
        files = ", ".join(p.name for p in e["files"])
        lines.append(f"{e['family']} | {e['kind']} | {typefaces} | {', '.join(traits) or '-'} | {files}")
    return lines


class Clash(Exception):
    """The fonts folder already holds another file with the name of one the family needs: never replaced."""


def copy(family, folders, fonts):
    """Copy a listed family's files into the topic's fonts folder; returns {typeface: {slot: spec}} with the specs
    relative to that folder, for build(families=[(typeface, regular, bold[, italic, bold italic])…]). None when the
    family is not listed. Raises Clash when the folder already holds another file of the same name (it is never
    replaced)."""
    entry = next((e for e in census(folders) if e["family"] == family), None)
    if entry is None:
        return None
    fonts = Path(fonts)
    clash = [p.name for p in entry["files"] if (fonts / p.name).exists() and (fonts / p.name).read_bytes() != p.read_bytes()]
    if clash:
        # invariant: main catches it, says which file clashes and exits 2 before copying anything; it refuses no document
        raise Clash(clash)
    for path in entry["files"]:
        if not (fonts / path.name).exists():
            shutil.copyfile(path, fonts / path.name)   # the bytes only: system files carry flags of their own
    return {typeface: {slot: _in_fonts(spec) for slot, spec in slots.items()}
            for typeface, slots in entry["typefaces"].items()}


def _in_fonts(spec):
    """The spec once the file sits in the fonts folder: its name, and «#index» for a face of a collection."""
    path, index = font_files.split(spec)
    return f"{path.name}{font_files.SEP}{index}" if font_files.SEP in str(spec)[len(str(path)):] else path.name


def main(argv):
    folders = None
    if "--folders" in argv:
        i = argv.index("--folders")
        rest = argv[i + 1:]
        stop = next((k for k, a in enumerate(rest) if a.startswith("--")), len(rest))
        folders = [Path(a) for a in rest[:stop]]
    if "--copy" in argv:
        i = argv.index("--copy")
        if len(argv) < i + 3:
            print('--copy lleva la familia y la carpeta de fuentes del tema: --copy "Baskerville" <tema>/fonts')
            return 2
        family, fonts = argv[i + 1], Path(argv[i + 2]).expanduser()
        if not fonts.is_dir():
            print(f"No existe la carpeta de fuentes: {fonts}")
            return 2
        try:
            specs = copy(family, folders, fonts)
        except Clash as clash:
            print(f"La carpeta de fuentes ya tiene otro archivo con el mismo nombre: {', '.join(clash.args[0])}. "
                  "No se reemplaza: sacalo de esa carpeta o elegí otra familia.")
            return 2
        if specs is None:
            print(f"«{family}» no está en la lista de fuentes del sistema que una presentación puede usar en esta "
                  "computadora: elegí una de la lista (font_census.py) o una fuente descargada.")
            return 2
        print(f"Copiada en {fonts}: {family}. Para build(families=…), una entrada por tipografía:")
        for typeface, slots in sorted(specs.items()):
            parts = [slots.get(s) for s in ("regular", "bold", "italic", "bolditalic")]
            if not parts[2] and not parts[3]:
                parts = parts[:2]
            print(f'   ("{typeface}", ' + ", ".join(f'"{p}"' if p else "None" for p in parts) + ")")
        return 0
    print("\n".join(report(folders)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
