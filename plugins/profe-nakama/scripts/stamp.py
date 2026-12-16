"""Stamp the plugin version in a generated DOCX or PPTX, and read it back (spec S6).

Every generated document records which profe-nakama version made it and which kind of document it is, as two
custom document properties (docProps/custom.xml): «profe-nakama-version» and «profe-nakama-documento», plus the AI
that made it, «profe-nakama-ia» (claude, codex or gemini; platform.txt at the plugin root). A
document also records the id of its material, «profe-nakama-tema» (`material_id`): `apply` writes it for a document
saved inside a material folder, and the delivery gate (deliver.py) writes it into every document it delivers there, from
the folder's «Nakama.txt» or, when that file is gone, from the job's topic.json; so chopper can relink a folder whose
«Nakama.txt» was lost. The teacher never sees them in
the page; chopper reads them to tell which documents were made with older rules.
A document without them was made before the stamp existed, or outside the plugin: its version is unknown.

Usage: pn stamp.py <file.docx|file.pptx> <documento>     (e.g. antologia, resumen, cuestionario, practica,
                                                               proyecto, examen, planeamiento, presentacion)
       pn stamp.py --read <file> [<file> …]
Only the custom properties part, its relationship and its content type change; every other part keeps its bytes.
The same part also holds the record of what the plugin made (ownership.py), written by deliver.py with write().
"""
import json
import re
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

PLUGIN_JSON = Path(__file__).resolve().parent.parent / ".claude-plugin" / "plugin.json"
CUSTOM = "docProps/custom.xml"
CUSTOM_TYPE = "application/vnd.openxmlformats-officedocument.custom-properties+xml"
CUSTOM_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/custom-properties"
FMTID = "{D5CDD505-2E9C-101B-9397-08002B2CF9AE}"
DECL = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\r\n'
KEYS = {"version": "profe-nakama-version", "documento": "profe-nakama-documento", "tema": "profe-nakama-tema",
        "ia": "profe-nakama-ia"}
# The AI this copy of the plugin is made for (creator, 2026-11-02: each document records the AI that made it).
PLATFORM_FILE = Path(__file__).resolve().parent.parent / "platform.txt"


def plugin_version():
    return json.loads(PLUGIN_JSON.read_text(encoding="utf-8"))["version"]


def platform():
    """«claude», «codex» or «gemini»: the AI this copy of the plugin runs on."""
    try:
        return PLATFORM_FILE.read_text(encoding="utf-8").strip() or "claude"
    except OSError:
        return "claude"


def _props(xml):
    """{name: value} of the string properties in a custom.xml."""
    return {m.group(1): m.group(2) for m in
            re.finditer(r'<property [^>]*name="([^"]+)"[^>]*>\s*<vt:lpwstr>([^<]*)</vt:lpwstr>\s*</property>', xml)}


def _custom_xml(props):
    items = "".join(f'<property fmtid="{FMTID}" pid="{pid}" name="{escape(name, {chr(34): "&quot;"})}">'
                    f"<vt:lpwstr>{escape(value)}</vt:lpwstr></property>"
                    for pid, (name, value) in enumerate(props.items(), start=2))
    return (DECL + '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/custom-properties" '
            'xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes">' + items + "</Properties>")


def read(path):
    """{'version': …, 'documento': …, 'tema': …}; None when the document carries no stamp."""
    props = properties(path)
    return {key: props.get(name) for key, name in KEYS.items()}


def version_key(v):
    """«1.2.0» → (1, 2, 0); «Alfa» and «beta», the runs before the first stable version, come before every number."""
    return {"alfa": (-2,), "beta": (-1,)}.get((v or "").lower()) or tuple(int(x) for x in re.findall(r"\d+", v or ""))


def made_earlier(path):
    """True when the document carries a stamp of a version earlier than this one: its specs (storyboard, slides) were
    saved by that version, so the fields newer rules added may be missing (creator, nota 107.6). A document without a
    stamp is not the plugin's, so False."""
    try:
        made = read(path)["version"]
    except (OSError, zipfile.BadZipFile, KeyError):
        return False
    return bool(made) and version_key(made) < version_key(plugin_version())


