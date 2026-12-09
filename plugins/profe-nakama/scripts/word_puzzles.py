"""Crosswords and word searches handed to the student already made, to solve (skills/brook/references/practice.md;
creator, note 84: «no quiero que el estudiante invente un crucigrama o una sopa de letras, debemos darselo ya hecho y
el resolver el puzzle»).

The practice spec gives only the words: an item with `"crucigrama": [{"palabra": …, "pista": …}, …]` or
`"sopa_letras": ["PALABRA", …]`. This module checks them, lays out the grid deterministically (the same words always
give the same grid), and draws the grid for the student and the solved grid for «Respuestas correctas».

Letters in a grid are upper case without accents or diaeresis (Á → A, Ü → U); «Ñ» stays a letter of its own. The word
list and the clues keep the spelling the spec gives.
"""
import functools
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
MAX_LETTERS = 10     # creator, 2026-12-07: «ya una palabra de 10 letras es bastante extensa, entrarán la gran mayoría»
MIN_CROSS_WORDS = 6  # creator, 2026-12-07: «el número mínimo de palabras deberían ser 6. Porque así distribuís 3
#                      horizontales y 3 verticales»
MIN_PER_AXIS = 3     # horizontals and verticals a crossword has at least
CLUE_CAP, CLUE_CAP_TEN = 90, 40   # characters a clue has at most; 40 with 10 words, so each clue takes one line. A cap,
#                      never a target (creator, 2026-12-08: «90 en general debería ser el máximo para cualquier cantidad,
#                      y en el caso de 10 que el máximo sea 40 […] ese tope nunca debe ser una meta»)
CROSS_TOTAL = {6: 48, 7: 48, 8: 56, 9: 54, 10: 70}   # letters all the words of a crossword add up to at most, so it
#                      fits on the first page with clues at their cap (measured 2026-12-08; 9 is under 8 because its
#                      clues may reach 90 characters, two lines each). Over it, the crossword is not the practice for
#                      that topic (creator, 2026-12-08: «si la longitud de las mismas no pasa, entonces el crucigrama no
#                      es un candidato a práctica con ese tema»)
ANSWER_CELL = 0.35   # inches: the solved board for the teacher, smaller than the student's but easy to read; 15 columns
#                      fit the page (creator, 2026-12-07: «que siempre entre, tampoco quiero que le cueste leer al docente»)
CROSS_NUMBER_SIZE = 9   # points of a clue number in its cell (it was 11)
CLUE_SIZE = 11       # points of the clues (creator, 2026-12-07: «Baja el tamaño de letra de esos textos de pistas a 11
#                      puntos»)
CROSS_CELL = 0.5     # inches: the word search's cell, room for the clue number and a handwritten letter (creator,
#                      2026-12-07: «debería tener el tamaño cada celda de las de la sopa de letras»)
SEARCH_CELL = 0.5    # inches: one printed letter, easy to circle, with air around it (creator, 2026-12-07: «siento
#                      que al estar tan condensada se vuelve más fácil ver las palabras. Podrías hacer que cada celda
#                      crezca un poco más, para que las letras luzcan más separadas»)
SEARCH_MIN_CELL = 0.42   # inches: the cell before 2026-12-07; a word search never prints smaller
TEXT_WIDTH = 6.9     # inches between the margins of a practice page
BESIDE_GAP = 0.3     # inches between the grid and the words when they go side by side
CELL_PAD = 0.15      # inches of Word's default cell padding (5.4 pt a side) around the words table beside the grid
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


def min_words(kind):
    """The fewest words a puzzle takes: 6 in a crossword (3 horizontal and 3 vertical), 5 in a word search."""
    return MIN_CROSS_WORDS if kind == "crucigrama" else MIN_WORDS


