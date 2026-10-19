# profe-nakama design system

The identity of profe-nakama, chosen by the creator on 2026-10-18. It is a manga page: ink on white paper, panels outlined in ink, grey tones. The three colours of Luffy's outfit each do one job. One Piece is the background in ideas, never copied artwork.

Used today by the benchmarks dashboard (`tools/benchmark_report.py` → `benchmarks/report.html`). Any future page of profe-nakama (README art, docs, a site) follows it.

## Logo: «la fruta del saber»

The teacher's apple, drawn as a Devil Fruit with its spirals, with a red leaf. File: `brand/fruta-del-saber.svg`.

- The colours are tokens. `--mark-ink` sets the apple and the stem, and `--mark-paper` sets the spirals. Swap the two on dark grounds. The leaf is always `#d62b1f`.
- Minimum size is 20 px. The spirals are drawn from a formula: twelve curls on four rows, with the same margin top and bottom. Regenerate them instead of editing points by hand.
- Wordmark: «profe-nakama» in lower case, Dela Gothic One, set beside the apple.
- Never use skulls, compasses, Poneglyphs, the straw hat or any Jolly Roger. The creator rejected all of them.

## Colour

The base is black, white and greys, and colour only helps someone decide. The three accents come from Luffy's outfit.

| Role | Light | Dark | Use |
| --- | --- | --- | --- |
| Paper | `#fbfbf9` | `#121212` | page ground |
| Panel | `#ffffff` | `#1a1a1a` | cards and tables |
| Ink | `#141414` | `#f2f2ee` | text, panel outlines, the current version's point |
| Ink 2 / Ink 3 | `#4f4f4c` / `#8a8a86` | `#b9b9b3` / `#85857f` | secondary text, notes |
| Tone / Tone 2 | `#cfcfcb` / `#ececE8` | `#3b3b38` / `#262624` | bar tracks, minor fills, chart shades |
| Red (vest) | `#d62b1f` | `#ff6b5e` | worse, needs attention: a measure that got worse, repeated work, errors |
| Blue (shorts) | `#2f5bb7` | `#7ea2ff` | better: what improved, or a positive highlight. Use it sparingly |
| Yellow (sash) | `#f6c945` | `#f6c945` | a highlighter only: the key sentence, the best value in a table, focus rings, the «new text» segment |

Rules:
- Never give each skill a colour, and never use blue as the brand colour.
- Better and worse also carry words and arrows («▼ 12 % mejor»), never colour alone.
- Inside a chart, grey shades rank values. Ink marks the largest share or the current version.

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
| Trabajo repetido | ¿Repite trabajo? | two arrows going round: effort spent twice |
| Errores | ¿Se tropieza? | a warning triangle cracked by a bolt: failures |
| A la primera | ¿Sale a la primera? | a star with a tick: success and perfection |

## Charts

Pick the chart for the data, not for the identity.
- **One version on its own** (home): a donut for shares, horizontal bars for time per skill, a hatched meter for re-read against new text, and a table for the crew. No other version appears in these charts.
- **Versions over time** (Comparar versiones): line charts, one per measure, for the last five comparable versions. A segment is blue where it improved, red where it got worse and grey where it stayed the same. The current version is the large ink point, and the values sit on the points. Each chart ends with one sentence saying what changed. A table holds every number, with the best value of each measure highlighted in yellow.
- Never invent versions. With a single measured version, the comparison view says so and shows nothing made up.

## Voice

Plain Spanish for a teacher who does not program. Each figure says what it measures, whether more or less is better, and against which version it is compared. Estimates are labelled as estimates.
