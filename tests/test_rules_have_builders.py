"""Every instrument, section and format the rules name, its program builds (creator, note 77: «una prueba compara cada
instrumento que nombran las reglas de cada documento con lo que su programa sabe armar, y falla si falta alguno»; note
84: «que no pase como con crucigramas y sopas de letras»; 2026-11-20: «el programa debe hacer todo»).

How it works:
1. Every rule file of the plugin (skills/**/*.md and agents/*.md) is scanned, whole, for a broad vocabulary of
   instruments, formats, figures, puzzles, organisers, item types and grading instruments, in Spanish and English and
   however they are written (VOCAB). A name is found wherever it is: a list of any kind, a table, a heading, prose.
2. Each rule file belongs to a document (DOCUMENTS); files shared by every document (luffy, chopper, kuma, franky and
   their agents) may name what any program builds. A name the file's document does not build fails, unless that
   mention says the format is NOT used (NEGATIVE, with its reason).
3. What a document builds is proven, key by key, by building a real document with its program and finding in the
   docx the structure that format needs (a grid of numbered cells and its solved grid for a crossword, numbered blanks
   and their answers for a figure, the part heading, its questions and its answers for an exam instrument…).
4. Structured names (the exam's instruments, brook's repertoire, luffy's component table) must also be accounted for:
   with a vocabulary term, or, for plain written formats without one, a generic printable capability that is itself
   proven. A name with a vocabulary term may never be mapped to a generic capability (a crossword is never «lines»).
5. A test adds sixteen new names to a copy of the rules, in every place a rule can hide one, and requires each to fail.

Run: PROFE_NAKAMA_NO_REPORTS=1 <the plugin's Python> -m unittest discover -s tests
"""
import contextlib
import copy
import io
import os
import re
import shutil
import sys
import tempfile
import unicodedata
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


def fold(text):
    """Lower case without accents: a name is found however it is written («Línea de Tiempo», «linea de tiempo»)."""
    return "".join(c for c in unicodedata.normalize("NFD", str(text).lower()) if not unicodedata.combining(c))


def clean(head):
    """A format's name: parentheticals and closing punctuation dropped."""
    return re.sub(r"\s*\([^)]*\)", "", head).strip().rstrip(".:").strip()


# ---------------------------------------------------------------- the vocabulary
# Each key is one thing a document can print (folded regular expressions). A key no document builds is a format no
# program makes: a rule that names it fails until it is built or taken out of the rules.
VOCAB = {
    "crucigrama": [r"crucigramas?", r"crosswords?"],
    "sopa_letras": [r"sopas? de letras", r"word ?search(?:es)?", r"pupiletras"],
    "mapa_conceptual": [r"mapas? conceptual(?:es)?", r"concept maps?", r"mapas? mental(?:es)?", r"mind maps?",
                        r"mapas? cognitivos?", r"cognitive maps?", r"organizador(?:es)? graficos?",
                        r"graphic organi[sz]ers?", r"telaranas?", r"correlaciones"],
    "linea_tiempo": [r"lineas? de tiempo", r"timelines?", r"friso", r"tendedero"],
    "diagrama_flujo": [r"diagramas? de flujo", r"flujogramas?", r"flow ?charts?", r"flow diagrams?"],
    "espina_pescado": [r"espinas? de pescado", r"fishbones?", r"ishikawa", r"diagramas? de causa[- ]efecto",
                       r"cause[- ]and[- ]effect"],
    "arbol_problemas": [r"arbol(?:es)? de (?:problemas|ideas)", r"problem trees?", r"diagrama del por que"],
    "cuadro_sinoptico": [r"cuadros? sinopticos?", r"synoptic (?:tables?|charts?)"],
    "diagrama_rotular": [r"rotul(?:e|en|ar)", r"labels? (?:a|the|on a) (?:simple |given )?diagrams?",
                         r"diagramas? para rotular"],
    "correspondencia": [r"correspondencias?", r"matching (?:items?|exercises?|columns?)", r"asocie", r"pareos?",
                        r"match (?:term|example|cause)", r"collaborative match", r"\(matching"],
    "seleccion": [r"seleccion de respuesta", r"seleccion unica", r"multiple[- ]choice", r"opcion multiple"],
    "identificacion": [r"identificacion(?! del)"],
    "respuesta_corta": [r"respuestas? (?:corta|breve)s?", r"short[- ]answers?"],
    "respuesta_restringida": [r"respuestas? restringidas?", r"restricted answers?"],
    "ejercicios": [r"resolucion de ejercicios"],
    "caso": [r"resolucion de casos", r"estudios? de casos?", r"case stud(?:y|ies)", r"metodo del caso"],
    "ejecucion": [r"examen(?:es)? de ejecucion", r"performance exams?"],
    "examen_escrito": [r"examen(?:es)? escritos?", r"written exams?"],
    "verdadero_falso": [r"verdadero (?:o|y) falso", r"falso (?:o|y) verdadero", r"true (?:or|and) false",
                        r"fact or fiction"],
    "completar": [r"completamiento de frases", r"fill (?:in )?(?:the|a) (?:blanks?|short passage)"],
    "cuadro_comparativo": [r"cuadros? comparativos?", r"comparison charts?", r"cuadro t", r"matriz de (?:clasificacion|induccion)",
                           r"pni", r"sqa", r"qqq", r"scamper"],
    "anagrama": [r"anagramas?", r"anagrams?", r"coded message", r"mensajes? (?:cifrados?|codificados?)"],
    "rubrica": [r"rubricas?", r"rubrics?", r"escalas? de desempeno", r"performance scales?", r"listas? de cotejo"],
    "infografia": [r"infografias?", r"infographics?"],
    "diagrama_venn": [r"diagramas? de venn", r"venn diagrams?"],
    # Formats no program builds today.
    "laberinto": [r"laberintos?", r"mazes?"],
    "acrostico": [r"acrosticos?", r"acrostics?"],
    "bingo": [r"bingos?"],
    "domino": [r"dominos?"],
    "memoria": [r"juegos? de memoria", r"memory games?"],
    "ruleta": [r"ruletas?"],
    "trivia": [r"trivias?", r"jeopardy"],
    "tangram": [r"tangrams?"],
    "ensayo": [r"ensayos?", r"essays?", r"produccion escrita"],
    "debate": [r"debates?", r"dramatizacion(?:es)?", r"role[- ]plays?", r"juegos? de roles?"],
    "jeroglifico": [r"jeroglificos?", r"rebus(?:es)?"],
    "escalera_palabras": [r"escaleras? de palabras", r"word ladders?"],
    "podcast": [r"podcasts?"],
    "comic": [r"comics?", r"historietas?", r"comic strips?"],
    "rueda_atributos": [r"ruedas? de atributos", r"attribute wheels?"],
    "mural": [r"murales?", r"periodicos? murales?"],
    "portafolio": [r"portafolios?", r"portfolios?"],
    "tarjetas_memoria": [r"flash ?cards?", r"tarjetas? de memoria"],
    "pictionary": [r"pictionary", r"pictograma"],
    "linea_numerica": [r"rectas? numericas?", r"number lines?"],
    "grafico_estadistico": [r"graficos? de (?:barras|pastel|lineas)", r"bar charts?", r"pie charts?", r"histogramas?"],
}


