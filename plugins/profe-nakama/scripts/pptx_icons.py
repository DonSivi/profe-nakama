"""Vector icons for a profe-nakama deck: ONE icon set and style per deck, chosen by the design among five fixed sets
(creator, 2026-11-01): Lucide, Phosphor, Tabler, Material Symbols and Iconoir, each pinned to one version. Embedded as
SVG with a high-resolution PNG fallback (drawn by svg_raster.py, the plugin's own drawing: no outside program), the way
PowerPoint stores SVG pictures.

The five sets ship inside the plugin (icon-sets/<set>.pack: one solid lzma stream of the SVG files with a name index,
beside its licence, pinned version and npm integrity hash; tools/icon_packs.py builds and checks them). Nothing is
downloaded and the shared ~/.profe-nakama/icons folder is no longer read (group 9 part 3).

use_icon_set(<set>, <style>) picks them. Each icon is looked up in the job's own icons/ folder first (any version of
the set and style the job already holds: a job keeps the exact icons it was built with), then in the pack; the one the
build uses is copied into <hidden>/icons/<package>@<version>/<style>/<name>.svg, which travels in Nakama.txt. find()
searches the names by word, and offers only icons the build can open (the pack's and this job's). use_icons(<folder>)
still reads a folder of <name>.svg files (decks made before the fixed sets).

Every icon is drawn on a square grid treated as 24 units, so `size` means the same for every set. Icons are
positioned by their VISIBLE bounds (ink of the rendered glyph, stroke included), never by their file canvas, so they
are truly centred in their disc.

Command line:
  pn pptx_icons.py sets                          the sets, their styles and licences
  pn pptx_icons.py find <set> <style> <word>…    icon names containing any of the words (English names)
"""
import io
import json
import lzma
import os
import re
import struct
import sys
from pathlib import Path


from lxml import etree
from PIL import Image
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from pptx.opc.package import Part
from pptx.opc.packuri import PackURI

import svg_raster

FOLDER = None              # the job's icon folder (use_icons)
CHOSEN = None              # (set, style) chosen with use_icon_set
PACKS = Path(__file__).resolve().parent.parent / "icon-sets"     # <set>.pack, its licence and sources.json
MAGIC = b"PNICONS1\n"      # pack: MAGIC, u32 length of the compressed index, lzma(index JSON [[path, size], …]), lzma(files)
# The five sets (creator, 2026-11-01): package, pinned version, licence and the file of each style.
SETS = {
    "lucide": dict(package="lucide-static", version="1.66.0", license="ISC", styles={"linea": "icons/{}.svg"}),
    "phosphor": dict(package="@phosphor-icons/core", version="2.1.1", license="MIT", styles={
        "fino": "assets/thin/{}-thin.svg", "liviano": "assets/light/{}-light.svg", "normal": "assets/regular/{}.svg",
        "grueso": "assets/bold/{}-bold.svg", "relleno": "assets/fill/{}-fill.svg", "bitono": "assets/duotone/{}-duotone.svg"}),
    "tabler": dict(package="@tabler/icons", version="3.50.0", license="MIT", styles={
        "linea": "icons/outline/{}.svg", "relleno": "icons/filled/{}.svg"}),
    "material": dict(package="@material-symbols/svg-400", version="0.48.2", license="Apache-2.0", styles={
        "contorno": "outlined/{}.svg", "contorno-relleno": "outlined/{}-fill.svg", "redondeado": "rounded/{}.svg",
        "redondeado-relleno": "rounded/{}-fill.svg", "recto": "sharp/{}.svg", "recto-relleno": "sharp/{}-fill.svg"}),
    "iconoir": dict(package="iconoir", version="7.12.1", license="MIT", styles={
        "linea": "icons/regular/{}.svg", "relleno": "icons/solid/{}.svg"}),
}
SVG_EXT_URI = "{96DAC541-7B7A-43D3-8B79-37D633B846F1}"
ASVG = "http://schemas.microsoft.com/office/drawing/2016/SVG/main"
A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
FALLBACK_SCALE = 8          # PNG fallback = 8x the displayed size (design px)
_BOUNDS = {}


def use_icons(folder):
    """Set the job's icon folder (decks made before the fixed sets; the folder's name is the set's)."""
    global FOLDER, CHOSEN
    FOLDER, CHOSEN = Path(folder).expanduser(), None
    if not FOLDER.is_dir():
        # invariant: the icon folder comes with the plugin's setup; a missing install, no document is refused
        sys.exit(f"No existe la carpeta de íconos {FOLDER}")


