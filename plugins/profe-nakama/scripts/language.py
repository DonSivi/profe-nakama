"""Every generated document is in Spanish, in every element (creator rule, 2026-10-15).

Usage: pn language.py file.docx|file.pptx ... [--delivered <file>]   rewrite every language mark to Spanish (es-CR)
       pn language.py --check file.docx|file.pptx ...  only report; exits 1 if any other language remains
                                                            or a word that is always replaced is still there

Word: the document defaults (python-docx's base template says en-US, so a document without its own language
mark is proofed as English), styles, runs and the theme font language. PowerPoint: runs, paragraph ends,
default text styles of slides, layouts, masters, charts and the presentation. Only language attributes are
touched; nothing else in the file changes, except the classroom vocabulary of Costa Rica (creator, 2026-11-01):
«póster» is always replaced by «cartel» in the text, and words that may be a regionalism of another country but are
also ordinary words («monos», also the animal) are only reported («REVISAR»), never replaced.

Nothing rewrites the teacher's text (creator, nota 106.3): in a copy of a delivered document, the paragraphs and slides
the teacher wrote or edited (ownership.py: the units outside the plugin's record) keep every byte. --delivered names
the document as the teacher has it, before the change, so the units this change added are told apart from the
teacher's; without it, every unit outside the copy's own record is left as it is. A fresh build has no record: all of
it is rewritten.
The checks (foreign, to_replace) take an optional set of unit hashes: only those units count, and the marks of the
document defaults, styles, layouts and masters are left out (the delivery gate on a change in place, chopper on a
document with a record).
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


def _scoped_nodes(path, scope):
    """Every XML element inside the units (ownership.py) whose hash is in `scope`, each once."""
    import ownership
    seen = set()
    if Path(path).suffix.lower() == ".pptx":
        from pptx import Presentation
        for slide in Presentation(str(path)).slides:
            if ownership.slide_hash(slide) in scope:
                seen.update(slide._element.iter())
        return seen
    from lxml import etree
    with zipfile.ZipFile(path) as z:
        root = etree.fromstring(z.read("word/document.xml"))
    for p in root.iter(ownership.W + "p"):
        if ownership.paragraph_hash(p) in scope:
            seen.update(p.iter())
    return seen


_LANG_ATTRS = {"lang": ("val", "eastAsia", "bidi"), "rPr": ("lang", "altLang"), "endParaRPr": ("lang", "altLang"),
               "defRPr": ("lang", "altLang")}
_WNS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_ANS = "{http://schemas.openxmlformats.org/drawingml/2006/main}"


def _lang_values(el):
    """The language attribute values of a w:lang, a:rPr, a:endParaRPr or a:defRPr element."""
    if el.tag == _WNS + "lang":
        return [el.get(_WNS + a) for a in _LANG_ATTRS["lang"] if el.get(_WNS + a) is not None]
    local = el.tag.rsplit("}", 1)[-1]
    if el.tag.startswith(_ANS) and local in ("rPr", "endParaRPr", "defRPr"):
        return [el.get(a) for a in _LANG_ATTRS[local] if el.get(a) is not None]
    return []


def _matches(path, rx, scope=None):
    out = {}
    if scope is not None:
        for el in _scoped_nodes(path, scope):
            if el.tag in (_WNS + "t", _ANS + "t"):
                for m in rx.finditer(el.text or ""):
                    out[m.group(1).lower()] = out.get(m.group(1).lower(), 0) + 1
        return out
    with zipfile.ZipFile(path) as z:
        for name in z.namelist():
            if name.endswith(".xml"):
                for text in _texts(z.read(name)):
                    for m in rx.finditer(text):
                        out[m.group(1).lower()] = out.get(m.group(1).lower(), 0) + 1
    return out


def to_replace(path, scope=None):
    """{word: count} of words that are always replaced and are still in the text (e.g. «póster»); with `scope`, only
    in those units."""
    return _matches(path, REPLACE, scope)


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


def foreign(path, scope=None):
    """{language: count} of every non-Spanish language mark in the file; with `scope`, only the marks inside those
    units."""
    out = {}
    if scope is not None:
        for el in _scoped_nodes(path, scope):
            for v in _lang_values(el):
                if not v.lower().startswith("es"):
                    out[v] = out.get(v, 0) + 1
        return out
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


def _keep_parts(path, keep):
    """(part names left untouched, {part name: rewritten bytes}) for the teacher's units `keep` (hashes): a deck keeps
    each of the teacher's slides whole; a Word document is rewritten element by element outside them."""
    import ownership
    if Path(path).suffix.lower() == ".pptx":
        from pptx import Presentation
        return {s.part.partname.lstrip("/") for s in Presentation(str(path)).slides
                if ownership.slide_hash(s) in keep}, {}
    from lxml import etree
    with zipfile.ZipFile(path) as z:
        root = etree.fromstring(z.read("word/document.xml"))
    skip = set()
    for p in root.iter(ownership.W + "p"):
        if ownership.paragraph_hash(p) in keep:
            skip.update(p.iter())
    for el in root.iter():
        if el in skip:
            continue
        if el.tag == _WNS + "lang":
            for a in _LANG_ATTRS["lang"]:
                if el.get(_WNS + a) is not None:
                    el.set(_WNS + a, LANG)
        elif el.tag in (_WNS + "t", _ANS + "t") and el.text:
            el.text = REPLACE.sub(_cartel, el.text)
        elif el.tag.startswith(_ANS) and el.tag.rsplit("}", 1)[-1] in ("rPr", "endParaRPr", "defRPr"):
            for a in ("lang", "altLang"):
                if el.get(a) is not None:
                    el.set(a, LANG)
    return set(), {"word/document.xml": etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)}


def spanish(path, delivered=None):
    """Rewrite every language mark of a .docx/.pptx in place to Spanish, except inside the teacher's units
    (ownership.protected; `delivered`: the document as the teacher has it, before the change)."""
    import ownership
    path = Path(path)
    keep = ownership.protected(path, delivered)
    untouched, rewritten = _keep_parts(path, keep) if keep else (set(), {})
    with tempfile.NamedTemporaryFile(delete=False, suffix=path.suffix, dir=path.parent) as tmp:
        tmp_path = Path(tmp.name)
    with zipfile.ZipFile(path) as src, zipfile.ZipFile(tmp_path, "w") as dst:
        for item in src.infolist():
            data = src.read(item.filename)
            if item.filename in untouched:
                dst.writestr(item, data)
            elif item.filename in rewritten:
                dst.writestr(item, rewritten[item.filename])
            else:
                dst.writestr(item, _fix(item.filename, data))
    shutil.copymode(str(path), str(tmp_path))   # keep the file's original permissions
    shutil.move(str(tmp_path), str(path))
    return foreign(path, set(ownership.units(path)) - keep) if keep else foreign(path)


if __name__ == "__main__":
    args = sys.argv[1:]
    check = "--check" in args
    delivered = args[args.index("--delivered") + 1] if "--delivered" in args and args.index("--delivered") + 1 < len(args) else None
    files = [a for a in args if a not in ("--check", "--delivered", delivered)]
    bad = False
    for f in files:
        left = foreign(f) if check else spanish(f, delivered)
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
