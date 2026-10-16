Block: Resumen — the summary of the Antología (Word DOCX). Defined by the creator on 2026-10-15. Owned by robin.

# Resumen

A short version of the finished book: only the most important ideas of each learning outcome, for students to review. It is built AFTER the book exists and from the book's own text (never from other sources, never new content). Also apply [shared documents](../../luffy/references/shared-documents.md) and every rule for written documents (page checks, components never split, no gaps, Spanish in every element, plain language).

## Format

- Portrait, like the book; no cover and no table of contents. The same institutional header as the practices and the book's footer: the finished book is the mould (`scripts/resumen_docx.py` keeps its styles, header, footer and page setup and replaces its body).
- **Text always at 12 pt** (Arial, justified, the book's styles). Never 11 pt or mixed sizes unless the creator says so (creator, 2026-10-15).
- Per learning outcome (each on a new page): the «Resultado de aprendizaje» banner (`Kit.outcome_box`, label without number, the literal RA text in bold inside; creator, 2026-10-15), then each of its themes with the book's numbered title («1. Internet de todo», Heading 2). The banner is its own component, deliberately distinct from the «Idea clave» callout (darker grey, thicker bar, dark label, bold text) so the RA is never mistaken for a key idea.
- **At most 2 pages per learning outcome by default.** If an RA takes more, summarise further: the generator stops instead of shrinking the font. The teacher may ask for more pages for a particular RA, or a fuller summary of one or several of its themes (spec key `paginas` per RA, e.g. 3 or 4); then that RA is expanded with more of the Antología's content, never filler (creator, 2026-10-15).
- Learning outcomes without book text are not in the summary (it summarises the book).

## Content

- Only what matters most: the key definitions, distinctions and relationships of each theme, the book's own key ideas («Idea clave», «Concepto clave», «Síntesis») and, at most, one short example per theme taken from the book. No questions, no exercises, no sources section.
- Not a list of bullets: short paragraphs with the key terms in bold, plus the approved components where they order the content (a table to compare stages or types, a card grid for an even set of parts or pillars, a callout for the key idea). One component per theme is usually enough.
- Same rules as the book for the page layout: no component split across pages, no gaps left by a component that jumps (in this new document, add real content from the book to fill a gap, never filler), checked with `scripts/revisar_paginas.py`.

## Keeping it in step with the book

The spec stores a fingerprint of every book theme it summarises (`fuente`). When the book changes, run `python3 scripts/resumen_docx.py --cambios <libro.md> <spec.json>`: it lists the themes whose book text changed, and only those RA summaries are reviewed and, if the change matters for the summary, rewritten. Report to the user, in plain words, which parts of the summary were updated and why.

## Workflow

The summary is generated only once the whole Antología is approved (every learning outcome). When the Antología is finished, ask the user exactly: «¿Deseas generar el resumen de la Antología?». On yes, build the complete summary (every learning outcome with Antología text) in one go, check it and deliver it (creator, 2026-10-15; the RA-by-RA review was only to settle the style). Output: `trabajos/<Unit title>/resumen/Resumen <Unit title>.docx`.

## Closing message (creator, 2026-10-15)

- When the summary is delivered, always tell the teacher, in plain words: «Si querés que añada más páginas a un RA en el resumen, me decís» (e.g. 3 or 4 pages for one RA, or more detail on one or several of its themes).
- If the summary ends on an odd page (e.g. 13), one side of the last sheet is wasted when printing double-sided: say so and propose concretely where to expand to fill that page. The proposal may combine themes from different RAs (e.g. «ampliar el tema 7 del RA3 con las técnicas de ataque y el tema 15 del RA6 con los controles de acceso»), choosing by **what would add most to the student's learning** (creator, 2026-10-15): content central to the RA's achievement indicators, concepts that the practices, the exam or later themes rely on, and ideas the summary only names but students need explained, rather than secondary details or extra examples. Say briefly what would be added to each and why it helps the student. Then ask the teacher to choose: accept the proposal, or decide themselves which RAs or themes to expand (creator, 2026-10-15). The generator warns when the total is odd.

## Expanding at the teacher's request (creator, 2026-10-15)

- While the Antología is still being built, its content can be expanded or changed freely, with no warning: nothing depends on it yet (creator, 2026-10-15). The warning applies only to the parts that already have dependent materials, e.g. an RA whose practice was already built while a later RA is still being written.
- Even when the teacher names the RA or theme to expand, fill it only with relevant content from the Antología that adds to the student's learning; never fill just to reach a page count.
- The summary cannot hold more than the Antología says. If the requested expansion exceeds what the Antología has on that theme (e.g. a theme that takes 2 pages in the Antología and a request for 4 pages of summary), say so plainly and offer the choice:
  1. an analysed alternative (another theme or RA where expanding adds more), or
  2. expanding the Antología on that theme first (with the teacher's approval, following the book rules), and then the summary.
  Before the teacher decides, explain the implications in plain words: if the presentation, practices, questionnaires, project, exam or summary already exist, expanding the Antología may trigger a review of those materials to keep every instrument consistent with it (name which ones exist), so the teacher decides knowing the extra work it may bring.
- If the Antología is expanded, check what else depends on it and tell the teacher, in plain words:
  - **Presentation:** if it already exists, the new content is not in it; ask whether to add it.
  - **Practices, questionnaires, project, exam:** for each one that exists, judge whether the new content deserves to be covered or what already exists is enough. If it deserves it, say what might need to be reworded or added, and change nothing without the teacher's approval.
