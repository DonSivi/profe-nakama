"""«Nakama.txt»: the one visible file that carries a job's progress with its material folder (creator, notas 92-103).

A teacher who copies the material folder to a USB drive or the cloud and opens it on another computer must be able to
go on with the same job. The topic's hidden folder (~/.profe-nakama/topics/<Tema>/) stays on the first computer, so
the material folder carries one visible file, «Nakama.txt», instead of hidden markers or copies (nota 92: «yo no
quiero generarle archivos ocultos o copias asquerosas en una carpeta del usuario»). Its first line asks the teacher
not to delete or change it; below it, one text block holds the job id, its title, when it was saved and a compressed
copy of what the documents cannot give back: the tracker, the manifest, the topic preferences, book.md, the specs, the
presentation's design and scripts, image credits, chopper's saved reviews (diagnoses/), the icons the job uses
(icons/: the job keeps its own copy of each icon) and the fonts the deck is measured and embedded with (fonts/, byte for
byte, whatever their weight): so the material can be rebuilt on another computer, or after the hidden folder was lost or
never copied (group 9 part 3). Downloaded photos are not carried: they travel inside the delivered deck, and images/
carries only the credit index, the teacher's marks and placed.json (the fingerprints of the pictures the plugin
placed, so another computer tells them from the teacher's); a photo whose file is missing is searched again. Previews,
candidates, drafts, approved copies, caches and .bak/.tmp files are rebuilt, so they are left out. A font restore refuses (not a font, or one a deck may not
embed: font_files.refusal) is not written.

Format (UTF-8, «\\n» line ends; a copy saved with «\\r\\n» still reads):
  Este archivo guarda el avance de su material. No lo borre ni lo modifique.
  <blank line>
  -----BEGIN PROFE-NAKAMA-----
  format: 1
  id: <topic id>
  topic: <unit title>
  saved: <UTC time of the content, ISO 8601>
  sha256: <hash of the archive>
  <blank line>
  <the archive (deterministic zip), base64, 76 characters per line>
  -----END PROFE-NAKAMA-----

A second block may follow the first (grupo 9): the teacher's general preference lines that carry a mark this material
uses, and the lines the teacher removed or refused («-----BEGIN PROFE-NAKAMA-PREFERENCES-----», a hash line, a blank line
and the lines as base64 JSON). It is outside the compressed copy, the «kept» and «newer» comparisons and the saved time:
a changed line rewrites the file but not the block above, and an older plugin reads the file as before. Its lines are
offered to the teacher on a computer that lacks them (preferences.py import). The teacher's identity (identity.json and
the crest copy) travels inside the compressed copy like every other file of the hidden folder; no profile travels.

Usage:
  pn nakama.py save <material folder>     write «Nakama.txt» from the topic's hidden folder
  pn nakama.py save --hook                the Stop hook: reads {"cwd": …} from stdin; silent; never fails
  pn nakama.py restore <material folder>  rebuild the hidden folder from «Nakama.txt», with the same id
Each command prints one JSON line with «status»:
  save: created, updated, kept (nothing changed: the file is not rewritten), newer («Nakama.txt» holds newer work
        from another computer: it is never overwritten; restore brings it in), unknown (no hidden folder here);
  restore: restored, kept (the hidden folder already holds it), newer (the local hidden folder is newer: nothing
        changes), damaged (the block was changed or cut: nothing changes; fall back to the stamps), missing.
Exit 0, except restore with damaged or missing (1).
"""
import base64
import hashlib
import io
import json
import os
import struct
import sys
import time
import unicodedata
import zipfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

