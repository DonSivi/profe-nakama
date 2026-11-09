"""Free images for a profe-nakama deck: search and download from Openverse (free banks such as Wikimedia Commons and
Flickr, no key), Unsplash (the teacher's own free key), Wikimedia Commons by file name, or a direct link with a free
licence. Every download goes to the job's image folder as <clave>.jpg (longest
side ≤ 2000 px) and is recorded in <carpeta>/index.json (source, author, licence) for the teacher-only credits.

Only free licences are accepted: Unsplash License, CC0, public domain, CC BY and CC BY-SA. The Unsplash key is read
from the teacher's settings file ~/.profe-nakama/preferences/configuracion.txt (line «UNSPLASH_KEY=», which the
agent opens for them with unsplash_key.py), and only from there: no other place counts, not even an environment
variable (creator, 2026-11-02); it is never printed, written elsewhere or shown in the conversation.

Usage:
  python3 free_images.py search <clave> "<consulta>" <carpeta> [--bank unsplash|openverse|commons]
      the way to search: the first available bank (Unsplash only with the teacher's key, then Openverse, then
      Wikimedia Commons), at most 2 searches per photo; a failing bank exits 3 and names the next one to offer
  python3 free_images.py openverse-search <clave> "<consulta>" <carpeta> [n]
      saves <carpeta>/candidates/<clave>.json and a numbered contact sheet <clave>.png (free licences only)
  every download takes --category hombre|mujer|grupo|sin-personas (who the photo shows), for the deck's balance
  python3 free_images.py openverse-download <clave> <id> <carpeta>
  python3 free_images.py unsplash-search <clave> "<consulta>" <carpeta> [orientacion] [n]
      saves <carpeta>/candidates/<clave>.json and a numbered contact sheet <clave>.png
  python3 free_images.py unsplash-download <clave> <id_de_foto> <carpeta>
      calls download_location (required by the Unsplash API guidelines) and downloads the photo
  python3 free_images.py commons-search <clave> "<consulta>" <carpeta> [n]
      saves <carpeta>/candidates/<clave>.json and a numbered contact sheet <clave>.png (free licences only)
  python3 free_images.py commons <clave> "File:<nombre en Wikimedia Commons>" <carpeta>
  python3 free_images.py direct <clave> <url> <carpeta> --page <url> --author "<autor>" --license CC0 --title "<título>"
      never for Unsplash photos: those only through the teacher's key (unsplash-search, unsplash-download)
Unsplash demo keys allow about 50 requests per hour (each search and each download_location counts).
"""
import io
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))

OPENVERSE = "https://api.openverse.org/v1/images/"
UNSPLASH = "https://api.unsplash.com"
COMMONS = "https://commons.wikimedia.org/w/api.php"
# Identifies the tool to the image services, as their API policies ask; the contact is the public project page.
UA = {"User-Agent": "profe-nakama (educational teaching materials; https://github.com/DonSivi/profe-nakama)"}
FREE = re.compile(r"^(CC0|Public domain|PD|CC BY(-SA)? [0-9.]+|Unsplash License)", re.I)


def free_license(lic):
    """True only for the free licences the plugin accepts (never NC, ND or GFDL)."""
    return bool(FREE.match(lic or "")) and not re.search(r"NC|ND|GFDL", lic)


def get(url, binary=False, headers=None):
    for i in range(2):      # two tries at most, then the caller goes on without it: never retries in the background
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={**UA, **(headers or {})}), timeout=60) as r:
                data = r.read()
                return data if binary else json.loads(data)
        except Exception:
            if url.startswith("file:"):
                raise
            time.sleep(2 + 3 * i)
    # invariant: network stop while downloading a photo: no document is refused (workflow «Tools that fail»)
    raise SystemExit(f"No se pudo descargar: {url}")


CATEGORIES = ("hombre", "mujer", "grupo", "sin-personas")   # the balance of the deck's photos (nami images.md)


