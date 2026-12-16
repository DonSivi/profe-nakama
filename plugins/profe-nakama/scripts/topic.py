"""The link between the teacher's material folder and the topic's hidden folder (creator, 2026-10-17; «Nakama», notas 92-103).

The teacher works in any folder they choose: the deliverable folders (antología/, cuestionarios/…) are created
right there, with no topic folder or container around them. Everything else lives in the hidden folder
~/.profe-nakama/topics/<exact topic title>/. The two are linked by one visible file, «Nakama.txt» (scripts/nakama.py),
in the material folder: it holds the topic id and a copy of what the documents cannot give back, so the folder,
copied to another computer, rebuilds its hidden folder there with the same id. Every stamped document also carries
that id (stamp.py). So a folder the teacher moved, renamed or copied is still recognized by «Nakama.txt», and a folder
whose «Nakama.txt» was lost is relinked from its documents' stamps (and «Nakama.txt» is written again). The hidden
marker «.profe-nakama» of earlier versions is still read, and replaced by «Nakama.txt». Without any of them, the
folder is «unlinked» and chopper diagnoses it from scratch.

Usage:
  pn topic.py start <folder> "<topic title>"   link the folder to a new hidden topic folder (or find it again)
  pn topic.py find <folder>                      print the link as JSON (its «folders» line names this computer's
                                                      material and hidden folders); exit 2 when the folder is unlinked
  pn topic.py relink <folder> <topic id>         link an unlinked folder again to a known topic (the id that
                                                      Engram remembers when «Nakama.txt» and the stamps are gone)
  pn topic.py teacher-photos <folder>            the teacher answered «No, las busco yo» (nota 54): every frame still
                                                      waiting for its photo is the teacher's, never searched nor counted
                                                      as pending (images/teacher-photos.json)
Statuses: linked, restored (rebuilt from «Nakama.txt», the job of another computer or newer work done there; same id),
relinked (recovered from the stamps, when they all name one topic that is here and free, or from the id), unlinked
(with «stamped»: whether any document carries a profe-nakama stamp; also when the documents name several topics, or
one that is still linked or unknown here); «other» when the folder holds another topic; «invalid» for the home folder (start, relink); «unknown» for an
id with no hidden folder and «taken» for a topic still linked to another folder (relink).
A linked, restored or relinked answer also says what happened to «Nakama.txt» («nakama»): created (it was missing
and was written again), updated, kept, or newer.
"""
import json
import os
import re
import sys
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import nakama  # noqa: E402

LINK = nakama.NAME            # «Nakama.txt»
MARKER = nakama.LEGACY        # the hidden marker of earlier versions, still read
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
    """The material folder (the one with «Nakama.txt» or the old marker) that holds this path, or None; stops at the
    home folder."""
    here = Path(path).expanduser().resolve().parent
    stop = {Path.home().resolve(), Path(here.anchor)}
    while here not in stop:
        if nakama.header(here) or (here / MARKER).is_file():
            return here
        here = here.parent
    return None


def refuse_material_output(path):
    """Generators never write into the teacher's material folder: they build into the topic's «drafts/» folder and
    deliver.py copies the file only when every check passes (creator, 2026-11-02, the delivery gate)."""
    folder = material_folder_of(path)
    if folder is not None:
        # invariant: the crew builds every document in drafts/ and delivers it with deliver.py; a wrong call
        sys.exit(f"No se escribe directo en la carpeta del material ({path}). Arme el archivo en la carpeta «drafts/» "
                 "del tema y entréguelo con deliver.py, que lo copia solo si pasa todos los controles.")


