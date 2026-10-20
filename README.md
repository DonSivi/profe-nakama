```text
      ██████╗ ██████╗  ██████╗ ███████╗███████╗
      ██╔══██╗██╔══██╗██╔═══██╗██╔════╝██╔════╝
      ██████╔╝██████╔╝██║   ██║█████╗  █████╗
      ██╔═══╝ ██╔══██╗██║   ██║██╔══╝  ██╔══╝
      ██║     ██║  ██║╚██████╔╝██║     ███████╗
      ╚═╝     ╚═╝  ╚═╝ ╚═════╝ ╚═╝     ╚══════╝
███╗   ██╗ █████╗ ██╗  ██╗ █████╗ ███╗   ███╗ █████╗
████╗  ██║██╔══██╗██║ ██╔╝██╔══██╗████╗ ████║██╔══██╗
██╔██╗ ██║███████║█████╔╝ ███████║██╔████╔██║███████║
██║╚██╗██║██╔══██║██╔═██╗ ██╔══██║██║╚██╔╝██║██╔══██║
██║ ╚████║██║  ██║██║  ██╗██║  ██║██║ ╚═╝ ██║██║  ██║
╚═╝  ╚═══╝╚═╝  ╚═╝╚═╝  ╚═╝╚═╝  ╚═╝╚═╝     ╚═╝╚═╝  ╚═╝

        ⚓  Tu tripulación para crear material didáctico  ⚓
```

