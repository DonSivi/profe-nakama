Block: Exam — rules and parameters for the written exam («Examen», Word DOCX). Owned by zoro.

# Exam («Examen»)

- The exam is a Word document type; its rules are below.
- It uses the practice's page setup but a clean header (see «Format» below).
- Every rule in [shared-documents](../../luffy/references/shared-documents.md) applies.
- Do not invent any other exam rule: decide only with the rules below and the fixed questions of «Before building».

## Rules (user, 2026-10-11)

- By default the exam covers ALL the learning outcomes and themes of the unit; the user may exclude an outcome they could not teach (ask, see «Before building»).
- **Total points (creator, note 87), decided without asking** from the percentage the teacher gives («Before building»): at least as many points as the percentage and at most 35 (e.g. 30% → 30 to 35 points; 20% → 20 to 35), as the content warrants; when the percentage is above 35, at least the percentage (e.g. 40% → at least 40 points).
- Points are distributed as evenly as possible among the learning outcomes («resultados de aprendizaje»). When the total does not divide evenly, the leftover points go to the outcome(s) whose content or importance most deserves them (e.g. 3 outcomes, 25 points → 8, 8 and 9), with no explanation to the teacher (creator, nota 108).

## Written or performance exam («examen escrito» o «examen de ejecución») (creator, 2026-10-16)

- **The written exam is the default** and the most common: everything in this block applies to it.
- A **performance exam** («examen de ejecución») keeps the full exam header, opening texts and general instructions, and may have parts; but in each part the student DOES something with a specific tool, and the solution is not written on the exam: it is delivered as a file, an export, code or a reached score in the tool. Examples: solve a given problem in Cisco Packet Tracer and reach a completion percentage; receive an SQL file with a database and run queries, modify columns or create tables in SQLite Studio; build a document, spreadsheet or presentation in an office suite; write and run a program. It always has a rubric built with the same rules as every rubric (3/2/0 analysis, never ambiguous criteria, one page) plus what must be delivered and how it is named.
- **When to raise it:** only when it is extremely clear that the content is mastered by doing it in specific software: programming, databases, networks (Cisco, Packet Tracer), office tools (Word, PowerPoint, Excel) and similar, where theory matters but a clear tool exists for the task. Then, before building, tell the teacher which RAs would be better assessed by performance and why, with this fixed text (creator, note 86): «Ahora es turno del examen. Por el contenido, estos RA se evaluarían mejor haciendo algo en un programa: <RA → programa>, porque <razón>. ¿Qué tipo de examen prefiere?» — «Escrito» / «De ejecución». Never propose it for content that is mainly conceptual. Otherwise, build the written exam without asking this.
- **Programs (creator, note 86):** after «De ejecución», or when the teacher asks for a performance exam without a proposal (then straight to this question), ask «¿Ya sabe qué programas usar?» — «Sí» / «No». After «Sí», ask «¿Cuáles?» as plain text. After «No», guide them: «Le propongo estos programas gratuitos: <programa → qué necesita>. ¿Los usamos?» — «Sí» / «Prefiero otros». Propose suitable tools, **always prioritising free tools** (e.g. Packet Tracer through Cisco Networking Academy, SQLite Studio, DB Browser for SQLite, LibreOffice, Visual Studio Code, online simulators), with what each needs (installation, account, files to hand out).
- **Coverage may differ from the written default:** a unit with 8 RAs may have only 3 clear performance candidates, and the teacher may choose a performance exam on those 3 and cover the others through the project, practices or class activities. Respect that choice; do not force every RA into the exam.
- Prepare whatever the student receives (starting file, database, statement of the problem) and an answer key for the teacher (expected result or file), with the delivery instructions in plain words.
- **Pending (creator, 2026-10-16):** the creator will share a couple of real performance exams they made, as the reference for format and wording. Until then, follow the rules above; when they arrive, study them and adjust this block.

## Before building: ask, one question at a time (creator, 2026-10-12; texts, notes 86–87)

