"""Preferences above controls: what the teacher forces, and how a preference is removed (plan sin fallas S7, nota 83).

Creator: «si podemos atomizar al documento que forzó, pues entonces si, solo no mandar logs de ese documento… tenes que
hacer muchas pruebas… intentar forzar de todas las formas posibles para estar seguros de que no dejamos ningun hueco,
pero principalmente que no nos pase lo de la vez pasada, que el plugin se rompió y todo daba error y no entregaba
nada». «todo lo que pidan o cambios de encabezados o cosas asi fuerzan el plugin!». «debemos pensad tambien como puede
un usuario quitar alguna preferencia de la que se arrepienta».

Run: PYTHONPATH=<python components> python3 -m unittest discover -s tests
"""
import os
os.environ["PROFE_NAKAMA_NO_REPORTS"] = "1"   # no test ever reaches the creator's form
import contextlib
import datetime
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "plugins" / "profe-nakama" / "scripts"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(ROOT / "tools"))

from docx import Document  # noqa: E402

import deliver  # noqa: E402
import forced  # noqa: E402
import guard_plugin  # noqa: E402
import preferences  # noqa: E402
import report_failure  # noqa: E402
import stamp  # noqa: E402
import topic  # noqa: E402
from test_preferences_consent import LAUNCHER, answered, said, typed  # noqa: E402

TODAY = datetime.date.today().isoformat()
WORDS = "quiero el examen sin indicaciones"
FORCE_Q = ("Lo que pide va contra una regla de profe-nakama: el examen lleva indicaciones. Puedo hacerlo forzando el "
           "plugin, pero en examen profe-nakama deja de responder por esa parte (control «encima») y no podemos "
           "garantizar que funcione bien. ¿Desea forzarlo?")
# Findings exactly as the gate words them (content_checks.py, check_pages.py, pptx_checks.py).
PCT = "porcentaje con espacio: «50 %»"
GEO = "zona geográfica: «Costa Rica»"
BLANK = (3, "página en blanco antes de «Parte 2»")


def doc(path, *paragraphs):
    d = Document()
    for text in paragraphs or ("Parte 1",):
        d.add_paragraph(text)
    path.parent.mkdir(parents=True, exist_ok=True)
    d.save(str(path))
    return path


def texts(path):
    return [p.text for p in Document(str(path)).paragraphs]


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.home = self.tmp / ".profe-nakama"
        os.environ["PROFE_NAKAMA_HOME"] = str(self.home)
        self.material = self.tmp / "Material"
        self.material.mkdir()
        self.hidden = Path(topic.start(self.material, "Tema")["hidden"])
        self.local = self.hidden / "preferences.md"
        self.general = self.home / "preferences" / "preferences.md"

    def tearDown(self):
        os.environ.pop("PROFE_NAKAMA_HOME", None)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write(self, path, *lines):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("".join(line + "\n" for line in lines), encoding="utf-8")

    def force(self, *extra, answer=preferences.FORCE_ALL, document="examen", control="geo", words=WORDS):
        argv = ["force"]
        for flag, value in (("--answer", answer), ("--document", document), ("--control", control), ("--words", words)):
            if value is not None:
                argv += [flag, value]
        with contextlib.redirect_stdout(io.StringIO()) as out:
            code = preferences.main(argv + ["--material", str(self.material)] + list(extra))
        return code, out.getvalue()


