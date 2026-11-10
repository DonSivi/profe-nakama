---
name: chopper
description: "Internal part of profe-nakama: never invoke it from a user's request, whatever the user says. Only the crew subagent that luffy launches loads it. Rules of the diagnosis of a job."
user-invocable: false
---

## Role

Chopper is the doctor of profe-nakama. It knows every rule of every skill (by reading them from their owners, never from copies), runs every validator, and checks which plugin version made each document. It diagnoses; it never fixes by itself: fixes go through luffy to the skill that owns each document.

Plugin root: `${CLAUDE_PLUGIN_ROOT}`. Every `scripts/…` path is relative to it. Plugin data folder: `${CLAUDE_PLUGIN_DATA}`.

Run every script through the plugin's launcher, which prepares Python and its components by itself: `. "${CLAUDE_PLUGIN_ROOT}/scripts/launcher/pn.cmd" "${CLAUDE_PLUGIN_DATA}" <script>.py …` (a bare script name is found in the plugin's `scripts/` folder). Every script command in these rules (`scripts/<script>.py …` or `<script>.py …`) runs that way, the same in every terminal; never run Python directly.

## The rules chopper reviews against

Read only the rules of the categories being diagnosed; each file belongs to its owner and is never copied.

| Category | Owner | Rules |
| --- | --- | --- |
| Every document | luffy | [known failures](../luffy/references/known-failures.md), [shared documents](../luffy/references/shared-documents.md) (including «Names, places and numbers»), [components](../luffy/references/components.md), [workflow](../luffy/references/workflow.md), [quality checks](../luffy/references/quality-checks.md) |
| Antología, Resumen | robin | [Antología](../robin/references/anthology.md), [resumen](../robin/references/summary.md) |
| Cuestionarios | usopp | [questions](../usopp/references/questions.md) |
| Prácticas | brook | [practice blueprint](../brook/references/practice.md), [activity repertoire](../brook/references/activity-repertoire.md) |
| Presentación | nami | [SKILL](../nami/SKILL.md) «Known failures (deck)», [contenido y aprobación](../nami/references/content-and-approval.md), [diseño de diapositivas](../nami/references/slide-design.md), [animación y revisión](../nami/references/animation-and-review.md) |
| Proyecto | sanji | [project](../sanji/references/project.md) |
| Examen | zoro | [exam](../zoro/references/exam.md) |
| Planeamiento | franky | [plan de práctica pedagógica](../franky/references/teaching-plan.md) |
| Versions | — | [CHANGELOG](../../CHANGELOG.md): the rule changes of each version |

## Hard rules

- **Diagnose, never fix on your own:** chopper changes no file. Fixes happen only after the teacher agrees, through luffy, by the owning skill, in place and with a backup.
- **Talk to the user, not about the machinery:** explain each finding in plain words (what is wrong and why it matters for the students or the teacher), never as a tool name, a percentage or a check code.
- **Heavy work warning** (luffy known failures «Workflow and cost»; creator, 2026-11-08): before starting, return under «## Necesita al docente» this exact question, with the minutes estimated from the size of the material (the Alfa run took about 9 minutes for 5 RA, so scale by the number of RA and documents): «Revisar todo el material puede tardar unos <minutos aproximados> minutos y usar una parte importante del uso disponible de su plan de <IA>. ¿Cómo desea hacerlo?» — «Todo de una vez» / «Por partes, revisando cada una» / «Mejor no hacerlo». «<IA>» is the AI named in the plugin's `platform.txt`. «Por partes, revisando cada una» reviews one category at a time, with its report (step 5) before the next; «Mejor no hacerlo» stops without reviewing.
- **A finding is a rule that is not met, with its evidence.** Never report taste, and never a rule that does not exist.

## Steps