def use_icon_set(name, style):
    """Choose the deck's icon set and style (one for the whole deck, chosen by the design)."""
    global CHOSEN, FOLDER
    if name not in SETS:
        # invariant: nami names one of the sets the message lists; a wrong call, no document is refused
        sys.exit(f"Juego de íconos desconocido: {name}. Los juegos: {', '.join(SETS)}.")
    if style not in SETS[name]["styles"]:
        # invariant: nami names one of the set's styles the message lists; a wrong call, no document is refused
        sys.exit(f"Estilo desconocido para {name}: {style}. Sus estilos: {', '.join(SETS[name]['styles'])}.")
    CHOSEN, FOLDER = (name, style), None


def unpack(data):
    """(index, body) of a pack's bytes: index = {path in the package: (start, size)} into the body (every file one
    after the other, sorted by path). Raises ValueError for anything that is not a pack."""
    if data[:len(MAGIC)] != MAGIC:
        # invariant: a damaged plugin file; add_icon and drawable catch it, the cards go without icons and the creator is told
        raise ValueError("not an icon pack")
    index, packed = _parts(data)
    return index, lzma.decompress(packed)


def _parts(data):
    start = len(MAGIC) + 4
    (length,) = struct.unpack(">I", data[len(MAGIC):start])
    index, pos = {}, 0
    for path, size in json.loads(lzma.decompress(data[start:start + length]).decode("utf-8")):
        index[path] = (pos, size)
        pos += size
    return index, data[start + length:]


_PACKS = {}      # set -> [index, packed body, body or None]: each pack is read once per process
_NAMES = {}      # (set, style) -> names in the pack


def _pack(name):
    if name not in _PACKS:
        data = (PACKS / f"{name}.pack").read_bytes()
        if data[:len(MAGIC)] != MAGIC:
            # invariant: a damaged plugin file; add_icon and drawable catch it, the cards go without icons and the creator is told
            raise ValueError(f"el paquete de íconos {name} está dañado")
        index, packed = _parts(data)
        _PACKS[name] = [index, packed, None]
    return _PACKS[name]


def pack_names(name):
    """Every file path of a set's pack (relative to its npm package)."""
    return sorted(_pack(name)[0])


def pack_file(name, path):
    """The bytes of one file of a set's pack, or None when the pack has no such file."""
    entry = _pack(name)
    if path not in entry[0]:
        return None
    if entry[2] is None:
        entry[2] = lzma.decompress(entry[1])
    start, size = entry[0][path]
    return entry[2][start:start + size]


def _home(name):
    """The folder of a set's pinned version inside an icons/ folder (the layout the job keeps its icons in)."""
    info = SETS[name]
    return f"{info['package'].replace('/', '+')}@{info['version']}"


def _job_icons():
    """The job's own icons/ folder (<hidden>/icons), or None outside a job (tests, the find command)."""
    import job_paths
    engine = sys.modules.get("pptx_engine")
    job = getattr(engine, "JOB", None) or job_paths.hidden()
    return Path(job) / "icons" if job else None


def _job_folders(name, style):
    """The job's folders holding this set's style: the pinned version first, then the other versions it already has,
    the newest first."""
    base = _job_icons()
    if base is None or not base.is_dir():
        return []
    prefix = SETS[name]["package"].replace("/", "+") + "@"
    pinned = _home(name)
    folders = sorted((d for d in base.iterdir() if d.name.startswith(prefix) and (d / style).is_dir()),
                     key=lambda d: (d.name != pinned, [-int(n) for n in re.findall(r"\d+", d.name[len(prefix):])]))
    return [d / style for d in folders]


def _pack_names(name, style):
    if (name, style) not in _NAMES:
        info = SETS[name]
        pattern = re.compile("^" + re.escape(info["styles"][style]).replace(r"\{\}", "(.+)") + "$")
        others = [re.compile("^" + re.escape(t).replace(r"\{\}", "(.+)") + "$")
                  for st, t in info["styles"].items() if st != style and len(t) > len(info["styles"][style])]
        _NAMES[(name, style)] = sorted(m.group(1) for f in _pack(name)[0] if (m := pattern.match(f))
                                       and not any(o.match(f) for o in others))
    return _NAMES[(name, style)]


