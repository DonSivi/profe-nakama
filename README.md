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

- **Claude Code**, en la terminal, en la app de escritorio (pestaña **Code**) o en VS Code.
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

1. Agregá el catálogo una vez, desde una sesión de la pestaña **Code**, con `/plugin marketplace add DonSivi/skill-profe-nakama` (o desde una terminal de tu computadora con `claude plugin marketplace add DonSivi/skill-profe-nakama`).
2. Presioná el botón **+** junto al cuadro de texto, elegí **Plugins** y luego **Add plugin**.
3. Elegí **profe-nakama** y la opción para tu cuenta.

### Desde la terminal de tu computadora (sin abrir Claude Code)

```bash
claude plugin marketplace add DonSivi/skill-profe-nakama
claude plugin install profe-nakama@profe-nakama
```

Para comprobar que quedó instalado, escribí `/` en Claude Code: deberían aparecer las skills que empiezan con `/profe-nakama:`.

## Empezar a trabajar

Abrí Claude Code en la carpeta donde querés guardar tu material y escribí:

```text
/profe-nakama:luffy
```

O simplemente contale a Claude lo que necesitás, por ejemplo *«quiero armar el material de la unidad Internet de todo con el programa de décimo»*. Luffy te hace unas pocas preguntas, una a la vez (tu nombre, tu colegio, el programa y qué materiales querés), y va armando todo **resultado de aprendizaje por resultado de aprendizaje**, mostrándote cada parte antes de seguir.

Los documentos quedan en la carpeta `trabajos/` de donde abriste Claude Code. Tus datos y preferencias se guardan aparte, en `~/.profe-nakama/`, y nunca dentro del plugin.

## Recibir las actualizaciones

Cuando sale una versión nueva, la recibís de una de estas formas.

**Automática (recomendada)**, se activa una sola vez:

1. En Claude Code escribí `/plugin`.
2. Andá a la pestaña **Marketplaces** y elegí **profe-nakama**.
3. Elegí **Enable auto-update**.

Desde ahí, las versiones nuevas se descargan solas al abrir Claude Code. Para usarlas en la sesión que ya tenés abierta, escribí `/reload-plugins`, o simplemente abrí una sesión nueva.

**A mano, cuando quieras:**

- En Claude Code: `/plugin` → pestaña **Marketplaces** → **profe-nakama** → **Update marketplace**.
- O desde la terminal de tu computadora:

  ```bash
  claude plugin update profe-nakama@profe-nakama
  ```

Para ver qué cambió en cada versión, mirá el [registro de versiones](plugins/profe-nakama/CHANGELOG.md).

## Fotos para las presentaciones

- **Sin hacer nada**, las fotos salen de bancos gratuitos con licencia libre (Wikimedia Commons, Flickr y otros, a través de [Openverse](https://openverse.org)), con sus créditos anotados.
- **Si querés fotos de más calidad**, podés usar tu propia cuenta gratuita de [Unsplash](https://unsplash.com). Luffy te guía pantalla por pantalla para crear tu clave y te pide que la pegues **en la terminal de tu computadora, no en el chat**: queda guardada en tus preferencias, solo para tu usuario, y Claude nunca la lee ni la muestra. Para dejar de usarla, borrá el archivo `~/.profe-nakama/preferencias/unsplash.key`.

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

## Desinstalar

En Claude Code: `/plugin` → pestaña **Installed** → **profe-nakama** → **Uninstall**. O desde la terminal de tu computadora:

```bash
claude plugin uninstall profe-nakama@profe-nakama
```

Tus documentos y tus preferencias en `~/.profe-nakama/` no se borran.

## Reportar un problema

Abrí un reporte en [Issues](https://github.com/DonSivi/skill-profe-nakama/issues), contando qué estabas haciendo y qué pasó. El repositorio no acepta contribuciones de código.

## Licencia

Uso permitido, sin modificación ni redistribución. **Los documentos que generás son tuyos.** El material de terceros incluido conserva su propia licencia. Ver [LICENSE](LICENSE).
