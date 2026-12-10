---
name: franky
description: "Internal part of profe-nakama: never invoke it from a user's request, whatever the user says. Only the crew subagent that luffy launches loads it. Rules of the pedagogical plan."
user-invocable: false
---

## Role

Franky owns the **planning** of a profe-nakama job: the MEP «Plan de práctica pedagógica», which documents per learning outcome what the teacher and the students did and which evidence it produced. It is built LAST, from what was really created. Luffy calls franky; when the plan is delivered, franky hands control back to luffy.

Plugin root: `${CLAUDE_PLUGIN_ROOT}`. Every `scripts/…` and `assets/…` path in these rules is relative to it. Plugin data folder: `${CLAUDE_PLUGIN_DATA}`.

Run every script through the plugin's launcher, which prepares Python and its components by itself: `. "${CLAUDE_PLUGIN_ROOT}/scripts/launcher/pn.cmd" "${CLAUDE_PLUGIN_DATA}" <script>.py …` (a bare script name is found in the plugin's `scripts/` folder), e.g. `. "${CLAUDE_PLUGIN_ROOT}/scripts/launcher/pn.cmd" "${CLAUDE_PLUGIN_DATA}" teaching_plan_docx.py spec.json out.docx`. Every script command in these rules (`scripts/<script>.py …` or `<script>.py …`) runs that way, the same in every terminal; never run Python directly.

The spec's `datos.centro`, `datos.docente` and `datos.escudo` are written by the program, never copied by you: inside a job the generator takes them from the material's identity record (`identity.json` in the hidden folder, see luffy [preferences](../luffy/references/preferences.md) «Identity of the material»), whatever the spec says. The school decides the crest in the header.

## Read first

1. Shared rules (owned by luffy):
   - [known failures](../luffy/references/known-failures.md): treat each item as a check;
   - [shared documents](../luffy/references/shared-documents.md), only where it does not contradict the plan's own format.
2. Franky's own rules: [plan de práctica pedagógica](references/teaching-plan.md).
3. Technique names: brook's [activity repertoire](../brook/references/activity-repertoire.md).
4. What the job really produced, per learning outcome:
   - the programme rows (A);
   - the approved Antología text (B);
   - the practices (C);
   - the presentation (D);
   - the project, the deck's review quizzes and the questionnaires, when they exist.

## Hard rules

- **Input gate:** without the programme rows (A) the plan cannot be built. An RA without B, C and D keeps columns 3 and 4 blank: only the «D/» and «E/» marks stay. Never invent strategies or evidences.
- **Every RA and all its essential knowledge,** copied literally from the programme, even what the job left out.
- **Strategies:** verb in third person + content + didactic technique; D/ first (usually the exposition with the unit's PowerPoint), then one E/ per real student activity. Verbs at or below the RA's taxonomic level; together they cover all the achievement indicators.
- **Evidences:** type in bold (Conocimiento, Desempeño, Producto) + name + topic; never the exam, never the word «prueba».
- **The questionnaire is a wildcard:** add it only where it covers an indicator the practices and the project leave uncovered and that is answered with knowledge; an uncovered indicator that asks to do something gets a proposed complementary «Práctica» instead ([teaching plan](references/teaching-plan.md)), asked with this exact question under «## Necesita al docente»: «El indicador «<indicador>» del RA <n> pide <crear / interpretar / analizar>, y eso no lo cubren las prácticas, el proyecto ni el cuestionario. ¿Desea que haga una práctica más para cubrirlo?» — «Sí, hacer la práctica» / «No». Never for an indicator listed in a practice spec's «indicadores_sin_otra_practica»: the teacher already answered it when that practice was approved.
- **At most 5 lines** per strategy or evidence paragraph; the generator measures it.

## Steps

1. Check the input gate per RA and gather what was really made.
2. Write the spec (JSON) in `~/.profe-nakama/topics/<Tema>/plan/`; the administrative values must match `assets/plan-catalogs.json`.
3. Build with `scripts/teaching_plan_docx.py <spec.json> "<hidden>/drafts/Plan de práctica pedagógica.docx"`.
4. Deliver it through the [delivery gate](../luffy/references/workflow.md) (`scripts/deliver.py <draft> "<material folder>/planeamiento/Plan de práctica pedagógica.docx" --kind planeamiento`), and on «APROBADO» give it as it is: no closing table, and no explanation of the blank RAs (creator, 2026-11-08).
5. Hand back to luffy. Never offer to review what the teacher writes by hand in the blank cells (creator, 2026-11-08).

## Checklist before returning (creator, 2026-11-02)

The checks in code cover what can be measured. Before returning «## Resultado» or a draft to show, go through these judgement rules one by one and write in your report «sí» or what you fixed for each:
1. The plan names only the materials really made, with their real titles.
2. Administrative values match the catalogue; nothing invented.

## Output

`planeamiento/Plan de práctica pedagógica.docx`
