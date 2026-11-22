"""Tests for tools/metrics.py, the creator's benchmarks, on small invented session files.

Run: PYTHONPATH=<python-packages> python3 -m unittest discover -s tests
"""
import contextlib
import io
import json
import re
import shutil
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import benchmark_report  # noqa: E402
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

    def say(self, skill, out=10, model="claude-opus-5-5", tool=None, blocks=1, after=1, effort=None, thinking=None):
        """An assistant message; streamed as `blocks` records that share one message id and one usage."""
        self.n += 1
        usage = {"input_tokens": 2, "output_tokens": out, "cache_read_input_tokens": 100,
                 "cache_creation_input_tokens": 50}
        if thinking is not None:
            usage["output_tokens_details"] = {"thinking_tokens": thinking}
        ts = self._ts(after)
        for b in range(blocks):
            content = [{"type": "text", "text": "…"}]
            if tool and b == blocks - 1:
                name, args = tool
                content = [{"type": "tool_use", "id": f"tu{self.n}", "name": name, "input": args}]
            record = {"type": "assistant", "timestamp": ts, "attributionSkill": skill, "version": "2.1.300",
                      "message": {"id": f"msg{self.n}", "model": model, "usage": usage, "content": content}}
            if effort:
                record["effort"] = effort
            self.records.append(record)
        return f"tu{self.n}"

    def use(self, skill, name, args, error=False, took=1):
        """A tool call of any kind (Read, Write…) and its result."""
        self.result(self.say(skill, tool=(name, args)), error=error, after=took)

    def result(self, tool_id, error=False, after=1, output="ok"):
        self.records.append({"type": "user", "timestamp": self._ts(after), "message": {"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": tool_id, "is_error": error, "content": [{"type": "text", "text": output}]}]},
            "permissionDecision": {"decision": "accept", "source": "config"}})      # as Claude Code 2.1.3xx writes it

    def run(self, skill, command, error=False, took=1, output="ok"):
        self.result(self.say(skill, tool=("Bash", {"command": command})), error=error, after=took, output=output)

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

    def measure_helper(self, s):
        """`s` as the transcript of a helper subagent (outside the crew) of an empty session: the only conversation
        whose work goes to the owner of the documents it touches (WHO RULE)."""
        main = self.tmp / "session.jsonl"
        main.write_text("", encoding="utf-8")
        folder = self.tmp / "session" / "subagents"
        folder.mkdir(parents=True, exist_ok=True)
        s.save(folder).rename(folder / "agent-a1.jsonl")
        return metrics.measure(*metrics.read_session(main))

    def test_a_wasted_stretch_is_left_out(self):
        # Creator, 2026-11-02: what the failed RA1 build spent because of a development error does not count.
        s = Session()
        s.say("profe-nakama:robin", out=10)            # 10:00:01, counts
        s.say("profe-nakama:robin", out=500)           # 10:00:02, wasted
        s.say("profe-nakama:robin", out=7)             # 10:00:03, counts
        timeline, everything = metrics.read_sessions([s.save(self.tmp)],
                                                     exclude=[("2026-10-17T10:00:02Z", "2026-10-17T10:00:02Z")])
        self.assertEqual(metrics.measure(timeline, everything)["components"]["robin"]["output_tokens"], 17)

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

    def test_without_a_cost_record_the_cost_is_the_price_of_the_tokens(self):
        s = Session()
        s.human("Quiero la Antología")
        s.say("profe-nakama:robin", out=1000)            # 2 in, 1000 out, 100 read, 50 written for one hour
        session = self.measure(s)["session"]
        self.assertEqual(session["cost_source"], "tokens")
        self.assertEqual(session["cost_usd"], round((2 * 4 + 1000 * 20 + 100 * 0.20 + 50 * 8) / 1e6, 4))

    def test_the_recorded_cost_is_ignored_the_tokens_are_priced(self):
        # Claude Code stops recording the cost partway (2.1.310): a stale record would leave out the later work.
        s = Session()
        s.human("Quiero la Antología")
        s.say("profe-nakama:robin", out=1000)
        s.records.append({"type": "cost-state", "timestamp": s._ts(), "totalCostUSD": 1.5})
        session = self.measure(s)["session"]
        self.assertEqual(session["cost_source"], "tokens")
        self.assertEqual(session["cost_usd"], round((2 * 4 + 1000 * 20 + 100 * 0.20 + 50 * 8) / 1e6, 4))

    def test_a_model_with_no_price_stops_the_measurement(self):
        s = Session()
        s.human("Quiero la Antología")
        s.say("profe-nakama:robin", model="claude-nuevo-9")
        with self.assertRaises(SystemExit) as stop:
            self.measure(s)
        self.assertIn("claude-nuevo-9", str(stop.exception))

    def test_work_outside_the_plugin_skills_goes_to_otros(self):
        s = Session()
        s.say(None, out=5)
        s.say("branch-pr", out=6)
        self.assertEqual(self.measure(s)["components"]["otros"]["output_tokens"], 11)

    def test_later_turns_without_a_skill_stay_with_the_last_component(self):
        s = Session()
        s.human("Quiero la Antología")
        s.say("profe-nakama:robin", out=30)
        s.human("Aprobado")
        s.say(None, out=8)                  # Claude Code names the skill only in the turn that loaded it
        s.say("branch-pr", out=5)           # another skill is not profe-nakama's work
        m = self.measure(s)["components"]
        self.assertEqual(m["robin"]["output_tokens"], 38)
        self.assertEqual(m["robin"]["iterations"], 1)
        self.assertEqual(m["otros"]["output_tokens"], 5)

    def test_session_time_adds_up_the_components_when_claude_code_wrote_no_turn_times(self):
        s = Session()
        s.say("robin", after=2)
        s.say("robin", after=3)
        self.assertEqual(self.measure(s)["session"]["active_seconds"], 3)

    def test_a_failed_command_run_again_is_a_retry(self):
        s = Session()
        s.run("brook", "python3 scripts/practice_docx.py a.json out.docx", error=True)
        s.run("brook", "python3 scripts/practice_docx.py a.json out.docx")
        m = self.measure(s)["components"]["brook"]
        self.assertEqual((m["tool_calls"], m["tool_errors"], m["retries"]), (2, 1, 1))
        self.assertEqual(m["duplicates"], 0)                 # the first run failed: running it again is a retry

    def test_a_command_that_already_worked_run_again_is_a_duplicate(self):
        s = Session()
        s.run("zoro", "python3 scripts/stamp.py examen.docx")
        s.run("zoro", "python3   scripts/stamp.py examen.docx")
        self.assertEqual(self.measure(s)["components"]["zoro"]["duplicates"], 1)

    def test_a_validator_that_rejects_a_document_is_a_check_rejection(self):
        s = Session()
        s.run("brook", "python3 scripts/check_pages.py practicas/RA1/a.docx", error=True)
        s.run("brook", "python3 scripts/practice_docx.py a.json practicas/RA1/a.docx")
        s.run("brook", "python3 scripts/check_pages.py practicas/RA1/a.docx")
        m = self.measure(s)["components"]["brook"]
        self.assertEqual((m["check_rejections"], m["tool_errors"]), (1, 1))
        self.assertEqual(m["duplicates"], 0)                 # checking again after a fix is not repeated work

    def test_a_delivery_gate_refusal_is_a_check_rejection(self):
        s = Session()
        s.run("brook", "python3 scripts/deliver.py drafts/a.docx practicas/a.docx --kind practica", error=True)
        s.run("brook", "python3 scripts/practice_docx.py a.json drafts/a.docx")
        s.run("brook", "python3 scripts/deliver.py drafts/a.docx practicas/a.docx --kind practica")
        self.assertEqual(self.measure(s)["components"]["brook"]["check_rejections"], 1)

    def test_a_script_that_crashes_is_not_a_check_rejection(self):
        s = Session()
        s.run("nami", "python3 scripts/presentation_pptx.py spec.json out.pptx", error=True)
        m = self.measure(s)["components"]["nami"]
        self.assertEqual((m["check_rejections"], m["tool_errors"]), (0, 1))

    def test_a_document_rebuilt_with_no_rejection_in_between_is_a_rebuild_not_repeated_work(self):
        s = Session()
        s.run("brook", 'python3 scripts/practice_docx.py v1.json "practicas/RA1/Práctica 1.docx"')
        s.run("brook", 'python3 scripts/practice_docx.py v2.json "practicas/RA1/Práctica 1.docx"')
        m = self.measure(s)["components"]["brook"]
        self.assertEqual((m["regenerated_documents"], m["rebuilds"], m["duplicates"]), (0, 1, 0))

    def test_a_document_rebuilt_after_a_validator_rejected_it_is_repeated_work(self):
        s = Session()
        s.run("brook", 'python3 scripts/practice_docx.py v1.json "practicas/RA1/Práctica 1.docx"')
        s.run("brook", 'python3 scripts/check_pages.py "practicas/RA1/Práctica 1.docx"', error=True)
        s.run("brook", 'python3 scripts/practice_docx.py v2.json "practicas/RA1/Práctica 1.docx"')
        s.run("brook", 'python3 scripts/check_pages.py "practicas/RA1/Práctica 1.docx"')       # checking is no build
        m = self.measure(s)["components"]["brook"]
        self.assertEqual((m["regenerated_documents"], m["rebuilds"], m["check_rejections"]), (1, 0, 1))

    def test_a_rejection_of_another_document_does_not_make_a_rebuild_repeated_work(self):
        s = Session()
        s.run("brook", "python3 scripts/practice_docx.py a.json practicas/RA1/a.docx")
        s.run("brook", "python3 scripts/check_pages.py practicas/RA1/b.docx", error=True)
        s.run("brook", "python3 scripts/practice_docx.py a.json practicas/RA1/a.docx")
        m = self.measure(s)["components"]["brook"]
        self.assertEqual((m["regenerated_documents"], m["rebuilds"]), (0, 1))

    def test_documents_with_spaces_in_their_names_are_told_apart(self):
        s = Session()
        s.run("brook", 'python3 scripts/practice_docx.py a.json "practicas/RA1/Práctica de la red segura.docx"')
        s.run("brook", 'python3 scripts/practice_docx.py b.json "practicas/RA1/Rúbrica de la red segura.docx"')
        m = self.measure(s)["components"]
        self.assertEqual(sum(c["rebuilds"] + c["regenerated_documents"] for c in m.values()), 0)

    # How the model really runs the validators: inside its own script, which ends well although the check failed.
    PRACTICE = ('cd "$H/practices" && python3 - <<\'EOF\'\nimport json, subprocess\nfrom practice_docx import build\n'
                'build(json.load(open("practica1_ra4.json")), "$M/prácticas/RA4/Práctica 1 RA4.docx")\n'
                'subprocess.run(["python3", "scripts/check_pages.py", "$M/prácticas/RA4/Práctica 1 RA4.docx"])\nEOF')
    PAGES = ("Ocupación estimada por página: 1 (texto): 43%, 2 (texto): 88%\n"
             "FALLA página 1: hueco de 57% porque «Parte 1 – Los ocho mensajes» pasa entero a la página siguiente\n1 falla(s)")

    def test_a_validator_failure_printed_by_a_script_that_ends_well_is_a_rejection(self):
        s = Session()
        s.run("profe-nakama:brook", self.PRACTICE, output=self.PAGES)
        s.run(None, self.PRACTICE, output="Ocupación estimada por página: 1 (texto): 91%\nPASS")      # fixed and rebuilt
        m = self.measure(s)["components"]["brook"]
        self.assertEqual((m["check_rejections"], m["tool_errors"], m["regenerated_documents"]), (1, 0, 1))

    def test_pptx_checks_counters_above_zero_are_a_rejection_and_zeros_are_not(self):
        s = Session()
        build = 'python3 scripts/presentation_pptx.py presentation/s.json "$M/presentación/Redes domésticas seguras.pptx"'
        check = "Texto que no entra en su caja: {}\nTamaño de letra menor al mínimo: 0\nFormas encimadas o fuera de la diapositiva: {}\nFuentes incrustadas: Lexend"
        s.run("profe-nakama:nami", build + " && python3 scripts/pptx_checks.py out.pptx", output=check.format(11, 2))
        s.run(None, build + " && python3 scripts/pptx_checks.py out.pptx", output=check.format(0, 0))
        s.run(None, build, output="ok")
        m = self.measure(s)["components"]["nami"]
        self.assertEqual((m["check_rejections"], m["regenerated_documents"], m["rebuilds"]), (1, 1, 1))

    def test_a_deck_built_by_the_topics_own_build_script_and_rejected_is_rebuilt_as_repeated_work(self):
        s = Session()
        cmd = 'cd "$H/presentation" && python3 build_ra1.py /tmp/pn_figs/ra1.pptx && python3 "$S/pptx_checks.py" /tmp/pn_figs/ra1.pptx'
        s.use("profe-nakama:nami", "Skill", {"skill": "profe-nakama:nami"})
        s.run(None, cmd, output="Texto que no entra en su caja: 11\nFormas encimadas o fuera de la diapositiva: 25")
        s.run(None, "cd presentation && sd 'size=16' 'size=18' diapositivas.py")
        s.run(None, cmd, output="Texto que no entra en su caja: 0\nFuentes incrustadas: Lexend")
        m = self.measure(s)["components"]["nami"]
        self.assertEqual((m["check_rejections"], m["regenerated_documents"]), (1, 1))

    def test_a_rejection_naming_no_document_falls_on_the_skills_last_built_document(self):
        s = Session()
        doc = '"$M/resumen/Resumen Redes domésticas seguras.docx"'
        s.run("profe-nakama:robin", f"python3 scripts/summary_docx.py s.json {doc}")
        s.run(None, "cd summary && python3 - <<'EOF'\nfrom check_pages import main\nmain(['out'])\nEOF",
              output="FALLA página 6: hueco de 79% por el salto de página antes de «RESULTADO DE APRENDIZAJE»")
        s.run(None, f"python3 scripts/summary_docx.py s.json {doc}")
        m = self.measure_helper(s)["components"]["clover"]
        self.assertEqual((m["check_rejections"], m["regenerated_documents"]), (1, 1))

    def test_a_diagnosis_with_findings_is_a_rejection(self):
        s = Session()
        s.run("profe-nakama:chopper", 'python3 scripts/diagnosis.py "$M"',
              output="Diagnóstico de «Redes» (versión actual del plugin: 1.0.0)\n\nAntología: 2 hallazgo(s)\n\nPrácticas: todo bien")
        s.run(None, 'python3 scripts/diagnosis.py "$M"', output="Antología: todo bien")
        self.assertEqual(self.measure(s)["components"]["chopper"]["check_rejections"], 1)

    def test_reading_a_validators_source_is_no_rejection(self):
        s = Session()
        s.run("profe-nakama:robin", "sed -n 60,200p scripts/summary_docx.py", output='    for p in problems:\n        print("FALLA", p)')
        self.assertEqual(sum(c["check_rejections"] for c in self.measure(s)["components"].values()), 0)

    def test_the_antologia_rebuilt_after_new_content_is_neither(self):
        s = Session()
        build = 'python3 scripts/anthology_docx.py book.md "antología/Antología Unidad.docx"'
        s.use("profe-nakama:robin", "Write", {"file_path": "/t/ra1.md", "content": "…"})
        s.run("profe-nakama:robin", build)
        s.use(None, "Write", {"file_path": "/t/ra2.md", "content": "…"})                   # RA2's text: new content
        s.run(None, build)
        s.run(None, "echo RA3 started")                                                     # the work turns to RA 3
        s.run(None, build)
        m = self.measure(s)["components"]["robin"]
        self.assertEqual((m["regenerated_documents"], m["rebuilds"]), (0, 0))

    def test_each_message_says_how_its_skill_was_found(self):
        s = Session()
        s.say("profe-nakama:luffy")                                                # named by Claude Code
        s.use(None, "Write", {"file_path": "/t/ra1.md", "content": "…"})            # the session's: carried, never by
        s.say(None)                                                                # its document (WHO RULE)
        s.say(None)
        self.assertEqual(self.measure(s)["session"]["attribution"], {"named": 1, "agent": 0, "document": 0, "carried": 3})
        helper = Session()
        helper.use(None, "Write", {"file_path": "/t/ra1.md", "content": "…"})       # a helper subagent: by its document
        helper.say(None)
        self.assertEqual(self.measure_helper(helper)["session"]["attribution"],
                         {"named": 0, "agent": 0, "document": 1, "carried": 1})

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
        ]
        session = self.measure(s)["session"]       # Claude Code's turn times are never used (TIME RULE)
        self.assertEqual((session["cost_usd"], session["active_seconds"], session["gentle_ai"]), (0.0006, 0.0, False))
        self.assertEqual(session["claude_code"], "2.1.300")
        s.records.append({"type": "attachment", "timestamp": s._ts(), "attachment": {
            "type": "instructions", "files": [{"content": "# Agent Teams Lite — Orchestrator Instructions"}]}})
        self.assertTrue(self.measure(s)["session"]["gentle_ai"])

    def test_a_helper_subagents_summary_work_belongs_to_clover(self):
        s = Session()
        s.run(None, "python3 scripts/anthology_docx.py book.md antología/Antología.docx")      # the Antología
        s.use(None, "Read", {"file_path": "/plugin/skills/robin/references/summary.md"})        # the summary's rules
        s.say(None, out=7)                                                                      # still the summary
        s.run(None, 'python3 scripts/summary_docx.py s.json "resumen/Resumen Unidad.docx"')
        m = self.measure_helper(s)["components"]
        self.assertEqual(m["robin"]["output_tokens"], 10)
        self.assertEqual(m["clover"]["output_tokens"], 10 + 7 + 10)
        self.assertEqual(m["clover"]["tool_calls"], 2)
        self.assertEqual(metrics.COMPONENTS["clover"], "Resumen")

    def test_the_decks_photo_stage_is_measured_apart(self):
        s = Session()
        s.run(None, "python3 scripts/presentation_pptx.py spec.json drafts/Unidad.pptx")
        s.use(None, "Read", {"file_path": "/plugin/skills/nami/references/images.md"})
        s.run(None, 'python3 scripts/free_images.py search portada "una feria" images/')
        m = self.measure_helper(s)["components"]
        self.assertEqual((m["nami"]["tool_calls"], m["imagenes"]["tool_calls"]), (1, 2))
        self.assertEqual(metrics.COMPONENTS["imagenes"], "Imágenes de la presentación")

    def test_the_skill_the_session_loads_keeps_its_work_on_any_document(self):
        s = Session()
        s.run("profe-nakama:chopper", "python3 scripts/check_pages.py resumen/Resumen.docx")   # chopper reviewing it
        s.run("profe-nakama:kuma", "python3 scripts/cleanup.py review practicas/RA1/")
        s.run("profe-nakama:robin", "ls resumen/")
        m = self.measure(s)["components"]
        self.assertEqual(sorted(m), ["chopper", "kuma", "robin"])          # never the documents' owners

    def test_a_skill_called_with_the_skill_tool_owns_the_next_messages(self):
        s = Session()
        s.use("profe-nakama:luffy", "Skill", {"skill": "profe-nakama:brook", "args": "Proponé tres prácticas"})
        s.say(None, out=20)                         # Claude Code does not name brook again: it was loaded before
        m = self.measure(s)["components"]
        self.assertEqual((m["luffy"]["output_tokens"], m["brook"]["output_tokens"]), (10, 20))

    def test_a_helper_subagents_work_on_a_skills_document_belongs_to_that_skill(self):
        s = Session()
        s.say(None, out=5)                                                                              # nothing touched yet
        s.use(None, "Write", {"file_path": "/h/.profe-nakama/topics/Unidad/ra2.md", "content": "# RA2"})   # robin's book
        s.say(None, out=7)                                                                              # no marker: still robin
        s.run(None, "python3 scripts/questionnaire_docx.py q.json cuestionarios/Cuestionario RA2.docx")
        m = self.measure_helper(s)["components"]
        self.assertEqual((m["otros"]["output_tokens"], m["robin"]["output_tokens"], m["usopp"]["output_tokens"]), (5, 17, 10))

    def test_model_effort_and_thinking_are_kept_per_component(self):
        s = Session()
        s.say("profe-nakama:robin", effort="medium", thinking=12, blocks=2)    # one message, counted once
        s.say("profe-nakama:robin", effort="high", thinking=8)
        s.say("profe-nakama:robin", model="claude-haiku-5-5", effort="medium")
        s.say("profe-nakama:luffy", model="<synthetic>")                          # an API error, not a model
        m = self.measure(s)["components"]
        self.assertEqual(m["robin"]["models"], {"claude-opus-5-5": 2, "claude-haiku-5-5": 1})
        self.assertEqual(m["robin"]["efforts"], {"medium": 2, "high": 1})
        self.assertEqual(m["robin"]["thinking_tokens"], 20)
        self.assertEqual((m["luffy"]["models"], m["luffy"]["efforts"]), ({}, {}))

    def test_the_timeline_is_split_into_arranque_each_ra_and_cierre(self):
        s = Session()
        s.human("Quiero el material completo, con sus 3 resultados de aprendizaje")
        s.say("profe-nakama:luffy", out=1)                                                   # arranque
        s.use("profe-nakama:robin", "Write", {"file_path": "/t/ra1.md", "content": "RA1 RA2 RA3"})   # only the path counts
        s.say(None, out=2)                                                                   # no marker: still RA1
        s.run(None, "sd 'RA1 Antología: approved' tracker.md; echo RA2 started")             # names two: no move
        s.run(None, "python3 scripts/practice_docx.py p.json practicas/RA2/Práctica.docx")   # RA2
        s.run(None, "python3 scripts/stamp.py antología/Antología RA1.docx")                 # back to RA1's document
        s.use(None, "Skill", {"skill": "profe-nakama:usopp", "args": "Cuestionario RA3"})    # RA3
        s.use("profe-nakama:luffy", "Skill", {"skill": "profe-nakama:nami", "args": "Antología aprobada"})   # still RA3
        s.run(None, "python3 scripts/presentation_pptx.py presentation/RA1.json out.pptx")   # RA1's slides: RA1, not cierre
        seg = self.measure(s)["segments"]
        out = lambda part: sum(c["output_tokens"] for c in part.values())
        self.assertEqual(out(seg["arranque"]), 1)
        self.assertEqual([(r["n"], out(r["components"])) for r in seg["ras"]],
                         [(1, 10 + 2 + 10 + 10 + 10), (2, 10), (3, 10 + 10)])
        self.assertEqual(out(seg["cierre"]), 0)
        self.assertEqual(seg["ras"][0]["components"]["nami"]["output_tokens"], 10)

    def test_the_segments_add_up_to_the_components(self):
        s = Session()
        s.say("profe-nakama:luffy")
        s.run("profe-nakama:robin", "python3 scripts/anthology_docx.py book.md antología/Antología RA1.docx", error=True)
        s.human("Aprobado")
        s.run(None, "python3 scripts/practice_docx.py p.json practicas/RA2/a.docx")
        m = self.measure(s)
        for key in ("output_tokens", "tool_errors", "iterations", "active_seconds"):
            parts = [m["segments"]["arranque"], *[r["components"] for r in m["segments"]["ras"]], m["segments"]["cierre"]]
            self.assertAlmostEqual(sum(c[key] for part in parts for c in part.values()),
                                   sum(c[key] for c in m["components"].values()))

    def test_a_crew_subagent_s_work_belongs_to_its_skill(self):
        main, sub = Session(), Session()
        main.human("Hacé la práctica del RA1")
        main.say("profe-nakama:luffy", out=10)                  # luffy launches brook as a subagent
        sub.t, sub.n = main.t, 100                             # its own message ids
        sub.say(None, out=40)                                   # the subagent's records name no skill
        sub.say(None, out=2)
        main.say(None, out=5)                                   # back in luffy's conversation
        folder = self.tmp / "s"
        folder.mkdir()
        path = main.save(folder)
        subs = folder / path.stem / "subagents"
        subs.mkdir(parents=True)
        (subs / "agent-a1.jsonl").write_text("\n".join(json.dumps(r) for r in sub.records), encoding="utf-8")
        (subs / "agent-a1.meta.json").write_text(json.dumps({"agentType": "profe-nakama:brook"}), encoding="utf-8")
        m = metrics.measure(*metrics.read_session(path))["components"]
        self.assertEqual(m["brook"]["output_tokens"], 42)
        self.assertEqual(m["luffy"]["output_tokens"], 15)        # luffy's own messages stay luffy's

    def test_a_new_session_does_not_carry_the_last_skill_of_the_previous_one(self):
        first, second = Session(), Session()
        first.human("Hacé el planeamiento")
        first.say("profe-nakama:franky", out=10)
        second.t, second.n = 7200, 100                          # a later session: chopper's diagnosis
        second.human("Hacé el diagnóstico")
        second.say(None, out=7)                                 # before chopper loads, no skill is at work yet
        second.say("profe-nakama:chopper", out=5)
        a, b = self.tmp / "a", self.tmp / "b"
        a.mkdir(), b.mkdir()
        m = metrics.measure(*metrics.read_sessions([first.save(a), second.save(b)]))["components"]
        self.assertEqual(m["franky"]["output_tokens"], 10)
        self.assertEqual(m["otros"]["output_tokens"], 7)
        self.assertEqual(m["chopper"]["output_tokens"], 5)

    def test_a_topic_made_over_several_sessions_is_one_run_with_its_ras_in_order(self):
        first, second = Session(), Session()
        first.human("Quiero la unidad")
        first.run("profe-nakama:robin", 'python3 scripts/anthology_docx.py b.md "antología/Antología RA1.docx"')
        second.t, second.n = 7200, 100                          # the next day, a new session of the same topic
        second.human("Sigamos con el RA2")
        second.run("profe-nakama:robin", 'python3 scripts/anthology_docx.py b.md "antología/Antología RA2.docx"')
        a, b = self.tmp / "a", self.tmp / "b"
        a.mkdir(), b.mkdir()
        m = metrics.measure(*metrics.read_sessions([second.save(b), first.save(a)]))
        self.assertEqual([r["n"] for r in m["segments"]["ras"]], [1, 2])
        self.assertEqual(m["session"]["cost_usd"], 0.0013)        # both sessions' tokens
        self.assertEqual((m["components"]["otros"]["iterations"], m["components"]["robin"]["iterations"]), (2, 0))   # each session opens with no skill
        self.assertEqual(m["components"]["robin"]["active_seconds"], 2 + 2)     # the night between is not work
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            metrics.main(["collect", str(first.save(a)), str(second.save(b)), "--version", "1.0.0", "--scenario", "Redes",
                          "--results", str(self.tmp / "r.json")])
        self.assertEqual(json.loads(out.getvalue())["session"]["cost_usd"], 0.0013)

    def test_cli_prints_the_measurement(self):
        s = Session()
        s.say("kuma", out=9)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(metrics.main(["collect", str(s.save(self.tmp))]), 0)
        self.assertEqual(json.loads(out.getvalue())["components"]["kuma"]["output_tokens"], 9)


