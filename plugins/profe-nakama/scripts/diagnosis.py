"""Automatic part of chopper's diagnosis: runs every validator over a material folder and reports per document category.

Usage: python3 diagnosis.py <material folder> [--fonts <deck fonts>] [--out-of-scope "DNS,IP"] [--json]

Checks, per document:
- paquete: the file has two parts with the same name (a broken package Word may repair or misread);
- version: the plugin version stamp (stamp.py) is missing («versión desconocida») or older than the current one;
- tipo: the stamp says another kind of document than the folder it is in;
- idioma: some element is not marked as Spanish (language.py);
- nombre: the file name does not follow the naming rules of its category;
- paginas: the page checks of written documents fail (check_pages.py; not for the plan, whose rows may split);
- contenido: the text rules fail (content_checks.py: geographic names, AI-pattern case names, rubric levels and wording,
  centred short columns and «Total» rows, Markdown marks, figure numbering, «X no es Y» titles, «94%», glossary);
- presentacion: the slide checks fail (pptx_checks.py). The quality-round deck rules (cover, «Muchas gracias», table
  rows, stray dots, image and card heights, low-resolution images, text larger than the title, a repeated closing bar,
  slides per theme and per learning outcome) always run; text fit, sizes, overlaps, centring and the section number's
  glyph need --fonts, the job's fonts folder. The learning outcome of each theme is read from the job's Antología.
Per category: «carpeta» when the folder name is not the lower-case name the rules use.
Out of place: folders that are not deliverable folders, files no rule names inside them, and anything at the top of the
topic's hidden folder that no rule names (catalog.extras; creator, 2026-10-25).
Rules that need reading (content, scope, rubrics, wording) are reviewed by chopper itself, not here.
Exit 1 when there are findings, 0 when everything is clean.
"""
import contextlib
import io
import json
import re
import sys
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import language  # noqa: E402
import stamp  # noqa: E402

# Job order (luffy «Order of the work»): category -> (folder name, file pattern given the unit title).
CATEGORIES = [
    ("antología", lambda u: rf"Antología {re.escape(u)}\.docx"),
    ("resumen", lambda u: rf"Resumen {re.escape(u)}\.docx"),
    ("cuestionarios", lambda u: r"Cuestionario RA\d+\.docx"),
    ("practicas", lambda u: r"Práctica \d+ RA(\d+) - [^_]+\.docx"),
    ("presentaciones", lambda u: r"[^_]+\.pptx"),
    ("proyecto", lambda u: r"Proyecto Grupo \d+ - [^_]+\.docx"),
    ("examen", lambda u: r"Examen [^_]+\.docx"),
    ("planeamiento", lambda u: r"Plan de práctica pedagógica\.docx"),
]
NO_PAGE_CHECK = {"planeamiento"}
STAMP_KIND = {"antología": "antologia", "resumen": "resumen", "cuestionarios": "cuestionario", "practicas": "practica",
              "presentaciones": "presentacion", "proyecto": "proyecto", "examen": "examen", "planeamiento": "planeamiento"}
DISPLAY = {"antología": "Antología", "resumen": "Resumen", "cuestionarios": "Cuestionarios", "practicas": "Prácticas",
           "presentaciones": "Presentación", "proyecto": "Proyecto", "examen": "Examen", "planeamiento": "Planeamiento"}


def plain(text):
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()


def version_tuple(v):
    """«1.2.0» → (1, 2, 0); «Alfa» and «beta», the runs before the first stable version, come before every number."""
    return {"alfa": (-2,), "beta": (-1,)}.get((v or "").lower()) or tuple(int(x) for x in re.findall(r"\d+", v or ""))