def topic_id(path):
    """The topic id of the material folder holding the document (its own folder or an ancestor), or None."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import topic
    for folder in Path(path).resolve().parents:
        link = topic.read_marker(folder)      # «Nakama.txt», or the legacy hidden marker
        if link:
            return link.get("id")
    return None


def material_id(destination, draft=None):
    """The id of the material a document lands in: that of the «Nakama.txt» (or old marker) of the folder holding
    `destination`; else, when the draft lies in a job's hidden folder and `destination` lies inside that job's
    material folder, the id of the job's topic.json (the «Nakama.txt» was deleted halfway through a session). None
    outside a material (a scratch folder, a tool): a document is never given an id its folder does not have."""
    found = topic_id(destination)
    found = found if isinstance(found, str) and found else None   # a hand-edited id that is not text is no id
    if found or draft is None:
        return found
    try:
        here = str(Path(__file__).resolve().parent)
        if here not in sys.path:
            sys.path.insert(0, here)
        import job_paths
        hidden = job_paths.hidden(Path(draft).parent)
        material = job_paths.material(hidden) if hidden else None
        if material and material.resolve() in Path(destination).resolve().parents:
            found = json.loads((hidden / job_paths.RECORD).read_text(encoding="utf-8")).get("id")
            return found if isinstance(found, str) and found else None
    except (OSError, ValueError, AttributeError):
        pass   # the id never stops a delivery
    return None


def properties(path):
    """{name: value} of every string custom property of the document (the stamp and anything else written there)."""
    with zipfile.ZipFile(path) as z:
        return _props(z.read(CUSTOM).decode("utf-8")) if CUSTOM in z.namelist() else {}


def write(path, values, drop=lambda name: False):
    """Set the custom properties in `values`, remove those whose name `drop` accepts, and keep every other one."""
    path = Path(path)
    with zipfile.ZipFile(path) as z:
        infos = z.infolist()
        data = {i.filename: z.read(i.filename) for i in infos}
    props = _props(data[CUSTOM].decode("utf-8")) if CUSTOM in data else {}
    props = {name: value for name, value in props.items() if not drop(name)}
    props.update(values)
    new_custom = _custom_xml(props).encode("utf-8")

    types = data["[Content_Types].xml"].decode("utf-8")
    if 'PartName="/docProps/custom.xml"' not in types:
        types = types.replace("</Types>", f'<Override PartName="/docProps/custom.xml" ContentType="{CUSTOM_TYPE}"/></Types>')
    rels = data["_rels/.rels"].decode("utf-8")
    if CUSTOM_REL not in rels:
        ids = {int(n) for n in re.findall(r'Id="rId(\d+)"', rels)}
        rid = f"rId{max(ids, default=0) + 1}"
        rels = rels.replace("</Relationships>",
                            f'<Relationship Id="{rid}" Type="{CUSTOM_REL}" Target="docProps/custom.xml"/></Relationships>')

    replaced = {"[Content_Types].xml": types.encode("utf-8"), "_rels/.rels": rels.encode("utf-8"), CUSTOM: new_custom}
    tmp = Path(tempfile.mkstemp(suffix=path.suffix, dir=path.parent)[1])
    try:
        with zipfile.ZipFile(tmp, "w") as out:
            for info in infos:
                out.writestr(info, replaced.get(info.filename, data[info.filename]))
            if CUSTOM not in data:
                out.writestr(zipfile.ZipInfo(CUSTOM, infos[0].date_time), new_custom, zipfile.ZIP_DEFLATED)
        shutil.move(str(tmp), str(path))
    finally:
        tmp.unlink(missing_ok=True)


def apply(path, document_kind):
    """Write (or update) the stamp, keeping any other custom property the document already has."""
    values = {KEYS["version"]: plugin_version(), KEYS["documento"]: document_kind, KEYS["ia"]: platform()}
    found = material_id(path)
    if found:
        values[KEYS["tema"]] = found
    write(path, values)


def main(argv):
    if argv[:1] == ["--read"] and len(argv) > 1:
        for f in argv[1:]:
            s = read(f)
            print(f"{f}: " + (f"versión {s['version']}, documento {s['documento']}, IA {s['ia'] or 'sin marca'}"
                              if s["version"] else "versión desconocida"))
        return 0
    if len(argv) == 2:
        apply(argv[0], argv[1])
        return 0
    print(__doc__.split("\n\n")[2])
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