NAME = "Nakama.txt"
FIRST_LINE = "Este archivo guarda el avance de su material. No lo borre ni lo modifique."
BEGIN, END = "-----BEGIN PROFE-NAKAMA-----", "-----END PROFE-NAKAMA-----"
FORMAT = "1"
LEGACY = ".profe-nakama"   # the hidden marker of versions before «Nakama»
RECORD = "topic.json"
# The teacher's global preference lines this material needs travel in a second block, after the first one: outside the
# compressed copy, the «kept» and «newer» comparisons and the saved time (an older plugin reads the file as before).
BEGIN_PREFS, END_PREFS = "-----BEGIN PROFE-NAKAMA-PREFERENCES-----", "-----END PROFE-NAKAMA-PREFERENCES-----"
MARKS = {"antología": "antología", "resumen": "resumen", "cuestionarios": "cuestionario", "practicas": "práctica",
         "presentaciones": "presentación", "proyecto": "proyecto", "examen": "examen", "planeamiento": "planeamiento"}
# Rebuilt or downloaded again whenever needed: never carried, wherever they are...
SKIP_DIRS = {"fonts", "icons", "previews", "candidates", "drafts", "approved", "backups", "__pycache__"}
# ...except these folders of the hidden folder itself (top level only): they are carried, and restore refills the files
# of them a local folder lacks. A folder of the same name nested elsewhere (presentation/icons) keeps the rule above.
CARRIED_TOP = {"icons", "fonts"}
FONT_SUFFIXES = {".ttf", ".otf", ".ttc"}
SKIP_SUFFIXES = {".bak", ".tmp", ".pyc"}
SYSTEM = {".DS_Store", "Thumbs.db", "desktop.ini"}
TEXT = {".json", ".md", ".txt", ".csv"}   # inside images/ only the credit indexes travel, never the photos
WRAP = 76
FIXED_TIME = (1980, 1, 1, 0, 0, 0)


class Damaged(Exception):
    """The block was changed or cut: it cannot be read back."""


def carried(hidden):
    """(archive name, path) of every file of the hidden folder that «Nakama.txt» carries, sorted."""
    hidden = Path(hidden)
    out = []
    for path in hidden.rglob("*"):
        rel = path.relative_to(hidden)
        if not path.is_file() or path.is_symlink() or path.name in SYSTEM or path.name.startswith("~$"):
            continue
        inner = rel.parts[1:-1] if rel.parts[0] in CARRIED_TOP else rel.parts[:-1]
        if any(part in SKIP_DIRS for part in inner) or path.suffix.lower() in SKIP_SUFFIXES:
            continue
        if rel.parts[0] == "images" and path.suffix.lower() not in TEXT:
            continue
        out.append((unicodedata.normalize("NFC", rel.as_posix()), path))
    return sorted(out)


def archive(hidden):
    """The deterministic zip of what travels: the same files give the same bytes."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name, path in carried(hidden):
            data = path.read_bytes()
            if name == RECORD:   # the folder's place is this computer's, never carried
                record = json.loads(data.decode("utf-8"))
                data = json.dumps({k: v for k, v in record.items() if k != "folder"}, ensure_ascii=False,
                                  indent=2).encode("utf-8")
            info = zipfile.ZipInfo(name, FIXED_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            z.writestr(info, data)
    return buf.getvalue()


def local_time(hidden):
    """When the hidden folder's carried content last changed (topic.json is left out: finding the folder rewrites it)."""
    return max((p.stat().st_mtime for n, p in carried(hidden) if n != RECORD), default=0.0)