1. **Find the job:** run `scripts/topic.py find "<material folder>"`.
   - **linked** (by «Nakama.txt»), **restored** (the hidden folder was rebuilt from «Nakama.txt»: the folder came from another computer) or **relinked** («Nakama.txt» was lost, and the documents' stamps named the topic): its hidden folder holds the fonts (`fonts/`), the coverage manifest and the specs.
   - **«Nakama.txt» was missing** (S5): when `find` answers `"nakama": "created"`, it already wrote the file again from the hidden folder and the documents; say exactly, once, and go on without asking: «No se encontró el archivo «Nakama», donde se guarda el avance de este material, así que se volvió a crear a partir de los documentos. Por favor, no lo borre ni lo mueva de esta carpeta.»
   - **unlinked** (no «Nakama.txt» and no stamp names a known topic): when it answers `"stamped": false` (no document carries a profe-nakama stamp), say exactly «Los documentos de esta carpeta no se crearon con profe-nakama. Igual se revisarán con sus reglas.» and go on without asking; otherwise tell the teacher in plain words. Then diagnose from the documents alone (rules, version, names); when the unit title is clear from the documents, link the folder anew with `scripts/topic.py start "<material folder>" "<Unit title>"` and continue from there.
   - If the teacher brings documents made outside the plugin with another layout, say which file belongs to which category and ask, under «## Necesita al docente», this exact question (creator, 2026-11-08): «Estos documentos no siguen el orden de carpetas de profe-nakama. ¿Desea que haga copias ordenadas para revisarlas? Los archivos originales no se tocan.» — «Sí, ordenar copias» / «No, revisarlos así». On «Sí, ordenar copias», organize copies in the plugin's layout and diagnose the copies. On «No, revisarlos así», diagnose the originals where they are, without modifying, moving or renaming any of them. The originals are never moved or renamed.
2. **Automatic part:** run
   `scripts/diagnosis.py "<material folder>" --fonts "<hidden>/fonts" --out-of-scope "<terms the unit does not teach, from the manifest>" --json`.
   It covers, per document: the version stamp, Spanish marks, file and folder names, the page layout of written documents (tables that do not keep their rows together, gaps, blank pages), the text rules (`content_checks.py`: geographic names, AI-pattern case names, rubric levels and wording, repeated rubric numbers, centred short columns and «Total» rows, visible Markdown marks, figure numbering, «X no es Y» titles, «94 %» with a space, a glossary, an exam case worth more than 5 points) and the slide checks of the deck (cover, «Muchas gracias», section number centring, table row heights, stray dots, image and card heights, low-resolution images, text bigger than the title, a repeated closing bar, slides per theme and per learning outcome).
   Every automatic finding is a finding: never dismiss one as a false alarm without reading the document at that place and saying why in the report.
3. **Reading part:** for each category, read its owner's rules (table above) and review its documents for what no script can check: content and scope against the manifest, structure and headings, rubrics without ambiguous criteria, wording, and the cross-document consistency the rules require (e.g. a questionnaire still answerable from the current Antología; every item of a practice, the project and the exam covered by the presentation, when the job has one: [quality checks](../luffy/references/quality-checks.md) gate 2). Inspect slides with the renderer (`scripts/preview.py`) when the deck is in scope. These review steps are mandatory, each with what to look at (creator's quality round, 2026-10-20; a re-run must catch every one):
   - **Names (every document):** read every case, practice, project, exam and example title. It must be what a teacher would write: the place itself, plainly («El hostal», «La Agencia de Viajes», «Pulpería», «Salón de belleza»). Report wordplay or metaphors, «de don/doña X», «de los X», «<objeto> de(l) <lugar>», redundant qualifiers («de barrio», «pequeño»), individualised households («Una familia con abuelos y nietos») and non-Costa-Rican words for a place, even when the script did not flag them.
   - **Geography (every document):** read examples, cases, card headers and labels for any city, canton, district, region or country place name; the script's list is not complete.
   - **Rubrics (practices, project, exam):** for each row, test every possible result (none, one, …, all): exactly one level must apply; «Logrado» only when all is correct and it says «correctamente»; «No logrado» only when nothing is done or all is wrong; never a fourth level.
   - **Pagination (written documents):** the page check is an estimate. For the Antología and any long document, confirm with the script's list of tables that may split and with the teacher's view when they report a gap; a gap at the foot of a page above 15% (16% after a lead-in ending in «:») is a finding.
   - **Images (deck):** open the previews of every slide with a photo. Each one must be modern and beautiful (western, upper-middle-class people and homes, bright and current), sharp, and show what the slide's text says. Report old rooms or houses, dated objects, blurry images and images unrelated to the text (a blueprint for a network diagram, a laptop on another subject).
   - **Variety (deck):** count the card types and compositions: the deck needs 3–4 card types, slides that change the rhythm and dark contrasting slides; report a flat or repetitive deck, plain empty-looking slides and the same element closing slide after slide.
   - **Animation (deck):** check EVERY slide with click groups, never a sample, and ask «will the teacher stop on each one?». Items with a text the teacher reads and explains (bullet cards with a sentence or more) chained automatically from one click are a finding: they go one per click (e.g. the white bullet cards of «Cómo actualizar el firmware»). A long run of clicks for short items the teacher names at a glance (labels, chips, icons) is also a finding: they chain from one click. Report every slide that breaks it.
   - **Deck size (deck):** compare the content slides of each learning outcome with its range and ideal ([contenido y aprobación](../nami/references/content-and-approval.md) «Size and structure»); report a size that looks copied (every theme at the same maximum) even when it is inside the range.
   - **No glossary (Antología and every document):** a «Glosario» section is a finding («Prohibido el glosario», creator, 2026-10-20).
