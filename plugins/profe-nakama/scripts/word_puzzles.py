"""Crosswords and word searches handed to the student already made, to solve (skills/brook/references/practice.md;
creator, note 84: «no quiero que el estudiante invente un crucigrama o una sopa de letras, debemos darselo ya hecho y
el resolver el puzzle»).

The practice spec gives only the words: an item with `"crucigrama": [{"palabra": …, "pista": …}, …]` or
`"sopa_letras": ["PALABRA", …]`. This module checks them, lays out the grid deterministically (the same words always
give the same grid), and draws the grid for the student and the solved grid for «Respuestas correctas».

Letters in a grid are upper case without accents or diaeresis (Á → A, Ü → U); «Ñ» stays a letter of its own. The word
list and the clues keep the spelling the spec gives.
"""
import hashlib
import math
import random
import unicodedata

from docx.enum.table import WD_ROW_HEIGHT_RULE, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt

MAX_SIDE = 15        # cells per side: the grid fits the text width with room to write a letter by hand
MIN_LETTERS = 3      # a shorter word gives no clue worth solving and crosses badly
CROSS_CELL = 0.45    # inches: room for the clue number and a handwritten letter
SEARCH_CELL = 0.42   # inches: one printed letter, easy to circle
MIN_SCALE = 0.7      # the practice's air fitting may shrink the cells this far, never more (8 mm: a printed crossword's cell)
ALPHABET = "ABCDEFGHIJKLMNÑOPQRSTUVWXYZ"
MIN_WORDS, MAX_WORDS = 5, 10   # creator, 2026-11-24: «entre 5 y 10 todo es aceptable, pero ni menos ni más»
ACROSS, DOWN, DIAGONAL, DIAGONAL_UP = (0, 1), (1, 0), (1, 1), (-1, 1)
# A word search reads left to right only: across, down, diagonally down and diagonally up (creator, 2026-11-24: «La
# diagonal, subiendo hacia la derecha, es decir, siempre de izquierda a derecha pero desde abajo»). A word may start
# at any cell where it fits, mid-grid included.
SEARCH_DIRECTIONS = (ACROSS, DOWN, DIAGONAL, DIAGONAL_UP)
DIRECTION_NAMES = {ACROSS: "horizontal", DOWN: "vertical", DIAGONAL: "diagonal hacia abajo",
                   DIAGONAL_UP: "diagonal hacia arriba"}
SOLVED_FILL = "D9D9D9"   # grayscale only (luffy components.md)


class PuzzleError(ValueError):
    """A crossword or word search that cannot be built as the spec gives it (message in Spanish, with its way out)."""


def letters(word):
    """The grid letters of a word: upper case, accents and diaeresis dropped, «Ñ» kept. Refuses anything but letters."""
    out = []
    for ch in str(word).strip().upper():
        if ch == "Ñ":
            out.append(ch)
            continue
        base = "".join(c for c in unicodedata.normalize("NFD", ch) if not unicodedata.combining(c))
        out.append(base)
    text = "".join(out)
    if not text or any(c not in ALPHABET for c in text):
        # way-out: puzzle
        raise PuzzleError(f"«{word}» no es una sola palabra de letras (tiene espacios, guiones, números u otros "
                          "signos): escriba una sola palabra, sin espacios")
    return text


def letters_loose(text):
    """The grid letters of any text, every other sign turned into a space (to find a word inside a clue)."""
    out = []
    for ch in str(text).upper():
        base = ch if ch == "Ñ" else "".join(c for c in unicodedata.normalize("NFD", ch) if not unicodedata.combining(c))
        out.append(base if base and base in ALPHABET else " ")
    return "".join(out)


