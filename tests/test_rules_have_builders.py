"""Every instrument, section and format the rules name, its program builds (creator, note 77: «una prueba compara cada
instrumento que nombran las reglas de cada documento con lo que su programa sabe armar, y falla si falta alguno»; note
84: «que no pase como con crucigramas y sopas de letras»; 2026-11-20: «el programa debe hacer todo»).

How it works, per document:
1. The names are read from the rule files themselves, by their structure: the exam's numbered instruments
   (zoro exam.md «Structure»), every format of brook's activity repertoire (table rows, bold patterns and bullets), the
   component table of luffy components.md, the project's part types (sanji project.md) and every backticked spec key
   of the rule files. A name a rule adds tomorrow is read too.
2. Each name must be in its MAPPING (rule name → what the program builds it with). A name without an entry fails: add
   its builder, or take the name out of the rules.
3. Each builder key is proven by building a real document with the program and finding the built thing in it.
4. A mapping entry whose name is no longer in the rules fails too, so the mapping never drifts from the rules.

Run: PYTHONPATH=<python components> python3 -m unittest discover -s tests
"""
import contextlib
import copy
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

os.environ["PROFE_NAKAMA_NO_REPORTS"] = "1"

ROOT = Path(__file__).resolve().parent.parent
PLUGIN = ROOT / "plugins" / "profe-nakama"
SCRIPTS = PLUGIN / "scripts"
SKILLS = PLUGIN / "skills"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(ROOT / "tests"))

from docx import Document  # noqa: E402
from docx.oxml.ns import qn  # noqa: E402
from docx.text.paragraph import Paragraph  # noqa: E402

import practice_docx  # noqa: E402


def read(rel):
    return (SKILLS / rel).read_text(encoding="utf-8")


def clean(head):
    """A format's name: parentheticals and closing punctuation dropped."""
    return re.sub(r"\s*\([^)]*\)", "", head).strip().rstrip(".:").strip()


# ---------------------------------------------------------------- reading the names from the rules
def exam_names():
    """The instruments of zoro exam.md «Structure» (numbered, in bold) and the two exam kinds of its heading."""
    text = read("zoro/references/exam.md")
    block = text[text.index("## Structure"):text.index("### Grading instruments")]
    names = [m.group(1) for m in re.finditer(r"^\d+\. \*\*(.+?)\*\*", block, re.M)]
    heading = next(line for line in text.splitlines() if line.startswith("## Written or performance exam"))
    return names + re.findall(r"«([^»]+)»", heading)


def repertoire_names():
    """Every format of brook activity-repertoire.md: table rows, numbered patterns in bold and bullets."""
    names = []
    for line in read("brook/references/activity-repertoire.md").splitlines():
        if line.startswith("| ") and not line.startswith(("| Format", "| ---")):
            names.append(clean(line.strip("|").split("|")[0]))
        elif re.match(r"^\d+\. \*\*", line):
            names.append(clean(re.match(r"^\d+\. \*\*(.+?)\*\*", line).group(1)))
        elif line.startswith("- "):
            body = line[2:]
            names.append(clean(body.split(":")[0] if ":" in body else body))
    return names


def component_names():
    """The «tipo» column of luffy components.md (the Antología's catalog, built by word_blocks.py)."""
    text = read("luffy/references/components.md")
    return re.findall(r"^\| `([a-z-]+)` \|", text, re.M)


def project_part_types():
    """The part «tipo» values sanji project.md lists for the spec."""
    line = next(x for x in read("sanji/references/project.md").splitlines() if "every part has `tipo`" in x)
    return re.findall(r"`([a-z_]+)`", line.split("every part has `tipo`:", 1)[1].split(";")[0])


SPEC_KEY = re.compile(r'^"?([a-z][a-z_]*)"?(?::.*)?$')


def spec_keys(rel):
    """Backticked names in a rule file that read as spec keys (`porcentaje`, `"sin_escritura": true`)."""
    out = []
    for token in re.findall(r"`([^`]+)`", read(rel)):
        m = SPEC_KEY.match(token)
        if m and not token.endswith((".py", ".md", ".docx", "/")):
            out.append(m.group(1))
    return sorted(set(out))


