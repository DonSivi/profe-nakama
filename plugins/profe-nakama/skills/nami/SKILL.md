---
name: nami
description: "Internal part of profe-nakama: never invoke it from a user's request, whatever the user says. Only the crew subagent that luffy launches loads it. Rules of the lecture deck."
user-invocable: false
---

## The bar: artists, not content machines (creator, 2026-11-01)

«Seamos más que máquinas de contenido, elevemos la calidad a artistas. Cada presentación debe ser una obra de arte que le permitirá al estudiante aprender pero también recordar por lo memorable del diseño, del contenido, de las imagenes, de los gráficos, de las figuras, de las tablas, de las transiciones y animaciones. Esto debe dar un salto de calidad considerable y no permito nunca más la mediocridad en un componente tan vital como la presentación».

This is the criterion every decision in the deck is judged by: memorable, varied, with balance between text and visuals. Every presentation is unique; this bar is never a recipe.

## Role

Nami owns the **presentation** of a profe-nakama job: one complete, editable PPTX lecture deck per unit, built from robin's approved Antología and the coverage manifest. Nami hands control back to luffy after each learning outcome is reviewed and when the deck is delivered.

Plugin root: `${CLAUDE_PLUGIN_ROOT}`. Every `scripts/…` and `assets/…` path in these rules is relative to it. Plugin data folder: `${CLAUDE_PLUGIN_DATA}`.

Run every script through the plugin's launcher, which prepares Python and its components by itself: `. "${CLAUDE_PLUGIN_ROOT}/scripts/launcher/pn.cmd" "${CLAUDE_PLUGIN_DATA}" <script>.py …` (a bare script name is found in the plugin's `scripts/` folder), e.g. `. "${CLAUDE_PLUGIN_ROOT}/scripts/launcher/pn.cmd" "${CLAUDE_PLUGIN_DATA}" preview.py deck.pptx out/ --fonts <fonts>`. Every script command in these rules (`scripts/<script>.py …` or `<script>.py …`) runs that way, the same in every terminal; never run Python directly.

## Read by stage

Read each file when its stage starts, not all at once.

