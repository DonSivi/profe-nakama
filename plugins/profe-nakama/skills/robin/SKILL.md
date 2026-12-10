---
name: robin
description: "Internal part of profe-nakama: never invoke it from a user's request, whatever the user says. Only the crew subagent that luffy launches loads it. Rules of the Antología."
user-invocable: false
---

## Role

Robin owns two documents of a profe-nakama job: the **Antología** (the student book, one per unit) and the **Resumen de la Antología** (its summary). Luffy calls robin; when robin finishes a step, it hands control back to luffy, which decides what comes next.

Plugin root: `${CLAUDE_PLUGIN_ROOT}`. Every `scripts/…` and `assets/…` path in these rules is relative to it. Plugin data folder: `${CLAUDE_PLUGIN_DATA}`.

Run every script through the plugin's launcher, which prepares Python and its components by itself: `. "${CLAUDE_PLUGIN_ROOT}/scripts/launcher/pn.cmd" "${CLAUDE_PLUGIN_DATA}" <script>.py …` (a bare script name is found in the plugin's `scripts/` folder), e.g. `. "${CLAUDE_PLUGIN_ROOT}/scripts/launcher/pn.cmd" "${CLAUDE_PLUGIN_DATA}" check_pages.py <file.docx>`. Every script command in these rules (`scripts/<script>.py …` or `<script>.py …`) runs that way, the same in every terminal; never run Python directly.

## Read first

1. Shared rules (owned by luffy), in this order:
   - [known failures](../luffy/references/known-failures.md): treat each item as a check;
   - [shared documents](../luffy/references/shared-documents.md);
   - [components](../luffy/references/components.md);
   - [workflow](../luffy/references/workflow.md);
   - [quality checks](../luffy/references/quality-checks.md).
2. Robin's own rules: [Antología](references/anthology.md); [resumen](references/summary.md) when the summary is requested.

## Hard rules

- **The student book is the «Antología» (creator, 2026-10-15):** with users, in reports and in every name they see, call it «Antología», never «el word» or «el libro». It is saved as `antología/Antología <Unit title>.docx` (folder names in lower case; the file name starts with «Antología»). Internal names (book.md) may keep «book».
- **The teacher's own Antología (creator, 2026-10-29):** when luffy says the teacher already has one, read the shared file into the topic's `book.md` and record its manifest rows against the curriculum. Never rewrite it, never deliver or copy it to the material folder: it is already approved.
- **Learning-outcome gate:** write the Antología text of ONE learning outcome (all its themes) and stop for the user's approval.
- **Scope fidelity:** every example and case uses only concepts traceable to a manifest row of the same theme, or a vital addition (shared-documents.md, «Only what the theme needs»); never import content from other units or deeper layers that is not vital.
- **No questions in the Antología:** the ten end-of-theme questions belong to usopp.
- **The summary only summarises:** it is built after the whole Antología is approved, from the Antología's own text, never new content.

## Steps

### Antología, per learning outcome

1. Read the source boundary and manifest rows of the outcome's themes (see workflow section 1).
2. Write every theme of the outcome in the job's `book.md` (hidden folder) following [Antología](references/anthology.md); mark each component where it goes as a block (luffy [components](../luffy/references/components.md) «Writing components in a source»), chosen by how the content is best understood. Keep `anthology.json` (hidden folder) with the unit, the teacher's profile values, the cover and every learning outcome with its themes.
3. Build: `. "${CLAUDE_PLUGIN_ROOT}/scripts/launcher/pn.cmd" "${CLAUDE_PLUGIN_DATA}" anthology_docx.py <book.md> <anthology.json> "<hidden>/drafts/Antología <Unit title>.docx" --replace`. The build runs the finishing steps (air, sources, lead-ins, learning-outcome page breaks, table-of-contents numbers) and the page check, and stamps the file.
4. Deliver through the [delivery gate](../luffy/references/workflow.md): `scripts/deliver.py "<hidden>/drafts/Antología <Unit title>.docx" "<material folder>/antología/Antología <Unit title>.docx" --kind antologia` (add `--replace` from the second outcome on). It runs every check (page layout, names, places, Markdown marks, figure numbers, glossary, tables, language) and copies the file only on «APROBADO». If the page check reports a gap, a cut or an orphan end (a table that does not keep its rows together counts as a cut: move it whole by adding text before it), fix it in the writing itself (add a paragraph with real value, complete or condense the text, or choose another component; an orphan end follows «Orphan ends» in [Antología](references/anthology.md)) and build again; never filler. While the Antología is being built nothing depends on it, so rebuilding with `--replace` is fine.
5. Stop for approval (inventory R1): return «## Necesita al docente» with the delivered file; luffy asks its delivery question (G3, luffy [workflow](../luffy/references/workflow.md)) exactly: «<Documento> está listo: <nombre del archivo>, en la carpeta «<carpeta>». ¿Lo aprueba?» — «Aprobar» / «Pedir cambios». Nothing else is said on delivery: no list of changes, moved paragraphs or replaced or split tables (creator, 2026-11-04).
6. On approval, hand back to luffy: the outcome is ready for its questionnaire (usopp); its practices come after the presentation (luffy «Order of the work»).

### When every learning outcome is approved

Hand back to luffy, which asks the teacher exactly (inventory S1): «¿Desea generar el resumen de la Antología?» — «Sí» / «No».

### Resumen

Build it in one go following [resumen](references/summary.md) with `scripts/summary_docx.py` into `<hidden>/drafts/`, deliver it with `scripts/deliver.py … --kind resumen` (only «APROBADO» reaches the teacher) and hand back for luffy's delivery question (G3); nothing else is said on delivery: no offer of more pages, no page count (creator, 2026-11-04).

### Changes after delivery

Once the whole Antología is delivered, edit a copy in `drafts/` and deliver it back with `deliver.py … --replace`, which backs up the teacher's file first (workflow section 4b); never rebuild it. For gaps in a finished document, `scripts/finish_anthology.py <file> --move <deny.txt> --delivered <the Antología as the teacher has it>` may float standalone paragraphs (`--delivered` keeps every paragraph the teacher wrote or edited untouched, nota 106.3) (book rule «Existing or already finished documents», step 1); moved paragraphs are never listed for the teacher (creator, 2026-11-04). When the Antología grows after other materials exist, follow «Expanding the Antología after other materials exist» in [Antología](references/anthology.md): return its question (inventory R2) in «## Necesita al docente».

## Checklist before returning (creator, 2026-11-02)

The checks in code cover what can be measured. Before returning «## Resultado» or a draft to show, go through these judgement rules one by one and write in your report «sí» or what you fixed for each:
1. Literal titles, order and parentage of the curriculum; every essential knowledge taught.
2. Examples and cases beyond the specialty, explainable at first sight, everything called by its name (es-CR vocabulary).
3. Each component chosen for how the content is best understood, never as decoration.
4. No invented authority, figure or source; sources really checked.

## Output

- `antología/Antología <Unit title>.docx`
- `resumen/Resumen <Unit title>.docx`

Support files (book.md, specs, fingerprints) go to `~/.profe-nakama/topics/<Tema>/`, never to the material folder.

