"""Crosswords, word searches and figures a practice hands the student already made (brook practice.md; creator, note 84:
«no quiero que el estudiante invente un crucigrama o una sopa de letras, debemos darselo ya hecho y el resolver el
puzzle»; 2026-11-20: «el programa debe hacer todo»): scripts/word_puzzles.py and scripts/word_figures_practice.py.

Each way-out test builds what the control refuses, checks it is refused, applies the way out and checks it passes.

Run: PYTHONPATH=<python components> python3 -m unittest discover -s tests
"""
import contextlib
import copy
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

os.environ["PROFE_NAKAMA_NO_REPORTS"] = "1"
ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "plugins" / "profe-nakama" / "scripts"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(ROOT / "tests"))

from docx import Document  # noqa: E402
from docx.oxml.ns import qn  # noqa: E402

import practice_docx as p  # noqa: E402
import word_figures_practice as wf  # noqa: E402
import word_puzzles as wp  # noqa: E402
from test_page_check import ARIAL  # noqa: E402

WORDS = ["Mercado", "Oferta", "Demanda", "Precio", "Producto", "Cliente", "Competencia", "Publicidad"]
CLUES = [{"palabra": w, "pista": f"Pista de {w.lower()}."} for w in WORDS]
SEARCH = ["Núcleo", "Membrana", "Citoplasma", "Mitocondria", "Ribosoma", "Vacuola", "Lisosoma", "Cloroplasto"]
RUBRIC = ["Escribe correctamente las 8 palabras", "Escribe correctamente de 1 a 7 palabras",
          "No escribe ninguna palabra o todas son erróneas"]


SECOND = {"titulo": "Parte 2 – Precio", "items": [{"id": "2.1.", "pregunta": "Explique qué pasa con el precio cuando sube "
          "la demanda.", "lineas": 4, "aspecto": "Precio", "rubrica": RUBRIC, "respuesta": "Sube."}]}


def spec_with(item, extra_parts=()):
    base = {"id": "1.1.", "pregunta": "Resuelva lo que se pide.", "aspecto": "Palabras", "rubrica": RUBRIC}
    return {"colegio": "Colegio Técnico Profesional de Pavas", "docente": "Nombre del docente", "numero": 1, "ra": 1,
            "unidad": "Mercadeo", "titulo": "El mercado", "instrucciones": ["Trabaje de forma individual."],
            "partes": [{"titulo": "Parte 1 – Vocabulario", "items": [dict(base, **item)]}, *extra_parts]}


def run(spec):
    tmp = Path(tempfile.mkdtemp())
    (tmp / "spec.json").write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
    out = tmp / "out.docx"
    r = subprocess.run([sys.executable, str(SCRIPTS / "practice_docx.py"), str(tmp / "spec.json"), str(out)],
                       capture_output=True, text=True)
    return r, out


def raw_build(spec):
    """practice_docx.build without the page fitting: the document as the spec gives it."""
    out = Path(tempfile.mkdtemp()) / "out.docx"
    p.build(copy.deepcopy(spec), str(out))
    return Document(str(out))


def body_texts(doc):
    return ["".join(t.text or "" for t in el.iter(qn("w:t"))) for el in doc.element.body if el.tag == qn("w:p")]


def runs(cells):
    """Every maximal run of 2+ letters across and down in a crossword's cells."""
    rows = 1 + max(r for r, _ in cells)
    cols = 1 + max(c for _, c in cells)
    out = []
    for lines in ([[(r, c) for c in range(cols)] for r in range(rows)], [[(r, c) for r in range(rows)] for c in range(cols)]):
        for line in lines:
            word = ""
            for cell in line + [None]:
                if cell is not None and cell in cells:
                    word += cells[cell]
                else:
                    if len(word) > 1:
                        out.append(word)
                    word = ""
    return out


