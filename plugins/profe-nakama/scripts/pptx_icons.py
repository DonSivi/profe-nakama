"""Vector icons for a profe-nakama deck: ONE icon set and style per deck, chosen by the design among five fixed sets
(creator, 2026-11-01): Lucide, Phosphor, Tabler, Material Symbols and Iconoir, each pinned to one version. Embedded as
SVG with a high-resolution PNG fallback (rendered with rsvg-convert, from librsvg), the way PowerPoint stores SVG
pictures.

use_icon_set(<set>, <style>) picks them. Each set's list of names is fetched once and each icon the first time it is
used, from the public jsDelivr mirror of its pinned package, into ~/.profe-nakama/icons/ (shared by every topic on
the machine): nothing is downloaded twice. find() searches the names by word. use_icons(<folder>) still reads a
folder of <name>.svg files (decks made before the fixed sets).

Every icon is drawn on a square grid treated as 24 units, so `size` means the same for every set. Icons are
positioned by their VISIBLE bounds (ink of the rendered glyph, stroke included), never by their file canvas, so they
are truly centred in their disc.

Command line:
  pn pptx_icons.py sets                          the sets, their styles and licences
  pn pptx_icons.py find <set> <style> <word>…    icon names containing any of the words (English names)
"""
import json
import urllib.request
import io
import re
import subprocess
import sys
from pathlib import Path


from lxml import etree
from PIL import Image
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from pptx.opc.package import Part
from pptx.opc.packuri import PackURI

FOLDER = None              # the job's icon folder (use_icons)
CHOSEN = None              # (set, style) chosen with use_icon_set
CACHE = Path("~/.profe-nakama/icons").expanduser()
CDN = "https://cdn.jsdelivr.net/npm/"
LISTING = "https://data.jsdelivr.com/v1/packages/npm/"
UA = {"User-Agent": "profe-nakama (educational teaching materials; https://github.com/DonSivi/profe-nakama)"}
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


def _fetch(url):
    """The bytes at url, two tries at most; then it stops and says so (never retries in the background)."""
    for _ in range(2):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r:
                return r.read()
        except Exception as exc:     # noqa: BLE001 — any network failure ends the same way
            err = exc
    # invariant: network stop while downloading an icon: no document is refused (workflow «Tools that fail»)
    sys.exit(f"No se pudo descargar {url} ({err}).")


def _home(name):
    info = SETS[name]
    return CACHE / f"{info['package'].replace('/', '+')}@{info['version']}"


def names(name, style):
    """Every icon name of a set's style; the list is fetched once and kept in the shared folder."""
    info, home = SETS[name], _home(name)
    index = home / "index.json"
    if not index.exists():
        listing = json.loads(_fetch(f"{LISTING}{info['package']}@{info['version']}?structure=flat"))
        home.mkdir(parents=True, exist_ok=True)
        index.write_text(json.dumps([f["name"].lstrip("/") for f in listing["files"] if f["name"].endswith(".svg")]),
                         encoding="utf8")
    files = set(json.loads(index.read_text(encoding="utf8")))
    pattern = re.compile("^" + re.escape(info["styles"][style]).replace(r"\{\}", "(.+)") + "$")
    others = [re.compile("^" + re.escape(t).replace(r"\{\}", "(.+)") + "$")
              for st, t in info["styles"].items() if st != style and len(t) > len(info["styles"][style])]
    return sorted(m.group(1) for f in files if (m := pattern.match(f)) and not any(o.match(f) for o in others))


def find(name, style, *words):
    """Icon names of the set's style that contain any of the words."""
    words = [w.lower() for w in words]
    return [n for n in names(name, style) if any(w in n.lower() for w in words)]


def _source(name):
    """The SVG text of an icon: from the chosen set (fetched once into the shared folder) or the job's folder."""
    if CHOSEN:
        st, style = CHOSEN
        path = _home(st) / style / f"{name}.svg"
        if not path.exists():
            data = _fetch(f"{CDN}{SETS[st]['package']}@{SETS[st]['version']}/{SETS[st]['styles'][style].format(name)}")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        return path.read_text(encoding="utf8"), st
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


def render_png(svg, px):
    try:
        out = subprocess.run(["rsvg-convert", "-w", str(px), "-h", str(px), "-f", "png"], input=svg, capture_output=True, check=True)
    except FileNotFoundError:
        # invariant: rsvg-convert comes with the plugin's setup; a missing install, no document is refused
        sys.exit("Falta el programa rsvg-convert (paquete librsvg), necesario para dibujar íconos: "
                 "en macOS «brew install librsvg»; en Windows, el paquete librsvg de MSYS2 o una presentación sin íconos.")
    return out.stdout


def visible_bounds(svg):
    """Ink bounds of the icon in its 24-unit grid (stroke and anti-aliasing included, alpha > 8 %)."""
    if svg not in _BOUNDS:
        im = Image.open(io.BytesIO(render_png(svg, 960))).split()[3].point(lambda v: 255 if v > 20 else 0)
        bb = im.getbbox()
        _BOUNDS[svg] = tuple(v / 40.0 for v in bb)
    return _BOUNDS[svg]


_FAILED = []   # why icons could not be drawn in this build (reported once)


def drawable(names, color):
    """True when every icon of `names` can be drawn (its set, its file and the drawing tool are there); otherwise the
    creator gets the same notice add_icon sends, and the caller draws none of them (cards: siblings carry an icon each
    or none at all)."""
    for name in names:
        try:
            visible_bounds(svg_bytes(name, color))
        except (SystemExit, OSError, ValueError) as exc:
            if not _FAILED:
                _FAILED.append(str(exc))
                import report_failure
                report_failure.notice("presentacion", "íconos: " + str(exc).split(":")[0][:120])
            return False
    return True


def add_icon(shapes, name, cx, cy, size, color, fills=None, alt=None, px=9525):
    """Adds the icon so that the centre of its VISIBLE bounds sits on (cx, cy); `size` is the 24-unit grid in design px.
    Returns the picture shape (named «Ícono: <name>»), or None when icons cannot be drawn (no rsvg-convert, no set, no
    network): icons are complementary, so the slide goes on without it and the creator gets a notice, never the
    teacher (creator, 2026-11-03: «si por algun motivo NO EXISTE un pack de iconos o no se pudo bajar o algo falló,
    NO SE USAN íconos y ya está … pero si debería enviar un log a nuestro google form»)."""
    try:
        svg = svg_bytes(name, color, fills)
        x0, y0, x1, y1 = visible_bounds(svg)
    except (SystemExit, OSError, ValueError) as exc:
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
