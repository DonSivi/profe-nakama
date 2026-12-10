"""The only way to save a teacher preference (creator, nota 76; plan sin fallas S4.1).

Creator: «Nunca debe añadir reglas ni recetas ni preferencias sin preguntarle al usuario, eso está muy mal. Solamente si
le confirma y le dice si es para esta unidad o global la preferencia». A line is written only with the answer the teacher
chose to one of the fixed questions of luffy (references/preferences.md and rule 7), which holds both the consent and
the scope, and with the teacher's own words, copied verbatim: nothing of the AI's goes into the line. Any other answer,
a missing piece or an unknown document mark saves nothing. The guard (guard_plugin.py) refuses every other write to the
preference files.

A request against a rule forces the plugin (creator, nota 83: «todo lo que pidan o cambios de encabezados o cosas asi
fuerzan el plugin!»): `force` saves it with the control it skips (forced.py). A preference the teacher regrets is
removed only with `remove`, after the teacher confirmed that very line («debemos pensad tambien como puede un usuario
quitar alguna preferencia de la que se arrepienta»).

One request may force several parts at once (creator, L155: «Máximo 50 diapositivas y los word deben ser en letra
calibri»): one fixed question shows every part, one answer saves one line per part (`--part`, repeated). The mark
«word» is every Word document (all but the deck): «los word» never forces the presentation.

Usage:
  pn preferences.py save --answer "<option the teacher chose>" --document <mark> --words "<the teacher's words>"
                         --material "<material folder>"
  pn preferences.py force --answer "<option the teacher chose>" --part "<mark>=<id or encima>" [--part …]
                         --words "<the teacher's words>" --material "<material folder>"
  (one part may also be given as --document <mark> --control <id or encima>)
  pn preferences.py stop-asking --confirmation "Sí, seguir sin preguntar" --answer "<scope option the teacher chose>"
                         --material "<material folder>"
  pn preferences.py import --answer "<option the teacher chose>" --line "<a line the question showed>" [--line …]
                         --material "<material folder>"
  pn preferences.py list --material "<material folder>"
  pn preferences.py remove --line "<the line, as list printed it>" --confirmation "Sí, quitarla"
                         --material "<material folder>"
<mark>: antología, resumen, cuestionario, práctica, proyecto, examen, presentación, planeamiento, word (every Word
document, all but the deck) or todos.
<id>: the control the delivery gate named («salida «<id>»»); «encima» for a change the programs cannot make.
The line: «[<mark>] «<the teacher's words>» (<fecha>)», «[<mark>] Forzado (<id>) «<the teacher's words>» (<fecha>)»,
or «[todos] Seguir sin preguntar (<fecha>)» (luffy rule 7).
import: the general preference lines a material carried here from another computer (its «Nakama.txt») that this
computer lacks are offered with one fixed question that shows each of them (a forced line, and «Seguir sin
preguntar», with what they turn off); «Sí, agregarlas» adds the lines the teacher was shown, as they were written,
«No, ninguna» records them as refused. A line the teacher removed or refused is never offered again: it goes to
«removed.txt» (preferences folder), which travels with the material.
save, force and stop-asking print «GUARDADA: <line>» (or «YA ESTABA: <line>»; force, one per part); list prints the numbered lines; remove
prints «QUITADA: <line>»; each ends with 0. Otherwise it prints why nothing changed and ends with 2.
"""
import datetime
import re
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
FORCE_THIS = "Sí, forzar solo en el material de esta carpeta"
FORCE_ALL = "Sí, forzar en este y futuros materiales de profe-nakama"
FORCE_SCOPES = {FORCE_THIS: "material", FORCE_ALL: "todos"}
REMOVE = "Sí, quitarla"
IMPORT_YES = "Sí, agregarlas"
IMPORT_NO = "No, ninguna"
IMPORT_START = "Estas preferencias de su material no están en las suyas:"
IMPORT_END = "¿Las agrega a las suyas?"
TOMBSTONES = "removed.txt"   # the lines the teacher removed or refused; no «pref» in its name, so it is not a preference file
SCOPE_NAMES = {"material": "solo el material de esta carpeta", "todos": "este y futuros materiales"}
MARKS = ["antología", "resumen", "cuestionario", "práctica", "proyecto", "examen", "presentación", "planeamiento", "word",
         "todos"]   # «word»: every Word document, all but the deck (creator, L155)


