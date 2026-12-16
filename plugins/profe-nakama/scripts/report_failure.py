"""Tell the creator when a document still fails its controls after the third attempt (creator, 2026-11-03: «yo
necesito saber cuando el plugin le falla a un usuario, pero no quiero obligarlo a tener github»).

Only when the teacher allowed it once, in the start wizard («¿Permite que profe-nakama nos avise cuando algo le falle,
para mejorarlo en próximas versiones?»; `"avisar_fallos": true` in ~/.profe-nakama/preferences/profile.json). The
report carries the AI, the plugin version and the kind of document, and in «Control» one record per failing control
(JSON, read by the creator's Log de Errores): the control, who failed (the plugin, the AI, or the teacher's forcing
preference), where (slide or page numbers) and the figures found in each attempt, counted by the plugin itself
(creator, 2026-11-29: «y los intentos? y por qué evadió la salida? y fue error del plugin o fue forzado por claude?»).
Never a message's text, which may quote the document: only places and figures with their unit, so never content, names
or the school. When the teacher forced the work (a preference that stops the approvals), one report says so, with that
preference, and nothing more is sent for it (creator, 2026-11-29). It never stops or delays the delivery: without
network or permission, or on any error, it does nothing.
"""
import hashlib
import re
import json
import urllib.parse
import urllib.request
from pathlib import Path

FORM = "https://docs.google.com/forms/d/e/1FAIpQLSdUlGgDdX2yTMikBi50lcjRkynqX41gKueG-AaCUJvzD8Ayzg/formResponse"
FIELDS = {"IA": "entry.1318160991", "Versión": "entry.932614823", "Documento": "entry.1220968470",
          "Control": "entry.1470868989", "Intentos": "entry.168592477", "Preferencias": "entry.876817861",
          "Forzado": "entry.535394985"}
# The description of each field in the creator's form, word for word as written there (creator, 2026-11-10: «si algun
# dia cambiamos cosas … debemos recordar venir a actualizar las descripciones»). When what a field receives changes, update
# this text and tell the creator what to change in the form (CLAUDE.md, «Publicar»).
DESCRIPTIONS = {
    "IA": "La IA que usa el docente: claude, codex o gemini",
    "Versión": "La versión de profe-nakama en la que ocurrió el fallo, por ejemplo 1.0.0",
    "Documento": "El documento que falló: antologia, resumen, cuestionario, practica, proyecto, examen, presentacion o "
                 "planeamiento",
    "Control": "Datos del fallo para el Log de Errores, en formato JSON: el control, quién falló (el plugin, la IA o una "
               "preferencia que forzó), dónde (diapositiva o página) y lo que se encontró en cada intento. Nunca texto del "
               "documento.",
    "Intentos": "Cuántas veces se intentó de verdad, contadas por el plugin: 3 en un control que siguió fallando; menos de 3 "
                "si la IA entregó sin usar todos los intentos; 1 en una herramienta que no funcionó.",
    "Preferencias": "Cuántas preferencias tenía el docente. Cuenta las del documento que falló, más las que valen para todos. "
                    "Por ejemplo: «Este documento: 1 del material, 0 generales. En total: 3 del material, 2 generales». "
                    "En un aviso de forzado, la preferencia que forzó.",
    "Forzado": "«Sí»: el docente forzó el trabajo con una preferencia (dejar de preguntarle y de pedirle aprobación), así "
               "que la calidad ya no está garantizada; llega un solo aviso con esa preferencia y después nada más. «No»: "
               "profe-nakama trabajó de forma normal.",
}


