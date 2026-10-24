# profe-nakama design system

The identity of profe-nakama, chosen by the creator on 2026-10-18. It is a manga page: ink on white paper, panels outlined in ink, grey tones. The three colours of Luffy's outfit each do one job. One Piece is the background in ideas, never copied artwork.

Used today by the benchmarks dashboard (`tools/benchmark_report.py` → `docs/index.html`, published with GitHub Pages from the going-merry branch). Any future page of profe-nakama (README art, docs, a site) follows it.

## Logo: «la fruta del saber»

The teacher's apple, drawn as a Devil Fruit with its spirals, with a red leaf. File: `brand/fruta-del-saber.svg`.

- The colours are tokens. `--mark-ink` sets the apple and the stem, and `--mark-paper` sets the spirals. The leaf is always `#d62b1f`.
- Minimum size is 20 px. The spirals are drawn from a formula: twelve curls on four rows, with the same margin top and bottom. Regenerate them instead of editing points by hand.
- Wordmark: «profe-nakama» in lower case, Dela Gothic One, set beside the apple.
- Favicon: the same SVG, inlined as a data URI; its colour tokens fall back to ink and paper. The page title is «profe-nakama».
- Never use skulls, compasses, Poneglyphs, the straw hat or any Jolly Roger. The creator rejected all of them.

## Colour

Black, white and greys; one red. Light mode only (creator, 2026-10-18: the dark version and the blue and yellow accents were rejected).

| Role | Value | Use |
| --- | --- | --- |
| Paper | `#fbfbf9` | page ground |
| Panel | `#ffffff` | cards and tables |
| Ink | `#141414` | text, panel outlines, lines; better and worse are written in ink |
| Ink 2 / Ink 3 | `#4f4f4c` / `#8a8a86` | secondary text, notes |
| Tone / Tone 2 | `#cfcfcb` / `#ececE8` | bar tracks, minor fills, chart shades, segments that stayed the same |
| Red | `#d62b1f` | what stands out in a chart, good or bad: the current version's point, the largest share, the key figure in a sentence, the best value in a table, repeated work or errors; the apple's leaf |

Rules:
- Never give each skill a colour; never add blue or yellow accents.
- Better and worse are read in words and arrows, always in ink: the arrow follows the number and the word says whether that is good («▼ Bajó 13%: mejor que la 1.2.0», «▲ Subió 8%: peor»). Red is not «worse»: it marks what stands out (creator, 2026-10-18).
- In charts, grey shades rank values; red marks the one thing that stands out.
- No warning banners on the page: when something shown is an example, it is said outside the page.

## Type

- **Dela Gothic One**: display. Page titles, big figures, the wordmark. The heavy lettering of manga titles.
- **Zen Kaku Gothic New** (400, 500, 700): everything else. Use tabular figures in data.
- Scale: the title is clamp(2.4rem, 6vw, 4.2rem); figures 34 px; section titles 18 px bold; body 16 px; notes 14 px.

## Shapes

- Panels and tiles: square corners, a 2.5 px ink outline and a panel fill, like manga panels.
- Dashed outline: something pending, such as «Sin revisar».
- Hatching (45° ink lines) fills «re-read» or repeated material.
- No soft shadows, no gradients and no rounded pills.

## Meaning per measure

Each measure has its own symbol, drawn as 24 px line icons in ink with a 1.9 stroke:

| Measure | Question | Symbol |
| --- | --- | --- |
| Costo | ¿Cuánto cuesta? | a coin marked like a Berry (฿): money |
| Tiempo | ¿Cuánto tarda? | an hourglass: time |
| Tokens | ¿Cuánto procesa? | a stack of written pages: text processed |
| Trabajo repetido | ¿Repite trabajo? | two arrows going round: a document redone because a validator or the creator rejected it |
| Errores | ¿Se tropieza? | a warning triangle cracked by a bolt: a validator found a badly formatted or rule-breaking document, a script failed, or good work was done again |
| A la primera | ¿Sale a la primera? | a star with a tick: success and perfection |

## Charts

