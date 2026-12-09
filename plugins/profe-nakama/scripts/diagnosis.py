"""Automatic part of chopper's diagnosis: runs every validator over a material folder and reports per document category.

Usage: pn diagnosis.py <material folder> [--fonts <deck fonts>] [--out-of-scope "DNS,IP"]
                        [--subject-places "Región Chorotega,Región Brunca"] [--json]

Checks, per document:
- paquete: the file has two parts with the same name (a broken package Word may repair or misread);
- idioma: some element is not marked as Spanish (language.py);
- paginas: the page checks of written documents fail (check_pages.py; not for the plan, whose rows may split);
- contenido: the text rules fail (content_checks.py: geographic names, AI-pattern case names, rubric levels and wording,
  centred short columns and «Total» rows, Markdown marks, figure numbering, «X no es Y» titles, «94%», glossary);
- presentacion: the slide checks fail (pptx_checks.py). The quality-round deck rules (cover, «Muchas gracias», table
  rows, stray dots, image and card heights, low-resolution images, text larger than the title, a repeated closing bar,
  slides per theme and per learning outcome) always run; text fit, sizes, overlaps, centring and the section number's
  glyph need --fonts, the job's fonts folder. The learning outcome of each theme is read from the job's Antología.
What the teacher did is approved, never reviewed (creator, nota 106.3): a document without the profe-nakama stamp is
the teacher's and gets no finding at all (listed with «del_docente» in --json); a document the teacher forced
(forced.py, nota 83) gets no finding of what was forced (listed with «forzado»); in a stamped document with a record of
the units the plugin made (ownership.py, written by deliver.py), only those paragraphs or slides are reviewed, and the
deck-wide rules count only those slides; a stamped document without a record (made before it existed) is reviewed
whole.
A document made with an earlier version (its stamp, stamp.py, is older than the current one) is information, never a
finding (creator, nota 108: «Nada de rehacer, nada de castigar. Lo viejo se aprobó en su momento»): it goes apart, in
the document's «version_anterior» (JSON) and in a line marked «información» (text), adds nothing to the findings and
does not change the exit code. Whatever the new version's checks find in it is reported as for any document.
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
import ownership  # noqa: E402
import stamp  # noqa: E402

# Job order (luffy «Order of the work»): category -> (folder name, file pattern given the unit title).
CATEGORIES = [
    ("antología", lambda u: rf"Antología {re.escape(u)}\.docx"),
    ("resumen", lambda u: rf"Resumen {re.escape(u)}\.docx"),
    ("cuestionarios", lambda u: r"Cuestionario RA\d+\.docx"),
    ("presentaciones", lambda u: r"[^_]+\.pptx"),
    ("practicas", lambda u: r"Práctica \d+ RA(\d+) - [^_]+\.docx"),
    ("examen", lambda u: r"Examen [^_]+\.docx"),
    ("proyecto", lambda u: r"Proyecto Grupo \d+ - [^_]+\.docx"),
    ("planeamiento", lambda u: r"Plan de práctica pedagógica\.docx"),
]
NO_PAGE_CHECK = {"planeamiento"}
STAMP_KIND = {"antología": "antologia", "resumen": "resumen", "cuestionarios": "cuestionario", "practicas": "practica",
              "presentaciones": "presentacion", "proyecto": "proyecto", "examen": "examen", "planeamiento": "planeamiento"}
DISPLAY = {"antología": "Antología", "resumen": "Resumen", "cuestionarios": "Cuestionarios", "practicas": "Prácticas",
           "presentaciones": "Presentación", "proyecto": "Proyecto", "examen": "Examen", "planeamiento": "Planeamiento"}


def plain(text):
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()


version_tuple = stamp.version_key   # «1.2.0» → (1, 2, 0); «Alfa» and «beta» come before every number


def teachers(path):
    """Whether the document is the teacher's own: it carries no profe-nakama stamp."""
    try:
        return not stamp.read(path)["version"]
    except Exception:   # not a package the stamp can be read from: nothing the plugin made
        return True


def earlier_version(path):
    """«hecho con la versión X; la actual es Y» for a stamped document made with an earlier version, else None:
    information for the teacher, never a finding (nota 108)."""
    if teachers(path):
        return None
    made, current = stamp.read(path)["version"], stamp.plugin_version()
    if version_tuple(made) < version_tuple(current):
        return f"hecho con la versión {made}; la actual es {current}"
    return None


