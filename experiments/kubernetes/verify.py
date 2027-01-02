"""Run template-postgres on a local Kubernetes cluster and release new versions under load. Needs docker, kind and kubectl."""
import http.client
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
# The name of the cluster and the images. New each time, so that nothing of yours is replaced or deleted.
NAME = f"blood-boot-{uuid.uuid4().hex[:8]}"
POSTGRES = "postgres:16-alpine@sha256:e7642ac3e515e24afb33f63eb6a21f3326e4c0ae6110129f5ef206ee48502c93"
CLIENTS = 16
# Long enough for the readiness probe to give up.
OUTAGE = 15
IMAGES = [f"{NAME}:{tag}" for tag in (1, 2, "postgres")]


def run(*command, cwd=None, text=None, timeout=300):
    done = subprocess.run(command, cwd=cwd, input=text, capture_output=True, text=True, timeout=timeout)
    assert done.returncode == 0, f"{command}: {done.stdout[-2000:]}{done.stderr[-2000:]}"
    return done.stdout.strip()


def kubectl(*arguments, text=None):
    return run("kubectl", *arguments, text=text, timeout=150)


def expect(what, got, wanted):
    assert got == wanted, f"{what}: {got!r} instead of {wanted!r}"
    print(f"{what}: {got}", flush=True)


def build(compiler, work):
    """The template with the modules of this checkout, as two images that differ only in their label."""
    project = work / "project"
    shutil.copytree(ROOT / "skills/blood-boot/template-postgres", project)
    shutil.copytree(ROOT / "packages", project / "packages")
    for name, old, new in (("app/package.blood", r"source: \.Git \{[^}]*\}, ", ""),
                           ("workspace.blood", r'\["app"\]', '["app", "packages/*"]')):
        file = project / name
        file.write_text(re.sub(old, new, file.read_text()))
    run(compiler, "pkg", "lock", cwd=project)
    for version in (1, 2):
        run("docker", "build", "-q", "--label", f"version={version}", "-t", f"{NAME}:{version}", project, timeout=600)
    # Built, not tagged: kind cannot load an image for several platforms of which only one is here.
    run("docker", "build", "-q", "-t", f"{NAME}:postgres", "-", text=f"FROM {POSTGRES}")


def manifest(name, version):
    return (HERE / name).read_text().replace("image: my-api:1", f"image: {NAME}:{version}").replace("migrate-1", f"migrate-{version}")


def release(version):
    kubectl("apply", "-f", "-", text=manifest("migrate.yaml", version))
    kubectl("wait", "--for=condition=complete", "--timeout=60s", f"job/my-api-migrate-{version}")
    kubectl("apply", "-f", "-", text=manifest("app.yaml", version))


def rolled_out():
    kubectl("rollout", "status", "deployment/my-api", "--timeout=120s")


def pods(field):
    return kubectl("get", "pods", "-l", "app=my-api", "-o", f"jsonpath={{.items[*]{field}}}").split()


def call(client, method="GET", path="/notes/1", body=None):
    client.request(method, path, body, {"Authorization": "Bearer secret", "Content-Type": "application/json"})
    response = client.getresponse()
    return response.status, response.read()


def answers(port, path="/notes/1"):
    """The status, or None without an answer."""
    client = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    try:
        return call(client, path=path)[0]
    except (OSError, http.client.HTTPException):
        return None
    finally:
        client.close()


def wait_until(what, done, seconds=60):
    started = time.monotonic()
    while not done():
        assert time.monotonic() - started < seconds, f"waited {seconds} s for {what}"
        time.sleep(0.2)
    print(f"{what}: after {time.monotonic() - started:.1f} s", flush=True)


class Load:
    """Half of the clients open a connection per request, the others keep theirs."""
    def __init__(self, port):
        self.port, self.stop, self.answers = port, threading.Event(), {False: Counter(), True: Counter()}
        self.pool = ThreadPoolExecutor(CLIENTS)
        self.jobs = [self.pool.submit(self.client, number % 2 == 1) for number in range(CLIENTS)]

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.stop.set()

    def client(self, keep):
        seen, client = Counter(), http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        while not self.stop.is_set():
            try:
                seen[call(client)[0]] += 1
            except (OSError, http.client.HTTPException) as error:
                seen[type(error).__name__] += 1
                client.close()
            if not keep:
                client.close()
            time.sleep(0.01)
        return keep, seen

    def report(self, during):
        self.stop.set()
        for job in self.jobs:
            keep, seen = job.result()
            self.answers[keep] += seen
        new, kept = self.answers[False], self.answers[True]
        print(f"answers during {during}: {dict(new)} on new connections, {dict(kept)} on kept ones", flush=True)
        assert set(new) == {200}, "a request on a new connection was lost"
        lost = kept.total() - kept[200]
        # A pod closes its connections when it stops, and both old pods do.
        assert kept[200] and lost <= (CLIENTS if during == "a release" else 0), f"{lost} requests on kept connections were lost"


