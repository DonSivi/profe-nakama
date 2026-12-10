Block: Antología — rules and parameters for the student book (Word DOCX, one per unit). Owned by robin.

# Student book

Also apply every rule in [shared-documents](../../luffy/references/shared-documents.md) (header, footer, formal style, Arial 12 justified, language, no meta text). Book checks: [quality checks](../../luffy/references/quality-checks.md) «Book».

## Structure

- Order: cover › «Contenido» (table of contents) › themes › «Fuentes».
- **Cover (creator, 2026-10-25):** the title; the subárea or especialidad (`portada_subtitulo`); a blank line; «Docente: …»; and the year (`portada_anio`, e.g. «Undécimo año») alone, centred at the foot of the cover, above the page number. Header and sizes unchanged.
- **No glossary, ever («Prohibido el glosario», creator, 2026-10-20):** the book has no «Glosario» section; every term is explained where it is taught. `scripts/finish_anthology.py` removes one if it appears and `scripts/content_checks.py` fails it.
- Use the unit title literally as the Word and PPT main title.
- Use real Word heading and list styles, cover, table of contents and page numbers.
- Never invent sections the user did not ask for (e.g. an «Introducción» page; rejected 2026-10-10): the book goes cover › table of contents › first theme, and there is no unit-level opening paragraph.
- The book contains only teaching content.
- Do not create a teacher guide inside the student book.
- Keep practices, slide plans and facilitator instructions out of the student book.
- No fixed word or page quotas: independent-study comprehension, depth and full teaching of every nested point are the tests.

## Table of contents («Contenido»)

- The table of contents is a REAL Word table: a TOC field (`TOC \o "1-1" \h \z \u`) wrapped, together with its «Contenido» title, in Word's table-of-contents content control (`w:sdt` with `w:docPartObj` › `w:docPartGallery w:val="Table of Contents"` + `w:docPartUnique`).
- Without that wrapper Word does not treat it as its own table, shows no «Actualizar tabla» button, and the user sees just a list. Never a hand-made list of links.
- It lists ONLY the main titles: the themes (Heading 1) and the «Fuentes» section, which gets paragraph outline level 1. Never the subthemes; with them the table gets far too long (user, 2026-10-10).
- It is formatted through Word's built-in «toc 1» style (bold, 8 pt before) and «toc 2» style (0.3" indent), left-aligned, with a right tab at the text width with dot leaders, so the page numbers line up on the right.
- Its entries carry page numbers estimated by the plugin (`finish_anthology.py`, with the page model below); the TOC format (styles «toc 1», dot leaders, right-aligned numbers) lives in the document and is never lost. Later edits are made in place (see «Changing delivered documents» in [workflow](../../luffy/references/workflow.md) section 4b); the user updates the table in Word («Actualizar tabla» › «Actualizar toda la tabla») only when the book grows and titles move to another page (creator, nota 127).
- Version 1 of a book already shows the FINAL table of contents: dot leaders and page numbers. The numbers come from `scripts/docx_pages.py`, which replays Word's layout (Arial metrics, wrapping, spacing, page breaks, keep-with-next, widow control, tables); for the IdT book it matched Word's numbers 7 of 7 and was stable under ±3% line-height changes.
- Never deliver a table of contents without numbers or empty. After that, the user presses «Actualizar tabla» only when the book grows and titles move to another page; in-place edits never touch the table.
- NEVER offer Office automation for this (or anything else) unless the user explicitly asks: it is unwelcome. Never use `w:updateFields` or dirty fields for it.
- Nothing but the table goes on the «Contenido» pages.

## Learning-outcome level (user, 2026-10-11)

- Every theme belongs to a learning outcome («resultado de aprendizaje») of the curriculum. The outcome is the top heading level: outcome › themes › subthemes.
- The table of contents shows the outcome only as «Resultado de aprendizaje <n>» (outcome texts are long). Its themes are listed beneath each outcome (level 2, indented); subthemes never appear (user, 2026-10-11). On the page itself the heading says «Resultado de aprendizaje <n>» and the full outcome text goes right below it.
- The book must cover EVERY learning outcome of the requested curriculum range; check the range against the PDF before writing (the IdT book first covered only outcomes 1–2 of the 6 on pages 98–101).

## Theme headings

- Retain literal source theme and subtheme titles and nesting; within each learning outcome the themes go in the order that teaches best (creator, nota 37; [shared-documents](../../luffy/references/shared-documents.md) «Content that teaches»); titles never end with a period (see [shared-documents](../../luffy/references/shared-documents.md) «Titles»).
- In the book every major theme heading (and its table-of-contents entry) carries its number, matching the deck's section slides: «1. Internet de todo», only the number and a period, never the word «Tema» (user, 2026-10-11); subthemes and «Fuentes» stay unnumbered.

## Developing each theme

- A theme the curriculum lists WITHOUT subthemes (e.g. «Ingeniería social») gets no invented «##» subtheme headings: an introduction, then body sections with bold lead-ins, about two subthemes' worth of text (its ten questions are written by usopp, never in the Antología).

- No forward or backward references about the book's own organisation in student text («se estudiará en temas posteriores», «este tema no enseña todavía…», «más adelante»); also backward ones («estudiadas en los temas anteriores», «como se estudió al hablar de…», «ya mencionado»). Scan with `rg "más adelante|temas? (posteriores|siguientes?|anteriores)|siguiente tema|se estudi[óa]|ya mencionad|este tema no"` and review each hit: teach the concept briefly where needed, without announcing where else it appears.

