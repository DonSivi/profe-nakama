"""Pre-tool hook: no session of a teacher writes into the plugin itself (creator, 2026-10-25).

During the beta test a crew subagent edited one of the plugin's generators to get its document out. The plugin is
the same for every teacher and only its creator changes it, from its repository. This hook refuses any Write or Edit
whose file lies inside the plugin folder, and any terminal command that writes there (redirections, tee, cp, mv, rm,
sed -i, patch, a script that opens a plugin file to write…; creator, 2026-11-02), unless the session works in the
plugin's own repository (the creator's). Running the plugin's scripts and reading its files stay allowed, also in a
command that writes a file elsewhere: naming the plugin only to run its programs is not writing into it (creator,
nota 125).

Two more guards for the AI that improvises (creator, plan sin fallas S4):
- The teacher's preference files (`~/.profe-nakama/preferences/preferences.md` and each topic's `preferences.md`) are
  written only by `scripts/preferences.py`, which asks for the teacher's verbatim words, the answer to the fixed
  preference question and the chosen scope (nota 76: «Nunca debe añadir reglas ni recetas ni preferencias sin
  preguntarle al usuario… Solamente si le confirma y le dice si es para esta unidad o global la preferencia»). Any other
  write (Write, Edit, a redirection, tee, sed -i, cp, a script…) is refused; reading them stays allowed.
- Inside a profe-nakama job only kuma deletes, and only through its cleanup program (nota 79: «el borrado solo debería
  ser efectuado por Kuma que tiene las reglas, nunca otra skill deberia borrar nada, ni Luffy»). Every other deletion
  (rm, rmdir, unlink, find -delete, git clean, a move to the Trash, os.remove or shutil.rmtree in a script…) is
  refused, from luffy and from every crew member; kuma's cleanup call is refused too when it carries a wildcard, a
  `cd`, a chained command or a path held in a variable. Who calls is read from the hook input's «agent_type», which
  Claude Code itself sets for a subagent («profe-nakama:kuma»; absent in the main conversation): no text the AI types
  can change it. Outside a profe-nakama job the teacher's other work is left alone.

Reads the hook input (JSON with «tool_input», «cwd» and, inside a subagent, «agent_type») from stdin; prints the refusal
and never fails otherwise.
"""
import fnmatch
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


# ---------------------------------------------------------------- shared parsing (S4)
OPERATORS = {";", "&&", "||", "|", "&", "|&", "(", ")", ";;"}
PREFIXES = {"sudo", "command", "builtin", "exec", "nice", "nohup", "time", "env", "doas"}
SHELLS = {"sh", "bash", "zsh", "dash", "ksh", "fish"}
INTERPRETERS = re.compile(r"^(?:python[\d.]*|perl|ruby|node|php|osascript|deno|bun)$")


def home():
    """The teacher's hidden folder (PROFE_NAKAMA_HOME overrides it for tests, as in topic.py)."""
    return Path(os.environ.get("PROFE_NAKAMA_HOME") or Path.home() / ".profe-nakama")


def _real(path):
    path = Path(path)
    try:
        return path.resolve()
    except OSError:
        return Path(os.path.abspath(path))


def _plain(command):
    """The command with «~», $HOME and the plugin root written out."""
    command = _expand(command)
    user = str(Path.home())
    command = re.sub(r"(?<![\w/])~(?=/|\s|$|[\"'])", user, command)
    return command.replace("${HOME}", user).replace("$HOME", user)


def _tokens(command):
    """Shell words and operators (quotes respected); a line break separates commands like «;»."""
    lex = shlex.shlex(command.replace("\n", " ; "), posix=True, punctuation_chars=True)
    lex.whitespace_split = True
    lex.commenters = ""
    try:
        return list(lex)
    except ValueError:
        return command.replace("\n", " ; ").split()


def _segments(tokens):
    """Simple commands: the words between operators."""
    out, seg = [], []
    for t in tokens:
        if t in OPERATORS:
            out.append(seg)
            seg = []
        else:
            seg.append(t)
    out.append(seg)
    return [s for s in out if s]


def _is_redirect(token):
    return bool(token) and set(token) <= set("<>&|") and ">" in token


def _words(seg):
    """The words of a command without its redirections and their targets."""
    out, skip = [], False
    for t in seg:
        if skip:
            skip = False
        elif _is_redirect(t):
            skip = True
        else:
            out.append(t)
    return out


def _verb(words):
    """(verb, its arguments) once the prefixes (sudo, env, VAR=value, a leading backslash…) are skipped."""
    k = 0
    while k < len(words):
        w = words[k]
        name = os.path.basename(w)
        if re.match(r"^[A-Za-z_]\w*=", w) or name in PREFIXES or (k > 0 and os.path.basename(words[k - 1]) == "env"
                                                                    and w.startswith("-")):
            k += 1
            continue
        return name, words[k + 1:]
    return None, []


