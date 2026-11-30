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



SPEC_PAGE = importlib.util.spec_from_file_location("build_page", ROOT / "tools" / "error-log" / "build_page.py")
build_page = importlib.util.module_from_spec(SPEC_PAGE)
SPEC_PAGE.loader.exec_module(build_page)


class LivePage(unittest.TestCase):
    def test_the_built_page_is_complete_and_committed(self):
        page = build_page.page()
        for marker in ("__CONFIG__", "__ICONS__", "__LOGO", "__PAGE_JS__", "__CLAUDE__", "__OPENAI__", "__GEMINI__"):
            self.assertNotIn(marker, page)
        self.assertEqual((ROOT / "tools" / "error-log" / "log-de-errores.html").read_text(encoding="utf-8"), page,
                         "Rearmá la página: python3 tools/error-log/build_page.py")

    def test_only_real_versions_are_valid(self):
        # a report from a version the plugin never had goes to «Sospechosos»
        versions = build_page.versions()
        self.assertEqual(versions[0], "Beta")
        self.assertTrue(all(re.fullmatch(r"\d+\.\d+\.\d+", v) for v in versions[1:]))

    def test_every_document_has_its_skill_icon(self):
        import sys
        sys.path.insert(0, str(ROOT / "tools"))
        import skill_icons
        for skill, _ in build_page.DOCS.values():
            self.assertIn(skill.lower(), skill_icons.ICONS)


if __name__ == "__main__":
    unittest.main()
