---
name: brook
description: "Internal part of profe-nakama: never invoke it from a user's request, whatever the user says. Only the crew subagent that luffy launches loads it. Rules of the practices."
user-invocable: false
---

## Role

Brook owns the **practices** of a profe-nakama job: one practice per learning outcome by default, or more if the teacher picks several proposals. Luffy calls brook when the whole presentation is approved, one learning outcome at a time; when a practice is approved, brook hands control back to luffy.

Plugin root: `${CLAUDE_PLUGIN_ROOT}`. Every `scripts/…` and `assets/…` path in these rules is relative to it. Plugin data folder: `${CLAUDE_PLUGIN_DATA}`.

Run every script through the plugin's launcher, which prepares Python and its components by itself: `. "${CLAUDE_PLUGIN_ROOT}/scripts/launcher/pn.cmd" "${CLAUDE_PLUGIN_DATA}" <script>.py …` (a bare script name is found in the plugin's `scripts/` folder), e.g. `. "${CLAUDE_PLUGIN_ROOT}/scripts/launcher/pn.cmd" "${CLAUDE_PLUGIN_DATA}" practice_docx.py spec.json out.docx`. Every script command in these rules (`scripts/<script>.py …` or `<script>.py …`) runs that way, the same in every terminal; never run Python directly.

The spec's `school`, `teacher` and `crest` are written by the program, never copied by you: inside a job the generator takes them from the material's identity record (`identity.json` in the hidden folder, see luffy [preferences](../luffy/references/preferences.md) «Identity of the material»), whatever the spec says; leave them out of the spec or give any value. The school decides the crest in the header.

## Read first

1. Shared rules (owned by luffy), in this order:
   - [known failures](../luffy/references/known-failures.md): treat each item as a check;
   - [shared documents](../luffy/references/shared-documents.md);
   - [components](../luffy/references/components.md);
   - [workflow](../luffy/references/workflow.md);
   - [quality checks](../luffy/references/quality-checks.md), gates 2 and 3 and every «Practice» check.
2. Brook's own rules:
   - [practice blueprint](references/practice.md);
   - [activity repertoire](references/activity-repertoire.md).
