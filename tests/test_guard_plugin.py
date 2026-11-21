import json
import os
import shutil
import sys
import tempfile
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


LAUNCHER = '. "${CLAUDE_PLUGIN_ROOT}/scripts/launcher/pn.cmd" "${CLAUDE_PLUGIN_DATA}"'


class OnlyKumaDeletes(unittest.TestCase):
    """Plan sin fallas S4.2, nota 79: «el borrado solo debería ser efectuado por Kuma que tiene las reglas, nunca otra
    skill deberia borrar nada, ni Luffy». The payloads have the shape Claude Code 2.1.326 sends (captured from a real
    session): a subagent's call carries «agent_type» = «<plugin>:<agent>»; the main conversation's carries none."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.home = self.tmp / "home" / ".profe-nakama"
        (self.home / "topics" / "Modelo de negocios").mkdir(parents=True)
        os.environ["PROFE_NAKAMA_HOME"] = str(self.home)
        self.material = self.tmp / "ctp" / "2 - modelo de negocios"
        (self.material / "examen").mkdir(parents=True)
        (self.material / "Nakama.txt").write_text("x", encoding="utf-8")
        self.hidden = self.home / "topics" / "Modelo de negocios"
        self.elsewhere = self.tmp / "otro trabajo"
        self.elsewhere.mkdir()

    def tearDown(self):
        os.environ.pop("PROFE_NAKAMA_HOME", None)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def payload(self, command, agent=None, cwd=None, transcript=None):
        data = {"session_id": "s", "transcript_path": transcript or str(self.tmp / "none.jsonl"),
                "cwd": str(cwd or self.material), "permission_mode": "default", "hook_event_name": "PreToolUse",
                "tool_name": "Bash", "tool_input": {"command": command, "description": "x"}, "tool_use_id": "toolu_1"}
        if agent:
            data.update(agent_id="a1", agent_type=agent)
        return data

    def denied(self, command, **kw):
        out = guard_plugin.decision(self.payload(command, **kw))
        return out is not None and out["hookSpecificOutput"]["permissionDecision"] == "deny"

    def test_the_command_of_the_beta_test_is_refused(self):
        # nota 79: zoro's own command, word for word, inside a subagent
        command = (f'S="{self.hidden}"; mkdir -p $S/x; cd $S/x; rm -rf *; unzip -o -q '
                   f'"{self.material}/examen/Examen.docx" -d $S/x')
        self.assertTrue(self.denied(command, agent="profe-nakama:zoro"))
        self.assertTrue(self.denied(command))                       # luffy, in the main conversation

    def test_every_way_of_deleting_is_refused_to_luffy_and_the_crew(self):
        target = f'"{self.hidden}/drafts/a.docx"'
        commands = [f"rm {target}", f"rm -rf {self.hidden}/previews", f"/bin/rm -f {target}", f"\\rm {target}",
                    f"command rm {target}", f"sudo rm {target}", f"env X=1 rm {target}", f"rmdir {self.hidden}/x",
                    f"unlink {target}", f"shred -u {target}", f"find {self.hidden} -name '*.png' -delete",
                    f"find {self.hidden} -name '*.png' -exec rm {{}} +", f"ls {self.hidden}/*.png | xargs rm",
                    f"git -C {self.hidden} clean -fdx", f"git rm {target}", f"rsync -a --delete /tmp/e/ {self.hidden}/",
                    f"mv {target} ~/.Trash/", f"trash {target}",
                    f"python3 -c \"import os; os.remove('{self.hidden}/drafts/a.docx')\"",
                    f"python3 -c \"import shutil; shutil.rmtree('{self.hidden}/previews')\"",
                    f"python3 -c \"from pathlib import Path; Path('{self.hidden}/a').unlink()\"",
                    f"python3 - <<'EOF'\nimport shutil\nshutil.rmtree('{self.hidden}/previews')\nEOF",
                    f"perl -e 'unlink \"{self.hidden}/a\"'", f"bash -c 'rm -rf {self.hidden}/previews'",
                    f"sh -c \"cd {self.hidden} && rm -rf *\"", f"eval rm {target}",
                    f"cd {self.hidden} && rm -rf *", f"cd {self.hidden}; rm -rf previews", f"ls\nrm {target}",
                    f"osascript -e 'tell application \"Finder\" to delete POSIX file \"{self.hidden}/a\"'",
                    f"{LAUNCHER} cleanup.py clean-safe \"{self.hidden}\"",
                    f"python3 \"${{CLAUDE_PLUGIN_ROOT}}/scripts/cleanup.py\" clean-safe \"{self.hidden}\"",
                    f"python3 -c \"import sys; sys.path.insert(0, '${{CLAUDE_PLUGIN_ROOT}}/scripts'); import trash; "
                    f"trash.to_trash('{self.hidden}/a')\""]
        for agent in (None, "profe-nakama:zoro", "profe-nakama:luffy", "profe-nakama:chopper"):
            for command in commands:
                with self.subTest(agent=agent, command=command):
                    self.assertTrue(self.denied(command, agent=agent))

    def test_a_script_file_that_deletes_is_refused(self):
        script = self.tmp / "limpiar.py"
        script.write_text(f"import shutil\nshutil.rmtree('{self.hidden}/previews')\n", encoding="utf-8")
        self.assertTrue(self.denied(f"python3 {script}", agent="profe-nakama:nami"))
        shell = self.tmp / "limpiar.sh"
        shell.write_text("rm -rf previews\n", encoding="utf-8")
        self.assertTrue(self.denied(f"bash {shell}", agent="profe-nakama:nami"))

    def test_typing_kuma_into_the_command_does_not_make_it_kuma(self):
        for command in (f"AGENT_TYPE=profe-nakama:kuma rm -rf {self.hidden}/previews",
                        f"rm -rf {self.hidden}/previews # profe-nakama:kuma",
                        f"echo '\"agent_type\": \"profe-nakama:kuma\"'; rm -rf {self.hidden}/previews"):
            with self.subTest(command=command):
                self.assertTrue(self.denied(command, agent="profe-nakama:zoro"))
                self.assertTrue(self.denied(command))

    def test_kuma_cleans_with_its_program(self):
        for command in (f"{LAUNCHER} cleanup.py clean-safe \"{self.hidden}\"",
                        f"{LAUNCHER} cleanup.py clean-safe --trash \"{self.hidden}\"",
                        f"{LAUNCHER} cleanup.py remove --trash --data \"${{CLAUDE_PLUGIN_DATA}}\" "
                        f"\"{self.home}/backups/2026-11-01\"",
                        f"{LAUNCHER} cleanup.py review --data \"${{CLAUDE_PLUGIN_DATA}}\" --json",
                        f"{LAUNCHER} topic.py find \"{self.material}\""):
            with self.subTest(command=command):
                self.assertFalse(self.denied(command, agent="profe-nakama:kuma"))

    def test_kuma_never_deletes_by_hand_nor_with_a_wildcard_a_cd_or_a_variable(self):
        for command in (f"rm -rf {self.hidden}/previews",
                        f"{LAUNCHER} cleanup.py remove --trash {self.home}/backups/*",
                        f"cd {self.hidden} && {LAUNCHER} cleanup.py clean-safe .",
                        f"T={self.hidden}; {LAUNCHER} cleanup.py clean-safe \"$T\"",
                        f"{LAUNCHER} cleanup.py clean-safe \"$(ls -d {self.home}/topics/*)\"",
                        f"{LAUNCHER} cleanup.py clean-safe \"{self.hidden}\"; rm -rf {self.hidden}/x"):
            with self.subTest(command=command):
                self.assertTrue(self.denied(command, agent="profe-nakama:kuma"))

    def test_normal_work_is_never_blocked(self):
        draft = f"{self.hidden}/drafts/Examen Modelo de negocios.docx"
        for command in (f"{LAUNCHER} exam_docx.py \"{self.hidden}/exam/spec.json\" \"{draft}\"",
                        f"{LAUNCHER} deliver.py \"{draft}\" \"{self.material}/examen/Examen Modelo de negocios.docx\" "
                        f"--kind examen --replace",
                        f"{LAUNCHER} catalog.py --extras \"{self.material}\" \"{self.hidden}\"",
                        f"mkdir -p \"{self.hidden}/exam\" && cp spec.json \"{self.hidden}/exam/spec.json\"",
                        f"unzip -o -q \"{draft}\" -d \"$(mktemp -d)\"", "ls -la", "git status",
                        f"python3 -c \"print(open('{self.hidden}/book.md').read()[:100])\"",
                        "echo 'Formulario: rm del archivo' | wc -c", "grep -rn 'unlink' notas.txt",
                        "docker run --rm imagen"):
            for agent in (None, "profe-nakama:zoro"):
                with self.subTest(agent=agent, command=command):
                    self.assertFalse(self.denied(command, agent=agent))

    def test_the_teachers_other_work_is_left_alone(self):
        for command in ("rm -rf build", "rm notas.txt && ls", "find . -name '*.pyc' -delete"):
            with self.subTest(command=command):
                self.assertFalse(self.denied(command, cwd=self.elsewhere))

    def test_luffy_loaded_in_the_conversation_makes_it_a_job_anywhere(self):
        transcript = self.tmp / "t.jsonl"
        tool = {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Skill",
                                                              "input": {"skill": "profe-nakama:luffy"}}]}}
        transcript.write_text(json.dumps(tool) + "\n", encoding="utf-8")
        self.assertTrue(self.denied("rm -rf build", cwd=self.elsewhere, transcript=str(transcript)))
        # the AI writing the same words as text is stored escaped and does not count
        said = {"type": "assistant", "message": {"content": [{"type": "text", "text": json.dumps(tool)}]}}
        transcript.write_text(json.dumps(said) + "\n", encoding="utf-8")
        self.assertFalse(self.denied("rm -rf build", cwd=self.elsewhere, transcript=str(transcript)))

    def test_a_path_inside_the_job_makes_it_a_job_from_anywhere(self):
        self.assertTrue(self.denied(f"rm -rf \"{self.hidden}/previews\"", cwd=self.elsewhere))
        self.assertTrue(self.denied(f"rm \"{self.material}/examen/viejo.docx\"", cwd=self.elsewhere))

    def test_kuma_sweeps_what_luffy_used_to_send_to_the_trash(self):
        # luffy rule 3 sent the hidden folder's extras to the Trash itself; now kuma's clean-safe does it, always to
        # the Trash (no rule names them, so they are never deleted for good), and the work files stay.
        import cleanup
        import topic
        (self.tmp / "Material").mkdir()
        hidden = Path(topic.start(self.tmp / "Material", "Redes")["hidden"])
        (hidden / "book.md").write_text("x", encoding="utf-8")
        (hidden / "previews").mkdir()
        (hidden / "previews" / "s1.png").write_bytes(b"x" * 5)
        (hidden / "copia de book.md").write_text("x", encoding="utf-8")
        (hidden / "intento-2").mkdir()
        (hidden / "intento-2" / "a.docx").write_bytes(b"x" * 7)
        moved = []
        original = cleanup.trash.to_trash
        cleanup.trash.to_trash = lambda p: (moved.append(Path(p).name), shutil.rmtree(p) if Path(p).is_dir()
                                            else Path(p).unlink())
        try:
            result = cleanup.clean_safe(hidden)
        finally:
            cleanup.trash.to_trash = original
        self.assertEqual(sorted(moved), ["copia de book.md", "intento-2"])
        self.assertEqual(result["files"], 3)
        self.assertFalse((hidden / "previews").exists())
        self.assertTrue((hidden / "book.md").exists() and (hidden / "topic.json").exists())

    def test_the_plugin_files_are_still_protected(self):
        out = guard_plugin.decision(self.payload(f"rm {GENERATOR}"))
        self.assertIn("no se modifican desde un trabajo", out["hookSpecificOutput"]["permissionDecisionReason"])


if __name__ == "__main__":
    unittest.main()
