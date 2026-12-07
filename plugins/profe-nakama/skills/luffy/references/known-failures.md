Block: Known failures — mistakes that already reached the creator. Read before producing or fixing anything; each one is a check.

# Known failures (never repeat)

## Workflow and cost
- Bundling work the user did not ask for into a fix (e.g. building a renderer and 7 new checks while fixing 10 reported slide defects). Do what was asked; never add or propose extra work (creator, nota 108).
- Starting a heavy task without warning. Users are non-technical teachers: never talk about tokens, agents or tools. Ask before starting, with luffy's fixed text (chopper's full review uses its own approved text, C1): «Esto es un trabajo grande y puede tomar bastante tiempo. ¿Cómo prefiere que lo hagamos?», options «Todo de una vez», «Por partes, revisando cada una» and «Mejor no hacerlo».
- Growing a running task's scope with mid-task messages.
- Leaving temporary or draft files in the user's folders. Only final, stable deliverables live there; once a temporary draft is consolidated, the user keeps ONE file with its original name.
- Fixing: change what the user reported plus what that fix strictly needs. Search the rest of the material for similar cases only when the user asks for it. When building new material, every rule applies everywhere from the start.
- Inspecting with images when a compact text dump answers the question (e.g. a one-line animation summary per slide). Images are for the final visual check.

## Deck (PowerPoint)
- Owned by nami: see `skills/nami/SKILL.md` «Known failures (deck)».

## Word (practices, projects, book)
- Book tables longer than a page or near it, tables split across pages, themes forcing a page break (large blank areas), and raw URLs pasted in «Fuentes» (2026-10-13).
- Defaulting to one element everywhere (first tables, then grey cards, then accent-colored cards): choose per content and balance.
- Applying air before reordering paragraphs (the paragraph next to a block changes); air is checked and re-applied after every move. Moving a caption away from its table.
- Colors in the book, objects narrower than the text, objects glued to the text, odd-count two-column grids, unreadable pseudocode, small colored figures (2026-10-13).
- A practice-wide case or a case placed above a part that does not use it; a title over a practice or exam case; the case implying the student's own school.
- No air between a question and its table; a table or a part/case split across pages; gaps over 15% left by a block that jumped pages; practice pages under 20% content.
- An escape-room code that spells a real word («CLAVE»): the last letters can be guessed without solving the challenges.
- Forcing an instrument to appear (e.g. drawing an ambiguous identification diagram that is not in the deck) instead of moving its points to an instrument that measures the outcome better.
- Identification answers that overlap («Firewall» and «Firewall basado en el equipo»): a student could write the same word twice and appeal.
- AI-sounding titles («La X conectada»).
- Turning an example the creator gave (counts, splits) into a fixed recipe.

## Complete unit review (creator, 2026-10-20; every one was sent back as repeated work)
- Antología: two plain tables split across pages (24/25, 28/29) and a gap of about 30% at the foot of a page. A table always moves whole, by adding real text before it; a gap is filled with real content.
- Practices, project and exam: AI-pattern case names and city names: [shared documents](shared-documents.md) «Names, places and numbers».
- Rubrics with «No logrado» for «1 o ninguno» and an exam rubric with a fourth level «Inicial (1 pt)». See [quality checks](quality-checks.md) gate 3.
- Project: a blank page before the rubric in several groups (empty paragraphs before the page break on a full page).
- Exam: short columns not centred, a points table without «Total», «25%» with a space, a case worth 6 points.
- Questionnaires and summary: visible Markdown marks; Antología: a missing figure number: [shared documents](shared-documents.md) «Names, places and numbers».
- Deck: 24 rejections: `skills/nami/SKILL.md` «Known failures (deck)».
- Taking a count, a format or a name from another document instead of the rule of this one ([shared documents](shared-documents.md) «Never assume»).

## Book components (2026-10-13)
- Splitting a code block in two frames, or a grid between rows, to close a gap; or moving a paragraph between a lead-in and its block, between two captioned halves or across a learning-outcome heading: see [components](components.md) «Existing or already finished documents».
- Card components: full width (no outer white borders insetting them from the margins), titles 12 pt and text 11 pt, one title height per row (`word_components.py`: gap_borders, title rows).
- The page checker measures tables with their cell padding and borders, and a forced page break that leaves a gap fails.
- Only a paragraph ending in «:» is a lead-in kept with its table (Word moves a WHOLE keep-with-next paragraph); a long one keeps only its last sentence, split off as its own paragraph. Re-check pagination after adding any rule.

## Package integrity
- Editing Office XML parts (otherwise PowerPoint offers to «repair»): write the declaration exactly as Office does (`<?xml version="1.0" encoding="UTF-8" standalone="yes"?>` + CRLF), renumber timing `cTn` ids in document order and update `p:tn val` references, and never touch parts you are not changing (re-serializing a user's slide changes its bytes).
- Rubrics use the shared `rubric_table` (fixed layout, real grid widths, no too-narrow «Puntos» column); `check_pages.py` fails any rubric without fixed columns.
- `docx_pages.py` / `check_pages.py` read the inherited 1.08 line spacing (w:line=259; «Table Grid» resets to single), table-style borders, and a table whose last row keeps with the next element as one keep-with-next chain. An empty spacer paragraph is a full 1.08 line plus its space after (about 21 pt); use an exact-height spacer when the air matters.
- Every generator calls `scripts/language.py` after saving (every language mark to es-CR; python-docx defaults to en-US); run `--check` before delivery.
- Components: `scripts/word_spacing.py` adds air between components in every order and the page check fails glued ones; multi-column tables (`Kit.table`, stats, checklist, vertical timeline) left-align their text, never justified; the callout bar is a narrow painted column (`_bar_box`), never a thick cell border.
