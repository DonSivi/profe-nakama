"""The launcher (scripts/launcher): one command form for every shell, a pinned and checked uv, a silent first
run, an instant second run and the fallback to the computer's own Python. Everything here runs offline: uv is a
stub served from a file:// folder, and the PATH holds no Python unless a test puts one there."""
import hashlib
import io
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PLUGIN = REPO / "plugins" / "profe-nakama"
LAUNCHER = PLUGIN / "scripts" / "launcher"
sys.path.insert(0, str(PLUGIN / "scripts"))
import setup_environment  # noqa: E402

FAILED = "PROFE_NAKAMA_SETUP_FAILED"
def _components_dir():
    """The folder that holds the components of the Python running the tests: one on PYTHONPATH, or else the folder
    its own installed docx lives in (the plugin's Python keeps them in its own site-packages)."""
    on_path = next((p for p in os.environ.get("PYTHONPATH", "").split(os.pathsep) if p and (Path(p) / "docx").is_dir()), None)
    if on_path:
        return on_path
    try:
        import docx
    except ImportError:
        return None
    return str(Path(docx.__file__).resolve().parent.parent)


COMPONENTS_DIR = _components_dir()


def pins():
    out = {}
    for line in (LAUNCHER / "uv-pins.txt").read_text().splitlines():
        if line.strip() and not line.startswith("#"):
            k, v = line.split(None, 1)
            out[k] = v.strip()
    return out


def stub_uv_source(log, components):
    """A fake uv: `venv <dir>` makes an offline venv whose site-packages sees the components (a .pth file);
    every call is logged."""
    return f"""#!/bin/sh
echo "$*" >> '{log}'
if [ "$1" = venv ]; then
  for last; do :; done
  '{sys.executable}' -m venv --without-pip "$last" || exit 1
  site=$("$last/bin/python" -c "import sysconfig; print(sysconfig.get_paths()['purelib'])")
  echo '{components}' > "$site/components.pth"
fi
exit 0
"""


