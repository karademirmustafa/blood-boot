"""Check that template-postgres and its Spring Boot twin behave the same, and measure both with --measure.

Needs Blood, Maven, Java 21, psql and an empty PostgreSQL database in DATABASE_URL.
Measuring takes about ten minutes and needs Linux, Java 25 for the AOT cache, and wrk."""
import argparse
import http.client
import json
import os
import re
import shutil
import socket
import statistics
import subprocess
import tempfile
import time
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ROUNDS, CLIENTS = 3, 32


def build(compiler, work, measuring):
    blood, spring = work / "blood", work / "spring"
    shutil.copytree(ROOT / "skills/blood-boot/template-postgres", blood)
    shutil.copytree(ROOT / "packages", blood / "packages")
    for name, old, new in (("app/package.blood", r"source: \.Git \{[^}]*\}, ", ""),
                           ("workspace.blood", r'\["app"\]', '["app", "packages/*"]')):
        file = blood / name
        file.write_text(re.sub(old, new, file.read_text()))
    subprocess.run([compiler, "pkg", "lock"], cwd=blood, check=True, timeout=300)
    shutil.copytree(HERE, spring, ignore=shutil.ignore_patterns("target", "__pycache__"))
    if not measuring:
        subprocess.run([compiler, "build", "app.main", "-o", "server"], cwd=blood, check=True, timeout=300)
        subprocess.run(["mvn", "-q", "-B", "package"], cwd=spring, check=True, timeout=600)
        return blood / "server", spring
    timed("Blood Boot", [compiler, "build", "app.main", "-o", "server"], blood, blood / "app/main.blood")
    subprocess.run(["mvn", "-q", "-B", "package"], cwd=spring, check=True, timeout=600)  # Downloads what it needs.
    subprocess.run(["mvn", "-q", "-B", "clean"], cwd=spring, check=True, timeout=600)
    timed("Spring Boot", ["mvn", "-q", "-B", "package"], spring, spring / "src/main/java/app/Application.java")
    # As its documentation recommends: start once to record the classes, then start from that.
    for command in (["-Djarmode=tools", "-jar", "target/notes.jar", "extract", "--destination", "app"],
                    ["-XX:AOTCacheOutput=app.aot", "-Dspring.context.exit=onRefresh", "-jar", "app/notes.jar"]):
        subprocess.run(["java", *command], cwd=spring, check=True, timeout=120, capture_output=True,
                       env={**os.environ, "API_TOKENS": "ada=x", "SPRING_DATASOURCE_URL": "jdbc:postgresql:none"})
    return blood / "server", spring


def timed(name, command, project, source):
    """A first build, then the middle of three builds after an edit that changes an answer."""
    def seconds():
        started = time.monotonic()
        subprocess.run(command, cwd=project, check=True, timeout=600, stdout=subprocess.DEVNULL)
        return time.monotonic() - started

    first, edits, text = seconds(), [], source.read_text()
    for number in range(3):
        source.write_text(text.replace("RETURNING id, text", f"RETURNING id, text || '{number}' AS text"))
        edits.append(seconds())
    source.write_text(text)
    seconds()
    print(f"{name}: first build {first:.1f} s, build after an edit {statistics.median(edits):.1f} s", flush=True)


class Server:
    def __init__(self, command, log):
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            self.port = probe.getsockname()[1]
        url = urlsplit(os.environ["DATABASE_URL"])
        environment = {**os.environ, "PORT": str(self.port), "API_TOKENS": "ada=ada-token,bob=bob-token",
                       "SPRING_DATASOURCE_URL": f"jdbc:postgresql://{url.hostname}:{url.port or 5432}{url.path}?{url.query}",
                       "SPRING_DATASOURCE_USERNAME": url.username, "SPRING_DATASOURCE_PASSWORD": url.password or ""}
        started = time.monotonic()
        self.process = subprocess.Popen(command, env=environment, stdout=log, stderr=log)
        # A read that finds nothing is the first answer that needs the database.
        while self.status("GET", "/notes/999999999") != 404:
            assert self.process.poll() is None and time.monotonic() - started < 60, f"{command} did not start"
            time.sleep(0.002)
        self.start_ms = (time.monotonic() - started) * 1000

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.process.terminate()
        self.process.wait(timeout=30)

    def call(self, method, path, body=None, token="ada-token"):
        client = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        headers = {"Content-Type": "application/json", **({"Authorization": f"Bearer {token}"} if token else {})}
        try:
            client.request(method, path, body if isinstance(body, (bytes, type(None))) else json.dumps(body), headers)
            response = client.getresponse()
            return response.status, response.read()
        finally:
            client.close()

    def status(self, *arguments):
        try:
            return self.call(*arguments)[0]
        except OSError:
            return None

    def memory_mb(self):
        """Proportional set size: what the process adds to the machine."""
        return int(re.search(r"^Pss:\s+(\d+)", Path(f"/proc/{self.process.pid}/smaps_rollup").read_text(), re.M)[1]) * 1024 / 1e6

    def cpu_seconds(self):
        fields = Path(f"/proc/{self.process.pid}/stat").read_text().rsplit(")", 1)[1].split()
        return (int(fields[11]) + int(fields[12])) / os.sysconf("SC_CLK_TCK")


