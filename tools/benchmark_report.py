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


def page(runs):
    """The report as a report card: each version gets its marks, in words, against the version before it."""
    summary = summarize(runs)
    if not summary:
        return PAGE.replace("__TITLE__", "Boletín de profe-nakama").replace(
            "__BODY__", '<p class="lead">Todavía no hay mediciones. Aparecen acá después de medir una versión.</p>')
    mode = _mode(summary)
    versions = [v for v in summary if mode in summary[v]]
    latest = versions[-1]
    before = versions[-2] if len(versions) > 1 else None
    now, old = summary[latest][mode], (summary[before][mode] if before else None)
    work = _work(now["scenarios"])
    lead = (f"Las notas de la versión {latest}, comparada con la {before}." if before else
            f"Las primeras notas de profe-nakama: la versión {latest}.")
    body = [f'<p class="lead">{lead} Cada versión hace el mismo trabajo de prueba, {_esc(work)}, en Claude Code '
            f'{"sin gentle-ai, como lo usa la mayoría de los docentes" if mode == "clean" else "con gentle-ai"}.</p>',
            '<section class="card" aria-label="Notas de la versión">']
    for title, unit, read, more_better, explain in QUESTIONS:
        value = read(now)
        text, verdict = _compare(value, read(old) if old else None, before, more_better)
        body.append(f'<div class="line {verdict.replace(" ", "-")}"><div class="q"><h2>{title}</h2>'
                    f'<p>{explain}</p></div><p class="v">{_value(value, unit)}</p>'
                    + ("" if verdict == "primera" else      # the first marks have nothing to compare with
                       f'<p class="note"><span class="hand">{NOTE[verdict]}</span> {_esc(text)}</p>') + "</div>")
    body.append("</section>")

    comps = {n: c for n, c in now["components"].items() if n in COMPONENTS}
    total = sum(c["consumo"] for c in comps.values()) or 1
    ranked = sorted(comps.items(), key=lambda kv: -kv[1]["consumo"])
    if ranked:
        top, top_c = ranked[0]
        body.append(f'<section><h3>¿Qué parte gasta más?</h3><p class="sub">{COMPONENTS[top]} se lleva el '
                    f'{top_c["consumo"] / total * 100:.0f} % del consumo: ahí es donde más rinde mejorar algo.</p>'
                    '<ul class="shares">')
        for name, c in ranked:
            share = c["consumo"] / total * 100
            body.append(f'<li><span class="name">{COMPONENTS[name]}</span><span class="track" aria-hidden="true">'
                        f'<span style="width:{max(share, 0.8):.1f}%"></span></span><span class="num">{share:.0f} %</span></li>')
        body.append("</ul></section>")

    if len(versions) > 1:
        shown = versions[-4:]
        rows = "".join(f"<tr><th scope=\"row\">{t.strip('¿?').capitalize()}</th>"
                       + "".join(f"<td>{_value(r(summary[v][mode]), u)}</td>" for v in shown) + "</tr>"
                       for t, u, r, _, _ in QUESTIONS[:4])
        body.append('<section><h3>¿Cómo viene?</h3><p class="sub">Las últimas versiones, una al lado de la otra. '
                    'En todo esto, menos es mejor.</p><div class="scroll"><table><tr><td></td>'
                    + "".join(f'<th scope="col">{v}</th>' for v in shown) + f"</tr>{rows}</table></div></section>")

    pair = summary[latest]
    if "clean" in pair and "gentle-ai" in pair:
        c, g = pair["clean"], pair["gentle-ai"]
        rows = "".join(f"<tr><th scope=\"row\">{t.strip('¿?').capitalize()}</th><td>{_value(r(c), u)}</td>"
                       f"<td>{_value(r(g), u)}</td></tr>" for t, u, r, _, _ in QUESTIONS[:4])
        body.append('<section><h3>¿Hace diferencia gentle-ai?</h3><p class="sub">El mismo trabajo, con Claude Code '
                    'limpio y con gentle-ai. Con una sola prueba de cada uno, una diferencia chica puede ser azar: '
                    'lo que decide es la revisión de los documentos.</p><div class="scroll"><table><tr><td></td>'
                    '<th scope="col">Claude limpio</th><th scope="col">Con gentle-ai</th></tr>'
                    f"{rows}</table></div></section>")
    body.append('<p class="foot">Se mide solo al cambiar de versión, con un docente simulado que aprueba todo. '
                'La calidad la revisa el creador. Los números están en benchmarks/results.json.</p>')
    return PAGE.replace("__TITLE__", f"Boletín de profe-nakama {latest}").replace("__BODY__", "\n".join(body))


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
<link href="https://fonts.googleapis.com/css2?family=Atkinson+Hyperlegible:wght@400;700&family=Caveat:wght@600&display=swap" rel="stylesheet">
<style>
:root { --paper: #fbfcfe; --ink: #1b2b44; --soft: #5b6b82; --rule: #d6deea; --margin: #f2c4c4;
        --red: #d3302f; --green: #1e8a4c; --bar: #1b2b44; }
@media (prefers-color-scheme: dark) {
  :root { --paper: #16202e; --ink: #e7edf6; --soft: #9fb0c7; --rule: #2b3a50; --margin: #5a3036;
          --red: #ff7a72; --green: #5bd08a; --bar: #9fc0ff; } }
* { box-sizing: border-box; }
body { margin: 0; background: var(--paper); color: var(--ink);
       font: 17px/1.55 "Atkinson Hyperlegible", system-ui, sans-serif; }
main { max-width: 780px; margin: 0 auto; padding: 48px 20px 64px; }
h1 { font-size: 2.1rem; line-height: 1.15; margin: 0 0 10px; letter-spacing: -0.01em; }
.lead { color: var(--soft); max-width: 62ch; margin: 0 0 36px; }
.card { border-top: 2px solid var(--ink); margin-bottom: 48px; }
.line { display: grid; grid-template-columns: 1fr auto; column-gap: 24px; padding: 18px 0 16px;
        border-bottom: 1px solid var(--rule); }
.q h2 { font-size: 1.15rem; margin: 0 0 2px; }
.q p { margin: 0; color: var(--soft); font-size: 0.93rem; max-width: 52ch; }
.v { margin: 0; font-size: 1.7rem; font-weight: 700; text-align: right; font-variant-numeric: tabular-nums;
     white-space: nowrap; align-self: center; }
.note { grid-column: 1 / -1; margin: 8px 0 0; color: var(--soft); font-size: 0.93rem; }
.hand { font-family: "Caveat", "Bradley Hand", cursive; font-size: 1.55rem; line-height: 1; margin-right: 6px;
        display: inline-block; transform: rotate(-2deg); }
.mejoró .hand { color: var(--green); } .empeoró .hand { color: var(--red); }
.igual .hand, .primera .hand, .sin-revisar .hand { color: var(--soft); }
section + section { margin-top: 44px; }
h3 { font-size: 1.3rem; margin: 0 0 4px; }
.sub { color: var(--soft); margin: 0 0 16px; max-width: 62ch; }
.shares { list-style: none; margin: 0; padding: 0; }
.shares li { display: grid; grid-template-columns: minmax(120px, 190px) 1fr 3.2rem; gap: 14px; align-items: center;
             padding: 7px 0; }
.track { height: 10px; border-bottom: 1px solid var(--rule); position: relative; }
.track span { position: absolute; left: 0; bottom: -1px; height: 10px; background: var(--bar); border-radius: 2px; }
.num { text-align: right; font-variant-numeric: tabular-nums; }
.scroll { overflow-x: auto; }
table { border-collapse: collapse; width: 100%; font-variant-numeric: tabular-nums; }
th, td { padding: 10px 12px; border-bottom: 1px solid var(--rule); text-align: right; white-space: nowrap; }
th[scope="row"] { text-align: left; font-weight: 400; color: var(--soft); }
th[scope="col"] { font-weight: 700; }
.foot { margin-top: 56px; color: var(--soft); font-size: 0.85rem; }
@media (max-width: 540px) {
  main { padding-top: 32px; }
  h1 { font-size: 1.7rem; }
  .v { font-size: 1.35rem; }
  .shares li { grid-template-columns: 1fr 3rem; }
  .shares .track { grid-column: 1 / -1; grid-row: 2; }
}
</style>
</head>
<body>
<main>
<h1>Boletín de profe-nakama</h1>
__BODY__
</main>
</body>
</html>
"""