def names(name, style):
    """Every icon name of a set's style the build can open: the pack's, and the ones this job already holds. Read from
    the pack in the plugin; nothing is written anywhere."""
    found = set(_pack_names(name, style))
    for folder in _job_folders(name, style):
        found.update(p.stem for p in folder.glob("*.svg"))
    return sorted(found)


def find(name, style, *words):
    """Icon names of the set's style that contain any of the words."""
    words = [w.lower() for w in words]
    return [n for n in names(name, style) if any(w in n.lower() for w in words)]


def _missing(name, st, style):
    return ValueError(f"El ícono «{name}» no existe en {st} {style}: busque su nombre con pptx_icons.py find {st} {style} "
                      "<palabra en inglés> y use uno de los que muestra.")


def _original(st, style, name):
    """The bytes of an icon of the chosen set: the job's own copy first (the pinned version, then any other), then the
    pack, whose copy the job keeps in its icons/ folder from then on."""
    if not re.fullmatch(r"[\w.+-]+", name):
        # way-out: iconname
        raise _missing(name, st, style)
    for folder in _job_folders(st, style):
        if (folder / f"{name}.svg").is_file():
            return (folder / f"{name}.svg").read_bytes()
    data = pack_file(st, SETS[st]["styles"][style].format(name))
    if data is None:
        # way-out: iconname
        raise _missing(name, st, style)
    base = _job_icons()
    if base is not None:
        _keep(base / _home(st) / style / f"{name}.svg", data)
    return data


def _keep(target, data):
    """Writes the job's copy whole or not at all (a temporary file renamed into place): a copy cut short would be read
    before the pack in every later build. When it cannot be written, the picture is still drawn and the copy that
    travels is made the next time."""
    temp = target.with_name(target.name + ".tmp")
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        temp.write_bytes(data)
        os.replace(temp, target)
    except OSError:
        try:
            temp.unlink()
        except OSError:
            pass


def _source(name):
    """The SVG text of an icon: from the chosen set (job's icons/, then the pack) or the job's older folder."""
    if CHOSEN:
        st, style = CHOSEN
        return _original(st, style, name).decode("utf-8"), st
    if FOLDER is None:
        # invariant: nami calls use_icon_set before drawing icons; a wrong call, no document is refused
        sys.exit("Falta el juego de íconos: llame a use_icon_set(<juego>, <estilo>) antes de dibujar íconos.")
    return (FOLDER / f"{name}.svg").read_text(encoding="utf8"), FOLDER.name


def svg_bytes(name, color, fills=None):
    """The icon's SVG in one colour, whatever its set draws with (stroke or fill); `fills` = {element index: hex}
    fills closed or open paths (hats). Tagged with its set (data-set) so the deck checks see a single set."""
    src, set_name = _source(name)
    src = re.sub(r"<!--.*?-->", "", src, flags=re.S).strip()
    src = src.replace("currentColor", f"#{color}")
    src = re.sub(r'\s+class="[^"]*"', "", src)
    root = etree.fromstring(src.encode("utf8"))
    if root.get("fill") is None and root.get("stroke") is None and "stroke=" not in src and "fill=" not in src:
        root.set("fill", f"#{color}")     # a set that leaves the colour to the default black (Material Symbols)
    root.set("width", "480")              # a large natural size: never drawn from a 24-pixel picture
    root.set("height", "480")
    root.set("data-set", set_name)
    if fills:
        shapes = [el for el in root if isinstance(el.tag, str)]
        for i, hx in fills.items():
            shapes[i].set("fill", f"#{hx}")
    return etree.tostring(root)


def render_png(svg, px, supersample=svg_raster.SUPERSAMPLE, skipped=None):
    """The icon's SVG drawn as a PNG of px x px by the plugin itself (svg_raster)."""
    return svg_raster.render(svg, px, supersample, skipped)


