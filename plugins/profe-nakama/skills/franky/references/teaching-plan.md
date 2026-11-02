Block: Plan de práctica pedagógica — rules for the teacher's planning document (Word DOCX). Defined by the creator on 2026-10-14. Owned by franky.

# Plan de práctica pedagógica

The MEP planning table that documents, per learning outcome, what the teacher and the students did and which evidence it produced. It is built AFTER the materials, from what was really created: it never invents activities that were not made. Also apply [shared documents](../../luffy/references/shared-documents.md) only where it does not contradict this block (this document has its own format, below).

Sources the creator gave (MEP): «Orientaciones planificación pedagógica ETP 2025» (strategy and evidence rules, worked example) and the «Compendio de estrategias para la mediación pedagógica» 2023 (technique names; see [activity repertoire](../../brook/references/activity-repertoire.md)).

## Input gate and RAs without material

The plan ALWAYS lists every RA of the unit and all its essential knowledge, exactly as the programme writes them, even RAs or subthemes the job left out (creator, 2026-10-14). Without the programme rows (A) it cannot be built at all.

Columns 3 and 4 of an RA are filled only when that RA has:
- **A.** The curriculum rows: the literal RA, its essential knowledge (saberes esenciales) and its achievement indicators (indicadores de logro), from the programme PDF.
- **B.** The approved book text of that RA.
- **C.** The RA's practice(s), built.
- **D.** The unit's PowerPoint presentation, built and covering that RA (the teacher's main strategy).
Optional, used when they exist: the project, the review quizzes in the deck (Kahoot), the questionnaire. The exam is never used in this plan.

The questionnaire (`cuestionarios/Cuestionario RA<n>.docx`) is a wildcard for the teacher (creator, 2026-10-15): one day students answer it individually, another day it feeds a round table or a group activity. It is complementary, never the first option and not for every RA: cross each RA's achievement indicators with what its practices and project really cover, and add the questionnaire only where it covers an indicator they leave uncovered and that is answered with knowledge (or when there is doubt about what else to place). Then write one E/ paragraph aimed at that gap, with the indicator's verb and content («E/ Describe el impacto de una violación de seguridad, respondiendo el cuestionario en forma individual o grupal…»), and its evidence («Conocimiento: Cuestionario resuelto sobre <that content>»). Its questions also serve as a reference for the RA's content.

**A complementary practice (creator, 2026-11-01):** everything should already be covered by the practices, the deck and the project, because brook proposes the practices in step with the indicators. When an indicator is still uncovered and asks to do something (create, interpret, analyse a case), franky proposes a complementary practice in its «## Resultado»: a «Práctica» of the catalog, with its name, folder and format, never an «Actividad» nor any other document. luffy offers it to the teacher, and it is built only if the teacher approves. Until then the plan never lists it.

An RA without B, C and D keeps columns 3 and 4 blank (only the «D/» and «E/» marks stay in column 3, for the teacher to write next to them). Never invent strategies or evidences for it. In the chat, in plain words, say for each blank RA why it is blank (nothing was made for it, no practice, nothing that shows how it was taught) and recommend how to cover it (e.g. a practice, a short video, a film or documentary with a guide of questions, a case study), and offer to make it. The same applies to a subtheme the materials did not cover inside a filled RA: list it in the chat with a recommendation.

The user may leave the blank cells as they are, or fill them by hand in their own words. Offer to review what they write: check it against these rules and the MEP's (verb in third person + content + technique, verbs at or below the RA's level, coverage of the indicators, evidence type + name + topic, length) and point out, in plain words, what is unclear or does not follow them, with a corrected version.

## Document format

