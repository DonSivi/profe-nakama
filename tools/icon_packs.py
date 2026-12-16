"""Maintenance tool (not part of the plugin): builds and checks the icon packs the plugin ships in
plugins/profe-nakama/icon-sets/ (group 9 part 3). Each of the five sets (pptx_icons.SETS) is ONE file: a solid lzma
stream of the SVG files of the set's styles (sorted by path) with a small name index, read once per process by
pptx_icons. Beside the packs: each set's licence text and sources.json (package, pinned version, licence, the npm
integrity hash of the pinned tarball, the pack's own sha256 and its icon count), following
third-party-skills/README.md.

Usage (from the repository root):
  <the plugin's Python> tools/icon_packs.py check                      offline: every pack matches its sources.json and opens
  <the plugin's Python> tools/icon_packs.py build [--set <name>] [--cache <folder>] [--pin]
                                                         downloads the pinned npm tarballs (registry.npmjs.org), checks
                                                         their integrity hash, and writes the packs and licences.
                                                         --pin records the registry's hash for the version pptx_icons.SETS
                                                         names (a version change: edit SETS first, then build --pin)

Never runs on its own and is never published to the teachers (it lives in tools/, not in the plugin). Network access:
registry.npmjs.org only, without credentials.
"""
import argparse
import base64
import hashlib
import io
import json
import lzma
import re
import struct
import sys
import tarfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLUGIN = ROOT / "plugins" / "profe-nakama"
SHIPPED = PLUGIN / "icon-sets"
sys.path.insert(0, str(PLUGIN / "scripts"))

import pptx_icons  # noqa: E402

REGISTRY = "https://registry.npmjs.org/"
UA = {"User-Agent": "profe-nakama-maintenance (https://github.com/DonSivi/profe-nakama)"}
LICENSE_NAMES = ("LICENSE", "LICENSE.md", "LICENSE.txt", "license", "License.md")


