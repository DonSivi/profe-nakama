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

- When the teacher asks for something that contradicts a rule of the plugin, ask: «Lo que pide es distinto de lo que indica una regla de profe-nakama: <la regla, en palabras simples>. Con gusto puedo guardarlo como preferencia suya. ¿Lo desea?», options «Sí, solo para el material de esta carpeta» (the topic's `preferences.md`), «Sí, para este y futuros materiales de profe-nakama» (`~/.profe-nakama/preferences/preferences.md`) and «No, mantener la regla».
- **Saved only with the teacher's consent and scope (creator, nota 76: «Nunca debe añadir reglas ni recetas ni preferencias sin preguntarle al usuario, eso está muy mal. Solamente si le confirma y le dice si es para esta unidad o global la preferencia»).** A preference exists only when the teacher answered one of the fixed questions: the question above (a request against a rule), or, when the teacher asks by themselves for something to apply from now on, «¿Para qué materiales desea guardarlo?», options «Solo para el material de esta carpeta» and «Para este y futuros materiales de profe-nakama». A correction of one document, a rejection reason or a document the teacher shares is never turned into a preference on the AI's own. The line is written only by `scripts/preferences.py save --answer "<the option the teacher chose, as written>" --document <mark> --words "<the teacher's words, verbatim>" --material "<material folder>"` (luffy rule 7's preference: `scripts/preferences.py stop-asking`); the answer decides the file (this material or all). The program saves nothing without the answer, the words or a valid mark, and the plugin's guard refuses any other write to these files: read them with the Read tool.
- **Each line carries the document it is for (creator, nota 128):** it starts with the mark of that document, «[antología]», «[resumen]», «[cuestionario]», «[práctica]», «[proyecto]», «[examen]», «[presentación]» or «[planeamiento]», or «[todos]» only when the teacher's words name every document, then the teacher's words between «» and the date: «[presentación] «Letra más grande en las diapositivas» (2026-11-10)» (`scripts/preferences.py` writes it). The failure report counts them by mark, never sending their text (`scripts/report_failure.py`, «Preferencias» and «Forzado»); a line saved before without a mark counts only in the total. «[todos] Seguir sin preguntar (<fecha>)» is the preference of luffy rule 7 («No me pregunte más»).
- A reason the teacher gives for rejecting a proposal is valid only for that round; it never becomes a preference unless the teacher asks for it to apply always and answers the scope question above (creator, 2026-11-01: «solamente fue un motivo de rechazo en esta ocasión»).
- Before building any document, read both preference files and apply them over the plugin's defaults; when they disagree, the topic's preference wins.
- A component the teacher asks for that is not in the approved catalog is built for that teacher, never added to the plugin; it becomes a preference only through the preference question above.
