"""Build the service and call it with tokens that OpenSSL signed, while the provider changes its keys and stops. Needs openssl."""
import base64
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
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
ISSUER, AUDIENCE = "https://login.example/", "https://shop.example"


class Provider(BaseHTTPRequestHandler):
    """Publishes `keys` and counts the requests."""
    keys, asked = [], 0

    def do_GET(self):
        Provider.asked += 1
        body = json.dumps({"keys": Provider.keys}).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_):
        pass


def encoded(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


class Key:
    def __init__(self, folder, name):
        self.name, self.file = name, Path(folder, f"{name}.pem")
        self.openssl("genrsa", "-out", self.file, "2048")
        self.modulus = bytes.fromhex(self.openssl("rsa", "-in", self.file, "-noout", "-modulus").decode().strip().split("=")[1])

    def openssl(self, *arguments, data=b""):
        return subprocess.run(["openssl", *arguments], input=data, check=True, capture_output=True, timeout=60).stdout

    def public(self):
        return {"kty": "RSA", "kid": self.name, "use": "sig", "alg": "RS256", "n": encoded(self.modulus), "e": "AQAB"}

    def token(self, kid=None, **changes):
        claims = {"iss": ISSUER, "aud": [AUDIENCE], "sub": "ada", "exp": int(time.time()) + 600, **changes}
        signed = ".".join(encoded(json.dumps(part).encode()) for part in ({"alg": "RS256", "kid": kid or self.name}, claims))
        return f"{signed}.{encoded(self.openssl('dgst', '-sha256', '-sign', self.file, data=signed.encode()))}"


def free_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def call(port, token, path="/me"):
    client = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    client.request("GET", path, headers={"Authorization": f"Bearer {token}"})
    answer = client.getresponse()
    body = json.loads(answer.read())
    client.close()
    return body["name"] if answer.status == 200 else answer.status


def expect(what, got, wanted):
    assert got == wanted, f"{what}: {got!r} instead of {wanted!r}"
    print(f"{what}: {got}")


def check(port, folder, provider, first):
    good = first.token()
    expect("valid token", call(port, good), "ada")
    expect("operation for admins, without the role", call(port, good, "/admin"), 403)
    expect("operation for admins, with the role", call(port, first.token(realm_access={"roles": ["admin"]}), "/admin"), "ada")
    head, claims, signature = good.split(".")
    other = encoded(json.dumps({"iss": ISSUER, "aud": AUDIENCE, "sub": "grace", "exp": int(time.time()) + 600}).encode())
    expect("another name under the same signature", call(port, f"{head}.{other}.{signature}"), 401)
    second = Key(folder, "second")
    expect("signed with another key", call(port, second.token(kid="first")), 401)
    for what, changes in {"another issuer": {"iss": "https://evil.example/"}, "another audience": {"aud": "other"}, "expired": {"exp": int(time.time()) - 61}}.items():
        expect(what, call(port, first.token(**changes)), 401)
    expect("requests to the provider", Provider.asked, 1)

    Provider.keys.append(second.public())
    expect("new key without a restart", call(port, second.token()), "ada")
    expect("requests to the provider", Provider.asked, 2)
    provider.shutdown()
    provider.server_close()
    expect("provider stopped", call(port, second.token()), "ada")


def main(compiler):
    with tempfile.TemporaryDirectory() as temporary:
        project = Path(temporary, "project")
        shutil.copytree(HERE, project)
        shutil.copytree(HERE.parents[1] / "packages", project / "packages")
        for command in (["check"], ["lint"], ["build", "app.main", "-o", "server"]):
            subprocess.run([compiler, *command], cwd=project, check=True, stdout=sys.stderr, timeout=300)
        first = Key(temporary, "first")
        Provider.keys = [first.public()]
        provider = HTTPServer(("127.0.0.1", 0), Provider)
        threading.Thread(target=provider.serve_forever, daemon=True).start()
        port = free_port()
        environment = {"PORT": str(port), "OIDC_ISSUER": ISSUER, "OIDC_AUDIENCE": AUDIENCE, "OIDC_KEYS_URL": f"http://127.0.0.1:{provider.server_port}/keys"}
        with open(Path(temporary, "log"), "w+") as log:
            server = subprocess.Popen([project / "server"], env=environment, stderr=log)
            try:
                for _ in range(100):
                    try:
                        call(port, "")
                        break
                    except ConnectionRefusedError:
                        time.sleep(0.05)
                check(port, temporary, provider, first)
                server.send_signal(signal.SIGTERM)
                expect("exit code", server.wait(timeout=10), 0)
                log.seek(0)
                reasons = [line["fields"]["error"].split()[0] for line in map(json.loads, log) if line["msg"] == "token refused"]
                expect("reasons in the log", reasons, [f"Error.{name}" for name in ("InvalidSignature", "InvalidSignature", "InvalidIssuer", "InvalidAudience", "Expired")])
            except BaseException:
                log.seek(0)
                print(log.read())
                raise
            finally:
                server.kill()
        failed = subprocess.run([project / "server"], env=environment, stderr=subprocess.PIPE, timeout=30)
        assert failed.returncode != 0 and b"KeysUnavailable" in failed.stderr, failed
        print("start without the provider: refused")


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
