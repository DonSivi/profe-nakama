Block: Design proposal — read at the start of a deck, before any slide is built. Owned by nami.

# Design proposal: three bold directions, ten template slides each

The design proposal is mandatory before any PPTX is built. It decides the deck's look, and its slides become the templates for the whole presentation.

## Always three directions

Publish THREE genuinely different design directions in Claude Design (Artifact tool: `quickstart` with `intent: "design"`, create the canvas, then publish). Never offer a single direction. One row per direction on the canvas, with a title note naming its concept.

Each direction starts from the **material world of the subject**, not from abstract categories. Ask: what does this topic physically look like, where does it happen, what do its practitioners handle? Then borrow that world's materials, colors, textures, signage and vernacular. Example for an Internet of Everything unit; the user praised their creativity but noted that B read as hazard/occupational safety and none focused on smart devices, gadgets or the internet, which were the core (see "Stay on the core of the topic"):

- **Circuit board:** solder-mask green, copper traces, silkscreen designators, pads, an amber status LED; Chakra Petch + IBM Plex Sans.
- **Industrial plant:** safety yellow and black, hazard stripes, huge signage type, a control panel with indicator lamps; Big Shoulders Display + Barlow / Barlow Condensed.
- **Field notebook:** the connected school garden: graph paper, taped photo, handwritten notes with highlighter; Bricolage Grotesque + Atkinson Hyperlegible + Caveat.

**Stay on the core of the topic.** Different directions are not an excuse to drift away from the subject. Before designing, name the topic's core in a few words (for an Internet of Things / Internet of Everything unit: smart devices, gadgets, sensors, connectivity, the internet, apps and dashboards) and make every direction express that core. A peripheral or adjacent world (heavy machinery, hazard and occupational-safety signage, electrical risk, gardening) may only be a secondary flavor, never the main identity. Check each direction: would a student instantly read it as "this is about X"? If it reads as safety, industry or nature instead, redesign it.

The three must differ in palette, typography, texture and layout logic, not only in color. Make the visual devices teach: e.g. an unconnected pad means "not yet connected"; hazard stripes mark the operational, physical side.

## Rejected first proposal: never repeat it

The user called this "the most generic design in the universe" and "horrible". Never produce any of these:

- A palette made of one arbitrary color per curriculum category (orange/blue/plum/mustard "pillar colors") with no relation to the subject's world.
- Office default or safe fonts as the main voice (Calibri, Aptos, Arial, Rockwell, Franklin Gothic, Century Gothic…). Use distinctive free fonts (SIL OFL, e.g. Google Fonts), downloaded and embedded in the PPTX.
- Plain white slides with small colored dots, thin grey rules and neutral rounded boxes; generic node-and-arrow diagrams with no material character.
- Curriculum concepts used as decoration out of context (e.g. labelling the cover with a topic's subthemes). Concepts appear where they are taught.
- A single "safe" option. Creativity at full strength is the brief.

## Ten template slides per direction

Each direction shows at least these slides, in this order, all designed in that direction's language. **Identical content across directions:** write each template's text, items and figures ONCE (same title, same paragraphs, same number of words, bullets, cards, table rows, chart values and flow steps) and reuse it verbatim in all three directions, so the user compares only the design. Only typography, color, composition and visual devices may change. The proposal is about seeing the designs and their variants: use short generic texts related to the topic (no lorem ipsum), mark any chart values "Datos ilustrativos", and do not decorate slides with curriculum category labels:

1. **Portada:** unit title, course/level.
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

**The base background (creator, 2026-11-01):** each direction defines one base background shared by every slide: solid, a gradient, noise, blur, shapes when the design calls for them, or any other resource that makes it more professional and distinctive, mixed when it is worth it (noise or blur on only one zone, a gradient that turns into noise, solid fading into noise). Solid is accepted, but it should not be the only option; nor should noise, gradients or blur be overused. Having that range of alternatives adds creativity and narrative to the proposals (creator, 2026-11-01). The only background that breaks from the base is the inverted one.

**One content size (creator, 2026-11-01):** each direction fixes the size and weight of its content text, the same on every slide: 22 pt ideally, 20 pt only when the typeface is larger or sturdier, never under 20 pt.

Once the user picks a direction, its design system governs the whole presentation. The ten slides are examples of that system, NOT a closed set: design each deck slide for the idea it must convey, creating as many different compositions as the content needs, always within the same palette, typography, materials and motifs (see [contenido y aprobación](content-and-approval.md)).

## Layout integrity (no overlaps)

The user found slides where giant titles overflowed their panel or the slide edge, indicator rows sat on top of words, and a sticky note covered the title. Every slide must pass this check before it is shown:

- Nothing covers or crosses anything else unless the overlap is a deliberate, legible effect; text never sits under another element, and nothing is cut by the slide or a panel edge.
- Compute the width of large display text before placing it: characters × average glyph width (≈0.45–0.55 em for condensed/handwritten faces, ≈0.6 em for normal sans) × font size, plus rotation. If it exceeds its box, reduce the size or break the line on purpose.
- Prefer flex or grid rows with `gap` for groups of siblings (title + subtitle, bottom bars, button-like tags) instead of independent absolute coordinates; reserve absolute positioning for decoration and diagrams, and then check every bounding box against its neighbors.
- Keep at least 24 px between unrelated elements and inside panel edges.
- Writers that cannot render must say so, and the parent re-checks geometry of every display-size element before publishing; when rendering is possible, inspect every slide.

## Approval

Share the link, describe each direction in a few lines (its concept and how its devices teach), and STOP until the user chooses or mixes. If Claude Design is unavailable, say so and present the same three directions and ten slides as a concise text storyboard, still waiting for approval.

## Deriving the design system

- Per-topic design system: derive each job's palette, type, motifs, layout vocabulary and motion character from the subject's material world; never reuse a previous job's design, a generic default template, category-coded rainbow palettes or Office default fonts. Creativity at full strength.

Derive a design system from this job's subject and audience, never from a previous job or a generic default template: subject-grounded motifs, layout vocabulary and motion character, plus a coherent 4–6-color palette with functional roles, purposeful type pairing/scale, alignment and generous negative space. Borrow subject-grounding and anti-template critique from the bundled `frontend-design` (`${CLAUDE_PLUGIN_ROOT}/third-party-skills/frontend-design/SKILL.md`), but do not require web UI, CSS or frontend tooling. Typography must be distinctive, not the Office defaults: the user authorizes downloading free, embeddable fonts (e.g. SIL OFL from Google Fonts) and embedding them in the PPTX so it renders identically on any classroom computer; verify the embedding in PowerPoint and report it if unverified. Push creativity: bold, subject-grounded concepts over safe templates. Avoid reflexive navy/teal, repetitive microcards and unsupported branding/logos. Test projection legibility, contrast and grayscale meaning. Present three such systems in the Claude Design proposal and obtain the user's choice before building (above).

- Fonts must be legible first: test display fonts with "IoT", "IdT", "0 O o", "I l 1"; reject any face where letters can be confused (the user rejected Unbounded because its "o" in "IoT" was unreadable). Creative but legible.

- **Icons, one fixed set (creator, 2026-11-01):** each direction picks ONE of the five sets and one of its styles (`pptx_icons.py sets`: Lucide, Phosphor, Tabler, Material Symbols, Iconoir), the one that best fits its style, and says why; the chosen direction's set and style go in the design system and serve the whole deck. Never another set, never icons fetched by hand.

### When the teacher rejects all three (creator, 2026-10-16)

- If the teacher explicitly rejects the three directions, propose THREE NEW ones, published the same way with the same ten template slides. They must differ from each other and from the rejected ones, and still come from the subject's material world and stay on its core (never a beach design for a space topic).
- Before designing them, ask in plain words, once, what the teacher did not like (e.g. too dark, too playful, the fonts), so the new round does not repeat it.
- The teacher may instead choose one direction and improve it with elements of another: build that hybrid as one coherent design system (one palette, one type pairing, one set of motifs) and show it again before building the deck.