# ---------------------------------------------------------------- the mapping
EXAM = {   # exam.md name → exam_docx part «tipo»
    "Selección de respuesta": "seleccion",
    "Correspondencia": "correspondencia",
    "Identificación": "identificacion",
    "Respuesta corta": "respuesta_corta",
    "Respuesta restringida": "respuesta_restringida",
    "Resolución de ejercicios": "ejercicios",
    "Resolución de casos": "caso",
    "examen escrito": "seleccion",          # the written exam: every written part type (seleccion stands for them)
    "examen de ejecución": "ejecucion",
}

# activity-repertoire.md name → the practice_docx capabilities that print it (every one must build). A format done in
# class without writing on the sheet is «sin_escritura»; a text the student reads is the part's «consigna».
PRACTICE = {
    "New parallel case": ("caso", "lineas"),
    "Concept, terminology or association review": ("correspondencia",),
    "Match term to meaning": ("correspondencia",),
    "Match example to concept": ("correspondencia",),
    "Fill a short passage": ("palabras", "lineas"),
    "Choose and justify": ("opciones", "lineas"),
    "Sort into categories": ("lista", "tabla"),
    "Order steps": ("lista", "tabla"),
    "Find and fix an error": ("consigna", "lineas"),
    "Fact or fiction": ("tabla",),
    "Complete a concept map": ("mapa_conceptual",),
    "Label a simple diagram": ("diagrama_rotular",),
    "Explain in two sentences": ("lineas",),
    "Short everyday case": ("caso", "lineas"),
    "Choose an action": ("opciones", "lineas"),
    "Compare two cases": ("caso", "tabla"),
    "Cartel": ("sin_escritura",),
    "One-source microresearch": ("consigna", "lineas"),
    "Find evidence in a text": ("consigna", "lineas"),
    "Put labels on a timeline": ("linea_tiempo",),
    "Read a small table": ("tabla", "lineas"),
    "Simple arithmetic check": ("lineas", "construir"),
    "Match cause to effect": ("correspondencia",),
    "Mimed concepts": ("sin_escritura",),
    "Guess from clues": ("sin_escritura",),
    "Collaborative match": ("correspondencia",),
    "Quick roundtable": ("sin_escritura", "lineas"),
    "Paired teach-back": ("sin_escritura",),
    "Stand-up poll or hand vote": ("sin_escritura",),
    "Team question relay": ("lineas",),
    "Cooperative error hunt": ("consigna", "lineas"),
    "Silent arrange then discuss": ("lista", "sin_escritura"),
    "Charade plus explanation": ("sin_escritura", "lineas"),
    "Group cartel": ("sin_escritura",),
    "Exit ticket circle": ("lineas",),
    "Concept map to complete or build": ("mapa_conceptual",),
    "Comparison chart": ("tabla",),
    "Timeline": ("linea_tiempo",),
    "Flowchart to complete": ("diagrama_flujo",),
    "Crossword or word search with definitions": ("crucigrama", "sopa_letras"),
    "Error detective": ("consigna", "lineas"),
    "Coded message": ("consigna", "lineas"),
    "Short real news analysis": ("consigna", "lineas"),
    "Problem tree / cause and effect": ("arbol_problemas", "espina_pescado"),
    "PNI": ("tabla",),
    "Case study with a short presentation of how they approached it": ("caso", "lineas", "sin_escritura"),
    "Cartel, presented by each group": ("sin_escritura",),
    "Gallery with presentation": ("sin_escritura",),
    "Expert jigsaw": ("sin_escritura",),
    "Paper design": ("construir",),
    "Paper escape room": ("consigna", "lineas"),
    "Decision traffic light": ("tabla",),
    "Step-by-step protocol": ("lineas",),
    "Charades": ("sin_escritura",),
    "Who am I?": ("sin_escritura",),
    "Four corners / opinion line": ("sin_escritura", "lineas"),
    "Stations circuit": ("sin_escritura",),
    "Response cards": ("sin_escritura",),
    "Team rally": ("lineas",),
    "QQQ": ("tabla",),
    "SQA and RA-P-RP": ("tabla",),
    "Cuadro T": ("tabla",),
    "Matriz de clasificación and matriz de inducción": ("tabla",),
    "Cuadro sinóptico, cuadro comparativo, mapa conceptual, mapa mental": ("cuadro_sinoptico", "tabla", "mapa_conceptual"),
    "Mapas cognitivos": ("mapa_conceptual",),
    "Diagrama de causa-efecto, árbol de ideas, diagrama del por qué, correlaciones": ("espina_pescado", "arbol_problemas",
                                                                                     "mapa_conceptual"),
    "Analogías, ecuación de colores, mnemotecnia": ("lineas",),
    "Anagramas and crucigramas": ("lineas", "crucigrama"),
    "Fichas de trabajo, completamiento de frases, del minuto en la cuartilla": ("palabras", "lineas"),
    "Scamper": ("tabla",),
    "Estudio de casos and método del caso": ("caso", "lineas"),
    "La plantilla rota": ("sin_escritura", "lineas"),
    "Lápices al centro": ("lineas",),
    "Cabezas numeradas": ("sin_escritura",),
    "Folio giratorio": ("lineas",),
    "Rompecabezas": ("sin_escritura",),
    "Júntate, piensa y comparte": ("lineas",),
    "El tour de bases": ("sin_escritura",),
    "Galería de aprendizaje": ("sin_escritura",),
    "El semáforo": ("tabla",),
    "La línea de tiempo, friso, el tendedero": ("linea_tiempo", "sin_escritura"),
    "Método 635, 4x4x4 and lluvia de ideas or escritura de ideas": ("lineas",),
    "Phillips 66": ("lineas",),
    "Charadas": ("sin_escritura",),
}

