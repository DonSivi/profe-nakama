Block: Practice — rules and parameters for the student practice («Práctica», Word DOCX, one per learning outcome). Owned by brook.

# Practice blueprint (one DOCX per learning outcome, chosen by the user)

Also apply every rule in [shared-documents](../../luffy/references/shared-documents.md). Practice checks: [quality checks](../../luffy/references/quality-checks.md) «Practice». Inspiration for formats: [activity repertoire](activity-repertoire.md).

## How practices are proposed and built

- **One practice per learning outcome.** Dynamics are never made (user, 2026-10-11). It reinforces the themes of that outcome (user, 2026-10-11; one per theme was too many). Being per outcome, it is clearly larger: usually two parts, up to three when the outcome needs it, each part working on the outcome's themes (user, 2026-10-11). Duration: about 30 minutes (double the former 15-minute per-theme limit; user, 2026-10-11). Practices are proposed, never generated in bulk.
- Prefer the user-approved patterns in [activity repertoire](activity-repertoire.md), such as a concept/terminology/association review. A new case parallel to an example the theme's slides used is one option among others, never the preferred one (creator, 2026-11-01).
- Student-facing wording in practices is formal usted (e.g. «Escriba», never «Escribí»).
- When luffy launches brook for a learning outcome (after the whole presentation is approved), present three alternatives in plain, non-technical Spanish, each with: what it is about, how students would do it, materials (none is best; otherwise minimal, cheap and common), whether it is individual or in groups, and the indicators it covers. Return them in «## Necesita al docente» with this fixed text (creator, note 85), in usted:
  - «Ahora es turno de las prácticas del RA <n>. Le propongo tres prácticas para el RA <n>:» + the three alternatives + «¿Cuál prefiere?»
  - Options, several may be chosen: «Práctica 1» / «Práctica 2» / «Práctica 3»; chosen alone: «Ninguna, quiero tres nuevas».
  - Wait for the choice. «Ninguna, quiero tres nuevas» brings three new alternatives with the same text.