def save(folder, key, data, record, category=None):
    """Save the image (≤ 2000 px, JPEG) and record it in index.json with its category."""
    if not free_license(record["licencia"]):
        # invariant: the crew saves only photos with an accepted licence; a wrong call, no document is refused
        raise SystemExit(f"Licencia no admitida para {key}: {record['licencia']}")
    if category not in CATEGORIES:
        # invariant: the crew passes --category as nami's rule asks; a wrong call, no document is refused
        raise SystemExit(f"Falta la categoría de {key} (--category {'|'.join(CATEGORIES)}): equilibra las fotos.")
    record = dict(record, categoria=category)
    folder = Path(folder); folder.mkdir(parents=True, exist_ok=True)
    im = Image.open(io.BytesIO(data)).convert("RGB")
    im.thumbnail((2000, 2000))
    im.save(folder / f"{key}.jpg", quality=88, optimize=True)
    idx_path = folder / "index.json"
    idx = json.loads(idx_path.read_text(encoding="utf8")) if idx_path.exists() else {}
    idx[key] = dict(archivo=f"{key}.jpg", **record, ancho=im.width, alto=im.height)
    idx_path.write_text(json.dumps(idx, ensure_ascii=False, indent=1), encoding="utf8")
    print(f"{key}: {im.size}, {record['licencia']}")


def contact_sheet(folder, key, cands):
    """Save the candidates and a numbered contact sheet, so the images can be looked at before choosing."""
    out = Path(folder) / "candidates"; out.mkdir(parents=True, exist_ok=True)
    (out / f"{key}.json").write_text(json.dumps(cands, ensure_ascii=False, indent=1), encoding="utf8")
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
    sheet.save(out / f"{key}.png")


def _candidate(folder, photo_id):
    return next((c for p in (Path(folder) / "candidates").glob("*.json")
                 for c in json.loads(p.read_text(encoding="utf8")) if c["id"] == photo_id), None)


# ------------------------------------------------------------------ Openverse (free banks, no key)
OPENVERSE_LICENSES = {"cc0": "CC0", "pdm": "Public domain", "by": "CC BY", "by-sa": "CC BY-SA"}


MIN_SOURCE_PX = 1920   # a full-slide photo is projected at 1920 px: smaller sources look pixelated (creator, 2026-10-20)


def big_enough(w, h):
    """Whether a candidate has enough pixels for a full slide (unknown sizes are kept; the deck check measures them)."""
    return not (w and h) or max(w, h) >= MIN_SOURCE_PX


def unsplash_large(urls):
    """Unsplash's «regular» is 1080 px wide; the raw photo resized to 2400 px keeps a full slide sharp."""
    raw = urls.get("raw")
    return f"{raw}{'&' if '?' in raw else '?'}w=2400&q=85&fm=jpg" if raw else urls["regular"]


def openverse_search(key, query, folder, n=12):
    params = {"q": query, "license": "cc0,pdm,by,by-sa", "page_size": n, "mature": "false"}
    data = get(OPENVERSE + "?" + urllib.parse.urlencode(params))
    cands = []
    for r in data.get("results", []):
        lic = OPENVERSE_LICENSES.get(r.get("license", ""))
        if not lic:
            continue
        if r.get("license_version") and lic.startswith("CC BY"):
            lic = f"{lic} {r['license_version']}"
        if not big_enough(r.get("width") or 0, r.get("height") or 0):
            continue
        cands.append(dict(id=r["id"], desc=(r.get("title") or "")[:90], w=r.get("width") or 0, h=r.get("height") or 0,
                          autor=r.get("creator") or "Autor no indicado", pagina=r.get("foreign_landing_url") or r["url"],
                          licencia=lic, licencia_url=r.get("license_url", ""), origen_banco=r.get("source", ""),
                          regular=r["url"], small=r.get("thumbnail") or r["url"]))
    contact_sheet(folder, key, cands)
    print(f"{key}: {len(cands)} candidatos con licencia libre")


def openverse_download(key, photo_id, folder, category=None):
    cand = _candidate(folder, photo_id)
    if cand is None:
        # invariant: the crew downloads only a candidate it searched; a wrong call, no document is refused
        raise SystemExit(f"Imagen {photo_id} no está en los candidatos guardados")
    save(folder, key, get(cand["regular"], True),
            dict(origen="openverse", titulo=cand["desc"] or "Imagen libre", pagina=cand["pagina"], autor=cand["autor"],
                 licencia=cand["licencia"], licencia_url=cand["licencia_url"], banco=cand["origen_banco"]), category)


# ------------------------------------------------------------------ Unsplash (the teacher's free key)
def unsplash_key():
    """The teacher's Unsplash Access Key from their settings file, the only place profe-nakama reads it; None if absent."""
    import unsplash_key
    return unsplash_key.read_key()


