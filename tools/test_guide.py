"""Follow docs/guide/first-api.md like a reader: run its commands, make its edits and compare its output."""
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

import test_skill

ROOT = Path(__file__).resolve().parents[1]
GUIDE = ROOT / "docs/guide/first-api.md"
SERVE = "API_TOKENS=ada=secret ./server"
# CI has installed the compiler before this test, so the first block is compared instead of run.
INSTALL = """git clone https://github.com/karademirmustafa/blood-boot.git
cd blood-boot
python3 tools/toolchain.py install .blood-toolchain
export PATH="$PWD/.blood-toolchain:$PATH"
"""
# What each command in the table of short loops must print.
SHORT_LOOPS = {
    "blood check": r"ok: check",
    'blood test -k "work with tasks"': r"picked=1 .*passed=1 ",
    "blood map app/tasks.blood --sig": r"service app\.Tasks\n",
    "blood show --callers --all app.Tasks.migration": r"app\.migrations +app/main\.blood:\d+ \(depth 1\)",
    "blood show --sig --docs boot.data.found": r"pub fn boot\.data\.found",
    "blood guide http": r"# HTTP",
}


class Reader:
    def __init__(self, folder, compiler):
        self.home, self.server = folder, None
        # The guide clones the repository as blood-boot and works in a folder next to it.
        (folder / "blood-boot").symlink_to(ROOT)
        self.project = folder / "my-api"
        self.source = folder / "source"
        test_skill.publish(self.source)
        self.environment = {**os.environ, "PATH": f"{compiler.parent}:{os.environ['PATH']}", "BLOOD_PKG_ALLOW_LOCAL": "1"}

    def run(self, command, expected=0):
        """The output as a reader sees it. None accepts any exit code."""
        folder = self.project if self.project.exists() else self.home / "blood-boot"
        done = subprocess.run(["bash", "-c", command], cwd=folder, env=self.environment, text=True, timeout=300,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        assert expected is None or done.returncode == expected, f"{command}\n{done.stdout}"
        return done.stdout

    def shell(self, block):
        for command in block.splitlines():
            if command.startswith("cp -r "):
                # A symlinked checkout would resolve .. elsewhere, so name the target in full.
                self.run(command.replace("../my-api", str(self.project)))
                # Use the modules of this checkout, not those already on main.
                manifest = self.project / "app/package.blood"
                manifest.write_text(manifest.read_text().replace(test_skill.URL, self.source.as_uri()))
            elif command == SERVE:
                self.serve()
            elif command != "cd ../my-api":
                self.run(command)

    def serve(self):
        self.stop()
        self.server = subprocess.Popen(["bash", "-c", f"exec env {SERVE}"], cwd=self.project, env=self.environment)
        for _ in range(100):
            try:
                urllib.request.urlopen("http://127.0.0.1:8080/healthz", timeout=5)
                assert self.server.poll() is None, "port 8080 is taken by another program"
                return
            except urllib.error.URLError:
                time.sleep(0.1)
        raise AssertionError("the server did not start")

    def stop(self):
        if self.server:
            self.server.terminate()
            assert self.server.wait(timeout=10) == 0
            self.server = None

    def console(self, block):
        before, *parts = re.split(r"^\$ ", block, flags=re.M)
        assert parts and not before, f"a console block must start with a command:\n{block}"
        for part in parts:
            command, _, output = part.partition("\n")
            refused = "error:" in output
            if command.startswith("curl "):
                command = command.replace("curl ", "curl -sS ", 1)
            seen = self.run(command, 1 if refused else 0)
            assert seen.strip() == output.strip(), f"{command}\nThe guide shows:\n{output}\nIt printed:\n{seen}"

    def insert(self, file, anchor, line, times):
        path = self.project / file
        text = path.read_text()
        found = re.findall(anchor, text, re.M)
        assert len(found) == times, f"{file}: expected {times} of {anchor}, found {len(found)}"
        path.write_text(re.sub(anchor, lambda match: match[0] + line, text, flags=re.M))


def main(compiler):
    text = GUIDE.read_text()
    blocks = re.findall(r"^```(\w+)\n(.*?)^```$", text, re.M | re.S)
    assert text.count("```") == 2 * len(blocks), "a code block has no language"
    assert blocks[0] == ("sh", INSTALL), "the installation changed: update INSTALL and the workflow"
    with tempfile.TemporaryDirectory() as temporary:
        reader = Reader(Path(temporary).resolve(), compiler)

        # The places are described in prose on the page, so keep both in step.
        def add_test(line):
            reader.insert("app/tasks_tests.blood", r'^.*ada, "\{\}"\).*\n', line, 1)
            assert "failed=1" in reader.run("blood test", None), "the new test should fail before the rule exists"

        edits = [add_test, lambda line: reader.insert("app/tasks.blood", r"^ *let title = .*\n", line, 2)]
        try:
            for kind, block in blocks[1:]:
                if kind == "blood":
                    edits.pop(0)(block)
                elif kind == "sh":
                    reader.shell(block)
                elif "input.minuts" in block:
                    source = reader.project / "app/tasks.blood"
                    right = source.read_text()
                    source.write_text(right.replace("input.minutes >= 1", "input.minuts >= 1", 1))
                    reader.console(block)
                    source.write_text(right)
                else:
                    reader.console(block)
            assert not edits, "the guide has fewer edits than this test"
            reader.stop()
        finally:
            if reader.server:
                reader.server.kill()
        commands = re.findall(r"^\|[^|]*\| `(blood [^`]+)` \|", text, re.M)
        assert commands == list(SHORT_LOOPS), commands
        for command, expected in SHORT_LOOPS.items():
            output = reader.run(command)
            assert re.search(expected, output), f"{command}\n{output}"
    print("The guide works as written")


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
