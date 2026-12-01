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
  "avisar_fallos": true
}
```

- `teacher` and `school` are asked once, in the start wizard, and never invented.
- `avisar_fallos` is asked once per computer in the start wizard (SKILL.md step 3a) and never again; `scripts/report_failure.py` reads it.
- `crest` is `null` when the school is the CTP de Pavas (the plugin's crest is used) or when the teacher has no crest image (the header then carries only the MEP and government logos).
- Every generator receives `teacher` and `school` (and the crest) from the profile through its spec.
- The teacher may change any value at any time (luffy wizard step 3: «Cambiar»). When the material already has delivered documents, ask: «¿El cambio vale solo para los documentos que se hagan desde ahora, o también para los que ya se entregaron?», options «Solo los nuevos» and «También los ya entregados» (those are edited in place, with a backup).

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
5. When the material already has delivered documents that preference touched, ask «¿El cambio vale solo para los documentos que se hagan desde ahora, o también para los que ya se entregaron?», options «Solo los nuevos» and «También los ya entregados» (those are made again by their owner with the plugin's rule, with a backup first).
- A component the teacher asks for that is not in the approved catalog is built for that teacher, never added to the plugin; it becomes a preference only through the preference question above.