def document_findings(path, category, unit, opts):
    out = []
    import zipfile
    names = zipfile.ZipFile(path).namelist()
    repeated = sorted({n for n in names if names.count(n) > 1})
    if repeated:
        out.append({"tipo": "paquete", "detalle": "el archivo tiene partes repetidas: " + ", ".join(repeated)})
    seal = stamp.read(path)
    if seal["documento"] and seal["documento"] != STAMP_KIND[category]:
        out.append({"tipo": "tipo", "detalle": f"está sellado como «{seal['documento']}» pero está en la carpeta de {category}"})
    current = stamp.plugin_version()
    if not seal["version"]:
        out.append({"tipo": "version", "detalle": "versión desconocida (hecho antes del sello o fuera del plugin)"})
    elif version_tuple(seal["version"]) < version_tuple(current):
        out.append({"tipo": "version", "detalle": f"hecho con la versión {seal['version']}; la actual es {current}"})
    bad = language.foreign(path)
    if bad:
        out.append({"tipo": "idioma", "detalle": "elementos no marcados en español: " + ", ".join(f"{k} ({v})" for k, v in bad.items())})
    name_rx = dict(CATEGORIES)[category](unit)
    m = re.fullmatch(name_rx, path.name)
    if not m:
        out.append({"tipo": "nombre", "detalle": f"el nombre no sigue la regla de {category}"})
    elif category == "practicas" and path.parent.name != f"RA{m.group(1)}":
        out.append({"tipo": "nombre", "detalle": f"la práctica es del RA{m.group(1)} pero está en la carpeta {path.parent.name}"})
    if path.suffix == ".docx" and category not in NO_PAGE_CHECK:
        import check_pages
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                _, problems = check_pages.check(path, {"antología": "antologia"}.get(category, category))
            for p in problems:
                out.append({"tipo": "paginas", "detalle": p})
        except Exception as exc:   # a document the checker cannot read is itself a finding
            out.append({"tipo": "paginas", "detalle": f"no se pudo revisar la paginación: {exc}"})
    try:
        import content_checks
        for p in content_checks.check(path):
            out.append({"tipo": "contenido", "detalle": p})
    except Exception as exc:
        out.append({"tipo": "contenido", "detalle": f"no se pudo revisar el texto: {exc}"})
    if path.suffix == ".pptx":
        import pptx_checks
        from pptx import Presentation
        prs = Presentation(str(path))
        groups = []
        if opts.get("fonts"):
            pptx_checks.use_fonts(opts["fonts"])
            groups = [("texto que no entra en su caja", pptx_checks.check_fit(prs)),
                      ("letra menor al mínimo", pptx_checks.check_font_sizes(prs)),
                      ("formas encimadas o fuera de la diapositiva", pptx_checks.check_overlap(prs)),
                      ("contenido no centrado en su contenedor", pptx_checks.check_centering(prs)),
                      ("etiquetas fuera del borde de la pantalla", pptx_checks.check_pills_inset(prs)),
                      ("términos fuera del alcance de la unidad",
                       pptx_checks.check_scope(pptx_checks.slide_texts(prs), opts.get("out_of_scope", [])))]
        groups += pptx_checks.quality_round(prs, opts.get("outcomes"), fonts=bool(opts.get("fonts")))
        for title, problems in groups:
            for pr in problems:
                out.append({"tipo": "presentacion", "detalle": f"{title}: diapositiva " + " | ".join(str(x) for x in pr[:4] if x != "" and not isinstance(x, tuple))})
    return out


def outcomes_of(job):
    """{RA number: [theme numbers]} from the headings of the job's Antología («Resultado de aprendizaje n», «k. Tema»)."""
    folder = next((e for e in Path(job).iterdir() if e.is_dir() and plain(e.name) == "antologia"), None)
    book = next(iter(sorted(folder.glob("*.docx"))), None) if folder else None
    if book is None:
        return None
    from docx import Document
    out, ra = {}, None
    for p in Document(str(book)).paragraphs:
        if p.style is None or not p.style.name.lower().startswith("heading"):
            continue
        t = p.text.strip()
        m = re.fullmatch(r"Resultado de aprendizaje (\d+)", t)
        if m:
            ra = int(m.group(1)); out[ra] = []
            continue
        m = re.match(r"(\d+)\. \S", t)
        if m and ra is not None:
            out[ra].append(int(m.group(1)))
    return out or None