class Crossword(unittest.TestCase):
    def test_every_word_is_placed_and_no_other_word_appears(self):
        cw = wp.crossword(CLUES)
        self.assertEqual(sorted(runs(cw.cells)), sorted(wp.letters(w) for w in WORDS))
        self.assertLessEqual(max(cw.rows, cw.cols), wp.MAX_SIDE)
        self.assertEqual(len(cw.across) + len(cw.down), len(WORDS))

    def test_the_numbers_start_each_word_in_reading_order(self):
        cw = wp.crossword(CLUES)
        self.assertEqual(sorted(cw.numbers.values()), list(range(1, len(cw.numbers) + 1)))
        cells = sorted(cw.numbers, key=lambda rc: cw.numbers[rc])
        self.assertEqual(cells, sorted(cells))

    def test_the_same_words_always_give_the_same_grid(self):
        self.assertEqual(wp.crossword(CLUES).cells, wp.crossword(copy.deepcopy(CLUES)).cells)

    def test_accents_diaeresis_and_case_are_grid_letters_and_n_tilde_stays(self):
        self.assertEqual(wp.letters("niño"), "NIÑO")
        self.assertEqual(wp.letters("Pingüino"), "PINGUINO")
        self.assertEqual(wp.letters("  Canción "), "CANCION")
        cw = wp.crossword([{"palabra": "Niño", "pista": "Persona pequeña."}, {"palabra": "Año", "pista": "Doce meses."}])
        self.assertIn("Ñ", cw.cells.values())


class WordSearch(unittest.TestCase):
    def test_every_word_reads_in_exactly_one_place_and_the_grid_is_square(self):
        ws = wp.word_search(SEARCH)
        self.assertTrue(all(len(row) == ws.side for row in ws.grid))
        self.assertLessEqual(ws.side, wp.MAX_SIDE)
        for spelling, r, c, (dr, dc) in ws.placements:
            word = wp.letters(spelling)
            self.assertEqual("".join(ws.grid[r + dr * i][c + dc * i] for i in range(len(word))), word)
            self.assertEqual(wp._occurrences(ws.grid, word), 1, word)

    def test_the_same_words_always_give_the_same_grid(self):
        self.assertEqual(wp.word_search(SEARCH).grid, wp.word_search(list(SEARCH)).grid)

    def test_only_letters_of_the_alphabet_fill_the_grid(self):
        ws = wp.word_search(SEARCH)
        self.assertTrue(all(ch in wp.ALPHABET for row in ws.grid for ch in row))


class Inputs(unittest.TestCase):
    def refused(self, build, needle):
        with self.assertRaises(wp.PuzzleError) as e:
            build()
        self.assertIn(needle, str(e.exception))

    def test_impossible_or_bad_words_are_refused_with_a_clear_message(self):
        c = lambda words, **kw: wp.crossword([dict({"palabra": w, "pista": "Pista."}, **kw) for w in words])  # noqa: E731
        self.refused(lambda: c(["Base de datos", "Dato"]), "una sola palabra")
        self.refused(lambda: c(["Red2", "Dato"]), "una sola palabra")
        self.refused(lambda: c(["Web-site", "Dato"]), "una sola palabra")
        self.refused(lambda: c(["Té", "Dato"]), "menos de 3 letras")
        self.refused(lambda: c(["Electroencefalografía", "Dato"]), "admite 15")
        self.refused(lambda: c(["Célula", "CELULA"]), "se repite")
        self.refused(lambda: c(["Dato"]), "al menos 2 palabras")
        self.refused(lambda: c(["Abc", "Xyz"]), "no se pueden cruzar")
        self.refused(lambda: c(["Mercado", "Precio"], pista="  "), "no tiene pista")
        self.refused(lambda: wp.crossword([{"palabra": "", "pista": "x"}, {"palabra": "Dato", "pista": "x"}]), "vacía")
        self.refused(lambda: wp.crossword(["Mercado", "Precio"]), "{\"palabra\"")
        self.refused(lambda: wp.word_search(["Red", "Redes", "Nodo"]), "se lee dentro de «Redes»")
        self.refused(lambda: wp.word_search(["Sol", "Los", "Nodo"]), "al revés")
        self.refused(lambda: wp.word_search([chr(65 + k) * 15 for k in range(10)]), "15 × 15")   # 150 letters

    def test_an_item_with_both_puzzles_is_refused(self):
        with self.assertRaises(wp.PuzzleError):
            wp.prepare({"partes": [{"items": [{"id": "1.1.", "crucigrama": CLUES, "sopa_letras": SEARCH}]}]})


