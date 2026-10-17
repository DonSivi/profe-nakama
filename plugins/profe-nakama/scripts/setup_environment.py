"""Check or install the Python components profe-nakama needs, in the plugin's own data folder.

Usage: python3 setup_environment.py [--revisar] <deps_dir>
  --revisar   only check; never installs (exit 1 when something is missing)
  <deps_dir>  the plugin's data folder for components, e.g. "${CLAUDE_PLUGIN_DATA}/python-packages"

Components are installed with pip into <deps_dir> only (never system-wide), and scripts run with
PYTHONPATH=<deps_dir>. The check imports each component in a clean interpreter that sees only the standard
library and <deps_dir>, so a copy installed elsewhere on the computer never hides a missing one.
"""
import subprocess
import sys
from pathlib import Path

MIN_PYTHON = (3, 9)
# (pip requirement, module to import). Ranges, not pins: pip picks the newest release that supports the
# teacher's Python version and operating system.
COMPONENTS = [
    ("python-docx>=1.1,<2", "docx"),
    ("python-pptx>=1.0,<2", "pptx"),
    ("lxml>=5", "lxml"),
    ("Pillow>=10", "PIL"),
    ("numpy>=1.26", "numpy"),
]


def name(requirement):
    return requirement.split(">")[0].split("<")[0].split("=")[0]


def missing(deps):
    """Components that a clean interpreter cannot import from deps."""
    out = []
    for req, module in COMPONENTS:
        code = f"import sys; sys.path.insert(0, {str(deps)!r}); import {module}"
        if subprocess.run([sys.executable, "-I", "-S", "-c", code], capture_output=True).returncode != 0:
            out.append(name(req))
    return out


def main(argv):
    check_only = "--revisar" in argv
    args = [a for a in argv if a != "--revisar"]
    if len(args) != 1:
        print(__doc__.split("\n\n")[1])
        print("Uso: python3 setup_environment.py [--revisar] <carpeta_de_componentes>")
        return 2
    if sys.version_info < MIN_PYTHON:
        print(f"Se necesita Python {MIN_PYTHON[0]}.{MIN_PYTHON[1]} o más reciente; este es {sys.version.split()[0]}.")
        return 1
    deps = Path(args[0]).expanduser()
    absent = missing(deps)
    if not absent:
        print(f"OK: todos los componentes están listos en {deps}")
        return 0
    if check_only:
        print("Faltan componentes: " + ", ".join(absent))
        return 1
    deps.mkdir(parents=True, exist_ok=True)
    reqs = [req for req, _ in COMPONENTS if name(req) in absent]
    print("Instalando: " + ", ".join(absent))
    result = subprocess.run([sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "--quiet",
                             "--upgrade", "--target", str(deps), *reqs])
    if result.returncode != 0:
        print("No se pudieron instalar los componentes (revise la conexión a internet o que pip esté disponible).")
        return 1
    still = missing(deps)
    if still:
        print("Se instalaron, pero no se pueden usar: " + ", ".join(still))
        return 1
    print(f"OK: componentes instalados en {deps}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
