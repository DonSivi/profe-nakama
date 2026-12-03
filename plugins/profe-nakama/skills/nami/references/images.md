# Images: the second stage

The deck's photos come last, in their own stage, with a new subagent that reads only this file (creator, 2026-10-26: «son 2 etapas, la presentación 1, las imágenes 2»). Every script path is relative to `${CLAUDE_PLUGIN_ROOT}/scripts/`; run each one through the launcher: `. "${CLAUDE_PLUGIN_ROOT}/scripts/launcher/pn.cmd" "${CLAUDE_PLUGIN_DATA}" <script>.py …`.

## Two stages

1. **The deck, without searching for photos:** the storyboard plans each image (slide, what it shows and why, its category) and the build leaves a pending frame (`pptx_engine.picture_slot`): profe-nakama's default image in the frame's own shape, with its animation step and the description as alternative text (`D.pending`); the teacher replaces it with «Cambiar imagen › Desde un archivo» and keeps the place, shape and animation (creator, 2026-11-04). Every build with `deck_job.run` writes the handoff, `<hidden>/presentacion/pending-images.json`, with what to look for from the design's `pending` (a deck made before `deck_job` writes it with `presentation_pptx.write_pending(deck, "<hidden>/presentacion/pending-images.json", pending)`). Once the outcome's slides pass their gate, the teacher gets the N8 approval text ([contenido y aprobación](content-and-approval.md) step 3: «Las diapositivas del RA <n> están listas, todavía sin las fotos: …»).
2. **The images, in a new subagent, only after the teacher's «Sí, comenzar»** to «¿Comenzamos a agregar las fotos del RA <n>?» (creator, inventory N8; [contenido y aprobación](content-and-approval.md) step 4): never before, never on «Más tarde». The subagent receives only: the handoff file, the teacher's deck, the image folder and the job's deck script. Never the history of earlier rounds, never the rest of nami's rules.

## Searching

- **One search per image, with the tool:** `free_images.py search <key> "<what to look for>" <image folder>`. It uses the first available bank (Unsplash only with the teacher's key, then Openverse, then Wikimedia Commons) and saves a numbered contact sheet. Look at the sheet once and choose by number; download with the bank's command (`unsplash-download`, `openverse-download`, or `commons` with the chosen file name) and its category: `--category hombre|mujer|grupo|sin-personas` (who the photo shows). Never open candidates one by one, never search outside `free_images.py`.
- **At most 2 searches per image** (the tool refuses a third). With nothing suitable after that, the frame stays pending with its description.
- **A failing bank:** the search exits 3 and names the next bank: search that one, without telling the teacher; when every bank fails, the frame keeps its default image and the creator gets a notice (luffy workflow «Tools that fail»).
- **Unsplash only with the teacher's key** (creator, 2026-10-26), never by direct link: the tool refuses unsplash.com links.

## Choosing

- **Region (creator, 2026-11-01):** places and scenes of America (Latin America, the United States, Canada) and Europe; never scenes, places or contexts that show Asia, Africa or the Middle East. Chosen with the same criterion chopper reviews them with (chopper SKILL.md, «Images (deck)»; creator, nota 127): modern and beautiful, with western, upper-middle-class people and homes, bright and current, sharp, and showing what the slide's text says.
- **Balance (creator, 2026-10-26):** across the deck, the images are shared evenly among men, women, groups and scenes or objects without people, never loading one category; at most 2 photos in a row of the same category, never 3 (creator, 2026-11-01; checked); every image fits its slide.
- **No visible tattoos (creator, 2026-10-26):** avoid photos of people with visible tattoos.
- **The image shows what the slide says:** look at each candidate against the slide's text; a blueprint is not a network diagram, and a laptop does not illustrate a slide about something else. People agree with the text (a grandmother who «does not use a phone» never holds one) and look natural: clean setting, calm everyday activity, no awkward poses or busy textures.
- **Modern and beautiful (creator, 2026-10-20):** bright, tidy, current homes, schools and workplaces; never an old living room, worn furniture, dated equipment, deterioration, poverty or neglect, unless the topic deals with them. Well lit, sharp and well composed; no dark, blurry or amateur snapshots.
- **The meaning, never the literal word (creator, 2026-10-26):** before searching, write what the concept means in this topic and search by that meaning («mercado» as a concept is not a fruit market).
- **Instantly clear:** a student gets the point at a glance; an image that needs explaining (an unrecognizable close-up, a cluttered bench) is replaced.
- **Colour temperature matches the palette:** a warm or vintage photo in a cool system is corrected (white balance, saturation) or replaced.
- **Never pixelated (checked):** a full-slide photo needs a source of 1920 px or more; the deck checks report a photo with fewer than 1.5 pixels per design pixel, or one enlarged from a smaller one.

## Content pictures

- **Mark a picture as content only when it teaches the subject** (creator, 2026-11-24): a picture whose parts the students must learn to recognize, such as the components of a device or the organs of a body system, goes in with `photo(…, content=True)`; the mark stays when the teacher changes the image. A decorative picture, one that only sets the mood of a slide, never carries it. The exam takes its identification pictures only from pictures with this mark.

## Placing

1. The download commands leave each photo in the image folder as `<key>.jpg`, with its credit in `index.json`.
2. The job's deck script (`presentation/armar.py`, [motor](engine.md)) rebuilds only the slides of this outcome still waiting: add `teacher="<teacher's deck>", outcome=<n>, redo=sorted(pptx_merge.pending_keys("<teacher's deck>", [c for c, ra in zip(contenido.SLIDES, deck_job.outcomes(contenido.SLIDES)) if ra == <n>]))` to its `deck_job.run(…)` call (`import contenido, pptx_merge` at its top; `deck_job.outcomes` gives each slide its outcome, the section slide included, which carries no «ra» of its own). Every other slide, and every slide the teacher already changed, stays byte for byte; the run also writes the handoff again, with the frames still pending.
3. The same delivery gate as the deck, with the photos' balance: `deliver.py <draft> <teacher's deck> --kind presentacion --fonts … --images <image folder>/index.json --replace`; it backs up the teacher's file and replaces it only on «APROBADO».
4. Step 2's run rewrites the credits (every photo of the whole deck, the earlier outcomes' included) and the handoff (the frames still pending); report: images placed, and each frame left pending with its reason.