- Open each major theme with an introduction, then develop every exact subheading: foundations and definitions, how and why the mechanism works, relationships, expanded acronyms, worked examples/cases, analogies with stated limits where helpful, implications and comparisons as appropriate.
- Replace generic warnings masquerading as explanations with actual instruction.
- Book text is written and approved ONE learning outcome at a time, with all its themes reviewed together (learning-outcome gate in [workflow](../../luffy/references/workflow.md) section 2).
- The ten end-of-theme questions are owned by usopp (see [questions](../../usopp/references/questions.md)); they never appear in the Antología.

## «Fuentes»

- There is no glossary (creator, 2026-10-20): never add a «Glosario» section.
- The closing section is titled «Fuentes» and lists one source per line, only sources actually used to obtain the information (e.g. the curriculum program); no optional tools, resources or scope disclaimers.

## Tables, layout and diagrams

- **GOLDEN RULE: no component is ever cut across pages («NINGÚN COMPONENTE SE CORTA», creator, 2026-10-20).** Every table, of the catalog or written as a Markdown table in `book.md`, keeps its rows together. When a table does not fit at the foot of a page, the fix is to add real text BEFORE it (a paragraph that teaches something in scope) so the whole table moves to the next page; never let it split, never shrink it into a second frame. The BETA book split two tables (pages 24/25 and 28/29) and was sent back. `check_pages.py` fails any table whose rows do not keep together.
- **End-of-page gaps:** a block that jumps to the next page may leave at most 15% of the page blank (16% when a lead-in ending in «:» introduces it). When it leaves more, the fix is adding real, in-scope content until the rule is met. The BETA book left about 30% blank at the foot of page 36 (measured in Word), above «Aun dentro de una tienda oficial conviene revisar…»; the page estimate placed that page differently, so after any change that moves tables, check the long book against the teacher's Word view when they report a gap.
- **Orphan ends (nota 4, creator, 2026-11-11 and 2026-12-07):** what closes an RA, a theme or a subtheme never opens a page alone before the next heading (or «Fuentes»): text alone there fills at least 25% of the page, and an end that holds a component (table or picture) at least 30%. `check_pages.py` refuses it («queda solo arriba de la página»). Write every end aiming at it from the start; where pages end is known only once the outcome is built, so the build you already run for the outcome measures it (no AI, no re-reading). Fix it in the outcome you are building, before delivering it, from the top of the outcome down, one case at a time, building and checking again after each (a fix only moves the pages after it): add real, in-scope text to that end until it reaches the share, or trim and readjust that subtheme so the end fits on the page before. Never pad text with a component, never cut a component, never drop essential knowledge. In an Antología already delivered (a chopper fix of an older document), read only the subtheme of each case (the page and the heading the check names), never the whole Antología, and never touch a paragraph the teacher wrote or edited (nota 106.3); a case that only a teacher's paragraph could fix stays as a finding for the teacher.

- Apply a restrained palette, paragraph spacing, repeated table headers and pagination controls to prevent split rows and stranded headings; use semantic diagrams rather than decorative clutter.
- Diagrams must encode actual relationships, not force independent nodes into a misleading chain.
- Table format: every table, a Markdown table included, has the catalog «tabla» look (light-grey header row, thin grey lines) with the measured column split and one cell per column (luffy [components](../../luffy/references/components.md)); creator, 2026-12-07: «ese diseño de tabla lo quiero solo en la antologia y en el resumen!».
- Approved components, air around objects and page flow: see [components](../../luffy/references/components.md).

## Scope fidelity of the text

- Every example, case and end-of-theme question uses only concepts traceable to a manifest row of the same theme, or a vital addition ([shared documents](../../luffy/references/shared-documents.md), «Only what the theme needs»; [quality checks](../../luffy/references/quality-checks.md) gate 2).
- A mechanism the book mentions only as an illustrative detail is not an essential point: keep the book's own treatment brief and non-assessed (gate 2, step 3).

## TOC styles survive «Actualizar tabla»

- Define «toc 1»/«toc 2» as Word's BUILT-IN styles (styleId `TOC1`/`TOC2`, name `toc N`, NO `w:customStyle`). A custom style is ignored when the user updates the table: Word rebuilds the entries with its default «toc N» and the bold outcome/«Fuentes» entries and the theme indent are lost (user, 2026-10-11).

## Sources (creator, 2026-10-13)

- «Fuentes» never shows raw URLs: each source ends with a clickable link labelled «Ir a la fuente» («Ir a la fuente 1», «2»… when it has several).
- Many pages of the same resource (e.g. every NIST glossary term) collapse into ONE global link to that resource.

## Expanding the Antología after other materials exist (creator, 2026-10-15)

- While the Antología is still being built, its content can be expanded or changed freely, with no warning: nothing depends on it yet (creator, 2026-10-15). The warning applies only to the parts that already have dependent materials, e.g. an RA whose practice was already built while a later RA is still being written.
- When the Antología gains content after the presentation, practices, questionnaires, project, exam or summary were made, judge for each one whether the new content deserves to be covered (the presentation always does), then ask the teacher exactly (inventory R2): «La Antología ahora incluye «<contenido nuevo>», que todavía no está en: <documentos>. ¿Desea que los actualice?» — «Sí, actualizarlos» / «No, dejarlos como están». Nothing is reworded without the teacher's approval; questionnaires follow usopp's rule (its question U1).
