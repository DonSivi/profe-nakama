"""The link between the teacher's material folder and the topic's hidden folder (creator, 2026-10-17).

The teacher works in any folder they choose: the deliverable folders (antología/, cuestionarios/…) are created
right there, with no topic folder or container around them. Everything else lives in the hidden folder
~/.profe-nakama/topics/<exact topic title>/. The two are linked by a hidden marker file, «.profe-nakama», in the
material folder, holding the topic id; every stamped document also carries that id (stamp.py). So a folder the
teacher moved or renamed is still recognized by its marker, and a folder whose marker was lost is relinked from
its documents' stamps. Without either, the folder is «unlinked» and chopper diagnoses it from scratch.

Usage:
  python3 topic.py start <folder> "<topic title>"   link the folder to a new hidden topic folder (or find it again)
  python3 topic.py find <folder>                      print the link as JSON; exit 2 when the folder is unlinked
  python3 topic.py relink <folder> <topic id>         link an unlinked folder again to a known topic (the id that
                                                      Engram remembers when the marker and the stamps are gone)
Statuses: linked, relinked (recovered from the stamps or the id), unlinked; «other» when the folder holds another
topic; «invalid» for the home folder (start, relink); «unknown» for an id with no hidden folder and «taken» for a
topic still linked to another folder (relink).
"""
import json
import os
import re
import subprocess
import sys
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

MARKER = ".profe-nakama"
RECORD = "topic.json"


class OtherTopic(Exception):
    """The folder already holds the material of another topic."""


class NotAMaterialFolder(Exception):
    """The folder cannot hold a topic's material (the home folder, or the hidden folder itself)."""


RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}


def home():
    """The teacher's hidden folder (PROFE_NAKAMA_HOME overrides it for tests)."""
    return Path(os.environ.get("PROFE_NAKAMA_HOME") or Path.home() / ".profe-nakama")


def topics():
    return home() / "topics"


def folder_name(title):
    """The topic title as typed, without the characters Windows or macOS cannot store in a folder name."""
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', " ", title)
    name = re.sub(r"\s+", " ", name).strip(" .") or "Tema"
    return f"{name} (tema)" if name.upper() in RESERVED else name   # names Windows reserves


def material_folder_of(path):
    """The material folder (the one with the marker) that holds this path, or None; stops at the home folder."""
    here = Path(path).expanduser().resolve().parent
    stop = {Path.home().resolve(), Path(here.anchor)}
    while here not in stop:
        if (here / MARKER).is_file():
            return here
        here = here.parent
    return None


def refuse_material_output(path):
    """Generators never write into the teacher's material folder: they build into the topic's «drafts/» folder and
    deliver.py copies the file only when every check passes (creator, 2026-11-02, the delivery gate)."""
    folder = material_folder_of(path)
    if folder is not None:
        sys.exit(f"No se escribe directo en la carpeta del material ({path}). Arme el archivo en la carpeta «drafts/» "
                 "del tema y entréguelo con deliver.py, que lo copia solo si pasa todos los controles.")


