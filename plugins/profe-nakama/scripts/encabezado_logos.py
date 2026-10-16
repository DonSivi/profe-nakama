"""Institutional header with the two logos only (creator, 2026-10-16).

Usage: python3 encabezado_logos.py file.docx ...   (in place; templates and finished documents alike)

Removes the school/teacher text box («Rectángulo 3», DrawingML with its VML fallback) and aligns the MEP and
government logo to the left margin and the school crest to the right margin, whatever the page orientation.
Nothing else in the file changes.
"""
import re
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

TEXT_BOX = "Rectángulo 3"
MEP_LOGO = "Imagen 1122872014"
CREST = "Imagen 253773955"


def _remove_text_box(xml):
    """Drop the outermost run that holds the text box (its mc:AlternateContent carries both renderings).
    Parsed as XML: the text box contains runs of its own, so pattern matching could cut it in half."""
    from lxml import etree
    W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    WP = "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
    root = etree.fromstring(xml.encode("utf-8"))
    for pr in root.iter(f"{{{WP}}}docPr"):
        if pr.get("name") == TEXT_BOX:
            runs = [a for a in pr.iterancestors(f"{{{W}}}r")]
            outer = runs[-1] if runs else None
            if outer is not None and outer.getparent() is not None:
                outer.getparent().remove(outer)
            break
    head = xml[:xml.index("?>") + 2] if xml.startswith("<?xml") else ""
    body = etree.tostring(root, encoding="unicode")
    return (head + "\n" + body) if head else body


def _align(xml, name, side):
    """Set the horizontal position of the anchored picture `name` to the left or right margin."""
    def fix(m):
        anchor = m.group(0)
        if f'name="{name}"' not in anchor:
            return anchor
        return re.sub(r"<wp:positionH\b[^>]*>.*?</wp:positionH>",
                      f'<wp:positionH relativeFrom="margin"><wp:align>{side}</wp:align></wp:positionH>', anchor, 1, re.S)
    return re.sub(r"<wp:anchor\b.*?</wp:anchor>", fix, xml, flags=re.S)


def logos_only(path):
    path = Path(path)
    with tempfile.NamedTemporaryFile(delete=False, suffix=path.suffix, dir=path.parent) as tmp:
        tmp_path = Path(tmp.name)
    changed = 0
    with zipfile.ZipFile(path) as src, zipfile.ZipFile(tmp_path, "w") as dst:
        for item in src.infolist():
            data = src.read(item.filename)
            if re.match(r"word/header\d+\.xml$", item.filename):
                xml = data.decode("utf-8")
                new = _align(_align(_remove_text_box(xml), MEP_LOGO, "left"), CREST, "right")
                if new != xml:
                    changed += 1
                    data = new.encode("utf-8")
            dst.writestr(item, data)
    shutil.copymode(str(path), str(tmp_path))   # keep the file's original permissions
    shutil.move(str(tmp_path), str(path))
    return changed


if __name__ == "__main__":
    for f in sys.argv[1:]:
        if Path(f).name.startswith("~$"):
            continue   # Word's lock file of an open document, not a document
        print(f"{f}: {logos_only(f)} encabezado(s) ajustado(s)")