def vocab_hits(text):
    """{vocabulary key: [terms found]} in a text."""
    folded = fold(text)
    out = {}
    for key, terms in VOCAB.items():
        for term in terms:
            for m in re.finditer(rf"(?<![a-z]){term}(?![a-z])", folded):
                out.setdefault(key, []).append(m.group(0))
    return out


# ---------------------------------------------------------------- what each document builds
DOCUMENTS = {
    "examen": {"files": ("skills/zoro/", "agents/zoro.md"),
               "builds": {"seleccion", "correspondencia", "identificacion", "respuesta_corta", "respuesta_restringida",
                          "ejercicios", "caso", "ejecucion", "examen_escrito", "rubrica"}},
    "practica": {"files": ("skills/brook/", "agents/brook.md"),
                 "builds": {"crucigrama", "sopa_letras", "mapa_conceptual", "linea_tiempo", "diagrama_flujo",
                            "espina_pescado", "arbol_problemas", "cuadro_sinoptico", "diagrama_rotular",
                            "correspondencia", "caso", "completar", "cuadro_comparativo", "anagrama", "verdadero_falso",
                            "respuesta_corta", "rubrica"}},
    "cuestionario": {"files": ("skills/usopp/", "agents/usopp.md"), "builds": {"respuesta_corta"}},
    "proyecto": {"files": ("skills/sanji/", "agents/sanji.md"), "builds": {"rubrica", "infografia"}},
    "antologia": {"files": ("skills/robin/", "agents/robin.md", "agents/clover.md"),
                  "builds": {"linea_tiempo", "mapa_conceptual", "diagrama_venn", "caso", "grafico_estadistico"}},
    "presentacion": {"files": ("skills/nami/", "agents/nami.md"), "builds": {"linea_tiempo"}},
}
UNION = set().union(*(d["builds"] for d in DOCUMENTS.values()))
# A sentence that says a format is NOT used names it without asking any program to build it (the scan reads each
# sentence on its own; a negation counts only inside that sentence).
NEGATION = re.compile(r"(?<![a-z])(never|nunca|not used|is not used|are not used|no se usa|no se usan|not for|no drawing|"
                      r"prohibid[oa]s?|jamas|ni siquiera)(?![a-z])")
# The words that name a document inside a sentence of a shared file.
DOC_WORDS = {"examen": r"exam(?:en)?s?", "practica": r"practic(?:a|e)s?", "cuestionario": r"(?:cuestionarios?|questionnaires?)",
             "proyecto": r"(?:proyectos?|projects?)", "antologia": r"(?:antologias?|book|libro|summary|resumen)",
             "presentacion": r"(?:presentacion(?:es)?|decks?|slides?)"}
# Inside shared files, files that hold one document's rules.
SHARED_AS = {"skills/luffy/references/components.md": "antologia",
             # The plan names the didactic techniques of the practices it lists (franky teaching-plan.md).
             "skills/franky/references/teaching-plan.md": "practica", "skills/franky/SKILL.md": "practica",
             "agents/franky.md": "practica"}
# Grading instruments every graded document builds (exam, practice, project): shared files speak of them generally.
GRADING = {"rubrica"}


def document_of(rel):
    for name, doc in DOCUMENTS.items():
        if rel.startswith(doc["files"]):
            return name
    return SHARED_AS.get(rel)   # None: shared by every document


def rule_files(root):
    return sorted(list((root / "skills").rglob("*.md")) + list((root / "agents").glob("*.md")))


def rule_sentences(line):
    """The sentences of one line of a rule: split at «. », «; », «! » and «? »."""
    return [x for x in re.split(r"(?<=[.;!?])\s+", line) if x.strip()]


def scan(root=PLUGIN):
    """[(rule file, vocabulary key, terms)] of every format a rule file names that its document does not build. A
    sentence that negates the format names nothing to build. In a file shared by every document, the sentence must
    name a document that builds the format (or every document builds it)."""
    out = []
    every = set.intersection(*(d["builds"] for d in DOCUMENTS.values())) | GRADING
    for path in rule_files(root):
        rel = str(path.relative_to(root))
        doc = document_of(rel)
        found = {}
        for line in path.read_text(encoding="utf-8").splitlines():
            # In a shared file, the documents a line (a bullet, a table row) names say whose format it is.
            named = [d for d, w in DOC_WORDS.items() if re.search(rf"(?<![a-z]){w}(?![a-z])", fold(line))]
            for sentence in rule_sentences(line):
                if NEGATION.search(fold(sentence)):
                    continue
                for key, terms in vocab_hits(sentence).items():
                    if doc is not None:
                        ok = key in DOCUMENTS[doc]["builds"]
                    else:
                        ok = key in every or any(key in DOCUMENTS[d]["builds"] for d in named)
                    if not ok:
                        found.setdefault(key, set()).update(terms)
        out += [(rel, key, sorted(terms)) for key, terms in found.items()]
    return out


FORMAT_NOUNS = re.compile(r"(?<![a-z])(mapa|diagrama|cuadro|organizador|juego|rueda|escalera|grafico|esquema|matriz|"
                          r"plantilla|ficha|map|diagram|chart|game|puzzle|wheel|organizer|grid|cuadricula)(?![a-z])")