def behavior(server):
    """Every answer, so that the two can be compared. Error bodies are left out, because each has its own."""
    seen = {}

    def note(what, *arguments, **options):
        status, body = server.call(*arguments, **options)
        seen[what] = [status, json.loads(body)] if status < 300 and body.startswith(b"{") else status

    note("create", "POST", "/notes", {"text": "  milk "})
    note("read", "GET", "/notes/1")
    note("read as another user", "GET", "/notes/1", token="bob-token")
    note("read a missing note", "GET", "/notes/99")
    note("read a word", "GET", "/notes/milk")
    note("unknown path", "GET", "/other")
    note("health without a token", "GET", "/healthz", token=None)
    for what, token in (("no", None), ("a wrong", "wrong")):
        note(f"read with {what} token", "GET", "/notes/1", token=token)
        note(f"malformed body with {what} token", "POST", "/notes", b"{", token=token)
    note("malformed body", "POST", "/notes", b"{")
    note("longest text", "POST", "/notes", {"text": "ş" * 200})
    for text in ("", "   ", "x" * 201, None, 5):
        note(f"text {str(text)[:8]!r}", "POST", "/notes", {"text": text})
    note("no text", "POST", "/notes", {})
    return seen


def sql(statement):
    subprocess.run(["psql", os.environ["DATABASE_URL"], "-qAt", "-v", "ON_ERROR_STOP=1", "-c", statement], check=True, timeout=60)


def load(server, seconds, script=None):
    before = server.cpu_seconds()
    out = subprocess.run(["wrk", "-t1", f"-c{CLIENTS}", f"-d{seconds}s", "--latency", "-H", "Authorization: Bearer ada-token",
                          *(["-s", script] if script else []), f"http://127.0.0.1:{server.port}/notes{'' if script else '/1'}"],
                         check=True, capture_output=True, text=True, timeout=seconds + 30).stdout
    assert "Non-2xx" not in out and "Socket errors" not in out, out
    value, unit = re.search(r"99%\s+([\d.]+)(us|ms|s)\b", out).groups()
    requests = int(re.search(r"(\d+) requests in", out)[1])
    return {"rps": float(re.search(r"Requests/sec:\s+([\d.]+)", out)[1]),
            "p99_ms": float(value) * {"us": 0.001, "ms": 1, "s": 1000}[unit],
            "cpu_us": (server.cpu_seconds() - before) / requests * 1e6}


def measure(command, work, log):
    script = work / "write.lua"
    script.write_text("wrk.method = 'POST'\nwrk.body = '{\"text\":\"milk\"}'\nwrk.headers['Content-Type'] = 'application/json'\n")
    sql("TRUNCATE notes RESTART IDENTITY")
    with Server(command, log) as server:
        server.call("POST", "/notes", {"text": "milk"})
        result = {"start_ms": server.start_ms}
        time.sleep(2)
        result["idle_mb"] = server.memory_mb()
        result |= {f"cold_read_{key}": value for key, value in load(server, 2).items()}
        load(server, 15)
        result |= {f"read_{key}": value for key, value in load(server, 5).items()}
        load(server, 5, script)
        result |= {f"write_{key}": value for key, value in load(server, 5, script).items()}
        result["loaded_mb"] = server.memory_mb()
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("blood")
    parser.add_argument("--measure", action="store_true")
    arguments = parser.parse_args()
    with tempfile.TemporaryDirectory() as temporary:
        work = Path(temporary)
        blood, spring = build(Path(arguments.blood).resolve(), work, arguments.measure)
        subprocess.run([blood, "migrate"], check=True, timeout=60)
        cached = ["java", f"-XX:AOTCache={spring / 'app.aot'}"]
        jar = ["-jar", spring / "app/notes.jar"]
        variants = {"Blood Boot": [blood], "Spring Boot": ["java", "-jar", spring / "target/notes.jar"]}
        if arguments.measure:
            variants |= {"AOT cache, virtual threads": [*cached, *jar, "--spring.threads.virtual.enabled=true"],
                         "AOT cache, small heap": [*cached, "-XX:+UseSerialGC", "-Xmx128m", *jar]}
        with open(work / "log", "w") as log:
            answers = {}
            for name, command in variants.items():
                sql("TRUNCATE notes RESTART IDENTITY")
                with Server(command, log) as server:
                    answers[name] = behavior(server)
            first = answers["Blood Boot"]
            for name, seen in answers.items():
                different = {what: (first[what], seen[what]) for what in first if first[what] != seen[what]}
                assert not different, f"{name} differs: {different}"
            print(f"{len(first)} requests get the same answers from all of them", flush=True)
            if not arguments.measure:
                return
            results = {name: [] for name in variants}
            for number in range(ROUNDS):
                for name in list(variants)[::1 if number % 2 == 0 else -1]:
                    results[name].append(measure(variants[name], work, subprocess.DEVNULL))
            for key in results["Blood Boot"][0]:
                print(f"{key:14}", *(f"{name}: {statistics.median(values):,.1f} ({min(values):,.1f} to {max(values):,.1f})"
                      for name, rounds in results.items() for values in [[round[key] for round in rounds]]), sep=" | ")


if __name__ == "__main__":
    main()