# Spec keys a rule file names → the program sources that must read them (as a quoted key or a function).
SPEC_SOURCES = {
    "zoro/references/exam.md": ("exam_docx.py",),
    "zoro/SKILL.md": ("exam_docx.py",),
    "brook/references/practice.md": ("practice_docx.py", "word_puzzles.py", "word_figures_practice.py"),
    "sanji/references/project.md": ("project_docx.py", "practice_docx.py"),
    "robin/references/summary.md": ("summary_docx.py",),
}
PROFILE_KEYS = {"school", "teacher", "crest"}   # keys of the teacher's profile (preferences/profile.json), not of a spec
NOT_SPEC = {"tipo"}   # names a rule uses for the field itself, whose values are checked by their own mapping

# Rule texts outside this task's edit surface that do not match their program yet (found by this test, 2026-11-20).
# Each entry must still fail: when the rule is fixed, the test asks to remove it, so the list only shrinks.
KNOWN_GAPS = {
    ("sanji/references/project.md", "document_kind"): "the program's part type is «documento»",
    ("sanji/references/project.md", "directions"): "the program reads «indicaciones»",
    ("sanji/references/project.md", "groups"): "the program reads «grupos» (and «distribucion»)",
}


def source(names):
    return "\n".join((SCRIPTS / n).read_text(encoding="utf-8") for n in names)


def reads_key(text, key):
    return re.search(rf"""["']{re.escape(key)}["']|def {re.escape(key)}\(""", text) is not None