def _words(raw, what):
    """[(spelling, letters)] of the spec's words, with the checks every puzzle shares."""
    if not isinstance(raw, list) or not MIN_WORDS <= len(raw) <= MAX_WORDS:
        n = len(raw) if isinstance(raw, list) else 0
        # way-out: puzzlecount
        raise PuzzleError(f"{what}: tiene {n} palabras y lleva de {MIN_WORDS} a {MAX_WORDS}: "
                          + (f"agregue {MIN_WORDS - n} palabra(s) del tema" if n < MIN_WORDS
                             else f"quite {n - MAX_WORDS} palabra(s)"))
    out, seen = [], {}
    for spelling in raw:
        if not isinstance(spelling, str) or not spelling.strip():
            # way-out: puzzle
            raise PuzzleError(f"{what}: hay una palabra vacía")
        grid = letters(spelling)
        if len(grid) < MIN_LETTERS:
            # way-out: puzzle
            raise PuzzleError(f"{what}: «{spelling}» tiene menos de {MIN_LETTERS} letras: use una palabra más larga")
        if len(grid) > MAX_SIDE:
            # way-out: puzzle
            raise PuzzleError(f"{what}: «{spelling}» tiene {len(grid)} letras y la cuadrícula admite {MAX_SIDE}: "
                              "use una palabra más corta")
        if grid in seen:
            # way-out: puzzle
            raise PuzzleError(f"{what}: «{spelling}» se repite (igual que «{seen[grid]}»)")
        seen[grid] = spelling
        out.append((spelling.strip(), grid))
    return out


# ---------------------------------------------------------------- crossword
class Crossword:
    def __init__(self, cells, placements):
        self.cells = cells                  # {(row, col): letter}
        self.rows = 1 + max(r for r, _ in cells)
        self.cols = 1 + max(c for _, c in cells)
        starts = sorted({(r, c) for _, _, r, c, _ in placements})
        self.numbers = {cell: n for n, cell in enumerate(starts, 1)}
        self.across = sorted((self.numbers[(r, c)], clue, spelling) for spelling, clue, r, c, d in placements if d == ACROSS)
        self.down = sorted((self.numbers[(r, c)], clue, spelling) for spelling, clue, r, c, d in placements if d == DOWN)


def _fits(word, r0, c0, d, cells, dirs, cap):
    """Crossings of `word` placed at (r0, c0) in direction d, or None when it does not fit: a letter conflict, a word
    touching another side by side or end to end, or a grid wider than `cap`."""
    dr, dc = d
    if cells.get((r0 - dr, c0 - dc)) or cells.get((r0 + dr * len(word), c0 + dc * len(word))):
        return None
    crossings = 0
    for i, ch in enumerate(word):
        cell = (r0 + dr * i, c0 + dc * i)
        here = cells.get(cell)
        if here:
            if here != ch or d in dirs[cell]:
                return None
            crossings += 1
        else:
            for side in ((cell[0] + dc, cell[1] + dr), (cell[0] - dc, cell[1] - dr)):
                if side in cells:
                    return None
    rows = [r for r, _ in cells] + [r0, r0 + dr * (len(word) - 1)]
    cols = [c for _, c in cells] + [c0, c0 + dc * (len(word) - 1)]
    if max(rows) - min(rows) + 1 > cap or max(cols) - min(cols) + 1 > cap:
        return None
    return crossings


