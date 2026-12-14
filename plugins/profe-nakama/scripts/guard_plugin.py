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
import functools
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


def writes_inside(command, cwd, folder=None):
    """Whether a terminal command writes a file inside the plugin folder (or inside `folder`)."""
    folder = folder or ROOT
    command = _expand(command)
    here = Path(cwd or ".")
    at = lambda arg: inside(arg if os.path.isabs(arg) else here / arg, folder)
    if WRITE_CODE.search(command) and str(folder) in _runs(ROOT).sub("", command):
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
    """The command with «~», $HOME, the plugin root and the variables it assigns itself written out."""
    command = _expand(command)
    user = str(Path.home())
    command = re.sub(r"(?<![\w/])~(?=/|\s|$|[\"'])", user, command)
    return _assigned(command.replace("${HOME}", user).replace("$HOME", user))


def _assigned(command):
    """The command with the variables an earlier step of it assigns (`M=<folder>; rm -rf $M/x`, `export M=…`) written
    out, so their targets are checked like any other (creator, 2026-11-24)."""
    values = {}
    if "=" not in command or "$" not in command:
        return command
    for seg in _segments(_tokens(command)):
        words = seg[1:] if seg[0] in ("export", "local", "declare", "readonly") else seg
        if words and all(re.match(r"^[A-Za-z_]\w*=", w) for w in words):
            values.update(w.split("=", 1) for w in words)
    for name, value in values.items():
        command = re.sub(r"\$(?:\{" + name + r"\}|" + name + r"(?!\w))", lambda _m: value, command)
    return command


def _tokens(command):
    """Shell words and operators (quotes respected); a line break separates commands like «;»."""
    return list(_tokens_cached(command))


@functools.lru_cache(maxsize=64)
def _tokens_cached(command):
    return tuple(_tokenize(command))


def _tokenize(command):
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
    """The program text an interpreter or a shell runs: its -c/-e argument, the local module of -m, or the script file
    it is given (heredoc bodies are already part of the command's words), with the local files it loads."""
    for k, a in enumerate(args):
        if a in ("-c", "-e", "-E", "--eval", "-p", "-pi", "-ne", "-pe") and k + 1 < len(args):
            return _expand_code(args[k + 1], cwd)
        if a == "-m" and k + 1 < len(args):
            return _expand_code(_module_text(args[k + 1], cwd), cwd)
    for a in args:
        if not a.startswith("-"):
            return _expand_code(_script_text(a, cwd), cwd)
    return ""


def _module_text(name, cwd):
    """The text of a local module (`-m name`, `import name`): name.py or the package's __main__/__init__ in the
    working folder; '' for a module that is not local (the standard library, an installed package)."""
    base = Path(cwd or ".") / name.replace(".", "/")
    for f in (base.with_suffix(".py"), base / "__main__.py", base / "__init__.py"):
        text = _script_text(str(f), cwd)
        if text:
            return text
    return ""


def _expand_code(code, cwd, depth=0):
    """A program text with the local files it loads appended: local imports, runpy.run_path(...), exec(open(...))
    (recheck, blocker 2), so what they do is checked too."""
    if not code or depth > 2:
        return code or ""
    extra = []
    for names in re.findall(r"^\s*(?:from\s+([\w.]+)\s+import|import\s+([\w.,\s]+))", code, re.M):
        for name in re.split(r"[,\s]+", names[0] or names[1]):
            if name and not (ROOT / "scripts" / (name + ".py")).is_file():
                extra.append(_module_text(name, cwd))
    for path in re.findall(r"(?:run_path|run_module|open|exec_module|spec_from_file_location)\(\s*[^'\"()]*['\"]([^'\"]+)['\"]",
                           code):
        if path.endswith((".py", ".sh")) or "exec" in code:
            extra.append(_script_text(path, cwd))
    extra = [e for e in extra if e]
    return code + ("\n" + "\n".join(_expand_code(e, cwd, depth + 1) for e in extra) if extra else "")


SETUP = "launcher-setup"
LOCAL = "launcher-local-script"     # a script of the job (or of anywhere) run through the launcher
WORK_AREAS = {"presentation", "presentacion", "drafts"}   # where a crew member keeps the scripts it runs (nami engine.md)
SETUP_CODES = {"pass", "import docx, pptx, lxml, PIL, numpy; print('ready')"}


def _launcher(seg):
    """(plugin script, its arguments) when a segment runs one of the plugin's own programs: the launcher
    («. <root>/scripts/launcher/pn.cmd <data> <x>.py …») or python3 on <root>/scripts/<x>.py; (None, []) otherwise."""
    words = _words(seg)
    if len(words) >= 2 and words[0] in (".", "source", "sh", "bash", "zsh") and \
            os.path.abspath(words[1]) == str(ROOT / "scripts" / "launcher" / "pn.cmd"):
        rest = words[2:]
        if rest[:1] == ["--if-ready"]:
            rest = rest[1:]
        # pn.sh takes its Python from <data>/runtime and run.py puts <data>/python-packages first on the import path:
        # any other folder would run its own code (review at 777e5b2)
        if not rest or not plugin_data(rest[0]):
            return None, []
        rest = rest[1:]
        # run.py takes its target from the word right after the data folder, and runs «-c» code there without
        # looking at any later «.py» word: only that first word decides (final review, B1)
        w = rest[0] if rest else ""
        if w.endswith(".py"):
            # A bare name is a plugin program only when the plugin has it; otherwise the launcher runs a file of
            # the working folder (launcher/run.py), so it is a local script like any other (recheck, blocker 2).
            if "/" not in w and (ROOT / "scripts" / w).is_file():
                return w, rest[1:]
            return LOCAL, rest
        # luffy's first-use setup (SKILL.md, step 2): exactly these two checks of the launcher, nothing else (review
        # recheck, blocker 2)
        if "-c" in rest and rest.index("-c") + 1 < len(rest) and \
                " ".join(rest[rest.index("-c") + 1].split()) in SETUP_CODES and len(rest) == rest.index("-c") + 2:
            return SETUP, []
        return None, []
    if len(words) >= 2 and INTERPRETERS.match(os.path.basename(words[0])) and words[1].endswith(".py") and \
            os.path.dirname(os.path.abspath(words[1])) == str(ROOT / "scripts"):
        return os.path.basename(words[1]), words[2:]
    return None, []


def plugin_data(word):
    """Whether a launcher's data argument is the plugin's data folder: «${CLAUDE_PLUGIN_DATA}» as the rules write it,
    or its real value (symbolic links resolved)."""
    if word in ("${CLAUDE_PLUGIN_DATA}", "$CLAUDE_PLUGIN_DATA"):
        return True
    real = os.environ.get("CLAUDE_PLUGIN_DATA")
    return bool(real) and os.path.isabs(word) and _real(Path(word)) == _real(Path(real))


def _local_path(args, here):
    script = args[0] if args else ""
    return _real(Path(script) if os.path.isabs(script) else Path(here) / script)


def _local_text(args, here):
    """The text of a local script run through the launcher, with the local files it loads (from its own folder)."""
    path = _local_path(args, here)
    return _expand_code(_script_text(str(path), str(path.parent)), str(path.parent))


CODE_RUNNERS = SHELLS | {"source", ".", "eval", "awk", "gawk", "nawk", "mawk", "osascript", "automator", "shortcuts",
                         "make", "gmake", "npm", "npx", "yarn", "pnpm", "uv", "uvx", "pipx", "poetry", "py", "pypy",
                         "pypy3", "lua", "swift", "pwsh", "powershell", "tclsh", "expect", "busybox", "sqlite3",
                         "xargs", "parallel", "watch", "at", "batch", "crontab", "launchctl", "alias", "trap", "vim",
                         "vi", "nvim", "ex", "ed", "emacs", "timeout", "gtimeout", "caffeinate", "arch", "xcrun",
                         "stdbuf", "script", "java", "jshell", "irb", "go", "cargo", "rustc", "gcc", "cc", "clang"}
KEYWORDS = {"do", "then", "else", "elif", "if", "while", "until", "!", "{", "}", "time"}
SYSTEM_BINS = ("/bin/", "/usr/bin/", "/usr/sbin/", "/sbin/", "/usr/local/bin/", "/opt/homebrew/bin/")
CODE_REASON = ("En un trabajo de profe-nakama el código corre solo de dos formas: un programa del plugin por el lanzador "
               "(«. \"${CLAUDE_PLUGIN_ROOT}/scripts/launcher/pn.cmd\" \"${CLAUDE_PLUGIN_DATA}\" <programa>.py …») o el "
               "guion de trabajo del miembro de la tripulación, guardado en la carpeta oculta del tema (presentation/ "
               "o drafts/) y corrido por el lanzador con su ruta completa. Ninguna otra forma de correr código "
               "(python3, bash, sh -c, source, node, un archivo ejecutable, $(…), una tubería a un intérprete) corre "
               "en un trabajo, y esta orden no se lee: usá el programa del plugin o el guion de trabajo.")


def _substitutions(command):
    """The commands run inside `$(…)`, `<(…)`, `>(…)` and backticks, quoted with "…" or not, nested ones included
    (review at 777e5b2). Read twice, once respecting single quotes and once ignoring them, because a heredoc body
    («it's») or a quote the guard reads differently from the shell must never hide one."""
    out = []
    for single in (True, False):
        found = []
        _scan(command, 0, None, single, found)
        out += [f for f in found if f not in out]
    return out


def _scan(text, k, close, single, out):
    """Reads text from k up to `close` («)», «`» or the end) collecting substitution bodies; returns the index after
    the closing character."""
    quote, depth = None, 0
    while k < len(text):
        c = text[k]
        if c == "\\" and quote != "'":
            k += 2
            continue
        if quote == "'":
            quote = None if c == "'" else quote
            k += 1
            continue
        if c == "'" and quote is None and single:
            quote = "'"
        elif c == '"':
            quote = None if quote == '"' else '"'
        elif c == "`":
            if close == "`":
                return k + 1
            end = _scan(text, k + 1, "`", single, out)
            out.append(text[k + 1:end - 1])
            k = end
            continue
        elif c in "$<>" and text[k + 1:k + 2] == "(":
            end = _scan(text, k + 2, ")", single, out)
            out.append(text[k + 2:end - 1])
            k = end
            continue
        elif close == ")" and quote is None and c in "()":
            if c == ")" and not depth:
                return k + 1
            depth += 1 if c == "(" else -1
        k += 1
    return len(text) + 1


SUBSTITUTION_READS = {"mktemp", "pwd", "date", "basename", "dirname", "ls", "cat", "which", "echo", "printf", "realpath",
                      "whoami", "uname", "id", "wc", "head", "tail"}
SUBSTITUTION_REASON = ("En un trabajo de profe-nakama un $(…) o un `…` solo lee: un único comando simple como mktemp -d, pwd, "
                       "ls o cat, sin redirecciones ni otra orden adentro. Escribí la orden sin la sustitución.")


def _plain_read(body):
    """Whether a substitution body is one simple read: a harmless verb, no redirection, operator or inner
    substitution (a variable like ${CLAUDE_PLUGIN_DATA} may appear)."""
    if re.search(r"[`$<>;&|()\n\\]", re.sub(r"\$\{\w+\}|\$\w+", "", body)):
        return False
    words = _tokenize(body)
    return bool(words) and words[0] in SUBSTITUTION_READS and not any(w.startswith("--pre") for w in words)


def substitution_refusal(data, command):
    """Inside a job a command substitution runs only when it is a plain read: the guard can then be sure nothing it
    hides deletes, overwrites or runs code (review at 777e5b2). Checking each body with every rule would also work,
    but one rule that admits only plain reads cannot be fooled by a body the guard misreads."""
    if any(not _plain_read(body) for body in _substitutions(_plain(command))):
        return _deny(SUBSTITUTION_REASON)
    return None


def _runs_code(seg):
    """Whether one simple command runs code other than through the allowlist (the plugin's programs and luffy's setup
    through the launcher, a work script through the launcher: protected_refusal checks those)."""
    if _launcher(seg)[0]:
        return False
    words = _words(seg)
    while words and words[0] in KEYWORDS:
        words = words[1:]
    verb, rest = _verb(words)
    if not verb:
        return False
    raw = words[len(words) - len(rest) - 1]
    if verb in CODE_RUNNERS or INTERPRETERS.match(verb) or re.search(r"\s", verb):
        return True
    if verb == "find" and any(a in ("-exec", "-execdir", "-ok", "-okdir") for a in rest):
        return True
    # readers that run a preprocessor of the caller's choice (review at 777e5b2)
    if (verb == "rg" and any(a.startswith("--pre") for a in rest)) or \
            any(re.match(r"^(?:LESSOPEN|LESSCLOSE)=", w) for w in words):
        return True
    return "/" in raw and not raw.startswith(SYSTEM_BINS)     # a file run as the command (./d.sh, /abs/d.py)


