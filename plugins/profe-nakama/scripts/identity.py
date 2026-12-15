"""The identity of each material: who it was made for (grupo 9, part 1; creator L268-L271).

Until now nothing recorded which teacher, school and crest a material was made for: the AI copied the profile into every
spec, a material opened on another computer took that computer's profile, and a change of name in the middle of a
material was an edit the AI made by hand. Now the program writes it:

- `identity.json` in the topic's hidden folder holds the teacher, the school, the crest (`pavas`, a copy of the image
  as `identity-crest.png`, or none), the answers the teacher gave, the documents still to change and where each
  delivered document's crest was last put. It travels in «Nakama.txt» with the rest of the hidden folder; no separate
  profile travels.
- The generators take the three values from it (`applied`), and only outside a job from the spec.
- `check` says what to ask next when a computer's profile differs from the material's; every question is a fixed text
  (below) with its answers, and a verb that decides runs only with the teacher's answer to its question (the guard).
- `change` moves the identity in every delivered document, as a program: it changes the crest of every header the
  plugin wrote (header.replace_crest) and the text only where the plugin wrote it, delivers each document through
  deliver.py --replace (backup, ownership record and stamp as in every change in place), skips what is open in Word
  and names what does not fit or carries a crest the teacher put.

Usage:
  pn identity.py check --material <folder>               what to ask next (JSON): ok, no-record, ask, retry
  pn identity.py start --material <folder> --answer Sí   write the record from the profile (new material)
  pn identity.py adopt --material <folder> [--choose "<teacher> — <school>"] [--answer <that option>]
                                                         write the record of an old job from its delivered documents
  pn identity.py install --material <folder> --answer Sí the profile of this computer, from the record
  pn identity.py change --material <folder> --answer <option> [--only school|crest|documents]
  pn identity.py keep --material <folder> --answer <option> [--kind kept|same|school|crest|mid|documents]
  pn identity.py unlock --material <folder> --document <path> --answer Sí    change a document with an old lock
  pn identity.py retry --material <folder>               change again the documents that were open in Word
  pn identity.py dismiss --material <folder> --document <path> --answer "No, así está bien"
                                                         the teacher says a document the change skipped is fine as it is
  pn identity.py change --material <folder> --only <document> --force
                                                         change a skipped document anyway (only after the teacher's
                                                         forcing answer and its saved line: idtext, idcrestown, idfit)
Every command prints one JSON line and ends with 0; otherwise it prints why nothing changed and ends with 2.
"""
import hashlib
import io
import json
import os
import re
import shutil
import sys
import time
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

FILE = "identity.json"
CREST_FILE = "identity-crest.png"
PAVAS = "pavas"
CREST_BOX = (450, 420)   # the header's crest box (0.75 x 0.70 in) at 600 dpi

# ---------------------------------------------------------------------------------------------- the fixed questions
# Every question is this text, with its names filled in; the guard accepts a verb only after the teacher answered
# exactly one of them (guard_plugin.identity_consent_refusal reads FIXED).
YES, NO = "Sí", "No"
Q_START = "Los documentos van a llevar el nombre «{docente}» y el colegio «{colegio}». ¿Están bien?"
Q_NO_PROFILE = "¿Usted es {docente} de {colegio}?"
Q_OTHER = ("Este material tiene el nombre y el escudo de «{docente}», y su perfil dice «{perfil}». ¿Los cambia por los "
           "suyos en todos los documentos?")
ANS_CHANGE = "Sí, cambiarlos por los míos"
ANS_KEEP = "No, dejar «{docente}»"
ANS_SAME = "Soy la misma persona"
Q_SCHOOL = "Este material se hizo para {a} y su perfil dice {b}. ¿Con cuál colegio sigue este material?"
Q_CREST = "El escudo de este material es distinto al de su perfil. ¿Cuál deja?"
ANS_CREST_MATERIAL, ANS_CREST_PROFILE = "El del material", "El de mi perfil"
Q_MID = "¿Lo cambio en todos los documentos del material?"
Q_OLD = "Los documentos de este material no dicen lo mismo: {lista}. ¿Con cuál sigue el material?"
Q_DIFF = "Estos documentos no llevan el nombre y el escudo del material: {lista}. ¿Los dejo como el material?"
# What the program says about a document it could not change (one text per reason; luffy shows them as printed).
Q_REMIND = {
    "texto": ("Le recuerdo que {tipo} «{documento}» todavía tiene {campo} «{viejo}», mientras que el resto del material "
              "ya dice «{nuevo}». No puedo cambiarlo porque en ese lugar hay un texto escrito a mano, y profe-nakama "
              "nunca borra lo que escribe una persona. ¿Desea corregir ese renglón en Word?"),
    "crest": ("Le recuerdo que «{documento}» tiene un escudo distinto al del resto del material. No puedo cambiarlo "
              "porque ese escudo se colocó a mano, y profe-nakama nunca borra lo que coloca una persona. ¿Desea "
              "cambiarlo en Word?"),
    "no cabe": ("Le recuerdo que «{documento}» todavía dice «{viejo}», mientras que el resto del material ya dice "
                "«{nuevo}». No puedo cambiarlo porque ese documento se hizo con una versión anterior de profe-nakama y "
                "hoy no pasa sus controles. ¿Desea que lo revisemos para ponerlo al día?"),
}
ANS_FIX_NOW, ANS_LATER, ANS_NO_NEED = "Sí, lo corrijo ahora", "Sí, pero más adelante", "No, así está bien"
# The control the teacher forces (forced.py, way-outs.md) to have each reason changed anyway.
FORCE_CONTROLS = {"texto": "idtext", "crest": "idcrestown", "no cabe": "idfit"}
KIND_WORDS = {"antologia": "la Antología", "resumen": "el resumen", "cuestionario": "el cuestionario",
              "practica": "la práctica", "proyecto": "el proyecto", "examen": "el examen",
              "planeamiento": "el plan de práctica pedagógica"}
Q_STALE = ("El documento «{documento}» tiene un candado de Word antiguo, de cuando se cerró mal. ¿Lo cambio de todos "
           "modos?")

