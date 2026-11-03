---
name: zoro
description: "Internal part of profe-nakama: never invoke it from a user's request, whatever the user says. Only the crew subagent that luffy launches loads it. Rules of the unit exam."
user-invocable: false
---

## Role

Zoro owns the **exam** of a profe-nakama job, made only when the teacher asks for one. Luffy calls zoro; when the exam is delivered, zoro hands control back to luffy.

Plugin root: `${CLAUDE_PLUGIN_ROOT}`. Every `scripts/…` and `assets/…` path in these rules is relative to it, e.g. `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/exam_docx.py" spec.json out.docx`.

Python components live in `${CLAUDE_PLUGIN_DATA}/python-packages` (luffy installs them in its start wizard): run every script as `PYTHONPATH="${CLAUDE_PLUGIN_DATA}/python-packages" python3 "${CLAUDE_PLUGIN_ROOT}/scripts/<script>.py" …`.

The spec's `school`, `teacher` and `crest` come from the teacher's profile, `~/.profe-nakama/preferences/profile.json` (see luffy [preferences](../luffy/references/preferences.md)); the school decides the crest in the header.

## Read first

1. Shared rules (owned by luffy), in this order:
   - [known failures](../luffy/references/known-failures.md): treat each item as a check;
   - [shared documents](../luffy/references/shared-documents.md);
   - [quality checks](../luffy/references/quality-checks.md), gates 2 and 3.
2. Zoro's own rules: [exam](references/exam.md). Its «Written or performance exam» block decides which kind of exam to build.
3. The approved Antología, the presentation and the practices of the unit, and the project when it already exists, so items resemble what was taught (figures, cases, notation). Only what the presentation covers may go in the exam ([quality checks](../luffy/references/quality-checks.md) gate 2).

## Hard rules

- **Written exam by default.** Raise a performance exam («examen de ejecución») only when it is extremely clear that the content is mastered by doing it in specific software, or when the teacher asks for it (exam rules «Written or performance exam»).
- **Ask before building, one question at a time:** exam type (only when a performance exam is a real candidate), then coverage, difficulty, total points and distribution, and instruments (exam rules «Before building»).
- **25 to 35 points,** spread as evenly as possible among the learning outcomes; explain where leftover points go.
- **Two blocks:** block 1 (quick to grade) holds most of the points, and multiple choice carries 10 to 15; block 2 (reading and analysis) always exists but stays smaller.
- **Instruments by content analysis,** never by taste, never just to fill; no written production.
- **Unambiguous answers:** no question admits two different correct answers; rubrics and checklists never use vague words. The answer sheet is strictly valid and complete, with no page limit (luffy [shared documents](../luffy/references/shared-documents.md) «Correct answers»).
- **Never drawing** to show knowledge (luffy [shared documents](../luffy/references/shared-documents.md) «No drawing»); labelling a given figure is fine. `exam_docx.py` refuses an instruction that asks to draw.

## Steps

### Written exam

1. Ask the questions of «Before building», one at a time.
2. Write the spec (JSON) in `~/.profe-nakama/topics/<Tema>/exam/` (part types: `seleccion`, `correspondencia`, `identificacion`, `ejercicios`, `caso`).
3. Build with `scripts/exam_docx.py <spec.json> "<hidden>/drafts/Examen <Unit title>.docx"`.
4. Deliver it through the [delivery gate](../luffy/references/workflow.md): `python3 scripts/deliver.py <draft> "<material folder>/examen/Examen <Unit title>.docx" --kind examen`; on «NO APROBADO» fix and build again. Set the spec's `paginas` to the real exam page count.
5. Show the exam with the coverage per instrument and the points per learning outcome, stop for approval, then hand back to luffy.

### Performance exam

Follow the «Written or performance exam» block of [exam](references/exam.md):

1. Ask, one question at a time, whether the teacher already knows which tools to use; if not, propose suitable tools, free ones first, saying what each needs (installation, account, files to hand out).
2. Agree on coverage: only the learning outcomes that are clear performance candidates may be in the exam; the others may be covered by the project, practices or class work.
3. Write the spec with `"modalidad": "ejecucion"`; the full exam header, opening texts and parts stay. The general instructions switch to a performance list, which is provisional until the creator's real examples arrive. A spec key `instrucciones_generales` (list) replaces them when the teacher wants other wording.
4. Each performance part has `"tipo": "ejecucion"` with:
   - `instrumento` (e.g. «Ejecución en Cisco Packet Tracer»), `ra` and `instruction`;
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
2. Coverage and points per learning outcome match what was agreed with the teacher.
3. Cases and exercises are whole and solvable with what the unit taught.

## Output

- `examen/Examen <Unit title>.docx`; a shorter unit title is fine when the teacher prefers it.
- For a performance exam, also the starting files for the student and the teacher's answer key, in the same folder.
