"""The benchmark report: an interactive HTML page (benchmarks/report.html) and a summary in README.md.

Both read benchmarks/results.json (tools/metrics.py). Each run is one scenario measured on one plugin version,
in one mode (clean Claude Code, or with gentle-ai). A version's figures add up its scenarios, so versions are
compared on the same work.
"""
import base64
import json
import re
from collections import defaultdict
from pathlib import Path

from metrics import COMPONENTS, version_key
from skill_icons import CREDITS as ICON_CREDITS, ICONS

# Every dimension: label, unit, how to read it from a component's figures, and whether more is better.
DIMENSIONS = [
    ("consumo", "Consumo", "miles de tokens",
     lambda c: (c["input_tokens"] + c["output_tokens"] + c["cache_read_tokens"] + c["cache_write_tokens"]) / 1000, False),
    ("respuesta", "Texto escrito por el modelo", "miles de tokens", lambda c: c["output_tokens"] / 1000, False),
    ("tiempo", "Tiempo de trabajo", "minutos", lambda c: c["active_seconds"] / 60, False),
    ("dobles", "Trabajo repetido", "veces", lambda c: c["regenerated_documents"], False),
    ("reintentos", "Reintentos", "veces", lambda c: c["retries"], False),
    ("errores", "Errores", "veces", lambda c: c["tool_errors"] + c["duplicates"], False),
    ("iteraciones", "Iteraciones", "mensajes", lambda c: c["iterations"], False),
]
QUALITY = [
    ("primera", "Aprobado a la primera", "% de componentes", True),
    ("correcciones", "Correcciones pedidas", "veces", False),
    ("problemas", "Problemas en el documento final", "problemas", False),
]
START, END = "<!-- benchmarks:start -->", "<!-- benchmarks:end -->"


def summarize(runs):
    """{version: {mode: {"components": {name: {dimension: value}}, "total": {...}, "cost": usd, "quality": {...}}}}"""
    out = defaultdict(dict)
    for run in runs:
        slot = out[run["version"]].setdefault(run["mode"], {"components": defaultdict(lambda: defaultdict(float)),
                                                             "cost": 0.0, "verdicts": [], "scenarios": []})
        slot["scenarios"].append(run["scenario"])
        slot["cost"] += run["session"].get("cost_usd") or 0.0
        for name, figures in run["components"].items():
            for key, _, _, read, _ in DIMENSIONS:
                slot["components"][name][key] += read(figures)
        slot["verdicts"] += list(run.get("quality", {}).values())
    result = {}
    for version, modes in out.items():
        result[version] = {}
        for mode, slot in modes.items():
            comps = {name: {k: round(v, 2) for k, v in dims.items()} for name, dims in slot["components"].items()}
            total = {key: round(sum(c[key] for c in comps.values()), 2) for key, *_ in DIMENSIONS}
            verdicts = slot["verdicts"]
            quality = {}
            if verdicts:
                quality = {"primera": round(100 * sum(v["first_try"] for v in verdicts) / len(verdicts)),
                           "correcciones": sum(v["corrections"] for v in verdicts),
                           "problemas": sum(v["issues"] for v in verdicts)}
            result[version][mode] = {"components": comps, "total": total, "cost": round(slot["cost"], 2),
                                     "quality": quality, "scenarios": sorted(slot["scenarios"])}
    return dict(sorted(result.items(), key=lambda kv: version_key(kv[0])))


MODE = "gentle-ai"      # measured only with gentle-ai since 2026-10-18 (creator); clean runs stay in the data, unshown


def _mode(summary):
    """The mode the reports show: gentle-ai."""
    return MODE


def _fmt(value, unit):
    if value is None:
        return "—"
    if unit.startswith("%"):
        return f"{value:.0f}%"
    if unit == "USD":
        return f"US$ {value:.2f}".replace(".", ",")
    if value >= 100:
        return f"{value:,.0f}".replace(",", " ")
    return f"{value:.1f}".rstrip("0").rstrip(".").replace(".", ",")      # Spanish decimal comma


def _change(new, old, more_is_better):
    if new is None or old is None:
        return "—"
    if old == new:
        return "= igual"
    if old == 0:
        better = (new > old) == more_is_better
        return ("🟢" if better else "🔴") + (" ▲" if new > old else " ▼")
    pct = (new - old) / old * 100
    better = (new > old) == more_is_better
    return f"{'🟢' if better else '🔴'} {'▲' if pct > 0 else '▼'} {abs(pct):.0f}%"


def readme_section(runs):
    summary = {v: m for v, m in summarize(runs).items() if MODE in m}
    if not summary:
        return f"{START}\n_Todavía no hay mediciones._\n{END}"
    mode = _mode(summary)
    versions = [v for v in summary if mode in summary[v]][-4:]
    latest, before = versions[-1], (versions[-2] if len(versions) > 1 else None)
    rows = [("costo", "💰 Costo", "USD", lambda s: s["cost"], False)]
    rows += [(k, {"consumo": "🔋 ", "respuesta": "✍️ ", "tiempo": "⏱️ ", "dobles": "🔁 ", "reintentos": "♻️ ",
                  "errores": "⚠️ ", "iteraciones": "💬 "}[k] + label, unit, (lambda s, k=k: s["total"][k]), better)
             for k, label, unit, _, better in DIMENSIONS]
    rows += [(k, {"primera": "✅ ", "correcciones": "✏️ ", "problemas": "🐞 "}[k] + label, unit,
              (lambda s, k=k: s["quality"].get(k)), better) for k, label, unit, better in QUALITY]
    head = "| | " + " | ".join(f"**{v}**" if v == latest else v for v in versions) + " | Cambio |"
    lines = [START, "", f"Cada versión hace el mismo trabajo de prueba ({', '.join(summary[latest][mode]['scenarios'])}) "
             f"en Claude Code con gentle-ai. "
             f"El cambio compara **{latest}** con {before or 'la versión anterior'}; 🟢 es mejora y 🔴 empeora.", "",
             head, "|" + " --- |" * (len(versions) + 2)]
    for _, label, unit, read, better in rows:
        values = [read(summary[v][mode]) for v in versions]
        change = _change(values[-1], values[-2], better) if before else "—"
        lines.append(f"| {label} <sub>{unit}</sub> | " + " | ".join(
            (f"**{_fmt(x, unit)}**" if v == latest else _fmt(x, unit)) for v, x in zip(versions, values)) + f" | {change} |")
    comps = summary[latest][mode]["components"]
    named = [n for n in COMPONENTS if n in comps]
    if named:
        lines += ["", f"<details><summary>Por componente en {latest}</summary>", "",
                  "| Componente | 🔋 Consumo <sub>miles de tokens</sub> | ⏱️ Tiempo <sub>minutos</sub> | 🔁 Dobles | ♻️ Reintentos | Cambio en consumo |",
                  "| --- | --- | --- | --- | --- | --- |"]
        prev = summary[before][mode]["components"] if before else {}
        for n in named:
            c = comps[n]
            old = prev.get(n, {}).get("consumo")
            lines.append(f"| {COMPONENTS[n]} | {_fmt(c['consumo'], '')} | {_fmt(c['tiempo'], '')} | {c['dobles']:.0f} | "
                         f"{c['reintentos']:.0f} | {_change(c['consumo'], old, False)} |")
        lines += ["", "</details>"]
    lines += ["", "```mermaid", "xychart-beta", '    title "Consumo por versión (miles de tokens)"',
              "    x-axis [" + ", ".join(f'"{v}"' for v in versions) + "]",
              "    bar [" + ", ".join(f"{summary[v][mode]['total']['consumo']:.0f}" for v in versions) + "]", "```",
              "", "El informe completo, con cada medida por componente y versión, está en `benchmarks/report.html`.", END]
    return "\n".join(lines)


def update_readme(runs, path):
    path = Path(path)
    text = path.read_text(encoding="utf-8")
    section = readme_section(runs)
    if START in text and END in text:
        text = re.sub(re.escape(START) + r".*?" + re.escape(END), lambda _: section, text, flags=re.S)
    else:
        text = text.rstrip("\n") + "\n\n## Rendimiento por versión\n\n" + section + "\n"
    path.write_text(text, encoding="utf-8")


def _scenario(name):
    """A scenario's file, or {} when it is missing (a manual measurement)."""
    path = Path(__file__).resolve().parent.parent / "benchmarks" / "scenarios" / f"{name}.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _work(names):
    """What the scenarios make, in words (their description), so the page never shows a file name."""
    out = [(_scenario(n).get("description") or n).rstrip(".") for n in names]
    return "; ".join(o[:1].lower() + o[1:] for o in out)      # «La Antología…» → «la Antología…»


def _ras(names):
    """Learning outcomes the scenarios cover; a scenario that does not say counts as one."""
    return sum(_scenario(n).get("learning_outcomes", 1) for n in names)


# The measures, in the creator's words: key, name, question, unit, whether more is better, what it means.
MEASURES = [
    ("costo", "Costo", "¿Cuánto cuesta?", "USD", False,
     "Lo que gastó la prueba del plan de Claude, en dólares."),
    ("tiempo", "Tiempo", "¿Cuánto tarda?", "min", False,
     "Minutos que trabajó Claude, sin contar lo que tarda el docente en responder."),
    ("consumo", "Tokens", "¿Cuánto procesa?", "millones de tokens", False,
     "Todo el texto que Claude leyó y escribió, en millones de tokens (un token es más o menos media palabra). "
     "Es lo que más pesa en el costo."),
    ("dobles", "Trabajo repetido", "¿Repite trabajo?", "veces", False,
     "Documentos que se rehicieron: porque un validador los rechazó antes de entregarlos, o porque fue rechazado por el usuario."),
    ("tropiezos", "Errores", "¿Se tropieza?", "veces", False,
     "Documentos mal formateados o con reglas sin cumplir que encontró un validador, scripts que fallaron, "
     "y trabajo que ya estaba bien y se hizo otra vez."),
    ("primera", "A la primera", "¿Sale a la primera?", "%", True,
     "Documentos que el usuario aprobó sin pedir cambios, según su revisión."),
]
# The crew: who does each component. «otros» is the work before any skill is loaded.
CREW = {"luffy": "Luffy", "robin": "Robin", "clover": "Clover", "usopp": "Usopp", "brook": "Brook", "sanji": "Sanji",
        "zoro": "Zoro", "nami": "Nami", "franky": "Franky", "chopper": "Chopper", "kuma": "Kuma",
        "otros": "Arranque (sin skill)"}
ROLES = dict(COMPONENTS, otros="Inicio de la sesión")

