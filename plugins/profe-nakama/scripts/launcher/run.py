"""Run one profe-nakama script with the interpreter the launcher prepared.

Usage: <python> run.py [--if-ready] <data_dir> <script.py | path | -c code> [args...]
A bare script name is looked up in the plugin's scripts/ folder. With the computer's own Python (fallback),
the components live in <data_dir>/python-packages, so that folder goes first on sys.path and on PYTHONPATH
(scripts that start other Python processes need it too). In the launcher's own environment nothing is added.
Any other script is a crew member's work script: it runs only from a work area of a topic's hidden folder, with that
work area as its working folder, the plugin's modules importable, and the sandbox (sandbox.py) installed before its
first line, so it can write only inside that topic's hidden folder.
"""
import os
import runpy
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.dirname(HERE)


def main():
    if sys.argv[1:2] == ["--if-ready"]:  # the launcher's hook flag: cmd passes it on in %*
        del sys.argv[1]
    if len(sys.argv) < 3:
        sys.stderr.write("usage: run.py <data_dir> <script.py | -c code> [args...]\n")
        return 2
    data, target, rest = sys.argv[1], sys.argv[2], sys.argv[3:]
    deps = os.path.join(data, "python-packages")
    if sys.prefix == sys.base_prefix and os.path.isdir(deps):
        sys.path.insert(0, deps)
        os.environ["PYTHONPATH"] = os.pathsep.join(p for p in (deps, os.environ.get("PYTHONPATH")) if p)
    if target == "-c":
        if not rest:
            sys.stderr.write("run.py: -c needs code\n")
            return 2
        if any(word.endswith(".py") for word in rest[1:]):
            # «-c code script.py» runs the code, never the script: refused so nobody mistakes it for a caged
            # work script or a plugin program (final review, B1)
            sys.stderr.write("run.py: -c code cannot be followed by a script; run the script on its own\n")
            return 2
        sys.argv = ["-c", *rest[1:]]
        sys.path.insert(0, "")
        exec(compile(rest[0], "<string>", "exec"), {"__name__": "__main__"})
        return 0
    local = os.path.join(SCRIPTS, target)
    script = local if not os.path.isabs(target) and os.sep not in target and "/" not in target \
        and os.path.isfile(local) else target
    if os.path.dirname(os.path.realpath(script)) == os.path.realpath(SCRIPTS):
        sys.argv = [script, *rest]
        sys.path.insert(0, os.path.dirname(os.path.abspath(script)))
        runpy.run_path(script, run_name="__main__")
        return 0
    return run_work_script(script, rest)


def run_work_script(script, rest):
    sys.path.insert(0, HERE)
    import sandbox
    del sys.path[0]
    area = sandbox.work_area(script)
    if area is None:
        sys.stderr.write(sandbox.NOT_A_WORK_SCRIPT + "\n")
        return 2
    topic, folder = area
    script = os.path.realpath(script)
    os.chdir(folder)
    sys.argv = [script, *rest]
    sys.path[:0] = [os.path.dirname(script), SCRIPTS]
    sandbox.install(topic)
    try:
        runpy.run_path(script, run_name="__main__")
    except (sandbox.Refused, sandbox.RefusedImport) as refusal:
        sys.stderr.write(str(refusal) + "\n")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
