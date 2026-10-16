"""Automatic part of chopper's diagnosis: runs every validator over a job folder and reports per document category.

Usage: python3 diagnostico.py <job folder: trabajos/<Unit title>> [--fuentes <deck fonts>] [--fuera-de-alcance "DNS,IP"] [--json]

Checks, per document:
- paquete: the file has two parts with the same name (a broken package Word may repair or misread);
- version: the plugin version stamp (sello.py) is missing («versión desconocida») or older than the current one;
- tipo: the stamp says another kind of document than the folder it is in;
- idioma: some element is not marked as Spanish (idioma.py);
- nombre: the file name does not follow the naming rules of its category;
- paginas: the page checks of written documents fail (revisar_paginas.py; not for the plan, whose rows may split);
- presentacion: the slide checks fail (pptx_checks.py; only with --fuentes, the job's fonts folder).
Per category: «carpeta» when the folder name is not the lower-case name the rules use.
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

import idioma  # noqa: E402
import sello  # noqa: E402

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
    return tuple(int(x) for x in re.findall(r"\d+", v or ""))


def document_findings(path, category, unit, opts):
    out = []
    import zipfile
    names = zipfile.ZipFile(path).namelist()
    repeated = sorted({n for n in names if names.count(n) > 1})
    if repeated:
        out.append({"tipo": "paquete", "detalle": "el archivo tiene partes repetidas: " + ", ".join(repeated)})
    stamp = sello.leer(path)
    if stamp["documento"] and stamp["documento"] != STAMP_KIND[category]:
        out.append({"tipo": "tipo", "detalle": f"está sellado como «{stamp['documento']}» pero está en la carpeta de {category}"})
    current = sello.plugin_version()
    if not stamp["version"]:
        out.append({"tipo": "version", "detalle": "versión desconocida (hecho antes del sello o fuera del plugin)"})
    elif version_tuple(stamp["version"]) < version_tuple(current):
        out.append({"tipo": "version", "detalle": f"hecho con la versión {stamp['version']}; la actual es {current}"})
    bad = idioma.foreign(path)
    if bad:
        out.append({"tipo": "idioma", "detalle": "elementos no marcados en español: " + ", ".join(f"{k} ({v})" for k, v in bad.items())})
    name_rx = dict(CATEGORIES)[category](unit)
    m = re.fullmatch(name_rx, path.name)
    if not m:
        out.append({"tipo": "nombre", "detalle": f"el nombre no sigue la regla de {category}"})
    elif category == "practicas" and path.parent.name != f"RA{m.group(1)}":
        out.append({"tipo": "nombre", "detalle": f"la práctica es del RA{m.group(1)} pero está en la carpeta {path.parent.name}"})
    if path.suffix == ".docx" and category not in NO_PAGE_CHECK:
        import revisar_paginas
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                _, problems = revisar_paginas.check(path)
            for p in problems:
                out.append({"tipo": "paginas", "detalle": p})
        except Exception as exc:   # a document the checker cannot read is itself a finding
            out.append({"tipo": "paginas", "detalle": f"no se pudo revisar la paginación: {exc}"})
    if path.suffix == ".pptx" and opts.get("fuentes"):
        import pptx_checks
        from pptx import Presentation
        pptx_checks.usar_fuentes(opts["fuentes"])
        prs = Presentation(str(path))
        groups = [("texto que no entra en su caja", pptx_checks.check_fit(prs)),
                  ("letra menor al mínimo", pptx_checks.check_font_sizes(prs)),
                  ("formas encimadas o fuera de la diapositiva", pptx_checks.check_overlap(prs)),
                  ("contenido no centrado en su contenedor", pptx_checks.check_centering(prs)),
                  ("etiquetas fuera del borde de la pantalla", pptx_checks.check_pills_inset(prs)),
                  ("términos fuera del alcance de la unidad",
                   pptx_checks.check_scope(pptx_checks.slide_texts(prs), opts.get("fuera_de_alcance", [])))]
        for title, problems in groups:
            for pr in problems:
                out.append({"tipo": "presentacion", "detalle": f"{title}: diapositiva " + " | ".join(str(x) for x in pr if x != "")})
    return out


def diagnose(job, opts):
    job = Path(job)
    unit = job.name
    known = {plain(name): name for name, _ in CATEGORIES}
    report = {"trabajo": str(job), "unidad": unit, "version_actual": sello.plugin_version(), "categorias": []}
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
                stamp = sello.leer(path)
                docs.append({"archivo": str(path.relative_to(job)), "version": stamp["version"], "documento": stamp["documento"],
                             "hallazgos": document_findings(path, cat, unit, opts)})
        report["categorias"].append({"categoria": cat, "hallazgos": cat_findings, "documentos": docs})
    if extra:
        report["fuera_de_lugar"] = [{"tipo": "carpeta", "detalle": f"«{e}» no es una carpeta de entregables del trabajo"} for e in extra]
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
    if "--fuentes" in argv:
        opts["fuentes"] = argv[argv.index("--fuentes") + 1]; args.remove(opts["fuentes"])
    if "--fuera-de-alcance" in argv:
        raw = argv[argv.index("--fuera-de-alcance") + 1]; args.remove(raw)
        opts["fuera_de_alcance"] = [t.strip() for t in raw.split(",") if t.strip()]
    if len(args) != 1 or not Path(args[0]).is_dir():
        print(__doc__.split("\n\n")[1]); return 2
    report = diagnose(args[0], opts)
    print(json.dumps(report, ensure_ascii=False, indent=1) if "--json" in argv else text_report(report))
    total = sum(count(c) for c in report["categorias"]) + len(report.get("fuera_de_lugar", []))
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