def document_findings(path, category, unit, opts):
    if teachers(path):
        return []   # the teacher's document: approved as it is, never reviewed (nota 106.3)
    out = []
    import zipfile
    names = zipfile.ZipFile(path).namelist()
    repeated = sorted({n for n in names if names.count(n) > 1})
    if repeated:
        out.append({"tipo": "paquete", "detalle": "el archivo tiene partes repetidas: " + ", ".join(repeated)})
    scope = ownership.read_record(path)   # None: made before the record, reviewed whole
    # A document in another category's folder was moved by the teacher (the plugin delivers each in its own): never
    # flagged (nota 106.3).
    bad = language.foreign(path, scope)
    if bad:
        out.append({"tipo": "idioma", "detalle": "elementos no marcados en español: " + ", ".join(f"{k} ({v})" for k, v in bad.items())})
    # No name finding (nota 106.3): the plugin delivers only catalog names (catalog.py), so another name is the
    # teacher's doing, and what the teacher did is never reviewed.
    if path.suffix == ".docx" and category not in NO_PAGE_CHECK:
        import check_pages
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                _, problems = check_pages.check(path, {"antología": "antologia"}.get(category, category), scope=scope)
            for p in problems:
                out.append({"tipo": "paginas", "detalle": p})
        except Exception as exc:   # a document the checker cannot read is itself a finding
            out.append({"tipo": "paginas", "detalle": f"no se pudo revisar la paginación: {exc}"})
    try:
        import content_checks
        for p in content_checks.check(path, scope, opts.get("subject_places", ())):
            out.append({"tipo": "contenido", "detalle": p})
    except Exception as exc:
        out.append({"tipo": "contenido", "detalle": f"no se pudo revisar el texto: {exc}"})
    if path.suffix == ".pptx":
        import pptx_checks
        from pptx import Presentation
        prs = Presentation(str(path))
        kept = list(range(1, len(prs.slides) + 1))
        wide = {}
        if scope is not None:   # only the plugin's slides, numbered as in the whole deck
            mine = {n for n, s in enumerate(prs.slides, 1) if ownership.slide_hash(s) in scope}
            # Counts and variety on every slide: a slide the teacher changed still counts (nota 130).
            wide = pptx_checks.whole_deck(str(path), mine, mine, opts.get("outcomes"))
            kept = pptx_checks.keep_slides(prs, mine)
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
        groups = [(title, wide.get(title.lower(), found))
                  for title, found in pptx_checks.renumber(groups, prs, kept, outcomes=opts.get("outcomes"))]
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
    for entry in sorted(job.iterdir()):
        if entry.name.startswith("."):
            continue
        cat = known.get(plain(entry.name)) if entry.is_dir() else None
        if cat is None:
            continue                # the teacher's own folders and files: never listed (nota 106.3)
        found[cat] = entry
    for cat, _ in CATEGORIES:
        if cat not in found:
            continue
        folder = found[cat]
        cat_findings = []
        # A folder name other than the rule's is the teacher's doing (the plugin creates them): never flagged (nota 106.3).
        docs = []
        for path in sorted(folder.rglob("*")):
            if path.is_file() and path.suffix in (".docx", ".pptx") and not path.name.startswith("~$"):
                seal = stamp.read(path) if not teachers(path) else {"version": None, "documento": None}
                entry = {"archivo": str(path.relative_to(job)), "version": seal["version"], "documento": seal["documento"],
                         "hallazgos": document_findings(path, cat, unit, opts)}
                try:
                    import forced
                    was_forced = forced.marked(path)
                    if was_forced:   # what the teacher forced is not a finding (nota 83)
                        entry["hallazgos"] = forced.diagnosis_kept(entry["hallazgos"], was_forced)
                        entry["forzado"] = sorted(was_forced)
                except Exception:
                    pass   # a forced mark that cannot be read counts as none: the document is diagnosed whole
                if teachers(path):
                    entry["del_docente"] = True
                older = earlier_version(path)
                if older:
                    entry["version_anterior"] = older   # information, not counted (nota 108)
                docs.append(entry)
        report["categorias"].append({"categoria": cat, "hallazgos": cat_findings, "documentos": docs})
    # Folders and files of the teacher in the material folder are never listed (nota 106.3); only what profe-nakama
    # left in the topic's hidden folder is.
    out_of_place = []
    import catalog
    import topic
    marker = topic.read_marker(job)
    hidden = topic.hidden_for(marker.get("id")) if marker else None
    out_of_place += [{"tipo": "archivo", "detalle": d} for d in catalog.extras(job, hidden, material_files=False)]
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
        for d in cat["documentos"]:
            if d.get("version_anterior"):   # information, never a finding (nota 108)
                lines.append(f"  · {Path(d['archivo']).name} (información): {d['version_anterior']}")
            if d.get("forzado"):   # information, never a finding (nota 83)
                lines.append(f"  · {Path(d['archivo']).name} (información): forzado por la persona docente; "
                             "profe-nakama no responde por lo que se forzó")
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
    if "--subject-places" in argv:   # the places the outcome itself teaches (content_checks.geography)
        raw = argv[argv.index("--subject-places") + 1]; args.remove(raw)
        opts["subject_places"] = [t.strip() for t in raw.split(",") if t.strip()]
    if len(args) != 1 or not Path(args[0]).is_dir():
        print(__doc__.split("\n\n")[1]); return 2
    report = diagnose(args[0], opts)
    print(json.dumps(report, ensure_ascii=False, indent=1) if "--json" in argv else text_report(report))
    total = sum(count(c) for c in report["categorias"]) + len(report.get("fuera_de_lugar", []))
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
