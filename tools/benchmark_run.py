"""Run a benchmark scenario unattended and keep its measurement (creator only; never part of the plugin).

  python3 tools/benchmark_run.py <scenario> [--mode gentle-ai|clean] [--model <model>] [--dry-run] [--no-wait] [--fresh]

A scenario (benchmarks/scenarios/<name>.json) is an invented unit and a teacher's request. The runner:
  1. sets the teacher's hidden folder (~/.profe-nakama) aside, so the run starts like a new teacher and never
     touches real data, and seeds a profile with placeholders («Nombre del docente», «Liceo de Prueba»);
  2. opens Claude Code with this repository's plugin in an empty material folder, with the creator's full setup
     (gentle-ai, the default since 2026-10-18) or in clean mode (no user settings, hooks, skills or MCP servers);
  3. answers each message as a teacher who approves everything, with a small model, until the scenario's goal
     is reached or its turn limit runs out;
  4. records the session in benchmarks/results.json for the plugin's current version and keeps the documents
     and the hidden folder in benchmarks/output/<version>/<scenario>-<mode>/ for the creator's quality review;
  5. puts the real hidden folder back, also when the run fails (and at the next start, if a run was killed).

What was made is kept in the output after every stop, a failure included. When the Claude plan's usage limit runs
out, the run saves its state, gives the real hidden folder back, waits until the limit resets and goes on in the
same session (with --no-wait it stops; running it again goes on, --fresh starts over).
"""
import argparse
import json
import re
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
- Si te pregunta si querés algo que está en lo que pediste, decí que sí.
- Si te pide datos que no tenés, decí que use lo que le parezca razonable.
- Nunca pidas nada que no esté en lo que pediste: ni otros resultados de aprendizaje ni otros documentos.
{ending}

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


def set_hidden_aside(profile, seed=None):
    """Set the real hidden folder aside and start the benchmark's own: empty with the placeholder profile, or the one
    a paused run left (seed). Returns once the folder in place is the benchmark's own, so only then may the run
    remove it."""
    if restore_hidden():
        print("Se devolvió la carpeta oculta real que había quedado apartada.", file=sys.stderr)
    if HIDDEN.exists():
        HIDDEN.rename(ASIDE)
    if seed and seed.is_dir():
        shutil.copytree(seed, HIDDEN)
        return
    prefs = HIDDEN / "preferences"
    prefs.mkdir(parents=True)
    (prefs / "profile.json").write_text(json.dumps(
        {"teacher": profile["teacher"], "school": profile["school"], "crest": None}, ensure_ascii=False, indent=2),
        encoding="utf-8")


class LimitReached(RuntimeError):
    """The Claude plan's usage limit ran out; reset_at says when it comes back (None when the message did not say)."""

    def __init__(self, text, reset_at):
        super().__init__(text)
        self.reset_at = reset_at


def reset_time(text, now=None):
    """When the limit resets, from Claude Code's message («… resets 3:20pm (America/Costa_Rica)»)."""
    from datetime import datetime, timedelta
    from zoneinfo import ZoneInfo
    found = re.search(r"resets\s+(\d{1,2})(?::(\d{2}))?\s*([ap]m)\s*\(([^)]+)\)", text, re.I)
    if not found:
        return None
    hour, minute, half, zone = int(found[1]) % 12, int(found[2] or 0), found[3].lower(), ZoneInfo(found[4])
    hour += 12 if half == "pm" else 0
    now = now or datetime.now(zone)
    at = now.astimezone(zone).replace(hour=hour, minute=minute, second=0, microsecond=0)
    return at if at > now else at + timedelta(days=1)


def claude(args, cwd, timeout=3600):
    result = subprocess.run(["claude", *args], cwd=cwd, capture_output=True, text=True, timeout=timeout,
                            stdin=subprocess.DEVNULL)
    if result.returncode != 0:
        said = result.stdout + result.stderr
        if re.search(r"(session|usage|rate) limit|hit your .*limit", said, re.I):
            raise LimitReached(said[-500:], reset_time(said))
        raise RuntimeError(f"claude terminó con {result.returncode}: {said[-2000:]}")
    return json.loads(result.stdout)