# The kinds of token, in the creator's words (2026-10-19): key, name, the raw kinds it adds up, what it is.
TOKEN_KINDS = [
    ("contexto", "Contexto", ["cache_read_tokens"],
     "La conversación que el modelo vuelve a procesar en cada respuesta: todo lo anterior, desde el principio."),
    ("entrada", "Entrada", ["cache_write_tokens", "input_tokens"],
     "Lo nuevo que entra a la conversación: las palabras del docente, los archivos leídos y los resultados de los comandos."),
    ("salida", "Salida", ["output_tokens"],
     "Lo que escribe el modelo, su razonamiento incluido."),
]

# What each skill is, for the «Skills» screen, from plugins/profe-nakama/skills/<name>/SKILL.md (clover is planned).
SKILLS = [
    {"key": "luffy", "role": "Capitán", "makes": "Ningún documento: dirige el trabajo",
     "does": "Abre cada tema con un asistente de inicio, sabe qué paso sigue y le pasa cada documento a la skill que lo "
             "hace. Guarda las reglas que comparten todos los documentos.",
     "talks": ["robin", "usopp", "brook", "nami", "sanji", "zoro", "franky", "chopper", "kuma"],
     "talks_text": "Con el docente y con toda la tripulación: llama a cada skill y recibe el control cuando termina.",
     "op": "El capitán no navega solo: su fuerza es su tripulación. Luffy sabe a quién llamar en cada isla."},
    {"key": "robin", "role": "Antología", "makes": "La Antología, el libro del estudiante",
     "does": "Escribe la Antología un RA a la vez y espera la aprobación del docente antes de seguir con el siguiente.",
     "talks": ["luffy", "usopp", "brook", "nami", "clover"],
     "talks_text": "La llama Luffy. Usopp y Brook trabajan sobre cada RA que ella termina; Nami y Clover, sobre la Antología aprobada.",
     "op": "Nico Robin es la arqueóloga que lee lo que nadie más puede, y sus manos brotan donde hagan falta."},
    {"key": "clover", "role": "Resumen", "makes": "El resumen de la Antología", "soon": True,
     "does": "Hará el resumen cuando la Antología esté aprobada completa, solo con su propio texto. Mientras tanto lo "
             "hace Robin, y los benchmarks ya lo miden aparte.",
     "talks": ["luffy", "robin"],
     "talks_text": "La llamará Luffy, y partirá de la Antología de Robin.",
     "op": "El profesor Clover de Ohara fue el maestro de Robin: nadie mejor para resumir el libro de su alumna."},
    {"key": "usopp", "role": "Cuestionarios", "makes": "Un cuestionario por RA",
     "does": "Escribe diez preguntas con su respuesta por tema y arma el cuestionario de cada RA.",
     "talks": ["luffy", "robin"],
     "talks_text": "Luffy lo llama después de cada RA aprobado; pregunta sobre el texto de Robin.",
     "op": "El francotirador de la tripulación: con sus gafas, cada pregunta apunta a un tema preciso."},
    {"key": "brook", "role": "Prácticas", "makes": "Las prácticas de cada RA, con rúbrica y respuestas",
     "does": "Propone tres prácticas por RA y arma la que elige el docente, con su rúbrica y sus respuestas.",
     "talks": ["luffy", "robin"],
     "talks_text": "Luffy lo llama después de cada RA aprobado, junto con Usopp.",
     "op": "El músico sabe que se aprende ensayando: cada práctica es un ensayo, y la rúbrica, su partitura."},
    {"key": "sanji", "role": "Proyecto", "makes": "Un documento de proyecto por grupo",
     "does": "Diseña paso a paso un proyecto grupal de investigación y arma un documento por grupo con una rúbrica común.",
     "talks": ["luffy"],
     "talks_text": "Luffy lo llama solo cuando el docente pide un proyecto.",
     "op": "El cocinero alimenta a toda la tripulación: el proyecto se cocina en grupo, con una receta común."},
    {"key": "zoro", "role": "Examen", "makes": "El examen, con su tabla de distribución y su solucionario",
     "does": "Diseña y arma el examen de la unidad: escrito, o de ejecución cuando el contenido se domina en una herramienta.",
     "talks": ["luffy"],
     "talks_text": "Luffy lo llama solo cuando el docente pide un examen.",
     "op": "El espadachín vive para los duelos: el examen es el duelo de la unidad."},
    {"key": "nami", "role": "Presentación", "makes": "La presentación de PowerPoint, editable",
     "does": "Propone tres diseños, arma las diapositivas de cada RA desde la Antología aprobada, las anima y revisa "
             "cómo se ven.",
     "talks": ["luffy", "robin"],
     "talks_text": "Luffy la llama cuando la Antología, o la parte pedida, está aprobada.",
     "op": "La navegante dibuja los mapas: la presentación es el mapa que sigue la clase. Y no hay Nami sin mandarinas."},
    {"key": "franky", "role": "Planeamiento", "makes": "El «Plan de práctica pedagógica» del MEP",
     "does": "Arma el planeamiento de la unidad con la plantilla del MEP, a partir del material que de verdad se hizo.",
     "talks": ["luffy"],
     "talks_text": "Luffy lo llama al final, cuando el resto del material existe.",
     "op": "El carpintero que construyó el barco: el planeamiento es la estructura sobre la que navega la unidad."},
    {"key": "chopper", "role": "Diagnóstico", "makes": "Un diagnóstico del trabajo, por tipo de documento",
     "does": "Revisa un trabajo contra todas las reglas del plugin y la versión con que se hizo cada documento. "
             "Diagnostica; nunca corrige por su cuenta.",
     "talks": ["luffy"],
     "talks_text": "Habla con el docente; las correcciones que él acepta se las pasa a Luffy, que las reparte entre los dueños.",
     "op": "El médico de la tripulación, un reno: revisa, diagnostica y receta."},
    {"key": "kuma", "role": "Limpieza", "makes": "Ningún documento: libera espacio",
     "does": "Borra los archivos temporales al aprobar cada etapa. Cuando el docente lo pide, revisa lo demás y lo manda "
             "a la Papelera solo si él lo aprueba.",
     "talks": ["luffy"],
     "talks_text": "Luffy lo llama después de cada etapa aprobada; el docente también puede llamarlo.",
     "op": "Bartholomew Kuma hace desaparecer lo que toca con sus patas. Aquí, solo lo que ya no sirve."},
]


def _tokens(c):
    return c["input_tokens"] + c["output_tokens"] + c["cache_read_tokens"] + c["cache_write_tokens"]


# Relative price of each kind of token (Claude's list prices keep these ratios across models): reading the conversation
# again from the cache costs a tenth of new input, and writing costs five times new input.
PRICE_WEIGHT = {"input_tokens": 1.0, "output_tokens": 5.0, "cache_read_tokens": 0.1, "cache_write_tokens": 1.25}


def _price_weight(c):
    return sum(c[k] * w for k, w in PRICE_WEIGHT.items())


def _highlights(path=None):
    """The memorable summary of each version (benchmarks/versions.json), or {} when the file is missing."""
    path = Path(path) if path else Path(__file__).resolve().parent.parent / "benchmarks" / "versions.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _blank_skill():
    return {"consumo": 0.0, "tiempo": 0.0, "dobles": 0, "tropiezos": 0, "peso": 0.0, "releido": 0, "nuevo": 0,
            "rechazos": 0, "fallas": 0, "sobrantes": 0, "tuyos": 0, "models": {}, "efforts": {}, "thinking": 0}


def _add(counts, more):
    for k, n in (more or {}).items():
        counts[k] = counts.get(k, 0) + n


def _versions(runs, highlights=None):
    """Every version measured with gentle-ai, in order, with the figures the dashboard draws (per version, per skill)."""
    highlights = _highlights() if highlights is None else highlights
    by = {}
    for run in runs:
        if run["mode"] != MODE:
            continue
        v = by.setdefault(run["version"], {"version": run["version"], "scenarios": [], "costo": 0.0, "verdicts": [],
                                           "skills": {}, "releido": 0, "nuevo": 0, "kinds": {}})
        v["scenarios"].append(run["scenario"])
        v["costo"] += run["session"].get("cost_usd") or 0.0
        for c in run["components"].values():
            for k in PRICE_WEIGHT:
                v["kinds"][k] = v["kinds"].get(k, 0) + c[k]
        v["verdicts"] += list(run.get("quality", {}).values())
        for name, verdict in run.get("quality", {}).items():
            v.setdefault("first", {})[name] = verdict.get("first_try")
            v.setdefault("corrections", {})[name] = verdict.get("corrections", 0)
        for name, c in run["components"].items():
            s = v["skills"].setdefault(name, _blank_skill())
            s["consumo"] += _tokens(c) / 1e6
            s["tiempo"] += c["active_seconds"] / 60
            s["dobles"] += c["regenerated_documents"]
            s["tropiezos"] += c["tool_errors"] + c["duplicates"]
            s["rechazos"] += c.get("check_rejections", 0)
            s["fallas"] += c["tool_errors"] - c.get("check_rejections", 0)
            s["sobrantes"] += c["duplicates"]
            s["peso"] += _price_weight(c)
            s["releido"] += c["cache_read_tokens"]
            s["nuevo"] += c["input_tokens"] + c["output_tokens"] + c["cache_write_tokens"]
            _add(s["models"], c.get("models"))            # measured since 2026-10-19: older runs have none
            _add(s["efforts"], c.get("efforts"))
            s["thinking"] += c.get("thinking_tokens", 0)
            v["releido"] += c["cache_read_tokens"]
            v["nuevo"] += c["input_tokens"] + c["output_tokens"] + c["cache_write_tokens"]
    out = []
    for key in sorted(by, key=version_key):
        v = by[key]
        weight = sum(s["peso"] for s in v["skills"].values()) or 1
        v["kinds_cost"] = {k: round(v["costo"] * n * PRICE_WEIGHT[k] / weight, 3) for k, n in v["kinds"].items()}
        v["tipos"] = {k: {"tokens": sum(v["kinds"].get(r, 0) for r in raw),
                          "costo": round(sum(v["kinds_cost"].get(r, 0) for r in raw), 3)} for k, _, raw, _ in TOKEN_KINDS}
        first, corrections = v.pop("first", {}), v.pop("corrections", {})
        for n, k in corrections.items():                    # a document the user sent back is repeated work too
            s = v["skills"].setdefault(n, _blank_skill())
            s["dobles"] += k
            s["tuyos"] += k
        skills = {}
        for n, s in v["skills"].items():
            skills[n] = {k: (x if isinstance(x, dict) else round(x, 3)) for k, x in s.items() if k != "peso"}
            skills[n]["costo"] = round(v["costo"] * s["peso"] / weight, 3)    # estimated: the session's cost shared by price weight
            skills[n]["primera"] = first.get(n)
        verdicts = v.pop("verdicts")
        v.update(
            scenarios=sorted(v["scenarios"]), work=_work(sorted(v["scenarios"])), ras=_ras(v["scenarios"]),
            highlight=highlights.get(key) or None,
            costo=round(v["costo"], 2), skills=skills,
            tiempo=round(sum(s["tiempo"] for s in skills.values()), 2),
            consumo=round(sum(s["consumo"] for s in skills.values()), 3),
            dobles=sum(s["dobles"] for s in skills.values()), tropiezos=sum(s["tropiezos"] for s in skills.values()),
            primera=round(100 * sum(x["first_try"] for x in verdicts) / len(verdicts)) if verdicts else None)
        out.append(v)
    return out


