"""The cage a crew member's work script runs in (creator, 2026-11-24).

A work script (nami's deck script, engine.md) lives in a work area of the topic's hidden folder
(~/.profe-nakama/topics/<Tema>/presentation/ or drafts/). Instead of guessing from its text what it will do, run.py
installs a Python audit hook before its first line runs. An audit hook cannot be removed: for the rest of that process
every write, rename, delete, change of mode or new folder is checked against its real target, and refused unless it
stays inside the work areas of that topic's hidden folder; starting another program, loading native code (ctypes)
and the tricks that could reach the hook itself are refused too. Reads stay allowed. Plugin functions called from the
script are covered the same way, so delivering into the material folder stays the job of deliver.py run as a plugin
program, never from a work script.
"""
import os
import sys

SCRIPT_AREAS = ("presentation", "presentacion", "drafts")       # where a work script may live (guard_plugin.WORK_AREAS)
# where it may write: the hidden folder's work folders (luffy workflow.md); never book.md, the manifest nor preferences
WRITE_AREAS = SCRIPT_AREAS + ("previews", "images", "icons", "fonts", "diagnoses", "practices", "project", "exam",
                              "plan")
NOT_A_WORK_SCRIPT = ("Por el lanzador corren solo los programas del plugin y el guion de trabajo de un miembro de la "
                     "tripulación, dentro de la carpeta oculta del tema (presentation/ o drafts/).")
REFUSED = ("El guion de trabajo solo escribe dentro de la carpeta oculta del tema (drafts/, presentation/ y las demás "
           "carpetas de trabajo), no corre otros programas ni carga código nativo; la entrega la hace deliver.py. "
           "No se permitió: ")


class Refused(PermissionError):
    """A work script tried something outside its cage."""


class RefusedImport(ImportError):
    """A work script tried to import a module that loads native code or starts programs."""


def home():
    """The teacher's hidden folder (PROFE_NAKAMA_HOME overrides it for tests, as in topic.py and guard_plugin.py)."""
    return os.environ.get("PROFE_NAKAMA_HOME") or os.path.join(os.path.expanduser("~"), ".profe-nakama")


def work_area(script):
    """(topic's hidden folder, the work area folder) when `script` really lives in a work area of a topic's hidden
    folder, else None."""
    topics = os.path.realpath(os.path.join(home(), "topics"))
    real = os.path.realpath(script)
    try:
        rel = os.path.relpath(real, topics)
    except ValueError:              # another drive on Windows
        return None
    parts = rel.split(os.sep)
    if len(parts) < 3 or parts[0] in ("", os.pardir) or parts[1] not in SCRIPT_AREAS:
        return None
    topic = os.path.join(topics, parts[0])
    return topic, os.path.join(topic, parts[1])


