# Mantenimiento de profe-nakama

Este repositorio publica el plugin **profe-nakama** para Claude Code (marketplace en la raíz, plugin en `plugins/profe-nakama/`). Este archivo fija cómo se mantiene y se versiona. Claude Code lo lee al abrir cualquier sesión en este proyecto: sus reglas valen en todas las sesiones.

## Quién hace qué

- **El mantenimiento técnico lo hace Claude.** El creador pide los cambios en lenguaje natural; Claude se encarga de ramas, commits, versión, registro de cambios, etiquetas y publicación.
- **Publicar** (copiar el plugin a `main` y subir a GitHub) se hace cuando el creador lo pide o lo confirma. La primera publicación (1.0.0) espera los ejemplos de examen de ejecución del creador. Al terminar cada cambio, Claude pregunta en una línea si lo publica. Excepción: las actualizaciones de las skills de terceros (ver abajo), que el creador ya autorizó publicar cuando pregunta por ellas.
- **El plugin es inmutable para los docentes**: nunca se cambia porque un docente lo pida; eso va a sus preferencias (`skills/luffy/references/preferences.md`). Solo el creador cambia el plugin, desde este repositorio.

## Ramas y publicación

Un solo repositorio, con dos ramas de distinto contenido (creador, 2026-10-24):

| Rama | Qué tiene | Quién la baja |
| --- | --- | --- |
| `main` | solo lo que el docente necesita: `.claude-plugin/marketplace.json`, `plugins/profe-nakama/`, `README.md`, `LICENSE`, `.gitignore` | todos los docentes: Claude Code baja solo la rama principal, sin las demás |
| `going-merry` | todo: el plugin y además las pruebas (`tests/`), la medición (`tools/`, `benchmarks/`), el panel (`docs/index.html`, publicado con GitHub Pages), el diseño (`DESIGN.md`, `PRODUCT.md`, `brand/`) y este archivo | nadie: es la rama de trabajo del creador |

Nunca se fusiona `going-merry` en `main`: el panel, la medición y las pruebas no deben llegar a los docentes.

**Camino a varias IA (creador, 2026-11-02; después de la 1.0):** un repositorio de trabajo y un repositorio de distribución por IA (`profe-nakama-claude`, `profe-nakama-codex`, `profe-nakama-gemini`), que nadie edita a mano: un script los arma y los sube al publicar. En la primera publicación al repositorio remoto se crea el de Claude, pensando ya en ese camino.

1. Cada cambio se trabaja en una rama `cambio/<tema-corto>` creada desde `going-merry`, y vuelve a `going-merry`.
2. Antes de publicar, todo esto debe pasar (en `going-merry`):
   - `PYTHONPATH=<componentes> python3 -m unittest discover -s tests`, donde `<componentes>` es una carpeta con python-docx, python-pptx, lxml, Pillow y numpy (`python3 plugins/profe-nakama/scripts/setup_environment.py <carpeta>` la arma);
     esa misma corrida prueba la jaula de los guiones de trabajo (`tests/test_work_script_sandbox.py`) con las dos Python: la que corre las pruebas y la del lanzador (`~/.claude/plugins/data/profe-nakama-profe-nakama/runtime/venv/bin/python`, o la que diga `PROFE_NAKAMA_LAUNCHER_PYTHON`); si falta la del lanzador, esos casos salen como omitidos con su motivo y hay que prepararla antes de publicar (creador, 2026-11-25);
   - `claude plugin validate ./plugins/profe-nakama` y `claude plugin validate .`;
   - `PYTHONPATH=<componentes> python3 tools/release_check.py` (sin argumentos: usa los materiales reales de esta computadora, el más reciente primero; si no hay ninguno, la copia anonimizada de `tests/fixtures/release-job/`); no usa IA ni gasta tokens (creador, 2026-11-08). Frena la publicación solo cuando un programa se rompe («FALLÓ»: un generador o un control que termina en un error de Python, o la limpieza de kuma que falla); un documento que las reglas de hoy rechazan se muestra como información («con reglas de hoy: …») y no frena, porque el plugin convive con material hecho con cualquier versión (creador, nota 104).
   Todo control nuevo que pueda rechazar un documento entra con su fila en `plugins/profe-nakama/skills/luffy/references/way-outs.md` (su salida escrita) y con la prueba que aplica esa salida y muestra que el resultado pasa; `tests/test_way_outs.py` falla si una fila no tiene salida o su prueba no existe (creador, 2026-11-03).
