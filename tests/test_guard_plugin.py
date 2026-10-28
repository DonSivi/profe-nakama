import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugins" / "profe-nakama" / "scripts"))

import guard_plugin  # noqa: E402

GENERATOR = str(guard_plugin.ROOT / "scripts" / "practice_docx.py")


class GuardPlugin(unittest.TestCase):
    def test_a_teacher_job_cannot_edit_the_plugin(self):
        out = guard_plugin.decision({"tool_input": {"file_path": GENERATOR}, "cwd": "/Users/docente/clases/tema"})
        self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "deny")
        self.assertIn("no se modifican desde un trabajo", out["hookSpecificOutput"]["permissionDecisionReason"])

    def test_the_creator_in_the_repository_can_edit_it(self):
        self.assertIsNone(guard_plugin.decision({"tool_input": {"file_path": GENERATOR}, "cwd": str(guard_plugin.REPO)}))

    def test_files_outside_the_plugin_are_left_alone(self):
        self.assertIsNone(guard_plugin.decision({"tool_input": {"file_path": "/Users/docente/clases/tema/a.docx"},
                                                 "cwd": "/Users/docente/clases/tema"}))


if __name__ == "__main__":
    unittest.main()
