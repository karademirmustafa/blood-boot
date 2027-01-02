"""Break one definition at a time and compare what the compiler refuses with what `blood show --callers` lists."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import test_skill  # noqa: E402

DEFINITION = re.compile(r'^(?:(?:pub|priv|shareable) )*(fn|struct|enum|const|service|layer|impl|type|test)\b ?("[^"]*"|[\w.]*)')


def blood(compiler, project, *command, may_fail=False):
    done = subprocess.run([compiler, *command], cwd=project, env={**os.environ, "BLOOD_PKG_ALLOW_LOCAL": "1"},
                          text=True, timeout=300, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    assert may_fail or done.returncode == 0, done.stdout
    return done.stdout


def changed(line, kind, name):
    """A new parameter breaks every call, a new name every other use."""
    if kind == "fn":
        return re.sub(r"(\bfn [\w.]+(?:<[^(]*>)?\()(\)?)", lambda m: f"{m[1]}extra: i64{m[2] or ', '}", line, count=1)
    return line.replace(f"{kind} {name}", f"{kind} {name}Changed", 1)


def measure(compiler, project, folder):
    blood(compiler, project, "check")
    sources = {str(path.relative_to(project)): path.read_text() for path in (project / folder).rglob("*.blood")
               if path.name != "package.blood"}
    for file, text in sources.items():
        unknown = [line for line in text.splitlines() if re.match(r"(?!namespace )[a-z]", line) and not DEFINITION.match(line)]
        assert not unknown, f"{file}: {unknown}"
    definitions = {file: [(number, match[1], match[2]) for number, line in enumerate(text.splitlines(), 1)
                          if (match := DEFINITION.match(line))] for file, text in sources.items()}

    def containing(file, line):
        return file, max((number for number, _, _ in definitions[file] if number <= line), default=0)

    def starting(file, line):  # The compiler points at the attributes above a definition.
        start = min(number for number, _, _ in definitions[file] if number >= line)
        assert all(not text or text[0] in "@/" for text in sources[file].splitlines()[line - 1:start - 1]), f"{file}:{line}"
        return file, start

    total = Counter()
    for file, text in sources.items():
        namespace = re.search(r"^namespace (\S+)", text, re.M)[1]
        for number, kind, name in definitions[file]:
            if kind not in ("fn", "struct", "enum", "const", "service", "layer") or name == "main":
                continue
            lines = text.splitlines(keepends=True)
            edited = changed(lines[number - 1], kind, name)
            assert edited != lines[number - 1], name
            lines[number - 1] = edited
            (project / file).write_text("".join(lines))
            output = blood(compiler, project, "check", "--all-errors", may_fail=True)
            (project / file).write_text(text)
            here = (file, number)
            broken = {containing(place, int(line)) for place, line in re.findall(r"(?:at|-->) ([\w/.-]+\.blood):(\d+)", output)
                      if place in sources} - {here}
            total.update({kind: 1, "changed": 1, "broken": len(broken)})
            for label, option in (("direct", []), ("all", ["--all"])):
                callers = json.loads(blood(compiler, project, "show", "--callers", *option, "--json", f"{namespace}.{name}"))["callers"]
                # Generated code has no line of its own.
                listed = {starting(c["file"], c["line"]) for c in callers if c["line"] and c["file"] in sources} - {here}
                total.update({f"{label} listed": len(listed), f"{label} found": len(listed & broken)})
                for place, line in sorted(broken - listed):
                    user = next(item[2] for item in definitions[place] if item[0] == line)
                    print(f"{label}: {namespace}.{name} misses {user} at {place}:{line}")
    return total


def main(compiler):
    with tempfile.TemporaryDirectory() as temporary:
        work = Path(temporary)
        modules = work / "modules"
        shutil.copytree(ROOT / "packages", modules / "packages")
        for file in ("workspace.blood", "package.lock"):
            shutil.copy(ROOT / file, modules)
        source, project = work / "source", work / "project"
        test_skill.publish(source)
        shutil.copytree(test_skill.SKILL / "template", project)
        manifest = project / "app/package.blood"
        manifest.write_text(manifest.read_text().replace(test_skill.URL, source.as_uri()))
        blood(compiler, project, "pkg", "lock")
        blood(compiler, project, "run", str(test_skill.SKILL / "add_resource.blood"), "--", "Task", "tasks", "title:text", "minutes:int")
        for label, folder, place in (("API with two resources", "app", project), ("Modules", "packages", modules)):
            print(label, dict(measure(compiler, place, folder)))


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
