"""Free images for a profe-nakama deck: search and download from Openverse (free banks such as Wikimedia Commons and
Flickr, no key), Unsplash (the teacher's own free key), Wikimedia Commons by file name, or a direct link with a free
licence. Every download goes to the job's image folder as <clave>.jpg (longest
side ≤ 2000 px) and is recorded in <carpeta>/index.json (source, author, licence) for the teacher-only credits.

Only free licences are accepted: Unsplash License, CC0, public domain, CC BY and CC BY-SA. The Unsplash key is read
from the teacher's settings file ~/.profe-nakama/preferences/configuracion.txt (line «UNSPLASH_KEY=», which the
agent opens for them with unsplash_key.py), and only from there: no other place counts, not even an environment
variable (creator, 2026-11-02); it is never printed, written elsewhere or shown in the conversation.

Usage:
  pn free_images.py search <clave> <carpeta>
      the way to search: the photo's next planned search (pending-images.json «palabras»: 3 searches of 1 or 2 words,
      most precise first), each one through every bank in order (Unsplash only with the teacher's key, then
      Openverse, then Wikimedia Commons) before the next; candidates must cover the photo's frame at 1.5 pixels per
      design pixel; a failing bank exits 3, is not counted and is skipped for that photo. Inside a job the image
      folder is always <hidden>/images
  pn free_images.py plan <clave> "<1>" "<2>" "<3>" <carpeta>
      only for a deck whose handoff has no planned searches: records them once, never changed afterwards
  pn free_images.py openverse-search <clave> "<consulta>" <carpeta> [n]
      saves <carpeta>/candidates/<clave>.json and a numbered contact sheet <clave>.png (free licences only)
  every download takes --category hombre|mujer|grupo|sin-personas (who the photo shows), for the deck's balance
  pn free_images.py openverse-download <clave> <id> <carpeta>
  pn free_images.py unsplash-search <clave> "<consulta>" <carpeta> [orientacion] [n]
      saves <carpeta>/candidates/<clave>.json and a numbered contact sheet <clave>.png
  pn free_images.py unsplash-download <clave> <id_de_foto> <carpeta>
      calls download_location (required by the Unsplash API guidelines) and downloads the photo
  pn free_images.py commons-search <clave> "<consulta>" <carpeta> [n]
      saves <carpeta>/candidates/<clave>.json and a numbered contact sheet <clave>.png (free licences only)
  pn free_images.py commons <clave> "File:<nombre en Wikimedia Commons>" <carpeta>
  pn free_images.py direct <clave> <url> <carpeta> --page <url> --author "<autor>" --license CC0 --title "<título>"
      never for Unsplash photos: those only through the teacher's key (unsplash-search, unsplash-download)
Unsplash demo keys allow about 50 requests per hour (each search and each download_location counts).
"""
import io
import json
import math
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
    # one short retry (a 504 or a broken answer, nota 55), then the caller goes on without it: never in the background
    for i in range(2):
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


PX_PER_DESIGN_PX = 1.5   # = pptx_checks.MIN_PX_PER_DESIGN_PX: the 1280 × 720 design is projected at 1920 px
FULL_SLIDE = (1920, 1080)   # a photo whose frame is unknown must cover the whole slide


def frame_minimum(folder, key):
    """(width, height) in pixels a photo needs to cover its frame at PX_PER_DESIGN_PX, from the job's handoff
    (<hidden>/presentacion/pending-images.json, design pixels); the whole slide when the frame is unknown
    (creator, nota 55: «no debería exigir fotos de un tamaño específico, pero si de un tamaño mínimo»)."""
    handoff = Path(folder).parent / "presentacion" / "pending-images.json"
    try:
        rows = json.loads(handoff.read_text(encoding="utf8"))
        row = next(r for r in rows if isinstance(r, dict) and r.get("clave") == key)
        w, h = float(row["ancho"]), float(row["alto"])
    except (OSError, ValueError, TypeError, KeyError, StopIteration):
        return FULL_SLIDE
    if w <= 0 or h <= 0:
        return FULL_SLIDE
    return math.ceil(w * PX_PER_DESIGN_PX), math.ceil(h * PX_PER_DESIGN_PX)


def big_enough(w, h, need=FULL_SLIDE):
    """Whether a candidate, cropped to its frame, covers it with enough pixels (unknown sizes are kept; the deck
    check measures them)."""
    return not (w and h) or (w >= need[0] and h >= need[1])


def unsplash_large(urls):
    """Unsplash's «regular» is 1080 px wide; the raw photo resized to 2400 px keeps a full slide sharp."""
    raw = urls.get("raw")
    return f"{raw}{'&' if '?' in raw else '?'}w=2400&q=85&fm=jpg" if raw else urls["regular"]


def openverse_search(key, query, folder, n=12, need=FULL_SLIDE):
    params = {"q": query, "license": "cc0,pdm,by,by-sa", "page_size": n, "mature": "false"}
    data = get(OPENVERSE + "?" + urllib.parse.urlencode(params))
    cands = []
    for r in data.get("results", []):
        lic = OPENVERSE_LICENSES.get(r.get("license", ""))
        if not lic:
            continue
        if r.get("license_version") and lic.startswith("CC BY"):
            lic = f"{lic} {r['license_version']}"
        if not big_enough(r.get("width") or 0, r.get("height") or 0, need):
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