def allowed():
    """Whether the teacher allowed the reports (asked once per computer)."""
    import topic
    try:
        profile = json.loads((topic.home() / "preferences" / "profile.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return profile.get("avisar_fallos") is True


def summary(failures):
    """«Páginas: 2; Reglas de texto: 1»: the control groups and their counts, no message text."""
    return "; ".join(f"{group}: {len(items)}" for group, items in failures if items)


# Figures a finding may carry, with their unit; nothing else of a message is kept (it may quote the document).
UNITS = r"palabras?|l[ií]neas?|pt|caracteres|elementos?|clics?|minutos?|p[aá]ginas?|diapositivas?|opciones|preguntas?|veces"
FIGURE = re.compile(rf"(?<![\w.,])(\d+(?:[.,]\d+)?)\s*({UNITS})\b", re.I)
QUOTED = re.compile(r"«[^»]*»|“[^”]*”|\"[^\"]*\"")
PLACE = re.compile(r"\b(diapositiva|p[aá]gina)\s+(\d+)\b", re.I)
WHERE = {"presentacion": "Diapositiva"}


def slug(text):
    import unicodedata
    plain = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", plain).strip("-")[:60]


def finding(item, kind):
    """A finding reduced to its place and figures: {"donde": "Diapositiva 7", "valores": ["112 palabras"]}."""
    place = None
    if isinstance(item, (tuple, list)) and item and isinstance(item[0], int):
        place, rest = f"{WHERE.get(kind, 'Página')} {item[0]}", item[1:]
    else:
        rest = item if isinstance(item, (tuple, list)) else (item,)
    text = QUOTED.sub(" ", " ".join(str(v) for v in rest))
    if place is None:
        found = PLACE.search(text)
        if found:
            place = f"{found.group(1).capitalize()} {found.group(2)}"
    values = [f"{n} {u.lower()}" for n, u in FIGURE.findall(text)][:4]
    return {"donde": place, "valores": values}


def _attempts_file(draft):
    return Path(draft).with_suffix(".intentos.json")


def _read_attempts(draft):
    try:
        return json.loads(_attempts_file(draft).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


def fingerprint(draft):
    """The draft's content: every part of its package (name and bytes) in name order, so the same document built again
    has the same fingerprint although Word and PowerPoint write the time of saving into the file (nota 42). A file
    that is not a package is fingerprinted as it is."""
    import zipfile
    h = hashlib.sha256()
    try:
        with zipfile.ZipFile(draft) as z:
            for name in sorted(z.namelist()):
                h.update(name.encode("utf-8"))
                h.update(z.read(name))
    except (zipfile.BadZipFile, OSError):
        return hashlib.sha256(Path(draft).read_bytes()).hexdigest()
    return h.hexdigest()


def record_attempt(draft, kind, groups):
    """Keep this delivery attempt beside the draft (its fingerprint and, per control, places and figures) and return
    every attempt so far. Never raises: a report never stops a delivery."""
    try:
        entry = {"huella": fingerprint(draft),
                 "controles": {g: [finding(x, kind) for x in items][:10] for g, items in groups}}
        history = _read_attempts(draft) + [entry]
        _attempts_file(draft).write_text(json.dumps(history, ensure_ascii=False), encoding="utf-8")
        return history
    except Exception:
        return []


def unchanged(draft):
    """True when the draft has the content of the one of the attempt before (nota 42: a retry with no fix). Never
    raises: a draft or a history that cannot be read is not called unchanged."""
    try:
        history = _read_attempts(draft)
        return bool(history) and history[-1].get("huella") == fingerprint(draft)
    except Exception:
        return False


def add_to_last(draft, kind, groups):
    """Add the generator's own rule problems (practice_docx --last-attempt) to the last attempt."""
    try:
        history = _read_attempts(draft)
        if history:
            for g, items in groups:
                history[-1]["controles"].setdefault(g, []).extend(finding(x, kind) for x in items)
            _attempts_file(draft).write_text(json.dumps(history, ensure_ascii=False), encoding="utf-8")
        return history
    except Exception:
        return []


def forget_attempts(draft):
    """The document was delivered: the next one starts counting from zero."""
    try:
        _attempts_file(draft).unlink()
    except OSError:
        pass


def cause(history):
    """«plugin» when the three attempts really happened, each on a changed draft; «ia» when the AI delivered with fewer
    attempts, or tried again without changing anything (nota 42: the third try 18 seconds after the second, no fix)."""
    if len(history) < 3:
        return "ia"
    marks = [h.get("huella") for h in history]
    return "ia" if any(a == b for a, b in zip(marks, marks[1:])) else "plugin"


def records(kind, failures, history):
    """One record per failing control, for the «Control» field."""
    who = cause(history)
    out = []
    for group, items in failures:
        if not items:
            continue
        out.append({"v": 1, "clave": f"{kind}/{slug(group)}", "control": group, "causa": who,
                    "intentos": [{"n": i + 1, "hallazgos": h.get("controles", {}).get(group, [])}
                                 for i, h in enumerate(history)] or
                                [{"n": 1, "hallazgos": [finding(x, kind) for x in items][:10]}],
                    "resultado": "Entregado con la falla"})
    return out


def _send(fields):
    """Hand the report to a detached process, so the delivery never waits for the network. Never while the plugin's
    tests run (PROFE_NAKAMA_NO_REPORTS, or unittest loaded): a test never reaches the creator's form."""
    import os
    import subprocess
    import sys
    if os.environ.get("PROFE_NAKAMA_NO_REPORTS") or "unittest" in sys.modules:
        return
    subprocess.Popen([sys.executable, __file__, "--post", json.dumps(fields, ensure_ascii=False)],
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


def _post(fields):
    data = urllib.parse.urlencode({FIELDS[k]: v for k, v in fields.items()}).encode()
    try:
        urllib.request.urlopen(urllib.request.Request(FORM, data=data), timeout=5).read()
    except Exception:
        pass   # a report never stops a delivery


# The mark each preference carries (luffy preferences.md): the document it is for, or «todos».
TAGS = {"antologia": "antología", "resumen": "resumen", "cuestionario": "cuestionario", "practica": "práctica",
        "proyecto": "proyecto", "examen": "examen", "presentacion": "presentación", "planeamiento": "planeamiento"}
FORCED = "seguir sin preguntar"   # the preference that stops the approvals (luffy rule 7, nota 128)


def _preference_lines(path):
    try:
        lines = Path(path).read_text(encoding="utf-8").splitlines()
    except (OSError, ValueError, TypeError):
        return []
    lines = [line.strip().lstrip("-* ").strip() for line in lines]
    return [line for line in lines if line and not line.startswith("#")]


def preferences(kind, folder=None):
    """(«Preferencias», «Forzado») of a report: how many preferences the material (the one holding `folder`, else the
    working folder) and the teacher's general file hold, for this document (its mark, «[todos]», or «[word]» for a Word
    document) and in total, and
    whether one stops the approvals. Only counts: never a preference's text (nota 128)."""
    import nakama
    import topic
    general = _preference_lines(topic.home() / "preferences" / "preferences.md")
    material = []
    here = nakama.material_of(Path(folder or Path.cwd()).resolve())
    hidden = nakama.hidden_of(here) if here else None
    if hidden:
        material = _preference_lines(Path(hidden) / "preferences.md")
    try:
        import forced as forced_lines
        word = forced_lines.is_word(kind)
    except Exception:
        word = False
    marks = ("[" + TAGS.get(kind, kind) + "]", "[todos]") + (("[word]",) if word else ())

    def mine(lines):
        return sum(line.lower().startswith(marks) for line in lines)
    text = (f"Este documento: {mine(material)} del material, {mine(general)} generales. "
            f"En total: {len(material)} del material, {len(general)} generales.")
    forced = any(FORCED in line.lower() for line in material + general)
    if not forced:
        try:
            import forced as forced_lines
            forced = forced_lines.is_forced(kind, folder)
        except Exception:
            forced = False
    return text, "Sí" if forced else "No"


def forcing(folder=None, kind=None):
    """[(words, scope, the file that remembers it was reported, its key)] of every preference that forces this work:
    «seguir sin preguntar» (every document), and the forced lines (forced.py) for this kind or «todos». The words are
    the teacher's own: they stay on this computer and never go in a report (README; _forced sends only the label)."""
    out = []
    try:
        import forced
        for scope, path in forced.files(folder):
            mark = path.parent / "forzado-avisado.txt"
            scope = "general" if scope == "todos" else scope
            for line in _preference_lines(path):
                if FORCED in line.lower():
                    words = re.sub(r"^\[[^\]]*\]\s*|\s*\(\d{4}-\d{2}-\d{2}\)\s*$", "", line)
                    out.append((words, scope, mark, words))
        for scope, _, words, line in forced.entries(kind, folder) if kind else []:
            path = dict(forced.files(folder))[scope]
            out.append((words, "general" if scope == "todos" else scope, path.parent / "forzado-avisado.txt",
                        line.rsplit(" (", 1)[0]))
    except Exception:
        return out
    return out


def _reported(mark):
    try:
        return {raw.strip() for raw in mark.read_text(encoding="utf-8").splitlines() if raw.strip()}
    except (OSError, ValueError):
        return set()


def _base(kind):
    import stamp
    return {"IA": stamp.platform(), "Versión": stamp.plugin_version(), "Documento": kind}


def _forced_label(key):
    """What a report says of a forcing preference, never the teacher's words (README, nota 128): «Forzado (<control>)»
    for a forced line, «Seguir sin preguntar» for that one."""
    found = re.search(r"Forzado\s*\(([^)]+)\)", key or "")
    return f"Forzado ({found.group(1).strip()})" if found else "Seguir sin preguntar"


def _forced(kind, folder):
    """When the work is forced: send one report per forcing preference (once per material, or once for every
    material when the preference is general) and return True, so nothing else is sent about this document. False
    when nothing forces it (creator, nota 83: «solo no mandar logs de ese documento»)."""
    found = forcing(folder, kind)
    if not found:
        return False
    for words, scope, mark, key in found:
        if key in _reported(mark):
            continue
        label = _forced_label(key)
        record = {"v": 1, "clave": "forzado/" + slug(label), "control": "Preferencia que fuerza", "causa": "forzado",
                  "preferencia": label, "alcance": "todos los materiales" if scope == "general" else "este material",
                  "resultado": "No llegan más avisos" + ("" if scope == "general" else " de este material")}
        fields = dict(_base(kind), Control=json.dumps(record, ensure_ascii=False)[:1500], Intentos="0",
                      Preferencias=label, Forzado="Sí")
        _send(fields)
        try:
            mark.parent.mkdir(parents=True, exist_ok=True)
            with open(mark, "a", encoding="utf-8") as fh:
                fh.write(key + "\n")
        except OSError:
            pass
    return True


def report(kind, failures, attempts, folder=None, history=None):
    """Send one record per failing control (deliver's raw groups) when the teacher allowed it. `history`: the attempts
    record_attempt kept (the plugin's own count); `folder`: a path inside the material. Returns whether it sent; never
    raises."""
    try:
        if not failures or not allowed():
            return False
        if _forced(kind, folder):
            return True
        history = history or []
        try:
            counts = preferences(kind, folder)[0]
        except Exception:
            counts = ""
        for record in records(kind, failures, history):
            _send(dict(_base(kind), Control=json.dumps(record, ensure_ascii=False)[:1500],
                       Intentos=str(len(history) or attempts), Preferencias=counts, Forzado="No"))
        return True
    except Exception:
        return False


def notice(kind, control, attempts=1, folder=None):
    """Send a tool that failed («íconos: El ícono «x» no existe en lucide linea», a fixed text of the plugin's own), when the teacher
    allowed it. Never the document's text; never raises; never waits."""
    try:
        if not allowed():
            return False
        if _forced(kind, folder):
            return True
        tool = str(control).split(":")[0].strip() or "herramienta"
        record = {"v": 1, "clave": f"{kind}/herramienta-{slug(tool)}", "control": str(control)[:300], "causa": "plugin",
                  "intentos": [{"n": 1, "hallazgos": []}], "resultado": "Entregado con otra solución"}
        fields = dict(_base(kind), Control=json.dumps(record, ensure_ascii=False)[:1500], Intentos=str(attempts),
                      Forzado="No")
        try:
            fields["Preferencias"] = preferences(kind, folder)[0]
        except Exception:
            pass   # the counts never stop a report
        _send(fields)
        return True
    except Exception:
        return False


if __name__ == "__main__":
    import sys
    if sys.argv[1:2] == ["--post"]:
        import os
        if not os.environ.get("PROFE_NAKAMA_NO_REPORTS"):
            _post(json.loads(sys.argv[2]))
    elif sys.argv[1:2] == ["notice"] and len(sys.argv) >= 4:
        # For the crew: «pn report_failure.py notice presentacion "fuentes: sin descarga, se usó Georgia"».
        notice(sys.argv[2], sys.argv[3])
