Block: Slide design — read while building slides. Owned by nami.

# Slide design

## Choosing the representation

Select the representation that actually explains the point. A timeline requires temporal progression; a flow requires ordered stages; a diagram shows actual relationships, not a misleading chain; a table aligns comparable dimensions; a chart requires real cited numeric data (or an explicitly labelled hypothetical worked example); cards hold genuinely independent items. Use readable definition/explanatory prose on its own slide when conceptual density warrants it. Allow a complex concept several slides; avoid both walls of copied textbook prose and empty slogan slides. Vary composition for a reason, not novelty alone.

Prefer native editable text, charts, shapes and diagrams. If a picture would aid learning, reserve a clearly labelled editable frame with intended image/purpose/aspect ratio and reasonable dimensions. Give a teacher-only replacement manifest; the frame must not contain a fabricated asset or displace the explanation. No image-only content slide unless explicitly requested. Keep all essential facts visible before the user supplies images. Speakers' notes supplement rather than hide teaching content.

## Zero-tolerance design checks (user, 2026-10-12)

These defects reached the user after many iterations and are unacceptable. Every one must be checked on EVERY new or edited slide before delivery, by the automated verifier AND by looking at a rendered preview of the slide.

- **Contrast with the background.** No card, cell or pill may use a fill that is the same or nearly the same as the slide background (e.g. light-grey «Concepto» cells on a light-grey slide). Every container must be clearly distinguishable: a different fill, or a visible border.
- **Text always fits its container.** No word may break across lines inside a pill, chip, badge or cell (e.g. «Mied/o»). Size the container from the measured text width with the real font and insets, and keep the same padding on every sibling.
- **Equalizing siblings: the container grows, the text keeps its spacing (creator, 2026-10-12).** To give sibling cards the same height or width, enlarge the container; the content keeps the same margins and the same spacing between items in every sibling, so the shorter one has spare space at the end. This is the general preference for coherence. Spreading content to fill a card is an exception that may suit a specific case: decide by analysis and explain it.
- **Siblings are identical.** Cards that present parallel points (2, 3, 4… items of one idea) always have the same width and height, the same internal layout (badge or icon position, title baseline, body start) and the same alignment. A shorter text never makes a shorter card, and a longer text never pushes a different layout.
- **Centered means centered.** Numbers inside badges and icons inside circles are centered horizontally and vertically: the inner element's box shares its center with the container, text uses zero insets with center and middle anchors, and icon glyphs are centered by their visible bounds, not by their file canvas.
- **Icons have quality and one family.** Use vector icons (SVG or native shapes) from a single icon set, with the same stroke weight and the same visible size inside identical containers. Never use a pixelated raster icon, and never mix weights or sizes within a group.
- **Every acronym is explained.** The first time an acronym appears in the deck (NIST, ISO/IEC, AAA, SHA-256, UPS, VPN, MFA, IDS/IPS, DDoS, SMS, CISA…), the slide says what it is in plain words, e.g. «el NIST (Instituto Nacional de Estándares y Tecnología de Estados Unidos)». The teacher must never have to guess.
- **Photos match the slide's title.** Look at every photo before using it. It must clearly show the subject of the title (e.g. theme 13, security management frameworks: people checking security controls or servers, not a social-media calendar). Avoid visible text in another language. Write one line in the credits file explaining why the photo fits.
- **Examples are explainable at first sight.** A teacher must be able to explain a diagram from what the slide shows. Label every input, operation and output, use the same label on every parallel arrow, and avoid ambiguous words (e.g. «Nota: 85» can read as a grade; say what the data is and what changed).
- **Diverse contexts.** Do not set every example in a school. Be creative and vary settings so students see that knowledge applies everywhere, preferring everyday situations they can understand without much explanation; settings the user once listed (bank, zoo, amusement park…) are only illustrations, not a closed list. **Authorities make sense:** when a case names an authority or role (ministry, principal, coordinator, counsellor, teacher, bank, company area…), it must be the one that really has that responsibility; never insert an institution just because of the setting (e.g. do not add the MEP to every school case). See [shared documents](../../luffy/references/shared-documents.md).

## Rules from the complete unit review (creator, 2026-10-20)

Each point below was sent back by the creator; `scripts/pptx_checks.py` checks the ones marked (checked), the rest are looked at on the rendered previews before delivery.

