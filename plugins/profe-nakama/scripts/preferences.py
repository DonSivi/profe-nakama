"""The only way to save a teacher preference (creator, nota 76; plan sin fallas S4.1).

Creator: «Nunca debe añadir reglas ni recetas ni preferencias sin preguntarle al usuario, eso está muy mal. Solamente si
le confirma y le dice si es para esta unidad o global la preferencia». A line is written only with the answer the teacher
chose to one of the fixed questions of luffy (references/preferences.md and rule 7), which holds both the consent and
the scope, and with the teacher's own words, copied verbatim: nothing of the AI's goes into the line. Any other answer,
a missing piece or an unknown document mark saves nothing. The guard (guard_plugin.py) refuses every other write to the
preference files.

Usage:
  pn preferences.py save --answer "<option the teacher chose>" --document <mark> --words "<the teacher's words>"
                         --material "<material folder>"
  pn preferences.py stop-asking --confirmation "Sí, seguir sin preguntar" --answer "<scope option the teacher chose>"
                         --material "<material folder>"
<mark>: antología, resumen, cuestionario, práctica, proyecto, examen, presentación, planeamiento or todos.
The line: «[<mark>] «<the teacher's words>» (<fecha>)», or «[todos] Seguir sin preguntar (<fecha>)» (luffy rule 7).
Prints «GUARDADA: <line>» (or «YA ESTABA: <line>») and ends with 0; otherwise prints why nothing was saved and ends with 2.
"""
import datetime
import sys
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

# The fixed answers (luffy SKILL.md «This plugin is immutable», rule 7, and references/preferences.md).
THIS_MATERIAL = "Sí, solo para el material de esta carpeta"
ALL_MATERIALS = "Sí, para este y futuros materiales de profe-nakama"
THIS_MATERIAL_SHORT = "Solo para el material de esta carpeta"
ALL_MATERIALS_SHORT = "Para este y futuros materiales de profe-nakama"
SCOPES = {THIS_MATERIAL: "material", THIS_MATERIAL_SHORT: "material", ALL_MATERIALS: "todos", ALL_MATERIALS_SHORT: "todos"}
STOP_ASKING = "Sí, seguir sin preguntar"
MARKS = ["antología", "resumen", "cuestionario", "práctica", "proyecto", "examen", "presentación", "planeamiento", "todos"]


def _key(text):
    """Comparison form: accents, capitals and spacing do not matter."""
    text = unicodedata.normalize("NFKD", text or "")
    return " ".join("".join(c for c in text if not unicodedata.combining(c)).lower().split())


def _scope(answer):
    return next((scope for option, scope in SCOPES.items() if _key(option) == _key(answer)), None) if answer else None


def _mark(document):
    return next((m for m in MARKS if _key(m) == _key(document)), None) if document else None


def target(scope, material):
    """The preference file of the scope: the general one, or the hidden folder's of the material's topic."""
    import nakama
    import topic
    if scope == "todos":
        return topic.home() / "preferences" / "preferences.md"
    folder = nakama.material_of(Path(material).resolve()) if material else None
    hidden = nakama.hidden_of(folder) if folder else None
    return Path(hidden) / "preferences.md" if hidden else None


def append(path, line):
    """Add the line, once: (True, line) when written, (False, line) when it was already there."""
    path.parent.mkdir(parents=True, exist_ok=True)
    old = path.read_text(encoding="utf-8") if path.is_file() else ""
    body = line.rsplit(" (", 1)[0]
    if any(existing.strip().rsplit(" (", 1)[0] == body for existing in old.splitlines()):
        return False, line
    if old and not old.endswith("\n"):
        old += "\n"
    path.write_text(old + line + "\n", encoding="utf-8")
    return True, line


def save(answer, document, words, material, today=None):
    """(written, line) or a str with why nothing was saved."""
    scope, mark = _scope(answer), _mark(document)
    words = " ".join((words or "").split())
    if not scope:
        return ("No se guardó nada: falta la respuesta de la persona docente a la pregunta fija de preferencias "
                f"(«{THIS_MATERIAL}» o «{ALL_MATERIALS}»).")
    if not mark:
        return "No se guardó nada: el documento debe ser uno de " + ", ".join(MARKS) + "."
    if not words:
        return "No se guardó nada: faltan las palabras de la persona docente, tal cual las dijo."
    path = target(scope, material)
    if path is None:
        return "No se guardó nada: esta carpeta no tiene un material de profe-nakama."
    return append(path, f"[{mark}] «{words}» ({today or datetime.date.today().isoformat()})")


def stop_asking(confirmation, answer, material, today=None):
    scope = _scope(answer)
    if _key(confirmation) != _key(STOP_ASKING):
        return f"No se guardó nada: la persona docente no respondió «{STOP_ASKING}»."
    if not scope:
        return (f"No se guardó nada: falta para qué materiales lo guarda («{THIS_MATERIAL_SHORT}» o "
                f"«{ALL_MATERIALS_SHORT}»).")
    path = target(scope, material)
    if path is None:
        return "No se guardó nada: esta carpeta no tiene un material de profe-nakama."
    return append(path, f"[todos] Seguir sin preguntar ({today or datetime.date.today().isoformat()})")


def main(argv):
    opts, k = {}, 1
    while k < len(argv):
        if argv[k].startswith("--") and k + 1 < len(argv):
            opts[argv[k]] = argv[k + 1]
            k += 2
        else:
            k += 1
    if argv[:1] == ["save"]:
        out = save(opts.get("--answer"), opts.get("--document"), opts.get("--words"), opts.get("--material"))
    elif argv[:1] == ["stop-asking"]:
        out = stop_asking(opts.get("--confirmation"), opts.get("--answer"), opts.get("--material"))
    else:
        print(next(b for b in __doc__.split("\n\n") if b.startswith("Usage:")))
        return 2
    if isinstance(out, str):
        print(out)
        return 2
    written, line = out
    print(f"{'GUARDADA' if written else 'YA ESTABA'}: {line}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