# verb -> [(question, [accepted answers], required --only, required --kind)]. «{a}» and «{b}» are the two schools of
# Q_SCHOOL; «{lista}» one of the options of Q_OLD. None: the flag must be absent.
FIXED = {
    "start": [(Q_START, [YES], None, None)],
    "install": [(Q_NO_PROFILE, [YES], None, None)],
    "change": [(Q_OTHER, [ANS_CHANGE], None, None), (Q_MID, [YES], None, None),
               (Q_SCHOOL, ["{b}"], "school", None), (Q_CREST, [ANS_CREST_PROFILE], "crest", None),
               (Q_DIFF, [YES], "documents", None)],
    "keep": [(Q_OTHER, [ANS_KEEP, ANS_SAME], None, "any"), (Q_MID, [NO], None, "mid"),
             (Q_SCHOOL, ["{a}"], None, "any"), (Q_CREST, [ANS_CREST_MATERIAL], None, "any"),
             (Q_DIFF, [NO], None, "documents")],
    "adopt": [(Q_OLD, ["{lista}"], None, None)],
    "unlock": [(Q_STALE, [YES], None, None)],
    "dismiss": [(q, [ANS_NO_NEED], None, None) for q in Q_REMIND.values()],
}
FLAGS = {"check": {"--material"}, "retry": {"--material"}, "start": {"--material", "--answer"},
         "install": {"--material", "--answer"}, "change": {"--material", "--answer", "--only"},
         "keep": {"--material", "--answer", "--kind"}, "adopt": {"--material", "--choose", "--answer"},
         "unlock": {"--material", "--answer", "--document"}, "dismiss": {"--material", "--answer", "--document"}}
KINDS = {"antología": "antologia", "resumen": "resumen", "cuestionarios": "cuestionario", "practicas": "practica",
         "proyecto": "proyecto", "examen": "examen", "planeamiento": "planeamiento"}


# ---------------------------------------------------------------------------------------------- small helpers
def _key(text):
    """Comparison form: accents, capitals and spacing do not matter (preferences._key)."""
    import preferences
    return preferences._key(text)


def _name_hash(name):
    """What the record keeps of an earlier teacher: a hash, never the name (a person's name is not stored twice)."""
    return _sha(_key(name).encode("utf-8"))


def same_person(a, b):
    return bool(_key(a)) and _key(a) == _key(b)


def same_school(a, b):
    """The CTP de Pavas however it is written, or equal names without accents, capitals or extra spaces."""
    import header
    if header.is_ctp_pavas(a) and header.is_ctp_pavas(b):
        return True
    return bool(_key(a)) and _key(a) == _key(b)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _write(path, text):
    path = Path(path)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        tmp.write_text(text, encoding="utf-8")
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            tmp.unlink()


def _home():
    import topic
    return topic.home()


def _hidden(material):
    import nakama
    hidden = nakama.hidden_of(Path(material))
    if not hidden:
        # invariant: luffy runs it inside a linked material; an unlinked folder changes nothing and refuses no document
        sys.exit(f"La carpeta no está vinculada a un material de profe-nakama: {material}")
    return Path(hidden)


def _save_nakama(material):
    """«Nakama.txt» carries the record: written again after every change of it."""
    import nakama
    try:
        nakama.save(Path(material))
    except OSError:
        pass   # the next Stop hook writes it again


# ---------------------------------------------------------------------------------------------- the profile
def profile_path():
    return _home() / "preferences" / "profile.json"


def _crest_file(value):
    if not value:
        return None
    path = Path(str(value)).expanduser()
    if path.is_file():
        return path
    near = profile_path().parent / path.name     # the folder moved: the same name in this computer's preferences
    return near if near.is_file() else None