START = datetime(2026, 11, 11, 14, tzinfo=timezone.utc)


class Thread:
    """The records of one conversation (the session's or one subagent's) at exact seconds from START, so every
    expected figure below is plain arithmetic."""

    def __init__(self, first_id=0):
        self.records, self.n = [], first_id

    @staticmethod
    def ts(at):
        return (START + timedelta(seconds=at)).strftime("%Y-%m-%dT%H:%M:%S.000Z")

    def say(self, at, skill=None, tool=None, model="claude-opus-5-5", out=10):
        self.n += 1
        content = [{"type": "text", "text": "…"}]
        if tool:
            content = [{"type": "tool_use", "id": f"tu{self.n}", "name": tool[0], "input": tool[1]}]
        self.records.append({"type": "assistant", "timestamp": self.ts(at), "attributionSkill": skill,
                             "message": {"id": f"msg{self.n}", "model": model, "content": content, "usage": {
                                 "input_tokens": 1, "output_tokens": out, "cache_read_input_tokens": 0,
                                 "cache_creation_input_tokens": 0}}})
        return f"tu{self.n}"

    def result(self, at, *tool_ids, permission="config", background=False, error=False, content="ok"):
        """A tool result; `permission` is who allowed the tool (Claude Code 2.1.3xx writes it on every result), None
        for an older Claude Code that writes nothing."""
        record = {"type": "user", "timestamp": self.ts(at), "message": {"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": i, "content": content, "is_error": error} for i in tool_ids]}}
        if permission:
            record["permissionDecision"] = {"decision": "accept", "source": permission}
        if background:
            record["toolUseResult"] = {"isAsync": True, "status": "async_launched"}
        self.records.append(record)

    def text(self, at, text, meta=False, compact=False):
        record = {"type": "user", "timestamp": self.ts(at), "message": {"role": "user", "content": text}}
        if meta:
            record["isMeta"] = True
        if compact:
            record["isCompactSummary"] = True
        self.records.append(record)

    def system(self, at, subtype, **fields):
        self.records.append(dict({"type": "system", "subtype": subtype, "timestamp": self.ts(at)}, **fields))


