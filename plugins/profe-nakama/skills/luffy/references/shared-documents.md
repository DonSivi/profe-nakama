Block: Shared student Word documents — rules and parameters common to EVERY student Word document (book, practice, project, exam). Owned by luffy; every document skill applies it.

# Rules shared by every student Word document

Each document block ([book](../../robin/references/anthology.md), [practice](../../brook/references/practice.md), [project](../../sanji/references/project.md), [exam](../../zoro/references/exam.md)) applies everything here, plus its own rules.

## Institutional header, footer and page

- Every student document (book and practices) uses the SAME institutional header: build it with `scripts/header.py` (`apply_header(doc, colegio, docente)`), which writes it in code (`assets/logos/` holds only the two pictures) together with its page geometry; never a header with the unit title or any other text.
- The exact header layout (MEP logo on the left margin and school crest on the right margin, no text box since 2026-10-16; margins) is fixed in the [practice blueprint](../../brook/references/practice.md) «Page header and page setup». The crest comes from the teacher's profile ([preferences](preferences.md)).
- `school` and `teacher` come from the teacher's profile ([preferences](preferences.md)); never invent them.
- The footer carries only the page number (right-aligned PAGE field), nothing else.
- Legible letter-page margins.

## Formal style and format

- The document is formal: every text, title and heading in automatic colour (black on paper, white in Word dark mode), with no blue, teal, green or grey text, no coloured links and no theme colours left on styles (remove `w:color` and Title borders from the built-in styles).
- Table headers use bold automatic text on a light grey fill (D9D9D9), never white text on a dark fill; every table but the Antología's and the summary's is Word's default table («Table Grid»). The Antología and the summary use the catalog «tabla» look (luffy [components](components.md); creator, 2026-12-07: «ese diseño de tabla lo quiero solo en la antologia y en el resumen! el resto de documentos llevan la tabla por defecto de word!»).
- Every cell of every table, headings included, is vertically centred (creator, 2026-11-02): «en todos los documentos te pido alineacion vertical al centro». Every generator does it (`table_style.center_all`) and the content checks fail any cell that is not.
- Arial 12 pt for all body text (set at style level, including eastAsia/cs fonts) and Arial for headings.
- Every paragraph justified (table cells may be left-aligned) unless requested otherwise.
- Every markdown table must render as one Word table with a single header row: never leave literal separator rows such as `|---|---|`.
- Never set `w:updateFields` or dirty fields: Word must open the file without asking to update fields (only use fields Word refreshes by itself, such as PAGE in the footer).

- Bullets: «•» followed by ONE non-breaking space and a hanging indent, so every item sits equally close to its bullet and wrapped lines align with the text; never two spaces or a tab after the bullet (justified text stretches them unevenly) (user, 2026-10-11).

## Titles

