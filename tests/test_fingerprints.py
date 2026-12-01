import contextlib
import io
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
        self.build("Uno", "Dos", "Tres")
        self.saved = fingerprints.prints(self.deck)

    def build(self, *texts):
        """The deck built again from scratch, as the engine does on every change: the slides get new numbers inside
        the file, by their place."""
        prs = Presentation()
        for text in texts:
            s = prs.slides.add_slide(prs.slide_layouts[6])
            s.shapes.add_textbox(Inches(1), Inches(1), Inches(3), Inches(1)).text_frame.text = text
        prs.save(self.deck)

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

    def test_a_slide_the_fix_adds_goes_in_allow(self):
        prs = Presentation(self.deck)
        prs.slides.add_slide(prs.slide_layouts[6])
        prs.save(self.deck)
        self.assertEqual(fingerprints.changed(self.deck, self.saved, {4}), [])
        self.assertEqual(fingerprints.changed(self.deck, self.saved),
                         ["La diapositiva 4 no estaba en lo aprobado y apareció sin que se pidiera."])

    def test_a_rebuilt_deck_is_matched_by_content(self):
        """Review of group 2: the check keyed slides by their number inside the file, which the engine gives anew on
        every build, so a plan that removed, moved or added a slide made the slides after it look changed."""
        self.build("Uno", "Dos", "Tres")
        self.assertEqual(fingerprints.changed(self.deck, self.saved), [])
        self.build("Uno", "Dos")                              # the plan removed slide 3
        self.assertEqual(fingerprints.changed(self.deck, self.saved, removed={3}), [])
        self.build("Dos", "Uno", "Tres")                      # the plan swapped 1 and 2
        self.assertEqual(fingerprints.changed(self.deck, self.saved), [])
        self.build("Uno", "Dos", "Nueva", "Tres")             # the plan added slide 3
        self.assertEqual(fingerprints.changed(self.deck, self.saved, {3}), [])
        self.build("Tres", "Uno, cambiada")                   # 2 removed by the plan, 3 moved, 1 changed unasked
        self.assertEqual(fingerprints.changed(self.deck, self.saved, removed={2}),
                         ["La diapositiva 2 estaba aprobada y cambió sin que se pidiera."])
        self.build("Uno", "Tres, cambiada")                   # 2 removed by the plan, 3 changed unasked
        self.assertEqual(fingerprints.changed(self.deck, self.saved, removed={2}),
                         ["La diapositiva 2 estaba aprobada y cambió sin que se pidiera."])
        self.build("Dos", "Tres, corregida")                  # 1 gone unasked, 3 asked (now 2)
        self.assertEqual(fingerprints.changed(self.deck, self.saved, {2}),
                         ["La diapositiva 1 estaba aprobada y desapareció sin que se pidiera."])
        self.build("Uno", "Tres")                             # 2 gone, not by the plan
        self.assertEqual(fingerprints.changed(self.deck, self.saved),
                         ["La diapositiva 2 estaba aprobada y desapareció sin que se pidiera."])

    def test_a_repeated_slide_is_counted(self):
        """Review of group 2: with two identical slides, removing one without being asked went unnoticed."""
        self.build("Uno", "Uno", "Dos")
        saved = fingerprints.prints(self.deck)
        self.build("Uno", "Dos")
        self.assertEqual(fingerprints.changed(self.deck, saved),
                         ["La diapositiva 2 estaba aprobada y desapareció sin que se pidiera."])
        self.assertEqual(fingerprints.changed(self.deck, saved, removed={2}), [])
        self.build("Uno", "Dos", "Uno")
        self.assertEqual(fingerprints.changed(self.deck, saved), [])

    def test_fingerprints_saved_by_an_earlier_version_still_check(self):
        old = {str(256 + n): digest for n, digest in enumerate(self.saved)}   # {slide id: digest}, in deck order
        self.build("Dos", "Uno", "Tres")
        self.assertEqual(fingerprints.changed(self.deck, old), [])
        self.edit(3, "Tres, cambiada")
        self.assertEqual(fingerprints.changed(self.deck, old),
                         ["La diapositiva 3 estaba aprobada y cambió sin que se pidiera."])

    def remove(self, number):
        prs = Presentation(self.deck)
        ids = prs.slides._sldIdLst
        ids.remove(list(ids)[number - 1])
        prs.save(self.deck)

    def test_a_removed_slide_is_named_by_its_approved_number(self):
        self.remove(2)
        self.assertEqual(fingerprints.changed(self.deck, self.saved),
                         ["La diapositiva 2 estaba aprobada y desapareció sin que se pidiera."])

    def test_slides_the_plan_moved_or_removed_are_not_an_alarm(self):
        """Nota 42: the approved plan moved and removed slides; the check called it «cambió sin que se pidiera» and
        «desapareció». A slide the plan removes (--removed, its number in the approved deck) and a slide only moved
        are not named; any other removed or changed slide still is."""
        prs = Presentation(self.deck)
        ids = prs.slides._sldIdLst
        first = list(ids)[0]
        ids.remove(first)
        ids.append(first)   # «Uno» moved to the end, unchanged
        prs.save(self.deck)
        self.remove(1)      # «Dos» (approved number 2) removed by the plan
        self.assertEqual(fingerprints.changed(self.deck, self.saved, removed={2}), [])
        self.assertEqual(fingerprints.changed(self.deck, self.saved, removed={3}),
                         ["La diapositiva 2 estaba aprobada y desapareció sin que se pidiera."])

    def test_the_command_saves_and_checks(self):
        store = self.tmp / "prints.json"
        self.assertEqual(fingerprints.main(["save", str(self.deck), str(store)]), 0)
        self.assertEqual(json.loads(store.read_text()), self.saved)
        self.edit(3, "otra")
        self.assertEqual(fingerprints.main(["check", str(self.deck), str(store), "--allow", "3"]), 0)
        self.remove(1)   # --allow counts in the fixed deck (the edited slide is now 2), --removed in the approved one
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(fingerprints.main(["check", str(self.deck), str(store), "--allow", "2"]), 1)
        self.assertEqual(out.getvalue(), "La diapositiva 1 estaba aprobada y desapareció sin que se pidiera.\n")
        self.assertEqual(fingerprints.main(["check", str(self.deck), str(store), "--allow", "2", "--removed", "1"]), 0)


if __name__ == "__main__":
    unittest.main()
