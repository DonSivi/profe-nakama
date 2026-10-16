"""Catalog of the Word visual components, with sample data, for the creator to approve.

Usage: PYTHONPATH=<deps> python3 catalogo_word.py base.docx out.docx figure.png
`base.docx` gives the book's page setup, header and styles (its body is discarded).
"""
import sys

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt
from docx.text.paragraph import Paragraph

from componentes_word import Kit

base, out, figure = sys.argv[1:4]
doc = Document(base)
body = doc.element.body
for child in list(body):
    if child.tag != qn("w:sectPr"):
        body.remove(child)
end = OxmlElement("w:p"); body.insert(len(body) - 1, end)
kit = Kit(doc)


def title(text, first=False):
    p = OxmlElement("w:p"); end.addprevious(p); par = Paragraph(p, doc)
    par.style = doc.styles["Heading 2"]; par.add_run(text)
    pf = par.paragraph_format; pf.space_before = Pt(0 if first else 30); pf.space_after = Pt(12); pf.keep_with_next = True
    pf.page_break_before = False


import os, tempfile
import figuras_word as fw
tmp = os.environ.get("CATALOGO_FIGS") or tempfile.mkdtemp()
ITEMS = {}
def _i1():
    kit.table(end, ["Producto", "Descripción", "Uso recomendado"], [
        ["Sensor A1", "Mide temperatura ambiente cada minuto y guarda la hora de cada lectura", "Bodegas y salas de equipos"],
        ["Sensor B2", "Detecta apertura de puertas y envía un aviso al controlador", "Accesos restringidos"],
        ["Medidor C3", "Registra el consumo eléctrico por circuito", "Oficinas y laboratorios"],
    ])
ITEMS['1'] = ('Tabla', _i1)
def _i2():
    kit.table(end, ["Campo y qué significa", "Valor", "Para qué sirve"], [
        [("Identificador", "Nombre único del equipo."), "EQ-07", "Saber de qué equipo viene cada dato."],
        [("Intervalo", "Cada cuánto se toma una lectura."), "Cada 10 minutos", "Comparar lecturas en el tiempo."],
        [("Responsable", "Quién atiende los avisos."), "Encargado de turno", "Saber quién valida un aviso."],
    ], title="Ficha de configuración · Equipo de ejemplo", fractions=[0.34, 0.28, 0.38])
ITEMS['2'] = ('Tabla con franja de título', _i2)
def _i3():
    kit.table(end, ["✗  Práctica débil", "✓  Práctica recomendada"], [
        ["Usar la misma clave en todas las cuentas", "Una clave distinta para cada cuenta"],
        ["Anotar la clave junto al equipo", "Guardarla en un gestor protegido"],
        ["Compartir el código de verificación", "No compartirlo con nadie"],
    ], fractions=[0.5, 0.5])
ITEMS['3'] = ('Tabla de comparación', _i3)
def _i4():
    kit.steps(end, "Paso", [
        ("Preparar", [("Qué se hace", "Se reúnen los materiales y se revisa el plan."), ("Ejemplo", "Lista de verificación completa")]),
        ("Ejecutar", [("Qué se hace", "Se realiza la tarea en el orden previsto."), ("Ejemplo", "Instalación del equipo")]),
        ("Comprobar", [("Qué se hace", "Se verifica el resultado con una prueba."), ("Ejemplo", "Lectura de control correcta")]),
    ])
ITEMS['4'] = ('Pasos numerados', _i4)
def _i5():
    kit.grid(end, [
        ("Categoría A", [("Descripción", "Elementos que se identifican por su origen."), ("Ejemplo", "Datos de un sensor")]),
        ("Categoría B", [("Descripción", "Elementos que se identifican por su uso."), ("Ejemplo", "Informe mensual")]),
        ("Categoría C", [("Descripción", "Elementos que se generan de forma automática."), ("Ejemplo", "Registro de eventos")]),
        ("Categoría D", [("Descripción", "Elementos que requieren revisión humana."), ("Ejemplo", "Aviso de alerta")]),
    ])