def read_profile():
    """{'docente', 'colegio', 'crest', 'forzado', 'raw'} of the teacher's profile, or None when it is missing, unreadable
    or has no teacher or no school (a profile like that is no profile). 'forzado': the names the teacher forced past
    their cap (name_fit.py), by field, each only while it is exactly the profile's value."""
    try:
        data = json.loads(profile_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    docente, colegio = data.get("docente"), data.get("colegio")
    if not (isinstance(docente, str) and docente.strip() and isinstance(colegio, str) and colegio.strip()):
        return None
    forced = data.get("forzado") if isinstance(data.get("forzado"), dict) else {}
    values = {"docente": docente.strip(), "colegio": colegio.strip()}
    # a forced value counts only while the profile still holds exactly that value: changing the name clears it
    forced = {f: v for f, v in forced.items() if f in values and v == values[f]}
    return {"docente": values["docente"], "colegio": values["colegio"], "crest": _crest_file(data.get("escudo")),
            "forzado": forced, "raw": data}


def normalized_png(source):
    """The crest as a PNG at the header's size (bytes). An EMF, a WMF or anything the program cannot read as a picture is
    refused with its way out."""
    from PIL import Image
    try:
        data = source if isinstance(source, bytes) else Path(source).read_bytes()
        with Image.open(io.BytesIO(data)) as image:
            if image.format in ("WMF", "EMF"):
                # invariant: caught right below: a picture the program cannot use is refused with the row idcrest
                raise ValueError(image.format)
            image.load()
            picture = image.convert("RGBA")
    except Exception:
        # way-out: idcrest
        sys.exit("El escudo debe ser una imagen PNG o JPG: este archivo no se puede usar. Pídale a la persona docente "
                 "el escudo en PNG o JPG (no EMF ni WMF) y guárdelo de nuevo en el perfil.")
    picture.thumbnail(CREST_BOX)
    out = io.BytesIO()
    picture.save(out, format="PNG")
    return out.getvalue()


def _profile_crest_id(profile):
    """What identifies the crest the profile wants: None (none, or Pavas' own), or the hash of its normalized image."""
    import header
    if header.is_ctp_pavas(profile["colegio"]) or not profile["crest"]:
        return None
    return _sha(normalized_png(profile["crest"]))


def profile_hash(profile):
    """A hash of the profile that was compared (its names without accents or capitals, school and crest): the record keeps
    this, never the other person's name."""
    text = f"{_key(profile['docente'])}|{_key(profile['colegio'])}|{_profile_crest_id(profile) or ''}"
    return _sha(text.encode("utf-8"))[:16]


# ---------------------------------------------------------------------------------------------- the record
def read_record(hidden):
    try:
        data = json.loads((Path(hidden) / FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) and data.get("docente") and data.get("colegio") else None


def write_record(hidden, record):
    _write(Path(hidden) / FILE, json.dumps(record, ensure_ascii=False, indent=2))


def record_of(material):
    return read_record(_hidden(material))


def _forced_for(docente, colegio, *sources):
    """{field: value} of the names over their cap that one of the `sources` («forzado» dicts) forced exactly."""
    import name_fit
    out = {}
    for field, value in (("docente", docente), ("colegio", colegio)):
        if name_fit.over(field, value) and any(name_fit.is_forced(s, field, value) for s in sources):
            out[field] = value
    return out


def _new_record(hidden, docente, colegio, crest_png, forzado=None):
    """The record for a teacher, a school and a crest image (bytes) or none; writes the crest copy. `forzado`: the
    names the teacher forced past their cap, by field (the generators honour exactly those values)."""
    import header
    hidden = Path(hidden)
    if header.is_ctp_pavas(colegio) or not crest_png:
        kind, digest = (PAVAS if header.is_ctp_pavas(colegio) else None), None
    else:
        (hidden / CREST_FILE).write_bytes(crest_png)
        kind, digest = CREST_FILE, _sha(crest_png)
    record = {"docente": docente, "colegio": colegio, "escudo": kind, "escudo_sha256": digest, "answers": [],
              "pending": [], "previous": [], "crests_seen": [], "documents": {}}
    if forzado:
        record["forzado"] = dict(forzado)
    return record


def start(material):
    """The record of a new material, from the teacher's profile (after «¿Están bien?»)."""
    hidden = _hidden(material)
    profile = read_profile()
    if not profile:
        # way-out: key
        sys.exit("Falta el perfil de la persona docente («colegio» o «docente»): se pregunta al iniciar el trabajo.")
    import name_fit
    name_fit.require(profile["docente"], profile["colegio"], profile["forzado"])   # one line each, or forced
    png = normalized_png(profile["crest"]) if profile["crest"] else None
    record = _new_record(hidden, profile["docente"], profile["colegio"], png,
                         _forced_for(profile["docente"], profile["colegio"], profile["forzado"]))
    write_record(hidden, record)
    _save_nakama(material)
    return record


def expected_crest(record, hidden):
    """The hash of the crest picture a header carries when it has the record's crest, or None for no crest."""
    import header
    if record.get("escudo") == PAVAS:
        return header.bundled_crest_hash()
    if record.get("escudo") == CREST_FILE:
        return record.get("escudo_sha256")
    return None


def crest_path(record, hidden):
    """The image to give set_crest for this record (None for Pavas, whose crest ships with the plugin, or no crest)."""
    return Path(hidden) / CREST_FILE if record.get("escudo") == CREST_FILE else None


def install(material):
    """The profile of this computer, from the record (the teacher answered «Sí» to «¿Usted es …?»): never an
    «avisar_fallos» (luffy asks it, as for any new profile)."""
    hidden = _hidden(material)
    record = read_record(hidden)
    if not record:
        # invariant: luffy runs it only after check found a record
        sys.exit("Este material no tiene registro de identidad.")
    preferences = profile_path().parent
    preferences.mkdir(parents=True, exist_ok=True)
    crest = None
    if record.get("escudo") == CREST_FILE and (hidden / CREST_FILE).is_file():
        crest = preferences / "crest.png"
        shutil.copyfile(hidden / CREST_FILE, crest)
    data = {"docente": record["docente"], "colegio": record["colegio"], "escudo": str(crest) if crest else None}
    if record.get("forzado"):
        data["forzado"] = dict(record["forzado"])
    _write(profile_path(), json.dumps(data, ensure_ascii=False, indent=2))
    return read_profile()


# ---------------------------------------------------------------------------------------------- the documents
def delivered(material):
    """The delivered Word documents of a material folder (the catalog's), in order, never a lock file."""
    import catalog
    material = Path(material)
    out = []
    for path in sorted(material.rglob("*.docx")):
        if path.name.startswith("~$"):
            continue
        rel = catalog.nfc(path.relative_to(material).as_posix())
        if any(p.fullmatch(rel) for p in catalog.CATALOG):
            out.append(path)
    return out


def _kind(material, path):
    import catalog
    return KINDS.get(catalog.nfc(Path(path).relative_to(material).parts[0]))


def _rel(material, path):
    return Path(path).relative_to(material).as_posix()


def _own_headers(doc):
    import header
    return [s.header for s in doc.sections if not s.header.is_linked_to_previous and header.has_logos(s.header)]


def _crests(doc):
    import header
    return [header.crest_hash(h) for h in _own_headers(doc)]


def _first_paragraphs(doc, limit):
    body = doc.element.body
    from docx.text.paragraph import Paragraph
    from docx.oxml.ns import qn
    out = []
    for child in body.iterchildren(qn("w:p")):
        out.append(Paragraph(child, doc))
        if len(out) >= limit:
            break
    return out


def _cells(doc):
    for table in doc.tables:
        for row in table.rows:
            seen = set()
            for cell in row.cells:
                if id(cell._tc) in seen:
                    continue
                seen.add(id(cell._tc))
                yield from cell.paragraphs


def _fields(doc, kind):
    """[(field, paragraph, prefix, run or None)] of the places the plugin writes the teacher and the school in a
    document: the Antología's cover run, the exam's school paragraph and «Docente:» cells, the plan's two fields."""
    out = []
    if kind == "antologia":
        for p in _first_paragraphs(doc, 15):
            for run in p.runs:
                if run.text.startswith("Docente: "):
                    out.append(("docente", p, "Docente: ", run))
    elif kind == "examen":
        first = next((p for p in _first_paragraphs(doc, 6) if p.text.strip()), None)
        if first is not None:
            out.append(("colegio", first, "", None))
        if doc.tables:
            for row in doc.tables[0].rows[:1]:
                for cell in row.cells:
                    for p in cell.paragraphs:
                        if p.text.startswith("Docente: "):
                            out.append(("docente", p, "Docente: ", None))
    elif kind == "planeamiento":
        # the teacher's label is on its own line since grupo 9 (the name below it); plans made before have it inline
        for p in _cells(doc):
            for field, prefixes in (("colegio", ("Centro educativo: ",)), ("docente", PLAN_PREFIXES)):
                prefix = next((x for x in prefixes if p.text.startswith(x)), None)
                if prefix:
                    out.append((field, p, prefix, None))
    return out


PLAN_LABEL = "Nombre de la persona docente:"
PLAN_PREFIXES = (PLAN_LABEL + "\n", PLAN_LABEL + " ")   # the new layout, then the one of earlier plans


def _plan_layout(entry):
    """The entry of a plan's teacher field in the new layout (the label on its own line): a plan of the old layout, its
    label run «Nombre…: » and the name after it, gets a break run after the label (the plugin's own field; a break
    counts as a space for the ownership record, so the unit does not change). Anything else is left as it is."""
    import copy
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    field, p, prefix, run = entry
    if field != "docente" or prefix != PLAN_LABEL + " ":
        return entry
    label = next((r for r in p.runs if r.text == prefix), None)
    if label is None:
        return entry
    label.text = PLAN_LABEL
    br = copy.deepcopy(label._r)
    for t in br.findall(qn("w:t")):
        br.remove(t)
    br.append(OxmlElement("w:br"))
    label._r.addnext(br)
    return (field, p, PLAN_LABEL + "\n", None)


def _size_entry(kind, entry, text):
    """The 1 pt reduction of a name that does not fit one line at the normal size (name_fit.py), set or removed in the
    runs that hold it, without touching the text (the exam: the whole line, label included; the plan: the name run)."""
    from docx.shared import Pt
    import name_fit
    field, p, prefix, run = entry
    reduced = name_fit.reduced_pt(kind, field, text)
    if kind == "examen" and field == "colegio":
        import exam_docx
        size, targets = Pt(reduced or exam_docx.SCHOOL_PT), p.runs
    elif kind == "examen" and field == "docente":
        size, targets = (Pt(reduced) if reduced else None), p.runs
    elif kind == "planeamiento" and field == "docente":
        import teaching_plan_docx
        size, pos, targets = Pt(reduced or teaching_plan_docx.LABEL), 0, []
        for r in p.runs:
            if pos >= len(prefix):
                targets.append(r)
            pos += len(r.text)
    else:
        return
    for r in targets:
        r.font.size = size


def _value(entry):
    field, p, prefix, run = entry
    text = run.text if run is not None else p.text
    return text[len(prefix):].strip()


def _set_value(entry, new):
    """Write `new` after the prefix of a paragraph (or the one run that holds it), keeping the first value run's
    format."""
    field, p, prefix, run = entry
    if run is not None:
        run.text = prefix + new
        return
    runs = p.runs
    pos, placed = 0, False
    for r in runs:
        end = pos + len(r.text)
        if end <= len(prefix):
            pos = end
            continue
        if not placed:
            r.text = r.text[:max(len(prefix) - pos, 0)] + new
            placed = True
        else:
            r.text = ""
        pos = end
    if not placed:
        p.add_run(new)


def document_identity(path, kind):
    """{'docente', 'colegio', 'crest'} of what a delivered document carries: the texts the plugin wrote (None when the
    kind writes none) and the first crest picture hash of its own headers (None: no crest)."""
    from docx import Document
    doc = Document(str(path))
    found = {"docente": None, "colegio": None}
    for entry in _fields(doc, kind):
        found[entry[0]] = found[entry[0]] or _value(entry)
    crests = _crests(doc)
    found["crest"] = crests[0] if crests else None
    found["crests"] = crests
    return found


def _doc_crest_blob(path):
    from docx import Document
    from docx.oxml.ns import qn
    import header
    doc = Document(str(path))
    for h in _own_headers(doc):
        pr = header._crest_docpr(h)
        if pr is not None:
            blip = pr.getparent().find(".//" + qn("a:blip"))
            part = h.part.related_parts.get(blip.get(qn("r:embed")))
            if part is not None:
                return part.blob
    return None


def read_documents(material):
    """What the delivered documents say (old jobs without a record): (docentes, colegios, pairs, crest) with the
    teachers and schools found (distinct), the (teacher, school) pairs of the documents that have both, and the
    first crest image blob (or 'pavas')."""
    import header
    docentes, colegios, pairs, crest = [], [], [], None
    for path in delivered(material):
        try:
            found = document_identity(path, _kind(material, path))
        except Exception:
            continue
        d, c = found["docente"], found["colegio"]
        if d and not any(same_person(d, x) for x in docentes):
            docentes.append(d)
        if c and not any(same_school(c, x) for x in colegios):
            colegios.append(c)
        if d and c and not any(same_person(d, p[0]) and same_school(c, p[1]) for p in pairs):
            pairs.append((d, c))
        if crest is None and found["crest"]:
            crest = PAVAS if found["crest"] == header.bundled_crest_hash() else _doc_crest_blob(path)
    return docentes, colegios, pairs, crest


def _old_options(docentes, colegios, pairs):
    """The distinct (teacher, school) options of documents that disagree, or [] when they agree."""
    if len(docentes) <= 1 and len(colegios) <= 1:
        return []
    if len(docentes) > 1 and len(colegios) <= 1:
        return [(d, colegios[0] if colegios else "") for d in docentes]
    if len(colegios) > 1 and len(docentes) <= 1:
        return [(docentes[0] if docentes else "", c) for c in colegios]
    return pairs or [(d, c) for d in docentes for c in colegios]


def _label(pair):
    return f"{pair[0]} — {pair[1]}"


def adopt(material, choose=None):
    """The record of a job made before records, from what its documents say and, without documents, from the profile.
    Documents that disagree need `choose` («<teacher> — <school>», the option the teacher gave)."""
    hidden = _hidden(material)
    docentes, colegios, pairs, crest = read_documents(material)
    options = _old_options(docentes, colegios, pairs)
    profile = read_profile()
    if options:
        pick = next((o for o in options if choose and _key(_label(o)) == _key(choose)), None)
        if not pick:
            # invariant: luffy asks the fixed question of check first and passes the option the teacher chose
            sys.exit("Los documentos dicen cosas distintas: falta la opción que eligió la persona docente.")
        docente, colegio = pick
    elif docentes or colegios:
        docente = docentes[0] if docentes else (profile or {}).get("docente")
        colegio = colegios[0] if colegios else (profile or {}).get("colegio")
        if not docente or not colegio:
            # way-out: key
            sys.exit("Falta el perfil de la persona docente («colegio» o «docente»): se pregunta al iniciar el trabajo.")
    else:
        # no documents say anything: the profile decides, and only the teacher's answer (start) lets it
        return {"status": "no-record", "documents": False}
    png = None
    if crest not in (None, PAVAS) and not _is_pavas(colegio):
        png = normalized_png(crest)
    record = _new_record(hidden, docente, colegio, png, _forced_for(docente, colegio, (profile or {}).get("forzado")))
    # what the documents carry today is what the plugin put there: it is not «different» from the record
    for path in delivered(material):
        try:
            found = document_identity(path, _kind(material, path))
        except Exception:
            continue
        if found["crests"]:
            record["documents"][_rel(material, path)] = {"crest": found["crests"][0]}
            record["crests_seen"] = sorted(set(record["crests_seen"]) | {c for c in found["crests"] if c})
    write_record(hidden, record)
    _save_nakama(material)
    return record


def _is_pavas(school):
    import header
    return header.is_ctp_pavas(school)


# ---------------------------------------------------------------------------------------------- what to ask
def decide(profile, record):
    """ok, no-profile, other, school or crest: how the computer's profile stands against the material's record."""
    if profile is None:
        return "no-profile"
    mine = profile_hash(profile)
    if any(a.get("profile") == mine for a in record.get("answers", [])):
        return "ok"
    if not same_person(profile["docente"], record["docente"]):
        return "other"
    if not same_school(profile["colegio"], record["colegio"]):
        return "school"
    if _profile_crest_id(profile) != (None if _is_pavas(record["colegio"]) else record.get("escudo_sha256")):
        return "crest"
    return "ok"


def _differing(material, record, hidden):
    """The delivered documents that carry an identity the plugin wrote earlier (the record's old teacher, school or
    crest: a document the teacher undid), never one with a crest or a name the teacher put."""
    expected = expected_crest(record, hidden)
    seen = set(record.get("crests_seen", [])) | {c["crest"] for c in record.get("previous", []) if c.get("crest")}
    import header
    seen.add(header.bundled_crest_hash())
    old_names = {p["docente_hash"] for p in record.get("previous", []) if p.get("docente_hash")}
    old_schools = [p["colegio"] for p in record.get("previous", [])]
    kept = {}
    for a in record.get("answers", []):
        if a.get("kind") == "documents":
            kept.update(a.get("docs", {}))
    pending = {p["path"] for p in record.get("pending", [])}
    out = []
    for path in delivered(material):
        rel = _rel(material, path)
        if kept.get(rel) == _sha(path.read_bytes()) or rel in pending:
            continue   # a document waiting to be changed is the retry's, not a question
        try:
            found = document_identity(path, _kind(material, path))
        except Exception:
            continue
        mine = record.get("documents", {}).get(rel, {}).get("crest")
        stale_crest = any(c != expected and c != mine and (c in seen or c is None and any(
            p.get("crest") is None for p in record.get("previous", []))) for c in found["crests"])
        stale_text = (found["docente"] and _key(found["docente"]) != _key(record["docente"])
                      and _name_hash(found["docente"]) in old_names) or \
                     (found["colegio"] and not same_school(found["colegio"], record["colegio"])
                      and any(same_school(found["colegio"], s) for s in old_schools))
        if stale_crest or stale_text:
            out.append(rel)
    return out


def _ask(kind, question, options, **more):
    return dict({"status": "ask", "kind": kind, "question": question, "options": options}, **more)


def check(material):
    """What the program needs next, one thing at a time: {'status': 'ok'} when nothing; 'no-record' (the job has none:
    adopt or start it); 'ask' with the fixed question and its options; 'retry' (documents still to change)."""
    hidden = _hidden(material)
    record = read_record(hidden)
    if record is None:
        docentes, colegios, pairs, _ = read_documents(material)
        options = _old_options(docentes, colegios, pairs)
        if options:
            labels = [_label(o) for o in options]
            return _ask("old", Q_OLD.format(lista="; ".join(labels)), labels)
        return {"status": "no-record", "documents": bool(delivered(material))}
    profile = read_profile()
    case = decide(profile, record)
    if case == "no-profile":
        return _ask("profile", Q_NO_PROFILE.format(docente=record["docente"], colegio=record["colegio"]), [YES, NO])
    if case == "other":
        return _ask("other", Q_OTHER.format(docente=record["docente"], perfil=profile["docente"]),
                    [ANS_CHANGE, ANS_KEEP.format(docente=record["docente"]), ANS_SAME])
    if case == "school":
        return _ask("school", Q_SCHOOL.format(a=record["colegio"], b=profile["colegio"]),
                    [record["colegio"], profile["colegio"]])
    if case == "crest":
        return _ask("crest", Q_CREST, [ANS_CREST_MATERIAL, ANS_CREST_PROFILE])
    differing = _differing(material, record, hidden)
    if differing:
        return _ask("diff", Q_DIFF.format(lista=", ".join(f"«{r}»" for r in differing)), [YES, NO], documents=differing)
    if record.get("pending"):
        return {"status": "retry", "pending": record["pending"]}
    reported = _live_reports(material, hidden, record)
    if reported:
        return _remind(material, hidden, record, reported[0])
    import preferences
    lines = preferences.offered(material)
    if lines:
        return _ask("preferences", preferences.question(lines), [preferences.IMPORT_YES, preferences.IMPORT_NO],
                    lines=lines)
    return {"status": "ok"}


def _matches(material, hidden, record, path):
    """Whether a delivered document now says what the material says: its crests are the material's and the plugin's
    fields hold the record's teacher and school (the exam's school may be any of its first lines)."""
    from docx import Document
    doc = Document(str(path))
    kind = _kind(material, path)
    expected = expected_crest(record, hidden)
    if any(c != expected for c in _crests(doc)):
        return False
    for field, p, prefix, run in _fields(doc, kind):
        if kind == "examen" and field == "colegio":
            continue
        same = same_school if field == "colegio" else same_person
        if not same(_value((field, p, prefix, run)), record[field]):
            return False
    if kind == "examen":
        return any(same_school(p.text, record["colegio"]) for p in _first_paragraphs(doc, 6) if p.text.strip())
    return True


def _live_reports(material, hidden, record):
    """The skipped-and-reported documents still waiting: an entry whose file is gone, or whose document now matches the
    record, is dropped."""
    entries = record.get("reported", [])
    live = []
    for e in entries:
        path = Path(material) / e["path"]
        try:
            if path.is_file() and not _matches(material, hidden, record, path):
                live.append(e)
        except Exception:
            live.append(e)   # a document that cannot be read now is compared at the next resume
    if len(live) != len(entries):
        record["reported"] = live
        write_record(hidden, record)
        _save_nakama(material)
    return live


def _old_and_new(material, record, path, reason):
    """The value the document still has (and the field it belongs to) against what the material says."""
    from docx import Document
    doc = Document(str(path))
    kind = _kind(material, path)
    schools = [p["colegio"] for p in record.get("previous", [])]
    if reason == "texto":
        paragraphs = [p.text.strip() for p in _first_paragraphs(doc, 6) if p.text.strip()]
        old = next((t for t in paragraphs if any(same_school(t, s) for s in schools)), paragraphs[0] if paragraphs else "")
        return "colegio", old, record["colegio"]
    found = document_identity(path, kind)
    if found["colegio"] and not same_school(found["colegio"], record["colegio"]):
        return "colegio", found["colegio"], record["colegio"]
    if found["docente"] and not same_person(found["docente"], record["docente"]):
        return "docente", found["docente"], record["docente"]
    return "colegio", (schools[-1] if schools else record["colegio"]), record["colegio"]


FIELD_WORDS = {"colegio": "el colegio", "docente": "la persona docente"}


def _remind(material, hidden, record, entry):
    """The fixed reminder (with its question) of one reported document."""
    path = Path(material) / entry["path"]
    reason = entry["reason"] if entry["reason"] in Q_REMIND else "no cabe"
    try:
        field, old, new = _old_and_new(material, record, path, reason)
    except Exception:
        field, old, new = "colegio", "", record["colegio"]
    question = Q_REMIND[reason].format(tipo=KIND_WORDS.get(_kind(material, path), "el documento"),
                                       documento=entry["path"], campo=FIELD_WORDS[field], viejo=old, nuevo=new)
    return _ask("reported", question, [ANS_FIX_NOW, ANS_LATER, ANS_NO_NEED], document=entry["path"], reason=reason,
                way_out=_way_outs({"reported": [{"path": entry["path"], "reason": reason}]}))


def dismiss(material, rel):
    """The teacher reviewed this document: it is not mentioned again."""
    hidden = _hidden(material)
    record = read_record(hidden)
    record["reported"] = [e for e in record.get("reported", []) if e["path"] != rel]
    write_record(hidden, record)
    _save_nakama(material)
    return record


def keep(material, kind):
    """The teacher chose to leave the material as it is: the answer is remembered for this profile (never asked again
    unless the profile changes)."""
    hidden = _hidden(material)
    record = read_record(hidden)
    profile = read_profile()
    entry = {"kind": kind, "profile": profile_hash(profile) if profile else None}
    if kind == "documents":
        entry["docs"] = {r: _sha((Path(material) / r).read_bytes()) for r in _differing(material, record, hidden)}
    record["answers"] = [a for a in record.get("answers", []) if not (a.get("kind") == kind and a.get("profile") ==
                                                                       entry["profile"] and kind != "documents")] + [entry]
    write_record(hidden, record)
    _save_nakama(material)
    return record


# ---------------------------------------------------------------------------------------------- the generators
def job_of(path):
    """The hidden folder of the job a generator's output belongs to (it holds the record), or None outside a job."""
    here = Path(path).expanduser().resolve().parent
    for folder in [here, *list(here.parents)[:5]]:
        if (folder / FILE).is_file() and (folder / "topic.json").is_file():
            return folder
    return None


def applied(spec, out, inner=None, keys=("colegio", "docente", "escudo")):
    """The spec with the teacher, school and crest of the job's record when `out` belongs to a job; otherwise the spec
    as it is (outside a job the spec decides). `inner`: the spec key holding them (the plan's «datos»)."""
    hidden = job_of(out)
    record = read_record(hidden) if hidden else None
    if not record:
        # outside a job a spec's «forzado» is ignored: only a record (written from the profile by identity.py) forces
        holder = spec.get(inner) if inner else spec
        if isinstance(holder, dict) and "forzado" in holder:
            spec = dict(spec)
            if inner:
                spec[inner] = {k: v for k, v in holder.items() if k != "forzado"}
            else:
                del spec["forzado"]
        return spec
    school, teacher, crest = keys
    spec = dict(spec)
    holder = dict(spec.get(inner) or {}) if inner else spec
    holder[school], holder[teacher] = record["colegio"], record["docente"]
    holder[crest] = str(crest_path(record, hidden)) if crest_path(record, hidden) else None
    # the names the teacher forced past their cap: only the record's (None when it has none), never the spec's
    holder["forzado"] = dict(record["forzado"]) if record.get("forzado") else None
    if inner:
        spec[inner] = holder
    return spec


def school_crest(out, school, crest):
    """(school, crest) for a generator that gets them as options (the questionnaire): the job's record wins."""
    spec = applied({"colegio": school, "escudo": crest}, out, keys=("colegio", "docente", "escudo"))
    return spec.get("colegio"), spec.get("escudo")


# ---------------------------------------------------------------------------------------------- the change routine
def _lock(path):
    """«abierto», «candado antiguo» or None: a Word lock («~$» and the name without its first 1 to 3 characters) or a
    LibreOffice lock beside the document; a lock older than the document is a stale one."""
    import catalog
    path = Path(path)
    mine = catalog.nfc(path.name)
    found = None
    for other in path.parent.iterdir():
        name = catalog.nfc(other.name)
        if name.startswith("~$"):
            rest = name[2:]
            if rest and mine.lower().endswith(rest.lower()) and 1 <= len(mine) - len(rest) <= 3:
                found = other
        elif name.lower() == f".~lock.{mine}#".lower():
            found = other
    if not found:
        return None
    return "candado antiguo" if found.stat().st_mtime < path.stat().st_mtime else "abierto"


def _spec_files(hidden):
    for pattern in ("*.json", "practices/*.json", "project/*.json", "exam/*.json", "plan/*.json"):
        for path in sorted(Path(hidden).glob(pattern)):
            if path.name not in (FILE, "topic.json"):
                yield path


def _bare_name(ref):
    """The file name a reference ends with, whichever separator it was written with."""
    from pathlib import PureWindowsPath
    return PureWindowsPath(ref).name


def _clean_refs(node, may_rename):
    """Rewrite, in place, every file reference of an exam spec (`material_aprobado` entries and every «archivo») to its
    bare name when `may_rename(reference, name)` allows it; True when something changed."""
    changed = False
    if isinstance(node, dict):
        for key, value in list(node.items()):
            if key == "archivo" and isinstance(value, str):
                name = _bare_name(value)
                if name and name != value and may_rename(value, name):
                    node[key], changed = name, True
            elif key == "material_aprobado" and isinstance(value, list):
                names = []
                for entry in value:
                    name = _bare_name(entry) if isinstance(entry, str) else None
                    names.append(name if name and name != entry and may_rename(entry, name) else entry)
                names = [n for i, n in enumerate(names) if not (isinstance(n, str) and n in names[:i])]
                if names != value:
                    node[key], changed = names, True
            elif _clean_refs(value, may_rename):
                changed = True
    elif isinstance(node, list):
        for value in node:
            if _clean_refs(value, may_rename):
                changed = True
    return changed


def clean_specs(hidden):
    """Nothing in a spec names a folder of this computer when Nakama.txt is saved (group 9 part 2a, 13.1): the exam
    spec's file references become the bare file name, and the crest of every spec becomes «identity-crest.png» (or the
    key is removed when the record has no crest). A reference is rewritten only when its name finds the same file the
    reference means: one that exists as written outside the material's approved documents, or whose name is shared, stays
    as written (the exam keeps its approved documents). A spec that does not parse is left untouched."""
    import job_paths
    hidden = Path(hidden)
    record = read_record(hidden)
    found = job_paths.approved(hidden)

    def may_rename(ref, name):
        try:
            exists = Path(ref).is_file()
        except (OSError, ValueError):
            exists = False
        if not exists:
            return True   # another computer's path: the exam reads it by name already
        if found is None:
            return False
        match = job_paths.by_name(name, found.files)
        try:
            return match is not None and match.resolve() == Path(ref).resolve()
        except OSError:
            return False

    for path in _spec_files(hidden):
        try:
            _clean_spec(path, record, hidden, may_rename)
        except (OSError, ValueError, RecursionError):
            continue   # this spec stays as it is; the others are still cleaned


def _clean_spec(path, record, hidden, may_rename):
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        return
    changed = False
    exam = path.parent.name == "exam" or (path.parent == Path(hidden) and ("partes" in data or "material_aprobado" in data))
    if exam:   # the exam's spec, never a practice's or the project's
        changed = _clean_refs(data, may_rename)
    if record:
        for holder in (data, data.get("datos")):
            if isinstance(holder, dict) and isinstance(holder.get("escudo"), str):
                if crest_path(record, hidden) and (hidden / CREST_FILE).is_file():
                    if holder["escudo"] != CREST_FILE:
                        holder["escudo"], changed = CREST_FILE, True
                else:
                    del holder["escudo"]
                    changed = True
    if changed:
        # Cleaning is not the teacher's work: the spec keeps its time, so a job older than the Nakama.txt saved on
        # another computer never overwrites it (nakama.save's «newer» check reads these times).
        stat = path.stat()
        _write(path, json.dumps(data, ensure_ascii=False, indent=1))
        os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns))