- **Never ask the teacher where the practice happens or which format it uses** (creator, note 85): brook decides by the rules, a setting that every school has (case rules below) and the answer format that fits the content («Varying the answer format»).
- **In step with the outcome and its indicators (creator, 2026-11-01):** «desde la formulación de las prácticas deberíamos ir en sintonía con los RA y con los indicadores, intentando que el comodin de cuestionario sea el mínimo». Each proposal says which indicators of the outcome it covers; the three together leave no indicator that asks to do something (create, interpret, analyse a case) uncovered, so franky needs the questionnaire wildcard as little as possible.
- **A rejection reason is for that round only (creator, 2026-11-01):** «solamente fue un motivo de rechazo en esta ocasión». Use it to make the next three proposals, and never save it as a preference unless the teacher asks for it to apply always ([preferences](../../luffy/references/preferences.md)).
- **Groups (creator, 2026-11-01):** «Cuando una práctica o proyecto sea en GRUPOS debes preguntarle al docente de cuántos integrantes será cada grupo y CUÁNTOS grupos serán». Before building a practice in groups, ask the teacher both numbers, one question at a time, returning each in «## Necesita al docente» with these fixed texts: «¿Cuántos integrantes tendrá cada grupo?», then «¿Cuántos grupos habrá?»; never assume them. One case per group (as many cases as groups), and the answer sheet has one block per assigned case. **The distribution is asked for each practice or project in groups** («puede ser que una práctica sea de 8 grupos de 2 y en otra sea 4 grupos de 3 integrantes y uno de 4»): never reuse another component's distribution, and it may be unequal (4 groups of 3 and 1 of 4). The section size may be kept as a fact of the topic (in the job tracker) only to propose distributions that add up, never to skip the question. In the spec: «grupos»: {"integrantes": [3, 3, 3, 3, 4], "seccion": 16} and, in the part, «casos_grupo» with each group's case and its answers; the build refuses cases that do not match the groups, groups that do not add up to the section, a case without its answer block, or directions that state a number of groups or members (checked). The directions say only that the teacher gives the groups and their members («Trabajen en los grupos que indique la persona docente»), while the distribution asked still builds the cases and answers (creator, 2026-11-03): «Siempre es mejor que indiques que la docente es la que indica la cantidad por grupo … Lo que te dije es solo para lo que se escribe en las indicaciones del documento».
- Then build only that practice following this blueprint: a short header, clear instructions, the items to answer with space to answer, the 3/2/0 rubric on its own final page, and the correct answers on an extra page after the rubric.
- A practice is simple and directly reinforces what the slides and book taught: short clear instructions and what the student must answer. Keep it simple enough that a student who followed the slides understands it at first reading; if the teacher would not understand it immediately, it is wrong.
- Use concrete, everyday questions tied directly to what the theme taught; no abstract case files, invented technical forms or jargon.
- About 30 minutes (one practice per learning outcome).
- Use exactly the headings, order and layout written in this blueprint; never add sections or fields it does not list (materials, time distribution, evidence tables, «Nombre»/«Sección» lines). There is no sample file: every rule is written here and in `scripts/practice_docx.py` (creator, 2026-10-17).
- Build every practice with `scripts/practice_docx.py`, which starts from `base_document()` in `scripts/header.py`; the exact header layout (MEP logo on the left margin, crest on the right margin, no text box; margins) is fixed below. Never rebuild a header from scratch, drop its logos or let any header image cover or wash out body text: the logos are transparent (no white box, no full-page watermark) and the body starts below them.
- Answer lines need both bottom and «between» paragraph borders, or Word draws a single line.
- Before delivering, check the result against this blueprint element by element: header, images, field lines, headings, order.
- When the teacher shares a document of their own as a model, never store it: write each difference from this blueprint as a preference line ([preferences](../../luffy/references/preferences.md)) and build from the rules (creator, 2026-10-17).
- Zero materials by default (sheet, notebook, pencil, board): activities need only the printed activity sheet, notebook, pencil/pen and classroom board.
- **Scope fidelity:** every item uses only the theme's own essential points as taught in the book, and only what the presentation covers (see [quality checks](../../luffy/references/quality-checks.md) gate 2).
- Rubric rules and checks: see «Rúbricas» below and [quality checks](../../luffy/references/quality-checks.md) gate 3.
- Report checks honestly.

## Fixed choices (creator)

- write «Práctica», never «Proyecto»;
- no semester;
- reference the unit's learning outcome (resultado de aprendizaje) in its slot;
- add only the instructions that are truly needed;
- rubric levels are always «Logrado (3 pts)», «En proceso (2 pts)» and «No logrado (0 pts)»: never 1 point.

## Page header and page setup (fixed in `scripts/header.py`)

There is no Word template (creator, 2026-10-17): `scripts/header.py` writes the page, the document defaults and the header in code, with the two pictures in `assets/logos/`, exactly as the user arranged them in Word on 2026-10-10. Never redraw, move or resize the header by hand, and never add images or text to it. If the creator adjusts it again, change the measurements in `scripts/header.py` and here.

- **Document defaults:** body text Arial 12 (Normal), Spanish (Costa Rica, es-CR), Word 2013+ layout (compatibility mode 15); paragraphs inherit 1.08 line spacing and 8 pt after from the defaults, Normal sets 0 after; tables use «Table Grid» (single spacing, 0.5 pt borders).

- **Logos (left):** «Ministerio de Educación Pública | Gobierno de Costa Rica».
  - A transparent PNG with no white box and no full-page watermark, behind the text, with no wrapping.
  - Size 4.98 × 0.81 in, aligned to the LEFT MARGIN and 0.34 in from the page's top.
