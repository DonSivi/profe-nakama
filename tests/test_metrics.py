"""Tests for tools/metrics.py, the creator's benchmarks, on small invented session files.

Run: PYTHONPATH=<python-packages> python3 -m unittest discover -s tests
"""
import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import metrics  # noqa: E402


class Session:
    """Writes a session file the way Claude Code does, one record per line, one second apart."""

    def __init__(self):
        self.records, self.t, self.n = [], 0, 0

    def _ts(self, after=1):
        self.t += after
        return (datetime(2026, 10, 17, 10, tzinfo=timezone.utc) + timedelta(seconds=self.t)).strftime("%Y-%m-%dT%H:%M:%S.000Z")

    def human(self, text, after=1):
        self.records.append({"type": "user", "timestamp": self._ts(after), "message": {"role": "user", "content": text}})

    def say(self, skill, out=10, model="claude-opus-5-5", tool=None, blocks=1, after=1):
        """An assistant message; streamed as `blocks` records that share one message id and one usage."""
        self.n += 1
        usage = {"input_tokens": 2, "output_tokens": out, "cache_read_input_tokens": 100,
                 "cache_creation_input_tokens": 50}
        ts = self._ts(after)
        for b in range(blocks):
            content = [{"type": "text", "text": "…"}]
            if tool and b == blocks - 1:
                name, args = tool
                content = [{"type": "tool_use", "id": f"tu{self.n}", "name": name, "input": args}]
            self.records.append({"type": "assistant", "timestamp": ts, "attributionSkill": skill, "version": "2.1.300",
                                 "message": {"id": f"msg{self.n}", "model": model, "usage": usage, "content": content}})
        return f"tu{self.n}"

    def result(self, tool_id, error=False, after=1):
        self.records.append({"type": "user", "timestamp": self._ts(after), "message": {"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": tool_id, "is_error": error, "content": "ok"}]}})

    def run(self, skill, command, error=False, took=1):
        self.result(self.say(skill, tool=("Bash", {"command": command})), error=error, after=took)

    def save(self, folder):
        path = Path(folder) / "session.jsonl"
        path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in self.records), encoding="utf-8")
        return path


