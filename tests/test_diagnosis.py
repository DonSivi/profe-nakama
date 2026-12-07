"""Tests for scripts/diagnosis.py: the automatic part of chopper's diagnosis of a job folder (spec S5, S6).

Run: PROFE_NAKAMA_NO_REPORTS=1 <the plugin's Python> -m unittest discover -s tests
"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "plugins" / "profe-nakama" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from docx import Document  # noqa: E402

import language  # noqa: E402
import diagnosis  # noqa: E402
import ownership  # noqa: E402
import stamp  # noqa: E402

UNIT = "Redes de prueba"


def doc(path, spanish=True, kind=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    d = Document()
    for _ in range(30):   # enough text that no page is reported as nearly empty
        d.add_paragraph("Texto de prueba para el diagnóstico de un trabajo, con una línea completa de contenido.")
    d.save(path)
    if spanish:
        language.spanish(path)
    if kind:
        stamp.apply(path, kind)
    return path


def diagnose(job):
    result = subprocess.run([sys.executable, str(SCRIPTS / "diagnosis.py"), str(job), "--json"], capture_output=True, text=True)
    assert result.returncode in (0, 1), result.stderr
    return json.loads(result.stdout), result.returncode


def restamp(path, version):
    """Rewrite the version property in place, as if an earlier version had made the document."""
    import shutil
    import zipfile
    tmp = path.with_suffix(".tmp")
    with zipfile.ZipFile(path) as zin, zipfile.ZipFile(tmp, "w") as zout:
        for info in zin.infolist():
            data = zin.read(info.filename)
            if info.filename == "docProps/custom.xml":
                data = data.replace(stamp.plugin_version().encode(), version)
            zout.writestr(info, data)
    shutil.move(tmp, path)


def findings(report, category, name):
    cat = next(c for c in report["categorias"] if c["categoria"] == category)
    d = next(x for x in cat["documentos"] if Path(x["archivo"]).name == name)
    return [h["tipo"] for h in d["hallazgos"]]


class Diagnosis(unittest.TestCase):
    def setUp(self):
        self.job = Path(tempfile.mkdtemp()) / UNIT
        doc(self.job / "cuestionarios" / "Cuestionario RA1.docx", kind="cuestionario")
        doc(self.job / "cuestionarios" / "cuestionario-ra2.docx", kind="cuestionario")
        doc(self.job / "examen" / f"Examen {UNIT}.docx")
        doc(self.job / "planeamiento" / "Plan de práctica pedagógica.docx", spanish=False, kind="planeamiento")
        self.report, self.code = diagnose(self.job)

    def test_beta_comes_before_every_numbered_version(self):
        # creator, 2026-10-24: the manual run before 1.0.0 is stamped literally «beta»; 1.0.0 then updates its documents.
        self.assertLess(diagnosis.version_tuple("beta"), diagnosis.version_tuple("1.0.0"))
        self.assertLess(diagnosis.version_tuple("Alfa"), diagnosis.version_tuple("beta"))
        self.assertEqual(diagnosis.version_tuple("beta"), diagnosis.version_tuple("beta"))

    def test_reports_current_version(self):
        self.assertEqual(self.report["version_actual"], stamp.plugin_version())

    def test_clean_document_has_no_findings(self):
        self.assertEqual(findings(self.report, "cuestionarios", "Cuestionario RA1.docx"), [])

    def test_a_document_the_teacher_renamed_is_not_flagged(self):
        # Nota 106.3: the plugin delivers only catalog names (catalog.py), so another name is the teacher's doing.
        self.assertNotIn("nombre", findings(self.report, "cuestionarios", "cuestionario-ra2.docx"))

    def test_teacher_files_and_folders_in_the_material_are_not_listed(self):
        (self.job / "examen" / "mis notas.txt").write_text("notas del docente", encoding="utf-8")
        (self.job / "fotos del paseo").mkdir()
        report, _ = diagnose(self.job)
        listed = " ".join(h["detalle"] for h in report.get("fuera_de_lugar", []))
        self.assertNotIn("mis notas.txt", listed)
        self.assertNotIn("fotos del paseo", listed)

    def test_an_unstamped_document_is_the_teachers_and_gets_no_finding(self):
        # Nota 106.3: what the teacher did is approved, never reviewed; this one would fail the name and the text rules.
        path = doc(self.job / "examen" / "examen del docente.docx")
        d = Document(str(path)); d.add_paragraph("Tome el **póster** de San José."); d.save(str(path))
        report, _ = diagnose(self.job)
        self.assertEqual(findings(report, "examen", "examen del docente.docx"), [])
        cat = next(c for c in report["categorias"] if c["categoria"] == "examen")
        entry = next(x for x in cat["documentos"] if Path(x["archivo"]).name == "examen del docente.docx")
        self.assertTrue(entry["del_docente"])

    def test_with_a_record_only_the_plugins_paragraphs_are_reviewed(self):
        path = self.job / "cuestionarios" / "Cuestionario RA1.docx"
        ownership.write_record(path, ownership.units(path))   # delivered: every paragraph is the plugin's
        d = Document(str(path)); d.add_paragraph("Tome el **póster** de San José."); d.save(str(path))   # the teacher
        report, _ = diagnose(self.job)
        self.assertEqual(findings(report, "cuestionarios", "Cuestionario RA1.docx"), [])
        ownership.write_record(path, ownership.units(path))   # the same paragraph, made by the plugin
        report, _ = diagnose(self.job)
        self.assertIn("contenido", findings(report, "cuestionarios", "Cuestionario RA1.docx"))

    def test_a_stamped_document_without_a_record_is_reviewed_whole(self):
        path = self.job / "cuestionarios" / "Cuestionario RA1.docx"
        d = Document(str(path)); d.add_paragraph("Tome el **póster** de San José."); d.save(str(path))
        self.assertIsNone(ownership.read_record(path))
        report, _ = diagnose(self.job)
        self.assertIn("contenido", findings(report, "cuestionarios", "Cuestionario RA1.docx"))

    def test_document_not_marked_spanish_is_a_finding(self):
        self.assertIn("idioma", findings(self.report, "planeamiento", "Plan de práctica pedagógica.docx"))

    def test_old_version_is_information_not_a_finding(self):
        # Creator, nota 108: «Nada de rehacer, nada de castigar. Lo viejo se aprobó en su momento»: a document made
        # with an earlier version is reported apart, as information; it is not a finding and does not change the exit.
        job = Path(tempfile.mkdtemp()) / UNIT
        path = doc(job / "cuestionarios" / "Cuestionario RA1.docx", kind="cuestionario")
        restamp(path, b"Alfa")   # made before the current version
        report, code = diagnose(job)
        cat = next(c for c in report["categorias"] if c["categoria"] == "cuestionarios")
        entry = cat["documentos"][0]
        self.assertEqual(entry["hallazgos"], [])
        self.assertNotIn("version", findings(report, "cuestionarios", "Cuestionario RA1.docx"))
        self.assertEqual(entry["version_anterior"], f"hecho con la versión Alfa; la actual es {stamp.plugin_version()}")
        self.assertEqual(code, 0)
        text = subprocess.run([sys.executable, str(SCRIPTS / "diagnosis.py"), str(job)], capture_output=True, text=True)
        self.assertEqual(text.returncode, 0)
        self.assertIn("Cuestionarios: todo bien", text.stdout)
        self.assertIn("hecho con la versión Alfa", text.stdout)

    def test_current_version_has_no_earlier_version_information(self):
        job = Path(tempfile.mkdtemp()) / UNIT
        doc(job / "cuestionarios" / "Cuestionario RA1.docx", kind="cuestionario")
        report, code = diagnose(job)
        entry = report["categorias"][0]["documentos"][0]
        self.assertNotIn("version_anterior", entry)
        self.assertEqual((entry["hallazgos"], code), ([], 0))

    def test_a_document_the_teacher_moved_to_another_folder_is_not_flagged(self):
        # Nota 106.3: the plugin delivers each document in its own folder, so another folder is the teacher's doing.
        doc(self.job / "proyecto" / "Proyecto Grupo 1 - Redes.docx", kind="antologia")
        report, _ = diagnose(self.job)
        self.assertNotIn("tipo", findings(report, "proyecto", "Proyecto Grupo 1 - Redes.docx"))

    def test_broken_package_with_duplicate_parts_is_a_finding(self):
        import zipfile, shutil
        path = self.job / "cuestionarios" / "Cuestionario RA1.docx"
        tmp = path.with_suffix(".tmp")
        with zipfile.ZipFile(path) as zin, zipfile.ZipFile(tmp, "w") as zout:
            for info in zin.infolist():
                zout.writestr(info, zin.read(info.filename))
            zout.writestr("word/media/image9.png", b"x")
            zout.writestr("word/media/image9.png", b"y")
        shutil.move(tmp, path)
        report, _ = diagnose(self.job)
        self.assertIn("paquete", findings(report, "cuestionarios", "Cuestionario RA1.docx"))

    def test_a_folder_the_teacher_renamed_is_not_flagged(self):
        # Nota 106.3: the plugin creates its folders in lowercase, so «Practicas» is the teacher's doing.
        doc(self.job / "Practicas" / "RA1" / "Práctica 1 RA1 - El taller.docx", kind="practica")
        report, _ = diagnose(self.job)
        cat = next(c for c in report["categorias"] if c["categoria"] == "practicas")
        self.assertFalse(any(h["tipo"] == "carpeta" for h in cat["hallazgos"]))

    def test_text_rules_are_part_of_the_diagnosis(self):
        # Quality round (creator, 2026-10-20): AI-pattern case names and geographic names reach chopper's report.
        doc(self.job / "practicas" / "RA2" / "Práctica 1 RA2 - El enrutador de don Mario.docx", kind="practica")
        report, _ = diagnose(self.job)
        self.assertIn("contenido", findings(report, "practicas", "Práctica 1 RA2 - El enrutador de don Mario.docx"))

    def test_deck_rules_run_without_the_fonts_folder(self):
        from pptx import Presentation
        prs = Presentation()
        sl = prs.slides.add_slide(prs.slide_layouts[6])
        tb = sl.shapes.add_textbox(0, 0, 3000000, 500000)
        tb.text_frame.text = "ESPECIALIDAD"
        path = self.job / "presentaciones" / f"{UNIT}.pptx"
        path.parent.mkdir(parents=True, exist_ok=True)
        prs.save(path)
        stamp.apply(path, "presentacion")
        report, _ = diagnose(self.job)
        self.assertIn("presentacion", findings(report, "presentaciones", f"{UNIT}.pptx"))

    def test_a_content_slide_with_plain_text_is_reviewed_without_the_fonts_folder(self):
        """Verifier, 2026-12-07: the empty-space and bottom-margin checks measured text without the job's fonts and
        stopped chopper's review with an error; every check that measures text waits for the fonts."""
        import pptx_checks
        from pptx import Presentation
        prs = Presentation()
        sl = prs.slides.add_slide(prs.slide_layouts[6])
        sl._element.find("p:cSld", pptx_checks.NS).set("name", "recursos: ra:1")
        sl.shapes.add_textbox(0, 0, 3000000, 500000).text_frame.text = "ESPECIALIDAD"
        path = self.job / "presentaciones" / f"{UNIT}.pptx"
        path.parent.mkdir(parents=True, exist_ok=True)
        prs.save(path)
        stamp.apply(path, "presentacion")
        report, _ = diagnose(self.job)   # no Traceback: diagnose() asserts the exit code
        self.assertIn("presentaciones", json.dumps(report, ensure_ascii=False))

    def test_a_slide_the_teacher_added_does_not_count_in_the_deck_wide_rules(self):
        sys.path.insert(0, str(ROOT / "tests"))
        from test_deck_checks import SlideCounts
        path = self.job / "presentaciones" / f"{UNIT}.pptx"
        path.parent.mkdir(parents=True, exist_ok=True)
        SlideCounts.build(None, [5, 6, 6]).save(path)   # themes of 5, 6 and 6 content slides
        stamp.apply(path, "presentacion")
        ownership.write_record(path, ownership.units(path))
        from pptx import Presentation
        from test_deck_checks import text, slide
        prs = Presentation(str(path))
        text(slide(prs), "Título", "Kahoot 1", 72, 44, 1136, 66, 34)   # the teacher adds a quiz slide to theme 1: 6, 6, 6
        ids = prs.slides._sldIdLst
        ids.insert(7, ids[-1])
        prs.save(path)
        report, _ = diagnose(self.job)
        counts = [h for h in next(x for x in next(c for c in report["categorias"] if c["categoria"] == "presentaciones")
                                  ["documentos"])["hallazgos"] if "diapositivas de contenido" in h["detalle"]]
        self.assertEqual(counts, [])
        ownership.write_record(path, ownership.units(path))   # had the plugin made it, every theme at 6: copied
        report, _ = diagnose(self.job)
        counts = [h for h in next(x for x in next(c for c in report["categorias"] if c["categoria"] == "presentaciones")
                                  ["documentos"])["hallazgos"] if "diapositivas de contenido" in h["detalle"]]
        self.assertTrue(counts)

    def test_exit_code_signals_findings(self):
        self.assertEqual(self.code, 1)

    def test_categories_follow_the_job_order(self):
        order = [c["categoria"] for c in self.report["categorias"]]
        self.assertEqual(order, ["cuestionarios", "examen", "planeamiento"])


class JobOrder(unittest.TestCase):
    def test_the_report_follows_the_order_of_the_work(self):
        # creator, 2026-11-03: «Todo junto»: Antología, resumen y cuestionarios; la presentación; las prácticas; el
        # examen y el proyecto; el plan.
        self.assertEqual([name for name, _ in diagnosis.CATEGORIES],
                         ["antología", "resumen", "cuestionarios", "presentaciones", "practicas", "examen", "proyecto",
                          "planeamiento"])


if __name__ == "__main__":
    unittest.main()
