"""The identity of each material (grupo 9, part 1): who a material was made for, kept in its hidden folder and carried by
«Nakama.txt», and what the plugin asks when another computer's profile differs.

Tests T1, T2, T3, T4, T5, T6, T8 and T16 of odd/tasks/grupo9.md. Documents are real ones, built by the generators
(test_identity_support.py).

Run: PROFE_NAKAMA_NO_REPORTS=1 <the plugin's Python> -m unittest discover -s tests
"""
import hashlib
import json
import os
import shutil
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_identity_support import (ANA, JUAN, LICEO_A, LICEO_B, PAVAS, JobSandbox, Sandbox, delivered,  # noqa: E402
                                   make_png, scratch, write_profile)
from test_preferences_consent import answered, said, typed  # noqa: E402

import guard_plugin  # noqa: E402
import header  # noqa: E402
import nakama  # noqa: E402
import topic  # noqa: E402

LAUNCHER = '. "${CLAUDE_PLUGIN_ROOT}/scripts/launcher/pn.cmd" "${CLAUDE_PLUGIN_DATA}"'


def ident():
    import identity
    return identity


class Fixtures(Sandbox, unittest.TestCase):
    def setUp(self):
        self.make_sandbox()
        self.started()
        self.crest_a = make_png(self.tmp / "crest-a.png", (180, 20, 20))
        self.crest_b = make_png(self.tmp / "crest-b.png", (20, 20, 180))

    def record(self):
        return json.loads((self.hidden / "identity.json").read_text(encoding="utf-8"))


class KumaKeepsIt(Fixtures):
    def test_t1_clean_safe_keeps_the_identity_files(self):
        import catalog
        import cleanup
        write_profile(self.home, ANA, LICEO_A, self.crest_a)
        ident().start(self.material)
        self.assertTrue((self.hidden / "identity.json").is_file() and (self.hidden / "identity-crest.png").is_file())
        self.assertEqual(catalog.extras(self.material, self.hidden), [])
        cleanup.clean_safe(self.hidden)
        self.assertTrue((self.hidden / "identity.json").is_file(), "kuma took the identity record")
        self.assertTrue((self.hidden / "identity-crest.png").is_file(), "kuma took the crest copy")

    def test_t1_previous_behaviour_an_unknown_file_is_still_an_extra(self):
        import catalog
        (self.hidden / "otra-cosa.json").write_text("{}", encoding="utf-8")
        self.assertEqual(len(catalog.extras(self.material, self.hidden)), 1)


class RecordValues(Fixtures):
    def test_t2_pavas_is_written_as_pavas_and_no_copy_of_the_crest(self):
        write_profile(self.home, ANA, PAVAS, self.crest_a)
        ident().start(self.material)
        rec = self.record()
        self.assertEqual((rec["docente"], rec["colegio"], rec["escudo"]), (ANA, PAVAS, "pavas"))
        self.assertFalse((self.hidden / "identity-crest.png").exists())

    def test_t2_no_crest_is_null(self):
        write_profile(self.home, ANA, LICEO_A, None)
        ident().start(self.material)
        self.assertIsNone(self.record()["escudo"])

    def test_t2_a_crest_is_copied_as_a_png_at_the_header_size(self):
        from PIL import Image
        big = make_png(self.tmp / "big.jpg", (10, 120, 10), size=(2000, 1000))
        write_profile(self.home, ANA, LICEO_A, big)
        ident().start(self.material)
        rec = self.record()
        self.assertEqual(rec["escudo"], "identity-crest.png")
        data = (self.hidden / "identity-crest.png").read_bytes()
        self.assertEqual(rec["escudo_sha256"], hashlib.sha256(data).hexdigest())
        with Image.open(self.hidden / "identity-crest.png") as im:
            self.assertEqual(im.format, "PNG")
            self.assertLessEqual(max(im.size), 450)
            self.assertAlmostEqual(im.size[0] / im.size[1], 2.0, delta=0.05)

    def test_t2_an_emf_crest_is_refused_with_its_way_out(self):
        emf = self.tmp / "escudo.emf"
        emf.write_bytes(b"\x01\x00\x00\x00" + b"0" * 200)
        write_profile(self.home, ANA, LICEO_A, emf)
        with self.assertRaises(SystemExit) as stop:
            ident().start(self.material)
        self.assertIn("PNG", str(stop.exception))
        self.assertFalse((self.hidden / "identity.json").exists())

    def test_idcrest_way_out(self):
        # the way out: the crest as a PNG or JPG image, saved again in the profile
        emf = self.tmp / "escudo.emf"
        emf.write_bytes(b"\x01\x00\x00\x00" + b"0" * 200)
        write_profile(self.home, ANA, LICEO_A, emf)
        with self.assertRaises(SystemExit):
            ident().start(self.material)
        write_profile(self.home, ANA, LICEO_A, self.crest_a)
        ident().start(self.material)
        self.assertEqual(self.record()["escudo"], "identity-crest.png")

    def test_t2_the_record_never_holds_the_other_persons_name_only_a_hash(self):
        write_profile(self.home, ANA, LICEO_A, None)
        ident().start(self.material)
        write_profile(self.home, JUAN, LICEO_A, None)
        ident().keep(self.material, "kept")
        text = (self.hidden / "identity.json").read_text(encoding="utf-8")
        self.assertNotIn(JUAN, text)
        self.assertNotIn("Mora", text)
        answers = self.record()["answers"]
        self.assertEqual(len(answers), 1)
        self.assertEqual(answers[0]["profile"], ident().profile_hash(ident().read_profile()))


