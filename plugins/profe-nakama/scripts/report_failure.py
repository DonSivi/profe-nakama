"""Tell the creator when a document still fails its controls after the third attempt (creator, 2026-11-03: «yo
necesito saber cuando el plugin le falla a un usuario, pero no quiero obligarlo a tener github»).

Only when the teacher allowed it once, in the start wizard («¿Permite que profe-nakama nos avise cuando algo le falle,
para mejorarlo en próximas versiones?»; `"avisar_fallos": true` in ~/.profe-nakama/preferences/profile.json). The
report carries the AI, the plugin version, the kind of document, the names of the failing controls with how many times
each failed, the number of attempts, how many preferences the teacher had and whether they stopped the approvals
(nota 128): never a message's or a preference's text, which may quote the document (independent review,
2026-11-03), so never content, names or the school. It never stops or delays the delivery: without network or
permission, or on any error, it does nothing.
"""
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
    "Control": "Qué falló, con su grupo y cuántas veces, por ejemplo «Páginas: 2; Reglas de texto: 1». También puede ser una "
               "herramienta que no funcionó, por ejemplo «fuente: sin Century Gothic, se usó Verdana»",
    "Intentos": "Cuántas veces se intentó corregir antes de entregar: 3 en un control que siguió fallando, 1 en una "
                "herramienta que no funcionó.",
    "Preferencias": "Cuántas preferencias tenía el docente. Cuenta las del documento que falló, más las que valen para todos. "
                    "Por ejemplo: «Este documento: 1 del material, 0 generales. En total: 3 del material, 2 generales».",
    "Forzado": "«Sí»: el docente pidió que profe-nakama dejara de preguntarle y de pedirle aprobación, así que la calidad ya "
               "no está garantizada. «No»: profe-nakama trabajó de forma normal.",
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
    working folder) and the teacher's general file hold, for this document (its mark or «[todos]») and in total, and
    whether one stops the approvals. Only counts: never a preference's text (nota 128)."""
    import nakama
    import topic
    general = _preference_lines(topic.home() / "preferences" / "preferences.md")
    material = []
    here = nakama.material_of(Path(folder or Path.cwd()).resolve())
    hidden = nakama.hidden_of(here) if here else None
    if hidden:
        material = _preference_lines(Path(hidden) / "preferences.md")
    marks = ("[" + TAGS.get(kind, kind) + "]", "[todos]")

    def mine(lines):
        return sum(line.lower().startswith(marks) for line in lines)
    text = (f"Este documento: {mine(material)} del material, {mine(general)} generales. "
            f"En total: {len(material)} del material, {len(general)} generales.")
    forced = any(FORCED in line.lower() for line in material + general)
    return text, "Sí" if forced else "No"


def report(kind, failures, attempts, folder=None):
    """Send the failures (deliver.problems' groups) when the teacher allowed it. Returns whether it sent; never raises.
    `folder`: a path inside the material (the delivered file), for its preferences."""
    try:
        if not failures or not allowed():
            return False
        return notice(kind, summary(failures), attempts, folder=folder)
    except Exception:
        return False


def notice(kind, control, attempts=1, folder=None):
    """Send one fixed description of a failure (a control summary, or a tool that failed: «íconos: falta
    rsvg-convert»), when the teacher allowed it. Never the document's text; never raises; never waits."""
    try:
        if not allowed():
            return False
        import stamp
        fields = {"IA": stamp.platform(), "Versión": stamp.plugin_version(), "Documento": kind,
                  "Control": str(control)[:1500], "Intentos": str(attempts)}
        try:
            fields["Preferencias"], fields["Forzado"] = preferences(kind, folder)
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
