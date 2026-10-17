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
Statuses: linked, relinked (recovered from the stamps), unlinked; «other» when the folder holds another topic.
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


def home():
    """The teacher's hidden folder (PROFE_NAKAMA_HOME overrides it for tests)."""
    return Path(os.environ.get("PROFE_NAKAMA_HOME") or Path.home() / ".profe-nakama")


def topics():
    return home() / "topics"


def folder_name(title):
    """The topic title as typed, without the characters Windows or macOS cannot store in a folder name."""
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', " ", title)
    return re.sub(r"\s+", " ", name).strip(" .") or "Tema"


def read_marker(folder):
    try:
        return json.loads((Path(folder) / MARKER).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def write_marker(folder, topic_id, title):
    path = Path(folder) / MARKER
    if os.name == "nt" and path.exists():
        subprocess.run(["attrib", "-h", str(path)], capture_output=True)
    path.write_text(json.dumps({"id": topic_id, "topic": title}, ensure_ascii=False), encoding="utf-8")
    if os.name == "nt":   # a leading dot does not hide a file on Windows
        subprocess.run(["attrib", "+h", str(path)], capture_output=True)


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


def stamped_ids(folder):
    """Topic ids found in the stamps of the folder's documents."""
    import stamp
    ids = []
    for path in sorted(Path(folder).rglob("*")):
        if path.suffix.lower() in {".docx", ".pptx"} and not path.name.startswith("~$"):
            try:
                found = stamp.leer(path)["tema"]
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
            return {"status": "linked", "id": record["id"], "topic": record["topic"], "hidden": str(hidden)}
    for topic_id in stamped_ids(folder):
        hidden = hidden_for(topic_id)
        if hidden:
            record = remember(hidden, folder)
            write_marker(folder, record["id"], record["topic"])
            return {"status": "relinked", "id": record["id"], "topic": record["topic"], "hidden": str(hidden)}
    return {"status": "unlinked", "folder": str(folder.resolve())}


def start(folder, title):
    folder = Path(folder)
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


def main(argv):
    if len(argv) == 3 and argv[0] == "start":
        try:
            print(json.dumps(start(argv[1], argv[2]), ensure_ascii=False))
        except OtherTopic as other:
            print(json.dumps({"status": "other", "topic": str(other)}, ensure_ascii=False))
            return 3
        return 0
    if len(argv) == 2 and argv[0] == "find":
        found = find(argv[1])
        print(json.dumps(found, ensure_ascii=False))
        return 2 if found["status"] == "unlinked" else 0
    print(__doc__.split("\n\n")[1])
    return 64


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