class NamesHaveBuilders(unittest.TestCase):
    def test_every_exam_instrument_named_in_the_rules_has_a_part_type(self):
        names = exam_names()
        self.assertGreaterEqual(len(names), 9)
        self.assertEqual([n for n in names if n not in EXAM], [], "exam instruments without a builder")
        self.assertEqual([n for n in EXAM if n not in names], [], "mapping entries the rules no longer name")

    def test_every_practice_format_named_in_the_rules_has_a_builder(self):
        names = repertoire_names()
        self.assertGreaterEqual(len(names), 80)
        self.assertEqual([n for n in names if n not in PRACTICE], [], "practice formats without a builder")
        self.assertEqual([n for n in PRACTICE if n not in names], [], "mapping entries the rules no longer name")

    def test_every_catalog_component_is_a_kind_word_blocks_builds(self):
        import word_blocks
        names = component_names()
        self.assertGreaterEqual(len(names), 24)
        self.assertEqual([n for n in names if n not in word_blocks.KINDS], [])

    def test_every_backticked_spec_key_is_read_by_its_program(self):
        missing, stale = [], []
        for rel, sources in SPEC_SOURCES.items():
            text = source(sources)
            for key in spec_keys(rel):
                if key in PROFILE_KEYS or key in NOT_SPEC:
                    continue
                known = (rel, key) in KNOWN_GAPS
                if not reads_key(text, key) and not known:
                    missing.append(f"{rel}: `{key}`")
                if reads_key(text, key) and known:
                    stale.append(f"{rel}: `{key}` now matches its program: remove it from KNOWN_GAPS")
        self.assertEqual(missing, [], "spec keys the rules name and no program reads")
        self.assertEqual(stale, [])

    def test_every_project_part_type_is_one_the_program_sorts(self):
        import project_docx
        types = project_part_types()
        self.assertGreaterEqual(len(types), 4)
        unknown = [t for t in types if t not in project_docx.PART_ORDER
                   and ("sanji/references/project.md", t) not in KNOWN_GAPS]
        self.assertEqual(unknown, [])
        self.assertEqual([t for t in types if t in project_docx.PART_ORDER
                          and ("sanji/references/project.md", t) in KNOWN_GAPS], [], "remove it from KNOWN_GAPS")

    def test_the_known_gaps_are_still_in_the_rules(self):
        # A gap whose rule text disappeared is removed from the list too.
        for (rel, key) in KNOWN_GAPS:
            self.assertIn(f"`{key}`", read(rel), (rel, key))


# ---------------------------------------------------------------- proving each builder key with real documents
RUBRIC = ["Escribe correctamente los 3 datos", "Escribe correctamente de 1 a 2 datos",
          "No escribe ningún dato o todos son erróneos"]
LONG_CASE = ("Una soda vende almuerzos a trabajadores de oficinas cercanas. La dueña anota cada pedido en un cuaderno y al "
             "final del día suma a mano lo vendido. Muchas veces los números no coinciden con el dinero de la caja y no "
             "sabe qué platos se venden más. Quiere saber qué datos conviene anotar y cómo ordenarlos para decidir.")
H = lambda text: {"texto": text, "hueco": True}  # noqa: E731
FIGURE_DATA = {
    "mapa_conceptual": {"centro": "Red", "ramas": ["Equipos", H("Enlaces"), "Reglas"]},
    "linea_tiempo": {"eventos": [{"fecha": "1969", "texto": "Primera red"}, {"fecha": "1991", "texto": "La web",
                                                                              "hueco": "texto"},
                                 {"fecha": "2007", "texto": "Teléfonos inteligentes"}]},
    "diagrama_flujo": {"pasos": [{"texto": "Inicio", "tipo": "inicio"}, H("Leer el dato"),
                                 {"texto": "Fin", "tipo": "fin"}]},
    "espina_pescado": {"efecto": "Retrasos", "categorias": [{"nombre": "Personal", "causas": [H("Poca capacitación")]},
                                                            {"nombre": "Equipo", "causas": ["Motos averiadas"]}]},
    "arbol_problemas": {"problema": "Basura en el río", "efectos": ["Malos olores", H("Peces muertos")],
                        "causas": ["Poca recolección", H("Desagües al río")]},
    "cuadro_sinoptico": {"tema": "Materia", "ramas": [{"titulo": "Sustancias puras", "detalles": [H("Elementos")]},
                                                      {"titulo": "Mezclas", "detalles": ["Homogéneas"]}]},
}
FIGURE_ANSWERS = {"mapa_conceptual": "Enlaces", "linea_tiempo": "La web", "diagrama_flujo": "Leer el dato",
                  "espina_pescado": "Poca capacitación", "arbol_problemas": "Peces muertos",
                  "cuadro_sinoptico": "Elementos", "diagrama_rotular": "Teclado"}


