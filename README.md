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

        ⚓  Su tripulación para crear material didáctico  ⚓
```

**Profe Nakama** es un plugin para [Claude Code](https://code.claude.com) que arma, a partir del programa de estudio del MEP, el material de una unidad de la Educación Técnica Profesional de Costa Rica: Antología, cuestionarios, prácticas, presentación, proyecto, examen y planeamiento. Todo sale en Word y PowerPoint editables, en español y con el encabezado de su colegio.

---

## Contenido

- [Antes de instalar](#antes-de-instalar)
- [Instalar](#instalar)
- [Empezar a trabajar](#empezar-a-trabajar)
- [Llevar el material a otra computadora](#llevar-el-material-a-otra-computadora)
- [Modelo recomendado](#modelo-recomendado)
- [Recibir las actualizaciones](#recibir-las-actualizaciones)
- [Fotos para las presentaciones](#fotos-para-las-presentaciones)
- [La tripulación](#la-tripulación)
- [Plazos, límites y controles](#plazos-límites-y-controles)
- [Desinstalar](#desinstalar)
- [Reportar un problema](#reportar-un-problema)
- [Licencia](#licencia)

## Antes de instalar

Necesita:

- **Una suscripción de pago de Claude** (Pro, Max, Team o Enterprise). Profe Nakama funciona solo en Claude Code, que no está incluido en el plan gratuito. Tampoco funciona en el chat de claude.ai: ahí no puede crear los documentos de Word ni las presentaciones en su computadora.
- **Claude Code**, en la app de escritorio (pestaña **Code**), en VS Code o en la terminal.
- **Microsoft Word y PowerPoint** para abrir y editar los documentos. Es lo único que admite Profe Nakama: Google Docs, Google Slides y otros programas no se usan, porque el plugin no está probado con ellos y al guardar podrían cambiar los documentos.
- **Conexión a internet la primera vez.** No hace falta instalar nada más a mano, ni siquiera Python: funciona igual en Mac y en Windows.

### La primera vez

La primera vez que use Profe Nakama, se prepara solo, sin preguntarle nada, porque todo lo que instala es necesario para crear los documentos. Antes le avisa: «Profe-nakama se está preparando por primera vez en esta computadora; puede tardar unos minutos.»

- **Qué instala:** descarga solo lo que necesita: [uv](https://docs.astral.sh/uv/) (una herramienta gratuita que instala Python), Python y los componentes que arman los documentos (`python-docx`, `python-pptx`, `lxml`, `Pillow` y `numpy`). Todo queda dentro de la carpeta de datos del plugin: no pide permisos de administrador, no cambia la configuración de la computadora y no toca otros programas. La descarga se comprueba antes de usarla, para asegurar que es la versión oficial. Puede tardar unos minutos y no muestra mensajes mientras tanto. Las siguientes veces ya no descarga nada.
- **Si la red no permite la descarga** (por ejemplo, la red de un colegio que bloquea descargas), Profe Nakama usa el Python de la computadora si tiene uno reciente. Si no lo tiene, le dice: «No se pudo preparar profe-nakama en esta computadora, porque la red no permitió descargar lo que necesita. Por favor, conéctese a otra red y vuelva a abrir profe-nakama.».
- **Si el plugin se daña** (le falta un archivo propio), Profe Nakama lo reinstala solo y le pide: «Se reparó profe-nakama. Por favor, cierre Claude Code y vuelva a abrirlo en esta carpeta para continuar.».

## Instalar

La instalación tiene dos pasos y se hace **una sola vez**: agregar el catálogo (*marketplace*) de Profe Nakama e instalar el plugin.

### En la terminal de Claude Code

Escriba estos dos comandos dentro de Claude Code:

```text
/plugin marketplace add DonSivi/profe-nakama
/plugin install profe-nakama@profe-nakama
```

El segundo abre la ficha del plugin: elija **Install for you (user scope)** para tenerlo en todos sus proyectos.

### En VS Code

1. En el panel de Claude Code, escriba `/plugins` para abrir **Manage plugins**.
2. En la pestaña **Marketplaces**, agregue `DonSivi/profe-nakama`.
3. En la pestaña **Plugins**, busque **profe-nakama**, presione **Install** y elija **Install for you**.

### En la app de escritorio

1. Agregue el catálogo una vez: en una sesión de la pestaña **Code**, escriba `/plugin marketplace add DonSivi/profe-nakama` en el cuadro de texto, como si fuera un mensaje.
2. Presione el botón **+** junto al cuadro de texto, elija **Plugins** y luego **Add plugin**.
3. Elija **profe-nakama** y la opción para su cuenta.

Para comprobar que quedó instalado, escriba `/` en Claude Code: debería aparecer `/profe-nakama:luffy`.

## Empezar a trabajar

Abra Claude Code en la carpeta donde desea guardar su material y escriba:

```text
/profe-nakama:luffy
```

O cuéntele a Claude lo que necesita **nombrando a profe-nakama**, por ejemplo *«profe-nakama, quiero armar el material de la unidad Internet de todo con el programa de décimo»*. Sin el nombre «profe-nakama» (o «profe nakama»), Claude no usa el plugin: así nunca se activa por error en sus otros trabajos. El nombre hace falta solo para empezar: una vez que la carpeta del material existe, cada vez que abra Claude Code en ella lo atiende Luffy sin nombrarlo (por ejemplo *«sigamos»*, *«revise la presentación»* o *«limpie los temporales»*), y dentro de una misma conversación tampoco hace falta repetirlo. Luffy le hace unas pocas preguntas, una a la vez (su nombre, su colegio, el programa y qué materiales desea), y va armando todo **resultado de aprendizaje por resultado de aprendizaje**, mostrándole cada parte antes de seguir.

Cree una carpeta para el material de cada unidad y abra Claude Code en ella: ahí mismo se crean las carpetas del material (`antología/`, `cuestionarios/`, `practicas/`…). Luffy le pregunta primero si esa es la carpeta correcta. Puede moverla, cambiarle el nombre o llevarla a otra computadora cuando quiera: Profe Nakama la sigue reconociendo (consulte [Llevar el material a otra computadora](#llevar-el-material-a-otra-computadora)). Sus datos de trabajo y sus preferencias se guardan aparte, en `~/.profe-nakama/`, y nunca dentro del plugin.

Después le pregunta qué desea hacer, con preguntas de opciones:

1. **La Antología**, que es la base de todo: crearla o usar una que ya tenga. Sin Antología no se puede seguir, porque todos los demás documentos salen de ella.
2. **El Plan de práctica pedagógica:** si lo desea, también se hacen las prácticas, los cuestionarios y la presentación, porque el plan se arma con ellos.
3. **Los demás documentos:** el examen y el proyecto siempre se ofrecen; las prácticas, los cuestionarios y la presentación, solo si no eligió el plan.

Se arma en este orden:

1. la Antología, resultado de aprendizaje por resultado de aprendizaje, cada uno con su cuestionario si lo eligió, y después el resumen;
2. la presentación completa;
3. las prácticas de cada resultado de aprendizaje;
4. el examen y el proyecto;
5. el plan.

Las prácticas, el examen y el proyecto cubren solo lo que la presentación explica, porque es lo que usted va a dar en clase. Si no pidió la presentación, cubren todos los temas de la Antología.

Puede cambiar de idea en cualquier momento: si después pide el plan, Luffy le dice qué falta hacer antes; si pide el proyecto cuando el plan ya está hecho, le pregunta si desea sumarlo al plan; y si termina todo menos el plan, le ofrece hacerlo. Nunca arranca un documento sin preguntarle.

### Cómo le habla Profe Nakama

- **Siempre con las mismas preguntas.** Todo lo que Profe Nakama le pregunta o le avisa es un texto fijo, revisado de antemano, en español neutro y de usted, casi siempre con opciones para elegir con un clic. Si alguna vez aparece una situación que ningún texto fijo cubre, Luffy le hace su propia pregunta y le avisa al creador del plugin (si usted lo permitió), para que la próxima versión tenga un texto fijo para ese caso.
- **Cada documento empieza igual:** «Ahora es turno de <documento> del RA <n>.», y después la propuesta. En la presentación, el diseño empieza con «Ahora es turno del diseño de la presentación.» y el contenido de las diapositivas, con «Esta es la propuesta de contenido de las diapositivas del RA <n>.».
- **Cada documento termina igual:** «<Documento> está listo: <archivo>, en la carpeta «<carpeta>». ¿Lo aprueba?», con **Aprobar** o **Pedir cambios**. Si pide cambios, le pregunta qué desea cambiar, lo corrige en silencio y se lo vuelve a mostrar.
- **Nunca sigue solo:** después de aprobar, le pregunta «¿Comenzamos con <lo siguiente>?». Si elige **Más tarde**, el material queda guardado: cuando desee seguir, abra Claude Code en esa carpeta y pídale que siga.
- **Sin mensajes de avance:** no llena el chat con «estoy trabajando en…». Le habla cuando necesita algo de usted o cuando un documento está listo.
- **Las fallas no son su problema:** si una herramienta del plugin falla, Profe Nakama busca otro camino por su cuenta y no lo molesta con detalles técnicos.

## Llevar el material a otra computadora

Al crear el material, Profe Nakama le avisa que va a guardar en la carpeta un archivo llamado **«Nakama»** (`Nakama.txt`). Ahí se guarda el avance del material: qué está aprobado, qué decidió, sus preferencias de ese material y lo que hace falta para seguir armando o corregir cada documento, incluidas las revisiones que dejó guardadas. Es el único archivo de Profe Nakama en su carpeta, además de sus documentos.

- **No lo borre ni lo modifique.** Su primera línea se lo recuerda. Si alguien lo cambia, Profe Nakama ya no puede leer el avance guardado ahí y sigue con lo que muestran los documentos.
- **Para seguir en otra computadora, copie la carpeta completa** (en una memoria USB, en la nube o como prefiera) y abra Claude Code en la copia, con Profe Nakama instalado. Luffy retoma el mismo material donde lo dejó, sin repetir las preguntas del inicio. Si copia solo algunos documentos, sin «Nakama», el avance no viaja con ellos.
- **Si se borra, se vuelve a crear.** Cada vez que trabaja en la carpeta, Profe Nakama lo mantiene al día; si falta, lo crea de nuevo a partir de lo que tiene guardado en esa computadora y de los documentos, y Chopper le avisa cuando lo vuelve a crear. Cada documento que entrega Profe Nakama lleva por dentro el número de su material.
- **Kuma nunca lo borra**, ni siquiera cuando le pide que limpie.

## Modelo recomendado

Para que Profe Nakama funcione bien y gaste menos, conviene trabajar con **Sonnet** y esfuerzo **medio**. Cada integrante de la tripulación ya trae su propio modelo; esto es solo para la conversación con Luffy.

- **En la app de escritorio:** en el selector de modelo, a la derecha, debajo del cuadro donde escribe, elija Sonnet y, en la sección «Effort», el esfuerzo medio.
- **En la terminal:** escriba `/model sonnet` y después `/effort medium` en el chat.

## Recibir las actualizaciones

No tiene que activar nada. **Una vez por día**, la primera vez que le escribe a Profe Nakama en la carpeta de un material, revisa si hay una versión nueva publicada (por fecha del calendario: si la última revisión fue el domingo, el lunes vuelve a revisar). Si la hay, le pregunta: «Hay una versión nueva de profe-nakama. ¿Desea actualizarla ahora?». Nunca a mitad de un documento: si está haciendo, revisando o corrigiendo uno, se lo pregunta justo después de que lo apruebe.

- **Sí, actualizar (recomendado):** se actualiza solo y le pide que cierre Claude Code y lo vuelva a abrir en esa carpeta.
- **Ahora no:** sigue trabajando con la versión que tiene, y se lo vuelve a preguntar al día siguiente.

La revisión no muestra mensajes. Sin internet, no dice nada y lo intenta de nuevo en el siguiente mensaje. Así, usted decide cada actualización: Claude Code deja apagadas por seguridad las actualizaciones automáticas de catálogos que no son oficiales, como este, y no hace falta encenderlas.

**A mano, cuando quiera:**

- En Claude Code: `/plugin` → pestaña **Marketplaces** → **profe-nakama** → **Update marketplace**.
- O: `/plugin` → pestaña **Installed** → **profe-nakama** → **Update now**.

Para ver qué cambió en cada versión, consulte el [registro de versiones](plugins/profe-nakama/CHANGELOG.md).

## Fotos para las presentaciones

- **Sin hacer nada**, las fotos salen de bancos gratuitos con licencia libre (Wikimedia Commons, Flickr y otros, a través de [Openverse](https://openverse.org)), con sus créditos anotados.
- **Si desea fotos de más calidad**, puede usar su propia cuenta gratuita de [Unsplash](https://unsplash.com). Luffy lo guía pantalla por pantalla para crear su clave y después le abre un archivo de texto: pega la clave, guarda y cierra. **Nunca la escriba en el chat.** Claude no la lee ni la muestra; solo la usa el buscador de fotos. Para dejar de usarla, pídale a Luffy que le abra ese archivo y borre la clave. Ese archivo (`~/.profe-nakama/preferences/configuracion.txt`) es el único lugar donde Profe Nakama busca la clave: si no está ahí, es como si no existiera y se usan los bancos gratuitos.

## La tripulación

| Skill | Se encarga de |
|---|---|
| `luffy` | El capitán: lo recibe con un asistente, decide qué sigue y llama a los demás |
| `robin` | La Antología y su resumen |
| `usopp` | Los cuestionarios |
| `brook` | Las prácticas |
| `sanji` | El proyecto |
| `zoro` | El examen, escrito o de ejecución |
| `nami` | La presentación de PowerPoint |
| `franky` | El planeamiento |
| `chopper` | El doctor: revisa un material contra todas las reglas y propone los ajustes |
| `kuma` | La limpieza: borra en silencio los archivos temporales al terminar cada etapa; cuando usted se lo pide, revisa todo lo que ocupa espacio, manda lo que sobra a la Papelera y le dice cuántos archivos envió y cuánto espacio liberó. Si la Papelera no acepta algo, eso queda donde estaba y se intenta de nuevo la próxima vez; nunca se borra para siempre |

## Plazos, límites y controles

Profe Nakama trabaja con reglas fijas. Aquí están todas las que tienen un número, un plazo o un archivo de por medio, para que sepa qué esperar.

### Qué se guarda y cuánto tiempo

| Qué | Dónde | Cuánto dura |
| --- | --- | --- |
| **Sus documentos** | La carpeta del material (`antología/`, `practicas/`…) | Siempre: son suyos y nada los borra |
| **Copia de la Antología y de la presentación** mientras se aprueban de a un resultado de aprendizaje | `~/.profe-nakama/topics/<tema>/approved/` | Una sola copia de cada una, que reemplaza a la anterior. Kuma la borra cuando el material termina. Si el material no tiene cambios hace **más de 30 días**, cuando le pide a Kuma que limpie, las manda a la Papelera |
| **Respaldo antes de cambiar un documento entregado** | `~/.profe-nakama/backups/` | Una sola copia por documento: la versión anterior al último cambio. Si dice *«vuelva a como estaba»*, se recupera |
| **Borradores** (cada documento antes de llegar a su carpeta) | `~/.profe-nakama/topics/<tema>/drafts/` | Hasta que apruebe la etapa: después Kuma los borra |
| **Vistas previas de las diapositivas y búsquedas de fotos** | `~/.profe-nakama/topics/<tema>/previews/` y `candidates/` | Hasta que apruebe la etapa: después Kuma los borra |
| **Registro del material**: qué está aprobado, qué decidió y qué sigue | `~/.profe-nakama/topics/<tema>/tracker.md` | Lo que dura el material. Luffy lo actualiza después de cada etapa aprobada |
| **Sus datos** (nombre, colegio, escudo) y **la clave de Unsplash** | `~/.profe-nakama/preferences/` | Siempre, hasta que los cambie |
| **Sus preferencias de un material** | `~/.profe-nakama/topics/<tema>/preferences.md` | Lo que dura el material |
| **Fotos de la presentación** | Las fotos viajan dentro de la presentación entregada. Los originales descargados quedan en `~/.profe-nakama/topics/<tema>/images/`, solo en la computadora que los descargó; de las fotos, `Nakama.txt` lleva únicamente la lista de créditos (`images/index.json`), los marcos que pone usted y `images/placed.json`, el registro de las imágenes que puso el plugin | Lo que dura el material. Con ese registro, en cualquier computadora el plugin distingue sus fotos de las que usted puso o cambió, y nunca toca las suyas. Al corregir una diapositiva, sus fotos vuelven desde la presentación entregada; una foto cuyo archivo no está en la carpeta se vuelve a buscar |
| **Marcos de fotos que pone usted** («No, las busco yo») | `~/.profe-nakama/topics/<tema>/images/teacher-photos.json` | Lo que dura el material: esos marcos nunca se buscan ni se cuentan como fotos pendientes |
| **Aviso de forzado ya enviado** | `forzado-avisado.txt`, junto a cada archivo de preferencias | Mientras exista esa preferencia: así el aviso de que se forzó llega una sola vez |
| **Nakama.txt**: el avance del material | Un archivo visible, `Nakama.txt`, en la carpeta del material | Siempre: así Profe Nakama reconoce la carpeta aunque la mueva, le cambie el nombre o la lleve a otra computadora. Se actualiza solo y, si se borra, se vuelve a crear. Lo que lleva no depende de las carpetas de la computadora: incluye los íconos y las fuentes de la presentación. No lleva las fotos, que viajan dentro de la presentación entregada. Si la carpeta oculta de una computadora no los tiene, los recupera de ahí sin cambiar nada de lo que ya tiene. Kuma nunca lo borra |
| **El número del material, dentro de cada documento** | Una propiedad invisible del documento (no se ve en la página), escrita al entregarlo | Lo que dura el documento. Si se borra «Nakama», Profe Nakama reconoce la carpeta solo cuando todos sus documentos nombran el mismo material y este sigue en esta computadora; si nombran varios, o uno que ya tiene otra carpeta, no adivina y se lo pregunta. Un documento hecho antes de esto lo recibe la próxima vez que Profe Nakama lo cambie |
| **A nombre de quién es el material**: su nombre, su colegio y su escudo | `~/.profe-nakama/topics/<tema>/identity.json` y `identity-crest.png`, y viajan en `Nakama.txt` | Lo que dura el material. Se escriben una sola vez, al empezar; solo cambian si usted lo pide o responde la pregunta fija. El escudo debe ser una imagen PNG o JPG (un EMF o WMF no sirve). Kuma nunca los borra |
| **Documentos que no se pudieron cambiar** al pasar el material a otro nombre o colegio (un renglón escrito a mano, un escudo colocado a mano, o un documento de una versión anterior que hoy no pasa los controles) | Anotados en `identity.json`, y viajan en `Nakama.txt` | Se le recuerdan con un mensaje fijo cada vez que retoma el material, hasta que responde «No, así está bien», el documento ya coincide con el resto del material o usted pide forzar el cambio |
| **Sus preferencias generales que el material necesita** | Un segundo bloque dentro de `Nakama.txt` y `~/.profe-nakama/preferences/removed.txt` | Las que usted guardó para todos los materiales y usa este material, para ofrecérselas en otra computadora con una sola pregunta. Una que usted quitó o rechazó nunca se vuelve a ofrecer |
| **Imágenes propias del diseño** (por ejemplo, la textura de un fondo) | `~/.profe-nakama/topics/<tema>/presentation/`, y viajan en `Nakama.txt` | Lo que dura el material. Entre todas pesan como máximo **2 MB**: si pesan más, el programa achica solo los fondos del diseño, en JPEG calidad **92** y, si hace falta, **75**, nunca menos |
| **Fuentes de la presentación** | `~/.profe-nakama/topics/<tema>/fonts/`, y viajan en `Nakama.txt`, tal cual, sin límite de peso | Lo que dura el material: en otra computadora, o si la carpeta oculta se pierde o no se copió, el programa las devuelve idénticas, sin descargar nada y sin que cambien las medidas de las diapositivas; solo escribe de vuelta las que una presentación puede incrustar. Un material hecho con una versión anterior no las llevaba: entonces el programa las recupera de la presentación entregada, y solo las que esta trae enteras. Si ni así hay una familia que el diseño nombra, la presentación se detiene diciendo cuál falta, y hay tres salidas: copiarla del sistema, descargar la misma familia o elegir otra por los mismos criterios del diseño (las diapositivas ya entregadas conservan la fuente anterior) |
| **Íconos de la presentación** | Los cinco juegos (Lucide, Phosphor, Tabler, Material Symbols e Iconoir) vienen dentro del plugin, en `icon-sets/`, con su licencia, su versión fijada y el hash de su paquete de npm: no se descarga nada y no hace falta conexión. Cada ícono que usa una presentación se copia en `~/.profe-nakama/topics/<tema>/icons/`, que viaja en `Nakama.txt` | Lo que dura el material: el tema conserva exactamente los íconos con que se armó, aunque el plugin cambie de versión. Los cinco juegos pesan en total unos **2,4 MB**; un tema guarda solo los que usa. El programa los dibuja él mismo, sin ningún programa externo. Un nombre que el juego no tiene deja esas tarjetas sin íconos y se avisa al creador; nami revisa los nombres con `pptx_icons.py find` antes de armar |

### Límites para no gastar de más

- **Fotos:** cada foto trae desde el guion **3 búsquedas** de **1 o 2 palabras**, de la más precisa a la más general. La primera se busca en el primer banco (Unsplash si tiene su clave, después Openverse y Wikimedia Commons); solo si ahí no sale una foto que sirva pasa al banco siguiente, y solo si fracasó en todos se prueba la segunda, y así con la tercera. Apenas sale una foto que sirve, la búsqueda termina: como máximo **6 búsquedas** por foto, o **9** con Unsplash. Cada foto tiene que cubrir su marco con **1,5 píxeles por cada píxel del diseño** (una foto que ocupa toda la diapositiva, 1920 × 1080). Si ningún banco da una foto adecuada, el marco queda con la imagen de muestra. Al poner las fotos en la presentación entregada, el programa recorta cada una a la forma del marco tal como está ahora; si en una diapositiva suya el marco se agrandó y la foto queda con menos de **1,5 píxeles por cada píxel del diseño**, lo avisa en una línea (no frena nada: esa diapositiva es de usted, el control de entrega no la revisa).
- **Una herramienta que falla:** **2 intentos** como máximo. Si es algo complementario (íconos, fotos), se sigue sin eso; si falta una fuente, se usa una parecida. Los componentes se rearman solos; los únicos mensajes sobre la instalación son los de [La primera vez](#la-primera-vez).
- **Cada documento:** como máximo **3 intentos** para pasar la revisión de entrega; en el tercero se aplica la salida escrita de cada control y le llega la mejor versión. Un tercer intento con el mismo documento del segundo, sin ningún arreglo, se rechaza. Cada falla, en cualquier documento, viene con su salida escrita, así que nunca hace falta leer el código del plugin para entenderla. Al corregir unas diapositivas, las vistas previas son solo de esas diapositivas.
- **Un documento siempre se entrega.** Ningún control puede dejarlo sin su documento: al tercer intento llega igual. Y si un programa del plugin se cae al armarlo (un error nuestro), el integrante de la tripulación busca qué parte lo hace caer, la escribe de otra forma que el programa acepte (por ejemplo, una tabla como lista) y le entrega el documento.
- **Nada sin su aprobación.** Antes de preguntarle si aprueba el contenido de las diapositivas de un resultado de aprendizaje, se lo muestra completo; un cambio empieza solo después de que eligió «Pedir cambios» y escribió qué cambiar; y el plugin nunca abre Word, PowerPoint ni otra aplicación suya, así no le aparecen pedidos de permisos de la computadora.
- **Cada respuesta suya la toma un integrante nuevo.** Cuando un integrante de la tripulación necesita su decisión, anota lo que lleva hecho y lo que falta; con su respuesta empieza otro integrante desde esa nota. Nunca se retoma uno que ya trabajó, porque arrastraría todo lo anterior en cada paso y gastaría mucho más: el plugin no lo permite.
- **Aviso de fallos:** consulte [Avisos automáticos de fallos](#avisos-automáticos-de-fallos).
- **Arreglos que pide:** se corrige solo lo que señaló, nunca lo que ya aprobó. Si otra parte parece necesitar el mismo arreglo, le pregunta antes. Si al corregir la presentación cambió o desapareció una diapositiva aprobada que no pidió tocar, se le pregunta antes de mostrársela; mover o quitar las que el plan aprobado indicaba no es un aviso.
- **Preguntas y debates:** si pregunta algo o dice que quiere conversarlo, el plugin responde y conversa, pero no cambia nada ni empieza ningún trabajo hasta que usted lo pida. Si el plan cambia, se le muestra entero antes de pedirle que lo apruebe.
- **Un documento a la vez:** se arma uno, se le muestra y se espera su visto bueno antes del siguiente.
- **Dejar un documento:** en cualquier momento puede decir que ya no quiere un documento, y no se lo vuelve a proponer; lo que ya se entregó queda en su carpeta. Si eligió el planeamiento y el plan se arma con ese documento, le avisa que el plan quedará en blanco en esas partes y le pide confirmar. La Antología no se puede quitar, porque todos los demás documentos se hacen a partir de ella: sin ella, profe-nakama no crea documentos y solo revisa y corrige los que usted ya tiene.
- **Seguir sin preguntar:** si pide que no le pregunte antes de empezar cada documento ni le pida aprobarlo, se guarda como preferencia suya, después de avisarle que así no se puede garantizar la calidad. Las preguntas para elegir y los datos que solo usted tiene se siguen haciendo.
- **Pedir algo contra una regla (forzar):** cualquier pedido que va contra una regla de Profe Nakama, incluidos la letra, los colores, el encabezado o el formato, se puede hacer forzando el plugin, solo si usted lo confirma y elige si vale para este material o para todos. Se apaga solo el control de eso, solo en ese documento; los demás controles siguen. Un cambio que los programas no hacen se aplica encima, después de que el documento pasó todos los controles, y solo si el archivo sigue abriendo bien; si no, recibe el documento sin ese cambio. El documento queda marcado como forzado y de él no se envían avisos de fallos. Nunca se puede forzar que el documento abra bien, que solo Kuma borre archivos, que las preferencias se guarden y se quiten con su confirmación ni la marca de versión.
- **Identidad del material:** el nombre, el colegio y el escudo con que se hizo un material los escribe el programa, no la IA. En otra computadora, Luffy le pregunta con textos fijos si el perfil no coincide, y nada cambia sin su respuesta. Cambiarlos en todos los documentos lo hace un programa: cambia el escudo y solo el texto que el plugin escribió (nunca un autor citado con el mismo nombre), deja un respaldo por documento, y no toca el documento que está abierto en Word (queda pendiente y se ofrece de nuevo), el que ya no cabe en sus páginas ni el escudo que usted puso. Un candado de Word más viejo que el documento solo se ignora si usted lo confirma.
- **Su nombre y el de su colegio:** el suyo puede tener hasta **36** caracteres y el del colegio hasta **68**, contando los espacios, para que cada uno quepa en **un renglón** de los documentos Word que los llevan. Se pone en orden la escritura: una palabra en mayúsculas pasa a altas y bajas («CTP DE PAVAS» queda «CTP de Pavas»), las letras sueltas van en mayúscula y las siglas conocidas se conservan; una sigla que el programa no conoce se le pregunta. Si el nombre se pasa, Luffy le dice por cuántos caracteres y le pide escribirlo más corto; si insiste en dejarlo así, queda **forzado**: Profe Nakama lo pone tal cual y no se hace responsable de cómo se vean los documentos. Donde un nombre dentro del máximo no cabe en su renglón, esa línea baja **1 punto** de tamaño.
- **Quitar una preferencia:** pida ver sus preferencias; Luffy le muestra la lista numerada, le pregunta cuál quitar y le pide confirmarla. Desde ese momento vuelve la regla de Profe Nakama, y si ya hay documentos entregados con esa preferencia, le pregunta si el cambio vale solo para los nuevos o también para esos.
- **Conversaciones largas:** cuando Claude compacta la conversación (la resume para seguir), Luffy recupera el registro del material completo, así no se pierde lo aprobado ni lo que usted decidió.
- **Programas de trabajo encerrados:** los programas que la tripulación escribe para armar un documento solo escriben en la carpeta oculta del tema (`~/.profe-nakama/`). No pueden escribir en su carpeta, arrancar otros programas ni borrar lo que no crearon en esa misma corrida; la entrega en su carpeta la hace solo el programa de entrega.
- **Imágenes que usted pide:** una imagen que usted agregó a la presentación, o que no se marcó como contenido, solo se usa en una práctica o un examen si usted la pide. Antes de usarla se revisa que sirva, y se comprueba que el pedido sean sus propias palabras, tal como las escribió.

### Cómo se miden los documentos

**Presentación**
- El contenido de las diapositivas se le propone una sola vez por resultado de aprendizaje, en un mensaje corto: una línea por diapositiva («Portada: tema 1…», «Diapositiva 1: …»), con lo que va a tener y para qué sirve su imagen, esquema, tabla o gráfico; se aprueba con una sola pregunta.
- **Animaciones:** al entrar a una diapositiva aparecen solos el título, el párrafo de introducción y el primer elemento, nada más; cada idea nueva entra con su clic, y lo que depende de ella (su flecha, su explicación, la siguiente ficha de una serie) entra solo enseguida. Cada animación dura lo mismo que siempre: nunca se alarga ni se acorta. El plan de cada diapositiva dice cómo entra cada elemento, y un control compara lo armado con ese plan antes de entregar.
- Solo se cuentan las diapositivas de contenido: no la portada, las de título de tema ni la de agradecimiento.
- **Por tema:** al menos **2**. Un tema puede llevar muchas más que otro, siempre que la suma de los temas no pase el máximo de su resultado de aprendizaje.
- **Por resultado de aprendizaje**, según cuántos temas tiene:

  | Temas | Sin preguntarle | Con su aprobación, menos: desde | Con su aprobación, más: hasta |
  | --- | --- | --- | --- |
  | 1 | 8 a 16 | 4 | 20 |
  | 2 | 8 a 16 | 4 | 20 |
  | 3 | 8 a 18 | 6 | 22 |
  | 4 | 8 a 22 | 8 | 26 |
  | 5 | 10 a 26 | 10 | 30 |
  | 6 | 12 a 30 | 12 | 34 |
  | 7 | 14 a 34 | 14 | 38 |
  | 8 | 16 a 38 | 16 | 42 |

  Si salen más o menos, Luffy le dice cuántas son y por qué, y usted elige entre aprobar esa cantidad o pedir menos (o más). Antes de preguntarle por más, primero se condensa.
- **Diapositivas que usted cambió o agregó:** para ver si faltan diapositivas, o si un resultado de aprendizaje tiene su foto y su fondo invertido, se cuentan todas, también las suyas. Para ver si sobran, se cuentan solo las de profe-nakama: lo que usted agregó nunca hace que sobren.
- **Toda la presentación:** se busca quedar en **100** o menos. Puede llegar a **110** solo si hay contenido de calidad que no se debe quitar, y nunca pasa de 110.
- **Antes del primer resultado de aprendizaje** se reparte el total entre todos, según qué tan central es cada tema para lo que el estudiante debe saber hacer en su especialidad, para no tener que recortar al final los que faltan.
- Una diapositiva se divide en dos solo cuando hace falta de verdad.
- Primero se aprueba la cantidad, después el contenido, y después se arman las diapositivas.
- **Dos aprobaciones por resultado de aprendizaje:** primero las diapositivas **sin fotos**; cuando las aprueba, le pregunta si comienza a agregar las fotos. Las fotos nunca empiezan sin su visto bueno.
- **Si prefiere poner sus fotos**, responda «No, las busco yo»: no se busca nada para ese resultado de aprendizaje y los marcos quedan con la imagen de muestra, que cambia con clic derecho › Cambiar imagen › Desde un archivo, sin perder su lugar, su forma ni su animación.
- **90 palabras** como máximo por diapositiva, sin contar el título: es un techo, nunca una meta. Si una idea necesita más, se reparte en dos diapositivas antes de quitarle contexto.
- Una diapositiva de contenido deja como máximo un **30 %** de su espacio vacío (debajo del título): tiene que tener contenido suficiente para explicar el tema.
- Texto de contenido de **20 a 22 puntos**, siempre del mismo tamaño en toda la presentación.
- Tarjetas hermanas: hasta **4** en una fila; si son más, van en dos filas.
- Pasos en fila: cada texto de un paso ocupa como máximo **3 líneas**.
- Las piezas de una diapositiva quedan al menos a **24 píxeles** del borde.
- Lo último de una diapositiva de contenido termina **entre 16 y 32 píxeles** del borde de abajo (de 720 de alto); el espacio que sobra se reparte entre los elementos.
- Un cuadro de texto no deja más de **media línea** vacía al pie.
- Los textos se miden con un **2 %** de margen sobre el ancho, lo que PowerPoint puede correr al partir las líneas; una palabra nunca se corta.
- Una etiqueta queda centrada en su forma con una tolerancia de **2 píxeles** (formas de menos de 80 de alto) o **4** (las más grandes).
- En un ciclo, la flecha más corta mide al menos el **60 %** de la más larga y nunca menos de **28 píxeles**.
- Una flecha entre dos elementos necesita al menos **16 píxeles** de largo entre ellos, además del aire a cada lado.
- Revisión visual: **4 diapositivas** por hoja de miniaturas; la diapositiva grande se abre solo si algo se ve mal.
- Como máximo **4 estilos de letra** por diapositiva. La negrita dentro de un texto no cuenta como estilo aparte.
- Un texto destacado mide como máximo el **80 % del título** (con un título de 34 puntos, hasta 27).
- Tablas cortas: cada celda ocupa **1 o 2 líneas** y la tabla entera tiene unas **60 palabras** como máximo.
- Fotos repartidas entre hombres, mujeres, grupos y escenas sin personas: como máximo **2 seguidas** del mismo tipo.
- Cada resultado de aprendizaje tiene al menos **una diapositiva con imagen** y **una con el fondo invertido**.
- Todo entra animado, de a un elemento: cada idea nueva entra con su clic, y lo que depende de ella entra sola enseguida, una cosa después de la otra, nunca dos a la vez.
- Ninguna oración termina en punto final; el punto entre dos oraciones sí se usa. El programa lo quita solo mientras arma cada diapositiva, también en las tablas y antes de unas comillas de cierre, sin rehacer nada ni gastar de más; la revisión de entrega lo vuelve a controlar. Se mantienen los puntos suspensivos, las abreviaturas («etc.», «a. C.», «p. ej.») y las siglas («EE. UU.», «S.A.»); «Sí.» o un «1.» suelto pierden el punto.
- Un cierre (una idea que resume) solo va cuando la diapositiva de verdad lo necesita, y cada vez en otro lugar y con otro estilo, nunca siempre un párrafo al pie.
- Los textos hermanos (las etiquetas de una línea de tiempo, de una fila de pasos) ocupan todos la misma cantidad de líneas.
- Un texto nunca va del mismo color que la tarjeta que lo lleva.
- Una foto y una sola tarjeta a su lado tienen el mismo alto y empiezan a la misma altura (hasta **3 píxeles** de diferencia). Para medirlo, el marco de la foto es la forma que ella llena: una tarjeta o un panel de color detrás que mide más de **1,3 veces** la foto es un adorno, no su marco.
- El código de la presentación no nombra carpetas ni archivos de esta computadora: así el material sigue en cualquier otra. Las fuentes (que viajan dentro de `Nakama.txt`), las fotos y la presentación entregada las encuentra el programa.
- Las imágenes propias del diseño (por ejemplo, la textura de un fondo) se guardan con el tema y viajan dentro de `Nakama.txt`. Entre todas pesan como máximo 2 MB: si pesan más, el programa achica solo los fondos del diseño, en JPEG, con una misma regla: prueba calidad 92 y después 75, lleva todos los fondos al mismo escalón (salvo el que ya está en ese escalón o más abajo, o el que quedaría más pesado) y se queda con el primero en que entran. Nunca baja de calidad 75. Solo si ni así entran, la presentación se detiene y se le pregunta si permite que los fondos pesen más de lo esperado o si prefiere que se cambien por otros que alivien el peso.

**Propuesta de diseño**
- **3 direcciones** de verdad distintas: si dos usan colores casi iguales, no se muestran. Usted elige una o «Ninguna me gusta»; las propuestas nunca se mezclan.
- Se muestran en la herramienta de diseño de Claude; si no está disponible, en una página que se abre en su navegador. Nunca solo descritas en texto.
- Si rechaza una ronda, marca qué no le gustó (los colores, las letras, el estilo) y las nuevas direcciones no repiten los colores principales de las rechazadas.
- Portada solo con la unidad y su nombre.
- **Letras:** se eligen por diseño, entre las fuentes de su computadora que una presentación puede llevar consigo y las fuentes libres descargadas, sin preferir una fuente de origen sobre la otra. Solo se ofrecen las fuentes de su computadora que se pueden incrustar, se ven en Windows y escriben bien el español. Las letras genéricas (Calibri, Aptos, Arial, Times New Roman, Rockwell, Franklin Gothic, Century Gothic, Verdana, Georgia, Cambria, Garamond, Courier New, Palatino) nunca son la primera opción. Comic Sans no se usa nunca. Si una descarga falla, la reemplaza la fuente de su computadora más parecida en estilo, nunca la primera de una lista; una letra de Office solo entra ahí, si es la que más se parece.
- **Fondos:** cada dirección explica por qué elige sus fondos para ese tema. La portada, los títulos de sección y la despedida tienen cada uno su propio diseño, siempre igual en toda la presentación; solo las diapositivas de contenido van cambiando de fondo, con el mismo recurso en otro lugar y otra forma. Nunca se repite la misma fórmula en todas las propuestas.

**Antología**
- Lo que cierra un resultado de aprendizaje, un tema o un subtema nunca queda solo arriba de una página antes del título siguiente: si es texto, ocupa al menos el **25 %** de la página; si lleva una tabla o una imagen, al menos el **30 %**. Se cumple en cada resultado de aprendizaje al armarlo. En una Antología ya entregada se arregla solo si usted acepta la revisión de Chopper, leyendo solo el subtema de cada caso, y sus párrafos nunca se tocan.
- En las figuras (línea de tiempo, mapa de conceptos, proceso, ciclo, cuadrantes y pirámide), el texto de cada tarjeta va centrado vertical y horizontalmente; un texto que no entra en su tarjeta se rechaza (nunca se corta ni se sale del borde), y en la pirámide el texto de cada nivel ocupa como máximo **3 líneas** y el nombre del nivel entra en su franja. Lo que entra en una tarjeta, con la letra de la figura: hasta **3 líneas** en la línea de tiempo y el mapa de conceptos, **5** en el proceso y **8** en los cuadrantes.
- En la figura de un ciclo, todas las tarjetas tienen el mismo tamaño (el alto de la que lleva más líneas), con su texto centrado verticalmente; cada flecha empieza y termina a **24 píxeles** de las tarjetas (el mismo aire en todas) y mide al menos **80 píxeles**; las tarjetas se acomodan alrededor del ciclo para que las flechas queden lo más parejas posible (la más corta, al menos el **90 %** de la más larga en los ciclos de 3 a 6 etapas). Si una flecha no entra, el ciclo se ensancha hasta donde permite la figura, y si aun así no entra, se pide un ciclo con menos etapas o textos más cortos.

**Resumen de la Antología**
- Exactamente **2 páginas por resultado de aprendizaje**, siempre. Si desea otra cantidad, se guarda como preferencia suya.

**Examen**
- Usted elige qué porcentaje de la nota vale (**30 %**, **25 %**, **20 %** u otro). Antes de escribir, cada pregunta anota lo que comprueba (por ejemplo, «consultar los clientes de una provincia»; nunca el tema ni lo que usa la respuesta, como WHERE, que puede ir en todas), y dos preguntas nunca comprueban lo mismo; y ninguna regala la respuesta de otra; en selección, el enunciado no trae palabras de la familia de su respuesta. El examen pregunta solo lo que enseñó la presentación (la Antología solo ayuda a entender lo que dicen las diapositivas, nunca agrega materia): cada pregunta, y en selección cada opción, dice de qué diapositiva sale, y la hoja de respuestas lo muestra para que usted lo revise de un vistazo. Sin presentación, cada pregunta dice de qué tema de la Antología sale. No se elige la dificultad: todo examen es de complejidad media, ni demasiado fácil ni demasiado difícil, y la identificación nunca trae una lista de nombres para elegir.
- Los puntos se calculan solos: como mínimo, tantos puntos como el porcentaje, y como máximo **35**. Si el porcentaje pasa de 35, el examen vale al menos ese porcentaje en puntos.

**Todas las tablas**
- Todas las celdas, títulos incluidos, van con alineación vertical al centro.
- En la Antología, el resumen y el proyecto, cada fila lleva exactamente una celda por columna; una fila con más o menos celdas se rechaza.
- En la Antología, el resumen y el proyecto, cada columna recibe al menos su palabra más larga, y el resto del ancho se reparte donde la tabla queda más baja; entre repartos igual de bajos, el más parejo.
- Solo la Antología y el resumen usan el diseño de tabla del catálogo; los demás documentos usan la tabla normal de Word. Una tabla nueva de la Antología o del resumen que no sea el componente se rechaza; las tablas de lo que ya se hizo con versiones anteriores quedan como están y nunca se marcan.

**Todos los documentos**
- Ningún documento del estudiante nombra la Antología ni otro documento de Profe Nakama, porque usted decide cuáles entrega. Solo la Antología se nombra a sí misma, y el planeamiento, que es suyo, puede nombrarla.

**Todos los documentos de Word**
- El comienzo de un párrafo (una o dos líneas) nunca queda solo al pie de una página mientras el resto del párrafo pasa a la siguiente con su tabla o figura.

**Prácticas, proyecto y examen**
- Hasta **3 partes**, con una sola consigna por parte salvo que haga falta más.
- Un caso va sin título: primero la parte, después el caso y al final sus preguntas. En las prácticas y el examen un caso responde una sola parte; las demás partes, si las hay, no tienen que basarse en él, y una práctica puede tener una sola parte. Solo el proyecto puede usar un caso para todas sus partes, y cuando cada grupo tiene su propio caso, cada uno lleva un título que lo distingue.
- El caso ocupa **al menos 4 líneas**. Cada pregunta escrita tiene las líneas que ocupa la respuesta esperada: **una** si se responde en una, **dos** si en dos, de **3 a 5** si es elaborada, **nunca más de 5** (también en el examen).
- Asocie como máximo **5 pares**.
- Ninguna pregunta, tabla ni ejercicio queda partido entre dos páginas.
- Una tabla tiene como máximo **15 filas**, nunca se parte ni sigue en otra tabla, y la misma tabla no se reparte entre dos puntos seguidos.
- Las columnas con texto dado reciben solo lo que su texto necesita para ir en una línea, y el resto va a la columna donde escribe el estudiante. Si así el texto dado no entra en una línea, la columna del estudiante mide justo lo que se escribe en ella: una letra o un número (**0,45 pulgadas**), una palabra (**1,4**), una frase (**2,4**, con filas de **0,6** de alto) o dos o tres frases (**3,2**, con filas de **0,9**). Nunca se corta una palabra del título, y una fila para escribir nunca baja de **0,45 pulgadas**.
- Si una tabla no entra, primero se recorta a las filas que entran, salvo que sea un conjunto que solo funciona completo (como las letras de una técnica): entonces se pregunta de otra forma.
- Las líneas que van debajo de una lista llevan arriba un rótulo que dice qué se escribe en ellas, y una actividad que se hace en clase sin escribir no lleva líneas. Cuando se reparten temas, primero se dice cómo se reparte la lista, después va la lista y el rótulo trae la consigna completa; un rótulo que pide solo escribir el tema asignado se rechaza, porque se respondería con el nombre del tema.
- Ningún hueco mayor al **15 %** de una página, y ninguna página de la práctica con menos del **20 %** de contenido.
- Si un solo ejercicio queda en la última hoja de la práctica, con menos de la **mitad** de la hoja usada, se suprime (con su fila de la rúbrica).
- La rúbrica cabe en **una página**; las respuestas correctas ocupan las páginas que necesiten.
- **Tiempo de exposición:** lo escribe el programa. En una práctica, **siempre 5 minutos**; en el proyecto, **5 o 10**, los que elige el docente. Nunca otro tiempo, un rango ni dos tiempos distintos en el mismo documento. Una práctica nueva se propone distinta de las ya aprobadas en la unidad, en lo que pide hacer y en sus partes. Ninguna práctica nombra la Antología ni otro documento.
- **Prácticas individuales o en parejas, nunca en grupos:** los grupos son solo para el proyecto. Las tres propuestas varían en lo que piden hacer (conceptual, que el estudiante plantee su propia situación, asociar, un crucigrama o una sopa de letras ya armados, una figura para completar, un caso dado), no en la modalidad; pueden ser las tres individuales. Si a cada estudiante o pareja le toca un tema de **una línea** y las preguntas son las mismas, va un solo documento con la lista de temas; si el tema ocupa más de una línea o las preguntas son distintas, va un documento por estudiante o pareja. La hoja de respuestas trae la respuesta de cada tema. Las prácticas son cortas: una sola parte por defecto y dos como máximo; nunca tres, porque eso ya es otra práctica. Cada propuesta parte de lo más importante que el estudiante debe aprender y después dice qué indicadores cubre. Si la práctica elegida deja afuera indicadores que piden hacer algo, se le pregunta una sola vez, nombrándolos a todos con sus propios verbos, si desea otra práctica para cubrirlos; si dice que no, el plan no vuelve a preguntar. La práctica ya no repite su título encima de la Parte 1. La sopa de letras tiene celdas más grandes; va centrada con las palabras abajo y, solo si así no entra en la hoja, la cuadrícula va a la izquierda con las palabras en una lista a su derecha; si tampoco, las celdas se achican, nunca por debajo del tamaño que tenían antes. Un hueco al final de una hoja de hasta el 15 % se acepta; si es mayor, primero se acomoda sin agregar nada, y solo si sigue grande crece lo que la práctica ya tiene con más de lo mismo, nunca con una parte nueva. El crucigrama lleva de **6 a 10 palabras**, con al menos 3 horizontales y 3 verticales, y la sopa de letras de 5 a 10; en los dos juegos cada palabra tiene **10 letras como máximo**, y eso se revisa desde la propuesta: una palabra más larga que no es importante se cambia, y si es importante la práctica usa otra actividad. En el crucigrama también se suman las letras de todas sus palabras: como máximo 48 con 6 o 7 palabras, 56 con 8, 54 con 9 y 70 con 10; si se pasan, ese tema no lleva crucigrama y se propone otra práctica. Cada pista tiene como máximo 90 caracteres (40 cuando son 10 palabras), un tope y no una meta: las pistas nunca se acortan hasta quedar ambiguas. El crucigrama es un tablero completo con las casillas sin letra en negro, a todo el ancho de la hoja, con casillas de 1,27 cm (1,06 cm como mínimo cuando tiene muchas palabras) y entero en la primera hoja; las pistas van antes, en dos columnas (horizontales a la izquierda, verticales a la derecha, en 11 puntos y con la cantidad de letras), y la práctica con crucigrama lleva una sola viñeta de indicaciones generales. Su rúbrica tiene una fila por palabra, de 1 punto cada una, solo con «Logrado» y «No logrado». El tablero resuelto de la hoja de respuestas es más chico y siempre entra en la hoja.
- **Nombres de lugares:** ningún documento nombra ciudades, cantones, provincias ni regiones en sus ejemplos o casos. La excepción es cuando los lugares son lo que enseña el resultado de aprendizaje (por ejemplo, las regiones de Costa Rica en Turismo).
- **Proyecto en grupos:** cada vez se pregunta la distribución, que puede ser desigual, y los grupos tienen que sumar la cantidad de estudiantes de la sección.
- **Proyecto abierto:** después de elegir los temas, Sanji propone tres proyectos (de investigación, de hacer algo, como una base de datos o un manual, o de las dos cosas) y usted elige uno; después pregunta solo lo de ese proyecto. Puede tener un caso por grupo, el mismo tema para todos (con preguntas propias para cada grupo, siempre la misma cantidad) o ningún caso. El producto es una parte propia que vale puntos y se muestra en la presentación, que va al final. Con investigación y presentación, el PowerPoint es obligatorio; si se presenta un producto, usted decide.
- **Variedad:** si **3 de cada 4** casos son de su especialidad, los siguientes se buscan en otras profesiones u oficios.

### Controles automáticos

- **Antes de empezar cada paso:** se comprueba que el documento a cambiar no esté abierto en Word o PowerPoint, que estén los archivos necesarios, los componentes, las fuentes de la presentación y, si hay fotos, que el banco de fotos responda. Solo dos cosas se le piden a usted: que guarde y cierre un archivo abierto, o que arrastre a la conversación un archivo que falta. Lo demás (componentes, fuentes, fotos) se resuelve solo.
- **Si falta un documento a medio aprobar** (la Antología o la presentación), se vuelve a poner en su carpeta la copia de lo ya aprobado, sin rehacer nada.
- **Antes de entregarle un documento:** pasa por todos los controles de su tipo. Solo llega a su carpeta si sale **«APROBADO»**; si no, se queda en borradores y se corrige. Ningún control se puede saltar.
- **Lo que usted hace no se revisa:** los documentos que usted preparó sin Profe Nakama, lo que usted cambió o agregó en un documento entregado, y sus propios archivos y carpetas se dan por aprobados: ningún control los revisa, ningún aviso los menciona y nada los cambia. Cada documento entregado guarda internamente qué partes hizo Profe Nakama, para distinguirlas de las suyas. Solo si usted lo pide (por ejemplo, «revíseme la rúbrica»), se revisa un documento suyo y se le dan recomendaciones; nada se cambia si usted no lo confirma.
- **Archivos de más:** en la carpeta oculta y en la del plugin, lo que ninguna regla pide se limpia sin preguntar. En su carpeta del material no se toca nada suyo.
- **Al retomar un material:** se comparan las versiones de sus documentos con la actual. Si las reglas cambiaron, Luffy le pregunta si desea que los revise; lo que pide la versión nueva no se cuenta como error sino como «ajustes por la versión nueva», que son cambios pequeños sobre el mismo documento y se hacen solo si usted quiere (nunca se rehace un documento por cambiar de versión, y si no los pide, su documento queda como está); si dice «Ahora no», no se lo vuelve a preguntar hasta que salga otra versión con reglas nuevas. Si solo hubo arreglos que corresponden a su IA, corren los controles automáticos en silencio, y Luffy le habla solo si encuentran algo. Cada documento guarda la versión y la IA con que se hizo (Claude, Codex o Gemini).
- **Revisión completa (Chopper):** antes de empezar le dice cuántos minutos puede tardar y que usa una parte importante del uso de su plan, y usted elige hacerla de una vez, por partes o no hacerla. El informe dice, por tipo de documento, «todo está bien» o cuántas cosas hay por corregir, cada una explicada en palabras simples. Usted elige corregir todo, elegir qué corregir o dejarlo para después; las correcciones se aprueban todas juntas, con una sola pregunta.
- **El plugin no se modifica desde un material:** es igual para todos los docentes, y nada de lo que se haga en su material lo puede cambiar.

## Desinstalar

En Claude Code: `/plugin` → pestaña **Installed** → **profe-nakama** → **Uninstall**.

Sus documentos y sus preferencias en `~/.profe-nakama/` no se borran.

## Reportar un problema

Abra un reporte en [Issues](https://github.com/DonSivi/profe-nakama/issues), contando qué estaba haciendo y qué pasó. El repositorio no acepta contribuciones de código.

### Avisos automáticos de fallos

Para que no tenga que reportar nada a mano, Profe Nakama puede avisarle solo al creador del plugin cuando algo le falla.

- **Solo si usted lo permite.** Al empezar, Luffy le pregunta una sola vez por computadora: «¿Permite que profe-nakama nos avise cuando algo le falle, para mejorarlo en próximas versiones?». Si dice que no, nunca se envía nada.
- **Cuándo se envía:** cuando un documento sigue sin pasar algún control después del tercer intento; cuando una herramienta falla (por ejemplo, no se pudieron bajar los íconos o una fuente); cuando un programa del plugin se cae al armar un documento; y cuando Luffy tuvo que hacerle una pregunta que no está entre sus textos fijos.
- **Qué se envía:** la IA que usa (Claude, Codex o Gemini), la versión del plugin, el tipo de documento, el control que falló (por ejemplo, «Diapositiva con más de 90 palabras»), en qué diapositiva o página pasó y las cifras que encontró en cada intento (por ejemplo, «112 palabras»), cuántos intentos hubo de verdad y cuántas preferencias suyas había (solo el número).
- **Si pidió seguir sin preguntar:** se envía un solo aviso que lo dice, y desde ahí no se envía nada más de ese material (o de ningún material, si lo pidió para todos).
- **Qué nunca se envía:** el texto de sus documentos ni de sus preferencias, su nombre, el de sus estudiantes ni el de su colegio.
- **A dónde va:** a un formulario de Google del creador del plugin. No necesita cuenta de GitHub ni de Google.
- **Nunca lo frena:** se envía en segundo plano. Sin internet, o si algo sale mal al enviarlo, simplemente no se envía, y su trabajo sigue igual.

## Licencia

Uso permitido, sin modificación ni redistribución. **Los documentos que genera son suyos.** El material de terceros incluido conserva su propia licencia. Consulte [LICENSE](LICENSE).

## Rendimiento por versión

<!-- benchmarks:start -->
_Todavía no hay mediciones._
<!-- benchmarks:end -->