Each question goes back in «## Necesita al docente» with its fixed text and options, in usted. When the type question of «Written or performance exam» was not asked, the first question opens with «Ahora es turno del examen.».

1. Coverage: «¿El examen incluye todos los RA?» — «Sí, todos» / «No, quitar algunos». After «No, quitar algunos», ask «¿Qué RA quedan fuera?» as plain text (outcomes that could not be taught in the school year). Within the outcomes kept, only what the presentation covers, when the job has one ([quality checks](../../luffy/references/quality-checks.md) gate 2).
2. Difficulty: «¿Qué dificultad prefiere?» — «Media (recomendada)» / «Fácil» / «Difícil». One difficulty for the whole exam, never one per learning outcome.
3. Percentage: «¿Qué porcentaje de la nota vale el examen?» — «30%» / «25%» / «20%» / «Indicar otro» (after «Indicar otro», the teacher writes the number). It goes in the spec as `porcentaje` (a number) and in «Valor porcentual».

Total points, their distribution and the instruments per block are never asked: zoro decides them by the rules above and below.

## Structure: two blocks of instruments (creator, 2026-10-12)

The exam has two blocks. Each block uses at least one of its instruments, two, or all of them, as the content warrants. Instruments are chosen by analysis of the content of each learning outcome, never at random or by taste. One instrument per block is enough. Add another only when analysis shows it measures that content better. Choose each instrument by the content and by the best way to ask and get an answer from the student, NOT by the outcome's verb (the verb is met in the teaching, the deck and the practices, not only in the exam). E.g. in databases, SELECT queries may go as multiple choice to train reading and recognizing correct syntax, a class diagram as identification of PK, FK and index; another time, drawn tables with handwritten queries as exercises (creator, 2026-10-13). Never use an instrument just to fill it: if no suitable figure exists for identification, identification is not used and its points go to a better-fitting instrument (creator, 2026-10-13).

### Block 1 — quick to grade (holds most of the points)

Every answer is worth 1 point. To cover N points of an outcome with one instrument, it takes N items (e.g. two outcomes of 5 points with multiple choice only = 10 questions).