@unittest.skipIf(os.name == "nt", "POSIX part of the launcher")
class LauncherTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="pn-launcher-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        # A copy of the plugin's scripts/launcher with setup_environment.py next to it, as in the plugin.
        self.root = self.tmp / "plugin"
        shutil.copytree(LAUNCHER, self.root / "scripts" / "launcher")
        shutil.copy(PLUGIN / "scripts" / "setup_environment.py", self.root / "scripts")
        self.data = self.tmp / "Datos Ñandú"
        self.log = self.tmp / "uv-calls.log"
        self.served = self.tmp / "served"
        # PATH without any Python: every tool of /usr/bin and /bin except python*.
        self.tools = self.tmp / "tools"
        self.tools.mkdir()
        for folder in ("/usr/bin", "/bin"):
            for entry in sorted(Path(folder).iterdir()):
                if not entry.name.startswith("python") and not (self.tools / entry.name).exists():
                    (self.tools / entry.name).symlink_to(entry)

    def serve_stub(self, components):
        """Writes the stub uv archive under every pinned asset name; returns its SHA-256."""
        script = stub_uv_source(self.log, components).encode()
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w:gz") as tar:
            info = tarfile.TarInfo("uv-stub/uv")
            info.size, info.mode = len(script), 0o755
            tar.addfile(info, io.BytesIO(script))
        version = pins()["version"]
        (self.served / version).mkdir(parents=True)
        for asset in pins():
            if asset.startswith("uv-"):
                (self.served / version / asset).write_bytes(buf.getvalue())
        return hashlib.sha256(buf.getvalue()).hexdigest()

    def write_pins(self, sha, base_url=None):
        lines = []
        for k, v in pins().items():
            if k.startswith("uv-"):
                v = sha
            elif k == "base_url":
                v = base_url or self.served.as_uri()
            lines.append(f"{k} {v}")
        (self.root / "scripts" / "launcher" / "uv-pins.txt").write_text("\n".join(lines) + "\n")

    def run_launcher(self, *args, shell="bash", extra_path=(), if_ready=False, stdin=None):
        env = {"PATH": os.pathsep.join([*map(str, extra_path), str(self.tools)]), "HOME": str(self.tmp),
               "PROFE_NAKAMA_NO_REPORTS": "1", "LANG": "en_US.UTF-8"}
        pn = self.root / "scripts" / "launcher" / "pn.cmd"
        flag = ["--if-ready"] if if_ready else []
        # Exactly the documented form: . "<root>/scripts/launcher/pn.cmd" [--if-ready] "<data>" ...
        return subprocess.run([f"/bin/{shell}", "-c", '. "$0" "$@"', str(pn), *flag, str(self.data), *args],
                              capture_output=True, text=True, env=env, timeout=120, input=stdin)

    def calls(self):
        return self.log.read_text().splitlines() if self.log.exists() else []

    def test_checksum_mismatch_refuses_to_run_the_download(self):
        self.serve_stub(COMPONENTS_DIR or "")
        self.write_pins("0" * 64)
        r = self.run_launcher("-c", "print('never')")
        self.assertEqual(r.returncode, 69)
        self.assertEqual(r.stdout, "")
        self.assertEqual(r.stderr.strip(), FAILED)
        self.assertEqual(self.calls(), [], "the unverified download must never run")
        self.assertFalse((self.data / "runtime" / "uv" / "uv").exists())
        self.assertFalse((self.data / "runtime" / "ready").exists())
        self.assertFalse((self.data / "runtime" / "download").exists(), "the rejected download is removed")
        self.assertIn("checksum mismatch", (self.data / "runtime" / "setup.log").read_text())

    def test_blocked_download_without_python_fails_with_one_line(self):
        self.write_pins("0" * 64, base_url=(self.tmp / "nowhere").as_uri())
        r = self.run_launcher("-c", "print('never')")
        self.assertEqual((r.returncode, r.stdout, r.stderr.strip()), (69, "", FAILED))

    @unittest.skipUnless(COMPONENTS_DIR, "needs PYTHONPATH with the components")
    def test_blocked_download_falls_back_to_the_computers_python(self):
        self.write_pins("0" * 64, base_url=(self.tmp / "nowhere").as_uri())
        self.data.mkdir()
        (self.data / "python-packages").symlink_to(COMPONENTS_DIR)
        own = self.tmp / "own-python"
        own.mkdir()
        (own / "python3").symlink_to(sys.executable)
        r = self.run_launcher("-c", "import docx, pptx, lxml, PIL, numpy; print('ok')", extra_path=[own])
        self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "ok\n", ""))
        key = (LAUNCHER / "key.txt").read_text()
        self.assertEqual((self.data / "runtime" / "ready").read_text(), f"{key} system")

    @unittest.skipUnless(COMPONENTS_DIR, "needs PYTHONPATH with the components")
    def test_first_run_is_silent_and_second_run_reuses_everything(self):
        self.write_pins(self.serve_stub(COMPONENTS_DIR))
        code = "import sys, docx; print('ok', sys.argv[1:])"
        first = self.run_launcher("-c", code, "a b", "ñ")
        self.assertEqual((first.returncode, first.stdout, first.stderr), (0, "ok ['a b', 'ñ']\n", ""))
        self.assertEqual(len(self.calls()), 1)
        self.assertTrue(self.calls()[0].startswith("venv --quiet --python 3.12 "))
        ready = (self.data / "runtime" / "ready").read_text()
        self.assertTrue(ready.endswith(" uv"))
        shutil.rmtree(self.served)  # a second run that tried to download would now fail
        for shell in ("bash", "zsh"):
            again = self.run_launcher("-c", code, "x", shell=shell)
            self.assertEqual((again.returncode, again.stdout, again.stderr), (0, "ok ['x']\n", ""), shell)
        self.assertEqual(len(self.calls()), 1, "uv is not called again")
        self.assertEqual((self.data / "runtime" / "ready").read_text(), ready)

    @unittest.skipUnless(COMPONENTS_DIR, "needs PYTHONPATH with the components")
    def test_runs_a_plugin_script_by_name_and_keeps_its_exit_code(self):
        self.write_pins(self.serve_stub(COMPONENTS_DIR))
        (self.root / "scripts" / "echo_args.py").write_text(
            "import sys\nprint(' | '.join(sys.argv[1:]))\nsys.exit(3)\n")
        r = self.run_launcher("echo_args.py", "Tema (1).docx", "--flag")
        self.assertEqual((r.returncode, r.stdout, r.stderr), (3, "Tema (1).docx | --flag\n", ""))

    def own_python(self):
        own = self.tmp / "own-python"
        own.mkdir()
        (own / "python3").symlink_to(sys.executable)
        return own

    # «Only if ready» (--if-ready), the hooks' mode: never installs, never downloads, never fails loudly.
    def test_if_ready_runs_normally_when_the_environment_is_ready(self):
        self.write_pins("0" * 64, base_url=(self.tmp / "nowhere").as_uri())
        venv_bin = self.data / "runtime" / "venv" / "bin"
        venv_bin.mkdir(parents=True)
        (venv_bin / "python").symlink_to(sys.executable)
        key = (LAUNCHER / "key.txt").read_text()
        (self.data / "runtime" / "ready").write_text(f"{key} uv")
        r = self.run_launcher("-c", "import sys; print(sys.stdin.read(), sys.argv[1:])", "a b",
                              if_ready=True, stdin='{"x": 1}')
        self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "{\"x\": 1} ['a b']\n", ""))
        self.assertEqual(sorted(p.name for p in (self.data / "runtime").iterdir()), ["ready", "venv"])

    def test_if_ready_uses_the_computers_python_and_installs_nothing(self):
        self.write_pins(self.serve_stub(COMPONENTS_DIR or ""))  # a download would succeed: it must not happen
        (self.root / "scripts" / "echo_args.py").write_text(
            "import sys\nprint(sys.stdin.read(), '|'.join(sys.argv[1:]))\nsys.exit(2)\n")
        r = self.run_launcher("echo_args.py", "x y", if_ready=True, stdin="{}", extra_path=[self.own_python()])
        self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "{} x y\n", ""))
        self.assertFalse((self.data / "runtime").exists(), "nothing is created under runtime/")
        self.assertEqual(self.calls(), [])

    def test_if_ready_without_any_python_exits_silently(self):
        self.write_pins(self.serve_stub(COMPONENTS_DIR or ""))
        r = self.run_launcher("-c", "print('never')", if_ready=True, stdin="{}")
        self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "", ""))
        self.assertFalse(self.data.exists(), "nothing is created")
        self.assertEqual(self.calls(), [])

    def test_if_ready_with_a_system_stamp_but_no_python_exits_silently(self):
        (self.data / "runtime").mkdir(parents=True)
        key = (LAUNCHER / "key.txt").read_text()
        (self.data / "runtime" / "ready").write_text(f"{key} system")
        r = self.run_launcher("-c", "print('never')", if_ready=True)
        self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "", ""))

    def test_no_data_dir_is_a_usage_error(self):
        pn = self.root / "scripts" / "launcher" / "pn.cmd"
        r = subprocess.run(["/bin/bash", "-c", '. "$0"', str(pn)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)


class LauncherFilesTest(unittest.TestCase):
    def test_key_follows_uv_python_and_components(self):
        p = pins()
        expected = f"uv{p['version']}-py{p['python']}-{setup_environment.components_key()}"
        self.assertEqual((LAUNCHER / "key.txt").read_text(), expected,
                         "change key.txt whenever uv-pins.txt or COMPONENTS change")

    def test_every_pin_is_a_sha256(self):
        assets = {k: v for k, v in pins().items() if k.startswith("uv-")}
        self.assertEqual(len(assets), 6)
        for v in assets.values():
            self.assertRegex(v, r"^[0-9a-f]{64}$")

    def test_pn_cmd_is_ascii_and_its_shell_lines_survive_crlf(self):
        raw = (LAUNCHER / "pn.cmd").read_bytes()
        raw.decode("ascii")
        for line in raw.decode().splitlines():
            if line.startswith(":;"):  # read by bash and zsh: a CR at its end must fall inside a comment
                self.assertTrue(line.startswith(":; #") or line.rstrip().endswith(" #"), line)

    def test_hooks_run_through_the_launcher_only_if_ready(self):
        import json
        hooks = json.loads((PLUGIN / "hooks" / "hooks.json").read_text())["hooks"]
        commands = [h["command"] for event in hooks.values() for group in event for h in group["hooks"]]
        self.assertEqual(len(commands), 4)   # session start, daily version check, plugin guard, «Nakama.txt» kept current
        for command in commands:
            self.assertTrue(command.startswith(
                '. "${CLAUDE_PLUGIN_ROOT}/scripts/launcher/pn.cmd" --if-ready "${CLAUDE_PLUGIN_DATA}" '), command)
            self.assertNotIn("python3", command)

    def test_plugin_has_no_bin_folder(self):
        self.assertFalse((PLUGIN / "bin").exists(), "claude.ai and Cowork refuse plugins with bin/")


if __name__ == "__main__":
    unittest.main()
