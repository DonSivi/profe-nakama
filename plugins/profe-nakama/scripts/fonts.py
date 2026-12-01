"""Where a font file is, on macOS and on Windows (creator, 2026-11-30: «todas estas cosas funcionan en Mac pero
eventualmente también en windows, ojo con todo lo que hacés que no esté hardcodeado para macos nomás»).

The same family has other file names on each system (macOS «Arial Bold.ttf», Windows «arialbd.ttf»); the folders differ
too. `path(family, bold, italic)` gives the first file found, or None.
"""
import os
from pathlib import Path

# (family, bold, italic): the file names it has on macOS, then on Windows.
FILES = {
    ("Arial", False, False): ("Arial.ttf", "arial.ttf"),
    ("Arial", True, False): ("Arial Bold.ttf", "arialbd.ttf"),
    ("Arial", False, True): ("Arial Italic.ttf", "ariali.ttf"),
    ("Arial", True, True): ("Arial Bold Italic.ttf", "arialbi.ttf"),
    ("Century Gothic", False, False): ("Century Gothic.ttf", "GOTHIC.TTF", "gothic.ttf"),
    ("Century Gothic", True, False): ("Century Gothic Bold.ttf", "GOTHICB.TTF", "gothicb.ttf"),
    ("Verdana", False, False): ("Verdana.ttf", "verdana.ttf"),
    ("Verdana", True, False): ("Verdana Bold.ttf", "verdanab.ttf"),
}


def folders():
    """The font folders of this computer: macOS first (the system's, which the page measures were calibrated on, then
    Word's own, which has Century Gothic), then Windows."""
    out = [Path("/System/Library/Fonts/Supplemental"), Path("/Applications/Microsoft Word.app/Contents/Resources/DFonts"),
           Path("/Library/Fonts"), Path.home() / "Library" / "Fonts",
           Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"]
    local = os.environ.get("LOCALAPPDATA")
    if local:
        out.append(Path(local) / "Microsoft" / "Windows" / "Fonts")
    return out


def path(family, bold=False, italic=False):
    """The font file of that family and style, or None when this computer does not have it."""
    names = FILES.get((family, bool(bold), bool(italic)), ())
    for folder in folders():
        for name in names:
            candidate = folder / name
            try:
                if candidate.is_file():
                    return candidate
            except OSError:
                continue
    return None


def require(family, bold=False, italic=False):
    """The font file, or an error that names the font: a measure made with another font would be wrong."""
    found = path(family, bold, italic)
    if found is None:
        style = " ".join(s for s, on in (("negrita", bold), ("cursiva", italic)) if on)
        # invariant: Arial comes with macOS and Windows; without the font nothing can be measured, no document is judged
        raise FileNotFoundError(f"No se encuentra la letra {family}{' ' + style if style else ''} en esta computadora.")
    return found