def stamp_time(t):
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def parse_time(text):
    return datetime.strptime(text, "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=timezone.utc).timestamp()


def _lines(folder):
    try:
        return (Path(folder) / NAME).read_text(encoding="utf-8-sig").splitlines()
    except (OSError, UnicodeDecodeError):
        return None


def header(folder):
    """{'id', 'topic', 'saved'} from the block's header, or None when there is no readable block."""
    lines = _lines(folder)
    if not lines:
        return None
    lines = [l.strip() for l in lines]
    if BEGIN not in lines:
        return None
    fields = {}
    for line in lines[lines.index(BEGIN) + 1:]:
        if not line:
            break
        key, sep, value = line.partition(":")
        if sep:
            fields[key.strip()] = value.strip()
    if not fields.get("id") or not fields.get("topic"):
        return None
    return {"id": fields["id"], "topic": fields["topic"], "saved": fields.get("saved"), "sha256": fields.get("sha256")}


def read(folder):
    """(header, archive bytes) of a whole, unchanged block; None without a block; Damaged when it was changed."""
    head = header(folder)
    if head is None:
        return None
    lines = [l.strip() for l in _lines(folder)]
    if END not in lines:
        # invariant: caught by the callers of read: a changed Nakama.txt block is reported as damaged, never a stop
        raise Damaged("sin final")
    start = lines.index(BEGIN) + 1
    body = lines[start:lines.index(END)]
    try:
        blank = body.index("")
        data = base64.b64decode("".join(body[blank + 1:]), validate=True)
        saved = parse_time(head["saved"])
    except (ValueError, TypeError) as e:
        # invariant: caught by the callers of read: a changed Nakama.txt block is reported as damaged, never a stop
        raise Damaged(str(e))
    if hashlib.sha256(data).hexdigest() != head["sha256"]:
        # invariant: caught by the callers of read: a changed Nakama.txt block is reported as damaged, never a stop
        raise Damaged("sha256")
    head["saved_at"] = saved
    return head, data


def render(topic_id, title, saved, data):
    b64 = base64.b64encode(data).decode("ascii")
    body = "\n".join(b64[i:i + WRAP] for i in range(0, len(b64), WRAP))
    return (f"{FIRST_LINE}\n\n{BEGIN}\nformat: {FORMAT}\nid: {topic_id}\ntopic: {title}\nsaved: {stamp_time(saved)}\n"
            f"sha256: {hashlib.sha256(data).hexdigest()}\n\n{body}\n{END}\n")


def used_marks(folder):
    """The preference marks the material uses: «todos», the mark of each deliverable folder that holds a file, and
    «word» when any of them is a Word document."""
    marks = {"todos"}
    for sub in Path(folder).iterdir() if Path(folder).is_dir() else []:
        mark = MARKS.get(unicodedata.normalize("NFC", sub.name))
        if mark and sub.is_dir() and any(f.is_file() and not f.name.startswith(("~$", ".")) for f in sub.rglob("*")):
            marks.add(mark)
            if mark != "presentación":
                marks.add("word")
    return marks


def render_preferences(block):
    data = json.dumps({"lines": block["lines"], "removed": block["removed"]}, ensure_ascii=False, sort_keys=True).encode()
    b64 = base64.b64encode(data).decode("ascii")
    body = "\n".join(b64[i:i + WRAP] for i in range(0, len(b64), WRAP))
    return f"\n{BEGIN_PREFS}\nsha256: {hashlib.sha256(data).hexdigest()}\n\n{body}\n{END_PREFS}\n"


def preferences_block(folder):
    """{'lines', 'removed'} of the preference block of «Nakama.txt», or None when it has none or it was changed."""
    lines = _lines(folder)
    if not lines:
        return None
    lines = [l.strip() for l in lines]
    if BEGIN_PREFS not in lines or END_PREFS not in lines:
        return None
    body = lines[lines.index(BEGIN_PREFS) + 1:lines.index(END_PREFS)]
    try:
        blank = body.index("")
        want = body[0].partition(":")[2].strip()
        data = base64.b64decode("".join(body[blank + 1:]), validate=True)
        if hashlib.sha256(data).hexdigest() != want:
            return None
        found = json.loads(data.decode("utf-8"))
        return {"lines": [str(l) for l in found["lines"]], "removed": [str(l) for l in found["removed"]]}
    except (ValueError, TypeError, KeyError, IndexError):
        return None


def write_atomic(path, text):
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        tmp.write_bytes(text.encode("utf-8"))
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            tmp.unlink()


def legacy_id(folder):
    try:
        return json.loads((Path(folder) / LEGACY).read_text(encoding="utf-8")).get("id")
    except (OSError, ValueError, AttributeError):
        return None


def drop_legacy(folder):
    """Remove the old hidden marker once «Nakama.txt» holds the link (S2: no hidden files in the teacher's folder)."""
    path = Path(folder) / LEGACY
    try:
        if path.is_file():
            if os.name == "nt":
                import subprocess
                subprocess.run(["attrib", "-h", "-r", str(path)], capture_output=True)
            path.unlink()
    except OSError:
        pass


def hidden_of(folder):
    """The topic's hidden folder on this computer: by the id in «Nakama.txt», the old marker, or the recorded place."""
    import topic
    head = header(folder)
    for topic_id in (head and head["id"], legacy_id(folder)):
        hidden = topic.hidden_for(topic_id) if topic_id else None
        if hidden:
            return hidden
    here = Path(folder).resolve()
    return next((d for d, r in topic.records() if r.get("folder") and Path(r["folder"]) == here), None)


def save(folder, hidden=None):
    folder = Path(folder)
    hidden = Path(hidden) if hidden else hidden_of(folder)
    if not hidden or not (hidden / RECORD).is_file():
        return {"status": "unknown"}
    record = json.loads((hidden / RECORD).read_text(encoding="utf-8"))
    try:
        import identity
        identity.clean_specs(hidden)   # no folder of this computer travels in a spec (group 9 part 2a)
    except Exception:
        pass   # a spec that cannot be cleaned stays as it is: the job is saved all the same
    path = folder / NAME
    existed = path.is_file()
    try:
        old = read(folder) if existed else None
    except Damaged:
        old = None
    if old and old[0]["id"] == record["id"]:
        # the fonts and icons the hidden folder lost come back from the block this save replaces: a save before any
        # restore (the Stop hook) never drops the copy that travels
        refill(hidden, _block_files(old[1]), old[0]["saved_at"])
    data = archive(hidden)
    saved = time.time()
    if old and old[0]["id"] == record["id"]:
        if old[1] == data:
            saved = old[0]["saved_at"]   # same content: the same block, byte for byte
        elif old[0]["saved_at"] > local_time(hidden):
            return {"status": "newer", "id": record["id"]}
    text = render(record["id"], record["topic"], saved, data)
    try:
        import preferences
        block = preferences.travelling(folder)
    except Exception:
        block = None   # the lines are a convenience: the job is saved without them
    if block:
        text += render_preferences(block)
    try:
        current = path.read_bytes().decode("utf-8") if existed else None
    except (OSError, UnicodeDecodeError):
        current = None
    if current == text:
        status = "kept"
    else:
        write_atomic(path, text)
        status = "updated" if existed else "created"
    drop_legacy(folder)
    return {"status": status, "id": record["id"], "file": str(path)}


def _safe_name(name):
    p = PurePosixPath(name)
    return not (p.is_absolute() or ".." in p.parts or "\\" in name or ":" in name or not p.parts)


def _font_ok(content):
    """Whether the bytes are a font a deck may use: they parse, at least one face (a collection holds several) passes
    font_files.refusal, and FreeType, which measures with it, opens it. Never raises."""
    import font_files
    try:
        from PIL import ImageFont
        for index in range(len(font_files.offsets(content))):
            face = font_files.face_from(content, index)
            if font_files.refusal(face) is None:
                ImageFont.truetype(io.BytesIO(face), 10)
                return True
    except (struct.error, ValueError, KeyError, IndexError, OverflowError, OSError):
        pass       # bytes that are no font: refused like any other font that cannot be used
    return False


def _acceptable(name, content):
    """Whether a file of a carried folder may be written back: a font only when it can be used (F11.4: the file may
    come from another teacher's Nakama.txt); any other file as it is."""
    if PurePosixPath(name).parts[0] == "fonts" and PurePosixPath(name).suffix.lower() in FONT_SUFFIXES:
        return _font_ok(content)
    return True


def _block_files(data):
    """{name: bytes} of a block's archive, {} when it cannot be read or a name is not safe."""
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
        names = z.namelist()
        if not all(_safe_name(n) for n in names):
            return {}
        return {n: z.read(n) for n in names if not n.endswith("/")}
    except (zipfile.BadZipFile, OSError, ValueError):
        return {}


def refill(hidden, files, saved_at):
    """Writes the files of the CARRIED_TOP folders that the hidden folder lacks, from the files of a Nakama.txt block:
    never overwriting one, never any other folder (a file deleted on purpose elsewhere stays deleted), with the time the
    block was saved like every file restore writes."""
    hidden = Path(hidden)
    root = hidden.resolve()
    for name, content in files.items():
        parts = PurePosixPath(name).parts
        if len(parts) < 2 or parts[0] not in CARRIED_TOP or not _acceptable(name, content):
            continue
        target = hidden / name
        if target.exists() or target.is_symlink() or root not in target.resolve().parents:
            continue
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
            os.utime(target, (saved_at, saved_at))
        except OSError:
            continue      # a file where a folder should be, or a folder that cannot be written: that file stays out


def restore(folder):
    """Rebuild the topic's hidden folder from «Nakama.txt», keeping its id; a newer local folder always wins."""
    import topic
    folder = Path(folder)
    try:
        found = read(folder)
    except Damaged:
        return {"status": "damaged"}
    if found is None:
        return {"status": "damaged"} if (folder / NAME).is_file() else {"status": "missing"}
    head, data = found
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
        names = z.namelist()
        if not all(_safe_name(n) for n in names):
            return {"status": "damaged"}
        files = {n: z.read(n) for n in names if not n.endswith("/")}
    except (zipfile.BadZipFile, OSError, ValueError):
        return {"status": "damaged"}
    hidden = topic.hidden_for(head["id"])
    out = {"id": head["id"], "topic": head["topic"]}
    if hidden:
        if archive(hidden) == data:
            refill(hidden, files, head["saved_at"])
            return dict(out, status="kept", hidden=str(hidden))
        if head["saved_at"] <= local_time(hidden):
            refill(hidden, files, head["saved_at"])
            return dict(out, status="newer", hidden=str(hidden))
        record = json.loads((hidden / RECORD).read_text(encoding="utf-8"))
    else:
        base = topic.folder_name(head["topic"])
        hidden, n = topic.topics() / base, 1
        while hidden.exists():
            n += 1
            hidden = topic.topics() / f"{base} ({n})"
        record = {}
    hidden.mkdir(parents=True, exist_ok=True)
    root = hidden.resolve()
    for name, content in files.items():
        target = hidden / name
        if root not in target.resolve().parents or (name.split("/")[0] in CARRIED_TOP
                                                    and not _acceptable(name, content)):
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
        os.utime(target, (head["saved_at"], head["saved_at"]))
    carried_record = json.loads(files.get(RECORD, b"{}").decode("utf-8") or "{}")
    record.update({k: v for k, v in carried_record.items() if k != "folder"})
    record.update({"id": head["id"], "topic": head["topic"], "folder": str(folder.resolve())})
    (hidden / RECORD).write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    return dict(out, status="restored", hidden=str(hidden))


def material_of(cwd):
    """The material folder holding cwd (cwd or a folder above it) whose job this computer knows, or None."""
    import topic
    home = Path.home().resolve()
    known = {Path(r["folder"]) for _, r in topic.records() if r.get("folder")}
    for folder in [cwd, *cwd.parents]:
        if folder == home or folder == Path(folder.anchor):
            return None
        if header(folder) or (folder / LEGACY).is_file() or folder in known:
            return folder
    return None


def hook():
    """Stop hook: keep «Nakama.txt» current, and write it again if the teacher deleted it (S6). Silent."""
    try:
        data = json.loads(sys.stdin.read() or "{}")
        folder = material_of(Path(data.get("cwd") or os.getcwd()).resolve())
        if folder and hidden_of(folder):
            save(folder)
    except Exception:
        pass
    return 0


def main(argv):
    if argv == ["save", "--hook"]:
        return hook()
    if len(argv) == 2 and argv[0] in ("save", "restore"):
        result = (save if argv[0] == "save" else restore)(argv[1])
        print(json.dumps(result, ensure_ascii=False))
        return 1 if result["status"] in ("damaged", "missing") else 0
    print(__doc__.split("Usage:\n")[1].split("Each command")[0].rstrip())
    return 64


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
