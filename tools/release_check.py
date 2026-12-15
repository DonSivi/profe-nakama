"""Release check: rebuild a real job with the current generators and pass every document through the delivery gate.

Creator, 2026-11-02: «algo así NUNCA debería llegar a una versión estable». A check added to the gate that a generator
cannot satisfy blocks every teacher; unit tests of each check alone do not catch it. This tool rebuilds every document a
real job's hidden folder can rebuild (Antología, summary, questionnaires, practices, project, exam, plan) in a scratch
copy, never in the job, and runs scripts/deliver.py's checks on each; then runs kuma's cleanup on another copy. It uses
no AI: only Python and the plugin's generators (creator, 2026-11-08).

Only a program that breaks blocks the release («FALLÓ»): a generator or a check that ends in a traceback, or kuma
failing. A document that today's rules refuse, by its generator or by the gate, is printed as information («con reglas
de hoy: …») and does not block: the plugin lives with material made with every version (creator, note 104: «que
encontre cosas que están mal porque son versiones viejas está bien y es lo esperado, pero eso no es un error»).

Without arguments it checks every real job on this computer (the hidden topic folders, the most recently changed first);
only when there is none, the anonymized copy of a real job in tests/fixtures/release-job/ (creator, 2026-11-08: «prefiero
que busque algo incluso reciente en la PC para probar, pero si no encuentra nada que use esa copia anonimizada»).

It also runs two real photo searches with common words («shop owner», «classroom») in Openverse and Wikimedia Commons
and blocks («FALLÓ») when one of them gives no candidate in either bank (creator, nota 55: find out before a teacher
does); it needs internet.

Usage: <the plugin's Python> tools/release_check.py [<topic's hidden folder> ...]
Exit 1 when a program breaks, 0 otherwise.
"""
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "plugins" / "profe-nakama" / "scripts"
FIXTURE = Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "release-job"
sys.path.insert(0, str(SCRIPTS))

import topic  # noqa: E402


def run(script, *args, env=None, cwd=None):
    """(ran, last lines, broke): broke when the program ended in a traceback or was killed, not when it refused."""
    r = subprocess.run([sys.executable, str(SCRIPTS / script), *map(str, args)], capture_output=True, text=True,
                       env=env, cwd=cwd)
    broke = r.returncode != 0 and (r.returncode < 0 or "Traceback (most recent call last)" in r.stderr)
    return r.returncode == 0, (r.stderr or r.stdout).strip().splitlines()[-3:], broke


def builds(job, out):
    """(kind, name, built, detail, broke) for every document the job's files can rebuild. The generators run inside the job,
    so a spec's path relative to its hidden folder (the anonymized copy's exam image) is found."""
    def make(script, *args):
        return run(script, *args, cwd=job)

    book, spec = job / "book.md", job / "anthology.json"
    if book.is_file() and spec.is_file():
        anthology = out / "Antología.docx"
        ok, detail, broke = make("anthology_docx.py", book, spec, anthology)
        yield "antologia", anthology, ok, detail, broke
        if ok and (job / "summary.json").is_file():
            summary = out / "Resumen.docx"
            yield ("resumen", summary, *make("summary_docx.py", anthology, job / "summary.json", summary))
        data = json.loads(spec.read_text(encoding="utf-8"))
        school = ["--school", data["colegio"]] if data.get("colegio") else []
        if data.get("escudo") and (job / data["escudo"]).is_file():   # a name beside the spec (an absolute path stays itself)
            school += ["--crest", str(job / data["escudo"])]
        for outcome in data.get("resultados", []):
            if not outcome.get("temas"):   # an outcome whose themes robin has not written yet
                continue
            themes = ",".join(map(str, outcome["temas"]))
            q = out / f"Cuestionario RA{outcome['numero']}.docx"
            yield ("cuestionario", q, *make("questionnaire_docx.py", book, q, outcome["numero"], outcome["texto"], themes,
                                           *school))
    for practice in sorted((job / "practices").glob("*.json")):
        doc = out / f"{practice.stem}.docx"
        yield ("practica", doc, *make("practice_docx.py", practice, doc))
    if (job / "project" / "proyecto.json").is_file():
        folder = out / "proyecto"
        ok, detail, broke = make("project_docx.py", job / "project" / "proyecto.json", folder)
        groups = sorted(folder.glob("*.docx")) if ok else []
        for doc in groups:
            yield "proyecto", doc, True, [], False
        if not groups:
            yield "proyecto", folder, False, detail or ["no se armó ningún grupo"], broke
    if (job / "exam" / "examen.json").is_file():
        doc = out / "Examen.docx"
        yield ("examen", doc, *make("exam_docx.py", job / "exam" / "examen.json", doc))
    if (job / "plan" / "plan.json").is_file():
        doc = out / "Plan.docx"
        yield ("planeamiento", doc, *make("teaching_plan_docx.py", job / "plan" / "plan.json", doc))


