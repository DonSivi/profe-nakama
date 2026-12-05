Block: Teaching content and the approval gate — read when proposing and approving each learning outcome's slides. Owned by nami.

# Teaching content and the approval gate

These rules come from a deck the user rejected as "the worst work I have ever seen". Every point below is a real failure; never repeat any of them.

## Reading the source

Read the bounded source and, when present, the authored student book and coverage manifest. Keep the literal unit title on the cover and literal theme titles on section slides, in the order that teaches best within each learning outcome (first what contains and gives context, then what depends on it), even when the program lists them in another order (creator, nota 37; [shared documents](../../luffy/references/shared-documents.md) «Content that teaches»). Content slides use plain, human titles and no location labels; coverage of each subtheme is tracked in the storyboard, not printed as breadcrumbs. Sequence novice concepts and show a worked example before an abstraction when that makes the idea accessible; do not impose an advanced Bloom level.

## 1. Build learning outcome by learning outcome (creator, 2026-10-12)

The deck is built incrementally, ONE LEARNING OUTCOME AT A TIME, like the book. Never build the whole deck at once: errors caught in the first outcome must not be repeated in the rest.

The order for each outcome is fixed (creator, inventory N7, N6, N8): **count → script → build → photos**. Each step has its own word with the teacher (creator, 2026-12-03): «diseño de la presentación» for the design, «contenido de las diapositivas» for the script, and «presentación» alone only for the PowerPoint that is delivered.

1. **Count (N7):** after the design direction is chosen, analyse the outcome and count its content slides before writing the script, per «Size and structure» below. Outside the range approved without asking, STOP with the N7 question and wait.
2. **Script (N6):** before it, luffy asks «¿Comenzamos con el contenido de las diapositivas del RA <n>?» (luffy SKILL.md, «The order of the work»). Propose the content of the WHOLE learning outcome in ONE message, in the fixed form of «2c» item 8, and STOP until the teacher approves it or asks for changes. The script is approved once per outcome, never theme by theme (creator, nota 10: «yo no quiero aprobación tema por tema. Quiero el resumen condensado que ya aprobamos acá, del RA completo, nada de esa segmentacion molesta»). After «Pedir cambios», the corrected message is shown whole again with the same question. The full storyboard (exact texts, image details, layout, click order: «2c» item 6) is only for the build, in the topic's hidden folder; the teacher never sees it (creator, nota 9: «el guión es perfecto para la skill que hará las diapositivas, pero no para el usuario»). Luffy's guard refuses the approval question until this message was shown.
3. **Build:** build ONLY that outcome's slides (theme title slides + content), without photos (each planned photo stays a pending frame, [imágenes](images.md)), run every check, and deliver them for the teacher to review in PowerPoint with exactly (N8):

   > «Las diapositivas del RA <n> están listas, todavía sin las fotos: <archivo>, en la carpeta «<carpeta>». ¿Las aprueba?»

   with the options «Aprobar» / «Pedir cambios». STOP and wait. Fix what the teacher reports, only there (luffy rule 6). A correction never becomes a preference by itself: only luffy saves one, after the teacher answers its fixed preference question (luffy [preferences](../../luffy/references/preferences.md)). The skill itself is never modified.
4. **Photos (N8):** once the outcome's slides are approved, ask exactly: «¿Comenzamos a agregar las fotos del RA <n>?» with the options «Sí, comenzar» / «Más tarde». The photos stage ([imágenes](images.md)) never starts without «Sí, comenzar». On «Más tarde» the teacher gets exactly: «Listo, el material quedó guardado. Cuando desee continuar, abra <IA> en esta carpeta y pídale seguir.» (`<IA>` is the AI named in `${CLAUDE_PLUGIN_ROOT}/platform.txt`); the outcome's photos stay pending.
5. Only then move to the next learning outcome, carrying every correction forward from the first slide.

**Removing slides (creator, nota 17):** when removing the slides the teacher names leaves a theme with fewer than 2 content slides, return before removing them with exactly «Si eliminamos esas diapositivas, el tema «<tema>» quedaría sin contenido en la presentación. ¿Desea eliminarlas igual?», options «Sí, eliminarlas» and «No eliminarlas». When the teacher asks to add other content in their place and the theme stays at 2 or more, remove and add without asking.

