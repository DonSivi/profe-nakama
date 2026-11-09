"""Daily version check (creator, 2026-11-08): «al menos una vez al dia! si chatea con profe-nakama y ya paso un dia de la
ultima revision se vuelve a hacer. ojo, no 24hrs, sino el dia, que ya no sea domingo sino lunes»."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent.parent / "plugins" / "profe-nakama"
SCRIPT = PLUGIN / "scripts" / "version_check.py"
LOCAL = "1.2.0"


def bump(version):
    major, minor, patch = (int(x) for x in version.split("."))
    return f"{major}.{minor}.{patch + 1}"


class VersionCheck(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.data = self.tmp / "data"
        self.data.mkdir()
        self.job = self.tmp / "Material"
        self.job.mkdir()
        (self.job / ".profe-nakama").write_text(json.dumps({"id": "x", "topic": "Redes"}), encoding="utf-8")
        self.other = self.tmp / "Otra"
        self.other.mkdir()
        self.remote = self.tmp / "plugin.json"
        self.local = self.tmp / "local-plugin.json"
        self.local.write_text(json.dumps({"version": LOCAL}), encoding="utf-8")

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmp, ignore_errors=True)

    def publish(self, version):
        self.remote.write_text(json.dumps({"name": "profe-nakama", "version": version}), encoding="utf-8")

    def run_it(self, today, cwd=None, url=None):
        env = dict(os.environ, PROFE_NAKAMA_TODAY=today,
                   PROFE_NAKAMA_VERSION_URL=url or self.remote.as_uri(),
                   PROFE_NAKAMA_PLUGIN_JSON=str(self.local))
        r = subprocess.run([sys.executable, str(SCRIPT), str(self.data)], input=json.dumps({"cwd": str(cwd or self.job)}),
                           env=env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.strip()

    def test_a_newer_version_is_announced_once_per_calendar_day(self):
        self.publish(bump(LOCAL))
        first = self.run_it("2026-11-08")
        self.assertIn("UserPromptSubmit", first)
        self.assertIn("¿Desea actualizarla ahora?", json.loads(first)["hookSpecificOutput"]["additionalContext"])
        self.assertEqual(self.run_it("2026-11-08"), "")          # the same day: no second check
        self.assertIn("UserPromptSubmit", self.run_it("2026-11-09"))   # a new date, even hours later

    def test_the_same_version_says_nothing(self):
        self.publish(LOCAL)
        self.assertEqual(self.run_it("2026-11-08"), "")

    def test_an_older_published_version_says_nothing(self):
        self.publish("0.0.1")
        self.assertEqual(self.run_it("2026-11-08"), "")

    def test_a_version_that_is_not_a_number_says_nothing(self):
        self.local.write_text(json.dumps({"version": "beta"}), encoding="utf-8")
        self.publish("9.0.0")
        self.assertEqual(self.run_it("2026-11-08"), "")

    def test_outside_a_material_folder_nothing_is_checked(self):
        self.publish(bump(LOCAL))
        self.assertEqual(self.run_it("2026-11-08", cwd=self.other), "")
        self.assertFalse((self.data / "version-check.json").exists())

    def test_without_network_it_tries_again_on_the_next_message(self):
        self.publish(bump(LOCAL))
        self.assertEqual(self.run_it("2026-11-08", url="http://127.0.0.1:9/plugin.json"), "")
        self.assertIn("UserPromptSubmit", self.run_it("2026-11-08"))


if __name__ == "__main__":
    unittest.main()