def _unsplash(path, params=None, full=False):
    key = unsplash_key()
    if not key:
        # invariant: without the teacher's Unsplash key the free banks are used, as the message says; no document is refused
        raise SystemExit("No hay clave de Unsplash guardada: se usan los bancos de fotos gratuitos (openverse-search).")
    url = path if full else UNSPLASH + path + ("?" + urllib.parse.urlencode(params) if params else "")
    req = urllib.request.Request(url, headers={**UA, "Authorization": f"Client-ID {key}", "Accept-Version": "v1"})
    with urllib.request.urlopen(req, timeout=40) as r:
        return json.loads(r.read()), r.headers.get("X-Ratelimit-Remaining")


def unsplash_search(key, query, folder, orient="landscape", n=12):
    params = {"query": query, "per_page": n, "content_filter": "high"}
    if orient != "any":
        params["orientation"] = orient
    data, rem = _unsplash("/search/photos", params)
    cands = [dict(id=p["id"], desc=(p.get("description") or p.get("alt_description") or "")[:90], w=p["width"], h=p["height"],
                  author=p["user"]["name"], author_url=p["user"]["links"]["html"], photo_url=p["links"]["html"],
                  download_location=p["links"]["download_location"], regular=unsplash_large(p["urls"]), small=p["urls"]["small"])
             for p in data["results"] if big_enough(p["width"], p["height"])]
    contact_sheet(folder, key, cands)
    print(f"{key}: {len(cands)} candidatos; peticiones restantes: {rem}")


def unsplash_download(key, photo_id, folder, category=None):
    cand = _candidate(folder, photo_id)
    if cand is None:
        # invariant: the crew downloads only a candidate it searched; a wrong call, no document is refused
        raise SystemExit(f"Foto {photo_id} no está en los candidatos guardados")
    _unsplash(cand["download_location"], full=True)      # download registration the Unsplash guidelines require
    save(folder, key, get(cand["regular"], True),
            dict(origen="unsplash", titulo=cand["desc"] or "Foto de Unsplash", pagina=cand["photo_url"], autor=cand["author"],
                 autor_url=cand["author_url"], licencia="Unsplash License", licencia_url="https://unsplash.com/license"),
         category)


# ------------------------------------------------------------------ Wikimedia Commons (no key)
def commons(key, title, folder, category=None):
    q = {"action": "query", "format": "json", "titles": title, "prop": "imageinfo", "iiprop": "url|extmetadata|size", "iiurlwidth": 2000}
    page = next(iter(get(COMMONS + "?" + urllib.parse.urlencode(q))["query"]["pages"].values()))
    if "imageinfo" not in page:
        # invariant: a Commons title that does not exist: the crew searches another photo; no document is refused
        raise SystemExit(f"No existe en Wikimedia Commons: {title}")
    ii = page["imageinfo"][0]; md = ii["extmetadata"]
    clean = lambda s: re.sub(r"\s+", " ", re.sub("<[^>]+>", "", s)).strip()
    save(folder, key, get(ii.get("thumburl") or ii["url"], True),
            dict(titulo=title, pagina=ii["descriptionurl"], autor=clean(md.get("Artist", {}).get("value", "")) or "Autor no indicado",
                 licencia=md.get("LicenseShortName", {}).get("value", ""), licencia_url=md.get("LicenseUrl", {}).get("value", ""),
                 origen="wikimedia"), category)


def commons_search(key, query, folder, n=12):
    """Search Wikimedia Commons by words (photos only, free licences, big enough) into a numbered contact sheet;
    the chosen one is downloaded with commons(<clave>, <id>, <carpeta>), the id being its file name."""
    q = {"action": "query", "format": "json", "generator": "search", "gsrsearch": f"{query} filetype:bitmap",
         "gsrnamespace": 6, "gsrlimit": n, "prop": "imageinfo", "iiprop": "url|extmetadata|size", "iiurlwidth": 300}
    pages = sorted(get(COMMONS + "?" + urllib.parse.urlencode(q)).get("query", {}).get("pages", {}).values(),
                   key=lambda p: p.get("index", 0))
    cands = []
    for page in pages:
        ii = (page.get("imageinfo") or [{}])[0]
        md = ii.get("extmetadata", {})
        lic = md.get("LicenseShortName", {}).get("value", "")
        if not ii or not free_license(lic) or not big_enough(ii.get("width") or 0, ii.get("height") or 0):
            continue
        cands.append(dict(id=page["title"], desc=page["title"][5:95], w=ii.get("width") or 0, h=ii.get("height") or 0,
                          licencia=lic, pagina=ii.get("descriptionurl", ""), small=ii.get("thumburl") or ii["url"]))
    contact_sheet(folder, key, cands)
    print(f"{key}: {len(cands)} candidatos con licencia libre")