class Sameness(unittest.TestCase):
    def test_t3_same_school(self):
        i = ident()
        self.assertTrue(i.same_school(PAVAS, "CTP de Pavas"))
        self.assertTrue(i.same_school("Colegio Tecnico Profesional de Pavas", "C.T.P. Pavas"))
        self.assertTrue(i.same_school(LICEO_A, "  LICEO académico de prueba  a "))
        self.assertFalse(i.same_school(LICEO_A, LICEO_B))
        self.assertFalse(i.same_school(LICEO_A, PAVAS))

    def test_t4_same_person_is_equal_names_without_accents_case_or_spaces(self):
        i = ident()
        self.assertTrue(i.same_person(ANA, "ANA PEREZ  SOLIS"))
        self.assertFalse(i.same_person(ANA, "Ana Pérez"))      # no fuzzy matching
        self.assertFalse(i.same_person(ANA, JUAN))


class Decision(Fixtures):
    def setUp(self):
        super().setUp()
        write_profile(self.home, ANA, LICEO_A, None)
        ident().start(self.material)
        self.rec = self.record()

    def case(self, docente=ANA, colegio=LICEO_A, crest=None):
        write_profile(self.home, docente, colegio, crest)
        return ident().decide(ident().read_profile(), self.record())

    def test_t4_the_matrix(self):
        self.assertEqual(self.case(), "ok")
        self.assertEqual(self.case("ana PEREZ solis"), "ok")
        self.assertEqual(self.case(colegio=LICEO_B), "school")
        self.assertEqual(self.case(crest=self.crest_a), "crest")
        self.assertEqual(self.case(JUAN), "other")
        self.assertEqual(self.case("Ana Pérez"), "other")
        self.assertEqual(self.case(JUAN, LICEO_B), "other")

    def test_t4_another_person_gets_the_three_option_question_with_both_names(self):
        write_profile(self.home, JUAN, LICEO_A, None)
        found = ident().check(self.material)
        self.assertEqual(found["status"], "ask")
        self.assertEqual(found["kind"], "other")
        self.assertIn(f"«{ANA}»", found["question"])
        self.assertIn(f"«{JUAN}»", found["question"])
        self.assertEqual(found["options"], ["Sí, cambiarlos por los míos", f"No, dejar «{ANA}»", "Soy la misma persona"])

    def test_t4_the_same_person_with_another_school_asks_which_school(self):
        write_profile(self.home, ANA, LICEO_B, None)
        found = ident().check(self.material)
        self.assertEqual(found["kind"], "school")
        self.assertEqual(found["question"], f"Este material se hizo para {LICEO_A} y su perfil dice {LICEO_B}. "
                                            "¿Con cuál colegio sigue este material?")
        self.assertEqual(found["options"], [LICEO_A, LICEO_B])

    def test_t4_another_crest_of_the_same_school_asks_which_crest(self):
        write_profile(self.home, ANA, LICEO_A, self.crest_b)
        found = ident().check(self.material)
        self.assertEqual(found["kind"], "crest")
        self.assertEqual(found["question"], "El escudo de este material es distinto al de su perfil. ¿Cuál deja?")
        self.assertEqual(found["options"], ["El del material", "El de mi perfil"])

    def test_t4_a_missing_profile_asks_who_the_teacher_is(self):
        os.environ["PROFE_NAKAMA_HOME"] = str(self.tmp / "other-computer")
        # the same material, restored on a computer with no profile: its identity comes from the record
        info = nakama.restore(self.material)
        self.assertIn(info["status"], ("restored", "kept"))
        found = ident().check(self.material)
        self.assertEqual((found["status"], found["kind"]), ("ask", "profile"))
        self.assertEqual(found["question"], f"¿Usted es {ANA} de {LICEO_A}?")
        self.assertEqual(found["options"], ["Sí", "No"])


