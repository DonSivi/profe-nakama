"""kuma's sweep: what profe-nakama leaves on the teacher's computer that no longer serves (creator, 2026-10-17).

Never touched: the material folder (the deliverables, «Nakama.txt» and the old hidden marker, which topic.py
migrates), the teacher's preferences, and each topic's work files (book.md, specs, fonts, downloaded
images, manifest, diagnoses), which later stages and changes after delivery still need.

Two kinds of leftovers, both removed without a question (K2, creator, 2026-11-08):
- per topic: temporary files that are always rebuilt when needed (slide previews, photo-search contact sheets and
  candidates, Python caches, .bak and .tmp files), and what no rule names at the top of the hidden folder (catalog.py
  --extras), which always goes to the Trash. luffy has kuma remove them after every stage the teacher approves
  (clean-safe); only kuma deletes (creator, nota 79).
- general, only when the teacher asks for the cleaning: a backup whose document no longer exists, a topic whose
  material folder is not found (its «Nakama.txt» rebuilds it when the folder comes back), the copies of a topic with no
  changes for 30 days, and leftovers of older versions (remove).
When the teacher asks for the cleaning, everything goes to the system Trash (--trash), so it can be recovered,
and kuma reports how many files it removed and how much space it freed.

Usage:
  pn cleanup.py review [--topic <hidden topic folder>] [--data <plugin data folder>] [--json]
  pn cleanup.py clean-safe [--trash] <hidden topic folder>
  pn cleanup.py remove [--trash] [--data <plugin data folder>] <path> [<path> …]   only paths the review offered
clean-safe and remove print one JSON line: {"files": <files removed>, "bytes": <space freed>, "trash": true|false}.
"""
import json
import os
import shutil
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import backup  # noqa: E402
import topic  # noqa: E402
import trash  # noqa: E402

SAFE_DIRS = {"previews", "candidates", "drafts", "__pycache__"}   # drafts: the delivery gate already copied them
SAFE_SUFFIXES = {".bak", ".tmp", ".pyc"}
DOCUMENTS = {".docx", ".pptx", ".xlsx", ".pdf", ".doc", ".ppt", ".xls"}   # never swept as extras (review, S4)
ABANDONED_DAYS = 30   # a topic without changes for this long counts as abandoned (creator, 2026-11-02)
LEGACY = ["trabajos", "respaldos", "icons"]   # folders of earlier versions (icons: the shared icon cache, unused since
#                                                the icon sets ship inside the plugin)


class NotOffered(Exception):
    """A path the review did not offer: kuma never removes it."""


def size(path):
    path = Path(path)
    if path.is_file() or path.is_symlink():
        return path.lstat().st_size
    return sum(f.lstat().st_size for f in path.rglob("*") if f.is_file() or f.is_symlink())


def count(path):
    """Files (and links) the item holds."""
    path = Path(path)
    if path.is_file() or path.is_symlink():
        return 1
    return sum(1 for f in path.rglob("*") if f.is_file() or f.is_symlink())


def item(path, kind, safe, topic_dir=None):
    out = {"path": str(path), "kind": kind, "safe": safe, "size": size(path)}
    if topic_dir:
        out["topic_dir"] = str(topic_dir)
    return out


def plain(path):
    """Absolute and normalized, without following a final symlink (removing a link never removes its target)."""
    return Path(os.path.abspath(path))


def check_topic_dir(topic_dir):
    """Only a hidden topic folder, directly under ~/.profe-nakama/topics/, may be swept."""
    path = Path(topic_dir)
    if path.is_symlink() or not path.is_dir() or path.resolve().parent != topic.topics().resolve():
        # invariant: caught in main: kuma is called only with a topic's hidden folder; the message names the wrong one
        raise NotOffered(f"{topic_dir} no es una carpeta oculta de un tema")
    return path


def extra_items(topic_dir):
    """What no rule names at the top of the hidden topic folder (catalog.py, the same list luffy checks after every
    result). Only kuma removes them (creator, nota 79: «el borrado solo debería ser efectuado por Kuma»), always to the
    Trash: since no rule names them, they are never deleted for good."""
    import catalog
    out = []
    for e in sorted(Path(topic_dir).iterdir()):
        if e.name in catalog.SYSTEM or e.name == catalog.NAKAMA:
            continue
        if e.suffix.lower() in DOCUMENTS or (e.is_dir() and not e.is_symlink() and
                                              any(f.suffix.lower() in DOCUMENTS for f in e.rglob("*"))):
            continue   # a document (or a folder holding one) is never swept: it may be a delivered one moved here
        if (e.is_dir() and not e.is_symlink() and e.name not in catalog.HIDDEN_DIRS) or \
                ((e.is_file() or e.is_symlink()) and e.name not in catalog.HIDDEN_FILES):
            out.append(dict(item(e, "archivos que ninguna regla pide", True, topic_dir), extra=True))
    return out


def safe_items(topic_dir):
    """Temporary files inside one hidden topic folder, and what no rule names at its top."""
    topic_dir = check_topic_dir(topic_dir)
    out = extra_items(topic_dir)
    extras = {Path(i["path"]) for i in out}
    for path in sorted(topic_dir.rglob("*")):
        if any(parent in extras for parent in [path, *path.parents]):
            continue   # already covered as an extra
        if any(parent.name in SAFE_DIRS for parent in path.parents if topic_dir in parent.parents):
            continue   # already covered by its folder
        if path.is_dir() and path.name in SAFE_DIRS:
            out.append(item(path, {"previews": "vistas previas", "candidates": "búsquedas de fotos", "drafts": "borradores ya entregados",
                                   "__pycache__": "archivos temporales"}[path.name], True, topic_dir))
        elif path.is_file() and path.suffix in SAFE_SUFFIXES:
            out.append(item(path, "archivos temporales", True, topic_dir))
    return out


