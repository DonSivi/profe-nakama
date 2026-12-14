"""The teacher's and the school's names: one line in every Word document (grupo 9; creator, 2026-12-10).

The creator's decisions (odd/tmp/g9-names/plan.md, D1-D11): a name takes ONE line in each Word document that prints it, so
it has a cap, counting the spaces: 36 characters for the teacher and 68 for the school. This module is the single place of
the caps, of the capitals rule and of the measure:

- `normalise`: all-capital or all-lowercase words become upper and lower case («CTP DE PAVAS» → «CTP de Pavas»); small
  words stay lowercase (except the first word); one-letter initials are capitals; a word in mixed case is kept; known
  acronyms stay in capitals; an unknown all-capital word that may be an acronym is asked about; accents are never added
  or removed. The AI never writes the normalised value: this program does.
- `check` (command line): prints one JSON line with the normalised value, or the fixed question to ask next.
- `force` (command line, only after the teacher's answer to the forced question, the guard checks it): the teacher
  insisted on a name over its cap; the profile records that exact value as forced.
- `reduced_pt`: where a name within its cap still does not fit one line at the normal size (measured with the page
  check's own metrics), the line goes 1 point smaller.
- `require`: the generators refuse a name over its cap that is not forced (way out `idlong`).

Usage:
  pn name_fit.py check --field docente|colegio --value "<name>" [--mayuscula SIGLA]... [--palabra SIGLA]... [--confirmado]
  pn name_fit.py force --field docente|colegio --answer "Sí, dejarlo así (forzado)"
Every command prints one JSON line and ends with 0; otherwise it prints why nothing changed and ends with 2.
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

# ---------------------------------------------------------------------------------------------- the caps (D2)
CAPS = {"docente": 36, "colegio": 68}

# ---------------------------------------------------------------------------------------------- the fixed texts
Q_DOCENTE = ("¿Cuál es su nombre completo, tal como debe aparecer en los documentos? Para no afectar la estructura de "
             "los documentos, puede tener como máximo 36 caracteres, contando los espacios.")
Q_COLEGIO = "¿Cuál es el nombre del colegio? Puede tener como máximo 68 caracteres, contando los espacios."
Q_LONG = "El nombre «{valor}» se pasa por {n} caracteres del máximo de {tope}. ¿Cómo desea escribirlo, más corto?"
Q_LONG_SCHOOL = ("El nombre del colegio «{valor}» se pasa por {n} caracteres del máximo de {tope}. ¿Cómo desea "
                 "escribirlo, más corto?")
Q_ACRONYM = "¿«{sigla}» es una sigla que va en mayúscula?"
ANS_ACRONYM_YES, ANS_ACRONYM_NO = "Sí, en mayúscula", "No, como palabra normal"
Q_CONFIRM = "Su nombre quedaría así: «{valor}». ¿Está bien escrito?"
Q_CONFIRM_SCHOOL = "El nombre del colegio quedaría así: «{valor}». ¿Está bien escrito?"
ANS_CONFIRM_YES, ANS_CONFIRM_NO = "Sí", "No, lo corrijo"
Q_FORCE = ("Si deja el nombre así, queda forzado: profe-nakama lo pone tal cual y no se hace responsable de cómo se vean "
           "los documentos. ¿Lo deja así?")
ANS_FORCE, ANS_SHORTER = "Sí, dejarlo así (forzado)", "No, lo escribo más corto"
FIELDS = ("docente", "colegio")

# ---------------------------------------------------------------------------------------------- the capitals rule (D7, D8, D11)
SMALL = {"de", "del", "en", "la", "las", "el", "los", "con", "por", "para", "al", "a", "y", "e", "o", "u", "sin", "sobre"}
# Acronyms that stay in capitals without asking: the schools' own and the institutions a Costa Rican school names.
ACRONYMS = {"CTP", "IPEC", "CINDEA", "CAIPAD", "UNESCO", "MEP", "UNED", "UCR", "UTN", "ITCR", "CONARE", "CCSS", "PANI",
            "IMAS", "ONU", "UNICEF"}
ROMAN = {"II", "III", "IV", "VI", "VII", "VIII", "IX", "XI", "XII"}
_LETTER = re.compile(r"[^\W\d_]")


def _letters(text):
    return "".join(_LETTER.findall(text))


def _capitalise(text):
    """The first letter in capitals, the rest as it is."""
    for k, ch in enumerate(text):
        if ch.isalpha():
            return text[:k] + ch.upper() + text[k + 1:]
    return text


def _plain_word(part):
    return _capitalise(part.lower())


def _part(field, part, first, small_ok, whole_caps, mayuscula, palabra):
    """(text, sigla): one word with its case normalised; `sigla` when it is an unknown acronym to ask about."""
    core = _letters(part)
    if not core:
        return part, None
    if field == "docente" and len(core) == 1 and not core.islower():
        return part.upper(), None                      # a capital letter in a teacher's name is an initial (A, E, O, U, Y too)
    if small_ok and core.casefold() in SMALL and not (len(core) == 1 and "." in part):
        return (_capitalise(part.lower()) if first else part.lower()), None
    if len(core) == 1:
        return part.upper(), None                      # an initial, with or without its period
    upper_all, lower_all = core.isupper(), core.islower()
    if not (upper_all or lower_all):
        return part, None                              # mixed case: as the teacher wrote it
    up = core.upper()
    if up in ACRONYMS or up in ROMAN:
        return part.upper(), None
    if upper_all:
        if up in mayuscula:
            return part, None
        if up in palabra:
            return _plain_word(part), None
        if not whole_caps:
            return part, up      # in a name all in capitals nothing is asked: it is confirmed as a whole                            # may be an acronym: the teacher says
    return _plain_word(part), None


def normalise(field, text, mayuscula=(), palabra=()):
    """{'value': the text with its case normalised} or {'ask': 'acronym', 'sigla', 'question', 'options'}."""
    mayuscula = {s.upper() for s in mayuscula}
    palabra = {s.upper() for s in palabra}
    text = " ".join(str(text or "").split())
    whole_caps = bool(_letters(text)) and not any(ch.islower() for ch in text)
    out = []
    for k, word in enumerate(text.split(" ")):
        parts = word.split("-")
        done = []
        for j, part in enumerate(parts):
            new, sigla = _part(field, part, k == 0 and j == 0, len(parts) == 1, whole_caps, mayuscula, palabra)
            if sigla:
                return {"ask": "acronym", "sigla": sigla, "question": Q_ACRONYM.format(sigla=sigla),
                        "options": [ANS_ACRONYM_YES, ANS_ACRONYM_NO]}
            done.append(new)
        out.append("-".join(done))
    return {"value": " ".join(out)}


# ---------------------------------------------------------------------------------------------- the cap (D1, D2, D4)
def over(field, value):
    """How many characters `value` goes over the cap of its field (0 when it fits)."""
    return max(len(str(value or "")) - CAPS[field], 0)


def long_question(field, value, n=None):
    n = over(field, value) if n is None else n
    template = Q_LONG_SCHOOL if field == "colegio" else Q_LONG
    return template.format(valor=value, n=n, tope=CAPS[field])


def is_forced(forzado, field, value):
    """Whether the teacher forced exactly this value (the record's or the profile's «forzado»)."""
    return isinstance(forzado, dict) and bool(value) and forzado.get(field) == value


def require(docente, colegio, forzado=None):
    """The generators' refusal: a name over its cap that the teacher did not force (a profile edited by hand, a record
    adopted from old documents) is never written."""
    for field, value in (("docente", docente), ("colegio", colegio)):
        if isinstance(value, str) and value and over(field, value) and not is_forced(forzado, field, value):
            # way-out: idlong
            sys.exit(long_question(field, value))


# ---------------------------------------------------------------------------------------------- the measure (D6)
def _exam_width():
    import header
    page = header.PAGE
    return (page["page_width"] - page["left_margin"] - page["right_margin"]) / 20


def _plan_width():
    from docx.shared import Cm, Inches
    return (Inches(11) - 2 * Cm(2.5)) / 914400 * 72


def reduced_pt(kind, field, text):
    """The point size (1 pt below the normal one) a name needs to fit one line in its place, or None when it fits at the
    normal size or the place never reduces. Measured with the same fonts and widths the page check uses."""
    if not text:
        return None
    if kind == "examen" and field == "colegio":
        import exam_docx
        from docx_pages import SCALE, font
        size = exam_docx.SCHOOL_PT
        return size - 1 if font(size, True).getlength(text) / SCALE > _exam_width() else None
    if kind == "examen" and field == "docente":
        import exam_docx
        from docx_pages import SCALE, font
        size = exam_docx.DOCENTE_PT
        room = exam_docx.ADMIN_LEFT_IN * 72 - exam_docx.ADMIN_PAD
        return size - 1 if font(size, False).getlength("Docente: " + text) / SCALE > room else None
    if kind == "planeamiento" and field == "docente":
        import teaching_plan_docx as plan
        plan.choose_font()
        room = plan.ADMIN_FRACTIONS[0] * _plan_width() - 2 * plan.CELL_PAD
        return plan.LABEL - 1 if plan.measure(text, plan.LABEL) > room else None
    return None


# ---------------------------------------------------------------------------------------------- the command line
def _profile_file():
    import identity
    return identity.profile_path()


def _whole_caps(text):
    return bool(_letters(text)) and not any(ch.islower() for ch in text)


def check(field, value, mayuscula=(), palabra=(), confirmado=False):
    found = normalise(field, value, mayuscula, palabra)
    if "ask" in found:
        return dict(found, status="ask", kind="acronym", field=field)
    text = found["value"]
    n = over(field, text)
    if n:
        return {"status": "ask", "kind": "long", "field": field, "value": text, "over": n, "cap": CAPS[field],
                "question": long_question(field, text, n), "free_text": True,
                "force": {"question": Q_FORCE, "options": [ANS_FORCE, ANS_SHORTER]}}
    if _whole_caps(" ".join(str(value).split())) and not confirmado:
        # written all in capitals: the teacher sees the result before it is saved
        question = (Q_CONFIRM_SCHOOL if field == "colegio" else Q_CONFIRM).format(valor=text)
        return {"status": "ask", "kind": "confirm", "field": field, "value": text, "question": question,
                "options": [ANS_CONFIRM_YES, ANS_CONFIRM_NO]}
    return {"status": "ok", "field": field, "value": text, "length": len(text), "cap": CAPS[field]}


def force(field):
    """Record the profile's name of `field`, over its cap, as forced: its exact value. None when it cannot."""
    import identity
    path = _profile_file()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    value = data.get(field) if isinstance(data, dict) else None
    if not isinstance(value, str) or not over(field, value.strip()):
        return None
    value = value.strip()
    data["forzado"] = dict(data.get("forzado") if isinstance(data.get("forzado"), dict) else {}, **{field: value})
    identity._write(path, json.dumps(data, ensure_ascii=False, indent=2))
    return {"status": "forced", "field": field, "value": value, "over": over(field, value)}


