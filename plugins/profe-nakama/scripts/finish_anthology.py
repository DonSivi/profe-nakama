"""Finishing steps of a new Antología, run by anthology_docx.py right after the build (skills/robin/references/anthology.md,
skills/luffy/references/components.md). Generic for any unit; nothing here depends on a particular job.

1. Themes start with air, never a forced page break; subthemes get air above.
2. No glossary, ever: a «Glosario» section is removed.
3. «Fuentes» starts a page, its raw URLs become «Ir a la fuente» links, and its list is compact.
4. A lead-in ending in «:» travels with its object; a long one keeps only its last sentence attached.
5. Air around every object (word_spacing.apply_air).
6. Optional (--move, only for an existing or finished document): float a standalone paragraph into the gap a
   jumping block leaves, never one listed in the deny file; every move is reported for the teacher.
7. Learning outcomes decided LAST: a new page only when less than 25 % of the page is left.
8. Table of contents page numbers from the page check (check_pages, calibrated against Word), after every move.
9. Page check (check_pages.py): its findings are returned for robin to fix in the writing.

Usage (standalone): pn finish_anthology.py <Antología.docx> [--move <deny.txt>] [--delivered <file>]

Nothing rewrites the teacher's text (creator, nota 106.3). Run on a copy of a delivered Antología, every step leaves the
teacher's paragraphs as they are (ownership.py: the paragraphs outside the plugin's record): no glossary of theirs is
removed, no source of theirs is rewritten, no lead-in of theirs is split, none of their paragraphs is floated, and
their headings and table-of-contents entries keep their format and numbers. --delivered names the Antología as the
teacher has it, before the change, so the paragraphs this change added are told apart from the teacher's; without it,
every paragraph outside the copy's own record is left as it is. A fresh build (anthology_docx.py) has no record: every
step runs on all of it.
"""
import contextlib
import io
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from docx import Document  # noqa: E402
from docx.opc.constants import RELATIONSHIP_TYPE as RT  # noqa: E402
from docx.oxml import OxmlElement  # noqa: E402
from docx.oxml.ns import qn  # noqa: E402
from docx.shared import Pt  # noqa: E402
from docx.text.paragraph import Paragraph  # noqa: E402

from word_spacing import apply_air  # noqa: E402
from docx_pages import blocks, paragraph_lines  # noqa: E402
import check_pages as rp  # noqa: E402
import ownership  # noqa: E402

URL = re.compile(r"https?://[^\s,;]+[^\s,;.)]")
BACKREF = ("anterior", "la tabla", "la figura", "el cuadro", "estas tarjetas", "los pasos anteriores", "el pseudocódigo")


def ptext(el):
    return "".join(t.text or "" for t in el.iter(qn("w:t")))


def is_object(el):
    return el.tag == qn("w:tbl") or (el.tag == qn("w:p") and el.find(".//" + qn("w:drawing")) is not None)


def mine(el, protect):
    """Whether the paragraph element may be changed: it is not one of the teacher's (`protect`, unit hashes)."""
    return ownership.paragraph_hash(el) not in protect


def headings(doc, protect=frozenset()):
    for p in doc.paragraphs:
        if not mine(p._p, protect):
            continue
        if p.style.name == "Heading 2":
            p.paragraph_format.page_break_before = False; p.paragraph_format.space_before = Pt(24)
        elif p.style.name == "Heading 3":
            p.paragraph_format.space_before = max(p.paragraph_format.space_before or Pt(0), Pt(14))


def drop_glossary(doc, protect=frozenset()):
    body = doc.element.body
    els = list(body.iterchildren()); start = end = None
    for i, el in enumerate(els):
        if el.tag == qn("w:p"):
            tx = ptext(el).strip()
            if tx == "Glosario" and start is None and mine(el, protect):
                start = i
            elif tx == "Fuentes" and start is not None:
                end = i; break
    if start is not None:
        for el in els[start:end]:
            if not ownership.holds(el, protect):
                body.remove(el)
    for el in list(body.iter(qn("w:p"))):   # its table-of-contents entry, if any
        if ptext(el).startswith("Glosario") and el.getparent() is not body and mine(el, protect):
            el.getparent().remove(el)


