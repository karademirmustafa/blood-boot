"""Time the lists that the resource generator writes, with 100,000 rows of one user. Needs Linux and wrk.

With --postgres, DATABASE_URL names an empty database, and psql must be installed."""
import contextlib
import os
import re
import shutil
import sqlite3
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import test_skill  # noqa: E402

LISTS = {
    "by id": "",
    "by id, half way": "?after=50000",
    "one value of 1,440": "?minutes=720",
    "by minutes, largest first": "?sort=-minutes",
    "by minutes, half way": "?sort=minutes&after=720",
    "done ones by id": "?done=true",
    "done ones by minutes": "?sort=minutes&done=true",
}


def fill(project, postgres, script):
    if postgres:
        subprocess.run(["psql", "-qw", "-v", "ON_ERROR_STOP=1", os.environ["DATABASE_URL"], "-c", script], check=True)
    else:
        with contextlib.closing(sqlite3.connect(project / "app.db")) as database:
            database.executescript(script)


def measure(project):
    with test_skill.serving(project, stderr=subprocess.DEVNULL) as (_, base):
        for name, query in LISTS.items():
            rates = []
            for _ in range(3):
                out = subprocess.run(["wrk", "-t2", "-c8", "-d2s", "-H", "Authorization: Bearer secret", f"{base}/tasks{query}"],
                                     check=True, capture_output=True, text=True).stdout
                assert "Non-2xx" not in out, out
                rates.append(float(re.search(r"Requests/sec:\s+([\d.]+)", out)[1]))
            print(f"  {name}: {statistics.median(rates):,.0f} ({min(rates):,.0f} to {max(rates):,.0f})", flush=True)


def main(compiler, postgres):
    with tempfile.TemporaryDirectory() as temporary:
        source, project = Path(temporary, "source"), Path(temporary, "project")
        test_skill.publish(source)
        shutil.copytree(test_skill.SKILL / ("template-postgres" if postgres else "template"), project)
        manifest = project / "app/package.blood"
        manifest.write_text(manifest.read_text().replace(test_skill.URL, source.as_uri()))
        test_skill.run(compiler, "run", test_skill.SKILL / "add_resource.blood", "--",
                       "Task", "tasks", "title:text", "done:bool:filter", "minutes:int:filter:sort", cwd=project)
        for command in (["pkg", "lock"], ["build", "app.main", "-o", "server"]):
            test_skill.run(compiler, *command, cwd=project)
        subprocess.run([project / "server", "migrate"], cwd=project, check=True)
        rows = "WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n WHERE i < 100000) SELECT"
        fill(project, postgres, "INSERT INTO tasks(owner, title, done, minutes) " + rows +
             (" 'ada', 'x', i % 3 = 0, (i * 7919) % 1440 FROM n; ANALYZE tasks" if postgres else " 'ada', 'x', i % 3 = 0, (i * 7919) % 1440 FROM n"))
        print("With the generated indexes, requests per second:")
        measure(project)
        fill(project, postgres, "DROP INDEX tasks_by_minutes")
        print("Without them:")
        measure(project)


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve(), "--postgres" in sys.argv[2:])