class ProfileTrouble(Fixtures):
    def setUp(self):
        super().setUp()
        write_profile(self.home, ANA, LICEO_A, self.crest_a)
        ident().start(self.material)

    def test_t5_a_corrupt_profile_or_one_without_school_counts_as_no_profile(self):
        path = self.home / "preferences" / "profile.json"
        for text in ("{ no es json", json.dumps({"docente": ANA}), json.dumps({"docente": "", "colegio": LICEO_A}),
                     json.dumps(["x"]), ""):
            path.write_text(text, encoding="utf-8")
            with self.subTest(text=text):
                self.assertIsNone(ident().read_profile())
                self.assertEqual(ident().check(self.material)["kind"], "profile")

    def test_t5_yes_installs_the_profile_from_the_record_and_avisar_fallos_is_still_asked(self):
        path = self.home / "preferences" / "profile.json"
        path.write_text("{ roto", encoding="utf-8")
        ident().install(self.material)
        profile = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual((profile["docente"], profile["colegio"]), (ANA, LICEO_A))
        self.assertNotIn("avisar_fallos", profile)          # luffy step 3a asks it, as for any new profile
        crest = Path(profile["escudo"]).expanduser()
        self.assertEqual(crest.read_bytes(), (self.hidden / "identity-crest.png").read_bytes())
        self.assertEqual(ident().check(self.material)["status"], "ok")


class AnswersAreRemembered(Fixtures):
    def setUp(self):
        super().setUp()
        write_profile(self.home, ANA, LICEO_A, None)
        ident().start(self.material)

    def test_t16_the_sequence_after_no(self):
        write_profile(self.home, JUAN, LICEO_A, None)
        self.assertEqual(ident().check(self.material)["kind"], "other")
        ident().keep(self.material, "kept")
        self.assertEqual(ident().check(self.material)["status"], "ok")      # not asked again
        self.assertEqual(self.record()["docente"], ANA)                      # the material stays as it was
        write_profile(self.home, JUAN, LICEO_B, None)                         # the profile changed: asked again
        self.assertEqual(ident().check(self.material)["kind"], "other")

    def test_t16_i_am_the_same_person_keeps_the_material_and_is_remembered(self):
        write_profile(self.home, "Ana P. Solís", LICEO_A, None)
        self.assertEqual(ident().check(self.material)["kind"], "other")
        ident().keep(self.material, "same")
        self.assertEqual(ident().check(self.material)["status"], "ok")
        self.assertEqual(self.record()["docente"], ANA)

    def test_t16_changing_runs_the_routine_and_the_record_takes_the_profile(self):
        write_profile(self.home, JUAN, LICEO_B, None)
        ident().change(self.material)
        rec = self.record()
        self.assertEqual((rec["docente"], rec["colegio"]), (JUAN, LICEO_B))
        self.assertEqual(ident().check(self.material)["status"], "ok")

    def test_t16_a_material_without_a_record_and_without_documents_asks_nothing_and_starts_from_the_profile(self):
        folder = self.tmp / "Otro"
        folder.mkdir()
        info = topic.start(folder, "Otro tema")
        self.assertEqual(ident().check(folder)["status"], "no-record")
        hidden = Path(info["hidden"])
        # adopt never decides alone: with no documents it writes nothing and says there is no record (luffy runs the
        # gated start with the teacher's answer)
        self.assertEqual(ident().adopt(folder)["status"], "no-record")
        self.assertFalse((hidden / "identity.json").exists())
        ident().start(folder)
        self.assertEqual(json.loads((hidden / "identity.json").read_text(encoding="utf-8"))["docente"], ANA)


class TravelToAnotherComputer(JobSandbox, unittest.TestCase):
    def test_t16_with_the_profile_of_the_same_person_nothing_is_asked(self):
        self.use_job(ANA, LICEO_A)
        other = self.new_computer("home-2")
        write_profile(other, ANA, LICEO_A, None)
        self.assertEqual(nakama.restore(self.material)["status"], "restored")
        found = ident().check(self.material)
        self.assertEqual(found["status"], "ok")
        self.assertEqual(json.loads((nakama.hidden_of(self.material) / "identity.json").read_text(encoding="utf-8"))
                         ["docente"], ANA)

    def test_t16_without_a_profile_the_teacher_is_asked_who_they_are(self):
        self.use_job(ANA, LICEO_A)
        self.new_computer("home-3")
        nakama.restore(self.material)
        found = ident().check(self.material)
        self.assertEqual((found["kind"], found["question"]), ("profile", f"¿Usted es {ANA} de {LICEO_A}?"))

    def test_t16_with_another_persons_profile_the_three_options_are_offered(self):
        self.use_job(ANA, LICEO_A)
        other = self.new_computer("home-4")
        write_profile(other, JUAN, LICEO_B, None)
        nakama.restore(self.material)
        found = ident().check(self.material)
        self.assertEqual(found["kind"], "other")