def _link(par, url, label):
    rid = par.part.relate_to(url, RT.HYPERLINK, is_external=True)
    h = OxmlElement("w:hyperlink"); h.set(qn("r:id"), rid)
    rr = OxmlElement("w:r"); rpr = OxmlElement("w:rPr"); u = OxmlElement("w:u"); u.set(qn("w:val"), "single"); rpr.append(u)
    rr.append(rpr); t = OxmlElement("w:t"); t.text = label; rr.append(t); h.append(rr); par._p.append(h)


def sources(doc, protect=frozenset()):
    ps = doc.paragraphs
    k = next((i for i, p in enumerate(ps) if p.text == "Fuentes"), None)
    if k is None:
        return
    if mine(ps[k]._p, protect):
        ps[k].paragraph_format.page_break_before = True
    after = (doc.styles["Normal"].paragraph_format.space_after or Pt(8)).pt
    for p in ps[k + 1:]:
        if not p.text.strip() or not mine(p._p, protect):
            continue
        p.paragraph_format.space_after = Pt(max(4, after - 2))   # a compact list keeps the last page from being near empty
        urls = list(dict.fromkeys(URL.findall(p.text)))
        if not urls:
            continue
        for run in p.runs:
            run.text = re.sub(r"(\s*,\s*){2,}", ", ", URL.sub("", run.text))
        while p.runs and not p.runs[-1].text.strip(" ,;"):
            p.runs[-1]._r.getparent().remove(p.runs[-1]._r)
        if p.runs:
            p.runs[-1].text = p.runs[-1].text.rstrip(" ,;:")
            if not p.runs[-1].text.endswith("."):
                p.runs[-1].text += "."
        for n, u in enumerate(urls, 1):
            p.add_run(" "); _link(p, u, "Ir a la fuente" if len(urls) == 1 else f"Ir a la fuente {n}")


def _split_tail(par, n):
    out = ""
    for r in reversed(par.runs):
        if n <= 0:
            break
        t = r.text; take = min(n, len(t)); out = t[len(t) - take:] + out; r.text = t[:len(t) - take]; n -= take
    return out


def lead_ins(doc, protect=frozenset()):
    """Only a paragraph ending in «:» introduces an object. Word moves a whole keep-with-next paragraph, so a long
    one keeps only its last sentence attached: that sentence becomes its own short paragraph."""
    width = (doc.sections[0].page_width - doc.sections[0].left_margin - doc.sections[0].right_margin) / 12700
    heads = []
    for el in list(doc.element.body.iterchildren()):
        if not is_object(el):
            continue
        prev = el.getprevious()
        if prev is None or prev.tag != qn("w:p") or not mine(prev, protect):
            continue
        pp = Paragraph(prev, doc); t = pp.text.rstrip()
        if not t.endswith(":"):
            continue
        if len(paragraph_lines(pp, width)) > 2:
            cut = t.rfind(". ")
            if cut > 0:
                tail = _split_tail(pp, len(pp.text) - cut - 2).lstrip()
                q = OxmlElement("w:p"); prev.addnext(q); qp = Paragraph(q, doc)
                qp.style = pp.style; qp.alignment = pp.alignment; qp.add_run(tail)
                qp.paragraph_format.space_after = pp.paragraph_format.space_after
                pp.paragraph_format.keep_with_next = False
                if len(paragraph_lines(pp, width)) <= 2:   # may be left alone at the foot of a page: see short_heads
                    heads.append(pp.text)
                qp.paragraph_format.keep_with_next = qp.paragraph_format.keep_together = True
                continue
        pp.paragraph_format.keep_with_next = pp.paragraph_format.keep_together = True   # kept with the block, never split
    return heads


