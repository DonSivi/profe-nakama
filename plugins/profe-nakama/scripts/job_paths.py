"""This computer's folders of a job, given by the program and never written in a file that travels (creator,
2026-12-14; group 9 part 2a: «necesito que Nakama.txt sea perfecto, que si la puta carpeta oculta desaparece, o un
usuario no la copia, nakama.txt pueda rearmar lo que sea perfecto»).

Every file of the topic's hidden folder travels inside Nakama.txt to other computers, so none of them may name a
folder or a file of the computer that wrote it. The program finds those folders itself, at the moment it needs them:

  hidden(start)          the topic's hidden folder that holds `start` (default: the working folder), or None
  material(hidden)       this computer's material folder of that job (topic.json «folder»), or None
  roots(hidden)          this computer's profe-nakama folders, normalised, for machine_path
  machine_path(text, r)  why a string names a folder or a file of a computer, or None
  scan(files, roots)     [(file name, line, text, why)] of the strings and comments of Python files that name one
  loaded_files(work, m)  the files deck_job loads: what scan reads
  declared_families(f)   the font families the deck's files declare, for the message when the fonts are missing
  approved(hidden)       the job's approved documents in this computer's material folder (an `Approved`)
  by_name(ref, files)    the document of `files` a spec names (its file name: an old full path is read by its name)

`machine_path` is a best-effort guard: it flags only what it can tell without error (the plan, section 5). A path built
at run time, or another computer's path with no profe-nakama segment, is caught by the missing file itself on the next
computer (deck_job's way out `deckfile`).
"""
import ast
import io
import json
import os
import re
import tokenize
import unicodedata
from pathlib import Path, PureWindowsPath

RECORD = "topic.json"
PLUGIN = Path(__file__).resolve().parent.parent
# The four things deck_job gives inside a job (it ignores what a script names for them): the topic's fonts folder, its
# photo folder, the photo index and the image credits, relative to the topic's hidden folder.
PROGRAM_GIVEN = {("fonts",), ("images",), ("images", "index.json"), ("presentacion", "image-credits.md")}


def hidden(start=None):
    """The topic's hidden folder holding `start`: the nearest of `start` and its first 6 parents with a topic.json
    (the same walk as identity.job_of, without needing an identity record)."""
    here = Path(start or Path.cwd()).resolve()
    for folder in [here, *list(here.parents)[:6]]:
        if (folder / RECORD).is_file():
            return folder
    return None


def material(hidden_folder=None):
    """This computer's material folder of the job: topic.json «folder» when it is an existing folder, else None."""
    folder = Path(hidden_folder) if hidden_folder else hidden()
    if folder is None:
        return None
    try:
        found = json.loads((folder / RECORD).read_text(encoding="utf-8")).get("folder")
    except (OSError, ValueError, AttributeError):
        return None
    return Path(found) if found and Path(found).is_dir() else None


def has_fonts(folder):
    """True when `folder` holds at least one font file (.ttf, .otf or .ttc)."""
    folder = Path(folder)
    return folder.is_dir() and any(f.suffix.lower() in (".ttf", ".otf", ".ttc") for f in folder.iterdir())


def _norm(text):
    """NFC, «\\» as «/», case-folded, no trailing «/»: a path of any system compares with a path of any other."""
    return unicodedata.normalize("NFC", str(text)).replace("\\", "/").casefold().rstrip("/")


def _segments(text):
    return [s for s in _norm(text).split("/") if s]


def roots(hidden_folder=None):
    """This computer's profe-nakama folders, normalised: the teacher's hidden folder, the plugin, its data folder and
    the job's material folder."""
    import topic
    found = [topic.home(), PLUGIN]
    if os.environ.get("CLAUDE_PLUGIN_DATA"):
        found.append(Path(os.environ["CLAUDE_PLUGIN_DATA"]))
    folder = material(hidden_folder if hidden_folder else hidden())
    if folder:
        found.append(folder)
    return [_norm(r) for r in found]