def unknown_bold_formats(root=PLUGIN):
    """Bold terms that look like a format («**Rueda de atributos**») and no vocabulary key names."""
    out = []
    for path in rule_files(root):
        for term in re.findall(r"\*\*([^*]{3,60})\*\*", path.read_text(encoding="utf-8")):
            if FORMAT_NOUNS.search(fold(term)) and not vocab_hits(term) and fold(term) not in KNOWN_BOLD:
                out.append((str(path.relative_to(root)), term))
    return out


# Bold terms with a format noun that are not formats (labels and headings of the rules themselves).
KNOWN_BOLD = set()


# ---------------------------------------------------------------- structured names
def exam_names(text=None):
    """The instruments of zoro exam.md «Structure» (numbered, in bold) and the two exam kinds of its heading."""
    text = text or read("zoro/references/exam.md")
    block = text[text.index("## Structure"):text.index("### Grading instruments")]
    names = [m.group(1) for m in re.finditer(r"^\d+\. \*\*(.+?)\*\*", block, re.M)]
    heading = next(line for line in text.splitlines() if line.startswith("## Written or performance exam"))
    return names + re.findall(r"«([^»]+)»", heading)


def repertoire_names(text=None):
    """Every format of brook activity-repertoire.md: table rows, numbered patterns and bullets of any kind."""
    names = []
    for line in (text or read("brook/references/activity-repertoire.md")).splitlines():
        s = line.strip()
        if s.startswith("| ") and not s.startswith(("| Format", "| ---")):
            names.append(clean(s.strip("|").split("|")[0]))
        elif re.match(r"^\d+[.)] ", s):
            body = re.sub(r"^\d+[.)] ", "", s).replace("**", "")
            names.append(clean(body.split(":")[0] if ":" in body else body))
        elif re.match(r"^[-*+] ", s):
            body = s[2:]
            names.append(clean(body.split(":")[0] if ":" in body else body))
    return names


def component_names():
    """The «tipo» column of luffy components.md (the Antología's catalog, built by word_blocks.py)."""
    return re.findall(r"^\| `([a-z-]+)` \|", read("luffy/references/components.md"), re.M)


def project_part_types():
    """The part «tipo» values sanji project.md lists for the spec."""
    line = next(x for x in read("sanji/references/project.md").splitlines() if "every part has `tipo`" in x)
    return re.findall(r"`([a-z_]+)`", line.split("every part has `tipo`:", 1)[1].split(";")[0])


# Repertoire formats with no vocabulary term: plain written or class formats, each printed with a generic capability
# that the practice probe proves. A name with a vocabulary term never goes here (the vocabulary decides it).
GENERIC = {
    "Sort into categories": "lista", "Order steps": "lista", "Explain in two sentences": "lineas",
    "Short everyday case": "caso", "Choose and justify": "opciones", "Choose an action": "opciones",
    "Compare two cases": "caso", "Cartel": "sin_escritura", "One-source microresearch": "consigna",
    "Find evidence in a text": "consigna", "Read a small table": "tabla", "Simple arithmetic check": "construir",
    "Mimed concepts": "sin_escritura", "Guess from clues": "sin_escritura", "Quick roundtable": "lineas",
    "Paired teach-back": "sin_escritura", "Stand-up poll or hand vote": "sin_escritura", "Team question relay": "lineas",
    "Cooperative error hunt": "consigna", "Silent arrange then discuss": "lista", "Charade plus explanation": "lineas",
    "Group cartel": "sin_escritura", "Exit ticket circle": "lineas", "Find and fix an error": "consigna",
    "Error detective": "consigna", "Short real news analysis": "consigna", "New parallel case": "caso",
    "Concept, terminology or association review": "correspondencia", "Cartel, presented by each group": "sin_escritura",
    "Gallery with presentation": "sin_escritura", "Expert jigsaw": "sin_escritura", "Paper design": "construir",
    "Paper escape room": "consigna", "Decision traffic light": "tabla", "Step-by-step protocol": "lineas",
    "Charades": "sin_escritura", "Who am I?": "sin_escritura", "Four corners / opinion line": "sin_escritura",
    "Stations circuit": "sin_escritura", "Response cards": "sin_escritura", "Team rally": "lineas",
    "Analogías, ecuación de colores, mnemotecnia": "lineas", "La plantilla rota": "lineas",
    "Lápices al centro": "lineas", "Cabezas numeradas": "sin_escritura", "Folio giratorio": "lineas",
    "Rompecabezas": "sin_escritura", "Júntate, piensa y comparte": "lineas", "El tour de bases": "sin_escritura",
    "Galería de aprendizaje": "sin_escritura", "El semáforo": "tabla",
    "Método 635, 4x4x4 and lluvia de ideas or escritura de ideas": "lineas", "Phillips 66": "lineas",
    "Charadas": "sin_escritura",
}


def structured_problems(names, allowed):
    """Names with neither a vocabulary term the document builds nor a generic capability; and generic entries that
    hide a vocabulary term."""
    out = []
    for name in names:
        keys = set(vocab_hits(name))
        if keys and name in GENERIC:
            out.append(f"«{name}» names {sorted(keys)} and is mapped to «{GENERIC[name]}»: the vocabulary decides it")
        elif keys - allowed:
            out.append(f"«{name}» names {sorted(keys - allowed)}, which the document does not build")
        elif not keys and name not in GENERIC:
            out.append(f"«{name}» has no builder: add its format to VOCAB and build it, or map a plain written format "
                       "in GENERIC")
    return out


# ---------------------------------------------------------------- spec keys
SPEC_KEY = re.compile(r'^"?([a-z][a-z_]*)"?(?::.*)?$')


def spec_keys(rel):
    """Backticked names in a rule file that read as spec keys (`porcentaje`, `"sin_escritura": true`)."""
    out = []
    for token in re.findall(r"`([^`]+)`", read(rel)):
        m = SPEC_KEY.match(token)
        if m and not token.endswith((".py", ".md", ".docx", "/")):
            out.append(m.group(1))
    return sorted(set(out))