def float_paragraphs(path, deny, protect=frozenset()):
    """Step 1 of the method for existing documents: move a standalone paragraph that follows a jumping block to
    just before it. Never a heading, a caption, a dependent paragraph or one in the deny list."""
    moved = []
    for _ in range(60):
        with contextlib.redirect_stdout(io.StringIO()):
            rp.check(path)
        doc = rp.LAST_DOC
        gaps = [j for j in rp.JUMPS if j is not None]
        done = False
        for first in gaps:
            el = first
            while el is not None and not is_object(el):
                el = el.getnext()
            if el is None:
                continue
            if first.tag == qn("w:p") and Paragraph(first, doc).style.name.startswith("Heading"):
                continue
            pv = first.getprevious()
            if pv is not None and (is_object(pv) or ptext(pv).startswith("Figura")):
                continue
            nxt = el.getnext()
            while nxt is not None and nxt.tag == qn("w:p") and Paragraph(nxt, doc).paragraph_format.keep_with_next \
                    and nxt.getnext() is not None and nxt.getnext().tag == qn("w:tbl"):
                nxt = nxt.getnext().getnext()
            if nxt is not None and nxt.tag == qn("w:p") and ptext(nxt).startswith("Figura"):
                nxt = nxt.getnext()
            cand = None
            for _ in range(3):
                if nxt is None or nxt.tag != qn("w:p"):
                    break
                par = Paragraph(nxt, doc); t = ptext(nxt).strip()
                if not t or par.style.name.startswith(("Heading", "Title")) or par.paragraph_format.keep_with_next \
                        or not mine(nxt, protect):
                    break
                if any(b in t.lower()[:80] for b in BACKREF) or any(t.startswith(d) for d in deny if d):
                    nxt = nxt.getnext(); continue
                cand = nxt; break
            if cand is None:
                continue
            moved.append((ptext(first).strip()[:70], ptext(cand).strip()))
            first.addprevious(cand); done = True
            break
        apply_air(doc)
        doc.save(path)
        if not done:
            break
    return moved


def short_heads(path, heads):
    """The short head of a split lead-in travels with the rest of its paragraph and the block (Beta 2026-11-02: «Las
    fases. …» was left alone at the foot of a page), decided one by one with the page model: only when that leaves no
    new layout problem, since a head that moves can open a gap above it."""
    travelled = []
    for text in heads:
        with contextlib.redirect_stdout(io.StringIO()):
            _, before = rp.check(path, "antologia")
        doc = Document(path)
        p = next((q for q in doc.paragraphs if q.text == text), None)
        if p is None:
            continue
        p.paragraph_format.keep_with_next = p.paragraph_format.keep_together = True
        doc.save(path)
        with contextlib.redirect_stdout(io.StringIO()):
            _, after = rp.check(path, "antologia")
        if len(after) > len(before):
            p.paragraph_format.keep_with_next = p.paragraph_format.keep_together = False
            doc.save(path)
        else:
            travelled.append(text)
    return travelled


def outcome_breaks(path, protect=frozenset()):
    """Learning-outcome page breaks, decided last and one by one with the page model calibrated against Word
    (check_pages): a new page only when less than 25 % of the page is left above the heading."""
    doc = Document(path)
    ras = [p.text for p in doc.paragraphs if p.style.name == "Heading 1"][1:]
    ras = [t for t in ras if ownership.digest(" ".join(t.split())) not in protect]
    decisions = []
    for text in ras:
        doc = Document(path)
        p = next(q for q in doc.paragraphs if q.text == text and q.style.name == "Heading 1")
        p.paragraph_format.page_break_before = False; p.paragraph_format.space_before = Pt(36)
        p.paragraph_format.keep_with_next = True
        nxt = p._p.getnext()
        if nxt is not None and nxt.tag == qn("w:p"):
            nf = Paragraph(nxt, doc).paragraph_format; nf.keep_with_next = nf.keep_together = True
        doc.save(path)
        with contextlib.redirect_stdout(io.StringIO()):
            rp.check(path)
        sec = doc.sections[0]
        height = (sec.page_height - sec.top_margin - sec.bottom_margin) / 12700
        page, y, _ = [x for x in rp.POS if x[2].startswith(text)][-1]   # the heading, not its table-of-contents entry
        used = y / height
        if used > 0.75:
            p.paragraph_format.page_break_before = True; p.paragraph_format.space_before = Pt(0)
            doc.save(path)
        decisions.append((text, page, used, used > 0.75))
    return decisions


