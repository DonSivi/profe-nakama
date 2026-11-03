"""Tests for scripts/diagnosis.py: the automatic part of chopper's diagnosis of a job folder (spec S5, S6).

Run: PYTHONPATH=<python components> python3 -m unittest discover -s tests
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

    def test_wrong_file_name_is_a_finding(self):
        self.assertIn("nombre", findings(self.report, "cuestionarios", "cuestionario-ra2.docx"))

    def test_unstamped_document_has_unknown_version(self):
        self.assertIn("version", findings(self.report, "examen", f"Examen {UNIT}.docx"))

    def test_document_not_marked_spanish_is_a_finding(self):
        self.assertIn("idioma", findings(self.report, "planeamiento", "Plan de práctica pedagógica.docx"))

    def test_old_version_is_a_finding(self):
        path = self.job / "cuestionarios" / "Cuestionario RA1.docx"
        xml_path = path  # restamp with an older version by editing the property directly
        import zipfile, shutil
        tmp = path.with_suffix(".tmp")
        with zipfile.ZipFile(path) as zin, zipfile.ZipFile(tmp, "w") as zout:
            for info in zin.infolist():
                data = zin.read(info.filename)
                if info.filename == "docProps/custom.xml":
                    data = data.replace(stamp.plugin_version().encode(), b"Alfa")   # made before the current version
                zout.writestr(info, data)
        shutil.move(tmp, xml_path)
        report, _ = diagnose(self.job)
        self.assertIn("version", findings(report, "cuestionarios", "Cuestionario RA1.docx"))

    def test_document_stamped_for_another_category_is_a_finding(self):
        doc(self.job / "proyecto" / "Proyecto Grupo 1 - Redes.docx", kind="antologia")
        report, _ = diagnose(self.job)
        self.assertIn("tipo", findings(report, "proyecto", "Proyecto Grupo 1 - Redes.docx"))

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

    def test_folder_name_with_capitals_is_a_finding(self):
        doc(self.job / "Practicas" / "RA1" / "Práctica 1 RA1 - El taller.docx", kind="practica")
        report, _ = diagnose(self.job)
        cat = next(c for c in report["categorias"] if c["categoria"] == "practicas")
        self.assertTrue(any(h["tipo"] == "carpeta" for h in cat["hallazgos"]))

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
        report, _ = diagnose(self.job)
        self.assertIn("presentacion", findings(report, "presentaciones", f"{UNIT}.pptx"))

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