def _logo():
    return (Path(__file__).resolve().parent.parent / "brand" / "fruta-del-saber.svg").read_text(encoding="utf-8").strip()


def _favicon(logo):
    """The logo as an inline icon: its colour tokens fall back to ink and paper outside the page."""
    return "data:image/svg+xml;base64," + base64.b64encode(logo.encode("utf-8")).decode("ascii")


def page(runs, highlights=None):
    """The benchmarks dashboard: the current version on its own, the last five versions side by side, and the crew."""
    versions = _versions(runs, highlights)
    data = None
    if versions:
        data = {"versions": versions, "crew": CREW, "roles": ROLES,
                "measures": [{"key": k, "name": n, "q": q, "unit": u, "more": m, "explain": e}
                             for k, n, q, u, m, e in MEASURES],
                "kinds": [{"key": k, "name": n, "explain": e} for k, n, _, e in TOKEN_KINDS]}
    skills = [dict(s, name=CREW[s["key"]], icon={"box": ICONS[s["key"]][1], "d": ICONS[s["key"]][2]}) for s in SKILLS]
    logo = _logo()
    html = (PAGE.replace("__FAVICON__", _favicon(logo))
            .replace("__SKILLS__", json.dumps({"list": skills, "credits": ICON_CREDITS}, ensure_ascii=False).replace("</", "<\\/"))
            .replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")))
    for n in range(html.count("__LOGO__")):
        html = html.replace("__LOGO__", logo.replace('id="pn-cut"', f'id="pn-cut{n}"').replace("#pn-cut)", f"#pn-cut{n})"), 1)
    return html


def write_html(runs, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(page(runs), encoding="utf-8")


PAGE = r"""<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>profe-nakama</title>
<link rel="icon" type="image/svg+xml" href="__FAVICON__">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Dela+Gothic+One&family=Zen+Kaku+Gothic+New:wght@400;500;700&display=swap" rel="stylesheet">
<script src="https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.min.js"></script>
<style>
:root {
  --paper: #fbfbf9; --panel: #ffffff; --ink: #141414; --ink-2: #4f4f4c; --ink-3: #8a8a86; --tone: #cfcfcb; --tone-2: #ececE8;
  --red: #d62b1f; --mark-ink: #141414; --mark-paper: #ffffff; color-scheme: light;
  --ease-out: cubic-bezier(0.23, 1, 0.32, 1); --ease-in-out: cubic-bezier(0.77, 0, 0.175, 1);
  --rank-0: var(--red); --rank-1: var(--ink-2); --rank-2: var(--ink-3); --rank-3: #b0b0ac; --rank-4: var(--tone); --rank-5: var(--tone-2);
}
* { box-sizing: border-box; }
html { -webkit-text-size-adjust: 100%; scrollbar-color: var(--ink-3) var(--paper); }
body { margin: 0; background: var(--paper); color: var(--ink); font: 16px/1.6 "Zen Kaku Gothic New", system-ui, sans-serif;
  font-variant-numeric: tabular-nums; }
::selection { background: var(--ink); color: var(--paper); }
.disp { font-family: "Dela Gothic One", system-ui, sans-serif; font-weight: 400; letter-spacing: -.01em; }
.wrap { max-width: 1240px; margin: 0 auto; padding: 0 28px; }
:focus-visible { outline: 3px solid var(--ink); outline-offset: 3px; }
a { color: inherit; text-underline-offset: 3px; }
mark { background: none; color: var(--red); font-weight: 700; }

/* ---- header and tabs */
.bar { display: flex; align-items: center; gap: 12px; padding-top: 22px; padding-bottom: 22px; flex-wrap: wrap; }
.bar .mark { width: 40px; height: 40px; }
.wm { font-size: 20px; }
.tabs { margin-left: auto; display: flex; gap: 4px; flex-wrap: wrap; }
.tabs a { text-decoration: none; padding: 8px 14px; font-weight: 700; font-size: 15px; border: 2.5px solid transparent;
  transition: border-color 160ms var(--ease-out), background-color 160ms var(--ease-out); }
.tabs a:hover { border-color: var(--ink); }
.tabs a[aria-current="page"] { background: var(--ink); color: var(--paper); border-color: var(--ink); }

.view { padding-bottom: 40px; }
.view:not([hidden]) { animation: rise 260ms var(--ease-out); }
@keyframes rise { from { transform: translateY(8px); } }
.head { padding: 26px 0 8px; }
.titlerow { display: flex; align-items: center; gap: 14px; flex-wrap: wrap; }
h1 { font-size: clamp(2.4rem, 6vw, 4.2rem); line-height: 1; margin: 0; text-wrap: balance; }
.lead { font-size: 18px; color: var(--ink-2); margin: 14px 0 0; max-width: 92ch; text-wrap: pretty; }
.lead b { color: var(--ink); }

/* ---- the RA selector, one state for every screen */
.scale { display: flex; flex-wrap: wrap; align-items: center; gap: 10px 14px; margin-top: 22px; }
.scale label { font-weight: 700; }
.stepper { display: inline-flex; align-items: center; border: 2.5px solid var(--ink); background: var(--panel); }
.stepper button { width: 38px; height: 36px; border: 0; background: none; color: var(--ink); cursor: pointer; display: grid; place-items: center;
  transition: background-color 140ms var(--ease-out), transform 120ms var(--ease-out); }
.stepper button svg { width: 16px; height: 16px; stroke: currentColor; stroke-width: 2.4; stroke-linecap: round; fill: none; }
.stepper button:hover { background: var(--tone-2); } .stepper button:active { transform: scale(.92); }
.stepper button:disabled { color: var(--tone); cursor: default; background: none; transform: none; }
.stepper output { min-width: 38px; text-align: center; font-weight: 700; font-size: 17px; }
.est { color: var(--ink-2); font-size: 14px; } .est.on { font-weight: 700; color: var(--ink); }

/* ---- info icon with its tooltip */
.info { position: relative; display: inline-grid; place-items: center; width: 26px; height: 26px; flex: none; cursor: help;
  color: var(--ink-2); border-radius: 50%; }
.info svg { width: 20px; height: 20px; fill: none; stroke: currentColor; stroke-width: 1.9; stroke-linecap: round; }
.info:hover, .info:focus-visible { color: var(--ink); }
.info::after { content: attr(data-tip); position: absolute; top: calc(100% + 8px); right: -6px; z-index: 30; width: max-content; max-width: min(300px, 78vw);
  background: var(--ink); color: var(--paper); font: 500 14px/1.5 "Zen Kaku Gothic New", system-ui, sans-serif; text-align: left;
  padding: 10px 12px; white-space: normal; pointer-events: none; opacity: 0; transform: translateY(-4px);
  transition: opacity 140ms var(--ease-out), transform 140ms var(--ease-out); }
.info.left::after { right: auto; left: -6px; }
.info:hover::after, .info:focus-visible::after { opacity: 1; transform: none; }
.titlerow .info { width: 34px; height: 34px; } .titlerow .info svg { width: 26px; height: 26px; }

/* ---- tiles and cards: panels that open a detail */
.tiles { display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; margin-top: 28px; }
.tile, .card { position: relative; background: var(--panel); border: 2.5px solid var(--ink); cursor: pointer; text-align: left; color: inherit;
  transition: transform 200ms var(--ease-out), box-shadow 200ms var(--ease-out), background-color 200ms var(--ease-out); }
.tile { padding: 18px 20px; display: grid; grid-template-columns: 40px 1fr; gap: 4px 16px; }
.tile.pending { border-style: dashed; }
.open-ic { position: absolute; top: 12px; right: 12px; width: 20px; height: 20px; fill: none; stroke: var(--ink); stroke-width: 2; stroke-linecap: round;
  stroke-linejoin: round; opacity: 0; transform: translate(-3px, 3px); transition: opacity 200ms var(--ease-out), transform 200ms var(--ease-out); }
@media (hover: hover) and (pointer: fine) {
  .tile:hover, .card:hover { transform: translateY(-3px); box-shadow: 0 0 0 1.5px var(--ink); }
  .tile:hover .open-ic { opacity: 1; transform: none; }
  .card:hover .more span { text-decoration: underline; }
  .card:hover .more svg { transform: translateX(3px); }
}
.tile:active, .card:active { transform: scale(.99); }
.ic { width: 36px; height: 36px; fill: none; stroke: var(--ink); stroke-width: 1.9; stroke-linecap: round; stroke-linejoin: round; }
.ic.sm { width: 22px; height: 22px; flex: none; }
.tq { color: var(--ink-2); font-size: 15px; display: block; }
.tv { font-family: "Dela Gothic One", system-ui, sans-serif; font-size: 34px; line-height: 1.1; display: block; margin: 4px 0 2px; }
.tn { color: var(--ink-3); font-size: 14px; display: block; }
.delta { display: block; font-weight: 700; font-size: 14.5px; margin-top: 8px; color: var(--ink-2); }
.delta.good, .delta.bad { color: var(--ink); }

.insight { font-size: 19px; margin: 34px 0 0; max-width: 90ch; }
.detail { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); grid-template-rows: repeat(2, 1fr); grid-auto-flow: column;
  gap: 14px; margin-top: 20px; }
.card { padding: 18px 18px 14px; display: flex; flex-direction: column; min-width: 0; }
.card-h { display: flex; align-items: flex-start; gap: 10px; margin-bottom: 14px; }
.card h2, .block h2 { font-size: 17.5px; line-height: 1.3; margin: 0; font-weight: 700; font-family: inherit; flex: 1; text-wrap: balance; }
.card .card-h .ic.sm { margin-top: 1px; }
.more { margin-top: auto; padding-top: 14px; display: flex; justify-content: space-between; align-items: center; font-size: 14px; color: var(--ink-2); font-weight: 700; }
.more svg { width: 18px; height: 18px; fill: none; stroke: currentColor; stroke-width: 2; stroke-linecap: round; stroke-linejoin: round;
  transition: transform 200ms var(--ease-out); }
.cap { color: var(--ink-2); font-size: 16px; margin: 0 0 14px; max-width: 75ch; }

/* bars: one row per skill, the largest in red, the rest in greys */
.bars { display: grid; gap: 10px; }
.bl-top { display: flex; justify-content: space-between; gap: 10px; font-size: 15px; line-height: 1.3; }
.bl-top span { min-width: 0; } .bl-top small { color: var(--ink-3); font-size: 13px; margin-left: 6px; }
.bl-top b { white-space: nowrap; }
.tr { display: block; height: 10px; background: var(--tone-2); margin-top: 4px; overflow: hidden; }
.tr i { display: block; height: 100%; width: var(--w); background: var(--tone); transform-origin: left;
  transition: width 320ms var(--ease-out), transform 420ms var(--ease-out); }
.bl.top .tr i { background: var(--red); } .bl.top .bl-top b { color: var(--red); }
dialog .tr i { transition: width 320ms var(--ease-out), transform 520ms var(--ease-out); }
@starting-style { dialog[open] .tr i { transform: scaleX(0); } }
.none { font-size: 15.5px; color: var(--ink-2); margin: 0; }
.none b { display: block; font-family: "Dela Gothic One", system-ui, sans-serif; font-weight: 400; font-size: 24px; color: var(--ink); margin-bottom: 4px; }
.ticks { list-style: none; margin: 0; padding: 0; display: grid; gap: 8px; font-size: 15px; }
.ticks li { display: flex; justify-content: space-between; gap: 12px; } .ticks b.no { color: var(--red); }

/* the money donut and its key */
.donut-wrap { display: grid; justify-items: center; gap: 14px; }
.donut { width: 132px; height: 132px; overflow: visible; }
.seg { transition: stroke-width 180ms var(--ease-out), opacity 180ms var(--ease-out); }
.donut.hl .seg { opacity: .3; } .donut.hl .seg.on { opacity: 1; stroke-width: 30; }
dialog .donut { width: 180px; height: 180px; animation: donut-in 520ms var(--ease-out); }
@keyframes donut-in { from { transform: rotate(-60deg) scale(.92); opacity: 0; } }
.key { list-style: none; margin: 0; padding: 0; width: 100%; display: grid; gap: 6px; font-size: 15px; }
.key li { display: flex; align-items: baseline; gap: 8px; padding: 1px 4px; margin: 0 -4px; transition: background-color 160ms var(--ease-out); }
.key .sw { width: 11px; height: 11px; flex: none; border: 1.5px solid var(--ink); align-self: center; }
.key .dots { flex: 1; min-width: 12px; border-bottom: 2px dotted var(--ink-3); transform: translateY(-4px); }
.key b { white-space: nowrap; } .key li.top b, .key li.top .kn { color: var(--red); font-weight: 700; }

/* the share of each kind of token */
.split { display: flex; gap: 3px; height: 26px; }
.split i { display: block; border: 2px solid var(--ink); min-width: 8px; transition: flex-grow 320ms var(--ease-out); }
.split i.hatch { background-image: repeating-linear-gradient(45deg, rgba(20,20,20,.55) 0 1.5px, transparent 1.5px 6px); }
.kinds { list-style: none; margin: 12px 0 0; padding: 0; display: grid; gap: 8px; font-size: 15px; }
.kinds li { display: flex; align-items: center; gap: 6px; padding: 1px 4px; margin: 0 -4px; }
.kinds .sw { width: 11px; height: 11px; flex: none; border: 1.5px solid var(--ink); }
.kinds .info { width: 22px; height: 22px; } .kinds .info svg { width: 17px; height: 17px; }
.kinds b { margin-left: auto; white-space: nowrap; } .kinds li.top b { color: var(--red); }
.kinds small { color: var(--ink-3); font-size: 13px; margin-left: 6px; font-weight: 500; }

/* ---- tables */
.block { margin-top: 44px; }
.block > h2 { font-size: 19px; margin-bottom: 6px; }
.tablewrap { overflow-x: auto; }
table.crew, table.all { width: 100%; border-collapse: collapse; background: var(--panel); border: 2.5px solid var(--ink); margin-top: 14px; }
.crew th, .all th { text-align: right; font-size: 15.5px; color: var(--paper); background: var(--ink); font-weight: 700; padding: 12px 16px; white-space: nowrap; }
.crew td, .all td { text-align: right; padding: 11px 16px; border-bottom: 1px solid var(--tone); }
.crew tr:last-child td, .all tr:last-child td { border-bottom: 0; }
.crew th:first-child, .crew td:first-child, .all th:first-child, .all td:first-child { text-align: left; }
.crew td small { display: block; color: var(--ink-2); font-size: 14px; }
.crew th.model, .crew td.model { text-align: left; }
.crew td.model { color: var(--ink-2); font-size: 15px; white-space: nowrap; }
.crew .top { color: var(--red); font-weight: 700; }
.all td.now { font-weight: 700; } .all .worst span { color: var(--red); font-weight: 700; }
table.vt { width: 100%; border-collapse: collapse; margin-top: 10px; font-size: 15px; }
.vt th { text-align: right; font-weight: 700; color: var(--paper); background: var(--ink); padding: 8px 12px; }
.vt td { text-align: right; padding: 8px 12px; border-bottom: 1px solid var(--tone); }
.vt th:first-child, .vt td:first-child { text-align: left; }
.vt tr.now td { color: var(--red); font-weight: 700; }
/* rows answer the pointer: a tone step behind the row and its first cell underlined in ink */
.crew tbody tr, .all tbody tr, .vt tbody tr, .key li, .kinds li { transition: background-color 180ms var(--ease-out); }
.crew tbody td:first-child, .all tbody td:first-child, .vt tbody td:first-child, .key .kn, .kinds .kn {
  text-decoration: underline 2px; text-decoration-color: transparent; text-underline-offset: 4px; transition: text-decoration-color 180ms var(--ease-out); }
.crew tbody tr:hover, .all tbody tr:hover, .vt tbody tr:hover, .key li:hover, .key li.on, .key li:focus-visible, .kinds li:hover { background-color: var(--tone-2); }
.crew tbody tr:hover td:first-child, .all tbody tr:hover td:first-child, .vt tbody tr:hover td:first-child,
.key li:hover .kn, .key li.on .kn, .key li:focus-visible .kn, .kinds li:hover .kn { text-decoration-color: currentColor; }
.key li:focus-visible { outline: 2px solid var(--ink); outline-offset: 1px; }

/* ---- the comparison screen */
.summary { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; margin-top: 26px; }
.summary div { border: 2.5px solid var(--ink); background: var(--panel); padding: 16px 20px; }
.summary b { display: block; font-size: 17px; }
.charts { display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; margin-top: 14px; }
.charts .card { cursor: default; } .charts .card:hover { transform: none; box-shadow: none; }
.chart { position: relative; height: 190px; }
.verdict { font-weight: 700; font-size: 14.5px; margin: 10px 0 0; }
.note { color: var(--ink-3); font-size: 14px; margin-top: 12px; }

/* ---- the crew screen */
.crewgrid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px; margin-top: 28px; }
.mate { background: var(--panel); border: 2.5px solid var(--ink); padding: 22px 22px 20px; display: flex; flex-direction: column; gap: 14px; scroll-margin-top: 20px; }
.mate.soon { border-style: dashed; }
.mate.captain { grid-column: 1 / -1; display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1.25fr); gap: 18px 36px; align-items: start; }
.mate-h { display: flex; align-items: center; gap: 14px; }
.badge { width: 58px; height: 58px; flex: none; display: grid; place-items: center; background: var(--ink); }
.badge svg { width: 36px; height: 36px; fill: var(--paper); }
.mate.soon .badge { background: var(--panel); border: 2.5px dashed var(--ink); } .mate.soon .badge svg { fill: var(--ink); }
.mate h2 { font-size: 26px; line-height: 1.05; margin: 0; }
.mate .role { display: block; color: var(--ink-2); font-weight: 700; font-size: 15px; margin-top: 4px; }
.tag { display: inline-block; font-family: "Zen Kaku Gothic New", system-ui, sans-serif; letter-spacing: 0; margin-left: 8px; padding: 1px 8px; border: 2px solid var(--red); color: var(--red); font-size: 12.5px; font-weight: 700; vertical-align: 2px; }
.mate p { margin: 0; }
.facts { margin: 0; display: grid; gap: 10px; font-size: 15px; }
.facts dt { font-weight: 700; font-size: 13.5px; color: var(--ink-2); }
.facts dd { margin: 2px 0 0; }
.facts dd.op { font-style: normal; border-top: 2px dotted var(--ink-3); padding-top: 10px; margin-top: 4px; }
.mates { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 6px; }
.chip { display: inline-flex; align-items: center; gap: 6px; padding: 3px 9px 3px 4px; border: 2px solid var(--ink); background: var(--panel); color: var(--ink);
  font: 700 13.5px/1.4 "Zen Kaku Gothic New", system-ui, sans-serif; cursor: pointer; transition: background-color 160ms var(--ease-out), transform 120ms var(--ease-out); }
.chip svg { width: 16px; height: 16px; fill: var(--ink); }
.chip:hover { background: var(--tone-2); } .chip:active { transform: scale(.96); }
.measured { font-size: 14px; color: var(--ink-2); margin-top: auto !important; padding-top: 4px; }
.measured b { color: var(--ink); }
.route { list-style: none; margin: 0; padding: 0; display: grid; gap: 10px; counter-reset: step; }
.route li { display: grid; grid-template-columns: 34px 1fr; gap: 12px; align-items: start; font-size: 15px; }
.route li::before { counter-increment: step; content: counter(step); width: 34px; height: 34px; display: grid; place-items: center;
  border: 2.5px solid var(--ink); font: 400 15px "Dela Gothic One", system-ui, sans-serif; }
.route li > div { padding-top: 4px; } .route .mates { margin: 4px 0 0; }
.credits { color: var(--ink-3); font-size: 13.5px; margin-top: 18px; }

/* ---- the detail modal */
dialog.modal { width: min(680px, calc(100vw - 32px)); max-height: calc(100dvh - 48px); padding: 0; border: 2.5px solid var(--ink); background: var(--panel);
  color: var(--ink); overflow: auto; overscroll-behavior: contain; }
dialog.modal[open] { animation: pop 240ms var(--ease-out); }
dialog.modal.closing { animation: drop 160ms var(--ease-out) forwards; }
dialog.modal::backdrop { background: rgba(20, 20, 20, .32); backdrop-filter: blur(10px); -webkit-backdrop-filter: blur(10px); animation: fade 240ms var(--ease-out); }
dialog.modal.closing::backdrop { animation: fade 160ms var(--ease-out) reverse forwards; }
@keyframes pop { from { opacity: 0; transform: translateY(10px) scale(.97); } }
@keyframes drop { to { opacity: 0; transform: translateY(6px) scale(.98); } }
@keyframes fade { from { opacity: 0; } }
.m-head { position: sticky; top: 0; z-index: 2; display: flex; align-items: center; gap: 12px; padding: 18px 20px 14px 22px; background: var(--panel); border-bottom: 2px solid var(--ink); }
.m-head h2 { margin: 0; font-size: 20px; line-height: 1.25; flex: 1; }
.x { width: 40px; height: 40px; flex: none; display: grid; place-items: center; border: 2.5px solid var(--ink); background: var(--panel); color: var(--ink); cursor: pointer;
  transition: background-color 140ms var(--ease-out), transform 120ms var(--ease-out); }
.x svg { width: 18px; height: 18px; stroke: currentColor; stroke-width: 2.4; stroke-linecap: round; fill: none; }
.x:hover { background: var(--ink); color: var(--paper); } .x:active { transform: scale(.94); }
.m-body { padding: 20px 22px 24px; }
.m-body > * + * { margin-top: 18px; }
.m-big { font-family: "Dela Gothic One", system-ui, sans-serif; font-size: 40px; line-height: 1.1; margin: 0; }
.m-body h3 { font-size: 16px; margin: 26px 0 0; }
.m-body .cap { margin: 0; }

footer.wrap { margin-top: 72px; padding-bottom: 80px; display: flex; align-items: center; justify-content: center; gap: 12px; }
footer .mark { width: 32px; height: 32px; } footer .wm { font-size: 17px; } footer .ver { color: var(--ink-2); font-size: 16px; margin-left: 4px; }

@media (max-width: 1100px) {
  .detail { grid-template-columns: repeat(2, minmax(0, 1fr)); grid-template-rows: none; grid-auto-flow: row; grid-auto-rows: 1fr; }
  .crewgrid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (max-width: 980px) { .tiles, .charts { grid-template-columns: repeat(2, 1fr); } .mate.captain { grid-template-columns: 1fr; } }
@media (max-width: 640px) {
  .wrap { padding: 0 16px; }
  .tabs { margin-left: 0; width: 100%; }
  .tiles, .charts, .summary, .detail, .crewgrid { grid-template-columns: 1fr; }
  .detail { grid-auto-rows: auto; }
  .tv { font-size: 30px; }
  .lead { font-size: 17px; }
  .m-body { padding: 18px 16px 22px; } .m-head { padding: 14px 14px 12px 16px; }
}
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after { transition-property: opacity, color, background-color, border-color !important; }
  .view:not([hidden]), dialog .donut { animation: none; }
  dialog.modal[open], dialog.modal.closing { animation: fade 160ms linear; }
  .tile:hover, .card:hover, .tile:active, .card:active { transform: none; }
}
</style>
</head>
<body>
<header class="wrap bar">__LOGO__<span class="wm disp">profe-nakama</span>
  <nav class="tabs" aria-label="Vistas">
    <a href="#version" data-view="home" id="tab-home">Versión actual</a><a href="#comparar" data-view="compare">Benchmarks</a><a href="#skills" data-view="crewview">Skills</a>
  </nav>
</header>

<main class="wrap">
  <section class="view" id="home" aria-labelledby="h-home">
    <div class="head"><div class="titlerow"><h1 class="disp" id="h-home">Benchmarks</h1><span id="home-info"></span></div>
      <p class="lead" id="lead"></p><div class="scale" data-scale hidden></div></div>
    <div class="tiles" id="tiles"></div>
    <p class="insight" id="insight"></p>
    <div class="detail" id="detail"></div>
    <div class="block" id="crew-block"><h2>La tripulación en esta versión</h2><p class="cap">Cada componente lo hace un integrante de la tripulación, una skill del plugin. El costo de cada uno es una estimación según los tokens que usó.</p>
      <div class="tablewrap"><table class="crew" id="crew"></table></div></div>
  </section>

  <section class="view" id="compare" aria-labelledby="h-compare" hidden>
    <div class="head"><h1 class="disp" id="h-compare">Benchmarks</h1><p class="lead" id="c-lead"></p><div class="scale" data-scale hidden></div></div>
    <div id="c-body"></div>
  </section>

  <section class="view" id="crewview" aria-labelledby="h-crew" hidden>
    <div class="head"><h1 class="disp" id="h-crew">La tripulación</h1>
      <p class="lead">Cada skill del plugin es un integrante de la tripulación y es dueña de un documento. Luffy dirige: llama a cada una cuando le toca y recibe el control cuando termina.</p></div>
    <div class="crewgrid" id="mates"></div>
    <p class="credits" id="credits"></p>
  </section>
</main>
<footer class="wrap">__LOGO__<span class="wm disp">profe-nakama</span><span class="ver" id="foot-ver"></span></footer>

<dialog class="modal" id="modal" aria-labelledby="m-title">
  <div class="m-head"><span id="m-icon"></span><h2 id="m-title"></h2>
    <button type="button" class="x" id="m-close" aria-label="Cerrar"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18"/></svg></button></div>
  <div class="m-body" id="m-body"></div>
</dialog>

<script>
const D = __DATA__;
const css = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
const SK = __SKILLS__;
const reduce = matchMedia("(prefers-reduced-motion: reduce)");
const ICONS = {
  costo: '<circle cx="12" cy="12" r="9.2"/><path d="M9.6 7.4h3.2a2.2 2.2 0 0 1 0 4.4H9.6zM9.6 11.8h3.7a2.3 2.3 0 0 1 0 4.6H9.6zM9.6 7.4v9M11 5.6v1.8M13 5.6v1.8M11 16.4v1.9M13 16.4v1.9"/>',
  tiempo: '<path d="M6.5 3h11M6.5 21h11M7.6 3c0 5.2 8.8 5.6 8.8 9s-8.8 3.8-8.8 9M16.4 3c0 5.2-8.8 5.6-8.8 9s8.8 3.8 8.8 9M9.6 18.6h4.8"/>',
  consumo: '<rect x="3.2" y="9" width="11" height="11.6" rx="1.6"/><path d="M7 5.6h10.4a1.6 1.6 0 0 1 1.6 1.6v10.6M10.6 2.6h8.6a1.6 1.6 0 0 1 1.6 1.6v8.8M6 13h5.4M6 16.4h3.6"/>',
  dobles: '<path d="M19.6 10.4A7.8 7.8 0 0 0 5.5 7.2M4.2 3.6v4.2h4.2M4.4 13.6a7.8 7.8 0 0 0 14.1 3.2M19.8 20.4v-4.2h-4.2"/>',
  tropiezos: '<path d="M12 3.4 21.6 20H2.4z"/><path d="M12.6 8.6 10.8 12.2l2.6 1.2-1.8 3.6"/>',
  primera: '<path d="m12 2.8 2.7 5.6 6.1.8-4.5 4.2 1.1 6.1L12 16.6l-5.4 2.9 1.1-6.1-4.5-4.2 6.1-.8z"/><path d="m9.4 11.6 1.8 1.8 3.6-3.6"/>',
};
const icon = (k, cls = "ic") => `<svg class="${cls}" viewBox="0 0 24 24" aria-hidden="true">${ICONS[k]}</svg>`;
const OPEN = '<svg class="open-ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M14 4h6v6M20 4l-8 8M10 5H5v14h14v-5"/></svg>';
const ARROW = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12h14M13 6l6 6-6 6"/></svg>';
const esc = s => String(s).replace(/&/g, "&amp;").replace(/"/g, "&quot;").replace(/</g, "&lt;");
const info = (tip, cls = "") => `<span class="info ${cls}" tabindex="0" role="note" aria-label="${esc(tip)}" data-tip="${esc(tip)}">` +
  '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 11v5.5M12 7.6v.2"/></svg></span>';
const num = (x, d = 1) => x.toLocaleString("es-CR", {maximumFractionDigits: d});
function fmt(x, unit) {
  if (x == null) return "—";
  if (unit === "USD") return "US$ " + x.toLocaleString("es-CR", {minimumFractionDigits: 2, maximumFractionDigits: 2});
  if (unit === "%") return Math.round(x) + "%";
  if (unit === "veces") { const n = Math.round(x); return n === 0 ? "Ninguno" : n === 1 ? "1 vez" : num(n, 0) + " veces"; }
  if (unit === "min") { const all = Math.round(x * 60), m = Math.floor(all / 60), s = all % 60;
    return !m ? `${s} s` : s && m < 10 ? `${m} min ${s} s` : `${Math.round(x)} min`; }
  if (x < 0.001) return num(Math.round(x * 1e6), 0);
  if (x < 1) return num(Math.round(x * 1000), 0) + " K";
  return num(x, x < 10 ? 2 : 1) + " M";
}
const PER_RA = ["costo", "tiempo", "consumo", "dobles", "tropiezos"];
const NOTE = {costo: "Dinero del plan de Claude", tiempo: "Trabajo de Claude, sin las esperas", consumo: "Tokens leídos y escritos",
  dobles: "Documentos rehechos", tropiezos: "Documentos con errores y fallas", primera: "Aprobado sin pedir cambios"};
const KIND_NOTE = "El costo de cada tipo es una estimación: procesar el contexto cuesta la décima parte de la entrada nueva, y escribir cuesta cinco veces más.";
const EFFORT = {low: "bajo", medium: "medio", high: "alto", xhigh: "muy alto", max: "máximo"};
const per = (v, k) => v[k] == null ? null : PER_RA.includes(k) ? v[k] / v.ras : v[k];
function change(now, old, more) {
  if (now == null || old == null) return null;
  if (Math.abs(now - old) < 1e-9) return {cls: "", text: "igual"};
  const good = (now > old) === more;
  const amount = old === 0 ? (more ? "+" : "") + num(Math.abs(now - old), 1) : Math.round(Math.abs(now - old) / old * 100) + "%";
  return {cls: good ? "good" : "bad", good, up: now > old, amount,
    text: `${now > old ? "▲ Subió" : "▼ Bajó"} ${amount}: ${good ? "mejor" : "peor"}`};
}
const same = (a, b) => a.scenarios.join("|") === b.scenarios.join("|");
const V = D ? D.versions : [], M = D ? D.measures : [], KINDS = D ? D.kinds : [];
const cur = V[V.length - 1];
const prevAny = V.length > 1 ? V[V.length - 2] : null;
const prev = cur ? [...V.slice(0, -1)].reverse().find(v => same(v, cur)) || null : null;
const name = n => D.crew[n] || n, who = n => D.roles[n] || n;      // the skill first, its component below
const SKI = Object.fromEntries(SK.list.map(s => [s.key, s]));
const skIcon = (k, cls = "") => SKI[k] ? `<svg class="${cls}" viewBox="${SKI[k].icon.box}" aria-hidden="true"><path d="${SKI[k].icon.d}"/></svg>` : "";

// ---- every figure that depends on the number of RA is a live number: it counts to its new value
let ras = cur ? cur.ras : 1, F = 1;
const nv = (base, unit, scaled = true, lower = false) => {
  const x = scaled ? base * F : base, t = fmt(x, unit);
  return `<span class="n" data-b="${base}" data-u="${unit}" data-s="${scaled ? 1 : 0}"${lower ? " data-l" : ""}>${lower ? t.toLowerCase() : t}</span>`;
};
function paint(f) {
  document.querySelectorAll(".n").forEach(e => {
    const b = +e.dataset.b, t = fmt(e.dataset.s === "1" ? b * f : b, e.dataset.u);
    e.textContent = e.hasAttribute("data-l") ? t.toLowerCase() : t;
  });
}
let tween = 0;
function setRas(n) {
  const from = F;
  ras = Math.max(1, Math.min(20, n)); F = ras / cur.ras;
  syncScales();
  cancelAnimationFrame(tween);
  if (reduce.matches) paint(F);
  else { const t0 = performance.now(), dur = 320, to = F;
    const step = now => { const p = Math.min(1, (now - t0) / dur), e = 1 - Math.pow(1 - p, 3);
      paint(from + (to - from) * e); if (p < 1) tween = requestAnimationFrame(step); };
    tween = requestAnimationFrame(step); }
  updateCharts();
}
function syncScales() {
  document.querySelectorAll("[data-scale]").forEach(box => {
    box.querySelector("output").textContent = ras;
    box.querySelector("[data-less]").disabled = ras <= 1;
    box.querySelector("[data-more]").disabled = ras >= 20;
    const est = box.querySelector(".est");
    est.classList.toggle("on", ras !== cur.ras);
    est.textContent = ras === cur.ras ? `Medido de verdad sobre ${cur.ras} RA.` : `Estimado para ${ras} RA a partir de lo medido sobre ${cur.ras}. Es una aproximación.`;
  });
  document.querySelectorAll(".rasn").forEach(e => e.textContent = ras === 1 ? "1 RA" : `${ras} RA`);
}
function scales() {
  document.querySelectorAll("[data-scale]").forEach((box, i) => {
    box.hidden = false;
    box.innerHTML = `<label for="ras-${i}">¿Cuántos RA tiene el tema?</label>` +
      `<span class="stepper"><button type="button" data-less aria-label="Un RA menos"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12h14"/></svg></button>` +
      `<output id="ras-${i}" aria-live="polite"></output><button type="button" data-more aria-label="Un RA más"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12h14M12 5v14"/></svg></button></span>` +
      `<span class="est"></span>`;
    box.querySelector("[data-less]").onclick = () => setRas(ras - 1);
    box.querySelector("[data-more]").onclick = () => setRas(ras + 1);
  });
  syncScales();
}

// ---- views
const VIEWS = {"#version": "home", "#comparar": "compare", "#skills": "crewview"};
function show() {
  const v = VIEWS[location.hash] || "home";
  for (const id of Object.values(VIEWS)) document.getElementById(id).hidden = id !== v;
  document.querySelectorAll(".tabs a").forEach(a => a.dataset.view === v ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current"));
  if (v === "compare") compare();
}
window.addEventListener("hashchange", show);

// ---- the detail modal: the same figures, all of them, and every version below
const modal = document.getElementById("modal");
let opener = null;
function openModal(title, iconHTML, body) {
  opener = document.activeElement;
  document.getElementById("m-title").textContent = title;
  document.getElementById("m-icon").innerHTML = iconHTML;
  document.getElementById("m-body").innerHTML = body;
  modal.classList.remove("closing");
  modal.showModal();
  modal.scrollTop = 0;
  document.getElementById("m-close").focus();
  modal.querySelectorAll(".key li").forEach(li => li.tabIndex = 0);     // focusable rows only where no panel wraps them
  hoverKeys(modal);
}
function closeModal() {
  if (!modal.open || modal.classList.contains("closing")) return;
  const done = () => { modal.classList.remove("closing"); modal.close(); if (opener) opener.focus(); };
  if (reduce.matches) return done();
  modal.classList.add("closing");
  setTimeout(done, 160);
}
document.getElementById("m-close").onclick = closeModal;
modal.addEventListener("cancel", e => { e.preventDefault(); closeModal(); });
modal.addEventListener("click", e => { if (e.target === modal) closeModal(); });       // a click on the blurred backdrop
modal.addEventListener("keydown", e => {                                               // keep the focus inside
  if (e.key !== "Tab") return;
  const f = [...modal.querySelectorAll('button, [tabindex="0"], a[href]')].filter(x => x.offsetParent !== null);
  if (!f.length) return;
  const first = f[0], last = f[f.length - 1];
  if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
  else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
});
function clickable(el, open) {
  el.addEventListener("click", e => { if (!e.target.closest(".info")) open(); });
  el.addEventListener("keydown", e => { if (e.target === el && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); open(); } });
}
// The versions that measured the same work, current first, each brought to the chosen number of RA.
function versionTable(cols) {
  const others = V.filter(v => v !== cur && same(v, cur)).reverse();
  const rows = [cur, ...others].map(v => `<tr class="${v === cur ? "now" : ""}"><td>${v.version}${v === cur ? " (actual)" : ""}</td>` +
    cols.map(c => { const x = c.get(v); return `<td>${x == null ? "—" : c.unit === "%" ? fmt(x, "%") : nv(c.scaled === false ? x : x * cur.ras / v.ras, c.unit, c.scaled !== false, c.lower)}</td>`; }).join("") + "</tr>").join("");
  return `<h3>En cada versión, para <span class="rasn">${ras} RA</span></h3><div class="tablewrap"><table class="vt"><thead><tr><th>Versión</th>` +
    cols.map(c => `<th>${c.label}</th>`).join("") + `</tr></thead><tbody>${rows}</tbody></table></div>` +
    (others.length ? "" : `<p class="note">Es la primera versión medida sobre este trabajo: las siguientes se suman a esta tabla.</p>`);
}
const sumSkills = (v, k) => Object.values(v.skills).reduce((t, s) => t + (s[k] || 0), 0);

// ---- home: the current version, alone
const rank = (k, v = cur) => Object.entries(v.skills).sort((a, b) => (b[1][k] || 0) - (a[1][k] || 0));
function bars(k, unit, limit = 0) {
  let rows = rank(k).filter(([, s]) => s[k] > 0); const max = rows.length ? rows[0][1][k] : 1;
  if (limit) rows = rows.slice(0, limit);
  return `<div class="bars">${rows.map(([n, s], i) => `<div class="bl${i === 0 ? " top" : ""}"><div class="bl-top"><span>${name(n)}${limit ? "" : `<small>${who(n)}</small>`}</span>` +
    `<b>${nv(s[k], unit)}</b></div><span class="tr"><i style="--w:${Math.max(s[k] / max * 100, 2)}%"></i></span></div>`).join("")}</div>`;
}
function hidden(k, limit = 5) { const n = rank(k).filter(([, s]) => s[k] > 0).length - limit; return n > 0 ? `y ${n} más` : ""; }
function donut(limit = 0) {
  const rows = rank("costo").filter(([, s]) => s.costo > 0), sum = rows.reduce((t, [, s]) => t + s.costo, 0) || 1;
  let off = 0; const R = 60, C = 2 * Math.PI * R;
  const arcs = rows.map(([n, s], i) => { const fr = s.costo / sum, d = `<circle class="seg" data-i="${i}" cx="75" cy="75" r="${R}" fill="none" stroke="var(--rank-${Math.min(i, 5)})" stroke-width="24" ` +
    `stroke-dasharray="${Math.max(fr * C - 2, 0.5)} ${C}" stroke-dashoffset="${-off * C}" transform="rotate(-90 75 75)"><title>${name(n)}: ${Math.round(fr * 100)}%</title></circle>`; off += fr; return d; }).join("");
  const keyRows = limit ? rows.slice(0, limit) : rows;
  return `<div class="donut-wrap"><svg class="donut" viewBox="0 0 150 150" role="img" aria-label="Parte del costo de cada skill">${arcs}` +
    `<text x="75" y="84" text-anchor="middle" font-size="28" font-family="Dela Gothic One" fill="var(--red)">${rows.length ? Math.round(rows[0][1].costo / sum * 100) : 0}%</text></svg>` +
    `<ul class="key">${keyRows.map(([n, s], i) => `<li data-i="${i}" class="${i === 0 ? "top" : ""}"><i class="sw" style="background:var(--rank-${Math.min(i, 5)})"></i>` +
    `<span class="kn">${name(n)}</span><span class="dots"></span><b>${nv(s.costo, "USD")}</b></li>`).join("")}</ul></div>`;
}
function hoverKeys(root) {     // a donut slice and its row light up together
  root.querySelectorAll(".donut-wrap").forEach(w => {
    const svg = w.querySelector(".donut");
    const on = i => { svg.classList.toggle("hl", i != null); w.querySelectorAll("[data-i]").forEach(e => e.classList.toggle("on", e.dataset.i === i)); };
    w.querySelectorAll("[data-i]").forEach(e => { for (const [a, b] of [["mouseenter", "focus"], ["mouseleave", "blur"]]) {
      e.addEventListener(a, () => on(a === "mouseenter" ? e.dataset.i : null)); e.addEventListener(b, () => on(b === "focus" ? e.dataset.i : null)); } });
  });
}
function kindsList(field, unit, v = cur) {
  const total = KINDS.reduce((t, k) => t + v.tipos[k.key][field], 0) || 1;
  const order = [...KINDS].sort((a, b) => v.tipos[b.key][field] - v.tipos[a.key][field]);
  const shade = Object.fromEntries(order.map((k, i) => [k.key, i]));
  const scaleOf = x => unit === "M" ? x / 1e6 : x;
  return `<div class="split" role="img" aria-label="Parte de cada tipo de token">${KINDS.map(k => `<i class="${k.key === "contexto" ? "hatch" : ""}" style="flex-grow:${v.tipos[k.key][field] / total};background-color:var(--rank-${Math.min(shade[k.key] * 2, 5)})"></i>`).join("")}</div>` +
    `<ul class="kinds">${KINDS.map(k => `<li class="${shade[k.key] === 0 ? "top" : ""}"><i class="sw" style="background-color:var(--rank-${Math.min(shade[k.key] * 2, 5)})"></i><span class="kn">${k.name}</span>${info(k.explain, "left")}` +
    `<b>${nv(scaleOf(v.tipos[k.key][field]), unit)}<small>${Math.round(v.tipos[k.key][field] / total * 100)}%</small></b></li>`).join("")}</ul>`;
}
function none(title, text) { return `<p class="none"><b>${title}</b>${text}</p>`; }
function why(k) {
  const parts = k === "dobles" ? [["rechazos", "rechazados por un validador"], ["tuyos", "rechazados por el usuario"]]
    : [["rechazos", "con errores según un validador"], ["fallas", "scripts que fallaron"], ["sobrantes", "repetidos sin necesidad"]];
  const said = parts.filter(([key]) => sumSkills(cur, key)).map(([key, text]) => `${nv(sumSkills(cur, key), "veces", true, true)} ${text}`);
  return said.length ? `<p class="cap">${said.join(", ")}.</p>` : "";
}
const modelText = s => {
  const ms = Object.entries(s.models || {}).sort((a, b) => b[1] - a[1]).map(([m]) => { const x = /claude-([a-z]+)-(\d+)-(\d+)/.exec(m);
    return x ? x[1][0].toUpperCase() + x[1].slice(1) + " " + x[2] + "." + x[3] : m; });
  const es = Object.entries(s.efforts || {}).sort((a, b) => b[1] - a[1]).map(([e]) => EFFORT[e] || e);
  if (!ms.length) return null;
  return [...new Set(ms)].join(" + ") + (es.length ? ` · ${es.join(" y ")}` : "");
};

function home() {
  if (!cur) {
    document.getElementById("h-home").textContent = "Todavía no hay mediciones";
    document.getElementById("lead").textContent = "Aparecen aquí después de medir la primera versión del plugin con gentle-ai.";
    document.querySelectorAll("#detail, #crew-block, #tiles, #insight").forEach(e => e.hidden = true);
    return;
  }
  document.getElementById("h-home").textContent = `Versión ${cur.version}`;
  document.getElementById("lead").textContent = cur.highlight || "";
  document.getElementById("lead").hidden = !cur.highlight;
  document.getElementById("home-info").innerHTML = info(`Se midió ${cur.work}, con gentle-ai. ` +
    (prev ? `Cada «mejor» o «peor» es contra la ${prev.version}, la versión anterior.` :
     prevAny ? `La versión anterior, la ${prevAny.version}, midió otro trabajo, así que no se compara.` : "Es la primera versión medida: todavía no hay contra qué comparar."), "left");
  const tiles = document.getElementById("tiles");
  tiles.innerHTML = M.map(m => {
    const raw = cur[m.key];
    const c = prev ? change(per(cur, m.key), per(prev, m.key), m.more) : null;
    const delta = raw == null ? "Falta revisión" : c ? (c.cls ? `${c.text} que la ${prev.version}` : `Igual que la ${prev.version}`) :
      prevAny ? "Sin versión anterior comparable" : "Primera versión medida";
    return `<div class="tile${raw == null ? " pending" : ""}" role="button" tabindex="0" aria-haspopup="dialog" data-k="${m.key}">${icon(m.key)}<div><span class="tq">${m.q}</span>` +
      `<span class="tv">${raw == null ? "Sin revisar" : nv(raw, m.unit, PER_RA.includes(m.key))}</span><span class="tn">${m.key === "consumo" ? `${nv(cur.tipos.contexto.tokens / 1e6, "M")} de contexto` : NOTE[m.key]}</span>` +
      `<span class="delta ${c ? c.cls : ""}">${delta}</span></div>${OPEN}</div>`;
  }).join("");
  tiles.querySelectorAll(".tile").forEach(t => clickable(t, () => {
    const m = M.find(x => x.key === t.dataset.k), raw = cur[m.key];
    openModal(m.name, icon(m.key, "ic sm"), `<p class="tq">${m.q}</p><p class="m-big">${raw == null ? "Sin revisar" : nv(raw, m.unit, PER_RA.includes(m.key))}</p>` +
      `<p class="cap">${m.explain} ${m.more ? "Más alto es mejor." : "Más bajo es mejor."}</p>` + t.querySelector(".delta").outerHTML +
      versionTable([{label: m.name, unit: m.unit, get: v => v[m.key], scaled: PER_RA.includes(m.key)}]));
  }));
  const total = cur.releido + cur.nuevo, reread = Math.round(cur.releido / total * 100);
  document.getElementById("insight").innerHTML = `<mark>El ${reread}% de lo que procesó Claude fue contexto</mark>: ` +
    "la conversación que vuelve a procesar en cada respuesta. Por eso conviene que Luffy le pase cada RA a un ayudante que empiece de cero.";
  const reviewed = Object.entries(cur.skills).filter(([, s]) => s.primera != null);
  const ticks = () => reviewed.length ? `<ul class="ticks">${reviewed.map(([n, s]) => `<li><span>${name(n)}</span><b class="${s.primera ? "" : "no"}">${s.primera ? "A la primera" : "Pidió cambios"}</b></li>`).join("")}</ul>`
    : none("Falta revisión", "El usuario todavía no revisó los documentos de esta versión.");
  const skillCol = (label, k, unit) => [{label, unit, get: v => sumSkills(v, k)}];
  const kindCols = (field, unit) => KINDS.map(k => ({label: k.name, unit, get: v => unit === "M" ? v.tipos[k.key][field] / 1e6 : v.tipos[k.key][field]}));
  const CARDS = [
    {ic: "costo", q: "¿En qué skill se fue el dinero?", tip: "Costo estimado de cada skill: el costo de la prueba repartido según los tokens que usó cada una y el precio de cada tipo de token.",
     body: () => donut(5), full: () => donut(), more: () => hidden("costo"), cols: skillCol("Costo", "costo", "USD")},
    {ic: "costo", q: "¿Qué tipo de token costó más?", tip: "Cuánto costó cada tipo de token. " + KIND_NOTE,
     body: () => kindsList("costo", "USD"), full: () => kindsList("costo", "USD"), cols: kindCols("costo", "USD")},
    {ic: "tiempo", q: "¿En qué skill se fue el tiempo?", tip: "Minutos de trabajo de cada skill, sin contar lo que tarda el docente en responder.",
     body: () => bars("tiempo", "min", 5), full: () => bars("tiempo", "min"), more: () => hidden("tiempo"), cols: skillCol("Tiempo", "tiempo", "min")},
    {ic: "tropiezos", q: "¿Dónde se tropezó?", tip: "Documentos con errores que encontró un validador, scripts que fallaron y trabajo que se hizo otra vez sin necesidad.",
     body: () => cur.tropiezos ? bars("tropiezos", "veces", 5) : none("Ningún error", "Ningún validador encontró problemas y ningún script falló."),
     full: () => cur.tropiezos ? bars("tropiezos", "veces") + why("tropiezos") : none("Ningún error", "Ningún validador encontró problemas y ningún script falló."),
     more: () => hidden("tropiezos"), cols: skillCol("Errores", "tropiezos", "veces")},
    {ic: "consumo", q: "¿Qué skill procesó más tokens?", tip: "Todo el texto que procesó cada skill, en tokens: contexto, entrada y salida.",
     body: () => bars("consumo", "M", 5), full: () => bars("consumo", "M"), more: () => hidden("consumo"), cols: skillCol("Tokens", "consumo", "M")},
    {ic: "consumo", q: "¿Cómo se repartieron los tokens?", tip: "Los tokens de cada tipo: contexto, entrada y salida. El contexto suele ser casi todo, porque se vuelve a procesar en cada respuesta.",
     body: () => kindsList("tokens", "M"), full: () => kindsList("tokens", "M"), cols: kindCols("tokens", "M")},
    {ic: "dobles", q: "¿Dónde repitió trabajo?", tip: "Documentos que se rehicieron porque un validador los rechazó antes de entregarlos, o porque los rechazó el usuario.",
     body: () => cur.dobles ? bars("dobles", "veces", 5) : none("Nada se rehízo", "Ningún documento tuvo que hacerse de nuevo."),
     full: () => cur.dobles ? bars("dobles", "veces") + why("dobles") : none("Nada se rehízo", "Ningún documento tuvo que hacerse de nuevo."),
     more: () => hidden("dobles"), cols: skillCol("Trabajo repetido", "dobles", "veces")},
    {ic: "primera", q: "¿Dónde salió a la primera?", tip: "Según la revisión que el usuario hace de cada documento.",
     body: ticks, full: ticks, cols: [{label: "A la primera", unit: "%", get: v => v.primera, scaled: false}]},
  ];
  const detail = document.getElementById("detail");
  detail.innerHTML = CARDS.map((c, i) => { const more = c.more ? c.more() : "";
    return `<div class="card" role="button" tabindex="0" aria-haspopup="dialog" data-i="${i}"><div class="card-h">${icon(c.ic, "ic sm")}<h2>${c.q}</h2>${info(c.tip)}</div>${c.body()}` +
      `<div class="more"><span>${more ? `Ver todo: ${more}` : "Ver detalle"}</span>${ARROW}</div></div>`; }).join("");
  detail.querySelectorAll(".card").forEach(el => clickable(el, () => { const c = CARDS[+el.dataset.i];
    openModal(c.q, icon(c.ic, "ic sm"), `<p class="cap">${c.tip}</p>${c.full()}${versionTable(c.cols)}`); }));
  hoverKeys(detail);
  document.getElementById("crew").innerHTML = "<thead><tr><th>Integrante</th><th class='model'>Modelo y esfuerzo</th><th>Costo estimado</th><th>Tokens</th><th>Tiempo</th><th>Repitió</th><th>Errores</th></tr></thead><tbody>" +
    rank("costo").map(([n, s]) => { const hi = k => s[k] > 0 && s[k] === Math.max(...Object.values(cur.skills).map(x => x[k] || 0)) ? "top" : "";
      return `<tr><td><b>${name(n)}</b><small>${who(n)}</small></td><td class="model">${modelText(s) || "—"}</td><td class="${hi("costo")}">${nv(s.costo, "USD")}</td><td class="${hi("consumo")}">${nv(s.consumo, "M")}</td>` +
      `<td class="${hi("tiempo")}">${nv(s.tiempo, "min")}</td><td class="${hi("dobles")}">${s.dobles ? nv(s.dobles, "veces") : "—"}</td>` +
      `<td class="${hi("tropiezos")}">${s.tropiezos ? nv(s.tropiezos, "veces") : "—"}</td></tr>`; }).join("") + "</tbody>";
  document.getElementById("tab-home").textContent = `Versión actual ${cur.version}`;
  document.getElementById("foot-ver").textContent = `versión ${cur.version}`;
}

// ---- compare: the last five comparable versions, all together, at the chosen number of RA
let charts = [], built = false, vs = [];
const at = (v, k) => per(v, k) == null ? null : PER_RA.includes(k) ? per(v, k) * ras : per(v, k);
function updateCharts() {
  for (const {chart, m} of charts) { chart.data.datasets[0].data = vs.map(v => at(v, m.key)); chart.update(); }
}
function compare() {
  if (built) return;
  built = true;
  const body = document.getElementById("c-body"), lead = document.getElementById("c-lead");
  vs = cur ? V.filter(v => same(v, cur)).slice(-5) : [];
  const left = cur ? V.filter(v => !same(v, cur)).map(v => v.version) : [];
  if (!vs.length) { body.innerHTML = ""; lead.textContent = "Todavía no hay versiones medidas."; return; }
  const single = vs.length < 2;
  const a = single ? null : vs[vs.length - 2], b = vs[vs.length - 1], first = vs[0];
  lead.innerHTML = single ? `Por ahora hay una sola versión medida: la <b>${b.version}</b> es el punto de partida. ` +
    "Cada versión nueva se suma a estos gráficos, hasta las últimas 5, sobre el mismo trabajo."
    : `Las ${vs.length} últimas versiones, sobre el mismo trabajo. Cada línea sigue una medida; debajo de cada gráfico, una frase dice si mejoró o empeoró.`;
  const better = [], worse = [];
  for (const m of M) { const c = a ? change(per(b, m.key), per(a, m.key), m.more) : null; if (c && c.cls) (c.good ? better : worse).push(m.name.toLowerCase()); }
  const list = xs => xs.length ? xs.join(", ") : "nada";
  const base = (v, k) => PER_RA.includes(k) ? v[k] * cur.ras / v.ras : v[k];
  body.innerHTML = (single ? "" : `<div class="summary"><div><b>Mejoró en la ${b.version}</b><span>${list(better)}</span></div>` +
    `<div><b>Empeoró en la ${b.version}</b><span>${list(worse)}</span></div></div>`) +
    `<div class="charts">${M.map(m => `<div class="card"><div class="card-h">${icon(m.key, "ic sm")}<h2>${m.name}${PER_RA.includes(m.key) ? ` para <span class="rasn">${ras} RA</span>` : ""}</h2>${info(m.explain)}</div>` +
      `<p class="cap">${m.more ? "Más alto es mejor." : "Más bajo es mejor."}</p><div class="chart"><canvas id="c-${m.key}" role="img" aria-label="${m.name} en cada versión"></canvas></div>` +
      `<p class="verdict" id="v-${m.key}"></p></div>`).join("")}</div>` +
    `<div class="block"><h2>Todos los números</h2><p class="cap">Cada medida en las últimas versiones, para <span class="rasn">${ras} RA</span>.</p><div class="tablewrap"><table class="all">` +
    `<thead><tr><th>Medida</th>${vs.map(v => `<th>${v.version}</th>`).join("")}</tr></thead><tbody>` +
    M.map(m => { const xs = vs.map(v => per(v, m.key)), ok = xs.filter(x => x != null), worst = ok.length ? (m.more ? Math.min(...ok) : Math.max(...ok)) : null;
      return `<tr><td>${m.name}</td>${xs.map((x, i) => { const last = i === xs.length - 1, prevx = i ? xs[i - 1] : null;
        const arrow = last && prevx != null && x != null && x !== prevx ? (x > prevx ? "▲ " : "▼ ") : "";
        return `<td class="${last ? "now" : ""}${x != null && x === worst && ok.length > 1 ? " worst" : ""}"><span>${arrow}${x == null ? "—" : nv(base(vs[i], m.key), m.unit, PER_RA.includes(m.key))}</span></td>`; }).join("")}</tr>`; }).join("") +
    "</tbody></table></div></div>" +
    (left.length ? `<p class="note">No aparecen ${left.join(", ")}: midieron otro trabajo y no se pueden comparar con estas.</p>` : "");
  const ink = css("--ink"), red = css("--red");
  for (const m of M) {
    const n = vs.length;
    const chart = new Chart(document.getElementById(`c-${m.key}`), {type: "line",
      data: {labels: vs.map(v => v.version), datasets: [{data: vs.map(v => at(v, m.key)), borderColor: ink, borderWidth: 3, tension: 0, spanGaps: true,
        pointRadius: vs.map((_, i) => i === n - 1 ? 6 : 4), pointBackgroundColor: vs.map((_, i) => i === n - 1 ? red : css("--panel")),
        pointBorderColor: vs.map((_, i) => i === n - 1 ? red : ink), pointBorderWidth: 2.5}]},
      plugins: [{id: "labels", afterDatasetsDraw(ch) { const {ctx} = ch, ys = ch.data.datasets[0].data; ch.getDatasetMeta(0).data.forEach((pt, i) => {
        if (ys[i] == null) return; ctx.save(); ctx.font = `700 12px "Zen Kaku Gothic New", system-ui`; ctx.fillStyle = i === n - 1 ? red : ink; ctx.textAlign = "center";
        ctx.fillText(m.unit === "USD" ? num(ys[i], 2) : m.unit === "%" ? Math.round(ys[i]) + "%" : num(ys[i], ys[i] < 10 ? 1 : 0), pt.x, pt.y - 12); ctx.restore(); }); }}],
      options: {maintainAspectRatio: false, animation: false, layout: {padding: {top: 22, left: 8, right: 8}},
        plugins: {legend: {display: false}, tooltip: {displayColors: false, backgroundColor: ink, titleColor: css("--panel"), bodyColor: css("--panel"),
          callbacks: {title: c => "Versión " + c[0].label, label: c => fmt(c.parsed.y, m.unit) + (PER_RA.includes(m.key) ? ` para ${ras} RA` : "")}}},
        scales: {x: {offset: single, grid: {display: false}, border: {color: ink, width: 2}, ticks: {color: css("--ink-2"), font: {weight: 700}}},
          y: {display: false, grace: "20%", beginAtZero: m.unit === "veces"}}}});
    chart.options.animation = reduce.matches ? false : {duration: 320, easing: "easeOutCubic"};   // still on the first draw; moves when the RA change
    charts.push({chart, m});
    const c = a ? change(per(b, m.key), per(a, m.key), m.more) : null, cf = change(per(b, m.key), per(first, m.key), m.more);
    const el = document.getElementById(`v-${m.key}`);
    if (per(b, m.key) == null) { el.textContent = `La ${b.version} todavía no tiene revisión de calidad.`; continue; }
    if (single) { el.innerHTML = `Punto de partida: ${nv(base(b, m.key), m.unit, PER_RA.includes(m.key), true)}${PER_RA.includes(m.key) ? ` para <span class="rasn">${ras} RA</span>` : ""}.`; continue; }
    el.textContent = !c ? "Sin dato en la versión anterior." : !c.cls ? `Igual que la ${a.version}.` :
      `${c.up ? "Subió" : "Bajó"} ${c.amount} contra la ${a.version}: ${c.good ? "mejoró" : "empeoró"}.` +
      (vs.length > 2 && cf && cf.cls ? ` Desde la ${first.version}, ${cf.up ? "subió" : "bajó"} ${cf.amount}.` : "");
  }
  syncScales();
}

// ---- the crew: what each skill does, what it makes, who it talks to, and its character
function crewView() {
  const chips = keys => `<div class="mates">${keys.map(k => `<button type="button" class="chip" data-go="${k}">${skIcon(k)}${SKI[k].name}</button>`).join("")}</div>`;
  const measured = k => { const s = cur && cur.skills[k], t = s && modelText(s); if (!t) return "";
    const think = s.thinking ? ` · razonamiento: ${fmt(s.thinking / 1e6, "M")} tokens` : "";
    return `<p class="measured">En la ${cur.version}: <b>${t}</b>${think}</p>`; };
  const facts = s => `<dl class="facts"><div><dt>Crea</dt><dd>${s.makes}</dd></div><div><dt>Habla con</dt><dd>${chips(s.talks)}${s.talks_text}</dd></div>` +
    `<div><dt>En One Piece</dt><dd class="op">${s.op}</dd></div></dl>`;
  const head = s => `<div class="mate-h"><span class="badge">${skIcon(s.key)}</span><div><h2 class="disp">${s.name}${s.soon ? '<span class="tag">Próximamente</span>' : ""}</h2>` +
    `<span class="role">${s.key === "luffy" ? s.role : "Componente: " + s.role}</span></div></div>`;
  const ROUTE = [[["luffy"], "Abre el tema con el asistente de inicio."], [["robin"], "Escribe la Antología, un RA a la vez."],
    [["usopp", "brook"], "Después de cada RA aprobado: su cuestionario y su práctica."], [["clover", "nami"], "Con la Antología aprobada: el resumen y la presentación."],
    [["sanji", "zoro"], "Solo si el docente los pide: el proyecto y el examen."], [["franky"], "Al final, el planeamiento con lo que de verdad se hizo."],
    [["chopper", "kuma"], "Siempre a mano: el diagnóstico cuando se pide, y la limpieza después de cada etapa."]];
  document.getElementById("mates").innerHTML = SK.list.map(s => s.key === "luffy"
    ? `<article class="mate captain" id="skill-luffy"><div style="display:grid;gap:14px">${head(s)}<p>${s.does}</p>${facts(s)}${measured(s.key)}</div>` +
      `<div><h3 style="margin:0 0 12px;font-size:16px">El orden de un trabajo</h3><ol class="route">${ROUTE.map(([ks, t]) => `<li><div>${t}${chips(ks)}</div></li>`).join("")}</ol></div></article>`
    : `<article class="mate${s.soon ? " soon" : ""}" id="skill-${s.key}">${head(s)}<p>${s.does}</p>${facts(s)}${measured(s.key)}</article>`).join("");
  document.getElementById("credits").textContent = SK.credits;
  document.getElementById("mates").addEventListener("click", e => { const b = e.target.closest("[data-go]"); if (!b) return;
    const el = document.getElementById("skill-" + b.dataset.go);
    el.scrollIntoView({behavior: reduce.matches ? "auto" : "smooth", block: "start"}); el.setAttribute("tabindex", "-1"); el.focus({preventScroll: true}); });
}

if (!VIEWS[location.hash]) history.replaceState(null, "", "#version");
if (cur) { F = ras / cur.ras; scales(); }
crewView();
home(); show();
</script>
</body>
</html>
"""
