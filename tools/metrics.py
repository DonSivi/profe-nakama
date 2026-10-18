"""Benchmarks of profe-nakama per version and per component, for the creator only (never part of the plugin).

Reads the session files Claude Code already writes (~/.claude/projects/<folder>/<session>.jsonl, plus the
subagents of that session) and measures, for each component (the skill that was active):
  consumption  tokens by kind and by model; the session cost in USD
  time         seconds of model and script work, without the time a person takes to answer
  retries      a failed tool call followed by another call of the same tool
  duplicates   the same command run again after it already worked; a document generated more than once
  iterations   messages from the person while that component was active

Usage:
  python3 tools/metrics.py collect <session.jsonl>      print the measurement as JSON
"""
import json
import re
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

COMPONENTS = {
    "luffy": "Orquestación", "robin": "Antología y resumen", "usopp": "Cuestionarios", "brook": "Prácticas",
    "sanji": "Proyecto", "zoro": "Examen", "nami": "Presentación", "franky": "Planeamiento",
    "chopper": "Diagnóstico", "kuma": "Limpieza",
}
OTHER = "otros"          # work outside any profe-nakama skill (startup, the harness, other skills)
SYSTEM_PROMPT = re.compile(r"^\s*<(task-notification|system-reminder|local-command|command-|bash-)")
DOCUMENT = re.compile(r"""scripts/\w+\.py\b.*?["']?([^"'\s]+\.(?:docx|pptx))["']?""")


def read_session(path):
    """The session's records in time order, its subagents' records included (marked as sidechain)."""
    path = Path(path)
    files = [path] + sorted((path.parent / path.stem / "subagents").glob("*.jsonl"))
    records = []
    for f in files:
        for line in f.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                r["_sub"] = f != path
                records.append(r)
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
            "tokens_by_model": {}, "tool_calls": 0, "tool_errors": 0, "retries": 0, "duplicates": 0,
            "regenerated_documents": 0, "tool_seconds": 0.0, "active_seconds": 0.0, "iterations": 0}


def measure(timeline, everything=None):
    everything = everything if everything is not None else timeline
    comps = defaultdict(_blank)
    current = OTHER          # the component of the latest main-session assistant message
    seen_ids, tools, calls = set(), {}, defaultdict(list)
    commands, documents = defaultdict(int), defaultdict(int)
    prev = None
    for r in timeline:
        kind = r.get("type")
        if kind == "assistant" and not r["_sub"]:
            current = component(r.get("attributionSkill"))
        owner = current
        if kind in ("assistant", "user"):
            # Time between two messages belongs to whoever worked in it. The wait before a new turn (a person's
            # answer, or an idle session the harness wakes up later) is not work, and neither are the bookkeeping
            # records Claude Code writes in between (attachments, summaries, links).
            if prev is not None and _prompt_text(r) is None:
                comps[owner]["active_seconds"] += max(0.0, _time(r) - _time(prev))
            prev = r
        if _human(r):
            comps[owner]["iterations"] += 1
            continue
        msg = r.get("message") or {}
        if kind == "assistant":
            if msg.get("id") not in seen_ids:          # one record per content block: count the message once
                seen_ids.add(msg.get("id"))
                c, u = comps[owner], msg.get("usage") or {}
                c["messages"] += 1
                c["input_tokens"] += u.get("input_tokens", 0)
                c["output_tokens"] += u.get("output_tokens", 0)
                c["cache_read_tokens"] += u.get("cache_read_input_tokens", 0)
                c["cache_write_tokens"] += u.get("cache_creation_input_tokens", 0)
                model = msg.get("model", "?")
                c["tokens_by_model"][model] = c["tokens_by_model"].get(model, 0) + u.get("input_tokens", 0) + \
                    u.get("output_tokens", 0) + u.get("cache_read_input_tokens", 0) + u.get("cache_creation_input_tokens", 0)
            for block in msg.get("content") or []:
                if block.get("type") == "tool_use":
                    tools[block["id"]] = (owner, block["name"], block.get("input") or {}, _time(r))
                    comps[owner]["tool_calls"] += 1
        elif kind == "user" and isinstance(msg.get("content"), list):
            for block in msg["content"]:
                if block.get("type") != "tool_result" or block.get("tool_use_id") not in tools:
                    continue
                who, name, args, started = tools.pop(block["tool_use_id"])
                c = comps[who]
                c["tool_seconds"] += max(0.0, _time(r) - started)
                failed = bool(block.get("is_error"))
                history = calls[who]
                if history and history[-1][1] and history[-1][0] == name:
                    c["retries"] += 1          # the previous call of this component failed and the same tool ran again
                history.append((name, failed))
                if failed:
                    c["tool_errors"] += 1
                    continue
                if name == "Bash":
                    command = " ".join(str(args.get("command", "")).split())
                    commands[(who, command)] += 1
                    if commands[(who, command)] > 1:
                        c["duplicates"] += 1
                    for doc in DOCUMENT.findall(command):
                        documents[(who, doc)] += 1
                        if documents[(who, doc)] > 1:
                            c["regenerated_documents"] += 1
    for c in comps.values():
        c["tool_seconds"] = round(c["tool_seconds"], 1)
        c["active_seconds"] = round(c["active_seconds"], 1)
    cost = [r["totalCostUSD"] for r in everything if r.get("type") == "cost-state" and not r.get("_sub")]
    turns = [r.get("durationMs", 0) for r in everything
             if r.get("type") == "system" and r.get("subtype") == "turn_duration" and not r.get("_sub")]
    return {"session": {"cost_usd": round(cost[-1], 4) if cost else None,
                        "active_seconds": round(sum(turns) / 1000, 1),
                        "gentle_ai": uses_gentle_ai(everything),
                        "claude_code": next((r["version"] for r in everything if r.get("version")), None)},
            "components": {k: comps[k] for k in sorted(comps)}}


def uses_gentle_ai(records):
    """gentle-ai's orchestrator instructions are loaded with the session's CLAUDE.md files."""
    for r in records:
        if r.get("type") == "attachment" and (r.get("attachment") or {}).get("type") == "instructions":
            if "Agent Teams" in json.dumps(r["attachment"], ensure_ascii=False):
                return True
    return False


def main(argv):
    if len(argv) == 2 and argv[0] == "collect":
        print(json.dumps(measure(*read_session(argv[1])), ensure_ascii=False, indent=2))
        return 0
    print(__doc__.split("\n\n")[-1])
    return 64


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
