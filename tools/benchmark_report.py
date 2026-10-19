"""The benchmark report: an interactive HTML page (benchmarks/report.html) and a summary in README.md.

Both read benchmarks/results.json (tools/metrics.py). Each run is one scenario measured on one plugin version,
in one mode (clean Claude Code, or with gentle-ai). A version's figures add up its scenarios, so versions are
compared on the same work.
"""
import json
import re
from collections import defaultdict
from pathlib import Path

from metrics import COMPONENTS, version_key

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
# The crew: who does each component.
CREW = {"luffy": "Luffy", "robin": "Robin", "usopp": "Usopp", "brook": "Brook", "sanji": "Sanji", "zoro": "Zoro",
        "nami": "Nami", "franky": "Franky", "chopper": "Chopper", "kuma": "Kuma", "otros": "Otros"}
ROLES = dict(COMPONENTS, otros="Arranque")


def _tokens(c):
    return c["input_tokens"] + c["output_tokens"] + c["cache_read_tokens"] + c["cache_write_tokens"]


# Relative price of each kind of token (Claude's list prices keep these ratios across models): reading the conversation
# again from the cache costs a tenth of new input, and writing costs five times new input.
PRICE_WEIGHT = {"input_tokens": 1.0, "output_tokens": 5.0, "cache_read_tokens": 0.1, "cache_write_tokens": 1.25}


def _price_weight(c):
    return sum(c[k] * w for k, w in PRICE_WEIGHT.items())


def _versions(runs):
    """Every version measured with gentle-ai, in order, with the figures the dashboard draws (per version, per skill)."""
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
            s = v["skills"].setdefault(name, {"consumo": 0.0, "tiempo": 0.0, "dobles": 0, "tropiezos": 0, "peso": 0.0,
                                              "releido": 0, "nuevo": 0, "rechazos": 0, "fallas": 0, "sobrantes": 0,
                                              "tuyos": 0})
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
            v["releido"] += c["cache_read_tokens"]
            v["nuevo"] += c["input_tokens"] + c["output_tokens"] + c["cache_write_tokens"]
    out = []
    for key in sorted(by, key=version_key):
        v = by[key]
        weight = sum(s["peso"] for s in v["skills"].values()) or 1
        v["kinds_cost"] = {k: round(v["costo"] * n * PRICE_WEIGHT[k] / weight, 3) for k, n in v["kinds"].items()}
        first, corrections = v.pop("first", {}), v.pop("corrections", {})
        for n, k in corrections.items():                    # a document you sent back is repeated work too
            s = v["skills"].setdefault(n, {"consumo": 0.0, "tiempo": 0.0, "dobles": 0, "tropiezos": 0, "peso": 0.0,
                                           "releido": 0, "nuevo": 0, "rechazos": 0, "fallas": 0, "sobrantes": 0, "tuyos": 0})
            s["dobles"] += k
            s["tuyos"] += k
        skills = {}
        for n, s in v["skills"].items():
            skills[n] = {k: round(x, 3) for k, x in s.items() if k != "peso"}
            skills[n]["costo"] = round(v["costo"] * s["peso"] / weight, 3)    # estimated: the session's cost shared by price weight
            skills[n]["primera"] = first.get(n)
        verdicts = v.pop("verdicts")
        v.update(
            scenarios=sorted(v["scenarios"]), work=_work(sorted(v["scenarios"])), ras=_ras(v["scenarios"]),
            costo=round(v["costo"], 2), skills=skills,
            tiempo=round(sum(s["tiempo"] for s in skills.values()), 2),
            consumo=round(sum(s["consumo"] for s in skills.values()), 3),
            dobles=sum(s["dobles"] for s in skills.values()), tropiezos=sum(s["tropiezos"] for s in skills.values()),
            primera=round(100 * sum(x["first_try"] for x in verdicts) / len(verdicts)) if verdicts else None)
        out.append(v)
    return out


def _logo():
    return (Path(__file__).resolve().parent.parent / "brand" / "fruta-del-saber.svg").read_text(encoding="utf-8").strip()


def page(runs):
    """The benchmarks dashboard: the current version on its own, and the last five versions side by side."""
    versions = _versions(runs)
    data = None
    if versions:
        data = {"versions": versions, "crew": CREW, "roles": ROLES,
                "measures": [{"key": k, "name": n, "q": q, "unit": u, "more": m, "explain": e}
                             for k, n, q, u, m, e in MEASURES]}
    title = f"Benchmarks de profe-nakama {versions[-1]['version']}" if versions else "Benchmarks de profe-nakama"
    logo = _logo()
    html = PAGE.replace("__TITLE__", title).replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/"))
    for n in range(html.count("__LOGO__")):
        html = html.replace("__LOGO__", logo.replace('id="pn-cut"', f'id="pn-cut{n}"').replace("#pn-cut)", f"#pn-cut{n})"), 1)
    return html