ITEMS['5'] = ('Cuadrícula de tarjetas (cantidad par)', _i5)
def _i6():
    kit.code(end, "Pseudocódigo", ["limite = 30", "contador = 0", "en cada intervalo de diez minutos:",
                                   "    valor = leer_sensor()", "    si valor > limite:", "        contador = contador + 1",
                                   "    si no:", "        contador = 0"])
ITEMS['6'] = ('Bloque de pseudocódigo', _i6)
def _i7():
    kit.figure(end, figure, "Figura. Ejemplo de diagrama redibujado en grises.")
ITEMS['7'] = ('Figura con pie', _i7)
def _i8():
    kit.callout(end, "Idea clave", "Una medida de seguridad aislada no alcanza: las protecciones se combinan en capas para que, si una falla, otra limite el daño.")
ITEMS['8'] = ('Recuadro de idea clave', _i8)
def _i9():
    kit.definition(end, "Vulnerabilidad", "Debilidad de un sistema, un proceso o una persona que un atacante puede aprovechar.", "No es lo mismo que una amenaza: la amenaza es quien podría aprovecharla.")
ITEMS['9'] = ('Tarjeta de definición', _i9)
def _i10():
    kit.cards_row(end, [("Identificar", "Reconocer qué se debe proteger."), ("Proteger", "Aplicar medidas antes del incidente."), ("Responder", "Actuar cuando ocurre el incidente.")])
ITEMS['10'] = ('Tarjetas en fila', _i10)
def _i11():
    kit.stats(end, [("70 %", "de los incidentes empieza con un engaño"), ("3", "copias de seguridad recomendadas"), ("16", "caracteres mínimos en una clave")])
ITEMS['11'] = ('Cifras destacadas', _i11)
def _i12():
    kit.case_box(end, "La clave en la pizarra", "En una oficina, la clave del Wi-Fi de administración está escrita en una pizarra que ven todas las visitas.", "¿Qué riesgo existe y qué medida lo evitaría?")
ITEMS['12'] = ('Recuadro de caso', _i12)
def _i13():
    kit.checklist(end, "Antes de conectar un equipo nuevo", ["Cambiar la contraseña de fábrica", "Instalar las actualizaciones pendientes", "Activar el bloqueo de pantalla", "Registrar el equipo en el inventario", "Probar la recuperación de una copia de seguridad"])
ITEMS['13'] = ('Lista de verificación', _i13)
def _i14():
    kit.versus(end, ("Cifrado simétrico", ["Una sola clave compartida", "Rápido para mucha información", "Hay que enviar la clave con cuidado"]),
                    ("Cifrado asimétrico", ["Un par de claves: pública y privada", "Más lento", "La clave pública se comparte sin riesgo"]))
ITEMS['14'] = ('Comparación enfrentada', _i14)
def _i15():
    kit.quote(end, "La seguridad no es un producto, es un proceso que se revisa y mejora de forma continua.", "Principio de gestión de la seguridad")
ITEMS['15'] = ('Cita destacada', _i15)
def _i16():
    kit.vtimeline(end, [("2018", "Primer sensor", "Se mide la temperatura de la bodega."), ("2020", "Red local", "Los equipos se conectan entre sí."), ("2023", "Avisos", "El sistema avisa a la persona encargada."), ("2025", "Revisión anual", "Se evalúa qué medidas funcionaron y cuáles mejorar.")])
ITEMS['16'] = ('Línea de tiempo vertical', _i16)
def _i17():
    png = os.path.join(tmp, 'f17.png'); os.path.exists(png) or fw.timeline(png, *([("2018", "Se instala el primer sensor"), ("2020", "Se conecta la red local"), ("2022", "Se agrega el registro central"), ("2024", "Se activan los avisos automáticos")],))
    kit.figure(end, png, 'Figura. Línea de tiempo de ejemplo.')
ITEMS['17'] = ('Línea de tiempo horizontal', _i17)
def _i18():
    png = os.path.join(tmp, 'f18.png'); os.path.exists(png) or fw.concept_map(png, *("Sistema de riego", [("Objetos", "Sensores y válvulas"), ("Datos", "Humedad con hora"), ("Personas", "Quien revisa"), ("Procesos", "Reglas de riego"), ("Red", "Conexión local"), ("Registro", "Historial guardado")]))
    kit.figure(end, png, 'Figura. Mapa conceptual de ejemplo.')