def write_session(folder, main, subagents=()):
    """The session file and its subagents' transcripts: `subagents` is a list of (thread, agentType or None)."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "session.jsonl"
    path.write_text("\n".join(json.dumps(r) for r in main.records), encoding="utf-8")
    if subagents:
        subs = folder / "session" / "subagents"
        subs.mkdir(parents=True)
        for k, (thread, agent, *handoff) in enumerate(subagents):
            (subs / f"agent-a{k}.jsonl").write_text("\n".join(json.dumps(r) for r in thread.records), encoding="utf-8")
            if agent:
                meta = dict({"agentType": agent}, **({"description": handoff[0]} if handoff else {}))
                (subs / f"agent-a{k}.meta.json").write_text(json.dumps(meta), encoding="utf-8")
    return path


class ActiveTime(unittest.TestCase):
    """Only the time the plugin works counts (S1.3): every way a wait for the teacher can reach the clock is pinned here,
    with the exact seconds expected."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def measure(self, main, subagents=()):
        return metrics.measure(*metrics.read_session(write_session(self.tmp, main, subagents)))

    def test_an_answer_given_with_the_question_buttons_is_not_work(self):
        m = Thread()
        m.text(0, "profe-nakama, hacé la Antología")
        m.say(2, "profe-nakama:luffy")
        ask = m.say(5, tool=("AskUserQuestion", {"questions": [{"question": "¿Está bien?"}]}))
        m.result(5 + 3 * 3600, ask, permission=None)        # older Claude Code: no permission record, the tool's name
        m.say(5 + 3 * 3600 + 4)
        ask = m.say(5 + 3 * 3600 + 14, tool=("AskUserQuestion", {"questions": []}))
        m.result(5 + 12 * 3600, ask, permission="user_temporary")       # how Claude Code 2.1.3xx writes the answer
        m.say(5 + 12 * 3600 + 6)
        out = self.measure(m)
        self.assertEqual(out["components"]["luffy"]["active_seconds"], 2 + 3 + 4 + 10 + 6)
        self.assertEqual(out["session"]["active_seconds"], 25)
        self.assertEqual(out["session"]["waits_left_out_seconds"]["question"], 3 * 3600 + (12 * 3600 - 3 * 3600 - 14))

    def test_days_without_work_before_a_typed_message_are_not_work(self):
        m = Thread()
        m.say(0, "profe-nakama:robin")
        m.say(10)
        m.text(10 + 3 * 86400, "Seguimos con el RA 2")
        m.say(10 + 3 * 86400 + 5)
        out = self.measure(m)
        self.assertEqual(out["components"]["robin"]["active_seconds"], 15)
        self.assertEqual(out["session"]["span_seconds"], 10 + 3 * 86400 + 5)

    def test_the_wait_for_a_background_notification_is_not_work_and_the_subagents_own_work_is(self):
        m, sub = Thread(), Thread(first_id=100)
        m.text(0, "profe-nakama, hacé la práctica")
        launch = m.say(1, "profe-nakama:luffy", tool=("Agent", {"subagent_type": "profe-nakama:brook",
                                                                "run_in_background": True}))
        m.result(2, launch, background=True)               # launched: the tool answers at once
        m.say(3)                                           # luffy ends its turn and the session sits idle
        sub.text(2, "Hacé la práctica del RA 1")
        sub.say(4)
        run = sub.say(14, tool=("Bash", {"command": "python3 scripts/practice_docx.py p.json p.docx"}))
        sub.result(34, run)
        sub.say(40)
        m.text(2400, "<task-notification>agent done</task-notification>")     # 40 minutes later the harness wakes it
        m.say(2405)
        out = self.measure(m, [(sub, "profe-nakama:brook")])
        self.assertEqual(out["components"]["luffy"]["active_seconds"], 1 + 1 + 1 + 5)
        self.assertEqual(out["components"]["brook"]["active_seconds"], 2 + 10 + 20 + 6)
        self.assertEqual(out["session"]["active_seconds"], 8 + 38)
        self.assertEqual(out["session"]["wall_seconds"], 40 + 5)     # [0, 40] while both worked, then [2400, 2405]

    def test_a_subagent_the_session_waits_for_is_counted_once_in_its_own_transcript(self):
        m, sub = Thread(), Thread(first_id=100)
        m.text(0, "profe-nakama, hacé el cuestionario")
        call = m.say(1, "profe-nakama:luffy", tool=("Agent", {"subagent_type": "profe-nakama:usopp"}))
        sub.text(1, "Escribí las preguntas")
        sub.say(3)
        sub.say(53)
        m.result(60, call)                                 # the foreground call returns when the subagent ends
        m.say(62)
        out = self.measure(m, [(sub, "profe-nakama:usopp")])
        self.assertEqual(out["components"]["luffy"]["active_seconds"], 1 + 2)
        self.assertEqual(out["components"]["usopp"]["active_seconds"], 2 + 50)
        self.assertEqual(out["session"]["waits_left_out_seconds"]["subagent"], 59)

    def test_subagents_working_at_the_same_time_add_their_work_and_the_wall_time_is_their_union(self):
        m, a, b = Thread(), Thread(first_id=100), Thread(first_id=200)
        m.text(0, "profe-nakama, seguimos")
        m.say(5, "profe-nakama:luffy")
        a.text(10, "Antología")
        a.say(10)
        a.say(110)
        b.text(60, "Cuestionario")
        b.say(60)
        b.say(160)
        out = self.measure(m, [(a, "profe-nakama:robin"), (b, "profe-nakama:usopp")])
        self.assertEqual((out["components"]["robin"]["active_seconds"], out["components"]["usopp"]["active_seconds"]),
                         (100, 100))
        self.assertEqual(out["session"]["active_seconds"], 5 + 200)
        self.assertEqual(out["session"]["wall_seconds"], 5 + 150)    # [0, 5] and [10, 160]

    def test_compaction_is_work_but_the_wait_before_the_compact_command_is_not(self):
        m = Thread()
        m.say(0, "profe-nakama:nami")
        m.say(10)
        m.text(7200, "<command-name>/compact</command-name>")
        m.system(7273, "compact_boundary", compactMetadata={"trigger": "manual", "durationMs": 73000})
        m.text(7273, "This session is being continued from a previous conversation…", compact=True)
        m.say(7280)
        self.assertEqual(self.measure(m)["components"]["nami"]["active_seconds"], 10 + 73 + 7)

    def test_a_permission_prompt_the_teacher_answers_is_not_work_and_an_automatic_one_is(self):
        m = Thread()
        first = m.say(0, "profe-nakama:zoro", tool=("Bash", {"command": "rm -rf build"}))
        m.result(3600, first, permission="user_temporary")       # waited an hour for the teacher's click
        second = m.say(3605, tool=("Bash", {"command": "python3 scripts/exam_docx.py e.json e.docx"}))
        m.result(3625, second, permission="config")              # allowed by the settings: the script ran 20 s
        m.say(3626)
        out = self.measure(m)
        self.assertEqual(out["components"]["zoro"]["active_seconds"], 5 + 20 + 1)
        self.assertEqual(out["session"]["waits_left_out_seconds"]["permission"], 3600)

    def test_a_usage_limit_pause_is_not_work(self):
        m = Thread()
        m.say(0, "profe-nakama:brook")
        m.say(10)
        m.say(12, model="<synthetic>", out=0)                   # «You've hit your limit»
        m.system(12, "informational", content="Usage limit reached · continuing automatically at 11pm")
        m.text(12 + 4 * 3600, "Your usage limit has reset. Continue the task.", meta=True)
        m.say(12 + 4 * 3600 + 3)
        self.assertEqual(self.measure(m)["components"]["brook"]["active_seconds"], 10 + 2 + 3)

    def test_a_subagent_resumed_hours_later_does_not_count_its_idle_time(self):
        m, sub = Thread(), Thread(first_id=100)
        m.say(0, "profe-nakama:luffy")
        sub.text(0, "Hacé el guion")
        sub.say(5)
        sub.say(15)
        sub.text(7215, "Cambiá la diapositiva 3")             # SendMessage two hours later
        sub.say(7225)
        out = self.measure(m, [(sub, "profe-nakama:nami")])
        self.assertEqual(out["components"]["nami"]["active_seconds"], 5 + 10 + 10)

    def test_a_question_answered_together_with_another_tool_result_is_still_a_wait(self):
        m = Thread()
        m.say(0, "profe-nakama:luffy")
        read = m.say(1, tool=("Read", {"file_path": "/t/a.md"}))
        ask = m.say(1, tool=("AskUserQuestion", {"questions": []}))
        m.result(5000, read, ask)                               # both results in one record
        m.say(5002)
        self.assertEqual(self.measure(m)["components"]["luffy"]["active_seconds"], 1 + 0 + 2)

    def test_claude_codes_turn_times_are_never_used(self):
        m = Thread()
        m.say(0, "profe-nakama:robin")
        m.say(7)
        m.system(8, "turn_duration", durationMs=3 * 3600 * 1000)     # includes the wait for a question's answer
        session = self.measure(m)["session"]
        self.assertEqual(session["active_seconds"], 7)

    def test_records_of_another_thread_never_split_a_wait_into_work(self):
        m, sub = Thread(), Thread(first_id=100)
        m.text(0, "profe-nakama, hacé el examen")
        m.say(1, "profe-nakama:luffy")
        ask = m.say(2, tool=("AskUserQuestion", {"questions": []}))
        for k in range(10):                                     # a background subagent writes while the teacher reads
            sub.say(100 + k * 10)
        m.result(4000, ask)
        m.say(4001)
        out = self.measure(m, [(sub, "profe-nakama:zoro")])
        self.assertEqual(out["components"]["luffy"]["active_seconds"], 1 + 1 + 1)
        self.assertEqual(out["components"]["zoro"]["active_seconds"], 90)

    def test_the_session_reports_its_wall_clock_span_and_its_longest_stretch_of_work(self):
        m = Thread()
        m.say(0, "profe-nakama:robin")
        m.say(30)
        m.say(400)
        session = self.measure(m)["session"]
        self.assertEqual((session["span_seconds"], session["longest_work_gap_seconds"], session["method"]),
                         (400, 370, metrics.METHOD))