def heading_pages(path, targets):
    """The page of each (label, anchor) of `targets`, in order (None when not found): the page where the page check
    (check_pages, the one that matches Word) starts the body paragraph holding the bookmark `anchor` (the entry's own
    link), or, without one, the first body paragraph (outside the table of contents) whose text is the label. A
    subtheme titled like the back matter («Fuentes ») never takes its page (verifier 5a)."""
    with contextlib.redirect_stdout(io.StringIO()):
        rp.check(path)
    flat = [b._p if getattr(b, "_p", None) is not None else b._tbl for b in blocks(rp.LAST_DOC)]
    pos = {el: i for i, el in enumerate(flat)}
    starts = sorted((pos[el], page) for page, _, el in rp.STARTS if el in pos)
    by_mark, by_text, k, page = {}, {}, 0, 1
    for i, el in enumerate(flat):
        while k < len(starts) and starts[k][0] <= i:
            page = starts[k][1]; k += 1
        if el.tag != qn("w:p") or el.getparent().tag == qn("w:sdtContent"):
            continue
        for mark in el.iter(qn("w:bookmarkStart")):
            by_mark.setdefault(mark.get(qn("w:name")), page)
        by_text.setdefault(ptext(el).strip(), page)
    return [by_mark.get(anchor, by_text.get(label.strip())) for label, anchor in targets]


def toc_numbers(path, protect=frozenset()):
    """Fill each table-of-contents entry with the page where the page check puts its heading (the run right after
    the tab). Nota 2: a simpler estimate split a table row by row and left the RA 3 one page short."""
    doc = Document(path)
    entries = []
    for p in doc.element.body.iter(qn("w:p")):
        if p.getparent().tag != qn("w:sdtContent") or not mine(p, protect):
            continue
        link = p.find(qn("w:hyperlink"))
        runs = p.findall(qn("w:r"))
        tab = next((k for k, r in enumerate(runs) if ptext(r) == "\t" or r.find(qn("w:tab")) is not None), None)
        if link is None or tab is None or tab + 1 >= len(runs):
            continue
        entries.append((ptext(link), link.get(qn("w:anchor")), runs[tab + 1]))
    if not entries:
        return
    pages = heading_pages(path, [(label, anchor) for label, anchor, _ in entries])
    for (_, _, run), page in zip(entries, pages):
        if page is not None:
            t = run.find(qn("w:t"))
            if t is None:
                t = OxmlElement("w:t"); run.append(t)
            t.text = str(page)
    doc.save(path)


def finish(path, move=False, deny=(), protect=frozenset()):
    """Every finishing step; `protect`: the teacher's paragraphs (unit hashes, ownership.protected), left as they are."""
    path = str(path)
    doc = Document(path)
    headings(doc, protect); drop_glossary(doc, protect); sources(doc, protect); heads = lead_ins(doc, protect)
    apply_air(doc)
    doc.save(path)
    moved = float_paragraphs(path, deny, protect) if move else []
    decisions = outcome_breaks(path, protect)
    short_heads(path, heads)
    toc_numbers(path, protect)
    with contextlib.redirect_stdout(io.StringIO()):
        _, problems = rp.check(path, "antologia")
    return {"movidos": moved, "resultados": decisions, "problemas": problems}


def report(r):
    lines = []
    for text, page, used, new_page in r["resultados"]:
        lines.append(f"{text}: página {page}, {used:.0%} usado → {'página nueva' if new_page else 'continúa'}")
    for block, par in r["movidos"]:
        lines.append(f"MOVIDO antes de [{block}]: {par[:200]}")
    lines += [f"FALLA {p}" for p in r["problemas"]] or ["Páginas: PASS"]
    return "\n".join(lines)


if __name__ == "__main__":
    args = sys.argv[1:]
    deny = []
    if "--move" in args:
        k = args.index("--move")
        deny = [l.strip() for l in open(args[k + 1], encoding="utf-8")] if k + 1 < len(args) else []
    delivered = args[args.index("--delivered") + 1] if "--delivered" in args and args.index("--delivered") + 1 < len(args) else None
    print(report(finish(args[0], move="--move" in args, deny=deny, protect=ownership.protected(args[0], delivered))))
