"""Build the greeting service and check it while the service that it calls is fine, unsure, slow and stopped."""
import http.client
import json
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
TRACE, CALLER = "0af7651916cd43dd8448eb211c80319c", "b7ad6b7169203331"


class People(BaseHTTPRequestHandler):
    """The other service. `failures` is how many requests it still refuses, `delay` how long it takes."""
    failures, delay, seen = 0, 0, []

    def do_GET(self):
        People.seen.append((self.command, self.headers.get("traceparent", "")))
        time.sleep(People.delay)
        refused = People.failures > 0
        People.failures -= refused
        status = 503 if refused else 200 if self.path.startswith(("/people/1", "/people/3")) else 404
        body = b'{"name":"Ada"}'
        try:
            self.send_response(status)
            self.send_header("Content-Length", str(len(body) + 5 * self.path.startswith("/people/3")))
            self.end_headers()
            self.wfile.write(body)
        except ConnectionError:
            pass  # The caller stopped waiting.

    do_POST = do_GET

    def log_message(self, *_):
        pass


def free_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def call(port, method, path):
    """The status, the body, the ID and how long the answer took."""
    client = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    started = time.monotonic()
    client.request(method, path, headers={"traceparent": f"00-{TRACE}-{CALLER}-01"})
    answer = client.getresponse()
    body = json.loads(answer.read() or b"null") if path != "/healthz" else None
    client.close()
    return answer.status, body, answer.getheader("X-Request-Id"), time.monotonic() - started


def expect(case, seen, wanted):
    if seen != wanted:
        raise SystemExit(f"{case}: expected {wanted}, got {seen}")
    print(f"{case}: {seen}")


def check(port, people_port, passed_on):
    def asked(case, method, path, status, attempts, longest):
        People.seen.clear()
        seen, body, _, took = call(port, method, path)
        expect(case, seen, status)
        assert len(People.seen) in attempts, f"{case}: {len(People.seen)} attempts"
        assert took < longest, f"{case}: took {took:.2f} s"
        return body

    def start():
        server = ThreadingHTTPServer(("127.0.0.1", people_port), People)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        return server

    people = start()
    assert asked("a working service", "GET", "/greetings/1", 200, [1], 1) == {"text": "Hello, Ada"}
    passed_on.append(People.seen[0][1].split("-"))
    asked("an unknown person", "GET", "/greetings/2", 404, [1], 1)
    People.failures = 1
    asked("one refusal, then an answer", "GET", "/greetings/1", 200, [2], 1)
    People.failures = 1
    asked("one refusal of a POST", "POST", "/visits/1", 503, [1], 1)
    People.failures = 9
    asked("only refusals", "GET", "/greetings/1", 503, [3], 1)
    People.failures = 0
    asked("an answer that breaks off", "GET", "/greetings/3", 503, [1], 1)
    People.delay = 2
    # On a busy machine, the deadline can come before the third attempt.
    asked("a slow service", "GET", "/greetings/1", 503, [2, 3], 1.5)
    asked("a slow service and a POST", "POST", "/visits/1", 503, [1], 0.8)
    People.delay = 0
    people.shutdown()
    people.server_close()
    asked("a stopped service", "GET", "/greetings/1", 503, [0], 1.5)
    people = start()
    asked("the service is back", "GET", "/greetings/1", 200, [1], 1)
    people.shutdown()
    people.server_close()


def check_log(lines, passed_on):
    """Each call belongs to its request, and the other service got the ID of the call."""
    ended = [line for line in lines if line["kind"] == "span_end" and line["fields"].get("route") != ""]
    called, request = ended[:2]
    assert (called["msg"], request["msg"]) == ("call", "request"), ended[:2]
    assert passed_on[1:3] == [TRACE, called["span_id"]], passed_on
    assert called["parent_id"] == request["span_id"] and request["parent_id"] == CALLER, ended[:2]
    assert all(line["trace_id"] == TRACE for line in ended)
    print(f"logged: {len(ended)} calls and requests under one trace")


def main(compiler):
    with tempfile.TemporaryDirectory() as temporary:
        project = Path(temporary, "project")
        shutil.copytree(HERE, project)
        shutil.copytree(HERE.parents[1] / "packages", project / "packages")
        for command in (["check"], ["lint"], ["build", "app.main", "-o", "server"]):
            subprocess.run([compiler, *command], cwd=project, check=True, stdout=sys.stderr, timeout=300)
        port, people_port = free_port(), free_port()
        log = open(Path(temporary, "log"), "w+")
        environment = {"PORT": str(port), "PEOPLE_URL": f"http://127.0.0.1:{people_port}"}
        server = subprocess.Popen([project / "server"], env=environment, stderr=log)
        try:
            for _ in range(100):
                try:
                    call(port, "GET", "/healthz")
                    break
                except ConnectionRefusedError:
                    time.sleep(0.05)
            passed_on = []
            check(port, people_port, passed_on)
            server.send_signal(signal.SIGTERM)
            expect("exit code", server.wait(timeout=10), 0)
            log.seek(0)
            check_log([json.loads(line) for line in log], passed_on[0])
        except BaseException:
            log.seek(0)
            print(log.read())
            raise
        finally:
            server.kill()
            log.close()


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
