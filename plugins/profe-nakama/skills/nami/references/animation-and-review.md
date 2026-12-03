Block: Animation and final review — read while building slides and before delivering them. Owned by nami.

# Animation and final review

## 5. Animation of objects

- Slide transitions are not enough. EVERY element on a slide is animated (text, images, shapes, connector lines, timeline bars, table rows, badges); nothing may simply be there, and nothing enters out of logical reading order. Use subtle fade or wipe; no flying effects.
- **Content slides:** the title AND the first text block enter automatically on slide entry (title "with/after previous", then the first block "after previous"), so the teacher never needs a click just to see the opening explanation. The remaining elements enter one by one on click, in teaching order.
- An image never enters alone with the title as the opening state; it enters with or after a text, unless the image itself is the object being explained, and even then a text accompanies it.
- **Sequences (timelines, flows, steps, card rows):** the first element enters automatically together with its text and every part that belongs to it (e.g. the timeline bar or connector leading to it); each following element, with its own connector or bar segment, enters on click.
- **Columns (a heading with items under it):** each column's heading enters automatically together with its first item, each on its own; the column's next items enter one after another, each on its own, automatically or on click as the case asks. The next column's heading enters on click (creator, 2026-11-01).
- **Tables:** after the title and the intro text, the header row and the first data row enter automatically (never the title and intro alone; see «Never leave the title and intro alone»); each further row enters on its own click (creator, 2026-11-02).
- **A dependent table column:** a column whose values depend on the rest of the table (a score that depends on the weight, a total, a conclusion) stays hidden until every other column is complete, with all its rows; then it enters value by value: its heading together with the first value, and one value per click (creator, 2026-11-01).
- **Section, cover and closing slides:** all elements animate automatically in sequence (after previous, short delays), with no click required.
- Plan the sequence for every slide in the content proposal (auto part and click part) and verify the `<p:timing>` build list covers every shape on the slide.

### 5a. One element after another, with varied but brief effects

- NEVER bring several elements in at once. Every element enters on its own, one after another, in a sensible order (e.g. title, then text, then chart; the «%» and then each label separately). Within an automatic opening use "after previous" with short delays; within a click group, the first element starts on the click and the rest follow "after previous". All at once looks rough and clumsy.
- Fade is the default, but choose a different effect when an element deserves it and it helps the explanation: a subtle zoom for a key figure, a short wipe or float from below or above for a step that arrives, a grow for a bar or line. Keep effects short (about 0.3–0.6 s), never long, flying or distracting; fluency comes first.

### 5b. Teaching rhythm and harmonious build states

- Design the animation from the teacher's point of view: the slide is a guide that tells the teacher what to explain now and hints at what comes next. Decide the automatic opening and every click group by asking "what will the teacher say at this moment?".
- The opening state is not always just title + first text. Bring in everything that is meaningless apart: if a text refers to a chart, diagram or figure, they enter together (e.g. text + chart); in a comparison, the first side of the comparison can enter with the opening (e.g. title, text and the «Ambigua» card; «Clara» on the next click; the «Plan B» on the following one).
- The click or chain decision follows the one criterion in «Click or chain: one criterion» below.
- Every intermediate state must look composed and balanced, not like an unfinished slide. Plan the final layout so that each partial state fills the space logically (e.g. photo at top, icon sequence in the middle, related text and services at the bottom, each entering in reading order). Avoid states where a lone element floats in empty space.
- An element that only makes sense when the whole is present (a central connector icon, a summary arrow) enters at the end, together with the closing element, never at the start.

## Purposeful motion and honest verification

For a full presentation, plan subtle supported slide transitions at useful section boundaries and grouped click reveals for actual steps, relationships or answer checks. Follow the entry rules in «Animation of objects» above: title and first text block enter automatically, every element is animated in reading order, tables show the header plus the first row automatically after the intro and then one row per click, and section, cover and closing slides animate automatically. Reveal in logical reading order; do not animate every word, add perpetual movement, or use flying text. An explicit no-animation or reduced-motion request overrides this default; provide a static equivalent that remains understandable.

Before generating, inspect the selected PPTX library/renderer and determine which transition and build features it actually supports. A static export or animation notes are not implemented motion. If a supported feature needs a safe, reviewed OOXML operation, validate the resulting package; do not blindly copy upstream injectors. If motion cannot be authored, report it **missing**. If authored but not played in PowerPoint, report playback **unverified**, never “fully animated and tested.” A PDF or contact sheet cannot establish playback. Do not require network services or application-wide automation. Add a scope trace: every slide's required concepts map to manifest rows of the same theme; flag untraceable technical terms.

