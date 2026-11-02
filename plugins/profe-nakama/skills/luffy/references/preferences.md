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
  "escudo": "~/.profe-nakama/preferences/crest.png"
}
```

- `teacher` and `school` are asked once, in the start wizard, and never invented.
- `crest` is `null` when the school is the CTP de Pavas (the plugin's crest is used) or when the teacher has no crest image (the header then carries only the MEP and government logos).
- Every generator receives `teacher` and `school` (and the crest) from the profile through its spec.
- The teacher may change any value at any time; ask whether the change applies to future documents only, or also to documents already delivered (those are edited in place, with a backup).

## Personal preferences

- When the teacher asks for something that contradicts a rule of the plugin, say so in plain words and offer to save it as a preference; ask whether it applies to this topic only or to all topics, and write it to the matching `preferences.md`.
- A reason the teacher gives for rejecting a proposal is valid only for that round; it never becomes a preference unless the teacher asks for it to apply always (creator, 2026-11-01: «solamente fue un motivo de rechazo en esta ocasión»).
- Before building any document, read both preference files and apply them over the plugin's defaults; when they disagree, the topic's preference wins.
- A component the teacher asks for that is not in the approved catalog is built for that teacher and recorded in their preferences, never added to the plugin.
