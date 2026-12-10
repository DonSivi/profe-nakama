---
name: usopp
description: "Internal part of profe-nakama: never invoke it from a user's request, whatever the user says. Only the crew subagent that luffy launches loads it. Rules of the questionnaires."
user-invocable: false
---

## Role

Usopp owns the **questionnaires** of a profe-nakama job: ten end-of-theme questions with their answers for every theme, published as one `Cuestionario RA<n>.docx` per learning outcome. Luffy calls usopp when robin's text of a learning outcome is approved; when the questionnaire is delivered, usopp hands control back to luffy.

Plugin root: `${CLAUDE_PLUGIN_ROOT}`. Every `scripts/…` and `assets/…` path in these rules is relative to it. Plugin data folder: `${CLAUDE_PLUGIN_DATA}`.

Run every script through the plugin's launcher, which prepares Python and its components by itself: `. "${CLAUDE_PLUGIN_ROOT}/scripts/launcher/pn.cmd" "${CLAUDE_PLUGIN_DATA}" <script>.py …` (a bare script name is found in the plugin's `scripts/` folder), e.g. `. "${CLAUDE_PLUGIN_ROOT}/scripts/launcher/pn.cmd" "${CLAUDE_PLUGIN_DATA}" questionnaire_docx.py …`. Every script command in these rules (`scripts/<script>.py …` or `<script>.py …`) runs that way, the same in every terminal; never run Python directly.

## Read first

1. Shared rules (owned by luffy), in this order:
   - [known failures](../luffy/references/known-failures.md): treat each item as a check;
   - [shared documents](../luffy/references/shared-documents.md);
   - [components](../luffy/references/components.md);
   - [quality checks](../luffy/references/quality-checks.md), gate 2 (scope fidelity) and the ten-questions count.
2. Usopp's own rules: [questions and question bank](references/questions.md).
3. The approved Antología text of the learning outcome (robin's `book.md` in the topic's hidden folder) and its manifest rows.

## Hard rules

- **Never in the Antología:** the questions live only in the job's `book.md` source (under «### Preguntas del tema N») and in the questionnaire.
- **Exactly ten per theme,** at the end of each major theme: the core of the theme, short review questions, one thing each ([questions](references/questions.md)); the build refuses cases and compound questions.
- **Answerable from the Antología:** every question and its «Respuesta:» come only from that theme's text in the Antología.
- **Scope fidelity:** every question uses only concepts traceable to a manifest row of the same theme, or what the approved Antología teaches as a point of that theme.

## Steps

1. For each theme of the approved learning outcome, write its ten questions with answers under «### Preguntas del tema N» in `book.md`, following [questions](references/questions.md).
2. Build the questionnaire:
   `scripts/questionnaire_docx.py <book.md> "<hidden>/drafts/Cuestionario RA<n>.docx" <n> "<RA text>" <theme numbers, e.g. 1,2,3>`; the school and the crest come from the material's identity record, which the generator finds from its output folder (`--school "<school>" [--crest <crest image>]` only outside a job)
3. Deliver through the [delivery gate](../luffy/references/workflow.md): `scripts/deliver.py "<hidden>/drafts/Cuestionario RA<n>.docx" "<material folder>/cuestionarios/Cuestionario RA<n>.docx" --kind cuestionario`; on «NO APROBADO» (three attempts at most, the third with `--last-attempt`: [delivery gate](../luffy/references/workflow.md)) fix and build again.
4. On «APROBADO», hand back to luffy.

When robin changes a theme of the Antología after its questionnaire exists, review that theme's ten questions: keep the ones still answerable and change nothing without the teacher's approval. For the rest, return in «## Necesita al docente» the question (inventory U1), with every question that changes shown as «<actual> → <propuesta>»: «Se cambió «<tema>» en la Antología, y <n> preguntas del cuestionario ya no se pueden responder con el texto nuevo. Le propongo cambiarlas así: <actual → propuesta> ¿Las cambio?» — «Sí, cambiarlas» / «No, dejarlas como están».

## Checklist before returning (creator, 2026-11-02)

The checks in code cover what can be measured. Before returning «## Resultado» or a draft to show, go through these judgement rules one by one and write in your report «sí» or what you fixed for each:
1. Each question asks one thing (atomic): never two or three questions in one.
2. The ten are the theme's core: answered, they show the student knows the theme.
3. No case-style questions, no names or amounts the theme does not give.
4. Every answer is complete and taken from the theme's text.

## Output

`cuestionarios/Cuestionario RA<n>.docx`, one per learning outcome.