def crossword(entries, variant=0):
    """A Crossword from the spec's `crucigrama`: [{"palabra", "pista"}]. Every word crosses another; the layout is
    deterministic (longest words first, the most crossings and the smallest grid win). `variant` k > 0 gives the k-th
    other complete layout (the next fewest rows), for a crossword that does not fit where it starts; past the last
    layout it gives the last one."""
    if not isinstance(entries, list) or not all(isinstance(e, dict) for e in entries):
        # way-out: puzzle
        raise PuzzleError("crucigrama: cada palabra va como {\"palabra\": …, \"pista\": …}")
    for e in entries:
        if not str(e.get("pista") or "").strip():
            # way-out: puzzle
            raise PuzzleError(f"crucigrama: «{e.get('palabra', '')}» no tiene pista: escriba la definición que la "
                              "persona estudiante lee para encontrarla")
    words = _words([e.get("palabra") for e in entries], "crucigrama")
    clues = {grid: e["pista"].strip() for (_, grid), e in zip(words, entries)}
    for (spelling, grid), e in zip(words, entries):
        if {grid, grid + "S", grid + "ES"} & set(letters_loose(e["pista"]).split()):
            # way-out: puzzle
            raise PuzzleError(f"crucigrama: la pista de «{spelling}» contiene la misma palabra: reescríbala sin la "
                              "respuesta (con su definición o su uso)")
    by_length = sorted(range(len(words)), key=lambda i: (-len(words[i][1]), i))
    # Each word in turn opens the grid (the rest longest first): the layout with every word placed, the fewest rows
    # (the page is taller than wide but holds other parts too) and the smallest area wins; ties keep the first.
    found, shapes, left_out = [], set(), None
    for first in by_length:
        layout = _layout(words, [first] + [i for i in by_length if i != first], clues)
        cells, placements, pending = layout
        if pending:
            if left_out is None or len(pending) < len(left_out):
                left_out = pending
            continue
        rows = 1 + max(r for r, _ in cells) - min(r for r, _ in cells)
        cols = 1 + max(c for _, c in cells) - min(c for _, c in cells)
        top, left = min(r for r, _ in cells), min(c for _, c in cells)
        shape = frozenset(((r - top, c - left), ch) for (r, c), ch in cells.items())
        if shape not in shapes:
            shapes.add(shape)
            found.append(((rows, rows * cols), len(found), cells, placements))
    if not found:
        names = ", ".join(f"«{s}»" for s, _ in left_out)
        # way-out: puzzle
        raise PuzzleError(f"crucigrama: {names} no se pueden cruzar con las demás palabras sin chocar ni pasar de "
                          f"{MAX_SIDE} × {MAX_SIDE} casillas: cambie esas palabras por otras que compartan letras "
                          "con las demás, o quítelas")
    found.sort(key=lambda f: f[:2])
    _, _, cells, placements = found[min(variant, len(found) - 1)]
    top = min(r for r, _ in cells)
    left = min(c for _, c in cells)
    moved = {(r - top, c - left): ch for (r, c), ch in cells.items()}
    return Crossword(moved, [(s, clue, r - top, c - left, d) for s, clue, r, c, d in placements])


def _layout(words, order, clues):
    """Greedy layout of `words` in `order`: (cells, placements, words left out). Each word goes where it crosses the
    most letters in the smallest grid; a word that crosses nothing yet waits for the next pass."""
    spelling, first = words[order[0]]
    cells, dirs = {}, {}
    placements = [(spelling, clues[first], 0, 0, ACROSS)]
    for i, ch in enumerate(first):
        cells[(0, i)] = ch
        dirs[(0, i)] = {ACROSS}
    pending = [words[i] for i in order[1:]]
    while pending:
        progress = False
        for spelling, word in list(pending):
            best = None
            for (r, c), ch in sorted(cells.items()):
                for k, wc in enumerate(word):
                    if wc != ch:
                        continue
                    for d in (DOWN, ACROSS):
                        if d in dirs[(r, c)]:
                            continue
                        r0, c0 = r - d[0] * k, c - d[1] * k
                        crossings = _fits(word, r0, c0, d, cells, dirs, MAX_SIDE)
                        if crossings is None:
                            continue
                        rows = [x for x, _ in cells] + [r0, r0 + d[0] * (len(word) - 1)]
                        cols = [y for _, y in cells] + [c0, c0 + d[1] * (len(word) - 1)]
                        height = max(rows) - min(rows) + 1
                        area = height * (max(cols) - min(cols) + 1)
                        key = (-crossings, height, area, r0, c0, d)
                        if best is None or key < best[0]:
                            best = (key, r0, c0, d)
            if best is None:
                continue
            _, r0, c0, d = best
            for i, ch in enumerate(word):
                cell = (r0 + d[0] * i, c0 + d[1] * i)
                cells[cell] = ch
                dirs.setdefault(cell, set()).add(d)
            placements.append((spelling, clues[word], r0, c0, d))
            pending.remove((spelling, word))
            progress = True
        if not progress:
            break
    return cells, placements, pending