SPEC_SOURCES = {
    "zoro/references/exam.md": ("exam_docx.py",),
    "zoro/SKILL.md": ("exam_docx.py",),
    "brook/references/practice.md": ("practice_docx.py", "word_puzzles.py", "word_figures_practice.py"),
    "sanji/references/project.md": ("project_docx.py", "practice_docx.py"),
    "robin/references/summary.md": ("summary_docx.py",),
}
PROFILE_KEYS = {"school", "teacher", "crest"}   # keys of the teacher's profile (preferences/profile.json), not of a spec
NOT_SPEC = {"tipo"}   # the field itself, whose values are checked by their own mapping
KNOWN_GAPS = {}   # rule texts that do not match their program yet; each must still fail (empty since 2026-11-21)


def source(names):
    return "\n".join((SCRIPTS / n).read_text(encoding="utf-8") for n in names)


def reads_key(text, key):
    return re.search(rf"""["']{re.escape(key)}["']|def {re.escape(key)}\(""", text) is not None


class NamesHaveBuilders(unittest.TestCase):
    def test_every_format_any_rule_file_names_is_built_by_its_document(self):
        self.assertEqual(scan(), [], "formats the rules name and their document's program does not build")

    def test_a_sentence_that_says_never_names_nothing_to_build(self):
        base = Path(tempfile.mkdtemp()) / "profe-nakama"
        (base / "agents").mkdir(parents=True)
        (base / "skills" / "zoro").mkdir(parents=True)
        (base / "skills" / "zoro" / "x.md").write_text("Never a crossword in an exam. The essay is not used.\n",
                                                       encoding="utf-8")
        self.assertEqual(scan(base), [])
        (base / "skills" / "zoro" / "x.md").write_text("Never a crossword in an exam.\nAdd a crossword at the end.\n",
                                                       encoding="utf-8")
        self.assertEqual([k for _, k, _ in scan(base)], ["crucigrama"])

    def test_a_shared_file_names_a_format_only_with_a_document_that_builds_it(self):
        base = Path(tempfile.mkdtemp()) / "profe-nakama"
        (base / "agents").mkdir(parents=True)
        (base / "skills" / "luffy").mkdir(parents=True)
        (base / "skills" / "luffy" / "x.md").write_text("The practice brings a crossword already made.\n", encoding="utf-8")
        self.assertEqual(scan(base), [])
        (base / "skills" / "luffy" / "x.md").write_text("Every document may bring a crossword.\n", encoding="utf-8")
        self.assertEqual([k for _, k, _ in scan(base)], ["crucigrama"])
        (base / "skills" / "luffy" / "x.md").write_text("The exam may bring a crossword.\n", encoding="utf-8")
        self.assertEqual([k for _, k, _ in scan(base)], ["crucigrama"])

    def test_no_bold_format_term_is_missing_from_the_vocabulary(self):
        self.assertEqual(unknown_bold_formats(), [])
        base = Path(tempfile.mkdtemp()) / "profe-nakama"
        (base / "agents").mkdir(parents=True)
        (base / "skills" / "brook").mkdir(parents=True)
        (base / "skills" / "brook" / "x.md").write_text("- **Rueda de ideas cruzadas**: a new format.\n", encoding="utf-8")
        self.assertEqual(len(unknown_bold_formats(base)), 1)

    def test_every_exam_instrument_named_in_the_rules_is_built(self):
        names = exam_names()
        self.assertGreaterEqual(len(names), 9)
        self.assertEqual(structured_problems(names, DOCUMENTS["examen"]["builds"]), [])

    def test_every_practice_format_named_in_the_repertoire_is_built(self):
        names = repertoire_names()
        self.assertGreaterEqual(len(names), 80)
        self.assertEqual(structured_problems(names, DOCUMENTS["practica"]["builds"]), [])
        self.assertEqual([n for n in GENERIC if n not in names], [], "GENERIC entries the rules no longer name")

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
        self.assertEqual([t for t in types if t not in project_docx.PART_ORDER], [])


# ---------------------------------------------------------------- the scan catches a name wherever it hides
ADDITIONS = [   # (rule file, text appended): each names a format its document does not build
    ("skills/zoro/references/exam.md", "\nEach exam may close with a crossword about the unit.\n"),
    ("skills/zoro/references/exam.md", "\n* Laberinto de conceptos para repasar.\n"),
    ("skills/zoro/references/exam.md", "\n  - Diagrama de flujo para completar\n"),
    ("skills/zoro/references/exam.md", "\n10) Sopa de letras con los términos.\n"),
    ("skills/zoro/references/exam.md", "\n8. Mapa conceptual para completar\n"),
    ("skills/zoro/references/exam.md", "\n## Extra\n\nA veces se usa un acróstico.\n"),
    ("skills/brook/references/practice.md", "\n- a bingo of the unit's terms;\n"),
    ("skills/brook/references/activity-repertoire.md", "\nStudents may also play dominó with the terms.\n"),
    ("skills/brook/references/activity-repertoire.md", "\n| Trivia game | Retrieval | 10 min | Ten questions. |\n"),
    ("skills/usopp/references/questions.md", "\n- Some questions come as a sopa de letras.\n"),
    ("skills/usopp/references/questions.md", "\nAdd a mapa conceptual at the end of each theme.\n"),
    ("skills/sanji/references/project.md", "\nEach group also solves a crucigrama about its topic.\n"),
    ("skills/sanji/references/project.md", "\nThe written document includes a línea de tiempo of the business.\n"),
    ("skills/nami/references/slide-design.md", "\nEnd each deck with a crossword slide.\n"),
    ("skills/robin/references/anthology.md", "\nEach theme closes with a word search.\n"),
    ("agents/nami.md", "\nThe deck may include a juego de memoria.\n"),
]
NEW_STRUCTURED = "\n| Labyrinth walk | Retrieval | 10 min | A path drawn on the floor. |\n"


