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


def _compare(new, old, old_version, more_is_better):
    """What changed against the version before, in words: (text, verdict), verdict one of mejoró, empeoró, igual,
    primera, sin revisar."""
    if new is None:
        return "Se completa cuando el creador revisa los documentos.", "sin revisar"
    if old is None:
        return "Todavía no hay con qué comparar.", "primera"
    if new == old:
        return f"Lo mismo que la {old_version}.", "igual"
    word = "más" if new > old else "menos"
    amount = f"{_fmt(abs(new - old), '')}" if old == 0 else f"{abs(new - old) / old * 100:.0f} %"
    return f"{amount} {word} que la {old_version}.", "mejoró" if (new > old) == more_is_better else "empeoró"


# The questions the page answers, in the creator's words: title, unit, how to read it, whether more is better,
# what it means.
QUESTIONS = [
    ("¿Cuánto cuesta?", "USD", lambda s: s["cost"], False,
     "Lo que gastó la prueba completa del plan de Claude."),
    ("¿Cuánto tarda?", "min", lambda s: s["total"]["tiempo"], False,
     "Minutos que trabajó Claude, sin contar lo que tarda el docente en responder."),
    ("¿Repite trabajo?", "veces", lambda s: s["total"]["dobles"], False,
     "Veces que volvió a hacer algo que ya había salido bien, como generar otra vez el mismo documento."),
    ("¿Se tropieza?", "veces", lambda s: s["total"]["errores"] + s["total"]["reintentos"], False,
     "Comandos que fallaron, más las veces que tuvo que reintentarlos."),
    ("¿Sale bien a la primera?", "%", lambda s: s["quality"].get("primera"), True,
     "Componentes que el creador aprobó sin pedir cambios, según su revisión."),
]
NOTE = {"mejoró": "¡Mejoró!", "empeoró": "Empeoró", "igual": "Igual", "primera": "Primera nota", "sin revisar": "Falta revisar"}


def _esc(text):
    return str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _value(x, unit):
    if x is None:
        return "—"
    if unit == "USD":
        return "US$ " + f"{x:.2f}".replace(".", ",")
    if unit == "%":
        return f"{x:.0f} %"
    if unit == "veces" and x == 1:
        return "1 vez"
    return f"{_fmt(x, '')} {unit}"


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
    """Every figure the page draws, per version and mode, in plain units."""
    out = {}
    for version, modes in summary.items():
        out[version] = {}
        for mode, s in modes.items():
            out[version][mode] = {
                "costo": s["cost"], "tiempo": s["total"]["tiempo"], "dobles": s["total"]["dobles"],
                "tropiezos": s["total"]["errores"] + s["total"]["reintentos"], "consumo": s["total"]["consumo"],
                "primera": s["quality"].get("primera"),
                "componentes": {n: c["consumo"] for n, c in s["components"].items() if n in COMPONENTS}}
    return out


# The measures, in the creator's words: key, question, unit, whether more is better, what it means.
MEASURES = [
    ("costo", "¿Cuánto cuesta?", "USD", False, "Lo que gastó la prueba completa del plan de Claude."),
    ("tiempo", "¿Cuánto tarda?", "min", False, "Minutos que trabajó Claude, sin contar lo que tarda el docente en responder."),
    ("dobles", "¿Repite trabajo?", "veces", False,
     "Veces que volvió a hacer algo que ya había salido bien, como generar otra vez el mismo documento."),
    ("tropiezos", "¿Se tropieza?", "veces", False, "Comandos que fallaron, más las veces que tuvo que reintentarlos."),
    ("primera", "¿Sale bien a la primera?", "%", True,
     "Componentes que el creador aprobó sin pedir cambios, según su revisión."),
]


