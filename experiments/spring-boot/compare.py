"""Check that template-postgres and its Spring Boot twin behave the same, and measure both with --measure.

The template also runs with every part that a request can pass, from complete/.
Needs Blood, Maven, Java 21, psql and an empty PostgreSQL database in DATABASE_URL.
Measuring takes about 25 minutes and needs Linux, Java 25 for the AOT cache, and wrk. --collector adds a run that sends telemetry."""
import argparse
import http.client
import json
import os
import re
import resource
import shutil
import socket
import statistics
import subprocess
import tempfile
import time
from functools import partial
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ROUNDS, CLIENTS = 3, 32


def template(compiler, work, complete=False):
    """template-postgres with the modules of this checkout, or with all of their layers."""
    blood = work / ("complete" if complete else "blood")
    shutil.copytree(ROOT / "skills/blood-boot/template-postgres", blood)
    shutil.copytree(ROOT / "packages", blood / "packages")
    if complete:
        shutil.copytree(HERE / "complete", blood / "app", dirs_exist_ok=True)
        api, first = blood / "app/api.blood", "Notes.migration(1),"
        assert first in api.read_text(), f"{api} has no {first}"
        api.write_text(api.read_text().replace(first, f'{first} sql.Migration {{ version: 2, name: "sessions", up: boot.login.TABLE }},'))
    for name, old, new in (("app/package.blood", r"source: \.Git \{[^}]*\}, ", ""),
                           ("workspace.blood", r'\["app"\]', '["app", "packages/*"]')):
        file = blood / name
        file.write_text(re.sub(old, new, file.read_text()))
    subprocess.run([compiler, "pkg", "lock"], cwd=blood, check=True, timeout=300)
    return blood


def downloads_only(blood, work):
    """Empties the compiler's cache except for the downloads, or the first build would use what earlier ones left."""
    packages, cache = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache"), "blood/v1/pkgs"), work / "cache"
    shutil.rmtree(cache, ignore_errors=True)
    shutil.rmtree(blood / ".blood", ignore_errors=True)
    (blood / "server").unlink(missing_ok=True)
    shutil.copytree(packages, cache / "blood/v1/pkgs")
    return {"XDG_CACHE_HOME": str(cache)}


def build(compiler, work, measuring):
    blood, complete, spring = template(compiler, work), template(compiler, work, True), work / "spring"
    shutil.copytree(HERE, spring, ignore=shutil.ignore_patterns("target", "__pycache__"))
    blood_build, spring_build = [compiler, "build", "app.main", "-o", "server"], ["mvn", "-q", "-B", "package"]
    seconds(blood_build, blood)  # These also download what they need.
    seconds(blood_build, complete)
    seconds(spring_build, spring)
    if measuring:
        builds("Blood Boot", blood_build, lambda: downloads_only(blood, work), blood, blood / "app/notes.blood", XDG_CACHE_HOME=str(work / "cache"))
        builds("Spring Boot", spring_build, lambda: shutil.rmtree(spring / "target"), spring, spring / "src/main/java/app/Application.java")
    for name, server in (("Blood Boot", blood / "server"), ("all parts", complete / "server")):
        print(f"{name}: {server.stat().st_size / 1e6:.1f} MB binary", flush=True)
    return blood / "server", complete / "server", spring


def seconds(command, project, **environment):
    started = time.monotonic()
    subprocess.run(command, cwd=project, env={**os.environ, **environment}, check=True, timeout=600, stdout=subprocess.DEVNULL)
    return time.monotonic() - started


def builds(name, command, clean, project, source, **environment):
    """Three first builds, and three after an edit that changes an answer."""
    first, edits, text = [], [], source.read_text()
    assert "RETURNING id, text" in text, f"{source} has nothing to edit"
    for _ in range(3):
        clean()
        first.append(seconds(command, project, **environment))
    for number in range(3):
        source.write_text(text.replace("RETURNING id, text", f"RETURNING id, text || '{number}' AS text"))
        edits.append(seconds(command, project, **environment))
    source.write_text(text)
    seconds(command, project, **environment)
    shown = (f"{statistics.median(times):.1f} s ({min(times):.1f} to {max(times):.1f})" for times in (first, edits))
    print(f"{name}: first build {next(shown)}, build after an edit {next(shown)}", flush=True)


