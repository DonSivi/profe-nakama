"""Component blocks of a document source (spec S11): the writer marks each approved catalog component where it goes,
and this module builds it with word_components.Kit or word_figures.

Syntax inside the Markdown source:
    ```componente <tipo>
    { JSON with the fields of that tipo }
    ```
Every block may carry «rotulo»: a bold caption right above the component. The tipos and their fields are listed in
TIPOS (and documented for writers in skills/luffy/references/components.md «Writing components in a source»).
"""
import json
import tempfile
from pathlib import Path

import word_figures as fw

KINDS = {
    # Word components (word_components.Kit)
    "tabla": "encabezados, filas[, titulo, proporciones]",
    "tabla-comparacion": "debil, recomendado, filas",
    "pasos": "etiqueta, pasos[{titulo, campos[[etiqueta, texto]]}]",
    "cuadricula": "tarjetas[{titulo, campos[[etiqueta, texto]]}] (cantidad par)",
    "codigo": "titulo, lineas",
    "imagen": "imagen (ruta junto al texto fuente), pie",
    "idea-clave": "texto[, etiqueta]",
    "definicion": "termino, texto[, nota]",
    "tarjetas": "tarjetas[{titulo, texto | campos}] (múltiplo de 3)",
    "cifras": "cifras[[valor, pie]] (2 a 4)",
    "caso": "titulo, texto[, pregunta]",
    "lista-de-control": "titulo, items[texto | [accion, porque]]",
    "versus": "izquierda{titulo, lineas}, derecha{titulo, lineas}",
    "cita": "texto, fuente",
    "linea-de-tiempo-vertical": "eventos[[fecha, titulo, texto]]",
    # Figures drawn in grayscale (word_figures), placed with their caption «pie»
    "linea-de-tiempo": "eventos[[fecha, texto]], pie",
    "mapa-conceptual": "centro, ramas[[etiqueta, detalle]] (hasta 6), pie",
    "proceso": "pasos[[titulo, texto]], pie",
    "ciclo": "centro, etapas[[titulo, texto]], pie",
    "capas": "capas[[etiqueta, texto]] (de adentro hacia afuera), pie",
    "piramide": "niveles[[etiqueta, texto]] (desde arriba), pie",
    "matriz": "eje_x, eje_y, celdas[[titulo, texto]] x4, pie",
    "venn": "a, b, solo_a[], ambos[], solo_b[], pie",
    "barras": "titulo, datos[[etiqueta, valor]], pie[, unidad]",
}


class BlockError(Exception):
    pass


def _pairs(rows):
    return [tuple(r) for r in rows]


def _fields(card):
    return [tuple(f) for f in card.get("campos", [])]


def _figure(kit, anchor, draw, data):
    png = Path(tempfile.mkdtemp()) / "figura.png"
    draw(str(png))
    return kit.figure(anchor, str(png), data["pie"])


def render(kit, anchor, kind, data, base_dir):
    """Build the component right before `anchor` (an element of the document body)."""
    if kind not in KINDS:
        # way-out: acomp
        raise BlockError(f"tipo de componente desconocido «{kind}»; los válidos son: " + ", ".join(KINDS))
    if data.get("rotulo"):
        kit.caption(anchor, data["rotulo"])
    d = data
    try:
        if kind == "tabla":
            rows = [[c if isinstance(c, str) else tuple(c) for c in r] for r in d["filas"]]
            return kit.table(anchor, d["encabezados"], rows, title=d.get("titulo"), fractions=d.get("proporciones"))
        if kind == "tabla-comparacion":
            return kit.table(anchor, ["✗  " + d["debil"], "✓  " + d["recomendado"]], d["filas"], fractions=[0.5, 0.5])
        if kind == "pasos":
            return kit.steps(anchor, d.get("etiqueta", "Paso"), [(p["titulo"], _fields(p)) for p in d["pasos"]])
        if kind == "cuadricula":
            if len(d["tarjetas"]) % 2:
                # way-out: acomp
                raise BlockError("la cuadrícula necesita una cantidad par de tarjetas")
            return kit.grid(anchor, [(c["titulo"], _fields(c)) for c in d["tarjetas"]])
        if kind == "codigo":
            return kit.code(anchor, d["titulo"], d["lineas"])
        if kind == "imagen":
            return kit.figure(anchor, str((Path(base_dir) / d["imagen"]).expanduser()), d["pie"])
        if kind == "idea-clave":
            return kit.callout(anchor, d.get("etiqueta", "Idea clave"), d["texto"])
        if kind == "definicion":
            return kit.definition(anchor, d["termino"], d["texto"], d.get("nota"))
        if kind == "tarjetas":
            if len(d["tarjetas"]) % 3:
                # way-out: acomp
                raise BlockError("las tarjetas en fila van en múltiplos de 3")
            return kit.cards_row(anchor, [(c["titulo"], _fields(c) if "campos" in c else c["texto"]) for c in d["tarjetas"]])
        if kind == "cifras":
            return kit.stats(anchor, _pairs(d["cifras"]))
        if kind == "caso":
            return kit.case_box(anchor, d["titulo"], d["texto"], d.get("pregunta"))
        if kind == "lista-de-control":
            return kit.checklist(anchor, d["titulo"], [i if isinstance(i, str) else tuple(i) for i in d["items"]])
        if kind == "versus":
            l, r = d["izquierda"], d["derecha"]
            return kit.versus(anchor, (l["titulo"], l["lineas"]), (r["titulo"], r["lineas"]))
        if kind == "cita":
            return kit.quote(anchor, d["texto"], d["fuente"])
        if kind == "linea-de-tiempo-vertical":
            return kit.vtimeline(anchor, [tuple(e) for e in d["eventos"]])
        if kind == "linea-de-tiempo":
            return _figure(kit, anchor, lambda out: fw.timeline(out, _pairs(d["eventos"])), d)
        if kind == "mapa-conceptual":
            return _figure(kit, anchor, lambda out: fw.concept_map(out, d["centro"], _pairs(d["ramas"])), d)
        if kind == "proceso":
            return _figure(kit, anchor, lambda out: fw.process(out, _pairs(d["pasos"])), d)
        if kind == "ciclo":
            return _figure(kit, anchor, lambda out: fw.cycle(out, d["centro"], _pairs(d["etapas"])), d)
        if kind == "capas":
            return _figure(kit, anchor, lambda out: fw.layers(out, _pairs(d["capas"])), d)
        if kind == "piramide":
            return _figure(kit, anchor, lambda out: fw.pyramid(out, _pairs(d["niveles"])), d)
        if kind == "matriz":
            return _figure(kit, anchor, lambda out: fw.quadrant(out, d["eje_x"], d["eje_y"], _pairs(d["celdas"])), d)
        if kind == "venn":
            return _figure(kit, anchor, lambda out: fw.venn(out, d["a"], d["b"], d["solo_a"], d["ambos"], d["solo_b"]), d)
        if kind == "barras":
            return _figure(kit, anchor, lambda out: fw.bars(out, d["titulo"], _pairs(d["datos"]), d.get("unidad", "")), d)
    except KeyError as exc:
        # way-out: acomp
        raise BlockError(f"al componente «{kind}» le falta el campo {exc}; sus campos son: {KINDS[kind]}") from None
    except (AssertionError, ValueError) as exc:
        # way-out: acomp
        raise BlockError(f"el componente «{kind}» no cumple una regla del catálogo: {exc}") from None


def parse(text, line_number):
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        # way-out: acomp
        raise BlockError(f"el bloque que empieza en la línea {line_number} no es JSON válido ({exc.msg})") from None
