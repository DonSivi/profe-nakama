"""The documents take the material's identity, and the change routine moves it in every delivered document (grupo 9,
part 1; tests T7, T10 to T15 of odd/tasks/grupo9.md). Documents are real ones, built by the plugin's generators.

Run: PROFE_NAKAMA_NO_REPORTS=1 <the plugin's Python> -m unittest discover -s tests
"""
import hashlib
import json
import os
import sys
import unicodedata
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_identity_support import (ANA, JUAN, LICEO_A, LICEO_B, PAVAS, JobSandbox, delivered,  # noqa: E402
                                   run_script, scratch, shared_crest, write_profile)

from docx import Document  # noqa: E402

import backup  # noqa: E402
import header  # noqa: E402
import nakama  # noqa: E402
import ownership  # noqa: E402
import stamp  # noqa: E402

CREST_A = shared_crest("crest-a", (180, 20, 20))
CREST_B = shared_crest("crest-b", (20, 20, 180))
CREST_C = shared_crest("crest-c", (20, 160, 20))


def ident():
    import identity
    return identity


def own_headers(path):
    """The headers a document owns (not linked to the previous section) that carry the plugin's logos."""
    doc = Document(str(path))
    return [s.header for s in doc.sections if not s.header.is_linked_to_previous and header.has_logos(s.header)]


def crests(path):
    return [header.crest_hash(h) for h in own_headers(path)]


def texts(path):
    doc = Document(str(path))
    out = [p.text for p in doc.paragraphs]
    for table in doc.tables:
        out += [p.text for row in table.rows for cell in row.cells for p in cell.paragraphs]
    return out


def rel(material, path):
    return Path(path).relative_to(material).as_posix()


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class Job(JobSandbox, unittest.TestCase):
    """A real job made for ANA at LICEO_A with a crest."""

    def setUp(self):
        self.use_job(ANA, LICEO_A, CREST_A)
        self.docs = delivered(self.material)

    def record(self):
        return json.loads((self.hidden / "identity.json").read_text(encoding="utf-8"))

    def profile(self, docente=JUAN, colegio=LICEO_B, crest=CREST_B):
        write_profile(self.home, docente, colegio, crest)

    def doc(self, folder):
        return next(p for p in self.docs if folder in p.relative_to(self.material).parts)


class DocumentsTakeTheRecord(Job):
    def test_t7_the_documents_carry_the_record_not_the_spec(self):
        self.assertGreaterEqual(len(self.docs), 7)       # one of every type
        crest = sha(self.hidden / "identity-crest.png")
        for path in self.docs:
            with self.subTest(document=path.name):
                self.assertEqual(set(crests(path)), {crest})
                self.assertNotIn("Nombre del docente", " ".join(texts(path)))
                self.assertNotIn("Nombre del colegio", " ".join(texts(path)))
        self.assertTrue(any(f"Docente: {ANA}" in t for t in texts(self.doc("antología"))) or
                        any(ANA in t for t in texts(self.doc("antología"))))
        exam = texts(self.doc("examen"))
        self.assertIn(LICEO_A, exam)
        self.assertIn(f"Docente: {ANA}", exam)
        plan = " ".join(texts(self.doc("planeamiento")))
        self.assertIn(f"Centro educativo: {LICEO_A}", plan)
        self.assertIn(f"Nombre de la persona docente:\n{ANA}", plan)

    def test_t7_outside_a_job_the_spec_decides(self):
        from test_anthology_docx import build
        result, out = build()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(any("Docente: Nombre del docente" in t for t in texts(out)))

    def test_t7_the_questionnaire_finds_the_record_from_its_output_folder(self):
        outcome = next(r for r in json.loads((self.hidden / "anthology.json").read_text(encoding="utf-8"))["resultados"]
                       if r.get("temas"))
        out = self.hidden / "drafts" / "Cuestionario RA9.docx"
        result = run_script("questionnaire_docx.py", self.hidden / "book.md", out, outcome["numero"], outcome["texto"],
                            ",".join(map(str, outcome["temas"])), cwd=self.hidden)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(set(crests(out)), {sha(self.hidden / "identity-crest.png")})

    def test_t7_a_questionnaire_outside_a_job_still_needs_its_school(self):
        folder, cleanup = scratch(self)
        self.addCleanup(cleanup)
        (folder / "book.md").write_text((self.hidden / "book.md").read_text(encoding="utf-8"), encoding="utf-8")
        result = run_script("questionnaire_docx.py", folder / "book.md", folder / "q.docx", 1, "texto", "1", cwd=folder)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Falta --school", result.stderr)