def read_marker(folder):
    """{'id', 'topic'} of the folder's link: «Nakama.txt», else the old hidden marker; None without either."""
    head = nakama.header(folder)
    if head:
        return {"id": head["id"], "topic": head["topic"]}
    try:
        data = json.loads((Path(folder) / MARKER).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


NOTE_START, NOTE_END = "<!-- profe-nakama -->", "<!-- /profe-nakama -->"


def remove_note(folder):
    """Remove the hidden .claude/CLAUDE.md note older versions wrote (creator, 2026-11-09: «si sacala»; no hidden
    files in the teacher's folder, the session hook already finds the job by «Nakama.txt»). Only the profe-nakama
    block goes; anything else in the file is the teacher's and stays. The file and the .claude folder are removed only
    when nothing else is left in them."""
    path = Path(folder) / ".claude" / "CLAUDE.md"
    try:
        old = path.read_text(encoding="utf-8")
    except OSError:
        return
    if NOTE_START not in old or NOTE_END not in old:
        return
    head, rest = old.split(NOTE_START, 1)
    new = (head.rstrip("\n") + "\n" + rest.split(NOTE_END, 1)[1].lstrip("\n")).strip("\n")
    try:
        if new:
            path.write_text(new + "\n", encoding="utf-8")
            return
        path.unlink()
        path.parent.rmdir()          # only when empty: anything else in .claude/ is the teacher's
    except OSError:
        pass


def write_link(folder, hidden, title):
    """Write «Nakama.txt» (and drop the old hidden marker and note); returns what happened to «Nakama.txt»."""
    remove_note(folder)
    return nakama.save(folder, hidden)["status"]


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
    """Whether the topic's recorded folder still exists and carries this topic's link."""
    record = json.loads((hidden / RECORD).read_text(encoding="utf-8"))
    marker = read_marker(record.get("folder", "")) if record.get("folder") else None
    return bool(marker and marker.get("id") == record.get("id"))


def stamps(folder):
    """The profe-nakama stamps of the folder's documents."""
    import stamp
    out = []
    for path in sorted(Path(folder).rglob("*")):
        if path.suffix.lower() in {".docx", ".pptx"} and not path.name.startswith("~$"):
            try:
                found = stamp.read(path)
            except Exception:
                continue
            if found.get("version"):
                out.append(found)
    return out


def stamped_ids(folder, found=None):
    """Topic ids found in the stamps of the folder's documents."""
    ids = []
    for found in (stamps(folder) if found is None else found):
        if found["tema"] and found["tema"] not in ids:
            ids.append(found["tema"])
    return ids


def folders(folder, hidden):
    """This computer's folders of the job, for the AI: the tracker is free text that travels, so a folder written there
    may be another computer's (group 9 part 2a, unit E). Computed here, never written anywhere."""
    return (f"On this computer the material folder is {Path(folder).resolve()} and the topic's hidden folder is "
            f"{hidden}; a folder written in the tracker may be another computer's: take folders only from here or "
            "from topic.py find.")


def linked(status, hidden, folder):
    record = remember(hidden, folder)
    state = write_link(folder, hidden, record["topic"])
    return {"status": status, "id": record["id"], "topic": record["topic"], "hidden": str(hidden), "nakama": state,
            "folders": folders(folder, hidden)}


def find(folder):
    folder = Path(folder)
    if nakama.header(folder):
        restored = nakama.restore(folder)   # another computer's job, or newer work done there; never older work
        if restored["status"] in ("restored", "kept", "newer"):
            return linked("restored" if restored["status"] == "restored" else "linked", Path(restored["hidden"]),
                          folder)
    marker = read_marker(folder)            # a damaged block still links by its id on this computer
    if marker:
        hidden = hidden_for(marker.get("id"))
        if hidden:
            return linked("linked", hidden, folder)
    here = folder.resolve()                 # S6: «Nakama.txt» deleted in the folder this computer knows: written again
    known = next((d for d, r in records() if r.get("folder") and Path(r["folder"]) == here), None)
    if known:
        return linked("linked", known, folder)
    found = stamps(folder)
    ids = stamped_ids(folder, found)
    # Only when every document names the same material, and that topic is here and free: a document copied from
    # another material, or from a live topic, never decides the link; anything else is «unlinked» (luffy asks Engram).
    hidden = hidden_for(ids[0]) if len(ids) == 1 else None
    if hidden and not still_linked(hidden):
        return linked("relinked", hidden, folder)
    return {"status": "unlinked", "folder": str(folder.resolve()), "stamped": bool(found)}


def start(folder, title):
    folder = Path(folder)
    if folder.resolve() in (Path.home().resolve(), home().resolve()) or (folder / MARKER).is_dir():
        # invariant: caught in main, which tells luffy the folder is not a material folder
        raise NotAMaterialFolder(str(folder))
    found = find(folder)
    if found["status"] != "unlinked":
        if found["topic"] != title:
            # invariant: caught in main, which tells luffy the folder belongs to another topic
            raise OtherTopic(found["topic"])
        return found
    base = folder_name(title)
    hidden, n = topics() / base, 1
    while hidden.exists():
        n += 1
        hidden = topics() / f"{base} ({n})"
    hidden.mkdir(parents=True)
    # Documents that all name one topic this computer never saw keep its id (S6: rebuilt from what the documents show);
    # with several ids, or an id this computer knows, a new one is made.
    ids = stamped_ids(folder)
    topic_id = ids[0] if len(ids) == 1 and not hidden_for(ids[0]) else uuid.uuid4().hex
    record = {"id": topic_id, "topic": title, "folder": str(folder.resolve())}
    (hidden / RECORD).write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    state = write_link(folder, hidden, title)
    return {"status": "linked", "id": topic_id, "topic": title, "hidden": str(hidden), "nakama": state,
            "folders": folders(folder, hidden)}


def relink(folder, topic_id):
    """Link the folder again to an existing topic; never takes a topic that another folder still carries."""
    folder = Path(folder)
    if folder.resolve() in (Path.home().resolve(), home().resolve()) or (folder / MARKER).is_dir():
        # invariant: caught in main, which tells luffy the folder is not a material folder
        raise NotAMaterialFolder(str(folder))
    found = find(folder)
    if found["status"] != "unlinked":
        if found["id"] != topic_id:
            # invariant: caught in main, which tells luffy the folder belongs to another topic
            raise OtherTopic(found["topic"])
        return found
    hidden = hidden_for(topic_id)
    if not hidden:
        return {"status": "unknown", "id": topic_id}
    if still_linked(hidden):
        return {"status": "taken", "id": topic_id}
    return linked("relinked", hidden, folder)


def teacher_photos(folder):
    """Marks every pending frame without a photo as the teacher's (images/teacher-photos.json, which travels in
    «Nakama.txt»). It runs when the teacher answers «No, las busco yo» for an outcome's photos: the earlier outcomes'
    photo stages are already closed, so the frames still waiting are this outcome's, plus the ones no bank found,
    which the teacher fills too."""
    found = find(folder)
    if not found.get("hidden"):
        # invariant: luffy runs it only inside a linked job; an unlinked folder changes nothing and refuses no document
        raise SystemExit(f"La carpeta no está vinculada a un material: {folder}")
    hidden = Path(found["hidden"])

    def read(path, default):
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return default
    rows = read(hidden / "presentacion" / "pending-images.json", [])
    placed = read(hidden / "images" / "index.json", {})
    marks = hidden / "images" / "teacher-photos.json"
    keys = set(read(marks, []))
    keys |= {r.get("clave") for r in rows if isinstance(r, dict) and r.get("clave") and r.get("clave") not in placed}
    marks.parent.mkdir(parents=True, exist_ok=True)
    marks.write_text(json.dumps(sorted(keys), ensure_ascii=False, indent=1), encoding="utf-8")
    return sorted(keys)


def main(argv):
    if len(argv) == 2 and argv[0] == "teacher-photos":
        print(json.dumps({"teacher_photos": teacher_photos(argv[1])}, ensure_ascii=False))
        return 0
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