def _update_specs(hidden, record, old=None):
    """The teacher, school and crest in the specs and the tracker's identity lines follow the record."""
    crest = str(crest_path(record, hidden)) if crest_path(record, hidden) else None
    for path in _spec_files(hidden):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(data, dict):
            continue
        changed = False
        for holder, keys in ((data, ("colegio", "docente", "escudo")), (data.get("datos"), ("centro", "docente", "escudo"))):
            if not isinstance(holder, dict):
                continue
            for key, value in zip(keys, (record["colegio"], record["docente"], crest)):
                if key in holder and holder[key] != value:
                    holder[key], changed = value, True
        if changed:
            # Cleaning is not the teacher's work: the spec keeps its time, so a job older than the Nakama.txt saved on
            # another computer never overwrites it (nakama.save's «newer» check reads these times).
            stat = path.stat()
            _write(path, json.dumps(data, ensure_ascii=False, indent=1))
            os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns))
    tracker = Path(hidden) / "tracker.md"
    if tracker.is_file():
        text = tracker.read_text(encoding="utf-8")
        for docente, colegio in ([old] if old else []):
            text = re.sub(rf"(?m)^Docente: {re.escape(docente)}$", f"Docente: {record['docente']}", text)
            text = re.sub(rf"(?m)^Colegio: {re.escape(colegio)}$", f"Colegio: {record['colegio']}", text)
        tracker.write_text(text, encoding="utf-8")