class PracticeBuild(unittest.TestCase):
    def test_the_crossword_is_printed_with_its_clues_and_solved_in_the_answers(self):
        doc = raw_build(spec_with({"crucigrama": CLUES}))
        texts = body_texts(doc)
        self.assertIn("Horizontales", texts)
        self.assertIn("Verticales", texts)
        grid, solved = doc.tables[0], doc.tables[2]
        letters = {c.text for r in grid.rows for c in r.cells}
        self.assertFalse(letters & set("ABCDEFGHIJKLMNÑOPQRSTUVWXYZ"))   # the student's grid has no letters
        self.assertIn("M", {c.text for r in solved.rows for c in r.cells})
        self.assertTrue(any(t.startswith("8. ") and ("Horizontal" in t or "Vertical" in t) for t in texts))

    def test_the_word_search_is_printed_with_its_word_list_and_solved_in_the_answers(self):
        doc = raw_build(spec_with({"sopa_letras": SEARCH}))
        texts = body_texts(doc)
        self.assertIn("Palabras para buscar:", texts)
        box = doc.tables[1]
        self.assertIn("NÚCLEO", box.cell(0, 0).text)
        self.assertTrue(any(t.startswith("1. NÚCLEO: fila") for t in texts))

    def test_a_puzzle_item_has_no_answer_lines(self):
        self.assertFalse(p.written({"crucigrama": CLUES}))
        self.assertFalse(p.written({"sopa_letras": SEARCH}))
        self.assertTrue(p.written({"lineas": 3}))   # a written question keeps its lines (unchanged)

    @unittest.skipUnless(ARIAL.exists(), "the page model measures text with the macOS Arial files")
    def test_a_crossword_practice_fits_its_pages(self):
        r, out = run(spec_with({"crucigrama": CLUES}, [SECOND]))
        self.assertEqual(r.returncode, 0, r.stderr)
        import check_pages
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(check_pages.check(str(out), "practica")[1], [])


class WayOuts(unittest.TestCase):
    def test_puzzle_way_out(self):
        r, out = run(spec_with({"crucigrama": [{"palabra": "Abc", "pista": "x"}, {"palabra": "Xyz", "pista": "y"}]}))
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("no se pueden cruzar", r.stderr)
        self.assertFalse(out.exists())
        r, _ = run(spec_with({"crucigrama": CLUES}))   # words that share letters
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_puzzlemake_way_out(self):
        for asked in ("Elabore un crucigrama con los conceptos.", "CREE una sopa de letras con diez palabras.",
                      "Inventen un crucigrama para sus compañeros.", "Diseñe una sopa de letras.",
                      "Arme un crucigrama con las palabras del tema."):
            spec = spec_with({"pregunta": asked, "crucigrama": CLUES})
            self.assertTrue(any("haga el juego" in why for _, why in p.check_practice(spec)), asked)
        spec = spec_with({"crucigrama": CLUES})
        spec["instrucciones"] = ["Elaboren una sopa de letras en parejas."]
        self.assertTrue(any("haga el juego" in why for _, why in p.check_practice(spec)))
        r, _ = run(spec_with({"pregunta": "Resuelva el crucigrama con las pistas.", "crucigrama": CLUES}))
        self.assertEqual(r.returncode, 0, r.stderr)   # handed already made, to solve

    def test_puzzlemissing_way_out(self):
        spec = spec_with({"pregunta": "Resuelva la sopa de letras.", "lineas": 2, "respuesta": "x"})
        self.assertTrue(any("que el punto no trae" in why for _, why in p.check_practice(spec)))
        r, _ = run(spec_with({"pregunta": "Resuelva la sopa de letras.", "sopa_letras": SEARCH}, [SECOND]))
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_figure_way_out(self):
        bad = {"mapa_conceptual": {"centro": "Red", "ramas": ["Equipos", "Enlaces"]}}   # nothing to complete
        r, out = run(spec_with(dict(bad, aspecto="Mapa")))
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("no tiene ningún hueco", r.stderr)
        self.assertFalse(out.exists())
        good = {"mapa_conceptual": {"centro": "Red", "ramas": ["Equipos", {"texto": "Enlaces", "hueco": True}]}}
        r, _ = run(spec_with(good))
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_figuremissing_way_out(self):
        for said in ("Complete el mapa conceptual.", "Complete la LÍNEA DE TIEMPO.", "Complete el diagrama de flujo.",
                     "Complete la espina de pescado.", "Complete el árbol de problemas.", "Complete el cuadro sinóptico."):
            spec = spec_with({"pregunta": said, "lineas": 2, "respuesta": "x"})
            self.assertTrue(any("el punto no la trae" in why for _, why in p.check_practice(spec)), said)
        spec = spec_with({"pregunta": "Complete el mapa conceptual.",
                          "mapa_conceptual": {"centro": "Red", "ramas": ["Equipos", {"texto": "Enlaces", "hueco": True}]}})
        self.assertFalse(p.check_practice(spec))