- **No text box (creator, 2026-10-16):** the header holds only the two images; the school/teacher text box was removed from every document. `scripts/header_logos.py` applies this to any template or finished document.
- **School crest (far right):** the crest of CTP de Pavas (Colegio Técnico Profesional de Pavas). 0.75 × 0.70 in, aligned to the RIGHT MARGIN and 0.12 in above the header paragraph. For any other school, the crest from the teacher's profile ([preferences](../../luffy/references/preferences.md)); without one, the space stays empty, and the agent never searches for a logo.
- **Page:** Letter size.
  - Margins: top 1.32 in, so the body starts below the logos; bottom 0.69 in; left and right 0.79 in.
  - Header distance 0.49 in.
- **Names:** `school` and `teacher` come from the teacher's profile and are never invented; both still appear in the documents that print them in their body (e.g. the exam header table, the plan).

The same header goes on the student book: `scripts/header.py` copies it from this template into any document, so the book and the practices never drift apart.

## Page 1 onward: the practice

1. «Práctica N – RA<n>», centered, 16 pt bold (creator, 2026-10-13). Then the student data block: bold labels, two aligned columns, long blanks drawn with underscore tab leaders so every blank has the same generous width:
   - «Unidad de estudio: <literal unit>»;
   - «Total de puntos: <3 × rubric rows> puntos» | «Puntos obtenidos: ________»;
   - «Porcentaje obtenido: ________» | «Nota obtenida: ________»;
   - «Fecha de entrega: ________».

   No «Valor» line, no «Nombre» or «Sección» line. The practice's short title goes centered, 14 pt bold, right above the case.
