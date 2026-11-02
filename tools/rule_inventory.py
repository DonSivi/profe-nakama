"""Rule inventory (creator, 2026-11-02; notes L264): every rule of the plugin and how it is enforced.

A rule is a bullet that opens with a bold name («- **…**») in the plugin's skill files. It is enforced by:
- «control»: the rule says it is checked («checked») or names a script that refuses or reports it;
- «lista»: it sits in a skill's «Checklist before returning»;
- «sin control»: neither; these are the rules to watch, or to give a control.
Contradictions between files are not detected here: read the rules marked «sin control» side by side.

Usage: python3 tools/rule_inventory.py [--missing]   prints the table (Markdown); --missing: only «sin control».
"""
import re
import sys
from pathlib import Path

SKILLS = Path(__file__).resolve().parent.parent / "plugins" / "profe-nakama" / "skills"
RULE = re.compile(r"^\s*-\s+\*\*(.+?)\*\*")
CONTROL = re.compile(r"\bchecked\b|scripts/\w+\.py|`\w+\.py`|\bcheck_\w+|refuses|se niega", re.I)


def inventory():
    rows = []
    for path in sorted(SKILLS.rglob("*.md")):
        section = ""
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.startswith("#"):
                section = line.lstrip("# ").strip()
                continue
            m = RULE.match(line)
            if not m:
                continue
            how = "control" if CONTROL.search(line) else ("lista" if section.startswith("Checklist") else "sin control")
            rows.append((path.relative_to(SKILLS).as_posix(), m.group(1).rstrip(":. "), how))
    return rows


def main(argv):
    rows = inventory()
    if "--missing" in argv:
        rows = [r for r in rows if r[2] == "sin control"]
    print("| Archivo | Regla | Cómo se cumple |\n| --- | --- | --- |")
    for f, rule, how in rows:
        print(f"| {f} | {rule} | {how} |")
    counts = {k: sum(1 for r in inventory() if r[2] == k) for k in ("control", "lista", "sin control")}
    print(f"\n{counts['control']} con control, {counts['lista']} en listas, {counts['sin control']} sin control.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
