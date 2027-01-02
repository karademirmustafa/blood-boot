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
import threading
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
    outline = subprocess.run([compiler, "map", "app", "--outline", "--json"], cwd=project, check=True,
                             stdout=subprocess.PIPE, timeout=60).stdout
    files = {item["name"]: item["file"] for item in json.loads(outline)["outline"]}
    expect("source files", [files.get(f"app.{name}") for name in ("Api", "Account", "Transfer", "InvalidTransfer")],
           ["app/main.blood"] * 4)
    shown = subprocess.run([compiler, "show", "boot.data.Database", "--json"], cwd=project, check=True,
                           stdout=subprocess.PIPE, timeout=60).stdout
    assert "enum Database" in json.loads(shown)["text"], "no source for an imported type"
    return Path(work, "server")


def start(server, running, **settings):
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    process = subprocess.Popen([server], env={**os.environ, "PORT": str(port), **settings})
    running.append(process)
    deadline = time.monotonic() + 10
    while True:
        try:
            assert call(port, "GET", "/healthz")[0] == 200
            return process, port
        except ConnectionError:
            assert process.poll() is None and time.monotonic() < deadline, "the server did not start"
            time.sleep(0.01)


def call(port, method, path, body=None, headers={}):
    client = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    client.request(method, path, body and json.dumps(body), {"Content-Type": "application/json", **headers})
    response = client.getresponse()
    data = response.read()
    client.close()
    return response.status, data


def healthy(port):
    return call(port, "GET", "/healthz")[0]


def transfer(port, source, target, amount, key=None):
    return call(port, "POST", "/transfers", {"from": source, "to": target, "amount": amount},
                {"Idempotency-Key": key} if key else {})[0]


def balances(port):
    return [json.loads(call(port, "GET", f"/accounts/{account}")[1])["balance"] for account in (1, 2)]


def replace_under_load(server, running, old, old_port):
    """Replace an instance that still works on a transfer, while 16 clients send requests."""
    target, moved, stop = [old_port], set(), threading.Event()

    def client(number):
        statuses = set()
        while not stop.is_set():
            port = target[0]
            statuses.add(call(port, "GET", "/accounts/2")[0])
            if port != old_port:
                moved.add(number)
        return statuses

    with ThreadPoolExecutor(17) as pool:
        clients = [pool.submit(client, number) for number in range(16)]
        try:
            time.sleep(0.3)
            new, target[0] = start(server, running)
            # A request that the old instance has not read yet would be lost.
            deadline = time.monotonic() + 10
            while len(moved) < 16:
                assert time.monotonic() < deadline, "the clients did not move"
                time.sleep(0.01)
            lock = lock_account()
            blocked = pool.submit(transfer, old_port, 1, 2, 1)
            time.sleep(0.2)
            old.send_signal(signal.SIGTERM)
            time.sleep(0.5)
            assert not blocked.done() and lock.poll() is None, "the transfer did not wait for the lock"
            expect("the transfer during the stop", blocked.result(), 204)
            expect("exit code under load", old.wait(timeout=10), 0)
            lock.wait()
        finally:
            stop.set()
        expect("answers during the replacement", set().union(*(job.result() for job in clients)), {200})
    return new, target[0]


def lock_account(seconds=2):
    """Hold the row of account 1 for half a second less than this."""
    lock = subprocess.Popen(["psql", os.environ["DATABASE_URL"], "-q", "-c",
                             f"BEGIN; UPDATE accounts SET balance = balance WHERE id = 1; SELECT pg_sleep({seconds}); ROLLBACK"],
                            stdout=subprocess.DEVNULL)
    time.sleep(0.5)
    return lock


def query(statement):
    return subprocess.run(["psql", os.environ["DATABASE_URL"], "-qAt", "-v", "ON_ERROR_STOP=1", "-c", statement],
                          check=True, capture_output=True, text=True, timeout=30).stdout.strip()


def wait_for(statement, wanted):
    deadline = time.monotonic() + 10
    while query(statement) != wanted:
        assert time.monotonic() < deadline, f"{statement} did not become {wanted}"
        time.sleep(0.05)


def break_migrations(server):
    """Kill a migration after it created its table, then start three at once. Leaves the database migrated."""
    schema = "SELECT to_regclass('accounts') IS NOT NULL, (SELECT count(*) FROM schema_migrations)"
    undo = "DROP TABLE accounts, boot_repeats; DELETE FROM schema_migrations"
    query(undo)
    # The migration can read this table but waits before it records itself.
    lock = subprocess.Popen(["psql", os.environ["DATABASE_URL"], "-q"], stdin=subprocess.PIPE, text=True)
    lock.stdin.write("BEGIN; LOCK TABLE schema_migrations IN SHARE MODE;\n")
    lock.stdin.flush()
    wait_for("SELECT count(*) FROM pg_locks WHERE relation = 'schema_migrations'::regclass AND mode = 'ShareLock'", "1")
    migration = subprocess.Popen([server, "migrate"])
    waiting = "SELECT count(*) FROM pg_stat_activity WHERE datname = current_database() AND wait_event_type = 'Lock' AND query LIKE 'INSERT INTO schema_migrations%'"
    wait_for(waiting, "1")
    migration.kill()
    migration.wait()
    lock.communicate("ROLLBACK;\n", timeout=10)
    wait_for(waiting, "0")
    expect("schema after a killed migration", query(schema), "f|0")
    subprocess.run([server, "migrate"], check=True, timeout=30)

    for _ in range(5):
        query("DROP TABLE accounts, boot_repeats, schema_migrations")
        rivals = [subprocess.Popen([server, "migrate"], stderr=subprocess.DEVNULL) for _ in range(3)]
        expect("exit codes", [rival.wait(timeout=30) for rival in rivals], [0, 0, 0])
        expect("schema after three migrations at once", query(schema), "t|2")


