"""The cage a crew member's work script runs in (creator, 2026-11-24).

A work script (nami's deck script, engine.md) lives in a work area of the topic's hidden folder
(~/.profe-nakama/topics/<Tema>/presentation/ or drafts/). Instead of guessing from its text what it will do, run.py
installs a Python audit hook before its first line runs. An audit hook cannot be removed: for the rest of that process
every write, rename, delete, change of mode or new folder is checked against its real target, and refused unless it
stays inside the work areas of that topic's hidden folder; starting another program, loading native code (ctypes)
and the tricks that could reach the hook itself are refused too. Reads stay allowed. Plugin functions called from the
script are covered the same way, so delivering into the material folder stays the job of deliver.py run as a plugin
program, never from a work script.

A few calls write in C without any audit event (independent recheck, 2026-11-25): lxml writing to a path or through
XSLT, os.mkfifo and os.mknod. install() replaces them, before the script runs, with wrappers that raise the CALL event:
the hook itself checks the call and runs the original, which only the hook holds. sqlite3 is refused outright: a
connection, even ':memory:', could ATTACH or VACUUM INTO any file, or load native code.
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
CALL = "profe_nakama.sandbox.call"     # raised by the wrappers install() puts on calls that write in C (see install)


class Refused(PermissionError):
    """A work script tried something outside its cage. Its text is always the cage message: shutil (Python 3.12)
    sets `filename` on the error it re-raises, which would turn an OSError's text into «[Errno None] None: …»."""

    def __str__(self):
        return str(self.args[0]) if self.args else REFUSED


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


def type_setter():
    """A function that sets an attribute on a C extension type, such as lxml's, that Python keeps immutable, or None
    when this Python's type layout is not the one expected. It is used once, by install(), before the hook exists:
    afterwards every ctypes call is refused."""
    import ctypes
    try:
        word = ctypes.sizeof(ctypes.c_void_p)
        # PyTypeObject: the PyVarObject header, then 18 pointer-sized fields before tp_flags (CPython 3.9 to 3.14)
        offset = object.__basicsize__ + word + 18 * word

        def flags(cls):
            return ctypes.c_ulong.from_address(id(cls) + offset)

        if any(flags(cls).value != cls.__flags__ for cls in (int, type, str)):
            return None
        heap, immutable = 1 << 9, 1 << 8

        def setter(cls, name, value):
            cell = flags(cls)
            saved = cell.value
            if saved != cls.__flags__:
                raise RuntimeError(f"unexpected type layout: {cls!r}")
            # unlocked only for this one assignment: 3.10+ checks Py_TPFLAGS_IMMUTABLETYPE, 3.9 Py_TPFLAGS_HEAPTYPE
            cell.value = saved & ~immutable if sys.version_info >= (3, 10) else saved | heap
            try:
                type.__setattr__(cls, name, value)     # the normal way: Python updates its slots and caches
            finally:
                cell.value = saved
        return setter
    finally:
        for module in [m for m in sys.modules if m == "_ctypes" or m == "ctypes" or m.startswith("ctypes.")]:
            del sys.modules[module]     # a later `import ctypes` is a new import again, and the hook refuses it