def write_html(runs, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(page(runs), encoding="utf-8")


PAGE = """<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Dela+Gothic+One&family=Zen+Kaku+Gothic+New:wght@400;500;700&display=swap" rel="stylesheet">
<script src="https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.min.js"></script>
<style>
:root {
  --paper: #fbfbf9; --panel: #ffffff; --ink: #141414; --ink-2: #4f4f4c; --ink-3: #8a8a86; --tone: #cfcfcb; --tone-2: #ececE8;
  --red: #d62b1f; --mark-ink: #141414; --mark-paper: #ffffff; color-scheme: light;
}
* { box-sizing: border-box; }
html { -webkit-text-size-adjust: 100%; }
body { margin: 0; background: var(--paper); color: var(--ink); font: 16px/1.6 "Zen Kaku Gothic New", system-ui, sans-serif;
  font-variant-numeric: tabular-nums; }
::selection { background: var(--ink); color: var(--paper); }
.disp { font-family: "Dela Gothic One", system-ui, sans-serif; font-weight: 400; letter-spacing: -.01em; }
.wrap { max-width: 1180px; margin: 0 auto; padding: 0 28px; }
:focus-visible { outline: 3px solid var(--ink); outline-offset: 2px; }
a { color: inherit; }
mark { background: none; color: var(--red); font-weight: 700; }

.bar { display: flex; align-items: center; gap: 12px; padding-top: 22px; padding-bottom: 22px; flex-wrap: wrap; }
.bar .mark { width: 40px; height: 40px; }
.wm { font-size: 20px; }
.tabs { margin-left: auto; display: flex; gap: 4px; flex-wrap: wrap; }
.tabs a { text-decoration: none; padding: 8px 14px; font-weight: 700; font-size: 15px; border: 2.5px solid transparent; }
.tabs a:hover { border-color: var(--ink); }
.tabs a[aria-current="page"] { background: var(--ink); color: var(--paper); border-color: var(--ink); }

.view { padding-bottom: 40px; }
.head { padding: 26px 0 8px; }
h1 { font-size: clamp(2.4rem, 6vw, 4.2rem); line-height: 1; margin: 0 0 12px; }
.lead { font-size: 18px; color: var(--ink-2); margin: 0; max-width: 110ch; }
.lead b { color: var(--ink); }
.scale { display: flex; flex-wrap: wrap; align-items: center; gap: 10px 14px; margin-top: 22px; }
.scale label { font-weight: 700; }
.stepper { display: inline-flex; align-items: center; border: 2.5px solid var(--ink); background: var(--panel); }
.stepper button { width: 38px; height: 36px; border: 0; background: none; color: var(--ink); font-size: 20px; cursor: pointer; }
.stepper button:hover { background: var(--tone-2); } .stepper button:disabled { color: var(--tone); cursor: default; background: none; }
.stepper output { min-width: 38px; text-align: center; font-weight: 700; font-size: 17px; }
.est { color: var(--ink-2); font-size: 14px; } .est.on { font-weight: 700; color: var(--ink); }

.tiles { display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; margin-top: 28px; }
.tile { background: var(--panel); border: 2.5px solid var(--ink); padding: 18px 20px; display: grid; grid-template-columns: 40px 1fr; gap: 4px 16px; }
.tile.pending { border-style: dashed; }
.ic { width: 36px; height: 36px; fill: none; stroke: var(--ink); stroke-width: 1.9; stroke-linecap: round; stroke-linejoin: round; }
.ic.sm { width: 22px; height: 22px; vertical-align: -5px; margin-right: 8px; }
.tq { color: var(--ink-2); font-size: 15px; display: block; }
.tv { font-family: "Dela Gothic One", system-ui, sans-serif; font-size: 34px; line-height: 1.1; display: block; margin: 4px 0 2px; }
.tn { color: var(--ink-3); font-size: 14px; display: block; }
.delta { display: block; font-weight: 700; font-size: 14.5px; margin-top: 8px; color: var(--ink-2); }
.delta.good, .delta.bad { color: var(--ink); }

.insight { font-size: 19px; margin: 34px 0 0; }
.row { display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; margin-top: 20px; }
.card { background: var(--panel); border: 2.5px solid var(--ink); padding: 20px 22px; }
.card h2, .block h2 { font-size: 19px; margin: 0 0 6px; font-weight: 700; font-family: inherit; }
.cap { color: var(--ink-2); font-size: 16px; margin: 0 0 14px; }
.donut-wrap { display: grid; justify-items: center; gap: 14px; }
.donut { width: 150px; height: 150px; }
.legend { list-style: none; margin: 0; padding: 0; display: grid; gap: 8px; font-size: 15.5px; flex: 1; }
.legend li { display: grid; grid-template-columns: 12px 1fr auto; gap: 8px; align-items: center; } .legend b { white-space: nowrap; }
.legend i { width: 12px; height: 12px; display: block; border: 1.5px solid var(--ink); }
.hbars { display: grid; gap: 10px; }
.hb { display: grid; grid-template-columns: 150px 1fr 74px; gap: 10px; align-items: center; font-size: 15.5px; }
.hb span:first-child { line-height: 1.25; } .hb small { display: block; color: var(--ink-3); font-size: 13px; }
.none { font-size: 16px; color: var(--ink-2); margin: 6px 0 0; }
.none b { display: block; font-family: "Dela Gothic One", system-ui, sans-serif; font-weight: 400; font-size: 26px; color: var(--ink); margin-bottom: 4px; }
.ticks { list-style: none; margin: 0; padding: 0; display: grid; gap: 8px; font-size: 15.5px; }
.ticks li { display: flex; justify-content: space-between; gap: 12px; } .ticks b.no { color: var(--red); }
.hb .tr { height: 14px; background: var(--tone-2); } .hb .tr i { display: block; height: 100%; background: var(--tone); }
.hb.top .tr i { background: var(--red); } .hb b { text-align: right; }
.meter { display: flex; gap: 4px; height: 30px; margin-top: 6px; }
.meter b { background: repeating-linear-gradient(45deg, var(--ink) 0 1.5px, transparent 1.5px 6px); border: 2px solid var(--ink); }
.meter i { background: var(--red); border: 2px solid var(--ink); min-width: 12px; }
.ml { display: flex; justify-content: space-between; gap: 12px; font-size: 15px; margin-top: 8px; }

.block { margin-top: 44px; }
table.crew { width: 100%; border-collapse: collapse; background: var(--panel); border: 2.5px solid var(--ink); margin-top: 14px; }
.crew th { text-align: right; font-size: 16px; color: var(--paper); background: var(--ink); font-weight: 700; padding: 12px 16px; }
.crew td { text-align: right; padding: 12px 16px; border-bottom: 1px solid var(--tone); }
.crew tr:last-child td { border-bottom: 0; }
.crew th:first-child, .crew td:first-child { text-align: left; }
.crew td small { display: block; color: var(--red); font-size: 15px; font-weight: 700; }
.crew .warn, .crew .top { color: var(--red); font-weight: 700; }
.all td.now { font-weight: 700; } .all .worst span { color: var(--red); font-weight: 700; }
table.mini { width: 100%; border-collapse: collapse; margin-top: 14px; font-size: 15px; }
.mini th { text-align: right; font-weight: 700; color: var(--ink-2); padding: 0 0 6px; font-size: 14px; } .mini th:first-child, .mini td:first-child { text-align: left; }
.mini td { text-align: right; padding: 5px 0; } .mini td i { display: inline-block; width: 12px; height: 12px; border: 1.5px solid var(--ink); margin-right: 8px; vertical-align: -1px; }
.mini tr.top td { color: var(--red); font-weight: 700; }
.tablewrap { overflow-x: auto; }

.empty { background: var(--panel); border: 2.5px dashed var(--ink); padding: 28px 30px; margin-top: 26px; max-width: 78ch; }
.empty h2 { font-size: 22px; margin: 0 0 8px; }
.empty p { margin: 0 0 10px; color: var(--ink-2); }
.summary { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; margin-top: 26px; }
.summary div { border: 2.5px solid var(--ink); background: var(--panel); padding: 16px 20px; }
.summary b { display: block; font-size: 17px; }
.summary b { color: var(--ink); }
.charts { display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; margin-top: 14px; }
.chart { position: relative; height: 190px; }
.verdict { font-weight: 700; font-size: 14.5px; margin: 10px 0 0; }
.verdict.good, .verdict.bad { color: var(--ink); }
.key { display: flex; flex-wrap: wrap; gap: 6px 18px; font-size: 14px; color: var(--ink-2); margin-top: 14px; }
.key i { display: inline-block; width: 22px; height: 0; border-top: 3px solid; vertical-align: 4px; margin-right: 6px; }
table.all { width: 100%; border-collapse: collapse; background: var(--panel); border: 2.5px solid var(--ink); margin-top: 14px; }
.all th, .all td { padding: 11px 14px; text-align: right; border-bottom: 1px solid var(--tone); }
.all th { background: var(--ink); color: var(--paper); font-size: 16px; font-weight: 700; }
.all th:first-child, .all td:first-child { text-align: left; }
.all .best span { font-weight: 700; color: var(--red); }
.note { color: var(--ink-3); font-size: 14px; margin-top: 12px; }
footer.wrap { margin-top: 72px; padding-top: 0; padding-bottom: 80px; display: flex; align-items: center; justify-content: center; gap: 12px; }
footer .mark { width: 32px; height: 32px; } footer .wm { font-size: 17px; } footer .ver { color: var(--ink-2); font-size: 16px; margin-left: 4px; }

@media (max-width: 980px) { .tiles, .charts { grid-template-columns: repeat(2, 1fr); } .row { grid-template-columns: 1fr; } }
@media (max-width: 620px) {
  .wrap { padding: 0 16px; }
  .tabs { margin-left: 0; width: 100%; }
  .tiles, .charts, .summary { grid-template-columns: 1fr; }
  .tv { font-size: 30px; }
  .donut-wrap { grid-template-columns: 1fr; } .hb { grid-template-columns: 120px 1fr 70px; }
}
</style>
</head>
<body>
<header class="wrap bar">__LOGO__<span class="wm disp">profe-nakama</span>
  <nav class="tabs" aria-label="Vistas">
    <a href="#version" data-view="home" id="tab-home">Versión actual</a><a href="#comparar" data-view="compare">Benchmarks</a>
  </nav>
</header>

<main class="wrap">
  <section class="view" id="home" aria-labelledby="h-home">
    <div class="head"><h1 class="disp" id="h-home">Benchmarks</h1><p class="lead" id="lead"></p>
      <div class="scale" id="scale" hidden>
        <label for="ras">¿Cuántos RA tiene el tema?</label>
        <span class="stepper"><button type="button" id="less" aria-label="Un RA menos">−</button><output id="ras" aria-live="polite"></output><button type="button" id="more" aria-label="Un RA más">+</button></span>
        <span class="est" id="est"></span>
      </div>
    </div>
    <div class="tiles" id="tiles"></div>
    <p class="insight" id="insight"></p>
    <div class="row" id="detail"></div>
    <div class="block"><h2>La tripulación en esta versión</h2><p class="cap">Cada componente lo hace un integrante de la tripulación, una skill del plugin. El costo de cada uno es una estimación según los tokens que usó.</p>
      <div class="tablewrap"><table class="crew" id="crew"></table></div></div>
  </section>

  <section class="view" id="compare" aria-labelledby="h-compare" hidden>
    <div class="head"><h1 class="disp" id="h-compare">Benchmarks</h1><p class="lead" id="c-lead"></p></div>
    <div id="c-body"></div>
  </section>

</main>
<footer class="wrap">__LOGO__<span class="wm disp">profe-nakama</span><span class="ver" id="foot-ver"></span></footer>

<script>
const D = __DATA__;
const css = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
const ICONS = {
  costo: '<circle cx="12" cy="12" r="9.2"/><path d="M9.6 7.4h3.2a2.2 2.2 0 0 1 0 4.4H9.6zM9.6 11.8h3.7a2.3 2.3 0 0 1 0 4.6H9.6zM9.6 7.4v9M11 5.6v1.8M13 5.6v1.8M11 16.4v1.9M13 16.4v1.9"/>',
  tiempo: '<path d="M6.5 3h11M6.5 21h11M7.6 3c0 5.2 8.8 5.6 8.8 9s-8.8 3.8-8.8 9M16.4 3c0 5.2-8.8 5.6-8.8 9s8.8 3.8 8.8 9M9.6 18.6h4.8"/>',
  consumo: '<rect x="3.2" y="9" width="11" height="11.6" rx="1.6"/><path d="M7 5.6h10.4a1.6 1.6 0 0 1 1.6 1.6v10.6M10.6 2.6h8.6a1.6 1.6 0 0 1 1.6 1.6v8.8M6 13h5.4M6 16.4h3.6"/>',
  dobles: '<path d="M19.6 10.4A7.8 7.8 0 0 0 5.5 7.2M4.2 3.6v4.2h4.2M4.4 13.6a7.8 7.8 0 0 0 14.1 3.2M19.8 20.4v-4.2h-4.2"/>',
  tropiezos: '<path d="M12 3.4 21.6 20H2.4z"/><path d="M12.6 8.6 10.8 12.2l2.6 1.2-1.8 3.6"/>',
  primera: '<path d="m12 2.8 2.7 5.6 6.1.8-4.5 4.2 1.1 6.1L12 16.6l-5.4 2.9 1.1-6.1-4.5-4.2 6.1-.8z"/><path d="m9.4 11.6 1.8 1.8 3.6-3.6"/>',
};
const icon = (k, cls = "ic") => `<svg class="${cls}" viewBox="0 0 24 24" aria-hidden="true">${ICONS[k]}</svg>`;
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
const KINDS = [["cache_read_tokens", "Releído"], ["cache_write_tokens", "Guardado para releer"], ["input_tokens", "Leído nuevo"], ["output_tokens", "Escrito por el modelo"]];
const KIND_NOTE = "Releer cuesta la décima parte de leer algo nuevo; escribir cuesta cinco veces más. El costo se reparte con esas proporciones de precio.";
const NOTE = {costo: "Dinero del plan de Claude", tiempo: "Trabajo de Claude, sin las esperas", consumo: "Tokens leídos y escritos",
  dobles: "Documentos rehechos", tropiezos: "Documentos con errores y fallas", primera: "Aprobado sin pedir cambios"};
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
const V = D ? D.versions : [], M = D ? D.measures : [], byKey = Object.fromEntries(M.map(m => [m.key, m]));
const cur = V[V.length - 1];
const prevAny = V.length > 1 ? V[V.length - 2] : null;
const prev = cur ? [...V.slice(0, -1)].reverse().find(v => same(v, cur)) || null : null;

// ---- views
const views = {home: "home", compare: "compare"};
function show() {
  const v = location.hash === "#comparar" ? "compare" : "home";
  for (const id of Object.keys(views)) document.getElementById(id).hidden = id !== v;
  document.querySelectorAll(".tabs a").forEach(a => a.dataset.view === v ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current"));
  if (v === "compare") compare();
}
window.addEventListener("hashchange", show);

// ---- home: the current version, alone
let ras = cur ? cur.ras : 1;
function home() {
  if (!cur) {
    document.getElementById("h-home").textContent = "Todavía no hay mediciones";
    document.getElementById("lead").textContent = "Aparecen acá después de medir la primera versión del plugin con gentle-ai.";
    document.querySelectorAll("#home .row, #home .block, #tiles, #insight").forEach(e => e.hidden = true);
    return;
  }
  const f = ras / cur.ras;
  document.getElementById("h-home").textContent = `Versión ${cur.version}`;
  document.getElementById("lead").innerHTML = `Midió ${cur.work}, con gentle-ai.` +
    (prev ? ` Cada «mejor» o «peor» es contra la <b>${prev.version}</b>, la versión anterior.` :
     prevAny ? ` La versión anterior, la ${prevAny.version}, midió otro trabajo, así que no se compara.` : " Es la primera versión medida: todavía no hay contra qué comparar.");
  document.getElementById("scale").hidden = false;
  document.getElementById("ras").textContent = ras;
  document.getElementById("less").disabled = ras <= 1;
  const est = document.getElementById("est");
  est.classList.toggle("on", ras !== cur.ras);
  est.textContent = ras === cur.ras ? `Medido de verdad sobre ${cur.ras} RA.` : `Estimado para ${ras} RA a partir de lo medido sobre ${cur.ras}. Es una aproximación.`;
  document.getElementById("tiles").innerHTML = M.map(m => {
    const raw = cur[m.key], val = raw == null ? null : PER_RA.includes(m.key) ? raw * f : raw;
    const c = prev ? change(per(cur, m.key), per(prev, m.key), m.more) : null;
    const delta = raw == null ? "Falta revisión" : c ? (c.cls ? `${c.text} que la ${prev.version}` : `Igual que la ${prev.version}`) :
      prevAny ? "Sin versión anterior comparable" : "Primera versión medida";
    return `<div class="tile${raw == null ? " pending" : ""}" title="${m.explain}">${icon(m.key)}<div><span class="tq">${m.q}</span>` +
      `<span class="tv">${raw == null ? "Sin revisar" : fmt(val, m.unit)}</span><span class="tn">${m.key === "consumo" ? `${fmt(cur.nuevo / 1e6 * f, "M")} nuevos, ${fmt(cur.releido / 1e6 * f, "M")} releídos` : NOTE[m.key]}</span>` +
      `<span class="delta ${c ? c.cls : ""}">${delta}</span></div></div>`;
  }).join("");
  const total = cur.releido + cur.nuevo, reread = Math.round(cur.releido / total * 100);
  document.getElementById("insight").innerHTML = `<mark>El ${reread}% de lo que procesó Claude fue volver a leer la conversación</mark>: ` +
    "cada vez que responde, relee todo lo anterior. Por eso conviene que Luffy le pase cada RA a un ayudante que empiece de cero.";
  const name = n => D.crew[n] || n, who = n => D.roles[n] || n;      // the skill first, its component below
  const shades = ["--red", "--ink", "--ink-3", "--tone", "--tone-2"];
  const rank = k => Object.entries(cur.skills).sort((a, b) => (b[1][k] || 0) - (a[1][k] || 0));
  function bars(k, unit) {
    const rows = rank(k).filter(([, s]) => s[k] > 0), max = rows.length ? rows[0][1][k] : 1;
    return `<div class="hbars">${rows.map(([n, s], i) => `<div class="hb${i === 0 ? " top" : ""}"><span>${name(n)}<small>${who(n)}</small></span>` +
      `<span class="tr"><i style="width:${Math.max(s[k] / max * 100, 2)}%"></i></span><b>${fmt(s[k] * f, unit)}</b></div>`).join("")}</div>`;
  }
  function donut() {
    const rows = rank("costo"), sum = rows.reduce((t, [, s]) => t + s.costo, 0) || 1;
    let off = 0; const R = 60, C = 2 * Math.PI * R;
    const arcs = rows.map(([, s], i) => { const fr = s.costo / sum, d = `<circle cx="75" cy="75" r="${R}" fill="none" stroke="var(${shades[Math.min(i, 4)]})" stroke-width="24" ` +
      `stroke-dasharray="${Math.max(fr * C - 2, 0.5)} ${C}" stroke-dashoffset="${-off * C}" transform="rotate(-90 75 75)"/>`; off += fr; return d; }).join("");
    return `<div class="donut-wrap"><svg class="donut" viewBox="0 0 150 150" role="img" aria-label="Parte del costo de cada componente">${arcs}` +
      `<text x="75" y="84" text-anchor="middle" font-size="28" font-family="Dela Gothic One" fill="var(--red)">${Math.round(rows[0][1].costo / sum * 100)}%</text></svg>` +
      `<table class="mini"><tbody>${rows.map(([n, s], i) => `<tr class="${i === 0 ? "top" : ""}"><td><i style="background:var(${shades[Math.min(i, 4)]})"></i>${name(n)}` +
      `</td><td>${fmt(s.costo * f, "USD")}</td></tr>`).join("")}</tbody></table></div>`;
  }
  function none(title, text) { return `<p class="none"><b>${title}</b>${text}</p>`; }
  function why(k) {
    const sum = key => Object.values(cur.skills).reduce((t, s) => t + (s[key] || 0), 0);
    const parts = k === "dobles" ? [["rechazos", "rechazados por un validador"], ["tuyos", "rechazados por el usuario"]]
      : [["rechazos", "con errores según un validador"], ["fallas", "scripts que fallaron"], ["sobrantes", "repetidos sin necesidad"]];
    const said = parts.filter(([key]) => sum(key)).map(([key, text]) => `${fmt(sum(key) * f, "veces").toLowerCase()} ${text}`);
    return said.length ? `<p class="cap" style="margin:14px 0 0">${said.join(", ")}.</p>` : "";
  }
  const reviewed = Object.entries(cur.skills).filter(([, s]) => s.primera != null);
  const cards = {
    costo: ["¿En qué se fue el dinero?", "Costo estimado de crear cada componente.", donut()],
    tiempo: ["¿En qué se fue el tiempo?", "Minutos de trabajo de cada componente.", bars("tiempo", "min")],
    consumo: ["¿En qué se fueron los tokens?", `${reread}% releyendo conversación, ${100 - reread}% texto nuevo (leído o escrito).`,
      `<div class="meter" title="Releído y nuevo"><b style="flex:${reread}"></b><i style="flex:${100 - reread}"></i></div>` +
      `<div class="ml"><span><b>${reread}%</b> releído</span><span><b>${100 - reread}%</b> nuevo</span></div>` +
      `<table class="mini"><thead><tr><th>Tipo de token</th><th>Tokens</th><th>Costo</th></tr></thead><tbody>` +
      KINDS.map(([k, label]) => `<tr><td>${label}</td><td>${fmt(cur.kinds[k] / 1e6 * f, "M")}</td><td>${fmt(cur.kinds_cost[k] * f, "USD")}</td></tr>`).join("") +
      `</tbody></table><p class="cap" style="margin:10px 0 0">${KIND_NOTE}</p><div style="height:14px"></div>${bars("consumo", "M")}`],
    dobles: ["¿Dónde repitió trabajo?", "Documentos que se rehicieron porque un validador los rechazó antes de entregarlos, o porque fue rechazado por el usuario.",
      cur.dobles ? bars("dobles", "veces") + why("dobles") : none("Nada se rehízo", "Ningún documento tuvo que hacerse de nuevo.")],
    tropiezos: ["¿Dónde se tropezó?", "Documentos con errores que encontró un validador, scripts que fallaron y trabajo que se hizo otra vez sin necesidad.",
      cur.tropiezos ? bars("tropiezos", "veces") + why("tropiezos") : none("Ningún error", "Ningún validador encontró problemas y ningún script falló.")],
    primera: ["¿Dónde salió a la primera?", "Según la revisión del usuario de cada documento.",
      reviewed.length ? `<ul class="ticks">${reviewed.map(([n, s]) => `<li><span>${name(n)}</span><b class="${s.primera ? "" : "no"}">${s.primera ? "A la primera" : "Pidió cambios"}</b></li>`).join("")}</ul>`
        : none("Falta revisión", "")],
  };
  document.getElementById("detail").innerHTML = M.map(m => { const [h, cap, body] = cards[m.key];
    return `<div class="card"><h2>${icon(m.key, "ic sm")}${h}</h2><p class="cap">${cap}</p>${body}</div>`; }).join("");
  document.getElementById("crew").innerHTML = "<thead><tr><th>Integrante</th><th>Costo estimado</th><th>Tokens</th><th>Tiempo</th><th>Repitió</th><th>Errores</th></tr></thead><tbody>" +
    rank("costo").map(([n, s]) => { const hi = k => s[k] > 0 && s[k] === Math.max(...Object.values(cur.skills).map(x => x[k] || 0)) ? "top" : "";
      return `<tr><td><b>${name(n)}</b><small>${who(n)}</small></td><td class="${hi("costo")}">${fmt(s.costo * f, "USD")}</td><td class="${hi("consumo")}">${fmt(s.consumo * f, "M")}</td>` +
      `<td class="${hi("tiempo")}">${fmt(s.tiempo * f, "min")}</td><td class="${hi("dobles")}">${s.dobles ? fmt(s.dobles * f, "veces") : "—"}</td>` +
      `<td class="${hi("tropiezos")}">${s.tropiezos ? fmt(s.tropiezos * f, "veces") : "—"}</td></tr>`; }).join("") + "</tbody>";
  document.getElementById("tab-home").textContent = `Versión actual ${cur.version}`;
  document.getElementById("foot-ver").textContent = `versión ${cur.version}`;
}
document.getElementById("less").onclick = () => { ras = Math.max(1, ras - 1); home(); };
document.getElementById("more").onclick = () => { ras = Math.min(20, ras + 1); home(); };

// ---- compare: the last five comparable versions, all together
let charts = [];
function compare() {
  charts.forEach(c => c.destroy()); charts = [];
  const body = document.getElementById("c-body"), lead = document.getElementById("c-lead");
  const vs = cur ? V.filter(v => same(v, cur)).slice(-5) : [];
  const left = cur ? V.filter(v => !same(v, cur)).map(v => v.version) : [];
  if (!vs.length) { body.innerHTML = ""; lead.textContent = "Todavía no hay versiones medidas."; return; }
  const single = vs.length < 2;
  const a = single ? null : vs[vs.length - 2], b = vs[vs.length - 1], first = vs[0];
  lead.innerHTML = `Las ${vs.length} últimas versiones, sobre el mismo trabajo (${cur.work}) y por RA. Cada línea sigue una medida: ` +
    "el punto <b style=\\"color:var(--red)\\">rojo</b> es la versión actual, y debajo de cada gráfico una frase dice si mejoró o empeoró.";
  const better = [], worse = [];
  for (const m of M) { const c = a ? change(per(b, m.key), per(a, m.key), m.more) : null; if (c && c.cls) (c.good ? better : worse).push(m.name.toLowerCase()); }
  const list = xs => xs.length ? xs.join(", ") : "nada";
  if (single) lead.innerHTML = `Por ahora hay una sola versión medida: la <b>${b.version}</b> es el punto de partida. ` +
    "Cada versión nueva se suma a estos gráficos, hasta las últimas 5, con el mismo trabajo y por RA.";
  body.innerHTML = (single ? "" : `<div class="summary"><div class="good"><b>Mejoró en la ${b.version}</b><span>${list(better)}</span></div>` +
    `<div class="bad"><b>Empeoró en la ${b.version}</b><span>${list(worse)}</span></div></div>`) +
    `<div class="charts">${M.map(m => `<div class="card"><h2>${icon(m.key, "ic sm")}${m.name}${PER_RA.includes(m.key) ? " por RA" : ""}</h2>` +
      `<p class="cap">${m.more ? "Más alto es mejor." : "Más bajo es mejor."}</p><div class="chart"><canvas id="c-${m.key}" role="img" aria-label="${m.name} en cada versión"></canvas></div>` +
      `<p class="verdict" id="v-${m.key}"></p></div>`).join("")}</div>` +
    `<div class="block"><h2>Todos los números</h2><p class="cap">Por RA. En negrita, la versión actual; en rojo, el valor más alto de cada medida (en «A la primera», el más bajo).</p><div class="tablewrap"><table class="all">` +
    `<thead><tr><th>Medida</th>${vs.map(v => `<th>${v.version}</th>`).join("")}</tr></thead><tbody>` +
    M.map(m => { const xs = vs.map(v => per(v, m.key)), ok = xs.filter(x => x != null), worst = ok.length ? (m.more ? Math.min(...ok) : Math.max(...ok)) : null;
      return `<tr><td>${m.name}</td>${xs.map((x, i) => { const last = i === xs.length - 1, prevx = i ? xs[i - 1] : null;
        const arrow = last && prevx != null && x != null && x !== prevx ? (x > prevx ? "▲ " : "▼ ") : "";
        return `<td class="${last ? "now" : ""}${x != null && x === worst && ok.length > 1 ? " worst" : ""}"><span>${arrow}${fmt(x, m.unit)}</span></td>`; }).join("")}</tr>`; }).join("") +
    "</tbody></table></div></div>" +
    (left.length ? `<p class="note">No aparecen ${left.join(", ")}: midieron otro trabajo y no se pueden comparar con estas.</p>` : "");
  const ink = css("--ink"), red = css("--red"), grey = css("--tone");
  for (const m of M) {
    const xs = vs.map(v => per(v, m.key));
    const tone = (p0, p1) => { const c = change(p1, p0, m.more); return ink; };
    charts.push(new Chart(document.getElementById(`c-${m.key}`), {type: "line",
      data: {labels: vs.map(v => v.version), datasets: [{data: xs, borderWidth: 3, tension: 0, spanGaps: true,
        pointRadius: xs.map((_, i) => i === xs.length - 1 ? 6 : 4), pointBackgroundColor: xs.map((_, i) => i === xs.length - 1 ? red : css("--panel")),
        pointBorderColor: xs.map((_, i) => i === xs.length - 1 ? red : ink), pointBorderWidth: 2.5,
        segment: {borderColor: c => tone(c.p0.parsed.y, c.p1.parsed.y)}}]},
      plugins: [{id: "labels", afterDatasetsDraw(chart) { const {ctx} = chart; chart.getDatasetMeta(0).data.forEach((pt, i) => {
        if (xs[i] == null) return; ctx.save(); ctx.font = `700 12px "Zen Kaku Gothic New", system-ui`; ctx.fillStyle = i === xs.length - 1 ? red : css("--ink"); ctx.textAlign = "center";
        ctx.fillText(m.unit === "USD" ? num(xs[i], 2) : m.unit === "%" ? Math.round(xs[i]) + "%" : num(xs[i], xs[i] < 10 ? 1 : 0), pt.x, pt.y - 12); ctx.restore(); }); }}],
      options: {maintainAspectRatio: false, animation: false, layout: {padding: {top: 22, left: 8, right: 8}},
        plugins: {legend: {display: false}, tooltip: {displayColors: false, backgroundColor: ink, titleColor: css("--panel"), bodyColor: css("--panel"),
          callbacks: {title: c => "Versión " + c[0].label, label: c => fmt(c.parsed.y, m.unit) + (PER_RA.includes(m.key) ? " por RA" : "")}}},
        scales: {x: {offset: single, grid: {display: false}, border: {color: ink, width: 2}, ticks: {color: css("--ink-2"), font: {weight: 700}}},
          y: {display: false, grace: "20%", beginAtZero: m.unit === "veces"}}}}));
    const c = a ? change(per(b, m.key), per(a, m.key), m.more) : null, cf = change(per(b, m.key), per(first, m.key), m.more);
    const el = document.getElementById(`v-${m.key}`);
    if (per(b, m.key) == null) { el.textContent = `La ${b.version} todavía no tiene revisión de calidad.`; continue; }
    if (single) { const x = per(b, m.key);
      el.textContent = `Punto de partida: ${fmt(x, m.unit).toLowerCase()}${PER_RA.includes(m.key) && x ? " por RA" : ""}.`; continue; }
    el.className = "verdict " + (c ? c.cls : "");
    el.textContent = !c ? "Sin dato en la versión anterior." : !c.cls ? `Igual que la ${a.version}.` :
      `${c.up ? "Subió" : "Bajó"} ${c.amount} contra la ${a.version}: ${c.good ? "mejoró" : "empeoró"}.` +
      (vs.length > 2 && cf && cf.cls ? ` Desde la ${first.version}, ${cf.up ? "subió" : "bajó"} ${cf.amount}.` : "");
  }
}

if (location.hash !== "#version") history.replaceState(null, "", "#version");
home(); show();
</script>
</body>
</html>
"""