APP_OPENERS = {"open", "osascript", "qlmanage", "qlmanage.app", "soffice", "libreoffice", "lowriter", "loimpress",
               "automator", "shortcuts", "xdg-open", "start"}
APP_REASON = ("En un trabajo de profe-nakama nunca se abre ni se maneja una aplicación de la persona docente (Word, "
              "PowerPoint, Excel, Keynote, Pages, Vista Previa, Quick Look, LibreOffice): pide permisos de macOS y puede "
              "cerrar un documento suyo. Para mirar un documento, usá las herramientas del plugin (preview.py para la "
              "presentación) o revisá su contenido.")


def app_refusal(data, command):
    """Inside a job nothing opens or drives the teacher's apps (creator, nota 65: «no deberian saltar permisos asi
    nunca … eso no puede volver a pasar»): open, AppleScript, Quick Look and LibreOffice are refused at any cwd."""
    for seg in _segments(_tokens(_plain(command))):
        verb, _ = _verb(_words(seg))
        if verb and verb.lower() in APP_OPENERS:
            return _deny(APP_REASON)
    return None


def code_refusal(data, command, depth=0):
    """Inside a job code runs only through the allowlist; every other way is refused without reading it (creator,
    2026-11-24)."""
    plain = _plain(command)
    if re.search(r"\bCLAUDE_PLUGIN_(?:DATA|ROOT)\s*=", plain) or \
            any(_runs_code(seg) for seg in _segments(_tokens(plain))):
        return _deny(CODE_REASON)
    if depth < 3:
        for inner in _substitutions(plain):
            refused = code_refusal(data, inner, depth + 1)
            if refused:
                return refused
    return None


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
    if p.name.lower() == PREFERENCES and _preference_dir(p.parent):
        return True
    full = _real(p)                # a link (or «..») that leads to a preference file is that file
    return full.name.lower() == PREFERENCES and _preference_dir(full.parent)


def _mentions_preferences(tokens, cwd):
    """Whether the words name a preference file: written out (quotes, «+» and spaces dropped, so 'prefer'+'ences.md'
    counts too), or as a wildcard that matches it in a preference folder or in a folder held in a variable."""
    flat = re.sub(r"['\"+\s\\]", "", " ".join(tokens)).lower()
    homes = {re.sub(r"['\"+\s\\]", "", s).lower() for s in (str(home()), str(_real(home())), ".profe-nakama")}
    if PREFERENCES in flat and any(h in flat for h in homes):
        return True           # a preference file named with the plugin's folder (another project's file is not one)
    here = Path(cwd or ".")
    for seg in _segments(tokens):
        if seg[0] == "cd" and len(seg) > 1:
            here = Path(seg[1]) if os.path.isabs(seg[1]) else here / seg[1]
            continue
        for t in seg:
            if PREFERENCES in re.sub(r"['\"+\s\\]", "", t).lower() and \
                    preference_file(Path(t) if os.path.isabs(t) else here / os.path.basename(t)):
                return True   # a plain «preferences.md» in a preference folder (after a `cd`)
    if PREFERENCES in flat and _preference_dir(Path(cwd or ".")):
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
            try:
                matches = fnmatch.fnmatch(PREFERENCES, pattern.lower())
            except Exception:   # a malformed wildcard («[z-a]»): treated as one that may match (review recheck)
                matches = True
            if not matches:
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
UPDATE_NOTE = ("Si el que llama es un miembro de la tripulación y aun así ve este mensaje, Claude Code no está "
               "informando quién llama (agent_id y agent_type, desde la versión 2.1.69): hay que actualizar Claude Code.")


def _is_crew(data):
    """A crew subagent: Claude Code sets both «agent_id» and «agent_type» inside a subagent. «agent_type» alone is
    also present in the main conversation of `claude --agent …`, which is not a crew member."""
    return bool(data.get("agent_id")) and str(data.get("agent_type") or "").startswith(CREW)


def _is_kuma(data):
    return bool(data.get("agent_id")) and data.get("agent_type") == KUMA


def _cleanup_args_ok(seg):
    """kuma's cleanup works only on paths inside the teacher's hidden folder (topics, backups, old versions) or the
    plugin data folder; never on a material folder or anything else."""
    _, args = _launcher(seg)
    h = _real(home())
    for k, a in enumerate(args):
        if a.startswith("--data") and not plugin_data(a.split("=", 1)[1] if "=" in a else
                                                      (args[k + 1] if k + 1 < len(args) else "")):
            return False
        if "CLAUDE_PLUGIN_DATA" in a and ".." in a:
            return False
        if os.path.isabs(a) and not inside(a, h) and "CLAUDE_PLUGIN_DATA" not in a and \
                not inside(a, _real(os.environ.get("CLAUDE_PLUGIN_DATA") or h)):
            return False
    return True
DELETERS = {"rm", "rmdir", "unlink", "shred", "srm", "trash", "trash-put", "gvfs-trash", "diskutil", "tmutil", "newfs", "fdisk"}
DELETE_CODE = re.compile(r"\bunlink\b|\brmtree\b|\bremovedirs\b|\bos\.remove\b|\bos\.rmdir\b|\.rmdir\s*\(|send2trash|"
                         r"\bto_trash\b|trashItemAtURL|removeItemAt(?:Path|URL)|\bfs\.(?:rm|rmSync|rmdir|rmdirSync)\b|"
                         r"FileUtils\.(?:rm|remove)|\bclean_safe\b|\bcleanup\.(?:remove|delete|sent)\b|"
                         r"\bdelete\b[^\n]{0,40}\b(?:file|folder|POSIX)\b", re.I)
RAW_DELETE = re.compile(r"(?:^|[\s;&|(`])(?:\S*/)?(?:rm|rmdir|unlink|shred)(?=$|[\s;&|)`])")
CLEANUP_DELETES = {"clean-safe", "remove"}


def _unquoted(command):
    return re.sub(r"'[^']*'|\"(?:[^\"\\]|\\.)*\"", " ", command)


def _segment_deletes(words):
    """Whether one simple command deletes something (code run any other way is refused before: code_refusal)."""
    verb, args = _verb(_words(words))
    if not verb:
        return False
    if verb in DELETERS or (verb == "gio" and any(a in ("trash", "remove") for a in args)):
        return True
    if verb == "find" and "-delete" in args:
        return True
    if verb == "git" and any(a in ("clean", "rm") for a in args):
        return True
    if verb == "rsync" and any(a.startswith(("--delete", "--remove-source-files")) for a in args):
        return True
    if verb == "mv" and args and re.search(r"(?:^|/)\.?Trash(?:/|$)", args[-1], re.I):
        return True
    return False


def deletions(command, cwd):
    """(deletes by hand, the plugin's cleanup calls that delete) of a terminal command."""
    plain = _plain(command)
    tokens = _tokens(plain)
    by_hand, cleanup = bool(RAW_DELETE.search(_unquoted(plain))), []
    here = Path(cwd or ".")
    for seg in _segments(tokens):
        if seg[0] == "cd" and len(seg) > 1:
            here = Path(seg[1]) if os.path.isabs(seg[1]) else here / seg[1]
            continue
        name, args = _launcher(seg)
        if name in ("cleanup.py", "trash.py"):
            if name == "trash.py" or (args and args[0] in CLEANUP_DELETES):
                cleanup.append(seg)
            continue
        if name:
            # a plugin program: building and delivering documents is never a deletion; a work script runs in the
            # launcher's cage, which refuses every deletion outside the topic's hidden folder (launcher/sandbox.py)
            continue
        if any(t.endswith("cleanup.py") for t in seg) and any(a in CLEANUP_DELETES for a in seg):
            by_hand = True    # the cleanup program run some other way (a copy, another interpreter)
        if _segment_deletes(seg):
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
    return _material_of(folder) is not None


AGENT_FIELDS_SINCE = (2, 1, 69)   # Claude Code changelog 2.1.69: «Added agent_id (for subagents) and agent_type … to
                                  # hook events»


def claude_version(data):
    """The Claude Code version that writes this session's transcript (each entry carries «version»), read from its
    last 64 KB; None when unknown."""
    try:
        with open(data.get("transcript_path") or "", "rb") as fh:
            fh.seek(0, 2)
            fh.seek(max(0, fh.tell() - 65536))
            found = re.findall(rb'"version"\s*:\s*"(\d+)\.(\d+)\.(\d+)"', fh.read())
        return tuple(int(x) for x in found[-1]) if found else None
    except (OSError, TypeError, ValueError):
        return None


def old_claude(data):
    """A Claude Code too old to say which agent calls (no agent fields in hook input): the crew cannot be told apart
    from the main conversation, so the crew rule degrades and delivery never stops; kuma's deletions stay refused."""
    version = claude_version(data)
    return version is not None and version < AGENT_FIELDS_SINCE and not data.get("agent_type")


def in_job(data, command):
    """Whether a call belongs to a profe-nakama job: a crew subagent, or a call working in a material folder or in the
    teacher's hidden folder, or naming a path inside them."""
    if _is_crew(data):
        return True
    cwd, h = data.get("cwd") or "", _real(home())
    if cwd and (inside(cwd, h) or _material_folder(cwd)):
        return True
    # A path of a job named anywhere in the command makes it a job (review should-fix 5): absolute, relative to the
    # working folder or to a `cd`, held in a variable, or under any «.profe-nakama» folder.
    here = Path(cwd or ".")
    for seg in _segments(_tokens(_plain(command))):
        for t in seg:
            for c in [t] + ([t.split("=", 1)[1]] if "=" in t else []):
                if "/.profe-nakama" in c:
                    return True
                if not c or c.startswith("-") or len(c) > 4096:
                    continue
                p = Path(c) if os.path.isabs(c) else here / c
                if inside(p, h) or ((os.path.isabs(c) or "/" in c or c in ("..", ".")) and _material_folder(p)):
                    return True
        if seg[0] == "cd" and len(seg) > 1:
            here = Path(seg[1]) if os.path.isabs(seg[1]) else here / seg[1]
            continue
        # a script the command runs (`python3 d.py`, `bash d.sh`, `./d.sh`): the paths it names count too
        words = _words(seg)
        verb, rest = _verb(words)
        raw = (words or [""])[0]
        text = ""
        name, args = _launcher(seg)
        if name == LOCAL:
            text = _local_text(args, here)
        elif verb and (verb in SHELLS or INTERPRETERS.match(verb)):
            text = _code_of(rest, str(here))
        elif "/" in raw:
            text = _script_text(raw, str(here))
        if text and ("/.profe-nakama" in text or str(_real(home())) in text or str(home()) in text or
                     any(_kind(Path(p)) for p in re.findall(r"['\"](/[^'\"\n]{2,})['\"]", text)[:200])):
            return True
    # A session where luffy was loaded earlier does not make another project's work a job (recheck should-fix 6): the
    # paths a command touches decide, never the session alone.
    return False


def deletion_refusal(data):
    """The refusal of a deletion that does not come from kuma's cleanup program, or None."""
    command = (data.get("tool_input") or {}).get("command") or ""
    by_hand, cleanup = deletions(command, data.get("cwd"))
    if (not by_hand and not cleanup) or not in_job(data, command):
        return None
    if _is_kuma(data):
        if not by_hand and kuma_call_is_clean(command) and all(_cleanup_args_ok(seg) for seg in cleanup):
            return None
        return _deny("Kuma borra solo con cleanup.py, en una llamada sola y con las rutas exactas que dio la revisión: "
                     "nunca un comodín, un cd, otra orden encadenada ni una ruta guardada en una variable, y nunca a "
                     "mano (kuma, «Hard rules»).")
    return _deny("En un trabajo de profe-nakama solo kuma borra, con su programa de limpieza (nota 79). No borres, "
                 "vacíes ni mandes a la Papelera nada: un archivo temporal se deja donde está (kuma lo limpia después "
                 "de cada aprobación) y una carpeta de trabajo que ya tiene archivos no se vacía: usá otra nueva. Si "
                 "hace falta quitar algo más, devolvelo a luffy para que lance a kuma. " + UPDATE_NOTE)


# ---------------------------------------------------------------- the crew is always launched (S4, 2026-11-21)
# What luffy's own rules have it run in the main conversation (luffy SKILL.md and references): the job's folders and
# memory, the version notice, the catalog checks after a result, the approved copies, the deck fingerprints, the
# failure notices, the preferences, the setup and the Unsplash key. Everything else that builds, checks, fixes or
# delivers a document belongs to the crew member that owns it.
LUFFY_RUNS = {SETUP, "topic.py", "nakama.py", "job_context.py", "version_check.py", "versions.py", "diagnosis.py", "catalog.py",
              "approved.py", "fingerprints.py", "report_failure.py", "preferences.py", "preflight.py", "unsplash_key.py",
              "setup_environment.py", "cleanup.py", "stamp.py", "identity.py", "name_fit.py"}
