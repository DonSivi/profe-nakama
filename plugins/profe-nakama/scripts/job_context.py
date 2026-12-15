"""Session-start hook: tells Claude when the working folder already holds a profe-nakama job.

The teacher names profe-nakama only to start a job. Once a folder carries the job's «Nakama.txt» (with its block,
written by nakama.py; a file of that name without the block is the teacher's) or the hidden marker «.profe-nakama» of
earlier versions, every later session opened in it, in one of its subfolders or in the folder that holds it,
continues with luffy without the name. Any other folder gets nothing, so the plugin stays off there.

A job whose tracker has the line «- no-anthology: <date>» (the teacher went on without an Antología, nota 128) gets
another notice: profe-nakama stays off unless named, and creates nothing there.

After a compaction (hook input «source»: «compact») it also gives back the job's tracker in full, so the state of the
job never depends on the automatic summary (creator, 2026-11-02; teachers without Engram). Every session of a job
also gets this computer's material and hidden folders, before the tracker: a folder written in the tracker may be
another computer's (group 9 part 2a, unit E).

Reads the hook input (JSON with «cwd» and «source») from stdin and prints the hook output; never fails the session.
"""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import nakama  # noqa: E402

LINK, MARKER = nakama.NAME, nakama.LEGACY
TRACKER = "tracker.md"
MAX_TRACKER = 20000      # characters; the end of the tracker is the latest state


def is_job(folder):
    return bool(nakama.header(folder)) or (folder / MARKER).is_file()


def title(folder):
    head = nakama.header(folder)
    if head:
        return head["topic"]
    try:
        data = json.loads((folder / MARKER).read_text(encoding="utf-8"))
        return data.get("topic") or folder.name
    except (OSError, ValueError, AttributeError):
        return None


NO_ANTHOLOGY = "- no-anthology:"   # the tracker line luffy writes when the teacher goes on without an Antología
NO_ANTHOLOGY_ANSWER = "No es posible crear documentos con profe-nakama sin una Antología que cubra sus temas."


def job_of(cwd):
    """(material folder, hidden folder or None when this computer does not have it) of the job that holds cwd (cwd or a
    folder above it), or None."""
    home = Path.home().resolve()
    for folder in [cwd, *cwd.parents]:
        if folder == home:
            return None
        if is_job(folder):
            import topic
            marker = topic.read_marker(folder) or {}
            hidden = topic.hidden_for(marker.get("id"))
            return folder, (Path(hidden) if hidden else None)
    return None


def tracker(cwd, full=False):
    """The tracker of the job that holds cwd, or None; its end only, unless `full`."""
    job = job_of(cwd)
    path = job[1] / TRACKER if job and job[1] else None
    if not (path and path.is_file()):
        return None
    text = path.read_text(encoding="utf-8")
    return text if full else text[-MAX_TRACKER:]


def jobs(cwd):
    """Titles of the jobs at cwd, above it (cwd inside a job) or one or two levels below it."""
    home = Path.home().resolve()
    for folder in [cwd, *cwd.parents]:
        if folder == home:
            break
        if is_job(folder):
            return [title(folder)]
    found = []
    if cwd == home:   # a session in the home folder is not a job session, whatever lies below it
        return found
    for depth in ("*", "*/*"):
        folders = sorted({m.parent for name in (LINK, MARKER) for m in cwd.glob(f"{depth}/{name}") if m.is_file()})
        for folder in folders:
            if is_job(folder) and not any(p.startswith(".") for p in folder.relative_to(cwd).parts):
                found.append(title(folder))
    return [t for t in found if t]


def main():
    try:
        data = json.loads(sys.stdin.read() or "{}")
        cwd = Path(data.get("cwd") or os.getcwd()).resolve()
        titles = jobs(cwd)
    except Exception:
        return
    if not titles:
        return
    try:
        whole = tracker(cwd, full=True) or ""
    except Exception:
        whole = ""
    if any(line.strip().startswith(NO_ANTHOLOGY) for line in whole.splitlines()):
        # Nota 128: the teacher went on without an Antología, so profe-nakama creates nothing in this folder.
        text = (f"This folder holds a profe-nakama material ({'; '.join(titles)}) where the teacher chose to go on "
                "without an Antología, so profe-nakama creates nothing here. Do not use profe-nakama for requests that "
                "do not name it. When the teacher asks profe-nakama to create a document, answer exactly "
                f"«{NO_ANTHOLOGY_ANSWER}» and nothing else. Only when the teacher names profe-nakama to review or "
                "correct their own documents, use the profe-nakama:luffy skill.")
    else:
        text = (f"This folder holds a profe-nakama job ({'; '.join(titles)}). The teacher already started "
                "profe-nakama here, so the name is not needed again: for any request about this material (continue, "
                "review, fix, update, clean up, a new document) use the profe-nakama:luffy skill.")
    try:
        job = job_of(cwd)
        if job and job[1]:
            import topic
            text += "\n\n" + topic.folders(*job)   # a folder written in the tracker may be another computer's
        elif job:
            text += (f"\n\nOn this computer the material folder is {job[0]}, and the topic's hidden folder is not here: "
                     "run topic.py find on the material folder, which rebuilds it from Nakama.txt, before any other step.")
    except Exception:
        pass
    if data.get("source") == "compact":
        try:
            state = tracker(cwd)
        except Exception:
            state = None
        if state:
            text += ("\n\nThe conversation was just compacted. The job's tracker, the source of truth for what is approved, "
                     "what the teacher decided and what comes next:\n\n" + state)
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": text}},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