def _script_text(path, cwd):
    """The text of a script file a command runs (to see what it does), or ''."""
    try:
        f = Path(path) if os.path.isabs(path) else Path(cwd or ".") / path
        if f.is_file() and not inside(f, ROOT) and f.stat().st_size < 2_000_000:
            return f.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        pass
    return ""


def _code_of(args, cwd):
    """The program text an interpreter or a shell runs: its -c/-e argument, or the script file it is given (heredoc
    bodies are already part of the command's words)."""
    for k, a in enumerate(args):
        if a in ("-c", "-e", "-E", "--eval", "-p", "-pi", "-ne", "-pe") and k + 1 < len(args):
            return args[k + 1]
    for a in args:
        if not a.startswith("-"):
            return _script_text(a, cwd)
    return ""


def _launcher(seg):
    """(plugin script, its arguments) when a segment runs one of the plugin's own programs: the launcher
    («. <root>/scripts/launcher/pn.cmd <data> <x>.py …») or python3 on <root>/scripts/<x>.py; (None, []) otherwise."""
    words = _words(seg)
    if len(words) >= 2 and words[0] in (".", "source", "sh", "bash", "zsh") and \
            os.path.abspath(words[1]) == str(ROOT / "scripts" / "launcher" / "pn.cmd"):
        rest = words[2:]
        for k, w in enumerate(rest):
            if w.endswith(".py") and "/" not in w:
                return w, rest[k + 1:]
        return None, []
    if len(words) >= 2 and INTERPRETERS.match(os.path.basename(words[0])) and words[1].endswith(".py") and \
            os.path.dirname(os.path.abspath(words[1])) == str(ROOT / "scripts"):
        return os.path.basename(words[1]), words[2:]
    return None, []


def _deny(reason):
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                   "permissionDecisionReason": reason}}


# ---------------------------------------------------------------- preference files (S4.1, nota 76)
PREFERENCES = "preferences.md"
READ_ONLY = {"cat", "head", "tail", "less", "more", "grep", "egrep", "fgrep", "rg", "wc", "ls", "stat", "file", "diff",
             "cmp", "md5", "md5sum", "shasum", "sha256sum", "test", "[", "echo", "printf", "cd", "pwd", "true"}


def _preference_dir(folder):
    """Whether a folder holds a preference file: the general one, or a topic's hidden folder."""
    f, h = _real(folder), _real(home())
    return (f.name.lower() == "preferences" and f.parent == h) or (f.parent.name == "topics" and f.parent.parent == h)


def preference_file(path):
    """Whether a path is one of the teacher's preference files (any capitalization: macOS ignores it)."""
    p = Path(path).expanduser()
    return p.name.lower() == PREFERENCES and _preference_dir(p.parent)


def _mentions_preferences(tokens, cwd):
    """Whether the words name a preference file: written out (quotes, «+» and spaces dropped, so 'prefer'+'ences.md'
    counts too), or as a wildcard that matches it in a preference folder or in a folder held in a variable."""
    flat = re.sub(r"['\"+\s\\]", "", " ".join(tokens)).lower()
    if PREFERENCES in flat:
        return True
    here = Path(cwd or ".")
    for seg in _segments(tokens):
        if seg[0] == "cd" and len(seg) > 1:
            here = Path(seg[1]) if os.path.isabs(seg[1]) else here / seg[1]
            continue
        for t in seg:
            if not any(c in t for c in "*?["):
                continue
            folder, pattern = os.path.split(t)
            if not fnmatch.fnmatch(PREFERENCES, pattern.lower()):
                continue
            if "$" in folder or "`" in folder or any(c in folder for c in "*?["):
                return True
            if _preference_dir(Path(folder) if os.path.isabs(folder) else here / folder):
                return True
    return False


def writes_preferences(command, cwd):
    """Whether a terminal command may write a preference file other than through preferences.py: it names one and
    either redirects output or runs anything that is not a plain read."""
    kept = []
    for seg in _segments(_tokens(_plain(command))):
        if _launcher(seg)[0] == "preferences.py" and not any(_is_redirect(t) for t in seg):
            continue          # the one sanctioned way: its arguments carry the teacher's words, never a target
        kept.append(seg)
    code = [_code_of(_verb(_words(seg))[1], cwd) for seg in kept
            if (_verb(_words(seg))[0] or "") in SHELLS or INTERPRETERS.match(_verb(_words(seg))[0] or "")]
    if not _mentions_preferences([t for seg in kept for t in seg + [";"]] + code, cwd):
        return False
    for seg in kept:
        if any(_is_redirect(t) for t in seg):
            return True
        verb = _verb(_words(seg))[0]
        if verb and verb not in READ_ONLY:
            return True
    return False


