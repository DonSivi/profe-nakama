# Registro de versiones de profe-nakama

Cada versión lista las reglas que cambiaron, agrupadas por tipo de documento. Chopper lo usa para explicarle al docente qué cambió desde la versión con que se hizo cada documento, y qué conviene actualizar.

Las reglas para elegir el número de versión están en `CLAUDE.md`, en la raíz del repositorio.

## 1.0.0

Primera versión publicada.

- **Tripulación:** luffy (asistente de inicio y orden del trabajo), robin (Antología y resumen), usopp (cuestionarios), brook (prácticas), sanji (proyecto), zoro (examen escrito y de ejecución), nami (presentación), franky (planeamiento) y chopper (diagnóstico de un trabajo contra todas las reglas).
- **Todos los documentos:** Word y PowerPoint editables, en español, con el encabezado institucional y el escudo de cada colegio, y con el sello de la versión con que se hicieron.
- **Antología:** se arma para cualquier unidad, con los componentes del catálogo marcados como bloques en el texto.
- **Presentación:** cada una es única: tres propuestas de diseño (tres nuevas si ninguna convence), construcción por resultado de aprendizaje y revisión visual sin abrir PowerPoint.
- **Limpieza (kuma):** los archivos temporales se borran solos al aprobar cada etapa; lo demás se borra solo si el docente lo aprueba.
- **Una carpeta por tema:** el material se crea en la carpeta donde se abre Claude Code, sin carpetas contenedoras; la carpeta se reconoce aunque se mueva o cambie de nombre.
- **Preferencias del docente** fuera del plugin, en `~/.profe-nakama/preferences/`, para todos los temas o para uno solo.
- **Material de terceros incluido:** frontend-design (Anthropic, Apache-2.0) y data-storytelling-slides (deepakp999, MIT), sin modificar.
