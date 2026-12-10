# Mantenimiento de profe-nakama

Este repositorio publica el plugin **profe-nakama** para Claude Code (marketplace en la raíz, plugin en `plugins/profe-nakama/`). Este archivo fija cómo se mantiene y se versiona. Claude Code lo lee al abrir cualquier sesión en este proyecto: sus reglas valen en todas las sesiones.

## Reglas obligatorias de trabajo (creador, 2026-12-01)

1. **Preguntar antes de empezar cualquier tarea.** Creador: «preguntáme siempre antes de empezar, no des por hecho que te dije que si por un si suelto en un mensaje, debés por obligación preguntar si arrancás con X tarea». Antes de cada tarea, Claude pregunta exactamente «¿Arranco con <tarea>?» y espera. Solo un sí a esa pregunta da permiso; un «sí» suelto en un mensaje que además trae una duda o una pregunta no lo da: se contesta la duda y se vuelve a preguntar.
2. **Es obligatorio usar Engram.** Creador: «OBLIGADO USAR ENGRAM. OBLIGADO». Al empezar o retomar una sesión, y siempre después de un resumen de la conversación, Claude guarda el resumen (`mem_session_summary`) y recupera el contexto (`mem_context`) antes de seguir; cada decisión del creador, cada descubrimiento y cada cambio importante se guardan en Engram en el mismo turno.
3. **Pensar desde la raíz antes de proponer (creador, 2026-12-08).** Antes de cualquier plan, Claude se detiene a entender dónde nace el error y, desde ahí, piensa las soluciones posibles y elige la mejor: la más eficiente y la que menos daña. Lo usual es que el plugin escriba lo estructural, en vez de recibirlo de la IA y validarlo; los controles se suman cuando hace falta recibir algo, o para proteger lo que escribe el programa. Antes de escribir código, la solución elegida pasa una vez por el «abogado del diablo» de gentle-ai (lo que gentle-ai llama «assumption challenge»): una sola revisión por versión del plan.
   **Sentido común, no el camino más fácil (creador, 2026-12-09).** Creador: «vos siempre buscás tu camino más fácil de implementación, y eso está mal, porque no necesariamente lo más fácil es lo mejor». Nació de un error: el pedido «el examen respeta solo el contenido de la presentación» se convirtió en comparar palabra por palabra las opciones con el texto de las diapositivas, algo que nunca podía funcionar.
   - **Sentido común primero:** cada solución se prueba con ejemplos reales antes de proponerla; si no aguanta un caso real, no sirve. Por ejemplo, una IA nunca repite las palabras exactas de una diapositiva, y la misma idea se escribe distinto en una pregunta, un asocie o un caso.
   - **Lo mejor para el plugin, no lo más fácil de programar:** que crezca bien, que no reviente y que no traiga problemas nuevos.
   - **Claude busca los riesgos y los huecos por su cuenta,** y le hace al creador la pregunta que ese hueco revela. Por ejemplo: «¿Te parece que si una pregunta necesita más texto para plantearse bien, se apoye en la Antología, sin añadir nada que no esté en las diapositivas?».
   - **El programa controla solo lo que puede comprobar sin equivocarse;** el significado lo razona la IA. Nunca se convierte una intención de enseñanza en contar o comparar palabras solo porque un programa sabe hacerlo.
   - **El abogado del diablo** sigue siendo una sola revisión por versión del plan. Recibe las palabras del creador tal cual, además del plan, y su única tarea es encontrar dónde el plan no respeta lo que el creador pidió o lo que pasa en el aula, qué va a fallar más adelante y si hay un camino más simple. No rehace el trabajo de Claude, y no se suman más revisores para compensar.
   - **Cómo se lanza el abogado (creador, 2026-12-09).** Nació de un plan que pasó por ocho abogados y siempre aparecía algo nuevo. Creador: «así debería ser siempre! uno en blanco! y NUNCA debes persuadirlo a que te de la respuesta que vos queres» y «ANOTA COMO USAR CORRECTAMENRE ESE HIJUEPUTA ABOGADO SIN QUEYO TENGA QUE LAGAR LA CUENTA DE TU DESORDEN DE MIERDA!».
     - **En blanco:** recibe solo las palabras del creador tal cual, el plan completo y acceso a las reglas del plugin. Nunca las notas de trabajo, la historia de lo decidido, ni lo que se descartó y por qué.
     - **Sin empujarlo:** nunca se le dice que es la revisión final, que el plan ya se revisó, ni qué se espera que conteste; nunca se le da una lista de preguntas que le marque dónde mirar.
     - **Sin límite de palabras:** dice todo lo que encuentra de una sola vez, cada hallazgo corto, con su caso real y su arreglo.
     - **El plan, entero y escrito de nuevo en cada cambio:** nunca se le pasa solo lo que cambió, y ningún arreglo anterior se pierde por el camino.
     - **Antes de lanzarlo, Claude revisa el plan contra todo lo que ya se corrigió,** para no presentarle huecos que ya se cerraron.
     - **Una regla de criterio (lo vital, lo que solo llena) se escribe con la intención del creador y un ejemplo real,** nunca afilándola con fórmulas: cada fórmula abre huecos nuevos y el abogado los va a encontrar siempre. Se prueba con un ejemplo real generado por el plugin, no con más vueltas de abogado.
     - Un abogado por versión del plan: ante el mínimo cambio después de la revisión, Claude propone lanzar uno nuevo, en blanco; nunca varios sobre el mismo plan.
