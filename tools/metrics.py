"""Benchmarks of profe-nakama per version and per component, for the creator only (never part of the plugin).

Reads the session files Claude Code already writes (~/.claude/projects/<folder>/<session>.jsonl, plus the
subagents of that session) and measures, for each component (the skill that was active):
  consumption  tokens by kind and by model; the session cost in USD
  time         seconds the plugin works, never a wait for the teacher (TIME RULE below)
  retries      a failed tool call followed by another call of the same tool
  rejections   a validator (check_pages, pptx_checks, diagnosis, deliver) that found a document breaking a rule
  duplicates   the same command run again after it already worked (checking again is not one)
  repeated     a document built again after a validator rejected its previous build; built again after new content
               (a new RA part, or a new RA's text) it is the next version; built again with neither in between it is
               a «rebuild», counted apart. The creator's requests come from the verdicts (REWORK RULE below)
  attribution  how each message's skill was found: named by Claude Code, by its crew agent, by the document a helper
               subagent works on, or carried
  iterations   messages from the person while that component was active
  models       the model of each message, its effort level and its thinking tokens

WHO RULE (creator, 2026-11-20, nota 86 (2): «VA A MEDIR BIEN TODO»)
  A message of the session itself belongs to the skill the session loaded (by name, or with the Skill tool): luffy, or
  chopper and kuma when the teacher calls them; never to the owner of a document it touches. A crew subagent
  (profe-nakama:<name>) works for its own skill. A helper subagent outside the crew works for the owner of the document
  it last touched (its script or its folder: so a helper's summary work is clover's, component «Resumen»), else for the
  session's skill. Chopper and kuma keep theirs.

RA RULE (creator, 2026-11-21: per-RA figures are part of «VA A MEDIR BIEN TODO»)
  The work is split by what it is about, not by when it happened (a teacher may make every Antología first and every
  deck later): one part per learning outcome, «arranque» and «cierre». A subagent whose handoff (the short
  description luffy gave it, in its sidecar) names one RA works for that RA, whatever it reads; with no RA in its
  handoff, the RA its first prompt names alone; else, like the session itself, the RA its own tools last named alone
  (a command, a path, a launched subagent's description, a question to the teacher). The unit's own documents (exam,
  project, plan: UNIT_WORK) are about every RA and go to «cierre», as does luffy's work once it turns to them. Work
  with no RA evidence is «arranque» before the first RA's work and «cierre» after it. Each part keeps its own figures
  per component and its own clock time, so N learning outcomes are really measured.

TIME RULE (the same for every version; creator, 2026-11-20: «solo debía contar las horas reales»; 2026-11-21: «El tema
no es un número, es la capacidad real de poder saber cuándo se está trabajando y cuándo no»)
  Each conversation is a thread: the session's own, and each subagent's transcript. Every gap between two consecutive
  messages of one thread is classified by evidence, never by its length:
    work, counted for the component at the later message:
      - the model writing its next message (after a tool result, a prompt or its own previous message);
      - a tool running, from its call to its result, when Claude Code recorded that the settings allowed it
        (permissionDecision.source «config», «hook»…), however long it ran;
      - the work before the teacher pressed Esc («[Request interrupted by user…]»);
      - a compaction, for the seconds its compact_boundary record says it took (compactMetadata.durationMs); the rest
        of the gap before it is idle time (an automatic compaction lands when the next turn starts). With no recorded
        length it is work in the middle of a turn and unclassified after the turn ended;
      - a subagent the session waited for (Agent or Task called in the foreground, or a blocking TaskOutput) when no
        subagent transcript worked meanwhile; with a transcript, its work is counted there, once (see below);
    a wait, never counted:
      - a user message that is not a tool result: the teacher typed something (with or without images), the harness
        woke an idle session (a background task notification, a usage limit that reset), a command such as /compact,
        or a subagent was messaged again after it stopped. Idle hours or days before any of them never count;
      - the answer to a question (AskUserQuestion or ExitPlanMode), whatever Claude Code records with it;
      - a tool the teacher had to allow or refused (permissionDecision.source «user_…», or the result «The user doesn't
        want to proceed…»): the wait for the click and the tool's run cannot be told apart, so both are left out;
      - a subagent the session waited for while a subagent transcript worked: that transcript holds the work;
      - anything after Claude Code wrote the end of the thread's turn (turn_duration, stop_hook_summary,
        away_summary) until a new message proves work («idle»);
    unclassified, never counted and never a stop: a tool result with no permission record at all (an older Claude Code),
      where nothing proves whether the tool ran or the teacher decided. Each such gap longer than zero is listed as
      «tiempo sin clasificar» (seconds, transcript, start, end) in collect, on the page and in the README, to look at.
  A proven stretch of work longer than LONG_TASK (30 minutes) is counted and listed as «tarea de más de 30 minutos»,
  something to act on, never a stop. Records of other kinds (attachments, hooks, turn durations, summaries) are not
  messages. Claude Code's turn_duration is never used: it includes the wait for a question's answer. A record copied
  into several session files (a resumed or forked session) counts once, by its uuid.
  Teacher messages (teacher_messages, iterations) are only what the teacher typed or answered: never the harness's
  messages, a compaction summary or the mark Esc leaves.
  The real hours (wall_seconds, the page's and README's «Tiempo») are the clock time during which at least one thread
  worked; each moment of it goes in equal shares to the parts (arranque, each RA, cierre) working at that moment, so
  the parts' clocks add up exactly to it; active_seconds is the sum of each component's own work (subagents working at the same time add up), which
  is what each component shows; span_seconds runs from the first to the last message.

REWORK RULE (the same for every version; creator, 2026-11-20: «como en una cuentas rehechos mios y en otra no?»)
  A rework is a document the plugin had to make again, and only that:
    - automatic: the plugin built a document again after one of its validators rejected it (regenerated_documents,
      read from the session);
    - requested: each message in which the creator, after the plugin delivered a component's document, asked the plugin
      to change or redo it (verdict --redo-requests <moment> …).
  The creator's own edits to the document (verdict --hand-edits <moment> …: each message in which he said he fixed it
  by hand) are never reworks: they are kept and shown apart. Each moment must be a teacher message or answer of the
  measured sessions (the run keeps them in teacher_messages), come after that component first worked (first_work),
  and count once in the whole run, so the count can always be checked against the sessions. Every verdict writes --redo-requests, --hand-edits (with no moment when there was
  none) and --issues; «approved at the first try» means no redo request and no hand edit.

STOPS: collect and report stop, and nothing is kept or published, only for numbers that cannot be: a negative figure,
  figures that do not add up (components against the session, parts against each component, each part's clock against
  the session's), clock time beyond the session's span or beyond the summed work, a component's clock beyond the
  session's, more work than a component's conversations could do, a run measured another way (METHOD), or a verdict
  that does not follow the REWORK RULE.

Usage:
  python3 tools/metrics.py collect <session.jsonl> [<session.jsonl> …] [--version Beta|1.0.0 --scenario <tema>]
      print the measurement as JSON. A topic made over several sessions is collected in one call: its sessions add up
      into one run, with its RA parts in order. With --version, keep it in benchmarks/results.json as that version's run
      of that topic (measuring it again replaces it). The first measured version is «Beta».
  python3 tools/metrics.py verdict --version 1.0.0 --scenario <tema> --component robin
      --redo-requests 2026-11-20T15:54:02Z … --hand-edits --issues 0 [--note "…"] [--mode clean]
      keep the creator's quality verdict on a finished component (REWORK RULE)
  python3 tools/metrics.py report
      check every stored run (plausibility_problems), then write docs/index.html (the GitHub Pages panel) and the summary
      in README.md (latest stable version against the three before it)
"""
import bisect
import json
import re
import sys
from collections import defaultdict
from datetime import datetime, timezone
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


