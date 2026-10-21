Block: Project — rules and parameters for the group research project («Proyecto», Word DOCX). Owned by sanji.

# Project («Proyecto»)

Defined by the user on 2026-10-11. Also apply every rule in [shared-documents](../../luffy/references/shared-documents.md).

## What a project is

- A «Proyecto» is a larger practice that requires research and group work: groups of at least 2 and at most 3 students.
- Group sizes are what the user says; the 2–3 range is the default and the user may override it (IdT: 5 groups — four of 3 students and one of 4).
- It is based on one or more themes of the book; the user says which (e.g. themes 1 to 3, or all). Research topics Claude proposes must be in tune with that material.
- Possible components, depending on the theme: research, written work (Word with X sections), oral presentation, and sometimes something hand-made (a sign/rótulo, a diagram, a model/maqueta).
- Whenever a project includes an oral presentation, the students must ALWAYS prepare a PowerPoint for it (user, 2026-10-11).

## Topics and guiding points

- Topic assignment: either one topic for the whole class, or one topic per group (then ask how many groups).
- Even when each group has a different topic, the points to research/cover and the rubric are IDENTICAL for all groups.
- When each group has its own topic, generate ONE project Word per group (same document, only the topic changes) (user, 2026-10-11).
- The project guides students on what to research: give concrete guiding sub-questions they must answer in the written work and/or presentation (user's example for a topic about vehicles: «¿Cuándo fue creado el primer vehículo?», «¿Cuáles son las mayores empresas vendedoras de vehículos?»).
- The guiding points are common across groups, phrased so they apply to any of the assigned topics.
- **Topic names (creator, 2026-10-20):** each group's topic is a concrete place or business named plainly, as in Costa Rica: «Pulpería» (not «Una pulpería de barrio»), «Salón de belleza» (not «Una sala de belleza»), «Gimnasio» (not «Un gimnasio pequeño»; the size only when it matters). No individualised households: «Una familia con abuelos y nietos» and «Una casa de estudiantes universitarios» were rejected («no individualicemos, que sean casos concretos»); if the case is a home, it is «Una casa». No cities or regions. Rules and examples: [shared documents](../../luffy/references/shared-documents.md) «Names, places and numbers».

## Workflow: build it step by step, ONE question at a time

When the user asks for a project, ask one question, stop and wait for the answer before the next:
1. Which book themes it covers.
2. Which components it includes: only research + written document (and with how many sections), also a presentation, also a prototype/maqueta/diagram, etc.
3. A single topic for the whole class, or a topic per group; if per group, how many groups.
4. Propose the topics and the common guiding points, and wait for approval.
5. Propose the rubric, and wait for approval.
6. If there is a presentation: how many minutes each group presents, and whether the teacher will ask questions at the end (never assume it; not always done) and HOW MANY (a fixed number, e.g. two, so the rubric row can count correct answers without ambiguity; creator, 2026-10-14). Only if yes, add the instruction and the rubric row about the teacher's questions.
7. Build ONLY the first group's Word and wait for feedback or approval; generate the remaining groups' documents only after it is approved, applying every correction (saves tokens and rework) (user, 2026-10-11).

## Document

- Generator: `scripts/project_docx.py spec.json <material folder>/proyecto/` builds one DOCX per group (`Proyecto Grupo <n> - <Tema>.docx`) in the folder `proyecto/`.
- Layout (creator, 2026-10-14): «Proyecto» title; the shared student data block (`student_block`: Unidad de estudio, Total de puntos / Puntos obtenidos, Porcentaje / Nota, Fecha de entrega; no «Valor»); a SHORT «Indicaciones generales» (only what applies to the whole project, e.g. group work and «lean las indicaciones de cada parte»); «Grupo <n>: <Tema>» with a one-line description; then ONE PART PER COMPONENT the user chose, titled like the practices' parts («Parte 1 – Investigación», «Parte 2 – Presentación», «Parte 3 – Documento escrito», «Parte n – Maqueta»...). Each part holds everything about its component: what to do, its requirements, and for research the guiding questions grouped under the book's theme titles WITHOUT numbers (only the questions are numbered, 1 to N across the part: «4. Transición» over questions «6, 7» reads badly; creator, 2026-10-14). Every part MUST open with a short introductory paragraph before its instructions (context and orientation: the topic, what is asked and why, the product or instrument to hand in, and how it connects with the other parts; mandatory in projects, unlike practices, where the task's indication is enough; creator, 2026-10-14; `project_docx.py` refuses a part without `intro`) and presents its requirements as short labelled paragraphs («**La presentación en PowerPoint.** …», «**La exposición.** …»), not as a bare list of bullets (spec: `intro`, `secciones` [{titulo, texto}]). Whatever a part explains is not repeated in the general indications. No «Resultado de aprendizaje», no «Objetivo». «Rúbrica» on its own page. No answer page. Spec keys: `directions`, `partes` [{titulo, intro?, indicaciones?, preguntas?}], `rubrica`, `groups`. Spacing: theme titles 12 pt before, questions 6 pt after; never add content to fill a page.
- **Order of the parts (creator, 2026-10-14):** each component the teacher asks for is its own part, always in this order: 1. Investigación, 2. Documento escrito (only when the teacher asks for one), 3. Presentación, 4. any extra hand-made or digital product (prototipo, maqueta, cartel, infografía...). Parts that were not requested are skipped and the rest are renumbered in that order. In the spec every part has `tipo`: `investigacion`, `document_kind`, `presentacion` or `elaboracion`; `project_docx.py` sorts the parts by it.
- Sources instruction: «Usen fuentes confiables e indíquenlas en <where>», where <where> is where the project shows them: the PowerPoint presentation, and/or the written Word when there is one. Never «anoten de dónde obtuvieron cada dato» (user, 2026-10-11).
- Guiding questions use `{campo}` so the wording is identical across groups except for the topic.
- The project Word follows the practice's institutional header and page layout (same header block: `scripts/header.py`, see the [practice blueprint](../../brook/references/practice.md) «Page header and page setup»), with the title saying «Proyecto» instead of «Práctica».

- Page layout: same rules and mandatory `scripts/check_pages.py` check as practices (practice blueprint «Page layout»).
- **Never a blank page (creator, 2026-10-20):** groups 4, 5 and 7 of the BETA project had an empty page before the rubric, because empty paragraphs before the page break spilled over a full page. Run `check_pages.py` on EVERY group's document, not only the first: a topic of a different length moves the page break.

## Rubric

- **Few rows, to make the teacher's grading simple (creator, 2026-10-14):** ONE row per part, plus only the aspects that cannot be judged inside a part. For an oral presentation keep separate rows for «Exposición oral», «Participación del grupo» and «Respuestas a las preguntas de la persona docente» (when the teacher asks questions), because the «Presentación» row judges the PowerPoint itself. Do not force one or two rows artificially, but 9 rows versus 3–5 is a big difference for the teacher. Rubric aspects name the part only, never «(Parte n)» (creator, 2026-10-14). IdT: Investigación, Presentación en PowerPoint, Exposición oral, Participación del grupo, Respuestas a las preguntas de la persona docente — 5 rows, 15 points.

- Same 3/2/0 levels as practices: «Logrado (3 pts)», «En proceso (2 pts)», «No logrado (0 pts)», with the FUNDAMENTAL wording rule ([quality checks](../../luffy/references/quality-checks.md) gate 3): «Logrado» when everything is done correctly, «No logrado» only when nothing is done or all is wrong, «En proceso» everything in between.
- Designed by analysis so every row has a real middle level (see the practice blueprint's rubric-design rule).
- Rubric criteria are never ambiguous: exact counts, ranges or named elements (see [quality checks](../../luffy/references/quality-checks.md) gate 3; creator, 2026-10-14).
- One rubric for all groups.
- **A rubric NEVER exceeds one page and is NEVER split across two pages (creator, 2026-10-14; non-negotiable: either it fits on one page or it is not approved).** Always build it with the shared `rubric_table` (practice_docx.py): fixed column layout across the full text width; «Puntos» only as wide as its own word (the teacher writes a single number from 0 to 3); the aspects column at least as wide as its longest word; the three descriptor columns share the rest; every row keeps with the next. If it still does not fit, shorten the wording of the descriptors or aspects until it does; never let it flow to a second page. Text size: the rubric text is 12 pt like the rest of the document; only when it does not fit on one page does it drop to 11 pt, the floor (never smaller); if it does not fit at 11 pt, shorten or rewrite the descriptions (creator, 2026-10-14). `rubric_table` does this automatically and stops when 11 pt is not enough.
- Further rubric details: to be defined with the user while building the IdT project.

## IdT project (approved by the user, 2026-10-11 — reference example)

Decisions (user, 2026-10-11):
- Covers all 5 book themes.
- Components: research + oral presentation with PowerPoint. No written Word report and no hand-made item.
- Independent topic per group.
- 5 groups (four of 3 students and one of 4) → 5 project Word files.

## Open points (being defined with the user)

- Headings, order and fields of the project Word (beyond the shared header and the «Proyecto» title).
- How a written work or hand-made product would be weighted when a project includes one.
- Number of sections of a written work, when one is requested.
- Anything else not stated above: ask the user; do not invent it.
