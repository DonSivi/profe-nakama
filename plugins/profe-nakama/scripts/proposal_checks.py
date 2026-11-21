"""Checks on nami's design proposals before they are shown (creator, 2026-11-02; notes L238-255).

The proposal sheets live in Claude Design, so nami records each direction in «<hidden>/presentacion/directions.json»
and this script checks it:
- the three directions really differ in colour: two directions fail when half or more of their palette roles have a
  near twin in the other one, or when their background and accent are both near twins;
- a new round after a rejection never reuses the dominant colours (background, accent) of a rejected direction;
- the cover holds only the unit title and the teacher's name.
«Near twin» means a colour difference (CIE ΔE 1976) under 12, about what a projector cannot tell apart.

directions.json:
  {"unidad": "<literal unit title>", "docente": "<teacher's name>",
   "direcciones": [{"nombre": "...", "paleta": {"fondo": "1B2A41", "texto": "...", "acento": "...", "apoyo": "...",
                    "datos": "..."}, "portada": ["<every text on the cover>"]}, ...],
   "rechazadas": [{"nombre": "...", "paleta": {...}}]}

Usage: pn proposal_checks.py <directions.json>   exit 1 when a check fails; prints «APROBADO» otherwise.
"""
import json
import sys
from itertools import combinations

import text_forms

TWIN = 12.0
DOMINANT = ("fondo", "acento")


def lab(hex_):
    """CIE L*a*b* (D65) of an sRGB hex colour."""
    rgb = [int(hex_.strip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    x = (0.4124 * lin[0] + 0.3576 * lin[1] + 0.1805 * lin[2]) / 0.95047
    y = 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]
    z = (0.0193 * lin[0] + 0.1192 * lin[1] + 0.9505 * lin[2]) / 1.08883
    f = lambda t: t ** (1 / 3) if t > 0.008856 else 7.787 * t + 16 / 116
    fx, fy, fz = f(x), f(y), f(z)
    return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)


def delta_e(a, b):
    return sum((p - q) ** 2 for p, q in zip(lab(a), lab(b))) ** 0.5


def _twin(color, palette):
    return any(delta_e(color, other) < TWIN for other in palette.values())


def problems(data):
    out = []
    dirs = data.get("direcciones", [])
    if len(dirs) != 3:
        out.append(f"hay {len(dirs)} direcciones; se proponen tres")
    for a, b in combinations(dirs, 2):
        pa, pb = a["paleta"], b["paleta"]
        twins = sum(_twin(c, pb) for c in pa.values())
        dominant = all(r in pa and r in pb and delta_e(pa[r], pb[r]) < TWIN for r in DOMINANT)
        if twins * 2 >= len(pa) or dominant:
            out.append(f"«{a['nombre']}» y «{b['nombre']}» usan colores casi iguales: las direcciones deben diferir de verdad")
    for d in dirs:
        for r in data.get("rechazadas", []):
            used = [role for role in DOMINANT if role in d["paleta"]
                    and any(delta_e(d["paleta"][role], r["paleta"][k]) < TWIN for k in DOMINANT if k in r["paleta"])]
            if used:
                out.append(f"«{d['nombre']}» reusa el color dominante ({', '.join(used)}) de «{r['nombre']}», que el docente rechazó")
        allowed = {text_forms.key(data.get("unidad", "")), text_forms.key(data.get("docente", ""))}
        extra = [t for t in d.get("portada", []) if t.strip() and text_forms.key(t) not in allowed]
        if extra:
            out.append(f"la portada de «{d['nombre']}» lleva datos de más: {', '.join(extra)} (solo la unidad y el nombre del docente)")
    return out


def main(argv):
    if len(argv) != 1:
        print(__doc__.split("\n\n")[-1]); return 2
    found = problems(json.loads(open(argv[0], encoding="utf-8").read()))
    if not found:
        print("APROBADO")
        return 0
    print(f"NO APROBADO: {len(found)} falla(s)")
    for f in found:
        print("   " + f)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
