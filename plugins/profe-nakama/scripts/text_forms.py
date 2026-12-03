"""One way to read a text for every control, so a control checks the idea and not one spelling of it (creator,
2026-11-20: «me preocupa eso de que se salten las reglas tan facil, que con un "tres" ya no valga para "3"»).

`Reading(text)` folds a text the same way for every control: Unicode composed (NFC) and compatibility forms (NFKC:
«３» is «3», «％» is «%»), accents removed («dibújelo» → «dibujelo», «ñ» → «n»), lower case (unless `keep_case`),
every kind of space, tab and line break as one plain space, invisible characters (zero-width, soft hyphen) removed,
every dash as «-» and every quote as «"» or «'». Controls write their patterns for that folded text (no accents,
lower case, single spaces) and quote the teacher's original words with `Reading.quote`.

Numbers in any form: `NUMBER` matches digits or Spanish number words (0 to 100, «treinta y dos» included);
`number_value` turns one into an int. `ORDINAL` matches ordinals («tercero», «undécimo», «décimo segundo»), any gender
and number. `key(text)` is the folded text without punctuation, for comparing two names.

Usage (inside a control):
    r = Reading(text)
    for m in re.finditer(rf"grupos?{GAP}de{GAP}({NUMBER})", r.text):
        print(r.quote(m), number_value(m.group(1)))
"""
import re
import unicodedata

_INVISIBLE = {"\u00ad", "\u200b", "\u200c", "\u200d", "\u2060", "\ufeff", "\u180e",
              "\ufe0e", "\ufe0f", "\u20e3"}   # also emoji variation selectors and the keycap: «2️⃣» is «2»
# Cyrillic and Greek letters that look like Latin ones («dоs» with a Cyrillic «о» is «dos»).
_LOOKALIKE = str.maketrans("аеорсухіјѕԁӏАВЕКМНОРСТХІЈЅαοιкνρυχΑΒΕΖΗΙΚΜΝΟΡΤΥΧ",
                           "aeopcyxijsdlABEKMHOPCTXIJSaoikvpuxABEZHIKMNOPTYX")
_DASHES = set("‐‑‒–—―−⁃﹘﹣－")
_DOUBLE_QUOTES = set("“”„‟«»″‶❝❞＂")
_SINGLE_QUOTES = set("‘’‚‛‹›′‵❛❜＇`´")


def _fold_char(ch, keep_case):
    ch = ch.translate(_LOOKALIKE)
    if ch in _INVISIBLE:
        return ""
    if ch.isspace() or unicodedata.category(ch) == "Zs":
        return " "
    if ch in _DASHES:
        return "-"
    if ch in _DOUBLE_QUOTES:
        return '"'
    if ch in _SINGLE_QUOTES:
        return "'"
    out = []
    for c in unicodedata.normalize("NFKD", ch):
        if unicodedata.category(c) == "Mn":   # an accent or another combining mark
            continue
        if c.isspace():
            c = " "
        out.append(c)
    s = "".join(out)
    return s if keep_case else s.casefold()


class Reading:
    """A text folded for the controls, which remembers where each folded character came from."""

    def __init__(self, text, keep_case=False):
        self.source = unicodedata.normalize("NFC", text or "")
        chars, where = [], []
        for i, ch in enumerate(self.source):
            for c in _fold_char(ch, keep_case):
                if c == " " and (not chars or chars[-1] == " "):
                    continue
                chars.append(c)
                where.append(i)
        while chars and chars[-1] == " ":
            chars.pop()
            where.pop()
        self.text = "".join(chars)
        self._where = where

    def quote(self, start, end=None):
        """The teacher's own words behind a folded span (a match or (start, end))."""
        if end is None:
            start, end = start.span()
        if start >= end or not self._where:
            return ""
        return self.source[self._where[start]:self._where[end - 1] + 1]

    def __str__(self):
        return self.text


def fold(text, keep_case=False):
    """The folded text alone."""
    return Reading(text, keep_case).text


def key(text):
    """The folded text without punctuation: two names that differ only in accents, capitals, spaces or punctuation
    have the same key."""
    return " ".join(re.sub(r"[^\w%]+", " ", fold(text)).split())


# Separators between two words of an idea: one or more spaces or punctuation marks («grupos de: 3», «grupos de (3)»).
GAP = r"[\W_]+"

