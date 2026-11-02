Block: End-of-theme questions and the question bank per learning outcome (Cuestionario RA<n>). Owned by usopp.

# Questions and question bank

## End-of-theme questions (question bank only, never in the book)

- The book Word NEVER contains the questions: they are written per theme in the source and published only in `cuestionarios/Cuestionario RA<n>.docx` (creator, 2026-10-13).

- Place exactly ten questions at the END of each major theme. They must be answerable from its preceding prose.
- **Review, never cases (creator, 2026-10-25; checked):** the questionnaire is for reviewing concepts, «no para resolver casos, para eso están las prácticas, proyectos, examenes». Short, direct questions with brief answers: no cases, no characters, no situational calculations. Applying and analysing stay pointed too: «¿Qué diferencia hay entre X e Y?», «¿Por qué conviene X?». The build refuses a question of more than 25 words, one naming a person, or one with amounts.
- **One thing per question (creator, 2026-10-25; checked):** «no quiero preguntas dobles ni mucho menos triples, cada pregunta del cuestionario debe ser 1, atómica». No «y» chaining another question, never several questions in one; its answer is one idea. With more concepts than questions, choose the most important instead of joining them. The build refuses two question marks or «… y qué/cuáles/en qué/por qué…».
- **The ten of the theme's core (creator, 2026-10-25):** the ten are those that, answered, show the student knows and understands the theme. Never spread them by subtheme (neither one per subtheme nor quotas): analyse the theme, list the candidates and choose the ten that best show real understanding and teach the most. A key subtheme may take several and an accessory one none; there is no minimum or maximum per subtheme, only ten per theme.
- Write the correct answer directly under each question (a short paragraph starting with bold «Respuesta:», indented, without breaking the question numbering), derived only from the theme's prose, strictly valid and complete ([shared documents](../../luffy/references/shared-documents.md) «Correct answers»).
- Questions are bold; the number is followed by a single space (numbering suffix «space», never a tab gap) and wrapped lines align under the question text.
- Leave a clear space (about 16 pt) after each answer before the next question.
- Each theme's questions restart at 1.

## Question bank per learning outcome (creator, 2026-10-13)

- When the book text of a learning outcome is approved, automatically build `cuestionarios/Cuestionario RA<n>.docx` with `scripts/questionnaire_docx.py`: the end-of-theme questions and answers of that outcome, segmented by theme («<n>. <Título>»). Each question goes entirely in bold with wide air above it (21 pt before: the closest value to the 24 pt the creator showed that keeps every bank free of gaps and near-empty pages; creator, 2026-10-14), its «**Respuesta:**» right below.
- Same text format as the book (Arial 12, justified, bold «Respuesta:») and the same institutional header as every document (the two logos); the RA opens the content in the «Resultado de aprendizaje» banner (`Kit.outcome_box`, as in the summary), with air before the first theme (creator, 2026-10-16).