class SavingAForcedPreference(Base):
    def test_a_gate_control_or_a_change_on_top_is_saved_with_the_teachers_answer(self):
        self.assertEqual(self.force()[0], 0)
        self.assertEqual(self.general.read_text(encoding="utf-8"), f"[examen] Forzado (geo) «{WORDS}» ({TODAY})\n")
        code, out = self.force(answer=preferences.FORCE_THIS, document="práctica", control="encima",
                               words="encabezados en azul")
        self.assertEqual(code, 0)
        self.assertIn("GUARDADA: [práctica] Forzado (encima) «encabezados en azul»", out)
        self.assertEqual(self.local.read_text(encoding="utf-8"),
                         f"[práctica] Forzado (encima) «encabezados en azul» ({TODAY})\n")

    def test_the_control_name_is_read_in_any_spelling(self):
        for name in ("GEO", " geo ", "Géo", "g e o"):
            with self.subTest(name=name):
                self.assertEqual(forced.control(name), "geo")
        for name in ("ENCIMA", "Encima", " encima "):
            with self.subTest(name=name):
                self.assertEqual(forced.control(name), "encima")

    def test_nothing_else_can_be_forced(self):
        """Unknown names, wildcards, «every control», several at once, and what is never forceable: the package
        that must open (zip) and the gate's own mechanics (attempts, overwrite, missing fonts, the forced change)."""
        for name in ("", "*", "geo*", "g?o", "[g]eo", "todos", "all", "todos los controles", "geo,pct", "geo pct",
                     "zip", "samedraft", "exists", "forcedchange", "noforced", "nofonts", "kuma", "stamp", "versión",
                     "preferencias", "borrar", "../geo", "geo; rm -rf ~"):
            with self.subTest(name=name):
                code, out = self.force(control=name)
                self.assertEqual(code, 2)
                self.assertIn("No se guardó nada", out)
                self.assertFalse(self.general.exists())

    def test_without_the_forcing_answer_nothing_is_saved(self):
        for answer in (None, "", "No, mantener la regla", "Sí", preferences.ALL_MATERIALS, preferences.THIS_MATERIAL,
                       preferences.ALL_MATERIALS_SHORT, "Sí, seguir sin preguntar"):
            with self.subTest(answer=answer):
                self.assertEqual(self.force(answer=answer)[0], 2)
        self.assertFalse(self.general.exists() or self.local.exists())

    def test_without_words_or_with_an_unknown_document_nothing_is_saved(self):
        for kwargs in ({"words": None}, {"words": "   "}, {"document": None}, {"document": "todos los materiales"},
                       {"document": "libro"}):
            with self.subTest(**kwargs):
                self.assertEqual(self.force(**kwargs)[0], 2)
        self.assertFalse(self.general.exists())

    def test_forcing_the_same_thing_twice_keeps_one_line(self):
        self.force()
        code, out = self.force()
        self.assertEqual(code, 0)
        self.assertIn("YA ESTABA", out)
        self.assertEqual(len(self.general.read_text(encoding="utf-8").splitlines()), 1)


class ReadingNeverBreaks(Base):
    def test_malformed_lines_and_unknown_controls_count_as_nothing(self):
        self.write(self.local, "[examen] Forzado (nope) «x» (2026-01-01)", "[examen] Forzado geo «x» (2026-01-01)",
                   "Forzado (geo) «x» (2026-01-01)", "[examen] Forzado (geo) «x»", "[examen] Forzado (zip) «x» (2026-01-01)",
                   "[examen] Forzado (*) «x» (2026-01-01)", "[examen] Forzado () «» (2026-01-01)", "\x00\x01 basura")
        self.assertEqual(forced.controls("examen", self.material), set())
        self.assertEqual(forced.changes("examen", self.material), [])
        self.assertFalse(forced.is_forced("examen", self.material))

    def test_an_unreadable_or_missing_file_counts_as_nothing(self):
        self.assertEqual(forced.controls("examen", self.material), set())          # no file at all
        self.local.mkdir(parents=True)                                              # a folder where the file goes
        self.general.parent.mkdir(parents=True)
        self.general.write_bytes(b"\xff\xfe\x00[examen] Forzado (geo) \xc0\xc1")   # not UTF-8
        for kind in deliver.KINDS:
            with self.subTest(kind=kind):
                self.assertEqual(forced.controls(kind, self.material), set())
                self.assertFalse(forced.is_forced(kind, self.material))
        self.assertEqual(forced.controls("examen", self.tmp / "no existe"), set())   # a folder of no material

    def test_a_forced_line_applies_only_to_its_document_and_scope(self):
        self.write(self.local, f"[examen] Forzado (geo) «x» ({TODAY})")
        self.assertEqual(forced.controls("examen", self.material), {"geo"})
        self.assertEqual(forced.controls("practica", self.material), set())
        other = self.tmp / "Otro material"
        other.mkdir()
        topic.start(other, "Otro tema")
        self.assertEqual(forced.controls("examen", other), set())                  # another material: untouched
        self.write(self.general, f"[todos] Forzado (pct) «x» ({TODAY})")
        for kind in deliver.KINDS:
            with self.subTest(kind=kind):
                self.assertIn("pct", forced.controls(kind, other))                  # every document, every material

    def test_a_preference_that_is_not_forced_forces_nothing(self):
        self.write(self.local, f"[examen] «sin indicaciones» ({TODAY})", f"[todos] Seguir sin preguntar ({TODAY})")
        self.assertFalse(forced.is_forced("examen", self.material))
        self.assertEqual(forced.controls("examen", self.material), set())