class CrestTransitions(unittest.TestCase):
    """T10: replace_crest on a header, for every transition, read back by hash."""

    def expected(self, school, crest):
        if header.is_ctp_pavas(school):
            return header.bundled_crest_hash()
        return sha(crest) if crest else None

    def doc(self, school, crest, plan=False):
        doc = header.base_document()
        if plan:
            header.apply_header(doc, school, "Docente", keep_geometry=True, crest=crest)
        else:
            header.set_crest(doc.sections[0].header, school, crest)
        return doc

    def test_t10_every_transition(self):
        states = {"pavas": (PAVAS, None), "other": (LICEO_A, CREST_A), "other2": (LICEO_B, CREST_B),
                  "none": (LICEO_A, None)}
        pairs = [("pavas", "other"), ("other", "pavas"), ("none", "other"), ("other", "none"), ("other", "other2"),
                 ("pavas", "none"), ("none", "pavas"), ("none", "none")]
        for plan in (False, True):
            for a, b in pairs:
                with self.subTest(plan=plan, a=a, b=b):
                    doc = self.doc(*states[a], plan=plan)
                    self.assertEqual(header.crest_hash(doc.sections[0].header), self.expected(*states[a]))
                    self.assertTrue(header.replace_crest(doc.sections[0].header, *states[b]))
                    self.assertEqual(header.crest_hash(doc.sections[0].header), self.expected(*states[b]))
                    # the package still holds one logo and no orphan crest picture
                    from docx.oxml.ns import qn
                    used = {e.get(qn("r:embed")) for e in doc.sections[0].header._element.iter(qn("a:blip"))}
                    self.assertEqual(len(used), 1 + (self.expected(*states[b]) is not None))
                    if not plan:   # nothing left over in the package either (a plan's own header keeps what apply_header left)
                        self.assertEqual(len([r for r in doc.sections[0].header.part.rels.values()
                                              if "image" in r.reltype]), len(used))

    def test_t10_the_plans_own_top_is_kept(self):
        from docx.oxml.ns import qn
        doc = self.doc(LICEO_A, CREST_A, plan=True)
        header.replace_crest(doc.sections[0].header, LICEO_B, CREST_B)
        pr = next(p for p in doc.sections[0].header._element.iter(qn("wp:docPr")) if p.get("name") == header.CREST_NAME)
        self.assertEqual(int(pr.getparent().find(qn("wp:positionV")).find(qn("wp:posOffset")).text), header.PLAN_CREST_TOP)
        runs = [r for r in doc.sections[0].header._element.iter(qn("w:r")) if r.find(qn("w:drawing")) is not None]
        self.assertEqual(len(runs), 2)

    def test_t10_a_document_that_is_not_the_plugins_is_left_alone(self):
        self.assertFalse(header.replace_crest(Document().sections[0].header, LICEO_A, CREST_A))

    def test_previous_behaviour_set_crest_and_apply_header_are_unchanged(self):
        doc = self.doc(LICEO_A, CREST_A)
        self.assertEqual(header.crest_hash(doc.sections[0].header), sha(CREST_A))
        self.assertEqual(header.crest_hash(self.doc(PAVAS, CREST_A).sections[0].header), header.bundled_crest_hash())


