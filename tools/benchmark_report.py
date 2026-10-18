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


def _work(names):
    """What the scenarios make, in words (their description), so the page never shows a file name."""
    out = []
    for name in names:
        path = Path(__file__).resolve().parent.parent / "benchmarks" / "scenarios" / f"{name}.json"
        try:
            out.append(json.loads(path.read_text(encoding="utf-8"))["description"].rstrip("."))
        except (OSError, ValueError, KeyError):
            out.append(name)
    return "; ".join(o[:1].lower() + o[1:] for o in out)      # «La Antología…» → «la Antología…»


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
                "primera": s["quality"].get("primera"),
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
    ("primera", "A la primera", "¿Sale bien a la primera?", "%", True,
     "Componentes que el creador aprobó sin pedir cambios, según su revisión de los documentos."),
]
# The crew: who does each component.
CREW = {"luffy": "Luffy", "robin": "Robin", "usopp": "Usopp", "brook": "Brook", "sanji": "Sanji", "zoro": "Zoro",
        "nami": "Nami", "franky": "Franky", "chopper": "Chopper", "kuma": "Kuma"}


def page(runs):
    """The benchmarks dashboard: every figure explained in words, with interactive charts to explore them."""
    summary = summarize(runs)
    versions = list(summary)
    data = None
    if summary:
        mode = _mode(summary)
        latest = [v for v in versions if mode in summary[v]][-1]
        work = {m: _work(summary[latest][m]["scenarios"]) for m in summary[latest]}
        data = {"versions": versions, "series": _series(summary), "mode": mode, "work": work,
                "components": COMPONENTS, "crew": CREW,
                "measures": [{"key": k, "name": n, "q": q, "unit": u, "more": m, "explain": e}
                             for k, n, q, u, m, e in MEASURES]}
    title = f"Benchmarks de profe-nakama {versions[-1]}" if versions else "Benchmarks de profe-nakama"
    return PAGE.replace("__TITLE__", title).replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/"))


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
<link href="https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,600;12..96,800&family=Figtree:wght@400;500;600;700&display=swap" rel="stylesheet">
<script src="https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.min.js"></script>
<style>
:root {
  --bg: #eef2f6; --panel: #ffffff; --ink: #0e2338; --soft: #55677d; --faint: #8a99ab; --line: #e1e7ee;
  --navy: #0e2338; --ocean: #2563a8; --straw: #e8b530; --straw-soft: #fbf1d3;
  --good: #16834a; --good-soft: #e3f4ea; --bad: #c8323c; --bad-soft: #fbe6e7;
  --clean: #2563a8; --gentle: #e8b530; --shadow: 0 1px 2px rgba(14, 35, 56, .06), 0 8px 24px rgba(14, 35, 56, .05);
}
@media (prefers-color-scheme: dark) {
  :root { --bg: #0a1422; --panel: #111f31; --ink: #e8eef5; --soft: #a3b2c4; --faint: #6d7f94; --line: #1f3047;
    --ocean: #5b9be0; --straw-soft: #3a3115; --good: #4fcf86; --good-soft: #12301f; --bad: #ff7079; --bad-soft: #3a1820;
    --clean: #5b9be0; --shadow: none; }
}
* { box-sizing: border-box; }
html { -webkit-text-size-adjust: 100%; }
body { margin: 0; background: var(--bg); color: var(--ink); font: 15px/1.55 "Figtree", system-ui, sans-serif; }
.top { background: var(--navy); color: #eef3f8; border-bottom: 3px solid var(--straw); }
.top-in, main { max-width: 1160px; margin: 0 auto; padding-left: 20px; padding-right: 20px; }
.top-in { padding-top: 26px; padding-bottom: 22px; display: flex; flex-wrap: wrap; gap: 16px 28px; align-items: flex-end;
  justify-content: space-between; }
.brand small { display: block; color: #9fb4ca; font-weight: 600; letter-spacing: .02em; }
h1 { font: 800 2.6rem/1 "Bricolage Grotesque", system-ui, sans-serif; margin: 2px 0 0; letter-spacing: -.02em; }
.controls { display: flex; flex-wrap: wrap; gap: 10px 14px; align-items: center; color: #c4d2e1; font-weight: 500; }
.controls select { font: 600 15px "Figtree", system-ui, sans-serif; color: var(--navy); background: #fff; border: 0;
  border-radius: 10px; padding: 7px 30px 7px 12px; appearance: none; cursor: pointer;
  background-image: linear-gradient(45deg, transparent 50%, var(--navy) 50%), linear-gradient(135deg, var(--navy) 50%, transparent 50%);
  background-position: calc(100% - 15px) 52%, calc(100% - 10px) 52%; background-size: 5px 5px; background-repeat: no-repeat; }
.toggle { display: inline-flex; background: rgba(255, 255, 255, .1); border-radius: 10px; padding: 3px; }
.toggle button { font: 600 14px "Figtree", system-ui, sans-serif; color: #c4d2e1; background: none; border: 0; padding: 6px 12px;
  border-radius: 8px; cursor: pointer; }
.toggle button[aria-pressed="true"] { background: #fff; color: var(--navy); }
button:focus-visible, select:focus-visible { outline: 3px solid var(--straw); outline-offset: 2px; }
main { padding-top: 22px; padding-bottom: 56px; }
.story { font-size: 1.12rem; line-height: 1.6; margin: 0 0 20px; max-width: 80ch; }
.story b { font-weight: 700; } .story .up { color: var(--bad); } .story .down { color: var(--good); }
.kpis { display: grid; grid-template-columns: repeat(6, 1fr); gap: 12px; }
.kpi { background: var(--panel); border-radius: 14px; padding: 14px 14px 10px; box-shadow: var(--shadow);
  border: 1px solid var(--line); cursor: pointer; text-align: left; font: inherit; color: inherit; display: flex;
  flex-direction: column; gap: 2px; }
.kpi[aria-pressed="true"] { border-color: var(--ocean); box-shadow: 0 0 0 2px var(--ocean) inset, var(--shadow); }
.kpi .name { font-weight: 600; color: var(--soft); font-size: .88rem; }
.kpi .val { font: 800 1.65rem/1.15 "Bricolage Grotesque", system-ui, sans-serif; font-variant-numeric: tabular-nums; }
.kpi .val small { font: 600 .85rem "Figtree", system-ui, sans-serif; color: var(--soft); margin-left: 3px; }
.delta { display: inline-block; font-size: .8rem; font-weight: 700; border-radius: 99px; padding: 1px 8px; width: fit-content;
  background: var(--line); color: var(--soft); }
.delta.good { background: var(--good-soft); color: var(--good); } .delta.bad { background: var(--bad-soft); color: var(--bad); }
.kpi canvas { height: 34px !important; width: 100% !important; margin-top: 6px; }
.grid { display: grid; grid-template-columns: minmax(0, 2fr) minmax(260px, 1fr); gap: 16px; margin-top: 16px; }
.panel { background: var(--panel); border-radius: 16px; padding: 20px; box-shadow: var(--shadow); border: 1px solid var(--line); }
.panel h2 { font: 800 1.3rem/1.2 "Bricolage Grotesque", system-ui, sans-serif; margin: 0 0 4px; }
.panel .sub { color: var(--soft); margin: 0 0 14px; }
.chart { position: relative; height: 300px; }
.read h3 { font: 700 1rem "Figtree", system-ui, sans-serif; margin: 0 0 6px; }
.read p { margin: 0 0 12px; color: var(--soft); }
.read .rule { background: var(--straw-soft); color: var(--ink); border-radius: 10px; padding: 9px 12px; font-weight: 600; }
.facts { list-style: none; margin: 14px 0 0; padding: 0; border-top: 1px solid var(--line); }
.facts li { display: flex; justify-content: space-between; gap: 12px; padding: 9px 0; border-bottom: 1px solid var(--line); }
.facts span:last-child { font-weight: 700; font-variant-numeric: tabular-nums; text-align: right; }
.tabs { display: flex; flex-wrap: wrap; gap: 6px; margin: 0 0 14px; }
.tabs button { font: 600 14px "Figtree", system-ui, sans-serif; border: 1px solid var(--line); background: transparent;
  color: var(--soft); padding: 6px 12px; border-radius: 99px; cursor: pointer; }
.tabs button[aria-pressed="true"] { background: var(--ink); color: var(--panel); border-color: var(--ink); }
.crew { display: grid; gap: 4px; }
.member { display: grid; grid-template-columns: 190px minmax(0, 1fr) 200px; gap: 14px; align-items: center; padding: 8px 0;
  border-bottom: 1px solid var(--line); }
.member:last-child { border-bottom: 0; }
.who b { display: block; } .who span { color: var(--soft); font-size: .88rem; }
.track { height: 12px; background: var(--line); border-radius: 99px; overflow: hidden; }
.track span { display: block; height: 100%; background: var(--ocean); border-radius: 99px; }
.member .num { text-align: right; font-variant-numeric: tabular-nums; }
.member .num b { display: block; }
.pair { display: grid; gap: 10px; }
.pair-row { display: grid; grid-template-columns: 140px minmax(0, 1fr) 230px; gap: 14px; align-items: center; }
.pair-row .num { text-align: right; color: var(--soft); white-space: nowrap; font-variant-numeric: tabular-nums; }
.pair-row .num b { color: var(--ink); }
.bars { display: grid; gap: 4px; }
.bars div { height: 10px; border-radius: 99px; }
.bars .c { background: var(--clean); } .bars .g { background: var(--gentle); }
.legend { display: flex; gap: 16px; color: var(--soft); font-size: .88rem; margin: 0 0 12px; }
.legend i { display: inline-block; width: 10px; height: 10px; border-radius: 3px; margin-right: 6px; vertical-align: -1px; }
.empty { background: var(--panel); border-radius: 16px; padding: 40px; text-align: center; color: var(--soft); }
.foot { color: var(--faint); font-size: .85rem; margin-top: 26px; }
@media (max-width: 980px) { .kpis { grid-template-columns: repeat(3, 1fr); } .grid { grid-template-columns: 1fr; } }
@media (max-width: 600px) {
  h1 { font-size: 2rem; }
  .kpis { grid-template-columns: repeat(2, 1fr); }
  .member { grid-template-columns: 1fr 96px; } .member .track { grid-column: 1 / -1; grid-row: 2; }
  .pair-row { grid-template-columns: auto 1fr; } .pair-row .bars { grid-column: 1 / -1; grid-row: 2; }
}
</style>
</head>
<body>
<header class="top"><div class="top-in">
  <div class="brand"><small>profe-nakama</small><h1>Benchmarks</h1></div>
  <div class="controls" id="controls" hidden>
    <label>Versión <select id="now" aria-label="Versión que se mira"></select></label>
    <label>comparada con <select id="old" aria-label="Versión con la que se compara"></select></label>
    <span class="toggle" role="group" aria-label="Cómo se usó Claude Code" id="mode"></span>
  </div>
</div></header>
<main>
  <p class="story" id="story"></p>
  <section class="kpis" id="kpis" aria-label="Medidas de la versión"></section>
  <div class="grid">
    <section class="panel">
      <h2 id="trend-title">Versión por versión</h2>
      <p class="sub">Tocá una medida de arriba para verla acá. Pasá el mouse sobre una barra para ver el valor exacto.</p>
      <div class="chart"><canvas id="trend" role="img" aria-label="Medida elegida en cada versión"></canvas></div>
    </section>
    <aside class="panel read" id="read" aria-live="polite"></aside>
  </div>
  <section class="panel" style="margin-top:16px">
    <h2>La tripulación</h2>
    <p class="sub" id="crew-sub"></p>
    <div class="tabs" id="crew-tabs" role="group" aria-label="Medida de la tripulación"></div>
    <div class="crew" id="crew"></div>
  </section>
  <section class="panel" id="gentle" style="margin-top:16px" hidden>
    <h2>¿Hace diferencia gentle-ai?</h2>
    <p class="sub" id="gentle-sub"></p>
    <div class="legend"><span><i style="background:var(--clean)"></i>Claude limpio</span><span><i style="background:var(--gentle)"></i>Con gentle-ai</span></div>
    <div class="pair" id="pair"></div>
  </section>
  <p class="foot">Se mide solo al cambiar de versión, con un docente simulado que aprueba todo; la calidad la revisa el
    creador. Los números están en benchmarks/results.json.</p>
</main>
<script>
const D = __DATA__;
const css = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
const SHORT = {"millones de tokens": "millones"};
const num = (x, d = 1) => x.toLocaleString("es-CR", {maximumFractionDigits: d});
function fmt(x, unit, short) {
  if (x == null) return "—";
  if (unit === "USD") return "US$ " + x.toLocaleString("es-CR", {minimumFractionDigits: 2, maximumFractionDigits: 2});
  if (unit === "%") return Math.round(x) + " %";
  if (unit === "veces") return short ? num(x, 0) : (x === 1 ? "1 vez" : num(x, 0) + " veces");
  return num(x, x >= 100 ? 0 : x < 10 ? 2 : 1) + (short ? "" : " " + unit);
}
function change(now, old, more) {
  if (now == null || old == null) return null;
  if (now === old) return {text: "igual", cls: "", word: "igual"};
  const good = (now > old) === more;
  const amount = old === 0 ? num(Math.abs(now - old), 0) : Math.round(Math.abs(now - old) / old * 100) + " %";
  return {text: `${now > old ? "▲" : "▼"} ${amount}`, cls: good ? "good" : "bad", amount, up: now > old, good};
}
if (!D) {
  document.querySelector("main").innerHTML = '<p class="empty">Todavía no hay mediciones. Aparecen acá después de medir una versión.</p>';
} else {
  Chart.defaults.font.family = '"Figtree", system-ui, sans-serif';
  Chart.defaults.color = css("--soft");
  Chart.defaults.animation = false;
  const S = D.series, M = D.measures, byKey = Object.fromEntries(M.map(m => [m.key, m]));
  const state = {mode: D.mode, now: null, old: null, measure: "costo", crew: "consumo"};
  const at = (v, key, mode = state.mode) => v && S[v][mode] ? S[v][mode][key] ?? null : null;
  const inMode = () => D.versions.filter(v => S[v][state.mode]);
  const charts = [];
  // controls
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
    selNow.innerHTML = vs.map(v => `<option>${v}</option>`).join("");
    selNow.value = state.now; fillOld();
  }
  function fillOld() {
    const vs = inMode().filter(v => v !== state.now);
    selOld.innerHTML = vs.length ? vs.map(v => `<option>${v}</option>`).join("") : "<option value=''>ninguna todavía</option>";
    const order = D.versions.indexOf(state.now);   // versions arrive sorted; strings would sort 1.10 before 1.9
    if (!vs.includes(state.old)) state.old = vs.filter(v => D.versions.indexOf(v) < order).pop() || vs[0] || null;
    selOld.value = state.old || "";
    selOld.disabled = !vs.length;
  }
  selNow.onchange = () => { state.now = selNow.value; fillOld(); render(); };
  selOld.onchange = () => { state.old = selOld.value || null; render(); };
  document.getElementById("controls").hidden = false;
  // the story in one paragraph
  function story() {
    const v = state.now, o = state.old;
    const parts = [`En la versión <b>${v}</b>, la prueba (${D.work[state.mode] || "el trabajo de prueba"}) costó ` +
      `<b>${fmt(at(v, "costo"), "USD")}</b> y Claude trabajó <b>${fmt(at(v, "tiempo"), "min")}</b>.`];
    if (o) {
      const said = [];
      for (const k of ["costo", "tiempo", "dobles", "tropiezos"]) {
        const c = change(at(v, k), at(o, k), byKey[k].more);
        if (c && c.cls) said.push(`<span class="${c.good ? "down" : "up"}">${byKey[k].name.toLowerCase()} ${c.up ? "subió" : "bajó"} ${c.amount}</span>`);
      }
      parts.push(said.length ? `Comparada con la ${o}: ${said.join(", ")}.` : `Comparada con la ${o}, quedó igual en todo.`);
    } else parts.push("Es la primera medición: las próximas versiones se comparan contra esta.");
    if (at(v, "primera") == null) parts.push("La calidad todavía no se revisó.");
    document.getElementById("story").innerHTML = parts.join(" ");
  }
  // the measures
  function kpis() {
    const box = document.getElementById("kpis"); box.innerHTML = "";
    const vs = inMode();
    for (const m of M) {
      const now = at(state.now, m.key), c = change(now, at(state.old, m.key), m.more);
      const b = document.createElement("button");
      b.type = "button"; b.className = "kpi"; b.setAttribute("aria-pressed", m.key === state.measure);
      b.title = m.explain;
      const unit = m.unit === "veces" || m.unit === "%" || m.unit === "USD" ? "" : `<small>${SHORT[m.unit] || m.unit}</small>`;
      b.innerHTML = `<span class="name">${m.name}</span><span class="val">${now == null ? "—" : fmt(now, m.unit, true)}${now == null ? "" : unit}</span>` +
        (now == null ? '<span class="delta">falta revisar</span>' : c ? `<span class="delta ${c.cls}">${c.cls ? c.text + (c.good ? " mejor" : " peor") : "igual"}</span>` :
         `<span class="delta">${state.old ? "sin dato en la " + state.old : "primera medición"}</span>`) +
        (vs.length > 1 ? "<canvas></canvas>" : "");
      b.onclick = () => { state.measure = m.key; render(); };
      box.append(b);
      if (vs.length > 1) charts.push(new Chart(b.querySelector("canvas"), {type: "line",
        data: {labels: vs, datasets: [{data: vs.map(v => at(v, m.key)), borderColor: css("--ocean"), borderWidth: 2,
          pointRadius: vs.map(v => v === state.now ? 3 : 0), pointBackgroundColor: css("--ocean"), tension: .3}]},
        options: {maintainAspectRatio: false, events: [], plugins: {legend: {display: false}, tooltip: {enabled: false}},
          scales: {x: {display: false}, y: {display: false}}}}));
    }
  }
  // version by version, with how to read it
  let trend;
  function trendChart() {
    const m = byKey[state.measure], vs = D.versions;
    document.getElementById("trend-title").textContent = `${m.name}, versión por versión`;
    const sets = modes.map(md => ({label: modeName(md), data: vs.map(v => at(v, m.key, md)),
      backgroundColor: vs.map(v => md === state.mode && v === state.now ? (md === "clean" ? css("--clean") : css("--gentle")) :
        (md === "clean" ? css("--clean") : css("--gentle")) + (md === state.mode ? "88" : "55")),
      borderRadius: 8, maxBarThickness: 70}));
    if (trend) trend.destroy();
    trend = new Chart(document.getElementById("trend"), {type: "bar", data: {labels: vs, datasets: sets},
      options: {maintainAspectRatio: false, plugins: {legend: {display: modes.length > 1, labels: {usePointStyle: true}},
        tooltip: {callbacks: {title: c => "Versión " + c[0].label, label: c => ` ${c.dataset.label}: ${fmt(c.parsed.y, m.unit)}`}}},
        scales: {x: {grid: {display: false}}, y: {beginAtZero: true, grid: {color: css("--line")},
          ticks: {callback: v => fmt(v, m.unit, true)}}}}});
    const vals = inMode().map(v => [v, at(v, m.key)]).filter(([, x]) => x != null);
    const best = vals.length ? vals.reduce((a, b) => ((b[1] > a[1]) === m.more ? b : a)) : null;
    const c = change(at(state.now, m.key), at(state.old, m.key), m.more);
    document.getElementById("read").innerHTML = `<h3>Cómo leer este gráfico</h3><p>${m.explain}</p>` +
      `<p class="rule">${m.more ? "Más alto es mejor." : "Más bajo es mejor."}</p>` +
      `<ul class="facts"><li><span>Versión ${state.now}</span><span>${fmt(at(state.now, m.key), m.unit)}</span></li>` +
      (state.old ? `<li><span>Versión ${state.old}</span><span>${fmt(at(state.old, m.key), m.unit)}</span></li>` +
        `<li><span>Cambio</span><span>${c ? (c.cls ? `${c.text} (${c.good ? "mejor" : "peor"})` : "igual") : "—"}</span></li>` : "") +
      (best && vals.length > 1 ? `<li><span>La mejor hasta ahora</span><span>${best[0]}</span></li>` : "") + "</ul>";
  }
  // the crew
  const crewKeys = ["consumo", "tiempo", "dobles", "tropiezos"];
  const crewTabs = document.getElementById("crew-tabs");
  for (const k of crewKeys) {
    const b = document.createElement("button"); b.type = "button"; b.textContent = byKey[k].name; b.dataset.key = k;
    b.onclick = () => { state.crew = k; crew(); }; crewTabs.append(b);
  }
  function crew() {
    crewTabs.querySelectorAll("button").forEach(b => b.setAttribute("aria-pressed", b.dataset.key === state.crew));
    const m = byKey[state.crew], comps = at(state.now, "componentes") || {}, prev = at(state.old, "componentes") || {};
    const rows = Object.entries(comps).sort((a, b) => b[1][m.key] - a[1][m.key]);
    const total = rows.reduce((t, [, c]) => t + c[m.key], 0);
    const max = Math.max(...rows.map(([, c]) => c[m.key]), 0) || 1;
    const top = rows[0];
    document.getElementById("crew-sub").textContent = top && total ?
      `Cada skill del plugin es un miembro de la tripulación. En la ${state.now}, ${D.crew[top[0]]} (${D.components[top[0]].toLowerCase()}) ` +
      `se lleva el ${Math.round(top[1][m.key] / total * 100)} % de ${m.name.toLowerCase() === "consumo" ? "lo que procesa la prueba" : "esta medida"}: ` +
      `ahí es donde más rinde mejorar algo.` : `Ningún miembro de la tripulación ${m.key === "dobles" ? "repitió trabajo" : "se tropezó"} en la ${state.now}.`;
    document.getElementById("crew").innerHTML = rows.map(([n, c]) => {
      const ch = change(c[m.key], prev[n] ? prev[n][m.key] : null, false);
      return `<div class="member"><div class="who"><b>${D.crew[n]}</b><span>${D.components[n]}</span></div>` +
        `<div class="track"><span style="width:${Math.max(c[m.key] / max * 100, c[m.key] ? 2 : 0)}%"></span></div>` +
        `<div class="num"><b>${fmt(c[m.key], m.unit)}</b>${ch && ch.cls ? `<span class="delta ${ch.cls}">${ch.text}</span>` : ""}</div></div>`;
    }).join("");
  }
  // gentle-ai against clean
  function gentle() {
    const v = state.now, c = S[v].clean, g = S[v]["gentle-ai"];
    const box = document.getElementById("gentle");
    if (!c || !g) { box.hidden = true; return; }
    box.hidden = false;
    const keys = ["costo", "tiempo", "consumo", "dobles", "tropiezos"];
    let better = 0, worse = 0;
    document.getElementById("pair").innerHTML = keys.map(k => {
      const m = byKey[k], max = Math.max(c[k], g[k]) || 1, ch = change(g[k], c[k], m.more);
      if (ch && ch.cls) ch.good ? better++ : worse++;
      return `<div class="pair-row"><b>${m.name}</b><div class="bars"><div class="c" style="width:${Math.max(c[k] / max * 100, 1)}%"></div>` +
        `<div class="g" style="width:${Math.max(g[k] / max * 100, 1)}%"></div></div>` +
        `<span class="num"><b>${fmt(c[k], m.unit, m.unit !== "USD")}</b> contra <b>${fmt(g[k], m.unit, m.unit !== "USD")}</b>` +
        `${m.unit === "USD" || m.unit === "veces" ? "" : " " + (SHORT[m.unit] || m.unit)}</span></div>`;
    }).join("");
    document.getElementById("gentle-sub").textContent = `El mismo trabajo en la ${v}, con Claude Code limpio (como lo usa la mayoría ` +
      `de los docentes) y con gentle-ai. gentle-ai salió mejor en ${better} y peor en ${worse} de ${keys.length} medidas. ` +
      `Con una sola prueba de cada uno, una diferencia chica puede ser azar: lo que decide es la revisión de los documentos.`;
  }
  function render() {
    charts.splice(0).forEach(c => c.destroy());
    modeBox.querySelectorAll("button").forEach(b => b.setAttribute("aria-pressed", b.dataset.mode === state.mode));
    story(); kpis(); trendChart(); crew(); gentle();
  }
  resetVersions();
  render();
}
</script>
</body>
</html>
"""
