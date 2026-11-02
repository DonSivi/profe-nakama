Block: Design proposal — read at the start of a deck, before any slide is built. Owned by nami.

# Design proposal: three bold directions, then the chosen one in ten template slides

The design proposal is mandatory before any PPTX is built. It decides the deck's look, and its slides become the templates for the whole presentation.

**Read the rules first (creator, 2026-11-02):** «no se le permitirá a NAMI hacer nada sin esas reglas al pie de la regla». Before designing anything, read [diseño de diapositivas](slide-design.md) in full, then this file; every rule there applies to the proposal sheets too (cover, cards, people in photos, backgrounds, contrast, type scale).

**Professional for any audience (creator, 2026-11-02):** «Quiero presentaciones que pueda apreciar, disfrutar y entender un estudiante de secundaria, como un docente profesional o hasta el presidente de la república». The design is professional, never toned down to a «school style», and never aimed at an age the teacher did not name.

**Current, crafted palettes (creator, 2026-11-02):** palettes look current and made with craft; never muted, dated or dull tones by default («anticuado, simplón, de viejo, aburrido, anti moderno»).

**Judgement, not recipes (creator, 2026-11-01):** «necesito que haya criterio y distinción en cada diseño, no solo una replica de recetas». The design rules state what must hold and what is forbidden, never what to put (never «portada = foto a la derecha»). Each direction explains in one line why it took each decision (palette, fonts, shapes, composition).

## Phase 1: three directions, four sheets each (creator, 2026-11-01)

Publish THREE genuinely different design directions in Claude Design (Artifact tool: `quickstart` with `intent: "design"`, create the canvas, then publish). Never offer a single direction. One row per direction on the canvas, with a title note naming its concept. Each direction shows four sheets:

1. **Portada.**
2. **Título de sección.**
3. and 4. **Two double-size sheets** (twice a slide) with the full design system, as a brand book:
   - name and concept (its spirit in two or three lines);
   - palette with roles (background, text, accent, support, data) and HEX values with the approximate Pantone; contrast checked for a projector;
   - fonts with a sample and the reason for each;
   - grid and margins;
   - icon style and photo treatment;
   - chart palette;
   - at least 4 card types, tables, lists, quote, timeline, process, comparison, highlighted callout and chart, all mixed on the sheets with their subtitles («Cards», «Tablas»…) so they can be analysed;
   - motion criterion;
   - a «sí / no» of use.

**Identical content across directions:** write the sheets' text, items and figures ONCE and reuse them verbatim in all three directions, so the user compares only the design. Only typography, color, composition and visual devices may change.

**Inspiration, not disguise (creator, 2026-11-01):** «cuando te pedí INSPIRACIÓN en el tema a la hora de diseñar no era literal partir del mundo material y hacer todo tan explícito». The topic inspires the colours and what the design should make people feel, never literal props nor imitated textures (cardboard, awnings, sticky notes, tape, graph paper, hazard stripes…). The identity comes from the topic by concept: e.g. a business topic calls for an elegant, modern, serious style, never a playful one or loud colours.

**Stay on the core of the topic.** Different directions are not an excuse to drift away from the subject. Before designing, name the topic's core in a few words (for an Internet of Things / Internet of Everything unit: smart devices, gadgets, sensors, connectivity, the internet, apps and dashboards) and make every direction express that core. A peripheral or adjacent world (heavy machinery, hazard and occupational-safety signage, electrical risk, gardening) may only be a secondary flavor, never the main identity. Check each direction: would a student instantly read it as "this is about X"? If it reads as safety, industry or nature instead, redesign it.

The three must differ in palette, typography, shapes and layout logic, not only in color (checked: `proposal_checks.py` fails two directions whose colours are nearly the same).

**Images, never shared (creator, 2026-11-02):** the directions never use the same image; an image is optional in each one, and one or two directions may have none. An image shows what the concept means in the topic, never the literal word («mercado» as a concept is not a fruit market): before searching, write what the concept means in this topic and search by that meaning.

## Before showing the proposals: the checklist (creator, 2026-11-02)