class OldJobs(JobSandbox, unittest.TestCase):
    """A job of an earlier version has no record: it is read from the delivered documents."""

    def test_t6_the_identity_is_read_from_the_documents(self):
        self.use_job(ANA, LICEO_A, None, record=False)
        self.assertFalse((self.hidden / "identity.json").exists())
        found = ident().check(self.material)
        self.assertEqual(found["status"], "no-record")
        self.assertTrue(found["documents"])
        ident().adopt(self.material)
        rec = json.loads((self.hidden / "identity.json").read_text(encoding="utf-8"))
        self.assertEqual((rec["docente"], rec["colegio"]), (ANA, LICEO_A))
        self.assertIsNone(rec["escudo"])

    def test_t6_the_crest_of_the_documents_is_kept(self):
        folder, cleanup = scratch(self)
        self.addCleanup(cleanup)
        crest = make_png(folder / "escudo.png", (0, 90, 0))
        self.use_job(ANA, LICEO_A, crest, record=False)
        ident().adopt(self.material)
        rec = json.loads((self.hidden / "identity.json").read_text(encoding="utf-8"))
        self.assertEqual(rec["escudo"], "identity-crest.png")
        data = (self.hidden / "identity-crest.png").read_bytes()
        self.assertEqual(rec["escudo_sha256"], hashlib.sha256(data).hexdigest())

    def test_t6_documents_that_disagree_give_one_fixed_question(self):
        from docx import Document
        self.use_job(ANA, LICEO_A, None, record=False)
        exam = next(p for p in delivered(self.material) if p.parent.name == "examen")
        doc = Document(str(exam))
        for cell_par in (p for t in doc.tables[:1] for c in t._cells for p in c.paragraphs):
            for run in cell_par.runs:
                run.text = run.text.replace(ANA, JUAN)
        doc.save(exam)
        found = ident().check(self.material)
        self.assertEqual((found["status"], found["kind"]), ("ask", "old"))
        self.assertIn(f"{ANA} — {LICEO_A}", found["question"])
        self.assertIn(f"{JUAN} — {LICEO_A}", found["question"])
        self.assertEqual(sorted(found["options"]), sorted([f"{ANA} — {LICEO_A}", f"{JUAN} — {LICEO_A}"]))
        ident().adopt(self.material, choose=f"{JUAN} — {LICEO_A}")
        rec = json.loads((self.hidden / "identity.json").read_text(encoding="utf-8"))
        self.assertEqual(rec["docente"], JUAN)


