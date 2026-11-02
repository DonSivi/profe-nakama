"""Benchmarks of profe-nakama per version and per component, for the creator only (never part of the plugin).

Reads the session files Claude Code already writes (~/.claude/projects/<folder>/<session>.jsonl, plus the
subagents of that session) and measures, for each component (the skill that was active):
  consumption  tokens by kind and by model; the session cost in USD
  time         seconds of model and script work, without the time a person takes to answer
  retries      a failed tool call followed by another call of the same tool
  rejections   a validator (check_pages, pptx_checks, diagnosis, deliver) that found a document breaking a rule
  duplicates   the same command run again after it already worked (checking again is not one)
  repeated     a document built again after a validator rejected its previous build (the user's rejections come
               from the verdicts); built again after new content (a new RA part, or a new RA's text) it is the next
               version; built again with neither in between it is a «rebuild», counted apart
  attribution  how each message's skill was found: named by Claude Code, by the document it works on, or carried
  iterations   messages from the person while that component was active
  models       the model of each message, its effort level and its thinking tokens
Work belongs to the skill whose document it touches (its script or its folder), else to the skill loaded last (by name
or with the Skill tool): so the summary of the Antología is clover's (component «Resumen»). Chopper and kuma keep theirs.
The timeline is split into «arranque» (before the first learning outcome), one part per RA (named in a tool's command,
path or a skill's instructions, one after the other, never back) and «cierre» (from the first summary, presentation,
project, exam or plan work on): each part keeps its own figures per component, so N learning outcomes are really measured.

Usage:
  python3 tools/metrics.py collect <session.jsonl> [<session.jsonl> …] [--version Alfa|Beta|1.0.0 --scenario <tema>] [--alfa]
      print the measurement as JSON. A topic made over several sessions is collected in one call: its sessions add up
      into one run, with its RA parts in order. With --version, keep it in benchmarks/results.json as that version's run
      of that topic (measuring it again replaces it). --alfa keeps it only as a reference («Alfa»): never compared with
      stable versions, never in the README.
  python3 tools/metrics.py verdict --version 1.0.0 --scenario <tema> --component robin --first-try no
      --corrections 2 --issues 0 [--note "…"] [--mode clean]
      keep the creator's quality verdict on a finished component (the corrections count as repeated work)
  python3 tools/metrics.py report
      write docs/index.html (the GitHub Pages panel) and the summary in README.md (latest stable version against the three before it)
"""
import json
import re
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

COMPONENTS = {
    "luffy": "Orquestación", "robin": "Antología", "clover": "Resumen", "usopp": "Cuestionarios", "brook": "Prácticas",
    "sanji": "Proyecto", "zoro": "Examen", "nami": "Presentación", "imagenes": "Imágenes de la presentación",
    "franky": "Planeamiento",
    "chopper": "Diagnóstico", "kuma": "Limpieza",
}
OTHER = "otros"          # work outside any profe-nakama skill (startup, the harness, other skills)
SYSTEM_PROMPT = re.compile(r"^\s*<(task-notification|system-reminder|local-command|command-|bash-)")
# The plugin's validators: they end with an error when a document breaks a rule, so the component has to redo it.
CHECK = re.compile(r"scripts/(?:check_pages|pptx_checks|diagnosis|deliver)\.py\b")
# Work on the summary: its rules, its generator, or a path in its folder (resumen/ for the teacher, summary/ in the topic).
SUMMARY = re.compile(r"references/summary\.md|scripts/summary_docx\.py|(?:^|[\s\"'/])(?:resumen|summary)/")
NOT_A_MODEL = {"<synthetic>", "?"}       # records Claude Code writes for an API error
# US$ per million tokens: input, output, cache read, cache write for 5 minutes, cache write for 1 hour (writes cost
# 1.25× and 2× the input). Used when the session holds no cost record (Claude Code stopped writing it in 2.1.3xx);
# it reproduced to the cent the cost Claude Code had recorded for the earlier automatic runs.
PRICES = {
    "claude-opus-5-5": (4.0, 20.0, 0.20, 5.0, 8.0),
    "claude-opus-5": (5.0, 25.0, 0.50, 6.25, 10.0),
    "claude-fable-5-1": (10.0, 50.0, 0.25, 12.5, 20.0),
    "claude-sonnet-5-5": (2.0, 10.0, 0.20, 2.5, 4.0),
    "claude-haiku-5-5": (0.10, 0.50, 0.01, 0.125, 0.20),
}


