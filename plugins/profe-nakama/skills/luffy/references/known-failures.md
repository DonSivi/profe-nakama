Block: Known failures — mistakes that already reached the creator. Read before producing or fixing anything; each one is a check.

# Known failures (never repeat)

## Workflow and cost
- Bundling work the user did not ask for into a fix (e.g. building a renderer and 7 new checks while fixing 10 reported slide defects). Do what was asked. Propose extra work separately, with its cost, and let the user decide.
- Starting a heavy task without warning. Users are non-technical teachers: never talk about tokens, agents or tools. In plain words, say the task is big and will take a while, and offer a simpler option or splitting it into smaller steps; ask before starting.
- Spawning a fresh subagent for each round of fixes. A subagent that already holds the context is resumed with a message instead of starting from zero.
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
- A case placed above a part that does not use it; the practice title away from its case; the case implying the student's own school.
- No air between a question and its table; a table or a part/case split across pages; gaps over 15% left by a block that jumped pages; practice pages under 20% content.
- An escape-room code that spells a real word («CLAVE»): the last letters can be guessed without solving the challenges.
- Forcing an instrument to appear (e.g. drawing an ambiguous identification diagram that is not in the deck) instead of moving its points to an instrument that measures the outcome better.
- Identification answers that overlap («Firewall» and «Firewall basado en el equipo»): a student could write the same word twice and appeal.
- AI-sounding titles («La X conectada»).
- Turning an example the creator gave (counts, splits) into a fixed recipe.

## Complete unit review (creator, 2026-10-20; every one was sent back as repeated work)
- Antología: two plain tables split across pages (24/25, 28/29) and a gap of about 30% at the foot of a page. A table always moves whole, by adding real text before it; a gap is filled with real content.
- Practices, project and exam: AI-pattern case names («El semáforo de los mensajes», «El enrutador de don Mario», «La casa de los Mora», «Una pulpería de barrio», «Una sala de belleza», «Un gimnasio pequeño», «Una familia con abuelos y nietos», «La computadora de la agencia de viajes») and city names («de Alajuela», «en Cartago»). See [shared documents](shared-documents.md) «Names, places and numbers».
- Rubrics with «No logrado» for «1 o ninguno» and an exam rubric with a fourth level «Inicial (1 pt)». See [quality checks](quality-checks.md) gate 3.
- Project: a blank page before the rubric in several groups (empty paragraphs before the page break on a full page).
- Exam: short columns not centred, a points table without «Total», «25%» with a space, a case worth 6 points.
- Questionnaires and summary: visible Markdown asterisks and backticks; Antología: a missing «Figura 4».
- Deck: 24 rejections (cover with «Especialidad» and «Nivel», section number off centre, old or pixelated photos, cities in examples, the same dark bar closing every slide, rows of different heights, a sentence bigger than the title, a stray dot, image and card of different heights, a «Muchas gracias» slide full of other text, flat repetitive slides, wrong animation grouping, and a deck size copied from another deck). See `skills/nami/SKILL.md` «Known failures (deck)».
- Assuming instead of asking: «las reglas no se rompen nunca y vos nunca asumas nada, siempre debes preguntarme si tienes duda».

## Book components (2026-10-13)
- Splitting a code block in two frames, or letting a grid continue between rows, to close a gap: FORBIDDEN, no component is ever cut. Change the element (a table when it fits best), move an independent paragraph, or add real content.
- Card components inset 6 pt from the margins by outer white borders (grey boxes narrower than the top bar); titles at 11.5 pt and text at 10.5 pt looked cramped; titles of 1 and 2 lines in one row looked different sizes. Fixed in `word_components.py` (gap_borders, title rows, 12/11 pt).
- The float helper placed paragraphs between a lead-in ending in «:» and its block, between two captioned halves and across a learning-outcome heading: every move must be read and denied when it does that.
- The page checker measured tables without their cell padding and borders and exempted every «page break before», so it reported PASS while Word showed gaps of half a page (2026-10-13). Tables are now measured with padding, a forced break that leaves a gap fails, and the estimate must be calibrated against a Word PDF of the same file before trusting a PASS on long documents.
- After calibrating, a new rule (keep every paragraph ending in «:» or containing «siguiente» with its table) was added without re-checking: Word moves a WHOLE keep-with-next paragraph, so long lead-ins jumped and left 30–50% gaps (2026-10-13). Only a paragraph ending in «:» is a lead-in; a long one keeps only its last sentence, split off as its own paragraph. Any layout rule added after a calibration must be re-checked against the Word PDF before delivery.

## Package integrity
- Re-serializing Office XML with lxml defaults (single-quoted XML declaration) and moving timing nodes without renumbering made PowerPoint offer to «repair» the deck (2026-10-12). When editing XML parts: write the declaration exactly as Office does (`<?xml version="1.0" encoding="UTF-8" standalone="yes"?>` + CRLF), renumber timing `cTn` ids in document order and update `p:tn val` references, and never touch parts you are not changing (re-serializing a user's slide changes its bytes).
- Rubric spilled onto a second page in Word while the check estimated it fit (IdT project, 2026-10-14): the table was autofit with a too-narrow «Puntos» column (0.42") and equal grid columns, so Word redistributed the widths. Fix: the shared `rubric_table` with fixed layout and real grid widths; `check_pages.py` fails any rubric without fixed columns.
- The page check passed RA2 while Word moved its whole Part 1 to page 2 and left half of page 1 empty (2026-10-14; calibrated on the RA2 PDF). Three measurement causes, now fixed in `docx_pages.py` / `check_pages.py`: (1) the practice template's document defaults use 1.08 line spacing (w:line=259), which Normal paragraphs inherit and «Table Grid» resets to single: the check read neither and measured every body line at single spacing (-1.1 pt per line); (2) table borders inherited from the table style were ignored (-0.5 pt per row); (3) a table whose last row keeps with the next element (the word box above its table) ended the keep-with-next chain, though Word moves both together. After the fix RA2 matches Word on every compared paragraph and the book still matches its two calibration PDFs (449/450 and 458/459; the one difference predates this change and errs on the safe side). Also: an empty spacer paragraph is a full 1.08 line plus its space after (about 21 pt), not the air its `after` suggests; use an exact-height spacer when the air matters.
- Documents proofed as English (2026-10-15): python-docx's base template sets the document default language to en-US, so the plan (and the book, whose runs carry no language) were underlined in red in Word; the deck's layouts, masters and charts were en-US too. Fix: `scripts/language.py` rewrites every language mark to es-CR and is called by every generator after saving; `--check` before delivery.
- Components glued and misaligned in the summary (2026-10-15): (1) the air pass only handled text↔component and lived in a scratch file, not in the skill, so a table followed by a callout had no air; now `scripts/word_spacing.py` covers every order and the page check fails glued components. (2) Multi-column tables inherited the justified Normal style (huge gaps like «Configuración      de objetos»); `Kit.table`, stats, checklist and vertical timeline now left-align their text, and the book's 28 affected tables were fixed in place (pagination unchanged). (3) The callout's dark bar was a thick cell border, which Word draws half outside the table, so the box sat left of the other components; the bar is now a narrow painted column (`_bar_box`).
