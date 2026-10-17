"""Save the teacher's Unsplash Access Key in their private preferences file, without showing it anywhere.

The teacher runs this in THEIR OWN terminal (not in the Claude conversation), so the key never enters the chat:
    python3 "<plugin>/scripts/guardar_clave_unsplash.py"
The key is typed without being shown, checked once against the Unsplash API (unless --sin-verificar), and saved to
~/.profe-nakama/preferencias/unsplash.key, readable only by the teacher's user. imagenes_libres.py reads it from there.
To stop using Unsplash, delete that file.
"""
import getpass
import json
import os
import sys
import urllib.request
from pathlib import Path

DESTINO = Path("~/.profe-nakama/preferencias/unsplash.key")


def verificar(key):
    req = urllib.request.Request("https://api.unsplash.com/photos/random",
                                 headers={"Authorization": f"Client-ID {key}", "Accept-Version": "v1"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            json.loads(r.read())
        return True
    except Exception:
        return False


def main(argv):
    if sys.stdin.isatty():
        key = getpass.getpass("Pegá tu Access Key de Unsplash (no se va a ver mientras la pegás) y presioná Enter: ").strip()
    else:
        key = sys.stdin.readline().strip()
    if not key:
        print("No se guardó nada: la clave estaba vacía.")
        return 1
    if "--sin-verificar" not in argv and not verificar(key):
        print("Unsplash no aceptó esa clave. Revisá que sea la «Access Key» (no la «Secret key») y probá de nuevo.")
        return 1
    path = DESTINO.expanduser()
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf8") as f:
        f.write(key + "\n")
    os.chmod(path, 0o600)
    print("Listo: la clave quedó guardada en tus preferencias de profe-nakama. Ya podés volver a Claude.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
