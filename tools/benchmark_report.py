"""The benchmark report: an interactive HTML page (docs/index.html, published with GitHub Pages) and a summary in README.md.

Both read benchmarks/results.json (tools/metrics.py). Each run is one topic the creator made from scratch with one plugin
version (every session of it), in one mode (gentle-ai; old clean runs stay unshown). The first measured version is
«Beta», shown on the page and never in the README. metrics.py checks every run before these functions draw it; reworks
follow its REWORK RULE: the validators' redos plus the creator's redo requests, with his hand edits kept apart.
"""
import base64
import json
import re
from collections import defaultdict
from pathlib import Path

from metrics import COMPONENTS, version_key
from skill_icons import ICONS, STROKED

# Every dimension: label, unit, how to read it from a component's figures, and whether more is better.
DIMENSIONS = [
    ("consumo", "Consumo", "miles de tokens",
     lambda c: (c["input_tokens"] + c["output_tokens"] + c["cache_read_tokens"] + c["cache_write_tokens"]) / 1000, False),
    ("respuesta", "Texto escrito por el modelo", "miles de tokens", lambda c: c["output_tokens"] / 1000, False),
    ("tiempo", "Tiempo de trabajo", "minutos", lambda c: c["active_seconds"] / 60, False),
    ("dobles", "Trabajo repetido", "veces", lambda c: c["regenerated_documents"], False),
    ("reintentos", "Reintentos", "veces", lambda c: c["retries"], False),
    ("errores", "Errores", "veces", lambda c: c["tool_errors"] - c.get("failed_checks", c.get("check_rejections", 0))
     + c.get("check_rejections", 0) + c["duplicates"], False),
    ("iteraciones", "Iteraciones", "mensajes", lambda c: c["iterations"], False),
]
QUALITY = [
    ("primera", "Aprobado a la primera", "% de componentes", True),
    ("correcciones", "Cambios pedidos al plugin", "veces", False),
    ("a_mano", "Arreglos a mano del docente", "veces", False),
    ("problemas", "Problemas en el documento final", "problemas", False),
]
START, END = "<!-- benchmarks:start -->", "<!-- benchmarks:end -->"


def summarize(runs):
    """{version: {mode: {"components": {name: {dimension: value}}, "total": {...}, "cost": usd, "quality": {...}}}}"""
    out = defaultdict(dict)
    for run in runs:
        slot = out[run["version"]].setdefault(run["mode"], {"components": defaultdict(lambda: defaultdict(float)),
                                                             "cost": 0.0, "verdicts": [], "scenarios": [], "wall": 0.0,
                                                             "unclassified": 0.0, "long": 0})
        slot["scenarios"].append(run["scenario"])
        slot["wall"] += run["session"]["wall_seconds"]
        slot["unclassified"] += run["session"]["unclassified"]["seconds"]
        slot["long"] += len(run["session"]["long_tasks"])
        if run["session"].get("cost_usd") is None:
            raise SystemExit(f"La versión {run['version']} ({run['scenario']}) no tiene costo: volvé a medirla con metrics.py collect.")
        slot["cost"] += run["session"]["cost_usd"]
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
            total["tiempo"] = round(slot["wall"] / 60, 2)      # the real hours: clock time something worked
            verdicts = slot["verdicts"]
            quality = {}
            if verdicts:
                quality = {"primera": round(100 * sum(v["first_try"] for v in verdicts) / len(verdicts)),
                           "correcciones": sum(len(v["redo_requests"]) for v in verdicts),
                           "a_mano": sum(len(v["hand_edits"]) for v in verdicts),
                           "problemas": sum(v["issues"] for v in verdicts)}
                total["dobles"] += quality["correcciones"]       # REWORK RULE: the redo requests are reworks too
            result[version][mode] = {"components": comps, "total": total, "cost": round(slot["cost"], 2),
                                     "quality": quality, "scenarios": sorted(slot["scenarios"]),
                                     "unclassified": round(slot["unclassified"] / 60, 2), "long": slot["long"]}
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


PAGES_URL = "https://donsivi.github.io/profe-nakama/"   # docs/index.html of the going-merry branch, on GitHub Pages


def readme_section(runs):
    """The README's summary, from stable runs only: the «Beta» (pre-release) is never published here."""
    if not runs:
        return f"{START}\n_Todavía no hay mediciones._\n{END}"
    stable = [r for r in runs if r["version"].lower() != "beta"]
    summary = {v: m for v, m in summarize(stable).items() if MODE in m}
    if not summary:
        return f"{START}\n_Todavía no hay una versión estable medida._\n{END}"
    mode = _mode(summary)
    versions = [v for v in summary if mode in summary[v]][-4:]
    latest, before = versions[-1], (versions[-2] if len(versions) > 1 else None)
    rows = [("costo", "💰 Costo", "USD", lambda s: s["cost"], False)]
    rows += [(k, {"consumo": "🔋 ", "respuesta": "✍️ ", "tiempo": "⏱️ ", "dobles": "🔁 ", "reintentos": "♻️ ",
                  "errores": "⚠️ ", "iteraciones": "💬 "}[k] + label, unit, (lambda s, k=k: s["total"][k]), better)
             for k, label, unit, _, better in DIMENSIONS]
    rows += [(k, {"primera": "✅ ", "correcciones": "✏️ ", "a_mano": "🖐️ ", "problemas": "🐞 "}[k] + label, unit,
              (lambda s, k=k: s["quality"].get(k)), better) for k, label, unit, better in QUALITY]
    head = "| | " + " | ".join(f"**{v}**" if v == latest else v for v in versions) + " | Cambio |"
    lines = [START, "", f"Cada versión se mide con un tema real del creador, hecho de cero con el plugin "
             f"({', '.join(summary[latest][mode]['scenarios'])}), en Claude Code con gentle-ai. "
             f"El cambio compara **{latest}** con {before or 'la versión anterior'}; 🟢 es mejora y 🔴 empeora.", "",
             head, "|" + " --- |" * (len(versions) + 2)]
    for _, label, unit, read, better in rows:
        values = [read(summary[v][mode]) for v in versions]
        change = _change(values[-1], values[-2], better) if before else "—"
        lines.append(f"| {label} <sub>{unit}</sub> | " + " | ".join(
            (f"**{_fmt(x, unit)}**" if v == latest else _fmt(x, unit)) for v, x in zip(versions, values)) + f" | {change} |")
    last = summary[latest][mode]
    notes = []
    if last["unclassified"]:
        notes.append(f"Tiempo sin clasificar en {latest}: {_fmt(last['unclassified'], '')} minutos que nada prueba que "
                     "sean trabajo ni espera; no se cuentan.")
    if last["long"]:
        notes.append(f"{latest} tuvo {'1 tarea' if last['long'] == 1 else str(last['long']) + ' tareas'} de más de 30 "
                     "minutos: se cuentan, pero hay que revisarlas.")
    if notes:
        lines += ["", "_" + " ".join(notes) + "_"]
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
              "", f"El informe completo, con cada medida por componente y versión, está en [{PAGES_URL}]({PAGES_URL}).", END]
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


def _work(names):
    """The topics measured, by name."""
    return ", ".join(f"«{n}»" for n in names)


def _ras(names):
    """A run measured before the RAs were split counts as one learning outcome per topic: never an invented one."""
    return len(names)