def _apply_to(material, hidden, record, path, force_stale=False, forcing=None):
    """Change one delivered document to the record's identity: (status, detail) with status changed, unchanged,
    pending (detail: its reason) or reported (detail: its reason). `forcing` is the reason the teacher forced for this
    document (the control of the reason is skipped)."""
    import deliver
    import header
    from docx import Document
    kind = _kind(material, path)
    rel = _rel(material, path)
    reason = _lock(path)
    if reason == "abierto" or (reason == "candado antiguo" and not force_stale):
        return "pending", reason
    doc = Document(str(path))
    expected = expected_crest(record, hidden)
    known = set(record.get("crests_seen", [])) | {c.get("crest") for c in record.get("previous", [])} | {expected}
    known |= {header.bundled_crest_hash(), record.get("documents", {}).get(rel, {}).get("crest")}
    crests = _crests(doc)
    if any(c not in known for c in crests) and forcing != "crest":
        return "reported", "crest"
    texts = {"docente": record["docente"], "colegio": record["colegio"]}
    fields = _fields(doc, kind)
    if kind == "planeamiento":
        fields = [_plan_layout(e) for e in fields]
    schools = [record["colegio"]] + [p["colegio"] for p in record.get("previous", [])]
    if forcing != "texto" and any(e[0] == "colegio" and kind == "examen" and
                                  not any(same_school(_value(e), x) for x in schools) for e in fields):
        return "reported", "texto"   # the first line of the exam is not the school the plugin wrote: never overwritten
    edits = [e for e in fields if _value(e) != texts[e[0]]]
    crest_edit = any(c != expected for c in crests)
    if not edits and not crest_edit:
        record["documents"][rel] = {"crest": crests[0] if crests else None}
        return "unchanged", None
    for entry in edits:
        _set_value(entry, texts[entry[0]])
        _size_entry(kind, entry, texts[entry[0]])
    if crest_edit:
        for h in _own_headers(doc):
            header.replace_crest(h, record["colegio"], crest_path(record, hidden))
    drafts = Path(hidden) / "drafts"
    drafts.mkdir(exist_ok=True)
    draft = drafts / path.name
    doc.save(draft)
    try:
        ok, found = deliver.deliver(draft, path, kind, replace=True, tracking=False, skip_gate=forcing == "no cabe")
    except OSError:
        return "pending", "error"
    if not ok:
        return "reported", "no cabe"
    read_back = _crests(Document(str(path)))
    record["documents"][rel] = {"crest": read_back[0] if read_back else None}
    record["crests_seen"] = sorted(set(record["crests_seen"]) | {c for c in read_back if c})
    return "changed", None


