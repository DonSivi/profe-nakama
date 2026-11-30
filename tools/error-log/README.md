# Log de Errores

Lo que hay en esta carpeta es solo del creador. Vive en la rama `going-merry` y nunca llega a `main`, así que los docentes no lo bajan al instalar el plugin.

| Archivo | Qué es |
| --- | --- |
| `log-de-errores.html` | La página del Log de Errores, ya armada. Se publica como página privada de claude.ai (solo la abre el creador) y su copia va como `index.html` al repo privado `profe-nakama-log`. No se edita a mano. |
| `page.html`, `page.js` | El diseño aprobado y lo que hace la página: lee la planilla en vivo, guarda las decisiones, crea issues y marca lo sospechoso. |
| `build_page.py` | Arma `log-de-errores.html` con el logo, los íconos, las versiones del plugin y las explicaciones de los controles: `python3 tools/error-log/build_page.py`. |
| `controles.json` | El título y la explicación de cada control, sacados de su código. |
| `ai-icons.json` | Los logos de Claude, Codex y Gemini (Simple Icons). |
| `create_form.gs` | El programa que vuelve a crear el formulario de avisos si se borra. |
| `form_script.py` | Arma `create_form.gs` con las preguntas que manda el plugin (`report_failure.py`). No se edita a mano el `.gs`. |

## Si se borra la planilla de respuestas

No se pierde nada: el formulario guarda todas las respuestas aparte.

1. Abrir el formulario «profe-nakama log» en Google Forms.
2. Pestaña «Respuestas», botón «Vincular con Hojas de cálculo», «Crear una hoja de cálculo nueva».
3. Decirle a Claude que cambió la planilla, para que la página del log lea la nueva.

## Si se borra el formulario

Primero, mirar la papelera de Google Drive: lo borrado se puede recuperar durante 30 días. Si ya no está:

1. Abrir https://script.google.com y crear un proyecto nuevo.
2. Borrar lo que trae y pegar todo el contenido de `create_form.gs`.
3. Elegir la función `createForm` y apretar «Ejecutar». Aceptar los permisos que pide Google.
4. Abrir el registro de ejecución: muestra la dirección del formulario nuevo, la planilla nueva y dos líneas, `FORM = …` y `FIELDS = …`.
5. Pasarle esas dos líneas a Claude: las pone en `plugins/profe-nakama/scripts/report_failure.py` y sale una versión nueva del plugin. Hasta esa versión, los avisos de los docentes no llegan a ningún lado.
