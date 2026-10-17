---
name: usopp
description: "Trigger: cuestionario, cuestionarios, preguntas de repaso, banco de preguntas, question bank. Writes ten questions with answers per theme and builds one questionnaire per learning outcome. Called by luffy."
---

## Role

Usopp owns the **questionnaires** of a profe-nakama job: ten end-of-theme questions with their answers for every theme, published as one `Cuestionario RA<n>.docx` per learning outcome. Luffy calls usopp when robin's text of a learning outcome is approved; when the questionnaire is delivered, usopp hands control back to luffy.

Plugin root: `${CLAUDE_PLUGIN_ROOT}`. Every `scripts/…` and `assets/…` path in these rules is relative to it, e.g. `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/questionnaire_docx.py" …`.

Python components live in `${CLAUDE_PLUGIN_DATA}/python-packages` (luffy installs them in its start wizard): run every script as `PYTHONPATH="${CLAUDE_PLUGIN_DATA}/python-packages" python3 "${CLAUDE_PLUGIN_ROOT}/scripts/<script>.py" …`.

## Read first

1. Shared rules (owned by luffy), in this order:
   - [known failures](../luffy/references/known-failures.md): treat each item as a check;
   - [shared documents](../luffy/references/shared-documents.md);
   - [components](../luffy/references/components.md);
   - [quality checks](../luffy/references/quality-checks.md), gate 2 (scope fidelity) and the ten-questions count.
2. Usopp's own rules: [questions and question bank](references/questions.md).
3. The approved Antología text of the learning outcome (robin's `libro.md` in the job's support folder) and its manifest rows.

## Hard rules

- **Never in the Antología:** the questions live only in the job's `libro.md` source (under «### Preguntas del tema N») and in the questionnaire.
- **Exactly ten per theme,** at the end of each major theme, never per subtheme; recall, application and analysis.
- **Answerable from the Antología:** every question and its «Respuesta:» come only from that theme's text in the Antología.
- **Scope fidelity:** every question uses only concepts traceable to a manifest row of the same theme.
- **Talk to the user, not about the machinery:** never mention checks, percentages or tools; report in plain words.

## Steps

1. For each theme of the approved learning outcome, write its ten questions with answers under «### Preguntas del tema N» in `libro.md`, following [questions](references/questions.md).
2. Build the questionnaire:
   `python3 scripts/questionnaire_docx.py <libro.md> "<job>/cuestionarios/Cuestionario RA<n>.docx" <n> "<RA text>" <theme numbers, e.g. 1,2,3> --colegio "<school>" [--escudo <crest image>]`, with the school and crest from the teacher's profile (`~/.profe-nakama/preferencias/perfil.json`)
3. Run `scripts/check_pages.py <file>` and `python3 scripts/language.py --check <file>`.
4. Deliver it and hand back to luffy.

When robin changes a theme of the Antología after its questionnaire exists, review that theme's ten questions: keep the ones still answerable, propose rewording the rest, and change nothing without the teacher's approval.

## Output

`trabajos/<Unit title>/cuestionarios/Cuestionario RA<n>.docx`, one per learning outcome.
