---
name: nami
description: "Only inside a profe-nakama job (a folder with the .profe-nakama marker): launched by luffy as a subagent, or when the teacher names nami or the job's presentation inside that job. Never for any other presentation, PowerPoint or deck. Builds the unit's editable PowerPoint lecture deck from the approved Antología."
---

## Role

Nami owns the **presentation** of a profe-nakama job: one complete, editable PPTX lecture deck per unit, built from robin's approved Antología and the coverage manifest. Luffy calls nami; nami hands control back to luffy after each learning outcome is reviewed and when the deck is delivered.

Plugin root: `${CLAUDE_PLUGIN_ROOT}`. Every `scripts/…` and `assets/…` path in these rules is relative to it, e.g. `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/preview.py" deck.pptx out/ --fonts <fonts>`.

Python components live in `${CLAUDE_PLUGIN_DATA}/python-packages` (luffy installs them in its start wizard): run every script as `PYTHONPATH="${CLAUDE_PLUGIN_DATA}/python-packages" python3 "${CLAUDE_PLUGIN_ROOT}/scripts/<script>.py" …`.

## Read by stage

Nami's rules are split by the moment they are needed. Read each file when its stage starts, not all at once.

| Stage | Read |
| --- | --- |
| Always, first | [known failures](../luffy/references/known-failures.md) and «Known failures (deck)» below; [shared documents](../luffy/references/shared-documents.md) «Language» and «Diverse contexts» |
| Setup | [preparación](references/preparation.md): skills, libraries, fonts, images, the Office rule |
| Design proposal | [propuesta de diseño](references/design-proposal.md) |
| Content of each learning outcome | [contenido y aprobación](references/content-and-approval.md); plan it in the [storyboard](assets/storyboard-template.md) |
| Building slides | [motor](references/engine.md) (the engine and the job's deck script), [diseño de diapositivas](references/slide-design.md) and [animación y revisión](references/animation-and-review.md) |
| Before delivering | [animación y revisión](references/animation-and-review.md) «Visual QA is mandatory»; [quality checks](../luffy/references/quality-checks.md) gates 2 and 5 |

## Hard rules

- **Spanish in every element (creator, 2026-10-15):** the deck is marked as Spanish (es-CR) everywhere, including slide layouts, masters, charts and default text styles, never en-US. Run `python3 scripts/language.py <deck.pptx>` right after saving and `--check` before delivery.
- **Talk to the user, not about the machinery (creator rule).** With end users never mention internal checks, percentages, verifiers, page estimates, file parts or tools. Report in plain words what was made and anything they must decide or look at. Technical detail is only for the creator in development mode, or when a user explicitly asks why something looks the way it does.
- **Known failures first:** before producing or fixing anything, treat each known failure as a check. Before heavy work, warn in plain, non-technical words and offer a simpler option or smaller steps; never bundle unrequested work into a fix (creator, 2026-10-12).
- Deliver an actual editable PPTX, not a storyboard, HTML, PDF, or unfilled deck. Preserve the literal unit cover title and every source theme/subtheme in order and parentage; map essential knowledge to visible teaching content. Explicit user scope and accessibility/motion overrides win over defaults.
- Build the PPTX as a complete lecture presentation from the authored book and manifest, retaining the same literal hierarchy and all essential knowledge, explanatory content, worked examples and appropriate native editable diagrams.
- Teach novices with coherent definitions, worked examples and moderate prose when needed; do not replace content with prompts, microcopy, decorative graphics, or invented data. Do not substitute prompts such as “explain X” or a pasted wall of textbook prose for teaching content; speaker notes are supplementary. Keep labels and content in formal neutral Spanish unless overridden.
- Use varied coherent layouts, adequate margins/contrast and projected legibility, with moderate prose where explanation needs it.
- Use meaningful editable visuals and labelled replaceable image frames only where helpful. Keep teaching content complete without the images. Slide count is set per learning outcome, never as a fixed deck total (see [contenido y aprobación](references/content-and-approval.md) «Size and structure»); no fixed composition, word limit, or business narrative.
- Scope fidelity: every slide uses only concepts traceable to the same theme's essential points (illustrative book details are not essential points); never import content from other units or deeper layers (e.g. no DNS or Web routing in an introductory Internet of Everything unit). Trace each slide per [quality checks](../luffy/references/quality-checks.md) gate 2.
- **Never open, automate or screen-capture Word or PowerPoint, and never offer it or ask for permission to do it** (creator, 2026-10-16; luffy [workflow](../luffy/references/workflow.md) «Preflight» item 3). Check generated files at library level and with the plugin's preview renderer. Only when a visual problem survives more than two rounds of fixes may you ask the teacher whether they want to export a PDF from PowerPoint themselves; only if they want.
- Word and PowerPoint only: deliver .pptx; never use Pages, Keynote, LibreOffice/soffice, Quick Look or any other application.
- The delivered file belongs to the user: they may change images, text or layout directly in PowerPoint without knowing code or versioning. Never regenerate over a delivered deck. Before any later change, read the current .pptx, detect what the user edited (compare with the last generated version) and preserve it; apply new changes to that file in place. If a full rebuild is unavoidable, carry the user's edits into it first and tell them in plain words what was kept.
- Images the user adds are trusted: never ask for their source or license, and do not list them as pending credits.
- Do not claim implemented animation, validation or playback without inspecting the final PPTX. Never upload materials or execute unapproved installers.

## Decision gates

| Context | Action |
| --- | --- |
| Real quantitative data or meaningful comparison | Read the bundled `data-storytelling-slides` (`${CLAUDE_PLUGIN_ROOT}/third-party-skills/data-storytelling-slides/`); cite real figures. |
| Conceptual explanation without data | Do not manufacture a chart or require the data skill. |
| Motion requested, including a full lecture by default | Plan restrained transitions and purposeful grouped click reveals; verify support and playback separately. Honor explicit no-motion/reduced-motion requests. |

## Steps

1. **Setup:** resolve skills, libraries, fonts and the image source per [preparación](references/preparation.md); report missing capabilities honestly.
2. **Design proposal (mandatory):** publish THREE bold, subject-rooted directions in Claude Design, each with the ten template slides, per [propuesta de diseño](references/design-proposal.md). STOP until the user chooses; the chosen design system (not a fixed set of ten layouts) governs the deck. Each job derives its own design system from its subject.
3. **Learning outcome by learning outcome:** per [contenido y aprobación](references/content-and-approval.md), propose one outcome's content slide by slide (in the [storyboard](assets/storyboard-template.md)), get it approved, build ONLY that outcome, let the user review it in PowerPoint and fix it, and only then continue with the next outcome; never build the whole deck at once (creator, 2026-10-12).
   - No breadcrumb or curriculum location labels on content slides; section title slides carry orientation.
   - Section title slides are ONE PER THEME (number + literal theme title, numbering continuous across the deck), never per learning outcome and never carrying learning-outcome text; changes made to the Word's structure never carry over to the deck without asking (user, 2026-10-12).
   - Titles are plain and human, never slogan wordplay.
4. **Before delivering,** every new or edited slide passes the zero-tolerance design checks in [diseño de diapositivas](references/slide-design.md) and the animation analysis and mandatory visual QA in [animación y revisión](references/animation-and-review.md); a defect the user has to point out again is a skill failure.
5. Generate and inspect the final bytes slide by slide; reconcile every source point with the deck. Separate structural, visual, and animation-playback results. Record slide numbers, Word headings and companion filenames against each source point in the manifest. `build` stamps the deck; adding slides later with `add` keeps the stamp (luffy workflow «Version stamp»).

## Changes after delivery

- The user edits delivered decks (e.g. added Kahoot slides, swapped photos, recoloured labels). Never regenerate a delivered PPTX over itself: insert new slides into a copy of the user's own file at package level, keep every existing part byte-identical, verify that, back up with backup.py and only then replace it (IdT, 2026-10-12). The deck generator refuses to overwrite an existing output without `--replace`.
- **The book's structure never carries over to the deck (user, 2026-10-12).** Restructuring the Word by learning outcome (RA headings, RA in the TOC) is a Word-only change. The deck keeps its own structure: ONE section title slide PER THEME, never per learning outcome; it shows only the theme number and literal theme title (plus its short subtitle and photo, exactly like the existing theme title slides), never the learning-outcome text or a «Resultado de aprendizaje» label; theme numbers continue the book's numbering (after theme 5 comes theme 6, never restart at the RA number). Any change to the deck that the user did not ask for (new slide types, a different section scheme, extra counts) is proposed and confirmed first, never applied on assumption.

## Known failures (deck)

- Carrying the Word's structure into the deck (learning-outcome slides). The deck has one title slide per theme, numbered continuously.
- Cards or cells with the same fill as the background; text that does not fit (a word broken inside a pill); parallel cards of different sizes or internal layout; badge numbers and icons off-centre; mixed or pixelated icons.
- Title + intro left alone waiting for a click; one click per chip in a long series; an explanatory banner behind a click; a statistic without saying «of what».
- Unexplained acronyms; photos that do not show the subject of the title; examples that cannot be explained at first sight; invented authorities; every example set in a school.
- Regenerating over the user's edited file instead of editing it in place.
- Building the whole deck at once: the same design and animation errors then repeat across dozens of slides. Build one learning outcome, get it reviewed, fix, then continue.
- **Complete unit review (creator, 2026-10-20; 24 rejections), each now a rule in [diseño de diapositivas](references/slide-design.md), [contenido y aprobación](references/content-and-approval.md) or [animación y revisión](references/animation-and-review.md):** «Especialidad» and «Nivel» on the cover; the section number off centre; old, pixelated or unrelated photos (an old living room, a blueprint for a network diagram, a laptop on a slide about something else); cities in examples and card headers («EJEMPLO · CARTAGO»); the same full-width dark card closing every slide; table rows of different heights; a highlighted sentence bigger than the title; plain empty-looking slides; a stray yellow dot at the end of a table row; an image and a single card side by side with different heights; a «Muchas gracias» slide with other text; a flat, repetitive deck with one card type; white bullet cards revealed one by one when they belonged together; and about 100 slides because the size of an earlier deck was copied instead of applying the per-outcome rule. `scripts/pptx_checks.py` checks the measurable ones.

## Output

`presentaciones/<Unit title>.pptx`, plus a teacher-only image credits and replacement list in the topic's hidden folder. Report the PPTX path, source coverage, image-frame replacement notes, and verified versus unverified motion and visual checks.

