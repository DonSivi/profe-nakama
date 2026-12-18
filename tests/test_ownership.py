"""ownership.after_fix on decks (group 9 part 4, Unit 2): the slide-id rule keeps a slide of the teacher's hers after the
program swaps a picture in it, and changes nothing else; Word documents and decks without a record keep today's sets.

Run: PROFE_NAKAMA_NO_REPORTS=1 <the plugin's Python> -m unittest test_ownership
"""
import os
os.environ["PROFE_NAKAMA_NO_REPORTS"] = "1"
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "plugins" / "profe-nakama" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import ownership  # noqa: E402
import stamp  # noqa: E402
from pptx import Presentation  # noqa: E402


def old_after_fix(delivered, draft):
    """after_fix as it was before the slide-id rule."""
    now = set(ownership.units(draft))
    before = set(ownership.units(delivered))
    changed = now - before
    return (now & ownership.plugin_units(delivered)) | changed, changed


class DeckRule(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir, True)
        prs = Presentation()
        for n in range(1, 5):
            sl = prs.slides.add_slide(prs.slide_layouts[6])
            sl.shapes.add_textbox(0, 0, 3000000, 500000).text_frame.text = f"Diapositiva {n}"
        self.delivered = self.dir / "entregada.pptx"
        prs.save(self.delivered)
        stamp.write(self.delivered, {"profe-nakama-version": "1.0.0", "profe-nakama-documento": "presentacion"})
        self.hashes = ownership.units(self.delivered)
        # the plugin made slides 1-3; slide 4 the teacher changed after delivery (her version is not in the record)
        ownership.write_record(self.delivered, self.hashes[:3])

    def draft(self, change, name="borrador.pptx"):
        """A copy of the delivered deck after `change(slides)`: what a swap (same slide ids) or a merge produces."""
        path = self.dir / name
        shutil.copy2(self.delivered, path)
        prs = Presentation(str(path))
        change(list(prs.slides), prs)
        prs.save(str(path))
        return path

    @staticmethod
    def swap(slide):
        slide.shapes[0].text_frame.text += " con foto"

    def test_a_slide_of_the_teachers_swapped_in_place_is_in_neither_set(self):
        path = self.draft(lambda slides, prs: self.swap(slides[3]))
        record, changed = ownership.after_fix(self.delivered, path)
        new = ownership.units(path)[3]
        self.assertNotIn(new, changed)
        self.assertNotIn(new, record)
        self.assertEqual(changed, set())
        self.assertEqual(record, set(self.hashes[:3]))

    def test_a_slide_the_plugin_made_swapped_in_place_is_in_both(self):
        path = self.draft(lambda slides, prs: self.swap(slides[1]))
        record, changed = ownership.after_fix(self.delivered, path)
        new = ownership.units(path)[1]
        self.assertEqual(changed, {new})
        self.assertIn(new, record)
        self.assertNotIn(self.hashes[1], changed)

    def test_a_duplicate_of_a_plugin_slide_is_judged_by_its_own_id(self):
        """She duplicated slide 1 (same hash, its own id); the delivered deck holds it; the swap changes only it."""
        from copy import deepcopy
        def duplicate(slides, prs):
            src = slides[0]
            dup = prs.slides.add_slide(prs.slide_layouts[6])
            for sh in src.shapes:
                dup.shapes._spTree.append(deepcopy(sh._element))
        shutil.copy2(self.delivered, self.dir / "base.pptx")
        prs = Presentation(str(self.delivered))
        duplicate(list(prs.slides), prs)
        prs.save(str(self.delivered))
        ownership.write_record(self.delivered, self.hashes[:3])      # the duplicate has slide 1's hash: the plugin's
        self.assertEqual(ownership.units(self.delivered)[4], self.hashes[0])
        path = self.draft(lambda slides, prs: self.swap(slides[4]))
        record, changed = ownership.after_fix(self.delivered, path)
        new = ownership.units(path)[4]
        self.assertEqual(changed, {new})
        self.assertIn(new, record)

    def test_a_rebuilt_slide_and_an_added_slide_are_still_changed(self):
        def rebuild(slides, prs):
            new = prs.slides.add_slide(prs.slide_layouts[6])
            new.shapes.add_textbox(0, 0, 3000000, 500000).text_frame.text = "Rehecha"
            added = prs.slides.add_slide(prs.slide_layouts[6])
            added.shapes.add_textbox(0, 0, 3000000, 500000).text_frame.text = "Agregada"
            for sld_id, number in zip(list(prs.slides._sldIdLst)[-2:], (900, 901)):
                sld_id.id = number      # merge gives every rebuilt or added slide a new id (python-pptx would reuse 257)
        path = self.draft(rebuild)
        record, changed = ownership.after_fix(self.delivered, path)
        now = ownership.units(path)
        self.assertEqual(changed, set(now) - set(self.hashes))
        self.assertEqual(len(changed), 2)
        self.assertTrue(changed <= record)

    def test_the_rule_changes_nothing_when_no_kept_slide_changes(self):
        """What merge produces: every kept slide byte for byte, every rebuilt or added slide with a new id."""
        cases = [lambda slides, prs: None,
                 lambda slides, prs: prs.slides.add_slide(prs.slide_layouts[6]).shapes.add_textbox(
                     0, 0, 1000000, 500000).text_frame.__setattr__("text", "Nueva")]
        for k, case in enumerate(cases):
            path = self.draft(case, f"caso{k}.pptx")
            self.assertEqual(ownership.after_fix(self.delivered, path), old_after_fix(self.delivered, path), k)

    def test_a_stamped_deck_without_a_record_keeps_todays_sets(self):
        stamp.write(self.delivered, {}, drop=lambda name: name.startswith(ownership.RECORD))
        self.assertIsNone(ownership.read_record(self.delivered))
        path = self.draft(lambda slides, prs: self.swap(slides[3]))
        self.assertEqual(ownership.after_fix(self.delivered, path), old_after_fix(self.delivered, path))
        self.assertIn(ownership.units(path)[3], ownership.after_fix(self.delivered, path)[1])

    def test_a_first_delivery_keeps_todays_answer(self):
        path = self.draft(lambda slides, prs: None)
        record, changed = ownership.after_fix(self.dir / "no-existe.pptx", path)
        self.assertEqual((record, changed), (set(ownership.units(path)), None))


class WordKeepsToday(unittest.TestCase):
    def test_a_word_document_keeps_todays_sets(self):
        from docx import Document
        d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, d, True)
        doc = Document()
        for text in ("Uno", "Dos", "Tres"):
            doc.add_paragraph(text)
        delivered = d / "entregado.docx"
        doc.save(delivered)
        stamp.write(delivered, {"profe-nakama-version": "1.0.0", "profe-nakama-documento": "practica"})
        ownership.write_record(delivered, ownership.units(delivered)[:2])
        doc = Document(str(delivered))
        doc.paragraphs[2].text = "Tres, cambiado"
        draft = d / "borrador.docx"
        doc.save(draft)
        self.assertEqual(ownership.after_fix(delivered, draft), old_after_fix(delivered, draft))