- Retain literal source theme and subtheme titles, order and nesting.
- Titles and subtitles NEVER end with a period (drop the source's final period; keep internal punctuation), in the book, its table of contents, practices and slides.
- Titles are never slogans, in any document: no «X no es Y», «X no es lo mismo que Y», «N cosas, M cosas» (creator, 2026-10-20).

## Language

- Use formal neutral Spanish suited to Costa Rican technical secondary learners unless overridden: neither childish nor gratuitously technical; no tuteo, voseo or slang (student-facing instructions use usted, e.g. «Escriba»).
- Spanish conjunctions: «y» becomes «e» before words starting with the sound /i/ («i-», «hi-»: «unidad e intervalo», «padres e hijos»), except before a diphthong «hie-/hia-» («agua y hielo»); «o» becomes «u» before words starting with «o-»/«ho-» («perros u osos», «siete u ocho»).
- Scan every generated text for « y i», « y hi», « o o», « o ho» before delivery.
- **Neutral Costa Rican Spanish (creator, 2026-11-01):** no regionalisms of other countries («monos», «pibe», «chévere», «vale»…), and things are called by their name: «evitemos llamar "dibujos hechos a mano" por "monos". siempre llamar las cosas por su nombre». Classroom vocabulary of Costa Rica, never a literal translation of these rules' English:
  - «cartel» (cartulina y marcadores), never «póster» (for us an advertising poster);
  - «dibujos hechos a mano», never «monos»;
  - «lista» of words to choose from, never «banco de palabras».
  `scripts/language.py` replaces «póster» with «cartel» by itself and reports «monos» («REVISAR»), which is also the animal: read each one.
- **Spanish in every element, always (creator, 2026-10-15):** every generated document (Word and PowerPoint) is marked as Spanish (es-CR) everywhere: document defaults, styles, runs, theme fonts, slide layouts, masters, charts. Never another language, or Word and PowerPoint proof the text as English and underline it in red. Every generator calls `scripts/language.py` (`spanish(path)`) right after saving, and `scripts/language.py --check <files>` must pass before delivery.

## Correct answers (creator, 2026-11-01)

Every answer page or answer sheet (practice, exam, questionnaire, project): «Nada de modelo de referencia, debe ser respuestas ESTRICTAMENTE VALIDAS. Las respuestas dale libertad, no lo dejes a una sola página».
- Each answer is the correct one, complete and exact, for the teacher to compare with; never «a reference model» nor «another correct answer is also valid».
- No page limit: answers are never shortened or summarised to fit a page.
- When a question or case admits several correct answers, the answer sheet gives the list of the valid answers for it: «si esto es así necesito que en la hoja de respuestas para esa pregunta me des una lista de respuestas válidas». Never one example with «otras también valen».
- **Answers in lists (creator, 2026-10-25; checked):** «dale buenas prácticas de formato a las hojas de respuestas». A multi-part answer is «Respuestas:» in bold on its own line, then a numbered list, one part per line, with a hanging indent and left-aligned; other valid answers of a part go inside it or in a sub-list; air between items. The build refuses an answer numbered inline in one paragraph («1. … 2. …»). Practices and exams take `respuesta` as a list; a questionnaire answer is one idea, so it never needs one.
- **The exam is the exception (creator, 2026-11-01):** it admits no ambiguity, so every question has one valid answer, never a list. In short answers and cases the student may say the same in other words, but the essence is unique; in «selección única» and «asocie», with even more reason ([exam](../../zoro/references/exam.md)).

## No drawing (creator, 2026-10-25)

«nunca que una actividad dependa de dibujar algo para demostrar conocimiento» (practices, projects and exams): no comic strips to draw, no sketches, no blank panels, no Pictionary. The only exception is the hand-made support of a cartel (letters, decoration or a supporting drawing), which is never what is graded. Labelling a given diagram («Rotule…») stays allowed, and so does building a technical model in a space for it (a database model, a diagram, a table). `practice_docx.py`, `project_docx.py` and `exam_docx.py` refuse a spec whose instructions say «dibuje», «dibujen», «dibujar», «dibujo», «boceto» or «viñetas en blanco» (a text with «rotule» is allowed).

## Student documents contain only teaching content

- NEVER copy conversation or process content into student documents: no statements about which learning outcomes, pages, subárea or curriculum order the text covers, no audience labels («Texto para estudiantes…»), no notes that cases are hypothetical as a disclaimer, no planning or approval remarks. That information belongs to the chat or teacher-only support files.
- Never add notes about the document itself (e.g. «Las preguntas de repaso aparecen al final de cada tema», «Los encabezados son enlaces internos», reading guides or disclaimers) in the table of contents or anywhere else.
- Present example cases naturally: never label them «hipotético», «ilustrativo» or «ficticio» (no disclaimers in student text); keep «datos ficticios/inventados» only where it is a real instruction, e.g. practicing without personal data.

## Accuracy

- Verify claims about real products and cases from primary sources.
- Check example arithmetic and time sequences, distinguishing snapshots from deltas, and sent, received, read and acted states.
- Every concept a student document requires must trace to the same theme's manifest rows; the Antología may also add what is vital (see «Only what the theme needs» below), and every later document traces to those rows or to what the approved Antología teaches as a point of that theme ([quality checks](quality-checks.md) gate 2, scope fidelity).

## Content that teaches (creator, notas 22-33, 37, 56, 58, 70)

The Beta 3 changes were almost all about content, not format (creator, nota 33: «el problema no debería ser la cantidad de diapositivas, sino la manera de elegir palabras, de transmitir ideas, de categorizar las cosas, de ejemplificar»). These rules state the result every document reaches (Antología, summary, questionnaires, practices, project, exam, deck, plan); none is a phrase to repeat.

- **One concept per place (nota 22):** each concept has its own card, its own row or column of a table, its own title. Several concepts may share a table or a component, never one card, row, column or title. A summary shortens each concept and never joins, renames or regroups them; the way slides were shared out never becomes a title (creator: «cada elemento merece su independencia en la tabla o en donde quieras mostrarlo»).
- **The same thing under two names is taught once (notas 23-25):** when two themes of the program deal with almost the same thing under different names (the aspects of a business model and the blocks of the canvas), it is explained once, where it belongs, and the other theme says how its items correspond, never repeating them as something new (creator: «Estas repitiendo y repitiendo información como una lora redundante»).
- **Pedagogical order (nota 37):** within a learning outcome, the themes go in the order that teaches best: first what contains and gives context, then what depends on it (Lean Startup before the minimum viable product), even when the program lists them in another order, as long as every theme is covered with its literal title. In every document (creator: «El orden de los temas dentro de un RA debe ser lógico, en cualquier documento»).
- **Writing that explains (notas 29, 30, 33, 58):**
  - a technical name is explained before it is used, and a name the student cannot place («conserje», «mago de Oz») is never used without saying what it is;
  - each example shows the very concept it illustrates, is realistic, and connects with what came before (when a slide teaches the BATNA, the example says which is each party's BATNA, not only the zone of agreement);
  - the items of one list are of the same kind; no ambiguous words;
  - a reference to another part names it («paso 1 (Empatizar)»), never only its number;
  - an author is named only when the name is part of what the student must know (Ohm's law) or the program asks for it, and never before saying what the thing is;
  - an example appears where it adds understanding: it is not the default ending of a slide or section, and sometimes reinforcing or reflecting on the concept is worth more (creator, 2026-11-18).
- **Only what the theme needs (creator, notas 40 and 41, 2026-12-09):** the Antología decides this when it is written; the documents after it take it from the approved Antología. What the program names is always taught. What is vital for the theme is taught too, even when the program does not name it, because it is vital, never because it is related; it belongs to the theme it serves. What is not essential and only fills never goes in. An example of what goes in: the subnet mask in a theme on IP addressing, even if the program does not name it. This is judgement, never a list or a category: «si una metodologia o herramienta o lo que sea tiene instrumentos que son VITALES para el proceso, deben enseñarse aunque no vengan en el plan. El problema es cuando agrega cosas que no son trascendentales solo por llenar, pero hay que discernir!». The example of what does not go in, unless the program names it: the Strategyzer experiment card added inside the Lean Startup process, which the creator rejected: «El proceso de 5 pasos debe ser claro, sin ambiguedad, sin consusión. Vos por meter esas porqueria estas complicandolo todo».
  - When the theme asks for something without naming it («aplicando los pasos de las metodologías vigentes»), the writer chooses with the same judgement, without asking the teacher; it must be current only when the program says so («vigentes»); when it does not, something older that the theme needs is never left out for being old. What is chosen is taught with its own steps, named as the method has them, never mixed with pieces of another method. The teacher changes it at the review of that learning outcome, and the teacher's change wins, also when it removes something vital.
  - Whatever is taught leaves the student understanding what it is for, how it is used and where it fits, each part explained in running text, never as a recipe to follow (creator, nota 40: «yo no puedo ir a enseñarle a estudiantes un instrumento que no sé ni como se aplica, ni para qué ni cómo ni donde»).
  - The Antología is trusted: this is met when it is written, so the documents after it never re-check it (creator: «la idea es que confie en la antologia sin validar nada!»). The presentation still decides what practices, projects and exams may use.
- **Congruent, never repetitive (nota 32):** a concept keeps the same name through the whole material («producto» never becomes «servicio» for the same thing), but the wording, the expressions and the examples vary; never the same sentence or the same example on several slides or in several places.
- **Complementary learning outcomes (nota 56):** when analysing each outcome, decide with judgement whether it continues the subject of the unit or is a complementary one (a soft skill, a reflective theme, another field), which the MEP usually places last, though not always. A continuing outcome follows the unit's thread; a complementary one is taught in general, in every setting where it is used (daily life, studies, work, family, as well as business), with the unit's examples only where they truly help, never a forced link. The analysis of the program decides it; the teacher is never asked.
- **Self-review before delivering (notas 26, 31, 33):** before a document is delivered, whoever wrote it reads it as a student would and checks: is every name explained before it is used? does every example show its concept? is any concept joined with another, or taught twice under two names? are the themes in the order that teaches best? does any reference lean on a number or on another document? was anything added that is not vital for the theme and only fills? Whatever fails is rewritten before the delivery, never reported to the teacher as pending.

## After delivery

- Changes to a delivered document are made in place with a `scripts/backup.py` backup, never by rebuilding and never with Office automation unless the user asks: see [workflow](workflow.md) section 4b.

## Diverse contexts in examples and cases (user, 2026-10-12)

- Do not set every example, case or practice in a school with students. Be creative: vary the settings so students see the knowledge applied in many facets of life and work, preferring everyday situations they can understand without long explanations. A less familiar but realistic setting is fine when it reinforces the concept and opens their view of future jobs. Any list of settings given as illustration is not a closed list.
- **Beyond the specialty (creator, 2026-10-25):** «me encanta que uses muchos ejemplos … relacionados con informática y redes que es la especialidad, pero no quiero que sea lo único». The specialty stays, alternating with other activities, professions, industries and everyday situations (commerce, health, farming, tourism, home…), because whoever works in the specialty may end up in any industry. Never the same context in consecutive documents of the unit: each document records in the job tracker the contexts it used, and the next one reads them before choosing. Each case in a practice, project or exam spec records its trade or field («oficio»: the spec's «oficios» list, each group case, each project group), and before proposing a new practice or project run `scripts/specialty_share.py <topic's hidden folder> "<specialty>"`: when almost all cases (three out of four or more) are in the specialty, the next ones come from other professions, trades or everyday situations (checked).
- When a case names an authority or role (a ministry, the principal, a coordinator, a counsellor, a teacher, a bank's security area…), analyse who really holds that responsibility and name that one. Never add an institution only because of the setting: e.g. in the IdT smishing case the platform account belongs to the MEP, not to an invented «Coordinación Académica» (technical schools do have coordinators, with other duties), but that does not mean every school case mentions the MEP.

## Presenting content (creator, 2026-10-14)

- Every student document presents things well, not as a bare list of loose bullets, and nothing starts cold. The rule differs by document (creator, 2026-10-14):
  - **Practices (and other short documents):** a clear indication that explains the task counts as the introduction (e.g. «Asocie cada concepto de la columna A con su descripción de la columna B. Escriba la letra en la columna «Letra». Cada letra se usa una sola vez»); never add text just to fill.
  - **Projects (more demanding, more weight):** EVERY part opens with a short introductory paragraph BEFORE its instructions, which gives context and orients the student: the topic it deals with, what it asks for and why, and the product or instrument to hand in, reinforcing what will be graded. See [project](../../sanji/references/project.md).
- Bullets are allowed, but never the only resource: combine them with short paragraphs, labelled paragraphs («**La exposición.** …»), tables or the approved components, whichever reads best for that content.

## Names, places and numbers in every document (creator, 2026-10-20)

These rules come from the creator's review of a complete unit; each broken one was work the teacher had to send back. They apply to EVERY document (Antología, summary, questionnaires, practices, project, exam, deck, plan). `scripts/content_checks.py` checks them on the finished file, and chopper runs it through `scripts/diagnosis.py`.

- **No geographic names, ever («evita mencionar zonas geográficas»):** never a city, canton, district, province or region (Cartago, Desamparados, Curridabat, Tibás, Nicoya, Santa Cruz, Liberia, Monteverde, Turrialba, Puerto Viejo, «el Valle Central»…), in Costa Rica or anywhere else, in examples, cases, titles, card headers or labels such as «EJEMPLO · CARTAGO». Write «una casa de dos plantas», «una agencia de viajes», never «… en Cartago», «… de Alajuela». The teacher's own school name is data, not an example. **Exception (creator, 2026-12-07): the outcome's own subject.** When what the outcome teaches is the places themselves (the regions of Costa Rica in a tourism outcome), those places may be named as subject matter, never as the setting of an example or a case; the owner lists every place the outcome teaches (the regions and, when the outcome teaches them, their attractions: «Región Chorotega», «Volcán Poás», «Tortuguero»…) in `deliver.py --subject-places`, one name per place (the check also accepts its short or long form: «Pacífico Central» for «Región Pacífico Central»), and chopper passes the same list to `diagnosis.py`.
- **No people's names, ever (creator, 2026-11-18, nota 70):** «nunca usar nombres propios en NINGUN documento, usará chica, chico, joven, persona, adulto, alguien, o los sujetos nominales, que se entienden que existen sin nombrarlos». Examples never name a person: «Una joven de 18 años…», «El primer empleo», never «Sofía…». Examples that may hurt a student's feelings are avoided.
- **No document names another (creator, 2026-11-19, nota 73):** «nunca debe mencionar la antología ni el resumen ni NADA! Nada le asegura al docente que le vaya a entregar alguno de esos documentos». No student document (directions, parts, questions, rubric, slides) names or takes for granted another document of the plugin: the Antología, the summary, the deck, a questionnaire or any other, because the teacher decides which ones the students get (checked: «Antología» in any document but the Antología itself and the teacher's plan, which is not a student document). The header and general directions of practices, exams and projects are the ones the teacher usually writes and are never reduced or rewritten to make a page fit; content is never cut to fit a page: the presentation changes instead (a table that does not fit becomes cards).
- **Case names a person would write (creator, nota 74).** A practice title, a project title and the title of each group's case in a project (practice and exam cases carry no title of their own, creator, 2026-12-07) name the place or situation itself, plainly, as a teacher would, never with an article by habit: «Floristería», «Taller de impresoras», «Alquiler de mobiliario», «Pulpería», «Salón de belleza». An invented business name is welcome when it sounds natural: then the title is only that name («Magenta») and the case introduces it («El taller Magenta…»). All the cases of one set (a practice, a project, an exam) keep the same style: all plain, or all invented names; the style may change from one document to another. Never the typical AI patterns:
  - wordplay or metaphors («El semáforo de los mensajes»), slogans, «La X conectada», «X inteligente», «El misterio de…»;
  - an object owned by a character or a place: «El enrutador de don Mario», «El teléfono de doña Lucía», «La red del hostal», «La computadora de la agencia de viajes»;
  - a family by its surname: «La casa de los Mora»;
  - redundant qualifiers: «de barrio», «pequeño», «grande», «familiar»; the size is said only when it matters to the case;
  - an individualised household: «Una familia con abuelos y nietos», «Una casa de estudiantes universitarios». No individualised cases: they are concrete («que sean casos concretos»); if the case is a home, it is «Una casa».
  - Costa Rican words: «Salón de belleza», never «Sala de belleza»; when unsure how a place is called in Costa Rica, use the name the study program uses, or else the most common one in Costa Rica; never ask (creator, nota 130).
- **Percentages without a space:** «94%», «25%», never «94 %» (creator's rule; it overrides any older rule that asked for the space).
- **No Markdown marks in a finished document:** no visible asterisks («*modulador*»), backticks («`ipconfig`»), «#» headings or «[texto](enlace)»; emphasis is real bold or italic, commands go in the code component or in plain text.
- **Figures are numbered 1, 2, 3… without gaps or repeats**; renumber them after removing or moving one.
- **No glossary, in any document («Prohibido el glosario», creator, 2026-10-20):** never a «Glosario» section, page or table of contents entry; terms are explained where they are taught.
- **Tables:** a column whose cells hold a single datum (a number, a letter, a short code, «Sí»/«No») is centred, header included, and one-word answers («Sí», «No», «Verdadero», «Falso») are centred in any column (creator, 2026-10-13); a table of points (instrument, criterion or part with its points) ends with a «Total» row holding the sum.

## Never assume (creator, 2026-10-20)

Never take a size, a count, a format or a name from another job or another document (e.g. copying the slide count of an earlier deck): apply the rule of this document. When a rule does not settle a case, never ask the teacher a question of your own (creator, notas 106.2, 108 and 130): go on with the closest written rule, by its most literal reading, and send the notice to the creator («texto propio», luffy «Closing every turn») so the case gets its approved text later.
