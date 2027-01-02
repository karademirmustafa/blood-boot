"""Check that the same API in several languages behaves like template-postgres, and measure all of them.

Needs Blood, Go, Rust, .NET 10, Node.js 26, Python 3.14, psql and an empty PostgreSQL database in DATABASE_URL.
--measure takes about 20 minutes, --builds about 6. Both need Linux, and the first also wrk."""
import argparse
import os
import shutil
import statistics
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "spring-boot"))
import compare as shared  # noqa: E402

ROUNDS = 3
# Seconds. .NET needed 6 to reach its full speed.
WARM = 8


class Processes(shared.Server):
    """Counts the processes that the first one starts too."""

    def tree(self):
        parents = {}
        for stat in Path("/proc").glob("[0-9]*/stat"):
            try:
                parents.setdefault(int(stat.read_text().rsplit(")", 1)[1].split()[1]), []).append(int(stat.parent.name))
            except OSError:
                pass  # It ended in the meantime.
        found = [self.process.pid]
        for process in found:
            found += parents.get(process, [])
        return found

    def memory_mb(self):
        """Proportional set size: memory that several processes share is divided among them."""
        return sum(int(Path(f"/proc/{process}/smaps_rollup").read_text().split("Pss:")[1].split()[0]) for process in self.tree()) * 1024 / 1e6

    def cpu_seconds(self):
        return sum(sum(map(int, Path(f"/proc/{process}/stat").read_text().rsplit(")", 1)[1].split()[11:13]))
                   for process in self.tree()) / os.sysconf("SC_CLK_TCK")


def prepare(blood, work):
    """Builds everything and returns the commands to start, and for each language its build, its source and what to delete before a first build."""
    boot = shared.template(blood, work)
    for name in ("blood", "go", "rust", "dotnet", "node", "python"):
        ignore = shutil.ignore_patterns("target", "bin", "obj", "node_modules", "__pycache__")
        shutil.copytree(HERE / name, work / ("plain" if name == "blood" else name), ignore=ignore)
    plain, rust, net = work / "plain", work / "rust", work / "dotnet"
    os.environ["GOCACHE"] = str(work / "go-cache")
    compile_blood = [blood, "build", "app.main", "-o", "server"]
    publish = ["dotnet", "publish", "-c", "Release", "--nologo", "-v", "q"]
    native = [*publish, "-r", "linux-x64", "-p:PublishAot=true", "-o", "native"]
    builds = {
        "Blood Boot": (compile_blood, boot, "app/notes.blood", []),
        "plain Blood": (compile_blood, plain, "app/main.blood", []),
        "Go": (["go", "build", "-o", "notes", "."], work / "go", "main.go", [work / "go-cache"]),
        "Rust": (["cargo", "build", "--release", "--locked", "-q"], rust, "src/main.rs", [rust / "target"]),
        "Rust, default release profile": (["env", "CARGO_PROFILE_RELEASE_LTO=false", "CARGO_PROFILE_RELEASE_CODEGEN_UNITS=16", "cargo", "build", "--release", "--locked", "-q"],
                                          rust, "src/main.rs", [rust / "target"]),
        ".NET": ([*publish, "-o", "out"], net, "Program.cs", [net / "bin", net / "obj", net / "out"]),
        ".NET native": (native, net, "Program.cs", [net / "bin", net / "obj", net / "native"]),
    }
    python = work / "python/.venv/bin/python"
    # The two .NET builds share a folder, so they run one after the other.
    steps = [[(command, project)] for name, (command, project, *_) in builds.items() if not name.startswith((".NET", "Rust, "))]
    steps += [[(builds[name][0], net) for name in (".NET", ".NET native")],
              [(["npm", "ci", "--no-audit", "--no-fund", "--silent"], work / "node")],
              [(["python3.14", "-m", "venv", ".venv"], work / "python"),
               ([python, "-m", "pip", "install", "-q", "--require-hashes", "-r", "requirements.txt"], work / "python")]]
    with ThreadPoolExecutor() as pool:
        list(pool.map(lambda commands: [shared.seconds(*command) for command in commands], steps))
    node = ["node", work / "node/server.js"]
    return {
        "Blood Boot": [boot / "server"],
        "Blood Boot, 10 threads": ["env", "THREADS=10", boot / "server"],
        "plain Blood": [plain / "server"],
        "Go": [work / "go/notes"],
        "Rust": [rust / "target/release/notes"],
        ".NET": ["dotnet", net / "out/notes.dll"],
        ".NET native": [net / "native/notes"],
        "Node.js": node,
        "Node.js, 4 processes": ["env", "WORKERS=4", *node],
        "Python, 4 processes": ["env", "WEB_CONCURRENCY=4", python, work / "python/notes.py"],
    }, builds


def time_builds(builds, work):
    """One first build, and three after an edit that changes an answer."""
    for name, (command, project, file, delete) in builds.items():
        environment = shared.downloads_only(project, work) if "Blood" in name else {}
        for folder in delete:
            shutil.rmtree(folder, ignore_errors=True)
        if ".NET" in name:  # Its compiler keeps running between builds.
            shared.seconds(["dotnet", "build-server", "shutdown"], project)
        first, source, edits = shared.seconds(command, project, **environment), project / file, []
        text = source.read_text()
        assert "RETURNING id, text" in text
        for number in range(3):
            source.write_text(text.replace("RETURNING id, text", f"RETURNING id, text || '{number}' AS text"))
            edits.append(shared.seconds(command, project, **environment))
        source.write_text(text)
        print(f"{name}: first build {first:.1f} s, build after an edit {statistics.median(edits):.1f} s ({min(edits):.1f} to {max(edits):.1f})", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("blood")
    parser.add_argument("--measure", action="store_true")
    parser.add_argument("--builds", action="store_true")
    arguments = parser.parse_args()
    with tempfile.TemporaryDirectory() as temporary:
        work = Path(temporary)
        variants, builds = prepare(Path(arguments.blood).resolve(), work)
        subprocess.run([*variants["Blood Boot"], "migrate"], check=True, timeout=60)
        with open(work / "log", "w") as log:
            shared.agree(variants, log)
        for name, path in (("Blood Boot", variants["Blood Boot"][0]), ("plain Blood", variants["plain Blood"][0]), ("Go", variants["Go"][0]),
                           ("Rust", variants["Rust"][0]), (".NET native", variants[".NET native"][0])):
            print(f"{name}: program of {path.stat().st_size / 1e6:.1f} MB")
        if arguments.measure:
            results = {name: [] for name in variants}
            for number in range(ROUNDS):
                for name in list(variants)[::1 if number % 2 == 0 else -1]:
                    results[name].append(shared.measure(variants[name], work, subprocess.DEVNULL, Processes, WARM))
            shared.show(results)
        if arguments.builds:
            time_builds(builds, work)


if __name__ == "__main__":
    main()