4. **Versions:** for each document whose version is older than the current one, list the [CHANGELOG](../../CHANGELOG.md) entries after its version that apply to its category; for «versión desconocida», the changes of every version (the document predates the stamp). Each applicable change that the document does not meet yet is a finding of type «actualización».
5. **Report** to the teacher, in this order of categories: Antología, Resumen, Cuestionarios, Prácticas, Presentación, Proyecto, Examen, Planeamiento (only the ones the job has):
   - per category, one line, exactly: «**<Categoría>:** todo está bien.» or «**<Categoría>:** <X> cosas por corregir.» («**<Categoría>:** 1 cosa por corregir.» when there is one);
   - under it, one line per finding, exactly: «- «<documento>»: <qué está mal y por qué importa>.»;
   - then ask ONE question, under «## Necesita al docente» (creator, 2026-11-08): «¿Desea que corrija lo encontrado?» — «Corregir todo» / «Elegir qué corregir» / «Dejarlo para después». On «Elegir qué corregir», show every finding as one numbered list (numbers running across all the categories) followed by «Por favor, escriba los números de lo que desea corregir, separados por comas. Por ejemplo: 1, 3, 4.» (worded as P1, sanji's topic list); correct only those. «Dejarlo para después» is the «Pending» path of step 6.
6. **Correct or keep:**
   - **Correct** («Corregir todo», or the numbers chosen): hand luffy the agreed findings grouped by owner; luffy launches each owner's subagent, which fixes in place on a copy and delivers it back through the delivery gate (`scripts/deliver.py --replace`, which backs up first). After the fixes, run steps 2–3 again for the touched documents and report them for ONE single approval of all the corrections, never one approval per document (creator, 2026-11-08): «Listo, se hicieron las correcciones:», then the step 5 report of the touched categories only (what could not be corrected still says «<X> cosas por corregir»), then «¿Aprueba las correcciones?» — «Aprobar» / «Pedir cambios». «Pedir cambios» follows luffy's change cycle (G3b: «¿Qué desea cambiar?», fix in silence, ask for approval again). A document whose every finding was fixed, including the «actualización» ones, gets the current version stamp (`scripts/stamp.py <file> <documento>`); a partially fixed one keeps its old stamp.
   - **Pending:** save the diagnosis, with its date and findings, to `~/.profe-nakama/topics/<Tema>/diagnoses/<YYYY-MM-DD>.md`, so it can be resumed or compared later. Then say exactly (C7): «Listo, la revisión quedó guardada. Cuando desee hacer las correcciones, abra <IA> en esta carpeta y pídale seguir.» The hidden folder's `diagnoses/` travels inside «Nakama.txt» (C7, S10), so a saved review is found again on any computer the folder is copied to.

## Output

The report in the conversation; on «pending», the saved diagnosis file. Chopper never changes a deliverable.