def last_change(hidden, folder):
    """When the topic last changed: the newest file in its hidden folder or its material folder."""
    times = [f.stat().st_mtime for base in (Path(hidden), Path(folder)) for f in base.rglob("*") if f.is_file()]
    return max(times, default=0)


def general_items(data_dir=None):
    """Leftovers outside the topics' temporary files; safe too (K2): kuma removes them without asking."""
    out, home = [], topic.home()
    for slot in sorted(p for p in (home / "backups").glob("*") if p.is_dir()):
        origin = slot / backup.ORIGIN
        if not origin.exists():
            out.append(item(slot, "respaldo de una versión anterior del plugin", True))
        elif not Path(origin.read_text(encoding="utf-8").strip()).exists():
            out.append(item(slot, "respaldo de un documento que ya no existe", True))
    for hidden, record in topic.records():
        if not Path(record.get("folder", "")).exists():
            out.append(dict(item(hidden, "tema cuya carpeta de material no se encuentra", True), topic=record.get("topic")))
        elif (hidden / "approved").is_dir() and last_change(hidden, record["folder"]) < time.time() - ABANDONED_DAYS * 86400:
            # The copies of the Antología and the presentation of a topic left half done (creator, 2026-11-02).
            out.append(dict(item(hidden / "approved", f"copias de un tema sin cambios hace más de {ABANDONED_DAYS} días",
                                 True), topic=record.get("topic")))
    for name in LEGACY:
        if (home / name).exists():
            out.append(item(home / name, "carpeta de una versión anterior del plugin", True))
    for path in sorted(home.glob("*")):
        if path.is_file() and path.suffix in {".py", ".bak", ".tmp"}:
            out.append(item(path, "archivo suelto de una versión anterior del plugin", True))
    if data_dir and (Path(data_dir) / "deps").exists():
        out.append(item(Path(data_dir) / "deps", "componentes de Python de una versión anterior", True))
    return out


def review(topic_dir=None, data_dir=None):
    dirs = [Path(topic_dir)] if topic_dir else [d for d, _ in topic.records()]
    out = [i for d in dirs for i in safe_items(d)]
    return out + general_items(data_dir)


def delete(path, to_trash=False):
    path = Path(path)
    if to_trash:
        trash.to_trash(path)
    elif path.is_dir() and not path.is_symlink():
        shutil.rmtree(path)
    elif not path.exists() and not path.is_symlink():
        return
    else:
        path.unlink()


def sent(path, to_trash):
    """Delete one item; False when the Trash refused it. A refused item stays where it was and is never deleted for
    good: the next cleaning offers it again (creator, 2026-11-08, K4)."""
    try:
        delete(path, to_trash)
    except trash.TrashError:
        return False
    return True


def clean_safe(topic_dir, to_trash=False):
    """Remove the temporary files of one topic; returns {"files", "bytes", "trash"} of what really went."""
    result = {"files": 0, "bytes": 0, "trash": to_trash}
    for i in safe_items(topic_dir):
        files = count(i["path"])
        if sent(i["path"], to_trash or i.get("extra", False)):
            result["files"] += files
            result["bytes"] += i["size"]
    return result


def remove(paths, data_dir=None, to_trash=False):
    """Remove leftovers; every path must be one the review offers right now (never the material folder)."""
    offered = {plain(i["path"]) for i in review(data_dir=data_dir)}
    wanted = [plain(p) for p in paths]
    missing = [str(p) for p in wanted if p not in offered]
    if missing:
        # invariant: caught in main: kuma removes only what review offered; the message lists the rest
        raise NotOffered(", ".join(missing))
    result = {"files": 0, "bytes": 0, "trash": to_trash}
    for p in wanted:
        files, space = count(p), size(p)
        if sent(p, to_trash):
            result["files"] += files
            result["bytes"] += space
    return result


def mb(n):
    return f"{n / 1_000_000:.1f} MB".replace(".", ",")


def main(argv):
    if argv[:1] == ["review"]:
        opts = dict(zip(argv[1::2], argv[2::2]))
        items = review(opts.get("--topic"), opts.get("--data"))
        if "--json" in argv:
            print(json.dumps(items, ensure_ascii=False, indent=2))
        else:
            for i in items:
                print(f"{mb(i['size'])}\t{i['kind']}\t{i['path']}")
            print(f"Total: {mb(sum(i['size'] for i in items))}")
        return 0
    use_trash = "--trash" in argv
    argv = [a for a in argv if a != "--trash"]
    if len(argv) == 2 and argv[0] == "clean-safe":
        try:
            print(json.dumps(clean_safe(argv[1], use_trash)))
        except NotOffered as e:
            print(f"No se borró nada: {e}")
            return 3
        return 0
    if len(argv) >= 2 and argv[0] == "remove":
        data, paths = (argv[2], argv[3:]) if argv[1] == "--data" else (None, argv[1:])
        try:
            print(json.dumps(remove(paths, data, use_trash)))
        except NotOffered as e:
            print(f"No se borró nada: kuma no ofreció {e}")
            return 3
        return 0
    print(__doc__.split("\n\n")[3])
    return 64


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
