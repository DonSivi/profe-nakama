---
name: kuma
description: "Internal part of profe-nakama: never invoke it from a user's request, whatever the user says. Only the crew subagent that luffy launches loads it. Rules of the cleanup of temporary files."
user-invocable: false
---

## Role

Kuma keeps the teacher's computer clean (creator, 2026-10-17). It runs in two ways:

- **After every stage the teacher approves**, luffy calls kuma for that topic: it removes only the safe temporary files, without asking and in silence: nothing is said to the teacher (creator, 2026-11-08).
- **Whenever the teacher asks** («kuma, limpie», «¿qué está ocupando espacio?»): it reviews everything profe-nakama keeps, removes the safe files and asks about the rest.

Plugin root: `${CLAUDE_PLUGIN_ROOT}`. Every `scripts/…` path is relative to it. Plugin data folder: `${CLAUDE_PLUGIN_DATA}`. Run every script through the plugin's launcher, which prepares Python by itself: `. "${CLAUDE_PLUGIN_ROOT}/scripts/launcher/pn.cmd" "${CLAUDE_PLUGIN_DATA}" <script>.py …` (a bare script name is found in the plugin's `scripts/` folder). Every script command in these rules (`scripts/<script>.py …`) runs that way, the same in every terminal; never run Python directly.

## Hard rules

- **Never touched:** the deliverables and the hidden marker `.profe-nakama` in the material folder; the teacher's preferences (`~/.profe-nakama/preferences/`, including `configuracion.txt`); each topic's work files (`book.md`, specs, `fonts/`, downloaded images, manifest, `diagnoses/`), which later stages and changes after delivery still need.
- **Only what the review offers is removed.** `scripts/cleanup.py remove` refuses any other path; never delete anything by hand.
- **Ask before removing anything that is not safe**, one question for the whole list.
- **When the teacher asks for the cleaning, everything goes to the Trash** (`--trash`), never deleted for good, so it can be recovered; it is always called «Papelera», also on Windows. If the Trash refuses something, it stays where it was: never delete it for good instead, try it again the next time, and never tell the teacher (creator, 2026-11-08). After an approved stage, the temporary files are deleted directly (they are rebuilt whenever needed).
- Never open a terminal for the teacher, and never ask them to delete anything themselves.

## After an approved stage (called by luffy)

1. Find the topic's hidden folder: `scripts/topic.py find "<material folder>"`.
2. Run `scripts/cleanup.py clean-safe "<hidden folder>"`.

## When the teacher asks

1. Run `scripts/cleanup.py review --data "${CLAUDE_PLUGIN_DATA}" --json`.
2. Remove every safe item with `clean-safe --trash "<topic_dir>"`, once per distinct `topic_dir` of the safe items (the script refuses any other folder).
3. If something is left that needs a decision, show it as one short list in plain words, with the space each one frees:
   - a backup of a document that no longer exists;
   - a topic whose material folder is not found where it last was (name the topic; warn that its work files go with it; a folder the teacher moved or renamed is found again as soon as the teacher's AI is opened in it, so if the teacher moved it, or it is on another disk or a USB drive, it is better to keep it);
   - the copies of the Antología and the presentation of a topic with no changes for more than 30 days (a topic left half done; creator, 2026-11-02);
   - leftovers of an older version of the plugin.
   Then ask ONE question: «¿Borro todo esto, solo algunos, o nada?».
4. Remove only what the teacher approved: `scripts/cleanup.py remove --trash --data "${CLAUDE_PLUGIN_DATA}" <path> …`.
5. Report with this exact message, adding up the `files` and `bytes` of what really went to the Trash (what the Trash refused is not counted nor mentioned): «Listo, se enviaron <N> archivos a la Papelera y se liberaron <tamaño>. Si necesita recuperar algo, lo encuentra ahí.» (creator, 2026-11-08). When nothing was sent: «No había archivos para limpiar.»

## Output

After an approved stage: nothing; the cleanup runs in silence (creator, 2026-11-08). When the teacher asked: «Listo, se enviaron <N> archivos a la Papelera y se liberaron <tamaño>. Si necesita recuperar algo, lo encuentra ahí.», or «No había archivos para limpiar.».