def visible_bounds(svg):
    """Ink bounds of the icon in its 24-unit grid (stroke and anti-aliasing included, alpha > 8 %)."""
    if svg not in _BOUNDS:
        skipped = []
        im = Image.open(io.BytesIO(render_png(svg, 960, skipped=skipped))).split()[3].point(lambda v: 255 if v > 20 else 0)
        if skipped and not _PARTIAL:
            # the icon is placed by this ink, so a part left out moves it: the creator is told, once per build
            _PARTIAL.append(skipped[0])
            import report_failure
            report_failure.notice("presentacion", "íconos: una parte de un ícono no se pudo dibujar")
        bb = im.getbbox()
        if bb is None:
            # invariant: an icon that draws nothing; add_icon and drawable catch it, the slide goes on without icons
            raise ValueError("el ícono no dibuja nada")
        _BOUNDS[svg] = tuple(v / 40.0 for v in bb)
    return _BOUNDS[svg]


_FAILED = []   # why icons could not be drawn in this build (reported once)
_PARTIAL = []  # a part of an icon that could not be drawn in this build (reported once)
# what a missing or damaged icon raises: an unknown name or no set chosen, a damaged plugin pack (cut lzma stream or
# index), an icon of the job that is not XML or draws nothing; the slide goes on without icons in every case
FAILURES = (SystemExit, OSError, ValueError, lzma.LZMAError, struct.error, etree.XMLSyntaxError)


def drawable(names, color):
    """True when every icon of `names` can be drawn (its set and its file are there); otherwise the
    creator gets the same notice add_icon sends, and the caller draws none of them (cards: siblings carry an icon each
    or none at all)."""
    for name in names:
        try:
            visible_bounds(svg_bytes(name, color))
        except FAILURES as exc:
            if not _FAILED:
                _FAILED.append(str(exc))
                import report_failure
                report_failure.notice("presentacion", "íconos: " + str(exc).split(":")[0][:120])
            return False
    return True


def add_icon(shapes, name, cx, cy, size, color, fills=None, alt=None, px=9525):
    """Adds the icon so that the centre of its VISIBLE bounds sits on (cx, cy); `size` is the 24-unit grid in design px.
    Returns the picture shape (named «Ícono: <name>»), or None when icons cannot be drawn (no set, no such name): icons are complementary, so the slide goes on without it and the creator gets a notice, never the
    teacher (creator, 2026-11-03: «si por algun motivo NO EXISTE un pack de iconos o no se pudo bajar o algo falló,
    NO SE USAN íconos y ya está … pero si debería enviar un log a nuestro google form»)."""
    try:
        svg = svg_bytes(name, color, fills)
        x0, y0, x1, y1 = visible_bounds(svg)
    except FAILURES as exc:
        if not _FAILED:
            _FAILED.append(str(exc))
            import report_failure
            report_failure.notice("presentacion", "íconos: " + str(exc).split(":")[0][:120])
        return None
    k = size / 24.0
    left = cx - (x0 + x1) / 2 * k
    top = cy - (y0 + y1) / 2 * k
    png = render_png(svg, max(96, int(round(size * FALLBACK_SCALE))))
    E = lambda v: int(round(v * px))
    pic = shapes.add_picture(io.BytesIO(png), E(left), E(top), E(size), E(size))
    pic.name = f"Ícono: {name}"
    pic._element.nvPicPr.cNvPr.set("descr", alt or f"Ícono {name}")
    # SVG part + extension on the blip: PowerPoint draws the vector, other readers the PNG
    part = shapes.part
    pkg = part.package
    uri = pkg.next_partname("/ppt/media/image%d.svg")
    svg_part = Part(PackURI(uri), "image/svg+xml", pkg, svg)
    rid = part.relate_to(svg_part, RT.IMAGE)
    blip = pic._element.find(".//{%s}blip" % A_NS)
    ext_lst = etree.SubElement(blip, "{%s}extLst" % A_NS)
    ext = etree.SubElement(ext_lst, "{%s}ext" % A_NS, uri=SVG_EXT_URI)
    sb = etree.SubElement(ext, "{%s}svgBlip" % ASVG, nsmap={"asvg": ASVG})
    sb.set("{%s}embed" % R_NS, rid)
    return pic


def main(argv):
    if argv[:1] == ["sets"]:
        for n, info in SETS.items():
            print(f"{n}: {', '.join(info['styles'])} ({info['package']} {info['version']}, licencia {info['license']})")
        return 0
    if len(argv) >= 4 and argv[0] == "find":
        use_icon_set(argv[1], argv[2])
        print("\n".join(find(argv[1], argv[2], *argv[3:])) or "Sin coincidencias: probá otra palabra en inglés.")
        return 0
    print(__doc__.split("Command line:\n")[1])
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
