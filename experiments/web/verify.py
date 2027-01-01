"""Test, build and serve the address book, then check the page and the API over a real socket."""
import http.client
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).parent
WASM = ["--emit", "cdylib", "--target", "wasm32-unknown-unknown", "--opt", "z", "--lto", "full"]
MAIN_ST = {"street": "1 Main St", "city": "Ankara"}
ADDED = {"id": 1, **MAIN_ST}


def request(port, method, path, body=None):
    client = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    headers = {"Origin": f"http://127.0.0.1:{port}", "Content-Type": "application/json"} if body else {}
    client.request(method, path, json.dumps(body) if body else None, headers)
    response = client.getresponse()
    data = response.read()
    client.close()
    return response.status, response.getheader("Content-Type"), data


def wait(port, server):
    deadline = time.monotonic() + 5
    while True:
        try:
            return socket.create_connection(("127.0.0.1", port), timeout=1).close()
        except OSError:
            if server.poll() is not None or time.monotonic() > deadline:
                raise SystemExit("The server did not start")
            time.sleep(0.01)


def expect(name, seen, wanted):
    if seen != wanted:
        raise SystemExit(f"{name}: expected {wanted}, got {seen}")


def check(port, wasm):
    def api(method, body=None):
        status, _, data = request(port, method, "/api/addresses", body)
        return status, json.loads(data)

    expect("empty list", api("GET"), (200, []))
    expect("add", api("POST", MAIN_ST), (201, ADDED))
    status, reply = api("POST", MAIN_ST)
    expect("duplicate", (status, "Duplicate" in json.dumps(reply)), (409, True))
    status, reply = api("POST", {"street": " ", "city": "Ankara"})
    expect("missing street", (status, "Missing" in json.dumps(reply)), (422, True))
    expect("list", api("GET"), (200, [ADDED]))

    status, kind, page = request(port, "GET", "/")
    expect("page", (status, kind.split(";")[0], b"1 Main St, Ankara" in page), (200, "text/html", True))
    # Follow the page's own links, so a broken one fails here and not in a browser.
    island, = re.findall(r'data-bw-src="([^"]+)"', page.decode())
    expect("wasm", request(port, "GET", island), (200, "application/wasm", wasm))
    script, = re.findall(r'<script[^>]* src="([^"]+)"', page.decode())
    status, kind, _ = request(port, "GET", script)
    expect("script", (status, kind.split(";")[0]), (200, "text/javascript"))


def main(compiler):
    run = lambda *args: subprocess.run([compiler, *args], cwd=HERE, check=True, stdout=sys.stderr, timeout=300)
    run("test")
    with tempfile.TemporaryDirectory() as tmp:
        # The server reads target/page.wasm and writes addresses.db in its working directory.
        wasm = Path(tmp, "target/page.wasm")
        wasm.parent.mkdir()
        run("build", "address_book.bw_call", "-o", str(wasm), *WASM)
        run("build", "--dev", "-o", f"{tmp}/server")
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        server = subprocess.Popen([f"{tmp}/server", str(port)], cwd=tmp)
        try:
            wait(port, server)
            check(port, wasm.read_bytes())
        finally:
            server.kill()
            server.wait()
        print(json.dumps({"passed": True, "wasm_bytes": wasm.stat().st_size}))


if __name__ == "__main__":
    main(os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else "blood")
