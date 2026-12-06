"""Tests for tools/rule_inventory.py (creator, 2026-11-02; notes L264): every rule of the plugin with how it is enforced.

Run: PROFE_NAKAMA_NO_REPORTS=1 <the plugin's Python> -m unittest discover -s tests
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import rule_inventory  # noqa: E402


class Inventory(unittest.TestCase):
    def test_checked_rules_count_as_controlled_and_unchecked_ones_are_listed(self):
        rows = {(f, rule): how for f, rule, how in rule_inventory.inventory()}
        self.assertEqual(rows[("nami/references/slide-design.md", "A fixed type scale (creator, 2026-11-02; checked)")], "control")
        self.assertEqual(rows[("nami/SKILL.md", "What the teacher praises stays fixed (creator, 2026-11-02)")], "sin control")


if __name__ == "__main__":
    unittest.main()