H = lambda text: {"texto": text, "hueco": True}  # noqa: E731
FIGURES = {
    "mapa_conceptual": {"centro": "Ecosistema", "ramas": ["Productores", H("Consumidores"), {"texto": "Descomponedores",
                                                                                            "enlace": "reciclan"}]},
    "linea_tiempo": {"eventos": [{"fecha": "1821", "texto": "Independencia"}, {"fecha": "1848", "texto": "República",
                                                                                "hueco": "texto"},
                                 {"fecha": "1856", "texto": "Campaña Nacional", "hueco": "fecha"}]},
    "diagrama_flujo": {"pasos": [{"texto": "Inicio", "tipo": "inicio"}, H("Leer el monto"),
                                 {"texto": "¿Alcanza el saldo?", "tipo": "decision", "no": H("Avisar saldo insuficiente")},
                                 {"texto": "Entregar el dinero"}, {"texto": "Fin", "tipo": "fin"}]},
    "espina_pescado": {"efecto": "Entregas tarde", "categorias": [
        {"nombre": "Personal", "causas": ["Pocos repartidores", H("Poca capacitación")]},
        {"nombre": "Métodos", "causas": [H("Rutas sin planificar")]},
        {"nombre": "Equipo", "causas": ["Motos averiadas"]}]},
    "arbol_problemas": {"problema": "Basura en el río", "efectos": ["Malos olores", H("Peces muertos")],
                        "causas": [H("Poca recolección"), "Desagües al río"]},
    "cuadro_sinoptico": {"tema": "Materia", "ramas": [{"titulo": "Sustancias puras", "detalles": [H("Elementos"), "Compuestos"]},
                                                      {"titulo": H("Mezclas"), "detalles": ["Homogéneas"]}]},
}


