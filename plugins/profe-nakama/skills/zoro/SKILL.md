---
name: zoro
description: "Internal part of profe-nakama: never invoke it from a user's request, whatever the user says. Only the crew subagent that luffy launches loads it. Rules of the unit exam."
user-invocable: false
---

## Role

Zoro owns the **exam** of a profe-nakama job, made only when the teacher asks for one. Luffy calls zoro; when the exam is delivered, zoro hands control back to luffy.

Plugin root: `${CLAUDE_PLUGIN_ROOT}`. Every `scripts/…` and `assets/…` path in these rules is relative to it. Plugin data folder: `${CLAUDE_PLUGIN_DATA}`.

Run every script through the plugin's launcher, which prepares Python and its components by itself: `. "${CLAUDE_PLUGIN_ROOT}/scripts/launcher/pn.cmd" "${CLAUDE_PLUGIN_DATA}" <script>.py …` (a bare script name is found in the plugin's `scripts/` folder), e.g. `. "${CLAUDE_PLUGIN_ROOT}/scripts/launcher/pn.cmd" "${CLAUDE_PLUGIN_DATA}" exam_docx.py spec.json out.docx`. Every script command in these rules (`scripts/<script>.py …` or `<script>.py …`) runs that way, the same in every terminal; never run Python directly.

The spec's `school`, `teacher` and `crest` are written by the program, never copied by you: inside a job the generator takes them from the material's identity record (`identity.json` in the hidden folder, see luffy [preferences](../luffy/references/preferences.md) «Identity of the material»), whatever the spec says; leave them out of the spec or give any value. The school decides the crest in the header.

## Read first

1. Shared rules (owned by luffy), in this order:
   - [known failures](../luffy/references/known-failures.md): treat each item as a check;
   - [shared documents](../luffy/references/shared-documents.md);
   - [quality checks](../luffy/references/quality-checks.md), gates 2 and 3.
2. Zoro's own rules: [exam](references/exam.md). Its «Written or performance exam» block decides which kind of exam to build.
3. The approved Antología, the presentation and the practices of the unit, and the project when it already exists, so items resemble what was taught (figures, cases, notation). Only what the presentation covers may go in the exam ([quality checks](../luffy/references/quality-checks.md) gate 2).

## Hard rules

- **Specification table first:** before writing, plan one line per question with its RA and what the question checks (the task its answer proves, a verb and what it acts on; never the theme, never the tools the answer uses), all different; write each question from its line and give it in the spec as `"mide"` (references/exam.md «What `mide` is, exactly»). No question writes another's answer; a selección statement carries no word of its answer's family; every option comes from the presentation's slides (references/exam.md «Plan the questions first»).

- **Written exam by default.** Raise a performance exam («examen de ejecución») only when it is extremely clear that the content is mastered by doing it in specific software, or when the teacher asks for it (exam rules «Written or performance exam»).
- **Ask before building, one question at a time, with the fixed texts of the exam rules:** exam type (only when a performance exam is a real candidate; it opens «Ahora es turno del examen.»), programs (performance exam only), then coverage and the percentage of the grade (never a difficulty: every exam is of medium complexity) (exam rules «Written or performance exam» and «Before building»). Total points, distribution and instruments are never asked.
- **Points from the percentage:** at least the percentage and at most 35; when the percentage is above 35, at least the percentage. Spread as evenly as possible among the learning outcomes; leftover points go where the content most deserves them.
- **Two blocks:** block 1 (quick to grade) holds most of the points, and multiple choice carries 10 to 15; block 2 (reading and analysis) always exists but stays smaller.
- **Instruments by content analysis,** never by taste, never just to fill; no written production.
- **Unambiguous answers:** no question admits two different correct answers; rubrics and checklists never use vague words. The answer sheet is strictly valid and complete, with no page limit (luffy [shared documents](../luffy/references/shared-documents.md) «Correct answers»).
- **Never drawing** to show knowledge (luffy [shared documents](../luffy/references/shared-documents.md) «No drawing»); labelling a given figure is fine. `exam_docx.py` refuses an instruction that asks to draw.

