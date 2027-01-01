"""Check how a server built from the PostgreSQL template treats certificates, against a PostgreSQL of its own."""
import os
import shutil
import signal
import socket
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

# PostgreSQL refuses to run as root.
USER = {"user": "postgres"} if os.geteuid() == 0 else {}


def free_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def certificates(folder):
    """Two authorities, and certificates of the first one for localhost and for another name."""
    def openssl(*arguments):
        subprocess.run(["openssl", *arguments], cwd=folder, check=True, capture_output=True, timeout=60)

    key = ["-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:P-256", "-nodes"]
    for name in ("ca", "stranger"):
        openssl("req", "-x509", *key, "-keyout", f"{name}.key", "-out", f"{name}.pem", "-days", "2", "-subj", f"/CN={name}",
                "-addext", "keyUsage=critical,keyCertSign")
    for name, host in (("right", "localhost"), ("wrong", "database.example")):
        openssl("req", *key, "-keyout", f"{name}.key", "-out", f"{name}.csr", "-subj", f"/CN={host}")
        (folder / f"{name}.ext").write_text(f"subjectAltName=DNS:{host}\nextendedKeyUsage=serverAuth\n")
        openssl("x509", "-req", "-in", f"{name}.csr", "-CA", "ca.pem", "-CAkey", "ca.key", "-CAcreateserial",
                "-days", "2", "-extfile", f"{name}.ext", "-out", f"{name}.pem")


def check(server):
    binaries = Path(subprocess.run(["pg_config", "--bindir"], check=True, capture_output=True, text=True).stdout.strip())
    with tempfile.TemporaryDirectory() as temporary:
        folder, port = Path(temporary), free_port()
        certificates(folder)
        (folder / "password").write_text("secret")
        if USER:
            for path in (folder, *folder.iterdir()):
                shutil.chown(path, USER["user"])

        def postgres(program, *arguments):
            subprocess.run([binaries / program, "-D", "data", *arguments], cwd=folder, check=True, stdout=subprocess.DEVNULL, timeout=60, **USER)

        def present(certificate):
            settings = f"-p {port} -k {folder} -c listen_addresses=127.0.0.1 -c ssl=on -c ssl_cert_file={folder}/{certificate}.pem -c ssl_key_file={folder}/{certificate}.key"
            postgres("pg_ctl", "-w", "-l", "log", "-o", settings, "restart")

        def environment(mode="?sslmode=verify-full", host="localhost", trust="ca"):
            values = {"DATABASE_URL": f"postgres://boot:secret@{host}:{port}/postgres{mode}"}
            return {**values, "DATABASE_CA_FILE": str(folder / f"{trust}.pem")} if trust else values

        def migrate(**options):
            return subprocess.run([server, "migrate"], env=environment(**options), capture_output=True, text=True, timeout=60)

        def connects(**options):
            return migrate(**options).returncode == 0

        postgres("initdb", "-U", "boot", "--auth=scram-sha-256", "--pwfile=password")
        access = folder / "data/pg_hba.conf"
        access.write_text("hostssl all all 127.0.0.1/32 scram-sha-256\n")
        try:
            present("right")
            assert connects(), "a trusted certificate was refused"
            assert not connects(trust=None), "a certificate unknown to the system was accepted"
            assert not connects(trust="stranger"), "a certificate of another authority was accepted"
            assert not connects(mode="?sslmode=require", host="127.0.0.1"), "a certificate without this address was accepted"
            serve(server, environment())
            present("wrong")
            assert not connects(), "a certificate for another name was accepted"
            assert not connects(mode="?sslmode=require"), "sslmode=require accepted a certificate for another name"
            access.write_text("host all all 127.0.0.1/32 scram-sha-256\n")
            present("right")
            assert connects(mode="?sslmode=disable"), "the server should also allow unencrypted connections now"
            for mode in ("", "?sslmode=prefer"):
                assert "SslModeIsNotSet" in migrate(mode=mode).stderr, "the app accepted an address that allows both"
        except BaseException:
            if (folder / "log").exists():
                print((folder / "log").read_text())
            raise
        finally:
            subprocess.run([binaries / "pg_ctl", "-D", "data", "-m", "immediate", "stop"], cwd=folder, stdout=subprocess.DEVNULL, timeout=60, **USER)


def serve(server, environment):
    """Several threads share encrypted connections."""
    port = free_port()
    process = subprocess.Popen([server], env={**environment, "PORT": str(port), "API_TOKENS": "ada=secret"})
    headers = {"Authorization": "Bearer secret", "Content-Type": "application/json"}

    def call(path, body=None):
        return urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{port}{path}", body, headers), timeout=10).status

    try:
        for _ in range(100):
            try:
                assert call("/healthz") == 200
                break
            except urllib.error.URLError:
                time.sleep(0.1)
        assert call("/notes", b'{"text":"milk"}') == 201
        answers = []
        # Not a ThreadPoolExecutor, which needs the standard module that tools/queue.py hides.
        clients = [threading.Thread(target=lambda: answers.extend(call("/notes/1") for _ in range(25))) for _ in range(16)]
        for client in clients:
            client.start()
        for client in clients:
            client.join()
        assert answers == [200] * 400
        process.send_signal(signal.SIGTERM)
        assert process.wait(timeout=10) == 0
    finally:
        process.kill()
