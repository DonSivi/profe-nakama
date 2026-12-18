Block: Design proposal — read at the start of a deck, before any slide is built. Owned by nami.

# Design proposal: three bold directions, then the chosen one in ten template slides

The design proposal is mandatory before any PPTX is built. It decides the deck's look, and its slides become the templates for the whole presentation.

**Read the rules first (creator, 2026-11-02):** «no se le permitirá a NAMI hacer nada sin esas reglas al pie de la regla». Before designing anything, read [diseño de diapositivas](slide-design.md) in full, then this file; every rule there applies to the proposal sheets too (cover, cards, people in photos, backgrounds, contrast, type scale).

**Professional for any audience (creator, 2026-11-02):** «Quiero presentaciones que pueda apreciar, disfrutar y entender un estudiante de secundaria, como un docente profesional o hasta el presidente de la república». The design is professional, never toned down to a «school style», and never aimed at an age the teacher did not name.

**Current, crafted palettes (creator, 2026-11-02):** palettes look current and made with craft; never muted, dated or dull tones by default («anticuado, simplón, de viejo, aburrido, anti moderno»).

**Judgement, not recipes (creator, 2026-11-01):** «necesito que haya criterio y distinción en cada diseño, no solo una replica de recetas». The design rules state what must hold and what is forbidden, never what to put (never «portada = foto a la derecha»). Each direction explains in one line why it took each decision (palette, fonts, shapes, composition).

## Phase 1: three directions, four sheets each (creator, 2026-11-01)

Publish THREE genuinely different design directions as a page the teacher sees (see «Where the proposals are shown» below). Never offer a single direction. One row per direction, with a title note naming its concept. Each direction shows four sheets:

