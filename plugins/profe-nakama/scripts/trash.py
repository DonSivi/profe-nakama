"""Move a file or folder to the system Trash (Recycle Bin), so the teacher can recover it (creator, 2026-10-17).

Uses each system's own file API, which needs no permission from the teacher: NSFileManager on macOS,
SHFileOperationW with undo on Windows, and the freedesktop.org Trash folder on Linux.
Never deletes anything for good: if the Trash cannot take an item, it raises TrashError and the item stays.
"""
import ctypes
import ctypes.util
import os
import shutil
import sys
import time
from pathlib import Path


class TrashError(Exception):
    """The system Trash did not take the item; nothing was deleted."""


def _macos(path):
    objc = ctypes.cdll.LoadLibrary(ctypes.util.find_library("objc"))
    ctypes.cdll.LoadLibrary(ctypes.util.find_library("Foundation"))
    objc.objc_getClass.restype = ctypes.c_void_p
    objc.sel_registerName.restype = ctypes.c_void_p

    def send(restype, obj, name, *args):
        f = objc.objc_msgSend
        f.restype = restype
        f.argtypes = [ctypes.c_void_p, ctypes.c_void_p] + [type(a) if isinstance(a, ctypes._SimpleCData) else ctypes.c_void_p
                                                           for a in args]
        return f(obj, objc.sel_registerName(name.encode()), *args)

    cls = lambda n: objc.objc_getClass(n.encode())
    manager = send(ctypes.c_void_p, cls("NSFileManager"), "defaultManager")
    text = send(ctypes.c_void_p, cls("NSString"), "stringWithUTF8String:", ctypes.c_char_p(str(path).encode()))
    url = send(ctypes.c_void_p, cls("NSURL"), "fileURLWithPath:", ctypes.c_void_p(text))
    return bool(send(ctypes.c_bool, manager, "trashItemAtURL:resultingItemURL:error:",
                     ctypes.c_void_p(url), ctypes.c_void_p(None), ctypes.c_void_p(None)))


def _windows(path):
    from ctypes import wintypes

    class SHFILEOPSTRUCTW(ctypes.Structure):
        _fields_ = [("hwnd", wintypes.HWND), ("wFunc", wintypes.UINT), ("pFrom", wintypes.LPCWSTR),
                    ("pTo", wintypes.LPCWSTR), ("fFlags", ctypes.c_uint16), ("fAnyOperationsAborted", wintypes.BOOL),
                    ("hNameMappings", ctypes.c_void_p), ("lpszProgressTitle", wintypes.LPCWSTR)]

    FO_DELETE, FOF_SILENT, FOF_NOCONFIRMATION, FOF_ALLOWUNDO, FOF_NOERRORUI = 3, 0x4, 0x10, 0x40, 0x400
    op = SHFILEOPSTRUCTW(wFunc=FO_DELETE, pFrom=str(path) + "\0",
                         fFlags=FOF_ALLOWUNDO | FOF_NOCONFIRMATION | FOF_SILENT | FOF_NOERRORUI)
    return ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op)) == 0 and not op.fAnyOperationsAborted


def _linux(path):
    trash = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share") / "Trash"
    (trash / "files").mkdir(parents=True, exist_ok=True)
    (trash / "info").mkdir(parents=True, exist_ok=True)
    name, n = path.name, 1
    while (trash / "files" / name).exists() or (trash / "info" / f"{name}.trashinfo").exists():
        n += 1
        name = f"{path.stem} {n}{path.suffix}"
    (trash / "info" / f"{name}.trashinfo").write_text(
        f"[Trash Info]\nPath={path}\nDeletionDate={time.strftime('%Y-%m-%dT%H:%M:%S')}\n", encoding="utf-8")
    shutil.move(str(path), str(trash / "files" / name))
    return True


def to_trash(path):
    path = Path(os.path.abspath(path))
    if not path.exists() and not path.is_symlink():
        return
    try:
        ok = _macos(path) if sys.platform == "darwin" else _windows(path) if os.name == "nt" else _linux(path)
    except OSError as e:
        # invariant: caught by cleanup: an item the Trash cannot take stays and is listed, never deleted
        raise TrashError(f"{path}: {e}") from e
    if not ok or path.exists() or path.is_symlink():
        # invariant: caught by cleanup: an item the Trash cannot take stays and is listed, never deleted
        raise TrashError(str(path))