Pick the chart for the data, not for the identity.
- **One version on its own** (home): a donut for shares, horizontal bars for time per skill, a hatched meter for re-read against new text, and a table for the crew. No other version appears in these charts.
- **Versions over time** (Comparar versiones): line charts, one per measure, for the last five comparable versions. The line is ink; the current version is the red point with its value in red, and the values sit on the points. Each chart ends with one sentence saying what changed. A table holds every number: black header with white text, the current version in bold with an arrow against the previous one, and the highest value of each measure in red (the lowest for «A la primera»).
- Never invent versions. With a single measured version, each chart shows its one point as the starting point.
- **Home detail cards:** eight cards in four columns and two rows, one column per subject (money, time, tokens, quality), all the same height; two columns, then one, on narrow screens. Lists show the top five; the rest is in the card's detail. Tokens and money never share a card. Ranking colours: red for the largest, then greys getting lighter.
- **Money key:** a dotted leader line joins each skill to its value; hovering a slice lights its row, and the other way round.
- **Token kinds:** Contexto (the conversation reprocessed on each reply, hatched), Entrada (what is new) and Salida (what the model writes, thinking included).

## Interaction and motion

- **Explanations** live behind an info icon (a 1.9-stroke circled «i») with an ink tooltip, never as exposed text. The tooltip floats above everything and is clamped to the viewport: centred under its icon, pushed in from either edge, and flipped above when there is no room below.
- **Tiles and cards open a detail:** on hover they rise 3 px, their outline thickens by 1.5 px of ink and an open icon appears; Enter or Space opens them too. The detail is a square panel over a blurred backdrop, with a close button, ESC, a focus trap and focus returned to its opener. It repeats the figures in full and ends with a table: the current version first, in red, then the other versions, all at the chosen number of RA.
- **One RA selector** for every screen, from 1 to the largest number of RAs any version measured. The figure for N RAs is the arranque, the first N RAs measured and the cierre (its share when N is fewer than the RAs measured). Beyond the RAs a version measured, each missing RA is its average per RA, said only in a tooltip («estimado (promedio por RA)»). The comparison draws every version at every N, and also compares the average per RA (cost, time, tokens). Changing it counts each number up or down, slides the bars and the donut's slices, and moves the line charts.
- **Alfa and beta:** the automatic measurements before the first stable version are named «Alfa», in every place a version name goes; they are references only, never compared with other versions. The creator's manual run before 1.0.0 is «beta», a measured version compared like any other. Neither appears in the README.
- **One info icon per heading at most:** never two tooltips side by side.
- **Section titles** (18–22 px bold) introduce each block; their intro text uses the lead style (18 px, Ink 2).
- **Tables answer the pointer:** a row gets a tone-2 background and its first cell an ink underline (in the crew table, only the skill's name, never the component under it); key rows inside a detail are focusable and get the same treatment.
- Timing: 150–320 ms, `cubic-bezier(0.23, 1, 0.32, 1)` (never ease-in); entrances only inside the detail (bars grow, the donut turns in). With reduced motion, movement is removed and numbers jump to their value.

## Versions screen

«Versiones» (between Benchmarks and Skills) is a vertical timeline of every version's paragraph from `benchmarks/versions.json`, newest first: a dotted ink line, a square marker per version (the newest filled red, its name in red), the name in Dela Gothic One with the date it was measured, and its paragraph. The same paragraph opens the home under «Versión X.Y.Z», always four lines.

## Skills screen

Luffy's card and «El orden de un trabajo» (its own card and title) share the first row, half and half, at the same height; the other skills follow three to a row, equal height per row (two, then one, on narrow screens). A card shows only what the skill does (one or two lines), who it talks to (icon and name, unboxed, jumping to that card) and its model and effort; the component already shows under the skill's name. The One Piece link and the details open in the skill's detail, with the same modal as the home: the component is its title, and the skill's name is set large in the display face. Icons come from open libraries (Material Design Icons; Chopper's deer from MingCute, both Apache-2.0, noted in `tools/skill_icons.py` only), in paper on an ink square. The component line is red.

**Model and effort:** one line with no box: the model's name in Dela Gothic One, four small dots (the levels up to the active one in ink, the active one in red) and the effort word once («Opus 5.5 ●●○○ esfuerzo medio»). Grey «sin medir» when nothing was measured. No boxes inside the cards. The order of a job uses big Dela Gothic step numbers joined by a dotted line, each with its skills and one line of what happens. A planned skill has a dashed outline and a red «Próximamente» tag.

## Voice

Percentages never carry a space before the sign: «94%». Thousands of tokens are written with K («120 K»), millions with M («2,02 M»). Text never addresses the creator (no «vos», «tu»): it speaks of «el usuario».

Plain Spanish for a teacher who does not program. Each figure says what it measures, whether more or less is better, and against which version it is compared. Estimates are labelled as estimates.
