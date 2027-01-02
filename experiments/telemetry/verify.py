"""Run two instances that call each other and read what a real OpenTelemetry collector received from them."""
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
from pathlib import Path

HERE = Path(__file__).resolve().parent
CALLER = "b7ad6b7169203331"


def free_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def call(port, path, trace="", sampled="01"):
    client = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    client.request("GET", path, headers={"traceparent": f"00-{trace}-{CALLER}-{sampled}"} if trace else {})
    answer = client.getresponse()
    answer.read()
    client.close()
    return answer.status, answer.getheader("X-Request-Id")


def wait_for(port):
    for _ in range(200):
        try:
            socket.create_connection(("127.0.0.1", port), timeout=1).close()
            return
        except ConnectionRefusedError:
            time.sleep(0.05)
    raise SystemExit(f"nothing listens on port {port}")


def expect(case, seen, wanted):
    if seen != wanted:
        raise SystemExit(f"{case}: expected {wanted}, got {seen}")
    print(f"{case}: {seen}")


def values(attributes):
    return {a["key"]: next(iter(a["value"].values())) for a in attributes}


def received(path):
    """All spans, log lines and metrics in the collector's file, each with the name of the service."""
    found = {"Spans": [], "Logs": [], "Metrics": []}
    for line in path.read_text().splitlines():
        for resource in (r for group in json.loads(line).values() for r in group):
            service = values(resource["resource"]["attributes"])["service.name"]
            for kind, items in found.items():
                for scope in resource.get(f"scope{kind}", []):
                    items += [{**item, "service": service} for item in scope[{"Spans": "spans", "Logs": "logRecords", "Metrics": "metrics"}[kind]]]
    return found


def check_first(found, request_id):
    """One request is one trace through both instances."""
    trace = [s for s in found["Spans"] if s["traceId"] == "1" * 32]
    spans = {(s["service"], s["name"], s["kind"]): s for s in trace}
    asked, called, answered = (spans[key] for key in [("front", "GET /greetings/{id}", 2), ("front", "GET", 3), ("back", "GET /people/{id}", 2)])
    expect("spans of one request", len(trace), 3)
    expect("parents", [s["parentSpanId"] for s in (asked, called, answered)], [CALLER, asked["spanId"], called["spanId"]])
    expect("X-Request-Id names the span", request_id, asked["spanId"])
    expect("attributes", values(asked["attributes"]), {"http.request.method": "GET", "http.route": "/greetings/{id}", "http.response.status_code": "200"})
    assert int(asked["startTimeUnixNano"]) <= int(called["startTimeUnixNano"]) < int(called["endTimeUnixNano"]) <= int(asked["endTimeUnixNano"])
    assert abs(int(asked["endTimeUnixNano"]) / 1e9 - time.time()) < 120
    line = next(log for log in found["Logs"] if log["traceId"] == "1" * 32)
    expect("log line", [line["body"]["stringValue"], line["severityText"], line["spanId"], values(line["attributes"])], ["greeted", "INFO", asked["spanId"], {"person": "1"}])
    failed = {s["name"]: s["status"].get("code", 0) for s in found["Spans"] if s["traceId"] == "2" * 32}
    expect("errors: a 503, and a 404 only for its caller", failed, {"GET /greetings/{id}": 2, "GET": 2, "GET /people/{id}": 0})
    expect("name without a route", [s["name"] for s in found["Spans"] if s["traceId"] == "3" * 32], ["GET"])
    expect("spans that the caller did not sample", [s for s in found["Spans"] if s["traceId"] == "4" * 32], [])


def check_end(found, spans, requests):
    """A stop sends the rest, and the last numbers hold every request."""
    expect("spans after the collector was away", sorted(s["traceId"][0] for s in found["Spans"] if (s["service"], s["kind"]) == ("front", 2)), spans)
    durations = [m for m in found["Metrics"] if (m["service"], m["name"]) == ("front", "http.server.request.duration")][-1]
    points = durations["histogram"]["dataPoints"]
    expect("requests in the metrics", {values(p["attributes"])["http.response.status_code"]: int(p["count"]) for p in points if "http.route" in values(p["attributes"])}, requests)
    assert durations["unit"] == "s" and durations["histogram"]["aggregationTemporality"] == 2, durations