def unsplash_search(key, query, folder, orient="landscape", n=12, need=FULL_SLIDE):
    params = {"query": query, "per_page": n, "content_filter": "high"}
    if orient != "any":
        params["orientation"] = orient
    data, rem = _unsplash("/search/photos", params)
    cands = [dict(id=p["id"], desc=(p.get("description") or p.get("alt_description") or "")[:90], w=p["width"], h=p["height"],
                  author=p["user"]["name"], author_url=p["user"]["links"]["html"], photo_url=p["links"]["html"],
                  download_location=p["links"]["download_location"], regular=unsplash_large(p["urls"]), small=p["urls"]["small"])
             for p in data["results"] if big_enough(p["width"], p["height"], need)]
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


def commons_search(key, query, folder, n=12, need=FULL_SLIDE):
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
        if not ii or not free_license(lic) or not big_enough(ii.get("width") or 0, ii.get("height") or 0, need):
            continue
        cands.append(dict(id=page["title"], desc=page["title"][5:95], w=ii.get("width") or 0, h=ii.get("height") or 0,
                          licencia=lic, pagina=ii.get("descriptionurl", ""), small=ii.get("thumburl") or ii["url"]))
    contact_sheet(folder, key, cands)
    print(f"{key}: {len(cands)} candidatos con licencia libre")


# ------------------------------------------------------------------ planned searches, each one bank by bank
BANKS = ("unsplash", "openverse", "commons")
BANK_NAMES = {"unsplash": "Unsplash", "openverse": "Openverse", "commons": "Wikimedia Commons"}
OPTIONS = 3           # planned searches per photo, most precise first (creator, 2026-12-06, grupo4 L98-L101)
MAX_WORDS = 2         # per search: what a person would type, words with many results (creator, nota 55 and L99)


def banks():
    """The banks in their order: Unsplash only with the teacher's key, then Openverse, then Wikimedia Commons."""
    return [b for b in BANKS if b != "unsplash" or unsplash_key()]


def image_folder(folder):
    """The job's own image folder, <hidden>/images, whatever folder the crew names inside the job (nota 55: a search
    once created «imagenes»); outside a job (no topic.json beside it, see topic.RECORD) the folder given."""
    folder = Path(folder)
    for hidden in (folder, folder.parent):
        if (hidden / "topic.json").is_file():
            return hidden / "images"
    return folder


def words_problem(options):
    """Why a photo's planned searches are wrong, or None: exactly OPTIONS searches of 1 to MAX_WORDS words each."""
    if not isinstance(options, (list, tuple)) or len(options) != OPTIONS or not all(isinstance(o, str) for o in options):
        return f"cada foto lleva {OPTIONS} búsquedas planeadas, de la más precisa a la más general"
    long = [o for o in options if not 1 <= len(o.split()) <= MAX_WORDS]
    if long:
        return (f"cada búsqueda lleva 1 o {MAX_WORDS} palabras («{long[0]}» tiene {len(long[0].split())}): lo que "
                "escribiría una persona, por ejemplo «small business»")
    return None