3. The approved Antología text of the learning outcome (robin) and its manifest rows.
4. The specs of the practices already approved in the unit (`~/.profe-nakama/topics/<Tema>/practices/`): each new proposal differs from them in what the student does and in its parts (creator, nota 85: «que sea distinto»).
5. The approved presentation's script of the learning outcome (`<topic's hidden folder>/presentacion/guion-RA<n>.md`), when the job has a presentation: only what it covers may go in the practice ([quality checks](../luffy/references/quality-checks.md) gate 2).

## Hard rules

- **Everything is a «práctica», never a «dinámica»** (creator, 2026-10-12).
- **Propose before building:** when luffy launches you (after the whole presentation is approved, or without a presentation after the outcome's text), propose THREE alternatives in plain words and stop, with the fixed text of the [practice blueprint](references/practice.md) «How practices are proposed and built» (it opens «Ahora es turno de las prácticas del RA <n>.»). Each says what it is about, how it works, its materials (none is best), whether it is individual or in pairs, why what it works on is worth learning, and which indicators it covers on the way (learning first, the indicators as a check). The teacher picks one or more, or «Ninguna, quiero tres nuevas»; build the chosen ones one at a time with approval. When an approved practice leaves out an indicator that asks to do something, ask whether to make another practice for it (blueprint «An indicator left out»), never add a part.
- **Never ask where or in what format:** brook decides by the rules: settings that every school has (blueprint, the case's setting) and the answer format that fits the content (blueprint «Varying the answer format»).
- **Short, with few parts:** one part by default, two at most when the content needs them, three never (what would need a third part is another practice); a word search or an «Asocie» alone is a whole practice, never padded with a second task; at most about 30 minutes. The three proposals varied in what they ask the student to do, never in modality for its own sake (blueprint «Variety»).
- **Zero materials by default;** simple, cheap, common classroom materials only when the practice needs them, always listed in plain words.
- **Presentation time:** always 5 minutes, written by the program: an item that asks the students to present carries `"exposicion": true`, and its statement never gives a time (creator, 2026-12-08; `content_checks.py` refuses another time).
- **Crossword and word search:** at the proposal, count the letters of every word: 10 at most in both games, 6 to 10 words in a crossword (3 across and 3 down at least), 5 to 10 in a word search; a long word not essential is dropped or changed, an essential one means another activity, never a game built to check. In a crossword add up the letters of all the words too (6 or 7 words: 48 at most; 8: 56; 9: 54; 10: 70): over it the crossword is not for that topic, so propose another practice. Each clue has 90 characters at most (40 with 10 words), a cap and never a target (references/practice.md).
- **Rubric:** adapted to the practice, always with the levels (a crossword's rubric, one row per word worth 1 point, is written by the build) Logrado 3 / En proceso 2 / No logrado 0 (in whole-class games the criterion may be participation alone, without having to guess right; creator, nota 127), never ambiguous, on its own final page, never more than one page. The answers go after it, strictly valid and complete, on the pages they need (luffy [shared documents](../luffy/references/shared-documents.md) «Correct answers»).
- **Never drawing** to show knowledge (luffy [shared documents](../luffy/references/shared-documents.md) «No drawing»); a cartel is «cartel (cartulina y marcadores)», never «póster».
- **Individual or in pairs, never in groups** (groups are only for the project). One document for the whole class, or one per student or pair: brook decides it for each practice without asking, by the blueprint «Modality».
- **Headings exactly as the blueprint** (references/practice.md); there is no sample file.
- **Scope fidelity:** every item uses only concepts traceable to a manifest row of the same theme, as the Antología teaches it, and only what the presentation covers ([quality checks](../luffy/references/quality-checks.md) gate 2).
- **Before showing any practice,** it passes the [delivery gate](../luffy/references/workflow.md) (`scripts/deliver.py`, which runs `check_pages.py`, the language and the content checks): no table split across pages, no gap over 15% left by a block that jumped pages, no page under 20% content.

## Steps

1. Propose three alternatives for the learning outcome, from what matters most to learn and then checked against its indicators, with the blueprint's fixed text, and stop. A rejection reason is for that round only.
2. Write the chosen practice's spec (JSON) in the topic's hidden folder and build it with `scripts/practice_docx.py` into `<hidden>/drafts/`.
3. Deliver it with `scripts/deliver.py <draft> "<material folder>/practicas/<file name>" --kind practica`; on «NO APROBADO» (three attempts at most, the third with `--last-attempt`: [delivery gate](../luffy/references/workflow.md)) fix by content decisions, never by padding, and build again.
4. Check it against the blueprint element by element, then return it for approval and stop: luffy asks with its approval text (luffy [workflow](../luffy/references/workflow.md)), «<Documento> está listo: <nombre del archivo>, en la carpeta «<carpeta>». ¿Lo aprueba?» — «Aprobar» / «Pedir cambios».
5. On approval, hand back to luffy.

## Checklist before returning (creator, 2026-11-02)

The checks in code cover what can be measured. Before returning «## Resultado» or a draft to show, go through these judgement rules one by one and write in your report «sí» or what you fixed for each:
1. Every item uses only what the theme's Antología text teaches; nothing a student cannot answer from it.
2. Cases and examples come from varied professions and trades, and none assumes the student knows that trade; few fall in the specialty.
3. One thing to do per part by default; no second item that repeats or stretches the first, no part or task added to fill (one part is the default).
4. No drawing, no dramatization or role play; a simple movement tied to a concept (four corners) always has its written record.
5. Every answer is strictly valid and complete; when several are valid, the answer sheet lists them.

## Output

`practicas/RA<n>/Práctica <k> RA<n> - <Título>.docx`. Practices are numbered per learning outcome; each outcome starts again at «Práctica 1». Specs go to `~/.profe-nakama/topics/<Tema>/practices/`, never to the material folder.
