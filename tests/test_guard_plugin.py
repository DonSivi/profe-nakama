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


class GuardPluginCommands(unittest.TestCase):
    """Creator, 2026-11-02 (notes L134-135): terminal commands that write inside the plugin are refused too."""
    CWD = "/Users/docente/clases/tema"

    def denied(self, command, cwd=CWD):
        out = guard_plugin.decision({"tool_name": "Bash", "tool_input": {"command": command}, "cwd": cwd})
        return out is not None and out["hookSpecificOutput"]["permissionDecision"] == "deny"

    def test_commands_that_write_into_the_plugin_are_refused(self):
        root = str(guard_plugin.ROOT)
        for command in (f"sed -i '' 's/a/b/' {GENERATOR}",
                        'sed -i "s/a/b/" "${CLAUDE_PLUGIN_ROOT}/scripts/practice_docx.py"',
                        f"cp /tmp/x.py {GENERATOR}",
                        f"echo hola > {root}/scripts/nuevo.py",
                        f"cat parche.diff | tee {GENERATOR}",
                        f"rm {root}/scripts/check_pages.py",
                        f"mv /tmp/a.py $CLAUDE_PLUGIN_ROOT/scripts/a.py",
                        f"python3 - <<'EOF'\nopen('{GENERATOR}', 'w').write('x')\nEOF",
                        f"cd {root}/scripts && patch practice_docx.py < fix.diff"):
            with self.subTest(command=command):
                self.assertTrue(self.denied(command))

    def test_running_the_plugin_scripts_is_allowed(self):
        for command in ('python3 "${CLAUDE_PLUGIN_ROOT}/scripts/practice_docx.py" spec.json drafts/a.docx',
                        f"python3 {GENERATOR} spec.json drafts/a.docx > log.txt",
                        f"cat {GENERATOR}",
                        f"cp {GENERATOR} /tmp/copia.py",
                        "sed -i '' 's/a/b/' /Users/docente/clases/tema/notas.txt"):
            with self.subTest(command=command):
                self.assertFalse(self.denied(command))

    def test_calling_a_plugin_program_and_writing_elsewhere_is_allowed(self):
        # Creator, nota 125: naming the plugin folder to run its programs is not writing into it; only a write whose
        # target is inside the plugin is refused.
        launcher = '. "${CLAUDE_PLUGIN_ROOT}/scripts/launcher/pn.cmd" "${CLAUDE_PLUGIN_DATA}"'
        for command in (launcher + " stamp.py drafts/a.docx antologia && python3 - <<'EOF'\n"
                        "from pathlib import Path\nPath('drafts/notas.txt').write_text('x')\nEOF",
                        "python3 - <<'EOF'\ntexto = 'Ejecute ' + '" + launcher.replace("'", "\\'") + " deliver.py'\n"
                        "open('drafts/reglas.md', 'w').write(texto)\nEOF",
                        f"python3 {GENERATOR} spec.json drafts/a.docx && python3 -c \"open('drafts/b.txt', 'w').write('x')\""):
            with self.subTest(command=command):
                self.assertFalse(self.denied(command))
        self.assertTrue(self.denied(launcher + f" stamp.py a.docx && python3 -c \"open('{GENERATOR}', 'w').write('x')\""))

    def test_writing_over_the_launcher_is_refused(self):
        # Nota 130 (P8, B2): the launcher counts as running a program only in the form that runs it («. "<launcher>"»);
        # anywhere else, as the target of a write, the guard refuses as for any other plugin file.
        root = str(guard_plugin.ROOT)
        target = root + "/scripts/launcher/pn.cmd"
        launcher = '. "${CLAUDE_PLUGIN_ROOT}/scripts/launcher/pn.cmd" "${CLAUDE_PLUGIN_DATA}"'
        for command in (f"python3 -c \"open('{target}', 'w').write('x')\"",
                        "python3 -c \"open('${CLAUDE_PLUGIN_ROOT}/scripts/launcher/pn.cmd', 'w').write('x')\"",
                        f"python3 - <<'EOF'\nfrom pathlib import Path\nPath('{target}').write_text('x')\nEOF",
                        launcher + f" stamp.py a.docx && python3 -c \"open('{target}', 'w').write('x')\"",
                        # a file name ending in «sh» before the launcher is not «sh <launcher>» (P8 recheck)
                        f"python3 -c \"import sys; open(sys.argv[-1], 'w').write('x')\" tool.sh {target}"):
            with self.subTest(command=command):
                self.assertTrue(self.denied(command))

    def test_the_creator_in_the_repository_can_run_anything(self):
        self.assertFalse(self.denied(f"sed -i '' 's/a/b/' {GENERATOR}", cwd=str(guard_plugin.REPO)))


if __name__ == "__main__":
    unittest.main()
