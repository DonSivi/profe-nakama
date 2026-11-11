"""Pre-tool hook: no session of a teacher writes into the plugin itself (creator, 2026-10-25).

During the beta test a crew subagent edited one of the plugin's generators to get its document out. The plugin is
the same for every teacher and only its creator changes it, from its repository. This hook refuses any Write or Edit
whose file lies inside the plugin folder, and any terminal command that writes there (redirections, tee, cp, mv, rm,
sed -i, patch, a script that opens a plugin file to write…; creator, 2026-11-02), unless the session works in the
plugin's own repository (the creator's). Running the plugin's scripts and reading its files stay allowed, also in a
command that writes a file elsewhere: naming the plugin only to run its programs is not writing into it (creator,
nota 125).

Reads the hook input (JSON with «tool_input» and «cwd») from stdin; prints the refusal and never fails otherwise.
"""
import json
import os
import re
import shlex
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


TARGET_LAST = {"cp", "mv", "install", "rsync", "ln"}           # the last argument is what they write
EVERY_ARG = {"rm", "rmdir", "touch", "mkdir", "chmod", "chown", "truncate", "unlink", "tee", "patch", "dd"}
IN_PLACE = {"sed", "perl", "gsed"}                              # with -i they rewrite their file arguments
WRITE_CODE = re.compile(r"open\([^)]*['\"][wax]b?\+?['\"]|\.write_(?:text|bytes)\(|shutil\.(?:copy\w*|move|rmtree)\(|"
                        r"os\.(?:remove|unlink|rename|replace)\(|\.unlink\(")


def _runs(root):
    """Calls that only run a plugin program: the launcher in the form that runs it («. "<launcher>"», as every rule
    writes it), or python3 on one of its scripts (creator, nota 125). The launcher named anywhere else, as the target of
    a write, is not a run (nota 130)."""
    root = re.escape(str(root))
    return re.compile(r"(?:(?<![^\s;&|('\"])\.|(?<![^\s;&|('\"/])(?:ba|z)?sh)\s+[\"']?" + root + r"/scripts/launcher/pn\.cmd"
                      r"|python3?\s+[\"']?" + root + r"/scripts/[\w.-]+\.py")


def _expand(command):
    for var in ("${CLAUDE_PLUGIN_ROOT}", "$CLAUDE_PLUGIN_ROOT"):
        command = command.replace(var, str(ROOT))
    return command


def writes_inside(command, cwd):
    """Whether a terminal command writes a file inside the plugin folder."""
    command = _expand(command)
    here = Path(cwd or ".")
    at = lambda arg: inside(arg if os.path.isabs(arg) else here / arg, ROOT)
    if WRITE_CODE.search(command) and str(ROOT) in _runs(ROOT).sub("", command):
        return True               # a script that writes into a plugin file (python -c, a heredoc); naming the plugin
                                  # only to run its programs is not writing into it (creator, nota 125)
    for part in re.split(r"&&|\|\||;|\||\n", command):
        try:
            words = shlex.split(part)
        except ValueError:
            words = part.split()
        if not words:
            continue
        if words[0] == "cd" and len(words) > 1:
            here = Path(words[1]) if os.path.isabs(words[1]) else here / words[1]
            continue
        for k, w in enumerate(words):
            if w in (">", ">>") and k + 1 < len(words) and at(words[k + 1]):
                return True
            if re.match(r"^\d?>>?[^>&]", w) and at(re.sub(r"^\d?>>?", "", w)):
                return True
        verb = os.path.basename(words[0])
        args = [w for w in words[1:] if not w.startswith("-") and w not in (">", ">>", "<")]
        if verb in TARGET_LAST and args and at(args[-1]):
            return True
        if verb in EVERY_ARG and any(at(a) for a in args):
            return True
        if verb in IN_PLACE and any(w.startswith("-i") for w in words[1:]) and any(at(a) for a in args):
            return True
    return False


def decision(data):
    tool_input = data.get("tool_input") or {}
    if "command" in tool_input:
        hit = writes_inside(tool_input.get("command") or "", data.get("cwd"))
    else:
        target = tool_input.get("file_path") or tool_input.get("notebook_path")
        hit = bool(target) and inside(target, ROOT)
    if not hit:
        return None
    if (REPO / ".claude-plugin" / "marketplace.json").exists() and inside(data.get("cwd") or "", REPO):
        return None                # the creator maintaining the plugin in its repository
    return {"hookSpecificOutput": {
        "hookEventName": "PreToolUse", "permissionDecision": "deny",
        "permissionDecisionReason": "Los archivos de profe-nakama no se modifican desde un trabajo: son iguales para "
                                    "todos los docentes. Hacé el documento con las herramientas tal como están; si "
                                    "una herramienta falla, seguí luffy workflow «Tools that fail»."}}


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