def message_cost(model, usage):
    """The price of one API message from its usage, or None when the model has no price here."""
    if model not in PRICES:
        return None
    p_in, p_out, p_read, p_5m, p_1h = PRICES[model]
    write = usage.get("cache_creation_input_tokens", 0)
    split = usage.get("cache_creation") or {}
    w5, w1 = split.get("ephemeral_5m_input_tokens"), split.get("ephemeral_1h_input_tokens")
    if w5 is None and w1 is None:
        w5, w1 = 0, write          # Claude Code caches for one hour
    return (usage.get("input_tokens", 0) * p_in + usage.get("output_tokens", 0) * p_out
            + usage.get("cache_read_input_tokens", 0) * p_read + (w5 or 0) * p_5m + (w1 or 0) * p_1h) / 1e6
# Any document a command names, quoted (it may hold spaces) or not.
ANY_DOCUMENT = re.compile(r""""([^"]+\.(?:docx|pptx))"|'([^']+\.(?:docx|pptx))'|([^"'\s=(]+\.(?:docx|pptx))\b""")
# The plugin's generators, and the topic's own build scripts (build_ra1.py, build_deck.py): a command that runs or imports
# one builds the documents it names, in a pipeline or a heredoc.
GENERATOR = re.compile(r"\b(?:anthology_docx|finish_anthology|practice_docx|questionnaire_docx|summary_docx|exam_docx|"
                       r"project_docx|teaching_plan_docx|presentation_pptx|pptx_merge|pptx_engine)\b|\bbuild_\w+\.py\b")
# What the validators print when a document breaks a rule; the model often runs them from its own scripts, which end
# well even when the check failed: check_pages «FALLA …», pptx_checks «<problem>: N», diagnosis «<category>: N hallazgo(s)»,
# the delivery gate (deliver.py) and pptx_checks «NO APROBADO …».
CHECK_FAILED = re.compile(r"(?m)^\s*(?:FALLA|FAIL|NO APROBADO)\b|^(?:Texto que no entra en su caja|Tamaño de letra menor al mínimo|"
                          r"Formas encimadas o fuera de la diapositiva|Contenido no centrado en su contenedor|"
                          r"Etiquetas fuera del borde de la pantalla|Términos fuera del alcance de la unidad|"
                          r"Elementos que entran «con anterior»): [1-9]\d*\s*$|^[^\n:]+: [1-9]\d* hallazgo\(s\)\s*$")


def named_documents(command):
    """Every document a command names, once each, in order."""
    return list(dict.fromkeys(next(g for g in groups if g) for groups in ANY_DOCUMENT.findall(command)))


def _result_text(block):
    content = block.get("content")
    if isinstance(content, list):
        return "\n".join(c.get("text", "") for c in content if isinstance(c, dict))
    return content if isinstance(content, str) else ""


# The text of a new learning outcome: a document built again after it is the next version, not repeated work.
RA_SOURCE = re.compile(r"(?:^|[\s\"'/>])ra\d+\.md\b")


def read_session(path):
    """The session's records in time order, its subagents' records included (marked as sidechain)."""
    return read_sessions([path])