def _run(material, hidden, record, rels, force_stale=(), forcing=None):
    report = {"changed": [], "unchanged": [], "pending": [], "reported": []}
    material = Path(material)
    kept = {p["path"]: p for p in record.get("pending", [])}
    for path in delivered(material):
        rel = _rel(material, path)
        if rels is not None and rel not in rels:
            continue
        kept.pop(rel, None)
        status, detail = _apply_to(material, hidden, record, path, rel in force_stale,
                                       (forcing or {}).get(rel))
        if status == "pending":
            report["pending"].append({"path": rel, "reason": detail})
        elif status == "reported":
            report["reported"].append({"path": rel, "reason": detail})
        else:
            report[status].append(rel)
    today = time.strftime("%Y-%m-%d")
    done = {r for r in report["changed"] + report["unchanged"]}
    asked = {r["path"] for r in report["reported"]}
    record["reported"] = sorted([e for e in record.get("reported", []) if e["path"] not in done | asked] +
                                [dict(r, date=today) for r in report["reported"]], key=lambda e: e["path"])
    record["pending"] = sorted(list(kept.values()) + report["pending"], key=lambda p: p["path"])
    report["pending"] = [p for p in record["pending"] if rels is None or p["path"] in rels]
    write_record(hidden, record)
    _save_nakama(material)
    return report