ENDING = "- Si lo que pediste ya está terminado y aprobado, aunque te ofrezca seguir con otra cosa, respondé exactamente: " + DONE
GO_ON = ("- Nunca des el trabajo por terminado: aprobá cada entrega, elegí la primera opción cuando te ofrezca varias "
         "y pedile que siga con lo que falta de lo que pediste.")


def goal_met(scenario, material):
    """A scenario with «expect» ends when the material folder holds every document it lists ([glob, how many]), so a
    small model never decides alone that the work is done."""
    expect = scenario.get("expect")
    if not expect:
        return None
    return all(len([f for f in material.glob(pattern) if not f.name.startswith("~$")]) >= least for pattern, least in expect)


def teacher_reply(scenario, message, cwd):
    prompt = TEACHER.format(opening=scenario["opening"], goal=scenario["goal"], message=message[-6000:],
                            ending=GO_ON if scenario.get("expect") else ENDING)
    out = claude(["-p", prompt, "--model", TEACHER_MODEL, "--output-format", "json", "--tools", "", *CLEAN,
                  "--no-session-persistence"], cwd)
    return out.get("result", "").strip()


def session_file(session_id):
    found = list((Path.home() / ".claude" / "projects").glob(f"*/{session_id}.jsonl"))
    if not found:
        raise RuntimeError(f"no se encontró la sesión {session_id}")
    return found[0]


def _session_exists(session_id):
    return any((Path.home() / ".claude" / "projects").glob(f"*/{session_id}.jsonl"))


def _keep(material, out, transcript):
    """Copy what the run has made so far into the output: the documents, the hidden folder, the conversation."""
    if (out / "material").exists():
        shutil.rmtree(out / "material")
    shutil.copytree(material, out / "material")
    if HIDDEN.exists():
        if (out / "hidden").exists():
            shutil.rmtree(out / "hidden")
        shutil.copytree(HIDDEN, out / "hidden")
    (out / "conversation.json").write_text(json.dumps(transcript, ensure_ascii=False, indent=1), encoding="utf-8")


