"""The Apps Script that rebuilds the failure-report form stays in step with what the plugin sends."""
import importlib.util
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("form_script", ROOT / "tools" / "error-log" / "form_script.py")
form_script = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(form_script)


class FormScript(unittest.TestCase):
    def test_committed_script_matches_the_report_fields(self):
        # create_form.gs is generated; a field or description changed in report_failure.py without regenerating fails
        self.assertEqual((ROOT / "tools" / "error-log" / "create_form.gs").read_text(encoding="utf-8"),
                         form_script.script(),
                         "Regenerá el script: python3 tools/error-log/form_script.py")

    def test_every_field_is_created_with_its_title_and_description(self):
        text = form_script.script()
        fields = json.loads(re.search(r"const FIELDS = (\[.*?\]);", text, re.S).group(1))
        self.assertEqual([f["title"] for f in fields], list(form_script.report_failure.FIELDS))
        for f in fields:
            self.assertEqual(f["help"], form_script.report_failure.DESCRIPTIONS[f["title"]])


if __name__ == "__main__":
    unittest.main()