OWNERS = {"anthology_docx": "robin", "finish_anthology": "robin", "summary_docx": "clover",
          "questionnaire_docx": "usopp", "practice_docx": "brook", "specialty_share": "brook",
          "presentation_pptx": "nami", "pptx_engine": "nami", "pptx_merge": "nami", "pptx_icons": "nami",
          "pptx_checks": "nami", "preview": "nami", "free_images": "nami", "project_docx": "sanji",
          "exam_docx": "zoro", "teaching_plan_docx": "franky"}


def _document_modules():
    """The plugin's programs and modules luffy never runs itself."""
    names = {p.stem for p in (ROOT / "scripts").glob("*.py")} | set(OWNERS)
    return sorted(names - {n[:-3] for n in LUFFY_RUNS} - {"guard_plugin", "trash"})


def _names_module(text, modules):
    """The first document module the text uses: imported, named as «<name>.py», loaded by name, or (for names with
    «_», which never appear by chance) named at all; quotes, «+» and spaces dropped first, so 'exam_'+'docx' counts."""
    flat = re.sub(r"['\"+\s\\]", "", text)
    for name in modules:
        n = re.escape(name)
        if re.search(rf"\b(?:import|from)\s+[\w\s,.]*?\b{n}\b", text) or re.search(rf"\b{n}\.py\b", flat) or \
                re.search(rf"(?:import_module|__import__|run_module|run_path)\(\S*{n}\b", flat) or \
                ("_" in name and re.search(rf"\b{n}\b", flat)):
            return name
    return None


def _material_of(path):
    """The material folder (the one holding «Nakama.txt» or the old marker) at or above a path, or None."""
    for d in [_real(path), *_real(path).parents][:12]:
        if (d / "Nakama.txt").is_file() or (d / ".profe-nakama").is_file():
            return d
    return None


def _crew_reason(name=None):
    owner = OWNERS.get(name or "")
    who = f"a {owner}, dueño de ese documento" if owner else "al miembro de la tripulación dueño del documento"
    return _deny(f"En un trabajo de profe-nakama la conversación principal no arma, corrige ni entrega documentos: "
                 f"lanzá {who} (luffy, «Launching the crew»), con su traspaso corto. Luffy solo corre los programas "
                 f"que sus reglas le dan (topic, nakama, versions, diagnosis, catalog, approved, fingerprints, "
                 f"report_failure, preferences, preflight, unsplash_key).")


def crew_refusal(data):
    """The refusal when the main conversation of a job builds, fixes or delivers a document itself, or None."""
    if _is_crew(data) or old_claude(data):
        return None                # a crew subagent does its own work; any other agent counts as the main conversation
    tool_input = data.get("tool_input") or {}
    if "command" not in tool_input:
        target = tool_input.get("file_path") or tool_input.get("notebook_path")
        return _crew_reason() if target and _material_of(Path(target).expanduser().parent) else None
    command = tool_input.get("command") or ""
    if not in_job(data, command):
        return None
    plain = _plain(command)
    modules = _document_modules()
    for seg in _segments(_tokens(plain)):
        name, args = _launcher(seg)
        if name:
            if name not in LUFFY_RUNS or (name == "stamp.py" and "--read" not in args):
                return _crew_reason(name[:-3])
            continue
        verb, rest = _verb(_words(seg))
        if not verb or verb in READ_ONLY:
            continue
        found = _names_module(" ".join(seg), modules)
        if found:
            return _crew_reason(found)
        if re.search(r"(?:^|/)scripts/launcher/pn\.cmd\b", " ".join(seg)):
            return _crew_reason()  # the launcher in a form that hides which program it runs
    folders = {f for f in [_material_of(data.get("cwd") or ".")] + [_material_of(os.path.dirname(t))
                                                                     for t in _tokens(plain) if os.path.isabs(t)] if f}
    if any(writes_inside(command, data.get("cwd"), f) for f in folders):
        return _crew_reason()
    return None


# ---------------------------------------------------------------- consent proven by the transcript (review blocker 1)
SCOPE_QUESTION = "¿Para qué materiales desea guardarlo?"
STOP_QUESTION = "Profe-nakama está pensado para que su criterio experto"
# The whole «No me pregunte más» question with its warning (luffy rule 7; creator, L159: «Si por favor añade eso»):
# only <IA> changes.
STOP_WHOLE = re.compile(
    r"profe-nakama está pensado para que su criterio experto se aplique al revisar y aprobar cada documento antes de "
    r"empezar el siguiente: así se cuida la calidad del material y el uso de su plan de [^.?¿]+\. si prefiere que "
    r"siga sin preguntarle, puedo guardarlo como preferencia suya, pero no podemos garantizar que todo funcione bien "
    r"ni la calidad que asegura profe-nakama\. ¿desea que siga sin preguntarle\?")
SCOPE_ANSWERS = ("Solo para el material de esta carpeta", "Para este y futuros materiales de profe-nakama")
STOP_ANSWER = "Sí, seguir sin preguntar"
# A request against a rule forces the plugin (creator, nota 83); a preference is removed only after the teacher
# confirmed that very line (creator, 2026-11-30).
FORCE_QUESTION = "Lo que pide va contra una regla de profe-nakama"
FORCE_ANSWERS = ("Sí, forzar solo en el material de esta carpeta", "Sí, forzar en este y futuros materiales de profe-nakama")
REMOVE_QUESTION = "Se quitará:"
# The preference lines a material carried from another computer (preferences.py import).
IMPORT_QUESTION = "Estas preferencias de su material no están en las suyas:"
IMPORT_END = "¿Las agrega a las suyas?"
IMPORT_ANSWERS = ("Sí, agregarlas", "No, ninguna")
REMOVE_ANSWER = "Sí, quitarla"


QUOTES = str.maketrans({c: '"' for c in "“”«»„‟″〝〞＂"} | {c: "'" for c in "‘’‚‛′＇`´"})


def _norm(text):
    """Comparison form (recheck of 3a4bfa8, should-fix 1): Unicode NFC, every kind of quote mark as a plain one,
    spacing collapsed, case folded."""
    import unicodedata
    return " ".join(unicodedata.normalize("NFC", str(text or "")).translate(QUOTES).split()).casefold()


def _same(a, b):
    return _norm(a) == _norm(b)


INJECTED = re.compile(r"<(system-reminder|task-notification|command-[\w-]+|local-command-[\w-]+|bash-[\w-]+|"
                      r"user-prompt-submit-hook|[\w-]*hook[\w-]*)>.*?</\1>", re.S | re.I)