3. Publicar:
   - subir la versión (reglas abajo) en `plugins/profe-nakama/.claude-plugin/plugin.json`;
   - agregar la entrada en `plugins/profe-nakama/CHANGELOG.md`;
   - medir la versión nueva (ver «Benchmarks» abajo);
   - escribir en `benchmarks/versions.json` el párrafo de la versión: siempre cuatro líneas, que empiezan «Esta versión…», en tono serio y formal, sin nombrar el plugin ni referencias a One Piece. Habla solo de lo que esa versión aporta, mejora, optimiza o revoluciona, sin repetir lo que ya hacían las anteriores ni decir lo que falta o lo que trae la próxima. El panel lo muestra bajo «Versión X.Y.Z» y en la línea de tiempo de «Versiones», la más reciente primero;
   - si cambió lo que manda el aviso de fallos (una IA nueva, como Grok; un documento nuevo; un campo o un valor nuevo), actualizar las descripciones de `DESCRIPTIONS` en `plugins/profe-nakama/scripts/report_failure.py` y decirle al creador qué descripción cambiar en su formulario de Google, que Claude no puede editar (creador, 2026-11-10);
   - confirmar todo eso en `going-merry`;
   - pasar a `main` **solo** los archivos de su lista (`git switch main`, `git checkout going-merry -- .claude-plugin plugins/profe-nakama README.md LICENSE .gitignore`, borrar en `main` lo que se haya borrado en el plugin) y confirmar con el mensaje de la versión;
   - comprobar que `main` no tiene nada más que su lista (`git ls-tree --name-only main`);
   - etiquetar `vX.Y.Z` en `main`;
   - subir `main`, `going-merry` y la etiqueta.
4. Los docentes reciben una versión nueva **solo cuando cambia `version`**: con la actualización automática activada, les llega sola; si no, con `/plugin marketplace update profe-nakama`. Un cambio subido sin subir la versión no les llega.
5. **El panel en internet** (GitHub Pages): se publica desde `going-merry`, carpeta `/docs`. Se actualiza solo cada vez que se sube `going-merry` con el panel regenerado. Dirección: https://donsivi.github.io/profe-nakama/.

## Benchmarks (`tools/metrics.py`)

Miden consumo, tiempo, trabajo repetido, errores, iteraciones y calidad de cada componente, versión contra versión. Son solo del creador: no forman parte del plugin. Se miden **solo al cambiar de versión**, como último paso antes de publicar. No hay pruebas automáticas: desde la primera versión estable, las únicas mediciones válidas son las manuales del creador (creador, 2026-10-20).

1. El creador hace de cero, con la versión nueva, un tema de un proyecto real suyo (todas las etapas que quiera, en una o varias sesiones).
2. Claude junta todas las sesiones de ese tema y las mide como una sola. Claude Code guarda cada sesión en `~/.claude/projects/<carpeta del trabajo, con «/» cambiada por «-»>/<sesión>.jsonl`, y el trabajo de sus subagentes en `<sesión>/subagents/` (se mide junto, sin hacer nada): el creador solo dice en qué carpeta hizo la prueba. `python3 tools/metrics.py collect <sesión1.jsonl> <sesión2.jsonl> … --version X.Y.Z --scenario <tema>`. Volver a medir la misma versión y el mismo tema reemplaza su medición. Lo que el plugin gastó por un error de desarrollo (nunca llega a producción) no se mide: `--exclude <inicio> <fin>` deja fuera ese tramo, en la sesión y sus subagentes, y no se muestra en ningún lado (creador, 2026-11-02).
3. Calidad: Claude anota los veredictos y comentarios del creador sobre cada componente terminado (`python3 tools/metrics.py verdict …`); cada corrección que pidió cuenta como trabajo repetido («rechazados por el usuario»).
4. `python3 tools/metrics.py report`: actualiza el panel `docs/index.html` y la sección «Rendimiento por versión» del README (la última versión estable contra las tres anteriores).

La prueba manual del creador previa a las correcciones de la prueba es la versión **Alfa** (`--version Alfa`): todas las skills en Opus, sin modelo ni esfuerzo propios. La **Beta** (`--version Beta`) es la prueba manual del creador con todas las correcciones y mejoras aplicadas, incluidos el modelo y el esfuerzo por skill; se compara con la Alfa (creador, 2026-10-28). Las mediciones automáticas anteriores se borraron: no se comparan con una prueba manual. Ni la Alfa ni la Beta salen en el README. Se mide con gentle-ai. El panel resta de cada corrida con gentle-ai lo que el entorno del creador suma a cada mensaje (unos 45.000 tokens, medido el 2026-11-02; `benchmark_report.ENVIRONMENT_TOKENS`), porque un docente nunca lo paga (creador, 2026-11-02). El selector de RA llega hasta los RA que midió la última versión (la Alfa midió 5); los RA que una versión no midió se estiman con su promedio por RA.

## Versionado: `MAYOR.MENOR.CORRECCIÓN`

La versión vive solo en `plugin.json` (nunca también en `marketplace.json`). Cada documento generado lleva la versión con que se hizo (`scripts/stamp.py`), y chopper la compara con la actual. Por eso la regla es estricta:

| Se sube | Cuándo | Ejemplos | Efecto en chopper |
| --- | --- | --- | --- |
| **CORRECCIÓN** (1.0.**1**) | Un arreglo que no cambia ninguna regla ni lo que se espera de un documento | Un error de un generador que producía algo distinto de lo que la regla ya pedía; una errata; una skill de terceros actualizada | Nada que actualizar en los documentos |
| **MENOR** (1.**1**.0) | Una regla nueva o cambiada, un documento o una opción nueva, un cambio visible en lo que se genera | Ajustar el examen de ejecución con ejemplos reales; una nueva regla de rúbricas; un componente nuevo en el catálogo | Ofrece actualizar los documentos hechos con versiones anteriores |
| **MAYOR** (**2**.0.0) | Un cambio que obliga a rehacer documentos o rompe lo anterior | Renombrar una skill; cambiar la estructura de carpetas de los trabajos o el formato de las especificaciones | Avisa que hay que rehacer |

- Ante la duda entre dos niveles, se elige el mayor.
- **Un solo número para todo el proyecto, aunque haya varias IA (creador, 2026-11-02):** MAYOR y MENOR cambian solo con el núcleo (reglas y generadores), que vale para todas las IA, y se publican en todas. Un cambio propio de una sola IA (modelos, automatismos, la forma de instalar), por grande que sea, es siempre CORRECCIÓN y se publica solo en esa. Cada versión dice para quién es, en el título de su entrada del registro de cambios y en su etiqueta: «## 1.0.2 (claude)», «(codex)», «(gemini)», o «(profe-nakama)» cuando es para todas.
- **Cada documento lleva la IA que lo hizo** (`scripts/stamp.py`, según `platform.txt` de la copia del plugin). Al retomar un trabajo, `scripts/versions.py` compara: otro nivel de reglas → se ofrece la revisión de chopper; una CORRECCIÓN posterior para esa IA o para todas → controles automáticos en silencio; lo demás no cambia nada.
- Cada entrada del registro de cambios se escribe en español, agrupada por tipo de documento («Todos los documentos», «Antología», «Prácticas»…), con lo que cambia para el docente y no con detalles técnicos.
- Varios cambios pendientes de publicar se juntan en una sola versión, con el nivel más alto entre ellos.

## Skills de terceros (`plugins/profe-nakama/third-party-skills/`)

- Son copias sin modificar, fijadas a un commit de su autor (`third-party-skills/README.md`). Nada las actualiza solo; no se crean Issues ni tareas automáticas en GitHub.
- **Al iniciar o retomar una sesión** en este proyecto, un hook local (solo en la máquina del creador, `.claude/settings.local.json`, no publicado) corre `python3 tools/third_party.py revisar` y deja el resultado en el contexto. Si hay cambios, Claude se lo dice al creador en su primera respuesta, en una línea, sin actualizar nada todavía.
- **Cuando el creador pregunta si hay actualizaciones:**
  1. Correr `python3 tools/third_party.py revisar`.
  2. Si no hay cambios, decirlo.
  3. Si los hay, sin más preguntas:
     - correr `python3 tools/third_party.py actualizar`;
     - leer lo que cambió, para comprobar que no contradice las reglas de nami (si contradice, avisar al creador antes de publicar);
     - correr las pruebas;
     - subir la versión **CORRECCIÓN**;
     - agregar la entrada al registro («Skills de terceros: …»);
     - publicar.
  4. Contar en lenguaje simple qué cambió.

## Datos personales

- Nunca se publican nombres de personas reales (docentes, estudiantes, autores de plantillas), ni siquiera en ejemplos: se usan marcadores como «Nombre del docente» o «Cliente 1».
- Tampoco correos personales, rutas de la máquina del creador ni datos de trabajos reales.
- Los commits de este repositorio usan el correo anónimo de GitHub (`git config user.email`, solo en este repositorio).
- `odd/` (el seguimiento de trabajo de Claude), `ARRANQUE.md` y `.atl/` son locales y no se publican (`.gitignore`).

## Nombres

- **Lo que ve el docente, en español; lo de adentro, en inglés** (creador, 2026-10-17). En español: las carpetas del material (`antología/`, `cuestionarios/`…), los nombres de los documentos y `configuracion.txt`, que el docente abre. En inglés: las carpetas y archivos del plugin, de las pruebas y de `tools/`, y la carpeta oculta del docente (`~/.profe-nakama/topics/`, `preferences/`, `backups/`).
- Claude Code exige tal cual `.claude-plugin/`, `plugin.json`, `marketplace.json`, `skills/` y `SKILL.md`; el resto se puede renombrar actualizando sus rutas.

## Dónde está cada cosa

| Qué | Dónde |
| --- | --- |
| Reglas comunes a todos los documentos | `plugins/profe-nakama/skills/luffy/references/` |
| Reglas de cada documento | `skills/<skill>/references/` de su dueño: robin (Antología, resumen), usopp (cuestionarios), brook (prácticas), sanji (proyecto), zoro (examen), nami (presentación), franky (planeamiento) |
| Diagnóstico de un trabajo | `skills/chopper/` y `scripts/diagnosis.py` |
| Generadores y validadores | `plugins/profe-nakama/scripts/` |
| Registro de versiones | `plugins/profe-nakama/CHANGELOG.md` |
| Pruebas | `tests/` |
| Herramientas de mantenimiento y benchmarks | `tools/`, `benchmarks/` |