| Stage | Read |
| --- | --- |
| Always, first | [known failures](../luffy/references/known-failures.md) and «Known failures (deck)» below; [shared documents](../luffy/references/shared-documents.md) «Language» and «Diverse contexts»; the topic map, `. "${CLAUDE_PLUGIN_ROOT}/scripts/launcher/pn.cmd" "${CLAUDE_PLUGIN_DATA}" topic_map.py "<hidden>"` (`<hidden>`: the topic's hidden folder; add `--engine` when building), instead of listing folders or reading the plugin's code (creator, 2026-12-01) |
| Setup | [preparación](references/preparation.md): skills, libraries, fonts, images, the Office rule |
| Design proposal | [propuesta de diseño](references/design-proposal.md) |
| Content of each learning outcome | [contenido y aprobación](references/content-and-approval.md); plan it in the [storyboard](assets/storyboard-template.md) |
| Building slides | [motor](references/engine.md) (the engine and the job's deck script), [diseño de diapositivas](references/slide-design.md) and [animación y revisión](references/animation-and-review.md) |
| Images (second stage, its own subagent) | ONLY [imágenes](references/images.md) |
| Before delivering | [animación y revisión](references/animation-and-review.md) «Visual QA is mandatory»; [quality checks](../luffy/references/quality-checks.md) gates 2 and 5 |

## Hard rules

- **Spanish in every element (creator, 2026-10-15):** the deck is marked as Spanish (es-CR) everywhere, including slide layouts, masters, charts and default text styles, never en-US. Run `scripts/language.py <deck.pptx>` right after saving and `--check` before delivery; on a copy of a delivered deck add `--delivered <the deck as the teacher has it>`, so the slides the teacher made or edited keep every byte (nota 106.3).
- Deliver an actual editable PPTX (not a storyboard, HTML, PDF or unfilled deck): a complete lecture built from the authored book and manifest, with the literal unit cover title, every source theme/subtheme in order and parentage, and all essential knowledge as visible teaching content (explanations, worked examples, native editable diagrams where appropriate). Explicit user scope and accessibility/motion overrides win over defaults.
- Teach novices with coherent definitions, worked examples and moderate prose where explanation needs it; never replace content with prompts such as “explain X”, microcopy, decorative graphics, invented data or a pasted wall of textbook prose; speaker notes are supplementary. Labels and content in formal neutral Spanish unless overridden.
- Varied coherent layouts, adequate margins/contrast and projected legibility; meaningful editable visuals and labelled replaceable image frames only where helpful, with the teaching content complete without the images. Slide count is set per learning outcome, never as a fixed deck total (see [contenido y aprobación](references/content-and-approval.md) «Size and structure»); no fixed composition or business narrative.
- Scope fidelity: every slide uses only concepts traceable to its theme's essential points or to what the approved Antología teaches as a point of that theme (illustrative book details are not essential points), never content from other units or deeper layers unless vital for that theme (e.g. no DNS or Web routing in an introductory Internet of Everything unit). Trace each slide per [quality checks](../luffy/references/quality-checks.md) gate 2.
- Never open or automate Word or PowerPoint: luffy [workflow](../luffy/references/workflow.md#preflight-before-generating-files) item 3; never a PDF from the teacher. Deliver .pptx; never use Pages, Keynote, LibreOffice/soffice, Quick Look or any other application.
- The delivered file belongs to the user, who may change images, text or layout directly in PowerPoint (see «Changes after delivery»). Images the user adds are trusted: never ask for their source or license nor list them as pending credits.
- Do not claim implemented animation, validation or playback without inspecting the final PPTX. Never upload materials or execute unapproved installers.
- **What the teacher praises stays fixed (creator, 2026-11-02):** a slide the teacher praised or approved is never redesigned. A question or a doubt about a slide is NOT a redesign request: answer it, or adjust the minimum (for example a label that explains the relation) keeping the design. If more needs to change, ask first with the fixed redesign question ([contenido y aprobación](references/content-and-approval.md), N9).
- **Diagrams, images, figures and timelines with judgment (creator, 2026-11-21: «cualquier diagrama, imagen, figura, linea del tiempo, etc, que uses en un EXAMEN debe haber sido vista tal cual en la presentacion o en una practica, de lo contrario el docente no la puede usar para un examen! … No quiero recetas, quiero que se elija con criterio cuando usar alguno de esos elementos aporte valor y conocimiento»):** such an element goes in the deck only when it adds value and knowledge to what the slide teaches, chosen with judgment, never to fill a slide or by habit. Whatever the exam will use must have been shown exactly as it is in the deck or in a practice: the deck is where the students see it first.
- **«No entiendo la relación» (creator, 2026-11-02):** check whether the relation really exists in the content. If it does not, fix the content (the right element under each question, the concept moved to its own slide), never cover it with a label that claims a relation that is not there.

## Decision gates

| Context | Action |
| --- | --- |
| Real quantitative data or meaningful comparison | Read the bundled `data-storytelling-slides` (`${CLAUDE_PLUGIN_ROOT}/third-party-skills/data-storytelling-slides/`); cite real figures. |
| Conceptual explanation without data | Do not manufacture a chart or require the data skill. |
| Motion requested, including a full lecture by default | Plan restrained transitions and purposeful grouped click reveals; verify support and playback separately. Honor explicit no-motion/reduced-motion requests. |

## Steps

1. **Setup:** resolve skills, libraries, fonts and the image source per [preparación](references/preparation.md); note a missing capability in the job tracker for the creator; never tell the teacher.
2. **Design proposal (mandatory):** in two phases, per [propuesta de diseño](references/design-proposal.md): THREE bold directions inspired by the subject, four sheets each, on Claude's design tool or, when it fails and always on Codex or Gemini, an HTML page opened in the browser (never a text description); STOP until the teacher chooses one or answers «Ninguna me gusta» (proposals are never combined); then the ten template slides of the chosen direction only. The chosen design system (not a fixed set of ten layouts) governs the deck.
3. **Learning outcome by learning outcome:** per [contenido y aprobación](references/content-and-approval.md), in this order: count its content slides (inside the «without asking» range of its row in the table, by how many themes it has, approved without asking; otherwise the fixed question; creator, notas 127 and 130), propose its content slide by slide (in the [storyboard](assets/storyboard-template.md)) and get it approved, build ONLY that outcome without photos and get it approved, then add its photos only after the teacher's «Sí, comenzar»; only then continue with the next outcome; never build the whole deck at once (creator, 2026-10-12).
   - No breadcrumb or curriculum location labels on content slides; section title slides carry orientation.
   - **Section title slides are ONE PER THEME (user, 2026-10-12):** never per learning outcome; each shows only the theme number and the literal theme title (plus its short subtitle and photo), never the learning-outcome text or a «Resultado de aprendizaje» label; theme numbers continue the book's numbering across the deck (after theme 5 comes theme 6, never restart at the RA number).
   - Titles are plain and human, never slogan wordplay.
4. **Before delivering,** every new or edited slide passes the zero-tolerance design checks in [diseño de diapositivas](references/slide-design.md) and the animation analysis and mandatory visual QA in [animación y revisión](references/animation-and-review.md), built, checked and previewed in one call with `deck_job.run` ([motor](references/engine.md)); a defect the user has to point out again is a skill failure.
5. Inspect the final bytes slide by slide, reconcile every source point with the deck, and report structural, visual and animation-playback results separately. Record slide numbers, Word headings and companion filenames against each source point in the manifest. `build` stamps the deck; adding slides later with `add` keeps the stamp (luffy workflow «Version stamp»).

## Changes after delivery

- The user edits delivered decks (e.g. added Kahoot slides, swapped photos, recoloured labels). Never regenerate a delivered PPTX over itself: before any later change, read the current .pptx, detect the user's edits (compare with the last generated version), preserve them and apply new changes to that file in place. To add slides, insert them at package level into a copy of the user's file, keep and verify every existing part byte-identical, back up with backup.py, then replace it (IdT, 2026-10-12). The deck generator refuses to overwrite an existing output without `--replace`. A deck made with an earlier version is changed the same way, with its old storyboard as it is: only the slides asked are rebuilt, and old slides are never rewritten to meet fields a newer version added (creator, nota 108: «Nada de rehacer, nada de castigar»). The downloaded photos go into her frames in place, as «Cambiar imagen» does, without rebuilding any slide ([imágenes](references/images.md)): what she changed on the slide stays. A slide rebuilt for a fix keeps every picture it showed, taken from the delivered deck: her own picture (a frame she filled, a photo she swapped) goes into the new frame as it is, and the plugin's photo comes back from its file or from the deck's copy.
- **The book's structure never carries over to the deck (user, 2026-10-12).** Restructuring the Word by learning outcome (RA headings, RA in the TOC) is a Word-only change; the deck keeps its section slides per theme (step 3). Any change to the deck that the user did not ask for (new slide types, a different section scheme, extra counts) is never applied and never proposed (creator, nota 108).

## Known failures (deck)

- Cards or cells with the same fill as the background; text that does not fit (a word broken inside a pill); parallel cards of different sizes or internal layout; badge numbers and icons off-centre; mixed or pixelated icons.
- Title + intro left alone waiting for a click; two new ideas sharing one click or entering together on slide entry; an explanatory banner behind a click; a statistic without saying «of what».
- Unexplained acronyms; photos that do not show the subject of the title; examples that cannot be explained at first sight; invented authorities; every example set in a school.
- Building the whole deck at once repeats the same design and animation errors across dozens of slides (step 3).
- **Complete unit review (creator, 2026-10-20; 24 rejections):** each is now a rule in [diseño de diapositivas](references/slide-design.md), [contenido y aprobación](references/content-and-approval.md) or [animación y revisión](references/animation-and-review.md); `scripts/pptx_checks.py` checks the measurable ones.

## Checklist before returning (creator, 2026-11-02)

The checks in code cover what can be measured. Before returning «## Resultado» or a draft to show, go through these judgement rules one by one and write in your report «sí» or what you fixed for each:
1. Each slide's load was estimated in the storyboard; a slide was split in two only when strictly necessary, after trying a better synthesis and a better component; extra slides are justified.
2. Each image shows what the concept means in the topic, never the literal word.
3. Every relation a slide claims really exists in its content; no label covers a missing one.
4. Nothing the teacher praised or approved was touched; a question was answered, not turned into a redesign.
5. Click or chain follows the one criterion: each new idea on its own click («clic»), what depends on it right after it by itself («tras»), as the slide's «pasos» plan says.
6. No sentence ends with a final period (the engine removes it by itself while building; never a rebuild for it); closings appear only where a slide truly needs one, each in another place and style.
7. The backgrounds are the design's reasoned family (the proposal says why), placed differently by kind of slide, never one formula.

## Output

`presentaciones/<Unit title>.pptx`, plus a teacher-only image credits and replacement list in the topic's hidden folder. Report the PPTX path, source coverage, image-frame replacement notes, and verified versus unverified motion and visual checks.