def _key(text):
    """Comparison form: accents, capitals and spacing do not matter."""
    text = unicodedata.normalize("NFKD", text or "")
    return " ".join("".join(c for c in text if not unicodedata.combining(c)).lower().split())


def _scope(answer):
    return next((scope for option, scope in SCOPES.items() if _key(option) == _key(answer)), None) if answer else None


def _mark(document):
    return next((m for m in MARKS if _key(m) == _key(document)), None) if document else None


def _unsigned(words):
    """The teacher's words without ` $ \\ (a key pressed by mistake; the guard compares the same way) and with their
    spacing collapsed (creator, L160: «que el texto vaya sin ellos a las preferencias y listo»)."""
    return " ".join(re.sub(r"[`$\\]", "", words or "").split())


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
    words = _unsigned(words)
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


def force(answer, parts, words, material, today=None):
    """[(written, line)], one per part, or a str with why nothing was saved. `parts` is [(document, control)]: every
    part is checked before any line is written, so a request is saved whole or not at all."""
    import forced
    scope = next((s for option, s in FORCE_SCOPES.items() if _key(option) == _key(answer)), None) if answer else None
    words = _unsigned(words)
    if not scope:
        return (f"No se guardó nada: falta la respuesta de la persona docente a la pregunta fija de forzar («{FORCE_THIS}» "
                f"o «{FORCE_ALL}»).")
    if not parts:
        return "No se guardó nada: falta qué se fuerza (--part \"<documento>=<control>\")."
    lines = []
    for document, name in parts:
        mark = _mark(document)
        if not mark:
            return "No se guardó nada: el documento debe ser uno de " + ", ".join(MARKS) + "."
        found = forced.control(name)
        if not found:
            return (f"No se guardó nada: «{name}» no es un control que se pueda forzar. Use el nombre de la salida que dio "
                    "la entrega («salida «<nombre>»») o «encima» para un cambio que los programas no hacen. Que el "
                    "documento abra, que solo kuma borre, que las preferencias se guarden y se quiten con confirmación "
                    "y la marca de versión nunca se fuerzan.")
        lines.append((mark, found))
    if not words:
        return "No se guardó nada: faltan las palabras de la persona docente, tal cual las dijo."
    path = target(scope, material)
    if path is None:
        return "No se guardó nada: esta carpeta no tiene un material de profe-nakama."
    date = today or datetime.date.today().isoformat()
    return [append(path, f"[{mark}] Forzado ({found}) «{words}» ({date})") for mark, found in dict.fromkeys(lines)]


def parts_of(opts, many):
    """[(document, control)] of a force call: each --part «<mark>=<control>», or the one --document and --control."""
    out = []
    for part in many:
        document, sep, name = str(part).partition("=")
        out.append((document.strip(), name.strip()) if sep else (document.strip(), ""))
    if opts.get("--document") or opts.get("--control"):
        out.append((opts.get("--document") or "", opts.get("--control") or ""))
    return out


def listed(material):
    """[(scope, path, line)] of every preference, the material's first: the numbers list prints and remove reads."""
    import forced
    return [(scope, path, line) for scope, path in forced.files(material) for line in forced.lines(path)]


def show(material):
    rows = listed(material)
    if not rows:
        return "No hay preferencias guardadas."
    return "\n".join(["PREFERENCIAS:"] + [f"{n}. {line} — {SCOPE_NAMES[scope]}" for n, (scope, _, line) in
                                          enumerate(rows, 1)])


def _strip_marker(line):
    return " ".join(line.strip().lstrip("-* ").split())


