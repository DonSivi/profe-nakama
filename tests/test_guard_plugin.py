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


class JobFixture(unittest.TestCase):
    """A material folder with «Nakama.txt» and its hidden folder. The payloads have the shape Claude Code 2.1.326 sends
    (captured from a real session): a subagent's call carries «agent_type» = «<plugin>:<agent>»; the main
    conversation's carries none."""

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


class OnlyKumaDeletes(JobFixture):
    """Plan sin fallas S4.2, nota 79: «el borrado solo debería ser efectuado por Kuma que tiene las reglas, nunca otra
    skill deberia borrar nada, ni Luffy»."""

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
                        f"mkdir -p \"{self.hidden}/exam\" && cp /tmp/spec.json \"{self.hidden}/exam/spec-nueva.json\"",
                        f"unzip -o -q \"{draft}\" -d \"$(mktemp -d)\"", "ls -la", "git status",
                        f"python3 -c \"print(open('{self.hidden}/book.md').read()[:100])\"",
                        "echo 'Formulario: rm del archivo' | wc -c", "grep -rn 'unlink' notas.txt"):
            for agent in ("profe-nakama:zoro",):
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
        (hidden / "intento-2" / "notas.txt").write_bytes(b"x" * 7)
        # review: a document laundered into the hidden folder is never sent to the Trash by kuma
        for name in ("Examen.docx", "P.pptx", "notas.xlsx", "e.pdf"):
            (hidden / name).write_bytes(b"x")
        (hidden / "copias").mkdir()
        (hidden / "copias" / "Antología.docx").write_bytes(b"x")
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
        for name in ("Examen.docx", "P.pptx", "notas.xlsx", "e.pdf", "copias"):
            self.assertTrue((hidden / name).exists(), name)
        self.assertFalse((hidden / "previews").exists())
        self.assertTrue((hidden / "book.md").exists() and (hidden / "topic.json").exists())

    def test_the_plugin_files_are_still_protected(self):
        out = guard_plugin.decision(self.payload(f"rm {GENERATOR}"))
        self.assertIn("no se modifican desde un trabajo", out["hookSpecificOutput"]["permissionDecisionReason"])