4. **Claude nunca hace los planes (creador, 2026-12-09; vale en todas las sesiones de profe-nakama, desde la parte 2 del grupo 9).** Creador: «Ya vos NUNCA más vas a crear planes … yo en vos no confío absolutamente NADA, sos el pero agente con el que he tratado. A partir de ahora, vos le pasas lo que tiene que ANALIZAR, ESTUDIAR, INVESTIGAR, INDAGAR, ENCONTRAR LA MEJOR SOLUCIÓN, NO ROMPER NADA, TODOS LOS HUECOS POSIBLES, ETC, a un nuevo subagente, EN BLANCO, sin nada que lo sesgue de tu pensamiento». Por decisión del creador, esto reemplaza lo que gentle-ai dice sobre quién hace el plan.
   1. **El plan lo hace un subagente nuevo y en blanco, con Opus 5.5 en esfuerzo alto.** Recibe el problema, con las palabras del creador tal cual y acceso al repositorio (creador, 2026-12-09: «así debe ser»), nunca las ideas ni el plan de Claude. Su tarea es analizar, estudiar, investigar, indagar, encontrar la mejor solución, no romper nada, buscar todos los huecos posibles, etc.
   2. **Cuando termina el plan, se lo pasa en automático a un abogado en blanco, con Sonnet en esfuerzo alto,** sin que Claude lo lea ni lo cambie antes.
   3. **Claude recibe los dos informes, los analiza y le da al creador, acá, su informe del plan** y de lo que cree que es mejor de acuerdo a lo que los dos analizaron y encontraron. El creador revisa, cambia o aprueba.
   4. **Si el creador o Claude hacen cambios a lo que encontraron los subagentes,** Claude escribe en el plan solo esos cambios, sin sumar nada, y se lanza un nuevo revisor en blanco, con Sonnet en esfuerzo medio, solo una vez más. Sin decirle nada más, solo que ese es el plan para atacar tal requerimiento o problema, y que debe validar si es correcto o si hay huecos, ambigüedades, errores, problemáticas o una forma más fácil de resolverlo.
   - **Cómo convive con la regla 3:** donde la regla 3 dice que Claude piensa, elige, escribe o revisa el plan antes de lanzar al abogado, o que propone lanzar otro, vale esta regla 4: Claude no lo hace. De la regla 3 siguen valiendo el criterio (sentido común, el programa controla solo lo que puede comprobar sin equivocarse, la regla de criterio con un ejemplo real) y cómo se lanza el abogado (en blanco, sin empujarlo, sin límite de palabras, el plan entero). Solo el revisor del punto 4 de esta regla recibe lo que dice ese punto, aunque la regla 3 diga lo contrario, y es la única excepción a «un abogado por versión del plan». El documento de seguimiento de gentle-ai (`odd/tasks/`) sigue llevando Claude, pero el plan que copia es el del subagente.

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
   - `PROFE_NAKAMA_NO_REPORTS=1 <Python del plugin> -m unittest discover -s tests`. **Las pruebas se corren siempre con el Python propio del plugin, el mismo que usan los docentes** (creador, 2026-12-06: «necesito que arreglemos eso para que no me vuelvas a decir mierda de difernecias de pythons»): `~/.claude/plugins/data/profe-nakama-profe-nakama/runtime/venv/bin/python` (en Windows, `…\runtime\venv\Scripts\python.exe`), o el que diga `PROFE_NAKAMA_LAUNCHER_PYTHON`. Ya trae python-docx, python-pptx, lxml, Pillow y numpy: no hace falta `PYTHONPATH`. Nunca se corren con el Python de la computadora (el 3.9 de Xcode) ni con una carpeta de componentes armada para otro Python. Esa misma corrida prueba la jaula de los guiones de trabajo (`tests/test_work_script_sandbox.py`) y el lanzador, incluida su salida de respaldo con el Python de la computadora (`tests/test_launcher.py`, que usa los componentes del Python que corre las pruebas);
   - `claude plugin validate ./plugins/profe-nakama` y `claude plugin validate .`;
   - `<Python del plugin> tools/release_check.py` (sin argumentos: usa los materiales reales de esta computadora, el más reciente primero; si no hay ninguno, la copia anonimizada de `tests/fixtures/release-job/`); no usa IA ni gasta tokens (creador, 2026-11-08). Frena la publicación solo cuando un programa se rompe («FALLÓ»: un generador o un control que termina en un error de Python, o la limpieza de kuma que falla); un documento que las reglas de hoy rechazan se muestra como información («con reglas de hoy: …») y no frena, porque el plugin convive con material hecho con cualquier versión (creador, nota 104).
   Todo control nuevo que pueda rechazar un documento entra con su fila en `plugins/profe-nakama/skills/luffy/references/way-outs.md` (su salida escrita) y con la prueba que aplica esa salida y muestra que el resultado pasa; `tests/test_way_outs.py` falla si una fila no tiene salida o su prueba no existe (creador, 2026-11-03).
