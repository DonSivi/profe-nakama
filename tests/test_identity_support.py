"""Helpers of the identity tests (no tests here): a scratch folder, a teacher's profile, crest images and a real job
with one document of every type, built by the plugin's own generators (grupo 9, part 1).

Scratch: tests make their folders with tempfile and remove them; when PROFE_NAKAMA_TEST_SCRATCH names a folder, they
are made there and never removed (a run that must leave nothing deleted).
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "plugins" / "profe-nakama" / "scripts"
FIXTURE = ROOT / "tests" / "fixtures" / "release-job"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(ROOT / "tests"))

os.environ["PROFE_NAKAMA_NO_REPORTS"] = "1"

from PIL import Image  # noqa: E402

PAVAS = "Colegio Técnico Profesional de Pavas"
LICEO_A = "Liceo Académico de Prueba A"
LICEO_B = "Liceo Académico de Prueba B"
ANA = "Ana Pérez Solís"
JUAN = "Juan Mora Vega"
TITLE = "Oportunidades de negocios"
SCRATCH = os.environ.get("PROFE_NAKAMA_TEST_SCRATCH")


def scratch(test):
    """A new folder for one test; (folder, cleanup) where cleanup removes it unless scratch is kept."""
    if SCRATCH:
        Path(SCRATCH).mkdir(parents=True, exist_ok=True)
        return Path(tempfile.mkdtemp(prefix="t-", dir=SCRATCH)), lambda: None
    folder = Path(tempfile.mkdtemp(prefix="identity-"))
    return folder, lambda: shutil.rmtree(folder, ignore_errors=True)


def make_png(path, color, size=(240, 200)):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", size, color).save(path)
    return path


_shared = {}


def shared_crest(name, color):
    """A crest image whose path stays the same for the whole run (job templates are keyed by it)."""
    import atexit
    if "folder" not in _shared:
        _shared["folder"], cleanup = scratch(None)
        atexit.register(cleanup)
    path = _shared["folder"] / f"{name}.png"
    return path if path.exists() else make_png(path, color)


def write_profile(home, docente, colegio, crest=None, **extra):
    """The teacher's profile in a hidden folder `home` (PROFE_NAKAMA_HOME)."""
    folder = Path(home) / "preferences"
    folder.mkdir(parents=True, exist_ok=True)
    data = {"docente": docente, "colegio": colegio, "escudo": str(crest) if crest else None}
    data.update(extra)
    (folder / "profile.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return folder / "profile.json"


class Sandbox:
    """A teacher's computer: a hidden folder (PROFE_NAKAMA_HOME) and a material folder, in a scratch folder."""

    def make_sandbox(self):
        self.tmp, self._cleanup = scratch(self)
        self.addCleanup(self._cleanup)
        self.addCleanup(lambda: os.environ.pop("PROFE_NAKAMA_HOME", None))
        self.home = self.tmp / "home"
        os.environ["PROFE_NAKAMA_HOME"] = str(self.home)
        self.material = self.tmp / "Material"
        self.material.mkdir()

    def new_computer(self, name):
        """Another computer: another hidden folder; returns its path (and uses it from now on)."""
        self.home = self.tmp / name
        os.environ["PROFE_NAKAMA_HOME"] = str(self.home)
        return self.home

    def started(self, title=TITLE):
        import topic
        info = topic.start(self.material, title)
        self.hidden = Path(info["hidden"])
        return self.hidden


def run_script(script, *args, cwd=None, home=None):
    env = dict(os.environ, PROFE_NAKAMA_NO_REPORTS="1")
    if home:
        env["PROFE_NAKAMA_HOME"] = str(home)
    return subprocess.run([sys.executable, str(SCRIPTS / script), *map(str, args)], capture_output=True, text=True,
                          env=env, cwd=cwd)


KINDS = {"antología": "antologia", "resumen": "resumen", "cuestionarios": "cuestionario", "practicas": "practica",
         "proyecto": "proyecto", "examen": "examen", "planeamiento": "planeamiento"}
_templates = {}


def job_template(docente, colegio, crest=None, record=True, forced=()):
    """A real job in a template folder (built once per run): the profile, the hidden folder and the material folder
    with one delivered document of every type. `record`: False builds a job of an earlier version (no identity
    record: the documents take the spec's values). `forced`: the fields («docente», «colegio») whose value the teacher
    forced past its cap (the profile's «forzado»)."""
    key = (docente, colegio, str(crest), record, tuple(forced))
    if key not in _templates:
        _templates[key] = _build_job(docente, colegio, crest, record, tuple(forced))
    return _templates[key]


def _place(src, dest, kind):
    import ownership
    import stamp
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dest)
    stamp.apply(dest, kind)
    ownership.write_record(dest, set(ownership.units(dest)))
    return dest