def install(topic):
    """Install the hook for the hidden folder `topic`. Everything the hook uses is bound here, before the script
    runs, so the script cannot change it by replacing a function of os, os.path or builtins."""
    sys.dont_write_bytecode = True            # .pyc files of the plugin's modules would be writes outside the cage
    import tempfile
    sanitize = tempfile._sanitize_params      # the hook refuses a relative os.open (see below): give it absolute paths

    def absolute_temp(prefix, suffix, dir):
        values = list(sanitize(prefix, suffix, dir))
        values[2] = os.path.abspath(values[2])
        return tuple(values)

    tempfile._sanitize_params = absolute_temp
    windows = os.name == "nt"
    sep = os.sep
    getcwd, lstat, readlink, fspath = os.getcwd, os.lstat, os.readlink, os.fspath
    import stat
    is_link = stat.S_ISLNK
    if windows:
        import nt
        full_path, final_path = nt._getfullpathname, nt._getfinalpathname
    encoding = sys.getfilesystemencoding()
    as_str, decode, is_instance, length, any_of = str.__str__, bytes.decode, isinstance, len, any
    message = REFUSED
    str_type, bytes_type, int_type, os_error = str, bytes, int, OSError
    refused, refused_import = Refused, RefusedImport
    write_flags = 0
    for name in ("O_WRONLY", "O_RDWR", "O_APPEND", "O_CREAT", "O_TRUNC", "O_EXCL"):
        write_flags |= getattr(os, name, 0)
    runners = frozenset({"subprocess.Popen", "os.system", "os.exec", "os.spawn", "os.posix_spawn", "os.startfile",
                         "os.fork", "os.forkpty", "_winapi.CreateProcess", "os.symlink", "os.link", "gc.get_objects",
                         "gc.get_referrers", "gc.get_referents", "sys.setprofile", "sys.settrace"})
    native = frozenset({"ctypes", "_ctypes"})

    def deny(what):
        raise refused(message + what)

    def text(path):
        if is_instance(path, bytes_type):
            return decode(path, encoding, "surrogateescape")
        if is_instance(path, str_type):
            return as_str(path)           # a str subclass could lie in its own methods
        return as_str(fspath(path))

    def split(path):
        return [p for p in path.replace("/", sep).split(sep) if p]

    def real_posix(path, follow):
        """The real path, as the system will use it: every existing symbolic link followed (the last one only when
        `follow`), '..' applied after the links, the missing tail kept as written."""
        todo = split(path if path.startswith(sep) else getcwd() + sep + path)
        done, hops, missing = sep, 0, False
        while todo:
            name = todo.pop(0)
            if name == ".":
                continue
            if name == "..":
                done = done.rsplit(sep, 1)[0] or sep
                continue
            cand = (done if done != sep else "") + sep + name
            if missing or (not todo and not follow):
                done = cand
                continue
            try:
                st = lstat(cand)
            except os_error:
                missing, done = True, cand
                continue
            if is_link(st.st_mode):
                hops += 1
                if hops > 40:
                    deny(path)
                target = readlink(cand)
                if target.startswith(sep):
                    done = sep
                todo = split(target) + todo
            else:
                done = cand
        return done

    def real_windows(path, follow):
        full = full_path(path)
        head, tail = full, []
        if not follow:
            head, _, last = full.rpartition(sep)
            tail = [last]
        while True:
            try:
                head = final_path(head)
                break
            except os_error:
                up, _, last = head.rpartition(sep)
                if not up or up == head:
                    break
                head, tail = up, [last] + tail
        for prefix in ("\\\\?\\UNC\\", "\\\\?\\"):
            if head.startswith(prefix):
                head = ("\\\\" if prefix.endswith("UNC\\") else "") + head[length(prefix):]
                break
        return sep.join([head.rstrip(sep)] + tail).casefold()

    real = real_windows if windows else real_posix
    roots = tuple(real(topic + sep + area, True) for area in WRITE_AREAS)
    suffixes = (".so", ".pyd", ".dll", ".dylib")      # native code a later import would load outside the hook

    def check(path, follow=True):
        if is_instance(path, int_type):
            return
        name = text(path)
        where = real(name, follow)
        if not any_of(where == r or where.startswith(r + sep) for r in roots):
            deny(name)
        if where.casefold().endswith(suffixes) or ".so." in where.rsplit(sep, 1)[-1]:
            deny(name)

    def no_dir_fd(*fds):
        for fd in fds:
            if fd is not None and fd != -1:
                deny("una ruta relativa a una carpeta abierta (dir_fd)")

    me = []
    # Only kuma deletes (creator, nota 79; confirmed 2026-11-24): a work script may overwrite its own drafts, but it
    # may delete only what it created in this same run (its temporary files and folders), never what already existed.
    made = set()

    def exists(path):
        try:
            lstat(path)
            return True
        except os_error:
            return False

    def note_new(path, follow=True):
        if is_instance(path, int_type):
            return
        where = real(text(path), follow)
        if not exists(where):
            made.add(where)

    def hook(event, args):
        if event == "open":
            path, mode, flags = args
            if is_instance(path, int_type):
                return
            writes = flags & write_flags if is_instance(flags, int_type) else \
                any_of(c in (mode or "") for c in "wax+")
            if not writes:
                return
            # os.open never tells the hook its dir_fd: a relative path could point anywhere
            if mode is None and not text(path).startswith(sep) and not (windows and ":" in text(path)):
                deny(text(path))
            check(path)
            note_new(path)
        elif event == "os.rename":
            no_dir_fd(*args[2:])
            check(args[0], False)
            check(args[1], False)
            if not is_instance(args[0], int_type) and real(text(args[0]), False) in made:
                note_new(args[1], False)     # a file it made, moved: still its own
                if real(text(args[1]), False) not in made:
                    made.add(real(text(args[1]), False))
        elif event in ("os.remove", "os.rmdir"):
            no_dir_fd(*args[1:])
            check(args[0], False)
            if is_instance(args[0], int_type) or real(text(args[0]), False) not in made:
                deny(f"{text(args[0])} (borrar es tarea de kuma: un guion de trabajo solo sobrescribe sus borradores)")
        elif event in ("os.mkdir", "os.chmod", "os.chown", "os.utime"):
            no_dir_fd(args[-1])
            if is_instance(args[0], int_type):
                deny(event)
            check(args[0])
            if event == "os.mkdir":
                note_new(args[0])
        elif event in ("os.truncate", "os.chflags", "os.lchflags", "os.setxattr", "os.removexattr"):
            if is_instance(args[0], int_type) and event != "os.truncate":
                deny(event)
            check(args[0])
        elif event == "sqlite3.connect":
            if args[0] not in (":memory:", "", b":memory:", b""):
                check(args[0])
        elif event == "socket.bind":
            if is_instance(args[1], (str_type, bytes_type)) and args[1][:1] not in ("\0", b"\0", ""):
                check(args[1])
        elif event == "_winapi.CreateFile":
            check(args[0])
        elif event in runners or event.startswith("ctypes."):
            deny(event)
        elif event == "import":
            if args[0].split(".")[0] in native:
                raise refused_import(message + "import " + args[0])
        elif event == "object.__setattr__" and me and args[0] is me[0]:
            deny(event)

    me.append(hook)
    sys.addaudithook(hook)
    if not windows:
        # subprocess audits Popen, but its helper _posixsubprocess.fork_exec starts a program without any audit event.
        # The plugin's own modules import subprocess (topic.py through nakama.py), so the helper is loaded here once,
        # and its starter replaced: a single-phase extension module, it comes back as this same object however it is
        # loaded again, and nothing keeps the original function.
        import _posixsubprocess

        def fork_exec(*args, **kwargs):
            deny("_posixsubprocess.fork_exec")

        _posixsubprocess.fork_exec = fork_exec