def page(runs):
    """The report card of each version: the figures in words, with interactive charts to explore them."""
    summary = summarize(runs)
    if not summary:
        return PAGE.replace("__TITLE__", "Benchmarks de profe-nakama").replace("__LEAD__", "Todavía no hay mediciones. "
                            "Aparecen acá después de medir una versión.").replace("__VERDICT__", "Sin notas todavía") \
            .replace("__DATA__", "null").replace("__VERSION__", "")
    mode = _mode(summary)
    versions = [v for v in summary if mode in summary[v]]
    latest = versions[-1]
    before = versions[-2] if len(versions) > 1 else None
    now, old = summary[latest][mode], (summary[before][mode] if before else None)
    work = _work(now["scenarios"])
    series = _series(summary)
    better = worse = 0
    if before:
        for key, _, _, more_better, _ in MEASURES:
            n, o = series[latest][mode][key], series[before][mode][key]
            if n is not None and o is not None and n != o:
                if (n > o) == more_better:
                    better += 1
                else:
                    worse += 1
    if not before:
        verdict = "Primeras notas: el punto de partida"
    elif better > worse:
        verdict = f"Mejoró en {better} de {better + worse} medidas"
    elif worse > better:
        verdict = f"Empeoró en {worse} de {better + worse} medidas"
    else:
        verdict = "Quedó parecida a la anterior"
    lead = (f"Las notas de la versión {latest}, comparada con la {before}." if before else
            f"Las primeras notas de profe-nakama: la versión {latest}.")
    lead += (f" Cada versión hace el mismo trabajo de prueba, {_esc(work)}, en Claude Code "
             f"{'sin gentle-ai, como lo usa la mayoría de los docentes' if mode == 'clean' else 'con gentle-ai'}.")
    data = {"latest": latest, "before": before, "mode": mode, "versions": versions, "series": series,
            "components": COMPONENTS,
            "measures": [{"key": k, "q": q, "unit": u, "more": m, "explain": e} for k, q, u, m, e in MEASURES]}
    return (PAGE.replace("__TITLE__", f"Benchmarks de profe-nakama {latest}").replace("__LEAD__", lead)
            .replace("__VERDICT__", verdict).replace("__VERSION__", latest)
            .replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")))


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
<link href="https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,500;12..96,800&family=Atkinson+Hyperlegible:wght@400;700&display=swap" rel="stylesheet">
<script src="https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.min.js"></script>
<style>
:root {
  --sea: #0f2f4f; --sea-2: #174a73; --foam: #eef5f9; --paper: #ffffff; --ink: #14263b; --soft: #5a6b80;
  --line: #dbe5ee; --straw: #f2c14e; --red: #d7263d; --good: #1f9d55; --bad: #d7263d; --wave: #62b6cb;
  --clean: #174a73; --gentle: #f2a93b;
}
@media (prefers-color-scheme: dark) {
  :root { --foam: #0b1726; --paper: #12233a; --ink: #e9f1f8; --soft: #9fb3c8; --line: #22374f;
          --good: #4cd38a; --bad: #ff6b7d; --clean: #62b6cb; --gentle: #f2c14e; }
}
* { box-sizing: border-box; }
body { margin: 0; background: var(--foam); color: var(--ink); font: 16px/1.55 "Atkinson Hyperlegible", system-ui, sans-serif; }
h1, h2, .big, .verdict { font-family: "Bricolage Grotesque", "Atkinson Hyperlegible", system-ui, sans-serif; }
.hero { background: var(--sea); color: #f4f8fb; position: relative; overflow: hidden; }
.hero::after { content: ""; position: absolute; right: -60px; bottom: -120px; width: 340px; height: 340px; border-radius: 50%;
  background: radial-gradient(circle at 50% 50%, var(--straw) 0 54%, var(--red) 54% 62%, var(--straw) 62% 100%);
  opacity: .9; }
.hero-in { max-width: 1080px; margin: 0 auto; padding: 44px 20px 40px; position: relative; z-index: 1; }
.chip { display: inline-block; background: var(--straw); color: var(--sea); font-weight: 700; border-radius: 99px;
  padding: 3px 12px; font-size: .9rem; }
h1 { font-size: clamp(2rem, 5vw, 3.2rem); line-height: 1.05; margin: 14px 0 10px; font-weight: 800; max-width: 14ch; }
.verdict { font-size: clamp(1.2rem, 2.6vw, 1.6rem); color: var(--straw); margin: 0 0 12px; font-weight: 500; max-width: 26ch; }
.lead { max-width: 60ch; margin: 0; color: #c9d8e6; }
main { max-width: 1080px; margin: -24px auto 0; padding: 0 20px 56px; position: relative; z-index: 2; }
.kpis { display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap: 12px; }
.kpi { background: var(--paper); border-radius: 14px; padding: 16px 16px 12px; border: 1px solid var(--line);
  border-top: 4px solid var(--wave); display: flex; flex-direction: column; }
.kpi[data-key="costo"] { border-top-color: var(--straw); } .kpi[data-key="primera"] { border-top-color: var(--red); }
.kpi h2 { font-size: 1rem; margin: 0; font-weight: 500; color: var(--soft); }
.big { font-size: 2rem; font-weight: 800; margin: 2px 0 4px; font-variant-numeric: tabular-nums; }
.pill { align-self: flex-start; font-size: .82rem; font-weight: 700; padding: 2px 9px; border-radius: 99px;
  background: var(--line); color: var(--soft); }
.pill.good { background: color-mix(in srgb, var(--good) 16%, transparent); color: var(--good); }
.pill.bad { background: color-mix(in srgb, var(--bad) 14%, transparent); color: var(--bad); }
.kpi p { font-size: .86rem; color: var(--soft); margin: 8px 0 0; }
.spark { height: 38px; margin-top: 8px; }
.panel { background: var(--paper); border: 1px solid var(--line); border-radius: 18px; padding: 22px; margin-top: 18px; }
.panel h2 { font-size: 1.45rem; margin: 0 0 4px; font-weight: 800; }
.sub { color: var(--soft); margin: 0 0 16px; max-width: 64ch; }
.seg { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 14px; }
.seg button { font: inherit; font-size: .92rem; border: 1px solid var(--line); background: transparent; color: var(--ink);
  padding: 6px 13px; border-radius: 99px; cursor: pointer; }
.seg button[aria-pressed="true"] { background: var(--sea-2); color: #fff; border-color: var(--sea-2); }
.seg button:focus-visible { outline: 3px solid var(--straw); outline-offset: 2px; }
.how { background: var(--foam); border-radius: 12px; padding: 10px 14px; margin: 12px 0 0; color: var(--soft); font-size: .92rem; }
.how b { color: var(--ink); }
.chart { position: relative; height: 300px; }
.split { display: grid; grid-template-columns: 260px 1fr; gap: 24px; align-items: center; }
.donut { position: relative; height: 240px; }
.legend { list-style: none; margin: 0; padding: 0; }
.legend li { display: grid; grid-template-columns: 14px 1fr auto; gap: 10px; align-items: center; padding: 8px 0;
  border-bottom: 1px solid var(--line); }
.legend li:last-child { border-bottom: 0; }
.dot { width: 14px; height: 14px; border-radius: 4px; }
.legend .pct { font-weight: 700; font-variant-numeric: tabular-nums; }
.foot { color: var(--soft); font-size: .85rem; margin-top: 28px; }
@media (max-width: 720px) { .split { grid-template-columns: 1fr; } .hero::after { width: 200px; height: 200px; right: -70px; bottom: -90px; } }
@media (prefers-reduced-motion: reduce) { * { animation: none !important; transition: none !important; } }
</style>
</head>
<body>
<header class="hero"><div class="hero-in">
  <span class="chip">Versión __VERSION__</span>
  <h1>Benchmarks de profe-nakama</h1>
  <p class="verdict">__VERDICT__</p>
  <p class="lead">__LEAD__</p>
</div></header>
<main>
  <section class="kpis" id="kpis" aria-label="Notas de la versión"></section>
  <section class="panel" id="history">
    <h2>Versión por versión</h2>
    <p class="sub">Elegí qué querés ver. Pasá el mouse sobre una barra para ver el valor exacto.</p>
    <div class="seg" id="seg" role="toolbar" aria-label="Medida"></div>
    <div class="chart"><canvas id="trend" aria-label="Gráfico por versión" role="img"></canvas></div>
    <p class="how" id="how"></p>
  </section>
  <section class="panel" id="parts">
    <h2>¿Qué parte gasta más?</h2>
    <p class="sub" id="parts-sub"></p>
    <div class="split"><div class="donut"><canvas id="donut" aria-label="Consumo por componente" role="img"></canvas></div>
    <ul class="legend" id="legend"></ul></div>
  </section>
  <section class="panel" id="gentle" hidden>
    <h2>¿Hace diferencia gentle-ai?</h2>
    <p class="sub">El mismo trabajo, con Claude Code limpio y con gentle-ai. Cada barra compara gentle-ai contra Claude
      limpio: 100 % es igual, más de 100 % es más. Con una sola prueba de cada uno, una diferencia chica puede ser azar:
      lo que decide es la revisión de los documentos.</p>
    <div class="chart"><canvas id="pair" aria-label="Claude limpio contra gentle-ai" role="img"></canvas></div>
  </section>
  <p class="foot">Se mide solo al cambiar de versión, con un docente simulado que aprueba todo; la calidad la revisa el
    creador. Los números están en benchmarks/results.json.</p>
</main>
<script>
const D = __DATA__;
const css = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
const num = (x, d = 1) => x == null ? "—" : x.toLocaleString("es-CR", {maximumFractionDigits: d, minimumFractionDigits: 0});
function show(x, unit) {
  if (x == null) return "—";
  if (unit === "USD") return "US$ " + x.toLocaleString("es-CR", {minimumFractionDigits: 2, maximumFractionDigits: 2});
  if (unit === "%") return Math.round(x) + " %";
  if (unit === "veces") return x === 1 ? "1 vez" : num(x, 0) + " veces";
  return num(x) + " " + unit;
}
if (D) {
  Chart.defaults.font.family = '"Atkinson Hyperlegible", system-ui, sans-serif';
  Chart.defaults.color = css("--soft");
  const S = D.series, M = D.measures, mode = D.mode;
  const at = (v, key, m = mode) => (S[v][m] || {})[key] ?? null;
  // The five marks
  const kpis = document.getElementById("kpis");
  for (const m of M) {
    const now = at(D.latest, m.key), old = D.before ? at(D.before, m.key) : null;
    let pill = '<span class="pill">Primera medición</span>';
    if (now == null) pill = '<span class="pill">Falta revisar</span>';
    else if (old != null && now === old) pill = `<span class="pill">Igual que la ${D.before}</span>`;
    else if (old != null) {
      const good = (now > old) === m.more;
      const amount = old === 0 ? num(Math.abs(now - old), 0) : Math.round(Math.abs(now - old) / old * 100) + " %";
      pill = `<span class="pill ${good ? "good" : "bad"}">${now > old ? "▲" : "▼"} ${amount} ${good ? "mejor" : "peor"}</span>`;
    }
    const el = document.createElement("article");
    el.className = "kpi"; el.dataset.key = m.key;
    el.innerHTML = `<h2>${m.q}</h2><div class="big">${now == null ? "—" : show(now, m.unit)}</div>${pill}<p>${m.explain}</p>` +
      (D.versions.length > 1 ? '<div class="spark"><canvas></canvas></div>' : "");
    kpis.append(el);
    if (D.versions.length > 1) new Chart(el.querySelector("canvas"), {type: "line",
      data: {labels: D.versions, datasets: [{data: D.versions.map(v => at(v, m.key)), borderColor: css("--wave"),
        backgroundColor: css("--wave"), tension: .35, pointRadius: 2, borderWidth: 2}]},
      options: {maintainAspectRatio: false, plugins: {legend: {display: false},
        tooltip: {callbacks: {label: c => show(c.parsed.y, m.unit)}}}, scales: {x: {display: false}, y: {display: false}}}});
  }
  // Version by version
  const extra = [{key: "consumo", q: "¿Cuánto procesa?", unit: "mil tokens", more: false,
    explain: "Todo el texto que Claude leyó y escribió, en miles de tokens: lo que más pesa en el costo."}];
  const all = [...M, ...extra];
  const modes = [...new Set(D.versions.flatMap(v => Object.keys(S[v])))];
  const color = m => m === "clean" ? css("--clean") : css("--gentle");
  const label = m => m === "clean" ? "Claude limpio" : "Con gentle-ai";
  const trend = new Chart(document.getElementById("trend"), {type: "bar", data: {labels: D.versions, datasets: []},
    options: {maintainAspectRatio: false, plugins: {legend: {display: modes.length > 1},
      tooltip: {callbacks: {title: c => "Versión " + c[0].label}}},
      scales: {x: {grid: {display: false}}, y: {beginAtZero: true, grid: {color: css("--line")}}}}});
  const seg = document.getElementById("seg");
  function pick(m) {
    seg.querySelectorAll("button").forEach(b => b.setAttribute("aria-pressed", b.dataset.key === m.key));
    trend.data.datasets = modes.map(md => ({label: label(md), data: D.versions.map(v => at(v, m.key, md)),
      backgroundColor: color(md), borderRadius: 8, maxBarThickness: 64}));
    trend.options.plugins.tooltip.callbacks.label = c => `${c.dataset.label}: ${show(c.parsed.y, m.unit)}`;
    trend.update();
    document.getElementById("how").innerHTML = `<b>${m.q}</b> ${m.explain} ${m.more ? "Más alto es mejor." : "Más bajo es mejor."}`;
  }
  for (const m of all) {
    const b = document.createElement("button");
    b.type = "button"; b.textContent = m.q.replace(/[¿?]/g, ""); b.dataset.key = m.key;
    b.onclick = () => pick(m); seg.append(b);
  }
  pick(all[0]);
  // The parts
  const comps = Object.entries(at(D.latest, "componentes") || {}).sort((a, b) => b[1] - a[1]);
  const total = comps.reduce((t, [, v]) => t + v, 0) || 1;
  const palette = [css("--sea-2"), css("--straw"), css("--red"), css("--wave"), "#8a5cf6", "#2bb673", "#ff8c42", "#9aa5b1", "#c06c84", "#6c8ead"];
  if (comps.length) {
    document.getElementById("parts-sub").textContent = `${D.components[comps[0][0]]} se lleva el ${Math.round(comps[0][1] / total * 100)} % ` +
      `de todo lo que procesa la versión ${D.latest}: ahí es donde más rinde mejorar algo.`;
    new Chart(document.getElementById("donut"), {type: "doughnut",
      data: {labels: comps.map(([n]) => D.components[n]), datasets: [{data: comps.map(([, v]) => v),
        backgroundColor: palette, borderColor: css("--paper"), borderWidth: 3}]},
      options: {maintainAspectRatio: false, cutout: "62%", plugins: {legend: {display: false},
        tooltip: {callbacks: {label: c => `${c.label}: ${Math.round(c.parsed / total * 100)} %`}}}}});
    document.getElementById("legend").innerHTML = comps.map(([n, v], i) =>
      `<li><span class="dot" style="background:${palette[i % palette.length]}"></span><span>${D.components[n]}</span>` +
      `<span class="pct">${Math.round(v / total * 100)} %</span></li>`).join("");
  } else document.getElementById("parts").hidden = true;
  // gentle-ai against clean
  const pair = S[D.latest];
  if (pair.clean && pair["gentle-ai"]) {
    document.getElementById("gentle").hidden = false;
    const keys = all.filter(m => m.key !== "primera" && pair.clean[m.key]);
    new Chart(document.getElementById("pair"), {type: "bar",
      data: {labels: keys.map(m => m.q.replace(/[¿?]/g, "")), datasets: [{label: "Con gentle-ai",
        data: keys.map(m => Math.round(pair["gentle-ai"][m.key] / pair.clean[m.key] * 100)),
        backgroundColor: keys.map(m => pair["gentle-ai"][m.key] <= pair.clean[m.key] ? css("--good") : css("--bad")), borderRadius: 8}]},
      options: {indexAxis: "y", maintainAspectRatio: false, plugins: {legend: {display: false},
        tooltip: {callbacks: {label: c => { const m = keys[c.dataIndex];
          return `Limpio ${show(pair.clean[m.key], m.unit)} · gentle-ai ${show(pair["gentle-ai"][m.key], m.unit)} (${c.parsed.x} %)`; }}}},
        scales: {x: {beginAtZero: true, suggestedMax: 140, ticks: {callback: v => v + " %"}, grid: {color: css("--line")}},
                 y: {grid: {display: false}}}}});
  }
}
</script>
</body>
</html>
"""