Check final current bytes, not an earlier render:

1. **Coverage/content:** Compare source hierarchy and essential knowledge against actual visible slide text, examples and editable visual semantics. Inspect image-frame labels and the teacher-only replacement manifest.
2. **Structure:** Read back the PPTX ZIP parts, relationships, media and XML. Distinguish `<p:transition>` slide transitions from `<p:timing>`/build sequences. Check schema where a validator is available; mere tag presence does not establish valid or playable animation.
3. **Visual:** render every final slide with the plugin's preview renderer (see «Visual QA is mandatory») and inspect clipped/overlapping text, margins, contrast, chart readability, image-frame editability and layout variation. A rendered image proves only static appearance.
4. **Playback:** never opened by the agent (creator, 2026-10-16). Mark playback **unverified** in the job tracker; never give the teacher a checklist or any notice about it (creator, nota 10).

Record structural/schema, content, static visual and playback statuses independently. Never pass a blocked gate falsely; any limitation goes only to the job tracker, never to the teacher (luffy rule «delivery»).

### Animation analysis, not one rule (user, 2026-10-12)

- **Click or chain: one criterion (creator, 2026-11-02; replaces every earlier click/chain rule):** every element with a text the teacher reads or explains enters on its own click. Only what has no text of its own to explain is chained (lines, connectors, ornaments, the label of a figure), and always together with the element it belongs to (a ray and its element, a connector and the box it leads to). Example: «Habilidades de quien emprende», six skills with a title and a sentence each, one per click («el docente debe leer cada habilidad, cada texto … si todas cargan de golpe lo marean»).
- **Side notes:** a note or callout enters right after the text it complements, or at the end; never in the middle of a series.
- **An automatic chain is never «all at once»:** each «after previous» in a chain of siblings has a visible delay, so the elements are read one after another.

- **Sibling items appear one by one.** Pills, chips, cards and list items that enumerate parallel ideas each get their own step, in reading order: never several items in one step. A closing banner that sums them up comes after the last item.
- **Explanations follow automatically.** When a text, card or banner explains what is on screen (e.g. the dark banner that gives the meaning of two percentage cards, or the conclusion of a diagram), it appears automatically after the element it explains (After Previous), not behind an extra click; otherwise the teacher may present an element without its meaning. Purely complementary information may wait for a click. Decide this per slide by analysis and record the decision in the storyboard.
- **Never leave the title and intro alone (user, 2026-10-12).** An intro sentence ending in «:» or announcing a table, cards or a diagram needs that element to make sense: the first content block (a table's header plus first row, the first card, the diagram) appears automatically right after the intro. A slide that shows only a title and a sentence while waiting for a click is a defect.
- **Numbers carry their meaning.** A statistic (e.g. 99,9%) always says «of what» on the slide (the percentage of the year in service) before or together with it.
- **The verifier checks (`pptx_checks.py`, blocking):** every visible shape animated (alone or in its animated group); each connector in the same step as the element it leads to (an arrow back to an element already on screen enters with the one it leaves); a visible pause between the elements of an automatic chain; no two sibling boxes with text in one click; no side note in the middle of a series. An explanatory element left behind a click right after the element it explains is flagged for review.

### Visual QA is mandatory (user, 2026-10-12)

- A deck is not delivered until every new or edited slide has been rendered to an image with the plugin's preview renderer and looked at, one by one, against the zero-tolerance checks in [slide design](slide-design.md). Automated checks alone are not enough, and neither is looking alone. Renderer: `scripts/preview.py <deck.pptx> <out_dir> --fonts <job fonts folder> [--slides 12-20] --sheets`; it draws the slides from the PPTX geometry with the deck's real fonts, without opening any application. Visual QA = the plugin's preview renderer + the automated checks. `deck_job.run` ([motor](engine.md)) draws them for you.
- **Look at the sheets first (creator, 2026-12-01; S3):** the thumbnail sheets (`hoja-*.png`, several slides per image, as `run` lists them) are the visual review; open a slide's own image (`diapositiva-NN.png`) only when a sheet shows something wrong there. Every image read stays in the context for the rest of the work.
- Never open or automate PowerPoint (or Word, Keynote, LibreOffice, Quick Look), and never offer it or ask the user for permission to do it (creator, 2026-10-16).
- **Never ask the teacher for a PDF or any technical help (creator, 2026-11-03):** fixes are made with the renderer and the deck checks: «si el usuari le pide corregir cosas, deberá corregirlas sin pedir PDF's ni nada de eso».
- Report honestly what was looked at and what was not.
