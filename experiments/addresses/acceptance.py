"""Check an address API over real sockets. Knows nothing about its implementation."""
import argparse
import http.client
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
def serving(binary, database, migrate):
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    env = {**os.environ, "PORT": str(port), "DATABASE_PATH": database,
           "API_TOKENS": f"ada={ADA},grace={GRACE}"}
    cwd = os.path.dirname(database)
    if migrate:
        subprocess.run([binary, *shlex.split(migrate)], env=env, cwd=cwd, check=True, timeout=30,
                       stdout=subprocess.DEVNULL)
    server = subprocess.Popen([binary], env=env, cwd=cwd)
    try:
        deadline = time.monotonic() + 10
        while True:
            try:
                socket.create_connection(("127.0.0.1", port), 1).close()
                break
            except ConnectionRefusedError:
                assert server.poll() is None and time.monotonic() < deadline, "the server did not start"
                time.sleep(0.01)

        def call(method, path, body=None, token=ADA):
            client = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
            headers = {"Authorization": f"Bearer {token}"} if token else {}
            if body is not None:
                body = body if isinstance(body, bytes) else json.dumps(body).encode()
                headers["Content-Type"] = "application/json"
            client.request(method, path, body, headers)
            response = client.getresponse()
            data = response.read()
            client.close()
            return response.status, json.loads(data) if response.status in (200, 201) else None

        yield call
        server.send_signal(signal.SIGTERM)
        assert server.wait(timeout=10) == 0, "unclean shutdown"
    finally:
        if server.poll() is None:
            server.kill()
            server.wait()


def expect(label, seen, wanted):
    assert seen == wanted, f"{label}: expected {wanted}, got {seen}"


def customers(call):
    status, made = call("POST", "/customers", {"name": "Acme"})
    expect("create customer", (status, sorted(made or {}), made and made["name"]), (201, ["id", "name"], "Acme"))
    path = f"/customers/{made['id']}"
    expect("read customer", call("GET", path), (200, made))
    expect("customer without a token", call("GET", path, token=None)[0], 401)
    expect("customer with an unknown token", call("GET", path, token="wrong")[0], 401)
    expect("create without a token", call("POST", "/customers", {"name": "X"}, token=None)[0], 401)
    expect("another user's customer", call("GET", path, token=GRACE)[0], 404)
    expect("missing customer", call("GET", "/customers/999999")[0], 404)
    expect("malformed customer", call("POST", "/customers", {"name": 5})[0], 422)
    return path, made


def addresses(call, customer):
    path = customer + "/addresses"
    expect("empty list", call("GET", path), (200, []))
    status, home = call("POST", path, {**HOME, "line": "  1 Main St  "})
    expect("create address", (status, home), (201, {"id": (home or {}).get("id"), **HOME}))
    _, work = call("POST", path, {**HOME, "city": "İzmir", "line": "ş" * 200})
    expect("200 characters are allowed", (work or {}).get("line"), "ş" * 200)
    one = f"{path}/{home['id']}"
    expect("read address", call("GET", one), (200, home))
    expect("list addresses", call("GET", path), (200, [home, work]))

    for field in HOME:
        for bad in ("", "   ", "x" * 201, None, 5):
            expect(f"{field}={str(bad)[:8]!r}", call("POST", path, {**HOME, field: bad})[0], 422)
        expect(f"no {field}", call("POST", path, {k: v for k, v in HOME.items() if k != field})[0], 422)
    expect("rejected input is not stored", call("GET", path), (200, [home, work]))

    _, other = call("POST", "/customers", {"name": "Other"})
    wrong = f"/customers/{other['id']}/addresses/{home['id']}"
    for method, target, body in [("GET", path, None), ("POST", path, HOME), ("GET", one, None), ("DELETE", one, None)]:
        expect(f"{method} without a token", call(method, target, body, token=None)[0], 401)
        expect(f"{method} with an unknown token", call(method, target, body, token="wrong")[0], 401)
        expect(f"{method} as another user", call(method, target, body, token=GRACE)[0], 404)
    expect("list for a missing customer", call("GET", "/customers/999999/addresses")[0], 404)
    expect("create for a missing customer", call("POST", "/customers/999999/addresses", HOME)[0], 404)
    expect("read under the wrong customer", call("GET", wrong)[0], 404)
    expect("delete under the wrong customer", call("DELETE", wrong)[0], 404)

    expect("delete", call("DELETE", f"{path}/{work['id']}")[0], 204)
    expect("delete again", call("DELETE", f"{path}/{work['id']}")[0], 404)
    return path, [home]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("server", help="binary with the addresses, or the starting version with --start-only")
    parser.add_argument("--base", help="binary of the starting version, to check the upgrade")
    parser.add_argument("--start-only", action="store_true", help="check only the customer API")
    parser.add_argument("--migrate", default="", help="arguments that prepare the database before a start")
    args = parser.parse_args()
    server = os.path.abspath(args.server)
    if not args.start_only and not args.base:
        parser.error("--base is required unless --start-only is given")
    with tempfile.TemporaryDirectory() as tmp:
        database = os.path.join(tmp, "app.db")
        if args.start_only:
            with serving(server, database, args.migrate) as call:
                customers(call)
                expect("no addresses yet", call("GET", "/customers/1/addresses")[0], 404)
        else:
            with serving(os.path.abspath(args.base), database, args.migrate) as call:
                path, kept = customers(call)
            with serving(server, database, args.migrate) as call:
                expect("customer after the upgrade", call("GET", path), (200, kept))
                customers(call)
                listing, saved = addresses(call, path)
            with serving(server, database, args.migrate) as call:
                expect("addresses after a restart", call("GET", listing), (200, saved))
    print("accepted")


if __name__ == "__main__":
    main()
