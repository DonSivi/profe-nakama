"""Build the live Log de Errores page from page.html (layout, approved design) and page.js (behaviour).

    python3 tools/error-log/build_page.py [--out <file>]

Writes tools/error-log/log-de-errores.html (or --out). Everything the page needs is inlined: the brand logo, the
skill and AI icons, the control explanations (controles.json), the versions the plugin has really had (Beta and the
CHANGELOG's numbered versions: a report from any other version is suspicious) and the script that rebuilds the form.
Publish the result as the private claude.ai page; its copy in the private repo profe-nakama-log is index.html.
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import skill_icons  # noqa: E402

SHEET = {"id": "1DBP1sKcS8t_4GVFyoajOk6i3w5Kh1YHCRpPbw5s3R4k", "range": "'Respuestas de formulario 1'!A:H"}
REPO = {"owner": "DonSivi", "name": "profe-nakama-log"}       # private: the copy of the data
ISSUES = {"owner": "DonSivi", "name": "profe-nakama-log"}     # private too: issues for log errors only, never public
CODE = {"owner": "DonSivi", "name": "profe-nakama"}           # the plugin's repo: the commits that fix them
DOCS = {"presentacion": ["Nami", "Presentación"], "antologia": ["Robin", "Antología"], "resumen": ["Clover", "Resumen"],
        "cuestionario": ["Usopp", "Cuestionario"], "practica": ["Brook", "Práctica"], "proyecto": ["Sanji", "Proyecto"],
        "examen": ["Zoro", "Examen"], "planeamiento": ["Franky", "Planeamiento"]}


def versions():
    """Beta first, then every numbered version of the CHANGELOG and plugin.json, oldest first."""
    text = (ROOT / "plugins" / "profe-nakama" / "CHANGELOG.md").read_text(encoding="utf-8")
    found = set(re.findall(r"^## (\d+\.\d+\.\d+)", text, re.M))
    current = json.loads((ROOT / "plugins" / "profe-nakama" / ".claude-plugin" / "plugin.json").read_text())["version"]
    if re.fullmatch(r"\d+\.\d+\.\d+", current):
        found.add(current)
    return ["Beta"] + sorted(found, key=lambda v: tuple(int(x) for x in v.split(".")))


def logo(cut, small=False):
    svg = (ROOT / "brand" / "fruta-del-saber.svg").read_text(encoding="utf-8").strip()
    svg = svg.replace('id="pn-cut"', f'id="{cut}"').replace("url(#pn-cut)", f"url(#{cut})")
    if cut != "pn-cut":
        svg = svg.replace('role="img" aria-label="profe-nakama"', 'aria-hidden="true"')
    return svg.replace('class="mark"', 'class="mark" width="20" height="20"') if small else svg


def page():
    controls = json.loads((HERE / "controles.json").read_text(encoding="utf-8"))
    controls.pop("_nota", None)
    ai = json.loads((HERE / "ai-icons.json").read_text(encoding="utf-8"))
    icons = {doc[0]: skill_icons.ICONS[doc[0].lower()][2] for doc in DOCS.values()}
    config = {"sheet": SHEET, "repo": REPO, "issues": ISSUES, "code": CODE, "docs": DOCS, "versions": versions(), "controls": controls,
              "formScript": (HERE / "create_form.gs").read_text(encoding="utf-8")}
    js = (HERE / "page.js").read_text(encoding="utf-8")
    js = (js.replace("__CONFIG__", json.dumps(config, ensure_ascii=False).replace("<", "\\u003c"))
            .replace("__ICONS__", json.dumps(icons)).replace("__CLAUDE__", ai["Claude"]).replace("__OPENAI__", ai["Codex"])
            .replace("__GEMINI__", ai["Gemini"]).replace("__LOGO_SMALL__", logo("pn-cut2", small=True)))
    html = (HERE / "page.html").read_text(encoding="utf-8")
    return html.replace("__LOGO__", logo("pn-cut")).replace("__LOGO_FOOT__", logo("pn-cut3")).replace("__PAGE_JS__", js)


if __name__ == "__main__":
    out = Path(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else HERE / "log-de-errores.html"
    out.write_text(page(), encoding="utf-8")
    print(out)