class TheScanCatchesNewNames(unittest.TestCase):
    def test_each_new_name_fails_wherever_it_is_written(self):
        base = tempfile.mkdtemp()
        copy_root = Path(base) / "profe-nakama"
        shutil.copytree(PLUGIN / "skills", copy_root / "skills")
        shutil.copytree(PLUGIN / "agents", copy_root / "agents")
        before = set((r, k) for r, k, _ in scan(copy_root))
        self.assertEqual(before, set())
        missed = []
        for rel, text in ADDITIONS:
            path = copy_root / rel
            original = path.read_text(encoding="utf-8")
            path.write_text(original + text, encoding="utf-8")
            if not [x for x in scan(copy_root) if x[0] == rel]:
                missed.append((rel, text.strip()))
            path.write_text(original, encoding="utf-8")
        self.assertEqual(missed, [], "new names the test did not catch")

    def test_a_new_repertoire_format_without_a_known_term_fails(self):
        text = read("brook/references/activity-repertoire.md") + NEW_STRUCTURED
        self.assertTrue(structured_problems(repertoire_names(text), DOCUMENTS["practica"]["builds"]))

    def test_a_named_format_can_never_be_mapped_to_lines(self):
        saved = dict(GENERIC)
        try:
            GENERIC["Crossword or word search with definitions"] = "lineas"
            names = repertoire_names()
            self.assertTrue(any("the vocabulary decides it" in x
                                for x in structured_problems(names, DOCUMENTS["practica"]["builds"])))
        finally:
            GENERIC.clear()
            GENERIC.update(saved)


# ---------------------------------------------------------------- proving each build with real documents
RUBRIC = ["Escribe correctamente los 3 datos", "Escribe correctamente de 1 a 2 datos",
          "No escribe ningún dato o todos son erróneos"]
LONG_CASE = ("Una soda vende almuerzos a trabajadores de oficinas cercanas. La dueña anota cada pedido en un cuaderno y al "
             "final del día suma a mano lo vendido. Muchas veces los números no coinciden con el dinero de la caja y no "
             "sabe qué platos se venden más. Quiere saber qué datos conviene anotar y cómo ordenarlos para decidir.")
H = lambda text: {"texto": text, "hueco": True}  # noqa: E731
CW = [{"palabra": "Mercado", "pista": "Donde se compra y se vende."}, {"palabra": "Oferta", "pista": "Lo que se pone a la venta."},
      {"palabra": "Precio", "pista": "Lo que se paga."}, {"palabra": "Cliente", "pista": "Quien compra."},
      {"palabra": "Demanda", "pista": "Lo que se quiere comprar."}, {"palabra": "Producto", "pista": "Lo que se vende."}]
SEARCH = ["Núcleo", "Célula", "Tejido", "Órgano", "Sistema"]
FIGURES = {
    "mapa_conceptual": ({"centro": "Red", "ramas": ["Equipos", H("Enlaces"), {"texto": "Reglas", "enlace": H("ordenan")}]},
                        ["Enlaces", "ordenan"]),
    "linea_tiempo": ({"eventos": [{"fecha": "1969", "texto": "Primera red"}, {"fecha": "1991", "texto": "La web",
                                                                               "hueco": "texto"},
                                  {"fecha": "2007", "texto": "Teléfonos inteligentes"}]}, ["La web"]),
    "diagrama_flujo": ({"pasos": [{"texto": "Inicio", "tipo": "inicio"}, H("Leer el dato"),
                                  {"texto": "Fin", "tipo": "fin"}]}, ["Leer el dato"]),
    "espina_pescado": ({"efecto": "Retrasos", "categorias": [{"nombre": "Personal", "causas": [H("Poca capacitación")]},
                                                             {"nombre": "Equipo", "causas": ["Motos averiadas"]}]},
                       ["Poca capacitación"]),
    "arbol_problemas": ({"problema": "Basura en el río", "efectos": ["Malos olores", H("Peces muertos")],
                         "causas": ["Poca recolección", H("Desagües al río")]}, ["Peces muertos", "Desagües al río"]),
    "cuadro_sinoptico": ({"tema": "Materia", "ramas": [{"titulo": "Sustancias puras", "detalles": [H("Elementos")]},
                                                       {"titulo": "Mezclas", "detalles": ["Homogéneas"]}]}, ["Elementos"]),
}


def practice_items(tmp):
    """{key: (part extras, item)}: one item per thing the practice program prints."""
    from PIL import Image
    picture = Path(tmp) / "figura.png"
    Image.new("RGB", (600, 300), (255, 255, 255)).save(picture)
    items = {
        "lineas": ({}, {"lineas": 2}),
        "respuesta_corta": ({}, {"lineas": 3}),
        "tabla": ({}, {"tabla": {"encabezados": ["Dato", "Uso"], "filas": [["Precio"], ["Cantidad"]], "anchos": [2.0, 4.9],
                                 "escribe": {"Uso": "frase"}}}),
        "cuadro_comparativo": ({}, {"tabla": {"encabezados": ["Aspecto", "Ventaja", "Desventaja"],
                                              "filas": [["Costo"], ["Velocidad"]], "anchos": [2.0, 2.45, 2.45],
                                              "escribe": {"Ventaja": "frase", "Desventaja": "frase"}}}),
        "verdadero_falso": ({}, {"tabla": {"encabezados": ["Afirmación", "V o F"],
                                           "filas": [["Una red comparte recursos."], ["Un cable es inalámbrico."]],
                                           "anchos": [5.4, 1.5], "escribe": {"V o F": "letra"}}}),
        "correspondencia": ({}, {"correspondencia": [["Red", "Equipos conectados"], ["Nodo", "Equipo de la red"]]}),
        "opciones": ({}, {"opciones": [["A", "Sí"], ["B", "No"]]}),
        "completar": ({}, {"palabras": ["red", "nodo"], "lineas": 2}),
        "lista": ({}, {"lista": ["Router", "Cable"], "tabla": {"encabezados": ["Equipo", "Medio"], "filas": [[], []],
                                                             "anchos": [3.45, 3.45]}}),
        "construir": ({}, {"construir": 1.0}),
        "sin_escritura": ({}, {"sin_escritura": True}),
        "caso": ({"caso": LONG_CASE}, {"lineas": 2}),
        "consigna": ({"consigna": "CONSIGNA-PRUEBA: lea el texto antes de responder."}, {"lineas": 2}),
        "anagrama": ({"consigna": "ANAGRAMA-PRUEBA: ordene las letras de «DRE» y de «DOON»."}, {"lineas": 2}),
        "crucigrama": ({}, {"crucigrama": CW}),
        "sopa_letras": ({}, {"sopa_letras": SEARCH}),
        "diagrama_rotular": ({}, {"diagrama_rotular": {"imagen": str(picture), "pedido_docente": "use esta imagen", "rotulos": [
            {"nombre": "Monitor", "x": 0.3, "y": 0.4}, {"nombre": "Teclado", "x": 0.7, "y": 0.7}]}}),
        "rubrica": ({}, {"lineas": 2}),
    }
    items.update({k: ({}, {k: v[0]}) for k, v in FIGURES.items()})
    return items


