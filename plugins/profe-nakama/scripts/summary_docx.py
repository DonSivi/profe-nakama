"""Build the «Resumen» of the student book from a JSON spec (references/summary.md).

Usage: PYTHONPATH=<deps> python3 summary_docx.py book.docx spec.json out.docx
       python3 summary_docx.py --changes book.md spec.json   (which themes changed in the book since the summary)

The finished book is the mould: its styles, institutional header, footer and page setup are kept and its body
is replaced by the summary (no cover, no table of contents). Text always at 12 pt. Every learning outcome takes exactly PAGES
pages (or the number a teacher's preference sets, spec key «paginas»): over, the build stops and the text must
be summarised further (never a smaller font); under, it stops and more of the Antología's content is added
(never filler). Components come from the approved catalogue (word_components.Kit).
"""
import contextlib
import hashlib
import io
import json
import re
import sys

PAGES = 2   # exactly 2 pages per learning outcome, always (creator, 2026-11-08)
SIZE = 12   # always 12 pt; the creator alone may decide on 11 (2026-10-15)


def theme_sections(md_text):
    """{theme number: text} of the book markdown, without the end-of-theme questions."""
    out, n, cur, skip = {}, 0, None, False
    for line in md_text.split("\n"):
        if line.startswith("# "):
            n += 1
            skip = False
            if n > 1:
                cur = n - 1
                out[cur] = []
            continue
        if line.startswith("### Preguntas del tema"):
            skip = True
            continue
        if line.startswith("#"):
            skip = False
        if cur and not skip:
            out[cur].append(line)
    return {k: "\n".join(v).strip() for k, v in out.items()}


def fingerprint(text):
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:12]


def changed_themes(md_path, spec):
    """Themes whose book text changed since the summary was written (their RA summary must be reviewed)."""
    now = theme_sections(open(md_path, encoding="utf-8").read())
    out = []
    for ra in spec["resultados"]:
        for t, h in ra.get("fuente", {}).items():
            if fingerprint(now.get(int(t), "")) != h:
                out.append((ra["numero"], int(t)))
    return out


def build(base, spec, out, size):
    from docx import Document
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.enum.text import WD_LINE_SPACING
    from docx.shared import Pt
    from docx.text.paragraph import Paragraph
    from word_components import ComponentError, Kit

    doc = Document(base)
    body = doc.element.body
    for child in list(body):
        if child.tag != qn("w:sectPr"):
            body.remove(child)
    end = OxmlElement("w:p")
    body.insert(len(body) - 1, end)
    kit = Kit(doc)
    doc.styles["Normal"].font.size = Pt(size)

    def par(style=None, text="", bold_all=False):
        p_el = OxmlElement("w:p")
        end.addprevious(p_el)
        p = Paragraph(p_el, doc)
        if style:
            p.style = doc.styles[style]
        # **bold** spans inside body text
        for k, chunk in enumerate(re.split(r"\*\*(.+?)\*\*", text)):
            if chunk:
                p.add_run(chunk).bold = True if (k % 2 or bold_all) else None
        return p

    for k, ra in enumerate(spec["resultados"]):
        if k:
            # Each RA starts a page: a 1 pt paragraph carries the break, so no empty line opens the page.
            brk = par()
            brk.paragraph_format.page_break_before = True
            brk.paragraph_format.space_after = Pt(0)
            brk.paragraph_format.line_spacing = Pt(1)
            brk.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
        # The RA heading is the «Resultado de aprendizaje» banner with the literal outcome (creator, 2026-10-15).
        kit.outcome_box(end, ra["texto"])
        for b in ra["bloques"]:
            kind, val = next(iter(b.items()))
            if kind == "h2":
                p = par("Heading 2", val)
                p.paragraph_format.space_before = Pt(14)   # tighter than the book: a summary
            elif kind == "p":
                par(None, val)
            elif kind in ("table", "grid", "cards"):
                try:
                    if kind == "table":
                        kit.table(end, val["head"], val["rows"], title=val.get("title"), fractions=val.get("fractions"))
                    elif kind == "grid":
                        kit.grid(end, [(h, [tuple(f) for f in fields]) for h, fields in val])
                    else:
                        kit.cards_row(end, [tuple(x) for x in val])
                except ComponentError as exc:
                    # way-out: scomp
                    sys.exit(f"Bloque «{kind}» del RA {ra['numero']}: {exc}")
            elif kind == "callout":
                kit.callout(end, val[0], val[1])
            elif kind == "definition":
                kit.definition(end, *val)
            elif kind == "versus":
                kit.versus(end, (val[0][0], val[0][1]), (val[1][0], val[1][1]))
            elif kind == "steps":
                kit.steps(end, val["label"], [(t, [tuple(f) for f in fs]) for t, fs in val["items"]])
            else:
                # way-out: sblock
                sys.exit(f"Bloque desconocido: {kind}")
    end.getparent().remove(end)
    from word_spacing import apply_air
    apply_air(doc)   # air between text and components and between two components, in any order
    doc.core_properties.title = f"Resumen - {spec['unidad']}"
    import topic
    topic.refuse_material_output(out)   # the delivery gate: deliver.py copies it
    from table_style import center_all
    center_all(doc)   # every table cell vertically centred (creator, 2026-11-02)
    doc.save(out)


def pages_per_outcome(path, numbers):
    """{RA number: pages it takes}, from the page check's block positions."""
    from check_pages import POS, check
    with contextlib.redirect_stdout(io.StringIO()):
        fills, problems = check(path, "resumen")
    starts = []
    for page, _y, label in POS:
        if "RESULTADO DE APRENDIZA" in (label or "").upper():   # the banner's (truncated) block label
            starts.append((numbers[len(starts)], page))
    total = len(fills)
    out = {}
    for k, (n, page) in enumerate(starts):
        nxt = starts[k + 1][1] if k + 1 < len(starts) else total + 1
        out[n] = nxt - page
    return out, problems


if __name__ == "__main__":
    if sys.argv[1] == "--changes":
        spec = json.load(open(sys.argv[3], encoding="utf-8"))
        changes = changed_themes(sys.argv[2], spec)
        for ra, t in changes:
            print(f"RA{ra}: cambió el tema {t} de la Antología; revisar su resumen")
        print("Sin cambios en la Antología desde el resumen." if not changes else "")
        sys.exit(0)
    base, spec_path, out = sys.argv[1:4]
    spec = json.load(open(spec_path, encoding="utf-8"))
    from language import spanish
    from stamp import apply
    build(base, spec, out, SIZE)
    spanish(out)
    apply(out, "resumen")   # plugin version and document kind (spec S6)
    pages, problems = pages_per_outcome(out, [r["numero"] for r in spec["resultados"]])
    # Exactly 2 pages per RA; another number only from the teacher's preferences (spec «paginas»), never offered.
    budget = {r["numero"]: r.get("paginas", PAGES) for r in spec["resultados"]}
    over = {n: p for n, p in pages.items() if p > budget.get(n, PAGES)}
    under = {n: p for n, p in pages.items() if p < budget.get(n, PAGES)}
    print(f"Páginas por RA: {pages}; total: {sum(pages.values())}")
    if over:
        # way-out: spages
        sys.exit(f"Estos RA pasan de sus páginas: {over} (deben ser {budget}). Hay que resumir más (la letra no se achica).")
    if under:
        # way-out: sshort
        sys.exit(f"Estos RA no llenan sus páginas: {under} (deben ser {budget}). Hay que agregar más contenido de la "
                 "Antología (nunca relleno).")
    for p in problems:
        print("FALLA", p)
    print(out)