def _given_by_the_program(text, alone=True):
    """True for what an old script names only to build the four paths deck_job gives inside a job (it ignores them):
    the four paths themselves, the topic's hidden folder alone, and the profe-nakama home root alone (the bare segment
    `.profe-nakama` included), of this computer or of another one («…/.profe-nakama/topics/<x>/fonts»). Anything longer
    inside the hidden folder is the deck's own file, so it is no exception (13.3). `alone` False (a piece of an
    f-string, which something follows) leaves the hidden folder and the home root alone out of the exceptions."""
    import topic
    parts = _segments(text)
    for i, part in enumerate(parts):
        if part == ".profe-nakama":
            if len(parts) == i + 1:
                return alone
            if parts[i + 1:i + 2] == ["topics"]:
                return (alone and len(parts) == i + 3) or (len(parts) > i + 3 and tuple(parts[i + 3:]) in PROGRAM_GIVEN)
            return False
    home, s = _norm(topic.home()), _norm(text)
    if s == home:
        return alone
    if s.startswith(home + "/topics/"):
        rest = [p for p in s[len(home) + len("/topics/"):].split("/") if p]
        return (alone and len(rest) == 1) or tuple(rest[1:]) in PROGRAM_GIVEN
    return False


def machine_path(text, root_list=None, alone=True):
    """Why `text` names a folder or a file of a computer (a message for the crew), or None. It does when:
    1. a segment is `.profe-nakama`, or `.claude` is followed by `plugins` (any computer, either separator); or
    2. it is, or starts at a segment boundary with, one of this computer's profe-nakama folders (`roots`); or
    3. it is an existing file of this system that lies under this computer's home folder.
    Not a machine path: `/etc/hosts`, `C:\\Users\\Usuario\\Documentos`, `~/Documentos`, a URL, a relative name, a folder
    of the home that is not profe-nakama's, and the four things the program gives inside a job."""
    s = _norm(text)
    if not s or "://" in str(text) or _given_by_the_program(text, alone):
        return None
    parts = _segments(text)
    if ".profe-nakama" in parts or any(a == ".claude" and b == "plugins" for a, b in zip(parts, parts[1:])):
        return "una carpeta de profe-nakama de una computadora"
    for root in roots() if root_list is None else root_list:
        if s == root or s.startswith(root + "/"):
            return "una carpeta de profe-nakama de esta computadora"
    try:
        path = Path(str(text))
        if path.is_absolute() and path.is_file() and Path.home().resolve() in path.resolve().parents:
            return "un archivo de esta computadora"
    except (OSError, ValueError):
        pass
    return None


# ------------------------------------------------------------------------------------------------ the scan
_PUNCTUATION = "\"'`()[]{}<>,;:!?«»“”"
_STRING = re.compile(r"^[A-Za-z]*(\"\"\"|'''|\"|')(.*)\1$", re.S)


def _docstring_lines(tree):
    lines = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) \
                    and isinstance(first.value.value, str):
                lines.add(first.value.lineno)
    return lines


def _value(token):
    """The text a string token holds: its value when it is a plain literal, else what sits between its quotes (an
    f-string of a Python before 3.12)."""
    try:
        value = ast.literal_eval(token)
        if isinstance(value, str):
            return value
    except (ValueError, SyntaxError):
        pass
    found = _STRING.match(token)
    return found.group(2) if found else token


def _words(text):
    for word in text.split():
        word = word.strip(_PUNCTUATION).rstrip(".")
        if word:
            yield word