def diagnose(job, opts):
    job = Path(job)
    if "outcomes" not in opts:
        try:
            opts = dict(opts, outcomes=outcomes_of(job))
        except Exception:
            opts = dict(opts, outcomes=None)
    unit = job.name
    known = {plain(name): name for name, _ in CATEGORIES}
    report = {"trabajo": str(job), "unidad": unit, "version_actual": stamp.plugin_version(), "categorias": []}
    found = {}
    extra = []
    for entry in sorted(job.iterdir()):
        if entry.name.startswith("."):
            continue
        cat = known.get(plain(entry.name)) if entry.is_dir() else None
        if cat is None:
            extra.append(entry.name)
            continue
        found[cat] = entry
    for cat, _ in CATEGORIES:
        if cat not in found:
            continue
        folder = found[cat]
        cat_findings = []
        if folder.name != cat:
            cat_findings.append({"tipo": "carpeta", "detalle": f"la carpeta se llama «{folder.name}»; la regla es «{cat}» (en minúscula)"})
        docs = []
        for path in sorted(folder.rglob("*")):
            if path.is_file() and path.suffix in (".docx", ".pptx") and not path.name.startswith("~$"):
                seal = stamp.read(path)
                docs.append({"archivo": str(path.relative_to(job)), "version": seal["version"], "documento": seal["documento"],
                             "hallazgos": document_findings(path, cat, unit, opts)})
        report["categorias"].append({"categoria": cat, "hallazgos": cat_findings, "documentos": docs})
    out_of_place = [{"tipo": "carpeta", "detalle": f"«{e}» no es una carpeta de entregables del trabajo"} for e in extra]
    import catalog
    import topic
    marker = topic.read_marker(job)
    hidden = topic.hidden_for(marker.get("id")) if marker else None
    out_of_place += [{"tipo": "archivo", "detalle": d} for d in catalog.extras(job, hidden)]
    if out_of_place:
        report["fuera_de_lugar"] = out_of_place
    return report


def count(cat):
    return len(cat["hallazgos"]) + sum(len(d["hallazgos"]) for d in cat["documentos"])


def text_report(report):
    lines = [f"Diagnóstico de «{report['unidad']}» (versión actual del plugin: {report['version_actual']})"]
    for cat in report["categorias"]:
        n = count(cat)
        lines.append(f"\n{DISPLAY[cat['categoria']]}: " + ("todo bien" if n == 0 else f"{n} hallazgo(s)"))
        for h in cat["hallazgos"]:
            lines.append(f"  - [{h['tipo']}] {h['detalle']}")
        for d in cat["documentos"]:
            for h in d["hallazgos"]:
                lines.append(f"  - {Path(d['archivo']).name} [{h['tipo']}] {h['detalle']}")
    for h in report.get("fuera_de_lugar", []):
        lines.append(f"\nFuera de lugar: {h['detalle']}")
    return "\n".join(lines)


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    opts = {}
    if "--fonts" in argv:
        opts["fonts"] = argv[argv.index("--fonts") + 1]; args.remove(opts["fonts"])
    if "--out-of-scope" in argv:
        raw = argv[argv.index("--out-of-scope") + 1]; args.remove(raw)
        opts["out_of_scope"] = [t.strip() for t in raw.split(",") if t.strip()]
    if len(args) != 1 or not Path(args[0]).is_dir():
        print(__doc__.split("\n\n")[1]); return 2
    report = diagnose(args[0], opts)
    print(json.dumps(report, ensure_ascii=False, indent=1) if "--json" in argv else text_report(report))
    total = sum(count(c) for c in report["categorias"]) + len(report.get("fuera_de_lugar", []))
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