PREFERENCES_REASON = ("Las preferencias de la persona docente se guardan solo con preferences.py (luffy, "
                      "references/preferences.md): con sus palabras textuales, la respuesta que dio a la pregunta fija "
                      "de preferencias y el alcance que eligió. Nunca se escriben de otra forma ni sin preguntarle; "
                      "para leerlas, usá Read.")


# ---------------------------------------------------------------- deletion (S4.2, nota 79)
KUMA = "profe-nakama:kuma"
CREW = "profe-nakama:"
DELETERS = {"rm", "rmdir", "unlink", "shred", "srm", "trash", "trash-put", "gvfs-trash"}
DELETE_CODE = re.compile(r"\bunlink\b|\brmtree\b|\bremovedirs\b|\bos\.remove\b|\bos\.rmdir\b|\.rmdir\s*\(|send2trash|"
                         r"\bto_trash\b|trashItemAtURL|removeItemAt(?:Path|URL)|\bfs\.(?:rm|rmSync|rmdir|rmdirSync)\b|"
                         r"FileUtils\.(?:rm|remove)|\bclean_safe\b|\bcleanup\.(?:remove|delete|sent)\b|"
                         r"\bdelete\b[^\n]{0,40}\b(?:file|folder|POSIX)\b", re.I)
RAW_DELETE = re.compile(r"(?:^|[\s;&|(`])(?:\S*/)?(?:rm|rmdir|unlink|shred)(?=$|[\s;&|)`])")
CLEANUP_DELETES = {"clean-safe", "remove"}


def _unquoted(command):
    return re.sub(r"'[^']*'|\"(?:[^\"\\]|\\.)*\"", " ", command)


def _segment_deletes(words, cwd, depth=0):
    """Whether one simple command deletes something."""
    verb, args = _verb(_words(words))
    if not verb or depth > 3:
        return False
    if verb in DELETERS or (verb == "gio" and any(a in ("trash", "remove") for a in args)):
        return True
    if verb == "xargs":
        inner = [a for a in args if not a.startswith("-")]
        return bool(inner) and _segment_deletes(inner, cwd, depth + 1)
    if verb == "find":
        if "-delete" in args:
            return True
        return any(a in ("-exec", "-execdir", "-ok", "-okdir") and _segment_deletes(args[k + 1:], cwd, depth + 1)
                   for k, a in enumerate(args))
    if verb == "git" and any(a in ("clean", "rm") for a in args):
        return True
    if verb == "rsync" and any(a.startswith(("--delete", "--remove-source-files")) for a in args):
        return True
    if verb == "mv" and args and re.search(r"(?:^|/)\.?Trash(?:/|$)", args[-1], re.I):
        return True
    if verb in SHELLS or verb == "eval":
        code = " ".join(args) if verb == "eval" else _code_of(args, cwd)
        return bool(code) and _deletes(code, cwd, depth + 1)
    if INTERPRETERS.match(verb):
        return bool(DELETE_CODE.search(_code_of(args, cwd))) or bool(DELETE_CODE.search(" ".join(args)))
    return False


def _deletes(command, cwd, depth=0):
    if RAW_DELETE.search(_unquoted(command)):
        return True
    return any(_segment_deletes(seg, cwd, depth) for seg in _segments(_tokens(command)))


def deletions(command, cwd):
    """(deletes by hand, the plugin's cleanup calls that delete) of a terminal command."""
    plain = _plain(command)
    tokens = _tokens(plain)
    by_hand, cleanup = bool(RAW_DELETE.search(_unquoted(plain))), []
    if "<<" in plain and DELETE_CODE.search(plain) and any(
            INTERPRETERS.match(_verb(_words(seg))[0] or "") or (_verb(_words(seg))[0] or "") in SHELLS
            for seg in _segments(tokens)):
        by_hand = True        # a heredoc fed to an interpreter: its body is the program
    for seg in _segments(tokens):
        name, args = _launcher(seg)
        if name in ("cleanup.py", "trash.py"):
            if name == "trash.py" or (args and args[0] in CLEANUP_DELETES):
                cleanup.append(seg)
            continue
        if name:
            continue          # another plugin program: building and delivering documents is never a deletion
        if any(t.endswith("cleanup.py") for t in seg) and any(a in CLEANUP_DELETES for a in seg):
            by_hand = True    # the cleanup program run some other way (a copy, another interpreter)
        if _segment_deletes(seg, cwd):
            by_hand = True
    return by_hand, cleanup


