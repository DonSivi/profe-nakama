Block: Teaching content and the approval gate — read when proposing and approving each learning outcome's slides. Owned by nami.

# Teaching content and the approval gate

These rules come from a deck the user rejected as "the worst work I have ever seen". Every point below is a real failure; never repeat any of them.

## Reading the source

Read the bounded source and, when present, the authored student book and coverage manifest. Keep the literal unit title on the cover and literal theme titles on section slides, in curriculum order. Content slides use plain, human titles and no location labels; coverage of each subtheme is tracked in the storyboard, not printed as breadcrumbs. Sequence novice concepts and show a worked example before an abstraction when that makes the idea accessible; do not impose an advanced Bloom level or a prerequisite DAG that reorders the curriculum.

## 1. Build learning outcome by learning outcome (creator, 2026-10-12)

The deck is built incrementally, ONE LEARNING OUTCOME AT A TIME, like the book. Never build the whole deck at once: errors caught in the first outcome must not be repeated in the rest.

1. After the design direction is chosen, propose the content of ONE learning outcome in the conversation (its themes, one at a time if long):
   - one short paragraph of context: what the themes cover and why they matter for the students;
   - then every slide: number, title, the actual text that will appear (full sentences), the visual idea and why it helps, and how elements appear (automatic or on click, and why).
2. STOP and wait for approval or corrections of that content.
3. Build ONLY that outcome's slides (theme title slides + content), run every check, and deliver them for the user to review in PowerPoint.
4. STOP and wait for the user's review. Fix what they report and write each correction in the user's preferences for this job (outside the skill), so it is applied to the rest of this deck. The skill itself is never modified.
5. Only then move to the next learning outcome, carrying every correction forward from the first slide.

## 2. Size and structure

- **Slide ranges per learning outcome (user, 2026-10-12; replaces the old 50-slide deck cap).** No fixed total for the deck. Count only CONTENT slides (not the cover, theme title slides, closing, or user-added slides such as Kahoot):
  - **Overloaded slides (creator, 2026-10-26):** in the storyboard, estimate each slide's load. When one goes past the cap ([diseño de diapositivas](slide-design.md), 80 words), first try a better synthesis and a better component; only when strictly necessary split it in two, coherently, supported by figures or images, without sacrificing the idea («CUANDO SEA ESTRICTAMENTE NECESARIO»). Going past the usual range is justified in the content proposal, slide by slide.
  - Per learning outcome: between 10 and 20 content slides, flexible inside the range (do not stretch or squeeze content just to hit a number) (creator, 2026-10-13) Ideal: 10 to 14.
  - Per theme: between 4 and 6 content slides, so decks are complete but not overlong (creator, 2026-10-13).
  - Alert: before building, if the analysis gives fewer than 10 or more than 20 content slides for a learning outcome, STOP: tell the user the number, explain why (e.g. 2 themes × 4 = 8; or 6 themes × 6 = 36) and wait for approval. The request gives the slides per theme that lead to the total AND, for each theme that needs more slides, why: what those extra slides teach and what would be lost if they were cut (or, below 10, why fewer slides are enough: e.g. more slides would only repeat the same idea and add redundancy). Never break a range silently.
  - **Never copy another deck's size (creator, 2026-10-20):** the BETA deck had about 100 slides, every theme at exactly 6, apparently copied from an earlier deck. Count each outcome from its own content, aim for the ideal (10 to 14 per outcome), and above 14 explain why and wait for approval. «Las reglas no se rompen nunca y vos nunca asumas nada, siempre debes preguntarme si tienes duda.» `scripts/pptx_checks.py` reports content slides per theme and per outcome, and every theme at the same maximum.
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
6. **Each slide in the proposal lists:** plain title (often a question), the exact text (one or two short paragraphs, or 3–5 items), the image (free-licensed photo from Unsplash, Pexels or Wikimedia Commons with credit, or a replaceable frame), the visual idea, and the click order.
7. **Never re-teach what a previous theme already explained.** Before proposing a theme, compare its slides with the approved ones; if an idea was already taught, bridge to it with one short sentence on the first content slide of the new theme (never on the section slide) instead of a repeated slide.
8. **Proposal message format per theme:** a short "El hilo" paragraph describing the narrative, then the numbered slides, then one approval question.

## 3. Human, pedagogical text

- Write as a teacher would explain to a 15–16-year-old: context first, then the idea, then a concrete, familiar example. Full sentences; no telegraphic fragments, no unexplained numbers, no isolated technical terms.
- A teacher reading any slide cold must understand what it is about and be able to teach from it. If a slide only makes sense after reading the book, rewrite it.
- Titles are plain, descriptive and human: "¿Qué es Internet?", "Cómo llega un objeto a conectarse", "Ventajas de conectar un proceso". NEVER formulaic wordplay or slogan patterns such as "Tres piezas, una red de redes", "Tres niveles, tres preguntas", "De computadoras a decisiones", "64 horas no son 64 ahorradas", "Diez avisos, cuatro útiles", "La medida depende de la decisión", "X no es Y", "N cosas, M cosas". If a title sounds like an advertising tagline, rewrite it.
- Slide punctuation: titles never end with a period (question marks are fine). Each bullet or list item starts with a capital letter and never ends with a semicolon; short labels inside diagrams carry no final period. When transcribing an approved guion, apply this formatting without changing the words.
- No technicism for its own sake; every technical term is introduced with its meaning and a reason to care.
- Spanish conjunctions («y/e», «o/u»): see [shared documents](../../luffy/references/shared-documents.md) «Language»; scan every generated text before delivery.

## Data and charts

The bundled data-storytelling skill (`${CLAUDE_PLUGIN_ROOT}/third-party-skills/data-storytelling-slides/`) is used only for real data or useful comparisons. Borrow evidence-first charts and annotations only when they fit. Its quantified titles, compulsory hero visuals, short body-text caps, business story and per-slide approval loop are not CTP requirements; a complete unit deck may be built in one job. Cite real quantitative sources and verify arithmetic; never invent numbers merely to justify a chart.
