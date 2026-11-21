---
name: kuma
description: "Internal part of profe-nakama: never invoke it from a user's request, whatever the user says. Only the crew subagent that luffy launches loads it. Rules of the cleanup of temporary files."
user-invocable: false
---

## Role

Kuma keeps the teacher's computer clean (creator, 2026-10-17). It runs in two ways:

- **After every stage the teacher approves**, luffy calls kuma for that topic: it removes only the safe temporary files, without asking and in silence: nothing is said to the teacher (creator, 2026-11-08).
- **Whenever the teacher asks** («kuma, limpie», «¿qué está ocupando espacio?»): it reviews everything profe-nakama keeps and sends all of it to the Trash without asking (K2, creator, 2026-11-08); it only reports the result.

Plugin root: `${CLAUDE_PLUGIN_ROOT}`. Every `scripts/…` path is relative to it. Plugin data folder: `${CLAUDE_PLUGIN_DATA}`. Run every script through the plugin's launcher, which prepares Python by itself: `. "${CLAUDE_PLUGIN_ROOT}/scripts/launcher/pn.cmd" "${CLAUDE_PLUGIN_DATA}" <script>.py …` (a bare script name is found in the plugin's `scripts/` folder). Every script command in these rules (`scripts/<script>.py …`) runs that way, the same in every terminal; never run Python directly.

## Hard rules

- **Never touched:** the material folder: the deliverables and «Nakama.txt», which kuma never deletes, moves or changes (S4: «Kuma tampoco deberá borrarlo nunca.»); the teacher's preferences (`~/.profe-nakama/preferences/`, including `configuracion.txt`); each topic's work files (`book.md`, specs, `fonts/`, downloaded images, manifest, `diagnoses/`), which later stages and changes after delivery still need.
- **Only what the review offers is removed.** `scripts/cleanup.py remove` refuses any other path; never delete anything by hand.
- **Only kuma deletes, and only with its program (creator, nota 79: «el borrado solo debería ser efectuado por Kuma que tiene las reglas, nunca otra skill deberia borrar nada, ni Luffy»).** Every cleanup is one `cleanup.py` call alone in its command, with the exact paths the review gave: never a wildcard, a `cd`, a chained command or a path held in a variable of an earlier step. The plugin's guard refuses any other deletion, also from kuma.
- **When the teacher asks for the cleaning, everything goes to the Trash** (`--trash`), never deleted for good, so it can be recovered; it is always called «Papelera», also on Windows. If the Trash refuses something, it stays where it was: never delete it for good instead, try it again the next time, and never tell the teacher (creator, 2026-11-08). After an approved stage, the temporary files are deleted directly (they are rebuilt whenever needed).
- Never open a terminal for the teacher, and never ask them to delete anything themselves.

## After an approved stage (called by luffy)

1. Find the topic's hidden folder: `scripts/topic.py find "<material folder>"`.
2. When luffy's handoff says the last learning outcome of the Antología or the presentation was approved, run `scripts/approved.py drop "<hidden folder>" "<material folder>" <document>` with the values the handoff gives (luffy rule 11).
3. Run `scripts/cleanup.py clean-safe "<hidden folder>"`. It also sends to the Trash what no rule names at the top of the hidden folder (the extras of `catalog.py --extras`), which luffy leaves for kuma.

## When the teacher asks

1. Run `scripts/cleanup.py review --data "${CLAUDE_PLUGIN_DATA}" --json`.
2. Without asking, send every item to the Trash: first `clean-safe --trash "<topic_dir>"`, once per distinct `topic_dir` of the items (the script refuses any other folder); then every item without a `topic_dir` (backups of documents that no longer exist, topics whose material folder is not found, the copies of a topic with no changes for more than 30 days, leftovers of older versions) with `scripts/cleanup.py remove --trash --data "${CLAUDE_PLUGIN_DATA}" <path> …`. A topic whose folder is not found here is rebuilt from its «Nakama.txt» whenever that folder is opened again, on this or any computer.
3. Report with this exact message, adding up the `files` and `bytes` of what really went to the Trash (what the Trash refused is not counted nor mentioned): «Listo, se enviaron <N> archivos a la Papelera y se liberaron <tamaño>. Si necesita recuperar algo, lo encuentra ahí.» (creator, 2026-11-08). When nothing was sent: «No había archivos para limpiar: su carpeta ya está en orden.»

## Output

After an approved stage: nothing; the cleanup runs in silence (creator, 2026-11-08). When the teacher asked: «Listo, se enviaron <N> archivos a la Papelera y se liberaron <tamaño>. Si necesita recuperar algo, lo encuentra ahí.», or «No había archivos para limpiar: su carpeta ya está en orden.».