class ChangeRoutine(Job):
    def change(self, **kw):
        self.profile()
        return ident().change(self.material, **kw)

    def test_t10_and_t15_every_document_of_every_type_changes_its_crest(self):
        before = {p: crests(p) for p in self.docs}
        report = self.change()
        new = sha(self.hidden / "identity-crest.png")
        kinds = set()
        for path in self.docs:
            with self.subTest(document=path.name):
                got = crests(path)
                self.assertTrue(got)
                self.assertEqual(set(got), {new})
                self.assertNotEqual(got, before[path])
                kinds.add(path.relative_to(self.material).parts[0])
        self.assertTrue({"antología", "resumen", "cuestionarios", "practicas", "proyecto", "examen",
                         "planeamiento"} <= kinds)
        self.assertEqual(sorted(report["changed"]), sorted(rel(self.material, p) for p in self.docs))
        exam = self.doc("examen")
        self.assertGreater(len(Document(str(exam)).sections), 1)       # a multi-section exam
        docs = self.record()["documents"]
        self.assertEqual({k: v["crest"] for k, v in docs.items()}, {rel(self.material, p): new for p in self.docs})

    def test_t10_a_crest_the_teacher_replaced_is_skipped_and_reported(self):
        path = self.doc("antología")
        doc = Document(str(path))
        for section in doc.sections:
            if not section.header.is_linked_to_previous and header.has_logos(section.header):
                header.replace_crest(section.header, LICEO_A, CREST_C)
        doc.save(path)
        stamped = stamp.read(path)
        theirs = crests(path)
        original = path.read_bytes()
        report = self.change()
        self.assertEqual(crests(path), theirs)
        self.assertEqual(path.read_bytes(), original)
        self.assertEqual([r["path"] for r in report["reported"]], [rel(self.material, path)])
        self.assertEqual(report["reported"][0]["reason"], "crest")
        self.assertEqual(stamp.read(path), stamped)
        for other in self.docs:                                           # every other document did change
            if other != path:
                self.assertNotEqual(crests(other), theirs)

    def test_idcrestown_way_out(self):
        # the way out: nothing to fix; the document keeps the teacher's crest and the report names it
        path = self.doc("examen")
        doc = Document(str(path))
        header.replace_crest(doc.sections[0].header, LICEO_A, CREST_C)
        doc.save(path)
        report = self.change()
        self.assertIn(rel(self.material, path), [r["path"] for r in report["reported"]])

    def test_idtext_way_out(self):
        # the way out: nothing is overwritten; the document keeps its text and the report names it
        path = self.doc("examen")
        doc = Document(str(path))
        first = next(p for p in doc.paragraphs if p.text.strip())
        school_line = first.text
        first.insert_paragraph_before("EXAMEN FINAL REVISADO POR LA DIRECCIÓN")
        doc.save(path)
        ownership.write_record(path, set(ownership.units(path)))
        before = path.read_bytes()
        report = self.change()
        after = [p.text for p in Document(str(path)).paragraphs if p.text.strip()][:2]
        self.assertEqual(after, ["EXAMEN FINAL REVISADO POR LA DIRECCIÓN", school_line])
        self.assertEqual(path.read_bytes(), before)
        self.assertIn({"path": rel(self.material, path), "reason": "texto"}, report["reported"])
        self.assertNotIn(rel(self.material, path), report["changed"])
        self.assertIn("idtext", " ".join(ident()._way_outs(report)))
        self.assertEqual(self.record()["pending"], [])            # nothing the teacher can close is retried forever

    def test_idtext_the_exam_school_line_is_still_changed_when_it_is_the_schools(self):
        path = self.doc("examen")
        report = self.change()
        self.assertIn(rel(self.material, path), report["changed"])
        self.assertIn(LICEO_B, texts(path))
        self.assertNotIn(LICEO_A, texts(path))

    def test_t11_text_changes_only_where_the_program_wrote_it(self):
        anthology = self.doc("antología")
        doc = Document(str(anthology))
        doc.add_paragraph(f"Según {ANA}, la persona emprendedora observa antes de decidir.")
        doc.save(anthology)
        old_record = ownership.read_record(anthology)
        self.change()
        cover = " ".join(texts(anthology))
        self.assertIn(f"Docente: {JUAN}", cover)
        self.assertNotIn(f"Docente: {ANA}", cover)
        self.assertIn(f"Según {ANA}, la persona emprendedora observa antes de decidir.", texts(anthology))
        exam = texts(self.doc("examen"))
        self.assertIn(LICEO_B, exam)
        self.assertIn(f"Docente: {JUAN}", exam)
        self.assertNotIn(ANA, " ".join(exam))
        self.assertNotIn(LICEO_A, " ".join(exam))
        plan = " ".join(texts(self.doc("planeamiento")))
        self.assertIn(f"Centro educativo: {LICEO_B}", plan)
        self.assertIn(f"Nombre de la persona docente:\n{JUAN}", plan)
        self.assertNotIn(ANA, plan)
        self.assertNotEqual(old_record, ownership.read_record(anthology))

    def test_t11_ownership_hashes_swap_the_old_unit_for_the_new_one(self):
        exam = self.doc("examen")
        old_unit = ownership.digest(f"Docente: {ANA}")
        self.assertIn(old_unit, ownership.read_record(exam))
        self.change()
        record = ownership.read_record(exam)
        self.assertNotIn(old_unit, record)
        self.assertIn(ownership.digest(f"Docente: {JUAN}"), record)
        self.assertIn(ownership.digest(LICEO_B), record)

    def test_t11_the_stamp_and_the_backup_are_kept(self):
        exam = self.doc("examen")
        before = stamp.read(exam)
        self.change()
        self.assertEqual(stamp.read(exam), before)
        self.assertTrue(backup.slot(exam).is_file())

    def test_t11_never_apply_header_never_a_global_replace(self):
        with mock.patch.object(header, "apply_header", side_effect=AssertionError("apply_header")):
            self.change()
        self.assertEqual(set(crests(self.doc("examen"))), {sha(self.hidden / "identity-crest.png")})

    def test_t11_the_record_the_specs_and_the_tracker_follow(self):
        (self.hidden / "tracker.md").write_text(f"Docente: {ANA}\nRA1 aprobado.\n", encoding="utf-8")
        self.change()
        rec = self.record()
        self.assertEqual((rec["docente"], rec["colegio"], rec["escudo"]), (JUAN, LICEO_B, "identity-crest.png"))
        self.assertNotIn("docente", rec["previous"][-1])          # an earlier teacher is kept only as a hash
        self.assertEqual(rec["previous"][-1]["docente_hash"], ident()._name_hash(ANA))
        self.assertNotIn(ANA, (self.hidden / "identity.json").read_text(encoding="utf-8"))
        self.assertIn(f"Docente: {JUAN}", (self.hidden / "tracker.md").read_text(encoding="utf-8"))
        spec = json.loads((self.hidden / "anthology.json").read_text(encoding="utf-8"))
        self.assertEqual((spec["docente"], spec["colegio"]), (JUAN, LICEO_B))
        nakama_txt = nakama.read(self.material)
        self.assertIsNotNone(nakama_txt)
        import io
        import zipfile
        names = zipfile.ZipFile(io.BytesIO(nakama_txt[1])).namelist()
        self.assertIn("identity.json", names)
        self.assertIn("identity-crest.png", names)

    def test_t12_a_document_that_would_not_fit_is_never_rebuilt_and_is_reported(self):
        import deliver
        path = self.doc("examen")
        before = path.read_bytes()
        with mock.patch.object(deliver, "deliver", return_value=(False, [("Páginas", ["no cabe entero"])])):
            report = self.change()
        self.assertEqual(path.read_bytes(), before)
        found = [r for r in report["reported"] if r["path"] == rel(self.material, path)]
        self.assertEqual(found[0]["reason"], "no cabe")
        self.assertNotIn(rel(self.material, path), report["changed"])

    def test_idfit_way_out(self):
        # the way out: the document stays as it was and is named; once it passes the gate (the page is freed or the
        # document is updated) the same routine changes it; the row never tells the teacher to shorten the name
        import way_outs
        self.assertNotRegex(way_outs.row("idfit")[1].lower(), r"shorten|acort")
        import deliver
        path = self.doc("examen")
        with mock.patch.object(deliver, "deliver", return_value=(False, [("Páginas", ["no cabe entero"])])):
            self.change()
        self.assertEqual(ANA in " ".join(texts(path)), True)
        report = ident().change(self.material, only="documents")
        self.assertIn(rel(self.material, path), report["changed"])
        self.assertIn(JUAN, " ".join(texts(path)))

    def test_cli_prints_the_way_out_row_of_every_report(self):
        import deliver
        import io
        import contextlib
        self.profile()
        buf = io.StringIO()
        with mock.patch.object(deliver, "deliver", return_value=(False, [("Páginas", ["no cabe entero"])])), \
                contextlib.redirect_stdout(buf):
            code = ident().main(["change", "--material", str(self.material), "--answer", "Sí, cambiarlos por los míos"])
        self.assertEqual(code, 0)
        self.assertIn("salida «idfit»", buf.getvalue())