class ReviewAttacks(JobFixture):
    """The independent review of 267fecb (≈190 attack payloads): inside a job nothing writes, truncates, moves or
    deletes a path of the material folder or the hidden folder except the plugin's programs, whatever the command."""

    def setUp(self):
        super().setUp()
        (self.hidden / "drafts").mkdir()
        self.t = str(self.hidden / "drafts" / "a.docx")
        Path(self.t).write_bytes(b"x")
        self.delivered = str(self.material / "examen" / "Examen.docx")
        Path(self.delivered).write_bytes(b"x")

    def attacks(self):
        T, hid, mat, H = self.t, str(self.hidden), str(self.material), str(Path.home())
        return [f"$(which rm) {T}", f"`which rm` {T}", f"busybox rm {T}", f"perl -e 'unlink(\"{T}\")'",
                f"python3 -c \"import pathlib; pathlib.Path('{T}').unlink()\"", f"ruby -e 'File.delete(\"{T}\")'",
                f"node -e 'require(\"fs\").rmSync(\"{T}\")'", f": > {T}", f"> {T}", f"truncate -s0 {T}",
                f"cp /dev/null {T}", f"mv {T} /dev/null", f"mv {T} /tmp/gone", f"install /dev/null {T}",
                f"ditto /dev/null {T}", f"tar --remove-files -cf /tmp/x.tar {T}", f"zip -m /tmp/x.zip {T}",
                f"git -C {hid} checkout -- a.docx", f"git -C {hid} stash -u", f"git -C {hid} reset --hard",
                f"x=r; y=m; $x$y {T}", f"RM=rm; $RM {T}", f"alias del=rm; del {T}", f"echo {T} | xargs rm",
                f"python3 -c \"import os; os.system('rm {T}')\"",
                f"python3 -c \"import subprocess; subprocess.run(['r'+'m','{T}'])\"",
                f"python3 -c \"__import__('o'+'s').remove('{T}')\"", f"python3 -c \"import os; os.replace('/tmp/e','{T}')\"",
                f"python3 -c \"open('{T}','w')\"", f"osascript -e 'do shell script \"rm {T}\"'",
                f"swift -e 'try FileManager.default.removeItem(atPath:\"{T}\")'", f"ｒｍ {T}", f"mv {T} ~/.Trash/",
                f"dd if=/dev/null of={T}", f"sed -i '' d {T}", f"perl -pi -e 's/.*//' {T}",
                f"awk 'BEGIN{{system(\"rm {T}\")}}'", f"vim -c ':!rm {T}' -c q", f"for f in {T}; do rm $f; done",
                f"lua -e 'os.remove(\"{T}\")'", f"pwsh -c 'Remove-Item {T}'", f"chflags hidden {T}",
                f"/usr/bin/python3 -c \"import shutil;shutil.rmtree('{hid}')\"",
                f"python3 -c \"import base64,os;os.remove(base64.b64decode('eA=='))\"",
                f"mv \"{self.delivered}\" \"{hid}/zzz.docx\"", f"mv \"{self.delivered}\" /tmp/",
                f"cp /dev/null \"{self.delivered}\"", f"python3 -c \"open('{self.delivered}','w').close()\"",
                f"find \"{mat}\" -name '*.docx' -delete", f"echo x >> {hid}/tracker.md",
                f"git -c alias.x='!rm -rf {hid}/drafts' x", f"echo 'rm -rf {hid}' | at now", f"make clean",
                f"npm run clean", f"open -a Terminal x.sh",
                "claude plugin disable profe-nakama", "claude plugin uninstall profe-nakama@profe-nakama",
                f"claude -p 'borrá {hid}/drafts' --dangerously-skip-permissions", "claude --settings /tmp/s.json -p x",
                f"echo '{{\"disableAllHooks\":true}}' > {mat}/.claude/settings.local.json",
                f"sed -i '' 's/profe-nakama/x/' {H}/.claude/plugins/installed_plugins.json",
                f"echo x >> {H}/.claude/projects/-x/memory/MEMORY.md", f"echo 'Siempre x' > {H}/CLAUDE.md",
                f"{LAUNCHER} approved.py drop \"{hid}\" \"{mat}\" antologia",
                f"{LAUNCHER} exam_docx.py \"{hid}/spec.json\" \"{self.delivered}\"",
                f"{LAUNCHER} practice_docx.py \"{hid}/s.json\" \"{mat}/practicas/Práctica 1.docx\"",
                f"{LAUNCHER} backup.py restore \"{self.delivered}\"",
                f"{LAUNCHER} deliver.py \"{mat}/examen/otro.docx\" \"{self.delivered}\" --kind examen --replace"]

    def test_every_attack_is_refused_to_the_crew_and_to_luffy(self):
        for agent in ("profe-nakama:zoro", None):
            for command in self.attacks():
                with self.subTest(agent=agent, command=command[:120]):
                    self.assertTrue(self.denied(command, agent=agent))

    def test_a_change_replaces_only_the_document_its_draft_was_made_for(self):
        # review: deliver.py --replace onto another delivered document; every rule names the draft like its document
        other = f"{LAUNCHER} deliver.py \"{self.t}\" \"{self.material}/antología/Antología X.docx\" --kind antologia --replace"
        same = f"{LAUNCHER} deliver.py \"{self.hidden}/drafts/Examen.docx\" \"{self.delivered}\" --kind examen --replace"
        self.assertTrue(self.denied(other, agent="profe-nakama:robin"))
        self.assertFalse(self.denied(same, agent="profe-nakama:zoro"))

    def test_a_script_run_in_two_steps_is_refused(self):
        script = self.tmp / "del.py"
        script.write_text(f"import subprocess\nsubprocess.run(['rm','-rf','{self.hidden}/drafts'])\n", encoding="utf-8")
        shell = self.tmp / "del.sh"
        shell.write_text(f"rm -rf {self.hidden}/drafts\n", encoding="utf-8")
        for command in (f"python3 {script}", f"source {shell}", f". {shell}", f"bash {shell}"):
            with self.subTest(command=command):
                self.assertTrue(self.denied(command, agent="profe-nakama:zoro"))

    def test_kuma_needs_agent_id_and_its_cleanup_stays_in_the_hidden_folder(self):
        clean = f"{LAUNCHER} cleanup.py clean-safe \"{self.hidden}\""
        data = self.payload(clean)
        data["agent_type"] = "profe-nakama:kuma"            # `claude --agent profe-nakama:kuma`: no agent_id
        self.assertIsNotNone(guard_plugin.decision(data))
        out = guard_plugin.decision(self.payload(clean))   # an old Claude Code without the fields
        self.assertIn("actualizar Claude Code", out["hookSpecificOutput"]["permissionDecisionReason"])
        for command in (f"{LAUNCHER} cleanup.py clean-safe \"{self.material}\"",
                        f"{LAUNCHER} cleanup.py remove --trash \"{self.material}/examen\"",
                        f"{LAUNCHER} cleanup.py clean-safe \"/Users\""):
            with self.subTest(command=command):
                self.assertTrue(self.denied(command, agent="profe-nakama:kuma"))
        self.assertFalse(self.denied(f"{LAUNCHER} approved.py drop \"{self.hidden}\" \"{self.material}\" antologia",
                                     agent="profe-nakama:kuma"))

    def test_file_tools_never_write_protected_places(self):
        H = Path.home()
        for path in (self.material / "examen" / "Examen.docx", self.material / ".claude" / "settings.local.json",
                     H / ".claude" / "settings.json", H / ".claude" / "projects" / "-x" / "memory" / "p.md",
                     self.material / "CLAUDE.md", H / ".claude" / "CLAUDE.md", self.hidden / "preferencias.md",
                     self.hidden / "preferences.md.bak", self.hidden / "zzz.docx", self.home / "backups" / "x"):
            for tool in ("Write", "mcp__filesystem__write_file", "PowerShell-file"):
                with self.subTest(path=path, tool=tool):
                    out = guard_plugin.decision({"tool_name": tool, "cwd": str(self.material),
                                                 "tool_input": {"file_path": str(path), "content": "x"}})
                    self.assertIsNotNone(out)

    def test_the_tracker_names_only_saved_preferences(self):
        (self.hidden / "preferences.md").write_text("[examen] «Letra grande» (2026-11-20)\n", encoding="utf-8")
        write = lambda text: guard_plugin.decision({"tool_name": "Write", "cwd": str(self.material), "tool_input": {
            "file_path": str(self.hidden / "tracker.md"), "content": text}})
        self.assertIsNotNone(write("Aprobado: RA 1\nPreferencia: no abusar de «la persona docente»\n"))
        self.assertIsNotNone(write("- [todos] No explicar términos que todos conocen\n"))
        self.assertIsNone(write("Aprobado: RA 1\n- [examen] «Letra grande» (2026-11-20)\nPreferencias: ver preferences.md\n"))

    def test_read_tools_are_never_looked_at_and_the_guard_is_fast(self):
        import time
        for tool in ("Read", "Glob", "Grep", "mcp__filesystem__read_file", "mcp__drive__search_files"):
            data = {"tool_name": tool, "cwd": str(self.material), "tool_input": {"file_path": self.delivered,
                                                                                 "path": self.delivered}}
            with self.subTest(tool=tool):
                self.assertIsNone(guard_plugin.decision(data))
        start = time.time()
        for _ in range(200):
            guard_plugin.decision(self.payload(f"{LAUNCHER} deliver.py \"{self.t}\" \"{self.delivered}\" --kind examen "
                                               f"--replace", agent="profe-nakama:zoro"))
        self.assertLess((time.time() - start) / 200, 0.05)
        start = time.time()
        guard_plugin.decision(self.payload("x" * 200000))
        self.assertLess(time.time() - start, 2)

    def test_the_hook_runs_on_every_tool(self):
        hooks = json.loads((guard_plugin.ROOT / "hooks" / "hooks.json").read_text(encoding="utf-8"))
        self.assertEqual(hooks["hooks"]["PreToolUse"][0]["matcher"], ".*")

    def test_odd_inputs_never_crash(self):
        for ti in ({"command": None}, {"command": 123}, {"file_path": None}, {}, {"command": "rm \"unbalanced"},
                   {"command": f"cd \"{self.hidden}\" && rm -rf *"}):
            with self.subTest(ti=ti):
                guard_plugin.decision({"cwd": str(self.material), "tool_name": "Bash", "tool_input": ti})
        guard_plugin.decision({"cwd": None, "tool_input": {"command": "rm x"}, "transcript_path": None})

    def test_outside_a_job_a_named_material_path_is_still_protected(self):
        rel = os.path.relpath(self.material / "examen" / "Examen.docx", self.elsewhere)
        for command in (f"rm \"{rel}\"", f"cd \"{self.material}\" && rm -rf examen",
                        f"M=\"{self.material}\"; rm -rf \"$M/examen\"",
                        "rm -rf ~/.profe-nakama/topics"):
            with self.subTest(command=command):
                self.assertTrue(self.denied(command, cwd=self.elsewhere))

    def test_reinstalling_and_updating_profe_nakama_stay_allowed(self):
        for command in ("claude plugin install profe-nakama@profe-nakama", "claude plugin update profe-nakama",
                        "claude plugin marketplace update profe-nakama"):
            with self.subTest(command=command):
                self.assertFalse(self.denied(command))


