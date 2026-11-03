"""Release check: rebuild a real job with the current generators and pass every document through the delivery gate.

Creator, 2026-11-02: «algo así NUNCA debería llegar a una versión estable». A check added to the gate that a generator
cannot satisfy blocks every teacher; unit tests of each check alone do not catch it. This tool rebuilds every document a
real job's hidden folder can rebuild (Antología, summary, questionnaires, practices, project, exam, plan) in a scratch
copy, never in the job, and runs scripts/deliver.py's checks on each; then runs kuma's cleanup on another copy. Any
«NO APROBADO», «NO SE ARMÓ» or «FALLÓ» blocks the release.

Usage: PYTHONPATH=<python components> python3 tools/release_check.py <topic's hidden folder> [<more hidden folders>]
Exit 0 when every rebuilt document is approved, 1 otherwise.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "plugins" / "profe-nakama" / "scripts"
sys.path.insert(0, str(SCRIPTS))


def run(script, *args, env=None):
    r = subprocess.run([sys.executable, str(SCRIPTS / script), *map(str, args)], capture_output=True, text=True,
                       env=env)
    return r.returncode == 0, (r.stderr or r.stdout).strip().splitlines()[-3:]


def builds(job, out):
    """(kind, name, built, detail) for every document the job's files can rebuild."""
    book, spec = job / "book.md", job / "anthology.json"
    if book.is_file() and spec.is_file():
        anthology = out / "Antología.docx"
        ok, detail = run("anthology_docx.py", book, spec, anthology)
        yield "antologia", anthology, ok, detail
        if ok and (job / "summary.json").is_file():
            summary = out / "Resumen.docx"
            yield ("resumen", summary, *run("summary_docx.py", anthology, job / "summary.json", summary))
        data = json.loads(spec.read_text(encoding="utf-8"))
        school = ["--school", data["colegio"]] if data.get("colegio") else []
        if data.get("escudo") and Path(data["escudo"]).is_file():
            school += ["--crest", data["escudo"]]
        for outcome in data.get("resultados", []):
            if not outcome.get("temas"):   # an outcome whose themes robin has not written yet
                continue
            themes = ",".join(map(str, outcome["temas"]))
            q = out / f"Cuestionario RA{outcome['numero']}.docx"
            yield ("cuestionario", q, *run("questionnaire_docx.py", book, q, outcome["numero"], outcome["texto"], themes,
                                           *school))
    for practice in sorted((job / "practices").glob("*.json")):
        doc = out / f"{practice.stem}.docx"
        yield ("practica", doc, *run("practice_docx.py", practice, doc))
    if (job / "project" / "proyecto.json").is_file():
        folder = out / "proyecto"
        ok, detail = run("project_docx.py", job / "project" / "proyecto.json", folder)
        groups = sorted(folder.glob("*.docx")) if ok else []
        for doc in groups:
            yield "proyecto", doc, True, []
        if not groups:
            yield "proyecto", folder, False, detail or ["no se armó ningún grupo"]
    if (job / "exam" / "examen.json").is_file():
        doc = out / "Examen.docx"
        yield ("examen", doc, *run("exam_docx.py", job / "exam" / "examen.json", doc))
    if (job / "plan" / "plan.json").is_file():
        doc = out / "Plan.docx"
        yield ("planeamiento", doc, *run("teaching_plan_docx.py", job / "plan" / "plan.json", doc))


def check(job):
    """Print one line per rebuilt document; return how many failed."""
    import deliver
    failed = 0
    scratch = Path(tempfile.mkdtemp(prefix="release-check-"))
    try:
        copy = scratch / "job"
        shutil.copytree(job, copy, ignore=shutil.ignore_patterns("drafts", "backups", "images", "presentacion"))
        out = scratch / "out"
        out.mkdir()
        for kind, doc, built, detail in builds(copy, out):
            if not built:
                failed += 1
                print(f"NO SE ARMÓ {kind} {doc.name}: {' | '.join(detail)}")
                continue
            found = deliver.problems(doc, kind)
            failed += bool(found)
            print(f"{'NO APROBADO' if found else 'APROBADO'} {kind} {doc.name}")
            for group, items in found:
                for item in items:
                    print(f"   {group}: {item}")
        # Kuma cleans the temporary files of every approved stage: it must never fail (Beta 2026-11-02, note 17).
        # A copy under its own hidden folder (PROFE_NAKAMA_HOME): kuma sweeps only a folder under topics/.
        home = scratch / "home"
        kept = home / "topics" / job.name
        shutil.copytree(job, kept, ignore=shutil.ignore_patterns("images", "presentacion"))
        env = dict(os.environ, PROFE_NAKAMA_HOME=str(home))
        for step in (["review", "--topic", kept, "--json"], ["clean-safe", kept]):
            ok, detail = run("cleanup.py", *step, env=env)
            failed += not ok
            print(f"{'APROBADO' if ok else 'FALLÓ'} kuma {step[0]}" + ("" if ok else f": {' | '.join(detail)}"))
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    return failed


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(2)
    missing = [job for job in sys.argv[1:] if not Path(job).is_dir()]
    if missing:
        sys.exit(f"No existe: {', '.join(missing)}")
    failed = sum(check(Path(job)) for job in sys.argv[1:])
    print("LISTO PARA PUBLICAR" if not failed else f"NO SE PUEDE PUBLICAR: {failed} documento(s) con fallas")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