- **Each deck is unique and distinctive («es OBLIGACIÓN que cada PPT sea única y distintiva»).** Never repeat the same closing element (e.g. a full-width dark card at the foot) on slide after slide or from one deck to the next (checked: the same full-width bar at the foot on more than a quarter of the content slides fails). Vary shapes, layouts and compositions inside the design system.
- **No resource repeats on consecutive slides (creator, 2026-11-01; checked):** a slide never uses the same resources as the slide before or the slide after: cards, chips, an image, a table, a timeline or any other element. Text is the exception: it may appear on every slide.
- **Several card types, chosen per content (creator, 2026-11-01; checked):** define 3–4 card types in the design system (e.g. inverted colours, dashed border only, a tone of the palette, a plain outline) and use them where they fit best, never the same card design twice in a row, rotating among the designs so they do not repeat; plan slides that change the rhythm (a full-bleed image, a big figure, a quote) and dark contrasting slides between light ones. A flat deck with one card type repeated is rejected.
- **No plain, empty-looking slides:** a slide with only text on a flat background needs an image or supporting shapes that carry meaning.
- **Emphasis is never bigger than the title (checked):** a highlighted sentence keeps a size at or below the title's; it is emphasised with a shape or element (a band, a frame, a marker), never with a larger font.
- **Tables, without abuse (creator, 2026-11-01):** a table only when it is the best way to show the information and its content is short; a table full of text looks loaded.
- **Tables (checked):** every body row has the same height: shorten the text that wraps to two lines, or give all rows the height of the tallest with the text vertically centred.
- **No stray decorative dots (checked):** a dot, LED or marker appears on every sibling or on none; never a lone dot at the end of one table row.
- **An image and a single card side by side have the same height and top (checked).**
- **Section number centred (checked):** the theme number on a section slide is centred by its visible glyph in its frame, vertically and horizontally (digits have no descender, so a centred text line leaves the glyph high: move it down by the measured offset).

## Figures the exam can reuse (creator, 2026-10-12)

- Use a diagram or figure (icons and shapes) only when it truly supports the knowledge: it explains it best, reinforces it or makes it understandable. Never add figures just to have exam material; decide by analysis. When such a figure exists, the exam's identification items can reuse it (a similar redrawn image in the Word exam keeps the MEP rule that the figure must resemble one seen in class).

## 4. Visual craft

- The chosen design system (palette, typography, materials, motifs) governs the deck; the proposal's template slides are examples, NOT a closed set. Design each slide for its idea: create as many different compositions as the content needs, as long as they belong to the design system.
- Every visual element must carry meaning. No device mockup (phone, watch, tablet) unless the content is literally about that device or app; no decorative gimmicks (e.g. a barcode under a table); no chart unless real, meaningful figures explain the point better than words.
- Highlight only with a reason (the key definition, the answer, the conclusion). Never highlight the last bullet or any item by default.
- Lines and connectors always sit BEHIND the nodes they join (timeline rails, flow links, network edges): no line may cross over a dot, icon or card in any build state. When a rail grows stage by stage, add all its segments to the slide before the stage groups (lowest z-order) and animate each segment together with its stage, instead of putting each segment inside its stage group (later groups would paint over earlier dots).

## 6. Fixed standard for cover, section and closing slides

