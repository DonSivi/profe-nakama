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
/plugin marketplace add DonSivi/profe-nakama
/plugin install profe-nakama@profe-nakama
```

El segundo abre la ficha del plugin: elegí **Install for you (user scope)** para tenerlo en todos tus proyectos.

### En VS Code

1. En el panel de Claude Code, escribí `/plugins` para abrir **Manage plugins**.
2. En la pestaña **Marketplaces**, agregá `DonSivi/profe-nakama`.
3. En la pestaña **Plugins**, buscá **profe-nakama**, presioná **Install** y elegí **Install for you**.

### En la app de escritorio

1. Agregá el catálogo una vez: en una sesión de la pestaña **Code**, escribí `/plugin marketplace add DonSivi/profe-nakama` en el cuadro de texto, como si fuera un mensaje.
2. Presioná el botón **+** junto al cuadro de texto, elegí **Plugins** y luego **Add plugin**.
3. Elegí **profe-nakama** y la opción para tu cuenta.

Para comprobar que quedó instalado, escribí `/` en Claude Code: debería aparecer `/profe-nakama:luffy`.

## Empezar a trabajar

Abrí Claude Code en la carpeta donde querés guardar tu material y escribí:

```text
/profe-nakama:luffy
```

O contale a Claude lo que necesitás **nombrando a profe-nakama**, por ejemplo *«profe-nakama, quiero armar el material de la unidad Internet de todo con el programa de décimo»*. Sin el nombre «profe-nakama» (o «profe nakama»), Claude no usa el plugin: así nunca se activa por error en tus otros trabajos. El nombre hace falta solo para empezar: una vez que la carpeta del tema existe, cada vez que abras Claude Code en ella te atiende Luffy sin nombrarlo (por ejemplo *«sigamos»*, *«revisá la presentación»* o *«limpiá los temporales»*), y dentro de una misma conversación tampoco hace falta repetirlo. Luffy te hace unas pocas preguntas, una a la vez (tu nombre, tu colegio, el programa y qué materiales querés), y va armando todo **resultado de aprendizaje por resultado de aprendizaje**, mostrándote cada parte antes de seguir.

Creá una carpeta para cada tema y abrí Claude Code en ella: ahí mismo se crean las carpetas del material (`antología/`, `cuestionarios/`, `practicas/`…). Luffy te pregunta primero si esa es la carpeta correcta. Podés moverla o cambiarle el nombre cuando quieras: Profe Nakama la sigue reconociendo. Tus datos de trabajo y tus preferencias se guardan aparte, en `~/.profe-nakama/`, y nunca dentro del plugin.

Después te pregunta qué querés hacer, con preguntas de opciones:

1. **La Antología**, que es la base de todo: crearla o usar una que ya tengas. Sin Antología no se puede seguir, porque todos los demás documentos salen de ella.
2. **El Plan de práctica pedagógica:** si lo querés, también se hacen las prácticas, los cuestionarios y la presentación, porque el plan se arma con ellos.
3. **Los demás documentos:** el examen y el proyecto siempre se ofrecen; las prácticas, los cuestionarios y la presentación, solo si no elegiste el plan.

Se arma en este orden:

1. la Antología, resultado de aprendizaje por resultado de aprendizaje, cada uno con su cuestionario, y después el resumen;
2. la presentación completa;
3. las prácticas de cada resultado de aprendizaje;
4. el examen y el proyecto;
5. el plan.

Las prácticas, el examen y el proyecto cubren solo lo que la presentación explica, porque es lo que vas a dar en clase. Si no pediste la presentación, cubren todos los temas de la Antología.

Podés cambiar de idea en cualquier momento: si después pedís el plan, Luffy te dice qué falta hacer antes; si pedís el proyecto cuando el plan ya está hecho, te pregunta si querés sumarlo al plan; y si terminás todo menos el plan, te ofrece hacerlo. Nunca arranca un documento sin preguntarte.

## Modelo recomendado

Para que Profe Nakama funcione bien y gaste menos, conviene trabajar con **Sonnet** y esfuerzo **medio**. Cada integrante de la tripulación ya trae su propio modelo; esto es solo para la conversación con Luffy.

- **En la app de escritorio:** en el selector de modelo, a la derecha, debajo del cuadro donde escribís, elegí Sonnet y, en la sección «Effort», el esfuerzo medio.
- **En la terminal:** escribí `/model sonnet` y después `/effort medium` en el chat.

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
- **Si querés fotos de más calidad**, podés usar tu propia cuenta gratuita de [Unsplash](https://unsplash.com). Luffy te guía pantalla por pantalla para crear tu clave y después te abre un archivo de texto: pegás la clave, guardás y cerrás. **Nunca la escribas en el chat.** Claude no la lee ni la muestra; solo la usa el buscador de fotos. Para dejar de usarla, pedile a Luffy que te abra ese archivo y borrá la clave. Ese archivo (`~/.profe-nakama/preferences/configuracion.txt`) es el único lugar donde Profe Nakama busca la clave: si no está ahí, es como si no existiera y se usan los bancos gratuitos.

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

## Plazos, límites y controles

Profe Nakama trabaja con reglas fijas. Acá están todas las que tienen un número, un plazo o un archivo de por medio, para que sepas qué esperar.

### Qué se guarda y cuánto tiempo

| Qué | Dónde | Cuánto dura |
| --- | --- | --- |
| **Tus documentos** | La carpeta del tema (`antología/`, `practicas/`…) | Siempre: son tuyos y nada los borra |
| **Copia de la Antología y de la presentación** mientras se aprueban de a un resultado de aprendizaje | `~/.profe-nakama/topics/<tema>/approved/` | Una sola copia de cada una, que reemplaza a la anterior. Kuma la borra cuando el tema termina. Si el tema no tiene cambios hace **más de 30 días**, cuando le pedís a Kuma que limpie te pregunta si las borra; nunca las borra sin preguntar |
| **Respaldo antes de cambiar un documento entregado** | `~/.profe-nakama/backups/` | Una sola copia por documento: la versión anterior al último cambio. Si decís *«volvé a como estaba»*, se recupera |
| **Borradores** (cada documento antes de llegar a tu carpeta) | `~/.profe-nakama/topics/<tema>/drafts/` | Hasta que apruebes la etapa: después Kuma los borra |
| **Vistas previas de las diapositivas y búsquedas de fotos** | `~/.profe-nakama/topics/<tema>/previews/` y `candidates/` | Hasta que apruebes la etapa: después Kuma los borra |
| **Registro del tema**: qué está aprobado, qué decidiste y qué sigue | `~/.profe-nakama/topics/<tema>/tracker.md` | Lo que dura el tema. Luffy lo actualiza después de cada etapa aprobada |
| **Tus datos** (nombre, colegio, escudo) y **la clave de Unsplash** | `~/.profe-nakama/preferences/` | Siempre, hasta que los cambies |
| **Tus preferencias de un tema** | `~/.profe-nakama/topics/<tema>/preferences.md` | Lo que dura el tema |
| **La marca del tema** | Un archivo oculto `.profe-nakama` en la carpeta del tema | Siempre: así Profe Nakama reconoce la carpeta aunque la muevas o le cambies el nombre |

### Límites para no gastar de más

- **Correcciones automáticas:** si un documento no pasa los controles, se corrige solo **2 veces como máximo**. Si sigue fallando, Luffy te lo dice con la lista de lo que falta, sin seguir dando vueltas.
- **Una herramienta que falla:** **2 intentos** como máximo; después se detiene y te avisa.
- **Arreglos que pedís:** se corrige solo lo que señalaste, nunca lo que ya aprobaste. Si otra parte parece necesitar el mismo arreglo, te pregunta antes.
- **Un documento a la vez:** se arma uno, te lo muestra y espera tu visto bueno antes del siguiente.
- **Conversaciones largas:** cuando Claude compacta la conversación (la resume para seguir), Luffy recupera el registro del tema completo, así no se pierde lo aprobado ni lo que decidiste.

### Cómo se miden los documentos

**Presentación**
- Entre **10 y 20 diapositivas de contenido** por resultado de aprendizaje (lo ideal, de 10 a 14). Pasarse se justifica en la propuesta, y una diapositiva se divide en dos solo cuando hace falta de verdad.
- **80 palabras** como máximo por diapositiva, sin contar el título.
- Texto de contenido de **20 a 22 puntos**, siempre del mismo tamaño en toda la presentación.
- Como máximo **4 estilos de letra** por diapositiva. La negrita dentro de un texto no cuenta como estilo aparte.
- Un texto destacado mide como máximo el **80 % del título** (con un título de 34 puntos, hasta 27).
- Tablas cortas: cada celda ocupa **1 o 2 líneas** y la tabla entera tiene unas **60 palabras** como máximo.
- Fotos repartidas entre hombres, mujeres, grupos y escenas sin personas: como máximo **2 seguidas** del mismo tipo.
- Cada resultado de aprendizaje tiene al menos **una diapositiva con imagen** y **una con el fondo invertido**.
- Todo entra animado, de a un elemento: cada elemento con texto para explicar va en su propio clic.

**Propuesta de diseño**
- **3 direcciones** de verdad distintas: si dos usan colores casi iguales, no se muestran.
- Si rechazás una ronda, las nuevas direcciones no repiten los colores principales de las rechazadas.
- Portada solo con la unidad y tu nombre.

**Todas las tablas**
- Todas las celdas, títulos incluidos, van con alineación vertical al centro.

**Prácticas, proyecto y examen**
- Hasta **3 partes**, con una sola consigna por parte salvo que haga falta más.
- El caso ocupa **al menos 4 líneas**, y cada pregunta escrita tiene **al menos 2 líneas** para responder.
- Asocie como máximo **5 pares**.
- Ninguna pregunta, tabla ni ejercicio queda partido entre dos páginas.
- Una tabla tiene como máximo **15 filas**, nunca se parte ni sigue en otra tabla, y la misma tabla no se reparte entre dos puntos seguidos.
- Las columnas con texto dado reciben solo lo que su texto necesita para ir en una línea, y el resto va a la columna donde escribe el estudiante. Si así el texto dado no entra en una línea, la columna del estudiante mide justo lo que se escribe en ella: una letra o un número (**0,45 pulgadas**), una palabra (**1,4**), una frase (**2,4**, con filas de **0,6** de alto) o dos o tres frases (**3,2**, con filas de **0,9**). Nunca se corta una palabra del título, y una fila para escribir nunca baja de **0,45 pulgadas**.
- Si una tabla no entra, primero se recorta a las filas que entran, salvo que sea un conjunto que solo funciona completo (como las letras de una técnica): entonces se pregunta de otra forma.
- Las líneas que van debajo de una lista llevan arriba un rótulo que dice qué se escribe en ellas, y una actividad que se hace en clase sin escribir no lleva líneas.
- Ningún hueco mayor al **15 %** de una página, y ninguna página de la práctica con menos del **20 %** de contenido.
- Si un solo ejercicio queda en la última hoja de la práctica, con menos de la **mitad** de la hoja usada, se suprime (con su fila de la rúbrica).
- La rúbrica cabe en **una página**; las respuestas correctas ocupan las páginas que necesiten.
- **En grupos:** cada vez se pregunta la distribución, que puede ser desigual. Hay un caso por grupo con su bloque de respuestas, y los grupos tienen que sumar la cantidad de estudiantes de la sección.
- **Variedad:** si **3 de cada 4** casos son de tu especialidad, los siguientes se buscan en otras profesiones u oficios.

### Controles automáticos

- **Antes de empezar cada paso:** se comprueba que el documento a cambiar no esté abierto en Word o PowerPoint, que estén los archivos necesarios, los componentes, las fuentes de la presentación y, si hay fotos, que el banco de fotos responda. Si algo falla, Luffy te dice qué hacer y espera.
- **Antes de entregarte un documento:** pasa por todos los controles de su tipo. Solo llega a tu carpeta si sale **«APROBADO»**; si no, se queda en borradores y se corrige. Ningún control se puede saltar.
- **Archivos de más:** se revisa que no aparezcan copias, respaldos ni carpetas que ninguna regla pide, en tu carpeta ni en la carpeta oculta. Si aparece algo, te lo dice y te pregunta antes de borrar.
- **Al retomar un tema:** se comparan las versiones de tus documentos con la actual. Si las reglas cambiaron, Luffy te pregunta si querés que Chopper los revise. Si solo hubo arreglos que corresponden a tu IA, corren los controles automáticos en silencio, y Luffy te habla solo si encuentran algo. Cada documento guarda la versión y la IA con que se hizo (Claude, Codex o Gemini).
- **El plugin no se modifica desde un trabajo:** es igual para todos los docentes, y nada de lo que se haga en tu trabajo lo puede cambiar.

## Desinstalar

En Claude Code: `/plugin` → pestaña **Installed** → **profe-nakama** → **Uninstall**.

Tus documentos y tus preferencias en `~/.profe-nakama/` no se borran.

## Reportar un problema

Abrí un reporte en [Issues](https://github.com/DonSivi/profe-nakama/issues), contando qué estabas haciendo y qué pasó. El repositorio no acepta contribuciones de código.

## Licencia

Uso permitido, sin modificación ni redistribución. **Los documentos que generás son tuyos.** El material de terceros incluido conserva su propia licencia. Ver [LICENSE](LICENSE).

## Rendimiento por versión

<!-- benchmarks:start -->
_Todavía no hay una versión estable medida._
<!-- benchmarks:end -->
