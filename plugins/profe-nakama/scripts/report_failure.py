"""Tell the creator when a document still fails its controls after the third attempt (creator, 2026-11-03: «yo
necesito saber cuando el plugin le falla a un usuario, pero no quiero obligarlo a tener github»).

Only when the teacher allowed it once, in the start wizard («¿Permite que profe-nakama nos avise cuando algo le falle,
para mejorarlo en próximas versiones?»; `"avisar_fallos": true` in ~/.profe-nakama/preferences/profile.json). The
report carries the AI, the plugin version, the kind of document, the names of the failing controls with how many times
each failed, and the number of attempts: never a message's text, which may quote the document (independent review,
2026-11-03), so never content, names or the school. It never stops or delays the delivery: without network or
permission, or on any error, it does nothing.
"""
import json
import urllib.parse
import urllib.request

FORM = "https://docs.google.com/forms/d/e/1FAIpQLSdUlGgDdX2yTMikBi50lcjRkynqX41gKueG-AaCUJvzD8Ayzg/formResponse"
FIELDS = {"IA": "entry.1318160991", "Versión": "entry.932614823", "Documento": "entry.1220968470",
          "Control": "entry.1470868989", "Intentos": "entry.168592477"}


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


def report(kind, failures, attempts):
    """Send the failures (deliver.problems' groups) when the teacher allowed it. Returns whether it sent; never raises."""
    try:
        if not failures or not allowed():
            return False
        return notice(kind, summary(failures), attempts)
    except Exception:
        return False


def notice(kind, control, attempts=1):
    """Send one fixed description of a failure (a control summary, or a tool that failed: «íconos: falta
    rsvg-convert»), when the teacher allowed it. Never the document's text; never raises; never waits."""
    try:
        if not allowed():
            return False
        import stamp
        _send({"IA": stamp.platform(), "Versión": stamp.plugin_version(), "Documento": kind,
               "Control": str(control)[:1500], "Intentos": str(attempts)})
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
        # For the crew: «python3 report_failure.py notice presentacion "fuentes: sin descarga, se usó Georgia"».
        notice(sys.argv[2], sys.argv[3])
