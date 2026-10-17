"""Free images for a profe-nakama deck: search and download from Openverse (free banks such as Wikimedia Commons and
Flickr, no key), Unsplash (the teacher's own free key), Wikimedia Commons by file name, or a direct link with a free
licence. Every download goes to the job's image folder as <clave>.jpg (longest
side ≤ 2000 px) and is recorded in <carpeta>/indice.json (source, author, licence) for the teacher-only credits.

Only free licences are accepted: Unsplash License, CC0, public domain, CC BY and CC BY-SA. The Unsplash key is read
from the environment variable UNSPLASH_ACCESS_KEY or, if absent, from the teacher's private file
~/.profe-nakama/preferencias/unsplash.key (written by guardar_clave_unsplash.py in the teacher's own terminal); it
is never printed, written elsewhere or shown in the conversation.

Usage:
  python3 imagenes_libres.py openverse-buscar <clave> "<consulta>" <carpeta> [n]
      saves <carpeta>/candidatos/<clave>.json and a numbered contact sheet <clave>.png (free licences only)
  python3 imagenes_libres.py openverse-bajar <clave> <id> <carpeta>
  python3 imagenes_libres.py unsplash-buscar <clave> "<consulta>" <carpeta> [orientacion] [n]
      saves <carpeta>/candidatos/<clave>.json and a numbered contact sheet <clave>.png
  python3 imagenes_libres.py unsplash-bajar <clave> <id_de_foto> <carpeta>
      calls download_location (required by the Unsplash API guidelines) and downloads the photo
  python3 imagenes_libres.py commons <clave> "File:<nombre en Wikimedia Commons>" <carpeta>
  python3 imagenes_libres.py directa <clave> <url> <carpeta> --pagina <url> --autor "<autor>" --licencia CC0 --titulo "<título>"
Unsplash demo keys allow about 50 requests per hour (each search and each download_location counts).
"""
import io
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OPENVERSE = "https://api.openverse.org/v1/images/"
UNSPLASH = "https://api.unsplash.com"
COMMONS = "https://commons.wikimedia.org/w/api.php"
# Identifies the tool to the image services, as their API policies ask; the contact is the public project page.
UA = {"User-Agent": "profe-nakama (educational teaching materials; https://github.com/DonSivi/skill-profe-nakama)"}
FREE = re.compile(r"^(CC0|Public domain|PD|CC BY(-SA)? [0-9.]+|Unsplash License)", re.I)


def licencia_libre(lic):
    """True only for the free licences the plugin accepts (never NC, ND or GFDL)."""
    return bool(FREE.match(lic or "")) and not re.search(r"NC|ND|GFDL", lic)


def get(url, binary=False, headers=None):
    for i in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={**UA, **(headers or {})}), timeout=60) as r:
                data = r.read()
                return data if binary else json.loads(data)
        except Exception:
            if url.startswith("file:"):
                raise
            time.sleep(2 + 3 * i)
    raise SystemExit(f"No se pudo descargar: {url}")


def guardar(carpeta, clave, data, registro):
    """Save the image (≤ 2000 px, JPEG) and record it in indice.json."""
    if not licencia_libre(registro["licencia"]):
        raise SystemExit(f"Licencia no admitida para {clave}: {registro['licencia']}")
    carpeta = Path(carpeta); carpeta.mkdir(parents=True, exist_ok=True)
    im = Image.open(io.BytesIO(data)).convert("RGB")
    im.thumbnail((2000, 2000))
    im.save(carpeta / f"{clave}.jpg", quality=88, optimize=True)
    idx_path = carpeta / "indice.json"
    idx = json.loads(idx_path.read_text(encoding="utf8")) if idx_path.exists() else {}
    idx[clave] = dict(archivo=f"{clave}.jpg", **registro, ancho=im.width, alto=im.height)
    idx_path.write_text(json.dumps(idx, ensure_ascii=False, indent=1), encoding="utf8")
    print(f"{clave}: {im.size}, {registro['licencia']}")