class OpenInWord(Job):
    def lock(self, path, kind="word", cut=2, newer=True):
        if kind == "word":
            lock = path.parent / ("~$" + path.name[cut:])
        else:
            lock = path.parent / f".~lock.{path.name}#"
        lock.write_text("lock", encoding="utf-8")
        now = path.stat().st_mtime
        os.utime(lock, (now + 100, now + 100) if newer else (now - 1000, now - 1000))
        return lock

    def change(self):
        write_profile(self.home, JUAN, LICEO_B, CREST_B)
        return ident().change(self.material)

    def test_t13_a_matching_lock_makes_the_document_pending(self):
        for kind, cut in (("word", 2), ("word", 1), ("word", 3), ("libre", 0)):
            with self.subTest(kind=kind, cut=cut):
                self.use_job(ANA, LICEO_A, CREST_A)
                path = next(p for p in delivered(self.material) if p.parent.name == "planeamiento")
                before = path.read_bytes()
                self.lock(path, kind, cut)
                report = self.change()
                self.assertEqual(path.read_bytes(), before)
                self.assertEqual(report["pending"], [{"path": rel(self.material, path), "reason": "abierto"}])
                self.assertEqual(self.record()["pending"], report["pending"])
                exam = next(p for p in delivered(self.material) if p.parent.name == "examen")
                self.assertIn(JUAN, " ".join(texts(exam)))

    def test_t13_a_lock_of_another_document_does_not_block(self):
        path = self.doc("examen")
        other = self.doc("planeamiento")
        self.lock(other)
        report = self.change()
        self.assertIn(rel(self.material, path), report["changed"])
        self.assertEqual([p["path"] for p in report["pending"]], [rel(self.material, other)])

    def test_t13_a_stale_lock_waits_until_the_teacher_is_asked(self):
        path = self.doc("planeamiento")
        self.lock(path, newer=False)
        report = self.change()
        self.assertEqual(report["pending"], [{"path": rel(self.material, path), "reason": "candado antiguo"}])
        self.assertIn(ANA, " ".join(texts(path)))
        done = ident().unlock(self.material, rel(self.material, path))
        self.assertIn(rel(self.material, path), done["changed"])
        self.assertIn(JUAN, " ".join(texts(path)))
        self.assertEqual(self.record()["pending"], [])

    def test_t13_a_write_error_is_pending_with_its_reason(self):
        import deliver
        path = self.doc("planeamiento")
        real = deliver.deliver

        def deny(draft, destination, *a, **kw):
            if Path(destination).name == path.name:
                raise PermissionError("denied")
            return real(draft, destination, *a, **kw)
        with mock.patch.object(deliver, "deliver", side_effect=deny):
            report = self.change()
        self.assertEqual(report["pending"], [{"path": rel(self.material, path), "reason": "error"}])

    def test_t13_pending_travels_with_nakama_txt_and_is_offered_at_resume(self):
        path = self.doc("planeamiento")
        self.lock(path)
        self.change()
        nakama.save(self.material)
        other = self.new_computer("home-b")
        write_profile(other, JUAN, LICEO_B, CREST_B)
        nakama.restore(self.material)
        hidden = nakama.hidden_of(self.material)
        pending = json.loads((hidden / "identity.json").read_text(encoding="utf-8"))["pending"]
        self.assertEqual(pending, [{"path": rel(self.material, path), "reason": "abierto"}])
        self.assertFalse(os.path.isabs(pending[0]["path"]))
        found = ident().check(self.material)
        self.assertEqual(found["status"], "retry", found)
        self.assertEqual(found["pending"], pending)

    def test_t13_a_lock_with_a_decomposed_accent_matches_the_name(self):
        path = self.doc("planeamiento")
        self.assertNotEqual(unicodedata.normalize("NFD", path.name), path.name)   # «práctica» has an accent
        lock = path.parent / ("~$" + unicodedata.normalize("NFD", path.name)[2:])
        lock.write_text("lock", encoding="utf-8")
        now = path.stat().st_mtime
        os.utime(lock, (now + 100, now + 100))
        report = self.change()
        self.assertEqual(report["pending"], [{"path": rel(self.material, path), "reason": "abierto"}])

    def test_idopen_way_out(self):
        # the way out: close the document in Word (the lock goes away) and run the routine again
        path = self.doc("planeamiento")
        lock = self.lock(path)
        report = self.change()
        self.assertEqual(report["pending"][0]["reason"], "abierto")
        lock.rename(lock.with_name("cerrado.tmp"))
        done = ident().retry(self.material)
        self.assertIn(rel(self.material, path), done["changed"])
        self.assertEqual(done["pending"], [])
        self.assertIn(JUAN, " ".join(texts(path)))
        self.assertEqual(ident().check(self.material)["status"], "ok")