def capability_items(picture):
    """{capability: (part extras, item)} with one item per thing the practice program prints."""
    items = {
        "lineas": ({}, {"lineas": 2}),
        "tabla": ({}, {"tabla": {"encabezados": ["Dato", "Uso"], "filas": [["Precio"], ["Cantidad"]], "anchos": [2.0, 4.9],
                                 "escribe": {"Uso": "frase"}}}),
        "correspondencia": ({}, {"correspondencia": [["Red", "Equipos conectados"], ["Nodo", "Equipo de la red"]]}),
        "opciones": ({}, {"opciones": [["A", "Sí"], ["B", "No"]]}),
        "palabras": ({}, {"palabras": ["red", "nodo"], "lineas": 2}),
        "lista": ({}, {"lista": ["Router", "Cable"], "tabla": {"encabezados": ["Equipo", "Medio"], "filas": [[], []],
                                                             "anchos": [3.45, 3.45]}}),
        "construir": ({}, {"construir": 1.0}),
        "sin_escritura": ({}, {"sin_escritura": True}),
        "caso": ({"caso": LONG_CASE}, {"lineas": 2}),
        "consigna": ({"consigna": "CONSIGNA-PRUEBA: lea el texto antes de responder."}, {"lineas": 2}),
        "crucigrama": ({}, {"crucigrama": [{"palabra": "Mercado", "pista": "Donde se compra y se vende."},
                                           {"palabra": "Oferta", "pista": "Lo que se pone a la venta."},
                                           {"palabra": "Precio", "pista": "Lo que se paga."}]}),
        "sopa_letras": ({}, {"sopa_letras": ["Núcleo", "Célula", "Tejido"]}),
        "diagrama_rotular": ({}, {"diagrama_rotular": {"imagen": picture, "rotulos": ["Monitor", "Teclado"]}}),
    }
    items.update({k: ({}, {k: v}) for k, v in FIGURE_DATA.items()})
    return items


def probe_practice():
    """Builds one practice with every capability (one part each) and returns {capability: problem or ""}."""
    from PIL import Image
    tmp = Path(tempfile.mkdtemp())
    picture = tmp / "figura.png"
    Image.new("RGB", (600, 300), (255, 255, 255)).save(picture)
    items = capability_items(str(picture))
    parts = []
    for n, (cap, (extras, item)) in enumerate(items.items(), 1):
        it = dict(item, id=f"{n}.1.", pregunta=f"PREGUNTA-{cap}: resuelva lo que se pide.", aspecto=f"Aspecto {cap}",
                  respuesta="Respuesta de prueba.")
        it["rubrica_grupos"] = [] if n > 1 else None
        if n == 1:
            it.pop("rubrica_grupos")
            it["rubrica"] = RUBRIC
        parts.append(dict(extras, titulo=f"Parte {n} – {cap}", items=[it]))
    spec = {"colegio": "Colegio Técnico Profesional de Pavas", "docente": "Nombre del docente", "numero": 1, "ra": 1,
            "unidad": "Prueba", "titulo": "La soda", "instrucciones": ["Trabaje de forma individual."], "partes": parts}
    out = tmp / "practica.docx"
    practice_docx.build(copy.deepcopy(spec), str(out))
    doc = Document(str(out))
    body = [el for el in doc.element.body if el.tag in (qn("w:p"), qn("w:tbl"))]
    text = lambda el: "".join(t.text or "" for t in el.iter(qn("w:t")))  # noqa: E731
    answers = next(i for i, el in enumerate(body) if text(el) == "Respuestas correctas")
    result = {}
    for cap in items:
        start = next(i for i, el in enumerate(body) if text(el).startswith(f"PREGUNTA-{cap}"))
        nxt = body[start + 1]
        after = body[start + 1:next(i for i in range(start + 1, len(body)) if text(body[i]).startswith("Parte ")
                                    or text(body[i]) == "Rúbricas")]
        lines = [el for el in after if el.tag == qn("w:p") and el.find(".//" + qn("w:pBdr")) is not None
                 and not text(el).strip()]
        tables = [el for el in after if el.tag == qn("w:tbl")]
        key_text = " ".join(text(el) for el in body[answers:])
        checks = {
            "lineas": len(lines) == 2,
            "tabla": bool(tables) and "Precio" in text(tables[0]),
            "correspondencia": bool(tables) and "Columna A" in text(tables[0]),
            "opciones": bool(tables) and "A)" in text(tables[0]),
            "palabras": bool(tables) and "red" in text(tables[0]) and len(lines) == 2,
            "lista": text(nxt).startswith("1. Router") and bool(tables),
            "construir": len(tables) == 1 and not lines,
            "sin_escritura": not lines and not tables,
            "caso": any(text(el).startswith("Caso:") for el in body[:start]),
            "consigna": any(text(el).startswith("CONSIGNA-PRUEBA") for el in body[:start]),
            "crucigrama": bool(tables) and any(text(el) == "Horizontales" for el in after) and "MERCADO" in key_text,
            "sopa_letras": bool(tables) and len(Document(str(out)).tables) and "NUCLEO" in key_text.replace("Ú", "U"),
            "diagrama_rotular": nxt.find(".//" + qn("w:drawing")) is not None and bool(tables)
            and FIGURE_ANSWERS["diagrama_rotular"] in key_text,
        }
        for k in FIGURE_DATA:
            checks[k] = bool(tables) and FIGURE_ANSWERS[k] in key_text and FIGURE_ANSWERS[k] not in text(tables[0])
        result[cap] = "" if checks[cap] else f"«{cap}» no aparece como se espera en la práctica armada"
    return result