class Collect(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def measure(self, s):
        return metrics.measure(*metrics.read_session(s.save(self.tmp)))

    def test_tokens_are_counted_once_per_message_and_by_component(self):
        s = Session()
        s.human("Quiero la Antología")
        s.say("profe-nakama:luffy", out=7)
        s.say("profe-nakama:robin", out=30, blocks=3)     # one message streamed as three records
        s.say("robin", out=20)
        m = self.measure(s)["components"]
        self.assertEqual(m["luffy"]["output_tokens"], 7)
        self.assertEqual(m["robin"]["output_tokens"], 50)
        self.assertEqual(m["robin"]["messages"], 2)
        self.assertEqual(m["robin"]["cache_read_tokens"], 200)
        self.assertEqual(m["robin"]["tokens_by_model"], {"claude-opus-5-5": 2 * (2 + 100 + 50) + 50})

    def test_work_outside_the_plugin_skills_goes_to_otros(self):
        s = Session()
        s.say(None, out=5)
        s.say("branch-pr", out=6)
        self.assertEqual(self.measure(s)["components"]["otros"]["output_tokens"], 11)

    def test_a_failed_command_run_again_is_a_retry(self):
        s = Session()
        s.run("brook", "python3 scripts/practice_docx.py a.json out.docx", error=True)
        s.run("brook", "python3 scripts/practice_docx.py a.json out.docx")
        m = self.measure(s)["components"]["brook"]
        self.assertEqual((m["tool_calls"], m["tool_errors"], m["retries"]), (2, 1, 1))
        self.assertEqual(m["duplicates"], 0)                 # the first run failed: running it again is a retry

    def test_a_command_that_already_worked_run_again_is_a_duplicate(self):
        s = Session()
        s.run("zoro", "python3 scripts/check_pages.py examen.docx")
        s.run("zoro", "python3   scripts/check_pages.py examen.docx")
        self.assertEqual(self.measure(s)["components"]["zoro"]["duplicates"], 1)

    def test_a_document_generated_twice_is_regenerated(self):
        s = Session()
        s.run("brook", 'python3 scripts/practice_docx.py v1.json "practicas/RA1/Práctica 1.docx"')
        s.run("brook", 'python3 scripts/practice_docx.py v2.json "practicas/RA1/Práctica 1.docx"')
        m = self.measure(s)["components"]["brook"]
        self.assertEqual((m["regenerated_documents"], m["duplicates"]), (1, 0))

    def test_time_counts_work_but_not_the_time_a_person_takes_to_answer(self):
        s = Session()
        s.human("Hacé la práctica")
        s.run("brook", "python3 scripts/practice_docx.py a.json p.docx", took=20)   # script runs 20 s
        s.say("brook", after=4)                                                   # «¿La aprobás?»
        s.human("Sí", after=300)                                                  # five minutes to read it
        m = self.measure(s)["components"]["brook"]
        self.assertEqual(m["tool_seconds"], 20)
        self.assertEqual(m["active_seconds"], 1 + 20 + 4)
        self.assertEqual(m["iterations"], 1)                # the answer to brook's question counts for brook

    def test_an_idle_session_between_turns_is_not_work(self):
        s = Session()
        s.say("robin", after=2)
        s.records.append({"type": "system", "subtype": "turn_duration", "durationMs": 2000, "timestamp": s._ts(1)})
        s.records.append({"type": "user", "timestamp": s._ts(3600), "message": {     # an hour later the harness wakes it
            "role": "user", "content": "<task-notification>agent done</task-notification>"}})
        s.say("robin", after=5)
        s.records.append({"type": "attachment", "timestamp": s._ts(7200), "attachment": {"type": "skill_listing"}})
        s.records.append({"type": "frame-link", "timestamp": s._ts(60)})
        s.human("Seguimos", after=2)                      # records written while nobody worked are not work
        s.say("robin", after=3)
        s.records.append({"type": "user", "isMeta": True, "timestamp": s._ts(9000), "message": {
            "role": "user", "content": "Your claude.ai usage limit has reset. Continue the task."}})
        m = self.measure(s)["components"]["robin"]
        self.assertEqual(m["active_seconds"], 5 + 3)
        self.assertEqual(m["iterations"], 1)              # «Seguimos»; the harness's message is no iteration

    def test_answers_to_a_component_count_as_its_iterations(self):
        s = Session()
        s.human("Quiero el examen")
        s.say("zoro")
        s.human("Cambiá la pregunta 3")
        s.say("zoro")
        s.human("Ahora sí")
        s.human("<task-notification>agent done</task-notification>")   # written by the harness, not a person
        m = self.measure(s)["components"]
        self.assertEqual(m["zoro"]["iterations"], 2)
        self.assertEqual(m["otros"]["iterations"], 1)

    def test_subagent_work_belongs_to_the_skill_that_was_active(self):
        s = Session()
        s.say("nami", out=3)
        path = s.save(self.tmp)
        sub = Session()
        sub.t, sub.n = 1, 100              # message ids are unique across a session and its subagents
        sub.say(None, out=40, model="claude-haiku-5-5")
        for r in sub.records:
            r["isSidechain"] = True
        folder = self.tmp / "session" / "subagents"
        folder.mkdir(parents=True)
        sub.save(folder).rename(folder / "agent-a1.jsonl")
        m = metrics.measure(*metrics.read_session(path))["components"]["nami"]
        self.assertEqual(m["output_tokens"], 43)
        self.assertIn("claude-haiku-5-5", m["tokens_by_model"])

    def test_session_cost_time_and_gentle_ai(self):
        s = Session()
        s.say("luffy")
        s.records += [
            {"type": "system", "subtype": "turn_duration", "durationMs": 4200, "timestamp": s._ts()},
            {"type": "system", "subtype": "turn_duration", "durationMs": 800, "timestamp": s._ts()},
            {"type": "cost-state", "totalCostUSD": 0.5},
            {"type": "cost-state", "totalCostUSD": 1.25},
        ]
        session = self.measure(s)["session"]
        self.assertEqual((session["cost_usd"], session["active_seconds"], session["gentle_ai"]), (1.25, 5.0, False))
        self.assertEqual(session["claude_code"], "2.1.300")
        s.records.append({"type": "attachment", "timestamp": s._ts(), "attachment": {
            "type": "instructions", "files": [{"content": "# Agent Teams Lite — Orchestrator Instructions"}]}})
        self.assertTrue(self.measure(s)["session"]["gentle_ai"])

    def test_cli_prints_the_measurement(self):
        s = Session()
        s.say("kuma", out=9)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(metrics.main(["collect", str(s.save(self.tmp))]), 0)
        self.assertEqual(json.loads(out.getvalue())["components"]["kuma"]["output_tokens"], 9)


if __name__ == "__main__":
    unittest.main()