1. **Portada.**
2. **Título de sección.**
3. and 4. **Two double-size sheets** (twice a slide) with the full design system, as a brand book:
   - name and concept (its spirit in two or three lines);
   - palette with roles (background, text, accent, support, data) and HEX values with the approximate Pantone; contrast checked for a projector;
   - fonts with a sample and the reason for each, and where each comes from (this computer's system fonts or a download), «Fonts by design» below;
   - backgrounds: the base, the inverted and how they move by kind of slide, with the reason they suit this subject, «Backgrounds by design» below;
   - grid and margins;
   - icon style and photo treatment (the frame's shape, the decoration around it and the colour correction; never a border or a shadow on the photo);
   - chart palette;
   - at least 4 card types, tables, lists, quote, timeline, process, comparison, highlighted callout and chart, all mixed on the sheets with their subtitles («Cards», «Tablas»…) so they can be analysed;
   - motion criterion;
   - a «sí / no» of use.

### Where the proposals are shown (creator, inventory N2)

The AI comes from `${CLAUDE_PLUGIN_ROOT}/platform.txt`.

- **On Claude (`claude`):** always Claude's own design tool first (Artifact tool: `quickstart` with `intent: "design"`, create the canvas, then publish); the teacher gets its link. Create the canvas without `auto_open` (it opened a half-made canvas, nota 8). In the same turn the link of N1, of N3 or of a new round is given, open the canvas with that same tool's own open action, so it opens by itself; never a shell command and never a new permission (creator, nota 8: «si es posible que se abra solo creo que vale la pena … no quiero que abrirlos automáticamente sea una necesidad de permisos»). When the tool has no open action, the link alone is given, as before.
- **If that tool fails, and always on Codex or Gemini (`codex`, `gemini`):** write the same sheets as one HTML file in the topic's hidden folder, `<hidden>/presentacion/propuestas.html`, and open it in the teacher's default browser. The HTML never embeds font files (sin incrustar letras). If the page does not open by itself, the teacher gets exactly: «No se pudo abrir la página con las propuestas. Por favor, abra el archivo «<ruta>» con doble clic.»
- **Never a text description or a text storyboard** in place of the page, on any AI.

The ten template slides of phase 2 are shown the same way.

**Identical content across directions:** write the sheets' text, items and figures ONCE and reuse them verbatim in all three directions, so the user compares only the design. Only typography, color, composition and visual devices may change.

**Inspiration, not disguise (creator, 2026-11-01):** «cuando te pedí INSPIRACIÓN en el tema a la hora de diseñar no era literal partir del mundo material y hacer todo tan explícito». The topic inspires the colours and what the design should make people feel, never literal props nor imitated textures (cardboard, awnings, sticky notes, tape, graph paper, hazard stripes…). The identity comes from the topic by concept: e.g. a business topic calls for an elegant, modern, serious style, never a playful one or loud colours.

**Stay on the core of the topic.** Different directions are not an excuse to drift away from the subject. Before designing, name the topic's core in a few words (for an Internet of Things / Internet of Everything unit: smart devices, gadgets, sensors, connectivity, the internet, apps and dashboards) and make every direction express that core. A peripheral or adjacent world (heavy machinery, hazard and occupational-safety signage, electrical risk, gardening) may only be a secondary flavor, never the main identity. Check each direction: would a student instantly read it as "this is about X"? If it reads as safety, industry or nature instead, redesign it.

The three must differ in palette, typography, shapes and layout logic, not only in color (checked: `proposal_checks.py` fails two directions whose colours are nearly the same).

**Images, never shared (creator, 2026-11-02):** the directions never use the same image; an image is optional in each one, and one or two directions may have none. An image shows what the concept means in the topic, never the literal word («mercado» as a concept is not a fruit market): before searching, write what the concept means in this topic and search by that meaning.

## Before showing the proposals: the checklist (creator, 2026-11-02)

Record each direction in `<hidden>/presentacion/directions.json` (palette with roles as HEX, every text on its cover; the rejected directions of earlier rounds under `rechazadas`) and run `scripts/proposal_checks.py <hidden>/presentacion/directions.json`. Show the proposals only when it prints «APROBADO». Then go through this list one by one, writing «sí» or what you fixed for each item, and never show the proposals with an item open:
1. The cover holds only the unit of study and the teacher's name.
2. Cards and containers stand out from the background; text contrast works on a projector.
3. People in photos follow [diseño de diapositivas](slide-design.md) (diverse, no visible tattoos, the region rule) and every image shows what the concept means.
4. No image repeats between directions.
5. Each direction has its family of backgrounds (base and inverted, with the cover, section and closing designs) and its inverted template idea; one content size; a type scale of few fixed levels.
6. The three differ in palette, typography, shapes and composition, and none reuses a rejected direction's colours.
7. Palettes current and crafted; the design professional for any audience.
8. Fonts legible («IoT», «0 O o», «I l 1»), one icon set per direction, identical content in the three.

## Rejected first proposal: never repeat it

The user called this "the most generic design in the universe" and "horrible". Never produce any of these:

- A palette made of one arbitrary color per curriculum category (orange/blue/plum/mustard "pillar colors") with no relation to the subject's world.
- Office default or generic fonts as the main voice (Calibri, Aptos, Arial, Times New Roman, Rockwell, Franklin Gothic, Century Gothic…): never plan A. The main voice is a distinctive face chosen for the design, from the other system fonts of the census or a free download, whichever fits best; a generic one appears only as plan B, when a download fails (below, «Fonts by design»).
- Plain white slides with small colored dots, thin grey rules and neutral rounded boxes; generic node-and-arrow diagrams with no material character.
- Curriculum concepts used as decoration out of context (e.g. labelling the cover with a topic's subthemes). Concepts appear where they are taught.
- A single "safe" option. Creativity at full strength is the brief.

## Phase 2: the chosen direction, ten template slides

Only after the user picks a direction, show it in at least these slides, in this order, all designed in its language. The proposal is about seeing the design and its variants: use short generic texts related to the topic (no lorem ipsum), mark any chart values "Datos ilustrativos", and do not decorate slides with curriculum category labels:
1. **Portada:** only the unit of study (the literal unit title) and the teacher's name, as [slide design](slide-design.md) «Cover» says; never the course, level, specialty or school.
2. **Título de sección:** like a cover, opens a theme inside the deck.
3. **Contenido:** TEXT ONLY, for concepts or explanations worth reading as prose. Creative through typography alone (scale contrast, editorial or asymmetric composition, a large lead sentence, weight and color within the palette, generous whitespace), but no bullets, lists, images, charts, timelines, icons, labels, tags or decorative shapes; only the direction's own base background.
4. **Contenido con viñetas:** a concept explained as points plus a worked example.
5. **Contenido con imagen:** explanation plus a labelled, editable, replaceable image frame (intended image, aspect ratio).
6. **Contenido con gráficos:** a chart from real or explicitly illustrative figures, with the takeaway.
7. **Tabla:** aligned comparison of comparable dimensions.
8. **Cards:** independent items of equal rank.
9. **Flujo:** ordered stages or a process with what travels between steps.
10. **Despedida:** the closing "Muchas gracias" slide.

**One template inverted (creator, 2026-11-01):** one of the content templates (any but the cover, the section title and the closing slide) is shown inverted; it needs no new template. Inverting turns a dark main tone light, or a light one dark; it is not a literal copy in opposite tones, and its background may use another resource than the base ([diseño de diapositivas](slide-design.md) «A family of backgrounds, by design»). The cover, the section title and the closing slide each keep their own fixed design, repeated unchanged through the deck: the cover design A, the closing design B, every section slide design C (creator, 2026-12-02); each may use the inverted colours or a distinct design the system defines.

**Backgrounds by design (creator, 2026-11-01 and 2026-12-02):** each direction defines its family of backgrounds, chosen from the full range in [diseño de diapositivas](slide-design.md) «A family of backgrounds, by design», and writes on the sheet why each one (base and inverted) suits this subject: «eso tuvo que ser una decisión pensada y analizada»; «anota bien eso, porque a Nami hay que dejarle claro que esto no puede pasar». The three directions never meet «variety» with one repeated formula (noise on the base and a gradient on the inverted one in all three is that formula).

**One content size (creator, 2026-11-01):** each direction fixes the size and weight of its content text: [diseño de diapositivas](slide-design.md) «One size for the content».

Once the user picks a direction, its design system governs the whole presentation. The ten slides are examples of that system, NOT a closed set: design each deck slide for the idea it must convey, creating as many different compositions as the content needs, always within the same palette, typography, shapes and motifs (see [contenido y aprobación](content-and-approval.md)).

## Layout integrity (no overlaps)

The user found slides where giant titles overflowed their panel or the slide edge, indicator rows sat on top of words, and a sticky note covered the title. Every slide must pass this check before it is shown:

- Nothing covers or crosses anything else unless the overlap is a deliberate, legible effect; text never sits under another element, and nothing is cut by the slide or a panel edge.
- Compute the width of large display text before placing it: characters × average glyph width (≈0.45–0.55 em for condensed/handwritten faces, ≈0.6 em for normal sans) × font size, plus rotation. If it exceeds its box, reduce the size or break the line on purpose.
- Prefer flex or grid rows with `gap` for groups of siblings (title + subtitle, bottom bars, button-like tags) instead of independent absolute coordinates; reserve absolute positioning for decoration and diagrams, and then check every bounding box against its neighbors.
- Keep at least 24 px between unrelated elements and inside panel edges.
- Writers that cannot render must say so, and the parent re-checks geometry of every display-size element before publishing; when rendering is possible, inspect every slide.

## Approval

The teacher texts below are fixed (creator, inventory N1, N3): return them to luffy exactly, in «## Necesita al docente», with their options. `<enlace>` is the design tool's link, or the HTML file's path when the proposals are on that page.

**Phase 1 (N1):** the design proposal is for the whole deck; luffy asked «¿Comenzamos con las propuestas de diseño de la presentación?» before it (creator, nota 5). It opens with «Ahora es turno del diseño de la presentación.» (creator, 2026-11-08 and 2026-12-03: «En el diseño se habla del diseño de la presentación»), then:

> «Le preparé tres propuestas de diseño para la presentación: <enlace>.»

then one line per proposal (its concept and why it took its decisions), then the question «¿Cuál prefiere?» with the options «<Propuesta 1>» / «<Propuesta 2>» / «<Propuesta 3>» / «Ninguna me gusta», where each `<Propuesta n>` is that direction's name. STOP until the teacher answers. Proposals are never combined: the teacher picks one, or «Ninguna me gusta» (see «When the teacher rejects all three»).

**Between N1 and N3:** once the teacher picks a direction, the ten slides follow without another question; while they are made, luffy closes the turn with exactly «Estoy armando diez diapositivas de muestra con el diseño «<diseño>». Le aviso cuando estén listas.» (creator, nota 7).

**Phase 2 (N3):** share the ten template slides of the chosen direction with:

> «Estas son diez diapositivas de muestra con el diseño elegido: <enlace>. ¿Las aprueba?»

with the options «Aprobar» / «Pedir cambios», and STOP until the teacher approves them. «Pedir cambios» follows the shared change cycle (luffy, inventory G3b); in it the teacher may ask to take something from another proposal, which is applied inside the chosen design system (one palette, one type pairing, one set of motifs) and shown again.

## Deriving the design system

- Per-topic design system: derive each job's palette, type, motifs, layout vocabulary and motion character from the subject, by inspiration, never by disguise; never reuse a previous job's design, a generic default template, category-coded rainbow palettes or Office default or generic fonts as plan A. Creativity at full strength.

Derive a design system from this job's subject and audience, never from a previous job or a generic default template: subject-grounded motifs, layout vocabulary and motion character, plus a coherent 4–6-color palette with functional roles, purposeful type pairing/scale, alignment and generous negative space. Borrow subject-grounding and anti-template critique from the bundled `frontend-design` (`${CLAUDE_PLUGIN_ROOT}/third-party-skills/frontend-design/SKILL.md`), but do not require web UI, CSS or frontend tooling. Typography must be distinctive, never an Office default or generic font as plan A: the user authorizes downloading free, embeddable fonts (e.g. SIL OFL from Google Fonts), or using another system font of the census, and embedding them in the PPTX so it renders identically on any classroom computer; check the embedding in the delivery gate's output (its line «Fuentes incrustadas»), never opening PowerPoint (nami SKILL.md; creator, nota 127). Push creativity: bold, subject-grounded concepts over safe templates. Avoid reflexive navy/teal, repetitive microcards and unsupported branding/logos. Test projection legibility, contrast and grayscale meaning. Present three such systems in the phase 1 proposal and obtain the teacher's choice before building (above).

- Fonts must be legible first: test display fonts with "IoT", "IdT", "0 O o", "I l 1"; reject any face where letters can be confused (the user rejected Unbounded because its "o" in "IoT" was unreadable). Creative but legible.

- **Fonts by design, from both sources (creator, 2026-12-02):** «analice cuál es la fuente que mejor califica, indpendientemente de donde la va a tomar e incrustar»; «Lo que importa es que se usen las fuentes más lindas y que respete el system design».
  - **When:** run `font_census.py` once, before drafting the three directions, so each direction can weigh both sources; `--copy` runs only after the teacher picks a direction, for the chosen system faces.
  - The candidates are the free downloads (SIL OFL, e.g. Google Fonts) AND the system fonts this computer can embed, listed by `font_census.py` (one line per family: its kind, weights, width, x-height and files; a generic Office face is marked «genérica: solo plan B» and is never a candidate for a direction). That list is the program's: only the fonts a deck can embed, show on Windows and write Spanish with are on it; never propose a system font that is not on it (creator: «la lista de fuentes de sistema las damos nosotros, no la IA»).
  - Choose the face that best serves the design (its character, the subject, legibility at a distance, the weights the design needs), wherever it comes from. Neither source comes first: never «download, and the system if it fails» as a recipe.
  - **Never the generic ones as plan A (creator, 2026-12-02):** «es verdad que quiero evitar a toda costa letras genéricas, esas que mencionas están prohibidas como plan A, tendrá a disposición otras del sistema pero no esas, esas aparecerán como plan B cuando tenga problemas de descarga, pero deberá responder a un análisis, de la letra que habia elegido vs la que más se parece, no por salida fácil». The Office default and generic faces (Calibri, Aptos, Arial, Times New Roman, Rockwell, Franklin Gothic, Century Gothic, Verdana, Georgia, Cambria, Garamond, Courier New, Palatino; the list is `font_census.GENERIC`, and the census marks them «genérica: solo plan B») are never chosen for a direction, even when the census lists them; every other face of the census is a candidate. Comic Sans is banned outright («Comic Sans del todo queda prohibida, esa nunca se usará»): the census never lists it, so it is never plan A nor plan B.
  - A system font goes into the topic's fonts folder with `font_census.py --copy "<family>" <topic fonts folder>`, which prints the `families` entries for the build; a download goes there as before, with its licence.
  - If a chosen download cannot be fetched, the replacement comes from the census by the same criteria: the face that keeps what the original transmitted (its kind, width, x-height, weights, tone), never the first of the list, never by trial and error: «tratando de que el system design construido no pierda su esencia». Only here may a generic face be chosen, and only when the comparison shows it is the closest to the face that was chosen, never because it is the easy way out («no por salida fácil»).

- **Icons, one fixed set (creator, 2026-11-01):** each direction picks ONE of the five sets and one of its styles (`pptx_icons.py sets`: Lucide, Phosphor, Tabler, Material Symbols, Iconoir), the one that best fits its style, and says why; the chosen direction's set and style go in the design system and serve the whole deck. Never another set, never icons fetched by hand.

### When the teacher rejects all three (creator, 2026-10-16)

- When the teacher answers «Ninguna me gusta», first ask once (inventory N4), as a question that allows several answers plus the question tool's own free text: «¿Qué no le gustó de las tres propuestas?» with the options «Los colores» / «Las letras» / «El estilo» / «Nada me gustó». The new round avoids what the teacher named.
- Then propose THREE NEW ones, shown again with the N1 text and options, published the same way with the same four phase-1 sheets. They must differ from each other and from the rejected ones (add the rejected ones to `rechazadas` in `directions.json`: `proposal_checks.py` fails a new direction that reuses their background or accent colour), and still be inspired by the subject and stay on its core (never a beach design for a space topic).
- Proposals are never combined into a hybrid (creator, inventory N5 removed): taking an element from another proposal happens only through «Pedir cambios» on the ten template slides (N3).
