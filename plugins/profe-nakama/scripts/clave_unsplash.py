"""The teacher's optional Unsplash key, in a plain settings file the agent prepares and opens for them (creator,
2026-10-10). The teacher never uses a terminal, commands, environment variables or the chat for it.

    python3 clave_unsplash.py preparar   create ~/.profe-nakama/preferencias/configuracion.txt (if absent) with an
                                         empty «UNSPLASH_KEY=» line, and open it in the computer's text editor
                                         (TextEdit on macOS, Notepad on Windows); the teacher pastes, saves, closes
    python3 clave_unsplash.py revisar    say, in plain words, whether a key is saved and whether Unsplash accepts it

The agent runs these commands; the teacher only sees the text editor. The key is never printed, logged or read by
the agent's file tools: only imagenes_libres.py loads it, inside the HTTP request. Deleting the line or the file
goes back to the free image banks.
"""
import json
import subprocess
import sys
import urllib.request
from pathlib import Path

ARCHIVO = Path("~/.profe-nakama/preferencias/configuracion.txt")
PLANTILLA = """# Configuración de Profe Nakama
#
# Para usar fotos de Unsplash, pegue su «Access Key» después del signo =, sin espacios.
# Luego guarde el archivo y ciérrelo. Para dejar de usar Unsplash, borre la clave.
UNSPLASH_KEY=
"""


def archivo():
    return ARCHIVO.expanduser()


def leer_clave(path=None):
    """The key saved in the settings file, or None. Never printed."""
    path = path or archivo()
    if not path.exists():
        return None
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line.startswith("UNSPLASH_KEY="):
            return line.split("=", 1)[1].strip() or None
    return None


def abrir(path):
    """Open the file in the computer's own text editor, as a person would by double-clicking it."""
    if sys.platform == "darwin":
        cmd = ["open", "-t", str(path)]
    elif sys.platform.startswith("win"):
        cmd = ["notepad", str(path)]
    else:
        cmd = ["xdg-open", str(path)]
    subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def aceptada(key):
    req = urllib.request.Request("https://api.unsplash.com/photos/random",
                                 headers={"Authorization": f"Client-ID {key}", "Accept-Version": "v1"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            json.loads(r.read())
        return True
    except Exception:
        return False


def main(argv):
    path = archivo()
    if argv[:1] == ["preparar"]:
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(PLANTILLA, encoding="utf-8")
        elif "UNSPLASH_KEY=" not in path.read_text(encoding="utf-8"):
            with path.open("a", encoding="utf-8") as f:
                f.write("\nUNSPLASH_KEY=\n")
        if "--sin-abrir" not in argv:
            abrir(path)
        print(f"Archivo de configuración listo y abierto: {path}")
        return 0
    if argv[:1] == ["revisar"]:
        key = leer_clave(path)
        if not key:
            print("La clave de Unsplash no está configurada: se usan los bancos de fotos gratuitos.")
            return 1
        if "--sin-verificar" in argv:
            print("Hay una clave guardada (sin verificar).")
            return 0
        if aceptada(key):
            print("Hay una clave guardada y Unsplash la acepta.")
            return 0
        print("Hay una clave guardada, pero Unsplash no la acepta: puede que se haya copiado incompleta o que sea la «Secret key».")
        return 1
    print(__doc__.split("\n\n")[1])
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