def record(spring, work, log):
    """Java's AOT cache, recorded while the app answers requests, so that it knows the busy code too."""
    subprocess.run(["java", "-Djarmode=tools", "-jar", "target/notes.jar", "extract", "--destination", "app"],
                   cwd=spring, check=True, timeout=120, stdout=subprocess.DEVNULL)
    with Server(["java", f"-XX:AOTCacheOutput={spring / 'app.aot'}", "-jar", spring / "app/notes.jar"], log) as server:
        server.call("POST", "/notes", {"text": "milk"})
        load(server, 10)
        load(server, 10, writes(work))
    assert (spring / "app.aot").exists(), "no AOT cache was written"


class Server:
    def __init__(self, command, log, **more):
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            self.port = probe.getsockname()[1]
        url = urlsplit(os.environ["DATABASE_URL"])
        environment = {**os.environ, "PORT": str(self.port), "API_TOKENS": "ada=ada-token,bob=bob-token",
                       "SPRING_DATASOURCE_URL": f"jdbc:postgresql://{url.hostname}:{url.port or 5432}{url.path}?{url.query}",
                       "SPRING_DATASOURCE_USERNAME": url.username, "SPRING_DATASOURCE_PASSWORD": url.password or "", **more}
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
        self.process.wait(timeout=120)

    def call(self, method, path, body=None, token="ada-token", scheme="Bearer", **more):
        client = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        headers = {"Content-Type": "application/json", **({"Authorization": f"{scheme} {token}"} if token else {}), **more}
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
        """Resident set size. It counts libraries in full that other processes use too."""
        return int(re.search(r"VmRSS:\s+(\d+)", Path(f"/proc/{self.process.pid}/status").read_text())[1]) * 1024 / 1e6

    def cpu_seconds(self):
        fields = Path(f"/proc/{self.process.pid}/stat").read_text().rsplit(")", 1)[1].split()
        return (int(fields[11]) + int(fields[12])) / os.sysconf("SC_CLK_TCK")


class Collected(Server):
    """Sends traces, logs and metrics to a collector, which throws them away."""
    def __init__(self, collector, command, log):
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            address = "127.0.0.1:%d" % probe.getsockname()[1]
        config = ROOT / "experiments/telemetry/collector.yaml"
        self.collector = subprocess.Popen([collector, "--config", config], env={"COLLECTOR": address, "RECEIVED": "/dev/null"}, stderr=subprocess.DEVNULL)
        time.sleep(3)
        super().__init__(command, log, OTEL_EXPORTER_OTLP_ENDPOINT=f"http://{address}")

    def __exit__(self, *_):
        super().__exit__()
        self.collector.kill()
        self.collector.wait()


def behavior(server):
    """Every answer, so that the two can be compared. Error bodies are left out, because each has its own."""
    seen = {}

    def note(what, *arguments, **options):
        status, body = server.call(*arguments, **options)
        seen[what] = [status, body.decode()] if status < 300 else status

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
    note("lower case bearer", "GET", "/notes/1", scheme="bearer")
    note("a page on another origin", "GET", "/notes/1", Origin="https://other.example")
    note("malformed body", "POST", "/notes", b"{")
    note("longest text", "POST", "/notes", {"text": "ş" * 200})
    for text in ("", "   ", "x" * 201, "a\0b", None, 5):
        note(f"text {str(text)[:8]!r}", "POST", "/notes", {"text": text})
    note("no text", "POST", "/notes", {})
    return seen


def sql(statement):
    subprocess.run(["psql", os.environ["DATABASE_URL"], "-qAt", "-v", "ON_ERROR_STOP=1", "-c", statement], check=True, timeout=60)


def writes(work):
    script = work / "write.lua"
    script.write_text("wrk.method = 'POST'\nwrk.body = '{\"text\":\"milk\"}'\nwrk.headers['Content-Type'] = 'application/json'\n")
    return script


def machine():
    """Seconds that all cores worked, and that finished child processes such as wrk used."""
    user, nice, system, _, _, irq, softirq = map(int, Path("/proc/stat").read_text().split("\n", 1)[0].split()[1:8])
    children = resource.getrusage(resource.RUSAGE_CHILDREN)
    return (user + nice + system + irq + softirq) / os.sysconf("SC_CLK_TCK"), children.ru_utime + children.ru_stime


