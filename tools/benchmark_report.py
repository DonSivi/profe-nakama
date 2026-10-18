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
    ("dobles", "Dobles procesos", "veces", lambda c: c["duplicates"] + c["regenerated_documents"], False),
    ("reintentos", "Reintentos", "veces", lambda c: c["retries"], False),
    ("errores", "Comandos que fallaron", "veces", lambda c: c["tool_errors"], False),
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
        if run.get("kind") == "real":
            continue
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


def _mode(summary):
    """The README shows what most teachers run: clean Claude Code, when it was measured."""
    modes = {m for v in summary.values() for m in v}
    return "clean" if "clean" in modes or not modes else sorted(modes)[0]


def _fmt(value, unit):
    if value is None:
        return "—"
    if unit.startswith("%"):
        return f"{value:.0f} %"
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
    return f"{'🟢' if better else '🔴'} {'▲' if pct > 0 else '▼'} {abs(pct):.0f} %"


def readme_section(runs):
    summary = summarize(runs)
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
             f"en Claude Code {'sin gentle-ai' if mode == 'clean' else 'con gentle-ai'}. "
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


def _series(summary):
    """Every figure the dashboard draws, per version and mode, in plain units; also per component."""
    out = {}
    for version, modes in summary.items():
        out[version] = {}
        for mode, s in modes.items():
            out[version][mode] = {
                "costo": s["cost"], "tiempo": s["total"]["tiempo"], "dobles": s["total"]["dobles"],
                "tropiezos": s["total"]["errores"] + s["total"]["reintentos"],
                "consumo": round(s["total"]["consumo"] / 1000, 3),            # millions of tokens
                "primera": s["quality"].get("primera"), "ras": _ras(s["scenarios"]),
                "componentes": {n: {"consumo": round(c["consumo"] / 1000, 3), "tiempo": c["tiempo"], "dobles": c["dobles"],
                                    "tropiezos": c["errores"] + c["reintentos"]}
                                for n, c in s["components"].items() if n in COMPONENTS}}
    return out


# The measures, in the creator's words: key, short name, question, unit, whether more is better, what it means.
MEASURES = [
    ("costo", "Costo", "¿Cuánto cuesta?", "USD", False,
     "Lo que gastó la prueba completa del plan de Claude, en dólares."),
    ("tiempo", "Tiempo", "¿Cuánto tarda?", "min", False,
     "Minutos que trabajó Claude, sin contar lo que tarda el docente en responder."),
    ("consumo", "Consumo", "¿Cuánto procesa?", "millones de tokens", False,
     "Todo el texto que Claude leyó y escribió, en millones de tokens (un token es más o menos media palabra). "
     "Es lo que más pesa en el costo."),
    ("dobles", "Repite trabajo", "¿Repite trabajo?", "veces", False,
     "Veces que volvió a hacer algo que ya había salido bien, como generar otra vez el mismo documento."),
    ("tropiezos", "Tropiezos", "¿Se tropieza?", "veces", False,
     "Comandos que fallaron, más las veces que tuvo que reintentarlos."),
    ("primera", "A la primera", "¿Sale a la primera?", "%", True,
     "Componentes que el creador aprobó sin pedir cambios, según su revisión de los documentos."),
]
# The crew: who does each component.
CREW = {"luffy": "Luffy", "robin": "Robin", "usopp": "Usopp", "brook": "Brook", "sanji": "Sanji", "zoro": "Zoro",
        "nami": "Nami", "franky": "Franky", "chopper": "Chopper", "kuma": "Kuma"}


def _real(runs):
    """Real projects the creator built from scratch: every session of the topic, measured whole."""
    out = []
    for run in runs:
        if run.get("kind") != "real":
            continue
        comps = run["components"]
        total = lambda read: round(sum(read(c) for c in comps.values()), 2)
        verdicts = list(run.get("quality", {}).values())
        out.append({"name": run["scenario"], "version": run["version"], "ras": run.get("learning_outcomes") or 1,
                    "costo": round(run["session"].get("cost_usd") or 0.0, 2),
                    "tiempo": total(lambda c: c["active_seconds"] / 60),
                    "consumo": round(total(lambda c: c["input_tokens"] + c["output_tokens"] + c["cache_read_tokens"]
                                           + c["cache_write_tokens"]) / 1e6, 3),
                    "primera": round(100 * sum(v["first_try"] for v in verdicts) / len(verdicts)) if verdicts else None})
    return out