def expect(label, seen, wanted):
    assert seen == wanted, f"{label}: expected {wanted}, got {seen}"


def main():
    with tempfile.TemporaryDirectory() as work:
        server = build(os.path.abspath(sys.argv[1]), work)
        api = subprocess.run([server, "describe"], env={}, check=True, capture_output=True, timeout=10).stdout
        expect("described routes", [(r["method"], r["path"], r["errors"]) for r in json.loads(api)["routes"]],
               [("GET", "/accounts/{id}", ["Database", "NotFound"]),
                ("POST", "/transfers", ["Database", "InvalidTransfer", "KeyReused", "NotFound"])])
        for _ in range(2):  # A repeated migration must change nothing.
            subprocess.run([server, "migrate"], check=True, timeout=30)
        break_migrations(server)
        for wrong in ({"THREADS": "0"}, {"THREADS": "65"}, {"PORT": "0"}):
            refused = subprocess.run([server], env={**os.environ, **wrong}, timeout=10, stderr=subprocess.DEVNULL)
            assert refused.returncode != 0, f"started with {wrong}"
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

            # The same request again, at both instances at once, moves the money once.
            expect("failed transfer with a key", transfer(a, 2, 1, 5000, "k"), 409)
            with ThreadPoolExecutor(16) as pool:
                jobs = [pool.submit(transfer, (a, b)[i % 2], 2, 1, 1, f"k{i // 8}") for i in range(160)]
            expect("repeated transfers", {job.result() for job in jobs}, {204})
            expect("balances after 20 keys", balances(a), [920, 1080])
            expect("other input under a used key", transfer(b, 2, 1, 2, "k0"), 422)
            query("UPDATE boot_repeats SET ends = 0")
            expect("the key a day later", transfer(b, 1, 2, 20, "k0"), 204)
            expect("expired keys", query("SELECT count(*) FROM boot_repeats"), "1")

            # The second waits for the first, which fails, and then tries itself.
            lock = lock_account()
            with ThreadPoolExecutor(2) as pool:
                jobs = [pool.submit(transfer, port, 2, 1, 5000, "late") for port in (a, b)]
                expect("the same overdraft twice", [job.result() for job in jobs], [409, 409])
            lock.wait()

            # While transfers wait for a lock, every other request must still get its answer.
            for waiting, label, request, answer in ((1, "reads", balances, [900, 1100]), (20, "health checks", healthy, 200)):
                lock = lock_account()
                with ThreadPoolExecutor(waiting) as held, ThreadPoolExecutor(32) as pool:
                    blocked = [held.submit(transfer, a, 1, 2, 1) for _ in range(waiting)]
                    time.sleep(0.2)
                    expect(f"{label} during the lock", list(pool.map(request, [a] * 64)), [answer] * 64)
                    assert not any(job.done() for job in blocked) and lock.poll() is None, f"the {label} waited for the lock"
                    expect("the blocked transfers", {job.result() for job in blocked}, {204})
                lock.wait()
                expect("transfer back", transfer(a, 2, 1, waiting), 204)

            # All threads wait for the lock longer than a request may wait for a thread.
            lock = lock_account(8)
            with ThreadPoolExecutor(10) as held, ThreadPoolExecutor(8) as pool:
                blocked = [held.submit(transfer, a, 1, 2, 1) for _ in range(10)]
                time.sleep(0.2)
                waiting = [pool.submit(call, a, "GET", "/accounts/1") for _ in range(8)]
                expect("reads that waited too long", {job.result()[0] for job in waiting}, {503})
                expect("the transfers before them", {job.result() for job in blocked}, {204})
            lock.wait()
            expect("a read after the jam", call(a, "GET", "/accounts/1")[0], 200)
            expect("transfer back after the jam", transfer(a, 2, 1, 10), 204)

            # A request that takes too long ends, undoes its work and leaves its thread to others.
            limited, c = start(server, running, THREADS="1", REQUEST_MS="300")
            for _ in range(2):
                before, lock = balances(a), lock_account(3)
                for _ in range(3):
                    started = time.monotonic()
                    expect("a transfer without an end", transfer(c, 2, 1, 1), 503)
                    assert time.monotonic() - started < 1, "the limit came too late"
                assert lock.poll() is None, "the transfers waited for the lock"
                lock.wait()
                expect("balances after that", balances(c), before)
                expect("transfers after that", [transfer(c, 2, 1, 1), transfer(c, 1, 2, 1)], [204, 204])
            # This route has a longer limit.
            lock = subprocess.Popen(["psql", os.environ["DATABASE_URL"], "-q", "-c", "BEGIN; LOCK accounts; SELECT pg_sleep(1.5); ROLLBACK"], stdout=subprocess.DEVNULL)
            time.sleep(0.5)
            expect("a route with its own limit", healthy(c) and call(c, "GET", "/accounts/1")[0], 200)
            lock.wait()
            limited.send_signal(signal.SIGTERM)
            expect("exit code with a limit", limited.wait(timeout=10), 0)

            taken = subprocess.run([server], env={**os.environ, "PORT": str(a)}, timeout=10, stderr=subprocess.DEVNULL)
            assert taken.returncode != 0, "a second server shared the port"

            first.kill()
            first.wait()
            expect("transfer without the first", transfer(b, 2, 1, 100), 204)
            expect("final balances", balances(b), [1000, 1000])
            second, b = replace_under_load(server, running, second, b)
            second.send_signal(signal.SIGTERM)
            expect("exit code", second.wait(timeout=10), 0)
        finally:
            for process in running:
                process.kill()
                process.wait()
    print("Two instances share one database, undo failed transfers, survive losing one and can be replaced under load")


main()
