import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

from pptx import Presentation
from pptx.util import Inches

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugins" / "profe-nakama" / "scripts"))

import fingerprints  # noqa: E402


class Fingerprints(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.deck = self.tmp / "deck.pptx"
        prs = Presentation()
        for text in ("Uno", "Dos", "Tres"):
            s = prs.slides.add_slide(prs.slide_layouts[6])
            s.shapes.add_textbox(Inches(1), Inches(1), Inches(3), Inches(1)).text_frame.text = text
        prs.save(self.deck)
        self.saved = fingerprints.prints(self.deck)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def edit(self, number, text):
        prs = Presentation(self.deck)
        prs.slides[number - 1].shapes[0].text_frame.text = text
        prs.save(self.deck)

    def test_an_unrequested_change_to_an_approved_slide_is_named(self):
        self.edit(2, "Dos, cambiada")
        self.assertEqual(fingerprints.changed(self.deck, self.saved),
                         ["La diapositiva 2 estaba aprobada y cambió sin que se pidiera."])

    def test_the_slide_the_teacher_asked_to_fix_may_change(self):
        self.edit(2, "Dos, corregida")
        self.assertEqual(fingerprints.changed(self.deck, self.saved, {2}), [])

    def test_slides_added_after_the_approved_ones_change_nothing(self):
        prs = Presentation(self.deck)
        prs.slides.add_slide(prs.slide_layouts[6])
        prs.save(self.deck)
        self.assertEqual(fingerprints.changed(self.deck, self.saved), [])

    def test_the_command_saves_and_checks(self):
        store = self.tmp / "prints.json"
        self.assertEqual(fingerprints.main(["save", str(self.deck), str(store)]), 0)
        self.assertEqual(json.loads(store.read_text()), self.saved)
        self.edit(3, "otra")
        self.assertEqual(fingerprints.main(["check", str(self.deck), str(store), "--allow", "3"]), 0)


if __name__ == "__main__":
    unittest.main()