def probe_practice():
    """Builds one practice with every key (one part each) and returns {key: problem or ""}, checking the structure each
    format needs in the docx."""
    import word_puzzles
    tmp = tempfile.mkdtemp()
    items = practice_items(tmp)
    parts = []
    for n, (key, (extras, item)) in enumerate(items.items(), 1):
        it = dict(item, id=f"{n}.1.", pregunta=f"PREGUNTA-{key}: resuelva lo que se pide.", aspecto=f"Aspecto {key}",
                  respuesta="Respuesta de prueba.")
        if n == 1:
            it["rubrica"] = RUBRIC
        else:
            it["rubrica_grupos"] = []
        parts.append(dict(extras, titulo=f"Parte {n} – {key}", items=[it]))
    spec = {"colegio": "Colegio Técnico Profesional de Pavas", "docente": "Nombre del docente", "numero": 1, "ra": 1,
            "unidad": "Prueba", "titulo": "La soda", "modalidad": "individual",
            "instrucciones": ["Lea con atención cada parte."], "partes": parts}
    out = Path(tmp) / "practica.docx"
    # One part per key in one document: only this probe may go past two parts; every other rule still applies.
    from unittest import mock
    with mock.patch.object(practice_docx, "MAX_PARTS", len(parts)):
        practice_docx.build(copy.deepcopy(spec), str(out))
    doc = Document(str(out))
    body = [el for el in doc.element.body if el.tag in (qn("w:p"), qn("w:tbl"))]
    text = lambda el: "".join(t.text or "" for t in el.iter(qn("w:t")))  # noqa: E731
    cells = lambda el: [["".join(t.text or "" for t in tc.iter(qn("w:t"))) for tc in tr.iter(qn("w:tc"))]  # noqa: E731
                        for tr in el.iter(qn("w:tr"))]
    answers = next(i for i, el in enumerate(body) if text(el) == "Respuestas correctas")

    def block(start, stop_words):
        end = next((i for i in range(start + 1, len(body)) if text(body[i]).startswith(stop_words)), len(body))
        return body[start + 1:end]
    result = {}
    for key in items:
        start = next(i for i, el in enumerate(body[:answers]) if text(el).startswith(f"PREGUNTA-{key}"))
        after = block(start, ("Parte ", "Rúbricas"))
        key_at = next(i for i, el in enumerate(body) if i > answers and f"PREGUNTA-{key}" in text(el))
        answer = block(key_at, ("Parte ",)) if key_at < len(body) - 1 else []
        lines = [el for el in after if el.tag == qn("w:p") and el.find(".//" + qn("w:pBdr")) is not None
                 and not text(el).strip()]
        tables = [el for el in after if el.tag == qn("w:tbl")]
        heads = cells(tables[0])[0] if tables else []
        ok = {
            "lineas": len(lines) == 2, "respuesta_corta": len(lines) == 3,
            "tabla": heads == ["Dato", "Uso"], "cuadro_comparativo": heads == ["Aspecto", "Ventaja", "Desventaja"],
            "verdadero_falso": heads == ["Afirmación", "V o F"],
            "correspondencia": bool(tables) and heads[0] == "Columna A" and len(cells(tables[0])) == 3,
            "opciones": bool(tables) and "A)" in text(tables[0]),
            "completar": bool(tables) and "red" in text(tables[0]) and len(lines) == 2,
            "lista": bool(after) and text(after[0]).startswith("1. Router") and bool(tables),
            "construir": len(tables) == 1 and not lines and not text(tables[0]).strip(),
            "sin_escritura": not lines and not tables,
            "caso": any(text(el).startswith("Caso:") for el in body[start - 3:start]),
            "consigna": any(text(el).startswith("CONSIGNA-PRUEBA") for el in body[start - 3:start]),
            "anagrama": any(text(el).startswith("ANAGRAMA-PRUEBA") for el in body[start - 3:start]) and len(lines) == 2,
            "rubrica": any("Logrado" in text(el) and "(3 pts)" in text(el) and "No logrado" in text(el)
                           for el in body if el.tag == qn("w:tbl")),
        }
        if key == "crucigrama":
            # The clues come first, in a two-column table; then the board (2026-12-07).
            grid, solved = cells(tables[1]), [r for t in answer if t.tag == qn("w:tbl") for r in [cells(t)]][0]
            numbers = [c for row in grid for c in row if c]
            runs = []
            for lines_ in (solved, [list(col) for col in zip(*solved)]):
                for row in lines_:
                    runs += [w for w in "".join(c or " " for c in row).split() if len(w) > 1]
            ok[key] = (all(c.isdigit() for c in numbers) and len(numbers) >= 2
                       and sorted(runs) == sorted(word_puzzles.letters(e["palabra"]) for e in CW)
                       and "Horizontales" in text(tables[0]) and "Verticales" in text(tables[0]))
        if key == "sopa_letras":
            grid = cells(tables[0])
            square = len(grid) == len(grid[0]) >= 8 and all(len(c) == 1 for row in grid for c in row)
            ok[key] = square and all(word_puzzles._occurrences(grid, word_puzzles.letters(w)) == 1 for w in SEARCH)
        if key in FIGURES:
            student = " ".join(c for row in cells(tables[0]) for c in row) if tables else ""
            key_text = " ".join(" ".join(c for row in cells(t) for c in row) if t.tag == qn("w:tbl") else text(t)
                                for t in answer)
            wanted = FIGURES[key][1]
            ok[key] = bool(tables) and all(f"({n})" in student and w not in student and f"({n}) {w}" in key_text
                                           for n, w in enumerate(wanted, 1))
        if key == "diagrama_rotular":
            ok[key] = (bool(after) and after[0].find(".//" + qn("w:drawing")) is not None and bool(tables)
                       and len(cells(tables[0])) == 3 and "Teclado" in " ".join(text(t) for t in answer))
        result[key] = "" if ok[key] else f"«{key}» no aparece como se espera en la práctica armada"
    return result