def _meta(transcript):
    """The sidecar Claude Code writes beside a subagent's transcript (agent-<id>.meta.json), or {}."""
    try:
        data = json.loads(transcript.with_name(transcript.stem + ".meta.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _agent_type(transcript):
    """The subagent a transcript belongs to, from its sidecar."""
    data = _meta(transcript)
    return next((data[k] for k in ("agentType", "subagentType", "subagent_type", "agentName", "name") if data.get(k)), None)


def _within(r, windows):
    return any(start <= _time(r) <= end for start, end in windows)


def read_sessions(paths, exclude=()):
    """The records of every session of one topic, in time order: a real project spans several sessions.
    `exclude`: (start, end) ISO times whose records are left out, in the session and its subagents alike: what a
    development error made the plugin spend never reaches the measurement (creator, 2026-11-02)."""
    windows = [tuple(datetime.fromisoformat(x.replace("Z", "+00:00")).timestamp() for x in w) for w in exclude]
    records, seen = [], set()
    for path in map(Path, paths):
        for f in [path] + sorted((path.parent / path.stem / "subagents").glob("*.jsonl")):
            agent = _agent_type(f) if f != path else None
            handoff = str(_meta(f).get("description") or "") if f != path else ""     # what luffy asked it for
            for line in f.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    r = json.loads(line)
                    # A session resumed or forked into a new file copies the earlier records: each record counts once,
                    # by its uuid (or, with none, by its whole content), whichever file it is read from.
                    key = r.get("uuid") or json.dumps(r, sort_keys=True)
                    if key in seen:
                        continue
                    seen.add(key)
                    r["_sub"], r["_session"], r["_thread"] = f != path, str(path), str(f)
                    if agent:
                        r["_agent"] = agent
                    if handoff:
                        r["_handoff"] = handoff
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
    """A message the teacher typed: never the harness's, a compaction summary or the mark Esc leaves."""
    text = None if r.get("isMeta") or r.get("isCompactSummary") else _prompt_text(r)
    return bool(text) and not SYSTEM_PROMPT.match(text) and not INTERRUPTED.match(text)


# Tools whose result comes back when the teacher answers (TIME RULE).
QUESTION_TOOLS = {"AskUserQuestion", "ExitPlanMode"}
# Tools that run a subagent: when the session waits for one, its own transcript holds the work.
SUBAGENT_TOOLS = {"Agent", "Task"}
# Tools that block until a background task ends: a subagent (its transcript holds the work) or a command (its run is
# work no transcript holds).
BLOCKING_TOOLS = {"TaskOutput"}
# What Claude Code writes when the teacher presses Esc: the work up to that moment was real.
INTERRUPTED = re.compile(r"^\s*\[Request interrupted by user")
# What a tool result says when the teacher refused the tool at the permission prompt.
REFUSED_BY_USER = "The user doesn't want to proceed with this tool use"
# A proven stretch of work longer than this is counted (it is real work) and reported as «tarea de más de 30 minutos»,
# something to act on, never a stop (creator, 2026-11-21: «más de 20 minutos en cualquiera de las tareas es demasiado
# tiempo… lo de "frenar" me asusta»). In the Beta 3 session the longest real one was 3.9 minutes.
LONG_TASK = 30 * 60
# How far stored figures may differ from their sum: each one is rounded to a tenth of a second.
TOLERANCE_SECONDS = 1.0
# The way of measuring: a run measured another way is never compared (creator: «o ambas se miden igual o no sirve»).
METHOD = 3
WAIT_KINDS = ("message", "question", "permission", "subagent", "idle")
# What Claude Code writes when a turn ends: after it, nothing the session does is work until a new message proves it.
TURN_ENDS = {"turn_duration", "stop_hook_summary", "away_summary"}


def _text_of(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return " ".join(b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text")
    return ""


def wait_ended_by(r, tool_names):
    """What the gap before a message was (TIME RULE): None when it was work, one of WAIT_KINDS when the message ends
    a wait, «subagent?» or «blocking?» when it depends on whether a subagent transcript worked meanwhile (decided at
    the end of measure), or «unclassified» when nothing proves either (listed, never counted).
    `tool_names`: tool_use id → tool name, for the tool results."""
    if r.get("type") != "user":
        return None
    content = (r.get("message") or {}).get("content")
    results = [b for b in content if isinstance(b, dict) and b.get("type") == "tool_result"] \
        if isinstance(content, list) else []
    if not results:
        if r.get("isCompactSummary") or INTERRUPTED.match(_text_of(content)):
            return None
        return "message"
    names = {tool_names.get(b.get("tool_use_id")) for b in results}
    if names & QUESTION_TOOLS:
        return "question"
    decision = r.get("permissionDecision")
    if str((decision or {}).get("source", "")).startswith("user") or \
            any(REFUSED_BY_USER in _text_of(b.get("content")) for b in results):
        return "permission"
    if names & SUBAGENT_TOOLS and not (r.get("toolUseResult") or {}).get("isAsync"):
        return "subagent?"
    if names & BLOCKING_TOOLS:
        return "blocking?"
    if decision is None:
        # No record of who allowed the tool (an older Claude Code, or a call refused before it ran): nothing proves
        # whether the time was the tool running or the teacher deciding, so it is neither counted nor guessed.
        return "unclassified"
    return None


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
# The unit's own documents, about every learning outcome: the exam, the project and the plan (RA RULE).
UNIT_WORK = {"zoro", "sanji", "franky"}
# The learning outcome being worked on, named in a tool's command, path, a skill's instructions, a subagent's handoff or
# a question to the teacher (never in the text a tool writes, which may list every outcome).
RA_MARK = re.compile(r"\bRA ?(\d{1,2})\b|[Rr]esultado de aprendizaje (\d{1,2})\b|(?:^|[\s\"'/_])ra(\d{1,2})(?:\.md\b|\b)")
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


def ra_marks(text):
    """Every learning outcome a text names."""
    return {int(n) for g in RA_MARK.findall(text or "") for n in g if n}


def _ra_marks(message):
    """The learning outcomes the tools of a message name: commands, paths, skill instructions, the short description
    of a subagent it launches, a question it asks the teacher."""
    found = set()
    for _, args, text in _tool_texts(message):
        found |= ra_marks(text + " " + str(args.get("description", "")) + " " + json.dumps(args.get("questions", ""),
                                                                                          ensure_ascii=False))
    return found


def single(marks):
    """The one learning outcome a set names, or None when it names none or several."""
    return next(iter(marks)) if len(marks) == 1 else None


def _merge(into, part):
    for k, x in part.items():
        if isinstance(x, dict):
            _add_counts(into.setdefault(k, {}), x)
        else:
            into[k] = into.get(k, 0) + x


def _whole(x):
    """A float that is a whole number after adding shares (499.9999999) as that number; any other rounded to 0.001."""
    return int(round(x)) if abs(x - round(x)) < 1e-6 else round(x, 3)


def _scaled(figures, k):
    """A part's figures times k (dicts of counts included)."""
    return {key: ({m: n * k for m, n in x.items()} if isinstance(x, dict) else x * k) for key, x in figures.items()}


def _add_counts(counts, more):
    for k, n in more.items():
        counts[k] = counts.get(k, 0) + n


def measure(timeline, everything=None):
    everything = everything if everything is not None else timeline
    parts = defaultdict(_blank)     # (segment, component) → figures; segment: "arranque", 1..n (the RA), "cierre"
    current = OTHER                 # the component at work
    loaded = None                   # the skill Claude Code loaded last
    fixed, carry, any_ra = {}, {}, False    # each thread's RA by its handoff; the RA it last named; any RA work yet
    seen_ids, tools, calls = set(), {}, defaultdict(list)
    commands = defaultdict(int)
    # Each document built: the part of the run it was built in, the RA texts written by then, and whether a validator
    # rejected it since. Building it again counts as repeated work only after a rejection; after new content (a new RA
    # part, or a new RA's text) it is the next version; with nothing in between it is a «rebuild», kept apart.
    documents, sources, last_built = {}, 0, {}
    found = {"named": 0, "agent": 0, "document": 0, "carried": 0}     # how each message's skill was found
    priced, unpriced = 0.0, set()                           # the cost from the tokens, and the models with no price
    last, tool_names, tool_args = {}, {}, {}    # each thread's last message, every tool's name and input
    work, pending = [], []          # the stretches of work (start, end, thread, segment, component); the undecided ones
    waits = {kind: 0.0 for kind in WAIT_KINDS}
    unknown = []                    # gaps nothing proves to be work or a wait: listed, never counted
    teacher = []                    # when the teacher wrote or answered a question, in the session itself
    thread_owner = {}               # a helper subagent (not of the crew): the owner of the documents it last touched
    ended = {}                      # threads whose turn ended since their last message
    boundaries = defaultdict(list)  # each thread's compactions: (when, the seconds Claude Code says it took)
    for r in timeline:
        took = (r.get("compactMetadata") or {}).get("durationMs") if r.get("subtype") == "compact_boundary" else None
        if isinstance(took, (int, float)) and not isinstance(took, bool) and took >= 0:
            boundaries[r.get("_thread") or r.get("_session")].append((_time(r), took / 1000))
    first_seen, last_seen = float("inf"), float("-inf")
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
        thread = r.get("_thread") or r.get("_session")
        # WHO RULE (creator, 2026-11-20, nota 86 (2)): a message of the session itself belongs to the skill the session
        # loaded (by name or with the Skill tool: luffy, or chopper and kuma when the teacher calls them), never to the
        # owner of a document it touches; a crew subagent (profe-nakama:<name>) works for its own skill; a helper
        # subagent outside the crew works for the owner of the document it touches, else for the session's skill.
        if kind == "assistant":
            # Claude Code names the skill only in the turn that loaded it: a message without one stays with the
            # current component; a message of another skill is not profe-nakama's work.
            skill = r.get("attributionSkill")
            if skill and not r["_sub"] and skill != loaded:
                loaded, current = skill, component(skill)
            doc = _owner(msg) if r["_sub"] and not crew and current not in KEEP_THEIR_WORK else None
            if doc:
                thread_owner[thread] = doc
            if msg.get("id") not in seen_ids:
                found["agent" if crew else "document" if doc else "named" if skill else "carried"] += 1
        owner = crew or thread_owner.get(thread) or current
        # RA RULE: each message goes to the learning outcome its work is about, from evidence. A subagent whose
        # handoff (the short description luffy gave it) names one RA works for that RA, whatever it reads; with no RA
        # in its handoff, the RA its first prompt names alone; else, like the session itself, the RA its own tools
        # last named alone (a command, a path, a launched subagent's description, a question to the teacher). The
        # unit's own documents (exam, project, plan) are about every RA: «cierre». Work with no RA evidence is
        # «arranque» before the first RA's work, else «cierre».
        if thread not in fixed:
            marks = ra_marks(r.get("_handoff"))
            if not marks and r.get("_sub") and kind == "user":
                marks = ra_marks(_text_of(msg.get("content")))
            # a subagent about several RAs (its handoff or first prompt names them all) shares its work among them
            fixed[thread] = single(marks) or (tuple(sorted(marks)) if len(marks) > 1 and r.get("_sub") else None)
        if kind == "assistant" and fixed[thread] is None:
            named = single(_ra_marks(msg))
            if named:
                carry[thread] = named
            for block in msg.get("content") or []:
                if block.get("type") == "tool_use" and block["name"] in SUBAGENT_TOOLS and \
                        component((block.get("input") or {}).get("subagent_type")) in UNIT_WORK:
                    carry[thread] = None              # luffy turns to the exam, the project or the plan
        ra = None if owner in UNIT_WORK else fixed[thread] or carry.get(thread)
        segment = ra or ("cierre" if any_ra else "arranque")
        any_ra = any_ra or bool(ra)
        if kind == "assistant":
            for block in msg.get("content") or []:
                if block.get("type") == "tool_use":
                    tool_names[block["id"]], tool_args[block["id"]] = block["name"], block.get("input") or {}
        here = parts[(segment, owner)]
        if kind in ("assistant", "user"):
            # TIME RULE (module docstring): within one thread, the gap before a message is work of the component at
            # it, unless the message ends a wait for the teacher or for a subagent measured in its own transcript.
            prev = last.get(thread)
            waited = wait_ended_by(r, tool_names)
            if waited == "question" and not r["_sub"] or _human(r):
                teacher.append(_iso(_time(r)))
            if prev is not None:
                gap, start = _time(r) - _time(prev), _time(prev)
                took = _compaction_seconds(boundaries.get(thread, ()), _time(r)) if r.get("isCompactSummary") else None
                if took is not None:
                    # A compaction is work only for as long as Claude Code says it took; the rest of the gap was the
                    # session sitting idle (an automatic compaction lands when the next turn starts)
                    took = min(gap, took)
                    waits["idle"] += gap - took
                    start, gap = _time(r) - took, took
                elif r.get("isCompactSummary") and ended.get(thread):
                    waited = "unclassified"          # a compaction after the turn ended, with no recorded length
                elif waited is None and ended.get(thread):
                    # the turn had ended (Claude Code wrote its end) and nothing proves work since: a wait
                    waited = "idle"
                if waited in ("subagent?", "blocking?"):
                    called = next((tool_args.get(b.get("tool_use_id")) for b in msg.get("content") or []
                                   if isinstance(b, dict) and b.get("type") == "tool_result"), None) or {}
                    pending.append((waited, start, _time(r), thread, segment, owner,
                                    component(called.get("subagent_type"))))
                elif waited in WAIT_KINDS:
                    waits[waited] += gap
                elif waited == "unclassified":
                    if round(gap, 1) > 0:       # a call refused before it ran takes no time: nothing to look at
                        unknown.append({"seconds": round(gap, 1), "transcript": Path(thread).name,
                                        "start": _iso(start), "end": _iso(_time(r))})
                else:
                    here["active_seconds"] += gap
                    work.append((start, _time(r), thread, segment, owner))
            last[thread] = r
            ended.pop(thread, None)
            first_seen, last_seen = min(first_seen, _time(r)), max(last_seen, _time(r))
        elif kind == "system" and r.get("subtype") in TURN_ENDS:
            ended[thread] = True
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
    # A wait for a subagent (a call the session waited for, or a blocking TaskOutput) is left out only when a subagent
    # transcript really worked meanwhile: its work is counted there, once. With no transcript working, the time is
    # counted as work, for the subagent's skill when the call names a crew one, and the session says so.
    sub_times = sorted(_time(r) for r in timeline if r.get("_sub") and r.get("type") in ("assistant", "user"))
    missing = 0
    for waited, start, end, thread, seg, who, called in pending:
        k = bisect.bisect_right(sub_times, start)
        if k < len(sub_times) and sub_times[k] <= end:
            waits["subagent"] += end - start
            continue
        if waited == "subagent?":
            missing += 1
            who = called if called != OTHER else who
        parts[(seg, who)]["active_seconds"] += end - start
        work.append((start, end, thread, seg, who))
    # Work shared among several RAs (a tuple segment) goes to each of them in equal shares (its clock time too).
    for key in [k for k in parts if isinstance(k[0], tuple)]:
        many, name = key[0], key[1]
        for n in many:
            _merge(parts[(n, name)], _scaled(parts[key], 1 / len(many)))
        del parts[key]
    comps = defaultdict(_blank)
    for (_, name), c in parts.items():
        _merge(comps[name], c)
    for name, c in comps.items():
        for key, x in c.items():                # shares added back up: whole counts again
            if isinstance(x, float):
                c[key] = _whole(x)
            elif isinstance(x, dict):
                c[key] = {m: _whole(n) if isinstance(n, float) else n for m, n in x.items()}
        c["tool_seconds"] = round(c["tool_seconds"], 1)
        c["active_seconds"] = round(c["active_seconds"], 1)
        own = [w for w in work if w[4] == name]
        c["wall_seconds"] = round(_union(own), 1)          # its own clock time
        c["threads"] = len({w[2] for w in own})            # how many conversations did its work
    ras = sorted({s for s, _ in parts if isinstance(s, int)})
    clock = _clock_by_part(work)
    walls = {"arranque": round(clock["arranque"], 1), "ras": [round(clock[n], 1) for n in ras],
             "cierre": round(clock["cierre"], 1)}
    first_work = {}                         # when each component first worked: a verdict moment cannot come before
    for w in work:
        first_work[w[4]] = min(first_work.get(w[4], w[0]), w[0])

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
    longest = max(((w[1] - w[0], w[0]) for w in work), default=(0.0, None))
    long_tasks = [{"seconds": round(w[1] - w[0], 1), "component": w[4], "transcript": Path(w[2]).name,
                   "start": _iso(w[0]), "end": _iso(w[1])} for w in sorted(work) if w[1] - w[0] > LONG_TASK]
    return {"session": {"cost_usd": cost, "cost_source": cost_source, "method": METHOD,
                        "active_seconds": round(sum(c["active_seconds"] for c in comps.values()), 1),
                        "wall_seconds": round(_union(work), 1),
                        "subagents_without_transcript": missing,
                        "unclassified": {"seconds": round(sum(u["seconds"] for u in unknown), 1), "gaps": unknown},
                        "long_tasks": long_tasks,
                        "span_seconds": round(last_seen - first_seen, 1) if last else 0.0,
                        "longest_work_gap_seconds": round(longest[0], 1),
                        "longest_work_gap_at": _iso(longest[1]) if longest[1] is not None else None,
                        "waits_left_out_seconds": {k: round(x, 1) for k, x in waits.items()},
                        "gentle_ai": uses_gentle_ai(everything), "attribution": found,
                        "claude_code": next((r["version"] for r in everything if r.get("version")), None)},
            "components": {k: comps[k] for k in sorted(comps)},
            "segments": {"arranque": slim("arranque"),
                         "ras": [{"n": n, "components": slim(n)} for n in ras],
                         "cierre": slim("cierre"), "wall_seconds": walls},
            "teacher_messages": sorted(set(teacher)),
            "first_work": {name: _iso(t) for name, t in sorted(first_work.items())}}


def _compaction_seconds(boundaries, when):
    """How long the compaction whose summary is written at `when` took, from its compact_boundary record (written
    within a few seconds of the summary, before or after it), or None when there is none."""
    near = [(abs(t - when), took) for t, took in boundaries if abs(t - when) <= 5]
    return min(near)[1] if near else None


def _clock_by_part(stretches):
    """The session's clock time shared out among the parts (arranque, each RA, cierre): each moment something worked
    goes in equal shares to the parts working at that moment (a part shared by several RAs splits its share among
    them), so the parts add up exactly to the session's clock."""
    events = sorted([(w[0], 1, w[3]) for w in stretches if w[1] > w[0]] + [(w[1], -1, w[3]) for w in stretches if w[1] > w[0]],
                    key=lambda e: (e[0], e[1]))
    active, clock, at = defaultdict(int), defaultdict(float), None
    for when, step, part in events:
        if at is not None and when > at and active:
            share = (when - at) / len(active)
            for p in active:
                for n in (p if isinstance(p, tuple) else (p,)):
                    clock[n] += share / (len(p) if isinstance(p, tuple) else 1)
        at = when
        active[part] += step
        if not active[part]:
            del active[part]
    return clock


def _iso(seconds):
    return datetime.fromtimestamp(seconds, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _union(stretches):
    """Seconds covered by at least one stretch (start, end, …)."""
    total, reach = 0.0, None
    for start, end, *_ in sorted(stretches, key=lambda w: (w[0], w[1])):
        if reach is None or start > reach:
            total, reach = total + end - start, end
        elif end > reach:
            total, reach = total + end - reach, end
    return total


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
    """«1.2.0» → (1, 2, 0). «Beta» (the creator's first measured manual run) sorts before the numbered versions."""
    return {"beta": (-1,)}.get(version.lower()) or tuple(int(x) for x in re.findall(r"\d+", version)[:3])


def load(path=RESULTS):
    path = Path(path)
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"runs": []}


def _write(data, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    data["runs"].sort(key=lambda r: (version_key(r["version"]), r["scenario"], r["mode"]))
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def _span(seconds):
    """Seconds as the creator reads them: «3 h 12 min», «25 min», «40 s»."""
    seconds = round(seconds)
    if seconds < 60:
        return f"{seconds} s"
    hours, minutes = divmod(round(seconds / 60), 60)
    return f"{hours} h {minutes} min" if hours else f"{minutes} min"


def _negatives(value, where):
    """Every negative number inside a run's figures, as «where = value»."""
    if isinstance(value, dict):
        return [x for k, v in value.items() for x in _negatives(v, f"{where}.{k}" if where else str(k))]
    if isinstance(value, list):
        return [x for i, v in enumerate(value) for x in _negatives(v, f"{where}[{i}]")]
    if isinstance(value, (int, float)) and not isinstance(value, bool) and value < 0:
        return [f"{where} = {value}"]
    return []


VERDICT_FIELDS = {"redo_requests", "hand_edits", "issues", "first_try", "note"}


def moment(text):
    """A moment typed by the creator (ISO, any time zone; UTC when none) as Claude Code's UTC second, or None."""
    try:
        when = datetime.fromisoformat(str(text).strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    return _iso(when.timestamp())


def verdict_problem(name, verdict, teacher_messages, used=None, first_work=None):
    """Why a kept verdict does not follow today's REWORK RULE, or None: each redo request and each hand edit is the
    moment of a teacher message or answer in the measured sessions, after that component first worked, and no message
    counts twice. `used` collects the moments already counted by other verdicts of the same run; `first_work` is when
    each component first worked."""
    used = set() if used is None else used
    began = (first_work or {}).get(name)
    moments = [verdict.get(k) for k in ("redo_requests", "hand_edits")]
    issues = verdict.get("issues")
    if set(verdict) != VERDICT_FIELDS or not all(isinstance(m, list) for m in moments) or \
            not (isinstance(issues, int) and not isinstance(issues, bool) and issues >= 0):
        return (f"el veredicto de {name} no sigue la regla de rehechos de hoy (el momento de cada pedido al plugin y de "
                "cada arreglo a mano): volvé a anotarlo con metrics.py verdict")
    known = set(teacher_messages or [])
    for when in moments[0] + moments[1]:
        if when not in known:
            return (f"el veredicto de {name} nombra el momento {when}, y a esa hora no hay ningún mensaje ni respuesta "
                    "del docente en las sesiones medidas")
        if when in used:
            return f"el veredicto de {name} cuenta otra vez el mensaje de las {when}, que ya cuenta en otro lado"
        if began is None or when < began:
            return (f"el veredicto de {name} nombra el momento {when}, antes de que {name} hiciera nada "
                    f"({'nunca trabajó en las sesiones medidas' if began is None else 'empezó ' + began}): ese mensaje "
                    "no puede pedir que se rehaga")
        used.add(when)
    if verdict["first_try"] != (not moments[0] and not moments[1]):
        return f"el veredicto de {name} dice «a la primera» sin coincidir con sus pedidos y arreglos a mano"
    return None


def plausibility_problems(run):
    """Every reason a measured or stored run cannot be believed, in plain Spanish; [] when it is plausible.
    Checked before anything is kept (collect) or published (report)."""
    session = run.get("session") or {}
    if session.get("method") != METHOD:
        return [f"se midió de otra forma (método {session.get('method') or 'anterior'}; el de hoy es el {METHOD}): "
                "no se compara con nada; volvé a medirla con metrics.py collect"]
    problems = [f"tiene un número negativo: {x}" for part in ("session", "components", "segments")
                for x in _negatives(run.get(part) or {}, part)]
    components = run.get("components") or {}
    active, wall, span = session["active_seconds"], session["wall_seconds"], session["span_seconds"]
    total = sum(c["active_seconds"] for c in components.values())
    if abs(total - active) > TOLERANCE_SECONDS:
        problems.append(f"el tiempo de trabajo de la sesión ({_span(active)}) no coincide con la suma de sus componentes "
                        f"({_span(total)})")
    segments = run.get("segments") or {}
    parts = [segments.get("arranque") or {}, *(r["components"] for r in segments.get("ras", [])),
             segments.get("cierre") or {}]
    for name, c in components.items():
        shared = sum(p.get(name, {}).get("active_seconds", 0) for p in parts)
        if segments and abs(shared - c["active_seconds"]) > TOLERANCE_SECONDS:
            problems.append(f"el tiempo de {name} ({_span(c['active_seconds'])}) no coincide con la suma de sus partes "
                            f"({_span(shared)})")
    if wall > span + TOLERANCE_SECONDS:
        problems.append(f"el reloj de trabajo ({_span(wall)}) es más largo que la duración de la sesión ({_span(span)})")
    if wall > active + TOLERANCE_SECONDS:
        problems.append(f"el reloj de trabajo ({_span(wall)}) es más largo que la suma del trabajo ({_span(active)})")
    walls = segments.get("wall_seconds")
    if not isinstance(walls, dict):
        problems.append("no tiene el reloj de trabajo de cada parte (arranque, cada RA, cierre)")
    else:
        # each moment of the session's clock belongs to the parts working then, in shares: the parts add up to it
        parted = walls["arranque"] + sum(walls["ras"]) + walls["cierre"]
        if abs(parted - wall) > TOLERANCE_SECONDS:
            problems.append(f"el reloj de sus partes ({_span(parted)}) no coincide con el de la sesión ({_span(wall)})")
    for name, c in components.items():
        own, threads = c.get("wall_seconds"), c.get("threads")
        if own is None or threads is None:
            problems.append(f"no tiene el reloj de trabajo de {name}")
            continue
        if own > wall + TOLERANCE_SECONDS:
            problems.append(f"el reloj de {name} ({_span(own)}) es más largo que el reloj de toda la sesión ({_span(wall)})")
        if c["active_seconds"] > threads * own + TOLERANCE_SECONDS:
            problems.append(f"{name} suma {_span(c['active_seconds'])} de trabajo en {threads} conversación(es) que "
                            f"trabajaron {_span(own)} de reloj: no puede ser")
    if session["longest_work_gap_seconds"] > active + TOLERANCE_SECONDS:
        problems.append(f"su tramo de trabajo más largo ({_span(session['longest_work_gap_seconds'])}) es más largo que "
                        f"todo su trabajo ({_span(active)})")
    teacher = run.get("teacher_messages")
    if not isinstance(teacher, list):
        problems.append("no guarda los momentos en que el docente escribió o respondió")
    used = set()
    for name, verdict in (run.get("quality") or {}).items():
        problem = verdict_problem(name, verdict, teacher, used, run.get("first_work"))
        if problem:
            problems.append(problem)
    return problems


def notices(session):
    """What the creator should look at in a measurement, in plain Spanish (never a stop)."""
    lines = []
    left = session.get("unclassified") or {}
    if left.get("gaps"):
        lines.append(f"Tiempo sin clasificar: {_span(left['seconds'])} en {len(left['gaps'])} tramo(s) que nada prueba "
                     "que sean trabajo ni espera; no se cuentan. Están en «unclassified».")
    for task in session.get("long_tasks") or []:
        lines.append(f"Tarea de más de 30 minutos: {_span(task['seconds'])} de {task['component']} en "
                     f"{task['transcript']}, de {task['start']} a {task['end']}; se cuenta, pero hay que revisarla.")
    if session.get("subagents_without_transcript"):
        lines.append(f"{session['subagents_without_transcript']} subagente(s) sin registro propio: su tiempo se cuenta "
                     "con la espera de la sesión.")
    return lines


def _label(run):
    return f"{run['version']} / {run['scenario']}" if run.get("version") else "esta sesión"


def check(runs, what):
    """Stop with a plain message naming every implausible number; nothing is kept nor published."""
    found = [f"- {_label(run)}: {p}" for run in runs for p in plausibility_problems(run)]
    if found:
        raise SystemExit(f"La medición no es creíble y {what}:\n" + "\n".join(found))


def record(session, version, scenario, path=RESULTS, exclude=()):
    """Measure a topic's sessions (one file, or the list of every session of the topic) and keep them as one run of that
    version, scenario (the topic) and mode (clean or gentle-ai).
    Measuring the same version again replaces its run; its quality verdicts are kept. Nothing is kept when a number is
    implausible."""
    if version.lower() == "alfa":
        raise SystemExit("Ya no existe la Alfa: la primera versión medida es la Beta (--version Beta).")
    timeline, everything = read_sessions(session if isinstance(session, (list, tuple)) else [session], exclude)
    measured = measure(timeline, everything)
    mode = "gentle-ai" if measured["session"]["gentle_ai"] else "clean"
    run = {"version": version, "scenario": scenario, "mode": mode,
           "date": timeline[0]["timestamp"][:10] if timeline else None,
           "session": measured["session"], "components": measured["components"],
           "segments": measured["segments"], "teacher_messages": measured["teacher_messages"],
           "first_work": measured["first_work"], "quality": {}}
    data = load(path)
    for old in data["runs"]:
        if (old["version"], old["scenario"], old["mode"]) == (version, scenario, mode):
            run["quality"] = old.get("quality", {})
            data["runs"].remove(old)
            break
    check([run], "no se guarda nada")
    data["runs"].append(run)
    _write(data, path)
    return run


class BadVerdict(Exception):
    """A verdict that does not follow the REWORK RULE; nothing is kept."""


def set_verdict(version, scenario, component_name, redo_requests, hand_edits, issues, note="", mode="gentle-ai",
                path=RESULTS):
    """The creator's verdict on a finished component (REWORK RULE): the moment (ISO) of each message in which he asked
    the plugin to change or redo it, the moment of each message in which he said he fixed it by hand, and how many
    problems the final document still had. Each moment must be a teacher message or answer of the measured sessions,
    counted once in the whole run. «First try» is derived: no redo request and no hand edit."""
    if component_name not in COMPONENTS:
        raise NotFound(f"componente desconocido: {component_name}")
    if not isinstance(issues, int) or isinstance(issues, bool) or issues < 0:
        raise BadVerdict(f"los problemas son un número entero desde 0, no {issues!r}")
    lists = []
    for given in (redo_requests, hand_edits):
        moments = [moment(x) for x in given]
        if None in moments:
            raise BadVerdict(f"«{given[moments.index(None)]}» no es un momento: escribilo como 2026-11-20T15:54:02Z")
        lists.append(moments)
    data = load(path)
    run = next((r for r in data["runs"] if (r["version"], r["scenario"], r["mode"]) == (version, scenario, mode)), None)
    if run is None:
        raise NotFound(f"no hay medición de {version} / {scenario} / {mode}")
    verdict = {"redo_requests": lists[0], "hand_edits": lists[1], "issues": issues,
               "first_try": not lists[0] and not lists[1], "note": note}
    used = set()
    for other, kept in run["quality"].items():
        if other != component_name:
            used.update(kept.get("redo_requests", []) + kept.get("hand_edits", []))
    problem = verdict_problem(component_name, verdict, run.get("teacher_messages"), used, run.get("first_work"))
    if problem:
        raise BadVerdict(problem)
    run["quality"][component_name] = verdict
    _write(data, path)
    return run


def _count(text):
    """An argparse type: a whole number from 0."""
    import argparse
    try:
        n = int(text)
    except ValueError:
        n = -1
    if n < 0:
        raise argparse.ArgumentTypeError(f"tiene que ser un número entero desde 0, no «{text}»")
    return n


def main(argv):
    import argparse
    parser = argparse.ArgumentParser(prog="metrics.py", description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    c = sub.add_parser("collect", help="print the measurement of a session as JSON")
    c.add_argument("session", nargs="+", help="every session file of the topic")
    c.add_argument("--version", help="also keep it as the run of this plugin version (the first one is Beta)")
    c.add_argument("--scenario", default="manual", help="scenario name (default: manual)")
    c.add_argument("--exclude", nargs=2, action="append", default=[], metavar=("START", "END"),
                   help="leave out what was spent between these two ISO times (a development error); repeatable")
    c.add_argument("--results", default=str(RESULTS))
    v = sub.add_parser("verdict", help="keep the creator's quality verdict on a finished component (REWORK RULE)")
    v.add_argument("--version", required=True)
    v.add_argument("--scenario", required=True)
    v.add_argument("--component", required=True, choices=sorted(COMPONENTS))
    v.add_argument("--redo-requests", required=True, nargs="*", metavar="MOMENT",
                   help="the moment (ISO) of each message asking the plugin to change or redo the delivered document; "
                        "write the option with no moment when there was none")
    v.add_argument("--hand-edits", required=True, nargs="*", metavar="MOMENT",
                   help="the moment (ISO) of each message telling that the creator fixed the document himself "
                        "(never a rework); write the option with no moment when there was none")
    v.add_argument("--issues", required=True, type=_count, help="problems left in the final document")
    v.add_argument("--note", default="")
    v.add_argument("--mode", default="gentle-ai", choices=["gentle-ai", "clean"])
    v.add_argument("--results", default=str(RESULTS))
    r = sub.add_parser("report", help="check every run, then write docs/index.html and the README summary")
    r.add_argument("--results", default=str(RESULTS))
    r.add_argument("--html", default=str(ROOT / "docs" / "index.html"))
    r.add_argument("--readme", default=str(ROOT / "README.md"))
    args = parser.parse_args(argv)
    if args.command == "collect":
        if args.version:
            out = record(args.session, args.version, args.scenario, args.results, args.exclude)
        else:
            out = measure(*read_sessions(args.session, args.exclude))
            check([out], "no se muestra")
        print(json.dumps(out, ensure_ascii=False, indent=2))
        for line in notices(out["session"]):
            print(line, file=sys.stderr)
        return 0
    if args.command == "verdict":
        try:
            set_verdict(args.version, args.scenario, args.component, args.redo_requests, args.hand_edits,
                        args.issues, args.note, args.mode, args.results)
        except NotFound as missing:
            print(missing, file=sys.stderr)
            return 3
        except BadVerdict as wrong:
            print(f"No se anota nada: {wrong}.", file=sys.stderr)
            return 4
        return 0
    import benchmark_report
    stored = load(args.results)["runs"]
    check(stored, "no se publica nada")
    runs = [benchmark_report.fair(r) for r in stored]   # without the creator's environment
    benchmark_report.write_html(runs, args.html)
    benchmark_report.update_readme(runs, args.readme)
    print(args.html)
    return 0




if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