# ---------------------------------------------------------------- numbers
_UNITS = {"cero": 0, "uno": 1, "un": 1, "una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6,
          "siete": 7, "ocho": 8, "nueve": 9, "diez": 10, "once": 11, "doce": 12, "trece": 13, "catorce": 14,
          "quince": 15, "dieciseis": 16, "diecisiete": 17, "dieciocho": 18, "diecinueve": 19, "veinte": 20,
          "veintiun": 21, "veintiuno": 21, "veintiuna": 21, "veintidos": 22, "veintitres": 23, "veinticuatro": 24,
          "veinticinco": 25, "veintiseis": 26, "veintisiete": 27, "veintiocho": 28, "veintinueve": 29}
_TENS = {"treinta": 30, "cuarenta": 40, "cincuenta": 50, "sesenta": 60, "setenta": 70, "ochenta": 80,
         "noventa": 90}
_HUNDRED = {"cien": 100, "ciento": 100}
NUMBER_WORDS = {**_UNITS, **_TENS, **_HUNDRED}


def _alt(words):
    return "|".join(sorted(words, key=len, reverse=True))


_SMALL = _alt(w for w, v in _UNITS.items() if 1 <= v <= 9)
_VEINTI = rf"veinti ?- ?(?:{_SMALL})"   # «veinti-uno», as some write it
NUMBER = (rf"(?<![\w.,])(?:\d+(?:[.,]\d+)?|{_VEINTI}|(?:{_alt(_TENS)})(?: y (?:{_SMALL}))?|{_alt(_UNITS)}|{_alt(_HUNDRED)})"
          r"(?!\w)")
# A whole number (no decimals): «Figura 1.2.» reads 1, as a caption is numbered.
INTEGER = rf"(?<![\w.,])(?:\d+|{_VEINTI}|(?:{_alt(_TENS)})(?: y (?:{_SMALL}))?|{_alt(_UNITS)}|{_alt(_HUNDRED)})(?!\w)"
# A number of two or more, written as digits or words: «un» or «una» are also articles («un integrante del grupo»).
PLURAL_NUMBER = (rf"(?<![\w.,])(?:\d+|{_VEINTI}|(?:{_alt(_TENS)})(?: y (?:{_SMALL}))?|"
                 rf"{_alt(w for w, v in _UNITS.items() if v >= 2)}|{_alt(_HUNDRED)})(?!\w)")


def number_value(token):
    """The value of a number written as digits or words (folded or not); None when it is not one."""
    t = re.sub(r"^veinti ?- ?", "veinti", fold(token).strip())
    if re.fullmatch(r"\d+", t):
        return int(t)
    if re.fullmatch(r"\d+[.,]\d+", t):
        return float(t.replace(",", "."))
    m = re.fullmatch(rf"({_alt(_TENS)})(?: y ({_SMALL}))?", t)
    if m:
        return _TENS[m.group(1)] + (_UNITS[m.group(2)] if m.group(2) else 0)
    return NUMBER_WORDS.get(t)


def numbers_in(text):
    """Every number of a text, in order, whatever way it is written."""
    return [number_value(m.group(0)) for m in re.finditer(NUMBER, fold(text))]


# ---------------------------------------------------------------- ordinals
_ORDINAL_STEMS = {"primer": 1, "segund": 2, "tercer": 3, "cuart": 4, "quint": 5, "sext": 6, "septim": 7, "setim": 7,
                  "octav": 8, "noven": 9, "decim": 10, "undecim": 11, "duodecim": 12, "vigesim": 20}
ORDINAL = (rf"(?<!\w)(?:decimo ?)?(?:{_alt(_ORDINAL_STEMS)})(?:o|a|os|as|er|ero|era|eros|eras)?(?!\w)"
           r"|(?<![\w.])\d+ ?(?:\.? ?[oa°]|\.? ?er|\.? ?ro|\.? ?ra)(?!\w)")


# Roman numerals from 2 to 10 as a count («grupos de III estudiantes»); «i», «v» and «x» alone are too often words
# or letters to count as numbers.
ROMAN = r"(?<!\w)(?:ii|iii|iv|vi|vii|viii|ix)(?!\w)"
_ROMAN = {"i": 1, "v": 5, "x": 10, "l": 50, "c": 100}