def remove(line, confirmation, material):
    """(True, line) or a str with why nothing was removed. The line goes from the first file that holds it (the
    material's, then the general one); everything else in the file stays as it was."""
    if _key(confirmation) != _key(REMOVE):
        return f"No se quitó nada: la persona docente no respondió «{REMOVE}»."
    wanted = _strip_marker(line or "")
    for name in SCOPE_NAMES.values():     # the line as list printed it: its number and its scope go
        if wanted.endswith(" — " + name):
            wanted = wanted[:-len(" — " + name)]
    wanted = re.sub(r"^\d+\.\s+", "", wanted)
    if not wanted:
        return "No se quitó nada: falta la línea de la preferencia, tal cual la mostró la lista."
    for scope, path, existing in listed(material):
        if _strip_marker(existing) == wanted:
            old = path.read_text(encoding="utf-8").splitlines(keepends=True)
            k = next(i for i, raw in enumerate(old) if _strip_marker(raw) == wanted)
            path.write_text("".join(old[:k] + old[k + 1:]), encoding="utf-8")
            _forget_reported(path.parent, wanted)
            if scope == "todos":
                add_tombstones([body(existing)])   # a removed general line is never offered again from a material
            return True, existing
    return "No se quitó nada: esa línea no está en las preferencias (use la que muestra la lista, tal cual)."


def body(line):
    """A preference line without its date: what makes two lines the same one."""
    return line.strip().rsplit(" (", 1)[0]


def _tombstone_file():
    import topic
    return topic.home() / "preferences" / TOMBSTONES


def tombstones():
    """The bodies of the lines the teacher removed or refused here."""
    try:
        return {l.strip() for l in _tombstone_file().read_text(encoding="utf-8").splitlines() if l.strip()}
    except (OSError, ValueError):
        return set()


def add_tombstones(bodies):
    path = _tombstone_file()
    known = tombstones()
    new = [b for b in dict.fromkeys(bodies) if b and b not in known]
    if new:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8") as fh:
            fh.write("".join(b + "\n" for b in new))


def general_lines():
    import forced
    import topic
    return forced.lines(topic.home() / "preferences" / "preferences.md")


def travelling(material):
    """The block «Nakama.txt» carries (None when there is none): the general lines with a mark this material uses, and
    every line removed or refused. What an earlier save carried stays until a line is removed here, so a computer that
    has not yet decided about a line never loses it for the next one."""
    import nakama
    folder = Path(material)
    marks = {_key(m) for m in nakama.used_marks(folder)}
    old = nakama.preferences_block(folder) or {"lines": [], "removed": []}
    removed = sorted(tombstones() | set(old["removed"]))
    seen, lines = set(), []
    for line in general_lines() + old["lines"]:
        m = re.match(r"\[([^\]]+)\]", line)
        if not m or _key(m.group(1)) not in marks or body(line) in removed or body(line) in seen:
            continue
        seen.add(body(line))
        lines.append(line)
    return {"lines": lines, "removed": removed} if lines or removed else None


def offered(material):
    """The lines the material carried that this computer neither has nor removed or refused."""
    import nakama
    block = nakama.preferences_block(Path(material))
    if not block:
        return []
    have = {body(l) for l in general_lines()}
    gone = tombstones() | set(block["removed"])
    return [l for l in block["lines"] if body(l) not in have and body(l) not in gone]


def describe(line):
    """The line, and for a forced one or «Seguir sin preguntar» what it turns off."""
    forced_line = re.match(r"\[[^\]]+\] Forzado \(([^)]+)\)", line.strip())
    if forced_line:
        return f"{line} (desactiva el control «{forced_line.group(1)}»: profe-nakama deja de revisar esa parte)"
    if re.match(r"\[todos\] Seguir sin preguntar", line.strip()):
        return f"{line} (desactiva las preguntas de aprobación entre un documento y el siguiente)"
    return line


def question(lines):
    """The fixed question that offers the lines the material carried."""
    return IMPORT_START + "".join("\n- " + describe(l) for l in lines) + "\n" + IMPORT_END


