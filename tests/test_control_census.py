"""Census of every place a script can refuse or stop (creator, note 104: «cuantos controles más estan mal, cuantos no
tienen salida? … cuando vamos a confiar que todo está bien?»).

The test reads every plugins/profe-nakama/scripts/*.py (not launcher/) with `ast` and finds each refusal or stop point:
`assert`, `raise SystemExit(...)`, `sys.exit(<message or non-zero code>)` and `raise <SomeError>(...)`. Each point must
carry a marker comment on its own line(s) or in the comment block right above it:

    # way-out: <id>[, <id>...]   a control that can refuse a document: each id is a row of
                                 skills/luffy/references/way-outs.md (its way out and its test, checked by
                                 test_way_outs); «gate» means the exit of a delivery-gate check, whose findings are rows
    # invariant: <reason>        a point a correct call never triggers, or a stop that refuses no document
                                 (a wrong call from the crew, the network, the computer), with its one-line reason
    # pending: <question>        a point that waits for the creator's decision (test_nothing_awaits_the_creator)

The marker travels with the line it classifies, so editing, moving or renaming code keeps the link; a table of line
numbers would break on every edit, and a table of (file, function) cannot tell apart two points of one function.
`sys.exit(main(...))` only passes on the code main returns, so it is not a point; the refusals inside main are.

The functions whose returned problem lists feed scripts/deliver.py's gate are listed in GATE: a new one fails here
until it is listed, and its findings are rows of way-outs.md.

Run: PROFE_NAKAMA_NO_REPORTS=1 <the plugin's Python> -m unittest discover -s tests
"""
import ast
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "plugins" / "profe-nakama" / "scripts"
WAY_OUTS = ROOT / "plugins" / "profe-nakama" / "skills" / "luffy" / "references" / "way-outs.md"
MARK = re.compile(r"#\s*(way-out|invariant|pending):\s*(\S.*)$")

# The problem lists deliver.problems joins (the delivery gate); each finding is a row of way-outs.md.
GATE = {
    "content_checks.check": "text rules of every document (slogan, casename, fignum, glossary, geo, pct, md, rubric…)",
    "table_style.foreign_tables": "tables of the Antología and the summary that are not the catalog component (tablelook)",
    "language.foreign": "language marks other than Spanish (foreign)",
    "language.to_replace": "words to replace (replace)",
    "check_pages.check": "page controls of the Word documents (blank, breakgap, emptytop, toobig, risk, jumpgap, lonestart, orphan…)",
    "pptx_checks.deck_report": "deck controls (fit, minsize, overlap, centring, pills, scope, zip, withprev…)",
}


def row_ids():
    ids = set()
    for line in WAY_OUTS.read_text(encoding="utf-8").splitlines():
        if line.startswith("| "):
            first = line.strip("|").split("|")[0].strip()
            if first not in ("id", "---"):
                ids.add(first)
    return ids


def _name(node):
    node = node.func if isinstance(node, ast.Call) else node
    return node.id if isinstance(node, ast.Name) else node.attr if isinstance(node, ast.Attribute) else ""


def _is_main_exit(arg):
    return isinstance(arg, ast.Call) and _name(arg) == "main"


def points(path):
    """(line, end line, what) of every refusal or stop point of one script."""
    found = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Assert):
            found.append((node.lineno, node.end_lineno, "assert"))
        elif isinstance(node, ast.Raise) and node.exc is not None:
            exc = node.exc
            if _name(exc) == "SystemExit" and isinstance(exc, ast.Call) and exc.args and _is_main_exit(exc.args[0]):
                continue
            found.append((node.lineno, node.end_lineno, f"raise {_name(exc)}"))
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "exit" \
                and isinstance(node.func.value, ast.Name) and node.func.value.id == "sys":
            arg = node.args[0] if node.args else None
            if arg is None or (isinstance(arg, ast.Constant) and arg.value in (0, None)) or _is_main_exit(arg):
                continue
            found.append((node.lineno, node.end_lineno, "sys.exit"))
    return sorted(found)


def marker(lines, start, end):
    """(kind, text) of the marker on the point's lines or in the comment block right above it, or None."""
    for k in range(start - 1, end):
        m = MARK.search(lines[k])
        if m:
            return m.group(1), m.group(2).strip()
    k = start - 2
    while k >= 0 and lines[k].strip().startswith("#"):
        m = MARK.search(lines[k])
        if m:
            return m.group(1), m.group(2).strip()
        k -= 1
    return None


def census():
    """[(file:line, what, kind, text)] of every point; kind None when it has no marker."""
    out = []
    for path in sorted(SCRIPTS.glob("*.py")):
        lines = path.read_text(encoding="utf-8").splitlines()
        for start, end, what in points(path):
            kind, text = marker(lines, start, end) or (None, "")
            out.append((f"{path.name}:{start}", what, kind, text))
    return out


def gate_calls():
    """The module functions deliver.problems (through raw_problems) and its helpers call («module.function»)."""
    tree = ast.parse((SCRIPTS / "deliver.py").read_text(encoding="utf-8"))
    calls = set()
    for fn in tree.body:
        if isinstance(fn, ast.FunctionDef) and fn.name in ("problems", "raw_problems", "_language"):
            for node in ast.walk(fn):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) \
                        and isinstance(node.func.value, ast.Name) and (SCRIPTS / f"{node.func.value.id}.py").is_file():
                    calls.add(f"{node.func.value.id}.{node.func.attr}")
    return calls


class Census(unittest.TestCase):
    def test_every_point_has_a_way_out_or_is_an_invariant(self):
        found = census()
        self.assertGreater(len(found), 50)
        missing = [f"{where} {what}" for where, what, kind, _ in found if kind is None]
        self.assertEqual(missing, [], f"{len(missing)} of {len(found)} refusal points without a way out or a reason")

    def test_every_way_out_names_a_row_of_way_outs_md(self):
        ids = row_ids() | {"gate"}
        wrong = [f"{where}: {text}" for where, _, kind, text in census() if kind == "way-out"
                 if not all(i.strip() in ids for i in text.split(","))]
        self.assertEqual(wrong, [], "way-out markers naming no row of way-outs.md")

    def test_every_invariant_says_why(self):
        bare = [where for where, _, kind, text in census() if kind in ("invariant", "pending") and len(text) < 20]
        self.assertEqual(bare, [], "invariants without their one-line reason")

    def test_every_list_the_gate_uses_is_listed(self):
        self.assertEqual(gate_calls(), set(GATE))

    def test_nothing_awaits_the_creator(self):
        pending = [f"{where}: {text}" for where, _, kind, text in census() if kind == "pending"]
        if pending:
            self.skipTest("waiting for the creator's decision:\n" + "\n".join(pending))


if __name__ == "__main__":
    unittest.main()