def scan(files, root_list=None):
    """[(file name, line, text, why)] for every string constant (an f-string's parts included), comment and docstring
    of the Python `files` that names a folder or a file of a computer. A constant is judged whole; a comment or a
    docstring is prose, so each of its words is. A file that does not parse is skipped: its import fails later with
    Python's own message."""
    root_list = roots() if root_list is None else root_list
    found = []
    fstring_middle = getattr(tokenize, "FSTRING_MIDDLE", None)
    for path in files:
        try:
            source = Path(path).read_text(encoding="utf-8")
            docstrings = _docstring_lines(ast.parse(source))
            tokens = list(tokenize.generate_tokens(io.StringIO(source).readline))
        except (OSError, SyntaxError, UnicodeDecodeError, tokenize.TokenError):
            continue
        for token in tokens:
            line = token.start[0]
            if token.type == tokenize.COMMENT or (token.type == tokenize.STRING and line in docstrings):
                prose = token.string if token.type == tokenize.COMMENT else _value(token.string)
                for word in _words(prose):
                    why = machine_path(word, root_list)
                    if why:
                        found.append((Path(path).name, line, word, why))
            elif token.type == tokenize.STRING or (fstring_middle is not None and token.type == fstring_middle):
                text = _value(token.string) if token.type == tokenize.STRING else token.string
                piece = token.type != tokenize.STRING or re.match(r"[A-Za-z]*[fF]", token.string) is not None
                why = machine_path(text, root_list, alone=not piece)
                if why:
                    found.append((Path(path).name, line, text, why))
    return found


def loaded_files(work, main=None):
    """The files `deck_job.run` loads: the deck script `main` (when it lies in the work area), contenido.py,
    diseno.py, every file of diapositivas/ and the closure of the work area's modules they import by name. An old
    file nothing imports is never read."""
    work = Path(work)
    files = [p for p in (Path(main) if main else None, work / "contenido.py", work / "diseno.py")
             if p and p.is_file()]
    files += sorted((work / "diapositivas").glob("*.py"))
    seen, i = {f.resolve() for f in files}, 0
    while i < len(files):
        try:
            tree = ast.parse(files[i].read_text(encoding="utf-8"))
        except (OSError, SyntaxError, UnicodeDecodeError):
            tree = None
        for node in ast.walk(tree) if tree else []:
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
                names = [node.module]
            else:
                continue
            for name in names:
                candidate = work / (name.split(".")[0] + ".py")
                if candidate.is_file() and candidate.resolve() not in seen:
                    seen.add(candidate.resolve())
                    files.append(candidate)
        i += 1
    return files


FONT_ARGUMENTS = ("title_font", "title_bold_font", "body_font", "body_bold_font")


def declared_families(files):
    """The font families the Python `files` already declare (use_design's title_font… and run's `families`), in order,
    without repeats. A name that is a plain module-level string constant (`TITLE = "X"`) is read as its value: the
    file's own constant, else the one value the other files give it (none when they disagree)."""
    found, trees, everywhere = [], [], {}
    for path in files:
        try:
            tree = ast.parse(Path(path).read_text(encoding="utf-8"))
        except (OSError, SyntaxError, UnicodeDecodeError):
            continue
        own = {}
        trees.append((tree, own))
        for node in tree.body:
            target, value = ((node.targets[0], node.value) if isinstance(node, ast.Assign) and len(node.targets) == 1
                             else (node.target, node.value) if isinstance(node, ast.AnnAssign) else (None, None))
            if (isinstance(target, ast.Name) and isinstance(value, ast.Constant) and isinstance(value.value, str)):
                own.setdefault(target.id, value.value)
                everywhere.setdefault(target.id, set()).add(value.value)

    def value_of(name, own):
        """The file's own constant; else the one value the other files agree on; else nothing (two files that bind
        the name to different strings: no family is guessed)."""
        if name in own:
            return own[name]
        values = everywhere.get(name, set())
        return next(iter(values)) if len(values) == 1 else None

    def add(node):
        text = node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) \
            else value_of(node.id, own) if isinstance(node, ast.Name) else None
        if text is not None and text not in found:
            found.append(text)

    for tree, own in trees:
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            for keyword in node.keywords:
                if keyword.arg in FONT_ARGUMENTS:
                    add(keyword.value)
                elif keyword.arg == "families" and isinstance(keyword.value, (ast.List, ast.Tuple)):
                    for item in keyword.value.elts:
                        if isinstance(item, (ast.List, ast.Tuple)) and item.elts:
                            add(item.elts[0])
    return found