- **Cover (creator, 2026-10-20; checked):** only the unit of study (the literal unit title) and the teacher's name. Never «Especialidad», «Nivel», «Subárea» or the school year.
- **Closing slide (creator, 2026-10-20; checked):** only «Muchas gracias» and the teacher's name; no unit title, labels or decorative status texts.
- Creative layouts apply to content slides only. Cover, section-title and closing slides use ONE consistent layout across the whole deck (same image position, orientation and size, same title/subtitle placement). Never vary them per section.
- Every section slide carries the theme's consecutive number, starting at 1 for the first theme (e.g. a large «1» … «5»), in the same position on all section slides.
- Text inside pills, badges, labels and cards is vertically and horizontally centered in its container; never leave text hugging one edge of a large container. When a card holds a big number plus a short text, center both vertically as a group. Verify it programmatically (every text box inside a card, pill or badge has middle vertical anchor and the card is sized to its content) and visually on every preview; the parent must inspect all previews before delivery, because automated checks missed top-hugging text once.
- Labels, pills and badges stay fully inside their container AND inside its inner border or inset, with uniform clearance; their own text is vertically and horizontally centered. Numbers and glyphs inside number tiles (e.g. the section number) are optically centered in both axes; check the glyph bounds, not only the text box.
- **Up to three items, in the text (creator, 2026-10-26 and 2026-11-01; checked):** three items or fewer may stay in the sentence. More than three never stay in a sentence: they take another form the designer chooses for the slide (chips, cards or another resource of the design system) that shares the slide with the rest, without filling a whole slide.
- **Emphasis in the text (creator, 2026-11-01):** any word, phrase or part of a text that is truly key may go in bold or with a highlighter (colour behind the words); the three items of a sentence go in bold only if they are that vital. Bold and highlighter are a complement, used only when it is really warranted, never competing with the slide's other forms of emphasis and never overloading the deck: it is a matter of judgement, and overuse is corrected. The highlighter uses only colours from the design system's palette; Office's default highlight colours (yellow, cyan, magenta and the rest) are forbidden (checked).
- **Italics, short (creator, 2026-11-01; checked):** italic text is at most one line, or sets a title or subtitle apart; never a paragraph of two or more lines in italics, because it does not read well on a slide.
- **Chip rows (creator, 2026-10-26):** a row of chips spans the full width of its container, with the chips spread evenly; two rows are balanced (the same number, or centred), never one orphan chip; a label («Otros factores:») goes as text before the row, never inline with the chips. Chips are one resource among many (vary the shape, the fill, outline only, or use another component), and the same chip style never repeats on consecutive slides.
- **Chip candidates rotate (creator, 2026-11-01; checked):** content that could go in chips is shown in at least 3 different ways: after a slide with chips, the next two chip candidates take another element or component, and chips return only after that (e.g. chips on slide 2; the candidates on slides 5 and 7 take other forms). The design system defines 3 different chip designs, so chips that return never repeat the design used last. Cards and tables may be used more often than chips.
- Inner margins are uniform: text inside any box, dashed frame, card or panel has equal top and bottom padding (and equal left and right padding), the same values throughout the deck.
- A large standalone figure is centered on the number itself; a unit such as «%» sits beside it at a smaller size without shifting the number off center. Supporting labels are distributed evenly around or across the figure to keep the container balanced, never all crammed below it.
- Sibling cards in a row (same role, side by side) share one alignment: their titles start at the same height and their padding is identical, even when their texts differ in length; prefer a common top alignment for the content block over per-card vertical centering in that case. Single cards and pills keep vertical centering.
- Never reuse the same photo on two slides, and never reuse a section image elsewhere in the deck.

## 7. Numbers, units and chart labels

- Attach the percent sign to the value with no space and at a smaller scale than the number when the number is a display figure: «20%», never «20 %» with a gap (creator: «94%», never «94 %», in every document). Apply it everywhere in the deck.
- A large standalone figure (e.g. a reading on a device screen) is perfectly centered in its container while it is the only content; supporting labels appear below it later.
- Chart tags and captions say what the chart represents (e.g. «Nivel del tanque durante el día», «Consumo por hora»), not «Datos ilustrativos»; the fictional nature is already obvious in a teaching example.
- Native charts do not inherit the deck fonts: explicitly set axes, tick labels, titles, data labels and legend to the deck's body font, and set the theme's major/minor fonts to the deck fonts so nothing falls back to Calibri or Aptos. Verify in the PowerPoint export.
- Set the proofing language of every text run to Spanish (es-CR) so PowerPoint does not underline correct words; never style plain text as a hyperlink.

## 8. Image quality

- **Modern and beautiful, always (creator, 2026-10-20):** people and homes look western, modern and upper-middle-class (white, Black or Latino people), in bright, tidy, current settings. Never an old living room, an old house, worn furniture or dated equipment, and never a pixelated or low-quality image (checked: an image with fewer than 1.5 pixels per design pixel looks blurry on a 1920-pixel projector).
- **The image shows what the slide says:** look at each candidate against the slide's text before placing it; a blueprint is not a network diagram, and a laptop does not illustrate a slide about something else. If no free image shows the content, leave a labelled replaceable frame.

- Use free-licensed images that look professional: bright, well lit, sharp, well composed, clean. No dark, blurry, shadowy or amateur snapshots unless the content specifically requires darkness.
- Show attractive contexts: tidy, modern, middle-to-upper-class homes, schools and workplaces, unless the topic explicitly deals with situations that call for something else. Never use images of deterioration, poverty, neglect or visually unpleasant places.
- Color temperature must match the deck palette: for a cool, neutral system, avoid warm, yellowish, sepia or vintage-looking photos; if a good photo is slightly off, color-correct it (white balance, saturation) so it does not clash.
- People photos must agree with the slide text (e.g. a grandmother who «does not use a phone» is never shown holding one) and look natural and pleasant: clean setting, calm everyday activity, no awkward poses or busy textures that pull attention from the person.
- The image must make its point instantly to a student; if it needs explanation (an unrecognizable sensor close-up, a cluttered breadboard), replace it.
- Prefer curated quality collections (e.g. Wikimedia Commons Quality/Featured images, Openverse with high-resolution filters, Unsplash/Pexels when accessible without accounts). Inspect every candidate visually before placing it; if none meets this bar, leave a labelled replaceable frame instead of a weak photo.
