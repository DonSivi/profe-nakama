# Source-to-output coverage manifest (teacher-only support)

Used by every document type (book, practice, project, exam, presentation).

Create a copy in each job's hidden support folder (`~/.profe-nakama/trabajos/<unit-slug>/soporte/`) before drafting. Add one row per source subtopic/essential-knowledge point, retaining exact source wording and original parent theme; add rows for a major theme with no subtopic. Do not expose this audit table in the student book. Fill output locations after generation and verify the content, not merely string matches.

| Unit (literal) | Outcome (exact) | Theme (literal, ordered) | Subtheme / essential point (literal, ordered) | Source page/section, continuation | Book heading and explanation evidence | Slide number(s) and explanation evidence | Practice DOCX names | Practice reinforces this point (Y/N per file) | Status/notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [unit] | [outcome] | [theme 1] | [point 1.1] | [page; continued from/to if any] | [heading; what is actually taught] | [slide(s); what is shown/explained] | [two topic-associated filenames, or specific coverage] | [two topic-associated filenames, or specific coverage] | [file: Y/N, …] | [verified / gap] |

Also record: source type and any bounded PDF page range (physical/printed), unit/job identifier and collision policy, explicit output overrides, topic count N, expected and actual counts (questions 10N, practices 2N, deck 1 by default), and separate structural/schema/content/visual QA results. Cross-check unit title on Word and PPT cover, theme titles in both, exact outcome on companions, numerical examples and diagram semantics. A row is verified only if a reader can find actual instructional content at the cited locations.

Every practice must reinforce at least one listed essential point of its own theme, and every concept it requires must trace to a row here ([scope fidelity](../skills/luffy/references/quality-checks.md)); an activity concept with no row is off-scope and must be removed.
