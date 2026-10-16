Block: Teacher preferences — the teacher's profile and personal preferences, kept outside the plugin. Owned by luffy.

# Teacher preferences

The plugin never changes because of a user (luffy «This plugin is immutable»). Everything personal lives in the teacher's hidden folder, `~/.profe-nakama/preferencias/`, which survives plugin updates and reinstalls.

## Layout

| Path | Holds |
| --- | --- |
| `~/.profe-nakama/preferencias/perfil.json` | The teacher's profile (below) |
| `~/.profe-nakama/preferencias/escudo.<png or jpg>` | The school crest the teacher supplied (not for CTP de Pavas, whose crest ships with the plugin) |
| `~/.profe-nakama/preferencias/muestras/` | Sample documents the teacher shared (e.g. a practice); a stored sample wins over the plugin's bundled one |
| `~/.profe-nakama/preferencias/preferencias.md` | Preferences for all jobs, one line each, with the date |
| `~/.profe-nakama/trabajos/<unit-slug>/preferencias.md` | Preferences for one job only |

## Profile (`perfil.json`)

```json
{
  "docente": "Nombre completo de la persona docente",
  "colegio": "Nombre del colegio",
  "escudo": "~/.profe-nakama/preferencias/escudo.png"
}
```

- `docente` and `colegio` are asked once, in the start wizard, and never invented or copied from a sample.
- `escudo` is `null` when the school is the CTP de Pavas (the plugin's crest is used) or when the teacher has no crest image (the header then carries only the MEP and government logos).
- Every generator receives `docente` and `colegio` (and the crest) from the profile through its spec.
- The teacher may change any value at any time; ask whether the change applies to future documents only, or also to documents already delivered (those are edited in place, with a backup).

## Personal preferences

- When the teacher asks for something that contradicts a rule of the plugin, say so in plain words and offer to save it as a preference; ask whether it applies to this job only or to all future jobs, and write it to the matching `preferencias.md`.
- Before building any document, read both preference files and apply them over the plugin's defaults.
- A component the teacher asks for that is not in the approved catalog is built for that teacher and recorded in their preferences, never added to the plugin.