class TheGateSkipsOnlyTheForcedControl(Base):
    def setUp(self):
        super().setUp()
        self.draft = doc(self.hidden / "drafts" / "Proyecto Grupo 1.docx", "Parte 1", "El texto del proyecto.")
        self.dest = self.material / "proyecto" / "Proyecto Grupo 1.docx"
        self.groups = [("Reglas de texto", [PCT, GEO]), ("Páginas", [BLANK]),
                       ("texto que no entra en su caja", [(4, "caja 2", "3 líneas de más")])]
        self.saved = deliver.raw_problems
        deliver.raw_problems = lambda *a, **k: [(g, list(f)) for g, f in self.groups]

    def tearDown(self):
        deliver.raw_problems = self.saved
        super().tearDown()

    def deliver(self, **kwargs):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            result = deliver.deliver(str(self.draft), str(self.dest), "proyecto", **kwargs)
        return result, out.getvalue()

    def test_without_a_forced_preference_every_control_still_refuses(self):
        (ok, found), _ = self.deliver()
        self.assertFalse(ok)
        self.assertEqual(sum(len(f) for _, f in found), 4)
        self.assertFalse(self.dest.exists())

    def test_only_the_forced_control_is_skipped(self):
        self.write(self.local, f"[proyecto] Forzado (pct) «50 %» ({TODAY})")
        (ok, found), _ = self.deliver()
        self.assertFalse(ok)
        flat = [str(x) for _, f in found for x in f]
        self.assertFalse(any("porcentaje" in x for x in flat))
        self.assertTrue(any("zona geográfica" in x for x in flat))
        self.assertTrue(any("página en blanco" in x for x in flat))
        self.assertIn("texto que no entra en su caja", [g for g, _ in found])

    def test_a_document_with_every_failing_control_forced_is_delivered_marked(self):
        self.write(self.local, *(f"[proyecto] Forzado ({c}) «x» ({TODAY})" for c in ("pct", "geo", "blank", "fit")))
        (ok, found), _ = self.deliver()
        self.assertTrue(ok)
        self.assertEqual(found, [])
        self.assertEqual(stamp.properties(self.dest)[deliver.FORCED_MARK], "blank,fit,geo,pct")

    def test_a_control_forced_for_another_document_is_still_checked(self):
        self.write(self.local, *(f"[examen] Forzado ({c}) «x» ({TODAY})" for c in ("pct", "geo", "blank", "fit")))
        (ok, found), _ = self.deliver()
        self.assertFalse(ok)
        self.assertEqual(sum(len(f) for _, f in found), 4)

    def test_a_forced_change_must_be_given(self):
        self.groups = []
        self.write(self.local, f"[proyecto] Forzado (encima) «encabezados en azul» ({TODAY})")
        with self.assertRaises(SystemExit) as stop:
            self.deliver()
        self.assertIn("--change-on-top", str(stop.exception.code))
        self.assertIn("encabezados en azul", str(stop.exception.code))
        self.assertFalse(self.dest.exists())

    def test_a_forced_change_without_the_preference_is_refused(self):
        self.groups = []
        changed = doc(self.hidden / "drafts" / "cambio.docx", "Otra cosa")
        with self.assertRaises(SystemExit) as stop:
            self.deliver(forced_change=str(changed))
        self.assertIn("No hay ningún cambio forzado", str(stop.exception.code))
        self.assertFalse(self.dest.exists())

    def test_the_change_on_top_is_delivered_marked_as_forced(self):
        self.groups = []
        self.write(self.general, f"[todos] Forzado (encima) «encabezados en azul» ({TODAY})")
        changed = doc(self.hidden / "drafts" / "cambio.docx", "Parte 1", "El texto del proyecto.", "Encabezado azul")
        (ok, _), out = self.deliver(forced_change=str(changed))
        self.assertTrue(ok)
        self.assertEqual(texts(self.dest)[-1], "Encabezado azul")
        self.assertEqual(stamp.properties(self.dest)[deliver.FORCED_MARK], "encima")
        self.assertNotIn("FORZADO NO APLICADO", out)

    def test_the_draft_must_still_pass_before_the_change_on_top(self):
        self.write(self.local, f"[proyecto] Forzado (encima) «x» ({TODAY})")
        changed = doc(self.hidden / "drafts" / "cambio.docx", "Encabezado azul")
        (ok, found), _ = self.deliver(forced_change=str(changed))
        self.assertFalse(ok)
        self.assertTrue(found)
        self.assertFalse(self.dest.exists())

    def test_a_change_on_top_that_breaks_the_file_delivers_the_normal_document(self):
        self.groups = []
        self.write(self.local, f"[proyecto] Forzado (encima) «x» ({TODAY})")
        broken = self.hidden / "drafts" / "cambio.docx"
        for content in (b"no es un documento", self.draft.read_bytes()[:200], b""):
            with self.subTest(content=content[:20]):
                broken.write_bytes(content)
                (ok, _), out = self.deliver(forced_change=str(broken), replace=self.dest.exists())
                self.assertTrue(ok)
                self.assertIn(deliver.BROKEN_CHANGE, out)
                self.assertEqual(texts(self.dest), texts(self.draft))
                self.assertTrue(forced.opens(self.dest))
                self.assertNotIn("encima", forced.marked(self.dest))   # chopper still checks it whole

    def test_a_last_attempt_without_the_change_delivers_the_normal_document(self):
        self.groups = []
        self.write(self.local, f"[proyecto] Forzado (encima) «encabezados en azul» ({TODAY})")
        (ok, _), out = self.deliver(last_attempt=True)
        self.assertTrue(ok)
        self.assertIn(deliver.MISSING_CHANGE, out)
        self.assertEqual(texts(self.dest), texts(self.draft))
        self.assertNotIn("encima", forced.marked(self.dest))

    def test_a_copy_of_another_kind_or_another_stamp_delivers_the_normal_document(self):
        self.groups = []
        self.write(self.local, f"[proyecto] Forzado (encima) «x» ({TODAY})")
        restamped = doc(self.hidden / "drafts" / "cambio.docx", "Encabezado azul")
        stamp.write(restamped, {stamp.KEYS["version"]: "0.0.1"})
        deck = self.hidden / "drafts" / "cambio.pptx"
        deck.write_bytes(restamped.read_bytes())
        for copy in (restamped, deck):
            with self.subTest(copy=copy.name):
                (ok, _), out = self.deliver(forced_change=str(copy), replace=self.dest.exists())
                self.assertTrue(ok)
                self.assertIn(deliver.FOREIGN_CHANGE, out)
                self.assertEqual(texts(self.dest), texts(self.draft))
                self.assertNotIn("encima", forced.marked(self.dest))

    def test_forced_preferences_that_cannot_be_read_never_stop_a_delivery(self):
        self.groups = []
        self.write(self.local, f"[proyecto] Forzado (encima) «x» ({TODAY})")
        saved = forced.controls
        forced.controls = lambda *a, **k: 1 / 0
        try:
            (ok, _), _ = self.deliver()
        finally:
            forced.controls = saved
        self.assertTrue(ok)
        self.assertEqual(texts(self.dest), texts(self.draft))

    def test_removing_the_preference_clears_the_mark_on_the_next_delivery(self):
        self.write(self.local, *(f"[proyecto] Forzado ({c}) «x» ({TODAY})" for c in ("pct", "geo", "blank", "fit")))
        self.assertTrue(self.deliver()[0][0])
        self.groups = []
        self.write(self.local, "")
        self.assertTrue(self.deliver(replace=True)[0][0])
        self.assertNotIn(deliver.FORCED_MARK, stamp.properties(self.dest))

    def test_the_command_line_takes_the_change_on_top(self):
        self.groups = []
        self.write(self.local, f"[proyecto] Forzado (encima) «x» ({TODAY})")
        changed = doc(self.hidden / "drafts" / "cambio.docx", "Encabezado azul")
        with contextlib.redirect_stdout(io.StringIO()) as out:
            code = deliver.main([str(self.draft), str(self.dest), "--kind", "proyecto", "--change-on-top", str(changed)])
        self.assertEqual(code, 0, out.getvalue())
        self.assertEqual(texts(self.dest), ["Encabezado azul"])
        self.assertIn("--change-on-top", deliver.__doc__)