# ----------------------------------------------------------------------------------------------------- the guard
class GuardAdoptsOnlyWhatAgrees(JobSandbox, unittest.TestCase):
    def setUp(self):
        self.use_job(ANA, LICEO_A, None, record=False)
        patcher = mock.patch.object(guard_plugin, "REPO", Path("/nonexistent-repo"))
        patcher.start()
        self.addCleanup(patcher.stop)

    def denied(self):
        command = f'{LAUNCHER} identity.py adopt --material "{self.material}"'
        out = guard_plugin.decision({"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(self.material)})
        return out is not None and out["hookSpecificOutput"]["permissionDecision"] == "deny"

    def test_t8_documents_that_agree_are_adopted_without_a_question(self):
        self.assertFalse(self.denied())

    def test_t8_documents_that_disagree_are_never_adopted_without_the_teachers_choice(self):
        from docx import Document
        exam = next(p for p in delivered(self.material) if p.parent.name == "examen")
        doc = Document(str(exam))
        for p in (p for t in doc.tables[:1] for c in t._cells for p in c.paragraphs):
            for run in p.runs:
                run.text = run.text.replace(ANA, JUAN)
        doc.save(exam)
        self.assertTrue(self.denied())


class GuardAsksTheTeacher(Fixtures):
    """T8: identity.py's verbs that decide a material's identity run only with the teacher's answer to their fixed
    question, given in the main conversation, once."""

    def setUp(self):
        super().setUp()
        self.not_the_repo()
        write_profile(self.home, ANA, LICEO_A, None)
        ident().start(self.material)

    def not_the_repo(self):
        patcher = mock.patch.object(guard_plugin, "REPO", Path("/nonexistent-repo"))   # the guard leaves the repository alone
        patcher.start()
        self.addCleanup(patcher.stop)

    def transcript(self, *entries):
        path = self.tmp / "session.jsonl"
        path.write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in entries), encoding="utf-8")
        return str(path)

    def call(self, transcript, verb, answer, extra="", agent=None):
        command = f'{LAUNCHER} identity.py {verb} --material "{self.material}" --answer "{answer}"{extra}'
        data = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(self.material),
                "transcript_path": transcript}
        if agent:
            data.update(agent_id="a1", agent_type=agent)
        out = guard_plugin.decision(data)
        return out is not None and out["hookSpecificOutput"]["permissionDecision"] == "deny"

    def other_question(self):
        return (f"Este material tiene el nombre y el escudo de «{ANA}», y su perfil dice «{JUAN}». "
                "¿Los cambia por los suyos en todos los documentos?")

    def test_t8_the_answer_to_the_fixed_question_allows_the_verb(self):
        t = self.transcript(said("pregunto"), answered(self.other_question(), "Sí, cambiarlos por los míos"))
        self.assertFalse(self.call(t, "change", "Sí, cambiarlos por los míos"))
        t = self.transcript(said("pregunto"), answered(self.other_question(), f"No, dejar «{ANA}»"))
        self.assertFalse(self.call(t, "keep", f"No, dejar «{ANA}»"))
        t = self.transcript(answered("¿Lo cambio en todos los documentos del material?", "Sí"))
        self.assertFalse(self.call(t, "change", "Sí"))
        t = self.transcript(answered(f"¿Usted es {ANA} de {LICEO_A}?", "Sí"))
        self.assertFalse(self.call(t, "install", "Sí"))
        t = self.transcript(answered(f"Los documentos van a llevar el nombre «{ANA}» y el colegio «{LICEO_A}». "
                                     "¿Están bien?", "Sí"))
        self.assertFalse(self.call(t, "start", "Sí"))

    def test_t8_without_the_answer_every_verb_is_refused(self):
        q = self.other_question()
        cases = {"no transcript": str(self.tmp / "nada.jsonl"),
                 "only typed": self.transcript(typed("Sí, cambiarlos por los míos")),
                 "another question": self.transcript(answered("¿Continuamos?", "Sí, cambiarlos por los míos")),
                 "another answer": self.transcript(answered(q, f"No, dejar «{ANA}»")),
                 "the AI wrote it": self.transcript(said(json.dumps(answered(q, "Sí, cambiarlos por los míos")))),
                 "an older answer": self.transcript(answered(q, "Sí, cambiarlos por los míos"),
                                                    answered("¿Comenzamos con el examen?", "Sí, comenzar")),
                 "teacher typed after": self.transcript(answered(q, "Sí, cambiarlos por los míos"), typed("espere"))}
        for label, t in cases.items():
            with self.subTest(case=label):
                self.assertTrue(self.call(t, "change", "Sí, cambiarlos por los míos"))

    def test_t8_a_question_that_is_not_the_fixed_text_never_counts(self):
        t = self.transcript(answered(f"Este material es de {ANA}. ¿Cambio todo?", "Sí, cambiarlos por los míos"))
        self.assertTrue(self.call(t, "change", "Sí, cambiarlos por los míos"))

    def test_t8_the_answer_must_belong_to_the_verb(self):
        # «No, dejar» can never run the change; «Sí, cambiarlos» can never run keep
        t = self.transcript(answered(self.other_question(), f"No, dejar «{ANA}»"))
        self.assertTrue(self.call(t, "change", f"No, dejar «{ANA}»"))
        t = self.transcript(answered(self.other_question(), "Sí, cambiarlos por los míos"))
        self.assertTrue(self.call(t, "keep", "Sí, cambiarlos por los míos"))

    def test_t8_a_crew_member_never_runs_them(self):
        t = self.transcript(answered(self.other_question(), "Sí, cambiarlos por los míos"))
        self.assertTrue(self.call(t, "change", "Sí, cambiarlos por los míos", agent="profe-nakama:zoro"))

    def test_t8_one_answer_runs_one_call(self):
        t = self.transcript(answered(self.other_question(), "Sí, cambiarlos por los míos"),
                            {"type": "assistant", "message": {"role": "assistant", "content": [
                                {"type": "tool_use", "id": "x1", "input": {
                                    "command": f"{LAUNCHER} identity.py change --material m --answer y"}}]}})
        self.assertTrue(self.call(t, "change", "Sí, cambiarlos por los míos"))

    def test_t8_the_school_and_crest_questions_bind_their_scope(self):
        school_q = (f"Este material se hizo para {LICEO_A} y su perfil dice {LICEO_B}. "
                    "¿Con cuál colegio sigue este material?")
        t = self.transcript(answered(school_q, LICEO_B))
        self.assertFalse(self.call(t, "change", LICEO_B, " --only school"))
        self.assertTrue(self.call(t, "change", LICEO_B), "a school answer can only change the school")
        self.assertTrue(self.call(t, "change", LICEO_B, " --only crest"))
        self.assertFalse(self.call(self.transcript(answered(school_q, LICEO_A)), "keep", LICEO_A))
        self.assertTrue(self.call(self.transcript(answered(school_q, "Otro colegio")), "change", "Otro colegio",
                                  " --only school"))

    def test_t8_adopt_without_documents_and_without_a_choice_is_refused(self):
        command = f'{LAUNCHER} identity.py adopt --material "{self.material}"'
        data = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(self.material)}
        out = guard_plugin.decision(data)
        self.assertIsNotNone(out)
        self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "deny")

    def test_t8_the_record_cannot_be_written_with_write_or_edit(self):
        for name in ("identity.json", "identity-crest.png"):
            for tool, tool_input in (("Write", {"file_path": str(self.hidden / name), "content": "x"}),
                                     ("Edit", {"file_path": str(self.hidden / name), "old_string": "a",
                                               "new_string": "b"})):
                with self.subTest(name=name, tool=tool):
                    out = guard_plugin.decision({"tool_name": tool, "tool_input": tool_input, "cwd": str(self.material)})
                    self.assertIsNotNone(out)
                    self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "deny")
                    self.assertIn("identity.py", json.dumps(out, ensure_ascii=False))

    REMINDERS = {
        "texto": ("Le recuerdo que el examen «examen/Examen U.docx» todavía tiene el colegio «Liceo Viejo», mientras que "
                  "el resto del material ya dice «Liceo Nuevo». No puedo cambiarlo porque en ese lugar hay un texto "
                  "escrito a mano, y profe-nakama nunca borra lo que escribe una persona. ¿Desea corregir ese renglón "
                  "en Word?"),
        "crest": ("Le recuerdo que «examen/Examen U.docx» tiene un escudo distinto al del resto del material. No puedo "
                  "cambiarlo porque ese escudo se colocó a mano, y profe-nakama nunca borra lo que coloca una persona. "
                  "¿Desea cambiarlo en Word?"),
        "no cabe": ("Le recuerdo que «examen/Examen U.docx» todavía dice «Liceo Viejo», mientras que el resto del "
                    "material ya dice «Liceo Nuevo». No puedo cambiarlo porque ese documento se hizo con una versión "
                    "anterior de profe-nakama y hoy no pasa sus controles. ¿Desea que lo revisemos para ponerlo al día?")}

    def test_t8_dismissing_a_report_needs_the_answer_for_that_document(self):
        extra = ' --document "examen/Examen U.docx"'
        for reason, q in self.REMINDERS.items():
            with self.subTest(reason=reason):
                t = self.transcript(answered(q, "No, así está bien"))
                self.assertFalse(self.call(t, "dismiss", "No, así está bien", extra))
                self.assertTrue(self.call(t, "dismiss", "No, así está bien", ' --document "otro/Otro.docx"'))
                for other in ("Sí, lo corrijo ahora", "Sí, pero más adelante"):
                    self.assertTrue(self.call(self.transcript(answered(q, other)), "dismiss", other, extra))
                self.assertTrue(self.call(self.transcript(typed("No, así está bien")), "dismiss", "No, así está bien", extra))
                self.assertTrue(self.call(self.transcript(answered("¿Continuamos?", "No, así está bien")), "dismiss",
                                          "No, así está bien", extra))
                self.assertTrue(self.call(t, "dismiss", "No, así está bien", extra, agent="profe-nakama:zoro"))

    # -- changing a reported document anyway: only after the forcing answer, with its saved line
    FORCE_Q = ("Lo que pide va contra una regla de profe-nakama: no cambiar lo que escribió una persona. Puedo hacerlo "
               "forzando el plugin, pero en examen profe-nakama deja de responder por esa parte (control «{control}») y "
               "no podemos garantizar que funcione bien. ¿Desea forzarlo?")

    def forced_setup(self, reason="texto", control="idtext", saved=True):
        import preferences
        folder = self.material / "examen"
        folder.mkdir(exist_ok=True)
        (folder / "Examen U.docx").write_bytes(b"PK")
        record = ident().read_record(self.hidden)
        record["reported"] = [{"path": "examen/Examen U.docx", "reason": reason, "date": "2026-12-10"}]
        ident().write_record(self.hidden, record)
        if saved:
            out = preferences.force(preferences.FORCE_THIS, [("examen", control)], "quiero que lo cambies vos", self.material)
            self.assertIsInstance(out, list, out)

    def force_call(self, transcript, agent=None, only="examen/Examen U.docx"):
        command = f'{LAUNCHER} identity.py change --material "{self.material}" --only "{only}" --force'
        data = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(self.material),
                "transcript_path": transcript}
        if agent:
            data.update(agent_id="a1", agent_type=agent)
        out = guard_plugin.decision(data)
        return out is not None and out["hookSpecificOutput"]["permissionDecision"] == "deny"

    def test_t8_force_needs_the_forcing_answer_and_its_saved_line(self):
        self.forced_setup()
        yes = answered(self.FORCE_Q.format(control="idtext"), "Sí, forzar solo en el material de esta carpeta")
        self.assertFalse(self.force_call(self.transcript(yes)))
        self.assertTrue(self.force_call(self.transcript(said("lo cambio"))), "no answer at all")
        no = answered(self.FORCE_Q.format(control="idtext"), "No, mantener la regla")
        self.assertTrue(self.force_call(self.transcript(no)))
        other = answered("¿Continuamos?", "Sí, forzar solo en el material de esta carpeta")
        self.assertTrue(self.force_call(self.transcript(other)))
        wrong = answered(self.FORCE_Q.format(control="idfit"), "Sí, forzar solo en el material de esta carpeta")
        self.assertTrue(self.force_call(self.transcript(wrong)), "the answer names another control")
        self.assertTrue(self.force_call(self.transcript(yes), agent="profe-nakama:zoro"))
        self.assertTrue(self.force_call(self.transcript(yes), only="examen/Otro.docx"), "not a reported document")

    def test_t8_force_in_an_unlinked_folder_is_denied_not_a_crash(self):
        self.forced_setup()
        loose = self.material.parent / "carpeta suelta"
        loose.mkdir(exist_ok=True)
        self.material = loose
        yes = answered(self.FORCE_Q.format(control="idtext"), "Sí, forzar solo en el material de esta carpeta")
        self.assertTrue(self.force_call(self.transcript(yes)))

    def test_t8_force_without_the_saved_line_is_refused_even_after_the_answer(self):
        self.forced_setup(saved=False)
        yes = answered(self.FORCE_Q.format(control="idtext"), "Sí, forzar solo en el material de esta carpeta")
        self.assertTrue(self.force_call(self.transcript(yes)))

    def test_t8_the_forced_line_must_be_the_one_of_the_reason(self):
        self.forced_setup(reason="crest", control="idtext")      # the line is for texto, the document is a crest case
        yes = answered(self.FORCE_Q.format(control="idcrestown"), "Sí, forzar solo en el material de esta carpeta")
        self.assertTrue(self.force_call(self.transcript(yes)))

    def test_t8_the_read_only_verbs_need_no_answer(self):
        for verb in ("check", "retry"):
            command = f'{LAUNCHER} identity.py {verb} --material "{self.material}"'
            data = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(self.material)}
            self.assertIsNone(guard_plugin.decision(data), verb)

    # -- a name over its cap is forced only after the answer to the forced question (name_fit.py force)
    def name_call(self, transcript, answer="Sí, dejarlo así (forzado)", agent=None, verb="force", extra=""):
        command = f'{LAUNCHER} name_fit.py {verb} --field docente --answer "{answer}"{extra}'
        data = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(self.material),
                "transcript_path": transcript}
        if agent:
            data.update(agent_id="a1", agent_type=agent)
        out = guard_plugin.decision(data)
        return out is not None and out["hookSpecificOutput"]["permissionDecision"] == "deny"

    def test_name_force_needs_the_forced_answer_given_in_the_main_conversation_once(self):
        import name_fit
        yes = answered(name_fit.Q_FORCE, name_fit.ANS_FORCE)
        self.assertFalse(self.name_call(self.transcript(yes)))
        self.assertTrue(self.name_call(self.transcript(said("lo dejo así"))), "no answer at all")
        self.assertTrue(self.name_call(self.transcript(typed("Sí, dejarlo así (forzado)"))), "typed, not a button")
        self.assertTrue(self.name_call(self.transcript(answered(name_fit.Q_FORCE, name_fit.ANS_SHORTER)),
                                       answer=name_fit.ANS_SHORTER), "the other option never forces")
        self.assertTrue(self.name_call(self.transcript(answered("¿Continuamos?", name_fit.ANS_FORCE))))
        self.assertTrue(self.name_call(self.transcript(yes), agent="profe-nakama:zoro"))
        self.assertTrue(self.name_call(self.transcript(yes, typed("espere"))))
        self.assertTrue(self.name_call(self.transcript(
            yes, {"type": "assistant", "message": {"role": "assistant", "content": [
                {"type": "tool_use", "id": "x1", "input": {"command": f"{LAUNCHER} name_fit.py force --field docente "
                                                                      "--answer y"}}]}})), "one answer, one call")

    def test_name_check_is_read_only_and_needs_no_answer(self):
        command = f'{LAUNCHER} name_fit.py check --field docente --value "Ana Mena"'
        data = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(self.material)}
        self.assertIsNone(guard_plugin.decision(data))

    # -- the forced name is set only by name_fit.py force: no Write, Edit or shell write may change the profile's «forzado»
    def profile_tool(self, tool, tool_input, agent=None):
        data = {"tool_name": tool, "tool_input": tool_input, "cwd": str(self.material)}
        if agent:
            data.update(agent_id="a1", agent_type=agent)
        out = guard_plugin.decision(data)
        return out is not None and out["hookSpecificOutput"]["permissionDecision"] == "deny"

    def profile_json(self, **more):
        path = self.home / "preferences" / "profile.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        data.update(more)
        return str(path), data

    def test_a_write_or_an_edit_that_adds_a_forced_name_is_denied(self):
        path, data = self.profile_json(forzado={"docente": "X" * 50})
        content = json.dumps(data, ensure_ascii=False)
        self.assertTrue(self.profile_tool("Write", {"file_path": path, "content": content}))
        self.assertTrue(self.profile_tool("Write", {"file_path": path, "content": content}, agent="profe-nakama:zoro"))
        old = Path(path).read_text(encoding="utf-8")
        self.assertTrue(self.profile_tool("Edit", {"file_path": path, "old_string": '"escudo"',
                                                   "new_string": '"forzado": {"docente": "x"}, "escudo"'}))
        self.assertIn('"escudo"', old)

    def test_a_write_that_keeps_the_forced_name_on_disk_and_changes_another_field_is_allowed(self):
        path, data = self.profile_json(forzado={"docente": ANA})
        Path(path).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")   # what name_fit.py force left
        data["colegio"] = "Liceo Nuevo"
        self.assertFalse(self.profile_tool("Write", {"file_path": path, "content": json.dumps(data, ensure_ascii=False)}))
        data["forzado"] = {"docente": "Otro nombre"}
        self.assertTrue(self.profile_tool("Write", {"file_path": path, "content": json.dumps(data, ensure_ascii=False)}))

    def test_a_write_or_an_edit_that_drops_a_stale_forced_name_is_allowed(self):
        path, data = self.profile_json(forzado={"docente": ANA, "colegio": "C" * 80})
        Path(path).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")   # what name_fit.py force left
        data["docente"] = "Ana Mena"
        data["forzado"] = {"colegio": "C" * 80}
        self.assertFalse(self.profile_tool("Write", {"file_path": path, "content": json.dumps(data, ensure_ascii=False)}),
                         "dropping one forced name, after shortening it, is allowed")
        del data["forzado"]
        self.assertFalse(self.profile_tool("Write", {"file_path": path, "content": json.dumps(data, ensure_ascii=False)}),
                         "dropping every forced name is allowed")
        data["forzado"] = {"colegio": "C" * 80, "docente": "Ana Mena"}
        self.assertTrue(self.profile_tool("Write", {"file_path": path, "content": json.dumps(data, ensure_ascii=False)}),
                        "changing a forced name is still denied")

    def test_an_edit_that_drops_a_stale_forced_name_is_allowed(self):
        path, data = self.profile_json(forzado={"docente": ANA})
        Path(path).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        self.assertFalse(self.profile_tool("Edit", {"file_path": path, "old_string": f'"forzado": {{"docente": "{ANA}"}}',
                                                    "new_string": '"forzado": {}'}))

    def test_a_malformed_forced_value_on_disk_counts_as_none_and_adding_one_is_refused_with_its_reason(self):
        path, data = self.profile_json(forzado=["docente"])
        Path(path).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        data["forzado"] = {"docente": "X" * 50}
        why = guard_plugin._profile_forced_refusal({"file_path": path, "content": json.dumps(data, ensure_ascii=False)},
                                                   Path(path))
        self.assertIn("forzado", why or "")
        data["forzado"] = {}
        self.assertIsNone(guard_plugin._profile_forced_refusal(
            {"file_path": path, "content": json.dumps(data, ensure_ascii=False)}, Path(path)))

    def test_previous_behaviour_the_profile_is_still_written_without_a_forced_name(self):
        path, data = self.profile_json()
        data["colegio"] = "Liceo Nuevo"
        self.assertFalse(self.profile_tool("Write", {"file_path": path, "content": json.dumps(data, ensure_ascii=False)}))

    def test_a_shell_write_that_touches_the_forced_name_is_denied(self):
        path, data = self.profile_json(forzado={"docente": "X" * 50})
        text = json.dumps(data, ensure_ascii=False)
        self.assertTrue(self.profile_tool("Bash", {"command": f"echo '{text}' > {path}"}))
        self.assertTrue(self.profile_tool("Bash", {"command": f"cat > {path} <<'EOF'\n{text}\nEOF"}))
        self.assertTrue(self.profile_tool("Bash", {"command": f"python3 -c \"open('{path}','w').write('{{}}')\""}))

    def test_t8_luffy_may_run_identity_but_a_crew_member_may_not_in_a_job(self):
        command = f'{LAUNCHER} identity.py check --material "{self.material}"'
        data = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(self.material)}
        self.assertIsNone(guard_plugin.decision(data))
        data.update(agent_id="a1", agent_type="profe-nakama:zoro")
        self.assertIsNone(guard_plugin.crew_refusal(dict(data, agent_type="profe-nakama:zoro")))


