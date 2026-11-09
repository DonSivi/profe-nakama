"""Every generated document is in Spanish, in every element (creator rule, 2026-10-15).

Usage: python3 language.py file.docx|file.pptx ...          rewrite every language mark to Spanish (es-CR)
       python3 language.py --check file.docx|file.pptx ...  only report; exits 1 if any other language remains
                                                            or a word that is always replaced is still there

Word: the document defaults (python-docx's base template says en-US, so a document without its own language
mark is proofed as English), styles, runs and the theme font language. PowerPoint: runs, paragraph ends,
default text styles of slides, layouts, masters, charts and the presentation. Only language attributes are
touched; nothing else in the file changes, except the classroom vocabulary of Costa Rica (creator, 2026-11-01):
«póster» is always replaced by «cartel» in the text, and words that may be a regionalism of another country but are
also ordinary words («monos», also the animal) are only reported («REVISAR»), never replaced.
"""
import re
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

LANG = "es-CR"
# Word: w:lang (val, eastAsia, bidi) and the theme font language; PowerPoint/DrawingML: lang and altLang.
_W_LANG = re.compile(rb'(<w:(?:lang|themeFontLang)\b[^>]*?\bw:(?:val|eastAsia|bidi)=")([^"]*)(")')
_A_LANG = re.compile(rb'(<a:(?:rPr|endParaRPr|defRPr)\b[^>]*?\b(?:lang|altLang)=")([^"]*)(")')
_DOC_DEFAULT_RPR = re.compile(rb"(<w:rPrDefault>\s*<w:rPr>)(.*?)(</w:rPr>)", re.S)
# Text of Word and DrawingML runs: the only place where words are replaced or looked for.
_TEXT = re.compile(rb"(<(?:w|a):t\b[^>]*>)([^<]*)(</(?:w|a):t>)")
_WB = r"(?<![\wÁÉÍÓÚÑÜáéíóúñü])"
_WE = r"(?![\wÁÉÍÓÚÑÜáéíóúñü])"
# Always replaced (singular, plural): «póster» is an advertising poster in Costa Rica; what students make with
# cardboard and markers is a «cartel» (creator, 2026-10-25).
REPLACE = re.compile(_WB + r"(p[óo]ster(?:e?s)?)" + _WE, re.I)
# Only reported: «monos» for hand-made drawings is a regionalism, but «mono» is also the animal (creator, 2026-11-01).
REVIEW = re.compile(_WB + r"(monos)" + _WE, re.I)


def _cartel(m):
    word = m.group(1)
    new = "carteles" if word.lower().endswith("s") else "cartel"
    if word.isupper():
        return new.upper()
    return new.capitalize() if word[0].isupper() else new


def _texts(data):
    return [m.group(2).decode("utf-8", "replace") for m in _TEXT.finditer(data)]


def _matches(path, rx):
    out = {}
    with zipfile.ZipFile(path) as z:
        for name in z.namelist():
            if name.endswith(".xml"):
                for text in _texts(z.read(name)):
                    for m in rx.finditer(text):
                        out[m.group(1).lower()] = out.get(m.group(1).lower(), 0) + 1
    return out


def to_replace(path):
    """{word: count} of words that are always replaced and are still in the text (e.g. «póster»)."""
    return _matches(path, REPLACE)


def to_review(path):
    """{word: count} of words to review by hand, never replaced (e.g. «monos»)."""
    return _matches(path, REVIEW)


def _fix(name, data):
    if not name.endswith(".xml"):
        return data
    data = _W_LANG.sub(lambda m: m.group(1) + LANG.encode() + m.group(3), data)
    data = _TEXT.sub(lambda m: m.group(1) + REPLACE.sub(_cartel, m.group(2).decode("utf-8")).encode("utf-8")
                     + m.group(3), data)
    # Several attributes per element: run the pattern until nothing changes.
    for _ in range(3):
        new = _A_LANG.sub(lambda m: m.group(1) + LANG.encode() + m.group(3), data)
        if new == data:
            break
        data = new
    if name in ("word/styles.xml", "word/stylesWithEffects.xml"):
        def add_lang(m):
            body = m.group(2)
            if b"<w:lang " not in body:
                body += b'<w:lang w:val="%s" w:eastAsia="%s" w:bidi="%s"/>' % ((LANG.encode(),) * 3)
            return m.group(1) + body + m.group(3)
        data = _DOC_DEFAULT_RPR.sub(add_lang, data)
    return data


def foreign(path):
    """{language: count} of every non-Spanish language mark in the file."""
    out = {}
    with zipfile.ZipFile(path) as z:
        for name in z.namelist():
            if not name.endswith(".xml"):
                continue
            data = z.read(name)
            for m in list(_W_LANG.finditer(data)) + list(_A_LANG.finditer(data)):
                v = m.group(2).decode()
                if not v.lower().startswith("es"):
                    out[v] = out.get(v, 0) + 1
            if name == "word/styles.xml":
                dd = _DOC_DEFAULT_RPR.search(data)
                if dd and b"<w:lang " not in dd.group(2):
                    out["(sin idioma por defecto)"] = 1
    return out


def spanish(path):
    """Rewrite every language mark of a .docx/.pptx in place to Spanish."""
    path = Path(path)
    with tempfile.NamedTemporaryFile(delete=False, suffix=path.suffix, dir=path.parent) as tmp:
        tmp_path = Path(tmp.name)
    with zipfile.ZipFile(path) as src, zipfile.ZipFile(tmp_path, "w") as dst:
        for item in src.infolist():
            dst.writestr(item, _fix(item.filename, src.read(item.filename)))
    shutil.copymode(str(path), str(tmp_path))   # keep the file's original permissions
    shutil.move(str(tmp_path), str(path))
    return foreign(path)


if __name__ == "__main__":
    args = sys.argv[1:]
    check = "--check" in args
    files = [a for a in args if a != "--check"]
    bad = False
    for f in files:
        left = foreign(f) if check else spanish(f)
        words = to_replace(f) if check else {}
        if left:
            bad = True
            print(f"FALLA {f}: idiomas que no son español: {left}")
        if words:
            bad = True
            print(f"FALLA {f}: palabras que se reemplazan («póster» → «cartel»; corra sin --check): {words}")
        if not left and not words:
            print(f"OK {f}: todo en español")
        review = to_review(f)
        if review:
            print(f"REVISAR {f}: {review}: si nombra dibujos hechos a mano, llámelos por su nombre "
                  "(«dibujos hechos a mano»); si es el animal, está bien")
    # way-out: gate
    sys.exit(1 if bad else 0)