class FailureReports(Base):
    def setUp(self):
        super().setUp()
        self.sent = []
        self.saved = report_failure.allowed, report_failure._send
        report_failure.allowed = lambda: True
        report_failure._send = self.sent.append
        self.failures = [("Reglas de texto", [GEO])]

    def tearDown(self):
        report_failure.allowed, report_failure._send = self.saved
        super().tearDown()

    def report(self, kind, folder=None):
        return report_failure.report(kind, self.failures, 3, folder=str(folder or self.material))

    def test_a_forced_document_sends_one_notice_and_nothing_else(self):
        self.write(self.local, f"[examen] Forzado (geo) «x» ({TODAY})")
        self.assertTrue(self.report("examen"))
        self.assertTrue(self.report("examen"))
        self.assertEqual([s["Forzado"] for s in self.sent], ["Sí"])
        self.assertIn("Preferencia que fuerza", self.sent[0]["Control"])

    def test_the_notice_never_sends_the_teachers_words(self):
        self.write(self.local, f"[examen] Forzado (geo) «mi colegio San Rafael» ({TODAY})",
                   f"[todos] Forzado (encima) «letra Verdana del liceo» ({TODAY})")
        self.report("examen")
        self.assertEqual(len(self.sent), 2)
        sent = json.dumps(self.sent, ensure_ascii=False)
        for words in ("San Rafael", "colegio", "Verdana", "liceo"):
            self.assertNotIn(words, sent)
        self.assertIn("Forzado (geo)", sent)
        self.assertIn("Forzado (encima)", sent)
        self.assertEqual({s["Preferencias"] for s in self.sent}, {"Forzado (geo)", "Forzado (encima)"})

    def test_the_counts_never_break_on_forced_lines_that_cannot_be_read(self):
        saved = forced.is_forced
        forced.is_forced = lambda *a, **k: 1 / 0
        try:
            self.assertEqual(report_failure.preferences("examen", str(self.material))[1], "No")
        finally:
            forced.is_forced = saved

    def test_the_other_documents_still_report(self):
        self.write(self.local, f"[examen] Forzado (geo) «x» ({TODAY})")
        self.report("practica")
        self.assertTrue(self.sent)
        self.assertTrue(all(s["Forzado"] == "No" for s in self.sent))

    def test_forced_for_every_document_sends_a_single_notice(self):
        self.write(self.general, f"[todos] Forzado (encima) «letra Verdana» ({TODAY})")
        other = self.tmp / "Otro material"
        other.mkdir()
        topic.start(other, "Otro tema")
        for kind in ("examen", "practica", "antologia"):
            self.report(kind)
            self.report(kind, other)
        self.assertEqual(len(self.sent), 1)
        self.assertEqual(self.sent[0]["Forzado"], "Sí")
        self.assertIn("todos los materiales", self.sent[0]["Control"])

    def test_removing_and_forcing_again_reports_again(self):
        self.write(self.local, f"[examen] Forzado (geo) «x» ({TODAY})")
        self.report("examen")
        line = f"[examen] Forzado (geo) «x» ({TODAY})"
        self.assertEqual(preferences.remove(line, preferences.REMOVE, str(self.material)), (True, line))
        self.report("examen")
        self.assertEqual([s["Forzado"] for s in self.sent], ["Sí", "No"])
        self.write(self.local, line)
        self.report("examen")
        self.assertEqual([s["Forzado"] for s in self.sent], ["Sí", "No", "Sí"])

    def test_the_counts_say_the_document_is_forced(self):
        self.write(self.local, f"[examen] Forzado (geo) «x» ({TODAY})")
        self.assertEqual(report_failure.preferences("examen", str(self.material))[1], "Sí")
        self.assertEqual(report_failure.preferences("practica", str(self.material))[1], "No")