class Figures(unittest.TestCase):
    def test_blanks_are_numbered_in_reading_order_with_their_answers(self):
        fig = wf.prepare("diagrama_flujo", FIGURES["diagrama_flujo"])
        self.assertEqual(fig["respuestas"], ["Leer el monto", "Avisar saldo insuficiente"])
        fig = wf.prepare("linea_tiempo", FIGURES["linea_tiempo"])
        self.assertEqual(fig["respuestas"], ["República", "1856"])

    def test_every_figure_prints_blanks_for_the_student_and_answers_in_the_key(self):
        for kind, data in FIGURES.items():
            doc = raw_build(spec_with({kind: data, "pregunta": "Complete lo que falta."}))
            fig = wf.prepare(kind, data)
            student, key = doc.tables[0], doc.tables[2]
            student_text = " ".join(c.text for r in student.rows for c in r.cells)
            key_text = " ".join(c.text for r in key.rows for c in r.cells)
            for n, answer in enumerate(fig["respuestas"], 1):
                self.assertIn(f"({n})", student_text, kind)
                self.assertNotIn(answer, student_text, kind)
                self.assertIn(f"({n}) {answer}", key_text, kind)
            self.assertFalse(p.check_practice(spec_with({kind: data})), kind)

    def test_a_merged_figure_never_splits_across_pages(self):
        import check_pages
        for kind in ("espina_pescado", "cuadro_sinoptico"):
            doc = raw_build(spec_with({kind: FIGURES[kind]}))
            self.assertFalse(check_pages.splittable(doc.tables[0]), kind)

    def test_bad_figures_are_refused_with_a_clear_message(self):
        cases = [
            ("mapa_conceptual", {"centro": H("Red"), "ramas": [H("a"), H("b")]}, "todo es hueco"),
            ("mapa_conceptual", {"centro": "Red", "ramas": [H(str(k)) for k in range(9)]}, "de 2 a 8"),
            ("mapa_conceptual", {"centro": "Red", "ramas": [H("a"), ""]}, "no tiene texto"),
            ("mapa_conceptual", {"ramas": [H("a"), "b"]}, "falta «centro»"),
            ("linea_tiempo", {"eventos": [{"fecha": "1900", "texto": "a", "hueco": "texto"}, {"fecha": "1850", "texto": "b"},
                                          {"fecha": "1950", "texto": "c"}]}, "no van en orden"),
            ("linea_tiempo", {"eventos": [{"fecha": "1900", "texto": "a", "hueco": "todo"}, {"fecha": "1950", "texto": "b"},
                                          {"fecha": "1990", "texto": "c"}]}, "«hueco» es"),
            ("diagrama_flujo", {"pasos": ["Inicio", {"texto": "¿Hay?", "tipo": "decision"}, H("Fin")]}, "«No»"),
            ("diagrama_flujo", {"pasos": ["Inicio", {"texto": "Hay saldo", "tipo": "decision", "no": "x"}, H("Fin")]},
             "como pregunta"),
            ("diagrama_flujo", {"pasos": ["Inicio", {"texto": "x", "tipo": "bucle"}, H("Fin")]}, "«tipo»"),
            ("espina_pescado", {"efecto": "E", "categorias": [{"nombre": "A", "causas": [H("x")]}]}, "de 2 a 6"),
            ("arbol_problemas", {"problema": "P", "efectos": ["a", H("b")], "causas": [H("c")] * 6}, "de 2 a 5"),
            ("cuadro_sinoptico", {"tema": "T", "ramas": [{"titulo": "A", "detalles": [H("x")] * 5},
                                                         {"titulo": "B", "detalles": ["y"]}]}, "de 1 a 4"),
            ("diagrama_rotular", {"imagen": "/no/existe.png", "rotulos": ["a", "b"]}, "no se encuentra la imagen"),
        ]
        for kind, data, needle in cases:
            with self.assertRaises(wf.FigureSpecError, msg=kind) as e:
                wf.prepare(kind, data)
            self.assertIn(needle, str(e.exception), kind)

    def test_an_item_with_two_figures_is_refused(self):
        with self.assertRaises(wf.FigureSpecError):
            wf.prepare_all({"partes": [{"items": [{"id": "1.1.", "mapa_conceptual": FIGURES["mapa_conceptual"],
                                                   "linea_tiempo": FIGURES["linea_tiempo"]}]}]})

    def test_a_given_picture_is_labelled_in_a_table(self):
        from PIL import Image
        picture = Path(tempfile.mkdtemp()) / "partes.png"
        Image.new("RGB", (800, 400), (255, 255, 255)).save(picture)
        doc = raw_build(spec_with({"diagrama_rotular": {"imagen": str(picture), "rotulos": ["Monitor", "Teclado"]}}))
        self.assertEqual([c.text for c in doc.tables[0].columns[1].cells], ["Nombre de la parte", "", ""])
        self.assertIn("Teclado", [c.text for c in doc.tables[2].columns[1].cells])
        self.assertTrue(doc.inline_shapes)


if __name__ == "__main__":
    unittest.main()