def _options(argv, known, repeated=()):
    opts, k = {}, 0
    while k < len(argv):
        flag = argv[k]
        if flag not in known or k + 1 >= len(argv) or argv[k + 1].startswith("--"):
            return None, flag
        if flag in repeated:
            opts.setdefault(flag, []).append(argv[k + 1])
        elif flag in opts:
            return None, flag
        else:
            opts[flag] = argv[k + 1]
        k += 2
    return opts, None


def main(argv):
    verb = argv[0] if argv else ""
    if verb not in ("check", "force"):
        print(next(b for b in __doc__.split("\n\n") if b.startswith("Usage:")))
        return 2
    known = {"--field", "--value", "--mayuscula", "--palabra", "--confirmado"} if verb == "check" else {"--field", "--answer"}
    flag = "--confirmado" in argv[1:]   # a switch without a value
    argv = [a for a in argv if not (flag and a == "--confirmado")]
    opts, bad = _options(argv[1:], known - {"--confirmado"}, repeated=("--mayuscula", "--palabra"))
    if opts is None:
        print(f"No se cambió nada: «{bad}» no es una opción de name_fit.py {verb} seguida de su valor, o va repetida.")
        return 2
    field = opts.get("--field")
    if field not in FIELDS:
        print("No se cambió nada: --field es docente o colegio.")
        return 2
    if verb == "check":
        if not " ".join(str(opts.get("--value") or "").split()):
            print("No se cambió nada: falta --value, el nombre que escribió la persona docente.")
            return 2
        out = check(field, opts["--value"], opts.get("--mayuscula", []), opts.get("--palabra", []), flag)
    else:
        if " ".join(str(opts.get("--answer") or "").split()).casefold() != ANS_FORCE.casefold():
            print("No se cambió nada: falta la respuesta de la persona docente a la pregunta de forzar el nombre.")
            return 2
        out = force(field)
        if out is None:
            print("No se cambió nada: el perfil no tiene ese nombre, o cabe en su máximo y no hay nada que forzar.")
            return 2
    print(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