def probe_exam():
    """Builds one exam with every part type and returns {key: problem or ""} (heading, question, answer, rubric)."""
    import exam_docx
    from test_exam_docx import BASE, EJECUCION, build, paragraphs
    from test_exam_short_answer import CORR, THEMES, antologia, deck_with, lesson, picture
    tmp = tempfile.mkdtemp()
    shown = picture(tmp, "partes.png")
    taught = str(lesson(tmp, [("1. Seguridad de la información", ""), ("Los pilares", THEMES[0][1])], name="Clase.pptx"))
    material = [str(antologia(tmp, THEMES)), str(deck_with(tmp, shown)), taught]
    slide = {"archivo": taught, "diapositiva": 2}   # every question names the class slide it comes from
    parts = {
        "seleccion": {"tipo": "seleccion", "instrumento": "Selección de respuesta", "instruccion": "Marque la opción.",
                      "items": [{"ra": 1, "mide": "M-seleccion", "pregunta": "Q-seleccion ¿Qué es una red?",
                                 "opciones": ["A-seleccion", "Un dato", "Una selección"], "correcta": 0,
                                 "diapositivas": [slide] * 3}]},
        # «selección» in a wrong option too: the probe's markers never give the answer away (exam_docx exstem)
        "correspondencia": dict(CORR, instruccion="Q-correspondencia Relacione cada concepto con su descripción.",
                                diapositivas=[slide] * len(CORR["filas"])),
        "identificacion": {"tipo": "identificacion", "instrumento": "Identificación", "ra": 1,
                           "fuente": {"archivo": material[1], "diapositiva": 1, "imagen": 2},
                           "marcas": [[0.3, 0.4], [0.75, 0.6]],
                           "instruccion": "Q-identificacion Escriba el nombre de cada parte.",
                           "respuestas": ["A-identificacion", "Teclado"]},
        "respuesta_corta": {"tipo": "respuesta_corta", "instrumento": "Respuesta corta", "ra": 1,
                            "instruccion": "Responda de forma breve.",
                            "items": [{"mide": "M-respuesta_corta", "pregunta": "Q-respuesta_corta Cite dos equipos de red.",
                                       "respuesta": ["A-respuesta_corta", "Switch"], "diapositivas": [slide]}]},
        "respuesta_restringida": {"tipo": "respuesta_restringida", "instrumento": "Respuesta restringida", "ra": 1,
                                  "instruccion": "Responda con oraciones completas.",
                                  "items": [{"mide": "M-restringida", "pregunta": "Q-respuesta_restringida Explique una razón de compartir.",
                                             "puntos": 2, "respuesta": "A-respuesta_restringida", "diapositivas": [slide],
                                             "criterios": [["CRIT-restringida explica la razón", 2]]}]},
        "ejercicios": {"tipo": "ejercicios", "instrumento": "Resolución de ejercicios", "ra": 1, "instruccion": "Resuelva.",
                       "items": [{"mide": "M-ejercicios", "puntos": 2, "enunciado": "Q-ejercicios Sume 1 + 1 en binario.", "criterio": "Procedimiento",
                                  "niveles": [["Logrado", 2, "Correcto"], ["No logrado", 0, "Erróneo"]],
                                  "respuesta": "A-ejercicios 10", "diapositivas": [slide]}]},
        "caso": {"tipo": "caso", "instrumento": "Resolución de casos", "ra": 1, "instruccion": "Lea el caso.",
                 "titulo": "La soda", "texto": LONG_CASE, "rubrica": [["Analiza los datos", 2]],
                 "items": [{"mide": "M-caso", "letra": "a", "pregunta": "Q-caso ¿Qué dato falta?", "puntos": 2, "respuesta": "A-caso",
                            "diapositivas": [slide]}]},
        "ejecucion": dict(EJECUCION, tareas=["Q-ejecucion Liste los productos."], respuesta="A-ejecucion"),
    }
    assert sorted(parts) == sorted(exam_docx.PART_TYPES)
    spec = dict(BASE, partes=list(parts.values()), material_aprobado=material)
    spec["total"] = sum(exam_docx.part_points(p) for p in spec["partes"])
    result, out = build(spec)
    if result.returncode:
        return {k: f"el examen no se armó: {result.stderr[-300:]}" for k in list(parts) + ["rubrica"]}
    texts = paragraphs(out)
    tables = [c.text for t in Document(str(out)).tables for r in t.rows for c in r.cells]
    sheet = texts[texts.index("Hoja de respuestas"):]
    out_ = {}
    for n, (kind, part) in enumerate(parts.items()):
        heading = any(t.startswith(f"{exam_docx.ROMAN[n]} Parte. {part['instrumento']}") for t in texts)
        question = any(f"Q-{kind}" in t for t in texts + tables)
        answer = kind == "correspondencia" or any(f"A-{kind}" in t for t in sheet)   # the matching answer is symbols
        out_[kind] = "" if heading and question and answer else f"«{kind}»: falta su encabezado, su pregunta o su respuesta"
    rubric = "Rúbrica de evaluación" in texts and "CRIT-restringida explica la razón" in tables
    out_["rubrica"] = "" if rubric else "la rúbrica no se imprime con su parte"
    out_["examen_escrito"] = "" if "Utilizar lapicero de tinta negra o azul." in " ".join(texts) else "sin examen escrito"
    return out_