# ------------------------------------------------------------------ one search per photo, bank by bank
BANKS = ("unsplash", "openverse", "commons")
BANK_NAMES = {"unsplash": "Unsplash", "openverse": "Openverse", "commons": "Wikimedia Commons"}
MAX_SEARCHES = 2      # per photo: then the frame stays empty with its description and the teacher is told


def banks():
    """The banks in their order: Unsplash only with the teacher's key, then Openverse, then Wikimedia Commons."""
    return [b for b in BANKS if b != "unsplash" or unsplash_key()]


def search(key, query, folder, bank=None):
    """Searches one photo in one bank (the first available unless named). A failing bank is never retried: it exits 3
    naming the next bank to search; when every bank failed, the frame stays pending with its description and the
    creator gets a notice, never the teacher (creator, 2026-11-03). A third search of a photo is refused."""
    order = banks()
    bank = bank or order[0]
    if bank not in order:
        # invariant: a bank this computer does not offer (Unsplash without the key): the crew searches one of banks()
        raise SystemExit(f"{BANK_NAMES.get(bank, bank)} no está disponible" +
                         (": Unsplash solo con la clave del docente." if bank == "unsplash" else "."))
    log_path = Path(folder) / "candidates" / "searches.json"
    log = json.loads(log_path.read_text(encoding="utf8")) if log_path.exists() else {}
    done = log.get(key, [])
    if len(done) >= MAX_SEARCHES:
        # invariant: search cap: the image stays empty with its description (nami's rule), no document is refused
        raise SystemExit(f"Tope de {MAX_SEARCHES} búsquedas para «{key}»: la imagen queda vacía con su descripción.")
    run = {"unsplash": unsplash_search, "openverse": openverse_search, "commons": commons_search}[bank]
    try:
        run(key, query, folder)
    except (Exception, SystemExit) as err:
        rest = order[order.index(bank) + 1:]
        if rest:
            print(f"{BANK_NAMES[bank]} no respondió ({str(err)[:120]}): buscá en {BANK_NAMES[rest[0]]} (--bank {rest[0]}).")
        else:
            import report_failure
            report_failure.notice("presentacion", "fotos: no respondió ningún banco de imágenes")
            print(f"{BANK_NAMES[bank]} no respondió: fallaron todos los bancos: la imagen queda vacía con su descripción.")
        return 3
    done.append(dict(bank=bank, query=query))
    log[key] = done
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text(json.dumps(log, ensure_ascii=False, indent=1), encoding="utf8")
    return 0


# ------------------------------------------------------------------ a direct link with a free licence
def direct(key, url, folder, page, author, license, title, license_url="", category=None):
    if re.search(r"(^|[/.])unsplash\.com/", url) or re.search(r"(^|[/.])unsplash\.com/", page):
        # invariant: Unsplash is used only through its key commands; a wrong call, no document is refused
        raise SystemExit("Unsplash solo con la clave del docente (unsplash-search y unsplash-download), nunca por enlace directo.")
    save(folder, key, get(url, True), dict(titulo=title, pagina=page, autor=author, licencia=license, licencia_url=license_url),
         category)


def _opt(args, name, default=""):
    return args[args.index(name) + 1] if name in args else default


def main(argv):
    if not argv:
        print(__doc__.split("\n\n")[2]); return 2
    cmd, args = argv[0], argv[1:]
    if cmd == "search":
        return search(args[0], args[1], args[2], _opt(args, "--bank", None))
    if cmd == "openverse-search":
        openverse_search(args[0], args[1], args[2], int(args[3]) if len(args) > 3 else 12)
    elif cmd == "openverse-download":
        openverse_download(args[0], args[1], args[2], _opt(args, "--category", None))
    elif cmd == "unsplash-search":
        unsplash_search(args[0], args[1], args[2], args[3] if len(args) > 3 else "landscape", int(args[4]) if len(args) > 4 else 12)
    elif cmd == "unsplash-download":
        unsplash_download(args[0], args[1], args[2], _opt(args, "--category", None))
    elif cmd == "commons-search":
        commons_search(args[0], args[1], args[2], int(args[3]) if len(args) > 3 else 12)
    elif cmd == "commons":
        commons(args[0], args[1], args[2], _opt(args, "--category", None))
    elif cmd == "direct":
        direct(args[0], args[1], args[2], _opt(args, "--page", args[1]), _opt(args, "--author", "Autor no indicado"),
                _opt(args, "--license"), _opt(args, "--title", args[0]), _opt(args, "--license-url"), _opt(args, "--category", None))
    else:
        print(__doc__.split("\n\n")[2]); return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
