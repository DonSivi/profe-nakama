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


def write_html(runs, path):
    data = {"summary": summarize(runs), "components": COMPONENTS,
            "dimensions": [{"key": k, "label": label, "unit": unit, "better": "más" if better else "menos"}
                           for k, label, unit, _, better in DIMENSIONS],
            "quality": [{"key": k, "label": label, "unit": unit, "better": "más" if better else "menos"}
                        for k, label, unit, better in QUALITY]}
    page = HTML.replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/"))
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(page, encoding="utf-8")


HTML = """<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Benchmarks profe-nakama</title>
<script src="https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.min.js"></script>
<style>
:root { --bg: #f7f5f0; --card: #ffffff; --ink: #1f2430; --soft: #5d6575; --line: #e3dfd6; --accent: #d9480f;
        --clean: #1c7ed6; --gentle: #e8590c; --good: #2b8a3e; --bad: #c92a2a; }
@media (prefers-color-scheme: dark) { :root { --bg: #15171c; --card: #1e2128; --ink: #eceef2; --soft: #a3aab8;
        --line: #2e323b; --accent: #ff8a4c; --clean: #4dabf7; --gentle: #ff922b; --good: #51cf66; --bad: #ff6b6b; } }
* { box-sizing: border-box; }
body { margin: 0; background: var(--bg); color: var(--ink); font: 15px/1.5 system-ui, -apple-system, "Segoe UI", sans-serif; }
header { padding: 28px 16px 8px; max-width: 1100px; margin: 0 auto; }
h1 { margin: 0; font-size: 26px; } h1 span { color: var(--accent); }
.sub { color: var(--soft); margin-top: 4px; }
main { max-width: 1100px; margin: 0 auto; padding: 8px 16px 40px; }
.bar { display: flex; flex-wrap: wrap; gap: 8px; margin: 16px 0; align-items: center; }
.tab { border: 1px solid var(--line); background: var(--card); color: var(--ink); padding: 7px 14px; border-radius: 999px;
       cursor: pointer; font: inherit; }
.tab[aria-pressed="true"] { background: var(--ink); color: var(--bg); border-color: var(--ink); }
select { font: inherit; padding: 6px 10px; border-radius: 8px; border: 1px solid var(--line); background: var(--card); color: var(--ink); }
.cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 12px; margin: 8px 0 20px; }
.card { background: var(--card); border: 1px solid var(--line); border-radius: 14px; padding: 14px; }
.card b { display: block; font-size: 24px; } .card small { color: var(--soft); }
.good { color: var(--good); } .bad { color: var(--bad); }
.panel { background: var(--card); border: 1px solid var(--line); border-radius: 14px; padding: 16px; margin-bottom: 16px; }
.chart { position: relative; height: 320px; }
table { width: 100%; border-collapse: collapse; font-variant-numeric: tabular-nums; }
th, td { text-align: right; padding: 7px 8px; border-bottom: 1px solid var(--line); white-space: nowrap; }
th:first-child, td:first-child { text-align: left; }
.scroll { overflow-x: auto; }
.empty { color: var(--soft); padding: 40px 0; text-align: center; }
</style>
</head>
<body>
<header>
  <h1>profe-nakama <span>benchmarks</span></h1>
  <div class="sub">Cada versión hace el mismo trabajo de prueba. Los números suman todos los escenarios medidos.</div>
</header>
<main>
  <div class="bar" id="tabs" role="toolbar" aria-label="Dimensión"></div>
  <div class="bar">
    <label>Componente <select id="component"></select></label>
    <label>Modo <select id="mode"></select></label>
  </div>
  <div class="cards" id="cards"></div>
  <div class="panel"><div class="chart"><canvas id="chart" aria-label="Gráfico por versión"></canvas></div></div>
  <div class="panel scroll"><table id="table"></table></div>
</main>
<script>
const DATA = __DATA__;
const versions = Object.keys(DATA.summary);
const modes = [...new Set(versions.flatMap(v => Object.keys(DATA.summary[v])))];
const dims = [...DATA.dimensions, {key: "costo", label: "Costo", unit: "USD", better: "menos"}, ...DATA.quality];
const state = {dim: dims[0].key, component: "todos", mode: modes.includes("clean") ? "clean" : modes[0]};
const modeName = m => m === "clean" ? "Claude limpio" : "Con gentle-ai";
const css = name => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
const fmt = (x, unit) => x == null ? "—" : unit === "USD" ? "US$ " + x.toFixed(2) : unit.startsWith("%") ? Math.round(x) + " %" :
  (Math.abs(x) >= 100 ? Math.round(x).toLocaleString("es") : (+x.toFixed(1)).toLocaleString("es"));

function value(version, mode, dim, component) {
  const s = (DATA.summary[version] || {})[mode];
  if (!s) return null;
  if (dim.key === "costo") return component === "todos" ? s.cost : null;
  if (DATA.quality.some(q => q.key === dim.key)) return component === "todos" ? (s.quality[dim.key] ?? null) : null;
  if (component === "todos") return s.total[dim.key];
  return (s.components[component] || {})[dim.key] ?? null;
}

function render() {
  const dim = dims.find(d => d.key === state.dim);
  document.querySelectorAll(".tab").forEach(b => b.setAttribute("aria-pressed", b.dataset.key === state.dim));
  const latest = versions.filter(v => DATA.summary[v][state.mode]).slice(-1)[0];
  const cards = document.getElementById("cards");
  cards.innerHTML = "";
  const shown = versions.filter(v => DATA.summary[v][state.mode]);
  const prev = shown[shown.length - 2];
  for (const d of dims) {
    const now = latest ? value(latest, state.mode, d, state.component) : null;
    const old = prev ? value(prev, state.mode, d, state.component) : null;
    let change = "";
    if (now != null && old != null && old !== 0 && now !== old) {
      const better = (now > old) === (d.better === "más");
      change = `<small class="${better ? "good" : "bad"}">${now > old ? "▲" : "▼"} ${Math.abs((now - old) / old * 100).toFixed(0)} % vs ${prev}</small>`;
    }
    cards.insertAdjacentHTML("beforeend", `<div class="card"><small>${d.label}</small><b>${fmt(now, d.unit)}</b><small>${d.unit}</small><br>${change}</div>`);
  }
  const datasets = modes.map(m => ({label: modeName(m), data: versions.map(v => value(v, m, dim, state.component)),
    backgroundColor: m === "clean" ? css("--clean") : css("--gentle"), borderRadius: 6}));
  chart.data.labels = versions;
  chart.data.datasets = datasets;
  chart.options.plugins.title.text = `${dim.label} (${dim.unit}; mejor ${dim.better})`;
  chart.update();
  const table = document.getElementById("table");
  const names = Object.keys(DATA.components).filter(n => versions.some(v => (DATA.summary[v][state.mode] || {components: {}}).components[n]));
  const isQuality = dim.key === "costo" || DATA.quality.some(q => q.key === dim.key);
  let html = `<tr><th>${isQuality ? dim.label : "Componente"}</th>${versions.map(v => `<th>${v}</th>`).join("")}</tr>`;
  const rows = isQuality ? [["todos", "Total"]] : [...names.map(n => [n, DATA.components[n]]), ["todos", "Total"]];
  for (const [key, label] of rows) {
    html += `<tr><td>${label}</td>${versions.map(v => `<td>${fmt(value(v, state.mode, dim, key), dim.unit)}</td>`).join("")}</tr>`;
  }
  table.innerHTML = html;
}

const tabs = document.getElementById("tabs");
for (const d of dims) {
  const b = document.createElement("button");
  b.className = "tab"; b.textContent = d.label; b.dataset.key = d.key;
  b.onclick = () => { state.dim = d.key; render(); };
  tabs.append(b);
}
const comp = document.getElementById("component");
comp.innerHTML = `<option value="todos">Todos</option>` + Object.entries(DATA.components).map(([k, v]) => `<option value="${k}">${v}</option>`).join("");
comp.onchange = () => { state.component = comp.value; render(); };
const modeSel = document.getElementById("mode");
modeSel.innerHTML = modes.map(m => `<option value="${m}">${modeName(m)}</option>`).join("");
modeSel.value = state.mode;
modeSel.onchange = () => { state.mode = modeSel.value; render(); };
const chart = new Chart(document.getElementById("chart"), {type: "bar", data: {labels: [], datasets: []},
  options: {maintainAspectRatio: false, plugins: {title: {display: true, color: css("--ink")}, legend: {labels: {color: css("--ink")}}},
            scales: {x: {ticks: {color: css("--soft")}, grid: {display: false}}, y: {ticks: {color: css("--soft")}, grid: {color: css("--line")}, beginAtZero: true}}}});
if (!versions.length) document.querySelector("main").innerHTML = '<p class="empty">Todavía no hay mediciones.</p>';
else render();
</script>
</body>
</html>
"""
