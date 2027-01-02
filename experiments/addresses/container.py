"""Check the deployed image: migrate once, serve, replace the container, keep the data."""
import json
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid

IMAGE, VOLUME = sys.argv[1], f"boot-{uuid.uuid4().hex[:8]}"
LIMITS = ["--read-only", "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
          "-v", f"{VOLUME}:/app/data"]


def docker(*args, check=True):
    done = subprocess.run(["docker", *args], capture_output=True, text=True, timeout=60)
    assert done.returncode == 0 or not check, done.stderr
    return done


def call(port, path, body=None, token="ada-test-token"):
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    request = urllib.request.Request(f"http://127.0.0.1:{port}{path}", body and json.dumps(body).encode(), headers)
    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as error:
        return error.code, error.read()


def serve(check):
    """Start a container, run `check` against it and expect a clean stop."""
    name = docker("run", "-d", "-p", "127.0.0.1::8080", "-e", "API_TOKENS=ada=ada-test-token", *LIMITS, IMAGE).stdout.strip()
    try:
        port = docker("port", name, "8080").stdout.strip().rsplit(":", 1)[1]
        deadline = time.monotonic() + 10
        while True:
            try:
                assert call(port, "/healthz", token="")[0] == 200
                break
            except OSError:
                assert time.monotonic() < deadline, docker("logs", name).stderr
                time.sleep(0.1)
        result = check(port)
        docker("stop", "-t", "5", name)
        code = docker("inspect", "-f", "{{.State.ExitCode}}", name).stdout.strip()
        assert code == "0", f"stopped with {code}"
        return result
    finally:
        docker("rm", "-f", name)


def create(port):
    assert call(port, "/customers/1", token="wrong")[0] == 401
    status, body = call(port, "/customers", {"name": "Acme"})
    assert status == 201, (status, body)
    return json.loads(body)


assert docker("inspect", "-f", "{{.Config.User}}", IMAGE).stdout.strip() not in ("", "0", "root")
copied = docker("create", IMAGE).stdout.strip()
for name in ("LICENSE", "blood/LICENSE", "blood/THIRD-PARTY-NOTICES.md", "blood/UNICODE-LICENSE.txt"):
    docker("cp", f"{copied}:/app/licenses/{name}", "-")
docker("rm", copied)
try:
    for _ in range(2):  # A repeated migration must change nothing.
        docker("run", "--rm", *LIMITS, IMAGE, "migrate")
    assert docker("run", "--rm", *LIMITS, IMAGE, "migrat", check=False).returncode not in (0, 125)
    made = serve(create)
    status, body = serve(lambda port: call(port, f"/customers/{made['id']}"))
    assert (status, json.loads(body)) == (200, made)
finally:
    docker("volume", "rm", "-f", VOLUME)
print("The image migrates, serves, stops cleanly and keeps its data")