class FixedTextsAgree(unittest.TestCase):
    def test_t17_the_questions_in_the_rules_are_the_programs_texts(self):
        i = ident()
        text = (Path(__file__).resolve().parent.parent / "plugins" / "profe-nakama" / "skills" / "luffy" /
                "SKILL.md").read_text(encoding="utf-8")
        for fixed in (i.Q_MID, i.ANS_CHANGE, i.ANS_SAME, i.Q_CREST, i.Q_NO_PROFILE.split("{")[0],
                      i.ANS_FIX_NOW, i.ANS_LATER, i.ANS_NO_NEED):
            self.assertIn(fixed, text)

    def test_the_name_questions_in_the_rules_are_the_programs_texts(self):
        import name_fit
        text = (Path(__file__).resolve().parent.parent / "plugins" / "profe-nakama" / "skills" / "luffy" /
                "SKILL.md").read_text(encoding="utf-8")
        for fixed in (name_fit.Q_DOCENTE, name_fit.Q_COLEGIO, name_fit.Q_FORCE, name_fit.ANS_FORCE, name_fit.ANS_SHORTER,
                      name_fit.Q_LONG.split("{")[0], name_fit.Q_LONG_SCHOOL.split("{")[0],
                      name_fit.Q_ACRONYM.split("{")[0], name_fit.ANS_ACRONYM_YES, name_fit.ANS_ACRONYM_NO,
                      name_fit.Q_CONFIRM.split("{")[0], name_fit.Q_CONFIRM_SCHOOL.split("{")[0], name_fit.ANS_CONFIRM_NO):
            self.assertIn(fixed, text)


if __name__ == "__main__":
    unittest.main()