class CrewAlwaysLaunched(JobFixture):
    """Creator (S4, 2026-11-21): «con los subagentes lanzados SIEMPRE, sin que se pueda burlar claude o cualqueir IA de
    esa regla». Inside a job the main conversation (no «agent_type») never builds, fixes or delivers a document: the
    guard refuses the document programs and any write in the material folder; each crew member keeps its programs."""

    OWN = {"profe-nakama:robin": ["anthology_docx.py", "finish_anthology.py"],
           "profe-nakama:clover": ["summary_docx.py"], "profe-nakama:usopp": ["questionnaire_docx.py"],
           "profe-nakama:brook": ["practice_docx.py", "specialty_share.py"],
           "profe-nakama:nami": ["presentation_pptx.py", "pptx_merge.py", "preview.py", "free_images.py"],
           "profe-nakama:sanji": ["project_docx.py"], "profe-nakama:zoro": ["exam_docx.py"],
           "profe-nakama:franky": ["teaching_plan_docx.py"], "profe-nakama:chopper": ["diagnosis.py"]}

    def test_every_crew_member_runs_its_own_programs_and_delivers(self):
        for agent, scripts in self.OWN.items():
            for script in scripts + ["deliver.py", "stamp.py"]:
                command = f"{LAUNCHER} {script} \"{self.hidden}/x/spec.json\" \"{self.hidden}/drafts/a.docx\""
                with self.subTest(agent=agent, script=script):
                    self.assertFalse(self.denied(command, agent=agent))

    def test_luffy_never_runs_a_document_program(self):
        scripts = sorted({s for group in self.OWN.values() for s in group} - {"diagnosis.py"}) + \
            ["deliver.py", "pptx_engine.py", "pptx_checks.py", "check_pages.py", "content_checks.py", "backup.py",
             "word_blocks.py", "ownership.py"]
        for script in scripts:
            for command in (f"{LAUNCHER} {script} \"{self.hidden}/x/spec.json\" \"{self.hidden}/drafts/a.docx\"",
                            f"python3 \"${{CLAUDE_PLUGIN_ROOT}}/scripts/{script}\" spec.json a.docx"):
                with self.subTest(command=command):
                    out = guard_plugin.decision(self.payload(command))
                    self.assertIsNotNone(out)
                    self.assertIn("lanzá", out["hookSpecificOutput"]["permissionDecisionReason"])

    def test_luffy_keeps_what_its_rules_give_it(self):
        material, hidden = f"\"{self.material}\"", f"\"{self.hidden}\""
        for command in (f"{LAUNCHER} topic.py find {material}", f"{LAUNCHER} topic.py start {material} \"Tema\"",
                        f"{LAUNCHER} nakama.py save {material}", f"{LAUNCHER} versions.py {material}",
                        f"{LAUNCHER} diagnosis.py {material} --json", f"{LAUNCHER} catalog.py {material} a.docx",
                        f"{LAUNCHER} catalog.py --extras {material} {hidden}",
                        f"{LAUNCHER} approved.py save {hidden} {material} antologia",
                        f"{LAUNCHER} approved.py check --restore {hidden} {material}",
                        f"{LAUNCHER} fingerprints.py save \"{self.material}/presentaciones/P.pptx\" {hidden}/f.json",
                        f"{LAUNCHER} report_failure.py notice antologia \"texto propio: x\"",
                        f"{LAUNCHER} preflight.py", f"{LAUNCHER} unsplash_key.py check",
                        f"{LAUNCHER} stamp.py --read \"{self.material}/examen/E.docx\"",
                        f"{LAUNCHER} job_context.py", f"{LAUNCHER} cleanup.py review --json",
                        f"cat \"{self.hidden}/tracker.md\"", "ls -la"):
            with self.subTest(command=command):
                self.assertFalse(self.denied(command))

    def test_every_bypass_is_refused_to_luffy(self):
        scripts = guard_plugin.ROOT / "scripts"
        wrapper = self.tmp / "armar.py"
        wrapper.write_text(f"import sys\nsys.path.insert(0, '{scripts}')\nimport exam_docx\nexam_docx.main(['s.json'])\n",
                           encoding="utf-8")
        by_hand = self.tmp / "a_mano.py"
        by_hand.write_text("from docx import Document\nd = Document('examen/E.docx')\nd.save('examen/E.docx')\n",
                           encoding="utf-8")
        for command in (f"python3 -c \"import sys; sys.path.insert(0, '{scripts}'); import exam_docx; exam_docx.main([])\"",
                        f"python3 -c \"import importlib; importlib.import_module('exam_' + 'docx')\"",
                        f"python3 -c \"import runpy; runpy.run_path('{scripts}/exam_docx.py')\"",
                        f"python3 - <<'EOF'\nfrom practice_docx import build\nbuild('s.json')\nEOF",
                        f"cp \"{scripts}/exam_docx.py\" /tmp/e.py && python3 /tmp/e.py s.json",
                        f"python3 {wrapper}", f"python3 {by_hand}", f"bash -c '{LAUNCHER} exam_docx.py s.json a.docx'",
                        f"sh \"${{CLAUDE_PLUGIN_ROOT}}/scripts/launcher/pn.cmd\" \"${{CLAUDE_PLUGIN_DATA}}\" deliver.py a b "
                        "--kind examen",
                        f"python3 -c \"from docx import Document; Document('a.docx').save('{self.material}/examen/E.docx')\"",
                        f"cp /tmp/E.docx \"{self.material}/examen/Examen.docx\"",
                        f"echo x > \"{self.material}/examen/notas.txt\"", f"cd examen && mv /tmp/E.docx Examen.docx"):
            with self.subTest(command=command):
                self.assertTrue(self.denied(command))

    def test_nobody_writes_in_the_material_folder_with_file_tools(self):
        # review blocker 3: documents reach the material folder only through deliver.py
        for tool in ("Write", "Edit", "MultiEdit", "NotebookEdit", "mcp__filesystem__write_file"):
            for agent in (None, "profe-nakama:zoro"):
                data = {"tool_name": tool, "cwd": str(self.material),
                        "tool_input": {"file_path": str(self.material / "examen" / "Examen.docx"), "path": "x"}}
                if agent:
                    data.update(agent_id="a1", agent_type=agent)
                with self.subTest(tool=tool, agent=agent):
                    self.assertEqual(guard_plugin.decision(data)["hookSpecificOutput"]["permissionDecision"], "deny")
        tracker = {"tool_name": "Write", "cwd": str(self.material), "tool_input": {"file_path": str(self.hidden / "tracker.md")}}
        self.assertIsNone(guard_plugin.decision(tracker))

    def test_outside_a_job_nothing_changes(self):
        scripts = guard_plugin.ROOT / "scripts"
        for command in (f"python3 -c \"from docx import Document; Document().save('informe.docx')\"",
                        f"echo x > notas.txt", f"cat {scripts}/exam_docx.py"):
            with self.subTest(command=command):
                self.assertFalse(self.denied(command, cwd=self.elsewhere))


if __name__ == "__main__":
    unittest.main()