# The measures, in the creator's words: key, name, question, unit, whether more is better, what it means.
MEASURES = [
    ("costo", "Costo", "¿Cuánto cuesta?", "USD", False,
     "Lo que gastó la prueba del plan de Claude, en dólares."),
    ("tiempo", "Tiempo", "¿Cuánto tarda?", "min", False,
     "Minutos de reloj en que el plugin estuvo trabajando, sin ninguna espera: ni lo que tarda el docente en escribir o "
     "en responder con los botones, ni los días sin trabajo. Si varios trabajan a la vez, ese rato cuenta una sola vez; "
     "en la tabla de la tripulación, cada uno muestra su propio trabajo."),
    ("consumo", "Tokens", "¿Cuánto procesa?", "millones de tokens", False,
     "Todo el texto que Claude leyó y escribió, en millones de tokens (un token es más o menos media palabra). "
     "Es lo que más pesa en el costo."),
    ("dobles", "Trabajo repetido", "¿Repite trabajo?", "veces", False,
     "Documentos que el plugin rehízo: porque un validador los rechazó antes de entregarlos, o porque el usuario pidió "
     "cambiarlos. Los arreglos que el usuario hace a mano no cuentan aquí: se muestran aparte."),
    ("tropiezos", "Errores", "¿Se tropieza?", "veces", False,
     "Documentos mal formateados o con reglas sin cumplir que encontró un validador, scripts que fallaron, "
     "y trabajo que ya estaba bien y se hizo otra vez."),
    ("primera", "A la primera", "¿Sale a la primera?", "%", True,
     "Documentos que el usuario aprobó sin pedir cambios y sin arreglarlos a mano, según su revisión."),
]
# The crew: who does each component. «otros» is the work before any skill is loaded.
CREW = {"luffy": "Luffy", "robin": "Robin", "clover": "Clover", "usopp": "Usopp", "brook": "Brook", "sanji": "Sanji",
        "imagenes": "Nami",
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

# What each skill is, for the «Skills» screen (short: the card's line; the rest goes to its detail), from plugins/profe-nakama/skills/<name>/SKILL.md (clover is shown as active, creator 2026-10-20).
SKILLS = [
    {"key": "luffy", "role": "Capitán", "short": "Abre cada tema, sabe qué paso sigue y le pasa cada documento a su dueño.", "makes": "Ningún documento: dirige el trabajo",
     "does": "Abre cada tema con un asistente de inicio, sabe qué paso sigue y le pasa cada documento a la skill que lo "
             "hace. Guarda las reglas que comparten todos los documentos.",
     "long": ["Es el capitán: el docente siempre habla con él. Al empezar un tema, abre un asistente de inicio que pide los datos "
              "del tema y arma la carpeta del trabajo. Desde ahí sabe en qué paso va y qué sigue, y llama a la skill dueña de cada "
              "documento: Robin para la Antología, un RA a la vez; Usopp y Brook para el cuestionario y la práctica de cada RA "
              "aprobado; Nami para la presentación; Franky al final, para el planeamiento. Cuando una skill termina, el control vuelve a él.",
              "Hace cumplir el orden: un documento a la vez, y nunca avanza sin que el docente apruebe lo anterior. Guarda las reglas "
              "que comparten todos los documentos y anota las correcciones y los gustos del docente como preferencias suyas, sin cambiar "
              "nunca el plugin. Habla en palabras simples, sin pedir nunca que se abra una terminal, y si el trabajo se corta, lo retoma donde quedó."],
     "talks": ["robin", "usopp", "brook", "nami", "sanji", "zoro", "franky", "chopper", "kuma"],
     "talks_text": "Con el docente y con toda la tripulación: llama a cada skill y recibe el control cuando termina.",
     "op": "El capitán no navega solo: su fuerza es su tripulación. Luffy sabe a quién llamar en cada isla."},
    {"key": "robin", "role": "Antología", "short": "Escribe la Antología un RA a la vez, con la aprobación del docente en cada uno.", "makes": "La Antología, el libro del estudiante",
     "does": "Escribe la Antología un RA a la vez y espera la aprobación del docente antes de seguir con el siguiente.",
     "talks": ["luffy", "usopp", "brook", "nami", "clover"],
     "talks_text": "La llama Luffy. Usopp y Brook trabajan sobre cada RA que ella termina; Nami y Clover, sobre la Antología aprobada.",
     "op": "Nico Robin es la arqueóloga que lee lo que nadie más puede, y sus manos brotan donde hagan falta."},
    {"key": "clover", "role": "Resumen", "short": "Hace el resumen de la Antología cuando está aprobada completa.", "makes": "El resumen de la Antología",
     "does": "Hace el resumen cuando la Antología está aprobada completa, solo con su propio texto.",
     "talks": ["luffy", "robin"],
     "talks_text": "La llama Luffy, y parte de la Antología de Robin.",
     "op": "El profesor Clover de Ohara fue el maestro de Robin: nadie mejor para resumir el libro de su alumna."},
    {"key": "usopp", "role": "Cuestionarios", "short": "Escribe diez preguntas con respuesta por tema y arma el cuestionario de cada RA.", "makes": "Un cuestionario por RA",
     "does": "Escribe diez preguntas con su respuesta por tema y arma el cuestionario de cada RA.",
     "talks": ["luffy", "robin"],
     "talks_text": "Luffy lo llama después de cada RA aprobado; pregunta sobre el texto de Robin.",
     "op": "El francotirador de la tripulación: con sus gafas, cada pregunta apunta a un tema preciso."},
    {"key": "brook", "role": "Prácticas", "short": "Propone tres prácticas por RA y arma la elegida, con rúbrica y respuestas.", "makes": "Las prácticas de cada RA, con rúbrica y respuestas",
     "does": "Propone tres prácticas por RA y arma la que elige el docente, con su rúbrica y sus respuestas.",
     "talks": ["luffy", "robin"],
     "talks_text": "Luffy lo llama después de cada RA aprobado, junto con Usopp.",
     "op": "El músico sabe que se aprende ensayando: cada práctica es un ensayo, y la rúbrica, su partitura."},
    {"key": "sanji", "role": "Proyecto", "short": "Diseña el proyecto grupal paso a paso y arma un documento por grupo.", "makes": "Un documento de proyecto por grupo",
     "does": "Diseña paso a paso un proyecto grupal de investigación y arma un documento por grupo con una rúbrica común.",
     "talks": ["luffy"],
     "talks_text": "Luffy lo llama solo cuando el docente pide un proyecto.",
     "op": "El cocinero alimenta a toda la tripulación: el proyecto se cocina en grupo, con una receta común."},
    {"key": "zoro", "role": "Examen", "short": "Diseña y arma el examen de la unidad, escrito o de ejecución.", "makes": "El examen, con su tabla de distribución y su solucionario",
     "does": "Diseña y arma el examen de la unidad: escrito, o de ejecución cuando el contenido se domina en una herramienta.",
     "talks": ["luffy"],
     "talks_text": "Luffy lo llama solo cuando el docente pide un examen.",
     "op": "El espadachín vive para los duelos: el examen es el duelo de la unidad."},
    {"key": "nami", "role": "Presentación", "short": "Arma la presentación de cada RA desde la Antología aprobada, con tres diseños para elegir.", "makes": "La presentación de PowerPoint, editable",
     "does": "Propone tres diseños, arma las diapositivas de cada RA desde la Antología aprobada, las anima y revisa "
             "cómo se ven.",
     "talks": ["luffy", "robin"],
     "talks_text": "Luffy la llama cuando la Antología, o la parte pedida, está aprobada.",
     "op": "La navegante dibuja los mapas: la presentación es el mapa que sigue la clase. Y no hay Nami sin mandarinas."},
    {"key": "franky", "role": "Planeamiento", "short": "Arma el planeamiento del MEP con el material que de verdad se hizo.", "makes": "El «Plan de práctica pedagógica» del MEP",
     "does": "Arma el planeamiento de la unidad con la plantilla del MEP, a partir del material que de verdad se hizo.",
     "talks": ["luffy"],
     "talks_text": "Luffy lo llama al final, cuando el resto del material existe.",
     "op": "El carpintero que construyó el barco: el planeamiento es la estructura sobre la que navega la unidad."},
    {"key": "chopper", "role": "Diagnóstico", "short": "Revisa un trabajo contra todas las reglas y diagnostica; nunca corrige por su cuenta.", "makes": "Un diagnóstico del trabajo, por tipo de documento",
     "does": "Revisa un trabajo contra todas las reglas del plugin y la versión con que se hizo cada documento. "
             "Diagnostica; nunca corrige por su cuenta.",
     "talks": ["luffy"],
     "talks_text": "Habla con el docente; las correcciones que él acepta se las pasa a Luffy, que las reparte entre los dueños.",
     "op": "El médico de la tripulación, un reno: revisa, diagnostica y receta."},
    {"key": "kuma", "role": "Limpieza", "short": "Borra los temporales al aprobar cada etapa y, si el docente lo pide, revisa el resto.", "makes": "Ningún documento: libera espacio",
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


# What the creator's own environment (gentle-ai's instructions, his MCP servers and hooks) adds to every message, which
# a teacher never pays (creator, 2026-11-02). Measured on 2026-11-02 with a one-word Haiku call: 61,900 tokens of
# context with his environment, 15,543 on a clean Claude Code, and about 1,100 of profe-nakama's own descriptions.
ENVIRONMENT_TOKENS = 61_900 - 15_543 - 1_100


def fair(run):
    """The run without the creator's environment: every message rereads ENVIRONMENT_TOKENS fewer cached tokens, and
    the session cost falls by the price weight of what was left out. Runs without gentle-ai stay as measured; the
    stored run is never changed."""
    if not run["session"].get("gentle_ai"):
        return run
    import copy
    out = copy.deepcopy(run)

    def trim(c):
        cut = min(c.get("cache_read_tokens", 0), ENVIRONMENT_TOKENS * c.get("messages", 0))
        c["cache_read_tokens"] = c.get("cache_read_tokens", 0) - cut
        models = c.get("tokens_by_model") or {}
        for model in sorted(models, key=models.get, reverse=True)[:1]:
            models[model] = max(0, models[model] - cut)

    before = sum(_price_weight(c) for c in run["components"].values()) or 1
    for c in out["components"].values():
        trim(c)
    segments = out.get("segments") or {}
    for c in [*segments.get("arranque", {}).values(), *segments.get("cierre", {}).values(),
              *(c for r in segments.get("ras", []) for c in r["components"].values())]:
        trim(c)
    if out["session"].get("cost_usd"):
        after = sum(_price_weight(c) for c in out["components"].values())
        out["session"]["cost_usd"] = out["session"]["cost_usd"] * after / before
    return out


def _highlights(path=None):
    """The memorable summary of each version (benchmarks/versions.json), or {} when the file is missing."""
    path = Path(path) if path else Path(__file__).resolve().parent.parent / "benchmarks" / "versions.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _paragraphs(text):
    """A version's highlight as a list of paragraphs (versions.json holds one string or several), or None."""
    paras = [text] if isinstance(text, str) else list(text or [])
    return [x for x in paras if x and x.strip()] or None


RAW_KINDS = {"releido": "cache_read_tokens", "guardado": "cache_write_tokens", "entrada": "input_tokens",
             "salida": "output_tokens"}


def _figures(c, cost_per_weight):
    """What the dashboard draws for one component in one part of a run (arranque, an RA, cierre)."""
    f = {"consumo": _tokens(c) / 1e6, "tiempo": c["active_seconds"] / 60, "dobles": c["regenerated_documents"],
         "rechazos": c.get("check_rejections", 0), "sobrantes": c["duplicates"],
         # scripts that failed, apart from validators that ended with an error (counted as rejections); runs measured
         # before 2026-10-20 only counted the rejections that ended with an error
         "fallas": c["tool_errors"] - c.get("failed_checks", c.get("check_rejections", 0)),
         "costo": _price_weight(c) * cost_per_weight}       # estimated: the session's cost shared by price weight
    f["tropiezos"] = f["rechazos"] + f["fallas"] + f["sobrantes"]     # «Errores»: rejected, failed or done again
    for short, raw in RAW_KINDS.items():
        f["t_" + short] = c[raw]
        f["c_" + short] = c[raw] * PRICE_WEIGHT[raw] * cost_per_weight
    return {k: round(x, 6) for k, x in f.items()}


def _main_run(runs):
    """The run a version is shown by: the one that measured the most learning outcomes, the latest on a tie."""
    def outcomes(run):
        return len((run.get("segments") or {}).get("ras", [])) or _ras([run["scenario"]])
    return max(runs, key=lambda r: (outcomes(r), r.get("date") or ""))


def _parts(run, cost_per_weight):
    """arranque, one part per measured RA and cierre; a run measured before the split counts as RAs of equal size."""
    seg = run.get("segments")
    if seg:
        part = lambda comps: {n: _figures(c, cost_per_weight) for n, c in comps.items()}
        walls = seg["wall_seconds"]
        return {"arranque": part(seg["arranque"]), "ras": [part(r["components"]) for r in seg["ras"]],
                "cierre": part(seg["cierre"]), "legacy": False,
                # the clock time of each part, in minutes: the headline «Tiempo» (the real hours)
                "wall": {"arranque": walls["arranque"] / 60, "ras": [x / 60 for x in walls["ras"]],
                         "cierre": walls["cierre"] / 60}}
    n = _ras([run["scenario"]])
    share = {name: {k: x / n for k, x in _figures(c, cost_per_weight).items()} for name, c in run["components"].items()}
    wall = run["session"].get("wall_seconds", 0) / 60
    return {"arranque": {}, "ras": [share] * n, "cierre": {}, "legacy": True,
            "wall": {"arranque": 0, "ras": [wall / n] * n, "cierre": 0}}


def _wall(parts, n):
    """The clock minutes of arranque, the first n RAs and the cierre, weighted as _compose weights the figures."""
    w, many = parts["wall"], len(parts["ras"])
    total = w["arranque"] + sum(w["ras"][:n]) + w["cierre"] * (n / many if many and n < many else 1)
    if many and n > many:
        total += sum(w["ras"]) * (n - many) / many
    return total


def _compose(parts, n):
    """Arranque, the first n RAs and the cierre (its share when n is fewer than the RAs measured). Beyond the RAs
    measured, each missing RA is estimated as the run's average per RA (creator, 2026-10-20)."""
    out = {}
    many = len(parts["ras"])
    pieces = [(parts["arranque"], 1)] + [(p, 1) for p in parts["ras"][:n]] + \
        [(parts["cierre"], n / many if many and n < many else 1)]
    if many and n > many:
        pieces += [(p, (n - many) / many) for p in parts["ras"]]      # (n − measured) × the average RA
    for piece, k in pieces:
        for name, f in piece.items():
            s = out.setdefault(name, {})
            for key, x in f.items():
                s[key] = s.get(key, 0) + x * k
    return out


def _versions(runs, highlights=None):
    """Every version measured with gentle-ai, in order: its main run split into arranque, each RA and cierre, so the
    dashboard can add up the first N learning outcomes; and the totals of the whole run."""
    highlights = _highlights() if highlights is None else highlights
    by = defaultdict(list)
    for run in runs:
        if run["mode"] == MODE:
            by[run["version"]].append(run)
    out = []
    for key in sorted(by, key=version_key):
        run = _main_run(by[key])
        cost = run["session"].get("cost_usd")
        if cost is None:            # a missing cost shown as zero reads as a saving: measure it again instead
            raise SystemExit(f"La versión {key} ({run['scenario']}) no tiene costo: volvé a medirla con metrics.py collect.")
        weight = sum(_price_weight(c) for c in run["components"].values()) or 1
        parts = _parts(run, cost / weight)
        ras = max(1, len(parts["ras"]))
        meta = {}
        for name, c in run["components"].items():
            meta[name] = {"models": c.get("models") or {}, "efforts": c.get("efforts") or {},     # measured since 2026-10-19
                          "thinking": c.get("thinking_tokens", 0), "primera": None, "tuyos": 0, "a_mano": 0}
        verdicts = run.get("quality", {})
        for name, verdict in verdicts.items():
            # REWORK RULE (metrics.py): a document the user asked to change or redo is repeated work too; his own hand
            # edits are kept apart and never added to it
            m = meta.setdefault(name, {"models": {}, "efforts": {}, "thinking": 0, "primera": None, "tuyos": 0,
                                       "a_mano": 0})
            m["primera"], m["tuyos"], m["a_mano"] = (verdict["first_try"], len(verdict["redo_requests"]),
                                                     len(verdict["hand_edits"]))
        skills = {}
        for name, f in _compose(parts, ras).items():
            skills[name] = {k: round(x, 3) for k, x in f.items()}
            skills[name].update(meta.get(name, {}))
            skills[name]["dobles"] = round(skills[name]["dobles"] + skills[name].get("tuyos", 0), 3)
        tipos = {k: {"tokens": sum(s["t_" + r] for s in skills.values() for r in raw),
                     "costo": round(sum(s["c_" + r] for s in skills.values() for r in raw), 3)}
                 for k, raw in (("contexto", ["releido"]), ("entrada", ["guardado", "entrada"]), ("salida", ["salida"]))}
        out.append({
            "version": key, "scenarios": [run["scenario"]], "work": _work([run["scenario"]]), "ras": ras,
            "legacy": parts.pop("legacy"), "highlight": _paragraphs(highlights.get(key)),
            # the mean of each RA really measured, apart from the arranque and the cierre, which happen once
            "por_ra": dict({k: round(sum(f[k] for p in parts["ras"] for f in p.values()) / len(parts["ras"]), 4)
                            if parts["ras"] else None for k in ("costo", "consumo")},
                           tiempo=round(sum(parts["wall"]["ras"]) / len(parts["ras"]), 4) if parts["ras"] else None),
            "parts": parts, "meta": meta,
            "skills": skills, "costo": round(cost, 2), "tipos": tipos,
            "tiempo": round(_wall(parts, ras), 2),
            "sin_clasificar": {"minutos": round(run["session"]["unclassified"]["seconds"] / 60, 2),
                               "tramos": run["session"]["unclassified"]["gaps"]},
            "largas": [dict(t, minutos=round(t["seconds"] / 60, 1)) for t in run["session"]["long_tasks"]],
            "consumo": round(sum(s["consumo"] for s in skills.values()), 3),
            "dobles": round(sum(s["dobles"] for s in skills.values())), "tropiezos": round(sum(s["tropiezos"] for s in skills.values())),
            "releido": tipos["contexto"]["tokens"], "nuevo": tipos["entrada"]["tokens"] + tipos["salida"]["tokens"],
            "primera": round(100 * sum(v["first_try"] for v in verdicts.values()) / len(verdicts)) if verdicts else None})
    return out


def _logo():
    return (Path(__file__).resolve().parent.parent / "brand" / "fruta-del-saber.svg").read_text(encoding="utf-8").strip()


def _favicon(logo):
    """The logo as an inline icon: its colour tokens fall back to ink and paper outside the page."""
    return "data:image/svg+xml;base64," + base64.b64encode(logo.encode("utf-8")).decode("ascii")


def _history(runs, highlights):
    """Every version's summary for the «Versiones» timeline, newest first, with the date it was measured (None if never)."""
    dates = {}
    for run in runs:
        key = run["version"]
        dates[key] = max(dates.get(key) or "", run.get("date") or "") or None
    return [{"version": v, "text": _paragraphs(text), "date": dates.get(v)}
            for v, text in sorted(highlights.items(), key=lambda kv: version_key(kv[0]), reverse=True) if _paragraphs(text)]


def page(runs, highlights=None):
    """The benchmarks dashboard: the current version on its own, the last five versions side by side, and the crew."""
    highlights = _highlights() if highlights is None else highlights
    # the page's fixed texts always travel, so with no measurement each view shows its questions in empty cards
    data = {"versions": _versions(runs, highlights), "crew": CREW, "roles": ROLES,
            "measures": [{"key": k, "name": n, "q": q, "unit": u, "more": m, "explain": e}
                         for k, n, q, u, m, e in MEASURES],
            "kinds": [{"key": k, "name": n, "explain": e} for k, n, _, e in TOKEN_KINDS]}
    skills = [dict(s, name=CREW[s["key"]], icon={"box": ICONS[s["key"]][1], "d": ICONS[s["key"]][2],
                                                  "stroke": STROKED.get(s["key"])}) for s in SKILLS]
    logo = _logo()
    html = (PAGE.replace("__FAVICON__", _favicon(logo))
            .replace("__SKILLS__", json.dumps({"list": skills}, ensure_ascii=False).replace("</", "<\\/"))
            .replace("__HISTORY__", json.dumps(_history(runs, highlights), ensure_ascii=False).replace("</", "<\\/"))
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
@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) {
    --paper: #121211; --panel: #1b1b1a; --ink: #f1f1ed; --ink-2: #c4c4bf; --ink-3: #8e8e89; --tone: #454542; --tone-2: #2a2a28;
    --red: #ff5b4d; --mark-ink: #f1f1ed; --mark-paper: #121211; --rank-3: #6b6b67; color-scheme: dark;
  }
}
:root[data-theme="dark"] {
  --paper: #121211; --panel: #1b1b1a; --ink: #f1f1ed; --ink-2: #c4c4bf; --ink-3: #8e8e89; --tone: #454542; --tone-2: #2a2a28;
  --red: #ff5b4d; --mark-ink: #f1f1ed; --mark-paper: #121211; --rank-3: #6b6b67; color-scheme: dark;
}
/* empty states: skeleton blocks where the measured figures will go */
.sk { display: block; background: var(--tone-2); border-radius: 2px; }
.sk-v { height: 30px; width: 58%; margin: 8px 0 6px; }
.sk-c { height: 12px; width: 64%; margin-left: auto; }
.sk-bars { display: grid; gap: 14px; margin: 4px 0 6px; } .sk-bar { height: 10px; }
.sk-chart { height: 150px; margin: 4px 0 14px; }
.sk-line { height: 14px; width: 92%; margin-top: 14px; } .sk-line.short { width: 60%; margin-top: 10px; }
.sk-note { margin: 12px 0 0; font-size: 14.5px; }
.tile.empty, .card.empty { cursor: default; }
@media (prefers-reduced-motion: no-preference) { .sk { animation: sk-pulse 1.6s ease-in-out infinite; } }
@keyframes sk-pulse { 50% { opacity: .5; } }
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
.bar .mark { width: 84px; height: 84px; flex: none; }
.wm { font-size: 20px; }
/* header lockup: the apple holds «profe-nakama» and the current view's title (creator, 2026-11-29, option C) */
.lockup { display: flex; flex-direction: column; gap: 4px; min-width: 0; }
.lockup .wm { line-height: 1.1; color: var(--ink-2); }
.ptrow { display: flex; align-items: center; gap: 14px; flex-wrap: wrap; }
.ptitle { font-size: clamp(2rem, 4.4vw, 3rem); line-height: 1; }
.ptrow .info { width: 34px; height: 34px; } .ptrow .info svg { width: 26px; height: 26px; }
.head h1 { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
@media (max-width: 700px) { .bar .mark { width: 60px; height: 60px; } .lockup .wm { font-size: 16px; } }
.tabs { margin-left: auto; display: flex; gap: 4px; flex-wrap: wrap; }
.tabs a { text-decoration: none; padding: 8px 14px; font-weight: 700; font-size: 15px; border: 2.5px solid transparent;
  transition: border-color 160ms var(--ease-out); }
.tabs a:hover { border-color: var(--ink); }
.tabs a[aria-current="page"] { background: var(--ink); color: var(--paper); border-color: var(--ink); }
/* the tabs fold into a menu button when they no longer fit beside the lockup */
.menu-btn { display: none; margin-left: auto; min-height: 44px; padding: 0 14px; border: 2.5px solid var(--ink); background: var(--panel); color: var(--ink);
  font: 700 15px "Zen Kaku Gothic New", system-ui, sans-serif; align-items: center; gap: 8px; cursor: pointer; }
.menu-btn svg { width: 20px; height: 20px; stroke: currentColor; fill: none; stroke-width: 2.2; stroke-linecap: round; }
@media (max-width: 1000px) {
  .menu-btn { display: inline-flex; }
  .bar .tabs { display: none; width: 100%; margin-left: 0; flex-direction: column; gap: 0; border: 2.5px solid var(--ink); background: var(--panel); }
  .bar .tabs.open { display: flex; animation: rise 200ms var(--ease-out); }
  .bar .tabs a { padding: 12px 16px; border: 0; border-top: 1.5px solid var(--tone); }
  .bar .tabs a:first-child { border-top: 0; }
}

.view { padding-bottom: 40px; }
.view:not([hidden]) { animation: rise 260ms var(--ease-out); }
@keyframes rise { from { transform: translateY(8px); } }
.head { padding: 4px 0 8px; }
.titlerow { display: flex; align-items: center; gap: 14px; flex-wrap: wrap; }
h1 { font-size: clamp(2.4rem, 6vw, 4.2rem); line-height: 1; margin: 0; text-wrap: balance; }
.timeline { list-style: none; margin: 40px 0 0; padding: 0 0 0 40px; position: relative; max-width: 78ch; }
.timeline::before { content: ""; position: absolute; left: 9px; top: 10px; bottom: 10px; border-left: 2.5px dotted var(--ink); }
.timeline li { position: relative; padding: 0 0 44px; }
.timeline li:last-child { padding-bottom: 0; }
.timeline .dot { position: absolute; left: -40px; top: 8px; width: 20px; height: 20px; background: var(--panel); border: 2.5px solid var(--ink); }
.timeline li.now .dot { background: var(--red); }
.tl-h { display: flex; align-items: baseline; gap: 14px; flex-wrap: wrap; }
.tl-h h2 { font-size: 30px; margin: 0; line-height: 1.1; } .timeline li.now h2 { color: var(--red); }
.tl-d { font-size: 14px; color: var(--ink-3); }
.timeline p { font-size: 17px; line-height: 1.65; margin: 10px 0 0; color: var(--ink); text-wrap: pretty; }
.lead p { margin: 0 0 12px; } .lead p:last-child { margin: 0; }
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

/* ---- info icon and its tooltip: one floating label kept inside the viewport */
.info { display: inline-grid; place-items: center; width: 26px; height: 26px; flex: none; cursor: help; color: var(--ink-2); border-radius: 50%; }
.info svg { width: 20px; height: 20px; fill: none; stroke: currentColor; stroke-width: 1.9; stroke-linecap: round; }
.info:hover, .info:focus-visible { color: var(--ink); }
.titlerow .info { width: 34px; height: 34px; } .titlerow .info svg { width: 26px; height: 26px; }
#tip { position: fixed; z-index: 1000; left: 0; top: 0; width: max-content; max-width: min(300px, calc(100vw - 16px)); margin: 0;
  background: var(--ink); color: var(--paper); font: 500 14px/1.5 "Zen Kaku Gothic New", system-ui, sans-serif; padding: 10px 12px;
  pointer-events: none; opacity: 0; transform: translateY(-3px); transition: opacity 150ms var(--ease-out), transform 150ms var(--ease-out); }
#tip.on { opacity: 1; transform: none; }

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
  .tile.empty:hover, .card.empty:hover { transform: none; box-shadow: none; }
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

.sec { margin-top: 48px; }
.sec h2, main .block > h2 { font-size: 22px; line-height: 1.25; margin: 0; font-weight: 700; }
.intro { font-size: 18px; line-height: 1.6; color: var(--ink-2); margin: 8px 0 0; max-width: 92ch; text-wrap: pretty; }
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
.seg { transition: stroke-width 180ms var(--ease-out), opacity 180ms var(--ease-out), stroke-dasharray 420ms var(--ease-out), stroke-dashoffset 420ms var(--ease-out); }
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
.waffle { display: grid; grid-template-columns: repeat(20, 1fr); gap: 2px; margin-top: 16px; }
.waffle i { aspect-ratio: 1; background: var(--ink); } .waffle i.u { background: var(--red); }
.kinds { list-style: none; margin: 12px 0 0; padding: 0; display: grid; gap: 8px; font-size: 15px; }
.kinds li { display: flex; align-items: center; gap: 6px; padding: 1px 4px; margin: 0 -4px; }
.kinds .sw { width: 11px; height: 11px; flex: none; border: 1.5px solid var(--ink); }
.kinds .info { width: 22px; height: 22px; } .kinds .info svg { width: 17px; height: 17px; }
.detail .card-b { display: contents; }
.kinds b { margin-left: auto; white-space: nowrap; } .kinds li.top b { color: var(--red); }
.kinds small { color: var(--ink-3); font-size: 13px; margin-left: 6px; font-weight: 500; }

/* ---- tables */
.block { margin-top: 44px; }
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
.crew tbody td:first-child b, .all tbody td:first-child, .vt tbody td:first-child, .key .kn, .kinds .kn {
  text-decoration: underline 2px; text-decoration-color: transparent; text-underline-offset: 4px; transition: text-decoration-color 180ms var(--ease-out); }
.crew tbody tr:hover, .all tbody tr:hover, .vt tbody tr:hover, .key li:hover, .key li.on, .key li:focus-visible, .kinds li:hover { background-color: var(--tone-2); }
.crew tbody tr:hover td:first-child b, .all tbody tr:hover td:first-child, .vt tbody tr:hover td:first-child,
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
.crewgrid { display: grid; grid-template-columns: repeat(6, minmax(0, 1fr)); gap: 14px; margin-top: 28px; }
.mate { grid-column: span 2; position: relative; background: var(--panel); border: 2.5px solid var(--ink); padding: 22px 22px 20px;
  display: flex; flex-direction: column; gap: 14px; scroll-margin-top: 20px; cursor: pointer; text-align: left; color: inherit;
  transition: transform 200ms var(--ease-out), box-shadow 200ms var(--ease-out); }
.mate.half { grid-column: span 3; }
.mate.route-card { cursor: default; }
@media (hover: hover) and (pointer: fine) {
  .mate:not(.route-card):hover { transform: translateY(-3px); box-shadow: 0 0 0 1.5px var(--ink); }
  .mate:not(.route-card):hover .open-ic { opacity: 1; transform: none; }
}
.mate:not(.route-card):active { transform: scale(.99); }
.mate.soon { border-style: dashed; }
.mate-h, .m-skill { display: flex; align-items: center; gap: 14px; }
.badge { width: 58px; height: 58px; flex: none; display: grid; place-items: center; background: var(--ink); }
.badge svg { width: 36px; height: 36px; color: var(--paper); }
.soon .badge { background: var(--panel); border: 2.5px dashed var(--ink); } .soon .badge svg { color: var(--ink); }
.mate h2, .m-body .m-skill h3 { font-size: 26px; line-height: 1.05; margin: 0; }
.m-body .m-skill h3 { font-size: 32px; }
.mate .role, .m-skill .role { display: block; font-weight: 700; font-size: 15px; margin-top: 4px; color: var(--red); }
.tag { display: inline-block; font-family: "Zen Kaku Gothic New", system-ui, sans-serif; letter-spacing: 0; margin-left: 8px; padding: 1px 8px;
  border: 2px solid var(--red); color: var(--red); font-size: 12.5px; font-weight: 700; vertical-align: 2px; }
.mate p { margin: 0; }
.mates { display: flex; flex-wrap: wrap; gap: 4px 16px; }
.mate-link { display: inline-flex; align-items: center; gap: 6px; padding: 2px 0; border: 0; background: none; color: var(--ink);
  font: 700 15px/1.4 "Zen Kaku Gothic New", system-ui, sans-serif; text-decoration: underline 2px transparent; text-underline-offset: 4px;
  transition: text-decoration-color 160ms var(--ease-out); }
button.mate-link { cursor: pointer; }
.mate-link svg { width: 18px; height: 18px; flex: none; }
button.mate-link:hover, button.mate-link:focus-visible { text-decoration-color: var(--ink); }
/* model and effort on one line: the model's name, four dots (the levels up to the active one in ink, the active one in red), the effort once */
.talks { display: grid; gap: 4px; font-size: 15px; }
.talks-h { font-weight: 700; font-size: 13.5px; color: var(--ink-2); }
.talks p { margin: 2px 0 0; }
.ml { margin-top: auto !important; display: flex; align-items: center; flex-wrap: wrap; gap: 6px 12px; padding-top: 4px; }
.ml-name { font: 400 18px/1.1 "Dela Gothic One", system-ui, sans-serif; }
.ml-dots { display: inline-flex; gap: 5px; }
.ml-dots i { width: 9px; height: 9px; border-radius: 50%; background: var(--tone); }
.ml-dots i.on { background: var(--ink); } .ml-dots i.now { background: var(--red); }
.ml-word { font-size: 14.5px; color: var(--ink-2); }
.ml.none { color: var(--ink-3); font-size: 14px; }
.route-h { margin: 0; font-size: 22px; line-height: 1.2; }
.route { list-style: none; margin: 0; padding: 0; counter-reset: step; }
.route li { position: relative; display: grid; grid-template-columns: 44px 1fr; column-gap: 14px; padding-bottom: 14px; }
.route li::before { counter-increment: step; content: counter(step); grid-row: 1 / span 2; font: 400 26px/1 "Dela Gothic One", system-ui, sans-serif;
  color: var(--ink); text-align: right; padding-top: 2px; }
.route li:not(:last-child)::after { content: ""; position: absolute; left: 58px; top: 30px; bottom: 4px; border-left: 2px dotted var(--ink-3); }
.route .who, .route .what { padding-left: 14px; }
.route .what { font-size: 15px; color: var(--ink-2); }
.m-op { border-top: 2px dotted var(--ink-3); padding-top: 14px; }
@media (max-width: 1100px) { .crewgrid { grid-template-columns: repeat(2, minmax(0, 1fr)); } .mate, .mate.half { grid-column: span 1; } }
@media (max-width: 760px) { .crewgrid { grid-template-columns: 1fr; } }

/* ---- the detail modal */
html { scrollbar-gutter: stable; }
html:has(dialog.modal[open]) { overflow: hidden; }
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
#m-icon { width: 40px; height: 40px; flex: none; display: grid; place-items: center; }
#m-icon:empty { display: none; }
#m-icon > svg, #m-icon > img { width: 40px; height: 40px; display: block; }
.x { width: 40px; height: 40px; flex: none; display: grid; place-items: center; border: 2.5px solid var(--ink); background: var(--panel); color: var(--ink); cursor: pointer;
  transition: background-color 140ms var(--ease-out), transform 120ms var(--ease-out); }
.x svg { width: 18px; height: 18px; stroke: currentColor; stroke-width: 2.4; stroke-linecap: round; fill: none; }
.x:hover { background: var(--ink); color: var(--paper); } .x:active { transform: scale(.94); }
.m-body { padding: 20px 22px 24px; }
.m-body > * + * { margin-top: 18px; }
.m-big { font-family: "Dela Gothic One", system-ui, sans-serif; font-size: 40px; line-height: 1.1; margin: 0; }
.m-body h3 { font-size: 16px; margin: 26px 0 0; }
.m-body .cap { margin: 0; }

body { min-height: 100vh; min-height: 100dvh; display: flex; flex-direction: column; } body > .wrap { width: 100%; max-width: 1296px; box-sizing: border-box; } main.wrap { flex: 1 0 auto; }
footer.wrap { margin-top: 72px; padding-bottom: 48px; display: flex; align-items: center; justify-content: center; gap: 12px; }
footer .mark { width: 32px; height: 32px; } footer .wm { font-size: 17px; } footer .ver { color: var(--ink-2); font-size: 16px; margin-left: 4px; }

@media (max-width: 1100px) {
  .detail { grid-template-columns: repeat(2, minmax(0, 1fr)); grid-template-rows: none; grid-auto-flow: row; grid-auto-rows: 1fr; }
}
@media (max-width: 980px) { .tiles, .charts { grid-template-columns: repeat(2, 1fr); } }
@media (max-width: 640px) {
  .wrap { padding: 0 16px; }
  .tabs { margin-left: 0; width: 100%; }
  .tiles, .charts, .summary, .detail { grid-template-columns: 1fr; }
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
<header class="wrap bar">__LOGO__<div class="lockup"><span class="wm disp">profe-nakama</span><div class="ptrow"><span class="ptitle disp" id="ptitle" aria-hidden="true"></span><span id="home-info"></span></div></div>
  <button type="button" class="menu-btn" aria-expanded="false" aria-controls="tabs"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 7h16M4 12h16M4 17h16"/></svg>Menú</button>
  <nav class="tabs" id="tabs" aria-label="Vistas">
    <a href="#version" data-view="home" id="tab-home">Versión actual</a><a href="#comparar" data-view="compare">Benchmarks</a><a href="#versiones" data-view="history">Versiones</a><a href="#skills" data-view="crewview">Skills</a>
  </nav>
</header>

<main class="wrap">
  <section class="view" id="home" aria-labelledby="h-home">
    <div class="head"><div class="titlerow"><h1 class="disp" id="h-home">Benchmarks</h1></div>
      <div class="lead" id="lead"></div><div class="scale" data-scale hidden></div></div>
    <div class="tiles" id="tiles"></div>
    <div id="checks" style="margin-top:16px" hidden></div>
    <div class="sec" id="sec-detail"><h2>Pregunta por pregunta</h2><p class="intro">Ocho preguntas sobre esta versión, para el número de RA elegido: en qué se fue el dinero, el tiempo y los tokens, y cómo salió el trabajo. Cada tarjeta abre su detalle, con las otras versiones.</p></div>
    <div class="detail" id="detail"></div>
    <div class="block" id="crew-block"><h2>La tripulación en esta versión</h2><p class="intro">Cada componente lo hace un integrante de la tripulación, una skill del plugin. El costo de cada uno es una estimación según los tokens que usó.</p>
      <div class="tablewrap"><table class="crew" id="crew"></table></div></div>
  </section>

  <section class="view" id="compare" aria-labelledby="h-compare" hidden>
    <div class="head"><h1 class="disp" id="h-compare">Benchmarks</h1><p class="lead" id="c-lead"></p><div class="scale" data-scale hidden></div></div>
    <div id="c-body"></div>
  </section>

  <section class="view" id="history" aria-labelledby="h-history" hidden>
    <div class="head"><h1 class="disp" id="h-history">Versiones</h1><p class="lead">Lo que aportó cada versión, de la más reciente a la primera.</p></div>
    <ol class="timeline" id="timeline"></ol>
  </section>

  <section class="view" id="crewview" aria-labelledby="h-crew" hidden>
    <div class="head"><h1 class="disp" id="h-crew">La tripulación</h1>
      <p class="lead">Cada skill del plugin es un integrante de la tripulación y es dueña de un documento. Luffy dirige: llama a cada una cuando le toca y recibe el control cuando termina.</p></div>
    <div class="crewgrid" id="mates"></div>
  </section>
</main>
<footer class="wrap">__LOGO__<span class="wm disp">profe-nakama</span><span class="ver" id="foot-ver"></span></footer>

<div id="tip" role="tooltip" hidden></div>
<dialog class="modal" id="modal" aria-labelledby="m-title">
  <div class="m-head"><span id="m-icon"></span><h2 id="m-title"></h2>
    <button type="button" class="x" id="m-close" aria-label="Cerrar"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18"/></svg></button></div>
  <div class="m-body" id="m-body"></div>
</dialog>

<script>
const D = __DATA__;
const css = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
const H = __HISTORY__;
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
const info = tip => `<span class="info" tabindex="0" role="note" aria-label="${esc(tip)}" data-tip="${esc(tip)}">` +
  '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 11v5.5M12 7.6v.2"/></svg></span>';
const num = (x, d = 1) => x.toLocaleString("es-CR", {maximumFractionDigits: d});
function fmt(x, unit) {
  if (x == null) return "—";
  if (unit === "USD") return "US$ " + x.toLocaleString("es-CR", {minimumFractionDigits: 2, maximumFractionDigits: 2});
  if (unit === "%") return Math.round(x) + "%";
  if (unit === "veces") { const n = Math.round(x); return n === 0 ? "Ninguno" : n === 1 ? "1 vez" : num(n, 0) + " veces"; }
  if (unit === "min") { const all = Math.round(x * 60), m = Math.floor(all / 60), s = all % 60;
    const r = Math.round(x), h = Math.floor(r / 60), left = r % 60;      // an hour or more reads as hours
    return !m ? `${s} s` : s && m < 10 ? `${m} min ${s} s` : h ? (left ? `${h} h ${left} min` : `${h} h`) : `${r} min`; }
  if (x < 0.001) return num(Math.round(x * 1e6), 0);
  if (x < 1) return num(Math.round(x * 1000), 0) + " K";
  return num(x, x < 10 ? 2 : 1) + " M";
}
const NOTE = {costo: "Dinero del plan de Claude", tiempo: "Horas reales de trabajo, sin esperas", consumo: "Tokens leídos y escritos",
  dobles: "Documentos rehechos", tropiezos: "Documentos con errores y fallas", primera: "Aprobado sin pedir cambios"};
const KIND_NOTE = "El costo de cada tipo es una estimación: procesar el contexto cuesta la décima parte de la entrada nueva, y escribir cuesta cinco veces más.";
const EFFORT = {low: "bajo", medium: "medio", high: "alto", xhigh: "muy alto", max: "máximo"};
function change(now, old, more) {
  if (now == null || old == null) return null;
  if (Math.abs(now - old) < 1e-9) return {cls: "", text: "igual"};
  const good = (now > old) === more;
  const amount = old === 0 ? (more ? "+" : "") + num(Math.abs(now - old), 1) : Math.round(Math.abs(now - old) / old * 100) + "%";
  return {cls: good ? "good" : "bad", good, up: now > old, amount,
    text: `${now > old ? "▲ Subió" : "▼ Bajó"} ${amount}: ${good ? "mejor" : "peor"}`};
}
// Every version is measured on a real topic of its own, of any size: versions are compared per RA, not per topic.
const same = () => true;
const V = D ? D.versions : [], M = D ? D.measures : [], KINDS = D ? D.kinds : [];
const POOL = V;
const cur = POOL[POOL.length - 1];
const prevAny = POOL.length > 1 ? POOL[POOL.length - 2] : null;
const prev = cur ? [...POOL.slice(0, -1)].reverse().find(v => same(v, cur)) || null : null;
const vname = v => v.version;
const la = (v, pre = "", post = "") => `la ${pre}${vname(v)}${post}`;
const La = v => { const t = la(v); return t[0].toUpperCase() + t.slice(1); };
// The figures of a version for the chosen N; the RAs it did not measure take its own average per RA.
const at = v => compose(v, N);
// The selector stops at the RAs the latest version measured: the comparison is made at its size (creator, 2026-10-28).
const MAXRA = () => cur.ras;
const name = n => D.crew[n] || n, who = n => D.roles[n] || n;      // the skill first, its component below
const SKI = Object.fromEntries(SK.list.map(s => [s.key, s]));
const skIcon = (k, cls = "") => { const s = SKI[k]; if (!s) return "";
  const paint = s.icon.stroke ? `fill="none" stroke="currentColor" stroke-width="${s.icon.stroke}" stroke-linecap="round"` : 'fill="currentColor"';
  return `<svg class="${cls}" viewBox="${s.icon.box}" aria-hidden="true"><path ${paint} d="${s.icon.d}"/></svg>`; };
const modelText = s => {
  const ms = Object.entries((s && s.models) || {}).sort((a, b) => b[1] - a[1]).map(([m]) => { const x = /claude-([a-z]+)-(\d+)-(\d+)/.exec(m);
    return x ? x[1][0].toUpperCase() + x[1].slice(1) + " " + x[2] + "." + x[3] : m; });
  const es = Object.entries((s && s.efforts) || {}).sort((a, b) => b[1] - a[1]).map(([e]) => EFFORT[e] || e);
  if (!ms.length) return null;
  return [...new Set(ms)].join(" + ") + (es.length ? ` · esfuerzo ${es.join(" y ")}` : "");
};

// ---- the figures for N learning outcomes: the arranque, the first N RAs measured and the cierre
const KEYS = ["consumo", "tiempo", "dobles", "tropiezos", "rechazos", "fallas", "sobrantes", "costo",
  "t_releido", "t_guardado", "t_entrada", "t_salida", "c_releido", "c_guardado", "c_entrada", "c_salida"];
function compose(v, n) {
  n = Math.max(1, n);
  const P = v.parts, many = P.ras.length, share = many && n < many ? n / many : 1, skills = {};
  const add = (part, w) => { for (const [nm, f] of Object.entries(part)) { const s = skills[nm] || (skills[nm] = {});
    for (const k of KEYS) s[k] = (s[k] || 0) + (f[k] || 0) * w; } };
  add(P.arranque, 1); P.ras.slice(0, n).forEach(p => add(p, 1)); add(P.cierre, share);
  if (many && n > many) P.ras.forEach(p => add(p, (n - many) / many));     // each RA not measured: the version's average RA
  for (const [nm, m] of Object.entries(v.meta)) {
    const s = skills[nm] || (skills[nm] = Object.fromEntries(KEYS.map(k => [k, 0])));
    Object.assign(s, {models: m.models, efforts: m.efforts, thinking: m.thinking, primera: m.primera, tuyos: m.tuyos,
      a_mano: m.a_mano});
    s.dobles += m.tuyos || 0;          // a document the user asked to change is repeated work too; his hand edits are not
  }
  const sum = k => Object.values(skills).reduce((t, s) => t + (s[k] || 0), 0);
  const tipos = {contexto: {tokens: sum("t_releido"), costo: sum("c_releido")},
    entrada: {tokens: sum("t_guardado") + sum("t_entrada"), costo: sum("c_guardado") + sum("c_entrada")},
    salida: {tokens: sum("t_salida"), costo: sum("c_salida")}};
  return {version: v.version, scenarios: v.scenarios, work: v.work, ras: v.ras, n, skills, tipos, primera: v.primera,
    estimated: share < 1 && Object.keys(P.cierre).length > 0, extrapolated: many > 0 && n > many, legacy: v.legacy,
    // «Tiempo» is the real hours: the clock time something worked, not the sum of parallel subagents
    costo: sum("costo"), tiempo: P.wall.arranque + P.wall.ras.slice(0, n).reduce((t, x) => t + x, 0) + P.wall.cierre * share +
      (many && n > many ? P.wall.ras.reduce((t, x) => t + x, 0) * (n - many) / many : 0), consumo: sum("consumo"), dobles: sum("dobles"), tropiezos: sum("tropiezos"),
    releido: tipos.contexto.tokens, nuevo: tipos.entrada.tokens + tipos.salida.tokens};
}
let N = cur ? cur.ras : 1;
const W = () => compose(cur, N);

// ---- live numbers: a figure that changes counts to its new value; bars and slices slide
const nv = (x, unit, lower = false) => { const t = x == null ? "—" : fmt(x, unit);
  return `<span class="n" data-v="${x == null ? "" : x}" data-u="${unit}"${lower ? " data-l" : ""}>${lower ? t.toLowerCase() : t}</span>`; };
const shown = (el, x) => { const t = fmt(x, el.dataset.u); return el.hasAttribute("data-l") ? t.toLowerCase() : t; };
const anims = new Map(); let raf = 0;
function tween(el, from, to) {
  if (reduce.matches || !isFinite(from) || !isFinite(to) || from === to) { anims.delete(el); el.textContent = isFinite(to) ? shown(el, to) : "—"; return; }
  anims.set(el, {from, to, t0: performance.now()});
  if (!raf) raf = requestAnimationFrame(step);
}
function step(now) {
  for (const [el, a] of anims) { const p = Math.min(1, (now - a.t0) / 360), e = 1 - Math.pow(1 - p, 3);
    el.textContent = shown(el, a.from + (a.to - a.from) * e); if (p >= 1) anims.delete(el); }
  raf = anims.size ? requestAnimationFrame(step) : 0;
}
function syncAttrs(a, b) {
  for (const at of [...b.attributes]) if (a.getAttribute(at.name) !== at.value) a.setAttribute(at.name, at.value);
  for (const at of [...a.attributes]) if (!b.hasAttribute(at.name)) a.removeAttribute(at.name);
}
function morph(a, b) {       // bring the live tree a to the new tree b, keeping the nodes so they can move
  if (a.nodeType === 3 || a.nodeType === 8) { if (a.nodeValue !== b.nodeValue) a.nodeValue = b.nodeValue; return; }
  if (a.tagName === "CANVAS") return;
  if (a.classList.contains("n")) { const from = parseFloat(a.dataset.v), to = parseFloat(b.dataset.v); syncAttrs(a, b); tween(a, from, to); return; }
  syncAttrs(a, b);
  const ac = [...a.childNodes], bc = [...b.childNodes];
  const keyed = bc.length && [...ac, ...bc].every(n => n.nodeType === 1 && n.dataset.key);
  if (keyed) {
    const old = new Map(ac.map(n => [n.dataset.key, n]));
    bc.forEach((n, i) => { const o = old.get(n.dataset.key); let use = n;
      if (o && o.tagName === n.tagName) { morph(o, n); old.delete(n.dataset.key); use = o; }
      if (a.childNodes[i] !== use) a.insertBefore(use, a.childNodes[i] || null); });
    old.forEach(o => o.remove());
    return;
  }
  if (ac.length === bc.length && ac.every((n, i) => n.nodeName === bc[i].nodeName)) { ac.forEach((n, i) => morph(n, bc[i])); return; }
  a.replaceChildren(...bc);
}
function put(el, html) {
  if (!el.dataset.drawn) { el.innerHTML = html; el.dataset.drawn = "1"; return; }
  const t = document.createElement(el.tagName); t.innerHTML = html; t.dataset.drawn = "1";
  for (const at of [...el.attributes]) if (!t.hasAttribute(at.name)) t.setAttribute(at.name, at.value);
  morph(el, t);
}

// ---- the RA selector: one state for every screen, from 1 to the RAs really measured
function setN(n) { N = Math.max(1, Math.min(MAXRA(), n)); syncScales(); home(); if (built) compare(); }
function syncScales() {
  const w = W();
  document.querySelectorAll("[data-scale]").forEach(box => {
    box.querySelector("output").textContent = N;
    box.querySelector("[data-less]").disabled = N <= 1;
    box.querySelector("[data-more]").disabled = N >= MAXRA();
    const est = box.querySelector(".est"), m = cur.ras;
    est.classList.toggle("on", w.estimated || w.legacy || w.extrapolated);
    est.textContent = w.legacy ? `Estimado: esta medición no separó cada RA, así que se reparte por igual entre los ${m}.` :
      N === m ? (m === 1 ? "Medido de verdad sobre 1 RA." : `Medido de verdad: el arranque, los ${m} RA y el cierre.`) :
      N < m ? `Medidos el arranque y del RA1 al RA${N}. El cierre es estimado: su parte para ${N} de los ${m} RA.` :
      `${N === m + 1 ? `RA${N}` : `Del RA${m + 1} al RA${N}`}: estimado (promedio por RA).`;
    box.querySelector(".est-info").innerHTML = w.extrapolated ? info(`Esta versión midió ${m === 1 ? "1 RA" : m + " RA"}. Cada RA más se calcula con su promedio por RA: ` +
      "la suma de los RA medidos entre cuántos midió. El arranque y el cierre se cuentan una vez.") : "";
  });
  document.querySelectorAll(".rasn").forEach(e => e.textContent = N === 1 ? "1 RA" : `${N} RA`);
}
function scales() {
  document.querySelectorAll("[data-scale]").forEach((box, i) => {
    box.hidden = false;
    box.innerHTML = `<label for="ras-${i}">¿Cuántos RA tiene el tema?</label>` +
      `<span class="stepper"><button type="button" data-less aria-label="Un RA menos"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12h14"/></svg></button>` +
      `<output id="ras-${i}" aria-live="polite"></output><button type="button" data-more aria-label="Un RA más"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12h14M12 5v14"/></svg></button></span>` +
      `<span class="est"></span><span class="est-info"></span>`;
    box.querySelector("[data-less]").onclick = () => setN(N - 1);
    box.querySelector("[data-more]").onclick = () => setN(N + 1);
  });
  syncScales();
}

// ---- views
const VIEWS = {"#version": "home", "#comparar": "compare", "#versiones": "history", "#skills": "crewview"};
function show() {
  const v = VIEWS[location.hash] || "home";
  for (const id of Object.values(VIEWS)) document.getElementById(id).hidden = id !== v;
  document.querySelectorAll(".tabs a").forEach(a => a.dataset.view === v ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current"));
  hideTip();
  if (v === "compare") compare();
  title();
  menu(false);
}
const menuBtn = document.querySelector(".menu-btn");
function menu(open) {
  menuBtn.setAttribute("aria-expanded", open);
  document.getElementById("tabs").classList.toggle("open", open);
}
menuBtn.addEventListener("click", () => menu(menuBtn.getAttribute("aria-expanded") !== "true"));
// the header shows the current view's title; the view keeps its own h1 for screen readers
function title() {
  const v = VIEWS[location.hash] || "home";
  document.getElementById("ptitle").textContent = document.querySelector(`#${v} h1`).textContent;
  document.getElementById("home-info").hidden = v !== "home";
}
for (const h of document.querySelectorAll(".head h1")) new MutationObserver(title).observe(h, {childList: true, characterData: true, subtree: true});
window.addEventListener("hashchange", show);

// ---- tooltips: one floating label, kept inside the viewport (flipped above when there is no room below)
const tip = document.getElementById("tip");
function showTip(el) {
  tip.textContent = el.dataset.tip;
  (el.closest("dialog") || document.body).appendChild(tip);
  tip.hidden = false; tip.classList.remove("on");
  const r = el.getBoundingClientRect(), w = tip.offsetWidth, h = tip.offsetHeight, m = 8;
  const vw = document.documentElement.clientWidth, vh = window.innerHeight;
  let x = Math.min(Math.max(m, r.left + r.width / 2 - w / 2), vw - m - w), y = r.bottom + 8;
  if (y + h > vh - m) y = Math.max(m, r.top - 8 - h);
  tip.style.left = x + "px"; tip.style.top = y + "px";
  requestAnimationFrame(() => tip.classList.add("on"));
}
function hideTip() { tip.classList.remove("on"); tip.hidden = true; }
document.addEventListener("mouseover", e => { const i = e.target.closest && e.target.closest(".info"); if (i) showTip(i); });
document.addEventListener("mouseout", e => { const i = e.target.closest && e.target.closest(".info"); if (i && !i.contains(e.relatedTarget)) hideTip(); });
document.addEventListener("focusin", e => { const i = e.target.closest && e.target.closest(".info"); if (i) showTip(i); else hideTip(); });
document.addEventListener("click", e => { const i = e.target.closest && e.target.closest(".info"); if (i) showTip(i); });
window.addEventListener("scroll", hideTip, {passive: true});
window.addEventListener("resize", hideTip);

// ---- the detail modal: the same figures, all of them, and every version below
const modal = document.getElementById("modal");
let opener = null;
function openModal(title, iconHTML, body) {
  hideTip();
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
  hideTip();
  const done = () => { modal.classList.remove("closing"); modal.close(); if (opener) opener.focus(); };
  if (reduce.matches) return done();
  modal.classList.add("closing");
  setTimeout(done, 160);
}
document.getElementById("m-close").onclick = closeModal;
modal.addEventListener("cancel", e => { e.preventDefault(); closeModal(); });
modal.addEventListener("click", e => { if (e.target === modal) closeModal(); });       // a click on the blurred backdrop
modal.addEventListener("scroll", hideTip, {passive: true});
modal.addEventListener("keydown", e => {                                               // keep the focus inside
  if (e.key !== "Tab") return;
  const f = [...modal.querySelectorAll('button, [tabindex="0"], a[href]')].filter(x => x.offsetParent !== null);
  if (!f.length) return;
  const first = f[0], last = f[f.length - 1];
  if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
  else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
});
function opens(container, selector, open) {
  container.addEventListener("click", e => { const el = e.target.closest(selector); if (el && !e.target.closest(".info")) open(el); });
  container.addEventListener("keydown", e => { const el = e.target.closest(selector);
    if (el && e.target === el && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); open(el); } });
}
// The versions that measured the same work, current first, each at the chosen number of RA.
function versionTable(cols) {
  const others = POOL.filter(v => v !== cur && same(v, cur)).reverse();
  const rows = [cur, ...others].map(v => { const w = at(v);
    return `<tr class="${v === cur ? "now" : ""}"><td>${vname(v)}${v === cur ? " (actual)" : ""}</td>` +
      cols.map(c => { const x = w ? c.get(w) : null; return `<td>${x == null ? "—" : nv(x, c.unit)}</td>`; }).join("") + "</tr>"; }).join("");
  return `<h3>En cada versión, para <span class="rasn">${N === 1 ? "1 RA" : N + " RA"}</span></h3><div class="tablewrap"><table class="vt"><thead><tr><th>Versión</th>` +
    cols.map(c => `<th>${c.label}</th>`).join("") + `</tr></thead><tbody>${rows}</tbody></table></div>` +
    (others.length ? "" : `<p class="note">Es la primera versión medida sobre este trabajo: las siguientes se suman a esta tabla.</p>`);
}
const sumSkills = (w, k) => Object.values(w.skills).reduce((t, s) => t + (s[k] || 0), 0);

// ---- home: the current version, alone
const rank = (w, k) => Object.entries(w.skills).sort((a, b) => (b[1][k] || 0) - (a[1][k] || 0));
function bars(w, k, unit, limit = 0) {
  let rows = rank(w, k); const max = (rows.length && rows[0][1][k]) || 1;
  if (limit) rows = rows.filter(([, s]) => s[k] > 1e-9).slice(0, limit);     // a card shows the top ones; the modal, every skill with its 0
  return `<div class="bars">${rows.map(([n, s], i) => `<div class="bl${i === 0 ? " top" : ""}" data-key="${n}"><div class="bl-top"><span>${name(n)}${limit ? "" : `<small>${who(n)}</small>`}</span>` +
    `<b>${nv(s[k] || 0, unit)}</b></div><span class="tr"><i style="--w:${s[k] > 1e-9 ? Math.max(s[k] / max * 100, 2) : 0}%"></i></span></div>`).join("")}</div>`;
}
function hidden(w, k, limit = 5) { const n = rank(w, k).filter(([, s]) => s[k] > 1e-9).length - limit; return n > 0 ? `y ${n} más` : ""; }
function donut(w, limit = 0) {
  const rows = rank(w, "costo").filter(([, s]) => s.costo > 1e-9), sum = rows.reduce((t, [, s]) => t + s.costo, 0) || 1;
  let off = 0; const R = 60, C = 2 * Math.PI * R;
  const arcs = rows.map(([n, s], i) => { const fr = s.costo / sum, d = `<circle class="seg" data-key="${n}" data-i="${i}" cx="75" cy="75" r="${R}" fill="none" stroke="var(--rank-${Math.min(i, 5)})" stroke-width="24" ` +
    `style="stroke-dasharray:${Math.max(fr * C - 2, 0.5).toFixed(2)} ${C.toFixed(2)};stroke-dashoffset:${(-off * C).toFixed(2)}" transform="rotate(-90 75 75)"><title>${name(n)}: ${Math.round(fr * 100)}%</title></circle>`; off += fr; return d; }).join("");
  const keyRows = limit ? rows.slice(0, limit) : rank(w, "costo");
  const top = rows.length ? rows[0][1].costo / sum * 100 : 0;
  return `<div class="donut-wrap"><svg class="donut" viewBox="0 0 150 150" role="img" aria-label="Parte del costo de cada skill"><g data-key="arcs">${arcs}</g>` +
    `<text x="75" y="84" text-anchor="middle" font-size="28" font-family="Dela Gothic One" fill="var(--red)">${nv(top, "%").replace(/^<span/, "<tspan").replace(/<\/span>$/, "</tspan>")}</text></svg>` +
    `<ul class="key">${keyRows.map(([n, s], i) => `<li data-key="${n}" data-i="${i}" class="${i === 0 ? "top" : ""}"><i class="sw" style="background:var(--rank-${Math.min(i, 5)})"></i>` +
    `<span class="kn">${name(n)}</span><span class="dots"></span><b>${nv(s.costo || 0, "USD")}</b></li>`).join("")}</ul></div>`;
}
function hoverKeys(root) {     // a donut slice and its row light up together
  root.querySelectorAll(".donut-wrap").forEach(wr => {
    if (wr.dataset.hover) return; wr.dataset.hover = "1";
    const on = i => { wr.querySelector(".donut").classList.toggle("hl", i != null); wr.querySelectorAll("[data-i]").forEach(e => e.classList.toggle("on", e.dataset.i === i)); };
    for (const [a, i] of [["mouseover", true], ["focusin", true], ["mouseout", false], ["focusout", false]])
      wr.addEventListener(a, e => { const el = e.target.closest("[data-i]"); if (el) on(i ? el.dataset.i : null); });
  });
}
function kindsList(w, field, unit) {
  const total = KINDS.reduce((t, k) => t + w.tipos[k.key][field], 0) || 1;
  const order = [...KINDS].sort((a, b) => w.tipos[b.key][field] - w.tipos[a.key][field]);
  const shade = Object.fromEntries(order.map((k, i) => [k.key, i]));
  const val = x => unit === "M" ? x / 1e6 : x;
  return `<div class="split" role="img" aria-label="Parte de cada tipo de token">${KINDS.map(k => `<i class="${k.key === "contexto" ? "hatch" : ""}" style="flex-grow:${(w.tipos[k.key][field] / total).toFixed(4)};background-color:var(--rank-${Math.min(shade[k.key] * 2, 5)})"></i>`).join("")}</div>` +
    `<ul class="kinds">${KINDS.map(k => `<li class="${shade[k.key] === 0 ? "top" : ""}"><i class="sw" style="background-color:var(--rank-${Math.min(shade[k.key] * 2, 5)})"></i><span class="kn">${k.name}</span>${info(k.explain)}` +
    `<b>${nv(val(w.tipos[k.key][field]), unit)}<small>${nv(w.tipos[k.key][field] / total * 100, "%")}</small></b></li>`).join("")}</ul>`;
}
function none(title, text) { return `<p class="none"><b>${title}</b>${text}</p>`; }
function why(w, k) {
  // Repeated work: rebuilt after a validator rejected it, or sent back by the user (the verdicts), kept apart.
  const total = key => key === "validador" ? sumSkills(w, "dobles") - sumSkills(w, "tuyos") : sumSkills(w, key);
  const parts = k === "dobles" ? [["validador", "rehechos porque un validador los rechazó"], ["tuyos", "rechazados por el usuario"]]
    : [["rechazos", "con errores según un validador"], ["fallas", "scripts que fallaron"], ["sobrantes", "repetidos sin necesidad"]];
  const said = parts.filter(([key]) => Math.round(total(key))).map(([key, text]) => `${nv(total(key), "veces", true)} ${text}`);
  const hand = k === "dobles" ? Math.round(sumSkills(w, "a_mano")) : 0;
  return (said.length ? `<p class="cap">${said.join(", ")}.</p>` : "") +
    (hand ? `<p class="cap">Aparte, ${nv(hand, "veces", true)} el usuario arregló un documento a mano: eso no cuenta como trabajo repetido.</p>` : "");
}
function waffle(w) {
  // Who rejected what was redone: 100 squares, each 1% (the user's share in red, the validators' in ink).
  const user = sumSkills(w, "tuyos"), checks = Math.max(sumSkills(w, "dobles") - user, 0), all = user + checks || 1;
  const red = Math.round(user / all * 100);
  return `<div class="waffle" role="img" aria-label="${red}% rechazado por el usuario, ${100 - red}% por un validador">` +
    Array.from({length: 100}, (_, i) => `<i class="${i < red ? "u" : ""}"></i>`).join("") + `</div>` +
    `<ul class="kinds"><li class="${user >= checks ? "top" : ""}"><i class="sw" style="background-color:var(--red)"></i><span class="kn">El usuario</span>` +
    `<b>${nv(user, "veces", true)}<small>${nv(user / all * 100, "%")}</small></b></li>` +
    `<li class="${checks > user ? "top" : ""}"><i class="sw" style="background-color:var(--ink)"></i><span class="kn">Un validador</span>` +
    `<b>${nv(checks, "veces", true)}<small>${nv(checks / all * 100, "%")}</small></b></li></ul>`;
}
const kindCols = (field, unit) => KINDS.map(k => ({label: k.name, unit, get: w => unit === "M" ? w.tipos[k.key][field] / 1e6 : w.tipos[k.key][field]}));
const skillCol = (label, k, unit) => [{label, unit, get: w => w[k]}];
const ticks = w => { const reviewed = Object.entries(w.skills).filter(([, s]) => s.primera != null).sort(([, a], [, b]) => b.primera - a.primera);   // first-try ones on top
  return reviewed.length ? `<ul class="ticks">${reviewed.map(([n, s]) => `<li><span>${name(n)}</span><b class="${s.primera ? "" : "no"}">${s.primera ? "A la primera" : "Pidió cambios"}</b></li>`).join("")}</ul>`
    : none("Falta revisión", "El usuario todavía no revisó los documentos de esta versión."); };
const NO_ERRORS = ["Ningún error", "Ningún validador encontró problemas y ningún script falló."];
const NO_REDO = ["Nada se rehízo", "Ningún documento tuvo que hacerse de nuevo."];
const CARDS = [
  {ic: "costo", q: "¿En qué skill se fue el dinero?", tip: "Costo estimado de cada skill: el costo de la prueba repartido según los tokens que usó cada una y el precio de cada tipo de token.",
   body: w => donut(w, 5), full: w => donut(w), more: w => hidden(w, "costo"), cols: skillCol("Costo", "costo", "USD")},
  {ic: "costo", q: "¿Qué tipo de token costó más?", tip: "Cuánto costó cada tipo de token. " + KIND_NOTE,
   body: w => kindsList(w, "costo", "USD"), full: w => kindsList(w, "costo", "USD"), cols: kindCols("costo", "USD")},
  {ic: "tiempo", q: "¿En qué skill se fue el tiempo?", tip: "Minutos de trabajo de cada skill, sin contar lo que tarda el docente en responder.",
   body: w => bars(w, "tiempo", "min", 5), full: w => bars(w, "tiempo", "min"), more: w => hidden(w, "tiempo"), cols: skillCol("Tiempo", "tiempo", "min")},
  {ic: "tropiezos", q: "¿Dónde se tropezó?", tip: "Documentos con errores que encontró un validador, scripts que fallaron y trabajo que se hizo otra vez sin necesidad.",
   body: w => Math.round(w.tropiezos) ? bars(w, "tropiezos", "veces", 5) : none(...NO_ERRORS),
   full: w => Math.round(w.tropiezos) ? bars(w, "tropiezos", "veces") + why(w, "tropiezos") : none(...NO_ERRORS),
   more: w => hidden(w, "tropiezos"), cols: skillCol("Errores", "tropiezos", "veces")},
  {ic: "consumo", q: "¿Qué skill procesó más tokens?", tip: "Todo el texto que procesó cada skill, en tokens: contexto, entrada y salida.",
   body: w => bars(w, "consumo", "M", 5), full: w => bars(w, "consumo", "M"), more: w => hidden(w, "consumo"), cols: skillCol("Tokens", "consumo", "M")},
  {ic: "consumo", q: "¿Cómo se repartieron los tokens?", tip: "Los tokens de cada tipo: contexto, entrada y salida. El contexto suele ser casi todo, porque se vuelve a procesar en cada respuesta.",
   body: w => kindsList(w, "tokens", "M"), full: w => kindsList(w, "tokens", "M"), cols: kindCols("tokens", "M")},
  {ic: "dobles", q: "¿Dónde repitió trabajo?", tip: "Documentos que se rehicieron porque un validador los rechazó antes de entregarlos, o porque los rechazó el usuario.",
   body: w => Math.round(w.dobles) ? bars(w, "dobles", "veces", 3) + waffle(w) : none(...NO_REDO),
   full: w => Math.round(w.dobles) ? bars(w, "dobles", "veces") + waffle(w) : none(...NO_REDO),
   more: w => hidden(w, "dobles"), cols: skillCol("Trabajo repetido", "dobles", "veces")},
  {ic: "primera", q: "¿Dónde salió a la primera?", tip: "Según la revisión que el usuario hace de cada documento.",
   body: ticks, full: ticks, cols: [{label: "A la primera", unit: "%", get: w => w.primera}]},
];

function home() {
  if (!cur) {
    // Nothing measured yet: the same layout, each tile, card and row empty, saying what it will show
    document.getElementById("h-home").textContent = "Sin mediciones";
    document.getElementById("lead").textContent = "Aparecen aquí después de medir la primera versión del plugin con gentle-ai. " +
      "Mientras tanto, cada tarjeta muestra la pregunta que va a responder.";
    document.getElementById("checks").hidden = true;
    document.getElementById("tiles").innerHTML = M.map(m => `<div class="tile pending empty">${icon(m.key)}<div>` +
      `<span class="tq">${m.q}</span><span class="sk sk-v" aria-hidden="true"></span><span class="tn">Sin medir todavía</span></div></div>`).join("");
    document.getElementById("detail").innerHTML = CARDS.map((c, i) => `<div class="card empty"><div class="card-h">${icon(c.ic, "ic sm")}` +
      `<h2>${c.q}</h2></div><div class="card-b"><div class="sk-bars" aria-hidden="true">${[78, 54, 36, 22].map(x => `<span class="sk sk-bar" style="width:${x - (i % 3) * 6}%"></span>`).join("")}</div></div>` +
      `<p class="cap sk-note">Se llena con la primera medición.</p></div>`).join("");
    document.getElementById("crew").innerHTML = "<thead><tr><th>Integrante</th><th class='model'>Modelo y esfuerzo</th><th>Costo estimado</th>" +
      "<th>Tokens</th><th>Tiempo</th><th>Repitió</th><th>Errores</th></tr></thead><tbody>" +
      SK.list.map(s => `<tr><td><b>${s.name}</b><small>${who(s.key)}</small></td><td class="model">Sin medir</td>` +
        Array.from({length: 5}, () => `<td><span class="sk sk-c" aria-hidden="true"></span></td>`).join("") + "</tr>").join("") + "</tbody>";
    return;
  }
  const w = W(), p = prev ? at(prev) : null;
  put(document.getElementById("tiles"), M.map(m => {
    const raw = w[m.key];
    const c = p ? change(w[m.key], p[m.key], m.more) : null;
    const delta = raw == null ? "Falta revisión" : c ? (c.cls ? `${c.text} que ${la(prev)}` : `Igual que ${la(prev)}`) :
      prevAny ? "Sin versión anterior comparable" : "Primera versión medida";
    return `<div class="tile${raw == null ? " pending" : ""}" role="button" tabindex="0" aria-haspopup="dialog" data-key="${m.key}">${icon(m.key)}<div><span class="tq">${m.q}</span>` +
      `<span class="tv">${raw == null ? "Sin revisar" : nv(raw, m.unit)}</span><span class="tn">${m.key === "consumo" ? `${nv(w.tipos.contexto.tokens / 1e6, "M")} de contexto` : NOTE[m.key]}</span>` +
      `<span class="delta ${c ? c.cls : ""}">${delta}</span></div>${OPEN}</div>`;
  }).join(""));
  put(document.getElementById("detail"), CARDS.map((c, i) => { const more = c.more ? c.more(w) : "";
    return `<div class="card" role="button" tabindex="0" aria-haspopup="dialog" data-key="c${i}"><div class="card-h">${icon(c.ic, "ic sm")}<h2>${c.q}</h2>${info(c.tip)}</div><div class="card-b">${c.body(w)}</div>` +
      `<div class="more"><span>${more ? `Ver todo: ${more}` : "Ver detalle"}</span>${ARROW}</div></div>`; }).join(""));
  hoverKeys(document.getElementById("detail"));
  const top = k => Math.max(...Object.values(w.skills).map(x => x[k] || 0));
  put(document.getElementById("crew"), "<thead><tr><th>Integrante</th><th class='model'>Modelo y esfuerzo</th><th>Costo estimado</th><th>Tokens</th><th>Tiempo</th><th>Repitió</th><th>Errores</th></tr></thead><tbody>" +
    rank(w, "costo").map(([n, s]) => { const hi = k => s[k] > 1e-9 && s[k] === top(k) ? "top" : "";
      return `<tr data-key="${n}"><td><b>${name(n)}</b><small>${who(n)}</small></td><td class="model">${modelText(s) || "—"}</td><td class="${hi("costo")}">${nv(s.costo, "USD")}</td><td class="${hi("consumo")}">${nv(s.consumo, "M")}</td>` +
      `<td class="${hi("tiempo")}">${nv(s.tiempo, "min")}</td><td class="${hi("dobles")}">${Math.round(s.dobles) ? nv(s.dobles, "veces") : "—"}</td>` +
      `<td class="${hi("tropiezos")}">${Math.round(s.tropiezos) ? nv(s.tropiezos, "veces") : "—"}</td></tr>`; }).join("") + "</tbody>");
}
function homeOnce() {
  if (!cur) return home();
  document.getElementById("h-home").textContent = `Versión ${cur.version}`;
  // What to look at: time nothing proves to be work or a wait (not counted) and tasks over 30 minutes (counted)
  const left = cur.sin_clasificar || {minutos: 0, tramos: []}, long = cur.largas || [];
  const checks = document.getElementById("checks");
  checks.innerHTML = (left.tramos.length ? `<p class="cap"><b>Tiempo sin clasificar:</b> ${fmt(left.minutos, "min")} en ` +
      `${left.tramos.length === 1 ? "1 tramo" : left.tramos.length + " tramos"} que nada prueba que sean trabajo ni espera; no se cuentan. ` +
      left.tramos.slice(0, 5).map(t => `${esc(t.transcript)}, de ${esc(t.start)} a ${esc(t.end)}`).join("; ") + ".</p>" : "") +
    long.map(t => `<p class="cap"><b>Tarea de más de 30 minutos:</b> ${fmt(t.minutos, "min")} de ${esc(name(t.component))} ` +
      `en ${esc(t.transcript)}, de ${esc(t.start)} a ${esc(t.end)}. Se cuenta, pero hay que revisarla.</p>`).join("");
  checks.hidden = !checks.innerHTML;
  document.getElementById("lead").innerHTML = (cur.highlight || []).map(x => `<p>${x}</p>`).join("");
  document.getElementById("lead").hidden = !cur.highlight;
  document.getElementById("home-info").innerHTML = info(`Se midió ${cur.work}, con gentle-ai. ` +
    (prev ? `Cada «mejor» o «peor» es contra ${la(prev)}, la versión anterior, cuando midió ese número de RA.` :
     prevAny ? `La versión anterior, ${la(prevAny)}, midió otro trabajo, así que no se compara.` : "Es la primera versión medida: todavía no hay contra qué comparar."));
  document.getElementById("tab-home").textContent = `Versión actual ${vname(cur)}`;
  document.getElementById("foot-ver").textContent = `versión ${vname(cur)}`;
  opens(document.getElementById("tiles"), ".tile", t => {
    const m = M.find(x => x.key === t.dataset.key), w = W(), raw = w[m.key];
    openModal(m.name, icon(m.key, "ic sm"), `<p class="tq">${m.q}</p><p class="m-big">${raw == null ? "Sin revisar" : nv(raw, m.unit)}</p>` +
      `<p class="cap">${m.explain} ${m.more ? "Más alto es mejor." : "Más bajo es mejor."}</p>` + t.querySelector(".delta").outerHTML +
      versionTable([{label: m.name, unit: m.unit, get: x => x[m.key]}]));
  });
  opens(document.getElementById("detail"), ".card", el => { const c = CARDS[+el.dataset.key.slice(1)], w = W();
    openModal(c.q, icon(c.ic, "ic sm"), `<p class="cap">${c.tip}</p>${c.full(w)}${versionTable(c.cols)}`); });
  home();
}

// ---- compare: the last five comparable versions, all together, at the chosen number of RA
let charts = [], built = false, vs = [];
function compare() {
  const body = document.getElementById("c-body"), lead = document.getElementById("c-lead");
  vs = cur ? POOL.filter(v => same(v, cur)).slice(-5) : [];
  const left = cur ? POOL.filter(v => !same(v, cur)).map(vname) : [];
  if (!vs.length) {         // nothing measured yet: one empty chart per measure, saying what it will compare
    lead.textContent = "Todavía no hay versiones medidas. Cada gráfico se llena cuando se mide la primera versión, y compara hasta las últimas cinco.";
    body.innerHTML = `<div class="charts">` + M.map(m => `<div class="card empty"><div class="card-h">${icon(m.key, "ic sm")}<h2>${m.name}</h2></div>` +
      `<span class="sk sk-chart" aria-hidden="true"></span><p class="cap sk-note">${m.q} Sin medir todavía.</p></div>`).join("") + `</div>`;
    built = true; return;
  }
  // Every version at every N: the RAs a version did not measure take its own average per RA.
  const ws = vs.map(v => at(v)), single = vs.length < 2;
  const val = (i, k) => ws[i] ? ws[i][k] : null;
  const b = ws[ws.length - 1], ia = ws.length - 2, a = single ? null : ws[ia], first = ws.find(w => w) || b;
  lead.innerHTML = (single ? `Por ahora hay una sola versión medida: ${la(cur, "<b>", "</b>")} es el punto de partida. ` +
    "Cada versión nueva se suma a estos gráficos, hasta las últimas 5."
    : `Las ${vs.length} últimas versiones. Cada línea sigue una medida; debajo de cada gráfico, una frase dice si mejoró o empeoró.`);
  const better = [], worse = [];
  for (const m of M) { const c = a ? change(b[m.key], a[m.key], m.more) : null; if (c && c.cls) (c.good ? better : worse).push(m.name.toLowerCase()); }
  const list = xs => xs.length ? xs.join(", ") : "nada";
  const ras = `<span class="rasn">${N === 1 ? "1 RA" : N + " RA"}</span>`;
  const verdict = m => {
    const c = a ? change(b[m.key], a[m.key], m.more) : null, cf = change(b[m.key], first[m.key], m.more);
    if (b[m.key] == null) return `${La(cur)} todavía no tiene revisión de calidad.`;
    if (single) return `Punto de partida: ${nv(b[m.key], m.unit, m.unit === "veces")}${m.unit === "%" ? "" : ` para ${ras}`}.`;
    if (!a) return `${La(vs[ia])} no midió ${ras}: no hay contra qué comparar.`;
    return !c ? "Sin dato en la versión anterior." : !c.cls ? `Igual que ${la(vs[ia])}.` :
      `${c.up ? "Subió" : "Bajó"} ${c.amount} contra ${la(vs[ia])}: ${c.good ? "mejoró" : "empeoró"}.` +
      (vs.length > 2 && cf && cf.cls && first !== a ? ` Desde ${la(vs[ws.indexOf(first)])}, ${cf.up ? "subió" : "bajó"} ${cf.amount}.` : "");
  };
  const MEAN = [["costo", "Costo promedio por RA", "USD"], ["tiempo", "Tiempo promedio por RA", "min"], ["consumo", "Tokens promedio por RA", "M"]];
  const row = (label, xs, unit, more) => { const ok = xs.filter(x => x != null), worst = ok.length ? (more ? Math.min(...ok) : Math.max(...ok)) : null;
    return `<tr><td>${label}</td>${xs.map((x, i) => { const last = i === xs.length - 1, prevx = i ? xs[i - 1] : null;
      const arrow = last && prevx != null && x != null && Math.abs(x - prevx) > 1e-9 ? (x > prevx ? "▲ " : "▼ ") : "";
      return `<td class="${last ? "now" : ""}${x != null && x === worst && Math.max(...ok) - Math.min(...ok) > 1e-9 ? " worst" : ""}"><span>${arrow}${nv(x, unit)}</span></td>`; }).join("")}</tr>`; };
  const card = (i, key, title, more, cap, extra = "") => `<div class="card"><div class="card-h">${icon(key, "ic sm")}<h2>${title}</h2>${info(cap)}</div>` +
    `<p class="cap">${more ? "Más alto es mejor." : "Más bajo es mejor."}</p><div class="chart"><canvas id="c-${i}" role="img" aria-label="${title} en cada versión"></canvas></div>${extra}</div>`;
  put(body, (single ? "" : `<div class="summary"><div><b>Mejoró en ${la(cur)}</b><span>${list(better)}</span></div>` +
    `<div><b>Empeoró en ${la(cur)}</b><span>${list(worse)}</span></div></div>`) +
    `<div class="charts">${M.map((m, i) => card(i, m.key, `${m.name}${m.unit === "%" ? "" : ` para ${ras}`}`, m.more, m.explain,
      `<p class="verdict">${verdict(m)}</p>`)).join("")}</div>` +
    `<div class="sec"><h2>Por cada RA</h2><p class="intro">Lo que costó, tardó y procesó en promedio cada RA que midió cada versión, sin el arranque ni el cierre, que pasan una sola vez. Así se comparan versiones que midieron unidades de distinto tamaño.</p></div>` +
    `<div class="charts">${MEAN.map(([k, title], i) => card(M.length + i, k, title, false, "El promedio de los RA medidos de verdad en cada versión: la suma de sus RA entre cuántos midió.")).join("")}</div>` +
    `<div class="block"><h2>Todos los números</h2><p class="intro">Cada medida en las últimas versiones, para ${ras}, y el promedio por RA.</p><div class="tablewrap"><table class="all">` +
    `<thead><tr><th>Medida</th>${vs.map(v => `<th>${vname(v)}</th>`).join("")}</tr></thead><tbody>` +
    M.map(m => row(m.name, vs.map((_, i) => val(i, m.key)), m.unit, m.more)).join("") +
    MEAN.map(([k, title, unit]) => row(title, vs.map(v => v.por_ra[k]), unit, false)).join("") +
    "</tbody></table></div></div>" +
    (left.length ? `<p class="note">No aparecen ${left.join(", ")}: midieron otro trabajo y no se pueden comparar con estas.</p>` : ""));
  const series = [...M.map(m => ({unit: m.unit, ys: () => vs.map((_, i) => val(i, m.key)), perN: m.unit !== "%"})),
    ...MEAN.map(([k, , unit]) => ({unit, ys: () => vs.map(v => v.por_ra[k]), perN: false}))];
  if (built) { charts.forEach(({chart, s}) => { chart.data.datasets[0].data = s.ys(); chart.update(); }); return; }
  built = true;
  const ink = css("--ink"), red = css("--red"), n = vs.length;
  for (const s of series) {
    const el = document.getElementById("c-" + series.indexOf(s));
    const chart = new Chart(el, {type: "line",
      data: {labels: vs.map(vname), datasets: [{data: s.ys(), borderColor: ink, borderWidth: 3, tension: 0, spanGaps: false,
        pointRadius: vs.map((_, i) => i === n - 1 ? 6 : 4), pointBackgroundColor: vs.map((_, i) => i === n - 1 ? red : css("--panel")),
        pointBorderColor: vs.map((_, i) => i === n - 1 ? red : ink), pointBorderWidth: 2.5}]},
      plugins: [{id: "labels", afterDatasetsDraw(ch) { const {ctx} = ch, ys = ch.data.datasets[0].data; ch.getDatasetMeta(0).data.forEach((pt, i) => {
        if (ys[i] == null) return; ctx.save(); ctx.font = `700 12px "Zen Kaku Gothic New", system-ui`; ctx.fillStyle = i === n - 1 ? red : ink; ctx.textAlign = "center";
        ctx.fillText(s.unit === "USD" ? num(ys[i], 2) : s.unit === "%" ? Math.round(ys[i]) + "%" : num(ys[i], ys[i] < 10 ? 1 : 0), pt.x, pt.y - 12); ctx.restore(); }); }}],
      options: {maintainAspectRatio: false, animation: false, layout: {padding: {top: 22, left: 22, right: 22}},
        plugins: {legend: {display: false}, tooltip: {displayColors: false, backgroundColor: ink, titleColor: css("--panel"), bodyColor: css("--panel"),
          callbacks: {title: c => c[0].label, label: c => fmt(c.parsed.y, s.unit) + (s.perN ? ` para ${N} RA` + (N > vs[c.dataIndex].ras ? " · estimado (promedio por RA)" : "") : "")}}},
        scales: {x: {offset: single, grid: {display: false}, border: {color: ink, width: 2}, ticks: {color: css("--ink-2"), font: {weight: 700}}},
          y: {display: false, grace: "20%", beginAtZero: s.unit === "veces"}}}});
    chart.options.animation = reduce.matches ? false : {duration: 360, easing: "easeOutCubic"};   // still on the first draw; moves when the RA change
    charts.push({chart, s});
  }
}

// ---- the crew: one card per skill (what it does, what it creates, who it talks to, the model it ran with); the rest in its detail
// Model and effort, read at a glance: the model's name, four dots with the active level in red, and the effort word once.
const LEVELS = ["low", "medium", "high", "max"];
const LEVEL_OF = {low: 0, medium: 1, high: 2, xhigh: 2, max: 3};
function modelLine(k) {
  const s = cur && cur.meta[k], models = Object.entries((s && s.models) || {}).sort((a, b) => b[1] - a[1]);
  if (!models.length) return `<p class="ml none">Modelo y esfuerzo: sin medir</p>`;
  const label = m => { const x = /claude-([a-z]+)-(\d+)-(\d+)/.exec(m); return x ? x[1][0].toUpperCase() + x[1].slice(1) + " " + x[2] + "." + x[3] : m; };
  const effort = Object.entries(s.efforts || {}).sort((a, b) => b[1] - a[1])[0];
  const on = effort ? LEVEL_OF[effort[0]] : -1, word = effort ? EFFORT[effort[0]] || effort[0] : "sin medir";
  return `<p class="ml"><span class="ml-name">${[...new Set(models.map(([m]) => label(m)))].join(" + ")}</span>` +
    `<span class="ml-dots" role="img" aria-label="Esfuerzo ${word}">${LEVELS.map((_, i) => `<i class="${i <= on ? "on" : ""}${i === on ? " now" : ""}"></i>`).join("")}</span>` +
    `<span class="ml-word">esfuerzo ${word}</span></p>`;
}
function crewView() {
  const links = keys => `<span class="mates">${keys.map(k => `<button type="button" class="mate-link" data-go="${k}">${skIcon(k)}${SKI[k].name}</button>`).join("")}</span>`;
  const plain = keys => `<span class="mates">${keys.map(k => `<span class="mate-link">${skIcon(k)}${SKI[k].name}</span>`).join("")}</span>`;
  const comp = s => s.key === "luffy" ? s.role : "Componente: " + s.role;
  const card = s => `<article class="mate${s.soon ? " soon" : ""}${s.key === "luffy" ? " half" : ""}" id="skill-${s.key}" data-skill="${s.key}" role="button" tabindex="0" aria-haspopup="dialog">` +
    `<div class="mate-h"><span class="badge">${skIcon(s.key)}</span><div><h2 class="disp">${s.name}${s.soon ? '<span class="tag">Próximamente</span>' : ""}</h2>` +
    `<span class="role">${comp(s)}</span></div></div>${OPEN}<p class="does">${s.short}</p>${(s.long || []).map(x => `<p class="does ext">${x}</p>`).join("")}` +
    `<div class="talks"><span class="talks-h">Habla con</span>${links(s.talks)}</div>${modelLine(s.key)}</article>`;
  const ROUTE = [[["luffy"], "Abre el tema con el asistente de inicio."], [["robin"], "Escribe la Antología, un RA a la vez."],
    [["usopp", "brook"], "Después de cada RA aprobado: su cuestionario y su práctica."], [["clover", "nami"], "Con la Antología aprobada: el resumen y la presentación."],
    [["sanji", "zoro"], "Solo si el docente los pide: el proyecto y el examen."], [["franky"], "Al final, el planeamiento con lo que de verdad se hizo."],
    [["chopper", "kuma"], "Siempre a mano: el diagnóstico cuando se pide, y la limpieza después de cada etapa."]];
  const route = `<article class="mate half route-card" aria-labelledby="h-route"><h2 class="route-h" id="h-route">El orden de un trabajo</h2>` +
    `<ol class="route">${ROUTE.map(([ks, t]) => `<li><span class="who">${links(ks)}</span><span class="what">${t}</span></li>`).join("")}</ol></article>`;
  const list = SK.list.map(card);
  list.splice(1, 0, route);
  const box = document.getElementById("mates");
  box.innerHTML = list.join("");
  const go = k => { const el = document.getElementById("skill-" + k);
    el.scrollIntoView({behavior: reduce.matches ? "auto" : "smooth", block: "start"}); el.focus({preventScroll: true}); };
  // The detail: the component as its title, the skill's name in the display face, and everything the card leaves out.
  const detail = el => { const s = SKI[el.dataset.skill];
    openModal(s.role, "", `<div class="m-skill${s.soon ? " soon" : ""}"><span class="badge">${skIcon(s.key)}</span><h3 class="disp">${s.name}${s.soon ? '<span class="tag">Próximamente</span>' : ""}</h3></div>` +
      `${(s.long || [s.does]).map(x => `<p>${x}</p>`).join("")}<div class="talks"><span class="talks-h">Habla con</span>${plain(s.talks)}<p>${s.talks_text}</p></div>` +
      `<p class="m-op"><b>En One Piece.</b> ${s.op}</p>${modelLine(s.key)}`); };
  box.addEventListener("click", e => { const b = e.target.closest("[data-go]"); if (b) { e.stopPropagation(); go(b.dataset.go); return; }
    const el = e.target.closest("[data-skill]"); if (el) detail(el); });
  box.addEventListener("keydown", e => { const el = e.target.closest("[data-skill]");
    if (el && e.target === el && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); detail(el); } });
}

function timeline() {
  const MONTHS = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"];
  const day = d => { const [y, m, n] = d.split("-").map(Number); return `${n} de ${MONTHS[m - 1]} de ${y}`; };
  document.getElementById("timeline").innerHTML = H.length ? H.map((h, i) => `<li class="${i === 0 ? "now" : ""}"><span class="dot" aria-hidden="true"></span>` +
    `<div class="tl-h"><h2 class="disp">${h.version}</h2>${h.date ? `<span class="tl-d">${day(h.date)}</span>` : ""}</div>` +
    h.text.map(x => `<p>${x}</p>`).join("") + `</li>`).join("") :
    `<li class="empty"><span class="dot" aria-hidden="true"></span><div class="tl-h"><h2 class="disp">Primera versión</h2></div>` +
    `<p>Todavía no hay versiones descritas: la primera aparece aquí cuando se publique, con lo que aporta.</p>` +
    `<span class="sk sk-line" aria-hidden="true"></span><span class="sk sk-line short" aria-hidden="true"></span></li>`;
}

if (!VIEWS[location.hash]) history.replaceState(null, "", "#version");
if (cur) scales();
crewView(); timeline();
homeOnce(); show();
</script>
</body>
</html>
"""
