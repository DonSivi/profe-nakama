"""The global preference lines travel with the material in their own block of «Nakama.txt», and are offered, with one
fixed question, on a computer that lacks them (grupo 9, part 1; test T9 of odd/tasks/grupo9.md).

Run: PROFE_NAKAMA_NO_REPORTS=1 <the plugin's Python> -m unittest discover -s tests
"""
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_identity_support import Sandbox  # noqa: E402
from test_preferences_consent import answered, typed  # noqa: E402

import guard_plugin  # noqa: E402
import nakama  # noqa: E402
import preferences  # noqa: E402

BEGIN_PREFS = "-----BEGIN PROFE-NAKAMA-PREFERENCES-----"
LINES = {"antología": "[antología] «Párrafos cortos en la Antología» (2026-11-02)",
         "examen": "[examen] «Examen sin figuras» (2026-11-03)",
         "todos": "[todos] «Tratar de usted a la persona estudiante» (2026-11-04)",
         "word": "[word] «Letra Calibri en los documentos Word» (2026-11-05)"}
LAUNCHER = '. "${CLAUDE_PLUGIN_ROOT}/scripts/launcher/pn.cmd" "${CLAUDE_PLUGIN_DATA}"'


class Base(Sandbox, unittest.TestCase):
    def setUp(self):
        self.make_sandbox()
        self.started()
        (self.material / "antología").mkdir()
        (self.material / "antología" / "Antología Tema.docx").write_bytes(b"x")
        self.general = self.home / "preferences" / "preferences.md"
        self.general.parent.mkdir(parents=True, exist_ok=True)
        self.general.write_text("".join(line + "\n" for line in LINES.values()), encoding="utf-8")
        nakama.save(self.material)

    def block(self):
        return nakama.preferences_block(self.material)

    def travel(self, name="home-2"):
        """The material on another computer that has none of the lines."""
        self.new_computer(name)
        self.assertEqual(nakama.restore(self.material)["status"], "restored")
        self.hidden = Path(nakama.hidden_of(self.material))


class TheBlock(Base):
    def test_t9_only_the_lines_with_the_marks_the_material_uses_travel(self):
        text = (self.material / "Nakama.txt").read_text(encoding="utf-8")
        self.assertEqual(text.count(BEGIN_PREFS), 1)
        self.assertEqual(self.block()["lines"], [LINES["antología"], LINES["todos"], LINES["word"]])

    def test_t9_the_block_is_outside_the_zip_and_the_comparisons(self):
        head, data = nakama.read(self.material)
        self.assertEqual(data, nakama.archive(self.hidden))
        saved = head["saved_at"]
        with self.general.open("a", encoding="utf-8") as fh:
            fh.write("[todos] «Otra regla» (2026-12-01)\n")
        self.assertEqual(nakama.save(self.material)["status"], "updated")    # a changed line reaches Nakama.txt
        head2, data2 = nakama.read(self.material)
        self.assertEqual(data2, data)
        self.assertEqual(head2["saved_at"], saved)                            # the content did not change
        self.assertIn("[todos] «Otra regla» (2026-12-01)", self.block()["lines"])
        self.assertEqual(nakama.save(self.material)["status"], "kept")

    def test_t9_the_lines_do_not_move_local_time(self):
        before = nakama.local_time(self.hidden)
        with self.general.open("a", encoding="utf-8") as fh:
            fh.write("[todos] «Otra regla» (2026-12-01)\n")
        self.assertEqual(nakama.local_time(self.hidden), before)



class WithoutLines(Sandbox, unittest.TestCase):
    def test_previous_behaviour_without_global_lines_nakama_txt_has_one_block_only(self):
        self.make_sandbox()
        self.started()
        nakama.save(self.material)
        text = (self.material / "Nakama.txt").read_text(encoding="utf-8")
        self.assertNotIn(BEGIN_PREFS, text)
        self.assertIsNone(nakama.preferences_block(self.material))
        self.assertEqual(nakama.restore(self.material)["status"], "kept")


