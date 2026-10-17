"""Every generated document is in Spanish, in every element (creator rule, 2026-10-15).

Usage: python3 language.py file.docx|file.pptx ...          rewrite every language mark to Spanish (es-CR)
       python3 language.py --check file.docx|file.pptx ...  only report; exits 1 if any other language remains

Word: the document defaults (python-docx's base template says en-US, so a document without its own language
mark is proofed as English), styles, runs and the theme font language. PowerPoint: runs, paragraph ends,
default text styles of slides, layouts, masters, charts and the presentation. Only language attributes are
touched; nothing else in the file changes.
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


def _fix(name, data):
    if not name.endswith(".xml"):
        return data
    data = _W_LANG.sub(lambda m: m.group(1) + LANG.encode() + m.group(3), data)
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
        if left:
            bad = True
            print(f"FALLA {f}: idiomas que no son español: {left}")
        else:
            print(f"OK {f}: todo en español")
    sys.exit(1 if bad else 0)