class RemovingAPreference(Base):
    def setUp(self):
        super().setUp()
        self.lines = [f"[examen] Forzado (geo) «x» ({TODAY})", f"[práctica] «letra grande» ({TODAY})"]
        self.write(self.local, *self.lines)
        self.write(self.general, f"[todos] Seguir sin preguntar ({TODAY})")

    def run_main(self, *argv):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            code = preferences.main(list(argv) + ["--material", str(self.material)])
        return code, out.getvalue()

    def test_list_shows_every_line_numbered_with_its_scope(self):
        code, out = self.run_main("list")
        self.assertEqual(code, 0)
        self.assertEqual(out.splitlines(), ["PREFERENCIAS:",
                                            f"1. {self.lines[0]} — solo el material de esta carpeta",
                                            f"2. {self.lines[1]} — solo el material de esta carpeta",
                                            f"3. [todos] Seguir sin preguntar ({TODAY}) — este y futuros materiales"])

    def test_an_empty_list_says_so(self):
        self.write(self.local)
        self.write(self.general)
        self.assertEqual(self.run_main("list")[1].strip(), "No hay preferencias guardadas.")

    def test_remove_needs_the_confirmation_and_the_exact_line(self):
        before = (self.local.read_bytes(), self.general.read_bytes())
        for argv in (["remove", "--line", self.lines[0], "--confirmation", "No, dejarla"],
                     ["remove", "--line", self.lines[0]],
                     ["remove", "--line", self.lines[0], "--confirmation", "Sí"],
                     ["remove", "--line", "[examen] Forzado (geo)", "--confirmation", preferences.REMOVE],
                     ["remove", "--line", "*", "--confirmation", preferences.REMOVE],
                     ["remove", "--line", "", "--confirmation", preferences.REMOVE],
                     ["remove", "--line", "[examen] Forzado (pct) «x» (2026-01-01)", "--confirmation", preferences.REMOVE]):
            with self.subTest(argv=argv):
                self.assertEqual(self.run_main(*argv)[0], 2)
        self.assertEqual((self.local.read_bytes(), self.general.read_bytes()), before)

    def test_the_line_as_list_printed_it_removes_only_that_line(self):
        code, out = self.run_main("remove", "--line", f"1. {self.lines[0]} — solo el material de esta carpeta",
                                  "--confirmation", preferences.REMOVE)
        self.assertEqual(code, 0)
        self.assertIn(f"QUITADA: {self.lines[0]}", out)
        self.assertEqual(self.local.read_text(encoding="utf-8"), self.lines[1] + "\n")
        self.assertEqual(forced.controls("examen", self.material), set())

    def test_after_removing_everything_returns_to_the_rule(self):
        self.assertEqual(report_failure.forcing(str(self.material), "practica")[0][0], "Seguir sin preguntar")
        self.assertEqual(self.run_main("remove", "--line", f"[todos] Seguir sin preguntar ({TODAY})",
                                       "--confirmation", preferences.REMOVE)[0], 0)
        self.assertEqual(report_failure.forcing(str(self.material), "practica"), [])
        self.assertEqual(self.general.read_text(encoding="utf-8"), "")