ITEMS['18'] = ('Mapa conceptual', _i18)
def _i19():
    png = os.path.join(tmp, 'f19.png'); os.path.exists(png) or fw.process(png, *([("Medir", "El sensor toma la lectura"), ("Enviar", "La lectura viaja al controlador"), ("Comparar", "Se revisa contra el límite"), ("Avisar", "Se notifica a la persona")],))
    kit.figure(end, png, 'Figura. Proceso de ejemplo.')
ITEMS['19'] = ('Proceso', _i19)
def _i20():
    png = os.path.join(tmp, 'f20.png'); os.path.exists(png) or fw.cycle(png, *("Mejora continua", [("Planificar", "Definir metas y controles"), ("Hacer", "Aplicar las medidas"), ("Verificar", "Medir resultados"), ("Actuar", "Corregir y mejorar")]))
    kit.figure(end, png, 'Figura. Ciclo de ejemplo.')
ITEMS['20'] = ('Ciclo', _i20)
def _i21():
    png = os.path.join(tmp, 'f21.png'); os.path.exists(png) or fw.layers(png, *([("Datos", "Lo que se protege"), ("Equipo", "Actualizaciones y bloqueo"), ("Red", "Firewall y contraseñas"), ("Personas", "Hábitos seguros")],))
    kit.figure(end, png, 'Figura. Capas de protección de ejemplo.')
ITEMS['21'] = ('Capas', _i21)
def _i22():
    png = os.path.join(tmp, 'f22.png'); os.path.exists(png) or fw.pyramid(png, *([("Sabiduría", "Decidir bien con lo aprendido"), ("Conocimiento", "Entender por qué ocurre"), ("Información", "Datos organizados"), ("Datos", "Hechos sin interpretar")],))
    kit.figure(end, png, 'Figura. Pirámide de ejemplo.')
ITEMS['22'] = ('Pirámide', _i22)
def _i23():
    png = os.path.join(tmp, 'f23.png'); os.path.exists(png) or fw.quadrant(png, *("Impacto", "Probabilidad", [("Vigilar", "Alta probabilidad, bajo impacto"), ("Actuar ya", "Alta probabilidad, alto impacto"), ("Aceptar", "Baja probabilidad, bajo impacto"), ("Planificar", "Baja probabilidad, alto impacto")]))
    kit.figure(end, png, 'Figura. Matriz de ejemplo.')
ITEMS['23'] = ('Matriz 2×2', _i23)
def _i24():
    png = os.path.join(tmp, 'f24.png'); os.path.exists(png) or fw.venn(png, *("Correo", "Mensaje de texto", ["Adjuntos", "Remitente"], ["Enlaces", "Urgencia"], ["Números cortos", "Brevedad"]))
    kit.figure(end, png, 'Figura. Diagrama de Venn de ejemplo.')
ITEMS['24'] = ('Diagrama de Venn', _i24)
def _i25():
    png = os.path.join(tmp, 'f25.png'); os.path.exists(png) or fw.bars(png, *("Avisos recibidos por semana", [("Semana 1", 12), ("Semana 2", 8), ("Semana 3", 15), ("Semana 4", 5)]))
    kit.figure(end, png, 'Figura. Gráfico de ejemplo.')
ITEMS['25'] = ('Gráfico de barras', _i25)

# Order chosen so every page is full (no element jumps leaving a gap): see the page check.
ORDER = sys.argv[4].split(",") if len(sys.argv) > 4 else '21,17,25,24,18,2,1,22,13,19,14,4,12,8,23,10,15,9,16,20,6,5,7,3,11'.split(',')
for k, key in enumerate(ORDER, 1):
    name, build = ITEMS[key]
    title(f"{k}. {name}", first=(k == 1))
    build()
end.getparent().remove(end)
doc.core_properties.title = "Catálogo de elementos visuales (Word)"
doc.save(out)
print(out)