def lock_lxml(trusted, guarded, deny, native):
    """lxml writes to a path in C, below the audit hook (ElementTree.write, write_c14n, xmlfile, htmlfile) and XSLT
    writes files with exsl:document. Inside the cage lxml writes only to a file object opened through Python (whose
    open the hook checks), and every XSLT runs with XSLTAccessControl.DENY_WRITE. When this Python's types cannot be
    changed, lxml is not imported at all."""
    setter = type_setter()
    if setter is None:
        native.add("lxml")
        return
    try:
        from lxml import etree
    except ImportError:
        return
    namespace = type(sys.implementation)
    as_str, is_instance, str_type, bytes_type, length, get = str.__str__, isinstance, str, bytes, len, getattr
    deny_write = etree.XSLTAccessControl.DENY_WRITE

    def target(what):
        try:
            return as_str(what) if is_instance(what, str_type) else \
                as_str(bytes.decode(what, "utf-8", "replace")) if is_instance(what, bytes_type) else "lxml"
        except TypeError:
            return "lxml"

    def to_file_object(args, kwargs):
        if length(args) < 2:
            deny("lxml")
        write = None if is_instance(args[1], (str_type, bytes_type)) else get(args[1], "write", None)
        if write is None:          # a path (str, bytes, PathLike): lxml would open it in C
            deny(target(args[1]) + " (lxml escribe solo en un archivo abierto con open)")
        # lxml sees only an object with `write`: never a path, whatever the script's object answers later
        return (args[0], namespace(write=write)) + args[2:], kwargs

    def refused_class(name):
        def refuse(self, *args, **kwargs):
            deny("lxml " + name)          # no plugin part uses it: refused even with a file object
        return refuse

    def xslt_deny_write(args, kwargs):
        kwargs["access_control"] = deny_write
        return args, kwargs

    tree = etree._ElementTree
    for name in ("write", "write_c14n"):
        trusted["lxml." + name] = (to_file_object, tree.__dict__[name])
        setter(tree, name, guarded("lxml." + name))
    trusted["lxml.XSLT"] = (xslt_deny_write, etree.XSLT.__dict__["__init__"])
    setter(etree.XSLT, "__init__", guarded("lxml.XSLT"))
    for cls in (etree.xmlfile, etree.htmlfile):
        setter(cls, "__init__", refused_class(cls.__name__))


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
    getcwd, lstat, readlink, fspath, expand = os.getcwd, os.lstat, os.readlink, os.fspath, os.path.expanduser
    import stat
    is_link = stat.S_ISLNK
    if windows:
        import nt
        full_path, final_path = nt._getfullpathname, nt._getfinalpathname
    encoding = sys.getfilesystemencoding()
    as_str, decode, is_instance, length, any_of = str.__str__, bytes.decode, isinstance, len, any
    message = REFUSED
    str_type, bytes_type, int_type, os_error, tuple_type, dict_type = str, bytes, int, OSError, tuple, dict
    refused, refused_import = Refused, RefusedImport
    write_flags = 0
    for name in ("O_WRONLY", "O_RDWR", "O_APPEND", "O_CREAT", "O_TRUNC", "O_EXCL"):
        write_flags |= getattr(os, name, 0)
    runners = frozenset({"subprocess.Popen", "os.system", "os.exec", "os.spawn", "os.posix_spawn", "os.startfile",
                         "os.fork", "os.forkpty", "_winapi.CreateProcess", "os.symlink", "os.link", "gc.get_objects",
                         "gc.get_referrers", "gc.get_referents", "sys.setprofile", "sys.settrace"})
    native = {"ctypes", "_ctypes"}     # lock_lxml adds lxml when it cannot lock it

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
            deny("sqlite3")       # any connection can ATTACH or VACUUM INTO a file, or load native code
        elif event == CALL:
            name, call_args, call_kwargs, box = args
            entry = trusted.get(name) if is_instance(name, str_type) else None
            if entry is None:
                deny(event)
            guard, original = entry
            call_args, call_kwargs = guard(tuple_type(call_args), dict_type(call_kwargs))   # exact copies
            box.append(original(*call_args, **call_kwargs))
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

    # The calls below write in C without an audit event. Each is replaced by a wrapper that raises CALL; the hook
    # checks the arguments and runs the original, which only `trusted` (reachable from the hook alone) keeps.
    trusted = {}
    namespace = type(sys.implementation)              # types.SimpleNamespace: a type nobody can add methods to
    audit = sys.audit

    def guarded(name):
        def call(*args, **kwargs):
            box = []
            audit(CALL, name, args, kwargs, box)
            return box[0]
        return call

    lock_lxml(trusted, guarded, deny, native)       # first: importing lxml imports built-in modules

    def make_node(args, kwargs):                       # os.mkfifo and os.mknod, treated like os.mkdir
        if "path" in kwargs:
            args = (kwargs.pop("path"),) + args
        if length(args) < 1:
            deny("os.mkfifo")
        no_dir_fd(kwargs.get("dir_fd"))
        path = args[0] if is_instance(args[0], int_type) else text(args[0])    # converted once: no second answer
        check(path)
        note_new(path)
        return (path,) + args[1:], kwargs

    for name in ("mkfifo", "mknod"):
        if hasattr(os, name):
            trusted["os." + name] = (make_node, getattr(os, name))
            wrapper = guarded("os." + name)
            setattr(os, name, wrapper)
            if not windows:
                import posix
                setattr(posix, name, wrapper)

    def history(at):                        # readline writes its history file in C, without an audit event
        def guard(args, kwargs):            # `at`: where the filename goes (append_history_file(nelements, filename))
            if "filename" in kwargs:
                name = kwargs.pop("filename")
            else:
                name = args[at] if length(args) > at else None
            path = text(name) if name is not None else expand("~/.history")
            check(path)
            note_new(path)
            return args[:at] + (path,), kwargs
        return guard

    def database(args, kwargs):             # _dbm and _gdbm open their files in C, without an audit event
        if "filename" in kwargs:
            args = (kwargs.pop("filename"),) + args
        if length(args) < 1:
            deny("dbm")
        path = text(args[0])
        flag = args[1] if length(args) > 1 else kwargs.get("flag", "r")
        if not is_instance(flag, str_type) or any_of(c not in "r" for c in flag):
            check(path)                     # any flag but «r» may create or change the file (and path + «.db»…)
        return (path,) + args[1:], kwargs

    for module, name, guard in (("readline", "write_history_file", history(0)),
                                ("readline", "append_history_file", history(1)),
                                ("_dbm", "open", database), ("_gdbm", "open", database)):
        try:
            loaded = __import__(module)
        except ImportError:
            continue
        if hasattr(loaded, name):
            trusted[module + "." + name] = (guard, getattr(loaded, name))
            setattr(loaded, name, guarded(module + "." + name))
    if not windows:
        # subprocess audits Popen, but its helper _posixsubprocess.fork_exec starts a program without any audit event.
        # The plugin's own modules import subprocess (topic.py through nakama.py), so the helper is loaded here once,
        # and its starter replaced; a fresh copy of the module is refused below (new_module).
        import _posixsubprocess

        def fork_exec(*args, **kwargs):
            deny("_posixsubprocess.fork_exec")

        _posixsubprocess.fork_exec = fork_exec
    import _imp
    # modules whose functions install() replaced: a fresh copy would bring the originals back
    replaced = ("posix", "nt", "_imp", "_posixsubprocess", "readline", "_dbm", "_gdbm")

    def new_module(args, kwargs):
        """Every built-in or compiled module is created through _imp (also by importlib.import_module and
        module_from_spec, which raise no `import` event): a fresh posix would bring back the real os.mkfifo, a fresh
        _imp the real loaders, a fresh _posixsubprocess the real fork_exec, and ctypes native code."""
        spec = args[0]
        name = as_str(spec.name)                        # read once: the spec could answer differently later
        if name in replaced or name.split(".")[0] in native:
            raise refused_import(message + "import " + name)
        origin = spec.origin
        copy = namespace(name=name, origin=origin if origin is None else text(origin), loader=spec.loader,
                         parent=name.rpartition(".")[0], submodule_search_locations=spec.submodule_search_locations)
        return (copy,) + args[1:], kwargs

    for name in ("create_builtin", "create_dynamic"):
        trusted["_imp." + name] = (new_module, getattr(_imp, name))
    for name in ("create_builtin", "create_dynamic"):   # last: from here on no import may run before the hook
        setattr(_imp, name, guarded("_imp." + name))

    me.append(hook)
    sys.addaudithook(hook)