3. Publicar:
   - subir la versión (reglas abajo) en `plugins/profe-nakama/.claude-plugin/plugin.json`;
   - agregar la entrada en `plugins/profe-nakama/CHANGELOG.md`;
   - medir la versión nueva (ver «Benchmarks» abajo);
   - escribir en `benchmarks/versions.json` el párrafo de la versión: siempre cuatro líneas, que empiezan «Esta versión…», en tono serio y formal, sin nombrar el plugin ni referencias a One Piece. Habla solo de lo que esa versión aporta, mejora, optimiza o revoluciona, sin repetir lo que ya hacían las anteriores ni decir lo que falta o lo que trae la próxima. El panel lo muestra bajo «Versión X.Y.Z» y en la línea de tiempo de «Versiones», la más reciente primero;
   - si cambió lo que manda el aviso de fallos (una IA nueva, como Grok; un documento nuevo; un campo o un valor nuevo), actualizar las descripciones de `DESCRIPTIONS` en `plugins/profe-nakama/scripts/report_failure.py` y decirle al creador qué descripción cambiar en su formulario de Google, que Claude no puede editar (creador, 2026-11-10); y regenerar `tools/error-log/create_form.gs` (`python3 tools/error-log/form_script.py`), el script que vuelve a crear el formulario entero si se borra (creador, 2026-11-29);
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
3. Calidad: Claude anota el veredicto del creador sobre cada componente terminado: `python3 tools/metrics.py verdict --version X --scenario <tema> --component <skill> --redo-requests <momento> … --hand-edits <momento> … --issues N`. Cada pedido y cada arreglo a mano se anota con el momento (fecha y hora) del mensaje o la respuesta del creador en la sesión; `collect` los guarda todos en `teacher_messages`. Un momento que no está en la sesión, que es anterior al primer trabajo de ese componente, o un mensaje anotado dos veces, no se anota. La marca de Esc y el resumen de una compactación no son mensajes del creador. Las tres opciones se escriben siempre; si no hubo ninguno, la opción va sin momentos.
4. `python3 tools/metrics.py report`: revisa los números y después actualiza el panel `docs/index.html` y la sección «Rendimiento por versión» del README (la última versión estable contra las tres anteriores). Las dos se regeneran enteras en cada `report`.