def roman_value(token):
    """The value of a Roman numeral («III» 3, «ix» 9); None when it is not one."""
    t = fold(token).strip()
    if not t or any(c not in _ROMAN for c in t):
        return None
    total = 0
    for c, nxt in zip(t, t[1:] + " "):
        v = _ROMAN[c]
        total += -v if nxt in _ROMAN and _ROMAN[nxt] > v else v
    return total


def ordinal_value(token):
    """The value of an ordinal («undécimo» 11, «décimo segundo» 12, «3.°» 3); None when it is not one."""
    t = fold(token).replace(" ", "")
    m = re.match(r"(\d+)", t)
    if m:
        return int(m.group(1))
    base = 10 if t.startswith("decimo") and len(t) > 7 else 0
    rest = t[6:] if base else t
    for stem, v in sorted(_ORDINAL_STEMS.items(), key=lambda x: -len(x[0])):
        if rest.startswith(stem):
            return base + v
    return None


# ---------------------------------------------------------------- the final period of a slide text
# Abbreviations whose period belongs to the word, valid at the end of a slide text (creator, 2026-12-03: «las
# abreviaturas o EE. UU. y eso si es válido»), compared without case; acronyms in capitals with their periods («S.A.»,
# «EE. UU.») and dotted groups without spaces («M.Sc.», «Ph.D.»). Any other word ending in a period is a final
# period: «Sí.», «Ya.», «comida.», «1.» (creator: «1. NO es permitido»).
ABBREVIATIONS = ("etc.", "ej.", "p. ej.", "a. C.", "d. C.", "a. m.", "p. m.", "pág.", "págs.", "pp.", "aprox.",
                 "núm.", "vs.", "máx.", "mín.", "cap.", "caps.", "vol.", "vols.", "fig.", "figs.", "art.", "arts.",
                 "ed.", "eds.", "coord.", "dir.", "tel.", "av.", "avda.", "dpto.", "depto.", "ltda.", "cía.",
                 "sr.", "sra.", "srta.", "sres.", "sras.", "dr.", "dra.", "dres.", "ud.", "uds.", "lic.", "licda.",
                 "licdo.", "lcda.", "lcdo.", "ing.", "inga.", "arq.", "bach.", "mtro.", "mtra.", "prof.", "profa.",
                 "msc.", "m.sc.", "mba.", "phd.", "ph.d.", "s. a.")
_ABBREVIATED = {a.lower() for a in ABBREVIATIONS}
# acronyms: single capitals only written together («S.A.», «S.R.L.»: «Grupo A. B.» is no acronym), doubled capitals
# with or without spaces («EE. UU.», «RR. HH.»)
_ACRONYM = re.compile(r"(?:^|[\s(«\"“])(?:(?:[A-ZÁÉÍÓÚÑ]\.){2,}|(?:([A-ZÁÉÍÓÚÑ])\1\.\s?){2,})$")
_DOTTED = re.compile(r"(?:[A-Za-zÁÉÍÓÚÑáéíóúñ]{1,3}\.){2,}$")
CLOSING = set("»\"”’'`)]}›>」』") | _DOUBLE_QUOTES | _SINGLE_QUOTES


def _odd(c):
    """A character that can never be the end of a sentence's words: spaces of any kind, invisible and control
    characters, symbols such as emoji, closing quotes and brackets. Trimmed before deciding («siempre tratemos de
    hacer "trim" para eliminar espacios en blanco o caracteres raros», creator, 2026-12-03)."""
    return (c in CLOSING or c in _INVISIBLE or c.isspace()
            or unicodedata.category(c) in ("Cf", "Cc", "Co", "Cn", "Zs", "Zl", "Zp", "So", "Sk", "Mn"))


def final_period(text):
    """Where the final period of a slide text is (its index in `text`), or None (creator, 2026-12-02: «el punto y
    seguido claramente si funciona, pero el punto final es totalmente innecesario»). The end is trimmed first (_odd).
    A period between sentences, an ellipsis («…», «...»), an abbreviation (ABBREVIATIONS) and an acronym are never final
    periods; a period before closing quotes or a bracket is."""
    end = len(text)
    while end and _odd(text[end - 1]):
        end -= 1
    core = text[:end]
    if not core.endswith(".") or core.endswith(".."):
        return None
    word = re.split(r"[\s(«\"“'‘]", core)[-1]
    two = " ".join(core.split()[-2:])
    if (word.lower() in _ABBREVIATED or two.lower() in _ABBREVIATED or _ACRONYM.search(core)
            or _DOTTED.fullmatch(word)):
        return None
    return end - 1