- Built from scratch (never by editing the user's template file), copying the template's look: letter size, landscape, Century Gothic, normal 2.5 cm margins, no empty paragraphs before or between the tables, no floating table position. Header: the same institutional header as the practices: the MEP and government logos on the left margin and the CTP de Pavas crest (only for that school) on the right margin, with no text box (creator, 2026-10-16), written by `apply_header(..., keep_geometry=True)` in `scripts/header.py`: the landscape arrangement the creator set in Word (2026-10-15), with the logos on the left margin and the crest on the right margin; the top margin is at least 1.32 in so the tables start below the logos. The landscape orientation is kept. The page number goes to the footer as in the practices («Página X | Y», `page_bar`), because the crest takes the top-right corner.
- Template: the MEP «Plantilla-Practica-Pedagogica» the creator gave on 2026-10-15 (it replaces the first template). Both tables span exactly the text width (the template's 106% spills past the margins).
- Table 1, administrative data (12 pt, labels bold, values regular): a dark-blue title row «PLAN DE PRÁCTICA PEDAGÓGICA» (fill 1F3864, white bold text, centred); Centro educativo; Nombre de la persona docente | Nivel | Curso lectivo; Especialidad | Modalidad | Campo detallado; Subárea | Unidad de estudio | Tiempo estimado (columns about 36 / 25 / 39%); Competencias para el desarrollo humano | Eje de la política educativa (57 / 43%). «Modalidad», «Competencias para el desarrollo humano» and «Eje de la política educativa» are drop-down lists (Word combo boxes) with the template's full catalogs, saved in `assets/plan-catalogs.json` (modalidad 3, competencias 15 numbered as «7. Discernimiento y responsabilidad», eje 3); the value shown is always the catalog entry that matches the programme, and the generator stops when the programme's value is not in the catalog. All values come from the programme and the job data: «Campo detallado» with its code and name, «Tiempo estimado» the unit's hours, and the unit's competence and policy axis. Per the MEP «Orientaciones», programmes without competences or axis (EBNC model, exploratory workshops, technologies) write «Valores y actitudes» instead of the competence and omit the axis.
- Table 2, the plan: header row (12 pt bold, white on 1F3864, centred, repeated on every page): «Resultados de aprendizaje» | «Saberes esenciales» | «Estrategias para la mediación pedagógica» | «Evidencias de aprendizaje» | «Tiempo estimado (horas)»; column widths as the template (2.0 / 2.09 / 2.3 / 2.09 / 1.09 inches, scaled to the text width). One row per RA of the unit (all of them), then a last row «Observaciones» (bold) with an empty merged cell. Rows MAY split across pages and the table may continue on the next page: here the no-split rules of the other documents do not apply.
- Right under the plan table, the legend «D/ Docente» and «E/ Estudiante» (10 pt), as in the template.
- Body text: every cell of the plan rows at 10 pt (the template's size for strategies and evidences). Single line spacing, no space after. No word may be wider than its column (checked at these sizes).

## Columns 1 and 2: copied literally

- Column 1: the RA exactly as the programme writes it, with its number («1. Evaluar la importancia…»).
- Column 2: the RA's essential knowledge exactly as the programme writes it (same words, capitals and punctuation), keeping its levels: theme («•»), subtheme («◦», indented), and a third level («▪») when the programme has one. All of it, including subthemes the job did not cover.

## Column 3: strategies (D/ teacher, E/ student)

- Every paragraph starts with «D/ » (the teacher) or «E/ » (the students); the prefix is never removed and the text goes right after it. One empty paragraph separates each D/ or E/ paragraph from the next.
- Structure of each paragraph (Orientaciones 2025): **verb in third person + content + didactic technique (+ resource)**, e.g. «E/ Identifica el vocabulario usado en mercadeo mediante la técnica didáctica del crucigrama». Name techniques as the MEP compendium does (exposición, estudio de casos, matriz de clasificación, cuadro comparativo, gamificación, proyecto…).
- **D/ first:** the teacher's main strategy is almost always the exposition with the unit's PowerPoint presentation, written as «D/ Explica … mediante la técnica de la exposición, con una presentación en PowerPoint…»; add the deck's review quiz (Kahoot) when the deck has one for that RA.
- **E/ next:** one paragraph per real student activity of that RA: each part or group of parts of its practice, the project when it covers that RA, and other built activities. Never an activity that was not made.
- **Verbs and taxonomy:** the student verbs are at or below the taxonomic level of the RA's verb (Bloom: 1 recordar, 2 comprender, 3 aplicar, 4 analizar, 5 evaluar, 6 crear), as in the MEP example (RA «Seleccionar», level 2, with «Reconoce», level 1, and «Identifica», level 2).
- **Indicators:** the strategies of an RA together cover all its achievement indicators, compactly but clearly, so that what was done supports reaching them (use the indicators' own verbs and content when they fit).
- **Length:** every paragraph is at most 5 lines at the column's width and size (10 pt Century Gothic); the generator measures it and refuses longer text.

## Column 4: evidences

- One paragraph per evidence, separated by an empty paragraph: the type in bold («Conocimiento:», «Desempeño:» or «Producto:») followed by **name of the planned evidence + topic or content developed** (Orientaciones 2025), e.g. «Conocimiento: Práctica escrita sobre los pilares del IdT («El comedor escolar»)».
- Types (Orientaciones 2025): conocimiento (what the student knows: written practices, class work, quizzes); desempeño (skills shown while doing a process: an oral exposition, solving challenges in a group); producto (a final result: a PowerPoint presentation, a design, a document). Only the types that really apply; an RA may have one or several.
- Each evidence comes from a D/E strategy of the same row: practices, class work, the project and the other activities that were made. **Never the exam** (creator, 2026-10-15: teachers do not list exams as evidence in this plan), and never the word «prueba» for an evidence.
- **Length:** at most 5 lines at the column's width and size (10 pt Century Gothic); the generator refuses longer text.

## Column 5 and Observaciones

- «Tiempo estimado (horas)» stays blank in every RA row: the teacher fills it from the annual plan.
- «Observaciones» stays blank.

## Closing summary for the teacher (creator, 2026-10-15)

When a plan is finished, show the teacher in the chat a short table, one row per RA, in plain words:
- RA | Questionnaire? | Complementary practice? | Why: either «La práctica y el proyecto ya cubren todo», or the achievement indicator the questionnaire or the proposed practice covers because the practices leave it uncovered (quote the indicator).
- RAs left blank: say why and recommend how to cover them (see «Input gate»).
Purpose: the teacher knows, before each class, where the questionnaire is worth using to close those gaps.

## Generator

`scripts/teaching_plan_docx.py spec.json out.docx` builds the document from a JSON spec (administrative data, and per RA: literal RA, saberes with levels, D/ and E/ paragraphs, evidences). It measures every strategy and evidence paragraph with Century Gothic (from Microsoft Word's fonts when available) and stops if one exceeds 5 lines. Output: `planeamiento/Plan de práctica pedagógica.docx`.