def _words(raw, what):
    """[(spelling, letters)] of the spec's words, with the checks every puzzle shares."""
    least = min_words("crucigrama" if what == "crucigrama" else "sopa_letras")
    if not isinstance(raw, list) or not least <= len(raw) <= MAX_WORDS:
        n = len(raw) if isinstance(raw, list) else 0
        # way-out: puzzlecount
        raise PuzzleError(f"{what}: tiene {n} palabras y lleva de {least} a {MAX_WORDS}: "
                          + (f"agregue {least - n} palabra(s) del tema" if n < least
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
        if len(grid) > MAX_LETTERS:
            # way-out: puzzlelong
            raise PuzzleError(f"{what}: «{spelling}» tiene {len(grid)} letras y una palabra lleva como máximo "
                              f"{MAX_LETTERS}: si no es importante para lo que se aprende, quítela o cámbiela por otra "
                              "palabra del tema más corta; si es importante, la práctica no usa este juego: proponga "
                              "otra actividad")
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


def _fits(word, r0, c0, d, cells, dirs, cap, cap_cols=None):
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
    if max(rows) - min(rows) + 1 > cap or max(cols) - min(cols) + 1 > (cap_cols or cap):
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
    cap = CLUE_CAP_TEN if len(words) == MAX_WORDS else CLUE_CAP
    for (spelling, _), e in zip(words, entries):
        if len(e["pista"].strip()) > cap:
            # way-out: puzzleclue
            raise PuzzleError(f"crucigrama: la pista de «{spelling}» tiene {len(e['pista'].strip())} caracteres y con "
                              f"{len(words)} palabras una pista lleva como máximo {cap}: escríbala más directa, sin "
                              "dejarla ambigua")
    total = sum(len(grid) for _, grid in words)
    if total > CROSS_TOTAL[len(words)]:
        # way-out: puzzletotal
        raise PuzzleError(f"crucigrama: sus {len(words)} palabras suman {total} letras y con {len(words)} palabras el "
                          f"crucigrama lleva como máximo {CROSS_TOTAL[len(words)]}: con palabras tan largas el "
                          "crucigrama no sirve para este tema; use otra actividad")
    clues = {grid: e["pista"].strip() for (_, grid), e in zip(words, entries)}
    for (spelling, grid), e in zip(words, entries):
        if {grid, grid + "S", grid + "ES"} & set(letters_loose(e["pista"]).split()):
            # way-out: puzzle
            raise PuzzleError(f"crucigrama: la pista de «{spelling}» contiene la misma palabra: reescríbala sin la "
                              "respuesta (con su definición o su uso)")
    found = _found(tuple(words), tuple(sorted(clues.items())))
    if isinstance(found, PuzzleError):
        # way-out: puzzle, puzzleaxes
        raise found
    _, _, cells, placements = found[min(variant, len(found) - 1)]
    top = min(r for r, _ in cells)
    left = min(c for _, c in cells)
    moved = {(r - top, c - left): ch for (r, c), ch in cells.items()}
    return Crossword(moved, [(s, clue, r - top, c - left, d) for s, clue, r, c, d in placements])


MAX_COLS = int(TEXT_WIDTH // CROSS_CELL)   # a board never wider than the page at its full cell
CROSS_ORDERS = 60   # word orders tried, besides each word opening the board: more boards to pick the most compact


@functools.lru_cache(maxsize=64)
def _found(words, clue_items):
    """Every complete, balanced layout of `words`, the most compact first, or the PuzzleError that explains why there
    is none. The board is a whole rectangle with black cells where no letter goes, so the best board wastes the fewest
    cells (creator, 2026-12-07: «sobran muchos huecos por todo lado … distribuye bien las casillas»). The page is the
    scarce thing in height: a board within CROSS_ROWS rows wins, then the fewest black cells, then the fewest rows. Deterministic: the extra orders come from a seed of the
    words."""
    words, clues = list(words), dict(clue_items)
    by_length = sorted(range(len(words)), key=lambda i: (-len(words[i][1]), i))
    orders = [[first] + [i for i in by_length if i != first] for first in by_length]
    rng = random.Random(hashlib.sha256("|".join(w for _, w in words).encode()).hexdigest())
    for _ in range(CROSS_ORDERS):
        order = list(range(len(words)))
        rng.shuffle(order)
        orders.append(order)
    found, shapes, left_out, unbalanced = [], set(), None, False
    for order in [None] + orders:
        layouts_here = _dense(words, clues) if order is None else [_layout(words, order, clues)]
        for layout in layouts_here:
            found, left_out, unbalanced = _keep(layout, found, shapes, left_out, unbalanced)
    if not found and unbalanced:
        # way-out: puzzleaxes
        return PuzzleError(f"crucigrama: sus palabras no se pueden repartir en al menos {MIN_PER_AXIS} horizontales y "
                          f"{MIN_PER_AXIS} verticales: cambie alguna palabra por otra del tema que comparta letras con "
                          f"las demás, o agregue una (como máximo {MAX_WORDS})")
    if not found:
        names = ", ".join(f"«{s}»" for s, _ in left_out)
        # way-out: puzzle
        return PuzzleError(f"crucigrama: {names} no se pueden cruzar con las demás palabras sin chocar ni pasar de "
                          f"{MAX_SIDE} × {MAX_SIDE} casillas: cambie esas palabras por otras que compartan letras "
                          "con las demás, o quítelas")
    found.sort(key=lambda f: f[:2])
    wide = _wide(words, clues)
    if wide is not None and all(w[2] != wide[2] for w in found):
        # Second: a wide, low board that spans the page at the smallest cell, for a crossword with many words (creator,
        # 2026-12-07: «no me gusta que no tenga el ancho total de la página»).
        found.insert(1, wide)
    return found


def _wide(words, clues):
    """The wide board: within WIDE_ROWS × WIDE_COLS, as many across words as down words (the two clue columns end
    together), then the widest, then the fewest black cells; None when the words make no such board."""
    best = None
    for cells, placements, _ in _beam(words, clues, WIDE_ROWS, WIDE_COLS):
        across = sum(1 for *_, d in placements if d == ACROSS)
        if min(across, len(placements) - across) < MIN_PER_AXIS:
            continue
        rows = 1 + max(r for r, _ in cells) - min(r for r, _ in cells)
        cols = 1 + max(c for _, c in cells) - min(c for _, c in cells)
        key = (abs(2 * across - len(placements)), -cols, rows * cols - len(cells))
        if best is None or key < best[0]:
            best = (key, cells, placements)
    return None if best is None else ((True, 0, 0), -1, best[1], best[2])


def _keep(layout, found, shapes, left_out, unbalanced):
    """Adds a complete, balanced layout not seen yet to `found`; tracks the fewest words left out and whether a
    complete layout was refused only for its axes."""
    cells, placements, pending = layout
    if pending:
        if left_out is None or len(pending) < len(left_out):
            left_out = pending
        return found, left_out, unbalanced
    rows = 1 + max(r for r, _ in cells) - min(r for r, _ in cells)
    cols = 1 + max(c for _, c in cells) - min(c for _, c in cells)
    top, left = min(r for r, _ in cells), min(c for _, c in cells)
    shape = frozenset(((r - top, c - left), ch) for (r, c), ch in cells.items())
    across = sum(1 for *_, d in placements if d == ACROSS)
    if min(across, len(placements) - across) < MIN_PER_AXIS:
        return found, left_out, True
    if shape not in shapes:
        shapes.add(shape)
        crossed = sum(len(letters(pl[0])) for pl in placements) - len(cells)   # cells two words share
        found.append(((rows > CROSS_ROWS, rows * cols - len(cells), rows), len(found), cells, placements))
    return found, left_out, unbalanced


BEAM = 300        # partial boards kept at each step of the dense search
CROSS_ROWS = 7    # rows a board aims for at the full cell, with room on page 1 for the clues
WIDE_ROWS = 8     # rows of a wide board, for many words
WIDE_COLS = int(TEXT_WIDTH // SEARCH_MIN_CELL)   # 16: a wide board spans the page at the smallest cell


def _dense(words, clues):
    """The densest boards: words crossing as often as possible within CROSS_ROWS rows, then one more row at a time up
    to MAX_SIDE when the words do not fit (creator, 2026-12-07: «distribuye bien las casillas»)."""
    for cap in range(CROSS_ROWS, MAX_SIDE + 1):
        boards = _beam(words, clues, cap)
        if any(min(a := sum(1 for *_, d in pl if d == ACROSS), len(pl) - a) >= MIN_PER_AXIS for _, pl, _ in boards):
            return boards
    return []


def _beam(words, clues, cap_rows=MAX_SIDE, cap_cols=None):
    """The most compact boards found by placing one word at a time and keeping, at each step, the BEAM partial boards
    with the smallest area and the most crossings: [(cells, placements, [])] of complete boards."""
    def place(state, spelling, word, r0, c0, d):
        cells, dirs, placements = dict(state[0]), {k: set(v) for k, v in state[1].items()}, list(state[2])
        for i, ch in enumerate(word):
            cell = (r0 + d[0] * i, c0 + d[1] * i)
            cells[cell] = ch
            dirs.setdefault(cell, set()).add(d)
        placements.append((spelling, clues[word], r0, c0, d))
        return cells, dirs, placements

    def score(state):
        cells = state[0]
        rows = 1 + max(r for r, _ in cells) - min(r for r, _ in cells)
        cols = 1 + max(c for _, c in cells) - min(c for _, c in cells)
        shared = sum(len(letters(pl[0])) for pl in state[2]) - len(cells)
        return -shared, rows * cols, rows

    beam = []
    for spelling, word in words:
        beam.append(place(({}, {}, []), spelling, word, 0, 0, ACROSS))
        beam.append(place(({}, {}, []), spelling, word, 0, 0, DOWN))
    for _ in range(len(words) - 1):
        nxt, seen = [], set()
        for state in beam:
            cells, dirs, placements = state
            used = {pl[0] for pl in placements}
            at = {}
            for cell, ch in cells.items():
                at.setdefault(ch, []).append(cell)
            for spelling, word in words:
                if spelling in used:
                    continue
                for k, wc in enumerate(word):
                    for (r, c) in at.get(wc, ()):
                        for d in (DOWN, ACROSS):
                            if d in dirs[(r, c)]:
                                continue
                            r0, c0 = r - d[0] * k, c - d[1] * k
                            if _fits(word, r0, c0, d, cells, dirs, cap_rows, cap_cols or MAX_COLS) is None:
                                continue
                            new = place(state, spelling, word, r0, c0, d)
                            top, left = min(x for x, _ in new[0]), min(y for _, y in new[0])
                            key = frozenset(((x - top, y - left), ch) for (x, y), ch in new[0].items())
                            if key not in seen:
                                seen.add(key)
                                nxt.append(new)
        if not nxt:
            return []
        nxt.sort(key=score)
        beam = nxt[:BEAM]
    return [(cells, placements, []) for cells, _, placements in beam]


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
                        crossings = _fits(word, r0, c0, d, cells, dirs, MAX_SIDE, MAX_COLS)
                        if crossings is None:
                            continue
                        rows = [x for x, _ in cells] + [r0, r0 + d[0] * (len(word) - 1)]
                        cols = [y for _, y in cells] + [c0, c0 + d[1] * (len(word) - 1)]
                        height = max(rows) - min(rows) + 1
                        area = height * (max(cols) - min(cols) + 1)
                        key = (-crossings, area, height, r0, c0, d)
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
    # No cap on the total: 10 words of at most 10 letters are 100 letters, under half of the 15 × 15 grid.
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
                    v = (variants or {}).get(item["id"], 0)
                    out[item["id"]] = crossword(item["crucigrama"], v[0] if isinstance(v, tuple) else v)
                elif kinds == ["sopa_letras"]:
                    out[item["id"]] = word_search(item["sopa_letras"])
            except PuzzleError as exc:
                # way-out: puzzle
                raise PuzzleError(f"{item.get('id', '')} {exc}") from None
    return out


# ---------------------------------------------------------------- drawing
def _borders(cell, edges, open_sides=()):
    """Cell borders: `edges` is "single" or "nil" for every side; the sides in `open_sides` get none."""
    tcpr = cell._tc.get_or_add_tcPr()
    old = tcpr.find(qn("w:tcBorders"))
    if old is not None:
        tcpr.remove(old)
    box = OxmlElement("w:tcBorders")
    for side in ("top", "left", "bottom", "right"):
        e = OxmlElement("w:" + side)
        e.set(qn("w:val"), "nil" if side in open_sides else edges)
        if edges != "nil" and side not in open_sides:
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
    """A square-celled table: fixed layout, exact row heights, centred, never split across pages. The cell is a whole
    number of points: a fractional size makes Word draw thin seams between the rows (creator, 2026-12-08: «esos bordes
    o lineas que me incomodan, ensucian el crucigrama»)."""
    size = math.floor(size * 72) / 72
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


def cross_cell(scale=1.0):
    """A crossword cell: the word search's, shrunk by `scale` only when fewer words are tried, never under
    SEARCH_MIN_CELL."""
    return round(max(CROSS_CELL * scale, SEARCH_MIN_CELL), 3)


def crossword_grid(doc, cw, solved=False, scale=1.0, size=None):
    """The crossword as a whole board (creator, 2026-12-07: «un crucigrama para mi es un tablero completo … LOs cuadros
    que no llevan letras van rellenos en negro»): every cell drawn, the ones without a letter black; the student's
    board shows the clue numbers, raised so the letter is written below them; the solved board shows the letters."""
    table = _grid_table(doc, cw.rows, cw.cols, size or cross_cell(scale))
    for r, row in enumerate(table.rows):
        for c, cell in enumerate(row.cells):
            # No border between two black cells: Word may draw it as a thin line across the black on screen
            # (creator, 2026-12-08: «siguen saliendo esos bordes o lineas que me incomodan»).
            black = (r, c) not in cw.cells
            near = {"top": (r - 1, c), "bottom": (r + 1, c), "left": (r, c - 1), "right": (r, c + 1)}
            _borders(cell, "single", [side for side, (y, x) in near.items() if black and 0 <= y < cw.rows
                                      and 0 <= x < cw.cols and (y, x) not in cw.cells])
            if black:
                _shade(cell, "000000")
                continue
            if solved:
                _write(cell, cw.cells[(r, c)], 12, bold=True)
            elif (r, c) in cw.numbers:
                # Two points smaller than before, so the student has room to write (creator, 2026-12-07: «que le
                # bajaras uno o dos puntos»).
                _write(cell, str(cw.numbers[(r, c)]), CROSS_NUMBER_SIZE, after=12)
    return table


def search_cell(ws, scale=1.0):
    """The side of one word-search cell in inches: SEARCH_CELL, shrunk by `scale` only when fewer words are tried and
    never under SEARCH_MIN_CELL (creator, 2026-12-07: «que cada celda crezca un poco más»), and never wider than the grid
    allows across the page."""
    return math.floor(min(max(SEARCH_CELL * scale, SEARCH_MIN_CELL), TEXT_WIDTH / ws.side) * 1000) / 1000


def _words_width(words):
    """Inches of the column that lists the words one under another: the longest word (Arial 11) or the heading
    «Palabras para buscar:» in bold, with the cell padding."""
    import docx_pages
    widths = [docx_pages.font(11, False).getlength(w) for w in words]
    widths.append(docx_pages.font(11, True).getlength("Palabras para buscar:"))
    return max(widths) / docx_pages.SCALE / 72 + 0.25


def beside_cell(ws, words, scale=1.0):
    """The cell side when the grid and its words go side by side, or None when they cannot (the grid would go under
    SEARCH_MIN_CELL). This layout is only the alternative when the usual one, the grid centred with the words below,
    does not fit on the page (creator, 2026-12-07: «la opción vertical te la doy como alternativa cuando no entra en la
    hoja»)."""
    # The words table needs its own width plus the padding of the cell that holds it, or Word clips its right border
    # (creator, 2026-12-07, Word screenshot).
    room = (TEXT_WIDTH - _words_width(words) - CELL_PAD - BESIDE_GAP) / ws.side
    cell = round(min(max(SEARCH_CELL * scale, SEARCH_MIN_CELL), room), 3)
    return cell if cell >= SEARCH_MIN_CELL else None


def _clue_lines(cw):
    """[(heading, [(number, clue, letters)])] for «Horizontales» and «Verticales»."""
    return [(title, [(n, clue, len(letters(spelling))) for n, clue, spelling in clues])
            for title, clues in (("Horizontales", cw.across), ("Verticales", cw.down)) if clues]


def word_search_grid(doc, ws, solved=False, scale=1.0, size=None):
    """The word search: every cell drawn with its letter; the solved grid keeps only the words' letters, shaded.
    `doc` may be a table cell (the layout with the words beside the grid)."""
    table = _grid_table(doc, ws.side, ws.side, size or search_cell(ws, scale))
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


def word_search_beside(doc, ws, words, scale=1.0):
    """The grid on the left and «Palabras para buscar:» with the words one per row on its right, in a borderless table
    of one row that never splits (creator, 2026-12-07: «que la sopa de letras se alinea a la izquierda o a la derecha y
    que las palabras a buscar se muestren en una tabla vertical … para que pueda entrar todo»)."""
    cell_side = beside_cell(ws, words, scale)
    left = round(ws.side * cell_side + BESIDE_GAP, 3)
    outer, grid_cell, words_cell = _beside_table(doc, left)
    lead = grid_cell.paragraphs[0]._p   # the empty paragraph a new cell starts with: the grid takes its place
    grid = word_search_grid(grid_cell, ws, size=cell_side)
    grid.alignment = WD_TABLE_ALIGNMENT.LEFT
    lead.getparent().remove(lead)
    head = words_cell.paragraphs[0]
    head.alignment = WD_ALIGN_PARAGRAPH.LEFT
    head.paragraph_format.space_after = Pt(6)
    run = head.add_run("Palabras para buscar:")
    run.bold = True
    run.font.size = Pt(11)
    width = round(_words_width(words), 3)
    listed = words_cell.add_table(rows=len(words), cols=1)
    listed.style = "Table Grid"
    listed.alignment = WD_TABLE_ALIGNMENT.LEFT
    listed.autofit = False
    fixed_width(listed, [width])
    listed._tbl.tblGrid.findall(qn("w:gridCol"))[0].set(qn("w:w"), str(round(width * 1440)))
    for i, (row, word) in enumerate(zip(listed.rows, words)):
        row.cells[0].width = Inches(width)
        p = row.cells[0].paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_before = Pt(3)
        p.paragraph_format.keep_with_next = i < len(words) - 1
        _write(row.cells[0], word, 11, after=3)
    # A cell must end with a paragraph: the one Word requires after the nested table, without air.
    for c in (grid_cell, words_cell):
        tail = c.paragraphs[-1]
        tail.paragraph_format.space_before = Pt(0)
        tail.paragraph_format.space_after = Pt(0)
        tail.paragraph_format.line_spacing = Pt(1)
    return outer


def crossword_clues(doc, cw):
    """The clues before the board, in two columns: «Horizontales» on the left and «Verticales» on the right, each clue
    with its number and its letter count, at CLUE_SIZE points (creator, 2026-12-07: «ubicá las palabras antes del
    crucigrama en 2 columnas, la columna de la izquierda las horizontales y la columna de la derecha las verticales»).
    A borderless table of one row that never splits and keeps with the board under it."""
    half = round(TEXT_WIDTH / 2, 3)
    table, left, right = _beside_table(doc, half)
    from table_style import TOP_CAPTION
    caption = OxmlElement("w:tblCaption")   # both headings at the top, at the same height (table_style.top_aligned)
    caption.set(qn("w:val"), TOP_CAPTION)
    table._tbl.tblPr.append(caption)
    columns = dict(_clue_lines(cw))
    for cell, title in ((left, "Horizontales"), (right, "Verticales")):
        head = cell.paragraphs[0]
        head.alignment = WD_ALIGN_PARAGRAPH.LEFT
        head.paragraph_format.space_after = Pt(4)
        head.paragraph_format.keep_with_next = True
        run = head.add_run(title)
        run.bold = True
        run.font.size = Pt(CLUE_SIZE)
        for n, clue, size in columns.get(title, []):
            par = cell.add_paragraph()
            par.alignment = WD_ALIGN_PARAGRAPH.LEFT
            par.paragraph_format.space_after = Pt(1)
            par.paragraph_format.keep_with_next = True
            # No hanging indent: the clue uses the whole width of its column (creator, 2026-12-07).
            for text, bold in ((f"{n}.", True), (f" {clue} ({size})", False)):
                r = par.add_run(text)
                r.bold = bold
                r.font.size = Pt(CLUE_SIZE)
    # Air between the clues and the board, kept with the board: two tables never touch (quality check).
    gap = doc.add_paragraph()
    gap.paragraph_format.space_before = Pt(0)
    gap.paragraph_format.space_after = Pt(0)
    gap.paragraph_format.line_spacing = Pt(6)
    gap.paragraph_format.keep_with_next = True
    return table


def _beside_table(doc, left):
    """A borderless table of one row that never splits: (table, left cell, right cell), the left one `left` inches."""
    right = round(TEXT_WIDTH - left, 3)
    outer = doc.add_table(rows=1, cols=2)
    outer.alignment = WD_TABLE_ALIGNMENT.LEFT
    outer.autofit = False
    fixed_width(outer, [left, right])
    for g, w in zip(outer._tbl.tblGrid.findall(qn("w:gridCol")), (left, right)):
        g.set(qn("w:w"), str(round(w * 1440)))
    cant = OxmlElement("w:cantSplit")
    cant.set(qn("w:val"), "true")
    outer.rows[0]._tr.get_or_add_trPr().append(cant)
    a, b = outer.rows[0].cells
    a.width, b.width = Inches(left), Inches(right)
    for c in (a, b):
        _borders(c, "nil")
    return outer, a, b


def _tail(cell):
    """The paragraph Word requires after a table inside a cell, without air."""
    tail = cell.paragraphs[-1]
    tail.paragraph_format.space_before = Pt(0)
    tail.paragraph_format.space_after = Pt(0)
    tail.paragraph_format.line_spacing = Pt(1)


def crossword_answer_lines(cw):
    """The answer key's list: «Horizontal 1: MERCADO» in the spec's spelling."""
    return ([f"Horizontal {n}: {s.upper()}" for n, _, s in cw.across]
            + [f"Vertical {n}: {s.upper()}" for n, _, s in cw.down])


def word_search_answer_lines(ws):
    """Where each word is: «OFERTA: fila 2, columna 5, horizontal»."""
    return [f"{s.upper()}: fila {r + 1}, columna {c + 1}, {DIRECTION_NAMES[d]}" for s, r, c, d in ws.placements]