def load(server, seconds, script=None):
    cpu, (busy, client) = server.cpu_seconds(), machine()
    out = subprocess.run(["wrk", "-t1", f"-c{CLIENTS}", f"-d{seconds}s", "--latency", "-H", "Authorization: Bearer ada-token",
                          *(["-s", script] if script else []), f"http://127.0.0.1:{server.port}/notes{'' if script else '/1'}"],
                         check=True, capture_output=True, text=True, timeout=seconds + 30).stdout
    assert "Non-2xx" not in out and "Socket errors" not in out, out
    value, unit = re.search(r"99%\s+([\d.]+)(us|ms|s)\b", out).groups()
    requests = int(re.search(r"(\d+) requests in", out)[1])
    busy_after, client_after = machine()
    return {"rps": float(re.search(r"Requests/sec:\s+([\d.]+)", out)[1]),
            "p99_ms": float(value) * {"us": 0.001, "ms": 1, "s": 1000}[unit],
            "cpu_us": (server.cpu_seconds() - cpu) / requests * 1e6,
            "machine_busy_%": (busy_after - busy) / seconds / os.cpu_count() * 100,
            "wrk_busy_%": (client_after - client) / seconds * 100}


def measure(command, work, log, serve=Server, warm=15):
    sql("TRUNCATE notes RESTART IDENTITY")
    with serve(command, log) as server:
        server.call("POST", "/notes", {"text": "milk"})
        result = {"start_ms": server.start_ms}
        time.sleep(2)
        result["idle_mb"] = server.memory_mb()
        result |= {f"cold_read_{key}": value for key, value in load(server, 2).items()}
        load(server, warm)
        result |= {f"read_{key}": value for key, value in load(server, 5).items()}
        load(server, warm, writes(work))
        result |= {f"write_{key}": value for key, value in load(server, 5, writes(work)).items()}
        result["loaded_mb"] = server.memory_mb()
    return result


def show(results):
    for key in next(iter(results.values()))[0]:
        print(f"{key:14}", *(f"{name}: {statistics.median(values):,.1f} ({min(values):,.1f} to {max(values):,.1f})"
              for name, rounds in results.items() for values in [[round[key] for round in rounds]]), sep=" | ")


def agree(variants, log):
    """Sends every variant the same requests and stops if one answers differently."""
    answers = {}
    for name, command in variants.items():
        sql("TRUNCATE notes RESTART IDENTITY")
        with Server(command, log) as server:
            answers[name] = behavior(server)
    first = next(iter(answers.values()))
    for name, seen in answers.items():
        different = {what: (first[what], seen[what]) for what in first if first[what] != seen[what]}
        assert not different, f"{name} differs: {different}"
    print(f"{len(first)} requests get the same statuses and successful answers from all of them", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("blood")
    parser.add_argument("--measure", action="store_true")
    parser.add_argument("--collector", help="path of the OpenTelemetry collector")
    arguments = parser.parse_args()
    with tempfile.TemporaryDirectory() as temporary:
        work = Path(temporary)
        blood, complete, spring = build(Path(arguments.blood).resolve(), work, arguments.measure)
        subprocess.run([complete, "migrate"], check=True, timeout=60)
        plain = ["java", "-jar", spring / "target/notes.jar"]
        cached, jar = ["java", f"-XX:AOTCache={spring / 'app.aot'}"], ["-jar", spring / "app/notes.jar"]
        variants = {"Blood Boot": [blood], "all parts": [complete], "Spring Boot": plain}
        if arguments.measure:
            variants |= {"virtual threads": [*plain, "--spring.threads.virtual.enabled=true"],
                         "AOT cache": [*cached, *jar],
                         "AOT cache, small heap": [*cached, "-XX:+UseSerialGC", "-Xmx128m", *jar]}
        with open(work / "log", "w") as log:
            if arguments.measure:
                record(spring, work, log)
            agree(variants, log)
            if not arguments.measure:
                return
            if arguments.collector:
                variants["all parts, telemetry"] = [complete]
            results = {name: [] for name in variants}
            for number in range(ROUNDS):
                for name in list(variants)[::1 if number % 2 == 0 else -1]:
                    serve = partial(Collected, arguments.collector) if name.endswith("telemetry") else Server
                    results[name].append(measure(variants[name], work, subprocess.DEVNULL, serve))
            show(results)


if __name__ == "__main__":
    main()
