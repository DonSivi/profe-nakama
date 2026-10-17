"""The teacher's optional Unsplash key, in a plain settings file the agent prepares and opens for them (creator,
2026-10-10). The teacher never uses a terminal, commands, environment variables or the chat for it.

    python3 unsplash_key.py prepare   create ~/.profe-nakama/preferences/configuracion.txt (if absent) with an
                                         empty «UNSPLASH_KEY=» line, and open it in the computer's text editor
                                         (TextEdit on macOS, Notepad on Windows); the teacher pastes, saves, closes
    python3 unsplash_key.py check    say, in plain words, whether a key is saved and whether Unsplash accepts it

The agent runs these commands; the teacher only sees the text editor. The key is never printed, logged or read by
the agent's file tools: only free_images.py loads it, inside the HTTP request. Deleting the line or the file
goes back to the free image banks.
"""
import json
import subprocess
import sys
import urllib.request
from pathlib import Path

SETTINGS_FILE = Path("~/.profe-nakama/preferences/configuracion.txt")
TEMPLATE_TEXT = """# Configuración de Profe Nakama
#
# Para usar fotos de Unsplash, pegue su «Access Key» después del signo =, sin espacios.
# Luego guarde el archivo y ciérrelo. Para dejar de usar Unsplash, borre la clave.
UNSPLASH_KEY=
"""


def settings_file():
    return SETTINGS_FILE.expanduser()


def read_key(path=None):
    """The key saved in the settings file, or None. Never printed."""
    path = path or settings_file()
    if not path.exists():
        return None
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line.startswith("UNSPLASH_KEY="):
            return line.split("=", 1)[1].strip() or None
    return None


def open_file(path):
    """Open the file in the computer's own text editor, as a person would by double-clicking it."""
    if sys.platform == "darwin":
        cmd = ["open", "-t", str(path)]
    elif sys.platform.startswith("win"):
        cmd = ["notepad", str(path)]
    else:
        cmd = ["xdg-open", str(path)]
    subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def accepted(key):
    req = urllib.request.Request("https://api.unsplash.com/photos/random",
                                 headers={"Authorization": f"Client-ID {key}", "Accept-Version": "v1"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            json.loads(r.read())
        return True
    except Exception:
        return False


def main(argv):
    path = settings_file()
    if argv[:1] == ["prepare"]:
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(TEMPLATE_TEXT, encoding="utf-8")
        elif "UNSPLASH_KEY=" not in path.read_text(encoding="utf-8"):
            with path.open("a", encoding="utf-8") as f:
                f.write("\nUNSPLASH_KEY=\n")
        if "--no-open" not in argv:
            open_file(path)
        print(f"Archivo de configuración listo y abierto: {path}")
        return 0
    if argv[:1] == ["check"]:
        key = read_key(path)
        if not key:
            print("La clave de Unsplash no está configurada: se usan los bancos de fotos gratuitos.")
            return 1
        if "--no-verify" in argv:
            print("Hay una clave guardada (sin verificar).")
            return 0
        if accepted(key):
            print("Hay una clave guardada y Unsplash la acepta.")
            return 0
        print("Hay una clave guardada, pero Unsplash no la acepta: puede que se haya copiado incompleta o que sea la «Secret key».")
        return 1
    print(__doc__.split("\n\n")[1])
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
