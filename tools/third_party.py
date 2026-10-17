"""Maintenance tool (not part of the plugin): check and update the third-party skills bundled in
plugins/profe-nakama/third-party-skills/ against their authors' latest published version.

Usage (from the repository root):
  python3 tools/third_party.py revisar      lists, per skill, whether its author published changes since the
                                                 pinned commit, and which files changed (exit 1 when there are changes)
  python3 tools/third_party.py actualizar   downloads the changed files, pins the new commit in PROVENANCE.md
                                                 and README.md, and prints a summary for the CHANGELOG entry

Never runs on its own: it is used only when the creator asks whether there are updates (CLAUDE.md «Skills de
terceros»). Network access: GitHub's public API and raw files, without credentials.
"""
import json
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TERCEROS = ROOT / "plugins" / "profe-nakama" / "third-party-skills"
UA = {"User-Agent": "profe-nakama-maintenance (https://github.com/DonSivi/skill-profe-nakama)"}

# folder -> (owner/repo, path of the skill inside that repository, files that were copied)
FUENTES = {
    "frontend-design": ("anthropics/skills", "skills/frontend-design", ["SKILL.md", "LICENSE.txt"]),
    "data-storytelling-slides": ("deepakp999/data-storytelling-slides", "",
                                 ["SKILL.md", "LICENSE", "references/advanced-visuals.md",
                                  "references/design-system.md", "references/themes.md"]),
}


def fetch(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return r.read()


def pinned(folder):
    """The commit currently pinned in the folder's PROVENANCE.md."""
    text = (TERCEROS / folder / "PROVENANCE.md").read_text(encoding="utf-8")
    m = re.search(r"Commit: `([0-9a-f]{40})`", text)
    if not m:
        sys.exit(f"No se encontró el commit fijado en {folder}/PROVENANCE.md")
    return m.group(1)


def latest(repo, path, get=fetch):
    """(sha, date, message) of the newest commit that touched the skill's path on the default branch."""
    url = f"https://api.github.com/repos/{repo}/commits?per_page=1" + (f"&path={path}" if path else "")
    c = json.loads(get(url))[0]
    return c["sha"], c["commit"]["committer"]["date"][:10], c["commit"]["message"].split("\n")[0]


def raw(repo, sha, path, name, get=fetch):
    return get(f"https://raw.githubusercontent.com/{repo}/{sha}/{(path + '/') if path else ''}{name}")


def revisar(get=fetch):
    """{folder: {"fijado", "ultimo", "fecha", "mensaje", "cambiados": [files]}} — only folders with changes."""
    out = {}
    for folder, (repo, path, files) in FUENTES.items():
        old = pinned(folder)
        sha, date, msg = latest(repo, path, get)
        if sha == old:
            continue
        changed = [f for f in files if raw(repo, sha, path, f, get) != (TERCEROS / folder / f).read_bytes()]
        if not changed:   # a newer commit, but the copied files are byte-identical: nothing to update
            continue
        out[folder] = dict(fijado=old, ultimo=sha, fecha=date, mensaje=msg, cambiados=changed)
    return out


def actualizar(get=fetch):
    changes = revisar(get)
    for folder, ch in changes.items():
        repo, path, _ = FUENTES[folder]
        for f in ch["cambiados"]:
            (TERCEROS / folder / f).write_bytes(raw(repo, ch["ultimo"], path, f, get))
        for doc in (TERCEROS / folder / "PROVENANCE.md", TERCEROS / "README.md"):
            doc.write_text(doc.read_text(encoding="utf-8").replace(ch["fijado"], ch["ultimo"]), encoding="utf-8")
    return changes


def main(argv):
    if argv[:1] not in (["revisar"], ["actualizar"]):
        print(__doc__.split("\n\n")[1]); return 2
    changes = (revisar if argv[0] == "revisar" else actualizar)()
    if not changes:
        print("Sin cambios: las skills de terceros están al día.")
        return 0
    for folder, ch in changes.items():
        files = ", ".join(ch["cambiados"])
        print(f"{folder}: nueva versión del {ch['fecha']} ({ch['ultimo'][:7]}, «{ch['mensaje']}»); archivos: {files}")
    return 1 if argv[0] == "revisar" else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
