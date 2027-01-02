"""Test the typed queries and check that the compiler refuses wrong ones. With --measure, also time them."""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
WRONG = {
    "a value of another type": ('boot.query.eq(Task.c().minutes, "long")', "expected `i64`, found `str`"),
    "a column that does not exist": ('boot.query.eq(Task.c().titel, "milk")', "did you mean `title`"),
    "NULL in a column that has none": ("boot.query.eq(Task.c().title, .None)", "type_mismatch"),
    "a join of an id and a text": ("boot.query.same(Task.c().project_id, Project.c().name)", "type_mismatch"),
}


def main(compiler, measure):
    with tempfile.TemporaryDirectory() as temporary:
        project = Path(temporary, "project")
        shutil.copytree(HERE, project)
        shutil.copytree(HERE.parents[1] / "packages/query", project / "query")

        def blood(*command):
            return subprocess.run([compiler, *command], cwd=project, capture_output=True, text=True, timeout=300)

        for command in (["check"], ["test"]):
            done = blood(*command)
            if done.returncode:
                raise SystemExit(done.stdout + done.stderr)
            print(done.stdout.strip().splitlines()[-1])
        for case, (query, reason) in WRONG.items():
            (project / "app/wrong.blood").write_text(f"namespace app\n\nfn wrong() -> sql.Query {{ {query} }}\n")
            done = blood("check")
            text = done.stdout + done.stderr
            if not done.returncode or reason not in text or "1 definition(s) refused" not in text:
                raise SystemExit(f"{case}: expected a refusal with {reason}\n{text}")
            print(f"refused: {case}")
        (project / "app/wrong.blood").unlink()
        if measure:
            subprocess.run([compiler, "build", "app.main", "-o", "server"], cwd=project, check=True, timeout=300)
            subprocess.run([project / "server"], check=True, timeout=300)


if __name__ == "__main__":
    main(str(Path(sys.argv[1]).resolve()), "--measure" in sys.argv[2:])