def kuma_call_is_clean(command):
    """kuma's cleanup is one call alone, with the exact paths the review gave: no wildcard, no `cd`, no chained command,
    no command substitution and no path held in a variable of an earlier step (nota 79)."""
    expanded = _expand(command)
    if any(c in _unquoted(expanded) for c in "*?[") or "`" in expanded or "$(" in expanded:
        return False
    if re.search(r"\$\{?(?!CLAUDE_PLUGIN_DATA\b)\w", expanded):
        return False
    return len(_segments(_tokens(_plain(command)))) == 1


def _material_folder(folder):
    """Whether a folder, or one above it, holds a profe-nakama job: «Nakama.txt» or the old hidden marker."""
    for d in [_real(folder), *_real(folder).parents][:12]:
        if (d / "Nakama.txt").is_file() or (d / ".profe-nakama").is_file():
            return True
    return False


def _luffy_loaded(transcript):
    """Whether the main conversation loaded luffy (a Skill call or the /profe-nakama:luffy command), read from the
    transcript Claude Code writes; text the AI writes is stored as text, never as a Skill call, so it never counts."""
    try:
        with open(transcript, encoding="utf-8", errors="ignore") as fh:
            for line in fh:
                if "profe-nakama:luffy" not in line:
                    continue
                try:
                    entry = json.loads(line)
                except ValueError:
                    continue
                content = (entry.get("message") or {}).get("content")
                if entry.get("type") == "user" and isinstance(content, str) and \
                        "<command-name>/profe-nakama:luffy</command-name>" in content:
                    return True
                for block in content if isinstance(content, list) else []:
                    if isinstance(block, dict) and block.get("type") == "tool_use" and block.get("name") == "Skill" \
                            and str((block.get("input") or {}).get("skill", "")).endswith("profe-nakama:luffy"):
                        return True
    except (OSError, TypeError):
        pass
    return False


def in_job(data, command):
    """Whether a call belongs to a profe-nakama job: a crew subagent, or the main conversation working in a material
    folder or in the teacher's hidden folder, naming a path inside them, or with luffy loaded."""
    if str(data.get("agent_type") or "").startswith(CREW):
        return True
    cwd, h = data.get("cwd") or "", _real(home())
    if cwd and (inside(cwd, h) or _material_folder(cwd)):
        return True
    for t in _tokens(_plain(command)):
        if os.path.isabs(t) and (inside(t, h) or _material_folder(os.path.dirname(t))):
            return True
    return bool(data.get("transcript_path")) and _luffy_loaded(data["transcript_path"])


def deletion_refusal(data):
    """The refusal of a deletion that does not come from kuma's cleanup program, or None."""
    command = (data.get("tool_input") or {}).get("command") or ""
    by_hand, cleanup = deletions(command, data.get("cwd"))
    if (not by_hand and not cleanup) or not in_job(data, command):
        return None
    if data.get("agent_type") == KUMA:
        if not by_hand and kuma_call_is_clean(command):
            return None
        return _deny("Kuma borra solo con cleanup.py, en una llamada sola y con las rutas exactas que dio la revisión: "
                     "nunca un comodín, un cd, otra orden encadenada ni una ruta guardada en una variable, y nunca a "
                     "mano (kuma, «Hard rules»).")
    return _deny("En un trabajo de profe-nakama solo kuma borra, con su programa de limpieza (nota 79). No borres, "
                 "vacíes ni mandes a la Papelera nada: un archivo temporal se deja donde está (kuma lo limpia después "
                 "de cada aprobación) y una carpeta de trabajo que ya tiene archivos no se vacía: usá otra nueva. Si "
                 "hace falta quitar algo más, devolvelo a luffy para que lance a kuma.")


def decision(data):
    tool_input = data.get("tool_input") or {}
    if (REPO / ".claude-plugin" / "marketplace.json").exists() and inside(data.get("cwd") or "", REPO):
        return None                # the creator maintaining the plugin in its repository
    if "command" in tool_input:
        command = tool_input.get("command") or ""
        if not writes_inside(command, data.get("cwd")):
            if writes_preferences(command, data.get("cwd")):
                return _deny(PREFERENCES_REASON)
            return deletion_refusal(data)
    else:
        target = tool_input.get("file_path") or tool_input.get("notebook_path")
        if target and preference_file(target):
            return _deny(PREFERENCES_REASON)
        if not (target and inside(target, ROOT)):
            return None
    return _deny("Los archivos de profe-nakama no se modifican desde un trabajo: son iguales para todos los docentes. "
                 "Hacé el documento con las herramientas tal como están; si una herramienta falla, seguí luffy "
                 "workflow «Tools that fail».")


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
