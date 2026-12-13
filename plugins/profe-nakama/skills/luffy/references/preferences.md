Block: Teacher preferences — the teacher's profile and personal preferences, kept outside the plugin. Owned by luffy.

# Teacher preferences

The plugin never changes because of a user (luffy «This plugin is immutable»). Everything personal lives in the teacher's hidden folder, `~/.profe-nakama/preferences/`, which survives plugin updates and reinstalls.

## Layout

| Path | Holds |
| --- | --- |
| `~/.profe-nakama/preferences/profile.json` | The teacher's profile (below) |
| `~/.profe-nakama/preferences/crest.<png or jpg>` | The school crest the teacher supplied (not for CTP de Pavas, whose crest ships with the plugin) |
| `~/.profe-nakama/preferences/preferences.md` | Preferences for all topics, one line each, with the date |
| `~/.profe-nakama/preferences/configuracion.txt` | The teacher's optional Unsplash key (workflow «Preflight» item 1); never read it |
| `~/.profe-nakama/topics/<Tema>/preferences.md` | Preferences for one topic only; they win over the ones for all topics |

## Profile (`profile.json`)

```json
{
  "docente": "Nombre completo de la persona docente",
  "colegio": "Nombre del colegio",
  "escudo": "~/.profe-nakama/preferences/crest.png",
  "avisar_fallos": true,
  "forzado": {"docente": "Nombre que el docente forzó pasando su máximo"}
}
```