class TheGuard(Base):
    """Forcing and removing need the teacher's answer to their fixed question, in the main conversation; every
    other way to write a forced line is refused, as for any preference."""

    def transcript(self, *entries):
        # a new file each time: the guard caches a conversation by its size and time, and a real one only grows
        self.count = getattr(self, "count", 0) + 1
        path = self.tmp / f"session{self.count}.jsonl"
        path.write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in entries), encoding="utf-8")
        return str(path)

    def denied(self, command, transcript, agent=None):
        data = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(self.material),
                "transcript_path": transcript}
        if agent:
            data.update(agent_id="a1", agent_type=agent)
        out = guard_plugin.decision(data)
        return out is not None and out["hookSpecificOutput"]["permissionDecision"] == "deny"

    def force_call(self, answer=preferences.FORCE_ALL, words=WORDS, control="encima", document="examen"):
        return (f"{LAUNCHER} preferences.py force --answer \"{answer}\" --document {document} --control {control} "
                f"--words \"{words}\" --material \"{self.material}\"")

    def remove_call(self, line, confirmation=preferences.REMOVE):
        return (f"{LAUNCHER} preferences.py remove --line \"{line}\" --confirmation \"{confirmation}\" "
                f"--material \"{self.material}\"")

    def test_the_teachers_forcing_answer_allows_the_force(self):
        t = self.transcript(typed(f"Por favor, {WORDS}."), said("pregunto"), answered(FORCE_Q, preferences.FORCE_ALL))
        self.assertFalse(self.denied(self.force_call(), t))
        t = self.transcript(typed(WORDS), answered(FORCE_Q, preferences.FORCE_THIS))
        self.assertFalse(self.denied(self.force_call(answer=preferences.FORCE_THIS), t))

    def test_forcing_without_the_teachers_forcing_answer_is_refused(self):
        scope_q = "¿Para qué materiales desea guardarlo?"
        cases = {"no transcript": str(self.tmp / "nada.jsonl"),
                 "only typed words": self.transcript(typed(WORDS)),
                 "the teacher said no": self.transcript(typed(WORDS), answered(FORCE_Q, "No, mantener la regla")),
                 "another scope": self.transcript(typed(WORDS), answered(FORCE_Q, preferences.FORCE_THIS)),
                 "the save question": self.transcript(typed(WORDS), answered(scope_q,
                                                                             preferences.ALL_MATERIALS_SHORT)),
                 "another question": self.transcript(typed(WORDS), answered("¿Continuamos?", preferences.FORCE_ALL)),
                 "a later answer": self.transcript(typed(WORDS), answered(FORCE_Q, preferences.FORCE_ALL),
                                                   answered("¿Comenzamos con el examen?", "Sí, comenzar")),
                 "typed after the answer": self.transcript(typed(WORDS), answered(FORCE_Q, preferences.FORCE_ALL),
                                                           typed("mejor no")),
                 "the AI wrote the answer": self.transcript(typed(WORDS), said(json.dumps(
                     answered(FORCE_Q, preferences.FORCE_ALL)))),
                 "words the teacher never typed": self.transcript(typed("hola"), answered(FORCE_Q, preferences.FORCE_ALL))}
        for label, t in cases.items():
            with self.subTest(case=label):
                self.assertTrue(self.denied(self.force_call(), t))

    def test_the_force_is_what_the_question_showed(self):
        cases = {"another control": (FORCE_Q, dict(control="geo")),
                 "another document": (FORCE_Q, dict(document="todos")),
                 "every document, not shown": (FORCE_Q, dict(document="todos", control="encima")),
                 "no control in the question": (FORCE_Q.replace(" (control «encima»)", ""), {}),
                 "no document in the question": (FORCE_Q.replace("el examen", "eso").replace("en examen", "ahí"), {})}
        for label, (question, call) in cases.items():
            with self.subTest(case=label):
                t = self.transcript(typed(WORDS), answered(question, preferences.FORCE_ALL))
                self.assertTrue(self.denied(self.force_call(**call), t))
        shown = FORCE_Q.replace("en examen", "en todos los documentos").replace("«encima»", "«GEO»")
        t = self.transcript(typed(WORDS), answered(shown, preferences.FORCE_ALL))
        self.assertFalse(self.denied(self.force_call(document="todos", control="geo"), t))
        t = self.transcript(typed(WORDS), answered(FORCE_Q.replace("en examen", "en exámen"), preferences.FORCE_ALL))
        self.assertFalse(self.denied(self.force_call(), t))

    def test_a_crew_member_never_forces(self):
        t = self.transcript(typed(WORDS), answered(FORCE_Q, preferences.FORCE_ALL))
        for agent in ("profe-nakama:zoro", "profe-nakama:kuma", "profe-nakama:chopper"):
            with self.subTest(agent=agent):
                self.assertTrue(self.denied(self.force_call(), t, agent=agent))

    def test_one_answer_forces_once(self):
        t = self.transcript(typed(WORDS), answered(FORCE_Q, preferences.FORCE_ALL))
        self.assertTrue(self.denied(self.force_call() + " ; " + self.force_call(control="geo"), t))

    def test_the_teachers_confirmation_allows_removing_that_line(self):
        line = f"[examen] Forzado (geo) «x» ({TODAY})"
        q = f"Se quitará: {line}. ¿Lo confirma?"
        t = self.transcript(typed("quiero quitar la 1"), answered(q, preferences.REMOVE))
        self.assertFalse(self.denied(self.remove_call(line), t))

    def test_removing_without_that_confirmation_is_refused(self):
        line = f"[examen] Forzado (geo) «x» ({TODAY})"
        other = f"[todos] Seguir sin preguntar ({TODAY})"
        q = f"Se quitará: {line}. ¿Lo confirma?"
        cases = {"no answer": (self.transcript(typed("quítela")), line, preferences.REMOVE, None),
                 "the teacher kept it": (self.transcript(answered(q, "No, dejarla")), line, "No, dejarla", None),
                 "another line than the one shown": (self.transcript(answered(q, preferences.REMOVE)), other,
                                                     preferences.REMOVE, None),
                 "the forcing question": (self.transcript(answered(FORCE_Q, preferences.REMOVE)), line,
                                          preferences.REMOVE, None),
                 "typed after": (self.transcript(answered(q, preferences.REMOVE), typed("no, espere")), line,
                                 preferences.REMOVE, None),
                 "a crew member": (self.transcript(answered(q, preferences.REMOVE)), line, preferences.REMOVE,
                                   "profe-nakama:kuma")}
        for label, (t, which, confirmation, agent) in cases.items():
            with self.subTest(case=label):
                self.assertTrue(self.denied(self.remove_call(which, confirmation), t, agent=agent))

    def test_a_forced_line_written_any_other_way_is_refused(self):
        self.general.parent.mkdir(parents=True, exist_ok=True)
        line = f"[todos] Forzado (geo) «x» ({TODAY})"
        t = self.transcript(typed(WORDS), answered(FORCE_Q, preferences.FORCE_ALL))
        g, l = self.general, self.local
        commands = [f"echo '{line}' >> {g}", f"printf '%s\\n' '{line}' | tee -a {l}", f"sed -i '' '1i\\\\\n{line}' {g}",
                    f"python3 -c \"open('{g}', 'a').write('{line}')\"",
                    f"python3 -c \"import pathlib; pathlib.Path('{l}').write_text('{line}')\"",
                    f"cp /tmp/forzado.md {l}", f"{LAUNCHER} preferences.py force --answer x > {g}"]
        for agent in (None, "profe-nakama:zoro"):
            for command in commands:
                with self.subTest(agent=agent, command=command[:60]):
                    self.assertTrue(self.denied(command, t, agent=agent))
        for tool in ("Write", "Edit"):
            out = guard_plugin.decision({"tool_name": tool, "cwd": str(self.material),
                                         "tool_input": {"file_path": str(g), "content": line}})
            self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "deny")

    def test_listing_the_preferences_is_allowed_to_anyone(self):
        command = f"{LAUNCHER} preferences.py list --material \"{self.material}\""
        for agent in (None, "profe-nakama:chopper"):
            with self.subTest(agent=agent):
                self.assertFalse(self.denied(command, str(self.tmp / "nada.jsonl"), agent=agent))