def page(runs):
    """The benchmarks dashboard: every figure explained in words, with interactive charts to explore them."""
    summary = summarize(runs)
    versions = list(summary)
    real = _real(runs)
    data = None
    if summary or real:
        mode = _mode(summary)
        latest = [v for v in versions if mode in summary[v]][-1] if summary else None
        work = {m: _work(summary[latest][m]["scenarios"]) for m in summary[latest]} if latest else {}
        data = {"versions": versions, "series": _series(summary), "mode": mode, "work": work,
                "components": COMPONENTS, "crew": CREW, "real": real,
                "measures": [{"key": k, "name": n, "q": q, "unit": u, "more": m, "explain": e}
                             for k, n, q, u, m, e in MEASURES]}
    title = f"Benchmarks de profe-nakama {versions[-1]}" if versions else "Benchmarks de profe-nakama"
    return PAGE.replace("__TITLE__", title).replace("__LOGO__", LOGO).replace(
        "__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/"))


def write_html(runs, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(page(runs), encoding="utf-8")


# The profe-nakama mark: a straw hat in one line, its band in straw gold.
LOGO = ('<svg class="mark" viewBox="0 0 48 30" aria-hidden="true">'
        '<path d="M12.5 20.5C12.5 11.4 17.6 6 24 6S35.5 11.4 35.5 20.5Z" fill="var(--accent)"/>'
        '<path d="M12.6 17.2Q24 20.6 35.4 17.2V20.6Q24 24 12.6 20.6Z" fill="currentColor"/>'
        '<path d="M2 21.6C2 18.9 9 17.6 13 17.4V21.6Q24 25.4 35 21.6V17.4C39 17.6 46 18.9 46 21.6C46 25.2 36 27.6 24 27.6S2 25.2 2 21.6Z" '
        'fill="var(--accent)"/></svg>')

PAGE = """<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Geist:wght@400;500;600;700&display=swap" rel="stylesheet">
<script src="https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.min.js"></script>
<style>
:root {
  --ground: #f6f6f4; --surface: #ffffff; --raised: #ededea; --ink: #1b1b19; --ink-2: #5b5b56; --ink-3: #8b8b85;
  --track: #e4e4e0; --older: #cfcfca; --accent: #b8860b; --accent-ink: #7a5800; --accent-soft: #f5ecd4;
  --good: #2c7a4b; --bad: #b3372b; color-scheme: light;
}
@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) {
    --ground: #131312; --surface: #1b1b19; --raised: #252523; --ink: #ededea; --ink-2: #a5a59e; --ink-3: #75756f;
    --track: #2c2c29; --older: #3d3d39; --accent: #e2b04a; --accent-ink: #f0c873; --accent-soft: #2f2716;
    --good: #6cc58f; --bad: #f2857a; color-scheme: dark;
  }
}
:root[data-theme="dark"] {
  --ground: #131312; --surface: #1b1b19; --raised: #252523; --ink: #ededea; --ink-2: #a5a59e; --ink-3: #75756f;
  --track: #2c2c29; --older: #3d3d39; --accent: #e2b04a; --accent-ink: #f0c873; --accent-soft: #2f2716;
  --good: #6cc58f; --bad: #f2857a; color-scheme: dark;
}
* { box-sizing: border-box; }
html { -webkit-text-size-adjust: 100%; }
body { margin: 0; background: var(--ground); color: var(--ink); font: 16px/1.55 "Geist", system-ui, sans-serif;
  font-variant-numeric: tabular-nums; -webkit-font-smoothing: antialiased; }
::selection { background: var(--accent-soft); color: var(--ink); }
.wrap { max-width: 1180px; margin: 0 auto; padding: 0 28px; }
button, select { font: inherit; color: inherit; }
:focus-visible { outline: 2px solid var(--accent); outline-offset: 3px; border-radius: 6px; }

.bar { display: flex; flex-wrap: wrap; align-items: center; gap: 14px 28px; padding-top: 22px; padding-bottom: 22px; }
.brand { display: flex; align-items: center; gap: 10px; font-weight: 600; font-size: 17px; letter-spacing: -.01em; }
.mark { width: 40px; height: 25px; color: var(--ink); }
.brand span { color: var(--ink-3); font-weight: 500; }
.controls { margin-left: auto; display: flex; flex-wrap: wrap; align-items: center; gap: 10px 12px; color: var(--ink-2); font-size: 15px; }
.select { position: relative; }
.select select { appearance: none; background: var(--surface); border: 0; border-radius: 8px; padding: 7px 30px 7px 12px;
  font-weight: 600; color: var(--ink); cursor: pointer; box-shadow: inset 0 0 0 1px var(--track); }
.select::after { content: ""; position: absolute; right: 12px; top: 50%; width: 6px; height: 6px; margin-top: -5px;
  border-right: 1.6px solid var(--ink-2); border-bottom: 1.6px solid var(--ink-2); transform: rotate(45deg); pointer-events: none; }
.seg { display: inline-flex; background: var(--raised); border-radius: 9px; padding: 3px; }
.seg button { border: 0; background: none; padding: 5px 12px; border-radius: 7px; font-weight: 500; color: var(--ink-2); cursor: pointer;
  transition: background .15s, color .15s; }
.seg button[aria-pressed="true"] { background: var(--surface); color: var(--ink); box-shadow: 0 1px 2px rgba(0, 0, 0, .08); }

.lead { padding-top: 36px; padding-bottom: 8px; }
h1 { font-size: clamp(2rem, 4.2vw, 3.25rem); line-height: 1.05; letter-spacing: -.035em; font-weight: 600; margin: 0; max-width: 22ch;
  text-wrap: balance; }
.story { color: var(--ink-2); font-size: 17px; margin: 16px 0 0; max-width: 68ch; }
.story b { color: var(--ink); font-weight: 600; }
.story .good { color: var(--good); } .story .bad { color: var(--bad); }

.scale { display: flex; flex-wrap: wrap; align-items: center; gap: 10px 16px; margin-top: 28px; color: var(--ink-2); }
.scale label { color: var(--ink); font-weight: 500; }
.stepper { display: inline-flex; align-items: center; background: var(--surface); border-radius: 9px; box-shadow: inset 0 0 0 1px var(--track); }
.stepper button { width: 36px; height: 36px; border: 0; background: none; font-size: 18px; color: var(--ink-2); cursor: pointer; border-radius: 9px; }
.stepper button:hover { color: var(--ink); background: var(--raised); }
.stepper button:disabled { color: var(--track); cursor: default; background: none; }
.stepper output { min-width: 36px; text-align: center; font-weight: 600; color: var(--ink); }
.est { font-size: 14px; }
.est.on { color: var(--accent-ink); }

.measures { display: grid; grid-template-columns: repeat(6, 1fr); gap: 2px; margin-top: 30px; background: var(--track); border-radius: 14px;
  overflow: hidden; }
.measure { background: var(--surface); border: 0; text-align: left; padding: 18px 18px 16px; cursor: pointer; display: flex; flex-direction: column;
  gap: 4px; position: relative; transition: background .15s; }
.measure:hover { background: var(--raised); }
.measure[aria-pressed="true"]::before { content: ""; position: absolute; left: 0; right: 0; top: 0; height: 3px; background: var(--accent); }
.measure .q { color: var(--ink-2); font-size: 14px; }
.measure .v { font-size: 30px; line-height: 1.1; font-weight: 600; letter-spacing: -.03em; margin-top: 6px; }
.measure .v small { font-size: 15px; font-weight: 500; color: var(--ink-2); letter-spacing: 0; margin-left: 4px; }
.delta { font-size: 13.5px; font-weight: 500; color: var(--ink-3); }
.delta.good { color: var(--good); } .delta.bad { color: var(--bad); }

section.block { margin-top: 64px; }
h2 { font-size: 24px; line-height: 1.2; letter-spacing: -.02em; font-weight: 600; margin: 0; }
.sub { color: var(--ink-2); margin: 6px 0 0; max-width: 70ch; }
.focus { display: grid; grid-template-columns: minmax(0, 1fr) 300px; gap: 40px; margin-top: 22px; }
.chart { position: relative; height: 340px; }
.read { padding-top: 4px; }
.caption { color: var(--ink-3); font-size: 14px; margin: 12px 0 0; }
.read p { margin: 0 0 14px; color: var(--ink-2); }
.read .dir { color: var(--ink); font-weight: 600; }
.facts { margin: 18px 0 0; padding: 0; list-style: none; display: grid; gap: 2px; background: var(--track); border-radius: 12px; overflow: hidden; }
.facts li { display: flex; justify-content: space-between; gap: 12px; padding: 11px 14px; background: var(--surface); }
.facts span:first-child { color: var(--ink-2); }
.facts span:last-child { font-weight: 600; text-align: right; }

.head { display: flex; flex-wrap: wrap; align-items: flex-end; justify-content: space-between; gap: 14px 24px; }
.crew { margin-top: 22px; display: grid; gap: 2px; background: var(--track); border-radius: 14px; overflow: hidden; }
.member { display: grid; grid-template-columns: 220px minmax(0, 1fr) 190px; gap: 20px; align-items: center; padding: 14px 18px; background: var(--surface); }
.who b { display: block; font-weight: 600; } .who span { color: var(--ink-2); font-size: 14px; }
.track { height: 10px; background: var(--raised); border-radius: 99px; overflow: hidden; }
.track i { display: block; height: 100%; background: var(--older); border-radius: 99px; }
.member.top .track i { background: var(--accent); }
.member .num { text-align: right; } .member .num b { display: block; font-weight: 600; }
.none { padding: 22px 18px; background: var(--surface); color: var(--ink-2); }

.pair { margin-top: 22px; display: grid; gap: 18px; }
.legend { display: flex; gap: 18px; color: var(--ink-2); font-size: 14px; margin-top: 16px; }
.legend i { display: inline-block; width: 10px; height: 10px; border-radius: 3px; margin-right: 7px; vertical-align: -1px; }
.pair-row { display: grid; grid-template-columns: 150px minmax(0, 1fr) 250px; gap: 20px; align-items: center; }
.pair-row .bars { display: grid; gap: 5px; }
.pair-row .bars i { display: block; height: 10px; border-radius: 99px; }
.c { background: var(--ink); } .g { background: var(--older); }
.pair-row .num { text-align: right; color: var(--ink-2); white-space: nowrap; }
.pair-row .num b { color: var(--ink); font-weight: 600; }

.real { width: 100%; border-collapse: collapse; margin-top: 22px; background: var(--surface); border-radius: 14px; overflow: hidden; }
.real th { text-align: right; font-weight: 500; color: var(--ink-2); font-size: 14px; padding: 12px 16px; background: var(--raised); }
.real td { text-align: right; padding: 13px 16px; border-top: 1px solid var(--track); }
.real th:first-child, .real td:first-child { text-align: left; }
.empty { margin-top: 22px; background: var(--surface); border-radius: 14px; padding: 26px; color: var(--ink-2); max-width: 70ch; }
.empty b { color: var(--ink); }
footer { margin-top: 80px; padding-top: 28px; padding-bottom: 48px; color: var(--ink-3); font-size: 14px; display: flex; flex-wrap: wrap;
  gap: 10px 24px; align-items: center; }
footer .brand { font-size: 15px; color: var(--ink-2); }
footer .mark { width: 32px; height: 20px; color: var(--ink-2); }

@media (max-width: 1000px) {
  .measures { grid-template-columns: repeat(3, 1fr); }
  .focus { grid-template-columns: 1fr; gap: 24px; }
}
@media (max-width: 640px) {
  .wrap { padding: 0 16px; }
  .controls { margin-left: 0; }
  .measures { grid-template-columns: repeat(2, 1fr); }
  .measure .v { font-size: 25px; }
  .chart { height: 280px; }
  .member { grid-template-columns: 1fr auto; gap: 8px 14px; }
  .member .track { grid-column: 1 / -1; grid-row: 2; }
  .pair-row { grid-template-columns: 1fr auto; gap: 8px 14px; }
  .pair-row .bars { grid-column: 1 / -1; grid-row: 2; }
  .real { display: block; overflow-x: auto; }
}
@media (prefers-reduced-motion: reduce) { * { transition: none !important; } }
</style>
</head>
<body>
<header class="wrap bar">
  <div class="brand">__LOGO__profe-nakama <span>Benchmarks</span></div>
  <div class="controls" id="controls" hidden>
    <label for="now">Versión</label><span class="select"><select id="now"></select></span>
    <label for="old">comparada con</label><span class="select"><select id="old"></select></span>
    <span class="seg" role="group" aria-label="Cómo se usó Claude Code" id="mode"></span>
  </div>
</header>
<main class="wrap">
  <div class="lead">
    <h1 id="headline">Benchmarks de profe-nakama</h1>
    <p class="story" id="story"></p>
    <div class="scale" id="scale" hidden>
      <label for="ras">¿Cuántos RA tiene tu tema?</label>
      <span class="stepper"><button type="button" id="ras-less" aria-label="Un RA menos">−</button><output id="ras" aria-live="polite"></output>
        <button type="button" id="ras-more" aria-label="Un RA más">+</button></span>
      <span class="est" id="est"></span>
    </div>
  </div>
  <div class="measures" id="measures" role="group" aria-label="Medidas de la versión"></div>

  <section class="block" aria-labelledby="trend-title">
    <h2 id="trend-title">Versión por versión</h2>
    <p class="sub">Tocá una medida de arriba para verla acá. La barra dorada es la versión que estás mirando; pasá el mouse por una barra para ver el valor exacto.</p>
    <div class="focus">
      <div><div class="chart"><canvas id="trend" role="img" aria-label="La medida elegida en cada versión"></canvas></div>
        <p class="caption" id="caption"></p></div>
      <div class="read" id="read" aria-live="polite"></div>
    </div>
  </section>

  <section class="block" aria-labelledby="crew-title">
    <div class="head"><div><h2 id="crew-title">La tripulación</h2><p class="sub" id="crew-sub"></p></div>
      <span class="seg" role="group" aria-label="Medida de la tripulación" id="crew-tabs"></span></div>
    <div class="crew" id="crew"></div>
  </section>

  <section class="block" id="gentle" aria-labelledby="gentle-title" hidden>
    <h2 id="gentle-title">¿Hace diferencia gentle-ai?</h2>
    <p class="sub" id="gentle-sub"></p>
    <div class="legend"><span><i class="c"></i>Claude limpio</span><span><i class="g"></i>Con gentle-ai</span></div>
    <div class="pair" id="pair"></div>
  </section>

  <section class="block" aria-labelledby="real-title">
    <h2 id="real-title">Proyectos reales</h2>
    <p class="sub">Temas completos hechos de cero con el plugin, midiendo cada sesión de principio a fin. Acá no hay estimaciones: es lo que costó de verdad.</p>
    <div id="real"></div>
  </section>
</main>
<footer class="wrap"><span class="brand">__LOGO__profe-nakama</span>
  <span>Se mide al cambiar de versión, con un docente simulado que aprueba cada entrega. La calidad la revisa el creador.</span></footer>
<script>
const D = __DATA__;
const css = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
const num = (x, d = 1) => x.toLocaleString("es-CR", {maximumFractionDigits: d});
const UNIT = {"millones de tokens": "M"};
function fmt(x, unit, short) {
  if (x == null) return "—";
  if (unit === "USD") return "US$ " + x.toLocaleString("es-CR", {minimumFractionDigits: 2, maximumFractionDigits: 2});
  if (unit === "%") return Math.round(x) + " %";
  if (unit === "veces") return short ? num(x, 0) : (Math.round(x) === 1 ? "1 vez" : num(x, 0) + " veces");
  if (unit === "min") return num(x, x >= 10 ? 0 : 1) + " min";
  return num(x, x < 10 ? 2 : 1) + (short ? "" : " " + (UNIT[unit] || unit));
}
function change(now, old, more) {
  if (now == null || old == null) return null;
  if (Math.abs(now - old) < 1e-9) return {text: "igual", cls: ""};
  const good = (now > old) === more;
  const amount = old === 0 ? num(Math.abs(now - old), 0) : Math.round(Math.abs(now - old) / old * 100) + " %";
  return {text: (now > old ? "▲ " : "▼ ") + amount + (good ? " mejor" : " peor"), cls: good ? "good" : "bad", amount, up: now > old, good};
}
const real = document.getElementById("real");
function realProjects() {
  const rows = D ? D.real : [];
  if (!rows.length) {
    real.innerHTML = '<p class="empty"><b>Todavía no mediste un proyecto real.</b> Cuando termines un tema completo con el plugin, pedile a Claude ' +
      'que lo mida: suma todas las sesiones de ese tema y aparece acá, con su costo por RA.</p>';
    return;
  }
  real.innerHTML = '<table class="real"><thead><tr><th>Tema</th><th>Versión</th><th>RA</th><th>Costo</th><th>Por RA</th><th>Tiempo</th><th>Consumo</th>' +
    '<th>A la primera</th></tr></thead><tbody>' + rows.map(r => `<tr><td>${r.name}</td><td>${r.version}</td><td>${r.ras}</td>` +
    `<td>${fmt(r.costo, "USD")}</td><td>${fmt(r.costo / r.ras, "USD")}</td><td>${fmt(r.tiempo, "min")}</td>` +
    `<td>${fmt(r.consumo, "millones de tokens")}</td><td>${fmt(r.primera, "%")}</td></tr>`).join("") + "</tbody></table>";
}
realProjects();
if (!D || !D.versions.length) {
  document.getElementById("headline").textContent = "Todavía no hay mediciones";
  document.getElementById("story").textContent = "Aparecen acá después de medir la primera versión del plugin.";
  document.querySelectorAll("section.block:not([aria-labelledby=real-title]), #measures").forEach(e => e.hidden = true);
} else {
  Chart.defaults.font.family = '"Geist", system-ui, sans-serif';
  Chart.defaults.font.size = 13;
  Chart.defaults.animation = false;
  const S = D.series, M = D.measures, byKey = Object.fromEntries(M.map(m => [m.key, m]));
  const SCALES = ["costo", "tiempo", "consumo", "dobles", "tropiezos"];
  const state = {mode: D.mode, now: null, old: null, measure: "costo", crew: "consumo", ras: null};
  const measured = (v, mode = state.mode) => (v && S[v][mode] && S[v][mode].ras) || 1;
  const factor = (v, mode = state.mode) => state.ras ? state.ras / measured(v, mode) : 1;
  const raw = (v, key, mode = state.mode) => v && S[v][mode] ? S[v][mode][key] ?? null : null;
  const at = (v, key, mode = state.mode) => { const x = raw(v, key, mode); return x != null && SCALES.includes(key) ? x * factor(v, mode) : x; };
  const inMode = () => D.versions.filter(v => S[v][state.mode]);
  const selNow = document.getElementById("now"), selOld = document.getElementById("old"), modeBox = document.getElementById("mode");
  const modes = [...new Set(D.versions.flatMap(v => Object.keys(S[v])))];
  const modeName = m => m === "clean" ? "Claude limpio" : "Con gentle-ai";
  for (const m of modes) {
    const b = document.createElement("button"); b.type = "button"; b.textContent = modeName(m); b.dataset.mode = m;
    b.onclick = () => { state.mode = m; resetVersions(); render(); }; modeBox.append(b);
  }
  if (modes.length < 2) modeBox.hidden = true;
  function resetVersions() {
    const vs = inMode();
    state.now = vs[vs.length - 1]; state.old = vs.length > 1 ? vs[vs.length - 2] : null;
    selNow.innerHTML = vs.map(v => `<option>${v}</option>`).join(""); selNow.value = state.now; fillOld();
    state.ras = measured(state.now);
  }
  function fillOld() {
    const vs = inMode().filter(v => v !== state.now);
    selOld.innerHTML = vs.length ? vs.map(v => `<option>${v}</option>`).join("") : "<option value=''>ninguna todavía</option>";
    const order = D.versions.indexOf(state.now);   // versions arrive sorted; strings would sort 1.10 before 1.9
    if (!vs.includes(state.old)) state.old = vs.filter(v => D.versions.indexOf(v) < order).pop() || vs[0] || null;
    selOld.value = state.old || ""; selOld.disabled = !vs.length;
  }
  selNow.onchange = () => { state.now = selNow.value; fillOld(); render(); };
  selOld.onchange = () => { state.old = selOld.value || null; render(); };
  document.getElementById("controls").hidden = false;
  // how many learning outcomes the figures are for
  const rasOut = document.getElementById("ras");
  document.getElementById("ras-less").onclick = () => { state.ras = Math.max(1, state.ras - 1); render(); };
  document.getElementById("ras-more").onclick = () => { state.ras = Math.min(20, state.ras + 1); render(); };
  document.getElementById("scale").hidden = false;
  function scale() {
    rasOut.textContent = state.ras;
    document.getElementById("ras-less").disabled = state.ras <= 1;
    const m = measured(state.now), est = document.getElementById("est");
    est.classList.toggle("on", state.ras !== m);
    est.textContent = state.ras === m ? `Medido de verdad sobre ${m} RA.` :
      `Estimado: lo medido sobre ${m} RA, llevado a ${state.ras}. Es una aproximación; el costo real puede variar.`;
  }
  function headline() {
    const v = state.now, cost = fmt(at(v, "costo"), "USD");
    document.getElementById("headline").textContent = `La ${v} cuesta ${cost} por un tema de ${state.ras} RA`;
    const o = state.old, parts = [`Mide ${D.work[state.mode] || "el trabajo de prueba"}. Claude trabajó <b>${fmt(at(v, "tiempo"), "min")}</b>` +
      ` y procesó <b>${fmt(at(v, "consumo"), "millones de tokens")}</b> de texto.`];
    if (o) {
      const said = [];
      for (const k of ["costo", "tiempo", "dobles", "tropiezos"]) {
        const c = change(raw(v, k) / measured(v), raw(o, k) / measured(o), byKey[k].more);
        if (c && c.cls) said.push(`<span class="${c.cls}">${byKey[k].name.toLowerCase()} ${c.up ? "subió" : "bajó"} ${c.amount}</span>`);
      }
      parts.push(said.length ? `Contra la ${o}, por RA: ${said.join(", ")}.` : `Contra la ${o}, quedó igual en todo.`);
    } else parts.push("Es la primera medición: las próximas versiones se comparan contra esta.");
    if (raw(v, "primera") == null) parts.push("La calidad todavía no se revisó.");
    document.getElementById("story").innerHTML = parts.join(" ");
  }
  function measures() {
    const box = document.getElementById("measures"); box.innerHTML = "";
    for (const m of M) {
      const now = at(state.now, m.key);
      const c = SCALES.includes(m.key) ? change(raw(state.now, m.key) / measured(state.now), state.old ? raw(state.old, m.key) / measured(state.old) : null, m.more)
        : change(now, at(state.old, m.key), m.more);
      const b = document.createElement("button");
      b.type = "button"; b.className = "measure"; b.setAttribute("aria-pressed", m.key === state.measure); b.title = m.explain;
      const unit = UNIT[m.unit] ? `<small>${UNIT[m.unit]} tokens</small>` : "";
      b.innerHTML = `<span class="q">${m.q}</span><span class="v">${now == null ? "—" : fmt(now, m.unit, true)}${now == null ? "" : unit}</span>` +
        `<span class="delta ${c ? c.cls : ""}">${now == null ? "Falta la revisión" : c ? c.text : state.old ? "Sin dato en la " + state.old : "Primera medición"}</span>`;
      b.onclick = () => { state.measure = m.key; render(); };
      box.append(b);
    }
  }
  const values = {id: "values", afterDatasetsDraw(chart) {
    const {ctx} = chart, m = byKey[state.measure];
    chart.data.datasets.forEach((ds, i) => {
      const meta = chart.getDatasetMeta(i); if (meta.hidden) return;
      meta.data.forEach((bar, j) => {
        const v = ds.data[j]; if (v == null || (chart.width < 560 && !ds.live)) return;
        ctx.save(); ctx.font = `600 13px "Geist", system-ui, sans-serif`; ctx.textAlign = "center";
        ctx.fillStyle = ds.labels[j] ? css("--ink") : css("--ink-2");
        ctx.fillText(m.unit === "USD" ? num(v, 2) : fmt(v, m.unit, true), bar.x, bar.y - 8); ctx.restore();
      });
    });
  }};
  let trend;
  function trendChart() {
    const m = byKey[state.measure], vs = D.versions;
    document.getElementById("trend-title").textContent = `${m.name}, versión por versión`;
    const sets = modes.map(md => {
      const live = md === state.mode;
      return {label: modeName(md), live, data: vs.map(v => at(v, m.key, md)), labels: vs.map(v => live && v === state.now),
        backgroundColor: vs.map(v => live && v === state.now ? css("--accent") : live ? css("--older") : css("--track")),
        hoverBackgroundColor: vs.map(v => live && v === state.now ? css("--accent") : css("--ink-3")),
        borderRadius: 6, maxBarThickness: 64, categoryPercentage: .7, barPercentage: .9};
    });
    if (trend) trend.destroy();
    trend = new Chart(document.getElementById("trend"), {type: "bar", data: {labels: vs, datasets: sets}, plugins: [values],
      options: {maintainAspectRatio: false, layout: {padding: {top: 26}},
        plugins: {legend: {display: false},
          tooltip: {backgroundColor: css("--ink"), titleColor: css("--surface"), bodyColor: css("--surface"), padding: 10, cornerRadius: 8,
            displayColors: false, callbacks: {title: c => "Versión " + c[0].label, label: c => `${c.dataset.label}: ${fmt(c.parsed.y, m.unit)}`}}},
        scales: {x: {grid: {display: false}, border: {color: css("--ink")}, ticks: {color: css("--ink-2"), font: {weight: 500}}},
          y: {beginAtZero: true, display: false}}}});
    const per = state.ras ? ` por un tema de ${state.ras} RA` : "";
    document.getElementById("caption").textContent = {USD: "En dólares", min: "En minutos", "%": "En porcentaje de componentes",
      veces: "En cantidad de veces"}[m.unit] ? ({USD: "En dólares", min: "En minutos", "%": "En porcentaje de componentes", veces: "En cantidad de veces"}[m.unit] +
      (m.key === "primera" ? "." : per + ".")) : `En millones de tokens${per}.`;
    const vals = inMode().map(v => [v, at(v, m.key)]).filter(([, x]) => x != null);
    const best = vals.length ? vals.reduce((a, b) => ((b[1] > a[1]) === m.more ? b : a)) : null;
    const c = change(at(state.now, m.key), at(state.old, m.key), m.more);
    document.getElementById("read").innerHTML = `<p>${m.explain}</p><p class="dir">${m.more ? "Más alto es mejor." : "Más bajo es mejor."}</p>` +
      (modes.length > 1 ? `<p>Las barras más claras son la misma versión ${state.mode === "clean" ? "con gentle-ai" : "con Claude limpio"}.</p>` : "") +
      `<ul class="facts"><li><span>Versión ${state.now}</span><span>${fmt(at(state.now, m.key), m.unit)}</span></li>` +
      (state.old ? `<li><span>Versión ${state.old}</span><span>${fmt(at(state.old, m.key), m.unit)}</span></li>` +
        `<li><span>Cambio</span><span class="delta ${c ? c.cls : ""}">${c ? c.text : "—"}</span></li>` : "") +
      (best && vals.length > 1 ? `<li><span>La mejor hasta ahora</span><span>${best[0]}</span></li>` : "") + "</ul>";
  }
  const crewKeys = ["consumo", "tiempo", "dobles", "tropiezos"], crewTabs = document.getElementById("crew-tabs");
  for (const k of crewKeys) {
    const b = document.createElement("button"); b.type = "button"; b.textContent = byKey[k].name; b.dataset.key = k;
    b.onclick = () => { state.crew = k; crew(); }; crewTabs.append(b);
  }
  function crew() {
    crewTabs.querySelectorAll("button").forEach(b => b.setAttribute("aria-pressed", b.dataset.key === state.crew));
    const m = byKey[state.crew], f = factor(state.now), comps = raw(state.now, "componentes") || {}, prev = raw(state.old, "componentes") || {};
    const rows = Object.entries(comps).filter(([, c]) => c[m.key] > 0).sort((a, b) => b[1][m.key] - a[1][m.key]);
    const total = rows.reduce((t, [, c]) => t + c[m.key], 0), max = rows.length ? rows[0][1][m.key] : 1;
    document.getElementById("crew-sub").textContent = rows.length ? `Cada skill del plugin es un integrante de la tripulación. En la ${state.now}, ` +
      `${D.crew[rows[0][0]]} se lleva el ${Math.round(rows[0][1][m.key] / total * 100)} % de esta medida: ahí es donde más rinde mejorar.` :
      "Cada skill del plugin es un integrante de la tripulación.";
    const box = document.getElementById("crew");
    if (!rows.length) { box.innerHTML = `<p class="none">Nadie de la tripulación ${m.key === "dobles" ? "repitió trabajo" : "se tropezó"} en la ${state.now}.</p>`; return; }
    box.innerHTML = rows.map(([n, c], i) => {
      const p = prev[n] ? prev[n][m.key] / measured(state.old) : null, ch = change(c[m.key] / measured(state.now), p, false);
      return `<div class="member${i === 0 ? " top" : ""}"><div class="who"><b>${D.crew[n]}</b><span>${D.components[n]}</span></div>` +
        `<div class="track"><i style="width:${Math.max(c[m.key] / max * 100, 1.5)}%"></i></div>` +
        `<div class="num"><b>${fmt(c[m.key] * f, m.unit)}</b>${ch ? `<span class="delta ${ch.cls}">${ch.text}</span>` : ""}</div></div>`;
    }).join("");
  }
  function gentle() {
    const v = state.now, box = document.getElementById("gentle");
    if (!S[v].clean || !S[v]["gentle-ai"]) { box.hidden = true; return; }
    box.hidden = false;
    let better = 0, worse = 0;
    const keys = ["costo", "tiempo", "consumo", "dobles", "tropiezos"];
    document.getElementById("pair").innerHTML = keys.map(k => {
      const m = byKey[k], c = at(v, k, "clean"), g = at(v, k, "gentle-ai"), max = Math.max(c, g) || 1, ch = change(g, c, m.more);
      if (ch && ch.cls) ch.good ? better++ : worse++;
      return `<div class="pair-row"><b>${m.name}</b><div class="bars"><i class="c" style="width:${Math.max(c / max * 100, 1)}%"></i>` +
        `<i class="g" style="width:${Math.max(g / max * 100, 1)}%"></i></div>` +
        `<span class="num"><b>${fmt(c, m.unit)}</b> contra <b>${fmt(g, m.unit)}</b></span></div>`;
    }).join("");
    document.getElementById("gentle-sub").textContent = `El mismo trabajo en la ${v}, con Claude Code limpio (como lo usa la mayoría de los docentes) ` +
      `y con gentle-ai. gentle-ai salió mejor en ${better} y peor en ${worse} de ${keys.length} medidas. Con una sola prueba de cada uno, ` +
      `una diferencia chica puede ser azar: decide la revisión de los documentos.`;
  }
  function render() {
    modeBox.querySelectorAll("button").forEach(b => b.setAttribute("aria-pressed", b.dataset.mode === state.mode));
    scale(); headline(); measures(); trendChart(); crew(); gentle();
  }
  resetVersions();
  render();
  matchMedia("(prefers-color-scheme: dark)").addEventListener("change", render);
}
</script>
</body>
</html>
"""
