"""Session-start hook: tells Claude when the working folder already holds a profe-nakama job.

The teacher names profe-nakama only to start a job. Once a folder carries the job's hidden marker («.profe-nakama»,
written by topic.py), every later session opened in it, in one of its subfolders or in the folder that holds it,
continues with luffy without the name. Any other folder gets nothing, so the plugin stays off there.

Reads the hook input (JSON with «cwd») from stdin and prints the hook output; never fails the session.
"""
import json
import os
import sys
from pathlib import Path

MARKER = ".profe-nakama"


def title(folder):
    try:
        data = json.loads((folder / MARKER).read_text(encoding="utf-8"))
        return data.get("topic") or folder.name
    except (OSError, ValueError, AttributeError):
        return None


def jobs(cwd):
    """Titles of the jobs at cwd, above it (cwd inside a job) or one or two levels below it."""
    home = Path.home().resolve()
    for folder in [cwd, *cwd.parents]:
        if folder == home:
            break
        if (folder / MARKER).is_file():
            return [title(folder)]
    found = []
    if cwd == home:   # a session in the home folder is not a job session, whatever lies below it
        return found
    for depth in ("*", "*/*"):
        for marker in sorted(cwd.glob(f"{depth}/{MARKER}")):
            if marker.is_file() and not any(p.startswith(".") for p in marker.parent.relative_to(cwd).parts):
                found.append(title(marker.parent))
    return [t for t in found if t]


def main():
    try:
        cwd = Path(json.loads(sys.stdin.read() or "{}").get("cwd") or os.getcwd()).resolve()
        titles = jobs(cwd)
    except Exception:
        return
    if not titles:
        return
    text = (f"This folder holds a profe-nakama job ({'; '.join(titles)}). The teacher already started "
            "profe-nakama here, so the name is not needed again: for any request about this material (continue, "
            "review, fix, update, clean up, a new document) use the profe-nakama:luffy skill.")
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": text}},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