**Las mismas reglas para todas las versiones** (creador, 2026-11-20: «o ambas se miden igual o no sirve»). Están escritas en `tools/metrics.py` (WHO RULE, TIME RULE, REWORK RULE y STOPS):
- **De quién es el trabajo:** lo que hace la sesión misma es de luffy (o de chopper o kuma cuando el creador los llama), aunque toque el documento de otro; cada subagente de la tripulación es de su skill.
- **Tiempo, por evidencia y nunca por largo** (creador, 2026-11-21: «El tema no es un número, es la capacidad real de poder saber cuándo se está trabajando y cuándo no»). Es trabajo lo que tiene prueba: el modelo escribiendo, una herramienta corriendo que la configuración permitió (aunque tarde mucho), el trabajo hasta que el creador apretó Esc, un subagente. Una compactación cuenta solo lo que Claude Code dice que duró. Es espera, y no cuenta: lo que pasa después de que Claude Code anota el fin de un turno hasta que un mensaje nuevo pruebe trabajo, un mensaje del creador (con o sin imágenes), su respuesta con los botones, el permiso que él aprueba o rechaza, la sesión quieta hasta que la despierta un aviso, el límite de uso, las horas o días sin trabajo, y la espera de un subagente cuyo trabajo ya cuenta en su propio registro (una sola vez). Lo que no se puede probar ni como trabajo ni como espera (una herramienta sin registro de quién la permitió, de un Claude Code anterior) no cuenta y no frena: sale como «tiempo sin clasificar», con dónde y cuándo, para revisarlo. Una tarea con prueba de más de 30 minutos cuenta y sale como «tarea de más de 30 minutos», para revisarla. Un registro copiado en otra sesión (al retomarla) cuenta una vez. No se usan los tiempos de turno de Claude Code, porque incluyen la espera de las respuestas.
- **Por RA:** el trabajo se reparte según de qué RA trata, no según cuándo se hizo (el creador puede hacer primero todas las Antologías y después todas las presentaciones). Cada subagente es del RA que nombra su encargo (la descripción corta que le da luffy); si su encargo no nombra ninguno, del que nombra su primer pedido; si nombra varios, se reparte por partes iguales entre ellos. Lo que hace la sesión misma es del RA que nombraron por último sus herramientas o sus preguntas. El examen, el proyecto y el plan son de toda la unidad y van al «cierre». Lo que no nombra ningún RA va al «arranque» antes del primer RA y al «cierre» después. RA RULE en `tools/metrics.py`.
- **Horas reales:** el «Tiempo» del panel y del README es el tiempo de reloj en que algo estaba trabajando (`wall_seconds`): si varios trabajan a la vez, ese rato cuenta una sola vez. Ese reloj se reparte entre las partes (arranque, cada RA, cierre) que trabajaban en cada momento, así que las partes suman exactamente el reloj de la sesión. Cada integrante muestra su propio trabajo.
- **Rehechos:** un rehecho es un documento que el plugin tuvo que hacer otra vez, y solo eso: porque un validador lo rechazó (se mide en la sesión) o porque el creador, después de recibirlo, pidió cambiarlo o rehacerlo (`--redo-requests`). Lo que el creador arregla a mano (`--hand-edits`) nunca es un rehecho: se muestra aparte. «A la primera» quiere decir sin pedidos y sin arreglos a mano.
- **Cuándo se frena:** solo ante un número imposible, y entonces no se guarda ni se publica nada: un número negativo, cifras que no suman (componentes contra la sesión, partes contra cada componente), más tiempo de reloj que la duración de la sesión o que la suma del trabajo, un integrante con más reloj que toda la sesión, una medición hecha con otra forma de medir o un veredicto que no sigue la regla de rehechos.

No existe la Alfa: la primera versión que se mide es la **Beta** (`--version Beta`), la prueba manual del creador con todas las correcciones y mejoras aplicadas (creador, 2026-11-20). Las dos mediciones anteriores se borraron porque no se midieron con la misma regla. La Beta no sale en el README. Se mide con gentle-ai. El panel resta de cada corrida con gentle-ai lo que el entorno del creador suma a cada mensaje (unos 45.000 tokens, medido el 2026-11-02; `benchmark_report.ENVIRONMENT_TOKENS`), porque un docente nunca lo paga (creador, 2026-11-02). El selector de RA llega hasta los RA que midió la última versión; los RA que una versión no midió se estiman con su promedio por RA.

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
