"""Pre-tool hook: no session of a teacher writes into the plugin itself (creator, 2026-10-25).

During the beta test a crew subagent edited one of the plugin's generators to get its document out. The plugin is
the same for every teacher and only its creator changes it, from its repository. This hook refuses any Write or Edit
whose file lies inside the plugin folder, unless the session works in the plugin's own repository (the creator's).

Reads the hook input (JSON with «tool_input» and «cwd») from stdin; prints the refusal and never fails otherwise.
"""
import json
import os
import sys
from pathlib import Path

ROOT = Path(os.environ.get("CLAUDE_PLUGIN_ROOT") or Path(__file__).resolve().parents[1]).resolve()
REPO = ROOT.parent.parent          # the marketplace repository that holds plugins/<plugin>


def inside(path, folder):
    try:
        Path(path).resolve().relative_to(folder)
        return True
    except (ValueError, OSError):
        return False


def decision(data):
    target = (data.get("tool_input") or {}).get("file_path") or (data.get("tool_input") or {}).get("notebook_path")
    if not target or not inside(target, ROOT):
        return None
    if (REPO / ".claude-plugin" / "marketplace.json").exists() and inside(data.get("cwd") or "", REPO):
        return None                # the creator maintaining the plugin in its repository
    return {"hookSpecificOutput": {
        "hookEventName": "PreToolUse", "permissionDecision": "deny",
        "permissionDecisionReason": "Los archivos de profe-nakama no se modifican desde un trabajo: son iguales para "
                                    "todos los docentes. Hacé el documento con las herramientas tal como están; si "
                                    "una herramienta falla, detenete y avisale al docente."}}


def main():
    try:
        out = decision(json.load(sys.stdin))
    except (ValueError, OSError):
        return 0
    if out:
        print(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