def check(port):
    kubectl("create", "secret", "generic", "my-api", "--from-literal=API_TOKENS=ada=secret",
            "--from-literal=DATABASE_URL=postgres://postgres:local-test@postgres:5432/postgres?sslmode=disable&connect_timeout=3")
    kubectl("apply", "-f", "-", text=(HERE / "postgres.yaml").read_text().replace("postgres:test", f"{NAME}:postgres"))
    kubectl("rollout", "status", "deployment/postgres", "--timeout=120s")
    release(1)
    kubectl("patch", "service", "my-api", "-p", '{"spec":{"type":"NodePort","ports":[{"port":80,"nodePort":30080}]}}')
    rolled_out()
    wait_until("the first answer", lambda: answers(port, "/healthz") == 200)
    client = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    status, note = call(client, "POST", "/notes", '{"text":"milk"}')
    expect("first note", (status, json.loads(note)), (201, {"id": 1, "text": "milk"}))
    client.close()

    failing = manifest("migrate.yaml", 2).replace("backoffLimit: 3", "backoffLimit: 0").replace("[migrate]", "[wrong]")
    kubectl("apply", "-f", "-", text=failing)
    kubectl("wait", "--for=condition=failed", "--timeout=60s", "job/my-api-migrate-2")
    kubectl("delete", "job", "my-api-migrate-2")
    with Load(port) as load:
        started = time.monotonic()
        release(2)
        rolled_out()
        wait_until("the end of the old pods", lambda: len(pods(".metadata.name")) == 2)
        print(f"release took {time.monotonic() - started:.0f} s")
        load.report("a release")
    expect("images", set(pods(".spec.containers[0].image")), {f"{NAME}:2"})

    with Load(port) as load:
        kubectl("apply", "-f", "-", text=manifest("app.yaml", 2).replace("          envFrom", "          args: [wrong]\n          envFrom"))
        wait_until("the second crash of the new pod", lambda: set(pods(".status.containerStatuses[0].restartCount")) - {"0", "1"})
        expect("pods that serve", pods(".status.containerStatuses[0].ready").count("true"), 2)
        kubectl("rollout", "undo", "deployment/my-api")
        rolled_out()
        load.report("a version that crashes")

    kubectl("scale", "deployment/postgres", "--replicas=0")
    wait_until("the database stop", lambda: answers(port) == 503)
    time.sleep(OUTAGE)
    expect(f"answer after {OUTAGE} s without the database", answers(port), 503)
    expect("pods that are ready", pods(".status.containerStatuses[0].ready").count("true"), 2)
    kubectl("scale", "deployment/postgres", "--replicas=1")
    wait_until("the first read after the database is back", lambda: answers(port) == 200)
    expect("restarts of the app", set(pods(".status.containerStatuses[0].restartCount")), {"0"})

    run("docker", "exec", f"{NAME}-control-plane", "pkill", "-KILL", "-x", "server")
    wait_until("the restart of both pods", lambda: pods(".status.containerStatuses[0].restartCount") == ["1", "1"] and answers(port) == 200)


def main(compiler):
    with tempfile.TemporaryDirectory() as temporary:
        work = Path(temporary)
        os.environ["KUBECONFIG"] = str(work / "kubeconfig")
        try:
            build(compiler, work)
            run("kind", "create", "cluster", "--name", NAME, "--config", HERE / "kind.yaml", "--wait", "120s")
            run("kind", "load", "docker-image", "--name", NAME, *IMAGES)
            address = run("docker", "port", f"{NAME}-control-plane", "30080")
            check(int(address.rsplit(":", 1)[1]))
        except BaseException:
            for what in (["get", "pods,jobs"], ["describe", "pods"], ["logs", "-l", "app=my-api", "--tail=20"]):
                print(subprocess.run(["kubectl", *what], capture_output=True, text=True).stdout[-3000:])
            raise
        finally:
            subprocess.run(["kind", "delete", "cluster", "--name", NAME], timeout=120)
            subprocess.run(["docker", "rmi", *IMAGES], stdout=subprocess.DEVNULL, timeout=60)


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
