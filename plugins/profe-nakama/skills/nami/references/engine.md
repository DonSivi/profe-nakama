Block: Building the deck — read when the design is chosen and the first learning outcome's content is approved. Owned by nami.

# Building the deck with the plugin engine

Every deck is a unique product (creator, 2026-10-16; spec S12): the plugin ships a generic engine, and each job composes its own slides for the design system the teacher chose. Never copy another job's design or slide builders; IdT is history, not a template.

All paths are relative to `${CLAUDE_PLUGIN_ROOT}/scripts/`; run each script, the job's deck script included, through the launcher: `. "${CLAUDE_PLUGIN_ROOT}/scripts/launcher/pn.cmd" "${CLAUDE_PLUGIN_DATA}" <script.py or its full path> …`.

| Tool | What it does |
| --- | --- |
| `pptx_engine.py` | Shapes, lines, text that measures and fits with the deck's real fonts, photos cropped to their frame, slides, titles, build steps and the timing XML |
| `presentation_pptx.py` | `build(...)`: builds the deck, checks steps and clicks per slide, sets Spanish, embeds the fonts, stamps the version, writes the image credits |
| `pptx_merge.py` | `add(...)`: adds the next learning outcome's slides to the deck the teacher already edited, keeping their slides byte for byte |
| `free_images.py` | Free photos (Openverse free banks by default, Unsplash with the teacher's key, Wikimedia Commons, direct links) into the job's image folder, with `index.json` for the credits |
| `pptx_icons.py` | One vector icon set per deck (SVG with PNG fallback; needs `rsvg-convert`) |
| `preview.py` | Renders slides to images for the mandatory visual review |
| `pptx_checks.py` | Text that does not fit, overlaps, minimum sizes, centring, out-of-scope terms, motion and embedded fonts; cover and «Muchas gracias» contents, section-number centring, table row heights, stray dots, image and card heights, image resolution, text bigger than the title, a repeated closing bar and slides per theme (quality round, 2026-10-20) |
| `content_checks.py` | Geographic names, AI-pattern example names, «X no es Y» titles, «94 %», Markdown marks |

## The job's deck script

Write it in the topic's hidden folder, `~/.profe-nakama/topics/<Tema>/presentation/`, as three parts. The launcher runs it with that folder as its working folder and the plugin's modules importable, in a cage: it may write only inside the topic's hidden folder (`drafts/`, `presentation/` and the other work folders), never starts another program, and is stopped with a message at the first write outside; delivering stays `deliver.py`'s job, run through the launcher on its own.

1. **Design** (`diseno.py`): the chosen system as tokens and the design's own pieces.
   - `pptx_engine.use_design(fonts_dir=<fonts>, title_font=…, title_bold_font=…, body_font=…, body_bold_font=…, ink=…, soft_ink=…, accent=…, background=<base background>, inverted={"background": …, "ink": …, "soft_ink": …}, photo_frame=<fill>, light=…, palette=[<the system's other colours>], images=<image folder>, alt={…}, pending={…})`.
   - `content_size`: the content text size of the system (22, or 20 for a larger or sturdier typeface); `body(...)` takes it, so every slide uses the same. A less important note is a shape named «Nota…».
   - The base background: a colour, a gradient `("l", angle, stops)` / `("r", stops)`, noise `("n", <base>, amount 0–1[, where])`, blur `("d", <base>, [(x, y, radius, colour, opacity)…], blur px)` or the design's own image `("i", <file>)` for textures and shapes. Blurred stains with a shape of their own: `("f", <base>, [(x, y, radius, colour, opacity 0–1, blur px, seed)…])`, an irregular outline about `radius` px from its centre to its edge (twice that across) whose edge wanders with the seed, a whole number (the same number always gives the same stain); a small blur keeps the outline visible (a large one turns it into a radial gradient), and two or three stains with different blurs make one stain with a sharper core. The base of noise and blur is any other background, so they mix (noise over a blur over a gradient); `where` limits the grain with a ramp of strengths 0–1, e.g. `("l", 0, [(0, 0), (100, 1)])` from clean to grainy, or `("r", [(0, 1), (60, 0)], (20000, 30000, 20000, 30000))` a grainy zone. Noise, blur and images are drawn once and shared by every slide.
   - `backgrounds`: the background by kind of slide, `{"portada", "seccion", "contenido", "despedida"}`, each a background or a list the slides of that kind take in turns: the same resource placed and shaped differently, so the deck is not flat (creator, 2026-12-02); `inverted` may carry its own `backgrounds`.
   - `inverted`: its background may use another resource than the base; inverting turns a dark main tone light, or a light one dark.
   - The inverted fields: the design fields an inverted slide changes (at least `background`, plus the text colours); the engine swaps them while that slide is built.
   - A highlighted word: `R(text, size, …, highlight=<a palette colour>)`; any other colour stops the build.
   - Plus the design's own components (cards, labels, frames, motifs), built with the engine's primitives.
   - Centring on the visible letters: `numbered_disc(shapes, cx, cy, n, d, size, fill, color)`, `center_ink(text box)` for a label in its chip, `align_marker(marker, text box)` and `first_line_middle(text box)` for markers beside a text.
   - The arrows of a cycle: `cycle_arrows(shapes, boxes)` (boxes in cycle order; same length and gap, behind the boxes).
   - A timeline: `timeline(shapes, events, x, y, w)`, with `events` as `[{"fecha", "etiqueta"}]` in time order (horizontal, its rail behind the dots; returns one `(segment, dot, date, label)` per event for the builds). It refuses events that do not fit and says how many do.
   - Optionally `color_fix` for photos, and `pending_frame` for the design's own pending frame: it draws the clickable part with `picture_slot(sl, key, x, y, w, h, desc, geom=<the design's outline>, adj=…, line=<the design's frame, or none>)`, never a shape with a text, and may add decoration around it. The default image is «Tinta» on a light slide and «Papel» on a dark one, chosen by the engine.
2. **Content** (`contenido.py`): the approved storyboard as a list of slides: `{"key", "tipo" ("portada"|"seccion"|"contenido"|"despedida"), "titulo", "clics", optional "auto", "builds", and the fields its builder reads}`. A content slide also names its learning outcome in "ra" (its number), `"fondo": "invertido"` when it takes the inverted background, and lists its resources in "recursos" (text aside), e.g. `["tarjetas:invertida", "imagen"]`: cards and chips name their design, «candidato» marks content that could have gone in chips; the build stops without them and the checks compare them slide by slide, and report an outcome without an image slide or an inverted background. Text is transcribed from the approved proposal without changing words.
3. **Builders** (`diapositivas/`, one file per slide; creator, nota 68): `diapositivas/<key>.py` defines `build(sl, c)` for the slide with that key, and the deck script loads them all with `presentation_pptx.slide_builders("<hidden>/presentation/diapositivas")`. A file starting with «_» is a helper, never a slide; the design's pieces stay in `diseno.py`, imported by name, so every slide shares one design. Each builder composes its slide for its idea (rules in [diseño de diapositivas](slide-design.md)), sets the title with `sl.title(...)`, and lists the build steps in reading order with `sl.click(...)` (a click group) or `sl.then(...)` (an explanation that follows automatically). Name the effect when it matters, e.g. `kind="zoom"` for a key figure or `kind="float-up"` for an arriving step; the default is a fade. A deck made before this rule keeps its single `diapositivas.py` and is never split. The slide code designs freely but never checks by itself: no `assert`, `raise` or exit, no margin, cap or size limit of its own; the build refuses it (way out owncheck), because what is wrong is decided only by the plugin's checks (creator, nota 59).

### Conventions the checks rely on

- A shape whose name starts with «~» is deliberate decoration: it is skipped in overlap and centring checks.
- The title shape is named «Título…».
- Photos are «Foto: <key>» groups (the engine names them).
- Every shape on a slide ends up animated: `finalize` attaches unlisted shapes to their step, so nothing simply sits there.

## Learning outcome by learning outcome

1. **First outcome:** `build(slides, builders, "<hidden>/drafts/<Unit title>.pptx", families=[(typeface, regular file, bold file)…], fonts_dir=…, title_font=…, body_font=…, index_path=<images>/index.json, credits=<hidden>/presentacion/image-credits.md)`.
2. **Before showing it:**
   - render every slide with `preview.py` into `<hidden>/previews/` (on a fix, only the changed slides, below) and look at each one (kuma removes the previews after the approval);
   - deliver through the [delivery gate](../../luffy/references/workflow.md): `scripts/deliver.py "<hidden>/drafts/<Unit title>.pptx" "<material folder>/presentaciones/<Unit title>.pptx" --kind presentacion --fonts <fonts> --out-of-scope "<terms the unit does not teach>" --images <images>/index.json`. It runs every deck check (`pptx_checks.py`), the content and the language checks, and copies the deck only on «APROBADO»; the generators cannot write into the material folder;
   - on «NO APROBADO», fix and rebuild the draft. Each finding comes with its way out («salida «<id>» (way-outs.md): …»): what the control wants is there, never the plugin's code, which is never read to understand a check (nota 43). **The checks are a gate, not advice (creator, 2026-10-26):** three attempts at most, the third with the way out of each failure applied to the draft and `--last-attempt` (the gate refuses a third attempt on an unchanged draft, nota 42) (luffy workflow «Delivery gate»); the teacher never hears of a failure.
   - **A fix to some slides (creator, nota 68: «algo que no es crear, sino corregir, que no es todo, sino específico»):** read `contenido.py` first, the whole deck in order (titles, clicks, outcome, background and resources of every slide), so the fix fits the slides around it; change only the storyboard entries and the slide files the teacher's words touch; rebuild the whole draft, then check only the changed slides with their neighbours, `pptx_checks.py "<hidden>/drafts/<Unit title>.pptx" --fonts <fonts> --slides <numbers, e.g. 7,8>`, and fix what it reports before the delivery gate, which checks the whole deck as always. Preview only those slides, `preview.py "<hidden>/drafts/<Unit title>.pptx" "<hidden>/previews" --fonts <fonts> --slides <the same numbers>`, and look at each image once: every image read stays in the context for the rest of the work (nota 43).
3. **Next outcomes:** the teacher may have edited the deck in PowerPoint (photos, quiz slides). Never rebuild it. Use `add(<teacher's deck>, "<hidden>/drafts/<Unit title>.pptx", <this outcome's slides>, builders)`. It keeps every existing slide byte for byte, adds only the new ones, and leaves the teacher's file untouched. Then the same gate with `--replace`: `deliver.py` backs up the teacher's file and replaces it only on «APROBADO».
4. Keep the credits list in step with the images actually used.

## Images and icons

- **Photos:** a second stage with its own subagent and rules, [imágenes](images.md). The deck stage leaves a pending frame per planned image (`picture_slot`: the default image, with its animation step) and writes the handoff with `presentation_pptx.write_pending`.
- **Icons:** the design system's set and style, `pptx_icons.use_icon_set(<set>, <style>)` before drawing them; names by word with `pptx_icons.py find <set> <style> <word>…` (English names). Each icon is fetched once into the shared folder `~/.profe-nakama/icons/`; the deck checks report icons of more than one set. Decks made before the fixed sets keep `use_icons(<folder>)`.