Record each direction in `<hidden>/presentacion/directions.json` (palette with roles as HEX, every text on its cover; the rejected directions of earlier rounds under `rechazadas`) and run `python3 scripts/proposal_checks.py <hidden>/presentacion/directions.json`. Show the proposals only when it prints «APROBADO». Then go through this list one by one, writing «sí» or what you fixed for each item, and never show the proposals with an item open:
1. The cover holds only the unit of study and the teacher's name.
2. Cards and containers stand out from the background; text contrast works on a projector.
3. People in photos follow [diseño de diapositivas](slide-design.md) (diverse, no visible tattoos, the region rule) and every image shows what the concept means.
4. No image repeats between directions.
5. Each direction has its base background and its inverted template idea; one content size; a type scale of few fixed levels.
6. The three differ in palette, typography, shapes and composition, and none reuses a rejected direction's colours.
7. Palettes current and crafted; the design professional for any audience.
8. Fonts legible («IoT», «0 O o», «I l 1»), one icon set per direction, identical content in the three.

## Rejected first proposal: never repeat it

The user called this "the most generic design in the universe" and "horrible". Never produce any of these:

- A palette made of one arbitrary color per curriculum category (orange/blue/plum/mustard "pillar colors") with no relation to the subject's world.
- Office default or safe fonts as the main voice (Calibri, Aptos, Arial, Rockwell, Franklin Gothic, Century Gothic…). Use distinctive free fonts (SIL OFL, e.g. Google Fonts), downloaded and embedded in the PPTX.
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

**One template inverted (creator, 2026-11-01):** one of the content templates (any but the cover, the section title and the closing slide) is shown inverted; it needs no new template. Inverting turns a dark main tone light, or a light one dark; it is not a literal copy in opposite tones, and its background may use another resource than the base (a solid base with a noisy, gradient or blurred inverted one). The cover, section title and closing slide keep one fixed design, repeated unchanged through the deck; that design may use the inverted colours or a distinct design the system defines.

**The base background (creator, 2026-11-01):** each direction defines one base background shared by every slide, chosen from the full range in [diseño de diapositivas](slide-design.md) «One base background, creative».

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

Phase 1: share the link, describe each direction in a few lines (its concept and the one-line reason for each decision), and STOP until the user chooses or mixes. Phase 2: share the ten template slides of the chosen direction and STOP again until the user approves them. If Claude Design is unavailable, say so and present the same sheets as a concise text storyboard, still waiting for approval.

## Deriving the design system

- Per-topic design system: derive each job's palette, type, motifs, layout vocabulary and motion character from the subject, by inspiration, never by disguise; never reuse a previous job's design, a generic default template, category-coded rainbow palettes or Office default fonts. Creativity at full strength.

Derive a design system from this job's subject and audience, never from a previous job or a generic default template: subject-grounded motifs, layout vocabulary and motion character, plus a coherent 4–6-color palette with functional roles, purposeful type pairing/scale, alignment and generous negative space. Borrow subject-grounding and anti-template critique from the bundled `frontend-design` (`${CLAUDE_PLUGIN_ROOT}/third-party-skills/frontend-design/SKILL.md`), but do not require web UI, CSS or frontend tooling. Typography must be distinctive, not the Office defaults: the user authorizes downloading free, embeddable fonts (e.g. SIL OFL from Google Fonts) and embedding them in the PPTX so it renders identically on any classroom computer; verify the embedding in PowerPoint and report it if unverified. Push creativity: bold, subject-grounded concepts over safe templates. Avoid reflexive navy/teal, repetitive microcards and unsupported branding/logos. Test projection legibility, contrast and grayscale meaning. Present three such systems in the Claude Design proposal (phase 1) and obtain the user's choice before building (above).

- Fonts must be legible first: test display fonts with "IoT", "IdT", "0 O o", "I l 1"; reject any face where letters can be confused (the user rejected Unbounded because its "o" in "IoT" was unreadable). Creative but legible.

- **Icons, one fixed set (creator, 2026-11-01):** each direction picks ONE of the five sets and one of its styles (`pptx_icons.py sets`: Lucide, Phosphor, Tabler, Material Symbols, Iconoir), the one that best fits its style, and says why; the chosen direction's set and style go in the design system and serve the whole deck. Never another set, never icons fetched by hand.

### When the teacher rejects all three (creator, 2026-10-16)

- If the teacher explicitly rejects the three directions, propose THREE NEW ones, published the same way with the same four phase-1 sheets. They must differ from each other and from the rejected ones (add the rejected ones to `rechazadas` in `directions.json`: `proposal_checks.py` fails a new direction that reuses their background or accent colour), and still be inspired by the subject and stay on its core (never a beach design for a space topic).
- Before designing them, ask in plain words, once, what the teacher did not like (e.g. too dark, too playful, the fonts), so the new round does not repeat it.
- The teacher may instead choose one direction and improve it with elements of another: build that hybrid as one coherent design system (one palette, one type pairing, one set of motifs) and show it again before building the deck.
