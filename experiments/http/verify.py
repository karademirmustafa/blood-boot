"""Build the HTTP reference and check its responses over a real socket."""
import http.client
import json
import os
import signal
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

CASES = [
    # method, path, status, content type, body
    ("GET", "/plaintext", 200, "text/plain", b"Hello, World!"),
    ("GET", "/json", 200, "application/json", b'{"message":"Hello, World!"}'),
    ("HEAD", "/json", 200, "application/json", b""),
    ("GET", "/missing", 404, "text/plain", b"Not Found\n"),
    ("POST", "/json", 405, "text/plain", b"Method Not Allowed\n"),
]


def connect(port, server):
    deadline = time.monotonic() + 5
    while True:
        client = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        try:
            client.connect()
            client.auto_open = 0  # Fail if the server drops keep-alive.
            return client
        except ConnectionRefusedError:
            if server.poll() is not None or time.monotonic() > deadline:
                raise SystemExit("The server did not start")
            time.sleep(0.01)


def check(client):
    for method, path, status, kind, body in CASES:
        client.request(method, path)
        response = client.getresponse()
        seen = (response.status, response.getheader("Content-Type"), response.read())
        if seen != (status, kind, body):
            raise SystemExit(f"{method} {path}: expected {(status, kind, body)}, got {seen}")
        length = len(CASES[1][4]) if method == "HEAD" else len(body)
        if response.getheader("Content-Length") != str(length) or not response.getheader("Date"):
            raise SystemExit(f"{method} {path}: wrong headers {response.getheaders()}")
        if status == 405 and response.getheader("Allow") != "GET, HEAD":
            raise SystemExit("405 without the allowed methods")


def main(compiler):
    with tempfile.TemporaryDirectory() as tmp:
        binary = os.path.join(tmp, "server")
        subprocess.run([compiler, "build", "-o", binary], cwd=Path(__file__).parent, check=True,
                       stdout=sys.stderr, timeout=300)
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        server = subprocess.Popen([binary, str(port)])
        try:
            client = connect(port, server)
            check(client)
            client.close()
            server.send_signal(signal.SIGTERM)
            if server.wait(timeout=10) != 0:
                raise SystemExit(f"Unclean shutdown: {server.returncode}")
        finally:
            if server.poll() is None:
                server.kill()
        print(json.dumps({"cases": len(CASES), "passed": True, "binary_bytes": os.path.getsize(binary)}))


if __name__ == "__main__":
    main(os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else "blood")