def _agent_type(transcript):
    """The subagent a transcript belongs to, from the sidecar Claude Code writes beside it (agent-<id>.meta.json)."""
    meta = transcript.with_name(transcript.stem + ".meta.json")
    try:
        data = json.loads(meta.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return next((data[k] for k in ("agentType", "subagentType", "subagent_type", "agentName", "name") if data.get(k)), None)


def _within(r, windows):
    return any(start <= _time(r) <= end for start, end in windows)


def read_sessions(paths, exclude=()):
    """The records of every session of one topic, in time order: a real project spans several sessions.
    `exclude`: (start, end) ISO times whose records are left out, in the session and its subagents alike: what a
    development error made the plugin spend never reaches the measurement (creator, 2026-11-02)."""
    windows = [tuple(datetime.fromisoformat(x.replace("Z", "+00:00")).timestamp() for x in w) for w in exclude]
    records = []
    for path in map(Path, paths):
        for f in [path] + sorted((path.parent / path.stem / "subagents").glob("*.jsonl")):
            agent = _agent_type(f) if f != path else None
            for line in f.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    r = json.loads(line)
                    r["_sub"], r["_session"] = f != path, str(path)
                    if agent:
                        r["_agent"] = agent
                    records.append(r)
    records = [r for r in records if not (windows and r.get("timestamp") and _within(r, windows))]
    return sorted((r for r in records if r.get("timestamp")), key=lambda r: r["timestamp"]), records


def component(skill):
    """«profe-nakama:robin» or «robin» → «robin»; any other skill, or none → «otros»."""
    name = (skill or "").split(":")[-1]
    return name if name in COMPONENTS else OTHER


def _time(r):
    return datetime.fromisoformat(r["timestamp"].replace("Z", "+00:00")).timestamp()


def _prompt_text(r):
    """The text of a message that starts a turn (a person's, or the harness's: a notification, a usage limit
    that reset), or None."""
    if r.get("type") != "user" or r.get("_sub"):
        return None
    content = r.get("message", {}).get("content")
    if isinstance(content, list):
        if any(c.get("type") == "tool_result" for c in content):
            return None
        content = " ".join(c.get("text", "") for c in content if c.get("type") == "text")
    return content if isinstance(content, str) and content.strip() else None


def _human(r):
    text = None if r.get("isMeta") else _prompt_text(r)
    return bool(text) and not SYSTEM_PROMPT.match(text)


def _blank():
    return {"messages": 0, "input_tokens": 0, "output_tokens": 0, "cache_read_tokens": 0, "cache_write_tokens": 0,
            "tokens_by_model": {}, "tool_calls": 0, "tool_errors": 0, "check_rejections": 0, "retries": 0, "duplicates": 0,
            "regenerated_documents": 0, "rebuilds": 0, "failed_checks": 0, "tool_seconds": 0.0, "active_seconds": 0.0, "iterations": 0,
            "models": {}, "efforts": {}, "thinking_tokens": 0}


# A document belongs to the skill that makes it: work on it is that skill's, whoever was loaded last (in a long session
# Claude Code loads each skill once and names it only then). Chopper and kuma touch every document and keep their work.
# The deck's photo stage, measured apart from the rest of the deck (creator, 2026-10-26: «medir el costo de esta etapa
# por separado en el panel»): its rules and its photo tool.
IMAGES = re.compile(r"references/images\.md|scripts/free_images\.py")
OWNERS = [("clover", SUMMARY), ("imagenes", IMAGES)] + [(name, re.compile(rx)) for name, rx in [
    ("robin", r"scripts/(?:anthology_docx|finish_anthology)\.py|/book\.md\b|(?:^|[\s\"'/])ra\d+\.md\b|antolog[ií]a/"),
    ("usopp", r"scripts/questionnaire_docx\.py|cuestionarios/|/questionnaires?/"),
    ("brook", r"scripts/practice_docx\.py|pr[aá]cticas/|/practices/"),
    ("sanji", r"scripts/project_docx\.py|(?:^|[\s\"'/])proyectos?/|/project/"),
    ("zoro", r"scripts/exam_docx\.py|(?:^|[\s\"'/])ex[aá]men(?:es)?/|/exam/"),
    ("nami", r"scripts/(?:presentation_pptx|pptx_merge)\.py|presentaci[oó]n/|/presentation/"),
    ("franky", r"scripts/teaching_plan_docx\.py|planeamiento/|/teaching[-_]plan/"),
]]
KEEP_THEIR_WORK = {"chopper", "kuma"}
# The learning outcome being worked on, named in a tool's command, path or a skill's instructions (never in the text a
# tool writes, which may list every outcome).
RA_MARK = re.compile(r"\bRA ?(\d{1,2})\b|[Rr]esultado de aprendizaje (\d{1,2})\b|(?:^|[\s\"'/_])ra(\d{1,2})(?:\.md\b|\b)")
# After the last outcome: the summary, the presentation, the project, the exam and the plan.
CLOSING = {"clover", "nami", "imagenes", "sanji", "zoro", "franky"}
SEGMENT_FIGURES = ("messages", "input_tokens", "output_tokens", "cache_read_tokens", "cache_write_tokens", "tool_calls",
                   "tool_errors", "check_rejections", "failed_checks", "retries", "duplicates", "regenerated_documents", "rebuilds", "tool_seconds",
                   "active_seconds", "iterations")


def _tool_texts(message):
    """(tool name, the command, path or skill instructions) of each tool a message calls."""
    for block in message.get("content") or []:
        if block.get("type") == "tool_use":
            args = block.get("input") or {}
            yield block["name"], args, " ".join(str(args.get(k, "")) for k in ("command", "file_path", "path",
                                                                               "notebook_path", "skill", "args"))


def _owner(message):
    """The skill whose document an assistant message works on, or None."""
    for name, _, text in _tool_texts(message):
        if name == "Skill":
            continue
        for owner, pattern in OWNERS:
            if pattern.search(text):
                return owner
    return None


def _ra_marks(message):
    return {int(n) for _, _, text in _tool_texts(message) for g in RA_MARK.findall(text) for n in g if n}


def _merge(into, part):
    for k, x in part.items():
        if isinstance(x, dict):
            _add_counts(into.setdefault(k, {}), x)
        else:
            into[k] = into.get(k, 0) + x


def _add_counts(counts, more):
    for k, n in more.items():
        counts[k] = counts.get(k, 0) + n


def measure(timeline, everything=None):
    everything = everything if everything is not None else timeline
    parts = defaultdict(_blank)     # (segment, component) → figures; segment: "arranque", 1..n (the RA), "cierre"
    current = OTHER                 # the component at work
    loaded = None                   # the skill Claude Code loaded last
    segment = "arranque"
    seen_ids, tools, calls = set(), {}, defaultdict(list)
    commands = defaultdict(int)
    # Each document built: the part of the run it was built in, the RA texts written by then, and whether a validator
    # rejected it since. Building it again counts as repeated work only after a rejection; after new content (a new RA
    # part, or a new RA's text) it is the next version; with nothing in between it is a «rebuild», kept apart.
    documents, sources, last_built = {}, 0, {}
    found = {"named": 0, "document": 0, "carried": 0}       # how each message's skill was found
    priced, unpriced = 0.0, set()                           # the cost from the tokens, and the models with no price
    prev = None
    session = None
    for r in timeline:
        if not r.get("_sub") and r.get("_session") != session:
            # A new session starts with no skill at work: the previous session's last skill does not carry over.
            if session is not None:
                current, loaded = OTHER, None
            session = r.get("_session")
        kind = r.get("type")
        msg = r.get("message") or {}
        # A crew subagent (profe-nakama:<name>) works for its own skill, whatever luffy's conversation is doing.
        crew = component(r.get("_agent")) if r.get("_agent") and component(r.get("_agent")) != OTHER else None
        if kind == "assistant":
            # Claude Code names the skill only in the turn that loaded it: a message without one stays with the
            # current component; a message of another skill is not profe-nakama's work.
            skill = r.get("attributionSkill")
            if skill and not r["_sub"] and skill != loaded:
                loaded, current = skill, component(skill)
            owner = _owner(msg) if not crew else None
            if owner and current not in KEEP_THEIR_WORK:
                current = owner
            if msg.get("id") not in seen_ids:
                found["document" if owner and current == owner else "named" if skill else "carried"] += 1
            if current in CLOSING:
                segment = "cierre"
            elif segment != "cierre":
                marks = _ra_marks(msg)
                at = 0 if segment == "arranque" else segment
                if marks and max(marks) > at:
                    segment = min(max(marks), at + 1)      # one learning outcome after the other, never back
        owner = crew or current
        here = parts[(segment, owner)]
        if kind in ("assistant", "user"):
            # Time between two messages belongs to whoever worked in it. The wait before a new turn (a person's
            # answer, or an idle session the harness wakes up later) is not work, and neither are the bookkeeping
            # records Claude Code writes in between (attachments, summaries, links).
            if prev is not None and _prompt_text(r) is None:
                here["active_seconds"] += max(0.0, _time(r) - _time(prev))
            prev = r
        if _human(r):
            here["iterations"] += 1
            continue
        if kind == "assistant":
            if msg.get("id") not in seen_ids:          # one record per content block: count the message once
                seen_ids.add(msg.get("id"))
                c, u = here, msg.get("usage") or {}
                c["messages"] += 1
                c["input_tokens"] += u.get("input_tokens", 0)
                c["output_tokens"] += u.get("output_tokens", 0)
                c["cache_read_tokens"] += u.get("cache_read_input_tokens", 0)
                c["cache_write_tokens"] += u.get("cache_creation_input_tokens", 0)
                model = msg.get("model", "?")
                if model not in NOT_A_MODEL:
                    paid = message_cost(model, u)
                    if paid is None:
                        unpriced.add(model)
                    else:
                        priced += paid
                c["tokens_by_model"][model] = c["tokens_by_model"].get(model, 0) + u.get("input_tokens", 0) + \
                    u.get("output_tokens", 0) + u.get("cache_read_input_tokens", 0) + u.get("cache_creation_input_tokens", 0)
                if model not in NOT_A_MODEL:
                    c["models"][model] = c["models"].get(model, 0) + 1
                    effort = r.get("effort")
                    if effort:
                        c["efforts"][effort] = c["efforts"].get(effort, 0) + 1
                c["thinking_tokens"] += (u.get("output_tokens_details") or {}).get("thinking_tokens", 0)
            for block in msg.get("content") or []:
                if block.get("type") == "tool_use":
                    tools[block["id"]] = (segment, owner, block["name"], block.get("input") or {}, _time(r))
                    here["tool_calls"] += 1
                    called = component((block.get("input") or {}).get("skill")) if block["name"] == "Skill" else OTHER
                    if called != OTHER and not r["_sub"]:
                        loaded, current = block["input"]["skill"], called     # the skill works from the next message
        elif kind == "user" and isinstance(msg.get("content"), list):
            for block in msg["content"]:
                if block.get("type") != "tool_result" or block.get("tool_use_id") not in tools:
                    continue
                seg, who, name, args, started = tools.pop(block["tool_use_id"])
                c = parts[(seg, who)]
                c["tool_seconds"] += max(0.0, _time(r) - started)
                failed = bool(block.get("is_error"))
                history = calls[who]
                if history and history[-1][1] and history[-1][0] == name:
                    c["retries"] += 1          # the previous call of this component failed and the same tool ran again
                history.append((name, failed))
                command = " ".join(str(args.get("command", "")).split()) if name == "Bash" else ""
                # A validator rejected a document: it ended with an error, or a script printed its failure.
                rejected = name == "Bash" and ((failed and CHECK.search(command)) or CHECK_FAILED.search(_result_text(block)))

                def reject():
                    c["check_rejections"] += 1
                    for doc in named_documents(command) or ([last_built[who]] if who in last_built else []):
                        if doc in documents:
                            documents[doc]["rejected"] = True
                if failed:
                    c["tool_errors"] += 1
                    if rejected:
                        c["failed_checks"] += 1
                        reject()
                    continue
                path = str(args.get("file_path", "")) if name in ("Write", "Edit", "MultiEdit") else \
                    command if name == "Bash" and ">" in command else ""
                if RA_SOURCE.search(path):
                    sources += 1
                if name == "Bash":
                    commands[(who, command)] += 1
                    if commands[(who, command)] > 1 and not CHECK.search(command):
                        c["duplicates"] += 1
                    built = named_documents(command) if GENERATOR.search(command) else []
                    previous = [documents.get(doc) for doc in built]
                    if any(b and b["rejected"] for b in previous):
                        c["regenerated_documents"] += 1         # one redo per command, however many files it rebuilds
                    elif any(b and b["segment"] == seg and b["sources"] == sources for b in previous):
                        c["rebuilds"] += 1
                    for doc in built:
                        documents[doc] = {"who": who, "segment": seg, "sources": sources, "rejected": False}
                    if built:
                        last_built[who] = built[0]
                    if rejected:
                        reject()
    comps = defaultdict(_blank)
    for (_, name), c in parts.items():
        _merge(comps[name], c)
    for c in comps.values():
        c["tool_seconds"] = round(c["tool_seconds"], 1)
        c["active_seconds"] = round(c["active_seconds"], 1)

    def slim(seg):
        return {name: {k: round(c[k], 1) if isinstance(c[k], float) else c[k] for k in SEGMENT_FIGURES}
                for (s, name), c in sorted(parts.items(), key=lambda kv: kv[0][1]) if s == seg}
    # Always the price of the tokens: Claude Code stops recording the cost partway (2.1.310), so its last record
    # leaves out the later work; never a missing cost taken as zero.
    if not unpriced:
        cost, cost_source = round(priced, 4), "tokens"
    else:
        raise SystemExit("No se puede calcular el costo: no hay precio para " + ", ".join(sorted(unpriced))
                         + ". Agregalo a PRICES en tools/metrics.py.")
    turns = [r.get("durationMs", 0) for r in everything
             if r.get("type") == "system" and r.get("subtype") == "turn_duration" and not r.get("_sub")]
    return {"session": {"cost_usd": cost, "cost_source": cost_source,
                        # headless runs write no turn times: then the components' own time
                        "active_seconds": round(sum(turns) / 1000 if turns else
                                                sum(c["active_seconds"] for c in comps.values()), 1),
                        "gentle_ai": uses_gentle_ai(everything), "attribution": found,
                        "claude_code": next((r["version"] for r in everything if r.get("version")), None)},
            "components": {k: comps[k] for k in sorted(comps)},
            "segments": {"arranque": slim("arranque"),
                         "ras": [{"n": n, "components": slim(n)} for n in sorted({s for s, _ in parts if isinstance(s, int)})],
                         "cierre": slim("cierre")}}


def uses_gentle_ai(records):
    """gentle-ai's orchestrator instructions are loaded with the session's CLAUDE.md files."""
    for r in records:
        if r.get("type") == "attachment" and (r.get("attachment") or {}).get("type") == "instructions":
            if "Agent Teams" in json.dumps(r["attachment"], ensure_ascii=False):
                return True
    return False


ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "benchmarks" / "results.json"


class NotFound(Exception):
    """No measured run for that version, scenario and mode."""


def version_key(version):
    """«1.2.0» → (1, 2, 0). «Alfa» (the creator's manual run before the fixes) sorts first, then «Beta» (the manual run
    with every fix applied), then the numbered versions."""
    return {"alfa": (-2,), "beta": (-1,)}.get(version.lower()) or tuple(int(x) for x in re.findall(r"\d+", version)[:3])


def load(path=RESULTS):
    path = Path(path)
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"runs": []}


