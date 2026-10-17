"""Vector icons for a profe-nakama deck: ONE icon set per deck (e.g. Lucide, ISC license), read from the job's icon
folder set with usar_iconos(dir), embedded as SVG with a high-resolution PNG fallback (rendered with rsvg-convert,
from librsvg), the way PowerPoint stores SVG pictures. Icon files are 24-unit-grid stroke SVGs named <name>.svg.

Every icon keeps Lucide's 24-unit grid and 2-unit stroke, so icons drawn at the same size have the same stroke weight
and the same optical size. Icons are positioned by their VISIBLE bounds (ink of the rendered glyph, stroke included),
never by their file canvas, so they are truly centred in their disc.
"""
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

CARPETA = None              # the job's icon folder (usar_iconos)
SVG_EXT_URI = "{96DAC541-7B7A-43D3-8B79-37D633B846F1}"
ASVG = "http://schemas.microsoft.com/office/drawing/2016/SVG/main"
A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
FALLBACK_SCALE = 8          # PNG fallback = 8x the displayed size (design px)
_BOUNDS = {}


def usar_iconos(carpeta):
    """Set the job's icon folder (one icon set for the whole deck)."""
    global CARPETA
    CARPETA = Path(carpeta).expanduser()
    if not CARPETA.is_dir():
        sys.exit(f"No existe la carpeta de íconos {CARPETA}")


def svg_bytes(name, color, fills=None):
    """Lucide SVG with a fixed stroke colour; `fills` = {element index: hex} fills closed or open paths (hats)."""
    if CARPETA is None:
        sys.exit("Falta la carpeta de íconos del trabajo: llame a usar_iconos(<carpeta>) antes de dibujar íconos.")
    src = (CARPETA / f"{name}.svg").read_text(encoding="utf8")
    src = re.sub(r"<!--.*?-->", "", src, flags=re.S).strip()
    src = src.replace('stroke="currentColor"', f'stroke="#{color}"')
    src = re.sub(r'\s+class="[^"]*"', "", src)
    if fills:
        root = etree.fromstring(src.encode("utf8"))
        shapes = [el for el in root if isinstance(el.tag, str)]
        for i, hx in fills.items():
            shapes[i].set("fill", f"#{hx}")
        src = etree.tostring(root).decode("utf8")
    return src.encode("utf8")


def render_png(svg, px):
    try:
        out = subprocess.run(["rsvg-convert", "-w", str(px), "-h", str(px), "-f", "png"], input=svg, capture_output=True, check=True)
    except FileNotFoundError:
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


def add_icon(shapes, name, cx, cy, size, color, fills=None, alt=None, px=9525):
    """Adds the icon so that the centre of its VISIBLE bounds sits on (cx, cy); `size` is the 24-unit grid in design px.
    Returns the picture shape (named «Ícono: <name>»)."""
    svg = svg_bytes(name, color, fills)
    x0, y0, x1, y1 = visible_bounds(svg)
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