def _keys(path):
    """The keys of a JSON object or list file (images/index.json, teacher-photos.json); none when absent or unreadable."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf8"))
    except (OSError, ValueError):
        return set()
    return set(data) if isinstance(data, (dict, list)) else set()


def _log(folder):
    path = folder / "candidates" / "searches.json"
    return path, (json.loads(path.read_text(encoding="utf8")) if path.exists() else {})


def planned(folder, key):
    """The photo's planned searches: the handoff's «palabras» (written from the storyboard), else the ones `plan`
    recorded for a deck made before the handoff carried them; None when there are none."""
    handoff = folder.parent / "presentacion" / "pending-images.json"
    try:
        rows = json.loads(handoff.read_text(encoding="utf8"))
        words = next(r.get("palabras") for r in rows if isinstance(r, dict) and r.get("clave") == key)
        if words:
            return list(words) if isinstance(words, list) else words   # anything else: words_problem refuses it
    except (OSError, ValueError, TypeError, StopIteration):
        pass
    entry = _log(folder)[1].get(key)
    if isinstance(entry, dict) and entry.get("palabras"):
        words = entry["palabras"]
        return list(words) if isinstance(words, list) else words
    return None


def plan(key, options, folder):
    """Records a photo's planned searches when its deck's handoff has none (a deck made before they were planned).
    Once planned, they never change: the searches never improvise words."""
    folder = image_folder(folder)
    if planned(folder, key):
        # invariant: the planned searches never change on the fly (creator, L101); the crew searches them, no document is refused
        raise SystemExit(f"«{key}» ya tiene sus {OPTIONS} búsquedas planeadas: buscá con `search {key}`.")
    problem = words_problem(options)
    if problem:
        # invariant: a photo is searched only with well-chosen words (nami images.md); no document is refused
        raise SystemExit(f"Búsquedas de «{key}» rechazadas: {problem}.")
    path, log = _log(folder)
    old = log.get(key)   # a search log of an earlier version: its searches still count toward the cap
    log[key] = dict(palabras=list(options), hechas=list(old) if isinstance(old, list) else [])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(log, ensure_ascii=False, indent=1), encoding="utf8")
    print(f"{key}: búsquedas planeadas: " + ", ".join(f"«{o}»" for o in options))
    return 0


def search(key, folder):
    """Runs the photo's next planned search: the first option through every bank in order (Unsplash only with the
    teacher's key, then Openverse, then Wikimedia Commons), then the second option the same way, then the third
    (creator, 2026-12-06: «la primera opcion de palabras a buscar pasen por cada banco antes de intentar con otra»).
    Candidates must cover the photo's frame. A failing bank is not counted and is skipped for the rest of this photo;
    when every bank failed, the creator gets a notice, never the teacher (creator, 2026-11-03). When every option went
    through every bank, the search is refused and the frame stays pending with its description."""
    folder = image_folder(folder)
    if key in _keys(folder / "teacher-photos.json"):
        # invariant: the teacher chose «No, las busco yo» for this frame (nota 54); nothing is searched, no document is refused
        raise SystemExit(f"«{key}» la pone el docente («No, las busco yo»): no se busca.")
    if key in _keys(folder / "index.json") and (folder / f"{key}.jpg").is_file():
        # a credit entry without its photo (Nakama.txt carries index.json, never the photos) is searched again below
        # invariant: a photo that serves ends its search (creator, L103); the crew goes on with the next photo, no document is refused
        raise SystemExit(f"«{key}» ya tiene su foto: la búsqueda terminó; seguí con la próxima foto.")
    options = planned(folder, key)
    if not options:
        # invariant: a photo is searched only with its planned words (creator, L101); the crew plans them, no document is refused
        raise SystemExit(f"«{key}» no trae sus {OPTIONS} búsquedas planeadas en presentacion/pending-images.json: "
                         f"planealas una vez con `plan {key} \"<1>\" \"<2>\" \"<3>\" <carpeta>` (images.md).")
    problem = words_problem(options)
    if problem:
        # invariant: planned words outside the rule (a hand-edited design): the crew fixes the design; no document is refused
        raise SystemExit(f"Las búsquedas planeadas de «{key}» no sirven: {problem}.")
    path, log = _log(folder)
    entry = log.get(key)
    if not isinstance(entry, dict):   # a search log of an earlier version: a list of searches, kept as done
        entry = dict(palabras=options, hechas=list(entry or []))
    done = entry["hechas"]
    order = banks()
    failed = {e.get("bank") for e in done if e.get("fallo")}
    tried = {(e.get("query"), e.get("bank")) for e in done if not e.get("fallo")}
    left = [(n, query, bank) for n, query in enumerate(options, 1) for bank in order
            if bank not in failed and (query, bank) not in tried]
    cap = OPTIONS * len(order)
    if not left or sum(1 for e in done if not e.get("fallo")) >= cap:
        # invariant: search cap: the image stays empty with its description (nami's rule), no document is refused
        raise SystemExit(f"Se probaron las {OPTIONS} búsquedas de «{key}» en todos los bancos: la imagen queda vacía "
                         "con su descripción.")
    n, query, bank = left[0]
    need = frame_minimum(folder, key)
    orient = "portrait" if need[1] > need[0] else "landscape"   # Unsplash filters by orientation: the frame's own
    run = {"unsplash": lambda *a, **k: unsplash_search(*a, orient=orient, **k), "openverse": openverse_search,
           "commons": commons_search}[bank]

    def record(item):
        log[key] = dict(entry, palabras=options, hechas=done + [item])
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(log, ensure_ascii=False, indent=1), encoding="utf8")

    print(f"«{query}» (búsqueda {n} de {OPTIONS}) en {BANK_NAMES[bank]}; mínimo {need[0]} × {need[1]} px.")
    try:
        run(key, query, folder, need=need)
    except (Exception, SystemExit) as err:
        record(dict(bank=bank, query=query, fallo=True))
        nxt = [item for item in left[1:] if item[2] != bank]
        if nxt:
            print(f"{BANK_NAMES[bank]} no respondió ({str(err)[:120]}): la próxima búsqueda sigue con "
                  f"«{nxt[0][1]}» en {BANK_NAMES[nxt[0][2]]}.")
        else:
            if failed | {bank} >= set(order):
                import report_failure
                report_failure.notice("presentacion", "fotos: no respondió ningún banco de imágenes")
                print(f"{BANK_NAMES[bank]} no respondió: fallaron todos los bancos: la imagen queda vacía con su descripción.")
            else:
                print(f"{BANK_NAMES[bank]} no respondió y no quedan búsquedas: la imagen queda vacía con su descripción.")
        return 3
    record(dict(bank=bank, query=query))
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
    if cmd not in ("search", "plan") and len(args) > 2:   # the image folder, third: inside a job, always <hidden>/images
        args[2] = str(image_folder(args[2]))
    if cmd == "search":
        return search(args[0], args[1])
    if cmd == "plan":
        return plan(args[0], args[1:-1], args[-1])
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
