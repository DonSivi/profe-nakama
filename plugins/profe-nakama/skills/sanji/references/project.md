Block: Project — rules and parameters for the group research project («Proyecto», Word DOCX). Owned by sanji.

# Project («Proyecto»)

Defined by the user on 2026-10-11. Also apply every rule in [shared-documents](../../luffy/references/shared-documents.md).

## What a project is

- A «Proyecto» is a larger practice that requires research and group work: groups of at least 2 and at most 3 students.
- Group sizes are what the teacher answers when asked («Groups» below); 2–3 students is the usual size (IdT: 5 groups — four of 3 students and one of 4).
- It is based on one or more themes of the book; the user says which (e.g. themes 1 to 3, or all). Research topics sanji proposes must be in tune with that material.
- Possible components, depending on the theme: research, written work (Word with the sections of «Workflow» step 3), oral presentation, and sometimes something hand-made (a sign/rótulo, a diagram, a model/maqueta).
- Whenever a project includes an oral presentation, the students must ALWAYS prepare a PowerPoint for it (user, 2026-10-11).

## Topics and guiding points

- Topic assignment: either one topic for the whole class, or one topic per group (Workflow step 4).
- **Groups (creator, 2026-11-01):** «Cuando una práctica o proyecto sea en GRUPOS debes preguntarle al docente de cuántos integrantes será cada grupo y CUÁNTOS grupos serán». Ask both, one question at a time, returning each in «## Necesita al docente» with the same fixed texts as the practices: «¿Cuántos integrantes tendrá cada grupo?», then «¿Cuántos grupos habrá?»; never assume them. One case or topic per group. **The distribution is asked for each practice or project in groups** («puede ser que una práctica sea de 8 grupos de 2 y en otra sea 4 grupos de 3 integrantes y uno de 4»): never reuse another component's distribution, and it may be unequal (4 groups of 3 and 1 of 4). The section size may be kept as a fact of the topic (in the job tracker) only to propose distributions that add up, never to skip the question. In the spec: «distribucion»: {"integrantes": [...], "seccion": n}; the build refuses a group outside the distribution, two groups with the same topic, groups that do not add up to the section, or directions that state a number of groups or members (checked). The directions say only that the teacher gives the groups and their members («Trabajo en grupos, según la cantidad de integrantes que indique la persona docente»), while the distribution asked still builds one document per group (creator, 2026-11-03): «Siempre es mejor que indiques que la docente es la que indica la cantidad por grupo … Lo que te dije es solo para lo que se escribe en las indicaciones del documento».
- **Cases (creator, 2026-11-01):** «en proyectos los casos igual deberan ser de diferentes profesiones u oficios pero que implique investigar y analizar». Each group's case comes from a different trade or profession and leaves something to research and analyse: never give so much that nothing is left to research. The practice rule that the case brings everything needed to answer is only for practices.
- **Never drawing** to show knowledge: [shared documents](../../luffy/references/shared-documents.md) «No drawing» (a cartel's hand-made support is never graded). `project_docx.py` refuses an instruction that asks to draw.
- Even when each group has a different topic, the points to research/cover and the rubric are IDENTICAL for all groups.
- When each group has its own topic, generate ONE project Word per group (same document, only the topic changes) (user, 2026-10-11).
- The project guides students on what to research: give concrete guiding sub-questions they must answer in the written work and/or presentation (user's example for a topic about vehicles: «¿Cuándo fue creado el primer vehículo?», «¿Cuáles son las mayores empresas vendedoras de vehículos?»).
- The guiding points are common across groups, phrased so they apply to any of the assigned topics.
- **Solid cases (creator, 2026-11-01):** each topic is a concrete, solid business case: a short name and what the business does, without ambiguity. By judgement, not a fixed rule («No es una prohibición total, no es una regla, es más bien de sentido común y análisis … Dependerá de cuál es el objetivo»), the case does not give away what the student must discover or imagine: if the project evaluates imagining the clients, the case does not name them; if reading comprehension leads to them, it may. Never narrow the context more than needed («del barrio», «los jóvenes», «para estudiantes»; checked). Before proposing, read the cases of the practices, the presentation and the Antología, and repeat none.
- **Topic names:** each group's topic is a concrete place or business named plainly: [shared documents](../../luffy/references/shared-documents.md) «Names, places and numbers».

## Workflow: build it step by step, ONE question at a time

When the teacher asks for a project, ask one question, return it in «## Necesita al docente» with its fixed text and options (creator, notes 88–89; usted), stop and wait for the answer before the next. «Proyecto» here is the document's own name.
1. **Themes:** «Ahora es turno del proyecto. ¿Qué temas cubre?» — «Todos los temas» / «Solo algunos». After «Solo algunos», list the themes numbered by learning outcome and ask for the numbers: «Estos son los temas, por RA: **RA 1:** 1. <tema> · 2. <tema> … Por favor, escriba los números de los temas que desea incluir, separados por comas. Por ejemplo: 1, 3, 4.» Only themes the presentation covers, when the job has one ([quality checks](../../luffy/references/quality-checks.md) gate 2).
2. **Parts** (several may be chosen; research is always part of a project): «¿Qué partes tiene el proyecto?» — «Documento escrito» / «Presentación oral» / «Prototipo, maqueta o diagrama». Only when «Presentación oral» or «Prototipo, maqueta o diagrama» is chosen, ask next «¿Hará preguntas a cada grupo al final?» — «Sí» / «No» (never assume it; not always done); after «Sí», «¿Cuántas preguntas hará a cada grupo?» — «1» / «2» / «3» (a fixed number, so the rubric row can count correct answers without ambiguity; creator, 2026-10-14). Only with questions, add the instruction and the rubric row about the teacher's questions.
3. **Written document** (only when «Documento escrito» is chosen): «¿Qué partes tendrá el documento escrito que entregan los estudiantes?» — «Básico» (Portada, Desarrollo y Conclusión) / «Estándar» (Portada, Índice, Introducción, Desarrollo y Conclusión) / «Completo» (Portada, Índice, Introducción, Objetivos, Desarrollo, Conclusión y Referencias). The written-document part asks for exactly the sections of the chosen option.
4. **Topic assignment:** «¿Todos los grupos trabajan el mismo tema, o cada grupo uno distinto?» — «El mismo tema para todos» / «Un tema distinto por grupo».
5. **Groups:** «¿Cuántos integrantes tendrá cada grupo?», then «¿Cuántos grupos habrá?» (one question each; «Groups» above).
6. **Topics and guiding points:** «Le propongo estos temas y los puntos guía que tendrán en común todos los grupos: <temas> <puntos guía> ¿Los aprueba?» — «Aprobar» / «Pedir cambios».
7. **Rubric:** «Le propongo esta rúbrica para evaluar el proyecto: <criterios con sus puntos> ¿La aprueba?» — «Aprobar» / «Pedir cambios».
8. **Presentation time** (only with «Presentación oral»): «¿Cuántos minutos tendrá cada grupo para presentar?» — «5» / «10» / «15» (the teacher may also write another number in the tool's free text).
9. **First group first:** build ONLY the first group's Word and return it for approval with this text instead of luffy's usual one: «El documento del primer grupo está listo: <archivo>, en la carpeta «<carpeta>». ¿Lo aprueba? Al aprobarlo, hago los de los demás grupos con los mismos cambios.» — «Aprobar» / «Pedir cambios». Generate the remaining groups' documents only after it is approved, applying every correction (saves tokens and rework) (user, 2026-10-11).

## Document

- Generator: `scripts/project_docx.py spec.json "<hidden>/drafts/"` builds one DOCX per group (`Proyecto Grupo <n> - <Tema>.docx`); `scripts/deliver.py` copies each one to `proyecto/` only when it passes every check.
- Layout (creator, 2026-10-14): «Proyecto» title; the shared student data block (`student_block`: Unidad de estudio, Total de puntos / Puntos obtenidos, Porcentaje / Nota, Fecha de entrega; no «Valor»); a SHORT «Indicaciones generales» (only what applies to the whole project, e.g. group work and «lean las indicaciones de cada parte»); «Grupo <n>: <Tema>» with a one-line description; then ONE PART PER COMPONENT the user chose, titled like the practices' parts («Parte 1 – Investigación», «Parte 2 – Presentación», «Parte 3 – Documento escrito», «Parte n – Maqueta»...). Each part holds everything about its component: what to do, its requirements, and for research the guiding questions grouped under the book's theme titles WITHOUT numbers (only the questions are numbered, 1 to N across the part: «4. Transición» over questions «6, 7» reads badly; creator, 2026-10-14). Every part MUST open with a short introductory paragraph before its instructions (context and orientation: the topic, what is asked and why, the product or instrument to hand in, and how it connects with the other parts; mandatory in projects, unlike practices, where the task's indication is enough; creator, 2026-10-14; `project_docx.py` refuses a part without `intro`) and presents its requirements as short labelled paragraphs («**La presentación en PowerPoint.** …», «**La exposición.** …»), not as a bare list of bullets (spec: `intro`, `secciones` [{titulo, texto}]). Whatever a part explains is not repeated in the general indications. No «Resultado de aprendizaje», no «Objetivo». «Rúbrica» on its own page. No answer page. Spec keys: `directions`, `partes` [{titulo, intro?, indicaciones?, preguntas?}], `rubrica`, `groups`. Spacing: theme titles 12 pt before, questions 6 pt after; never add content to fill a page.
- **Order of the parts (creator, 2026-10-14):** each component the teacher asks for is its own part, always in this order: 1. Investigación, 2. Documento escrito (only when the teacher asks for one), 3. Presentación, 4. any extra hand-made or digital product (prototipo, maqueta, cartel, infografía...). Parts that were not requested are skipped and the rest are renumbered in that order. In the spec every part has `tipo`: `investigacion`, `document_kind`, `presentacion` or `elaboracion`; `project_docx.py` sorts the parts by it.
- Sources instruction: «Usen fuentes confiables e indíquenlas en <where>», where <where> is where the project shows them: the PowerPoint presentation, and/or the written Word when there is one. Never «anoten de dónde obtuvieron cada dato» (user, 2026-10-11).
- Guiding questions use `{campo}` so the wording is identical across groups except for the topic.
- The project Word follows the practice's institutional header and page layout (same header block: `scripts/header.py`, see the [practice blueprint](../../brook/references/practice.md) «Page header and page setup»), with the title saying «Proyecto» instead of «Práctica».

- Page layout: same rules and mandatory `scripts/check_pages.py` check as practices (practice blueprint «Page layout»).
- **Never a blank page (creator, 2026-10-20):** groups 4, 5 and 7 of the BETA project had an empty page before the rubric, because empty paragraphs before the page break spilled over a full page. Run `check_pages.py` on EVERY group's document, not only the first: a topic of a different length moves the page break.

## Rubric

- **Few rows, to make the teacher's grading simple (creator, 2026-10-14):** ONE row per part, plus only the aspects that cannot be judged inside a part. For an oral presentation keep separate rows for «Exposición oral», «Participación del grupo» and «Respuestas a las preguntas de la persona docente» (when the teacher asks questions), because the «Presentación» row judges the PowerPoint itself. Do not force one or two rows artificially, but 9 rows versus 3–5 is a big difference for the teacher. Rubric aspects name the part only, never «(Parte n)» (creator, 2026-10-14). IdT: Investigación, Presentación en PowerPoint, Exposición oral, Participación del grupo, Respuestas a las preguntas de la persona docente — 5 rows, 15 points.

- Levels, wording, unambiguous criteria and the one-page layout: [quality checks](../../luffy/references/quality-checks.md) gate 3, as in practices.
- Designed by analysis so every row has a real middle level (see the practice blueprint's rubric-design rule).
- One rubric for all groups.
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
- Anything else not stated above: ask the user; do not invent it.