def remove_final_period(pieces):
    """Remove the final period from one text kept in several pieces: [(xml element whose .text holds the piece, or
    None for a piece that only reads, such as a line break read as a space), its text]. Returns True when a period
    was removed."""
    at = final_period("".join(text for _, text in pieces))
    if at is None:
        return False
    pos = 0
    for el, text in pieces:
        if el is not None and pos <= at < pos + len(text):
            el.text = text[:at - pos] + text[at - pos + 1:]
            return True
        pos += len(text)
    return False


# Where a chart and its data sheet keep text, for the engine (which removes final periods) and the delivery gate
# (which checks them): every text value of the chart, never its numbers or number formats; every text cell of the
# data sheet behind «Editar datos», never a number cell or a phonetic hint.
_CHART = "{http://schemas.openxmlformats.org/drawingml/2006/chart}"
_SHEET = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def chart_values(root):
    """The elements of a chart part (c:chartSpace) whose text is a text value: categories of every level, series names
    (cached or literal), literal categories, trendline names. Paragraphs (a:p: titles, labels) are read apart."""
    numeric = {_CHART + "numCache", _CHART + "numLit", _CHART + "numRef"}
    for el in root.iter(_CHART + "v", _CHART + "name"):
        if el.tag == _CHART + "name" and el.getparent().tag != _CHART + "trendline":
            continue   # another c:name (a pivot table's source) is no slide text
        if not any(a.tag in numeric for a in el.iterancestors()):
            yield el


def sheet_texts(name, root):
    """The texts of one part of a chart's data sheet, each as the list of its text elements: shared strings (their
    text and rich-text runs, never the phonetic hints), inline strings and formula results of the worksheets."""
    groups = []
    if name == "xl/sharedStrings.xml":
        for si in root.iter(_SHEET + "si"):
            groups.append(si.findall(_SHEET + "t") + si.findall(_SHEET + "r/" + _SHEET + "t"))
    elif name.startswith("xl/worksheets/") and name.endswith(".xml"):
        for c in root.iter(_SHEET + "c"):
            if c.get("t") == "inlineStr":
                groups.append(c.findall(_SHEET + "is/" + _SHEET + "t")
                              + c.findall(_SHEET + "is/" + _SHEET + "r/" + _SHEET + "t"))
            elif c.get("t") == "str":
                groups.append(c.findall(_SHEET + "v"))
    return [g for g in groups if g]


# A line of one text split over several paragraphs (a title, a sibling label: pptx_engine.write_text marks it): its
# period stays, the text goes on in the next paragraph. The mark is an entry of the paragraph's extension list, the
# place OOXML gives to data of one's own: valid in the file, invisible, never written by PowerPoint itself.
_A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
JOINED_URI = "{A6E1F7C2-4B3D-4F5A-9C8E-2D7B1E0F3A91}"


def joined(p):
    """Whether an <a:p> is a line that goes on in the next paragraph."""
    return any(ext.get("uri") == JOINED_URI for ext in p.iterfind(_A + "pPr/" + _A + "extLst/" + _A + "ext"))


def mark_joined(p):
    """Mark an <a:p> as a line that goes on in the next paragraph (its pPr's extension list, its last child)."""
    from lxml import etree
    ppr = p.find(_A + "pPr")
    if ppr is None:
        ppr = etree.Element(_A + "pPr")
        p.insert(0, ppr)
    ext_list = ppr.find(_A + "extLst")
    if ext_list is None:
        ext_list = etree.SubElement(ppr, _A + "extLst")
    if not joined(p):
        etree.SubElement(ext_list, _A + "ext", uri=JOINED_URI)


def whole_texts(body):
    """The texts of one text body (a shape's or a table cell's), each joined line read together with the lines that
    follow it up to the end of that text; a line break reads as a space."""
    texts, current = [], []
    for p in body.iterfind(_A + "p"):
        current.append("".join(el.text or "" if el.tag == _A + "t" else " " for el in p.iter(_A + "t", _A + "br")))
        if not joined(p):
            texts.append(" ".join(current))
            current = []
    if current:
        texts.append(" ".join(current))
    return texts