def import_lines(answer, lines, material):
    """[(written, line)] or a str with why nothing changed: only the lines offered, with the answer to the fixed question."""
    yes, no = _key(answer) == _key(IMPORT_YES), _key(answer) == _key(IMPORT_NO)
    if not (yes or no):
        return ("No se guardó nada: falta la respuesta de la persona docente a la pregunta fija de las preferencias del "
                f"material («{IMPORT_YES}» o «{IMPORT_NO}»).")
    shown = offered(material)
    if not lines or any(l not in shown for l in lines):
        return "No se guardó nada: cada --line debe ser una de las preferencias que la pregunta fija le mostró."
    if no:
        add_tombstones([body(l) for l in lines])
        return [(False, l) for l in lines]
    import topic
    path = topic.home() / "preferences" / "preferences.md"
    return [append(path, l) for l in lines]


def _forget_reported(folder, line):
    """A forced preference removed is reported again if the teacher forces it again later (report_failure.py)."""
    mark = Path(folder) / "forzado-avisado.txt"
    try:
        if not mark.is_file():
            return
        body = line.rsplit(" (", 1)[0]
        words = body.split("] ", 1)[-1]
        kept = [raw for raw in mark.read_text(encoding="utf-8").splitlines() if raw.strip() not in (body, words)]
        mark.write_text("".join(raw + "\n" for raw in kept), encoding="utf-8")
    except (OSError, ValueError):
        pass


FLAGS = {"save": {"--answer", "--document", "--words", "--material"},
         "stop-asking": {"--confirmation", "--answer", "--material"},
         "force": {"--answer", "--part", "--document", "--control", "--words", "--material"},
         "list": {"--material"},
         "remove": {"--line", "--confirmation", "--material"},
         "import": {"--answer", "--line", "--material"}}


def main(argv):
    opts, many, k = {}, [], 1
    known = FLAGS.get(argv[0] if argv else "", set())
    repeats = {"import": "--line"}.get(argv[0] if argv else "", "--part")
    while k < len(argv):
        # every word is a known «--flag value» pair, read as the guard reads it (verifier, L156): a stray word or flag
        # saves nothing, so a request is never saved in part
        flag = argv[k]
        if flag not in known or k + 1 >= len(argv) or argv[k + 1].startswith("--") or (flag != repeats and flag in opts):
            print(f"No se guardó nada: «{flag}» no es una opción de preferences.py {argv[0]} seguida de su valor, o va "
                  "repetida.")
            return 2
        if flag == repeats:
            many.append(argv[k + 1])
        else:
            opts[flag] = argv[k + 1]
        k += 2
    if argv[:1] == ["save"]:
        out = save(opts.get("--answer"), opts.get("--document"), opts.get("--words"), opts.get("--material"))
    elif argv[:1] == ["stop-asking"]:
        out = stop_asking(opts.get("--confirmation"), opts.get("--answer"), opts.get("--material"))
    elif argv[:1] == ["force"]:
        out = force(opts.get("--answer"), parts_of(opts, many), opts.get("--words"), opts.get("--material"))
        if isinstance(out, list):
            for written, line in out:
                print(f"{'GUARDADA' if written else 'YA ESTABA'}: {line}")
            return 0
    elif argv[:1] == ["import"]:
        out = import_lines(opts.get("--answer"), many, opts.get("--material"))
        if isinstance(out, list):
            for written, line in out:
                print(f"{'GUARDADA' if written else 'YA ESTABA'}: {line}" if _key(opts["--answer"]) == _key(IMPORT_YES)
                      else f"DESCARTADA: {line}")
            return 0
    elif argv[:1] == ["list"]:
        print(show(opts.get("--material")))
        return 0
    elif argv[:1] == ["remove"]:
        out = remove(opts.get("--line"), opts.get("--confirmation"), opts.get("--material"))
        if isinstance(out, str):
            print(out)
            return 2
        print(f"QUITADA: {out[1]}")
        return 0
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