**A change that needs a redesign (N9):** when a change the teacher asks for can only be made by redesigning a slide (rule «What the teacher praises stays fixed» in nami's SKILL.md), ask first, exactly: «Para hacer ese cambio habría que rediseñar la diapositiva <n>. ¿Desea que la rediseñe?» with the options «Sí, rediseñarla» / «No, solo el cambio mínimo».

## 2. Size and structure

- **Slide ranges per learning outcome (user, 2026-10-12; replaces the old 50-slide deck cap).** No fixed total for the deck. Count only CONTENT slides (not the cover, theme title slides, closing, or user-added slides such as Kahoot):
  - **Overloaded slides (creator, 2026-10-26):** in the storyboard, estimate each slide's load. When an idea needs more words than the cap ([diseño de diapositivas](slide-design.md), 90 words), split it into two slides, coherently, supported by figures or images, before taking any context out of it (creator, 2026-12-01: «invertí el orden que proponés»; until then a split came only «CUANDO SEA ESTRICTAMENTE NECESARIO»). Going past the outcome's «sin preguntar» maximum is justified theme by theme in the N7 question (below).
  - **Per learning outcome (creator, inventory N7):** the count is made before the script (step 1 above), from the outcome's own content and the unit plan (below), flexible (do not stretch or squeeze content just to hit a number). **The count approved without asking depends on how many themes the outcome has** (the table below). Never mention a recommended or usual range to the teacher, in any text.
  - **How many slides (creator, nota 127; the five approved sections are kept word for word in the creator's notes):** content slides only, never the cover, the theme title slides or «Muchas gracias».
    - **Per theme:** each theme gets at least 2 content slides. A theme may get many more than another; the only limit is that the sum of the outcome's themes never goes past the maximum of its row in the table.
    - **Per learning outcome**, by how many themes it has:

      | Themes | Without asking | With approval, fewer: down to | With approval, more: up to |
      | --- | --- | --- | --- |
      | 1 | 8 to 16 | 4 | 20 |
      | 2 | 8 to 16 | 4 | 20 |
      | 3 | 8 to 18 | 6 | 22 |
      | 4 | 8 to 22 | 8 | 26 |
      | 5 | 10 to 26 | 10 | 30 |
      | 6 | 12 to 30 | 12 | 34 |
      | 7 | 14 to 34 | 14 | 38 |
      | 8 | 16 to 38 | 16 | 42 |

      Inside «without asking» it goes on its own. Below it, the teacher is asked whether to approve fewer (the question below), never below «down to». Above it, first condense and join; only when nothing can be cut without losing important content is the teacher asked, never beyond «up to».
    - **Per unit:** aim at 100 content slides or fewer in the whole deck. Up to 110 without asking, only when the job tracker records which quality content cannot be taken out. Never more than 110. Never cut good content only for the number, but always aim at 100 or fewer.
    - **The unit plan, before the first learning outcome:** working as an expert of the specialty, classify every theme of every outcome to be made by what a person of that trade must know how to do at work: **central** (weight 3: without it the student does not reach the outcome or cannot do what the specialty demands; other themes depend on it), **importante** (weight 2: needed for the outcome, but not the base of the other themes) or **de apoyo** (weight 1: context, background or a complement; it helps to understand, but the outcome is reached without going deep into it). Never count subthemes or words: a vital theme without subthemes may be central. The programme is the frame: a theme the outcome asks the student to do (a procedure, a calculation, a configuration) is never «de apoyo». Each classification gets one line of reason: what the student will be able to do with that theme. With the weights, share the unit's slides among the outcomes, then each outcome's slides among its themes, always with the 2 per theme and inside the table and the unit limit (e.g. an outcome given 18 slides with a central theme and two «de apoyo», weights 3, 1 and 1: about 11, 4 and 3). Save it in `<topic's hidden folder>/presentacion/plan-diapositivas.md`; it is never shown to the teacher. Each outcome follows its share; if one truly needs more, take it from an outcome not made yet, never from an approved one.
  - **Above the row (`x` past the maximum of its «without asking»):** only after condensing, STOP and ask exactly «El RA <n> quedó con <x> diapositivas de contenido, más de lo común, porque <razón por tema>. ¿Aprueba <x> diapositivas para el RA <n>?» with the options «Sí, aprobar <x> diapositivas» / «Prefiero menos» (creator, nota 127; the question asks about the count, nota 27); `x` is never beyond the row's «up to». `<razón por tema>` says, theme by theme, what the extra slides teach.
  - **Below the row (`x` under the minimum of its «without asking»):** STOP and ask exactly «El RA <n> quedó con <x> diapositivas de contenido, menos de lo común, porque <razón por tema>. ¿Aprueba <x> diapositivas para el RA <n>?» with the options «Sí, aprobar <x> diapositivas» / «Prefiero más» (creator, nota 127; the question asks about the count, nota 27); `x` is never below the row's «down to». `<razón por tema>` says, theme by theme, why fewer slides are enough (e.g. more would only repeat the same idea).
  - **On «Prefiero menos» or «Prefiero más» (creator, nota 127):** Nami decides how many to take out or add, by its analysis of the themes' importance (the unit plan), and goes on without asking about the count again. Taking out never leaves a theme out or under 2 slides, and the outcome keeps its sense; adding is never filler: each new slide teaches something the student needs. The table is kept as far as possible. If the teacher still wants fewer once the slides are delivered, that goes through «Pedir cambios» (luffy SKILL.md rule 3).
  - The approved count (the teacher's answer, or a count inside the row's «without asking») is recorded in the storyboard and the job tracker; the script is then written to that count. Never break it silently.
  - **Never copy another deck's size (creator, 2026-10-20):** the BETA deck had about 100 slides, every theme at exactly 6, apparently copied from an earlier deck. Count each outcome from its own content. «Las reglas no se rompen nunca y vos nunca asumas nada, siempre debes preguntarme si tienes duda.» (said to the maintainer: with the teacher, only approved questions; creator, nota 108) `scripts/pptx_checks.py` reports content slides per theme and per outcome, and every theme at the same maximum.
  - Choose the most important ideas; not every subtopic needs its own slide, but every essential point must be taught somewhere.
- Each section starts from the core concepts and definitions (e.g. "¿Qué es Internet?", "¿Qué es el Internet de las cosas?") and then expands to the rest of the theme's knowledge. Definitions get their own clear slides.
- No breadcrumbs. Never print "Tema N: … › subtema" or similar location labels on content slides; a presentation is not a website. Section title slides are the only orientation needed.

## 2b. One narrative from the Antología

The user rejected a theme whose slides each used a different, unexplained example (school garden + "la docente", a shop, a warehouse with hour arithmetic): "loose things I cannot link into one narrative".

- Build each theme as a story: every slide must follow from the previous one and lead to the next; say explicitly how it connects ("Ahora que sabemos qué es internet, veamos qué pasa cuando conectamos objetos").
- **The thread comes from the Antología (creator, 2026-11-01):** «yo necesito que la presentación tenga un hilo narrativo y coherente, pero basado en el contenido de la antología, no en un caso ficticio». The narrative is built from the Antología's concepts and themes: how one concept leads to the next, why it matters and what it solves; never from an invented case.
- Cases are allowed as one-off support (one case may serve two themes), never as the guiding line of the deck. Analyse each theme to decide how to teach it; no fixed strategy for every theme.
- A case or example is always explained, never dropped in loose: when it has its own slide it is titled «Ejemplo: …», never with a city or region («Ejemplo: una casa de dos plantas», not «… en Cartago»; see [shared documents](../../luffy/references/shared-documents.md) «Names, places and numbers»), with its people (generic roles, no names) and problem.
- Give foundational concepts the space they need: the base ideas of the unit (e.g. IoT and IdT) get several slides (definition, what it needs, how it works, everyday examples, why it is not enough) before moving on.
- Prefer examples students live (their phone, their home, the school) over abstract business cases or arithmetic.
- Use real images generously where they help students picture the idea (objects, places, people using technology). The content proposal must state, per slide, the image planned (what it shows and why, and its category: a man, a woman, a group, or a scene or object without people). Each outcome has at least one image slide and at least one slide with the inverted background, which the proposal marks too ([diseño de diapositivas](slide-design.md)). The photos themselves come in the images stage ([imágenes](images.md)), after the deck is ready.

## 2c. The approved content pattern (follow it for every theme)

The user approved this way of building a theme ("mejoró muchísimo"); reuse it:

1. **Section slide:** ONLY the theme's consecutive number, the literal theme title and, when it adds something, one short subtitle (about 3–8 words, e.g. «Objetos, datos, personas y procesos, uno por uno»). Never paragraphs, explanations or bridge sentences on a section slide.
2. **Start from what students already know** (their phone, their home, the school) and give the base definitions first, each with a familiar analogy (e.g. internet as a country's road network).
3. **Teach each core concept as a sequence**, with varied, explained examples: definition → what it needs (its parts) → how it works step by step → everyday examples → why it is not enough → the next concept that solves that gap. Foundational concepts get several slides.
4. **Show the variety of options, not a single technology** (e.g. data can travel by Wi-Fi, mobile data 4G/5G, Bluetooth or networks designed for sensors), so students do not equate a concept with one product.
5. **Close the theme with consequences:** value (what is gained vs what it costs), reach and limits (what still works locally if internet fails), and inclusion (who could be left out and how the design avoids it).
6. **Each slide in the storyboard (for the build, never shown to the teacher) lists:** plain title (often a question), the exact text (one or two short paragraphs, or 3–5 items), the image (free-licensed photo from Unsplash (only with the teacher's key), Openverse or Wikimedia Commons with credit, or a replaceable frame), the visual idea, and the click order.
7. **Never re-teach what a previous theme already explained.** Before proposing a theme, compare its slides with the approved ones; if an idea was already taught, bridge to it with one short sentence on the first content slide of the new theme (never on the section slide) instead of a repeated slide.
8. **The script message, one per learning outcome (fixed form, inventory N6; creator, notas 9 and 10, plan L98, 2026-12-03):** easy to read, unambiguous, so the teacher can decide and approve quickly; never a paragraph per theme, never the exact texts or the click order:
   - first exactly «Esta es la propuesta de contenido de las diapositivas del RA <n>.»;
   - then, in the outcome's order, each theme's title slide as one line, exactly «Portada: tema <t>, «<tema>»»;
   - each content slide as one line, numbered on through the whole outcome (the theme title slides are not counted, so the numbers match the approved count): «Diapositiva <k>: <título>. <what it will hold, brief but enough to understand it>.», and when it carries a resource, half a sentence on what it is for: «Lleva una imagen de …», «Lleva un esquema de …», «Lleva una tabla con …», «Lleva un gráfico que muestra …» (creator: «una explicación breve pero suficiente para entender el contenido de la misma»);
   - then exactly «¿Aprueba el contenido de las diapositivas del RA <n>?» with the options «Aprobar» / «Pedir cambios».

## 3. Human, pedagogical text

- Write as a teacher would explain to a 15–16-year-old: context first, then the idea, then a concrete, familiar example. Full sentences; no telegraphic fragments, no unexplained numbers, no isolated technical terms.
- A teacher reading any slide cold must understand what it is about and be able to teach from it. If a slide only makes sense after reading the book, rewrite it.
- Titles are plain, descriptive and human: "¿Qué es Internet?", "Cómo llega un objeto a conectarse", "Ventajas de conectar un proceso". NEVER formulaic wordplay or slogan patterns such as "Tres piezas, una red de redes", "Tres niveles, tres preguntas", "De computadoras a decisiones", "64 horas no son 64 ahorradas", "Diez avisos, cuatro útiles", "La medida depende de la decisión", "X no es Y", "N cosas, M cosas". If a title sounds like an advertising tagline, rewrite it.
- Slide punctuation: titles never end with a period (question marks are fine). **No sentence on a slide ends with a final period (creator, 2026-12-02):** «evitaramos que las oraciones tuviesen el "punto final" … en el lenguaje de una diapositiva es irrelevante. El punto y seguido claramente si funciona, pero el punto final es totalmente innecesario»: a period between two sentences of the same text stays, the last one goes, in paragraphs, cards, labels and on-slide notes («Nota…») alike; the engine removes the final period by itself while it builds each slide, so it never costs a rejection, a re-read or a rebuild («quitar el punto y ya, no quiero gasto de tokens por un puto punto, se quita y YA»; creator, 2026-12-03); only a period between sentences, an ellipsis, an abbreviation such as «etc.», «a. C.» or «p. ej.» and a capital acronym such as «EE. UU.» or «S.A.» stay; «Sí.», «Ya.» or a lone «1.» lose it. The delivery gate checks it only as a backstop (way out period). Each bullet or list item starts with a capital letter and never ends with a semicolon. When transcribing an approved guion, apply this formatting without changing the words.
- **Closings only when needed:** the proposal plans a closing for a slide only when the slide truly needs it, and varies its place and form ([diseño de diapositivas](slide-design.md) «Closings only when strictly needed»); most slides end with the resource that finishes the idea, not with a summary paragraph.
- No technicism for its own sake; every technical term is introduced with its meaning and a reason to care.
- Spanish conjunctions («y/e», «o/u»): see [shared documents](../../luffy/references/shared-documents.md) «Language»; scan every generated text before delivery.

## Data and charts

The bundled data-storytelling skill (`${CLAUDE_PLUGIN_ROOT}/third-party-skills/data-storytelling-slides/`) is used only for real data or useful comparisons. Borrow evidence-first charts and annotations only when they fit. Its quantified titles, compulsory hero visuals, short body-text caps, business story and per-slide approval loop are not CTP requirements. Cite real quantitative sources and verify arithmetic; never invent numbers merely to justify a chart.