def main(compiler, collector):
    with tempfile.TemporaryDirectory() as temporary:
        folder = Path(temporary)
        shutil.copytree(HERE, folder / "project")
        shutil.copytree(HERE.parents[1] / "packages", folder / "project" / "packages")
        for command in (["check"], ["lint"], ["build", "app.main", "-o", "server"]):
            subprocess.run([compiler, *command], cwd=folder / "project", check=True, stdout=sys.stderr, timeout=300)
        running = []
        front, back, receiver = free_port(), free_port(), free_port()

        def start(name, command, port, **environment):
            process = subprocess.Popen(command, env={"PATH": os.environ["PATH"], **environment}, stderr=open(folder / name, "w"))
            running.append(process)
            wait_for(port)
            return process

        def collect(name):
            return start(f"{name}.log", [collector, "--config", HERE / "collector.yaml"], receiver, COLLECTOR=f"127.0.0.1:{receiver}", RECEIVED=str(folder / name))

        def serve(name, port, **more):
            return start(f"{name}.log", [folder / "project" / "server"], port, PORT=str(port), PEOPLE_URL=f"http://127.0.0.1:{back}", OTEL_SERVICE_NAME=name, **more)

        def stop(process, longest):
            started = time.monotonic()
            process.send_signal(signal.SIGTERM)
            expect("exit code", process.wait(timeout=60), 0)
            assert time.monotonic() - started < longest, f"stopping took {time.monotonic() - started:.1f} s"

        endpoint = {"OTEL_EXPORTER_OTLP_ENDPOINT": f"http://127.0.0.1:{receiver}"}
        try:
            first = collect("first")
            instances = [serve("front", front, **endpoint), serve("back", back, **endpoint)]
            status, request_id = call(front, "/greetings/1", "1" * 32)
            expect("a request", status, 200)
            expect("an unknown person", call(front, "/greetings/2", "2" * 32)[0], 503)
            expect("an unknown path", call(front, "/secret", "3" * 32)[0], 404)
            expect("an unsampled request", call(front, "/greetings/1", "4" * 32, "00")[0], 200)
            time.sleep(2)
            stop(first, 10)
            check_first(received(folder / "first"), request_id)

            time.sleep(1)
            expect("a request without a collector", call(front, "/greetings/1", "5" * 32)[0], 200)
            time.sleep(2)
            second = collect("second")
            for _ in range(100):
                if "telemetry is sent again" in (folder / "front.log").read_text():
                    break
                call(front, "/healthz")
                time.sleep(0.1)
            expect("a request with a new collector", call(front, "/greetings/1", "6" * 32)[0], 200)
            for instance in instances:
                stop(instance, 5)
            stop(second, 10)
            check_end(received(folder / "second"), ["6"], {"200": 4, "503": 1})
            told = [json.loads(line)["msg"] for line in (folder / "front.log").read_text().splitlines()]
            expect("told once", [m for m in told if m.startswith("telemetry")], ["telemetry is not sent", "telemetry is sent again", "telemetry was dropped"])

            # A collector that accepts and never answers may delay a stop, but not for long.
            with socket.create_server(("127.0.0.1", receiver)):
                hanging = serve("front", front, **endpoint)
                call(front, "/people/1")
                stop(hanging, 15)
            silent = serve("front", front)
            expect("without an endpoint", call(front, "/people/1")[0], 200)
            stop(silent, 2)
        except BaseException:
            for log in folder.glob("*.log"):
                print(f"--- {log.name}", log.read_text()[-4000:], sep="\n")
            raise
        finally:
            for process in running:
                process.kill()


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