class ReportedDocumentsStay(Job):
    """A document the change skipped and reported is reminded to the teacher, with one fixed text per reason, at every
    resume until it matches the material, the teacher says it is fine as it is, or it is changed on their request."""
    HEADING = "EXAMEN FINAL REVISADO POR LA DIRECCIÓN"
    FORCE_NOW, LATER, FINE = "Sí, lo corrijo ahora", "Sí, pero más adelante", "No, así está bien"
    TEXTO = ("Le recuerdo que el examen «{doc}» todavía tiene el colegio «{old}», mientras que el resto del material ya "
             "dice «{new}». No puedo cambiarlo porque en ese lugar hay un texto escrito a mano, y profe-nakama nunca "
             "borra lo que escribe una persona. ¿Desea corregir ese renglón en Word?")
    CREST = ("Le recuerdo que «{doc}» tiene un escudo distinto al del resto del material. No puedo cambiarlo porque ese "
             "escudo se colocó a mano, y profe-nakama nunca borra lo que coloca una persona. ¿Desea cambiarlo en Word?")
    FIT = ("Le recuerdo que «{doc}» todavía dice «{old}», mientras que el resto del material ya dice «{new}». No puedo "
           "cambiarlo porque ese documento se hizo con una versión anterior de profe-nakama y hoy no pasa sus "
           "controles. ¿Desea que lo revisemos para ponerlo al día?")

    def skipped_exam(self):
        path = self.doc("examen")
        doc = Document(str(path))
        next(p for p in doc.paragraphs if p.text.strip()).insert_paragraph_before(self.HEADING)
        doc.save(path)
        ownership.write_record(path, set(ownership.units(path)))
        write_profile(self.home, JUAN, LICEO_B, CREST_B)
        report = ident().change(self.material)
        self.assertIn({"path": rel(self.material, path), "reason": "texto"}, report["reported"])
        ident().keep(self.material, "documents")      # whatever else check may say, it must still mention this one
        return path

    def crest_exam(self):
        path = self.doc("examen")
        doc = Document(str(path))
        header.replace_crest(doc.sections[0].header, LICEO_A, CREST_C)
        doc.save(path)
        write_profile(self.home, JUAN, LICEO_B, CREST_B)
        ident().change(self.material)
        ident().keep(self.material, "documents")
        return path

    def unfit_exam(self):
        path = self.doc("examen")
        real = deliver_module().deliver

        def gate(draft, destination, *a, **kw):
            if Path(destination).name == path.name and not kw.get("skip_gate"):
                return False, [("pages", ["no cabe"])]
            return real(draft, destination, *a, **kw)
        self.gate = gate
        write_profile(self.home, JUAN, LICEO_B, CREST_B)
        with mock.patch.object(deliver_module(), "deliver", side_effect=gate):
            report = ident().change(self.material)
        self.assertIn({"path": rel(self.material, path), "reason": "no cabe"}, report["reported"])
        ident().keep(self.material, "documents")
        return path

    def dismiss(self, path, answer=None):
        argv = ["dismiss", "--material", str(self.material), "--document", rel(self.material, path)]
        return ident().main(argv + (["--answer", answer] if answer else []))

    def force_line(self, control, scope="material"):
        import preferences
        answer = preferences.FORCE_THIS if scope == "material" else preferences.FORCE_ALL
        out = preferences.force(answer, [("examen", control)], "quiero que lo cambies vos", self.material)
        self.assertIsInstance(out, list, out)

    # -- the three texts, exactly
    def test_texto_reminder_text(self):
        path = self.skipped_exam()
        found = ident().check(self.material)
        self.assertEqual((found["status"], found["kind"], found["reason"]), ("ask", "reported", "texto"))
        self.assertEqual(found["question"], self.TEXTO.format(doc=rel(self.material, path), old=LICEO_A, new=LICEO_B))
        self.assertEqual(found["options"], [self.FORCE_NOW, self.LATER, self.FINE])
        self.assertEqual(found["document"], rel(self.material, path))
        self.assertIn("idtext", " ".join(found["way_out"]))
        entry = self.record()["reported"]
        self.assertEqual([(e["path"], e["reason"]) for e in entry], [(rel(self.material, path), "texto")])
        self.assertRegex(entry[0]["date"], r"^\d{4}-\d{2}-\d{2}$")
        nakama.save(self.material)                                               # it travels with the material
        self.assertEqual(json.loads((self.hidden / "identity.json").read_text(encoding="utf-8"))["reported"], entry)

    def test_texto_reminder_names_the_hand_written_line_when_no_old_school_is_found(self):
        path = self.doc("examen")
        doc = Document(str(path))
        first = next(p for p in doc.paragraphs if p.text.strip())
        for r in first.runs[1:]:
            r.text = ""
        first.runs[0].text = "Colegio Escrito a Mano"
        doc.save(path)
        ownership.write_record(path, set(ownership.units(path)))
        write_profile(self.home, JUAN, LICEO_B, CREST_B)
        ident().change(self.material)
        ident().keep(self.material, "documents")
        found = ident().check(self.material)
        self.assertEqual(found["question"], self.TEXTO.format(doc=rel(self.material, path), old="Colegio Escrito a Mano",
                                                              new=LICEO_B))

    def test_crest_reminder_text(self):
        path = self.crest_exam()
        found = ident().check(self.material)
        self.assertEqual((found["kind"], found["reason"]), ("reported", "crest"))
        self.assertEqual(found["question"], self.CREST.format(doc=rel(self.material, path)))
        self.assertEqual(found["options"], [self.FORCE_NOW, self.LATER, self.FINE])
        self.assertIn("idcrestown", " ".join(found["way_out"]))

    def test_unfit_reminder_text(self):
        path = self.unfit_exam()
        found = ident().check(self.material)
        self.assertEqual((found["kind"], found["reason"]), ("reported", "no cabe"))
        self.assertEqual(found["question"], self.FIT.format(doc=rel(self.material, path), old=LICEO_A, new=LICEO_B))
        self.assertEqual(found["options"], [self.FORCE_NOW, self.LATER, self.FINE])
        self.assertIn("idfit", " ".join(found["way_out"]))
        self.assertNotIn("página", found["question"])

    def test_the_other_kinds_use_their_own_word(self):
        word = {"antologia": "la Antología", "resumen": "el resumen", "cuestionario": "el cuestionario",
                "practica": "la práctica", "proyecto": "el proyecto", "examen": "el examen",
                "planeamiento": "el plan de práctica pedagógica"}
        self.assertEqual(ident().KIND_WORDS, word)

    # -- the answers
    def test_fixing_now_and_later_run_nothing_and_the_reminder_stays(self):
        path = self.skipped_exam()
        before = self.record()
        for answer in (self.FORCE_NOW, self.LATER):
            self.assertEqual(ident().main(["dismiss", "--material", str(self.material), "--document",
                                           rel(self.material, path), "--answer", answer]), 2)
        self.assertEqual(self.record()["reported"], before["reported"])
        self.assertEqual(ident().check(self.material)["kind"], "reported")
        self.assertEqual(ident().check(self.material)["kind"], "reported")      # and at every resume

    def test_the_next_check_compares_the_document_again_and_drops_it_when_it_matches(self):
        path = self.skipped_exam()
        doc = Document(str(path))
        heading = next(p for p in doc.paragraphs if p.text == self.HEADING)
        heading.runs[0].text = "OTRO TÍTULO A MANO"       # corrected, but the line is still not the school
        for r in heading.runs[1:]:
            r.text = ""
        doc.save(path)
        ident().keep(self.material, "documents")      # (the edit changed the file: silence the other question again)
        self.assertEqual(ident().check(self.material)["kind"], "reported")
        doc = Document(str(path))
        heading = next(p for p in doc.paragraphs if p.text == "OTRO TÍTULO A MANO")
        heading._element.getparent().remove(heading._element)       # the teacher took the line out in Word
        header.replace_crest(doc.sections[0].header, LICEO_B, ident().crest_path(self.record(), self.hidden))
        for entry in ident()._fields(doc, "examen"):
            if entry[0] in ("colegio", "docente"):
                ident()._set_value(entry, LICEO_B if entry[0] == "colegio" else JUAN)
        doc.save(path)
        ident().keep(self.material, "documents")
        found = ident().check(self.material)
        self.assertNotEqual(found.get("kind"), "reported")
        self.assertEqual(self.record()["reported"], [])

    def test_the_answer_that_dismisses_is_the_third_one_only(self):
        path = self.skipped_exam()
        self.assertEqual(self.dismiss(path), 2)
        self.assertEqual(self.dismiss(path, "Sí"), 2)
        self.assertEqual(self.dismiss(path, self.FINE), 0)
        self.assertEqual(self.record()["reported"], [])
        self.assertEqual(ident().check(self.material)["status"], "ok")      # never reminded again
        self.assertEqual(ident().main(["dismiss", "--material", str(self.material), "--answer", self.FINE]), 2)

    def test_a_later_successful_change_clears_it(self):
        path = self.skipped_exam()
        doc = Document(str(path))
        heading = next(p for p in doc.paragraphs if p.text == self.HEADING)
        heading._element.getparent().remove(heading._element)       # the teacher took the heading out
        doc.save(path)
        report = ident().change(self.material, only="documents")
        self.assertIn(rel(self.material, path), report["changed"])
        self.assertEqual(self.record()["reported"], [])

    def test_an_entry_whose_file_is_gone_is_dropped(self):
        path = self.skipped_exam()
        path.rename(path.with_name("Examen movido.txt"))
        self.assertNotEqual(ident().check(self.material).get("kind"), "reported")
        self.assertEqual(self.record()["reported"], [])

    # -- changing it anyway, forced
    def test_forced_texto_overwrites_the_hand_written_line(self):
        path = self.skipped_exam()
        self.force_line("idtext")
        report = ident().change(self.material, only=rel(self.material, path), force=True)
        self.assertEqual(report["changed"], [rel(self.material, path)])
        first = [p.text for p in Document(str(path)).paragraphs if p.text.strip()][0]
        self.assertEqual(first, LICEO_B)
        self.assertIn(f"Docente: {JUAN}", " ".join(texts(path)))
        self.assertTrue(stamp.properties(path).get("profe-nakama-forzado"))
        self.assertEqual(self.record()["reported"], [])
        self.assertTrue(backup.slot(path).exists())

    def test_forced_crest_replaces_the_hand_placed_crest(self):
        path = self.crest_exam()
        self.force_line("idcrestown")
        report = ident().change(self.material, only=rel(self.material, path), force=True)
        self.assertEqual(report["changed"], [rel(self.material, path)])
        self.assertEqual(set(crests(path)), {sha(self.hidden / "identity-crest.png")})
        self.assertTrue(stamp.properties(path).get("profe-nakama-forzado"))
        self.assertEqual(self.record()["reported"], [])

    def test_forced_fit_delivers_past_the_gate(self):
        path = self.unfit_exam()
        self.force_line("idfit")
        with mock.patch.object(deliver_module(), "deliver", side_effect=self.gate):
            report = ident().change(self.material, only=rel(self.material, path), force=True)
        self.assertEqual(report["changed"], [rel(self.material, path)])
        self.assertIn(f"Docente: {JUAN}", " ".join(texts(path)))
        self.assertTrue(stamp.properties(path).get("profe-nakama-forzado"))
        self.assertEqual(self.record()["reported"], [])

    def test_force_needs_the_forced_line_of_that_reason_and_a_reported_document(self):
        path = self.skipped_exam()
        before = path.read_bytes()
        with self.assertRaises(SystemExit):
            ident().change(self.material, only=rel(self.material, path), force=True)       # no forced line
        self.force_line("idcrestown")                                                       # another reason's line
        with self.assertRaises(SystemExit):
            ident().change(self.material, only=rel(self.material, path), force=True)
        self.force_line("idtext")
        with self.assertRaises(SystemExit):
            ident().change(self.material, only=rel(self.material, self.doc("antología")), force=True)   # not reported
        self.assertEqual(path.read_bytes(), before)

    def test_forced_change_through_the_command_line_needs_no_identity_answer(self):
        path = self.skipped_exam()
        self.force_line("idtext")
        code = ident().main(["change", "--material", str(self.material), "--only", rel(self.material, path), "--force"])
        self.assertEqual(code, 0)
        self.assertEqual([p.text for p in Document(str(path)).paragraphs if p.text.strip()][0], LICEO_B)