- `teacher` and `school` are asked once, in the start wizard, and never invented. They are one line in every Word document, so the teacher's name has at most **36** characters and the school's **68**, counting spaces; every answer goes through `scripts/name_fit.py check` (luffy SKILL.md step 3), which normalises the capitals («CTP DE PAVAS» → «CTP de Pavas»: small words in lowercase, initials in capitals, known acronyms kept, mixed-case words kept, accents never added) and asks the fixed questions for an unknown acronym or a name over its maximum.
- `forzado` (optional) holds, by field, the exact name the teacher insisted on keeping although it goes over its maximum: only `scripts/name_fit.py force` writes it, after the teacher's answer «Sí, dejarlo así (forzado)» to its fixed question. It counts only while the profile still holds exactly that value (changing the name clears it). `identity.py start` copies it into the material's record (`forzado`), and the generators and the change routine honour exactly that value (the documents carry it as it is, 1 pt smaller where it does not fit); a name over its maximum that is not forced is refused (way-outs.md, `idlong`). The generators read only the record, so after a shorter name or a forced value is saved in the profile, `identity.py change` copies it into the record of a material that already has one.
- `avisar_fallos` is asked once per computer in the start wizard (SKILL.md step 3a) and never again; `scripts/report_failure.py` reads it.
- `crest` is `null` when the school is the CTP de Pavas (the plugin's crest is used) or when the teacher has no crest image (the header then carries only the MEP and government logos).
- The profile is copied into each material once, when it starts (below, «Identity of the material»); a generator takes `teacher`, `school` and the crest from the material's record, never from the profile and never from what the AI writes in the spec.
- The teacher may change any value at any time (luffy wizard step 3: «Cambiar»). When the material already has an identity record, ask «¿Lo cambio en todos los documentos del material?», options «Sí» and «No»: «Sí» runs `scripts/identity.py change --material "<folder>" --answer "Sí"` (the program changes the record, the specs and every delivered document, in place, with a backup); «No» runs `scripts/identity.py keep --material "<folder>" --answer "No" --kind mid` (the material, new documents included, keeps its identity).

## Identity of the material

Each material has its own record, `identity.json` in its hidden folder: the teacher, the school and the crest it was made for (`pavas`, a copy of the image as `identity-crest.png`, or none), the answers given and the documents still to change. It is written once by the program (`scripts/identity.py start`, after «¿Están bien?»; for a job of an earlier version, `adopt`, from its delivered documents) and travels in «Nakama.txt»; no separate profile travels. The crest must be a PNG or JPG image: an EMF or WMF is refused (way-outs.md, `idcrest`).

When a computer's profile differs, `scripts/identity.py check --material "<folder>"` says what to ask, one question at a time, each a fixed text; luffy asks exactly its `question` with its `options` and runs the verb the answer names, the guard accepting it only after that answer:
- no profile: «¿Usted es <docente> de <colegio>?», «Sí» (`install`, then the question of step 3a) or «No» (the wizard of step 3);
- another person: «Este material tiene el nombre y el escudo de «<docente>», y su perfil dice «<perfil>». ¿Los cambia por los suyos en todos los documentos?», options «Sí, cambiarlos por los míos» (`change`), «No, dejar «<docente>»» (`keep`) and «Soy la misma persona» (`keep`; the material stays as it is);
- the same person with another school: «Este material se hizo para <A> y su perfil dice <B>. ¿Con cuál colegio sigue este material?» (`change --only school` or `keep`); another crest: «El escudo de este material es distinto al de su perfil. ¿Cuál deja?» (`change --only crest` or `keep`);
- documents that carry an older identity (one undone), asked as «Estos documentos no llevan el nombre y el escudo del material: <lista>. ¿Los dejo como el material?»;
- the global preferences the material carried that this computer lacks, with one question that lists them all (`scripts/preferences.py import`).
A skipped document that the change reported stays in `identity.json` («reported»: path, reason, date; it travels) and `check` reminds the teacher of it at every resume, with a fixed text per reason printed by the program and three answers: «Sí, lo corrijo ahora», «Sí, pero más adelante» (nothing runs; the next `check` compares the document with the record again and drops the entry when it matches) and «No, así está bien» (`dismiss`, never reminded again). The entry is also dropped when its file is gone or a later change of that document succeeds. To change it anyway the teacher goes through the forcing question with the control of the reason (`idtext`, `idcrestown`, `idfit`), and `identity.py change --only <document> --force` writes it (overwrites the hand-written line, replaces the hand-placed crest, or delivers past the gate); the document is marked as forced.
`change` reports what it did: the documents it changed, the ones open in Word (recorded as pending, offered again with `retry`), the ones that no longer fit and the ones whose crest the teacher replaced (never changed); each comes with its row of way-outs.md.

## Personal preferences

- When the teacher asks for something against a rule of the plugin, it forces the plugin: the fixed forcing question of luffy (SKILL.md, «This plugin is immutable»), saved with `scripts/preferences.py force` as «[<mark>] Forzado (<control>) «<the teacher's words>» (<fecha>)» (`scripts/forced.py`), one line per part when one request forces several (one question, one answer, every line written or none). «Sí, forzar solo en el material de esta carpeta» goes to the topic's `preferences.md`, «Sí, forzar en este y futuros materiales de profe-nakama» to `~/.profe-nakama/preferences/preferences.md`. There is no adjustment class: a font, a size, a colour or a header is forced too (creator, nota 83: «los controles que miden han costado mucho de ajustar como para ya no saber cuanto mide la nueva letra»). A forced line that cannot be read or names an unknown control counts as no preference: it never stops a delivery.
- **Saved only with the teacher's consent and scope (creator, nota 76: «Nunca debe añadir reglas ni recetas ni preferencias sin preguntarle al usuario, eso está muy mal. Solamente si le confirma y le dice si es para esta unidad o global la preferencia»).** A preference exists only when the teacher answered one of the fixed questions: the question above (a request against a rule), or, when the teacher asks by themselves for something to apply from now on, «¿Para qué materiales desea guardarlo?», options «Solo para el material de esta carpeta» and «Para este y futuros materiales de profe-nakama». A correction of one document, a rejection reason or a document the teacher shares is never turned into a preference on the AI's own. The line is written only by `scripts/preferences.py save --answer "<the option the teacher chose, as written>" --document <mark> --words "<the teacher's words, verbatim>" --material "<material folder>"` (luffy rule 7's preference: `scripts/preferences.py stop-asking`); the answer decides the file (this material or all). The teacher's words go verbatim except for the signs ` $ and \, which are left out (a key pressed by mistake; creator, L160: «que el texto vaya sin ellos a las preferencias y listo»): luffy writes them without those signs, the program removes them too, and the guard compares without them. The program saves nothing without the answer, the words or a valid mark, and the plugin's guard refuses any other write to these files: read them with the Read tool.
- **Each line carries the document it is for (creator, nota 128):** it starts with the mark of that document, «[antología]», «[resumen]», «[cuestionario]», «[práctica]», «[proyecto]», «[examen]», «[presentación]» or «[planeamiento]», «[word]» when they name the Word documents (every document but the deck; creator, L155: «los word deben ser en letra calibri»), or «[todos]» only when the teacher's words name every document; when they name none, the document being made now (none being made: luffy first asks «¿Para qué documento lo quiere?»), then the teacher's words between «» and the date: «[presentación] «Letra más grande en las diapositivas» (2026-11-10)» (`scripts/preferences.py` writes it). The failure report counts them by mark, never sending their text (`scripts/report_failure.py`, «Preferencias» and «Forzado»); a line saved before without a mark counts only in the total. «[todos] Seguir sin preguntar (<fecha>)» is the preference of luffy rule 7 («No me pregunte más»).
- A reason the teacher gives for rejecting a proposal is valid only for that round; it never becomes a preference unless the teacher asks for it to apply always and answers the scope question above (creator, 2026-11-01: «solamente fue un motivo de rechazo en esta ocasión»).
- Before building any document, read both preference files and apply them over the plugin's defaults; when they disagree, the topic's preference wins.

## Removing a preference

Creator (2026-11-30): «debemos pensad tambien como puede un usuario quitar alguna preferencia de la que se arrepienta».

1. When the teacher asks to see, remove or change a preference, run `scripts/preferences.py list --material "<material folder>"` and show its lines exactly as printed, then ask in plain text «¿Qué preferencia desea quitar? Escriba su número, por favor.»
2. With the number, ask «Se quitará: <la línea, tal cual la mostró la lista>. ¿Lo confirma?», options «Sí, quitarla» and «No, dejarla».
3. On «Sí, quitarla»: `scripts/preferences.py remove --line "<that line>" --confirmation "Sí, quitarla" --material "<material folder>"` (the guard checks the answer and that the line is the one the question showed). Nothing else ever removes a preference.
4. From then on the plugin's rule applies again: a forced control is checked again and its failures reported, a change forced «encima» is no longer made, «Seguir sin preguntar» brings the questions back.
5. When the material already has delivered documents that preference touched, ask «Esta preferencia quitada o cambiada, ¿vale solo para los documentos que se hagan desde ahora, o también para los que ya se entregaron?» (this is about the preference, never about the teacher's name or school: that is the identity question «¿Lo cambio en todos los documentos del material?»), options «Solo los nuevos» and «También los ya entregados» (those are made again by their owner with the plugin's rule, with a backup first).
- A component the teacher asks for that is not in the approved catalog is built for that teacher, never added to the plugin; it becomes a preference only through the preference question above.