def fetch(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
        return r.read()


def check_integrity(data, integrity):
    """Stops unless the bytes hash to the npm integrity string («sha512-<base64>»)."""
    algo, _, expected = integrity.partition("-")
    got = base64.b64encode(hashlib.new(algo, data).digest()).decode()
    if got != expected:
        sys.exit(f"El paquete descargado no coincide con el hash fijado ({integrity[:24]}…): no se usa.")


def _pattern(template):
    return re.compile("^" + re.escape(template).replace(r"\{\}", "(.+)") + "$")


def select(name, files):
    """{path in the package: bytes} of the files that belong to one of the set's styles. `files` is keyed by the tarball's
    paths («package/icons/x.svg»)."""
    patterns = [_pattern(t) for t in pptx_icons.SETS[name]["styles"].values()]
    kept = {}
    for path, data in files.items():
        rel = path.split("/", 1)[1] if path.startswith("package/") else path
        if rel.endswith(".svg") and any(p.match(rel) for p in patterns):
            kept[rel] = data
    return kept


def build_pack(files):
    """The pack's bytes: the same files give the same bytes whatever the order they come in."""
    order = sorted(files)
    index = lzma.compress(json.dumps([[p, len(files[p])] for p in order], ensure_ascii=False,
                                     separators=(",", ":")).encode("utf-8"), preset=9 | lzma.PRESET_EXTREME)
    body = lzma.compress(b"".join(files[p] for p in order), preset=9 | lzma.PRESET_EXTREME)
    return pptx_icons.MAGIC + struct.pack(">I", len(index)) + index + body


def read_tarball(data):
    """({path: bytes} of every file, the licence text) of an npm tarball."""
    files, licence = {}, None
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
        for member in tar:
            if not member.isfile():
                continue
            blob = tar.extractfile(member).read()
            files[member.name] = blob
            if member.name.split("/", 1)[-1] in LICENSE_NAMES and licence is None:
                licence = blob.decode("utf-8")
    return files, licence


def load_sources():
    path = SHIPPED / "sources.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def readme_text(sources):
    """The README that sits beside the packs (in the style of third-party-skills/README.md); written by `build`, so it
    never drifts from sources.json."""
    rows = "".join(
        f"| `{n}.pack` | [{g['package']}](https://www.npmjs.com/package/{g['package']}) | `{g['version']}` | "
        f"{g['license']} (`{g['license_file']}`) | `{g['integrity']}` | {g['icons']} |\n" for n, g in sources.items())
    return (
        "# Íconos de terceros\n\n"
        "Cada archivo `.pack` es una copia **sin modificar** de los íconos SVG de un juego público de otro autor, tomada de su "
        "paquete de npm fijado a una versión. Nami dibuja los íconos de las presentaciones con ellos: no se descarga nada. "
        "Cada juego conserva su propia licencia, que es la que rige sobre él, no la licencia de profe-nakama.\n\n"
        "| Archivo | Paquete de npm | Versión fijada | Licencia | Hash de integridad del paquete | Íconos |\n"
        "| --- | --- | --- | --- | --- | --- |\n" + rows +
        "\nCada paquete es un solo flujo comprimido con `lzma` (los SVG de los estilos que usa el plugin, ordenados por ruta) "
        "con un índice de nombres; `sources.json` guarda además el `sha256` de cada `.pack`. Se arman y se verifican con "
        "`tools/icon_packs.py` (en `going-merry`, no se publica): `build` baja el paquete fijado, comprueba su hash de "
        "integridad y escribe todo esto; `check` verifica sin conexión que nada cambió. Para cambiar una versión: editar "
        "`SETS` en `scripts/pptx_icons.py` y correr `build --pin --set <juego>`.\n")


def problems(sources, folder=SHIPPED):
    """What is wrong with the shipped packs, one line each (empty when every pack matches its sources.json)."""
    out = []
    for name, info in pptx_icons.SETS.items():
        got = sources.get(name)
        if not got:
            out.append(f"{name}: no está en sources.json")
            continue
        if (got["package"], got["version"], got["license"]) != (info["package"], info["version"], info["license"]):
            out.append(f"{name}: sources.json no coincide con la versión fijada en pptx_icons.SETS")
        pack = Path(folder) / got["pack"]
        if not pack.is_file():
            out.append(f"{name}: falta {got['pack']}")
            continue
        data = pack.read_bytes()
        if hashlib.sha256(data).hexdigest() != got["pack_sha256"]:
            out.append(f"{name}: el paquete cambió después de fijarse (sha256 distinto)")
            continue
        try:
            index, body = pptx_icons.unpack(data)
        except (ValueError, lzma.LZMAError, struct.error) as exc:
            out.append(f"{name}: el paquete no se puede abrir ({exc})")
            continue
        if len(index) != got["icons"]:
            out.append(f"{name}: {len(index)} íconos, sources.json dice {got['icons']}")
        if not (Path(folder) / got["license_file"]).is_file():
            out.append(f"{name}: falta su licencia {got['license_file']}")
    readme = Path(folder) / "README.md"
    if not readme.is_file() or readme.read_text(encoding="utf-8") != readme_text(sources):
        out.append("README.md: no coincide con sources.json (se escribe con build)")
    return out


def check():
    found = problems(load_sources())
    for line in found:
        print("FALLÓ  " + line)
    if not found:
        total = sum((SHIPPED / s["pack"]).stat().st_size for s in load_sources().values())
        print(f"Los {len(pptx_icons.SETS)} paquetes de íconos coinciden con sources.json ({total / 1e6:.2f} MB).")
    return 1 if found else 0


def build(only=None, cache=None, pin=False):
    sources = load_sources()
    SHIPPED.mkdir(exist_ok=True)
    for name, info in pptx_icons.SETS.items():
        if only and name != only:
            continue
        package, version = info["package"], info["version"]
        old = sources.get(name, {})
        if pin or old.get("version") != version:
            if not pin:
                sys.exit(f"{name}: la versión de pptx_icons.SETS ({version}) no es la de sources.json "
                         f"({old.get('version')}); si es un cambio a propósito, use --pin.")
            meta = json.loads(fetch(f"{REGISTRY}{package.replace('/', '%2F')}/{version}"))
            integrity = meta["dist"]["integrity"]
        else:
            integrity = old["integrity"]
        tarball = (Path(cache) / f"{package.replace('/', '+')}@{version}.tgz") if cache else None
        if tarball and tarball.is_file():
            data = tarball.read_bytes()
        else:
            slug = package.split("/")[-1]
            data = fetch(f"{REGISTRY}{package}/-/{slug}-{version}.tgz")
            if tarball:
                tarball.parent.mkdir(parents=True, exist_ok=True)
                tarball.write_bytes(data)
        check_integrity(data, integrity)
        files, licence = read_tarball(data)
        kept = select(name, files)
        if not kept or not licence:
            sys.exit(f"{name}: el paquete no trae íconos o licencia; no se escribe nada.")
        pack = build_pack(kept)
        (SHIPPED / f"{name}.pack").write_bytes(pack)
        (SHIPPED / f"{name}.LICENSE.txt").write_text(licence, encoding="utf-8", newline="\n")
        sources[name] = {"package": package, "version": version, "license": info["license"], "integrity": integrity,
                         "license_file": f"{name}.LICENSE.txt", "pack": f"{name}.pack",
                         "pack_sha256": hashlib.sha256(pack).hexdigest(), "icons": len(kept),
                         "raw_bytes": sum(len(b) for b in kept.values())}
        print(f"{name}: {len(kept)} íconos, {len(pack) / 1e6:.2f} MB")
    ordered = {n: sources[n] for n in pptx_icons.SETS if n in sources}
    (SHIPPED / "sources.json").write_text(json.dumps(ordered, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (SHIPPED / "README.md").write_text(readme_text(ordered), encoding="utf-8", newline="\n")
    return check()


def main(argv):
    parser = argparse.ArgumentParser(prog="icon_packs.py", description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check")
    b = sub.add_parser("build")
    b.add_argument("--set", dest="only")
    b.add_argument("--cache")
    b.add_argument("--pin", action="store_true")
    args = parser.parse_args(argv)
    return check() if args.cmd == "check" else build(args.only, args.cache, args.pin)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
