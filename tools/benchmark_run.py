"""Run a benchmark scenario unattended and keep its measurement (creator only; never part of the plugin).

  python3 tools/benchmark_run.py <scenario> [--mode clean|gentle-ai] [--model <model>] [--dry-run]

A scenario (benchmarks/scenarios/<name>.json) is an invented unit and a teacher's request. The runner:
  1. sets the teacher's hidden folder (~/.profe-nakama) aside, so the run starts like a new teacher and never
     touches real data, and seeds a profile with placeholders («Nombre del docente», «Liceo de Prueba»);
  2. opens Claude Code with this repository's plugin in an empty material folder, in clean mode (no user
     settings, hooks, skills or MCP servers: no gentle-ai) or with the creator's full setup (gentle-ai);
  3. answers each message as a teacher who approves everything, with a small model, until the scenario's goal
     is reached or its turn limit runs out;
  4. records the session in benchmarks/results.json for the plugin's current version and keeps the documents
     and the hidden folder in benchmarks/output/<version>/<scenario>-<mode>/ for the creator's quality review;
  5. puts the real hidden folder back, also when the run fails (and at the next start, if a run was killed).
"""
import argparse
import json
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import metrics  # noqa: E402

PLUGIN = ROOT / "plugins" / "profe-nakama"
SCENARIOS = ROOT / "benchmarks" / "scenarios"
OUTPUT = ROOT / "benchmarks" / "output"
HIDDEN = Path.home() / ".profe-nakama"
ASIDE = Path.home() / ".profe-nakama-aside-for-benchmark"
CLEAN = ["--setting-sources", "project", "--strict-mcp-config"]
TEACHER_MODEL = "haiku"
DONE = "FIN"

TEACHER = """Sos un docente de un colegio técnico que usa el plugin profe-nakama para preparar material.
Estás haciendo una prueba automática; respondé SOLO el texto de tu respuesta, breve y natural, en español.
Lo que pediste: {opening}
Cuándo terminaste: {goal}
Reglas:
- Si te pregunta si la carpeta donde se guarda el material está bien, decí que sí.
- Si te pide el programa de estudio, decí que está en programa.md, en la carpeta del material.
- Si te muestra algo para aprobar, respondé solo «Aprobado.», sin pedir nada más.
- Si te ofrece alternativas, elegí la primera.
- Si te pide datos que no tenés, decí que use lo que le parezca razonable.
- Nunca pidas nada que no esté en lo que pediste: ni otros resultados de aprendizaje ni otros documentos.
- Si lo que pediste ya está terminado y aprobado, aunque te ofrezca seguir con otra cosa, respondé exactamente: {done}

Último mensaje del plugin:
---
{message}
---"""


def plugin_version():
    return json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["version"]


def restore_hidden():
    """Put the real hidden folder back after a run that was killed. Whatever sits in its place goes to the Trash,
    never deleted, in case it is not the benchmark's."""
    if not ASIDE.exists():
        return False
    if HIDDEN.exists():
        sys.path.insert(0, str(PLUGIN / "scripts"))
        import trash
        trash.to_trash(HIDDEN)
    ASIDE.rename(HIDDEN)
    return True


def set_hidden_aside(profile):
    """Set the real hidden folder aside and start an empty one with the placeholder profile. Returns once the
    folder in place is the benchmark's own, so only then may the run remove it."""
    if restore_hidden():
        print("Se devolvió la carpeta oculta real que había quedado apartada.", file=sys.stderr)
    if HIDDEN.exists():
        HIDDEN.rename(ASIDE)
    prefs = HIDDEN / "preferences"
    prefs.mkdir(parents=True)
    (prefs / "profile.json").write_text(json.dumps(
        {"teacher": profile["teacher"], "school": profile["school"], "crest": None}, ensure_ascii=False, indent=2),
        encoding="utf-8")


def claude(args, cwd, timeout=3600):
    result = subprocess.run(["claude", *args], cwd=cwd, capture_output=True, text=True, timeout=timeout,
                            stdin=subprocess.DEVNULL)
    if result.returncode != 0:
        raise RuntimeError(f"claude terminó con {result.returncode}: {result.stderr[-2000:]}")
    return json.loads(result.stdout)