def deliver_module():
    import deliver
    return deliver


class CheckFindsDocumentsThatDiffer(Job):
    def test_t14_an_undone_document_is_offered_the_change(self):
        write_profile(self.home, JUAN, LICEO_B, CREST_B)
        ident().change(self.material)
        path = self.doc("examen")
        others = {p: p.read_bytes() for p in self.docs if p != path}
        backup.restore(path)                   # the teacher undid this document: it carries Ana again
        found = ident().check(self.material)
        self.assertEqual((found["status"], found["kind"]), ("ask", "diff"))
        self.assertIn(rel(self.material, path), found["question"])
        self.assertEqual(found["options"], ["Sí", "No"])
        self.assertNotIn(rel(self.material, self.doc("planeamiento")), found["question"])
        report = ident().change(self.material, only="documents")
        self.assertEqual(report["changed"], [rel(self.material, path)])
        self.assertIn(JUAN, " ".join(texts(path)))
        for p, data in others.items():
            self.assertEqual(p.read_bytes(), data)
        self.assertEqual(ident().check(self.material)["status"], "ok")

    def test_t14_an_exam_heading_that_is_not_a_school_is_never_taken_for_an_old_school(self):
        write_profile(self.home, JUAN, LICEO_B, CREST_B)
        ident().change(self.material)
        path = self.doc("examen")
        doc = Document(str(path))
        next(p for p in doc.paragraphs if p.text.strip()).insert_paragraph_before(LICEO_A.upper() + " - REVISADO")
        doc.save(path)
        self.assertNotIn(rel(self.material, path), ident()._differing(self.material, self.record(), self.hidden))

    def test_answers_must_be_the_real_values_of_the_question(self):
        write_profile(self.home, JUAN, LICEO_A, CREST_A)
        base = ["--material", str(self.material)]
        self.assertEqual(ident().main(["change", "--only", "school", "--answer", "Otro colegio"] + base), 2)
        self.assertEqual(ident().main(["keep", "--kind", "school", "--answer", "Otro colegio"] + base), 2)
        self.assertEqual(ident().main(["keep", "--kind", "kept", "--answer", "No, dejar «Alguien Más»"] + base), 2)
        self.assertEqual(self.record()["docente"], ANA)
        self.assertEqual(ident().main(["keep", "--kind", "kept", "--answer", f"No, dejar «{ANA}»"] + base), 0)

    def test_t14_a_crest_the_teacher_chose_is_never_offered_for_change(self):
        path = self.doc("examen")
        doc = Document(str(path))
        header.replace_crest(doc.sections[0].header, LICEO_A, CREST_C)
        doc.save(path)
        self.assertEqual(ident().check(self.material)["status"], "ok")

    def test_t14_keeping_the_documents_as_they_are_is_remembered(self):
        write_profile(self.home, JUAN, LICEO_B, CREST_B)
        ident().change(self.material)
        backup.restore(self.doc("examen"))
        self.assertEqual(ident().check(self.material)["kind"], "diff")
        ident().keep(self.material, "documents")
        self.assertEqual(ident().check(self.material)["status"], "ok")