class BuildersReallyBuild(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with contextlib.redirect_stdout(io.StringIO()):
            cls.practice = probe_practice()

    def test_every_practice_capability_the_mapping_uses_is_printed(self):
        used = sorted({cap for caps in PRACTICE.values() for cap in caps})
        self.assertEqual([c for c in used if c not in self.practice], [], "capabilities without a probe")
        self.assertEqual({c: self.practice[c] for c in used if self.practice[c]}, {})

    def test_every_figure_and_puzzle_field_of_the_program_is_proven(self):
        for field in practice_docx.FIGURE_FIELDS + ("crucigrama", "sopa_letras"):
            self.assertEqual(self.practice.get(field), "", field)

    def test_every_exam_part_type_builds_with_its_questions_and_answers(self):
        from PIL import Image
        import exam_docx
        from test_exam_docx import BASE, EJECUCION, build, paragraphs
        tmp = Path(tempfile.mkdtemp())
        Image.new("RGB", (600, 300), (255, 255, 255)).save(tmp / "fig.png")
        sel = {"tipo": "seleccion", "instrumento": "Selección de respuesta", "instruccion": "Marque la opción correcta.",
               "items": [{"ra": 1, "pregunta": "Q-seleccion ¿Qué es una red?", "opciones": ["A-seleccion", "Un dato", "Un cable"],
                          "correcta": 0}]}
        parts = {
            "seleccion": sel,
            "correspondencia": {"tipo": "correspondencia", "instrumento": "Correspondencia", "ra": 1,
                                "instruccion": "Relacione cada concepto con su descripción.",
                                "filas": [["Q-correspondencia", "Equipos conectados"], ["Nodo", "Un equipo"]]},
            "identificacion": {"tipo": "identificacion", "instrumento": "Identificación", "ra": 1, "imagen": str(tmp / "fig.png"),
                               "instruccion": "Q-identificacion Escriba el nombre de cada parte numerada.", "respuestas": ["A-identificacion", "Teclado"]},
            "respuesta_corta": {"tipo": "respuesta_corta", "instrumento": "Respuesta corta", "ra": 1,
                                "instruccion": "Responda de forma breve.",
                                "items": [{"pregunta": "Q-respuesta_corta Cite dos equipos de red.", "respuesta": ["A-respuesta_corta", "Switch"]}]},
            "respuesta_restringida": {"tipo": "respuesta_restringida", "instrumento": "Respuesta restringida", "ra": 1,
                                      "instruccion": "Responda con oraciones completas.",
                                      "items": [{"pregunta": "Q-respuesta_restringida Explique por qué una red comparte recursos.",
                                                 "puntos": 2, "respuesta": "A-respuesta_restringida",
                                                 "criterios": [["Explica la razón", 2]]}]},
            "ejercicios": {"tipo": "ejercicios", "instrumento": "Resolución de ejercicios", "ra": 1,
                           "instruccion": "Resuelva.", "items": [{"puntos": 2, "enunciado": "Q-ejercicios Sume 1 + 1 en binario.",
                                                                  "criterio": "Procedimiento", "niveles": [["Logrado", 2, "Correcto"], ["No logrado", 0, "Erróneo"]],
                                                                  "respuesta": "A-ejercicios 10"}]},
            "caso": {"tipo": "caso", "instrumento": "Resolución de casos", "ra": 1, "instruccion": "Lea el caso.",
                     "titulo": "La soda", "texto": LONG_CASE, "rubrica": [["Analiza los datos", 2]],
                     "items": [{"letra": "a", "pregunta": "Q-caso ¿Qué dato falta?", "puntos": 2, "respuesta": "A-caso"}]},
            "ejecucion": dict(EJECUCION, tareas=["Q-ejecucion Liste los productos."], respuesta="A-ejecucion"),
        }
        self.assertEqual(sorted(parts), sorted(exam_docx.PART_TYPES))
        self.assertEqual(sorted(set(EXAM.values())), sorted(exam_docx.PART_TYPES))
        spec = dict(BASE, partes=list(parts.values()))
        spec["total"] = sum(exam_docx.part_points(p) for p in spec["partes"])
        result, out = build(spec)
        self.assertEqual(result.returncode, 0, result.stderr)
        texts = paragraphs(out) + [c.text for t in Document(str(out)).tables for r in t.rows for c in r.cells]
        sheet = paragraphs(out)
        sheet = sheet[sheet.index("Hoja de respuestas"):]
        for n, (kind, part) in enumerate(parts.items()):
            self.assertTrue(any(t.startswith(f"{exam_docx.ROMAN[n]} Parte. {part['instrumento']}") for t in texts), kind)
            self.assertTrue(any(f"Q-{kind}" in t for t in texts), f"{kind}: its question is not printed")
            if kind != "correspondencia":   # the matching answer is the symbols, drawn at random
                self.assertTrue(any(f"A-{kind}" in t for t in sheet), f"{kind}: its answer is not on the answer sheet")

    def test_the_exam_sections_the_rules_name_are_printed(self):
        from test_exam_docx import BASE, SELECCION, build, paragraphs
        rules = read("zoro/references/exam.md")
        for phrase in ("the distribution", "the answer sheet", "«Instrucciones generales:»"):
            self.assertIn(phrase, rules)
        result, out = build(dict(BASE, total=1, partes=[SELECCION]))
        texts = paragraphs(out)
        for printed in ("Distribución de puntos", "Hoja de respuestas", "Instrucciones generales:"):
            self.assertIn(printed, texts)

    def test_every_catalog_component_renders(self):
        from test_word_blocks import BLOCKS, FIGURES, build, source_with
        from PIL import Image
        tmp = Path(tempfile.mkdtemp())
        Image.new("RGB", (400, 200), (90, 90, 90)).save(tmp / "foto.png")
        samples = dict(BLOCKS, **FIGURES, imagen={"imagen": str(tmp / "foto.png"), "pie": "Figura. Foto."})
        names = component_names()
        self.assertEqual([n for n in names if n not in samples], [], "components without a sample to prove them")
        result, out = build(source_with({n: samples[n] for n in names}))
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_the_antologia_and_summary_and_questionnaire_sections_are_printed(self):
        from test_anthology_docx import build, paragraphs
        for phrase in ("«Contenido»", "«Fuentes»"):
            self.assertIn(phrase, read("robin/references/anthology.md"))
        r, out = build()
        self.assertEqual(r.returncode, 0, r.stderr)
        texts = paragraphs(out)
        self.assertIn("Contenido", texts)
        self.assertIn("Fuentes", texts)
        # Summary: the RA banner, a table, a card grid and a key-idea callout (robin summary.md «Format», «Content»).
        rules = read("robin/references/summary.md")
        for phrase in ("«Resultado de aprendizaje» banner", "a table", "a card grid", "a callout for the key idea"):
            self.assertIn(phrase, rules)
        import summary_docx
        tmp = Path(tempfile.mkdtemp())
        spec = {"unidad": "Prueba", "resultados": [{"numero": 1, "texto": "Describir las redes.", "bloques": [
            {"h2": "1. Redes"}, {"p": "Texto del resumen."},
            {"table": {"head": ["Tipo", "Uso"], "rows": [["LAN", "Oficina"], ["WAN", "País"]]}},
            {"grid": [["Equipos", [["", "Nodos"]]], ["Enlaces", [["", "Medios"]]]]},
            {"callout": ["Idea clave", "IDEA-PRUEBA una red comparte recursos."]}]}]}
        summary_docx.build(out, spec, str(tmp / "Resumen.docx"), 12)
        body = " ".join(t.text or "" for t in Document(str(tmp / "Resumen.docx")).element.body.iter(qn("w:t")))
        for printed in ("RESULTADO DE APRENDIZAJE", "LAN", "Equipos", "IDEA-PRUEBA"):
            self.assertIn(printed.lower(), body.lower())
        # Questionnaire: the RA banner, the theme «<n>. <Título>» and each question with its «Respuesta:».
        rules = read("usopp/references/questions.md")
        for phrase in ("«Respuesta:»", "«Resultado de aprendizaje» banner", "«<n>. <Título>»"):
            self.assertIn(phrase, rules)
        import questionnaire_docx
        md = tmp / "book.md"
        md.write_text("# Prueba\n\n# Redes\n\nUna red conecta equipos.\n\n### Preguntas del tema 1\n\n"
                      "1. ¿Qué conecta una red?\n   **Respuesta:** Equipos.\n", encoding="utf-8")
        questionnaire_docx.build(str(md), str(tmp / "Cuestionario.docx"), 1, "Describir las redes.", [1],
                                 school="Colegio Técnico Profesional de Pavas")
        body = [t.text or "" for t in Document(str(tmp / "Cuestionario.docx")).element.body.iter(qn("w:t"))]
        joined = " ".join(body)
        for printed in ("1. Redes", "Respuesta:", "Equipos."):
            self.assertIn(printed, joined)
        self.assertIn("resultado de aprendizaje", joined.lower())

    def test_every_project_part_type_builds(self):
        import project_docx
        tmp = Path(tempfile.mkdtemp())
        types = [t for t in project_part_types() if ("sanji/references/project.md", t) not in KNOWN_GAPS]
        spec = {"colegio": "Colegio Técnico Profesional de Pavas", "unidad": "Prueba", "indicaciones": ["Trabajen en grupo."],
                "partes": [{"tipo": t, "titulo": f"TITULO-{t}", "intro": "Introducción de la parte."} for t in types],
                "rubrica": [{"aspecto": "Investigación", "rubrica": RUBRIC}]}
        project_docx.build(spec, {"numero": 1, "tema": "La soda", "descripcion": "Una soda.", "campo": "la soda"},
                           str(tmp / "p.docx"))
        texts = [Paragraph(p, None).text for p in Document(str(tmp / "p.docx")).element.body.iter(qn("w:p"))]
        for t in types:
            self.assertTrue(any(x.endswith(f"TITULO-{t}") for x in texts), t)
        for printed in ("Indicaciones generales", "Rúbrica", "Grupo 1: La soda"):
            self.assertIn(printed, texts)


if __name__ == "__main__":
    unittest.main()