# ---------------------------------------------------------------- word search
class WordSearch:
    def __init__(self, grid, placements):
        self.grid = grid                    # [[letter]]
        self.side = len(grid)
        self.placements = placements        # [(spelling, row, col, direction)] in the spec's order

    def word_cells(self):
        out = set()
        for spelling, r, c, (dr, dc) in self.placements:
            for i in range(len(letters(spelling))):
                out.add((r + dr * i, c + dc * i))
        return out


def _occurrences(grid, word):
    """How many places `word` can be read in the grid, in any of the 8 directions (a palindrome counts once)."""
    side, found = len(grid), set()
    for r in range(side):
        for c in range(side):
            for dr in (-1, 0, 1):
                for dc in (-1, 0, 1):
                    if not dr and not dc:
                        continue
                    end = (r + dr * (len(word) - 1), c + dc * (len(word) - 1))
                    if not (0 <= end[0] < side and 0 <= end[1] < side):
                        continue
                    if all(grid[r + dr * i][c + dc * i] == ch for i, ch in enumerate(word)):
                        found.add(frozenset((r + dr * i, c + dc * i) for i in range(len(word))))
    return len(found)


def word_search(raw):
    """A WordSearch from the spec's `sopa_letras`: ["PALABRA", …]. Words read left to right, top to bottom, diagonally
    down to the right or diagonally up to the right, starting at any cell where they fit; the other letters are random but fixed by the words, and each word can be read in
    exactly one place."""
    words = _words(raw, "sopa de letras")
    for a_spelling, a in words:
        for b_spelling, b in words:
            if a != b and (a in b or a[::-1] in b):
                # way-out: puzzle
                raise PuzzleError(f"sopa de letras: «{a_spelling}» se lee dentro de «{b_spelling}»"
                                  f"{' (al revés)' if a not in b else ''}: la sopa tendría dos lugares para ella; "
                                  "cambie una de las dos")
    total = sum(len(w) for _, w in words)
    if total > MAX_SIDE * MAX_SIDE // 2:
        # way-out: puzzle
        raise PuzzleError(f"sopa de letras: {total} letras en total y caben {MAX_SIDE * MAX_SIDE // 2} como máximo "
                          f"(la mitad de {MAX_SIDE} × {MAX_SIDE} casillas): quite palabras o use palabras más cortas "
                          f"hasta sumar {MAX_SIDE * MAX_SIDE // 2} letras o menos")
    rng = random.Random(hashlib.sha256("|".join(w for _, w in words).encode()).hexdigest())
    start = max(max(len(w) for _, w in words), math.ceil(math.sqrt(total * 2)), 8)
    order = sorted(range(len(words)), key=lambda i: (-len(words[i][1]), i))
    for side in range(min(start, MAX_SIDE), MAX_SIDE + 1):
        for _attempt in range(60):
            grid = [[None] * side for _ in range(side)]
            spots = {}
            for i in order:
                word = words[i][1]
                options = []
                for d in SEARCH_DIRECTIONS:
                    for r in range(side):
                        for c in range(side):
                            end_r, end_c = r + d[0] * (len(word) - 1), c + d[1] * (len(word) - 1)
                            if not (0 <= end_r < side and end_c < side):
                                continue
                            if all(grid[r + d[0] * k][c + d[1] * k] in (None, ch) for k, ch in enumerate(word)):
                                options.append((r, c, d))
                if not options:
                    break
                r, c, d = rng.choice(options)
                for k, ch in enumerate(word):
                    grid[r + d[0] * k][c + d[1] * k] = ch
                spots[i] = (r, c, d)
            if len(spots) < len(words):
                continue
            for _fill in range(30):
                full = [[ch or rng.choice(ALPHABET) for ch in row] for row in grid]
                if all(_occurrences(full, w) == 1 for _, w in words):
                    return WordSearch(full, [(words[i][0], *spots[i]) for i in range(len(words))])
    # way-out: puzzle
    raise PuzzleError(f"sopa de letras: las palabras no se pudieron acomodar en {MAX_SIDE} × {MAX_SIDE} casillas: "
                      "quite palabras o use palabras más cortas")