@functools.lru_cache(maxsize=8)
def _events(transcript, size, mtime):
    """The conversation, in order: ("answer", question, label), ("typed", text) and ("save", tool_use_id) events, read
    from the transcript Claude Code writes (cached by size and time: it is read again only when it grew)."""
    out = []
    try:
        with open(transcript, encoding="utf-8", errors="ignore") as fh:
            for line in fh:
                compact = line.replace(" ", "")
                is_user = '"type":"user"' in compact
                if not is_user and not any(n in line for n in ("preferences.py", "identity.py", "name_fit.py")):
                    continue
                try:
                    e = json.loads(line)
                except ValueError:
                    continue
                if e.get("isSidechain"):
                    continue
                content = (e.get("message") or {}).get("content")
                if e.get("type") == "assistant":
                    for b in content if isinstance(content, list) else []:
                        command = str(((b or {}).get("input") or {}).get("command") or "") if isinstance(b, dict) else ""
                        if b.get("type") == "tool_use" and re.search(
                                r"(?:preferences\.py\W+(?:save|stop-asking|force|remove|import)|"
                                r"identity\.py\W+(?:start|install|change|keep|adopt|unlock|dismiss)|"
                                r"name_fit\.py\W+force)", command):
                            out.append(("save", b.get("id")))
                    continue
                if e.get("type") != "user" or e.get("isMeta"):
                    continue
                result = e.get("toolUseResult")
                if isinstance(result, dict) and isinstance(result.get("answers"), dict):
                    calls = sum(1 for e in out if e[0] == "call")
                    out.append(("call", calls))
                    out += [("answer", q, a, calls) for q, a in result["answers"].items()]
                    continue
                if isinstance(content, list):
                    if any(isinstance(b, dict) and b.get("type") == "tool_result" for b in content):
                        continue
                    content = " ".join(b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text")
                if isinstance(content, str):
                    text = " ".join(INJECTED.sub(" ", content).split())   # only what the teacher typed
                    if text:
                        out.append(("typed", _norm(text)))
    except (OSError, TypeError):
        pass
    return tuple(out)


def _conversation(transcript):
    try:
        st = os.stat(transcript)
    except (OSError, TypeError, ValueError):
        return ()
    return _events(transcript, st.st_size, st.st_mtime)


def _options(args):
    out, k = {}, 0
    while k < len(args):
        if args[k].startswith("--") and k + 1 < len(args):
            out[args[k]] = args[k + 1]
            k += 2
        else:
            k += 1
    return out


def consent_refusal(data, args):
    """Why a preferences.py call is refused, or None (review blocker 1 and recheck should-fix 5): only the main
    conversation saves a preference; only with the most recent button answer, given to the fixed preference question
    with that same option; once per answer; with words the teacher typed before that answer, as whole words, in a
    message of their own (injected reminders and notices are not the teacher's words)."""
    if data.get("agent_id") or data.get("agent_type"):
        return "Solo luffy, en la conversación principal, guarda preferencias, después de preguntarle a la persona docente."
    opts = _options(args[1:])
    events = _conversation(data.get("transcript_path") or "")
    answers = [k for k, e in enumerate(events) if e[0] == "answer"]
    if not answers:
        return "No hay una respuesta de la persona docente a la pregunta fija de preferencias."
    # the last AskUserQuestion call may hold several questions: the fixed one is found among all its answers
    last_call = events[answers[-1]][3]
    in_call = [k for k in answers if events[k][3] == last_call]
    fixed_q = lambda q: any(str(_norm(q)).startswith(_norm(s)) for s in (FORCE_QUESTION, REMOVE_QUESTION,
                                                                           IMPORT_QUESTION)) or _same(q, SCOPE_QUESTION)
    last = next((k for k in in_call if fixed_q(events[k][1])), in_call[-1])
    _, question, label, _ = events[last]
    last = in_call[-1]
    if not _same(label, opts.get("--confirmation" if args[:1] == ["remove"] else "--answer")):
        return "La última respuesta de la persona docente no es la que se pasó en --answer."
    if any(e[0] == "save" and e[1] != data.get("tool_use_id") for e in events[last + 1:]):
        return "Esa respuesta ya se usó para guardar una preferencia: una respuesta, una preferencia."
    if any(e[0] == "typed" for e in events[last + 1:]):
        return "La persona docente escribió algo después de responder: esa respuesta ya no vale para guardar."
    if args[:1] == ["stop-asking"]:
        before = [k for k in answers if events[k][3] < last_call]
        earlier = events[before[-1]] if before else ("", "", "", 0)
        if not (_same(question, SCOPE_QUESTION) and any(_same(label, a) for a in SCOPE_ANSWERS)
                and STOP_WHOLE.fullmatch(_norm(earlier[1])) and _same(earlier[2], STOP_ANSWER)):
            return "La persona docente no respondió las dos preguntas fijas de «No me pregunte más»."
        return None
    if args[:1] == ["import"]:
        shown = _norm(question)
        lines = [args[k + 1] for k, a in enumerate(args[:-1]) if a == "--line"]
        if not (shown.startswith(_norm(IMPORT_QUESTION)) and shown.endswith(_norm(IMPORT_END))
                and any(_same(label, a) for a in IMPORT_ANSWERS)):
            return "La última pregunta respondida no es la pregunta fija de las preferencias que trae el material."
        if not lines or any(_norm(l) not in shown for l in lines):
            return "--line no es una de las preferencias que la pregunta fija le mostró a la persona docente."
        return None
    if args[:1] == ["remove"]:
        line = _norm(opts.get("--line") or "")
        if not (_norm(question).startswith(_norm(REMOVE_QUESTION)) and _same(label, REMOVE_ANSWER)):
            return "La última pregunta respondida no es la pregunta fija para quitar una preferencia."
        if not line or line not in _norm(question):
            return "--line no es la preferencia que la pregunta fija le mostró a la persona docente."
        return None
    if args[:1] == ["force"]:
        fixed = _norm(question).startswith(_norm(FORCE_QUESTION)) and any(_same(label, a) for a in FORCE_ANSWERS)
        if fixed:
            why = _force_binding(question, args[1:])
            if why:
                return why
    else:
        fixed = _same(question, SCOPE_QUESTION) and any(_same(label, a) for a in SCOPE_ANSWERS)
    if not fixed:
        return "La última pregunta respondida no es la pregunta fija de preferencias."
    # the teacher's words without ` $ \ on both sides: a key pressed by mistake never stops a save, and those signs never
    # reach the command (creator, L160: «que el texto vaya sin ellos a las preferencias y listo»)
    # (_norm already turned ` into ', so the comparison leaves out every ' too, on both sides)
    unsigned = lambda text: " ".join(re.sub(r"[`'$\\]", "", text or "").split())
    words = unsigned(_norm(opts.get("--words")))
    pattern = re.compile(r"(?<!\w)" + re.escape(words) + r"(?!\w)") if words else None
    typed = [unsigned(e[1]) for e in events[:last] if e[0] == "typed"]
    if not pattern or not any(pattern.search(t) for t in typed):
        return ("--words no son palabras enteras que la persona docente escribió, tal cual, antes de responder la "
                "pregunta de preferencias.")
    return None


def _unaccented(text):
    """Comparison form without accents: «antologia» is «antología»."""
    import unicodedata
    text = unicodedata.normalize("NFKD", _norm(text))
    return "".join(c for c in text if not unicodedata.combining(c))


FORCE_PIECE = r'en ([^.,;:()"]+?) profe-nakama deja de responder por esa parte \(control "([^"]+)"\)'
FORCE_NAMES = {"todos": "todos los documentos", "word": "los documentos word"}


def _force_parts(args):
    """{(document, control)} a force call saves: each --part «<mark>=<control>», and the --document with --control."""
    out, k = set(), 0
    opts = _options(args)
    while k < len(args):
        if args[k] == "--part" and k + 1 < len(args):
            document, _, name = str(args[k + 1]).partition("=")
            out.add((document, name))
            k += 2
        else:
            k += 1
    if opts.get("--document") or opts.get("--control"):
        out.add((opts.get("--document") or "", opts.get("--control") or ""))
    norm = lambda d: FORCE_NAMES.get(_unaccented(d).strip(), _unaccented(d).strip())
    return {(norm(d), _unaccented(c).replace(" ", "")) for d, c in out}


def _force_binding(question, args):
    """Why the parts of a force call are not, exactly, the ones the forcing question showed the teacher, or None. The
    question shows each part in its fixed place, after «forzando el plugin, pero»: «en <documento> profe-nakama deja de
    responder por esa parte (control «<id>»)», several joined by « y » (creator, L155: «Máximo 50 diapositivas y los
    word deben ser en letra calibri»); «todos los documentos» is todos, «los documentos Word» is word. A document or
    control named only in the rule explained before it never counts."""
    q = _unaccented(question)
    whole = re.fullmatch(r"lo que pide va contra una regla de profe-nakama: .+?\. puedo hacerlo forzando el plugin, "
                         r"pero (.+) y no podemos garantizar que funcione bien\. ¿desea forzarlo\?", q)
    # the whole fixed question, with its whole warning (creator, L156: «siempre se le advierte que eso forzará al
    # plugin…?»), and its fixed parts once: a second «forzando el plugin, pero» never chooses what is saved
    if not whole or q.count("forzando el plugin, pero ") != 1 or q.count("no podemos garantizar") != 1:
        return ("La pregunta no es, entera, la pregunta fija de forzar, con su aviso: «Lo que pide va contra una regla "
                "de profe-nakama: … Puedo hacerlo forzando el plugin, pero en <documento> profe-nakama deja de "
                "responder por esa parte (control «<id>») y no podemos garantizar que funcione bien. ¿Desea forzarlo?»")
    segment = whole.group(1).strip()
    if not re.fullmatch(FORCE_PIECE + r"(?: y " + FORCE_PIECE + r")*", segment):
        return ("La pregunta fija de forzar no muestra cada parte en su lugar: «en <documento> profe-nakama deja de "
                "responder por esa parte (control «<id>»)».")
    shown = {(d.strip(), c.replace(" ", "")) for d, c in re.findall(FORCE_PIECE, segment)}
    called = _force_parts(args)
    if not called or called != shown:
        return ("--part (documento y control) no es, exactamente, lo que la pregunta fija de forzar le mostró a la "
                "persona docente: cada parte mostrada, y ninguna más.")
    return None


REQUEST_REASON = ("«pedido_docente» no son palabras que la persona docente escribió: copie tal cual, en «pedido_docente», "
                  "las palabras del mensaje en que el docente pidió esa imagen; si el docente no la pidió, quite "
                  "«pedido_docente» y elija una imagen marcada como contenido.")


def _requests(value):
    """Every `pedido_docente` string in an exam spec, at any depth."""
    if isinstance(value, dict):
        for key, inner in value.items():
            if key == "pedido_docente" and isinstance(inner, str):
                yield inner
            else:
                yield from _requests(inner)
    elif isinstance(value, list):
        for inner in value:
            yield from _requests(inner)


NEGATIONS = {"no", "sin", "ni", "nunca", "jamás", "jamas", "excepto", "salvo", "menos"}


def _main_transcript(data):
    """The main conversation's transcript: a crew member's hook may carry its own file,
    <session>/subagents/<agent>.jsonl, next to the main <session>.jsonl (final review, N5)."""
    path = Path(data.get("transcript_path") or "")
    if path.parent.name == "subagents":
        main = path.parent.parent.with_suffix(".jsonl")
        if main.is_file():
            return str(main)
    return str(path) if str(path) not in ("", ".") else ""


def _asked(words, said):
    """Whether `words` appear, as whole words and not negated (no, sin, nunca… among the three words before), in
    any of the teacher's texts."""
    pattern = re.compile(r"(?<!\w)" + re.escape(words) + r"(?!\w)")
    for text in said:
        for m in pattern.finditer(text):
            if not NEGATIONS & set(re.findall(r"\w+", text[:m.start()])[-3:]):
                return True
    return False


def request_refusal(data, command):
    """A picture the teacher asked for (creator, L85/L87): an exam or practice build whose spec carries `pedido_docente` runs only
    when those words are whole words the teacher really wrote in the main conversation (typed, or written as an answer
    to a question), never words the AI put there and never words the teacher negated. The spec is the first argument
    of exam_docx.py or practice_docx.py, as the program reads it, from the folder the command is in; a spec that cannot be read is refused
    (final review, B2)."""
    here = data.get("cwd") or ""
    plain = _plain(command)
    earlier = False
    for seg in _segments(_tokens(plain)):
        if seg[0] == "cd" and len(seg) > 1:
            here = seg[1] if os.path.isabs(seg[1]) else os.path.join(here, seg[1])
            continue
        name, args = _launcher(seg)
        if name not in ("exam_docx.py", "practice_docx.py") or not args:
            earlier = True
            continue
        spec = os.path.expanduser(args[0])
        path = spec if os.path.isabs(spec) else os.path.join(here, spec)
        if not os.path.lexists(path) and not earlier and "<<" not in plain and "<(" not in plain:
            continue                       # nothing runs before it to make the file: the build itself fails
        if os.path.lexists(path) and not os.path.isfile(path):
            path = ""                      # /dev/stdin, a pipe: what the build reads is not what the guard sees
        try:
            with open(path, encoding="utf-8") as fh:
                requests = list(_requests(json.load(fh)))
        except (OSError, ValueError):
            return _deny("No se pudo leer la especificación («" + args[0] + "») antes de armar el documento: "
                         "escríbala primero, en su propio paso, y pásela como primer argumento de " + name
                         + ", con su ruta completa.")
        if not requests:
            continue
        events = _conversation(_main_transcript(data))
        said = [e[1] for e in events if e[0] == "typed"] + [_norm(e[2]) for e in events if e[0] == "answer"]
        for words in requests:
            words = _norm(words)
            if not words or not _asked(words, said):
                return _deny(REQUEST_REASON)
    return None


PREFERENCE_FLAGS = {"import": {"--answer", "--line", "--material"},
                    "save": {"--answer", "--document", "--words", "--material"},
                    "stop-asking": {"--confirmation", "--answer", "--material"},
                    "force": {"--answer", "--part", "--document", "--control", "--words", "--material"},
                    "remove": {"--line", "--confirmation", "--material"}}
SHELL_REASON = ("Una orden de preferencias va sin nada que la terminal cambie antes de correrla: sin $, `, \\, llaves "
                "{ }, comodines (* ? [) fuera de comillas. Escriba cada valor entre comillas tal cual; las palabras de "
                "la persona docente van sin $, ` ni \\ (se guardan sin ellos).")


def _shell_changes(command, program="preferences.py"):
    """Whether bash or zsh would change the words of this command before running it, so the guard would not see what
    the program gets (verifier, L156: «{--part,todos=encima}», «$'--part'»): outside single quotes $ (variables,
    $'…', $(…)), backquotes and backslashes; outside any quote, braces and wildcards; a quote left open. The
    launcher's own two variables are the only ones allowed."""
    # the launcher's two variables only before «preferences.py», whole (recheck, L157: «$CLAUDE_PLUGIN_DATAX»,
    # «$CLAUDE_PLUGIN_DATA[0]», a value assigned in the same command), never assigned and never in a value
    at = command.find(program)
    if at < 0:
        return True
    launcher = re.sub(r"\$\{CLAUDE_PLUGIN_(?:ROOT|DATA)\}|\$CLAUDE_PLUGIN_(?:ROOT|DATA)(?![\w\[:{])", "PLUGIN",
                      command[:at])
    command = launcher + command[at:]
    if "CLAUDE_PLUGIN_" in command:
        return True
    quote = None
    for c in command:
        if quote == "'":
            quote = None if c == "'" else quote
        elif c in "$`\\":
            return True
        elif quote == '"':
            quote = None if c == '"' else quote
        elif c in "'\"":
            quote = c
        elif c in "{}*?[()<>&|;\n":   # also anything that joins, groups or redirects commands
            return True
    return quote is not None


def _stray_arguments(args):
    """Why the words of a preferences.py call are not all «--flag value» pairs it knows, or None: the guard and the
    program must read the same parts (verifier, L156: a stray «--zzz» made the program skip a part)."""
    known, k, seen = PREFERENCE_FLAGS.get(args[0] if args else "", set()), 1, set()
    while k < len(args):
        flag = args[k]
        if flag not in known or k + 1 >= len(args) or args[k + 1].startswith("--"):
            return f"«{flag}» no es una opción de preferences.py {args[0]} seguida de su valor."
        if flag not in ("--part", "--line" if args[0] == "import" else "--part") and flag in seen:
            return f"«{flag}» va una sola vez."
        seen.add(flag)
        k += 2
    return None


def preferences_call_refusal(data, command):
    calls = [(n, a) for n, a in (_launcher(seg) for seg in _segments(_tokens(_plain(command))))
             if n == "preferences.py" and a[:1] in (["save"], ["stop-asking"], ["force"], ["remove"], ["import"])]
    if len(calls) > 1:
        return _deny("Una sola preferencia por orden, con su propia respuesta. " + PREFERENCES_REASON)
    # a command that names preferences.py with a verb that writes is a preference call even when the words above did
    # not find it (recheck, L160: «dirname() ( … );» glued «);» to the call, which then went unseen)
    named = "preferences.py" in command and re.search(r"(?<![\w-])(?:save|stop-asking|force|remove|import)(?![\w-])", command)
    if named and not calls:
        return _deny("Una orden de preferencias va sola, sin otra orden antes ni después. " + PREFERENCES_REASON)
    if calls and _shell_changes(command):
        return _deny(SHELL_REASON + " " + PREFERENCES_REASON)
    # the call goes alone: nothing before or after it can change what runs (recheck, L159: a «dirname() (…)» function
    # defined first made the launcher run another copy that added a part)
    if calls and len(_segments(_tokens(_plain(command)))) != 1:
        return _deny("Una orden de preferencias va sola, sin otra orden antes ni después. " + PREFERENCES_REASON)
    for _, args in calls:
        why = _stray_arguments(args) or consent_refusal(data, args)
        if why:
            return _deny(why + " " + PREFERENCES_REASON)
    return None


# ---------------------------------------------------------------- the material's identity (grupo 9)
IDENTITY_GATED = {"start", "install", "change", "keep", "adopt", "unlock", "dismiss"}
IDENTITY_REASON = ("La identidad de un material (la persona docente, el colegio y el escudo) cambia solo con identity.py "
                   "(luffy, references/preferences.md): después de que la persona docente respondió, en la conversación "
                   "principal, la pregunta fija de ese paso, una respuesta por orden.")


NAME_FIT_REASON = ("Un nombre que pasa su máximo de caracteres queda forzado solo con name_fit.py force, después de que la "
                   "persona docente respondió, en la conversación principal, la pregunta fija de forzar el nombre.")


def _template_match(template, question):
    """The groups of a fixed question's text («{name}» placeholders) that `question` fills in, or None."""
    pieces = re.split(r"\{(\w+)\}", _norm(template))
    regex = "".join(re.escape(p) if k % 2 == 0 else f"(?P<{p}>.+?)" for k, p in enumerate(pieces))
    found = re.fullmatch(regex, _norm(question))
    return found.groupdict() if found else None


def identity_consent_refusal(data, args):
    """Why an identity.py call that decides a material's identity is refused, or None: only the main conversation, only
    with the most recent button answer given to the fixed question of that verb (with that scope), once per answer."""
    import identity
    if data.get("agent_id") or data.get("agent_type"):
        return "Solo luffy, en la conversación principal, decide la identidad de un material, después de preguntarle a la persona docente."
    verb, opts = args[0], _options(args[1:])
    if verb == "adopt" and not opts.get("--choose"):
        # only documents that exist and agree are adopted without a question; with none, or with documents that
        # disagree, the teacher decides (start or the choice of Q_OLD)
        try:
            docentes, colegios, pairs, _ = identity.read_documents(opts.get("--material") or "")
        except Exception:
            docentes, colegios, pairs = [], [], []
        if (docentes or colegios) and not identity._old_options(docentes, colegios, pairs):
            return None
        return ("Sin documentos entregados, o con documentos que dicen cosas distintas, la identidad la decide la "
                "persona docente: se empieza con la pregunta fija (start) o se elige entre lo que dicen los documentos.")
    events = _conversation(data.get("transcript_path") or "")
    answers = [k for k, e in enumerate(events) if e[0] == "answer"]
    if not answers:
        return "No hay una respuesta de la persona docente a la pregunta fija de identidad."
    last = answers[-1]
    _, question, label, _ = events[last]
    if not _same(label, opts.get("--answer")):
        return "La última respuesta de la persona docente no es la que se pasó en --answer."
    if any(e[0] == "save" and e[1] != data.get("tool_use_id") for e in events[last + 1:]):
        return "Esa respuesta ya se usó: una respuesta, una orden."
    if any(e[0] == "typed" for e in events[last + 1:]):
        return "La persona docente escribió algo después de responder: esa respuesta ya no vale."
    for template, accepted, only, kind in identity.FIXED[verb]:
        groups = _template_match(template, question)
        if groups is None:
            continue
        ok = False
        for a in accepted:
            if a == "{lista}":
                ok = ok or any(_norm(label) == item for item in groups["lista"].split("; "))
                continue
            expect = _norm(a)
            for name, value in groups.items():
                expect = expect.replace("{" + name + "}", value)
            ok = ok or _norm(label) == expect
        if not ok:
            continue
        if _norm(opts.get("--only") or "") != _norm(only or ""):
            return "El alcance (--only) de la orden no es el de la pregunta fija que la persona docente respondió."
        if kind not in (None, "any") and opts.get("--kind") != kind:
            return "El tipo (--kind) de la orden no es el de la pregunta fija que la persona docente respondió."
        if verb in ("unlock", "dismiss") and _norm(opts.get("--document") or "") != groups["documento"]:
            return "--document no es el documento que la pregunta fija le mostró a la persona docente."
        return None
    return "La última pregunta respondida no es la pregunta fija de identidad de esta orden."


def identity_force_refusal(data, args):
    """Why `identity.py change --only <document> --force` is refused, or None: only the main conversation, only for a
    document the program reminded about, only after the teacher answered «Sí» to the forcing question that names the
    control of that reason, and only with the forced line that answer saved."""
    import forced
    import identity
    if data.get("agent_id") or data.get("agent_type"):
        return "Solo luffy, en la conversación principal, cambia un documento forzado, después de la respuesta de la persona docente."
    opts = _options(args[1:])
    only, material = opts.get("--only"), opts.get("--material")
    if not only or not material or opts.get("--answer"):
        return "--force va con --only <documento> y sin --answer."
    try:
        record = identity.read_record(identity._hidden(Path(material))) or {}
    except (SystemExit, Exception):   # an unlinked folder: identity._hidden exits; deny, never crash the guard
        record = {}
    entry = next((e for e in record.get("reported", []) if e["path"] == only), None)
    if entry is None:
        return "Ese documento no está entre los que el programa avisó."
    control = identity.FORCE_CONTROLS.get(entry["reason"], "idfit")
    path = Path(material) / only
    try:
        saved = control in forced.controls(identity._kind(Path(material), path), path)
    except Exception:
        saved = False
    if not saved:
        return f"Falta la preferencia forzada «{control}» que guarda la respuesta de la persona docente a la pregunta de forzar."
    events = _conversation(data.get("transcript_path") or "")
    if not any(e[0] == "answer" and _norm(e[1]).startswith(_norm(FORCE_QUESTION)) and
               _norm(f"control «{control}»") in _norm(e[1]) and any(_same(e[2], a) for a in FORCE_ANSWERS)
               for e in events):
        return f"La persona docente no respondió «Sí» a la pregunta de forzar que nombra el control «{control}»."
    return None


def identity_call_refusal(data, command):
    calls = [(n, a) for n, a in (_launcher(seg) for seg in _segments(_tokens(_plain(command)))) if n == "identity.py"]
    named = "identity.py" in command and re.search(
        r"(?<![\w-])(?:start|install|change|keep|adopt|unlock|dismiss)(?![\w-])", command)
    if named and not calls:
        return _deny("Una orden de identidad va sola, sin otra orden antes ni después. " + IDENTITY_REASON)
    gated = [(n, a) for n, a in calls if a[:1] and a[0] in IDENTITY_GATED]
    if not gated:
        return None
    if len(gated) > 1 or len(_segments(_tokens(_plain(command)))) != 1:
        return _deny("Una orden de identidad va sola, con su propia respuesta. " + IDENTITY_REASON)
    if _shell_changes(command, "identity.py"):
        return _deny(SHELL_REASON.replace("preferencias", "identidad") + " " + IDENTITY_REASON)
    import identity
    for _, args in gated:
        if args[0] == "change" and "--force" in args[1:]:
            plain = [a for a in args if a != "--force"]
            known, k = identity.FLAGS["change"], 1
            while k < len(plain):
                if plain[k] not in known or k + 1 >= len(plain) or plain[k + 1].startswith("--"):
                    return _deny(f"«{plain[k]}» no es una opción de identity.py change seguida de su valor. " + IDENTITY_REASON)
                k += 2
            why = identity_force_refusal(data, plain)
            if why:
                return _deny(why + " " + IDENTITY_REASON)
            continue
        known, k = identity.FLAGS[args[0]], 1
        while k < len(args):
            if args[k] not in known or k + 1 >= len(args) or args[k + 1].startswith("--"):
                return _deny(f"«{args[k]}» no es una opción de identity.py {args[0]} seguida de su valor. " + IDENTITY_REASON)
            k += 2
        why = identity_consent_refusal(data, args)
        if why:
            return _deny(why + " " + IDENTITY_REASON)
    return None


def name_fit_consent_refusal(data, args):
    """Why `name_fit.py force` is refused, or None: only the main conversation, only with the most recent button answer
    given to the forced question (name_fit.Q_FORCE) with the option that forces, passed in --answer, once per answer."""
    import name_fit
    if data.get("agent_id") or data.get("agent_type"):
        return "Solo luffy, en la conversación principal, fuerza un nombre, después de preguntarle a la persona docente."
    opts = _options(args[1:])
    events = _conversation(data.get("transcript_path") or "")
    answers = [k for k, e in enumerate(events) if e[0] == "answer"]
    if not answers:
        return "No hay una respuesta de la persona docente a la pregunta fija de forzar el nombre."
    last = answers[-1]
    _, question, label, _ = events[last]
    if not _same(question, name_fit.Q_FORCE) or not _same(label, name_fit.ANS_FORCE):
        return "La última respuesta de la persona docente no es «Sí» a la pregunta fija de forzar el nombre."
    if not _same(label, opts.get("--answer")):
        return "La última respuesta de la persona docente no es la que se pasó en --answer."
    if any(e[0] == "save" and e[1] != data.get("tool_use_id") for e in events[last + 1:]):
        return "Esa respuesta ya se usó: una respuesta, una orden."
    if any(e[0] == "typed" for e in events[last + 1:]):
        return "La persona docente escribió algo después de responder: esa respuesta ya no vale."
    return None


def name_fit_call_refusal(data, command):
    """The guard of name_fit.py: `check` decides nothing; `force` runs alone and only after the teacher's answer."""
    calls = [(n, a) for n, a in (_launcher(seg) for seg in _segments(_tokens(_plain(command)))) if n == "name_fit.py"]
    named = "name_fit.py" in command and re.search(r"(?<![\w-])force(?![\w-])", command)
    if named and not calls:
        return _deny("Una orden para forzar un nombre va sola, sin otra orden antes ni después. " + NAME_FIT_REASON)
    gated = [(n, a) for n, a in calls if a[:1] and a[0] == "force"]
    if not gated:
        return None
    if len(gated) > 1 or len(_segments(_tokens(_plain(command)))) != 1:
        return _deny("Una orden para forzar un nombre va sola, con su propia respuesta. " + NAME_FIT_REASON)
    if _shell_changes(command, "name_fit.py"):
        return _deny(SHELL_REASON.replace("preferencias", "nombres") + " " + NAME_FIT_REASON)
    for _, args in gated:
        k = 1
        while k < len(args):
            if args[k] not in ("--field", "--answer") or k + 1 >= len(args) or args[k + 1].startswith("--"):
                return _deny(f"«{args[k]}» no es una opción de name_fit.py force seguida de su valor. " + NAME_FIT_REASON)
            k += 2
        why = name_fit_consent_refusal(data, args)
        if why:
            return _deny(why + " " + NAME_FIT_REASON)
    return None


# ---------------------------------------------------------------- protected places (review blocker 3)
CONFIG = re.compile(r"(?:^|/)\.claude/(?:settings[^/]*\.json|plugins/|projects/|hooks|agents/|skills/|commands/|"
                    r"output-styles/)|(?:^|/)\.claude\.json\b|(?:^|/)CLAUDE(?:\.local)?\.md\b|(?:^|/)AGENTS\.md\b|"
                    r"(?:^|/)\.mcp\.json\b", re.I)
READ_TOOLS = {"Read", "Glob", "Grep", "LS", "WebFetch", "WebSearch", "TodoWrite", "TodoRead", "Task", "Agent", "Skill",
              "AskUserQuestion", "NotebookRead", "BashOutput", "KillShell", "KillBash", "TaskStop", "TaskOutput",
              "SendMessage", "ToolSearch", "ExitPlanMode", "EnterPlanMode", "Monitor", "ListMcpResourcesTool",
              "ReadMcpResourceTool"}
READ_MCP = re.compile(r"(?:^|_)(?:read|get|list|search|query|fetch|find|view|show|describe|stat|info)(?:_|$)", re.I)
PATH_KEYS = re.compile(r"path|file|dest|target|directory|^dir|output|^to$|^from$|source|location", re.I)
CREATE_ONLY = {"mkdir", "curl", "wget", "cp"}                  # may only create new files inside the hidden folder
DELIVERABLES = {".docx", ".pptx", ".xlsx", ".pdf", ".doc", ".ppt"}
UNZIP_READS = {"-l", "-p", "-t", "-Z", "-v", "-z", "-lv", "-qq"}
GIT_READS = {"status", "log", "diff", "show", "ls-files", "rev-parse", "blame"}
UNKNOWN_CODE = {"open", "find", "git", "tar", "zip", "ditto", "install", "rsync", "dd", "tee", "sed", "gsed", "jq",
                "for", "case", "select", "function", "nohup"}   # plain commands that may write: never in a protected folder
WRITE_PRIMITIVE = re.compile(r"open\([^,()]*,\s*(?!['\"]r[bt]?['\"]\s*\))|\.write|\.save\(|\bsave\(|rename|replace\(|"
                             r"remove|unlink|rmtree|rmdir|\bsystem\(|subprocess|popen|\bexec|\bspawn|shutil|truncate|"
                             r"chmod|chown|copy|move|symlink|\blink\(|makedirs|mkdir|dump\(|writeFile|appendFile|"
                             r"\bfs\.|FileUtils|File\.(?:write|delete|open|new)|IO\.write|tofile|to_csv|to_excel|"
                             r"print\s*>|do shell script|getattr\(|__import__|import_module|Sync\(|\.rm\(|delete|"
                             r"erase|removeItem|trash", re.I)
# Plugin programs that may write inside a material folder (their own job): delivery, the job's folders and memory, and
# the approved copies put back. Readers may be given a material path to read. Any other program (the generators)
# writes only inside the hidden folder: a material path is accepted only as the input of an input option.
MATERIAL_WRITERS = {"deliver.py", "topic.py", "nakama.py", "approved.py", "identity.py"}
READERS = {SETUP, "catalog.py", "versions.py", "diagnosis.py", "fingerprints.py", "report_failure.py", "preferences.py",
           "content_checks.py", "check_pages.py", "pptx_checks.py", "language.py", "docx_pages.py", "ownership.py",
           "job_context.py", "version_check.py", "preflight.py", "unsplash_key.py", "setup_environment.py",
           "proposal_checks.py", "specialty_share.py", "cleanup.py"}
INPUT_OPTIONS = {"--delivered", "--from", "--base", "--deck", "--fonts", "--images", "--data", "--material", "--changes",
                 "--move", "--crest"}


def _kind(path):
    """«material», «hidden» (anything under the teacher's hidden folder) or None for a path."""
    p = _real(path)
    if inside(p, _real(home())):
        return "hidden"
    return "material" if _material_of(p) else None


def _protected_strings(data, command):
    """The protected folders as text: the teacher's hidden folder and every material folder the call can reach."""
    out = {str(_real(home())), str(home()), ".profe-nakama"}
    for f in [data.get("cwd") or "."] + [t for t in _tokens(_plain(command)) if os.path.isabs(t)]:
        m = _material_of(f)
        if m:
            out |= {str(m), m.name}
    return {s for s in out if len(s) > 3}


def _pathlike(word, here):
    """A word read as a path: absolute, with «/», «.» or «..», or naming a file or folder that exists in `here`. Plain
    words (a learning outcome's text, a search, «1,2,3», «antologia») are not paths (review recheck, blocker 3)."""
    if not word or word.startswith("-") or len(word) > 4096:
        return False
    if os.path.isabs(word) or "/" in word or word in (".", ".."):
        return True
    try:
        return (here / word).exists()
    except (OSError, ValueError):
        return False


def _paths_of(tokens, here):
    """Every path-like candidate in words, with «key=value» values, resolved from `here`."""
    out = []
    for t in tokens:
        for c in [t] + ([t.split("=", 1)[1]] if "=" in t else []):
            if _pathlike(c, here):
                out.append(Path(c) if os.path.isabs(c) else here / c)
    return out


OWNER_FOLDERS = {"antología": "robin", "antologia": "robin", "resumen": "clover", "cuestionarios": "usopp",
                 "practicas": "brook", "prácticas": "brook", "presentaciones": "nami", "proyecto": "sanji",
                 "examen": "zoro", "planeamiento": "franky"}


def _owner_restores(data, args, here):
    """`backup.py restore <document>` from the crew member that owns that document (luffy workflow «vuelva a como
    estaba»): one delivered document inside its own deliverable folder (review recheck, should-fix 2)."""
    import unicodedata
    paths = [a for a in args[1:] if not a.startswith("-")]
    if not _is_crew(data) or len(paths) != 1:
        return False
    p = _real(Path(paths[0]) if os.path.isabs(paths[0]) else here / paths[0])
    material = _material_of(p)
    if not material or not p.is_file():
        return False
    folder = unicodedata.normalize("NFC", p.relative_to(material).parts[0]).lower()
    return data.get("agent_type") == CREW + OWNER_FOLDERS.get(folder, "-")


def _local_refusal(data, args, here):
    """Through the launcher, only a crew member's own work script runs besides the plugin's programs: a script in a
    work area of the topic's hidden folder (nami's deck script, engine.md). What it does while it runs is not guessed
    from its text: the launcher runs it in a cage (launcher/sandbox.py, creator 2026-11-24) that refuses every write
    outside that topic's hidden folder, other programs and native code."""
    path = _local_path(args, here)
    topics = _real(home()) / "topics"
    in_work_area = inside(path, topics) and len(path.relative_to(topics).parts) >= 3 and \
        path.relative_to(topics).parts[1] in WORK_AREAS
    if not (_is_crew(data) and in_work_area):
        return ("Por el lanzador corren solo los programas del plugin y el guion de trabajo de un miembro de la "
                "tripulación, dentro de la carpeta oculta del tema (presentation/ o drafts/).")
    return None


def _program_refusal(data, name, args, here):
    """A plugin program called with an output it may not write, or None."""
    datas = [a.split("=", 1)[1] if "=" in a else (args[k + 1] if k + 1 < len(args) else "")
             for k, a in enumerate(args) if a.startswith("--data")]
    if name == "version_check.py":
        datas += args[:1]
    if any(not plugin_data(d) for d in datas):
        return "La carpeta de datos del plugin se nombra solo como \"${CLAUDE_PLUGIN_DATA}\"."
    if name == "approved.py" and args[:1] == ["drop"] and not _is_kuma(data):
        return "approved.py drop quita copias: lo hace solo kuma (luffy rule 11)."
    if name == "backup.py" and args[:1] == ["restore"] and _owner_restores(data, args, here):
        return None
    if name == "backup.py" and args[:1] != ["save"]:
        return ("backup.py restore lo corre solo el miembro de la tripulación dueño de ese documento, con su ruta; "
                "lo demás solo guarda copias.")
    if name == "deliver.py" and "--removed" not in args:
        positional = [a for k, a in enumerate(args) if not a.startswith("-") and
                      (k == 0 or args[k - 1] not in ("--kind", "--fonts", "--out-of-scope", "--images"))]
        if positional and _kind(Path(positional[0]) if os.path.isabs(positional[0]) else here / positional[0]) != "hidden":
            return "deliver.py entrega solo un borrador hecho en la carpeta oculta del tema («drafts/»)."
        import unicodedata
        name_of = lambda a: unicodedata.normalize("NFC", os.path.basename(a)).casefold()
        if "--replace" in args and len(positional) > 1 and name_of(positional[0]) != name_of(positional[1]):
            return ("deliver.py --replace cambia solo el documento del que salió el borrador: los dos llevan el mismo "
                    "nombre.")
        return None
    if name in MATERIAL_WRITERS or name in READERS or (name == "stamp.py" and "--read" in args):
        return None
    positional = [k for k, a in enumerate(args) if not a.startswith("-") and (k == 0 or args[k - 1] not in INPUT_OPTIONS)]
    if name == "preview.py" and positional:
        positional = positional[1:]           # its first argument is the deck it looks at
    for k in positional:
        if not _pathlike(args[k], here):
            continue
        p = Path(args[k]) if os.path.isabs(args[k]) else here / args[k]
        if _kind(p) == "material":
            return (f"{name} escribe solo en la carpeta oculta del tema (sus borradores y carpetas de trabajo), nunca "
                    "sobre un documento entregado: un cambio se entrega con deliver.py --replace.")
    return None


def _creates_only(verb, rest, here):
    """Whether a create-only command (mkdir, curl/wget -o, cp) only creates new files in the hidden folder's work
    folders, never overwriting, never in the material folder and never a document at the hidden folder's top level."""
    if verb == "mkdir":
        targets = [a for a in rest if not a.startswith("-")]
    elif verb in ("curl", "wget"):
        targets = [rest[k + 1] for k, a in enumerate(rest[:-1]) if a in ("-o", "--output", "-O", "--output-document")]
        if not targets:
            return not any(_kind(p) for p in _paths_of(rest, here))
    else:  # cp: only the target is written; the sources are read
        plain_args = [a for a in rest if not a.startswith("-")]
        targets = plain_args[-1:]
    for t in targets:
        p = Path(t) if os.path.isabs(t) else here / t
        kind = _kind(p)
        if kind == "material" or "$" in t or "`" in t or any(c in t for c in "*?["):
            return False
        if kind == "hidden":
            topics = _real(home()) / "topics"
            if verb == "cp" and _real(p).parent == _real(home()) / "preferences" and \
                    re.fullmatch(r"crest\.(?:png|jpe?g)", _real(p).name, re.I):
                continue          # the school crest the teacher supplied (start wizard, step 3)
            if not inside(p, topics) or _real(p).parent == topics:
                return False
            if verb != "mkdir" and (_real(p).exists() and not _real(p).is_dir()):
                return False      # never over an existing file
            if _real(p).parent.parent == topics and _real(p).suffix.lower() in DELIVERABLES:
                return False      # no document at the hidden folder's top level (kuma would sweep it)
    return True


def protected_refusal(data):
    """The refusal of a terminal command that may write, truncate, move or delete something inside a material folder
    or the teacher's hidden folder, other than through a plugin program allowed to write there."""
    command = (data.get("tool_input") or {}).get("command") or ""
    plain = _plain(command)
    here = Path(data.get("cwd") or ".")
    texts = _protected_strings(data, command)
    flat_names = lambda text: any(s in text or s in re.sub(r"['\"+\s\\]", "", text) for s in texts)
    reason = ("En un trabajo de profe-nakama la carpeta del material y la carpeta oculta del tema se cambian solo con los "
              "programas del plugin (los generadores escriben sus borradores, deliver.py entrega, kuma limpia): ninguna "
              "orden de la terminal escribe, vacía, mueve ni borra nada ahí. Para los archivos de trabajo, usá Write.")
    tokens = _tokens(plain)
    segments = _segments(tokens)
    for seg in segments:
        if seg[0] == "cd":
            target = seg[1] if len(seg) > 1 else str(Path.home())
            here = Path(target) if os.path.isabs(target) else here / target
            continue
        name, args = _launcher(seg)
        if name:
            why = _local_refusal(data, args, here) if name == LOCAL else _program_refusal(data, name, args, here)
            if why:
                return _deny(why)
            continue
        for k, t in enumerate(seg):
            if _is_redirect(t) and k + 1 < len(seg):
                target = Path(seg[k + 1]) if os.path.isabs(seg[k + 1]) else here / seg[k + 1]
                kind = _kind(target)
                if kind == "material" or (kind == "hidden" and (t not in (">", "1>") or not _creates_only(
                        "cp", [seg[k + 1]], here))) or ("$" in seg[k + 1] and flat_names(command)):
                    return _deny(reason)
        words = _words(seg)
        verb, rest = _verb(words)
        assigned = [w for w in words if re.match(r"^[A-Za-z_]\w*=", w)]
        if assigned and any(_kind(p) for p in _paths_of(assigned, here)):
            if any("$" in w for s in segments for w in s):
                return _deny(reason)      # a protected path held in a variable and used later
        if not verb:
            continue
        if verb in READ_ONLY or verb == "claude":   # `claude` was already limited to reinstalling profe-nakama
            continue
        if verb == "git" and rest and rest[0] in GIT_READS or (verb == "git" and len(rest) > 2 and rest[0] == "-C"
                                                               and rest[2] in GIT_READS):
            continue
        if verb == "unzip":           # reading a document's package is normal work; extracting into a protected place is not
            if any(a in UNZIP_READS for a in rest):
                continue
            d = [rest[k + 1] for k, a in enumerate(rest[:-1]) if a == "-d"]
            if not d:
                if _kind(here):
                    return _deny(reason)
                continue
            if "$" in d[0] or "`" in d[0]:
                if not re.search(r"mktemp|TMPDIR", d[0]):
                    return _deny(reason)
                continue
            target = Path(d[0]) if os.path.isabs(d[0]) else here / d[0]
            if _kind(target) == "material" or (_kind(target) == "hidden" and
                                               not inside(_real(target), _real(home()) / "topics" )):
                return _deny(reason)
            continue
        if verb in CREATE_ONLY:
            if _creates_only(verb, rest, here):
                continue
            return _deny(reason)
        named = any(_kind(p) for p in _paths_of(rest, here) if not str(p).startswith("/dev/")) or flat_names(" ".join(rest))
        if named:
            return _deny(reason)
        if _kind(here) and (verb in UNKNOWN_CODE or verb in DELETERS or
                            any(_pathlike(a, here) and not os.path.isabs(a) for a in rest)):
            return _deny(reason)
    return None


def protected_roots(cwd=None):
    """The folders a deletion or a move may never take with it: the teacher's hidden folder and every material folder
    this computer knows (the topics' records, «Nakama.txt» above the working folder)."""
    roots = {_real(home())}
    try:
        for record in (_real(home()) / "topics").glob("*/topic.json"):
            try:
                folder = json.loads(record.read_text(encoding="utf-8")).get("folder")
            except (ValueError, OSError):
                continue
            if folder:
                roots.add(_real(folder))
    except OSError:
        pass
    m = _material_of(cwd or ".")
    if m:
        roots.add(m)
    return roots


def _job_below(folder, depth=4, budget=3000):
    """Whether a material folder («Nakama.txt») lies below a folder, looking a few levels down within a bounded number
    of entries, for a material this computer has no record of."""
    stack = [(folder, 0)]
    while stack and budget > 0:
        current, level = stack.pop()
        try:
            entries = list(os.scandir(current))
        except OSError:
            continue
        budget -= len(entries)
        for e in entries:
            if e.name in ("Nakama.txt", ".profe-nakama") and (e.is_file() or e.name == ".profe-nakama"):
                return True
            if level < depth and e.is_dir(follow_symlinks=False) and not e.name.startswith((".git", "node_modules")):
                stack.append((e.path, level + 1))
    return False


def _holds_protected(path, roots):
    p = _real(path)
    return any(r == p or inside(r, p) for r in roots) or (p.is_dir() and _job_below(str(p)))


ANCESTOR_REASON = ("Esa orden borraría o movería una carpeta que contiene un material de profe-nakama o su carpeta "
                   "oculta: nunca se hace.")


def ancestor_refusal(data, command):
    """The refusal of a deletion or a move whose target is, or holds, a material folder or the hidden folder, from any
    folder and in any session (recheck, blocker 4): `rm -rf <parent>`, `rm -rf *` in the parent, `find <parent>
    -delete`, `mv <parent> …`, a script that deletes the parent."""
    roots = protected_roots(data.get("cwd"))
    here = Path(data.get("cwd") or ".")
    plain = _plain(command)
    for seg in _segments(_tokens(plain)):
        if seg[0] == "cd" and len(seg) > 1:
            here = Path(seg[1]) if os.path.isabs(seg[1]) else here / seg[1]
            continue
        words = _words(seg)
        verb, rest = _verb(words)
        if not verb:
            continue
        targets = []
        plain_args = [a for a in rest if not a.startswith("-")]
        removes = (verb == "rsync" and any(a.startswith(("--delete", "--remove-source-files")) for a in rest)) or \
            (verb == "tar" and "--remove-files" in rest) or (verb == "zip" and any(a.startswith("-m") for a in rest))
        if verb in DELETERS or removes or (verb == "git" and "clean" in rest):
            targets = plain_args or ["."]
        elif verb in ("mv", "gmv", "ditto"):
            targets = plain_args[:-1]
        elif verb == "find" and any(a in ("-delete", "-exec", "-execdir") for a in rest):
            targets = plain_args[:1] or ["."]
        elif verb == "xargs":
            targets = ["."]
        elif _launcher(seg)[0] == LOCAL:
            continue          # the launcher's cage refuses every deletion outside the topic's hidden folder
        elif verb in SHELLS or INTERPRETERS.match(verb):
            code = _code_of(rest, str(here))
            if "<<" in plain:
                code += "\n" + plain
            if DELETE_CODE.search(code) or RAW_DELETE.search(_unquoted(code)) or WRITE_PRIMITIVE.search(code):
                targets = re.findall(r"['\"]((?:/|~/|\.\.?/?)[^'\"\n]*)['\"]", code)
        for t in targets:
            if any(c in t for c in "*?["):
                t = os.path.dirname(t) or "."      # a wildcard may take anything in its folder
            p = Path(os.path.expanduser(t)) if os.path.isabs(os.path.expanduser(t)) else here / t
            if _holds_protected(p, roots):
                return _deny(ANCESTOR_REASON)
    return None


def config_refusal(data, command=None, targets=()):
    """Inside a job nothing turns the guard off: no write to Claude's settings, hooks, plugins, transcripts or
    memory, no CLAUDE.md rules, and no nested `claude` run (only the reinstall and update of profe-nakama itself)."""
    reason = ("En un trabajo de profe-nakama no se cambia la configuración de Claude Code, sus complementos, sus "
              "conversaciones ni su memoria, ni se escriben reglas en CLAUDE.md, ni se corre otro Claude.")
    transcript = data.get("transcript_path")
    for t in targets:
        if CONFIG.search(str(_real(t))) or CONFIG.search(str(t)) or (transcript and _real(t) == _real(transcript)):
            return _deny(reason)
    if command is None:
        return None
    plain = _plain(command)
    for seg in _segments(_tokens(plain)):
        verb, rest = _verb(_words(seg))
        if verb == "claude":
            allowed = re.fullmatch(r"plugin (?:install|update) profe-nakama(?:@[\w.-]+)?|plugin marketplace update "
                                   r"profe-nakama", " ".join(rest))
            if not allowed:
                return _deny(reason)
        mention = CONFIG.search(" ".join(seg)) or (transcript and str(transcript) in " ".join(seg))
        if mention and (any(_is_redirect(t) for t in seg) or (verb and verb not in READ_ONLY)):
            return _deny(reason)
    return None


def _walk(value, key="", depth=0):
    """Every (key, string) inside a tool's input, however deep (dictionaries, lists, argv lists)."""
    if depth > 8:
        return
    if isinstance(value, dict):
        for k, v in value.items():
            yield from _walk(v, str(k), depth + 1)
    elif isinstance(value, (list, tuple)):
        for v in value:
            yield from _walk(v, key, depth + 1)
    elif isinstance(value, str):
        yield key, value


def _as_path(value, cwd):
    """A string read as a path: `file://` decoded, `~` expanded, a relative one resolved from the working folder when
    it names something there or carries «/»; None when it is not a path."""
    from urllib.parse import unquote, urlparse
    v = value.strip()
    if not v or len(v) > 4096 or "\n" in v:
        return None
    if v.lower().startswith("file://"):
        v = unquote(urlparse(v).path)
    if v.startswith("~"):
        return Path(v).expanduser()
    if os.path.isabs(v):
        return Path(v)
    if cwd and ("/" in v or "\\" in v) and not re.match(r"^[a-z][\w+.-]*://", v, re.I):
        return Path(cwd) / v
    return None


def _targets(tool_input, cwd=None):
    """The paths in any tool's input (Write, Edit, NotebookEdit, MCP file tools with any key, nested values, file://
    links, paths relative to the working folder; recheck, blocker 3)."""
    out = []
    for key, value in _walk(tool_input or {}):
        if CONTENT_KEYS.fullmatch(key):
            continue          # the text a tool writes or searches, not where it writes
        p = _as_path(value, cwd)
        if p is not None:
            out.append(p)
    return out


def _commands(tool_input):
    """The shell commands inside a tool's input: a command-like key holding a string, or an argv list."""
    out = []
    for key, value in (tool_input or {}).items() if isinstance(tool_input, dict) else []:
        if isinstance(value, dict):
            out += _commands(value)
        elif COMMAND_KEYS.fullmatch(str(key)) or str(key).lower() in ("argv", "args"):
            if isinstance(value, str) and value.strip():
                out.append(value)
            elif isinstance(value, list) and value and all(isinstance(v, str) for v in value):
                out.append(" ".join(shlex.quote(v) for v in value))
    return out


READ_VERB = re.compile(r"^(?:read|get|list|search|query|fetch|find|view|show|describe|stat|info)(?:_|$)", re.I)
WRITE_WORD = re.compile(r"write|delete|remove|move|create|update|put|set|save|exec|run|rename|upload|trash|modify|"
                        r"edit|append|insert|patch|post|send|share|copy|drop|clear|erase|replace|unlink|mkdir|purge",
                        re.I)


def read_only_mcp(tool, tool_input):
    """An MCP tool counts as read-only only when its own name starts with a read verb, nothing in its full name is a
    write word, and its input carries no write or delete flag (recheck, blocker 3)."""
    name = tool.split("__")[-1]
    if not READ_VERB.match(name) or WRITE_WORD.search(tool.split("__", 1)[-1]):
        return False
    for key, value in _walk(tool_input or {}):
        if WRITE_WORD.search(key):
            return False
    for k, v in (tool_input or {}).items() if isinstance(tool_input, dict) else []:
        if WRITE_WORD.search(str(k)) and v not in (False, None, "", 0):
            return False
    return True


CONTENT_KEYS = re.compile(r"content|old_string|new_string|new_source|edits|query|prompt|description|pattern|text|body|"
                          r"message|title|questions|url|subagent_type|skill|args|code|cmd|script|shell|bash|sh|"
                          r"commands?|run|exec", re.I)
COMMAND_KEYS = re.compile(r"cmd|script|shell|bash|sh|commands?|run|exec|code", re.I)


MARK_LINE = re.compile(r"^\s*(?:[-*]\s*)?\[(?:antolog[ií]a|resumen|cuestionario|pr[aá]ctica|proyecto|examen|"
                       r"presentaci[oó]n|planeamiento|todos)[^\]]*\]", re.I)


def _tracker_invents_preferences(tool_input, hidden):
    """Whether a write to the job tracker records a preference that is not in the preference files (review blocker 2:
    the tracker may only name preferences saved by preferences.py)."""
    text = "\n".join(str((tool_input or {}).get(k) or "") for k in ("content", "new_string"))
    for e in (tool_input or {}).get("edits") or []:
        text += "\n" + str((e or {}).get("new_string") or "")
    saved = ""
    for f in (hidden / "preferences.md", _real(home()) / "preferences" / "preferences.md"):
        try:
            saved += f.read_text(encoding="utf-8")
        except OSError:
            pass
    for line in text.splitlines():
        if not (MARK_LINE.search(line) or re.search(r"prefer", line, re.I)):
            continue
        body = re.sub(r"^\s*[-*]\s*", "", line).strip()
        if body and body not in saved and "preferences.md" not in body and not re.fullmatch(r"#+.*", body):
            return True
    return False


def _forced_of(text):
    """The «forzado» of a profile's text: (dict, True), or (None, False) when the text is not a JSON object."""
    try:
        data = json.loads(text)
    except (ValueError, TypeError):
        return None, False
    return (data.get("forzado") or {}, True) if isinstance(data, dict) else (None, False)


def _forced_kept_or_dropped(after, before):
    """Whether the «forzado» a profile would have afterwards only keeps or drops names of the one on disk: dropping a
    stale forced name (the teacher shortened it) is harmless; adding or changing one is not."""
    return isinstance(after, dict) and all(k in before and before[k] == v for k, v in after.items())


def _profile_forced_refusal(tool_input, path):
    """Why a Write or an Edit of the teacher's profile is refused, or None: it never adds or changes a forced name in
    the profile's «forzado» (only `name_fit.py force`, after the teacher's answer, does); dropping one is allowed. The
    rest of the profile is saved as always: what is judged is the «forzado» the file would have afterwards against the
    one on disk."""
    try:
        disk = Path(path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        disk = ""
    before, _ = _forced_of(disk)
    before = before if isinstance(before, dict) else {}           # a malformed «forzado» on disk forces nothing
    strings = [v for _, v in _walk(tool_input or {}) if isinstance(v, str)]
    ti = tool_input if isinstance(tool_input, dict) else {}
    if isinstance(ti.get("content"), str):                       # Write: the whole file
        after, parsed = _forced_of(ti["content"])
        changed = not _forced_kept_or_dropped(after or {}, before) if parsed else "forzado" in ti["content"] or bool(before)
    elif isinstance(ti.get("old_string"), str) or isinstance(ti.get("edits"), list):   # Edit, MultiEdit
        text = disk
        for old, new in ([(ti.get("old_string"), ti.get("new_string"))] if "old_string" in ti else
                         [(e.get("old_string"), e.get("new_string")) for e in ti["edits"] if isinstance(e, dict)]):
            if not isinstance(old, str) or not isinstance(new, str):
                return "No se pudo comprobar que el perfil no cambia su nombre forzado."
            text = text.replace(old, new, 0 if not old else (-1 if ti.get("replace_all") else 1))
        after, parsed = _forced_of(text)
        changed = not _forced_kept_or_dropped(after or {}, before) if parsed else any("forzado" in v for v in strings)
    else:                                                        # any other tool: cannot be judged, so not with «forzado»
        changed = any("forzado" in v for v in strings)
    if changed:
        return "El nombre forzado del perfil («forzado») no se escribe con Write ni Edit."
    return None


def file_tool_refusal(data):
    """Write, Edit and the other tools that write a file: never in a material folder (documents arrive only through
    deliver.py), never a preference store other than the program's, never a deliverable at the hidden folder's top
    level, and never Claude's own configuration inside a job."""
    targets = _targets(data.get("tool_input"), data.get("cwd"))
    if not targets:
        return None
    job = _is_crew(data) or any(_kind(t) for t in targets) or in_job(data, "")
    if not job:
        return None
    refused = config_refusal(data, targets=targets)
    if refused:
        return refused
    topics = _real(home()) / "topics"
    for t in targets:
        kind = _kind(t)
        name = _real(t).name.lower()
        if kind == "material":
            return _crew_reason() if not _is_crew(data) else _deny(
                "Los documentos llegan a la carpeta del material solo con deliver.py; nada se escribe ahí con Write o "
                "Edit.")
        if kind == "hidden":
            if name in ("identity.json", "identity-crest.png"):
                return _deny("La identidad del material solo la escribe identity.py. " + IDENTITY_REASON)
            if "pref" in name and not name.startswith(("profile", "crest")):
                return _deny(PREFERENCES_REASON)
            if _real(t) == _real(home()) / "preferences" / "profile.json":
                why = _profile_forced_refusal(data.get("tool_input"), _real(t))
                if why:
                    return _deny(why + " " + NAME_FIT_REASON)
            if name == "tracker.md" and _tracker_invents_preferences(data.get("tool_input"), _real(t).parent):
                return _deny("El registro del trabajo solo nombra preferencias que preferences.py ya guardó, tal cual "
                             "están en preferences.md. " + PREFERENCES_REASON)
            if _real(t).parent == topics or (_real(t).parent.parent == topics and _real(t).suffix.lower() in DELIVERABLES):
                return _deny("Un documento nunca va a la raíz de la carpeta oculta del tema.")
            if not inside(t, topics) and not (_real(t).parent == _real(home()) / "preferences"
                                               and name.startswith(("profile.json", "crest."))):
                return _deny("Fuera de las carpetas de los temas, la carpeta oculta de la persona docente solo cambia con "
                             "los programas del plugin (el perfil y el escudo, en el asistente de inicio).")
    return None


PLUGIN_REASON = ("Los archivos de profe-nakama no se modifican desde un trabajo: son iguales para todos los docentes. "
                 "Hacé el documento con las herramientas tal como están; si una herramienta falla, seguí luffy "
                 "workflow «Tools that fail».")


CRASH_REASON = ("profe-nakama no pudo leer esta orden con certeza dentro de un trabajo: escribila de forma simple, sin "
                "comodines raros ni rodeos.")


def decision(data):
    """The refusal for one tool call (hook input), or None. A call the guard cannot read (a crash) is refused whenever
    it belongs to a job or names one (review recheck, blocker 1); elsewhere the teacher's work goes on."""
    if not isinstance(data, dict):
        return None
    try:
        return _decision(data)
    except Exception:
        try:
            text = json.dumps(data, ensure_ascii=False, default=str)
            job = _is_crew(data) or ".profe-nakama" in text or "Nakama" in text or \
                bool(_kind(data.get("cwd") or ".")) or str(home()) in text
        except Exception:
            job = True
        return _deny(CRASH_REASON) if job else None


RESUME_REASON = ("Nunca se retoma un integrante de la tripulación: arrastra todo su trabajo anterior en cada paso. "
                 "Lanzá un subagente nuevo con un traspaso corto (lo hecho y lo que falta, anotado en el registro del "
                 "trabajo) y, si corresponde, la respuesta de la persona docente.")


def resumed_crew(data, tool_input):
    """Whether a SendMessage resumes a crew member (creator, notas 28 and 51). «to» is the agent id; Claude Code keeps
    each subagent's record as <session>/subagents/agent-<id>.meta.json, whose «agentType» names it."""
    to = re.sub(r"^agent-", "", str(tool_input.get("to") or "").strip())
    path = Path(_main_transcript(data) or "")
    if not to or not re.fullmatch(r"[\w-]+", to) or not path.name:
        return False
    try:
        meta = json.loads((path.with_suffix("") / "subagents" / f"agent-{to}.meta.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return str(meta.get("agentType") or "").startswith(CREW)


APPROVAL_QUESTION = "¿Aprueba el contenido de"
SCRIPT_OPENER = "Esta es la propuesta de contenido de las diapositivas del RA"
SHOWN_REASON = ("Antes de preguntar «¿Aprueba el contenido de las diapositivas del RA <n>?», mostrale a la persona "
                "docente, en un mensaje visible, el guion de ese RA: «Esta es la propuesta de contenido de las "
                "diapositivas del RA <n>.» y sus diapositivas numeradas (nami, content-and-approval.md). La pregunta "
                "es una sola por RA. Una aprobación vale solo si la persona docente vio lo que aprueba.")
# The opener as luffy writes it, with any spacing or case, followed by the outcome's number; it starts a line (after
# Markdown marks or an opening quote), so the opener quoted inside another sentence never counts as shown.
OPENER = re.compile(r"(?im)^[\s#>*_\-«\"“]*" + r"\s+".join(map(re.escape, SCRIPT_OPENER.split())) + r"\s+(\d+)\b")
# A numbered slide in the shown content, in any layout luffy writes it: «1.», «**1.**», «### 1.», «- **1.**»,
# «Diapositiva 1: …», «Diapositiva 1 — …» or a table row «| 1 | … |».
SLIDE_NUMBER = re.compile(r"(?mi)^\s*(?:#+\s*)?(?:[-*]\s+)?(?:\*\*)?(?:diapositiva\s+)?\d+(?:\*\*)?\s*[.):—–-]|"
                          r"^\s*\|\s*\d+\s*\|")
# Answers that start a change (creator, nota 36), close one, or come inside one (notas 17 and the chopper review).
CHANGE_START = ("pedir cambios", "pedir más cambios")
REVIEW_START = ("corregir todo", "sí, hacerlos", "elegir qué corregir", "elegir cuáles")
CHANGE_CLOSE = ("no hacer nada", "no eliminarlas", "dejarlo para después", "dejarlo como está", "más tarde",
                "sí, comenzar")
CHANGE_INSIDE = ("aprobar", "sí, aprobar", "sí, eliminarlas", "solo cambiar", "cambiar también")
CHANGE_REASON = ("Un pedido de cambios se lanza solo después de que la persona docente eligió «Pedir cambios» (o «Pedir "
                 "más cambios») y escribió qué desea cambiar. Si tiene dudas, respondéselas y esperá su decisión: nunca "
                 "lances trabajo que no pidió.")


def _shown_since_teacher(transcript):
    """The text luffy showed (visible text blocks of the main conversation) since the teacher's last message or
    button answer. Claude Code writes a message's text block before its tool call, so it is there when the hook runs."""
    shown = []
    try:
        with open(transcript, encoding="utf-8", errors="ignore") as fh:
            for line in fh:
                try:
                    e = json.loads(line)
                except ValueError:
                    continue
                if e.get("isSidechain") or e.get("isMeta"):
                    continue
                content = (e.get("message") or {}).get("content")
                if e.get("type") == "assistant" and isinstance(content, list):
                    shown += [b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text"]
                elif e.get("type") == "user":
                    result = e.get("toolUseResult")
                    text = content if isinstance(content, str) else " ".join(
                        b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text") \
                        if isinstance(content, list) else ""
                    typed = bool(INJECTED.sub(" ", text).strip())   # a notice or reminder is not the teacher
                    if (isinstance(result, dict) and isinstance(result.get("answers"), dict)) or typed:
                        shown = []
    except (OSError, TypeError):
        return ""
    return "\n".join(shown)


def approval_refusal(data, tool_input):
    """Creator, nota 67: «nunca me mostró las cosas que debía mostrar, solo arrancó». The content approval of an
    outcome's slides («¿Aprueba el contenido de las diapositivas del RA <n>?», one per outcome, grupo4 4a) is asked
    only after that outcome's script was shown in a visible message: its opener with the same RA and numbered slides."""
    questions = [q for q in tool_input.get("questions") or [] if isinstance(q, dict)
                 and str(q.get("question") or "").strip().startswith(APPROVAL_QUESTION)]
    if not questions or data.get("agent_id") or not in_job(data, ""):
        return None
    raw = _shown_since_teacher(_main_transcript(data))
    openers = list(OPENER.finditer(raw))
    # each script runs from its opener to the next one, so every outcome is checked against its own slides
    scripts = {}
    for k, m in enumerate(openers):
        end = openers[k + 1].start() if k + 1 < len(openers) else len(raw)
        scripts.setdefault(m.group(1), []).append(raw[m.end():end])
    for q in questions:
        ra = re.search(r"\bdel RA (\d+)\s*\?", str(q.get("question")))
        if not ra or not any(SLIDE_NUMBER.search(part) for part in scripts.get(ra.group(1), [])):
            return _deny(SHOWN_REASON)
    return None


def change_refusal(data, tool_input):
    """Creator, nota 36: «DETENÉ A NAMI NUNCA TE PEDI HACER NADA». A change for a document («Cambios: <documento>»,
    luffy rule 3) is launched only inside a change the teacher started: «Pedir cambios» (or «Pedir más cambios») with
    the change typed after it or in the question's own text field, or a correction chosen in a review. Inside it,
    the answers of the change's fixed questions (approve, the documents it also touches, removing slides) keep it
    open, so several documents can follow; «No hacer nada», «Dejarlo…», «Más tarde» or a new stage close it, and
    a doubt answered in free text to any other question never launches anything."""
    if data.get("agent_id") or not str(tool_input.get("subagent_type") or "").startswith(CREW) or \
            not _norm(tool_input.get("description") or "").startswith(_norm("Cambios:")):
        return None
    events = _conversation(_main_transcript(data))
    answers = [k for k, e in enumerate(events) if e[0] == "answer"]
    if not answers:
        return _deny(CHANGE_REASON)
    label = lambda k: _norm(events[k][2])
    delivery = lambda k: "¿lo aprueba?" in _norm(events[k][1])
    known = lambda k: any(label(k).startswith(x) for x in CHANGE_START + REVIEW_START + CHANGE_CLOSE + CHANGE_INSIDE)
    typed_after = lambda k: any(e[0] == "typed" for e in events[k + 1:])

    def starts(k):
        if label(k) in CHANGE_START or label(k) in ("elegir qué corregir", "elegir cuáles"):
            return typed_after(k)
        return label(k) in REVIEW_START or (delivery(k) and not known(k))   # the change typed in the text field
    closed = max((k for k in answers if label(k) in CHANGE_CLOSE), default=-1)
    last = answers[-1]
    inside = known(last) and label(last) not in CHANGE_CLOSE or (delivery(last) and not known(last))
    if not inside or not any(starts(k) for k in answers if k > closed):
        return _deny(CHANGE_REASON)
    return None


def _decision(data):
    """The refusal for one tool call (hook input), or None. Read-only tools are never looked at."""
    tool = str(data.get("tool_name") or "")
    tool_input = data.get("tool_input") if isinstance(data.get("tool_input"), dict) else {}
    if tool == "SendMessage" and resumed_crew(data, tool_input):
        return _deny(RESUME_REASON)
    if tool == "AskUserQuestion":
        refused = approval_refusal(data, tool_input)
        if refused:
            return refused
    if tool in ("Agent", "Task"):
        refused = change_refusal(data, tool_input)
        if refused:
            return refused
    if tool in READ_TOOLS or (tool.startswith("mcp__") and read_only_mcp(tool, tool_input)):
        return None
    if (REPO / ".claude-plugin" / "marketplace.json").exists() and inside(data.get("cwd") or "", REPO):
        return None                # the creator maintaining the plugin in its repository
    if "command" in tool_input:    # Bash, PowerShell and any tool that runs a command
        command = tool_input.get("command")
        command = command if isinstance(command, str) else ""
        data = dict(data, tool_input=dict(tool_input, command=command))
        if writes_inside(command, data.get("cwd")):
            return _deny(PLUGIN_REASON)
        refused = preferences_call_refusal(data, command)
        if refused or writes_preferences(command, data.get("cwd")):
            return refused or _deny(PREFERENCES_REASON)
        refused = identity_call_refusal(data, command) or name_fit_call_refusal(data, command)
        if refused:
            return refused
        refused = ancestor_refusal(data, command) or request_refusal(data, command)
        if refused:
            return refused
        if not data.get("_substitution"):     # what a substitution runs is checked like a command of its own
            for inner in _substitutions(_plain(command)):
                refused = _decision(dict(data, _substitution=True, tool_input=dict(tool_input, command=inner)))
                if refused:
                    return refused
        if not in_job(data, command):
            return None
        return (app_refusal(data, command) or config_refusal(data, command) or code_refusal(data, command)
                or substitution_refusal(data, command)
                or deletion_refusal(data) or crew_refusal(data) or protected_refusal(data))
    for command in (_commands(tool_input) if tool != "Write" else []):   # a tool that runs a shell command
        refused = _decision(dict(data, tool_input={"command": command}))
        if refused:
            return refused
    targets = _targets(tool_input, data.get("cwd"))
    if targets and WRITE_WORD.search(tool) and re.search(r"delete|remove|move|rename|trash|unlink|purge|erase|drop",
                                                         tool, re.I):
        roots = protected_roots(data.get("cwd"))
        if any(_holds_protected(t, roots) for t in targets):
            return _deny(ANCESTOR_REASON)
    if any(inside(t, ROOT) for t in targets):
        return _deny(PLUGIN_REASON)
    if any(preference_file(t) for t in targets):
        return _deny(PREFERENCES_REASON)
    return file_tool_refusal(data)


def main():
    raw = ""
    try:
        raw = sys.stdin.read()
        out = decision(json.loads(raw))
    except (ValueError, OSError):
        return 0
    except Exception:   # a call the guard cannot read is refused when it names a protected place
        out = _deny("profe-nakama no pudo leer esta orden y nombra la carpeta del material o la carpeta oculta: "
                    "escribila de forma simple.") if (".profe-nakama" in raw or "Nakama" in raw) else None
    if out:
        print(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