class Plausibility(unittest.TestCase):
    """An implausible number stops the measurement and the report with a plain message; nothing is written (S1.5)."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.results = self.tmp / "results.json"
        self.html, self.readme = self.tmp / "index.html", self.tmp / "README.md"
        self.readme.write_text("# Profe Nakama\n", encoding="utf-8")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def good_run(self):
        m = Thread()
        m.text(0, "profe-nakama, hacé la práctica")
        m.say(2, "profe-nakama:brook")
        m.say(12)
        m.records.append({"type": "attachment", "timestamp": m.ts(13), "attachment": {
            "type": "instructions", "files": [{"content": "Agent Teams Lite"}]}})
        return metrics.record(write_session(self.tmp / "s", m), "Beta", "prueba", self.results)

    def report(self):
        with contextlib.redirect_stdout(io.StringIO()):
            return metrics.main(["report", "--results", str(self.results), "--html", str(self.html),
                                 "--readme", str(self.readme)])

    def tamper(self, change):
        data = metrics.load(self.results)
        change(data["runs"][0])
        self.results.write_text(json.dumps(data), encoding="utf-8")

    def assert_refused(self, *words):
        with self.assertRaises(SystemExit) as stop:
            self.report()
        for word in words:
            self.assertIn(word, str(stop.exception))
        self.assertFalse(self.html.exists())
        self.assertEqual(self.readme.read_text(encoding="utf-8"), "# Profe Nakama\n")

    def test_a_plausible_run_is_reported(self):
        self.good_run()
        self.assertEqual(self.report(), 0)
        self.assertTrue(self.html.exists())

    def test_collect_refuses_an_impossible_number_and_keeps_nothing(self):
        m = Thread()
        m.say(0, "profe-nakama:brook")
        m.say(10)
        path = write_session(self.tmp / "s", m)
        real = metrics.measure

        def broken(*args):
            out = real(*args)
            out["session"]["wall_seconds"] = out["session"]["span_seconds"] + 60     # a bug that adds time
            return out
        metrics.measure = broken
        try:
            for argv in (["--version", "Beta", "--scenario", "prueba", "--results", str(self.results)], []):
                with self.assertRaises(SystemExit) as stop:
                    metrics.main(["collect", str(path), *argv])
                self.assertIn("duración de la sesión", str(stop.exception))
        finally:
            metrics.measure = real
        self.assertFalse(self.results.exists())

    def test_report_refuses_components_that_do_not_add_up_to_the_session(self):
        self.good_run()
        self.tamper(lambda run: run["session"].update(active_seconds=run["session"]["active_seconds"] + 100))
        self.assert_refused("Beta", "no coincide")

    def test_report_refuses_active_time_longer_than_the_wall_clock_span(self):
        self.good_run()
        self.tamper(lambda run: run["session"].update(wall_seconds=run["session"]["span_seconds"] + 50))
        self.assert_refused("Beta", "duración")

    def test_report_refuses_a_negative_figure(self):
        self.good_run()
        self.tamper(lambda run: run["components"]["brook"].update(retries=-1))
        self.assert_refused("Beta", "negativ")

    def test_report_refuses_a_run_measured_another_way(self):
        self.good_run()
        self.tamper(lambda run: run["session"].pop("method"))    # the two thrown-away runs had no method
        self.assert_refused("Beta", "otra forma")

    def test_report_refuses_a_verdict_kept_with_the_old_single_count(self):
        self.good_run()
        self.tamper(lambda run: run["quality"].update(brook={"first_try": False, "corrections": 2, "issues": 0,
                                                             "note": ""}))
        self.assert_refused("Beta", "brook")


class Reworks(unittest.TestCase):
    """One rule for every version (S1.4): the plugin's redos and the teacher's hand edits are both always given and
    never mixed."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.results = self.tmp / "results.json"
        m = Thread()
        m.text(0, "profe-nakama, hacé la Antología")
        m.say(2, "profe-nakama:robin")
        metrics.record(write_session(self.tmp / "s", m), "Beta", "prueba", self.results)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def verdict(self, *extra):
        return metrics.main(["verdict", "--version", "Beta", "--scenario", "prueba", "--component", "robin",
                             "--mode", "clean", "--results", str(self.results), *extra])

    def test_a_verdict_needs_every_option_written_out(self):
        for missing in (["--hand-edits", "--issues", "0"], ["--redo-requests", "--issues", "0"],
                        ["--redo-requests", "--hand-edits"]):
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as stop:
                self.verdict(*missing)
            self.assertEqual(stop.exception.code, 2)
        self.assertEqual(metrics.load(self.results)["runs"][0]["quality"], {})

    def test_the_old_options_are_gone(self):
        for old in (["--corrections", "2"], ["--first-try", "no"]):
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                self.verdict("--redo-requests", "--hand-edits", "--issues", "0", *old)

    def test_a_negative_count_of_problems_is_refused(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            self.verdict("--redo-requests", "--hand-edits", "--issues", "-1")

    def test_reworks_are_the_validators_redos_plus_the_redo_requests_and_never_the_hand_edits(self):
        run = metrics.load(self.results)["runs"][0]
        run["mode"] = "gentle-ai"
        run["components"]["robin"]["regenerated_documents"] = 4
        run["segments"]["arranque"]["robin"]["regenerated_documents"] = 4     # the page draws the parts of the run
        run["quality"] = {"robin": {"redo_requests": ["t1", "t2"], "hand_edits": [f"h{k}" for k in range(7)],
                                    "issues": 0, "first_try": False, "note": ""}}
        robin = json.loads(benchmark_report.page([run], {}).split("const D = ", 1)[1].split(";\nconst css", 1)[0])[
            "versions"][0]["skills"]["robin"]
        self.assertEqual((robin["dobles"], robin["tuyos"], robin["a_mano"]), (4 + 2, 2, 7))

    def test_the_readme_shows_redo_requests_and_hand_edits_apart(self):
        run = metrics.load(self.results)["runs"][0]
        run.update(mode="gentle-ai", version="1.0.0")
        run["quality"] = {"robin": {"redo_requests": ["t1", "t2"], "hand_edits": [f"h{k}" for k in range(7)],
                                    "issues": 1, "first_try": False, "note": ""}}
        section = benchmark_report.readme_section([run])
        self.assertIn("| ✏️ Cambios pedidos al plugin <sub>veces</sub> | **2** |", section)
        self.assertIn("| 🖐️ Arreglos a mano del docente <sub>veces</sub> | **7** |", section)


class NoAlfaAndNoMeasurements(unittest.TestCase):
    """Both thrown-away measurements are gone, there is no Alfa, and the report says plainly that nothing is measured
    (S1.1, S1.2)."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_the_stored_results_are_empty(self):
        self.assertEqual(metrics.load(metrics.RESULTS), {"runs": []})

    def test_the_report_with_no_measurement_says_so_on_the_page_and_in_the_readme(self):
        results, html, readme = self.tmp / "r.json", self.tmp / "index.html", self.tmp / "README.md"
        results.write_text('{"runs": []}', encoding="utf-8")
        readme.write_text("# Profe Nakama\n", encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(metrics.main(["report", "--results", str(results), "--html", str(html),
                                           "--readme", str(readme)]), 0)
        page = html.read_text(encoding="utf-8")
        self.assertEqual(json.loads(page.split("const D = ", 1)[1].split(";\nconst css", 1)[0])["versions"], [])
        self.assertIn("Todavía no hay mediciones", page)
        self.assertIn("_Todavía no hay mediciones._", readme.read_text(encoding="utf-8"))

    def test_there_is_no_alfa_option_nor_alfa_version(self):
        m = Thread()
        m.say(0, "profe-nakama:robin")
        path = write_session(self.tmp, m)
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as stop:
            metrics.main(["collect", str(path), "--version", "Beta", "--alfa", "--results", str(self.tmp / "r.json")])
        self.assertEqual(stop.exception.code, 2)
        with self.assertRaises(SystemExit) as stop:
            metrics.record(path, "Alfa", "prueba", self.tmp / "r.json")
        self.assertIn("Beta", str(stop.exception))
        self.assertFalse((self.tmp / "r.json").exists())

    def test_nothing_in_the_report_mentions_the_alfa(self):
        source = (Path(metrics.__file__).parent / "benchmark_report.py").read_text(encoding="utf-8")
        self.assertNotIn("alfa", source.lower())
        own = Path(metrics.__file__).read_text(encoding="utf-8").lower()
        self.assertEqual(own.count("alfa"), 2)                  # only the refusal of an «Alfa» version, above
        self.assertNotIn("--alfa", own)

    def test_beta_sorts_before_every_numbered_version(self):
        self.assertEqual(sorted(["1.0.0", "Beta", "0.9.1"], key=metrics.version_key), ["Beta", "0.9.1", "1.0.0"])


FIXTURES = Path(__file__).resolve().parent / "fixtures" / "metrics"


class ReviewerCases(unittest.TestCase):
    """The independent reviewer's cases (tests/fixtures/metrics, one folder each), with the seconds each must give."""

    def measure(self, case):
        files = sorted((FIXTURES / case).glob("s*.jsonl"))
        return metrics.measure(*metrics.read_sessions(files))

    def test_a_permission_prompts_without_a_permission_record_are_never_counted_as_work(self):
        session = self.measure("A_permission_without_record")["session"]
        self.assertEqual(session["active_seconds"], 10 * 5 + 5)               # only the model's own messages
        self.assertEqual(session["unclassified"]["seconds"], 10 * 19 * 60)      # listed, so it can be looked at
        self.assertEqual(len(session["unclassified"]["gaps"]), 10)
        self.assertEqual(session["unclassified"]["gaps"][0], {"seconds": 1140.0, "transcript": "s0.jsonl",
                                                              "start": "2026-11-01T12:00:05Z", "end": "2026-11-01T12:19:05Z"})

    def test_b_records_a_resumed_session_copies_into_its_new_file_count_once(self):
        session = self.measure("B_resumed_copy")["session"]
        # the copy would double both figures; the 60 s command has no permission record, so it is listed apart
        self.assertEqual((session["active_seconds"], session["unclassified"]["seconds"]), (10 + 30 + 60, 60))

    def test_c_the_work_before_the_teacher_presses_esc_counts(self):
        self.assertEqual(self.measure("C_interrupt")["session"]["active_seconds"], 5 + 60 + 5)

    def test_d_a_background_command_with_no_permission_record_is_listed_and_the_idle_hours_are_not_work(self):
        session = self.measure("D_background_bash")["session"]
        self.assertEqual((session["active_seconds"], session["unclassified"]["seconds"]), (5 + 2 + 4, 1))

    def test_e_a_blocking_taskoutput_on_a_working_subagent_counts_once(self):
        out = self.measure("E_taskoutput")
        self.assertEqual(out["components"]["nami"]["active_seconds"], 900)
        self.assertEqual(out["components"]["luffy"]["active_seconds"], 5 + 4 + 5)
        self.assertEqual(out["session"]["unclassified"]["seconds"], 1)      # the launch, with no permission record
        self.assertEqual(out["session"]["waits_left_out_seconds"]["subagent"], 900)

    def test_f_a_subagent_with_no_transcript_is_counted_and_said(self):
        session = self.measure("F_agent_without_transcript")["session"]
        self.assertEqual((session["active_seconds"], session["subagents_without_transcript"]), (5 + 600 + 5, 1))

    def test_g_a_permission_the_teacher_refused_is_a_wait(self):
        session = self.measure("G_refused_permission")["session"]
        self.assertEqual((session["active_seconds"], session["waits_left_out_seconds"]["permission"]), (5 + 5, 7200))

    def test_h_a_message_with_an_image_two_days_later_is_a_wait(self):
        self.assertEqual(self.measure("H_image_message")["session"]["active_seconds"], 5 + 5)

    def test_i_an_always_allow_answer_is_a_wait(self):
        self.assertEqual(self.measure("I_always_allow")["session"]["active_seconds"], 5 + 5)

    def test_j_a_subagent_resumed_by_a_message_does_not_count_its_idle_time(self):
        out = self.measure("J_subagent_resumed")
        self.assertEqual(out["components"]["nami"]["active_seconds"], 594 + 100)
        self.assertEqual(out["components"]["luffy"]["active_seconds"], 5 + 1 + 5)   # the launch is unclassified


class TurnEndsAndCompactions(unittest.TestCase):
    """After Claude Code writes the end of a turn nothing is work until a message proves it, and a compaction counts
    only the seconds Claude Code says it took (the reviewer's case K; the 2.1.310 session b8a30f58)."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def measure(self, m):
        return metrics.measure(*metrics.read_session(write_session(self.tmp / "s", m)))["session"]

    def test_k_two_idle_hours_before_an_automatic_compaction_are_not_work(self):
        session = ReviewerCases().measure("K_idle_before_compaction")["session"]
        self.assertEqual(session["active_seconds"], 10 + 60 + 10)      # the reply, the compaction, the next reply
        self.assertEqual(session["waits_left_out_seconds"]["idle"], 2 * 3600 - 10 - 60)
        self.assertEqual(session["long_tasks"], [])

    def test_the_compaction_summary_written_before_its_boundary_still_counts_only_its_length(self):
        m = Thread()
        m.say(0, "profe-nakama:luffy")
        m.say(10)
        m.system(11, "stop_hook_summary")
        m.text(3600, "This session is being continued…", compact=True)       # Claude Code 2.1.3xx order
        m.system(3600.4, "compact_boundary", compactMetadata={"trigger": "auto", "durationMs": 73000})
        m.say(3605)
        self.assertEqual(self.measure(m)["active_seconds"], 10 + 73 + 5)

    def test_a_compaction_with_no_recorded_length_after_the_turn_ended_is_listed_not_counted(self):
        m = Thread()
        m.say(0, "profe-nakama:luffy")
        m.system(1, "turn_duration", durationMs=1000)
        m.text(1800, "This session is being continued…", compact=True)
        m.say(1805)
        session = self.measure(m)
        self.assertEqual((session["active_seconds"], session["unclassified"]["seconds"]), (5, 1800))

    def test_a_compaction_in_the_middle_of_a_turn_is_work(self):
        m = Thread()
        m.say(0, "profe-nakama:luffy")
        m.text(90, "This session is being continued…", compact=True)          # no turn end in between
        m.say(95)
        self.assertEqual(self.measure(m)["active_seconds"], 90 + 5)

    def test_nothing_after_the_end_of_a_turn_is_work_until_a_message_proves_it(self):
        m = Thread()
        m.say(0, "profe-nakama:luffy")
        m.say(4)
        m.system(5, "turn_duration", durationMs=4000)
        m.say(4000)                                       # a message with no prompt before it, an hour later
        m.say(4006)
        session = self.measure(m)
        self.assertEqual((session["active_seconds"], session["waits_left_out_seconds"]["idle"]), (4 + 6, 3996))


class Evidence(unittest.TestCase):
    """Every gap is classified by evidence, never by its length (creator, 2026-11-21): proven work counts however
    long, a gap nothing proves is listed and not counted, and neither stops the report."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def session(self):
        m = Thread()
        m.text(0, "profe-nakama, armá la presentación")
        build = m.say(5, "profe-nakama:luffy", tool=("Bash", {"command": "python3 scripts/presentation_pptx.py s.json"}))
        m.result(5 + 25 * 60, build)                            # a real 25-minute build, allowed by the settings
        render = m.say(5 + 25 * 60 + 5, tool=("Bash", {"command": "python3 render.py"}))
        m.result(5 + 25 * 60 + 5 + 45 * 60, render)             # a real 45-minute run
        odd = m.say(5 + 70 * 60 + 10, tool=("Bash", {"command": "ls"}))
        m.result(5 + 95 * 60 + 10, odd, permission=None)        # 25 minutes nothing explains
        m.say(5 + 95 * 60 + 12)
        m.records.append({"type": "attachment", "timestamp": m.ts(5 + 95 * 60 + 13), "attachment": {
            "type": "instructions", "files": [{"content": "Agent Teams Lite"}]}})
        return write_session(self.tmp / "s", m)

    def test_long_real_runs_count_the_one_over_30_minutes_is_flagged_and_the_unproven_gap_is_listed(self):
        session = metrics.measure(*metrics.read_session(self.session()))["session"]
        self.assertEqual(session["active_seconds"], 5 + 25 * 60 + 5 + 45 * 60 + 5 + 2)
        self.assertEqual([t["seconds"] for t in session["long_tasks"]], [45 * 60])
        self.assertEqual(session["long_tasks"][0]["component"], "luffy")
        self.assertEqual(session["unclassified"]["seconds"], 25 * 60)

    def test_a_call_refused_before_it_ran_takes_no_time_and_is_not_listed(self):
        m = Thread()
        m.say(0, "profe-nakama:robin")
        bad = m.say(3, tool=("Edit", {"file_path": "/t/a.md"}))
        m.result(3, bad, permission=None, error=True, content="<tool_use_error>String to replace not found")
        m.say(9)
        session = metrics.measure(*metrics.read_session(write_session(self.tmp / "z", m)))["session"]
        self.assertEqual((session["active_seconds"], session["unclassified"]), (3 + 6, {"seconds": 0, "gaps": []}))

    def test_neither_stops_collect_nor_the_report_and_both_are_shown(self):
        results, html, readme = self.tmp / "r.json", self.tmp / "index.html", self.tmp / "README.md"
        readme.write_text("# Profe Nakama\n", encoding="utf-8")
        err = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
            self.assertEqual(metrics.main(["collect", str(self.session()), "--version", "1.0.0", "--scenario", "prueba",
                                           "--results", str(results)]), 0)
            self.assertEqual(metrics.main(["report", "--results", str(results), "--html", str(html),
                                           "--readme", str(readme)]), 0)
        self.assertIn("Tiempo sin clasificar: 25 min", err.getvalue())
        self.assertIn("Tarea de más de 30 minutos: 45 min", err.getvalue())
        page = html.read_text(encoding="utf-8")
        version = json.loads(page.split("const D = ", 1)[1].split(";\nconst css", 1)[0])["versions"][0]
        self.assertEqual(version["sin_clasificar"]["minutos"], 25)
        self.assertEqual([t["minutos"] for t in version["largas"]], [45])
        self.assertIn("Tiempo sin clasificar", page)
        self.assertIn("Tarea de más de 30 minutos", page)
        text = readme.read_text(encoding="utf-8")
        self.assertIn("Tiempo sin clasificar", text)
        self.assertIn("tarea de más de 30 minutos", text)


class WhoWorks(unittest.TestCase):
    """The session's own work is luffy's (or the skill the session loads); crew subagents are their skill's; a
    helper subagent works for the owner of the document it touches (nota 86 (2))."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def measure(self, main, subagents=()):
        return metrics.measure(*metrics.read_session(write_session(self.tmp, main, subagents)))["components"]

    def test_the_sessions_work_on_a_skills_document_stays_luffys(self):
        m = Thread()
        m.text(0, "profe-nakama, revisá la práctica")
        m.say(2, "profe-nakama:luffy", out=7)
        run = m.say(4, tool=("Bash", {"command": "python3 scripts/practice_docx.py prácticas/p.json p.docx"}), out=5)
        m.result(10, run)
        m.say(12, out=3)
        comps = self.measure(m)
        self.assertEqual(set(comps), {"luffy", "otros"})               # «otros»: the teacher's first message
        self.assertEqual(comps["otros"]["output_tokens"], 0)
        self.assertEqual((comps["luffy"]["output_tokens"], comps["luffy"]["active_seconds"]), (15, 12))

    def test_a_skill_the_session_loads_takes_the_sessions_work(self):
        m = Thread()
        m.say(0, "profe-nakama:luffy")
        m.result(1, m.say(1, tool=("Skill", {"skill": "profe-nakama:chopper"})))
        m.say(3, out=9)
        self.assertEqual(self.measure(m)["chopper"]["output_tokens"], 9)

    def test_a_helper_subagent_works_for_the_owner_of_the_document_it_touches(self):
        m, sub = Thread(), Thread(first_id=100)
        m.say(0, "profe-nakama:luffy", out=1)
        sub.text(0, "Armá el mazo")
        build = sub.say(2, tool=("Bash", {"command": "python3 scripts/presentation_pptx.py presentation/s.json"}), out=6)
        sub.result(32, build)
        sub.say(35, out=4)
        comps = self.measure(m, [(sub, None)])                    # no crew agent type
        self.assertEqual((comps["nami"]["output_tokens"], comps["nami"]["active_seconds"]), (10, 2 + 30 + 3))
        self.assertEqual(comps["luffy"]["output_tokens"], 1)


class RaSplit(unittest.TestCase):
    """Each message goes to the learning outcome its work is about, from evidence, whatever the order the teacher made
    things in (RA RULE): here every Antología first, then the deck per RA, then the exam."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def launch(self, m, at, skill, description):
        call = m.say(at, tool=("Agent", {"subagent_type": f"profe-nakama:{skill}", "description": description,
                                         "prompt": "…", "run_in_background": True}))
        m.result(at + 1, call, background=True)

    def unit(self):
        m = Thread()
        m.text(0, "profe-nakama, hacé la unidad")
        m.say(3, "profe-nakama:luffy")                                       # the start: no RA yet
        self.launch(m, 4, "robin", "Antología RA 1")
        m.text(1000, "<task-notification>done</task-notification>")
        self.launch(m, 1002, "robin", "Antología RA 2")
        m.text(2000, "<task-notification>done</task-notification>")
        self.launch(m, 2001, "nami", "Presentación RA 1")                    # the deck, after both Antologías
        m.text(3000, "<task-notification>done</task-notification>")
        self.launch(m, 3001, "zoro", "Examen: diseño")
        m.text(4000, "<task-notification>done</task-notification>")
        m.say(4001, tool=("AskUserQuestion", {"questions": [{"question": "¿Aprobás el examen?"}]}))
        robin1, robin2, nami1, zoro = Thread(100), Thread(200), Thread(300), Thread(400)
        robin1.text(5, "Escribí la Antología del RA 1")
        robin1.say(10)
        robin1.say(105)
        robin2.text(1003, "Escribí la Antología del RA 2")
        robin2.say(1013)
        robin2.say(1053)
        nami1.text(2002, "Armá la presentación del RA 1")
        read = nami1.say(2010, tool=("Read", {"file_path": "/t/ra2.md"}))   # it reads RA 2's text: still RA 1's work
        nami1.result(2011, read)
        nami1.say(2032)
        zoro.text(3002, "Diseñá el examen con el RA 1 y el RA 2")
        read = zoro.say(3010, tool=("Read", {"file_path": "/t/ra1.md"}))
        zoro.result(3011, read)
        zoro.say(3062)
        path = write_session(self.tmp / "u", m, [(robin1, "profe-nakama:robin", "Antología RA 1"),
                                                 (robin2, "profe-nakama:robin", "Antología RA 2"),
                                                 (nami1, "profe-nakama:nami", "Presentación RA 1"),
                                                 (zoro, "profe-nakama:zoro", "Examen: diseño")])
        return metrics.measure(*metrics.read_session(path))

    def active(self, part):
        return {name: c["active_seconds"] for name, c in part.items() if c["active_seconds"]}

    def test_each_documents_work_goes_to_its_ra_and_the_exam_to_the_cierre(self):
        seg = self.unit()["segments"]
        self.assertEqual(self.active(seg["arranque"]), {"luffy": 3})
        self.assertEqual([r["n"] for r in seg["ras"]], [1, 2])
        self.assertEqual(self.active(seg["ras"][0]["components"]), {"luffy": 1 + 1 + 1 + 1, "robin": 100, "nami": 30})
        self.assertEqual(self.active(seg["ras"][1]["components"]), {"luffy": 2 + 1, "robin": 50})
        self.assertEqual(self.active(seg["cierre"]), {"luffy": 1 + 1 + 1, "zoro": 60})

    def test_each_part_keeps_its_clock_time(self):
        walls = self.unit()["segments"]["wall_seconds"]
        self.assertEqual(walls, {"arranque": 3, "ras": [1 + 1 + 100 + 1 + 1 + 30, 2 + 1 + 50],
                                 "cierre": 1 + 1 + 60 + 1})

    def test_with_no_handoff_the_session_follows_the_ra_its_tools_name_alone(self):
        s = Session()
        s.say("profe-nakama:luffy", out=1)                                                            # arranque
        s.run(None, 'python3 scripts/anthology_docx.py b.md "antología/Antología RA2.docx"')          # RA 2
        s.say(None, out=3)                                                                            # still RA 2
        s.run(None, "python3 scripts/practice_docx.py p.json practicas/RA1/a.docx")                   # back to RA 1
        s.run(None, "echo RA1 approved, RA2 next")                                                    # names two: no move
        seg = metrics.measure(*metrics.read_session(s.save(self.tmp)))["segments"]
        out = lambda part: sum(c["output_tokens"] for c in part.values())
        self.assertEqual((out(seg["arranque"]), [(r["n"], out(r["components"])) for r in seg["ras"]], out(seg["cierre"])),
                         (1, [(1, 20), (2, 13)], 0))

    def test_a_subagent_about_several_ras_shares_its_work_among_them_never_in_the_cierre(self):
        m, sub = Thread(), Thread(100)
        m.say(0, "profe-nakama:luffy")
        sub.text(0, "Reestructurá los temas del RA 1 y del RA 2 en la Antología")
        sub.say(20, out=6)
        sub.say(100, out=4)
        path = write_session(self.tmp / "s", m, [(sub, "profe-nakama:robin", "Reestructurar temas 1 y 2")])
        out = metrics.measure(*metrics.read_session(path))
        seg = out["segments"]
        self.assertEqual([(r["n"], r["components"]["robin"]["active_seconds"], r["components"]["robin"]["messages"])
                          for r in seg["ras"]], [(1, 50, 1), (2, 50, 1)])
        self.assertEqual(seg["wall_seconds"]["ras"], [50, 50])
        self.assertEqual(self.active(seg["cierre"]), {})
        self.assertEqual((out["components"]["robin"]["messages"], out["components"]["robin"]["output_tokens"]), (2, 10))
        self.assertEqual(metrics.plausibility_problems(dict(out, version="1.0.0", scenario="x", quality={})), [])

    def test_a_handoff_with_no_ra_takes_the_ra_its_first_prompt_names(self):
        m, sub = Thread(), Thread(100)
        m.say(0, "profe-nakama:luffy")
        sub.text(0, "Corregí las diapositivas 17 y 23 de la presentación del RA 3")
        sub.say(5)
        sub.say(25)
        path = write_session(self.tmp / "h", m, [(sub, "profe-nakama:nami", "Corregir diapositivas 17 y 23")])
        seg = metrics.measure(*metrics.read_session(path))["segments"]
        self.assertEqual([(r["n"], self.active(r["components"])) for r in seg["ras"]], [(3, {"nami": 25})])


class RealHours(unittest.TestCase):
    """The headline time is the clock time something worked; each component keeps its own work (creator: «solo debía
    contar las horas reales»)."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.results = self.tmp / "r.json"
        m, a, b = Thread(), Thread(first_id=100), Thread(first_id=200)
        m.text(0, "profe-nakama, seguimos")
        m.say(5, "profe-nakama:luffy")
        a.text(10, "Antología")
        a.say(10)
        a.say(110)
        b.text(60, "Cuestionario")
        b.say(60)
        b.say(160)
        write_session(self.tmp / "s", m, [(a, "profe-nakama:robin"), (b, "profe-nakama:usopp")])
        self.run_ = metrics.record(self.tmp / "s" / "session.jsonl", "1.0.0", "prueba", self.results)
        self.run_["mode"] = "gentle-ai"

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_the_page_and_the_readme_show_the_clock_time_and_each_component_its_own(self):
        version = json.loads(benchmark_report.page([self.run_], {}).split("const D = ", 1)[1]
                             .split(";\nconst css", 1)[0])["versions"][0]
        self.assertAlmostEqual(version["tiempo"], 155 / 60, places=2)          # not 205 / 60
        self.assertAlmostEqual(version["skills"]["robin"]["tiempo"], 100 / 60, places=2)
        section = benchmark_report.readme_section([self.run_])
        row = next(line for line in section.splitlines() if "Tiempo de trabajo" in line)
        self.assertIn("**2,6**", row)                                           # 155 s in minutes

    def tampered(self, change):
        run = json.loads(json.dumps(self.run_))
        change(run)
        return metrics.plausibility_problems(run)

    def test_a_components_clock_longer_than_the_sessions_is_refused(self):
        problems = self.tampered(lambda r: r["components"]["robin"].update(wall_seconds=999))
        self.assertTrue(any("más largo que el reloj de toda la sesión" in p for p in problems))

    def test_more_work_than_its_conversations_could_do_is_refused(self):
        problems = self.tampered(lambda r: r["components"]["robin"].update(active_seconds=250))
        self.assertTrue(any("no puede ser" in p for p in problems))

    def test_parts_whose_clock_does_not_square_with_the_session_are_refused(self):
        problems = self.tampered(lambda r: r["segments"]["wall_seconds"].update(arranque=0, cierre=0, ras=[]))
        self.assertTrue(any("reloj de sus partes" in p for p in problems))

    def test_parts_working_at_the_same_time_share_the_clock_and_add_up_to_the_sessions(self):
        m, a, b = Thread(), Thread(100), Thread(200)
        m.text(0, "profe-nakama, seguimos")
        m.say(5, "profe-nakama:luffy")
        a.text(10, "Antología del RA 1")
        a.say(10)
        a.say(110)
        b.text(60, "Cuestionario del RA 2")
        b.say(60)
        b.say(160)
        path = write_session(self.tmp / "p", m, [(a, "profe-nakama:robin", "Antología RA 1"),
                                                 (b, "profe-nakama:usopp", "Cuestionario RA 2")])
        run = metrics.record(path, "1.1.0", "prueba", self.results)
        walls = run["segments"]["wall_seconds"]
        self.assertEqual(walls, {"arranque": 5, "ras": [50 + 25, 25 + 50], "cierre": 0})     # 50 s shared, half each
        self.assertEqual(walls["arranque"] + sum(walls["ras"]) + walls["cierre"], run["session"]["wall_seconds"])
        run["mode"] = "gentle-ai"
        version = json.loads(benchmark_report.page([run], {}).split("const D = ", 1)[1]
                             .split(";\nconst css", 1)[0])["versions"][0]
        self.assertAlmostEqual(version["tiempo"], run["session"]["wall_seconds"] / 60, places=2)   # minutes, to 0.01
        tampered = json.loads(json.dumps(run))
        tampered["segments"]["wall_seconds"]["ras"] = [100, 100]                                # the old overlap
        self.assertTrue(any("no coincide con el de la sesión" in p for p in metrics.plausibility_problems(tampered)))

    def test_the_real_run_has_no_problem(self):
        self.assertEqual(metrics.plausibility_problems(self.run_), [])


class VerdictMoments(unittest.TestCase):
    """Each redo request and hand edit is the moment of a teacher message of the measured sessions (S1.4)."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.results = self.tmp / "results.json"
        m = Thread()
        m.text(0, "profe-nakama, hacé la Antología")
        m.say(2, "profe-nakama:luffy")
        ask = m.say(4, tool=("AskUserQuestion", {"questions": []}))
        m.result(600, ask, permission="user_temporary")          # 14:10:00, answered with a button
        m.text(1200, "Cambiá el título del capítulo 2")           # 14:20:00
        m.text(1500, "[Request interrupted by user]")             # 14:25:00, the mark Esc leaves
        m.text(1800, "Ya arreglé la tabla a mano")                # 14:30:00
        robin, usopp = Thread(100), Thread(200)
        robin.text(5, "Escribí la Antología del RA 1")
        robin.say(10)
        robin.say(60)                                             # robin works from 14:00:05
        usopp.text(1300, "Escribí el cuestionario del RA 1")
        usopp.say(1310)                                           # usopp works only from 14:21:40
        path = write_session(self.tmp / "s", m, [(robin, "profe-nakama:robin", "Antología RA 1"),
                                                 (usopp, "profe-nakama:usopp", "Cuestionario RA 1")])
        metrics.record(path, "Beta", "prueba", self.results)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_an_interruption_is_neither_a_teacher_message_nor_an_iteration_and_no_verdict_can_name_it(self):
        run = metrics.load(self.results)["runs"][0]
        self.assertNotIn("2026-11-11T14:25:00Z", run["teacher_messages"])
        self.assertEqual(sum(c["iterations"] for c in run["components"].values()), 3)    # the three typed messages
        code, err = self.verdict("robin", "--redo-requests", "2026-11-11T14:25:00Z", "--hand-edits", "--issues", "0")
        self.assertEqual(code, 4)
        self.assertIn("no hay ningún mensaje", err)

    def test_a_compaction_summary_is_no_teacher_message(self):
        m = Thread()
        m.say(0, "profe-nakama:luffy")
        m.text(40, "This session is being continued…", compact=True)
        out = metrics.measure(*metrics.read_session(write_session(self.tmp / "c", m)))
        self.assertEqual((out["teacher_messages"], sum(c["iterations"] for c in out["components"].values())), ([], 0))

    def test_a_request_before_the_component_did_anything_is_refused(self):
        code, err = self.verdict("usopp", "--redo-requests", "2026-11-11T14:20:00Z", "--hand-edits", "--issues", "0")
        self.assertEqual(code, 4)
        self.assertIn("antes de que usopp hiciera nada", err)
        code, err = self.verdict("zoro", "--redo-requests", "2026-11-11T14:30:00Z", "--hand-edits", "--issues", "0")
        self.assertIn("nunca trabajó", err)
        code, _ = self.verdict("usopp", "--redo-requests", "2026-11-11T14:30:00Z", "--hand-edits", "--issues", "0")
        self.assertEqual(code, 0)

    def verdict(self, component, *extra):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code = metrics.main(["verdict", "--version", "Beta", "--scenario", "prueba", "--component", component,
                                 "--mode", "clean", "--results", str(self.results), *extra])
        return code, err.getvalue()

    def quality(self):
        return metrics.load(self.results)["runs"][0]["quality"]

    def test_the_run_keeps_when_the_teacher_wrote_or_answered(self):
        self.assertEqual(metrics.load(self.results)["runs"][0]["teacher_messages"],
                         ["2026-11-11T14:00:00Z", "2026-11-11T14:10:00Z", "2026-11-11T14:20:00Z", "2026-11-11T14:30:00Z"])

    def test_the_moments_are_kept_and_counted(self):
        code, _ = self.verdict("robin", "--redo-requests", "2026-11-11T14:20:00Z", "2026-11-11T14:10:00+00:00",
                               "--hand-edits", "2026-11-11T08:30:00-06:00", "--issues", "0")
        self.assertEqual(code, 0)
        self.assertEqual(self.quality()["robin"], {"redo_requests": ["2026-11-11T14:20:00Z", "2026-11-11T14:10:00Z"],
                                                   "hand_edits": ["2026-11-11T14:30:00Z"], "issues": 0,
                                                   "first_try": False, "note": ""})

    def test_a_moment_with_no_teacher_message_is_refused(self):
        code, err = self.verdict("robin", "--redo-requests", "2026-11-11T14:20:05Z", "--hand-edits", "--issues", "0")
        self.assertEqual(code, 4)
        self.assertIn("no hay ningún mensaje", err)
        self.assertEqual(self.quality(), {})

    def test_one_message_never_counts_twice(self):
        code, err = self.verdict("robin", "--redo-requests", "2026-11-11T14:20:00Z", "--hand-edits",
                                 "2026-11-11T14:20:00Z", "--issues", "0")
        self.assertEqual(code, 4)
        self.verdict("robin", "--redo-requests", "2026-11-11T14:20:00Z", "--hand-edits", "--issues", "0")
        code, err = self.verdict("usopp", "--redo-requests", "2026-11-11T14:20:00Z", "--hand-edits", "--issues", "0")
        self.assertEqual(code, 4)
        self.assertIn("ya cuenta", err)

    def test_none_is_written_as_the_bare_option_and_means_first_try(self):
        code, _ = self.verdict("robin", "--redo-requests", "--hand-edits", "--issues", "0")
        self.assertEqual(code, 0)
        self.assertTrue(self.quality()["robin"]["first_try"])

    def test_something_that_is_not_a_moment_is_refused(self):
        code, err = self.verdict("robin", "--redo-requests", "2", "--hand-edits", "--issues", "0")
        self.assertEqual(code, 4)
        self.assertIn("no es un momento", err)


class PublishedTexts(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_no_alfa_in_the_version_summaries_nor_on_the_page(self):
        self.assertNotIn("alfa", (metrics.ROOT / "benchmarks" / "versions.json").read_text(encoding="utf-8").lower())
        without_images = lambda html: re.sub(r"data:image/[^\"']+", "", html)      # base64 can spell anything
        self.assertNotIn("alfa", without_images((metrics.ROOT / "docs" / "index.html").read_text(encoding="utf-8")).lower())
        self.assertNotIn("alfa", without_images(benchmark_report.page([])).lower())

    def test_report_always_rewrites_the_readme_section(self):
        results, html, readme = self.tmp / "r.json", self.tmp / "index.html", self.tmp / "README.md"
        results.write_text('{"runs": []}', encoding="utf-8")
        readme.write_text("# Profe Nakama\n\n## Rendimiento por versión\n\n" + benchmark_report.START +
                          "\n| viejo | 141 h |\n" + benchmark_report.END + "\n\nFinal.\n", encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()):
            metrics.main(["report", "--results", str(results), "--html", str(html), "--readme", str(readme)])
        text = readme.read_text(encoding="utf-8")
        self.assertNotIn("viejo", text)
        self.assertIn(benchmark_report.START + "\n_Todavía no hay mediciones._\n" + benchmark_report.END, text)
        self.assertTrue(text.endswith("Final.\n"))

    def test_the_repositorys_readme_section_is_what_report_writes_today(self):
        runs = [benchmark_report.fair(r) for r in metrics.load(metrics.RESULTS)["runs"]]
        readme = (metrics.ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn(benchmark_report.readme_section(runs), readme)


class Results(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.results = self.tmp / "benchmarks" / "results.json"

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def session(self, out=10, gentle=False, name="s"):
        s = Session()
        s.human("Quiero la práctica")
        s.say("brook", out=out)
        if gentle:
            s.records.append({"type": "attachment", "timestamp": s._ts(), "attachment": {
                "type": "instructions", "files": [{"content": "Agent Teams Lite"}]}})
        folder = self.tmp / name
        folder.mkdir(exist_ok=True)
        return s.save(folder)

    def runs(self):
        return json.loads(self.results.read_text(encoding="utf-8"))["runs"]

    def test_a_version_is_kept_per_scenario_and_mode(self):
        metrics.record(self.session(), "1.0.0", "practica", self.results)
        metrics.record(self.session(gentle=True, name="g"), "1.0.0", "practica", self.results)
        self.assertEqual([(r["version"], r["mode"]) for r in self.runs()], [("1.0.0", "clean"), ("1.0.0", "gentle-ai")])

    def test_measuring_a_version_again_replaces_it_and_keeps_the_verdicts(self):
        metrics.record(self.session(out=10), "1.0.0", "practica", self.results)
        metrics.set_verdict("1.0.0", "practica", "brook", ["2026-10-17T10:00:01Z"], [], 1, "faltó la rúbrica",
                            mode="clean", path=self.results)          # the moment of «Quiero la práctica»
        metrics.record(self.session(out=99, name="again"), "1.0.0", "practica", self.results)
        runs = self.runs()
        self.assertEqual(len(runs), 1)
        self.assertEqual(runs[0]["components"]["brook"]["output_tokens"], 99)
        self.assertIn("segments", runs[0])
        self.assertEqual(runs[0]["quality"]["brook"], {"first_try": False, "redo_requests": ["2026-10-17T10:00:01Z"],
                                                       "hand_edits": [], "issues": 1, "note": "faltó la rúbrica"})

    def test_a_verdict_needs_a_measured_run(self):
        with self.assertRaises(metrics.NotFound):
            metrics.set_verdict("9.9.9", "practica", "brook", [], [], 0, path=self.results)
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code = metrics.main(["verdict", "--version", "9.9.9", "--scenario", "practica", "--component", "brook",
                                 "--redo-requests", "--hand-edits", "--issues", "0",
                                 "--results", str(self.results)])
        self.assertEqual(code, 3)
        self.assertIn("no hay medición", err.getvalue())

    def five_versions(self):
        for n, version in enumerate(["1.0.0", "1.0.1", "1.1.0", "1.2.0", "2.0.0"]):
            metrics.record(self.session(out=1000 * (6 - n), gentle=True, name=version), version, "practica", self.results)
        return metrics.load(self.results)["runs"]

    def test_readme_compares_the_latest_version_with_the_three_before_it(self):
        section = benchmark_report.readme_section(self.five_versions())
        header = next(line for line in section.splitlines() if line.startswith("| |"))
        self.assertEqual(header, "| | 1.1.0 | 1.2.0 | **2.0.0** | Cambio |".replace("| 1.1.0", "| 1.0.1 | 1.1.0"))
        output = next(line for line in section.splitlines() if "Texto escrito" in line)
        self.assertIn("🟢 ▼ 33%", output)                 # 2 000 tokens against 3 000, and less is better
        self.assertIn('x-axis ["1.0.1", "1.1.0", "1.2.0", "2.0.0"]', section)

    def test_readme_section_is_replaced_and_the_rest_of_the_readme_kept(self):
        readme = self.tmp / "README.md"
        readme.write_text("# Profe Nakama\n\nIntro.\n", encoding="utf-8")
        runs = self.five_versions()
        benchmark_report.update_readme(runs, readme)
        benchmark_report.update_readme(runs, readme)
        text = readme.read_text(encoding="utf-8")
        self.assertTrue(text.startswith("# Profe Nakama\n\nIntro.\n"))
        self.assertEqual(text.count(benchmark_report.START), 1)
        self.assertEqual(text.count("## Rendimiento por versión"), 1)

    def test_report_command_writes_the_html_with_every_version(self):
        self.five_versions()
        readme = self.tmp / "README.md"
        readme.write_text("# Profe Nakama\n", encoding="utf-8")
        html = self.tmp / "benchmarks" / "report.html"
        with contextlib.redirect_stdout(io.StringIO()):
            code = metrics.main(["report", "--results", str(self.results), "--html", str(html), "--readme", str(readme)])
        self.assertEqual(code, 0)
        page = html.read_text(encoding="utf-8")
        self.assertIn("<title>profe-nakama</title>", page)
        self.assertIn('<link rel="icon" type="image/svg+xml" href="data:image/svg+xml;base64,', page)
        data = json.loads(page.split("const D = ", 1)[1].split(";\nconst css", 1)[0])
        self.assertEqual([v["version"] for v in data["versions"]], ["1.0.0", "1.0.1", "1.1.0", "1.2.0", "2.0.0"])
        brook = data["versions"][-1]["skills"]["brook"]
        self.assertEqual(brook["consumo"], round(2.152 / 1000, 3))             # millions of tokens
        cost = next(r for r in metrics.load(self.results)["runs"] if r["version"] == "1.2.0")["session"]["cost_usd"]
        self.assertGreater(cost, 0)                                              # priced from the tokens, never zero
        self.assertEqual(data["versions"][3]["costo"], round(cost, 2))

    def test_report_refuses_a_version_with_no_cost(self):
        self.five_versions()
        data = metrics.load(self.results)
        data["runs"][0]["session"]["cost_usd"] = None
        self.results.write_text(json.dumps(data), encoding="utf-8")
        readme = self.tmp / "README.md"
        readme.write_text("# Profe Nakama\n", encoding="utf-8")
        html = self.tmp / "report.html"
        with self.assertRaises(SystemExit) as stop:
            metrics.main(["report", "--results", str(self.results), "--html", str(html), "--readme", str(readme)])
        self.assertIn("no tiene costo", str(stop.exception))
        self.assertFalse(html.exists())

    def test_every_measure_carries_its_plain_explanation(self):
        page = benchmark_report.page(self.five_versions())
        data = json.loads(page.split("const D = ", 1)[1].split(";\nconst css", 1)[0])
        self.assertEqual([m["name"] for m in data["measures"]],
                         ["Costo", "Tiempo", "Tokens", "Trabajo repetido", "Errores", "A la primera"])
        self.assertTrue(all(m["explain"] and m["q"].startswith("¿") for m in data["measures"]))
        self.assertEqual(data["versions"][-1]["work"], "«practica»")     # the topic, by name

    def test_the_dashboard_shows_only_gentle_ai_runs(self):
        metrics.record(self.session(name="c"), "1.0.0", "practica", self.results)
        metrics.record(self.session(out=50, gentle=True, name="g"), "1.0.0", "practica", self.results)
        page = benchmark_report.page(self.runs())
        data = json.loads(page.split("const D = ", 1)[1].split(";\nconst css", 1)[0])
        self.assertEqual(len(data["versions"]), 1)
        self.assertAlmostEqual(data["versions"][0]["skills"]["brook"]["consumo"], round(52 / 1e6, 3))
        self.assertIn("profe-nakama", page)
        self.assertNotIn("__LOGO__", page)

    def data(self, runs, highlights=None):
        page = benchmark_report.page(runs, highlights)
        return json.loads(page.split("const D = ", 1)[1].split(";\nconst css", 1)[0])

    def test_a_version_shows_its_highlight_and_nothing_when_it_has_none(self):
        data = self.data(self.five_versions(), {"2.0.0": "Clover se suma a la tripulación."})
        self.assertEqual(data["versions"][-1]["highlight"], ["Clover se suma a la tripulación."])
        self.assertIsNone(data["versions"][0]["highlight"])

    def test_the_versions_timeline_lists_every_summary_newest_first_with_its_date(self):
        page = benchmark_report.page(self.five_versions(), {"1.0.0": "Primera.", "2.0.0": "Nueva.", "Beta": "Beta."})
        history = json.loads(page.split("const H = ", 1)[1].split(";\n", 1)[0])
        self.assertEqual([h["version"] for h in history], ["2.0.0", "1.0.0", "Beta"])
        self.assertEqual(history[0]["text"], ["Nueva."])
        self.assertTrue(history[0]["date"])
        self.assertIsNone(history[2]["date"])                # a summary with no measurement has no date

    def test_a_version_highlight_can_be_several_paragraphs(self):
        data = self.data(self.five_versions(), {"2.0.0": ["Lo memorable.", "Sus pilares.", "Lo importante."]})
        self.assertEqual(data["versions"][-1]["highlight"], ["Lo memorable.", "Sus pilares.", "Lo importante."])

    def test_token_kinds_add_up_context_input_and_output_with_their_cost(self):
        s = Session()
        s.say("robin", out=10)              # 2 input, 10 output, 100 cache read, 50 cache write
        metrics.record(s.save(self.tmp), "1.0.0", "practica", self.results)
        runs = self.runs()
        runs[0]["mode"], runs[0]["session"]["cost_usd"] = "gentle-ai", 1.0
        v = self.data(runs, {})["versions"][0]
        self.assertEqual({k: x["tokens"] for k, x in v["tipos"].items()}, {"contexto": 100, "entrada": 52, "salida": 10})
        weight = 100 * 0.1 + 50 * 1.25 + 2 * 1.0 + 10 * 5.0
        self.assertAlmostEqual(v["tipos"]["salida"]["costo"], round(50 / weight, 3))
        self.assertAlmostEqual(sum(x["costo"] for x in v["tipos"].values()), 1.0, places=2)

    def test_model_and_effort_reach_the_dashboard_and_old_runs_still_render(self):
        s = Session()
        s.say("profe-nakama:robin", effort="medium", thinking=5)
        metrics.record(s.save(self.tmp), "1.1.0", "practica", self.results)
        runs = self.runs()
        old = json.loads(json.dumps(runs[0]))
        old["version"] = "1.0.0"
        for c in old["components"].values():          # measured before 2026-10-19: no model, effort or thinking
            for k in ("models", "efforts", "thinking_tokens"):
                c.pop(k)
        for r in (old, runs[0]):
            r["mode"] = "gentle-ai"
        versions = self.data([old, runs[0]], {})["versions"]
        self.assertEqual(versions[0]["skills"]["robin"]["models"], {})
        robin = versions[1]["skills"]["robin"]
        self.assertEqual((robin["models"], robin["efforts"], robin["thinking"]), ({"claude-opus-5-5": 1}, {"medium": 1}, 5))

    def unit_run(self, version="1.0.0", cost=10.0):
        """A run of three learning outcomes: arranque, RA1, RA2, RA3 and a cierre with the presentation."""
        s = Session()
        s.say("profe-nakama:luffy", out=10)
        for n in (1, 2, 3):
            s.run("profe-nakama:robin", f"python3 scripts/anthology_docx.py book.md antología/Antología RA{n}.docx")
        s.use("profe-nakama:luffy", "Skill", {"skill": "profe-nakama:nami", "args": "Antología aprobada"})
        s.run(None, "python3 scripts/presentation_pptx.py presentation/s.json out.pptx")
        folder = self.tmp / version
        folder.mkdir(exist_ok=True)
        run = metrics.record(s.save(folder), version, "unidad", self.results)
        run["mode"], run["session"]["cost_usd"] = "gentle-ai", cost
        return run

    def test_n_learning_outcomes_add_arranque_the_first_n_and_the_cierre(self):
        run = self.unit_run()
        v = self.data([run], {})["versions"][0]
        self.assertEqual((v["ras"], len(v["parts"]["ras"])), (3, 3))
        weight = lambda part: sum(f["costo"] for f in part.values())
        arranque, ras, cierre = weight(v["parts"]["arranque"]), [weight(p) for p in v["parts"]["ras"]], weight(v["parts"]["cierre"])
        self.assertAlmostEqual(arranque + sum(ras) + cierre, 10.0, places=3)
        one = benchmark_report._compose(v["parts"], 1)
        self.assertAlmostEqual(sum(f["costo"] for f in one.values()), arranque + ras[0] + cierre / 3, places=4)
        self.assertAlmostEqual(v["costo"], 10.0)
        self.assertEqual(set(benchmark_report._compose(v["parts"], 3)), {"luffy", "robin", "nami"})

    def test_more_ras_than_measured_add_the_versions_average_per_ra(self):
        run = self.unit_run()
        v = self.data([run], {})["versions"][0]
        cost = lambda part: sum(f["costo"] for f in part.values())
        ras = [cost(p) for p in v["parts"]["ras"]]
        five = benchmark_report._compose(v["parts"], 5)
        expected = cost(v["parts"]["arranque"]) + sum(ras) + 2 * sum(ras) / 3 + cost(v["parts"]["cierre"])
        self.assertAlmostEqual(sum(f["costo"] for f in five.values()), expected, places=4)
        self.assertAlmostEqual(v["por_ra"]["costo"], sum(ras) / 3, places=3)

    def test_the_users_rejections_are_repeated_work_kept_apart_from_the_validators(self):
        run = self.unit_run()
        run["quality"] = {"robin": {"first_try": False, "redo_requests": ["t1", "t2"], "hand_edits": [], "issues": 0,
                                    "note": ""}}
        robin = self.data([run], {})["versions"][0]["skills"]["robin"]
        self.assertEqual((robin["tuyos"], robin["dobles"]), (2, 2))

    def test_a_version_is_shown_by_its_run_with_the_most_learning_outcomes(self):
        small = json.loads(json.dumps(self.unit_run()))
        small.update(scenario="antologia-ra1", segments={"arranque": {}, "ras": [small["segments"]["ras"][0]], "cierre": {}})
        v = self.data([small, self.unit_run(cost=12.0)], {})["versions"][0]
        self.assertEqual((v["scenarios"], v["ras"], v["costo"]), (["unidad"], 3, 12.0))

    def test_a_run_measured_before_the_split_is_shared_equally_between_its_ras(self):
        run = self.unit_run()
        del run["segments"]
        v = self.data([run], {})["versions"][0]
        self.assertTrue(v["legacy"])
        self.assertEqual(v["ras"], 1)                      # a scenario without a file counts as one RA

    def test_the_readme_shows_nothing_from_the_beta(self):
        metrics.record(self.session(gentle=True, name="b"), "Beta", "practica", self.results)
        section = benchmark_report.readme_section(self.runs())
        self.assertIn("Todavía no hay una versión estable medida.", section)
        self.assertNotIn("Beta", section)

    def test_the_beta_is_the_first_version_on_the_page_and_compared_like_any_other(self):
        metrics.record(self.session(gentle=True, name="b"), "Beta", "practica", self.results)
        metrics.record(self.session(gentle=True, name="c"), "1.0.0", "practica", self.results)
        versions = self.data(self.runs(), {})["versions"]
        self.assertEqual([v["version"] for v in versions], ["Beta", "1.0.0"])
        self.assertTrue(all("alfa" not in v for v in versions))
        section = benchmark_report.readme_section(self.runs())
        self.assertIn("**1.0.0**", section)                 # the README publishes stable versions only

    def test_the_skills_screen_has_every_skill_with_its_icon(self):
        page = benchmark_report.page([])
        skills = json.loads(page.split("const SK = ", 1)[1].split(";\nconst reduce", 1)[0])["list"]
        self.assertEqual([s["key"] for s in skills], ["luffy", "robin", "clover", "usopp", "brook", "sanji", "zoro", "nami",
                                                      "franky", "chopper", "kuma"])
        self.assertTrue(all(s["icon"]["d"] and s["does"] and s["makes"] and s["op"] and s["talks"] for s in skills))
        self.assertEqual(set(benchmark_report.CREW) - {"otros"}, set(metrics.COMPONENTS))

    def test_with_no_measurement_every_view_has_its_empty_state(self):
        page = benchmark_report.page([], {})
        data = json.loads(page.split("const D = ", 1)[1].split(";\nconst css", 1)[0])
        self.assertEqual(data["versions"], [])                                   # no figure at all
        self.assertEqual(len(data["measures"]), 6)                               # the questions the empty tiles ask
        for text in ("Todavía no hay mediciones", "Sin medir todavía", "Se llena con la primera medición.",
                     "Todavía no hay versiones medidas. Cada gráfico se llena", "Primera versión",
                     "Todavía no hay versiones descritas", "Modelo y esfuerzo"):
            self.assertIn(text, page)

    def test_the_page_has_a_dark_palette(self):
        page = benchmark_report.page([], {})
        self.assertIn("@media (prefers-color-scheme: dark)", page)
        self.assertIn(':root[data-theme="dark"]', page)


class CommittedPage(unittest.TestCase):
    """The published page and README carry no measurement: both thrown-away runs are gone (S1.1)."""

    def test_the_committed_page_holds_no_measurement_data(self):
        page = (metrics.ROOT / "docs" / "index.html").read_text(encoding="utf-8")
        data = json.loads(page.split("const D = ", 1)[1].split(";\nconst css", 1)[0])
        history = json.loads(page.split("const H = ", 1)[1].split(";\n", 1)[0])
        self.assertEqual((data["versions"], history), ([], []))
        for figure in ("cost_usd", "active_seconds", "wall_seconds", "Beta", "unidad-completa"):
            self.assertNotIn(figure, page)

    def test_the_committed_page_is_what_report_writes_today(self):
        self.assertEqual((metrics.ROOT / "docs" / "index.html").read_text(encoding="utf-8"),
                         benchmark_report.page([benchmark_report.fair(r) for r in metrics.load(metrics.RESULTS)["runs"]]))


if __name__ == "__main__":
    unittest.main()


class FairToTheEnvironment(unittest.TestCase):
    """The creator's own environment (gentle-ai, his MCP servers) adds about 45k tokens to every message; a teacher
    never pays them, so the measurement leaves them out (creator, 2026-11-02)."""

    def run_of(self, gentle_ai, messages=10, cache_read=1_000_000):
        comp = {"messages": messages, "input_tokens": 0, "output_tokens": 10_000, "cache_read_tokens": cache_read,
                "cache_write_tokens": 50_000, "tokens_by_model": {"claude-opus-5-5": cache_read + 60_000}}
        return {"version": "beta", "scenario": "x", "mode": "gentle-ai",
                "session": {"cost_usd": 10.0, "gentle_ai": gentle_ai},
                "components": {"nami": json.loads(json.dumps(comp))},
                "segments": {"arranque": {}, "ras": [{"n": 1, "components": {"nami": json.loads(json.dumps(comp))}}],
                             "cierre": {}}}

    def test_each_message_drops_the_environment_from_what_it_reread(self):
        fair = benchmark_report.fair(self.run_of(True))
        nami = fair["components"]["nami"]
        self.assertEqual(nami["cache_read_tokens"], 1_000_000 - 10 * benchmark_report.ENVIRONMENT_TOKENS)
        self.assertEqual(fair["segments"]["ras"][0]["components"]["nami"]["cache_read_tokens"], nami["cache_read_tokens"])
        self.assertEqual(nami["tokens_by_model"]["claude-opus-5-5"], 1_060_000 - 10 * benchmark_report.ENVIRONMENT_TOKENS)

    def test_the_cost_falls_by_the_price_weight_of_what_was_left_out(self):
        run = self.run_of(True)
        old = benchmark_report._price_weight(run["components"]["nami"])
        fair = benchmark_report.fair(run)
        new = benchmark_report._price_weight(fair["components"]["nami"])
        self.assertAlmostEqual(fair["session"]["cost_usd"], 10.0 * new / old)
        self.assertEqual(run["session"]["cost_usd"], 10.0)                       # the stored run is untouched

    def test_a_run_without_gentle_ai_stays_as_measured(self):
        run = self.run_of(False)
        self.assertEqual(benchmark_report.fair(run), run)

    def test_never_below_zero(self):
        fair = benchmark_report.fair(self.run_of(True, messages=100, cache_read=1000))
        self.assertEqual(fair["components"]["nami"]["cache_read_tokens"], 0)