def _build_job(docente, colegio, crest, record, forced=()):
    import atexit

    import nakama
    import topic
    from test_exam_docx import BASE, EJECUCION, SELECCION
    root, cleanup = scratch(None)
    atexit.register(cleanup)
    home, material = root / "home", root / "Material"
    material.mkdir(parents=True)
    before = os.environ.get("PROFE_NAKAMA_HOME")
    os.environ["PROFE_NAKAMA_HOME"] = str(home)
    try:
        extra = {"forzado": {f: {"docente": docente, "colegio": colegio}[f] for f in forced}} if forced else {}
        write_profile(home, docente, colegio, crest, **extra)
        hidden = Path(topic.start(material, TITLE)["hidden"])
        for name in ("book.md", "anthology.json", "summary.json", "manifest.md", "tracker.md"):
            shutil.copy2(FIXTURE / name, hidden / name)
        for sub in ("practices", "project", "plan", "drafts"):
            (hidden / sub).mkdir(exist_ok=True)
        shutil.copy2(FIXTURE / "practices" / "practica-ra1.json", hidden / "practices")
        shutil.copy2(FIXTURE / "project" / "proyecto.json", hidden / "project")
        shutil.copy2(FIXTURE / "plan" / "plan.json", hidden / "plan")
        exam = dict(BASE, modalidad="ejecucion", total=7, partes=[SELECCION, EJECUCION])
        school = {} if record else {"colegio": colegio, "docente": docente, "escudo": str(crest) if crest else None}
        specs = {hidden / "anthology.json": school, hidden / "practices" / "practica-ra1.json": school,
                 hidden / "project" / "proyecto.json": school}
        for path, extra in specs.items():
            path.write_text(json.dumps(dict(json.loads(path.read_text(encoding="utf-8")), **extra), ensure_ascii=False),
                            encoding="utf-8")
        plan_path = hidden / "plan" / "plan.json"
        plan = json.loads(plan_path.read_text(encoding="utf-8"))
        if not record:
            plan["datos"].update(centro=colegio, docente=docente, escudo=str(crest) if crest else None)
        plan_path.write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
        (hidden / "exam.json").write_text(json.dumps(dict(exam, **{k: v for k, v in school.items()}),
                                                     ensure_ascii=False), encoding="utf-8")
        if record:
            import identity
            identity.start(material)
        outcome = next(r for r in json.loads((hidden / "anthology.json").read_text(encoding="utf-8"))["resultados"]
                       if r.get("temas"))
        flags = [] if record else ["--school", colegio] + (["--crest", str(crest)] if crest else [])
        drafts = hidden / "drafts"
        steps = [
            ("antología", f"Antología {TITLE}.docx", "anthology_docx.py", hidden / "book.md", hidden / "anthology.json", "{out}"),
            ("resumen", f"Resumen {TITLE}.docx", "summary_docx.py", drafts / "anthology.docx", hidden / "summary.json", "{out}"),
            ("cuestionarios", "Cuestionario RA1.docx", "questionnaire_docx.py", hidden / "book.md", "{out}", outcome["numero"],
             outcome["texto"], ",".join(map(str, outcome["temas"])), *flags),
            ("practicas/RA1", "Práctica 1 RA1 - Prueba.docx", "practice_docx.py", hidden / "practices" / "practica-ra1.json", "{out}"),
            ("examen", f"Examen {TITLE}.docx", "exam_docx.py", hidden / "exam.json", "{out}"),
            ("planeamiento", "Plan de práctica pedagógica.docx", "teaching_plan_docx.py", hidden / "plan" / "plan.json", "{out}"),
        ]
        for folder, name, script, *args in steps:
            out = drafts / name
            if script == "summary_docx.py":
                args[0] = drafts / f"Antología {TITLE}.docx"
            result = run_script(script, *[str(a).replace("{out}", str(out)) for a in args], cwd=hidden)
            assert result.returncode == 0, f"{script}: {result.stderr[-400:]}"
            kind = KINDS[folder.split("/")[0]]
            _place(out, material / folder / name, kind)
        result = run_script("project_docx.py", hidden / "project" / "proyecto.json", drafts / "proyecto", cwd=hidden)
        assert result.returncode == 0, f"project_docx.py: {result.stderr[-400:]}"
        group = sorted((drafts / "proyecto").glob("*.docx"))[0]
        _place(group, material / "proyecto" / group.name, "proyecto")
        nakama.save(material)
    finally:
        if before is None:
            os.environ.pop("PROFE_NAKAMA_HOME", None)
        else:
            os.environ["PROFE_NAKAMA_HOME"] = before
    return root


def delivered(material):
    """Every delivered Word document of a material folder, in order."""
    return sorted(p for p in Path(material).rglob("*.docx") if not p.name.startswith("~$"))


class JobSandbox(Sandbox):
    """A sandbox that starts from a copy of a template job (the computer that made it)."""

    def use_job(self, docente=ANA, colegio=LICEO_A, crest=None, record=True, forced=()):
        self.tmp, self._cleanup = scratch(self)
        self.addCleanup(self._cleanup)
        self.addCleanup(lambda: os.environ.pop("PROFE_NAKAMA_HOME", None))
        template = job_template(docente, colegio, crest, record, forced)
        shutil.copytree(template, self.tmp / "job")
        self.home = self.tmp / "job" / "home"
        self.material = self.tmp / "job" / "Material"
        os.environ["PROFE_NAKAMA_HOME"] = str(self.home)
        import nakama
        self.hidden = Path(nakama.hidden_of(self.material))
        return self.material