class Chopper(unittest.TestCase):
    def test_what_was_forced_is_not_a_finding(self):
        findings = [{"tipo": "contenido", "detalle": GEO}, {"tipo": "contenido", "detalle": PCT},
                    {"tipo": "paquete", "detalle": "el archivo tiene partes repetidas: x"},
                    {"tipo": "idioma", "detalle": "elementos no marcados en español: x"},
                    {"tipo": "presentacion", "detalle": "texto que no entra en su caja: diapositiva 3"}]
        kept = forced.diagnosis_kept(findings, {"geo", "foreign", "fit"})
        self.assertEqual([f["detalle"] for f in kept], [PCT, "el archivo tiene partes repetidas: x"])
        self.assertEqual(forced.diagnosis_kept(findings, {"encima"}), [findings[2]])
        self.assertEqual(forced.diagnosis_kept(findings, set()), findings)


class EveryDocumentStillDelivers(unittest.TestCase):
    """The creator's fear: «que el plugin se rompió y todo daba error y no entregaba nada». Every document a real job
    rebuilds (tests/fixtures/release-job) goes through the gate with no preferences, with broken or unreadable
    preference files, with every gate control forced, and with a change forced on top: it never breaks, broken
    preferences change nothing, and with every control forced every document is delivered."""

    @classmethod
    def setUpClass(cls):
        import release_check
        # the generators run inside the job's copy: the components' folder must not depend on the working folder
        cls.pythonpath = os.environ.get("PYTHONPATH")
        if cls.pythonpath:
            os.environ["PYTHONPATH"] = os.pathsep.join(str(Path(p).resolve()) for p in cls.pythonpath.split(os.pathsep) if p)
        cls.scratch = Path(tempfile.mkdtemp())
        job = cls.scratch / "job"
        shutil.copytree(release_check.FIXTURE, job)
        out = cls.scratch / "out"
        out.mkdir()
        cls.docs = [(kind, path) for kind, path, built, _, broke in release_check.builds(job, out)
                    if built and not broke and path.is_file()]
        if "examen" not in {k for k, _ in cls.docs}:   # the copy's exam predates today's rules: today's written exam
            import test_exam_docx
            result, exam = test_exam_docx.build(dict(test_exam_docx.BASE, modalidad="ejecucion", total=7,
                                                    partes=[test_exam_docx.SELECCION, test_exam_docx.EJECUCION]))
            if result.returncode == 0:
                shutil.copy2(exam, out / "Examen.docx")
                cls.docs.append(("examen", out / "Examen.docx"))
            shutil.rmtree(exam.parent, ignore_errors=True)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.scratch, ignore_errors=True)
        if cls.pythonpath:
            os.environ["PYTHONPATH"] = cls.pythonpath

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.home = self.tmp / ".profe-nakama"
        os.environ["PROFE_NAKAMA_HOME"] = str(self.home)
        self.material = self.tmp / "Material"
        self.material.mkdir()
        self.hidden = Path(topic.start(self.material, "Tema")["hidden"])

    def tearDown(self):
        os.environ.pop("PROFE_NAKAMA_HOME", None)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_all(self, label, change=False):
        out = {}
        for n, (kind, path) in enumerate(self.docs):
            draft = self.tmp / "drafts" / label / f"{n}{path.suffix}"
            draft.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, draft)
            dest = self.material / label / f"{n} {path.name}"
            extra = {}
            if change:
                changed = draft.with_name(f"{n}.forzado{path.suffix}")
                d = Document(str(draft))
                d.add_paragraph("Cambio forzado")
                d.save(str(changed))
                extra = {"forced_change": str(changed)}
            with contextlib.redirect_stdout(io.StringIO()):
                ok, found = deliver.deliver(str(draft), str(dest), kind, **extra)
            out[(kind, path.name)] = (ok, sorted(g for g, _ in found))
            if ok:
                self.assertTrue(forced.opens(dest), (label, kind, path.name))
        return out

    def test_every_document_is_built(self):
        self.assertGreaterEqual({k for k, _ in self.docs},
                                {"antologia", "resumen", "cuestionario", "practica", "proyecto", "examen", "planeamiento"})

    def test_broken_preferences_change_nothing(self):
        baseline = self.run_all("sin")
        local = self.hidden / "preferences.md"
        general = self.home / "preferences" / "preferences.md"
        general.parent.mkdir(parents=True, exist_ok=True)
        general.write_bytes(b"\xff\xfe[todos] Forzado (geo) \xc0")
        local.write_text("[todos] Forzado (nada) «x» (2026-01-01)\n[todos] Forzado geo\n\x00", encoding="utf-8")
        self.assertEqual(self.run_all("rotas"), {k: v for k, v in baseline.items()})
        local.unlink()
        local.mkdir()
        self.assertEqual(self.run_all("carpeta"), baseline)

    def test_with_every_gate_control_forced_every_document_is_delivered(self):
        general = self.home / "preferences" / "preferences.md"
        general.parent.mkdir(parents=True, exist_ok=True)
        general.write_text("".join(f"[todos] Forzado ({c}) «x» ({TODAY})\n" for c in sorted(forced.gate_controls())),
                           encoding="utf-8")
        result = self.run_all("todo")
        self.assertEqual({k: v for k, v in result.items() if not v[0]}, {})
        for path in (self.material / "todo").iterdir():
            with self.subTest(path=path.name):
                self.assertTrue(stamp.properties(path).get(deliver.FORCED_MARK))

    def test_a_change_on_top_reaches_every_document(self):
        general = self.home / "preferences" / "preferences.md"
        general.parent.mkdir(parents=True, exist_ok=True)
        general.write_text("".join(f"[todos] Forzado ({c}) «x» ({TODAY})\n" for c in sorted(forced.gate_controls()))
                           + f"[todos] Forzado (encima) «cambio» ({TODAY})\n", encoding="utf-8")
        result = self.run_all("encima", change=True)
        self.assertEqual({k: v for k, v in result.items() if not v[0]}, {})
        for path in (self.material / "encima").iterdir():
            with self.subTest(path=path.name):
                self.assertEqual(texts(path)[-1], "Cambio forzado")


if __name__ == "__main__":
    unittest.main()
