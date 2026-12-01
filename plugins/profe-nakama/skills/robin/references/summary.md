Block: Resumen — the summary of the Antología (Word DOCX). Defined by the creator on 2026-10-15. Owned by robin.

# Resumen

A short version of the finished book: only the most important ideas of each learning outcome, for students to review. It is built AFTER the book exists and from the book's own text (never from other sources, never new content). Also apply [shared documents](../../luffy/references/shared-documents.md) and every rule for written documents (page checks, components never split, no gaps, Spanish in every element, plain language).

## Format

- Portrait, like the book; no cover and no table of contents. The same institutional header as the practices and the book's footer: the finished book is the mould (`scripts/summary_docx.py` keeps its styles, header, footer and page setup and replaces its body).
- **Text always at 12 pt** (Arial, justified, the book's styles). Never 11 pt or mixed sizes unless the creator says so (creator, 2026-10-15).
- Per learning outcome (each on a new page): the «Resultado de aprendizaje» banner (`Kit.outcome_box`, label without number, the literal RA text in bold inside; creator, 2026-10-15), then each of its themes with the book's numbered title («1. Internet de todo», Heading 2). The banner is its own component, deliberately distinct from the «Idea clave» callout (darker grey, thicker bar, dark label, bold text) so the RA is never mistaken for a key idea.
- **Exactly 2 pages per learning outcome, always (creator, 2026-11-04), so the summary always has an even number of pages.** If an RA takes more, summarise further: the generator stops instead of shrinking the font. If it takes less, add more of the Antología's content (never filler): the generator stops too. Never offer more pages and never ask the teacher about the page count. Only when the teacher's preferences ([preferences](../../luffy/references/preferences.md)) give an RA another number, reached through luffy's rule-conflict question (G4) when the teacher demands it, does that RA take that number (spec key `paginas`); then whether the total is even no longer matters (creator, 2026-11-04).
- Learning outcomes without book text are not in the summary (it summarises the book).

## Content

- Shortening never joins: each concept keeps its own row, card or title, as in the book (creator, nota 22: «es bastante jodido que modifique, mezcle, o presente de una forma totalmente distinta algo tan importante como en este caso el canva»); see [shared documents](../../luffy/references/shared-documents.md) «Content that teaches».
- Only what matters most: the key definitions, distinctions and relationships of each theme, the book's own key ideas («Idea clave», «Concepto clave», «Síntesis») and, at most, one short example per theme taken from the book. No questions, no exercises, no sources section.
- Not a list of bullets: short paragraphs with the key terms in bold, plus the approved components where they order the content (a table to compare stages or types, a card grid for an even set of parts or pillars, a callout for the key idea). One component per theme is usually enough.
- Same rules as the book for the page layout: no component split across pages, no gaps left by a component that jumps (in this new document, add real content from the book to fill a gap, never filler), checked with `scripts/check_pages.py`.

## Keeping it in step with the book

The spec stores a fingerprint of every book theme it summarises (`fuente`). When the book changes, run `scripts/summary_docx.py --changes <book.md> <spec.json>`: it lists the themes whose book text changed, and only those RA summaries are reviewed and, if the change matters for the summary, rewritten and delivered again through luffy's delivery question (G3), with nothing else said (creator, 2026-11-04). A summary made before `fuente` existed has no fingerprints: `--changes` lists nothing for it and it is not touched until the teacher asks for a change (creator, nota 107: an earlier version is never a reason to redo work).

## Workflow

The summary is generated only once the whole Antología is approved (every learning outcome). When the Antología is finished, luffy asks exactly (inventory S1): «¿Desea generar el resumen de la Antología?» — «Sí» / «No»; on «Sí», build the complete summary (every learning outcome with Antología text) in one go, check it and deliver it (creator, 2026-10-15; the RA-by-RA review was only to settle the style). Output: `resumen/Resumen <Unit title>.docx`.

## Delivery (creator, 2026-11-04)

The summary is delivered and the teacher approves it or asks for changes (luffy's delivery question, G3); nothing else is said: no offer of more pages, no note about odd pages, no proposal to expand.

## Expanding at a teacher's preference (creator, 2026-10-15; 2026-11-04)

- Only a teacher's preference expands an RA (see «Format»); it is never offered. Fill it only with relevant content from the Antología that adds to the student's learning; never fill just to reach a page count.
- The summary cannot hold more than the Antología says. If the preferred expansion exceeds what the Antología has on that theme (e.g. a theme that takes 2 pages in the Antología and a preference for 4 pages of summary), expand it only as far as the Antología's content goes, with no question or notice (creator, nota 108).
- Expanding the Antología, and what it means for the materials already made: [Antología](anthology.md) «Expanding the Antología after other materials exist».
