"""Check, test and build the example, and make sure that the guide quotes it exactly."""
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
GUIDE = HERE.parents[1] / "docs/guide/layers.md"


def main(compiler):
    code = "\n".join(path.read_text() for path in sorted((HERE / "app").glob("*.blood")))
    quotes = re.findall(r"^```blood\n(.*?)^```$", GUIDE.read_text(), re.M | re.S)
    assert quotes, "the guide quotes nothing"
    for quote in quotes:
        assert quote in code, f"{GUIDE.name} quotes code that the example does not have:\n{quote}"
    print(f"quotes: {len(quotes)}")
    with tempfile.TemporaryDirectory() as temporary:
        project = Path(temporary, "project")
        shutil.copytree(HERE, project)
        shutil.copytree(HERE.parents[1] / "packages", project / "packages")
        for command in (["check"], ["test"], ["build", "app.main", "-o", "server"]):
            done = subprocess.run([compiler, *command], cwd=project, capture_output=True, text=True, timeout=300)
            if done.returncode:
                raise SystemExit(done.stdout + done.stderr)
            print(done.stdout.strip().splitlines()[-1])


if __name__ == "__main__":
    main(str(Path(sys.argv[1]).resolve()))