def force_document(material, rel):
    """Change a skipped and reported document anyway: only with the forced line of its reason (the teacher answered the
    forcing question; preferences.py force saved it)."""
    import forced
    hidden = _hidden(material)
    record = read_record(hidden)
    entry = next((e for e in record.get("reported", []) if e["path"] == rel), None)
    if entry is None:
        # invariant: luffy forces only a document the program reminded about
        sys.exit("Ese documento no está entre los que se avisaron: no se cambió nada.")
    control = FORCE_CONTROLS.get(entry["reason"], "idfit")
    path = Path(material) / rel
    if control not in forced.controls(_kind(material, path), path):
        # invariant: the guard lets --force through only after the forcing answer and its saved line
        sys.exit(f"No se cambió nada: falta la preferencia forzada «{control}» que guarda la respuesta de la persona docente.")
    return _run(material, hidden, record, {rel}, forcing={rel: entry["reason"]})


def change(material, only=None, force=False):
    """Move the identity in every delivered document (or only= school, crest, documents: the documents that carry an
    older identity). The record takes the profile's values first, then each document is changed, delivered with its
    backup, and read back; what is open, does not fit or has a crest the teacher put is named, never forced."""
    if force:
        return force_document(material, only or "")
    hidden = _hidden(material)
    record = read_record(hidden)
    if only not in ("documents", "pending"):
        profile = read_profile()
        if not profile:
            # way-out: key
            sys.exit("Falta el perfil de la persona docente («colegio» o «docente»): se pregunta al iniciar el trabajo.")
        old = {"docente_hash": _name_hash(record["docente"]), "colegio": record["colegio"],
               "crest": expected_crest(record, hidden)}
        old_text = (record["docente"], record["colegio"])
        docente = record["docente"] if only in ("school", "crest") else profile["docente"]
        colegio = record["colegio"] if only == "crest" else profile["colegio"]
        import name_fit   # one line each, or forced: only what is taken from the profile is checked
        name_fit.require(None if only in ("school", "crest") else docente, None if only == "crest" else colegio,
                         profile["forzado"])
        png = normalized_png(profile["crest"]) if profile["crest"] and not _is_pavas(colegio) else None
        new = _new_record(hidden, docente, colegio, png, _forced_for(docente, colegio, profile["forzado"],
                                                                     record.get("forzado")))
        for key in ("answers", "pending", "previous", "crests_seen", "documents", "reported"):
            new[key] = record.get(key, [] if key != "documents" else {})
        new["previous"] = record.get("previous", []) + [old]
        new["crests_seen"] = sorted(set(record.get("crests_seen", [])) | {old["crest"]} - {None})
        if new["escudo"] is None and (hidden / CREST_FILE).is_file() and record.get("escudo") == CREST_FILE:
            pass   # the old copy stays on disk: the record no longer names it
        record = new
        write_record(hidden, record)
        _update_specs(hidden, record, old_text)
        only_rels = None
    elif only == "pending":
        only_rels = {p["path"] for p in record.get("pending", [])}
    else:
        only_rels = set(_differing(material, record, hidden))
    return _run(material, hidden, record, only_rels)