**Profe Nakama** es un plugin para [Claude Code](https://code.claude.com) que arma, a partir del programa de estudio del MEP, el material de una unidad de la Educación Técnica Profesional de Costa Rica: Antología, cuestionarios, prácticas, presentación, proyecto, examen y planeamiento. Todo sale en Word y PowerPoint editables, en español y con el encabezado de tu colegio.

---

## Contenido

- [Antes de instalar](#antes-de-instalar)
- [Instalar](#instalar)
- [Empezar a trabajar](#empezar-a-trabajar)
- [Recibir las actualizaciones](#recibir-las-actualizaciones)
- [Fotos para las presentaciones](#fotos-para-las-presentaciones)
- [La tripulación](#la-tripulación)
- [Desinstalar](#desinstalar)
- [Reportar un problema](#reportar-un-problema)
- [Licencia](#licencia)

## Antes de instalar

Necesitás:

- **Una suscripción de pago de Claude** (Pro, Max, Team o Enterprise). Profe Nakama funciona solo en Claude Code, que no está incluido en el plan gratuito. Tampoco funciona en el chat de claude.ai: ahí no puede crear los documentos de Word ni las presentaciones en tu computadora.
- **Claude Code**, en la app de escritorio (pestaña **Code**), en VS Code o en la terminal.
- **Python 3.9 o más reciente.** La primera vez que uses Profe Nakama te pide permiso para instalar unos componentes gratuitos (`python-docx`, `python-pptx`, `lxml`, `Pillow` y `numpy`) dentro de su propia carpeta, sin tocar el resto de la computadora.
- **Microsoft Word y PowerPoint** para abrir los documentos.

## Instalar

La instalación tiene dos pasos y se hace **una sola vez**: agregar el catálogo (*marketplace*) de Profe Nakama e instalar el plugin.

### En la terminal de Claude Code

Escribí estos dos comandos dentro de Claude Code:

```text
/plugin marketplace add DonSivi/skill-profe-nakama
/plugin install profe-nakama@profe-nakama
```

El segundo abre la ficha del plugin: elegí **Install for you (user scope)** para tenerlo en todos tus proyectos.

### En VS Code

1. En el panel de Claude Code, escribí `/plugins` para abrir **Manage plugins**.
2. En la pestaña **Marketplaces**, agregá `DonSivi/skill-profe-nakama`.
3. En la pestaña **Plugins**, buscá **profe-nakama**, presioná **Install** y elegí **Install for you**.

### En la app de escritorio

1. Agregá el catálogo una vez: en una sesión de la pestaña **Code**, escribí `/plugin marketplace add DonSivi/skill-profe-nakama` en el cuadro de texto, como si fuera un mensaje.
2. Presioná el botón **+** junto al cuadro de texto, elegí **Plugins** y luego **Add plugin**.
3. Elegí **profe-nakama** y la opción para tu cuenta.

Para comprobar que quedó instalado, escribí `/` en Claude Code: deberían aparecer las skills que empiezan con `/profe-nakama:`.

## Empezar a trabajar

Abrí Claude Code en la carpeta donde querés guardar tu material y escribí:

```text
/profe-nakama:luffy
```

O simplemente contale a Claude lo que necesitás, por ejemplo *«quiero armar el material de la unidad Internet de todo con el programa de décimo»*. Luffy te hace unas pocas preguntas, una a la vez (tu nombre, tu colegio, el programa y qué materiales querés), y va armando todo **resultado de aprendizaje por resultado de aprendizaje**, mostrándote cada parte antes de seguir.

Creá una carpeta para cada tema y abrí Claude Code en ella: ahí mismo se crean las carpetas del material (`antología/`, `cuestionarios/`, `practicas/`…). Luffy te pregunta primero si esa es la carpeta correcta. Podés moverla o cambiarle el nombre cuando quieras: Profe Nakama la sigue reconociendo. Tus datos de trabajo y tus preferencias se guardan aparte, en `~/.profe-nakama/`, y nunca dentro del plugin.

## Recibir las actualizaciones

Cuando sale una versión nueva, la recibís de una de estas formas.

**Automática (recomendada)**, se activa una sola vez:

1. En Claude Code escribí `/plugin`.
2. Andá a la pestaña **Marketplaces** y elegí **profe-nakama**.
3. Elegí **Enable auto-update**.

Desde ahí, las versiones nuevas se descargan solas al abrir Claude Code. Para usarlas en la sesión que ya tenés abierta, escribí `/reload-plugins`, o simplemente abrí una sesión nueva.

**A mano, cuando quieras:**

- En Claude Code: `/plugin` → pestaña **Marketplaces** → **profe-nakama** → **Update marketplace**.
- O: `/plugin` → pestaña **Installed** → **profe-nakama** → **Update now**.

Para ver qué cambió en cada versión, mirá el [registro de versiones](plugins/profe-nakama/CHANGELOG.md).

## Fotos para las presentaciones

- **Sin hacer nada**, las fotos salen de bancos gratuitos con licencia libre (Wikimedia Commons, Flickr y otros, a través de [Openverse](https://openverse.org)), con sus créditos anotados.
- **Si querés fotos de más calidad**, podés usar tu propia cuenta gratuita de [Unsplash](https://unsplash.com). Luffy te guía pantalla por pantalla para crear tu clave y después te abre un archivo de texto: pegás la clave, guardás y cerrás. **Nunca la escribas en el chat.** Claude no la lee ni la muestra; solo la usa el buscador de fotos. Para dejar de usarla, pedile a Luffy que te abra ese archivo y borrá la clave.

## La tripulación

| Skill | Se encarga de |
|---|---|
| `luffy` | El capitán: te recibe con un asistente, decide qué sigue y llama a los demás |
| `robin` | La Antología y su resumen |
| `usopp` | Los cuestionarios |
| `brook` | Las prácticas |
| `sanji` | El proyecto |
| `zoro` | El examen, escrito o de ejecución |
| `nami` | La presentación de PowerPoint |
| `franky` | El planeamiento |
| `chopper` | El doctor: revisa un trabajo contra todas las reglas y propone los ajustes |
| `kuma` | La limpieza: borra los archivos temporales al terminar cada etapa; cuando se lo pedís, revisa todo lo que ocupa espacio, manda lo que sobra a la Papelera y te dice cuánto liberó |

## Desinstalar

En Claude Code: `/plugin` → pestaña **Installed** → **profe-nakama** → **Uninstall**.

Tus documentos y tus preferencias en `~/.profe-nakama/` no se borran.

## Reportar un problema

Abrí un reporte en [Issues](https://github.com/DonSivi/skill-profe-nakama/issues), contando qué estabas haciendo y qué pasó. El repositorio no acepta contribuciones de código.

## Licencia

Uso permitido, sin modificación ni redistribución. **Los documentos que generás son tuyos.** El material de terceros incluido conserva su propia licencia. Ver [LICENSE](LICENSE).

## Rendimiento por versión

<!-- benchmarks:start -->

Cada versión hace el mismo trabajo de prueba (antologia-ra1, unidad-completa) en Claude Code con gentle-ai. El cambio compara **1.0.0** con la versión anterior; 🟢 es mejora y 🔴 empeora.

| | **1.0.0** | Cambio |
| --- | --- | --- |
| 💰 Costo <sub>USD</sub> | **US$ 82,53** | — |
| 🔋 Consumo <sub>miles de tokens</sub> | **182 224** | — |
| ✍️ Texto escrito por el modelo <sub>miles de tokens</sub> | **447** | — |
| ⏱️ Tiempo de trabajo <sub>minutos</sub> | **129** | — |
| 🔁 Trabajo repetido <sub>veces</sub> | **27** | — |
| ♻️ Reintentos <sub>veces</sub> | **10** | — |
| ⚠️ Errores <sub>veces</sub> | **12** | — |
| 💬 Iteraciones <sub>mensajes</sub> | **69** | — |
| ✅ Aprobado a la primera <sub>% de componentes</sub> | **—** | — |
| ✏️ Correcciones pedidas <sub>veces</sub> | **—** | — |
| 🐞 Problemas en el documento final <sub>problemas</sub> | **—** | — |

<details><summary>Por componente en 1.0.0</summary>

| Componente | 🔋 Consumo <sub>miles de tokens</sub> | ⏱️ Tiempo <sub>minutos</sub> | 🔁 Dobles | ♻️ Reintentos | Cambio en consumo |
| --- | --- | --- | --- | --- | --- |
| Orquestación | 977 | 1,2 | 0 | 2 | — |
| Antología | 13 766 | 24,6 | 24 | 0 | — |
| Resumen | 5 809 | 3,7 | 0 | 0 | — |
| Cuestionarios | 8 897 | 7,8 | 0 | 1 | — |
| Prácticas | 12 947 | 11,8 | 0 | 0 | — |
| Proyecto | 18 572 | 3 | 0 | 0 | — |
| Examen | 15 327 | 3,4 | 0 | 2 | — |
| Presentación | 98 570 | 71 | 3 | 5 | — |
| Planeamiento | 6 596 | 1,5 | 0 | 0 | — |
| Limpieza | 647 | 0,4 | 0 | 0 | — |

</details>

```mermaid
xychart-beta
    title "Consumo por versión (miles de tokens)"
    x-axis ["1.0.0"]
    bar [182224]
```

El informe completo, con cada medida por componente y versión, está en `benchmarks/report.html`.
<!-- benchmarks:end -->