class Offering(Base):
    def test_t9_one_question_lists_all_the_missing_lines(self):
        self.travel()
        self.assertEqual(preferences.offered(self.material), [LINES["antología"], LINES["todos"], LINES["word"]])
        question = preferences.question(preferences.offered(self.material))
        for line in preferences.offered(self.material):
            self.assertIn(line, question)
        self.assertTrue(question.endswith("¿Las agrega a las suyas?"))

    def test_t9_a_line_the_teacher_already_has_is_not_offered(self):
        self.travel()
        general = self.home / "preferences" / "preferences.md"
        general.parent.mkdir(parents=True, exist_ok=True)
        general.write_text(LINES["todos"] + "\n", encoding="utf-8")
        self.assertEqual(preferences.offered(self.material), [LINES["antología"], LINES["word"]])

    def test_t9_the_answer_adds_the_lines_as_they_were(self):
        self.travel()
        lines = preferences.offered(self.material)
        argv = ["import", "--answer", preferences.IMPORT_YES, "--material", str(self.material)]
        for line in lines:
            argv += ["--line", line]
        self.assertEqual(preferences.main(argv), 0)
        general = (self.home / "preferences" / "preferences.md").read_text(encoding="utf-8").splitlines()
        self.assertEqual(general, lines)
        self.assertEqual(preferences.offered(self.material), [])

    def test_t9_a_line_that_was_not_offered_or_a_wrong_answer_saves_nothing(self):
        self.travel()
        base = ["import", "--material", str(self.material)]
        self.assertEqual(preferences.main(base + ["--answer", preferences.IMPORT_YES, "--line", "[todos] «Inventada» (2026-01-01)"]), 2)
        self.assertEqual(preferences.main(base + ["--answer", "Sí", "--line", LINES["todos"]]), 2)
        self.assertEqual(preferences.main(base + ["--answer", preferences.IMPORT_YES]), 2)
        self.assertFalse((self.home / "preferences" / "preferences.md").exists())

    def test_t9_declined_lines_are_never_offered_again_and_travel(self):
        self.travel()
        lines = preferences.offered(self.material)
        argv = ["import", "--answer", preferences.IMPORT_NO, "--material", str(self.material)]
        for line in lines:
            argv += ["--line", line]
        self.assertEqual(preferences.main(argv), 0)
        self.assertFalse((self.home / "preferences" / "preferences.md").exists())
        self.assertEqual(preferences.offered(self.material), [])
        tomb = self.home / "preferences" / preferences.TOMBSTONES
        self.assertTrue(tomb.is_file())
        self.assertNotIn("pref", tomb.name.lower())
        nakama.save(self.material)
        self.assertEqual(sorted(self.block()["removed"]), sorted(preferences.body(l) for l in lines))
        self.travel("home-3")                                   # a third computer: the refusals came along
        self.assertEqual(preferences.offered(self.material), [])

    def test_t9_a_removed_line_is_recorded_and_never_comes_back(self):
        self.assertEqual(preferences.main(["remove", "--line", LINES["todos"], "--confirmation", preferences.REMOVE,
                                           "--material", str(self.material)]), 0)
        self.assertNotIn(LINES["todos"], self.general.read_text(encoding="utf-8"))
        self.assertIn(preferences.body(LINES["todos"]), preferences.tombstones())
        nakama.save(self.material)
        self.assertNotIn(LINES["todos"], self.block()["lines"])
        self.assertIn(preferences.body(LINES["todos"]), self.block()["removed"])
        self.travel()
        self.assertNotIn(LINES["todos"], preferences.offered(self.material))

    def test_t9_forced_and_stop_asking_lines_are_shown_with_what_they_turn_off(self):
        forced = "[examen] Forzado (fit) «Que las letras sean más grandes» (2026-12-02)"
        stop = "[todos] Seguir sin preguntar (2026-12-03)"
        self.assertIn("control «fit»", preferences.describe(forced))
        self.assertIn("deja de revisar", preferences.describe(forced))
        self.assertIn("preguntas de aprobación", preferences.describe(stop))
        self.assertEqual(preferences.describe(LINES["todos"]), LINES["todos"])
        question = preferences.question([forced, stop])
        self.assertIn(preferences.describe(forced), question)
        self.assertIn(preferences.describe(stop), question)

    def test_previous_behaviour_save_list_and_remove_are_unchanged(self):
        self.assertEqual(preferences.main(["save", "--answer", preferences.ALL_MATERIALS, "--document", "práctica",
                                           "--words", "Nueva", "--material", str(self.material)]), 0)
        self.assertIn("«Nueva»", self.general.read_text(encoding="utf-8"))
        self.assertIn("PREFERENCIAS:", preferences.show(self.material))
        self.assertEqual(preferences.main(["remove", "--line", "mala", "--confirmation", preferences.REMOVE,
                                           "--material", str(self.material)]), 2)


class GuardAsksTheTeacher(Base):
    def setUp(self):
        super().setUp()
        patcher = mock.patch.object(guard_plugin, "REPO", Path("/nonexistent-repo"))   # the guard leaves the repository alone
        patcher.start()
        self.addCleanup(patcher.stop)

    def transcript(self, *entries):
        path = self.tmp / "session.jsonl"
        path.write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in entries), encoding="utf-8")
        return str(path)

    def call(self, transcript, answer, lines, agent=None):
        shown = "".join(f' --line "{line}"' for line in lines)
        command = f'{LAUNCHER} preferences.py import --answer "{answer}"{shown} --material "{self.material}"'
        data = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(self.material),
                "transcript_path": transcript}
        if agent:
            data.update(agent_id="a1", agent_type=agent)
        out = guard_plugin.decision(data)
        return out is not None and out["hookSpecificOutput"]["permissionDecision"] == "deny"

    def test_t9_the_answer_to_the_fixed_question_allows_exactly_the_lines_shown(self):
        self.travel()
        lines = preferences.offered(self.material)
        question = preferences.question(lines)
        t = self.transcript(answered(question, preferences.IMPORT_YES))
        self.assertFalse(self.call(t, preferences.IMPORT_YES, lines))
        self.assertTrue(self.call(t, preferences.IMPORT_YES, lines[:1] + ["[todos] «Otra» (2026-01-01)"]))
        self.assertTrue(self.call(t, preferences.IMPORT_NO, lines))
        self.assertTrue(self.call(t, preferences.IMPORT_YES, lines, agent="profe-nakama:brook"))
        self.assertTrue(self.call(self.transcript(typed("sí")), preferences.IMPORT_YES, lines))
        other = self.transcript(answered("¿Las agrego?", preferences.IMPORT_YES))
        self.assertTrue(self.call(other, preferences.IMPORT_YES, lines))

    def test_previous_behaviour_a_save_without_an_answer_is_still_refused(self):
        command = f'{LAUNCHER} preferences.py save --answer "x" --document práctica --words "y" --material "{self.material}"'
        out = guard_plugin.decision({"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(self.material)})
        self.assertIsNotNone(out)


if __name__ == "__main__":
    unittest.main()
