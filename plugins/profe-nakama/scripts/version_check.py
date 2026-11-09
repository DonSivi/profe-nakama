"""Daily version check, run by the UserPromptSubmit hook (creator, 2026-11-08).

Instead of asking teachers to turn on auto-update (off by default for third-party catalogs, for safety), profe-nakama
looks once per calendar day for a newer published version and lets the teacher decide: «al menos una vez al dia! si
chatea con profe-nakama y ya paso un dia de la ultima revision se vuelve a hacer. ojo, no 24hrs, sino el dia, que ya no
sea domingo sino lunes».

Only in a profe-nakama material folder (job_context.jobs). The first message of a new local date reads the published
plugin.json; when its version is newer than this copy's, the hook tells luffy to ask the fixed question before any
work. The date is recorded once the check got an answer (a missing file counts: the catalog answered), so a teacher
without network is checked again on the next message. A version that is not X.Y.Z (the creator's «beta») never
announces anything. Never fails, never waits more than a few seconds, never prints anything else.

Usage (hook): version_check.py <plugin data folder>   (hook JSON with «cwd» on stdin)
Test hooks: PROFE_NAKAMA_TODAY (YYYY-MM-DD), PROFE_NAKAMA_VERSION_URL, PROFE_NAKAMA_PLUGIN_JSON.
"""
import datetime
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
URL = "https://raw.githubusercontent.com/DonSivi/profe-nakama/main/plugins/profe-nakama/.claude-plugin/plugin.json"
STATE = "version-check.json"
QUESTION = ("A newer profe-nakama version is published. Before any other work in this turn, ask the teacher (luffy "
            "SKILL.md «New versions») exactly: «Hay una versión nueva de profe-nakama. ¿Desea actualizarla ahora?» — "
            "«Sí, actualizar (recomendado)» / «Ahora no».")


def numbers(version):
    try:
        parts = tuple(int(x) for x in str(version).split("."))
    except ValueError:
        return None
    return parts if len(parts) == 3 else None


def local_version():
    path = Path(os.environ.get("PROFE_NAKAMA_PLUGIN_JSON") or HERE.parent / ".claude-plugin" / "plugin.json")
    return json.loads(path.read_text(encoding="utf-8")).get("version")


def published_version():
    """The published version; "" when the catalog answered without one; None without an answer (no network)."""
    try:
        with urllib.request.urlopen(os.environ.get("PROFE_NAKAMA_VERSION_URL") or URL, timeout=4) as r:
            return json.loads(r.read().decode("utf-8")).get("version") or ""
    except urllib.error.HTTPError:
        return ""
    except (OSError, ValueError):
        return None


def check(data_dir, cwd):
    sys.path.insert(0, str(HERE))
    import job_context
    if not job_context.jobs(Path(cwd).resolve()):
        return None
    today = os.environ.get("PROFE_NAKAMA_TODAY") or datetime.date.today().isoformat()
    state_file = Path(data_dir) / STATE
    try:
        if json.loads(state_file.read_text(encoding="utf-8")).get("date") == today:
            return None
    except (OSError, ValueError, AttributeError):
        pass
    published = published_version()
    if published is None:
        return None
    state_file.parent.mkdir(parents=True, exist_ok=True)
    state_file.write_text(json.dumps({"date": today, "published": published}), encoding="utf-8")
    mine, theirs = numbers(local_version()), numbers(published)
    return QUESTION if mine and theirs and theirs > mine else None


def main():
    try:
        data = json.loads(sys.stdin.read() or "{}")
        text = check(sys.argv[1], data.get("cwd") or os.getcwd())
    except Exception:
        return
    if text:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": text}},
                         ensure_ascii=False))


if __name__ == "__main__":
    main()
