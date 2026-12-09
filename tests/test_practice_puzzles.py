"""Crosswords, word searches and figures a practice hands the student already made (brook practice.md; creator, note 84:
«no quiero que el estudiante invente un crucigrama o una sopa de letras, debemos darselo ya hecho y el resolver el
puzzle»; 2026-11-20: «el programa debe hacer todo»): scripts/word_puzzles.py and scripts/word_figures_practice.py.

Each way-out test builds what the control refuses, checks it is refused, applies the way out and checks it passes.

Run: PROFE_NAKAMA_NO_REPORTS=1 <the plugin's Python> -m unittest discover -s tests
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
import content_checks as cc  # noqa: E402
import word_figures_practice as wf  # noqa: E402
import word_puzzles as wp  # noqa: E402
from test_page_check import ARIAL  # noqa: E402

WORDS = ["Mercado", "Oferta", "Demanda", "Precio", "Producto", "Cliente", "Comprador", "Marca"]   # 55 letters
CLUES = [{"palabra": w, "pista": f"Definición número {k} del tema estudiado."} for k, w in enumerate(WORDS, 1)]
LONG_WORDS = ["Nutriente", "Clorofila", "Estomas", "Glucosa", "Oxígeno", "Sol", "Raíz", "Dióxido", "Energía",
              "Absorción"]   # long words within the totals (crossword: 6 words 42 letters, 7 46, 8 53, 10 69)
SEARCH = ["Núcleo", "Membrana", "Citoplasma", "Cromosoma", "Ribosoma", "Vacuola", "Lisosoma", "Centriolo"]
SIX = ["Núcleo", "Membrana", "Citoplasma", "Ribosoma", "Vacuola", "Lisosoma"]   # a 10 × 10 grid: fits with its words beside
SHORT = ["Núcleo", "Célula", "Tejido", "Órgano", "Vacuola"]   # an 8 × 8 grid: fits centred with its words below
RUBRIC = ["Escribe correctamente las 8 palabras", "Escribe correctamente de 1 a 7 palabras",
          "No escribe ninguna palabra o todas son erróneas"]


SECOND = {"titulo": "Parte 2 – Precio", "items": [{"id": "2.1.", "pregunta": "Explique qué pasa con el precio cuando sube "
          "la demanda.", "lineas": 4, "aspecto": "Precio", "rubrica": RUBRIC, "respuesta": "Sube."}]}


def spec_with(item, extra_parts=()):
    base = {"id": "1.1.", "pregunta": "Resuelva lo que se pide.", "aspecto": "Palabras", "rubrica": RUBRIC}
    return {"colegio": "Colegio Técnico Profesional de Pavas", "docente": "Nombre del docente", "numero": 1, "ra": 1,
            "unidad": "Mercadeo", "titulo": "El mercado", "modalidad": "individual",
            "instrucciones": ["Lea con atención cada parte."],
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


def hard_breaks_in_the_practice(out):
    """The texts that follow a hard page break before the rubric: a part moved to the next page (none allowed)."""
    body = [el for el in Document(str(out)).element.body if el.tag == qn("w:p")]
    found = []
    for k, el in enumerate(body):
        if any(br.get(qn("w:type")) == "page" for br in el.iter(qn("w:br"))):
            nxt = next(("".join(t.text or "" for t in e.iter(qn("w:t"))) for e in body[k + 1:]
                        if "".join(t.text or "" for t in e.iter(qn("w:t"))).strip()), "")
            if nxt.startswith(("Rúbrica", "Respuestas")):
                break
            found.append(nxt)
    return found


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
        cw = wp.crossword([{"palabra": w, "pista": "Pista."} for w in ("Niño", "Año", "Mercado", "Oferta", "Precio", "Demanda")])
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

    def test_words_read_left_to_right_in_four_directions_and_start_anywhere_they_fit(self):
        # creator, 2026-11-24: horizontal, vertical, diagonal down and diagonal up (left to right, from below); «una
        # diagonal pueden empezar en el medio si entra».
        self.assertEqual(set(wp.SEARCH_DIRECTIONS), {(0, 1), (1, 0), (1, 1), (-1, 1)})
        used, mid_up = set(), False
        sets = [SEARCH, ["Sol", "Luna", "Marte", "Tierra", "Venus"], ["Red", "Nodo", "Cable", "Router", "Switch", "Fibra"],
                ["Mercado", "Oferta", "Demanda", "Precio", "Cliente", "Marca", "Venta"]]
        for words in sets:
            ws = wp.word_search(words)
            for spelling, r, c, d in ws.placements:
                self.assertIn(d, wp.SEARCH_DIRECTIONS)
                used.add(d)
                n = len(wp.letters(spelling))
                end = (r + d[0] * (n - 1), c + d[1] * (n - 1))
                self.assertTrue(0 <= end[0] < ws.side and 0 <= end[1] < ws.side)
                mid_up = mid_up or (d == wp.DIAGONAL_UP and r < ws.side - 1 and c > 0)
                self.assertEqual(wp._occurrences(ws.grid, wp.letters(spelling)), 1, spelling)
        self.assertEqual(used, set(wp.SEARCH_DIRECTIONS))
        self.assertTrue(mid_up, "no word on the up-right diagonal started mid-grid")

    def test_the_answer_key_names_the_up_diagonal(self):
        ws = wp.WordSearch([["A"] * 5 for _ in range(5)], [("Sol", 3, 1, wp.DIAGONAL_UP), ("Mar", 0, 0, wp.DIAGONAL)])
        self.assertEqual(wp.word_search_answer_lines(ws), ["SOL: fila 4, columna 2, diagonal hacia arriba",
                                                           "MAR: fila 1, columna 1, diagonal hacia abajo"])

    def test_every_count_from_5_to_10_builds(self):
        sets = [["Célula", "Núcleo", "Membrana", "Citoplasma", "Ribosoma", "Vacuola", "Lisosoma", "Organelo",
                 "Centriolo", "Pared"],
                ["Teclado", "Monitor", "Mouse", "Parlante", "Impresora", "Escáner", "Memoria", "Procesador", "Disco",
                 "Fuente"], WORDS + ["Consumidor", "Venta"], LONG_WORDS]
        for words in sets:
            for n in range(wp.MIN_WORDS, wp.MAX_WORDS + 1):
                self.assertEqual(len(wp.word_search(words[:n]).placements), n)
                if n < wp.MIN_CROSS_WORDS:   # a crossword takes 6 to 10 (creator, 2026-12-07)
                    continue
                entries = [{"palabra": w, "pista": "Pista."} for w in words[:n]]
                if sum(len(wp.letters(w)) for w in words[:n]) > wp.CROSS_TOTAL[n]:   # too many letters (2026-12-08)
                    with self.assertRaises(wp.PuzzleError):
                        wp.crossword(entries)
                    continue
                cw = wp.crossword(entries)
                self.assertEqual(len(cw.across) + len(cw.down), n, (words[0], n))

    def test_only_letters_of_the_alphabet_fill_the_grid(self):
        ws = wp.word_search(SEARCH)
        self.assertTrue(all(ch in wp.ALPHABET for row in ws.grid for ch in row))


class Inputs(unittest.TestCase):
    def refused(self, build, needle):
        with self.assertRaises(wp.PuzzleError) as e:
            build()
        self.assertIn(needle, str(e.exception))

    def test_impossible_or_bad_words_are_refused_with_a_clear_message(self):
        filler = ["Mercado", "Oferta", "Precio", "Demanda"]   # words that cross, so each list has the 6 words a crossword needs
        c = lambda words, **kw: wp.crossword([dict({"palabra": w, "pista": "Pista."}, **kw) for w in words + filler])  # noqa: E731
        s = lambda words: wp.word_search(words + ["Mercado", "Oferta"])  # noqa: E731
        self.refused(lambda: c(["Base de datos", "Dato"]), "una sola palabra")
        self.refused(lambda: c(["Red2", "Dato"]), "una sola palabra")
        self.refused(lambda: c(["Web-site", "Dato"]), "una sola palabra")
        self.refused(lambda: c(["Té", "Dato"]), "menos de 3 letras")
        self.refused(lambda: c(["Electroencefalografía", "Dato"]), "como máximo 10")
        self.refused(lambda: c(["Célula", "CELULA"]), "se repite")
        self.refused(lambda: c(["Abc", "Xyz"]), "no se pueden cruzar")
        self.refused(lambda: c(["Mercado", "Precio"], pista="  "), "no tiene pista")
        self.refused(lambda: wp.crossword([{"palabra": "", "pista": "x"}] + [{"palabra": w, "pista": "x"} for w in
                                                                             ("Dato", "Mercado", "Oferta", "Precio", "Demanda")]), "vacía")
        self.refused(lambda: wp.crossword(["Mercado", "Precio"]), "{\"palabra\"")
        self.refused(lambda: s(["Red", "Redes", "Nodo"]), "se lee dentro de «Redes»")
        self.refused(lambda: s(["Sol", "Los", "Nodo"]), "al revés")
        self.refused(lambda: wp.word_search([chr(65 + k) * 11 for k in range(10)]), "como máximo 10")

    def test_an_item_with_both_puzzles_is_refused(self):
        with self.assertRaises(wp.PuzzleError):
            wp.prepare({"partes": [{"items": [{"id": "1.1.", "crucigrama": CLUES, "sopa_letras": SEARCH}]}]})


class PracticeBuild(unittest.TestCase):
    def test_the_crossword_is_printed_with_its_clues_and_solved_in_the_answers(self):
        doc = raw_build(spec_with({"crucigrama": CLUES}))
        texts = body_texts(doc)
        clues = [p.text for c in doc.tables[0].rows[0].cells for p in c.paragraphs]   # two columns before the board
        self.assertEqual((clues.count("Horizontales"), clues.count("Verticales")), (1, 1))
        self.assertEqual(len([t for t in clues if __import__("re").match(r"\d+\. .+ \(\d+\)$", t)]), len(CLUES))
        grid, solved = doc.tables[1], doc.tables[-1]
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

    def test_the_word_search_cells_have_air_and_the_usual_layout_comes_first(self):
        # Creator, 2026-12-07: «Podrías hacer que cada celda crezca un poco más, para que las letras luzcan más
        # separadas» and «la sopa de letras actual, centrada y con las palabras abajo en horizontal, eso debe quedar»
        from docx.enum.table import WD_TABLE_ALIGNMENT
        doc = raw_build(spec_with({"sopa_letras": SEARCH}))
        grid = doc.tables[0]
        self.assertEqual(grid.alignment, WD_TABLE_ALIGNMENT.CENTER)
        self.assertAlmostEqual(grid.rows[0].cells[0].width.inches, wp.SEARCH_CELL, places=2)
        self.assertGreater(wp.SEARCH_CELL, 0.42)   # the cell before this change
        self.assertIn("Palabras para buscar:", body_texts(doc))
        self.assertIn("NÚCLEO", doc.tables[1].cell(0, 0).text)   # the words below, in one box

    def test_the_air_never_shrinks_the_cells_and_fewer_words_never_go_under_the_old_cell(self):
        # Creator, 2026-12-07 (Word screenshot): the air fitting had shrunk the cells to 0.4 in, under the 0.42 in before
        out = Path(tempfile.mkdtemp()) / "out.docx"
        p.build(copy.deepcopy(spec_with({"sopa_letras": SEARCH})), str(out), air=0.8)
        self.assertAlmostEqual(Document(str(out)).tables[0].rows[0].cells[0].width.inches, wp.SEARCH_CELL, places=2)
        ws = wp.word_search(SEARCH)
        self.assertEqual(wp.search_cell(ws, 0.5), wp.SEARCH_MIN_CELL)
        self.assertEqual(wp.SEARCH_MIN_CELL, 0.42)

    def test_the_words_box_breaks_its_own_lines_with_room_to_spare(self):
        # Creator, 2026-12-07: «las palabras quedaron en otra página»: one line measured at 475 of 486 pt went to two
        # lines in Word and pushed the box to the next page.
        import docx_pages
        words = ["Núcleo", "Membrana", "Citoplasma", "Ribosoma", "Vacuola", "Lisosoma"]
        doc = raw_build(spec_with({"sopa_letras": words}))
        cell = doc.tables[1].cell(0, 0)
        lines = cell.text.split("\n")
        self.assertGreater(len(lines), 1)
        f = docx_pages.font(12, False)
        for line in lines:
            self.assertLessEqual(f.getlength(line) / docx_pages.SCALE, p.BOX_FILL * (6.9 * 72 - 10.8) + 1, line)
        self.assertEqual(" ".join(lines).count("·"), len(words) - 1)   # every word once, one dot between two words

    def test_beside_the_grid_the_words_table_keeps_its_right_border_inside_its_cell(self):
        # Creator, 2026-12-07 (Word screenshot): the words table had no right border.
        words = [w.upper() for w in SIX]
        doc = Document()
        outer = wp.word_search_beside(doc, wp.word_search(SIX), words)
        right = outer.rows[0].cells[1]
        listed = right.tables[0]
        self.assertLessEqual(listed.columns[0].width.inches + wp.CELL_PAD, right.width.inches + 1e-6)

    def test_a_grid_never_runs_past_the_page_width(self):
        ws = wp.word_search(["Nutrientes", "Transporte", "Citoplasma", "Cromosomas", "Organelos",
                             "Membranas", "Ribosomas", "Lisosomas", "Vacuolas", "Nucleolos"])
        self.assertLessEqual(ws.side * wp.search_cell(ws), wp.TEXT_WIDTH + 1e-9)

    def test_when_the_usual_layout_does_not_fit_the_words_go_beside_the_grid(self):
        # Creator, 2026-12-07: «la opción vertical te la doy como alternativa cuando no entra en la hoja y si cambia a
        # vertical si entra»
        from unittest import mock
        import check_pages
        from docx_pages import row_heights
        real = check_pages.check

        def check(out, kind):   # a page with no room for the box of words under the grid
            fills, problems = real(out, kind)
            usual = "Palabras para buscar:" in body_texts(Document(str(out)))
            return fills, problems + (["página 1: la sopa de letras no entra"] if usual else [])
        spec = spec_with({"sopa_letras": SIX, "respuesta": "Ver la sopa resuelta."})
        out = Path(tempfile.mkdtemp()) / "out.docx"
        with mock.patch.object(check_pages, "check", check):
            p.build_fitted(copy.deepcopy(spec), str(out))
        doc = Document(str(out))
        self.assertEqual(real(out, "practica")[1], [])   # the real page check passes too
        outer = doc.tables[0]
        grid_cell, words_cell = outer.rows[0].cells
        grid, listed = grid_cell.tables[0], words_cell.tables[0]
        self.assertEqual((len(grid.rows), len(grid.columns)), (wp.word_search(SIX).side,) * 2)
        self.assertEqual(words_cell.paragraphs[0].text, "Palabras para buscar:")
        self.assertEqual([r.cells[0].text for r in listed.rows], [w.upper() for w in SIX])   # one word per row
        self.assertNotIn("Palabras para buscar:", body_texts(doc))   # no box below
        # The page model counts the tables inside the cells: the row is at least as tall as the grid.
        side = len(grid.rows) * grid.rows[0].cells[0].width.inches * 72
        self.assertGreaterEqual(row_heights(outer, 6.9 * 72)[0], side)
        texts = body_texts(doc)
        self.assertTrue(any(t.startswith("1. NÚCLEO: fila") for t in texts))   # the answers page, as before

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


NET = [("Router", "Equipo que envía datos entre redes."),
       ("Switch", "Equipo que une computadoras de una red."),
       ("Servidor", "Computadora que da servicios a otras."), ("Cliente", "Computadora que pide servicios."),
       ("Protocolo", "Reglas para que los equipos se hablen."), ("Paquete", "Trozo de datos que viaja por la red."),
       ("Cable", "Medio físico que une dos equipos."), ("Antena", "Pieza que envía y recibe señales."),
       ("Puerto", "Punto de conexión de un equipo."), ("Firewall", "Barrera que frena el tráfico peligroso.")]
NET_CLUES = [{"palabra": w, "pista": c} for w, c in NET]


def shade(cell):
    e = cell._tc.find(f"{qn('w:tcPr')}/{qn('w:shd')}")
    return None if e is None else e.get(qn("w:fill"))


def border(cell, side):
    e = cell._tc.find(f"{qn('w:tcPr')}/{qn('w:tcBorders')}/{qn('w:' + side)}")
    return None if e is None else e.get(qn("w:val"))


class CrosswordLook(unittest.TestCase):
    """What the creator asked on 2026-12-07 and 2026-12-08 for the crossword."""

    def test_a_whole_board_with_black_cells_and_no_line_between_two_black_cells(self):
        # «un crucigrama para mi es un tablero completo … LOs cuadros que no llevan letras van rellenos en negro»
        doc = raw_build(spec_with({"crucigrama": CLUES}))
        cw = wp.crossword(CLUES)
        grid = doc.tables[1]
        self.assertEqual((len(grid.rows), len(grid.columns)), (cw.rows, cw.cols))
        for r, row in enumerate(grid.rows):
            for c, cell in enumerate(row.cells):
                black = (r, c) not in cw.cells
                self.assertEqual(shade(cell) == "000000", black, (r, c))
                for side, (y, x) in (("top", (r - 1, c)), ("bottom", (r + 1, c)), ("left", (r, c - 1)), ("right", (r, c + 1))):
                    inside = 0 <= y < cw.rows and 0 <= x < cw.cols
                    both_black = black and inside and (y, x) not in cw.cells
                    self.assertEqual(border(cell, side), "nil" if both_black else "single", (r, c, side))

    def test_the_clues_go_before_the_board_in_two_columns_at_11_points_with_their_letter_count(self):
        # «ubicá las palabras antes del crucigrama en 2 columnas … Baja el tamaño de letra de esos textos de pistas a 11»
        doc = raw_build(spec_with({"crucigrama": CLUES}))
        cw = wp.crossword(CLUES)
        left, right = doc.tables[0].rows[0].cells
        self.assertEqual(left.paragraphs[0].text, "Horizontales")
        self.assertEqual(right.paragraphs[0].text, "Verticales")
        for cell, words in ((left, cw.across), (right, cw.down)):
            clues = cell.paragraphs[1:]
            self.assertEqual(len(clues), len(words))
            for par in clues:
                self.assertRegex(par.text, r"^\d+\. .+ \(\d+\)$")
                self.assertEqual({r.font.size.pt for r in par.runs}, {11.0})
                self.assertFalse(par.paragraph_format.left_indent)   # the whole width of its column
        self.assertEqual(round(doc.tables[0].rows[0].cells[0].width.inches, 2), round(wp.TEXT_WIDTH / 2, 2))

    def test_both_clue_headings_sit_at_the_top_at_the_same_height(self):
        # creator, 2026-12-08: «Lo de los titulos si deben quedar a la misma altura» (5 across and 1 down here too)
        clues = [{"palabra": w, "pista": c} for w, c in NET]
        for spec in (spec_with({"crucigrama": CLUES}), spec_with({"crucigrama": clues})):
            doc = raw_build(spec)
            for cell in doc.tables[0].rows[0].cells:
                v = cell._tc.find(f"{qn('w:tcPr')}/{qn('w:vAlign')}")
                self.assertEqual(v.get(qn("w:val")), "top")
            self.assertEqual([c for c in cc.table_rules(doc) if "alineación vertical" in c], [])
        grid = raw_build(spec_with({"crucigrama": CLUES})).tables[1]
        self.assertEqual(grid.rows[0].cells[0]._tc.find(f"{qn('w:tcPr')}/{qn('w:vAlign')}").get(qn("w:val")), "center")

    def test_the_numbers_are_two_points_smaller_and_cells_are_whole_points(self):
        doc = raw_build(spec_with({"crucigrama": CLUES}))
        grid = doc.tables[1]
        sizes = {r.font.size.pt for row in grid.rows for c in row.cells for p_ in c.paragraphs for r in p_.runs}
        self.assertEqual(sizes, {9.0})   # it was 11 (creator, 2026-12-07: «que le bajaras uno o dos puntos»)
        self.assertEqual(grid.rows[0].height.pt, round(grid.rows[0].height.pt))
        self.assertEqual(grid.rows[0].height.pt, 36.0)   # the word search's 0.5 in

    def test_each_word_is_one_rubric_row_of_one_point_with_no_en_proceso(self):
        # «debe ser una línea por cada paalabra … esa columna de en proceso la suprimes del todo»
        doc = raw_build(spec_with({"crucigrama": CLUES}, [SECOND]))
        rubrics = [t for t in doc.tables if t.rows[0].cells[0].text == "Aspectos para evaluar"]
        self.assertEqual(len(rubrics), 2)
        heads = [[c.text for c in t.rows[0].cells] for t in rubrics]
        self.assertEqual(heads[1], ["Aspectos para evaluar", "Logrado\n(1 pt)", "No logrado\n(0 pts)", "Puntos"])
        self.assertIn("En proceso\n(2 pts)", heads[0])
        words = [r.cells[0].text for r in rubrics[1].rows[1:-1]]
        self.assertEqual(len(words), len(CLUES))
        self.assertTrue(all(__import__("re").search(r"\d+ (horizontal|vertical)$", w) for w in words), words)
        self.assertEqual(rubrics[1].rows[-1].cells[0].text, f"Total: {3 + len(CLUES)} puntos")
        self.assertEqual(p.rubric_points(spec_with({"crucigrama": CLUES}, [SECOND])), 3 + len(CLUES))
        between = rubrics[0]._tbl.getnext()
        self.assertEqual(between.tag, qn("w:p"))   # air between the two tables

    def test_the_answers_board_is_smaller_than_the_students_and_always_fits(self):
        doc = raw_build(spec_with({"crucigrama": NET_CLUES}))
        solved = doc.tables[-1]
        width = sum(c.width.inches for c in solved.rows[0].cells)
        self.assertLessEqual(width, wp.TEXT_WIDTH)
        self.assertLess(solved.rows[0].height.pt, doc.tables[1].rows[0].height.pt)

    def test_a_crossword_practice_has_one_general_bullet(self):
        # «Únicamente para la práctica de crucigrama, deja las indicaciones generales así»
        texts = body_texts(raw_build(spec_with({"crucigrama": CLUES})))
        bullets = [t for t in texts if t.startswith("•")]
        self.assertEqual(bullets, ["•\xa0Trabajo individual. Entregue el trabajo en la fecha y hora establecidas; si lo "
                                   "entrega después, se revisará de forma formativa."])
        self.assertEqual(len([t for t in body_texts(raw_build(spec_with({"sopa_letras": SEARCH}))) if t.startswith("•")]), 3)

    @unittest.skipUnless(ARIAL.exists(), "the page model measures text with the macOS Arial files")
    def test_ten_words_fit_on_the_first_page_on_a_board_as_wide_as_the_page(self):
        # «un crucigrama de 10 palabras es igual de válido»; «no me gusta que no tenga el ancho total de la página»
        r, out = run(spec_with({"crucigrama": NET_CLUES, "pregunta": "Lea cada pista y escriba la palabra que "
                                "corresponde, una letra por casilla.", "respuesta": "Ver el crucigrama resuelto."}))
        self.assertEqual(r.returncode, 0, r.stderr)
        grid = Document(str(out)).tables[1]
        width = sum(c.width.inches for c in grid.rows[0].cells)
        self.assertGreaterEqual(width, 0.9 * wp.TEXT_WIDTH)
        self.assertGreaterEqual(grid.rows[0].height.pt, 30.0)   # never under the 1.06 cm cell
        import check_pages
        with contextlib.redirect_stdout(io.StringIO()):
            fills, problems = check_pages.check(str(out), "practica")
        self.assertEqual(problems, [])
        self.assertEqual(sum(1 for _, section in fills if section == "práctica"), 1)   # one page: no part moved

    def test_the_wide_board_keeps_as_many_across_as_down_words(self):
        cw = wp.crossword(NET_CLUES, 1)
        self.assertEqual((cw.rows, len(cw.across)), (wp.WIDE_ROWS, len(cw.down)))
        self.assertLessEqual(cw.cols, wp.WIDE_COLS)


class WayOuts(unittest.TestCase):
    def assert_way_out(self, bad, fix, needle):
        """`bad` is refused with `needle` and nothing is saved; `fix(bad)` (the way out applied to it) builds."""
        r, out = run(bad)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn(needle, r.stderr)
        self.assertFalse(out.exists())
        r, _ = run(fix(copy.deepcopy(bad)))
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_puzzle_way_out(self):
        bad = spec_with({"crucigrama": [{"palabra": "Abc", "pista": "Primera."}, {"palabra": "Xyz", "pista": "Segunda."},
                                        {"palabra": "Mercado", "pista": "Donde se compra."},
                                        {"palabra": "Oferta", "pista": "Lo que se vende."},
                                        {"palabra": "Precio", "pista": "Lo que se paga."},
                                        {"palabra": "Demanda", "pista": "Lo que se quiere comprar."}]}, [SECOND])

        def fix(spec):   # «Xyz» changed for a word that shares letters
            spec["partes"][0]["items"][0]["crucigrama"][1] = {"palabra": "Cama", "pista": "Mueble para dormir."}
            return spec
        self.assert_way_out(bad, fix, "no se pueden cruzar")

    def fitted_with_room_for(self, spec, room):
        """build_fitted in process with a page model that only has room for `room` crossword clues: what it says."""
        import re
        from unittest import mock
        import check_pages
        real = check_pages.check

        def check(out, kind):
            fills, problems = real(out, kind)
            paras = ["".join(t.text or "" for t in el.iter(qn("w:t"))) for el in Document(str(out)).element.body.iter(qn("w:p"))]
            clues = sum(1 for t in paras if re.match(r"\d+\. ", t)) // 2   # the clues (in their table) and the key's
            return fills, problems + ([f"página 1: {clues} pistas no entran"] if clues > room else [])
        out = Path(tempfile.mkdtemp()) / "out.docx"
        with mock.patch.object(check_pages, "check", check), self.assertRaises(SystemExit) as e:
            p.build_fitted(copy.deepcopy(spec), str(out))
        self.assertFalse(out.exists())
        return str(e.exception.code)

    def test_puzzlelong_way_out(self):
        # A word lleva como máximo 10 letras in both games (creator, 2026-12-07): a long word that is not essential is
        # dropped or changed for a shorter word of the topic.
        long = [dict(c) for c in CLUES]
        long[6] = {"palabra": "Competencia", "pista": "Otras empresas que venden lo mismo."}

        def fix(spec):   # changed for a shorter word of the topic
            spec["partes"][0]["items"][0]["crucigrama"][6] = {"palabra": "Rival", "pista": "Empresa que vende lo mismo."}
            return spec
        self.assert_way_out(spec_with({"crucigrama": long}), fix, "«Competencia» tiene 11 letras y una palabra lleva "
                                                                   "como máximo 10")
        with self.assertRaises(wp.PuzzleError) as e:
            wp.word_search(SEARCH[:6] + ["Mitocondria"])
        self.assertIn("«Mitocondria» tiene 11 letras", str(e.exception))
        self.assertEqual(len(wp.word_search(SEARCH[:6] + ["Organelo"]).placements), 7)

    def test_puzzleclue_way_out(self):
        # A clue has 90 characters at most, 40 with 10 words; a cap, never a target (creator, 2026-12-08).
        long = [dict(c) for c in CLUES]
        long[0] = {"palabra": "Mercado", "pista": "Lugar físico o virtual donde se encuentran las personas que "
                                                  "compran y las que venden bienes y servicios a cambio de dinero."}

        def fix(spec):   # the same meaning, more direct
            spec["partes"][0]["items"][0]["crucigrama"][0]["pista"] = "Lugar donde se encuentran compradores y vendedores."
            return spec
        self.assert_way_out(spec_with({"crucigrama": long}), fix, "la pista de «Mercado» tiene 123 caracteres y con 8 "
                                                                   "palabras una pista lleva como máximo 90")
        ten = [dict(c) for c in NET_CLUES]
        ten[0]["pista"] = "Equipo que envía los datos entre redes distintas."   # 49: fine with 9 words, not with 10
        with self.assertRaises(wp.PuzzleError) as e:
            wp.crossword(ten)
        self.assertIn("con 10 palabras una pista lleva como máximo 40", str(e.exception))
        eight = [dict(c) for c in CLUES]
        eight[0]["pista"] = ten[0]["pista"]
        cw = wp.crossword(eight)
        self.assertEqual(len(cw.across) + len(cw.down), 8)

    def test_puzzletotal_way_out(self):
        # The letters of all the words decide whether a crossword fits its page (measured 2026-12-08): over the total
        # for its count it is not the practice for that topic and brook proposes another activity.
        self.assertEqual(wp.CROSS_TOTAL, {6: 48, 7: 48, 8: 56, 9: 54, 10: 70})
        many = [{"palabra": w, "pista": f"Definición {k} del tema."} for k, w in
                enumerate(["Lisosoma", "Ribosoma", "Citoplasma", "Membrana", "Cromosoma", "Centriolo"], 1)]

        def fix(spec):   # another activity for the same words
            item = spec["partes"][0]["items"][0]
            item.pop("crucigrama")
            item.update(pregunta="Explique con sus palabras la función de la membrana, el citoplasma y los ribosomas.",
                        lineas=4, respuesta="La membrana protege, el citoplasma contiene y los ribosomas fabrican.")
            return spec
        self.assert_way_out(spec_with({"crucigrama": many}), fix, "sus 6 palabras suman 52 letras y con 6 palabras el "
                                                                  "crucigrama lleva como máximo 48")
        cw = wp.crossword(many[:5] + [{"palabra": "Sal", "pista": "Mineral."}])   # 46 letters
        self.assertEqual(len(cw.across) + len(cw.down), 6)

    def test_puzzleaxes_way_out(self):
        # At least 3 across and 3 down (creator, 2026-12-07: «distribuís 3 horizontales y 3 verticales»).
        clue = lambda w: {"palabra": w, "pista": f"Pista de {len(w)} letras."}  # noqa: E731
        bad = spec_with({"crucigrama": [clue(w) for w in ("Publicidad", "Pez", "Uvas", "Bus", "Lux", "Kiwi")]})

        def fix(spec):   # words that share letters with the others
            spec["partes"][0]["items"][0]["crucigrama"][4:] = [clue("Lado"), clue("Dedo")]
            return spec
        self.assert_way_out(bad, fix, "no se pueden repartir en al menos 3 horizontales y 3 verticales")
        cw = wp.crossword(fix(copy.deepcopy(bad))["partes"][0]["items"][0]["crucigrama"])
        self.assertGreaterEqual(min(len(cw.across), len(cw.down)), 3)

    @unittest.skipUnless(ARIAL.exists(), "the page model measures text with the macOS Arial files")
    def test_crosswordfit_way_out(self):
        # A crossword that fits where it starts with none of its layouts, nor with the other part before it: only then
        # the build says how many of its first words fit, never under 6 (creator, 2026-12-07); never the next page.
        bad = spec_with({"crucigrama": [{"palabra": w, "pista": f"Definición {k} del tema."} for k, w in
                                        enumerate(LONG_WORDS, 1)]}, [SECOND])
        said = self.fitted_with_room_for(bad, 7)
        self.assertIn("El crucigrama del punto 1.1 no entra donde empieza con ninguna forma de su cuadrícula ni con "
                      "otra parte delante que llene el espacio", said)
        k = int(__import__("re").search(r"entran sus primeras (\d+) de sus 10 palabras", said).group(1))
        self.assertEqual(k, 7)
        self.assertNotIn("crucigrama", self.fitted_with_room_for(bad, 5).split(":")[0])   # never under 6 words

        def fix(spec):   # cut to the words the message says fit
            item = spec["partes"][0]["items"][0]
            item["crucigrama"] = item["crucigrama"][:k]
            return spec
        r, _ = run(fix(copy.deepcopy(bad)))
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_puzzlecount_way_out(self):
        for kind, few, many in (("crucigrama", CLUES[:5], CLUES + [{"palabra": "Consumidor", "pista": "Quien usa."},
                                                                    {"palabra": "Marca", "pista": "Nombre de un producto."},
                                                                    {"palabra": "Empresa", "pista": "Negocio."}]),
                                ("sopa_letras", SEARCH[:4], SEARCH + ["Pared", "Organelo", "Célula"])):
            with self.assertRaises(wp.PuzzleError) as e:
                wp.prepare({"partes": [{"items": [{"id": "1.1.", kind: few}]}]})
            low = wp.min_words(kind)   # 6 for a crossword (3 across and 3 down), 5 for a word search
            self.assertIn(f"tiene {len(few)} palabras y lleva de {low} a 10: agregue 1 palabra(s) del tema",
                          str(e.exception))
            with self.assertRaises(wp.PuzzleError) as e:
                wp.prepare({"partes": [{"items": [{"id": "1.1.", kind: many}]}]})
            self.assertIn(f"tiene 11 palabras y lleva de {low} a 10: quite 1 palabra(s)", str(e.exception))
        bad = spec_with({"crucigrama": CLUES[:5]})

        def fix(spec):   # one more word of the topic
            spec["partes"][0]["items"][0]["crucigrama"].append(CLUES[5])
            return spec
        self.assert_way_out(bad, fix, "tiene 5 palabras y lleva de 6 a 10")

    def searched_with_room_for(self, spec, room):
        """build_fitted in process with a page model that only has room for `room` words of a word search: what it
        says."""
        import re
        from unittest import mock
        import check_pages
        real = check_pages.check

        def check(out, kind):
            fills, problems = real(out, kind)
            words = sum(1 for t in body_texts(Document(str(out))) if re.search(r": fila \d+, columna \d+", t))
            return fills, problems + ([f"página 1: {words} palabras no entran"] if words > room else [])
        out = Path(tempfile.mkdtemp()) / "out.docx"
        with mock.patch.object(check_pages, "check", check), self.assertRaises(SystemExit) as e:
            p.build_fitted(copy.deepcopy(spec), str(out))
        self.assertFalse(out.exists())
        return str(e.exception.code)

    @unittest.skipUnless(ARIAL.exists(), "the page model measures text with the macOS Arial files")
    def test_wordsearchfit_way_out(self):
        # Independent recheck at 6500069: ten longer words (6 to 11 letters). Alone in the practice no other part can
        # fill the space and the next page would leave a hole (creator, 2026-11-26, L87), so the build says how many of
        # its first words fit, never under 5.
        # 2026-12-07: cells never under 0.42 in, so this 13 × 13 grid fits neither centred nor with its words beside it.
        words = ["Mercado", "Oferta", "Demanda", "Precio", "Producto", "Cliente", "Consumidor", "Publicidad", "Venta",
                 "Compra"]
        self.assertEqual(p.word_search_layouts({"sopa_letras": words}), [0])
        bad = spec_with({"sopa_letras": words, "respuesta": "Ver la sopa resuelta."})
        r, out = run(bad)
        self.assertNotEqual(r.returncode, 0)
        self.assertFalse(out.exists())
        self.assertIn("La sopa de letras del punto 1.1 no entra donde empieza ni con otra parte delante que llene el "
                      "espacio", r.stderr)
        k = int(__import__("re").search(r"entran sus primeras (\d+) de sus 10 palabras", r.stderr).group(1))
        self.assertTrue(wp.MIN_WORDS <= k < 10, k)
        self.assertNotIn("sopa de letras", self.searched_with_room_for(bad, 4).split(":")[0])   # never under 5 words

        def fix(spec):   # cut to the words the message says fit
            item = spec["partes"][0]["items"][0]
            item["sopa_letras"] = item["sopa_letras"][:k]
            return spec
        r, out = run(fix(copy.deepcopy(bad)))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse(hard_breaks_in_the_practice(out))

    def parts_around_a_puzzle(self, puzzle, second_lines):
        """Part 1: a question with answer lines, then the puzzle, which does not fit after it; Part 2: a question with
        `second_lines` lines (None: no Part 2). Two parts at most (creator, 2026-12-07: «3 nunca!»)."""
        first = copy.deepcopy(SECOND)["items"][0]
        first["id"] = "1.1."
        spec = spec_with(dict(puzzle, id="1.2."))
        spec["partes"][0]["titulo"] = "Parte 1 – Vocabulario"
        spec["partes"][0]["items"].insert(0, first)
        if second_lines:
            spec["partes"].append({"titulo": "Parte 2 – Oferta", "items": [
                {"id": "2.1.", "pregunta": "Explique con sus palabras qué es la oferta y cómo cambia en el mercado.",
                 "lineas": second_lines, "aspecto": "Oferta", "rubrica": RUBRIC,
                 "respuesta": "La cantidad que se vende."}]})
        return spec

    @unittest.skipUnless(ARIAL.exists(), "the page model measures text with the macOS Arial files")
    def test_a_later_part_fills_the_space_before_a_puzzle_that_does_not_fit_and_everything_is_renumbered(self):
        # creator, 2026-11-26 (L87): «deben completar ese espacio, ya sea con otro ejercicio o con otra sección».
        search = {"sopa_letras": ["Mercado", "Oferta", "Demanda", "Precio", "Producto", "Cliente", "Consumidor"],
                  "respuesta": "Ver la sopa resuelta."}
        clue = "Definición del tema estudiado, con una explicación algo más larga de lo normal."   # under the 90 cap
        crossword = {"crucigrama": [{"palabra": w, "pista": f"{clue} ({k})"} for k, w in enumerate(LONG_WORDS[:6], 1)]}
        for puzzle in (search, crossword):
            spec = self.parts_around_a_puzzle(puzzle, 4)
            # A second question in Part 2 fills the first page once that part goes first: the puzzle, at its
            # 1.07 cm cells or more, never fits in what one question leaves (2026-12-08).
            spec["partes"][1]["items"].append({"id": "2.2.", "pregunta": "Dé un ejemplo de oferta en un mercado de su "
                                               "comunidad.", "lineas": 3, "aspecto": "Ejemplo", "rubrica": RUBRIC,
                                               "respuesta": "Las frutas de la feria."})
            r, out = run(spec)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("la parte «Parte 2 – Oferta» va antes que la suya", r.stdout)
            self.assertFalse(hard_breaks_in_the_practice(out))
            texts = body_texts(Document(str(out)))
            for heading in ("Parte 1 – Oferta", "Parte 2 – Vocabulario"):
                self.assertEqual(texts.count(heading), 1, heading)
            self.assertLess(texts.index("Parte 1 – Oferta"), texts.index("Parte 2 – Vocabulario"))
            self.assertIn("1.1. Explique con sus palabras qué es la oferta y cómo cambia en el mercado.", texts)
            whole = " ".join("".join(t.text or "" for t in el.iter(qn("w:t"))) for el in Document(str(out)).element.body)
            rubric = whole[whole.index("Rúbricas"):whole.index("Respuestas correctas")]
            self.assertLess(rubric.index("Oferta"), rubric.index("Precio"))   # the rubric follows the new order
            key = whole[whole.index("Respuestas correctas"):]
            self.assertLess(key.index("La cantidad que se vende"), key.index("2.1."))   # and so do the answers

    @unittest.skipUnless(ARIAL.exists(), "the page model measures text with the macOS Arial files")
    def test_puzzlegap_way_out(self):
        # No later part fills the space and not even five words fit there: refused, never moved to the next page.
        clue = "Definición del tema estudiado, con una explicación algo más larga de lo normal."   # under the 90 cap
        bad = self.parts_around_a_puzzle({"crucigrama": [{"palabra": w, "pista": f"{clue} ({k})"}
                                                         for k, w in enumerate(LONG_WORDS[:6], 1)]}, None)
        r, out = run(bad)
        self.assertNotEqual(r.returncode, 0)
        self.assertFalse(out.exists())
        self.assertIn("La práctica no entra sin huecos: ni otro orden de las partes ni menos palabras (nunca menos de "
                      "6) dejan sin hueco la página antes del crucigrama del punto 1.2", r.stderr)
        self.assertIn("use palabras más cortas", r.stderr)
        self.assertIn("agrande lo que la práctica ya tiene con más de lo mismo", r.stderr)
        self.assertIn("Nunca agregue una parte nueva ni una tarea distinta para llenar el espacio", r.stderr)

        def fix(spec):   # shorter words and clues make the puzzle smaller; nothing is added to fill the space
            item = spec["partes"][0]["items"][1]
            item["crucigrama"] = [{"palabra": w, "pista": f"Definición breve número {k}."}
                                  for k, w in enumerate(["Hoja", "Tallo", "Flor", "Savia", "Agua", "Sol"], 1)]
            return spec
        r, out = run(fix(copy.deepcopy(bad)))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse(hard_breaks_in_the_practice(out))

    def test_the_clue_never_holds_its_answer_and_sizes_say_the_limit(self):
        with self.assertRaises(wp.PuzzleError) as e:
            wp.crossword([{"palabra": "Mercado", "pista": "El MERCADO es donde se compra."},
                          {"palabra": "Oferta", "pista": "Lo que se vende."}] + CLUES[2:6])
        self.assertIn("contiene la misma palabra", str(e.exception))
        wp.crossword([{"palabra": "Sol", "pista": "Estrella que da luz a la consola del soldado."},
                      {"palabra": "Oso", "pista": "Animal grande."}] + CLUES[:4])   # «sol» inside other words is not the answer
        with self.assertRaises(wp.PuzzleError) as e:
            wp.word_search([chr(65 + k) * 11 for k in range(10)])
        self.assertIn("una palabra lleva como máximo 10", str(e.exception))

    def test_puzzlemake_way_out(self):
        for asked in ("Elabore un crucigrama con los conceptos.", "CREE una sopa de letras con diez palabras.",
                      "Inventen un crucigrama para sus compañeros.", "Diseñe una sopa de letras.",
                      "Escriba un crucigrama con ocho términos.", "Cada estudiante hará un crucigrama.",
                      "Escriba diez palabras del tema y ubíquelas cruzadas en una cuadrícula con sus definiciones.",
                      "Con diez términos, el estudiante debe elaborar su propio crucigrama.",
                      "Diseñe un pupiletra con los conceptos.",
                      "Ubique en una cuadrícula diez palabras del tema cruzándolas entre sí."):
            spec = spec_with({"pregunta": asked, "crucigrama": CLUES})
            self.assertTrue(any("haga el juego" in why for _, why in p.check_practice(spec)), asked)
            spec = spec_with({"crucigrama": CLUES})
            spec["partes"][0]["consigna"] = asked
            self.assertTrue(any("haga el juego" in why for _, why in p.check_practice(spec)), asked)
            # a spec's general «instrucciones» are never read: the program writes them (447576f, creator 2026-12-01)
        for solving in ("Lea cada pista y escriba la palabra en las casillas del crucigrama.", "Resuelva el crucigrama."):
            self.assertFalse(p.check_practice(spec_with({"pregunta": solving, "crucigrama": CLUES})), solving)

        def fix(spec):   # handed already made, to solve
            spec["partes"][0]["items"][0]["pregunta"] = "Resuelva el crucigrama con las pistas."
            return spec
        self.assert_way_out(spec_with({"pregunta": "Escriba un crucigrama con ocho términos.", "crucigrama": CLUES},
                                      [SECOND]), fix, "haga el juego")

    def test_puzzlemissing_way_out(self):
        self.assertTrue(any("que el punto no trae" in why for _, why in p.check_practice(
            spec_with({"pregunta": "Resuelva la sopa de letras.", "lineas": 2, "respuesta": "x"}))))
        spec = spec_with({"lineas": 2, "respuesta": "x"})
        spec["partes"][0]["consigna"] = "Resuelva el crucigrama de esta parte."
        self.assertTrue(any("que la parte no trae" in why for _, why in p.check_practice(spec)))
        spec = spec_with({"lineas": 2, "respuesta": "x"})
        spec["instrucciones"] = ["Al final hay una sopa de letras."]   # never read: the program writes them (447576f)
        self.assertFalse([why for _, why in p.check_practice(spec) if "no trae" in why])
        bad = spec_with({"pregunta": "Resuelva la sopa de letras.", "lineas": 2, "respuesta": "x"}, [SECOND])

        def fix(spec):
            item = spec["partes"][0]["items"][0]
            item.pop("lineas")
            item["sopa_letras"] = SHORT   # 2026-12-07: cells never under 0.42 in, so a smaller grid fits beside SECOND
            return spec
        self.assert_way_out(bad, fix, "que el punto no trae")

    def test_figure_way_out(self):
        bad = spec_with({"mapa_conceptual": {"centro": "Red", "ramas": ["Equipos", "Enlaces"]}})   # nothing to complete

        def fix(spec):
            spec["partes"][0]["items"][0]["mapa_conceptual"]["ramas"][1] = {"texto": "Enlaces", "hueco": True}
            return spec
        self.assert_way_out(bad, fix, "no tiene ningún hueco")

    def test_a_text_too_long_for_its_box_is_refused_with_the_length_to_reach(self):
        long = ("Falta de capacitación del personal en el manejo seguro de las motocicletas de reparto y en el servicio "
                "al cliente durante las horas de mayor demanda del negocio")
        events = [{"fecha": str(1900 + k), "texto": f"Hecho {k}", "hueco": "texto" if k % 2 else None} for k in range(6)]
        events[0]["texto"] = long
        with self.assertRaises(wf.FigureSpecError) as e:
            wf.prepare("linea_tiempo", {"eventos": events})
        self.assertRegex(str(e.exception), r"acórtelo a unos \d+ caracteres")
        events[0]["texto"] = "Hecho inicial"   # the way out: shortened
        wf.prepare("linea_tiempo", {"eventos": events})
        events[1]["texto"] = long
        with self.assertRaises(wf.FigureSpecError) as e:
            wf.prepare("linea_tiempo", {"eventos": events})
        self.assertRegex(str(e.exception), r"no cabe escrita a mano en su casilla: acórtela a unos \d+ caracteres")
        with self.assertRaises(wf.FigureSpecError) as e:
            wf.prepare("cuadro_sinoptico", {"tema": "Electroencefalografistas", "ramas": [
                {"titulo": "A", "detalles": [H("x")]}, {"titulo": "B", "detalles": ["y"]}]})
        self.assertIn("más ancha que su casilla", str(e.exception))

    def test_sizes_are_refused_with_their_exact_limit(self):
        with self.assertRaises(wf.FigureSpecError) as e:
            wf.prepare("mapa_conceptual", {"centro": "Red", "ramas": [H("Electroencefalografista")] + list("BCDEFGH")})
        self.assertRegex(str(e.exception), r"palabra de la respuesta .* es más ancha que su casilla .* \d+ letras o menos")
        long = "Causa escrita con varias palabras para su hueco"
        cats = [{"nombre": f"Categoría {k}", "causas": [H(f"{long} {k}{j}") for j in range(3)]} for k in range(6)]
        with self.assertRaises(wf.FigureSpecError) as e:
            wf.prepare("espina_pescado", {"efecto": "Retrasos", "categorias": cats})
        self.assertRegex(str(e.exception), r"mide unas [\d.]+ pulgadas de alto .* caben 7\.6")

    def test_months_go_in_calendar_order(self):
        ev = lambda *dates: {"eventos": [{"fecha": d, "texto": f"Hecho {k}", "hueco": "texto" if k == 1 else None}
                                         for k, d in enumerate(dates)]}
        wf.prepare("linea_tiempo", ev("enero", "marzo", "setiembre"))
        wf.prepare("linea_tiempo", ev("15 de marzo de 2020", "abril de 2020", "enero de 2021"))
        with self.assertRaises(wf.FigureSpecError):
            wf.prepare("linea_tiempo", ev("marzo", "enero", "diciembre"))

    def test_a_blank_is_as_tall_as_its_answer(self):
        short, long = ("Sol", "1"), ("La energía del sol que llega a las hojas de la planta y la hace crecer", "1")
        self.assertGreater(wf.need(long, 1.5), wf.need(short, 1.5))
        self.assertEqual(wf.need(short, 1.5), wf.BLANK_HIGH)

    def test_figpuzzle_way_out(self):
        bad = spec_with({"mapa_conceptual": {"centro": "Red", "ramas": [H("Enlaces"), "Equipos"]}, "sopa_letras": ["Dato", "Tabla", "Campo", "Clave", "Valor"]})

        def fix(spec):   # the puzzle moves to an item of its own
            item = spec["partes"][0]["items"][0]
            words = item.pop("sopa_letras")
            spec["partes"].append({"titulo": "Parte 2 – Sopa de letras", "items": [
                {"id": "2.1.", "pregunta": "Busque las palabras de la lista.", "sopa_letras": words, "aspecto": "Sopa",
                 "rubrica": RUBRIC}]})
            return spec
        r, out = run(bad)
        self.assertIn("un juego y una figura a la vez", r.stderr)
        self.assertFalse(out.exists())
        # The fixed spec builds, figure and puzzle each in its own item (its page layout is the page controls' matter).
        fixed = fix(copy.deepcopy(bad))
        self.assertEqual(p.check_practice(fixed), [])
        doc = raw_build(fixed)
        texts = body_texts(doc)
        self.assertIn("Palabras para buscar:", texts)
        self.assertTrue(any("(1) Enlaces" in c.text for t in doc.tables for r in t.rows for c in r.cells))

    def test_figuremissing_way_out(self):
        for said in ("Complete el mapa conceptual.", "Complete la LÍNEA DE TIEMPO.", "Complete el diagrama de flujo.",
                     "Complete la espina de pescado.", "Complete el árbol de problemas.", "Complete el cuadro sinóptico.",
                     "Elabore un esquema de causas (diagrama de Ishikawa).", "Complete el organizador gráfico."):
            spec = spec_with({"pregunta": said, "lineas": 2, "respuesta": "x"})
            self.assertTrue(any("el punto no la trae" in why for _, why in p.check_practice(spec)), said)
        bad = spec_with({"pregunta": "Complete el mapa conceptual.", "lineas": 2, "respuesta": "x"})

        def fix(spec):
            item = spec["partes"][0]["items"][0]
            item.pop("lineas")
            item["mapa_conceptual"] = {"centro": "Red", "ramas": ["Equipos", H("Enlaces")]}
            return spec
        self.assertFalse(p.check_practice(fix(copy.deepcopy(bad))))
        r, _ = run(bad)
        self.assertIn("el punto no la trae", r.stderr)
        self.assertEqual(run(fix(copy.deepcopy(bad)))[0].returncode, 0)


H = lambda text: {"texto": text, "hueco": True}  # noqa: E731
FIGURES = {
    "mapa_conceptual": {"centro": "Ecosistema", "ramas": ["Productores", H("Consumidores"),
                                                         {"texto": "Descomponedores", "enlace": H("reciclan")}]},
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


def labelled_picture():
    from PIL import Image
    picture = Path(tempfile.mkdtemp()) / "partes.png"
    Image.new("RGB", (800, 400), (255, 255, 255)).save(picture)
    return {"imagen": str(picture), "pedido_docente": "use la imagen de las partes de la computadora",
            "rotulos": [{"nombre": "Monitor", "x": 0.25, "y": 0.3},
                                                {"nombre": "Teclado", "x": 0.7, "y": 0.8}]}


class Figures(unittest.TestCase):
    def test_blanks_are_numbered_in_reading_order_with_their_answers(self):
        fig = wf.prepare("diagrama_flujo", FIGURES["diagrama_flujo"])
        self.assertEqual(fig["respuestas"], ["Leer el monto", "Avisar saldo insuficiente"])
        fig = wf.prepare("linea_tiempo", FIGURES["linea_tiempo"])
        self.assertEqual(fig["respuestas"], ["República", "1856"])
        fig = wf.prepare("mapa_conceptual", FIGURES["mapa_conceptual"])
        self.assertEqual(fig["respuestas"], ["Consumidores", "reciclan"])   # a link can be a blank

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
            ("mapa_conceptual", {"centro": "Red", "ramas": [{"texto": "Equipos", "ramas": ["Router", H("Switch")]},
                                                            H("Enlaces")]}, "un solo nivel de ramas"),
            ("mapa_conceptual", {"centro": "Red", "ramas": [{"texto": "A", "hueco": "true"}, "B"]}, "«hueco» es true"),
            ("mapa_conceptual", {"centro": "Red", "ramas": [H("a"), "b"], "titulo": "x"}, "trae «titulo»"),
            ("arbol_problemas", {"problema": "Basura", "efectos": [H("Olor"), H("Olor")], "causas": ["a", "b"]},
             "se repite"),
            ("linea_tiempo", {"eventos": [{"fecha": "1900", "texto": "a", "hueco": "texto"}, {"fecha": "1850", "texto": "b"},
                                          {"fecha": "1950", "texto": "c"}]}, "no van en orden"),
            ("linea_tiempo", {"eventos": [{"fecha": "Siglo XX", "texto": "a", "hueco": "texto"},
                                          {"fecha": "Siglo XV", "texto": "b"}, {"fecha": "Año 1991", "texto": "c"}]},
             "no van en orden"),
            ("linea_tiempo", {"eventos": [{"fecha": "1900", "texto": "a", "hueco": "todo"}, {"fecha": "1950", "texto": "b"},
                                          {"fecha": "1990", "texto": "c"}]}, "«hueco» es"),
            ("diagrama_flujo", {"pasos": ["Inicio", {"texto": "¿Hay?", "tipo": "decision"}, H("Fin")]}, "«No»"),
            ("diagrama_flujo", {"pasos": ["Inicio", {"texto": "Hay saldo", "tipo": "decision", "no": "x"}, H("Fin")]},
             "como pregunta"),
            ("diagrama_flujo", {"pasos": ["Inicio", H("Leer"), {"texto": "¿Seguir?", "tipo": "decision", "no": "Fin"}]},
             "es el último"),
            ("diagrama_flujo", {"pasos": ["Inicio", {"texto": "x", "tipo": "bucle"}, H("Fin")]}, "«tipo»"),
            ("espina_pescado", {"efecto": "E", "categorias": [{"nombre": "A", "causas": [H("x")]}]}, "de 2 a 6"),
            ("arbol_problemas", {"problema": "P", "efectos": ["a", H("b")], "causas": [H(f"c{k}") for k in range(6)]},
             "de 2 a 5"),
            ("cuadro_sinoptico", {"tema": "T", "ramas": [{"titulo": "A", "detalles": [H(f"x{k}") for k in range(5)]},
                                                         {"titulo": "B", "detalles": ["y"]}]}, "de 1 a 4"),
            ("diagrama_rotular", {"imagen": "/no/existe.png", "pedido_docente": "use esa imagen", "rotulos": ["a", "b"]}, "no se encuentra la imagen"),
            ("diagrama_rotular", dict(labelled_picture(), rotulos=["Monitor", "Teclado"]), "el programa dibuja el número"),
            ("diagrama_rotular", dict(labelled_picture(), rotulos=[{"nombre": "A", "x": 0.5, "y": 0.5},
                                                                    {"nombre": "B", "x": 0.52, "y": 0.5}]),
             "tan cerca"),
            ("diagrama_rotular", dict(labelled_picture(), rotulos=[{"nombre": "A", "x": 1.4, "y": 0.5},
                                                                    {"nombre": "B", "x": 0.2, "y": 0.5}]),
             "van de 0,03 a 0,97"),
        ]
        for kind, data, needle in cases:
            with self.assertRaises(wf.FigureSpecError, msg=kind) as e:
                wf.prepare(kind, data)
            self.assertIn(needle, str(e.exception), kind)

    @unittest.skipUnless(ARIAL.exists(), "the page model measures text with the macOS Arial files")
    def test_an_inline_blank_never_overflows_its_cell(self):
        # Real output, 2026-11-21: «palabra cortada en una celda: «________________________»» beside a decision.
        import check_pages
        data = {"pasos": [{"texto": "Inicio", "tipo": "inicio"}, {"texto": "¿El saldo alcanza para el monto?",
                          "tipo": "decision", "no": H("Mostrar «Saldo insuficiente» en la pantalla")},
                          {"texto": "Entregar el dinero"}, {"texto": "Fin", "tipo": "fin"}]}
        out = Path(tempfile.mkdtemp()) / "flujo.docx"
        p.build(copy.deepcopy(spec_with({"diagrama_flujo": data})), str(out))
        with contextlib.redirect_stdout(io.StringIO()):
            problems = check_pages.check(str(out), "practica")[1]
        self.assertFalse([x for x in problems if "palabra cortada" in x], problems)

    def test_an_item_with_two_figures_is_refused(self):
        with self.assertRaises(wf.FigureSpecError):
            wf.prepare_all({"partes": [{"items": [{"id": "1.1.", "mapa_conceptual": FIGURES["mapa_conceptual"],
                                                   "linea_tiempo": FIGURES["linea_tiempo"]}]}]})

    def test_a_picture_is_used_only_when_the_teacher_asked_for_it(self):
        # creator, L85: «las imágenes que el docente sube solo se toman en cuenta para práctica o examen si lo pide
        # explícitamente, nunca se toman en cuenta por default» (final review, N2: the practice did not check it)
        for request in (None, "", "   "):
            data = labelled_picture()
            if request is None:
                del data["pedido_docente"]
            else:
                data["pedido_docente"] = request
            with self.subTest(request=request), self.assertRaises(wf.FigureSpecError) as e:
                wf.prepare("diagrama_rotular", data)
            self.assertIn("pedido_docente", str(e.exception))

    def test_figrequest_way_out(self):
        bad = spec_with({"diagrama_rotular": {k: v for k, v in labelled_picture().items() if k != "pedido_docente"}})

        def fix(spec):   # the teacher's own words asking for that picture
            spec["partes"][0]["items"][0]["diagrama_rotular"]["pedido_docente"] = "use la imagen de la computadora"
            return spec
        WayOuts.assert_way_out(self, bad, fix, "pedido_docente")

    def test_the_program_draws_the_numbered_markers_on_the_picture(self):
        data = labelled_picture()
        doc = raw_build(spec_with({"diagrama_rotular": data}))
        self.assertEqual([c.text for c in doc.tables[0].columns[1].cells], ["Nombre de la parte", "", ""])
        self.assertIn("Teclado", [c.text for c in doc.tables[2].columns[1].cells])
        import io
        from PIL import Image
        blob = doc.inline_shapes[0]._inline.graphic.graphicData.pic.blipFill.blip.embed
        image = Image.open(io.BytesIO(doc.part.related_parts[blob].blob)).convert("L")
        w, h = image.size
        for x, y in ((0.25, 0.3), (0.7, 0.8)):   # a dark marker where each part is; the given picture was white
            ring = [image.getpixel((int(x * w) + dx, int(y * h))) for dx in (-12, 12)]
            self.assertTrue(all(v < 60 for v in ring), (x, y, ring))
        self.assertEqual(image.getpixel((5, 5)), 255)


if __name__ == "__main__":
    unittest.main()
