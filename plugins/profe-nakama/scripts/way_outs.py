"""The way out of each finding the delivery gate prints (creator, nota 43 (a): a crew member read the plugin's code to
learn what a control wanted). Every finding carries its row of skills/luffy/references/way-outs.md, so the plugin's
code is never read. A deck group is matched by its title (pptx_checks.WAY_OUTS); a text, language or page finding of
any document by the words of its message (FINDINGS).
"""
import re
from pathlib import Path

TABLE = Path(__file__).resolve().parent.parent / "skills" / "luffy" / "references" / "way-outs.md"

# (words of a finding's message, row id): content_checks.py, deliver._language and check_pages.py.
FINDINGS = [
    (r"^zona geográfica", "geo"),
    (r"^menciona otro documento del plugin", "otherdoc"),
    (r"^tiempo de exposición de", "presenttime"),
    (r"^porcentaje con espacio", "pct"),
    (r"^marcas de Markdown visibles", "md"),
    (r"^oración con punto final", "period"),
    (r"^el número de la Figura .* se repite|^falta la Figura", "fignum"),
    (r"^título con forma de eslogan", "slogan"),
    (r"sección «Glosario»", "glossary"),
    (r"^nombre de caso", "casename"),
    (r"Parte \(casos\) vale", "examcase"),
    (r"^rúbrica, «|^la rúbrica tiene los niveles|se repite en la rúbrica", "rubric"),
    (r"no termina con una fila «Total»", "total"),
    (r"tiene datos cortos", "colcentre"),
    (r"sin alineación vertical al centro", "valign"),
    (r"^idiomas que no son español", "foreign"),
    (r"^palabras que se reemplazan", "replace"),
    (r"página en blanco antes de|párrafos vacíos antes del salto de página", "blank"),
    (r"por el salto de página antes de", "breakgap"),
    (r"empieza con una línea vacía", "emptytop"),
    (r"de una página; no cabe entero", "toobig"),
    (r"termina a menos de .* del final de la página", "risk"),
    (r"queda solo al pie de la página", "lonestart"),
    (r"queda solo arriba de la página", "orphan"),
    (r"pasa entero a la página siguiente", "jumpgap"),
    (r"^objeto pegado al texto", "glued"),
    (r"^dos componentes pegados", "glued2"),
    (r"^criterio ambiguo en la rúbrica", "ambig"),
    (r"no tiene columnas fijas", "fixedcol"),
    (r"^palabra cortada en una celda", "cutword"),
    (r"puede quedar partido entre dos páginas", "stmtsplit"),
    (r"pulgadas de ancho", "wide"),
    (r"no mantiene sus filas juntas", "rows"),
    (r"solo .* de contenido$", "fill"),
    (r"debe caber en una", "onepage"),
    # What identity.py reports when it cannot change a document (the teacher may force it, forced.py): not a finding of
    # the delivery gate, but of the change of the material's identity.
    (r"^identidad del material: texto escrito a mano", "idtext"),
    (r"^identidad del material: escudo colocado a mano", "idcrestown"),
    (r"^identidad del material: el documento no pasa los controles", "idfit"),
    # What the generators and identity.py print for a name over its cap that the teacher did not force (name_fit.py).
    (r"se pasa por \d+ caracteres del máximo de \d+", "idlong"),
]


def row(row_id):
    """(row id, way out) of way-outs.md, or None when the row or the table cannot be read: a refusal never breaks
    because its way out could not be found."""
    try:
        for line in TABLE.read_text(encoding="utf-8").splitlines():
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if line.startswith("| ") and cells[0] == row_id and len(cells) >= 5:
                return row_id, cells[4]
    except (OSError, UnicodeDecodeError):
        return None
    return None


def of_finding(text):
    """The row id of one text, language or page finding, or None."""
    return next((rid for pattern, rid in FINDINGS if re.search(pattern, text)), None)


def line(found):
    return f"   salida «{found[0]}» (way-outs.md): {found[1]}"


def lines(group, items):
    """The way-out lines to print under one group of the gate: the deck group's row, else each finding's, once each."""
    import pptx_checks
    ids = [pptx_checks.WAY_OUTS.get(group.lower())]
    if not ids[0]:
        ids = list(dict.fromkeys(of_finding(str(item)) for item in items))
    return [line(found) for found in (row(rid) for rid in ids if rid) if found]