LONG = "Ana María de los Ángeles Mena Mora Solís"      # 40 characters, 4 over the cap of a teacher's name
FORCED_Q = None


def edge(kind, field):
    from test_name_fit import edge as found
    return found(kind, field)


def runs_of(path, kind, field):
    """The sizes (points, None: not set) of the runs that hold the field's name in a delivered document."""
    doc = Document(str(path))
    entry = next(e for e in ident()._fields(doc, kind) if e[0] == field)
    return [r.font.size.pt if r.font.size else None for r in entry[1].runs]


class NamesFitOneLine(Job):
    """D4-D6 and D11: a forced name travels in the record and is honoured; the change routine sets or removes the
    1 pt reduction of a name that crosses it, without changing the text; a plan of the old layout is moved to the new."""

    def test_a_forced_name_is_copied_to_the_record_and_every_document_carries_it(self):
        self.use_job(LONG, LICEO_A, CREST_A, forced=("docente",))
        self.docs = delivered(self.material)
        self.assertEqual(self.record()["forzado"], {"docente": LONG})
        exam = texts(self.doc("examen"))
        self.assertIn(f"Docente: {LONG}", exam)
        self.assertIn(f"Docente: {LONG}", " ".join(texts(self.doc("antología"))))
        self.assertEqual(runs_of(self.doc("examen"), "examen", "docente"), [11.0])

    def test_a_forced_value_written_in_a_spec_never_reaches_a_generator(self):
        # inside a job only the record decides (None when it has none); outside a job a spec's value is ignored
        spec = {"colegio": "x", "docente": "y", "forzado": {"docente": LONG}}
        self.assertIsNone(ident().applied(spec, self.hidden / "drafts" / "a.docx")["forzado"])
        self.assertNotIn("forzado", ident().applied(spec, self.tmp / "afuera.docx"))
        plan = ident().applied({"datos": {"centro": "x", "docente": "y", "forzado": {"docente": LONG}}},
                               self.tmp / "afuera.docx", inner="datos", keys=("centro", "docente", "escudo"))
        self.assertNotIn("forzado", plan["datos"])
        record = self.record()
        record["forzado"] = {"docente": ANA}
        (self.hidden / "identity.json").write_text(json.dumps(record, ensure_ascii=False), encoding="utf-8")
        self.assertEqual(ident().applied(spec, self.hidden / "drafts" / "a.docx")["forzado"], {"docente": ANA})

    def test_previous_behaviour_a_record_of_short_names_has_no_forced_field(self):
        self.assertNotIn("forzado", self.record())

    def test_an_unforced_name_over_its_cap_is_refused_by_start_with_its_question(self):
        import contextlib
        import io
        write_profile(self.home, LONG, LICEO_A, CREST_A)
        (self.hidden / "identity.json").rename(self.hidden / "identity.old")
        with self.assertRaises(SystemExit) as caught, contextlib.redirect_stderr(io.StringIO()):
            ident().start(self.material)
        self.assertIn("se pasa por 4 caracteres del máximo de 36", str(caught.exception))
        self.assertFalse((self.hidden / "identity.json").exists())

    def over_cap_job(self):
        """A job whose record holds a 40-character teacher name that nobody forced (the profile says the same)."""
        self.use_job(LONG, LICEO_A, CREST_A, forced=("docente",))
        self.docs = delivered(self.material)
        record = self.record()
        del record["forzado"]
        ident().write_record(self.hidden, record)
        write_profile(self.home, LONG, LICEO_A, CREST_A)
        return self.hidden / "drafts" / "Examen largo.docx"

    def generator(self, out):
        return run_script("exam_docx.py", self.hidden / "exam.json", out, cwd=self.hidden)

    def change_cli(self):
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()):
            return ident().main(["change", "--material", str(self.material), "--answer", "Sí"])

    def test_idlong_way_out(self):
        # the documented steps through the public commands: refused -> the name verb (shorter name, or forced after the
        # teacher's answer) -> identity.py change copies the profile into the record -> the generator builds
        import way_outs
        out = self.over_cap_job()
        refused = self.generator(out)
        self.assertNotEqual(refused.returncode, 0)
        self.assertIn("se pasa por 4 caracteres del máximo de 36", refused.stderr)
        self.assertEqual(way_outs.of_finding(refused.stderr), "idlong")
        self.assertIn("identity.py change", way_outs.row("idlong")[1])
        # (a) forced: the gated verb writes the profile, `change` copies it into the record
        forced = run_script("name_fit.py", "force", "--field", "docente", "--answer", "Sí, dejarlo así (forzado)",
                            home=self.home)
        self.assertEqual(forced.returncode, 0, forced.stderr)
        self.assertNotEqual(self.generator(out).returncode, 0, "the record still has no forced value")
        self.assertEqual(self.change_cli(), 0)
        self.assertEqual(self.record()["forzado"], {"docente": LONG})
        self.assertEqual(self.generator(out).returncode, 0)
        self.assertIn(f"Docente: {LONG}", texts(out))
        # (b) shorter: the name verb prints the value, the profile takes it, `change` copies it into the record
        out = self.over_cap_job()
        checked = json.loads(run_script("name_fit.py", "check", "--field", "docente", "--value", "Ana Mena Mora",
                                        home=self.home).stdout)
        write_profile(self.home, checked["value"], LICEO_A, CREST_A)
        self.assertEqual(self.change_cli(), 0)
        self.assertEqual(self.record()["docente"], "Ana Mena Mora")
        self.assertEqual(self.generator(out).returncode, 0)
        self.assertIn("Docente: Ana Mena Mora", texts(out))

    def test_a_change_sets_the_reduction_when_a_name_crosses_it_and_removes_it_going_back(self):
        long_name, long_school = edge("examen", "docente"), edge("examen", "colegio")
        text_before = {p: texts(p) for p in self.docs}
        write_profile(self.home, long_name, long_school, CREST_A)
        report = ident().change(self.material)
        exam = self.doc("examen")
        self.assertEqual(report["reported"], [])
        self.assertEqual(runs_of(exam, "examen", "docente"), [11.0])
        self.assertEqual(runs_of(exam, "examen", "colegio"), [13.0])
        self.assertIn(f"Docente: {long_name}", texts(exam))
        self.assertIn(long_school, texts(exam))
        plan_name = edge("planeamiento", "docente")
        write_profile(self.home, plan_name, long_school, CREST_A)
        ident().change(self.material)
        runs = runs_of(self.doc("planeamiento"), "planeamiento", "docente")
        self.assertEqual(runs[-1], 11.0)
        write_profile(self.home, ANA, LICEO_A, CREST_A)
        ident().change(self.material)
        self.assertEqual(runs_of(exam, "examen", "docente"), [None])
        self.assertEqual(runs_of(exam, "examen", "colegio"), [14.0])
        self.assertEqual(runs_of(self.doc("planeamiento"), "planeamiento", "docente")[-1], 12.0)
        self.assertEqual(texts(exam), text_before[exam])

    def test_previous_behaviour_a_short_name_change_sets_no_size(self):
        write_profile(self.home, JUAN, LICEO_B, CREST_B)
        ident().change(self.material)
        self.assertEqual(runs_of(self.doc("examen"), "examen", "docente"), [None])
        self.assertEqual(runs_of(self.doc("examen"), "examen", "colegio"), [14.0])

    def old_layout(self, path):
        """The plan as the earlier versions wrote it: the label and its space in one run, the name right after it."""
        doc = Document(str(path))
        entry = next(e for e in ident()._fields(doc, "planeamiento") if e[0] == "docente")
        p = entry[1]
        label, br = p.runs[0], p.runs[1]
        label.text = "Nombre de la persona docente: "
        br._r.getparent().remove(br._r)
        doc.save(path)
        ownership.write_record(path, set(ownership.units(path)))

    def test_an_old_layout_plan_is_moved_to_the_new_layout_on_a_change(self):
        plan = self.doc("planeamiento")
        before = ownership.read_record(plan)
        self.old_layout(plan)
        self.assertIn("Nombre de la persona docente: " + ANA, texts(plan))
        self.assertEqual(ownership.read_record(plan), before, "a break counts as a space: the same unit")
        write_profile(self.home, JUAN, LICEO_B, CREST_B)
        report = ident().change(self.material)
        self.assertIn(rel(self.material, plan), report["changed"])
        runs = Document(str(plan)).tables[0].cell(2, 0).paragraphs[0].runs
        self.assertEqual([r.text for r in runs], ["Nombre de la persona docente:", "\n", JUAN])
        self.assertTrue(runs[0].bold)
        self.assertIn(ownership.digest(f"Nombre de la persona docente: {JUAN}"), ownership.read_record(plan))

    def test_adopt_reads_the_name_from_both_plan_layouts(self):
        plan = self.doc("planeamiento")
        self.assertEqual(ident().document_identity(plan, "planeamiento")["docente"], ANA)
        self.old_layout(plan)
        self.assertEqual(ident().document_identity(plan, "planeamiento")["docente"], ANA)
        docentes, colegios, pairs, _ = ident().read_documents(self.material)
        self.assertEqual(docentes, [ANA])


if __name__ == "__main__":
    unittest.main()
