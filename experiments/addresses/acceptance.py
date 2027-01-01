"""Check an address API over real sockets. Knows nothing about its implementation."""
import argparse
import http.client
import itertools
import json
import os
import shlex
import signal
import socket
import subprocess
import tempfile
import time
from contextlib import contextmanager

ADA, GRACE = "ada-test-token", "grace-test-token"
HOME = {"line": "1 Main St", "city": "Ankara", "postal_code": "06100"}


@contextmanager
def serving(binary, database, migrate, stderr=None, instances=1):
    """Yield a function that sends each request to the next instance."""
    env = {**os.environ, "DATABASE_PATH": database, "API_TOKENS": f"ada={ADA},grace={GRACE}"}
    cwd = os.path.dirname(database)
    if migrate:
        subprocess.run([binary, *shlex.split(migrate)], env=env, cwd=cwd, check=True, timeout=30,
                       stdout=subprocess.DEVNULL, stderr=stderr)
    servers, ports = [], []
    try:
        for _ in range(instances):
            with socket.socket() as probe:
                probe.bind(("127.0.0.1", 0))
                port = probe.getsockname()[1]
            server = subprocess.Popen([binary], env={**env, "PORT": str(port)}, cwd=cwd, stderr=stderr)
            servers.append(server)
            ports.append(port)
            deadline = time.monotonic() + 10
            while True:
                try:
                    socket.create_connection(("127.0.0.1", port), 1).close()
                    break
                except ConnectionRefusedError:
                    assert server.poll() is None and time.monotonic() < deadline, "the server did not start"
                    time.sleep(0.01)
        turns = itertools.cycle(ports)

        def call(method, path, body=None, token=ADA):
            client = http.client.HTTPConnection("127.0.0.1", next(turns), timeout=10)
            headers = {"Authorization": f"Bearer {token}"} if token else {}
            if body is not None:
                body = body if isinstance(body, bytes) else json.dumps(body).encode()
                headers["Content-Type"] = "application/json"
            client.request(method, path, body, headers)
            response = client.getresponse()
            data = response.read()
            client.close()
            is_json = response.getheader("Content-Type", "").startswith("application/json")
            return response.status, json.loads(data) if is_json else data

        call.port, call.pid = ports[0], servers[0].pid
        yield call
        for server in servers:
            server.send_signal(signal.SIGTERM)
        for server in servers:
            assert server.wait(timeout=10) == 0, "unclean shutdown"
    finally:
        for server in servers:
            server.kill()
            server.wait()


def expect(label, seen, wanted):
    assert seen == wanted, f"{label}: expected {wanted}, got {seen}"


def create(call, path, body, wanted=None, token=ADA):
    status, made = call("POST", path, body, token)
    expect(f"create under {path}", status, 201)
    expect(f"created under {path}", made, {"id": made.get("id"), **(wanted or body)})
    return made


def customers(call):
    made = create(call, "/customers", {"name": "Acme"})
    path = f"/customers/{made['id']}"
    expect("read customer", call("GET", path), (200, made))
    expect("customer without a token", call("GET", path, token=None)[0], 401)
    expect("customer with an unknown token", call("GET", path, token="wrong")[0], 401)
    expect("create without a token", call("POST", "/customers", {"name": "X"}, token=None)[0], 401)
    missing = call("GET", "/customers/999999")
    expect("missing customer", missing[0], 404)
    expect("another user's customer", call("GET", path, token=GRACE), missing)
    expect("malformed customer", call("POST", "/customers", {"name": 5})[0], 422)
    for body in ({"name": 5}, b"{"):
        expect("malformed customer without a token", call("POST", "/customers", body, token=None)[0], 401)
    return path, made


def addresses(call, customer):
    """Return every list that must survive a restart, as (token, path, rows)."""
    path = customer + "/addresses"
    expect("empty list", call("GET", path), (200, []))
    home = create(call, path, {**HOME, "line": "  1 Main St  "}, HOME)
    one = f"{path}/{home['id']}"
    expect("read address", call("GET", one), (200, home))
    rows = [home]
    for field in HOME:
        longest = {**HOME, field: "ş" * 200}
        rows.append(create(call, path, {**HOME, field: "  " + "ş" * 200 + "  "}, longest))
    expect("list addresses", call("GET", path), (200, rows))

    other = f"/customers/{create(call, '/customers', {'name': 'Other'})['id']}/addresses"
    hers = f"/customers/{create(call, '/customers', {'name': 'Hers'}, token=GRACE)['id']}/addresses"
    lists = [(ADA, path, rows)]
    for token, target in [(ADA, other), (GRACE, hers)]:
        expect("empty list next to others", call("GET", target, token=token), (200, []))
        lists.append((token, target, [create(call, target, HOME, token=token)]))

    for field in HOME:
        for bad in ("", "   ", "x" * 201, None, 5):
            expect(f"{field}={str(bad)[:8]!r}", call("POST", path, {**HOME, field: bad})[0], 422)
        expect(f"no {field}", call("POST", path, {k: v for k, v in HOME.items() if k != field})[0], 422)

    absent = "/customers/999999/addresses"
    for method, tail, body in [("GET", "", None), ("POST", "", HOME), ("GET", f"/{home['id']}", None),
                               ("DELETE", f"/{home['id']}", None)]:
        target = path + tail
        expect(f"{method} without a token", call(method, target, body, token=None)[0], 401)
        expect(f"{method} with an unknown token", call(method, target, body, token="wrong")[0], 401)
        missing = call(method, absent + tail, body)
        expect(f"{method} for a missing customer", missing[0], 404)
        expect(f"{method} as another user", call(method, target, body, token=GRACE), missing)
        if tail:
            expect(f"{method} under the wrong customer", call(method, other + tail)[0], 404)
    for body in ({"line": 5}, b"{"):
        expect("malformed address without a token", call("POST", path, body, token=None)[0], 401)

    gone = rows.pop()
    expect("delete", call("DELETE", f"{path}/{gone['id']}")[0], 204)
    expect("delete again", call("DELETE", f"{path}/{gone['id']}")[0], 404)
    check_lists(call, lists)
    return lists


def check_lists(call, lists):
    for token, path, rows in lists:
        expect(f"rows of {path}", call("GET", path, token=token), (200, rows))


def accept(server, base, migrate="", instances=1):
    with tempfile.TemporaryDirectory() as tmp:
        database = os.path.join(tmp, "app.db")
        with serving(base, database, migrate, instances=instances) as call:
            path, kept = customers(call)
            expect("no addresses yet", call("GET", path + "/addresses")[0], 404)
        with serving(server, database, migrate, instances=instances) as call:
            expect("customer after the upgrade", call("GET", path), (200, kept))
            customers(call)
            lists = addresses(call, path)
        with serving(server, database, migrate, instances=instances) as call:
            check_lists(call, lists)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("server", help="binary with the addresses")
    parser.add_argument("base", help="binary of the starting version, to check the upgrade")
    parser.add_argument("--migrate", default="", help="arguments that prepare the database before a start")
    args = parser.parse_args()
    accept(os.path.abspath(args.server), os.path.abspath(args.base), args.migrate)
    print("accepted")