# ------------------------------------------------------------------------------------------ the approved documents
# folder of the material -> the stamp kind of its document, and whether several of them are normal (practices,
# Antología) or the material has one only (the deck)
KINDS = {"antología": ("antologia", True), "presentaciones": ("presentacion", False), "practicas": ("practica", True)}
# Practices carry their RA in their name, so they never compete for one place: every catalog-named practice counts,
# stamped or not. The stamp only chooses among several candidates for one place (the deck, the Antología).
EVERY_ONE_COUNTS = {"practicas"}
UNREADABLE = object()   # a candidate whose stamp cannot be read: it fills its slot only when nothing else can


class Approved:
    """What the material folder holds as the job's approved documents.
    files      the documents, sorted
    lone       those of `files` taken only because they were the only candidate of their folder, unstamped (a deck
               re-saved from Google Slides or Keynote loses its stamp): the exam says which file it used
    ambiguous  {folder: [candidates]} when the folder holds several and the stamp cannot choose (several decks, or
               several documents and none stamped): the exam refuses naming them, never «no deck»"""

    def __init__(self):
        self.files, self.lone, self.ambiguous = [], [], {}


def approved(hidden_folder):
    """The job's approved Antología, deck and practices in this computer's material folder, or None when the folder
    is not found. A document counts when its place matches the catalog; a lock file («~$…»), a copy (catalog.COPY) and
    an unreadable file are skipped. The plugin's stamp only chooses between several candidates (12.2)."""
    import catalog
    import stamp
    folder = material(hidden_folder)
    if folder is None:
        return None
    candidates = {top: [] for top in KINDS}
    for path in sorted(folder.rglob("*")):
        try:
            rel = catalog.nfc(path.relative_to(folder).as_posix())
            if (not path.is_file() or path.name.startswith("~$") or catalog.COPY.search(path.name)
                    or not any(p.fullmatch(rel) for p in catalog.CATALOG)):
                continue
            top = rel.split("/")[0]
            if top not in KINDS:
                continue
            try:
                kind = stamp.read(path).get("documento")
            except Exception:   # a file that cannot be opened is no stamped one; the exam says it cannot open it
                if top in EVERY_ONE_COUNTS:
                    continue
                kind = UNREADABLE
            candidates[top].append((path, kind))
        except Exception:   # an unreadable path is skipped, never raised
            continue
    out = Approved()
    for top, found in candidates.items():
        if top in EVERY_ONE_COUNTS:
            out.files += [p for p, _ in found]
            continue
        kind, several_is_normal = KINDS[top]
        stamped = [p for p, k in found if k == kind]
        readable = [(p, k) for p, k in found if k is not UNREADABLE]
        pool = readable or found    # an unreadable sibling never hides the one readable file; alone, it is named
        if stamped and (several_is_normal or len(stamped) == 1):
            out.files += stamped
        elif stamped:
            out.ambiguous[top] = stamped
        elif len(pool) == 1:
            out.files.append(pool[0][0])
            out.lone.append(pool[0][0])
        elif pool:
            out.ambiguous[top] = [p for p, _ in pool]
    out.files.sort()
    out.lone.sort()
    return out


def name_of(ref):
    """The file name a spec's reference ends with, of either separator: NFC, case-folded."""
    return unicodedata.normalize("NFC", PureWindowsPath(str(ref)).name).casefold()


def by_name(ref, files):
    """The one file of `files` whose name is the name of `ref`; None when none or more than one."""
    wanted = name_of(ref)
    matches = [f for f in files if name_of(f.name) == wanted]
    return matches[0] if len(matches) == 1 else None