2. «Indicaciones generales» (plain text, not a heading in bold) with short bullets adapted to the practice: delivery date and late-delivery note, individual or group work, how and where to answer, read each part's indications, support material, and anything this practice needs (e.g. read the case before parts 2 and 3). The spec may give its own list under `directions`.
- **Page numbering (creator, 2026-10-13):** the same «Página X | Y» footer as the exams (right-aligned, light grey). It counts the practice pages and the rubric page; «Respuestas correctas» goes in its own section with an empty footer, because it is for the teacher.
3. No «Instrucciones» heading (each part already carries its own instructions: directions that apply to several items of a part go in the part's `"consigna"`, printed under its heading and case without a number, never inside one item; creator, 2026-11-02: «Si hay instrucciones generales, no deberían ir como parte de un ítem en particular … no es de recibo esa mezcla»), no «Resultado de aprendizaje» and no «Objetivo» (creator, 2026-10-13).
5. «Caso:» only if the practice needs one. The case (creator, 2026-11-01; only for practices: the project's cases are in [project](../../sanji/references/project.md)): «El caso puede venir de cualquier oficio, profesión o negocio, y conviene variarlos para que sean originales. Pero el caso trae todo lo necesario para responder: explica en palabras sencillas qué hace ese negocio y da los datos de la situación. La pregunta pide aplicar lo que enseñó el tema, nunca saber del oficio. La prueba: un estudiante que nunca vio ese oficio puede responder solo con el caso y la Antología. Al menos 4 líneas, en un recuadro.» `practice_docx.py` draws the box and refuses a case under 4 lines in the document (measured with the real Arial metrics).
   - Place the case right before the FIRST part that uses it (part-level `caso` in the spec), never at the top when some part does not use it (e.g. an Asocie of definitions); a top-level `caso` is only for practices where every part uses it (user, 2026-10-12).
   - The case is about «un colegio», «una escuela», «una familia»…, never «el colegio» / «del colegio»: wording must not imply it is the student's own school, which may not have that place or thing. Pick a setting that real schools have (e.g. «el comedor escolar de un colegio» instead of «la soda del colegio»); never ask about it (user, 2026-10-12; brook SKILL «Never ask where»).
   - When the case is part-level, the practice title IS the case's name: it goes centered right above the case, not after the learning outcome; the question that uses the case says so («Lea el caso y…») (user, 2026-10-12).
   - Titles of practices and cases sound human and plain, like a teacher would name them: «La soda», «El comedor escolar», «La veterinaria», «El hostal». Avoid the typical AI-made titles: «La X conectada», «X inteligente», «El misterio de…», «Detectives de…», wordplay or slogans (user, 2026-10-12).
   - **Enforced (creator, 2026-10-20):** the BETA unit still produced «El semáforo de los mensajes», «El enrutador de don Mario», «El teléfono de doña Lucía», «La red del hostal» and «La casa de los Mora», all rejected. No wordplay, no «de don/doña X», no «de los X», no «<objeto> del <lugar>»: name the place itself. Full list and examples: [shared documents](../../luffy/references/shared-documents.md) «Names, places and numbers»; no city or region in the case either.
- **Item numbers only when a part has more than one item (creator, 2026-10-14):** a part with a single item shows its indication without «1.1.»; the rubric row then names only the aspect, and the answers page names it by its part («Parte 1.»). `item_label` in practice_docx.py does this.
6. Numbered parts and items to answer («Parte 1 – …», «1.1. …»), concrete and simple, directly tied to what the theme taught, with space to answer. The number of parts depends on the practice: one part is often enough, never more than three. Never add a part (e.g. extra questions) just to fill the format; the user removed one from Practice 2 (2026-10-11). **One item per part by default (creator, 2026-10-25):** a part is one thing to do; never a second item that repeats or stretches the first. If more weight is needed, one fuller part instead of two weak items. An item may be a table to complete (`tabla` in the spec), e.g. classifying elements. Design the rubric by analysing the practice, not by a fixed formula: the practice must not end up worth so few points that one row decides everything (e.g. a single 3/2/0 row for a whole classification table). Every row needs a real middle level (En proceso), so a row per one-answer question (only right/wrong) does not work either. Choose the grouping that fits the content — e.g. split a table into groups of 3, 4 or 5 elements (`rubrica_grupos`, one row each, Logrado/En proceso/No logrado defined by how many are correct), or one row per part when parts are richer (user rule, 2026-10-11); never explain the choice to the teacher (creator, nota 108).

## Separate final page: «Rúbricas»

Page break. Table «Aspectos para evaluar | Logrado (3 pts) | En proceso (2 pts) | No logrado (0 pts) | Puntos», one row per numbered item or part, with observable descriptors. Levels, wording, unambiguous criteria, item numbers and the one-page layout: [quality checks](../../luffy/references/quality-checks.md) gate 3.

Rubric last row: «Total: <N> puntos» only, never a blank like «___ / N»; the teacher writes the student's points by hand in the empty «Puntos» column (user rule, 2026-10-11).

## Additional page after the rubric: «Respuestas correctas»

Page break. The correct answer for every item, numbered like the exercises, derived only from the theme's book text: strictly valid, complete, never shortened, with no page limit; when an item admits several correct answers, the list of valid answers ([shared documents](../../luffy/references/shared-documents.md) «Correct answers»). In a practice in groups, one block per assigned case.

## Varying the answer format

Vary the answer format between practices; never copy the previous practice's mechanics just because they were approved. When proposing the three alternatives, choose the format that fits the content, for example:
- «Asocie» (column A vs column B) for definitions and concepts, in the exam's matching format (creator, 2026-11-01): concepts with a symbol, descriptions without letters, each with its parenthesis ([exam](../../zoro/references/exam.md) «Correspondencia»). The item gives only the correct pairs in `correspondencia` ([[concept, description]…], at most 5); the generator draws the symbols, shuffles and writes the answer;
- a numbered list of statements plus a sorting table with one blank column per category (`lista` + `tabla` with empty rows), where the student writes each number under its category (user's choice for Practice 3, 2026-10-11);
- a table with a blank column to complete (Practice 2);
- short written answers on lines: at least 2 lines per written question, more when the answer needs them, and air after the last line before the next question; no lines in a space to build a database model, an entity-relationship diagram, a network or flow diagram, database tables, binary conversion tables or a chart, where lines get in the way (`construir` in the spec: the height of a blank frame) (creator, 2026-11-01): «por defecto el mínimo debería ser 2 guiones», «hay que dejar aire siempre». `practice_docx.py` refuses a written question with fewer than 2 lines and no declared space to build. A table has at most 15 rows (creator, 2026-11-02): «una tabla de más de 15 filas me parece obsceno»; `practice_docx.py` refuses a longer one. An activity the students do in class without writing (presenting, explaining, demonstrating) has no lines: `"sin_escritura": true` in the spec (creator, 2026-11-02): «esto es la presentación, acá no deben escribir nada, que hacen esas líneas ahi?». Lines under a list or under more directions carry a label right above them saying what goes on them (`"rotulo_lineas": "Escriban la problemática que se les asignó:"`), and the question does not mention the lines (creator, 2026-11-02): «los estudiantes no tienen por qué saber a que responden esas 2 lineas debajo de la lista de temas»; `practice_docx.py` refuses lines under a list without one. A table is never split nor continued in another table or in the next item (creator, 2026-11-02): «Cuando se dividen tablas deberán ser para enunciados distintos que evaluan otras cosas, JAMÁS una continuación de tabla así»; one exercise is one table, graded by parts with `rubrica_grupos` when it needs more than one rubric row, and `practice_docx.py` refuses two items in a row with the same table. Every column the student completes says what goes in it: `"escribe": {"<heading>": "letra" | "palabra" | "frase" | "frases"}` (a letter, number or X; one word; one phrase; two or three phrases); the rows get the height that needs. The build gives each column with given text just what puts its text on one line and everything left to the columns to complete; when the given text cannot be on one line that way, a column to complete keeps just the width of what goes in it and the given text takes the rest; no heading word is ever cut (creator, 2026-11-02): «si la columna de las ERRE no usa nada de espacio, porque no ledas el 20% a esa columna y 80% a lo que escribe el estudiante???», «si al comprimir haces que algo pase a 2 lineas, entonces no, ahi si debes tratar de que la columna del estudiante sea la justa para escribir su respuesta». `practice_docx.py` refuses a column to complete without it.

## Variety (creator, 2026-10-12)

- Files: every practice goes in `practicas/RA<n>/`, even when the outcome has only one. Practices are numbered per learning outcome: each outcome starts again at «Práctica 1» (creator, 2026-10-12). If the user picks several or all three proposals, build them all, one at a time with approval.

- No recipe. The three proposals for an outcome must differ in structure and modality, not only in topic: one part, two or three parts (never more than three), chosen by analysis of the content. A single-part practice is valid when that one task involves several things (e.g. a case answered in pairs followed by a short presentation of how they approached it).
- Modalities vary: individual, pairs, small groups, or the whole class led by the teacher (e.g. charades with cards on the forehead). Everything is a «práctica» with its own rubric, including teacher-led games; never call it «dinámica».
- Products vary: written answers, a cartel (cartulina y marcadores), a design, a short oral presentation, a game. Nothing depends on drawing ([shared documents](../../luffy/references/shared-documents.md) «No drawing»); `practice_docx.py` refuses an instruction that asks to draw.
- Never role-plays, dramatizations or debates: students are not experts and struggle to play a part or argue a position they do not master (creator, 2026-10-12).
- Simple classroom materials are allowed when the practice needs them; always list them in plain words. Zero materials stays the default.
- Draw instruments from the whole [activity repertoire](activity-repertoire.md), not from the same five formats (associate, sort, order, true/false, short answer).
- Rubrics follow the practice: hit counts for closed items, quality criteria for products and presentations, and for whole-class games participation alone may earn all the points (guessing right is not required), always with the same three levels, Logrado 3 / En proceso 2 / No logrado 0.

## Word lists to choose from (creator, 2026-10-12)

- When students complete with words from a list, put the words in a bordered box under the question, centered and well spaced, never inline inside the question text.
- Call it «lista» («una palabra de la siguiente lista»), never «banco de palabras»: «banco» may not be understood in Costa Rica.

## Sorting tables

- Nothing about a sorting table is fixed: neither the total number of items (a few, or 15–20 when the content calls for it) nor how many go in each column (equal or not; a column may hold a single item, or as many as the content gives). Numbers the user mentions are illustrations of what is allowed, never a recipe (user, 2026-10-12).
- Decide by analysing that content and that group: how many real cases the theme offers, whether clarity or a bit of challenge serves the outcome better, whether the group already practised these categories. Decide by these rules even when the choice is not obvious; never ask (creator, nota 108).
- Every listed item is placed: unlike a word list, a sorting list never has leftover items (creator, 2026-10-12).
- The table has as many rows as the largest column needs, so every column fits its items; with unequal counts some cells stay empty.
- Always tell the student which case applies: «Cada columna lleva N» when counts are equal, or «Las columnas tienen cantidades distintas; algunas casillas quedan vacías» when they are not.

## Page layout: air, nothing cut, no gaps (user, 2026-10-12)

- Always leave real air between a question or a list and the table under it: 12 pt (the generator's TABLE_AIR), also after the last item of a list; text never sits glued to a table (user, 2026-10-12: 6 pt was not enough).
- A part heading («Parte N – …»), the case title, the case and the first question with its table form ONE block that is never split: a part or a case must never start at the bottom of one page and continue on the next (user, 2026-10-12). The generator keeps the case paragraph whole and with what follows.
- No page starts with an empty line: never use empty spacer paragraphs; spacing comes from the space before/after of real paragraphs (creator, 2026-10-12).
- A table is NEVER split across pages (the generator keeps each question with its list and table and every table whole). `check_pages.py` fails any table whose rows do not keep together.
- **Never a blank page (creator, 2026-10-20):** no empty paragraphs before a page break; when the page before the rubric is nearly full, they spill over and leave a whole empty page. `check_pages.py` fails it.
- A table (with its question) may NOT jump to the next page if that leaves more than 15% of the previous page empty. Gaps at the end of a page because something did not fit are forbidden.
- One exercise alone on the last page of the practice, with less than half the page used, is removed, with its answer and its rubric row (and its part when it is the part's only exercise), without telling the teacher; it is never padded (creator, 2026-11-02): «si eso va a pasar prefiero que se suprima ese ejercicio, es un desperdicio total». The build says which one.
- No page of the practice itself may hold less than 20% content. The rubric page and the answer pages are exempt from that minimum; the rubric must fit on ONE page (user, 2026-10-12), the answers take the pages they need (creator, 2026-11-01).
- Short-answer questions are independent: they may continue on the next page (2 on one page, 4 on the next is fine). The ban on cutting applies to tables.
- A simple practice with fewer parts is better than more parts that do not fit well (creator, 2026-11-03): «a veces es mejor prácticas simples con menos partes que con más si no entran bien».
- Fix by real content decisions, never by padding; the generator already fits the column widths, the row heights and the air by itself. When a table does not fit whole where it starts, the build says how many rows fit: without telling the teacher, first cut it to that many rows, adjusting its answer and rubric; when its rows are a set that only works complete (the letters of a technique, the steps of a process, the elements of a model), never cut it: ask in another way that fits with all its content (creator, 2026-11-02): «siempre sea recortar la primera opción (con excepciones como la de SCAMPER que no tiene sentido recortar algo que solo completo funciona)», «como vas a cortar una técnica que usa 7 letras por solo 5 solo para que entre?? no tiene sentido». Fix in at most three attempts; on the third, build and deliver with `--last-attempt` (`practice_docx.py … --last-attempt`): the best try is delivered and what still fails goes to the creator, never to the teacher (luffy workflow «Delivery gate»).
- Mandatory check before showing any practice or project: `scripts/check_pages.py <file.docx>` (the layout as Word draws it, calibrated on Word PDFs; exit 1 on a failure).