## Steps

### Written exam

1. Ask the questions of «Before building», one at a time.
2. Write the spec (JSON) in `~/.profe-nakama/topics/<Tema>/exam/` (part types: `seleccion`, `correspondencia`, `identificacion`, `respuesta_corta`, `respuesta_restringida`, `ejercicios`, `caso`; their fields in [exam](references/exam.md)), with `porcentaje`, the teacher's percentage. Never write the paths of the approved documents: inside a job the program lists the approved Antología, deck and practices of the material folder itself, and uses them to check that each question names slides that were shown in class (`diapositivas`; `temas` without a deck), each correspondence's topic, and to take each identification picture or figure from the deck or a practice as it is there (`fuente`). A spec names each file by its file name only (`"archivo": "Unidad de prueba.pptx"`, `"archivo": "Práctica 1 RA2 - La barbería.docx"`), because the spec travels to other computers inside Nakama.txt and never holds a folder of this computer. If the material folder has several presentations and the plugin's stamp cannot tell which one the class used, the build refuses naming them: ask the teacher which one to keep in `presentaciones/`.
3. Build with `scripts/exam_docx.py <spec.json> "<hidden>/drafts/Examen <Unit title>.docx"`.
4. Deliver it through the [delivery gate](../luffy/references/workflow.md): `scripts/deliver.py <draft> "<material folder>/examen/Examen <Unit title>.docx" --kind examen`; on «NO APROBADO» (three attempts at most, the third with `--last-attempt`: [delivery gate](../luffy/references/workflow.md)) fix and build again. Set the spec's `paginas` to the real exam page count.
5. Return it for approval and stop: luffy asks with its approval text alone, «Examen está listo: <nombre del archivo>, en la carpeta «<carpeta>». ¿Lo aprueba?» — «Aprobar» / «Pedir cambios» (exam rules «Delivery»); no extra text. On approval, hand back to luffy.

### Performance exam

Follow the «Written or performance exam» block of [exam](references/exam.md):

1. Ask «¿Ya sabe qué programas usar?» and, after «No», propose free programs, saying what each needs (installation, account, files to hand out), with the fixed texts of the exam rules «Written or performance exam».
2. Then the questions of «Before building»: coverage (only the learning outcomes that are clear performance candidates may be in the exam; the others may be covered by the project, practices or class work) and percentage.
3. Write the spec with `"modalidad": "ejecucion"`; the full exam header, opening texts and parts stay. The general instructions switch to a performance list, which is provisional until the creator's real examples arrive. The general instructions are always the program's: the AI never writes them (creator, 2026-12-01).
4. Each performance part has `"tipo": "ejecucion"` with:
   - `instrumento` (e.g. «Ejecución en Cisco Packet Tracer»), `ra` and `instruccion`;
   - optional `contexto` and `archivos` (what the student receives);
   - `tareas` (numbered tasks), `entrega` (what is delivered, how it is named and where);
   - `rubrica` ([{aspecto, rubrica: [logrado, en proceso, no logrado]}]), worth 3 points per row, built with the shared one-page rubric under the same rules as every rubric;
   - `respuesta`, the teacher's answer key.
   Written parts may be mixed in when the teacher wants them.
5. Prepare what the student receives (starting file, database, problem statement) and the expected result or file for the teacher.
6. Build, check and show it exactly as in the written exam (steps 3 to 5).

## Checklist before returning (creator, 2026-11-02)

The checks in code cover what can be measured. Before returning «## Resultado» or a draft to show, go through these judgement rules one by one and write in your report «sí» or what you fixed for each:
1. Every item has one valid answer: no ambiguity in selection or matching.
2. Coverage matches the teacher's answer; the total points follow the percentage (at least the percentage, at most 35 unless the percentage is above 35) and are spread as evenly as possible among the learning outcomes.
3. Cases and exercises are whole and solvable with what the unit taught.

## Output

- `examen/Examen <Unit title>.docx`; a shorter unit title is fine when the teacher prefers it.
- For a performance exam, also the starting files for the student and the teacher's answer key, in the same folder.