def check(job):
    """Print one line per rebuilt document; return how many programs broke."""
    import deliver
    failed = 0
    scratch = Path(tempfile.mkdtemp(prefix="release-check-"))
    try:
        copy = scratch / "job"
        shutil.copytree(Path(job).resolve(), copy, ignore=shutil.ignore_patterns("drafts", "backups", "presentacion"))  # images: the Antología rebuilds with them
        out = scratch / "out"
        out.mkdir()
        for kind, doc, built, detail, broke in builds(copy, out):
            if broke:
                failed += 1
                print(f"FALLÓ {kind} {doc.name}: {' | '.join(detail)}")
                continue
            if not built:   # its generator refused it with today's rules: information, never a block
                print(f"con reglas de hoy: {kind} {doc.name} no se arma: {' | '.join(detail)}")
                continue
            try:
                found = deliver.problems(doc, kind)
            except Exception as exc:   # a check that breaks is a program that breaks
                failed += 1
                print(f"FALLÓ el control de {kind} {doc.name}: {type(exc).__name__}: {exc}")
                continue
            if not found:
                print(f"APROBADO {kind} {doc.name}")
                continue
            print(f"con reglas de hoy: {kind} {doc.name} no pasaría la entrega")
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
            ok, detail, _ = run("cleanup.py", *step, env=env)
            failed += not ok
            print(f"{'APROBADO' if ok else 'FALLÓ'} kuma {step[0]}" + ("" if ok else f": {' | '.join(detail)}"))
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    return failed


def real_jobs():
    """Every hidden topic folder on this computer, the most recently changed first."""
    def changed(folder):
        return max((p.stat().st_mtime for p in folder.rglob("*")), default=folder.stat().st_mtime)
    return sorted((folder for folder, _ in topic.records()), key=changed, reverse=True)


def jobs_to_check(args):
    """The folders given, or the real jobs, or the anonymized copy when this computer has none."""
    if args:
        return [Path(job) for job in args]
    found = real_jobs()
    if found:
        print(f"Materiales de esta computadora: {', '.join(job.name for job in found)}")
        return found
    print("No hay materiales en esta computadora: se usa la copia anonimizada de tests/fixtures/release-job/")
    return [FIXTURE]


PHOTO_QUERIES = ("shop owner", "classroom")   # common 2-word searches a teacher's deck asks for (nota 55)
PHOTO_NEED = (960, 1080)   # a half-slide frame (640 × 720 design px) at 1.5 photo pixels per design pixel


def photos():
    """Programs that fail: each common search that gives no candidate in Openverse nor in Wikimedia Commons."""
    import free_images as fi
    failed = 0
    with tempfile.TemporaryDirectory(prefix="release-photos-") as tmp:
        for query in PHOTO_QUERIES:
            key, found = query.replace(" ", "-"), 0
            for bank, run in (("openverse", fi.openverse_search), ("commons", fi.commons_search)):
                folder = Path(tmp) / bank
                try:
                    with contextlib.redirect_stdout(io.StringIO()):
                        run(key, query, folder, need=PHOTO_NEED)
                    found += len(json.loads((folder / "candidates" / f"{key}.json").read_text(encoding="utf-8")))
                except (Exception, SystemExit):
                    pass
            if found:
                print(f"Fotos «{query}»: {found} candidatos")
            else:
                failed += 1
                print(f"FALLÓ fotos «{query}»: ningún candidato en Openverse ni en Wikimedia Commons")
    return failed


def main():
    missing = [job for job in sys.argv[1:] if not Path(job).is_dir()]
    if missing:
        sys.exit(f"No existe: {', '.join(missing)}")
    failed = 0
    for job in jobs_to_check(sys.argv[1:]):
        print(f"== {job.name}")
        failed += check(job)
    failed += photos()
    print("LISTO PARA PUBLICAR" if not failed else f"NO SE PUEDE PUBLICAR: {failed} programa(s) que fallan")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