def _write(data, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    data["runs"].sort(key=lambda r: (version_key(r["version"]), r["scenario"], r["mode"]))
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def record(session, version, scenario, path=RESULTS, alfa=False, alfa_reason=None, exclude=()):
    """Measure a topic's sessions (one file, or the list of every session of the topic) and keep them as one run of that
    version, scenario (the topic) and mode (clean or gentle-ai).
    Measuring the same version again replaces its run; its quality verdicts are kept. An «Alfa» run is kept only as a
    reference: the reports never compare it with other versions nor publish it."""
    timeline, everything = read_sessions(session if isinstance(session, (list, tuple)) else [session], exclude)
    measured = measure(timeline, everything)
    mode = "gentle-ai" if measured["session"]["gentle_ai"] else "clean"
    run = {"version": version, "scenario": scenario, "mode": mode,
           "date": timeline[0]["timestamp"][:10] if timeline else None,
           "session": measured["session"], "components": measured["components"],
           "segments": measured["segments"], "quality": {}, "alfa": bool(alfa)}
    if alfa and alfa_reason:
        run["alfa_reason"] = alfa_reason
    data = load(path)
    for old in data["runs"]:
        if (old["version"], old["scenario"], old["mode"]) == (version, scenario, mode):
            run["quality"] = old.get("quality", {})
            data["runs"].remove(old)
            break
    data["runs"].append(run)
    _write(data, path)
    return run


def set_verdict(version, scenario, component_name, first_try, corrections, issues, note="", mode="gentle-ai",
                path=RESULTS):
    """The creator's verdict on a finished component: approved at the first try or after some corrections, and
    how many problems the final document still had."""
    if component_name not in COMPONENTS:
        raise NotFound(f"componente desconocido: {component_name}")
    data = load(path)
    run = next((r for r in data["runs"] if (r["version"], r["scenario"], r["mode"]) == (version, scenario, mode)), None)
    if run is None:
        raise NotFound(f"no hay medición de {version} / {scenario} / {mode}")
    run["quality"][component_name] = {"first_try": first_try, "corrections": corrections, "issues": issues,
                                      "note": note}
    _write(data, path)
    return run


def main(argv):
    import argparse
    parser = argparse.ArgumentParser(prog="metrics.py", description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    c = sub.add_parser("collect", help="print the measurement of a session as JSON")
    c.add_argument("session", nargs="+", help="every session file of the topic")
    c.add_argument("--version", help="also keep it as the run of this plugin version")
    c.add_argument("--scenario", default="manual", help="scenario name (default: manual)")
    c.add_argument("--alfa", action="store_true", help="keep it as an «Alfa» run: a reference, never compared")
    c.add_argument("--alfa-reason", help="why the run is a reference only, in Spanish")
    c.add_argument("--exclude", nargs=2, action="append", default=[], metavar=("START", "END"),
                   help="leave out what was spent between these two ISO times (a development error); repeatable")
    c.add_argument("--results", default=str(RESULTS))
    v = sub.add_parser("verdict", help="keep the creator's quality verdict on a finished component")
    v.add_argument("--version", required=True)
    v.add_argument("--scenario", required=True)
    v.add_argument("--component", required=True, choices=sorted(COMPONENTS))
    v.add_argument("--first-try", required=True, choices=["yes", "no"])
    v.add_argument("--corrections", type=int, default=0)
    v.add_argument("--issues", type=int, default=0, help="problems left in the final document")
    v.add_argument("--note", default="")
    v.add_argument("--mode", default="gentle-ai", choices=["gentle-ai", "clean"])
    v.add_argument("--results", default=str(RESULTS))
    r = sub.add_parser("report", help="write docs/index.html and the README summary")
    r.add_argument("--results", default=str(RESULTS))
    r.add_argument("--html", default=str(ROOT / "docs" / "index.html"))
    r.add_argument("--readme", default=str(ROOT / "README.md"))
    args = parser.parse_args(argv)
    if args.command == "collect":
        if args.version:
            out = record(args.session, args.version, args.scenario, args.results, args.alfa, args.alfa_reason,
                         args.exclude)
        else:
            out = measure(*read_sessions(args.session, args.exclude))
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0
    if args.command == "verdict":
        try:
            set_verdict(args.version, args.scenario, args.component, args.first_try == "yes", args.corrections,
                        args.issues, args.note, args.mode, args.results)
        except NotFound as missing:
            print(missing, file=sys.stderr)
            return 3
        return 0
    import benchmark_report
    runs = [benchmark_report.fair(r) for r in load(args.results)["runs"]]   # without the creator's environment
    benchmark_report.write_html(runs, args.html)
    benchmark_report.update_readme(runs, args.readme)
    print(args.html)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