def unlock(material, rel):
    """Change one document whose Word lock is older than the document (the teacher said it is closed)."""
    hidden = _hidden(material)
    record = read_record(hidden)
    return _run(material, hidden, record, {rel}, force_stale={rel})


def retry(material):
    return change(material, only="pending")


# ---------------------------------------------------------------------------------------------- command line
def _way_outs(report):
    import way_outs
    rows = {"no cabe": "idfit", "crest": "idcrestown", "texto": "idtext"}
    ids = [rows[r["reason"]] for r in report.get("reported", []) if r["reason"] in rows]
    ids += ["idopen" for p in report.get("pending", [])]
    return [way_outs.line(found) for found in (way_outs.row(i) for i in dict.fromkeys(ids)) if found]


def _answer_ok(verb, answer, opts, material):
    """Whether the answer is one the verb's fixed questions accept (the guard checks the question itself)."""
    if not answer:
        return False
    if verb == "adopt":
        return bool(opts.get("--choose")) and _key(answer) == _key(opts["--choose"])
    record = read_record(_hidden(material))
    profile = read_profile()
    real = {"{a}": (record or {}).get("colegio"), "{b}": (profile or {}).get("colegio"),
            ANS_KEEP: ANS_KEEP.format(docente=(record or {}).get("docente", ""))}
    for _, answers, only, kind in FIXED[verb]:
        for template in answers:
            expect = real.get(template, template)
            if expect and _key(expect) == _key(answer):
                return True
    return False


def main(argv):
    verb = argv[0] if argv else ""
    if verb not in FLAGS:
        print(next(b for b in __doc__.split("\n\n") if b.startswith("Usage:")))
        return 2
    opts, k = {}, 1
    force = verb == "change" and "--force" in argv[1:]
    argv = [a for a in argv if not (force and a == "--force")]
    while k < len(argv):
        flag = argv[k]
        if flag not in FLAGS[verb] or k + 1 >= len(argv) or argv[k + 1].startswith("--") or flag in opts:
            print(f"No se cambió nada: «{flag}» no es una opción de identity.py {verb} seguida de su valor, o va repetida.")
            return 2
        opts[flag] = argv[k + 1]
        k += 2
    material = opts.get("--material")
    if not material:
        print("No se cambió nada: falta --material.")
        return 2
    material = Path(material)
    if force and (not opts.get("--only") or opts.get("--answer")):
        print("No se cambió nada: --force va con --only <documento> y sin --answer.")
        return 2
    if force:
        out = dict(change(material, opts["--only"], force=True), status="changed")
        print(json.dumps(out, ensure_ascii=False))
        for line in _way_outs(out):
            print(line)
        return 0
    if verb in ("start", "install", "change", "keep", "unlock", "dismiss") or (verb == "adopt" and opts.get("--choose")):
        if not _answer_ok(verb, opts.get("--answer"), opts, material):
            print("No se cambió nada: falta la respuesta de la persona docente a la pregunta fija de identidad.")
            return 2
    if verb == "check":
        out = check(material)
    elif verb == "start":
        out = {"status": "started", "record": start(material)}
    elif verb == "adopt":
        found = adopt(material, opts.get("--choose"))
        out = found if found.get("status") == "no-record" else {"status": "adopted", "record": found}
    elif verb == "install":
        profile = install(material)
        out = {"status": "installed", "docente": profile["docente"], "colegio": profile["colegio"]}
    elif verb == "change":
        if opts.get("--only") not in (None, "school", "crest", "documents"):
            print("No se cambió nada: --only es school, crest o documents.")
            return 2
        out = dict(change(material, opts.get("--only")), status="changed")
    elif verb == "keep":
        record = read_record(_hidden(material))
        answer = opts["--answer"]
        kind = opts.get("--kind") or ("kept" if answer.startswith("No, dejar") else "same" if answer == ANS_SAME else
                                      "crest" if answer == ANS_CREST_MATERIAL else
                                      "school" if record and _key(answer) == _key(record["colegio"]) else None)
        if kind not in ("kept", "same", "school", "crest", "mid", "documents"):
            print("No se cambió nada: falta --kind (kept, same, school, crest, mid o documents).")
            return 2
        keep(material, kind)
        out = {"status": "kept", "kind": kind}
    elif verb == "unlock":
        out = dict(unlock(material, opts.get("--document") or ""), status="changed")
    elif verb == "dismiss":
        if not opts.get("--document") or not any(e["path"] == opts["--document"] for e in read_record(
                _hidden(material)).get("reported", [])):
            print("No se cambió nada: --document debe ser un documento de los que se avisaron.")
            return 2
        dismiss(material, opts["--document"])
        out = {"status": "dismissed", "document": opts["--document"]}
    else:
        out = dict(retry(material), status="changed")
    print(json.dumps(out, ensure_ascii=False))
    for line in _way_outs(out):
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
