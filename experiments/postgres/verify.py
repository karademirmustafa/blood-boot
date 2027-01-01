"""Run two instances on one empty PostgreSQL database and check that they work as one service."""
import http.client
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent


def build(compiler, work):
    project = Path(work, "project")
    shutil.copytree(HERE, project, ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copytree(HERE.parents[1] / "packages", project / "packages")
    for command in (["check"], ["lint"], ["build", "app.main", "-o", "../server"]):
        subprocess.run([compiler, *command], cwd=project, check=True, timeout=300)
    return Path(work, "server")


def start(server, running):
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    process = subprocess.Popen([server], env={**os.environ, "PORT": str(port)})
    running.append(process)
    deadline = time.monotonic() + 10
    while True:
        try:
            assert call(port, "GET", "/healthz")[0] == 200
            return process, port
        except ConnectionRefusedError:
            assert process.poll() is None and time.monotonic() < deadline, "the server did not start"
            time.sleep(0.01)


def call(port, method, path, body=None):
    client = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    client.request(method, path, body and json.dumps(body), {"Content-Type": "application/json"})
    response = client.getresponse()
    data = response.read()
    client.close()
    return response.status, data


def transfer(port, source, target, amount):
    return call(port, "POST", "/transfers", {"from": source, "to": target, "amount": amount})[0]


def balances(port):
    return [json.loads(call(port, "GET", f"/accounts/{account}")[1])["balance"] for account in (1, 2)]


def expect(label, seen, wanted):
    assert seen == wanted, f"{label}: expected {wanted}, got {seen}"


def main():
    with tempfile.TemporaryDirectory() as work:
        server = build(os.path.abspath(sys.argv[1]), work)
        for _ in range(2):  # A repeated migration must change nothing.
            subprocess.run([server, "migrate"], check=True, timeout=30)
        running = []
        try:
            (first, a), (second, b) = start(server, running), start(server, running)
            expect("transfer through the first", transfer(a, 1, 2, 300), 204)
            expect("balances at the second", balances(b), [700, 1300])

            # Both fail at the second update, so the first one must be undone.
            expect("overdraft", transfer(a, 2, 1, 5000), 409)
            expect("missing account", transfer(b, 1, 99, 10), 404)
            expect("amount above the limit", transfer(a, 2, 1, 2**63 - 1), 422)
            expect("balances after failures", balances(a), [700, 1300])

            with ThreadPoolExecutor(16) as pool:
                jobs = [pool.submit(transfer, (a, b)[i % 2], *((1, 2) if i % 4 < 2 else (2, 1)), 1 + i % 4 // 2)
                        for i in range(400)]
            expect("concurrent transfers", {job.result() for job in jobs}, {204})
            expect("balances after them", balances(a), [900, 1100])

            first.kill()
            first.wait()
            expect("transfer without the first", transfer(b, 2, 1, 100), 204)
            expect("final balances", balances(b), [1000, 1000])
            second.send_signal(signal.SIGTERM)
            expect("exit code", second.wait(timeout=10), 0)
        finally:
            for process in running:
                process.kill()
                process.wait()
    print("Two instances share one database, undo failed transfers and survive losing one")


main()
