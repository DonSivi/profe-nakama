"""Tests for the icon packs the plugin ships (plugins/profe-nakama/icon-sets/) and tools/icon_packs.py that builds and
checks them: five solid lzma packs with a name index, each beside its licence, pinned version and npm integrity hash.

Run: PROFE_NAKAMA_NO_REPORTS=1 <the plugin's Python> -m unittest discover -s tests -p 'test_icon_packs.py'
"""
import os
os.environ["PROFE_NAKAMA_NO_REPORTS"] = "1"   # no test ever reaches the creator's form
import hashlib
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "plugins" / "profe-nakama" / "scripts"))
sys.path.insert(0, str(ROOT / "tools"))

import icon_packs  # noqa: E402
import pptx_icons  # noqa: E402

SHIPPED = ROOT / "plugins" / "profe-nakama" / "icon-sets"
LUCIDE = ROOT / "tests" / "fixtures" / "showcase-icons" / "lucide"


def sources():
    return json.loads((SHIPPED / "sources.json").read_text(encoding="utf-8"))


class ShippedPacks(unittest.TestCase):
    def test_each_set_ships_one_pack_beside_its_licence_pinned_version_and_hash(self):
        found = sources()
        self.assertEqual(sorted(found), sorted(pptx_icons.SETS))
        for name, info in pptx_icons.SETS.items():
            got = found[name]
            self.assertEqual((got["package"], got["version"], got["license"]), (info["package"], info["version"], info["license"]))
            self.assertRegex(got["integrity"], r"^sha512-[A-Za-z0-9+/]{86}==$", name)
            pack = SHIPPED / got["pack"]
            self.assertEqual(hashlib.sha256(pack.read_bytes()).hexdigest(), got["pack_sha256"], name)
            self.assertGreater(len((SHIPPED / got["license_file"]).read_text(encoding="utf-8").strip()), 200, name)
            self.assertEqual(len(pptx_icons.pack_names(name)), got["icons"], name)

    def test_the_readme_beside_the_packs_lists_each_set_with_its_licence_version_and_hash(self):
        text = (SHIPPED / "README.md").read_text(encoding="utf-8")
        for name, got in sources().items():
            for value in (got["package"], got["version"], got["license"], got["integrity"], got["license_file"]):
                self.assertIn(value, text, name)
        self.assertEqual(text, icon_packs.readme_text(sources()))    # the tool writes it, so it never drifts

    def test_a_readme_that_drifted_from_sources_json_fails_the_check(self):
        import tempfile
        folder = Path(tempfile.mkdtemp())
        self.addCleanup(__import__("shutil").rmtree, folder, True)
        for f in SHIPPED.iterdir():
            (folder / f.name).write_bytes(f.read_bytes())
        (folder / "README.md").write_text("changed by hand", encoding="utf-8")
        self.assertTrue(any("README" in p for p in icon_packs.problems(sources(), folder)))

    def test_the_five_packs_together_weigh_little(self):
        total = sum((SHIPPED / s["pack"]).stat().st_size for s in sources().values())
        self.assertLess(total, 4 * 1024 * 1024, total)

    def test_a_known_icon_of_the_pack_is_byte_identical_to_the_fixture(self):
        for svg in LUCIDE.glob("*.svg"):
            self.assertEqual(pptx_icons.pack_file("lucide", f"icons/{svg.stem}.svg"), svg.read_bytes(), svg.name)

    def test_every_style_of_every_set_lists_its_icons(self):
        for name, info in pptx_icons.SETS.items():
            for style in info["styles"]:
                self.assertGreater(len(pptx_icons.names(name, style)), 100, f"{name} {style}")

    def test_the_tool_check_passes_on_the_shipped_packs(self):
        self.assertEqual(icon_packs.main(["check"]), 0)


class Tool(unittest.TestCase):
    def test_a_pack_round_trips_through_the_reader(self):
        files = {"icons/b.svg": b"<svg>b</svg>", "icons/a.svg": b"<svg>a</svg>", "icons/é.svg": "<svg>é</svg>".encode()}
        data = icon_packs.build_pack(files)
        self.assertEqual(icon_packs.build_pack(dict(reversed(files.items()))), data)    # same bytes in any order
        index, body = pptx_icons.unpack(data)
        self.assertEqual(sorted(index), sorted(files))
        for name, (start, size) in index.items():
            self.assertEqual(body[start:start + size], files[name])

    def test_only_the_files_of_the_sets_styles_are_kept(self):
        kept = icon_packs.select("tabler", {"package/icons/outline/a.svg": b"1", "package/icons/filled/a.svg": b"2",
                                            "package/icons/outline/a.png": b"3", "package/README.md": b"4",
                                            "package/other/outline/a.svg": b"5"})
        self.assertEqual(kept, {"icons/outline/a.svg": b"1", "icons/filled/a.svg": b"2"})

    def test_a_tarball_whose_hash_differs_from_the_pinned_one_is_refused(self):
        data = b"a tarball"
        import base64
        good = "sha512-" + base64.b64encode(hashlib.sha512(data).digest()).decode()
        icon_packs.check_integrity(data, good)
        with self.assertRaisesRegex(SystemExit, "no coincide"):
            icon_packs.check_integrity(data + b"x", good)

    def test_a_pack_changed_after_it_was_pinned_fails_the_check(self):
        found = sources()
        found["lucide"]["pack_sha256"] = "0" * 64
        problems = icon_packs.problems(found, SHIPPED)
        self.assertTrue(any("lucide" in p for p in problems), problems)


if __name__ == "__main__":
    unittest.main()