def run(name, mode="gentle-ai", model=None, dry_run=False, wait=True, fresh=False):
    """Run a scenario to its end. When the plan's usage limit runs out, everything made so far is kept in the output
    with a state file; the run waits for the limit to reset (or, with wait=False, stops) and goes on from there.
    Running it again later also goes on from a paused state, unless fresh=True."""
    scenario = json.loads((SCENARIOS / f"{name}.json").read_text(encoding="utf-8"))
    version = plugin_version()
    out = OUTPUT / version / f"{name}-{mode}"
    state_file = out / "state.json"
    state = None
    if state_file.exists() and not fresh and not dry_run:
        state = json.loads(state_file.read_text(encoding="utf-8"))
    if state is None:
        if out.exists():
            shutil.rmtree(out)
        work = Path(tempfile.mkdtemp(prefix="profe-nakama-benchmark-"))
        state = {"session": str(uuid.uuid4()), "work": str(work), "turn": 0, "message": scenario["opening"],
                 "last_reply": None, "transcript": [], "done": False, "started": time.time()}
        material = work / "Material de prueba"
        material.mkdir()
        for target, source in scenario.get("files", {}).items():
            shutil.copy(SCENARIOS / source, material / target)
    out.mkdir(parents=True, exist_ok=True)
    work = Path(state["work"])
    material = work / "Material de prueba"
    if not material.exists():                     # the temporary folder was cleaned while paused
        shutil.copytree(out / "material", material)
    base = ["--output-format", "json", "--plugin-dir", str(PLUGIN), "--permission-mode", "bypassPermissions",
            "--add-dir", str(HIDDEN)] + (CLEAN if mode == "clean" else []) + (["--model", model] if model else [])
    transcript = state["transcript"]
    while True:
        paused = None
        own = False                      # True once the folder at ~/.profe-nakama is the benchmark's
        try:
            set_hidden_aside(scenario["profile"], out / "hidden" if state["turn"] else None)
            own = True
            while state["turn"] < scenario.get("max_turns", 30) and not state["done"]:
                if state["message"] is None:            # the limit ran out while the teacher was answering
                    state["message"] = teacher_reply(scenario, state["last_reply"], work)
                message = state["message"]
                if dry_run:
                    transcript.append({"teacher": message})
                    break
                first = ["--resume", state["session"]] if state["turn"] or _session_exists(state["session"]) \
                    else ["--session-id", state["session"]]
                reply = claude(["-p", message, *first, *base], material).get("result", "")
                transcript += [{"teacher": message}, {"plugin": reply}]
                state.update(turn=state["turn"] + 1, last_reply=reply, message=None)
                met = goal_met(scenario, material)
                if met:
                    transcript.append({"teacher": DONE})
                    state["done"] = True
                    break
                state["message"] = teacher_reply(scenario, reply, work)
                if met is False and state["message"].strip().upper().startswith(DONE):
                    state["message"] = "Aprobado. Seguí con lo que falta de lo que te pedí."
                if met is None and state["message"].strip().upper().startswith(DONE):
                    transcript.append({"teacher": DONE})
                    state["done"] = True
        except LimitReached as limit:
            paused = limit
        finally:
            _keep(material, out, transcript)
            if own and HIDDEN.exists():
                shutil.rmtree(HIDDEN)            # the benchmark's folder, already copied to the output
            if ASIDE.exists() and not HIDDEN.exists():
                ASIDE.rename(HIDDEN)
        if not paused:
            break
        state_file.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
        when = paused.reset_at
        print(f"Se acabó el límite de uso del plan; lo hecho quedó en {out}. "
              + (f"Sigue sola a las {when:%H:%M}." if when and wait else "Para seguir, volvé a correr el mismo escenario."),
              file=sys.stderr, flush=True)
        if not wait or when is None:
            return {"version": version, "scenario": name, "mode": mode, "paused": True, "turns": state["turn"],
                    "output": str(out)}
        time.sleep(max(60, (when - datetime_now(when)).total_seconds() + 120))
    if state_file.exists():
        state_file.unlink()
    shutil.rmtree(work, ignore_errors=True)
    if dry_run:
        return {"version": version, "scenario": name, "mode": mode, "dry_run": True}
    run_ = metrics.record(session_file(state["session"]), version, name)
    return {"version": version, "scenario": name, "mode": run_["mode"], "finished": state["done"],
            "minutes": round((time.time() - state["started"]) / 60, 1), "cost_usd": run_["session"]["cost_usd"],
            "turns": state["turn"], "output": str(out)}


def datetime_now(like):
    from datetime import datetime
    return datetime.now(like.tzinfo)


def main(argv):
    parser = argparse.ArgumentParser(prog="benchmark_run.py", description=__doc__.split("\n\n")[0])
    parser.add_argument("scenario", help="file name in benchmarks/scenarios, without .json")
    parser.add_argument("--mode", default="gentle-ai", choices=["gentle-ai", "clean"])
    parser.add_argument("--model", help="model for the plugin session (default: Claude Code's default)")
    parser.add_argument("--dry-run", action="store_true", help="prepare and clean up without calling Claude")
    parser.add_argument("--no-wait", action="store_true",
                        help="when the plan's usage limit runs out, stop instead of waiting for it to reset")
    parser.add_argument("--fresh", action="store_true", help="start over instead of going on from a paused run")
    args = parser.parse_args(argv)
    print(json.dumps(run(args.scenario, args.mode, args.model, args.dry_run, not args.no_wait, args.fresh),
                     ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