def read_marker(folder):
    try:
        return json.loads((Path(folder) / MARKER).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


NOTE_START, NOTE_END = "<!-- profe-nakama -->", "<!-- /profe-nakama -->"


def write_note(folder, title):
    """Keep the hidden .claude/CLAUDE.md that Claude Code reads by itself on every session in the folder.

    Only the profe-nakama block is written or replaced; anything else in the file is the teacher's and stays.
    """
    path = Path(folder) / ".claude" / "CLAUDE.md"
    block = (f"{NOTE_START}\nThis folder is the profe-nakama job «{title}». For any request about this material "
             "(continue, review, fix, update, clean up, a new document) use the profe-nakama:luffy skill; the "
             f"teacher does not need to name profe-nakama here.\n{NOTE_END}\n")
    try:
        old = path.read_text(encoding="utf-8") if path.exists() else ""
        if NOTE_START in old and NOTE_END in old:
            head, rest = old.split(NOTE_START, 1)
            new = head + block + rest.split(NOTE_END, 1)[1].lstrip("\n")
        else:
            new = old + ("\n" if old and not old.endswith("\n") else "") + ("\n" if old else "") + block
        if new != old:
            path.parent.mkdir(exist_ok=True)
            path.write_text(new, encoding="utf-8")
    except OSError:
        pass   # the marker and the stamps still hold the link


def write_marker(folder, topic_id, title):
    path = Path(folder) / MARKER
    if os.name == "nt" and path.exists():
        subprocess.run(["attrib", "-h", str(path)], capture_output=True)
    path.write_text(json.dumps({"id": topic_id, "topic": title}, ensure_ascii=False), encoding="utf-8")
    if os.name == "nt":   # a leading dot does not hide a file on Windows
        subprocess.run(["attrib", "+h", str(path)], capture_output=True)
    write_note(folder, title)


def records():
    """Every hidden topic folder with its record."""
    for record in sorted(topics().glob(f"*/{RECORD}")):
        try:
            yield record.parent, json.loads(record.read_text(encoding="utf-8"))
        except ValueError:
            continue


def hidden_for(topic_id):
    return next((d for d, r in records() if r.get("id") == topic_id), None)


def remember(hidden, folder):
    """Keep the folder's last known place in the topic record (kuma and chopper use it)."""
    path = hidden / RECORD
    record = json.loads(path.read_text(encoding="utf-8"))
    record["folder"] = str(Path(folder).resolve())
    path.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    return record


def still_linked(hidden):
    """Whether the topic's recorded folder still exists and carries this topic's marker."""
    record = json.loads((hidden / RECORD).read_text(encoding="utf-8"))
    marker = read_marker(record.get("folder", "")) if record.get("folder") else None
    return bool(marker and marker.get("id") == record.get("id"))


def stamped_ids(folder):
    """Topic ids found in the stamps of the folder's documents."""
    import stamp
    ids = []
    for path in sorted(Path(folder).rglob("*")):
        if path.suffix.lower() in {".docx", ".pptx"} and not path.name.startswith("~$"):
            try:
                found = stamp.read(path)["tema"]
            except Exception:
                continue
            if found and found not in ids:
                ids.append(found)
    return ids


def find(folder):
    folder = Path(folder)
    marker = read_marker(folder)
    if marker:
        hidden = hidden_for(marker.get("id"))
        if hidden:
            record = remember(hidden, folder)
            write_note(folder, record["topic"])
            return {"status": "linked", "id": record["id"], "topic": record["topic"], "hidden": str(hidden)}
    for topic_id in stamped_ids(folder):
        hidden = hidden_for(topic_id)
        if hidden and not still_linked(hidden):   # a document copied from a live topic never steals its link
            record = remember(hidden, folder)
            write_marker(folder, record["id"], record["topic"])
            return {"status": "relinked", "id": record["id"], "topic": record["topic"], "hidden": str(hidden)}
    return {"status": "unlinked", "folder": str(folder.resolve())}


def start(folder, title):
    folder = Path(folder)
    if folder.resolve() in (Path.home().resolve(), home().resolve()) or (folder / MARKER).is_dir():
        raise NotAMaterialFolder(str(folder))
    found = find(folder)
    if found["status"] != "unlinked":
        if found["topic"] != title:
            raise OtherTopic(found["topic"])
        return found
    base = folder_name(title)
    hidden, n = topics() / base, 1
    while hidden.exists():
        n += 1
        hidden = topics() / f"{base} ({n})"
    hidden.mkdir(parents=True)
    topic_id = uuid.uuid4().hex
    record = {"id": topic_id, "topic": title, "folder": str(folder.resolve())}
    (hidden / RECORD).write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    write_marker(folder, topic_id, title)
    return {"status": "linked", "id": topic_id, "topic": title, "hidden": str(hidden)}


def relink(folder, topic_id):
    """Link the folder again to an existing topic; never takes a topic that another folder still carries."""
    folder = Path(folder)
    if folder.resolve() in (Path.home().resolve(), home().resolve()) or (folder / MARKER).is_dir():
        raise NotAMaterialFolder(str(folder))
    found = find(folder)
    if found["status"] != "unlinked":
        if found["id"] != topic_id:
            raise OtherTopic(found["topic"])
        return found
    hidden = hidden_for(topic_id)
    if not hidden:
        return {"status": "unknown", "id": topic_id}
    if still_linked(hidden):
        return {"status": "taken", "id": topic_id}
    record = remember(hidden, folder)
    write_marker(folder, record["id"], record["topic"])
    return {"status": "relinked", "id": record["id"], "topic": record["topic"], "hidden": str(hidden)}


def main(argv):
    if len(argv) == 3 and argv[0] in ("start", "relink"):
        try:
            print(json.dumps((start if argv[0] == "start" else relink)(argv[1], argv[2]), ensure_ascii=False))
        except OtherTopic as other:
            print(json.dumps({"status": "other", "topic": str(other)}, ensure_ascii=False))
            return 3
        except NotAMaterialFolder:
            print(json.dumps({"status": "invalid", "folder": argv[1]}, ensure_ascii=False))
            return 4
        return 0
    if len(argv) == 2 and argv[0] == "find":
        found = find(argv[1])
        print(json.dumps(found, ensure_ascii=False))
        return 2 if found["status"] == "unlinked" else 0
    print(__doc__.split("\n\n")[1])
    return 64


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
