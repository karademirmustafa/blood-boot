"""Check that a server built from the PostgreSQL template reads the right rows through a PgBouncer of its own."""
import json
import os
import socket
import subprocess
import tempfile
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path

from test_tls import USER, free_port


def reachable(port):
    for _ in range(100):
        try:
            socket.create_connection(("127.0.0.1", port), timeout=1).close()
            return
        except OSError:
            time.sleep(0.05)
    raise AssertionError(f"nothing listens on port {port}")


def check(server):
    """DATABASE_URL names a migrated database. Two instances then share two connections to it."""
    url = urllib.parse.urlsplit(os.environ["DATABASE_URL"])
    port, ports = free_port(), [free_port(), free_port()]
    with tempfile.TemporaryDirectory() as temporary:
        settings = Path(temporary, "pgbouncer.ini")
        # Without max_prepared_statements, PgBouncer does not tell apart what its clients prepared.
        settings.write_text(f"""[databases]
* = host={url.hostname} port={url.port or 5432} user={url.username} password={url.password}
[pgbouncer]
listen_addr = 127.0.0.1
listen_port = {port}
unix_socket_dir =
auth_type = any
pool_mode = transaction
max_prepared_statements = 0
default_pool_size = 2
""")
        # PgBouncer refuses to run as root.
        os.chmod(temporary, 0o755)
        environment = {**os.environ, "API_TOKENS": "ada=secret", "DATABASE_URL": url._replace(netloc=f"{url.username}@127.0.0.1:{port}").geturl()}
        log = open(Path(temporary, "log"), "w+")
        running = [subprocess.Popen(["pgbouncer", "-q", settings], stderr=log, **USER)]
        try:
            reachable(port)
            for own in ports:
                running.append(subprocess.Popen([server], env={**environment, "PORT": str(own)}, stderr=log))
                reachable(own)
            wrong = []

            def call(number, path, body=None):
                headers = {"Authorization": "Bearer secret", "Content-Type": "application/json"}
                request = urllib.request.Request(f"http://127.0.0.1:{ports[number % 2]}{path}", body, headers)
                return json.load(urllib.request.urlopen(request, timeout=10))

            def client(number):
                try:
                    for turn in range(25):
                        text = f"{number}.{turn}"
                        note = call(number, "/notes", json.dumps({"text": text}).encode())
                        assert call(number + turn, f"/notes/{note['id']}")["text"] == text
                except Exception as error:
                    wrong.append(repr(error))

            clients = [threading.Thread(target=client, args=(number,)) for number in range(12)]
            for one in clients:
                one.start()
            for one in clients:
                one.join()
            assert not wrong, wrong[:3]
        except BaseException:
            log.seek(0)
            print(log.read()[-3000:])
            raise
        finally:
            for process in reversed(running):
                process.terminate()
                process.wait(timeout=10)
            log.close()