def teacher_reply(scenario, message, cwd):
    prompt = TEACHER.format(opening=scenario["opening"], goal=scenario["goal"], done=DONE, message=message[-6000:])
    out = claude(["-p", prompt, "--model", TEACHER_MODEL, "--output-format", "json", "--tools", "", *CLEAN,
                  "--no-session-persistence"], cwd)
    return out.get("result", "").strip()


def session_file(session_id):
    found = list((Path.home() / ".claude" / "projects").glob(f"*/{session_id}.jsonl"))
    if not found:
        raise RuntimeError(f"no se encontró la sesión {session_id}")
    return found[0]


def run(name, mode="clean", model=None, dry_run=False):
    scenario = json.loads((SCENARIOS / f"{name}.json").read_text(encoding="utf-8"))
    version = plugin_version()
    work = Path(tempfile.mkdtemp(prefix="profe-nakama-benchmark-"))
    material = work / "Material de prueba"
    material.mkdir()
    for target, source in scenario.get("files", {}).items():
        shutil.copy(SCENARIOS / source, material / target)
    session_id = str(uuid.uuid4())
    base = ["--output-format", "json", "--plugin-dir", str(PLUGIN), "--permission-mode", "bypassPermissions",
            "--add-dir", str(HIDDEN)] + (CLEAN if mode == "clean" else []) + (["--model", model] if model else [])
    transcript = []
    started = time.time()
    own = False                          # True once the folder at ~/.profe-nakama is the benchmark's
    try:
        set_hidden_aside(scenario["profile"])
        own = True
        message = scenario["opening"]
        for turn in range(scenario.get("max_turns", 30)):
            transcript.append({"teacher": message})
            if dry_run:
                break
            first = ["--session-id", session_id] if turn == 0 else ["--resume", session_id]
            reply = claude(["-p", message, *first, *base], material).get("result", "")
            transcript.append({"plugin": reply})
            message = teacher_reply(scenario, reply, work)
            if message.strip().upper().startswith(DONE):
                transcript.append({"teacher": DONE})
                break
        out = OUTPUT / version / f"{name}-{mode}"
        if out.exists():
            shutil.rmtree(out)
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(material, out / "material")
        if HIDDEN.exists():
            shutil.copytree(HIDDEN, out / "hidden")
        (out / "conversation.json").write_text(json.dumps(transcript, ensure_ascii=False, indent=1), encoding="utf-8")
    finally:
        if own and HIDDEN.exists():
            shutil.rmtree(HIDDEN)            # the benchmark's folder, already copied to the output
        if ASIDE.exists() and not HIDDEN.exists():
            ASIDE.rename(HIDDEN)
        shutil.rmtree(work, ignore_errors=True)
    if dry_run:
        return {"version": version, "scenario": name, "mode": mode, "dry_run": True}
    run_ = metrics.record(session_file(session_id), version, name)
    finished = transcript[-1] == {"teacher": DONE}
    return {"version": version, "scenario": name, "mode": run_["mode"], "finished": finished,
            "minutes": round((time.time() - started) / 60, 1), "cost_usd": run_["session"]["cost_usd"],
            "turns": sum(1 for t in transcript if "plugin" in t), "output": str(OUTPUT / version / f"{name}-{mode}")}


def main(argv):
    parser = argparse.ArgumentParser(prog="benchmark_run.py", description=__doc__.split("\n\n")[0])
    parser.add_argument("scenario", help="file name in benchmarks/scenarios, without .json")
    parser.add_argument("--mode", default="clean", choices=["clean", "gentle-ai"])
    parser.add_argument("--model", help="model for the plugin session (default: Claude Code's default)")
    parser.add_argument("--dry-run", action="store_true", help="prepare and clean up without calling Claude")
    args = parser.parse_args(argv)
    print(json.dumps(run(args.scenario, args.mode, args.model, args.dry_run), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
