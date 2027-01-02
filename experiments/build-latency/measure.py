"""Time a clean build, a build without changes and a build after a one-line edit of the skill's template."""
import json
import os
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TEMPLATE = ROOT / "skills/blood-boot/template"
ROUNDS = 3
CHECK, TEST = ["check"], ["test"]
DEVELOPMENT, RELEASE = (["build", *option, "app.main", "-o", "server"] for option in (["--dev"], []))
# What runs on a new project and again without changes, and what runs after the edit.
CASES = [
    ([CHECK], [CHECK]),
    ([TEST], [TEST]),
    ([TEST], [CHECK, TEST]),
    ([CHECK, TEST], [TEST]),
    ([CHECK, TEST], [CHECK, TEST]),
    ([DEVELOPMENT], [DEVELOPMENT]),
    ([RELEASE], [RELEASE]),
]


def label(commands):
    return f"`{' && '.join(' '.join(['blood', *command]) for command in commands)}`".replace(" app.main -o server", "")


def main(compiler):
    results = []
    with tempfile.TemporaryDirectory() as temporary:
        # Downloads are not part of a build, so every round starts with the packages and nothing else.
        packages = Path(temporary, "packages")
        environment = {**os.environ, "XDG_CACHE_HOME": str(packages)}
        seed = Path(temporary, "seed")
        shutil.copytree(TEMPLATE, seed)
        subprocess.run([compiler, "pkg", "lock"], cwd=seed, env=environment, check=True, timeout=600)
        for index, (first, after_edit) in enumerate(CASES):
            times = {"clean": [], "no change": [], "one line": []}
            for attempt in range(ROUNDS):
                work = Path(temporary, f"{index}-{attempt}")
                project, cache = work / "project", work / "cache"
                shutil.copytree(seed, project)
                shutil.copytree(packages / "blood/v1/pkgs", cache / "blood/v1/pkgs")

                def timed(kind, commands):
                    start = time.perf_counter()
                    for command in commands:
                        done = subprocess.run([compiler, *command], cwd=project, env={**environment, "XDG_CACHE_HOME": str(cache)},
                                              capture_output=True, text=True, timeout=600)
                        assert done.returncode == 0, done.stdout + done.stderr
                    times[kind].append(time.perf_counter() - start)

                timed("clean", first)
                timed("no change", first)
                source = project / "app/notes.blood"
                text = source.read_text()
                # The longest note changes from 200 to 300 characters, when it is created and when it changes.
                assert text.count('problems.text("text", input.text, 200)') == 2
                source.write_text(text.replace('problems.text("text", input.text, 200)', 'problems.text("text", input.text, 300)'))
                timed("one line", after_edit)
                shutil.rmtree(work)
            results.append({kind: [round(value, 3) for value in values] for kind, values in times.items()})
    print("| First | Clean | No change | After the edit | One line changed |\n|---|---|---|---|---|")
    for (first, after_edit), times in zip(CASES, results):
        clean, same, edited = (f"{statistics.median(values):.2f} s ({min(values):.2f} to {max(values):.2f})" for values in times.values())
        print(f"| {label(first)} | {clean} | {same} | {label(after_edit)} | {edited} |")
    print(json.dumps(results))


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