def layouts(entries):
    """How many different complete layouts the crossword has (variant 0 to this number minus 1)."""
    seen = set()
    k = 0
    while True:
        cw = crossword(entries, k)
        key = tuple(sorted(cw.cells.items()))
        if key in seen:
            return k
        seen.add(key)
        k += 1


def prepare(spec, variants=None):
    """{item id: Crossword | WordSearch} of every puzzle item of a practice spec (`variants`: {item id: crossword
    layout}). Raises PuzzleError with the item."""
    out = {}
    for part in spec.get("partes", []):
        for item in part.get("items", []):
            kinds = [k for k in ("crucigrama", "sopa_letras") if item.get(k) is not None]
            if len(kinds) > 1:
                # way-out: puzzle
                raise PuzzleError(f"{item.get('id', '')} un punto lleva un solo juego: crucigrama o sopa de letras")
            try:
                if kinds == ["crucigrama"]:
                    out[item["id"]] = crossword(item["crucigrama"], (variants or {}).get(item["id"], 0))
                elif kinds == ["sopa_letras"]:
                    out[item["id"]] = word_search(item["sopa_letras"])
            except PuzzleError as exc:
                # way-out: puzzle
                raise PuzzleError(f"{item.get('id', '')} {exc}") from None
    return out


# ---------------------------------------------------------------- drawing
def _borders(cell, edges):
    """Cell borders: `edges` is "single" or "nil" for every side."""
    tcpr = cell._tc.get_or_add_tcPr()
    old = tcpr.find(qn("w:tcBorders"))
    if old is not None:
        tcpr.remove(old)
    box = OxmlElement("w:tcBorders")
    for side in ("top", "left", "bottom", "right"):
        e = OxmlElement("w:" + side)
        e.set(qn("w:val"), edges)
        if edges != "nil":
            for k, v in (("sz", "8"), ("space", "0"), ("color", "000000")):
                e.set(qn("w:" + k), v)
        box.append(e)
    tcpr.append(box)


def _shade(cell, fill):
    shd = OxmlElement("w:shd")
    for k, v in (("val", "clear"), ("color", "auto"), ("fill", fill)):
        shd.set(qn("w:" + k), v)
    cell._tc.get_or_add_tcPr().append(shd)


def fixed_width(table, widths):
    """The table's own width in twips (`w:tblW`): without it, some readers ignore the column widths and squeeze the
    columns (seen in the Quick Look preview, 2026-11-21)."""
    tblw = table._tbl.tblPr.find(qn("w:tblW"))
    if tblw is None:
        tblw = OxmlElement("w:tblW")
        table._tbl.tblPr.append(tblw)
    tblw.set(qn("w:w"), str(round(sum(widths) * 1440)))
    tblw.set(qn("w:type"), "dxa")