def probe_others():
    """{(document, key): problem or ""} for the questionnaire, the project, the Antología and the deck."""
    out = {}
    tmp = Path(tempfile.mkdtemp())
    import questionnaire_docx
    md = tmp / "book.md"
    md.write_text("# Prueba\n\n# Redes\n\nUna red conecta equipos.\n\n### Preguntas del tema 1\n\n"
                  "1. ¿Qué conecta una red?\n   **Respuesta:** Equipos.\n", encoding="utf-8")
    questionnaire_docx.build(str(md), str(tmp / "c.docx"), 1, "Describir las redes.", [1],
                             school="Colegio Técnico Profesional de Pavas")
    q = " ".join(t.text or "" for t in Document(str(tmp / "c.docx")).element.body.iter(qn("w:t")))
    out[("cuestionario", "respuesta_corta")] = "" if "¿Qué conecta una red?" in q and "Respuesta:" in q else "sin preguntas"
    import project_docx
    spec = {"colegio": "Colegio Técnico Profesional de Pavas", "unidad": "Prueba", "indicaciones": ["Trabajen en grupo."],
            "partes": [{"tipo": "elaboracion", "titulo": "Infografía", "intro": "INTRO-elaboracion: el grupo elabora una "
                        "infografía digital."}],
            "rubrica": [{"aspecto": "Infografía", "rubrica": RUBRIC}]}
    project_docx.build(spec, {"numero": 1, "tema": "La soda", "descripcion": "Una soda.", "campo": "la soda"},
                       str(tmp / "p.docx"))
    pdoc = Document(str(tmp / "p.docx"))
    ptext = [Paragraph(p, None).text for p in pdoc.element.body.iter(qn("w:p"))]
    out[("proyecto", "infografia")] = "" if any(t.startswith("INTRO-elaboracion") for t in ptext) else "sin parte"
    out[("proyecto", "rubrica")] = "" if any("Logrado" in c.text for t in pdoc.tables for r in t.rows
                                             for c in r.cells) else "sin rúbrica"
    from test_word_blocks import BLOCKS, FIGURES as BLOCK_FIGURES, build, source_with
    result, aout = build(source_with({"linea-de-tiempo": BLOCK_FIGURES["linea-de-tiempo"],
                                      "mapa-conceptual": BLOCK_FIGURES["mapa-conceptual"],
                                      "venn": BLOCK_FIGURES["venn"], "caso": BLOCKS["caso"],
                                      "barras": BLOCK_FIGURES["barras"]}))
    from test_anthology_docx import paragraphs
    atext = paragraphs(aout) if result.returncode == 0 else []
    drawings = Document(str(aout)).inline_shapes if result.returncode == 0 else []
    for key, mark in (("linea_tiempo", BLOCK_FIGURES["linea-de-tiempo"]["pie"]),
                      ("mapa_conceptual", BLOCK_FIGURES["mapa-conceptual"]["pie"]),
                      ("diagrama_venn", BLOCK_FIGURES["venn"]["pie"]), ("caso", "CASO  El taller"),
                      ("grafico_estadistico", BLOCK_FIGURES["barras"]["pie"])):
        out[("antologia", key)] = "" if any(mark in t for t in atext) and len(drawings) >= 3 else f"sin {key}"
    import pptx_engine as m
    from pptx import Presentation
    from test_pptx_engine import FONTS
    m.use_design(fonts_dir=FONTS, title_font="Arial", title_bold_font="Arial", body_font="Arial", body_bold_font="Arial",
                 ink="101820", soft_ink="2A2F3A", accent="0A84FF", background="F4F6FA")
    deck = m.Deck()   # the engine's own timeline component, saved and read back
    m.timeline(deck.new_slide().shapes, [{"fecha": y, "etiqueta": f"Hito del año {y}"} for y in ("1969", "1991", "2007")])
    deck.prs.save(str(tmp / "t.pptx"))
    shapes = list(Presentation(str(tmp / "t.pptx")).slides[0].shapes)
    names = [s.name for s in shapes]
    dates = [s.text_frame.text for s in shapes if s.name.startswith("Fecha")]
    out[("presentacion", "linea_tiempo")] = "" if sum(n.startswith("~Riel") for n in names) == 3 \
        and sum(n.startswith("Hito") for n in names) == 3 and dates == ["1969", "1991", "2007"] \
        and sum(n.startswith("Evento") for n in names) == 3 else "sin línea de tiempo"
    return out


class BuildersReallyBuild(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with contextlib.redirect_stdout(io.StringIO()):
            cls.proven = {("practica", k): v for k, v in probe_practice().items()}
            cls.proven.update({("examen", k): v for k, v in probe_exam().items()})
            cls.proven.update(probe_others())

    def test_every_key_each_document_builds_is_proven_by_a_real_document(self):
        unproven = [(d, k) for d, doc in DOCUMENTS.items() for k in sorted(doc["builds"]) if (d, k) not in self.proven]
        self.assertEqual(unproven, [], "keys a document claims to build without a probe")
        failed = {dk: why for dk, why in self.proven.items() if why}
        self.assertEqual(failed, {})

    def test_every_generic_capability_is_proven(self):
        for cap in sorted(set(GENERIC.values())):
            self.assertEqual(self.proven.get(("practica", cap)), "", cap)

    def test_every_figure_and_puzzle_field_of_the_program_is_proven(self):
        for field in practice_docx.FIGURE_FIELDS + ("crucigrama", "sopa_letras"):
            self.assertEqual(self.proven.get(("practica", field)), "", field)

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
        from test_word_blocks import BLOCKS, FIGURES as BLOCK_FIGURES, build, source_with
        from PIL import Image
        tmp = Path(tempfile.mkdtemp())
        Image.new("RGB", (400, 200), (90, 90, 90)).save(tmp / "foto.png")
        samples = dict(BLOCKS, **BLOCK_FIGURES, imagen={"imagen": str(tmp / "foto.png"), "pie": "Figura. Foto."})
        names = component_names()
        self.assertEqual([n for n in names if n not in samples], [], "components without a sample to prove them")
        result, out = build(source_with({n: samples[n] for n in names}))
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_the_antologia_summary_and_questionnaire_sections_are_printed(self):
        from test_anthology_docx import build, paragraphs
        for phrase in ("«Contenido»", "«Fuentes»"):
            self.assertIn(phrase, read("robin/references/anthology.md"))
        r, out = build()
        self.assertEqual(r.returncode, 0, r.stderr)
        texts = paragraphs(out)
        self.assertIn("Contenido", texts)
        self.assertIn("Fuentes", texts)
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
        rules = read("usopp/references/questions.md")
        for phrase in ("«Respuesta:»", "«Resultado de aprendizaje» banner", "«<n>. <Título>»"):
            self.assertIn(phrase, rules)

    def test_every_project_part_type_builds(self):
        import project_docx
        tmp = Path(tempfile.mkdtemp())
        types = project_part_types()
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