def hoja_de_contacto(carpeta, clave, cands):
    """Save the candidates and a numbered contact sheet, so the images can be looked at before choosing."""
    out = Path(carpeta) / "candidatos"; out.mkdir(parents=True, exist_ok=True)
    (out / f"{clave}.json").write_text(json.dumps(cands, ensure_ascii=False, indent=1), encoding="utf8")
    cols, cw, ch = 4, 300, 215
    sheet = Image.new("RGB", (cols * cw, max(1, (len(cands) + cols - 1) // cols) * (ch + 18)), (235, 235, 235))
    d, f = ImageDraw.Draw(sheet), ImageFont.load_default()
    for i, c in enumerate(cands):
        try:
            im = Image.open(io.BytesIO(get(c["small"], True))).convert("RGB")
            im.thumbnail((cw - 6, ch - 4))
            sheet.paste(im, ((i % cols) * cw + 3, (i // cols) * (ch + 18) + 2))
        except (SystemExit, OSError):
            pass
        d.text(((i % cols) * cw + 4, (i // cols) * (ch + 18) + ch + 3), f"{i}: {c['id']} {c['w']}x{c['h']}", fill=(0, 0, 0), font=f)
    sheet.save(out / f"{clave}.png")


def _candidato(carpeta, foto_id):
    return next((c for p in (Path(carpeta) / "candidatos").glob("*.json")
                 for c in json.loads(p.read_text(encoding="utf8")) if c["id"] == foto_id), None)


# ------------------------------------------------------------------ Openverse (free banks, no key)
LICENCIAS_OPENVERSE = {"cc0": "CC0", "pdm": "Public domain", "by": "CC BY", "by-sa": "CC BY-SA"}


def openverse_buscar(clave, consulta, carpeta, n=12):
    params = {"q": consulta, "license": "cc0,pdm,by,by-sa", "page_size": n, "mature": "false"}
    data = get(OPENVERSE + "?" + urllib.parse.urlencode(params))
    cands = []
    for r in data.get("results", []):
        lic = LICENCIAS_OPENVERSE.get(r.get("license", ""))
        if not lic:
            continue
        if r.get("license_version") and lic.startswith("CC BY"):
            lic = f"{lic} {r['license_version']}"
        cands.append(dict(id=r["id"], desc=(r.get("title") or "")[:90], w=r.get("width") or 0, h=r.get("height") or 0,
                          autor=r.get("creator") or "Autor no indicado", pagina=r.get("foreign_landing_url") or r["url"],
                          licencia=lic, licencia_url=r.get("license_url", ""), origen_banco=r.get("source", ""),
                          regular=r["url"], small=r.get("thumbnail") or r["url"]))
    hoja_de_contacto(carpeta, clave, cands)
    print(f"{clave}: {len(cands)} candidatos con licencia libre")


def openverse_bajar(clave, foto_id, carpeta):
    cand = _candidato(carpeta, foto_id)
    if cand is None:
        raise SystemExit(f"Imagen {foto_id} no está en los candidatos guardados")
    guardar(carpeta, clave, get(cand["regular"], True),
            dict(origen="openverse", titulo=cand["desc"] or "Imagen libre", pagina=cand["pagina"], autor=cand["autor"],
                 licencia=cand["licencia"], licencia_url=cand["licencia_url"], banco=cand["origen_banco"]))


# ------------------------------------------------------------------ Unsplash (the teacher's free key)
CLAVE_UNSPLASH = Path("~/.profe-nakama/preferencias/unsplash.key")


def unsplash_key():
    """The teacher's Unsplash Access Key: the environment variable, else their private key file; None if neither."""
    key = os.environ.get("UNSPLASH_ACCESS_KEY")
    path = CLAVE_UNSPLASH.expanduser()
    if not key and path.exists():
        key = path.read_text(encoding="utf8").strip()
    return key or None


def _unsplash(path, params=None, full=False):
    key = unsplash_key()
    if not key:
        raise SystemExit("No hay clave de Unsplash: el docente la guarda con guardar_clave_unsplash.py en su propia terminal.")
    url = path if full else UNSPLASH + path + ("?" + urllib.parse.urlencode(params) if params else "")
    req = urllib.request.Request(url, headers={**UA, "Authorization": f"Client-ID {key}", "Accept-Version": "v1"})
    with urllib.request.urlopen(req, timeout=40) as r:
        return json.loads(r.read()), r.headers.get("X-Ratelimit-Remaining")


def unsplash_buscar(clave, consulta, carpeta, orient="landscape", n=12):
    params = {"query": consulta, "per_page": n, "content_filter": "high"}
    if orient != "any":
        params["orientation"] = orient
    data, rem = _unsplash("/search/photos", params)
    cands = [dict(id=p["id"], desc=(p.get("description") or p.get("alt_description") or "")[:90], w=p["width"], h=p["height"],
                  autor=p["user"]["name"], autor_url=p["user"]["links"]["html"], foto_url=p["links"]["html"],
                  download_location=p["links"]["download_location"], regular=p["urls"]["regular"], small=p["urls"]["small"])
             for p in data["results"]]
    hoja_de_contacto(carpeta, clave, cands)
    print(f"{clave}: {len(cands)} candidatos; peticiones restantes: {rem}")


def unsplash_bajar(clave, foto_id, carpeta):
    cand = _candidato(carpeta, foto_id)
    if cand is None:
        raise SystemExit(f"Foto {foto_id} no está en los candidatos guardados")
    _unsplash(cand["download_location"], full=True)      # download registration the Unsplash guidelines require
    guardar(carpeta, clave, get(cand["regular"], True),
            dict(origen="unsplash", titulo=cand["desc"] or "Foto de Unsplash", pagina=cand["foto_url"], autor=cand["autor"],
                 autor_url=cand["autor_url"], licencia="Unsplash License", licencia_url="https://unsplash.com/license"))


# ------------------------------------------------------------------ Wikimedia Commons (no key)
def commons(clave, titulo, carpeta):
    q = {"action": "query", "format": "json", "titles": titulo, "prop": "imageinfo", "iiprop": "url|extmetadata|size", "iiurlwidth": 2000}
    page = next(iter(get(COMMONS + "?" + urllib.parse.urlencode(q))["query"]["pages"].values()))
    if "imageinfo" not in page:
        raise SystemExit(f"No existe en Wikimedia Commons: {titulo}")
    ii = page["imageinfo"][0]; md = ii["extmetadata"]
    clean = lambda s: re.sub(r"\s+", " ", re.sub("<[^>]+>", "", s)).strip()
    guardar(carpeta, clave, get(ii.get("thumburl") or ii["url"], True),
            dict(titulo=titulo, pagina=ii["descriptionurl"], autor=clean(md.get("Artist", {}).get("value", "")) or "Autor no indicado",
                 licencia=md.get("LicenseShortName", {}).get("value", ""), licencia_url=md.get("LicenseUrl", {}).get("value", "")))


# ------------------------------------------------------------------ a direct link with a free licence
def directa(clave, url, carpeta, pagina, autor, licencia, titulo, licencia_url=""):
    guardar(carpeta, clave, get(url, True), dict(titulo=titulo, pagina=pagina, autor=autor, licencia=licencia, licencia_url=licencia_url))


def _opt(args, name, default=""):
    return args[args.index(name) + 1] if name in args else default


def main(argv):
    if not argv:
        print(__doc__.split("\n\n")[2]); return 2
    cmd, args = argv[0], argv[1:]
    if cmd == "openverse-buscar":
        openverse_buscar(args[0], args[1], args[2], int(args[3]) if len(args) > 3 else 12)
    elif cmd == "openverse-bajar":
        openverse_bajar(args[0], args[1], args[2])
    elif cmd == "unsplash-buscar":
        unsplash_buscar(args[0], args[1], args[2], args[3] if len(args) > 3 else "landscape", int(args[4]) if len(args) > 4 else 12)
    elif cmd == "unsplash-bajar":
        unsplash_bajar(args[0], args[1], args[2])
    elif cmd == "commons":
        commons(args[0], args[1], args[2])
    elif cmd == "directa":
        directa(args[0], args[1], args[2], _opt(args, "--pagina", args[1]), _opt(args, "--autor", "Autor no indicado"),
                _opt(args, "--licencia"), _opt(args, "--titulo", args[0]), _opt(args, "--licencia-url"))
    else:
        print(__doc__.split("\n\n")[2]); return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