def _grid_table(doc, rows, cols, size):
    """A square-celled table: fixed layout, exact row heights, centred, never split across pages."""
    table = doc.add_table(rows=rows, cols=cols)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    tblpr = table._tbl.tblPr
    mar = OxmlElement("w:tblCellMar")
    for side in ("left", "right"):
        e = OxmlElement("w:" + side)
        e.set(qn("w:w"), "0")
        e.set(qn("w:type"), "dxa")
        mar.append(e)
    look = tblpr.find(qn("w:tblLook"))
    if look is not None:
        look.addprevious(mar)   # the schema order of tblPr: cell margins before tblLook
    else:
        tblpr.append(mar)
    fixed_width(table, [size] * cols)
    for g in table._tbl.tblGrid.findall(qn("w:gridCol")):
        g.set(qn("w:w"), str(round(size * 1440)))
    for i, row in enumerate(table.rows):
        row.height = Inches(size)
        row.height_rule = WD_ROW_HEIGHT_RULE.EXACTLY
        cant = OxmlElement("w:cantSplit")
        cant.set(qn("w:val"), "true")
        row._tr.get_or_add_trPr().append(cant)
        for cell in row.cells:
            cell.width = Inches(size)
            for p in cell.paragraphs:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p.paragraph_format.space_before = Pt(0)
                p.paragraph_format.space_after = Pt(0)
                p.paragraph_format.keep_with_next = i < rows - 1
    return table


def _write(cell, text, size, bold=False, after=0):
    p = cell.paragraphs[0]
    p.paragraph_format.space_after = Pt(after)
    if text:
        run = p.add_run(text)
        run.bold = bold
        run.font.size = Pt(size)


def crossword_grid(doc, cw, solved=False, scale=1.0):
    """The crossword: only the cells of the words are drawn; the student's grid shows the clue numbers, raised so the
    letter is written below them; the solved grid shows the letters."""
    table = _grid_table(doc, cw.rows, cw.cols, round(CROSS_CELL * max(scale, MIN_SCALE), 3))
    for r, row in enumerate(table.rows):
        for c, cell in enumerate(row.cells):
            if (r, c) not in cw.cells:
                _borders(cell, "nil")
                continue
            _borders(cell, "single")
            if solved:
                _write(cell, cw.cells[(r, c)], 12, bold=True)
            elif (r, c) in cw.numbers:
                _write(cell, str(cw.numbers[(r, c)]), 11, after=12)
    return table


def word_search_grid(doc, ws, solved=False, scale=1.0):
    """The word search: every cell drawn with its letter; the solved grid keeps only the words' letters, shaded."""
    table = _grid_table(doc, ws.side, ws.side, round(SEARCH_CELL * max(scale, MIN_SCALE), 3))
    on = ws.word_cells()
    for r, row in enumerate(table.rows):
        for c, cell in enumerate(row.cells):
            _borders(cell, "single")
            if not solved:
                _write(cell, ws.grid[r][c], 12, bold=True)
            elif (r, c) in on:
                _shade(cell, SOLVED_FILL)
                _write(cell, ws.grid[r][c], 12, bold=True)
    return table


def crossword_clues(doc, cw, para, keep):
    """«Horizontales» and «Verticales» with their numbered clues, under the grid."""
    for title, clues, before in (("Horizontales", cw.across, 12), ("Verticales", cw.down, 10)):
        if not clues:
            continue
        keep(para(doc, f"**{title}**", align=WD_ALIGN_PARAGRAPH.LEFT, before=before, after=4))
        for k, (n, clue, _) in enumerate(clues):
            p = para(doc, f"**{n}.** {clue}", align=WD_ALIGN_PARAGRAPH.LEFT, after=3)
            p.paragraph_format.left_indent = Inches(0.35)
            p.paragraph_format.first_line_indent = Inches(-0.35)
            p.paragraph_format.keep_together = True


def crossword_answer_lines(cw):
    """The answer key's list: «Horizontal 1: MERCADO» in the spec's spelling."""
    return ([f"Horizontal {n}: {s.upper()}" for n, _, s in cw.across]
            + [f"Vertical {n}: {s.upper()}" for n, _, s in cw.down])


def word_search_answer_lines(ws):
    """Where each word is: «OFERTA: fila 2, columna 5, horizontal»."""
    return [f"{s.upper()}: fila {r + 1}, columna {c + 1}, {DIRECTION_NAMES[d]}" for s, r, c, d in ws.placements]