1. **Selección de respuesta** (multiple choice): a direct question, or one based on a statement or definition; exactly 3 options; the student marks an X inside the parentheses of the correct option.
2. **Correspondencia** (matching, MEP 11.2): column A and column B, both identified. New format (creator, 2026-10-25): «solo el concepto debe tener el número al lado, pero las descripciones no requieren de una letra». Column A holds the concepts, each with a symbol (% $ @ * #, in a random order on every exam: «* - Confidencialidad»); column B the descriptions, without letters, each with its parenthesis on its left, right-aligned next to column B, where the student writes the symbol. The spec gives only the correct pairs (`filas`: [[concept, description]…]); `exam_docx.py` draws the symbols, shuffles the descriptions and writes the answer sheet (the symbols in description order); it refuses more than 5 concepts. One answer per statement; one learning per item; gender/number agreement; the whole item on one page; instructions say what each column holds, how to relate them and whether each answer is used once, several times or never. At most 5 points per item: more points means another item.
3. **Identificación** (MEP 11.3): a text, drawing, photo, diagram, chart or scheme with numbered parts; the statement says what the figure shows and how to identify. The figure must be similar to one used in class (the deck or the book), drawn clearly so it has one interpretation; numbers never repeat. At most 5 parts per item. A list of names to choose from is given ONLY when the exam is set to easy difficulty; at medium or hard the student writes the names without a list (creator, 2026-10-12).

### Block 2 — needs reading and analysis (must exist, but carries fewer points)

Items here may be worth 1 point but usually more. What matters is covering each outcome's points without overloading the exam: e.g. 10 short-answer questions is too many; 5 questions of 2 points is better. If that makes an outcome's points uneven (e.g. 4 and 6 instead of 5 and 5), it is valid, with no explanation to the teacher.

1. **Respuesta corta** (short answer, MEP 11.4): brief, DEFINED answers (facts, data, recall and comprehension). The statement says how many answers are expected; 1–5 points by the number of answers requested. A question, or an incomplete sentence with the blank at the end; the statement never ends in an article, «ser»/«estar» or an ambiguous preposition; state the unit when the answer needs one. Only direct questions: never a case, a rubric or anything else of another section (creator, 2026-11-19). Spec: `"tipo": "respuesta_corta"`, `instrumento`, `ra`, `instruccion` and `items` [{`pregunta`, `respuesta` (one entry per expected answer; an entry [answer, alternative…] keeps its other valid wordings), optional `ra`, `lineas`, `"completar": true` for an incomplete sentence}]; `exam_docx.py` gives 1 point per answer, sizes the answer lines or the final blank to the expected answer, and refuses a case or rubric, more than 5 answers, a statement that does not say how many answers it expects, or a completion that ends in an article, «ser»/«estar» or a preposition.
2. **Respuesta restringida** (restricted answer, MEP 11.5): higher-order answers with the exact number of expected answers stated, using verbs such as «explique», «justifique», «argumente», «compare», «contraste». Never combined with short-answer verbs («cite y explique»). Never «¿qué piensa usted…?» or «según su opinión». Points by the number of answers requested, and it requires a rubric or performance scale (creator adopted the MEP definitions, 2026-10-12). Never a case, and nothing printed with the question but its lines: its grading criteria go on the answer sheet (creator, 2026-11-19). Spec: `"tipo": "respuesta_restringida"`, `instrumento`, `ra`, `instruccion` and `items` [{`pregunta`, `puntos` (at least 1 per expected answer), `respuesta` (one entry per expected answer), `criterios` [[criterio, puntos]…] adding up to `puntos`, optional `ra`, `lineas`}]; `exam_docx.py` refuses a case or rubric with it, short-answer verbs joined to these, an opinion question, missing criteria or a statement that does not say how many answers it expects.
3. **Resolución de ejercicios** (exercises): something solved with a procedure (e.g. a binary addition, an SQL query, a cipher), not a definition. Never 1 point: at least 2 (procedure and correct result), more when more things are graded. Preferably at most 3 exercises (never more than 5). Each exercise is followed by its grading rubric (same 3/2/0-style analysis as the practices): the right answer without the procedure does not earn all the points, and a correct procedure with a wrong final answer loses part of them.
4. **Resolución de casos** (cases, «desarrollo», MEP 11.8): a case is titled plainly by the place, as a person would write it: «La Agencia de Viajes», never «La computadora de la agencia de viajes» and never a city («de Alajuela») (creator, 2026-10-20; [shared documents](../../luffy/references/shared-documents.md) «Names, places and numbers»). A problem situation whose solution is not obvious; the student analyses data, relates, plans and decides (no recall-only or automatic answers). It includes all the data needed, and a rubric or performance scale printed with the item so the student knows what is graded, valuing both procedure and final product and considering «arrastre del error». Several strategies may be valid, but the expected conclusion is unique and the rubric states what is accepted. One or two cases at most, each worth 2–5 points; a single very complex case may be worth up to 10, but two cases of 5, or one case of 5 plus another instrument, is preferred.

### Grading instruments (creator, 2026-10-13)

- **Rubric levels and criteria:** [quality checks](../../luffy/references/quality-checks.md) gate 3 (only 3/2/0, its wording, never ambiguous). Agreement: «3 correctas» for «medidas».
- Each item gets the grading instrument that makes most sense for it: a leveled rubric (Logrado / En proceso / No logrado) when partial progress matters, or a checklist of criteria with fixed points when each criterion is simply met or not. Different instruments in the same exam are fine; never unify them just for uniformity.
- The checklist format (criteria + points) used for the IdT case is provisionally valid while the creator confirms its MEP structure.

### Balance

Most of the points go to block 1 (fast to grade); block 2 always exists but stays smaller, because it takes reading and analysis to grade.
- Selección de respuesta always carries between 10 and 15 points, because it is the fastest to grade. Any value in the range is valid (11, 12, 13…); aim for the highest that makes sense, but never force it or sacrifice an instrument that measures some content better (creator, 2026-10-13).

### Not used

- Producción escrita (essay, text interpretation, letter) is not used (creator, 2026-10-12).

### Format

- Value: the percentage the teacher gave («Before building» question 3; creator, note 87), written «Valor porcentual: 30%» (no space before «%», creator, 2026-10-20). `exam_docx.py` prints the spec's `porcentaje`; a spec made before this question existed has none and keeps its 25%.
- Generous spacing between lines and items (MEP recommendation); body font stays Arial 12 (the MEP's 14 pt is not adopted).
- Selección de respuesta: simple (a question, statement or incomplete sentence) or context (a text, figure or scheme preceded by an introductory sentence); options always vertical.
- Block 1 instructions always say «Cada respuesta correcta vale 1 punto.»
- Multiple-choice options fit on ONE line each; shorten them when they do not (the generator refuses longer ones).
- Part headings: «I Parte. Selección de respuesta (10pts)» (points and «pts» together, no space) — part number in Roman numerals, the instrument's name, and its points in parentheses.
- Administrative part (creator, 2026-10-13; MEP 10.1):
  - Word header: the same as the practices (brook [practice](../../brook/references/practice.md)): the MEP image and the school crest, with no text box (creator, 2026-10-16); the crest of CTP de Pavas, or for any other school the one in the teacher's profile, and without one the space stays empty (creator, nota 127).
  - Body: the school name centered in bold, then two columns. Left: «Especialidad», «Subárea» (both read from the curriculum PDF), «Docente» (the user's data), «Estudiante», «Sección», «Nombre y firma encargado legal» with two lines. Right: «____ Semestre-____ Prueba Parcial <current year>», «Nivel» (from the PDF), «Duración de la prueba: 80 minutos» (always), «Puntuación: N puntos», «Valor porcentual: <porcentaje>%» (the teacher's answer), «Puntos obtenidos», «Porcentaje obtenido», «Calificación obtenida».
  - «Instrucciones generales:» numbered «1-» … «8-»: read carefully; no personal electronic devices; black or blue ink pen; on a mistake put the answer in parentheses and write «NO»; corrector, crossings-out or pencil lose the right to claim; answer according to class material and OneDrive tasks; «El examen consta de <N> partes: <part names>.»; «El examen consta de <P> páginas.» where P counts only the exam pages.
  - Footer «Página X | Y», right-aligned, light grey, letter-spaced; Y counts only the exam pages: the distribution page and the answer sheet go in a separate section with no page bar.
- **Tables (creator, 2026-10-20):** any column holding a number, a short word («Sí», «No») or a single letter is centred; every scoring table (checklist of criteria and points, distribution of points) ends with a «Total» row with the sum.
- Before the answer sheet, on its own page, the distribution: which instrument (part) covers which learning outcomes and with how many points, and the points per learning outcome.
- At the end, on a separate page, the answer sheet with the exam solved: every answer strictly valid and complete, on the pages it needs, never shortened ([shared documents](../../luffy/references/shared-documents.md) «Correct answers»).
- Answers must be unambiguous: a short or case answer may be worded differently by different students, but a question must never admit two different correct answers (that would be appealable). The list of valid answers of other documents never applies to the exam (creator, 2026-11-01).

### Delivery (creator, note 87)

The exam is delivered with luffy's approval text alone (luffy [workflow](../../luffy/references/workflow.md)): «Examen está listo: <nombre del archivo>, en la carpeta «<carpeta>». ¿Lo aprueba?» — «Aprobar» / «Pedir cambios». No extra text: which learning outcomes each instrument covers and the points per learning outcome are already on the exam's distribution page.

