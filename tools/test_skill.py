"""Build a template of the skill as a project of its own, the way an agent would, and send real requests.

With --postgres, DATABASE_URL and TEST_DATABASE_URL name an empty database, which may be the same one.
It also starts a PostgreSQL of its own to check encrypted connections, and a PgBouncer, so it needs their programs and openssl."""
import contextlib
import json
import os
import re
import resource
import shutil
import signal
import socket
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import test_pooler
import test_tls

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills/blood-boot"
URL = "https://github.com/karademirmustafa/blood-boot.git"


def run(*command, cwd, path=None):
    environment = {**os.environ, "BLOOD_PKG_ALLOW_LOCAL": "1"}
    if path:
        environment["PATH"] = f"{path}:{environment['PATH']}"
    subprocess.run(command, cwd=cwd, check=True, timeout=300, env=environment)


def publish(folder):
    """A Git repository with the modules as they are now, so that unmerged changes are tested too."""
    shutil.copytree(ROOT / "packages", folder / "packages")
    run("git", "init", "-q", "-b", "main", cwd=folder)
    run("git", "add", "-A", cwd=folder)
    run("git", "-c", "user.name=test", "-c", "user.email=test@localhost", "commit", "-qm", "test", cwd=folder)


def status(request, timeout=5):
    try:
        return urllib.request.urlopen(request, timeout=timeout).status
    except urllib.error.HTTPError as error:
        return error.code


def build_tool(compiler, folder):
    run(compiler, "build", "-o", folder / "boot", cwd=ROOT / "cli")
    return folder / "boot"


def start(tool, compiler, project, source, *options):
    """A new project with the modules of `source`."""
    run(tool, "new", project, "--modules", source.as_uri(), *options, cwd=project.parent, path=compiler.parent)
    manifest = (project / "app/package.blood").read_text()
    assert URL not in manifest and manifest.count(source.as_uri()) == 4


def check_failures(tool, folder):
    """Scripts see a refusal, and without a compiler the files stay and the message says how to go on."""
    done = subprocess.run([tool, "new", "lonely"], cwd=folder, env={"PATH": str(folder)}, capture_output=True, text=True, timeout=60)
    assert done.returncode == 2 and "blood pkg lock" in done.stderr and (folder / "lonely/app/main.blood").exists(), done.stderr
    assert subprocess.run([tool, "remove", "notes"], cwd=folder, timeout=60).returncode == 2


def add_resources(tool, project):
    """Several resources, so that each one finds those before it. cli/main_tests.blood covers what the tool refuses."""
    run(tool, "add", "Task", "tasks", "title:text:sort:max=80", "done:bool:filter", "minutes:int:filter:sort:min=1:max=5", cwd=project)
    run(tool, "add", "Partner", "partner_api", "quantity:int", cwd=project)
    run(tool, "add", "OrderLine", "order_lines", "quantity:int:sort:min=10", "task:tasks", "note:notes:optional", "code:text:unique:filter", "belongs_to:text:optional:max=80", cwd=project)
    run(tool, "add", "Category", "categories", "name:text:sort:unique", "--writers", "admin", cwd=project)
    run(tool, "add", "Shelf", "shelves", "category:categories", "co_owner:text", "size:int", "--writers", "shelf-keeper", cwd=project)
    run(tool, "add", "Plan", "plans", "shelf:shelves", "title:text", cwd=project)
    run(tool, "add", "Step", "steps", "plan:plans", "category:categories:filter:optional", "due:int:optional:filter:min=0", "urgent:bool:optional", "title:text:sort", cwd=project)
    run(tool, "extend", "order_lines", "remark:text:optional", "level:int:default=3:max=9", cwd=project)
    run(tool, "extend", "shelves", "locked:bool:default=false", "state:text:default=in use", cwd=project)


def check_removal(tool, compiler, project, source, options):
    """A project without the sample works."""
    start(tool, compiler, project, source, *options)
    run(tool, "add", "Task", "tasks", "title:text", cwd=project)
    run(tool, "remove", "notes", cwd=project)
    for command in (["check"], ["lint"], ["test"]):
        run(compiler, *command, cwd=project)


@contextlib.contextmanager
def serving(project, more={}, **options):
    """The server and its address, once it answers."""
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    settings = {"PORT": str(port), "API_TOKENS": "ada=secret,bob=other", "API_ROLES": "ada=admin", "WEB_ORIGINS": "https://app.example"}
    server = subprocess.Popen([project / "server"], cwd=project, env={**os.environ, **settings, **more}, **options)
    try:
        base = f"http://127.0.0.1:{port}"
        for _ in range(50):
            try:
                assert status(f"{base}/healthz") == 200
                break
            except urllib.error.URLError:
                time.sleep(0.1)
        yield server, base
    finally:
        server.kill()


def refused_id(request):
    try:
        urllib.request.urlopen(request, timeout=5)
    except urllib.error.HTTPError as error:
        assert error.code == 500
        assert error.headers["Cache-Control"] == "no-store"
        return error.headers["X-Request-Id"]
    raise AssertionError("expected 500")


def statement(project, postgres, text):
    """Changes the database behind the back of the server."""
    if postgres:
        subprocess.run(["psql", "-qX", "-v", "ON_ERROR_STOP=1", os.environ["DATABASE_URL"], "-c", text], check=True, timeout=30)
    else:
        with contextlib.closing(sqlite3.connect(project / "app.db")) as database, database:
            database.execute(text)


def check_log(project, postgres):
    """Without its table, requests fail. The log must name the route and the statement under the ID of each, but not what the user sent."""
    statement(project, postgres, "ALTER TABLE notes RENAME TO gone")
    with serving(project, stderr=subprocess.PIPE, text=True) as (server, base):
        headers = {"Authorization": "Bearer secret", "Content-Type": "application/json"}
        ids = []
        request = urllib.request.Request(f"{base}/notes", b'{"text":"milk"}', headers)
        threads = [threading.Thread(target=lambda: ids.append(refused_id(request))) for _ in range(20)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        server.send_signal(signal.SIGTERM)
        log = server.communicate(timeout=10)[1]
        assert len(set(ids)) == 20 and "milk" not in log and "secret" not in log, log
        for request_id in ids:
            _, failure, end = (line for line in log.splitlines() if f"span={request_id}" in line)
            assert "database failure" in failure and "INSERT INTO notes" in failure, log
            assert "method=POST route=/notes http_status=500" in end, log
    statement(project, postgres, "ALTER TABLE gone RENAME TO notes")


def check_unreadable(project):
    """A row that another program wrote with a wrong type must leave one reason in the log. Only SQLite stores it."""
    with contextlib.closing(sqlite3.connect(project / "app.db")) as database, database:
        database.execute("INSERT INTO notes(id, owner, text) VALUES(99, 'ada', x'ff')")
    with serving(project, stderr=subprocess.PIPE, text=True) as (server, base):
        request_id = refused_id(urllib.request.Request(f"{base}/notes/99", headers={"Authorization": "Bearer secret"}))
        server.send_signal(signal.SIGTERM)
        log = server.communicate(timeout=10)[1]
        errors = [line for line in log.splitlines() if "ERROR" in line]
        assert len(errors) == 1 and "error=Error.Decode" in errors[0] and f"span={request_id}" in errors[0], log


def exchange(port, data):
    """The status line for raw bytes. The server may answer and close before it has read them all."""
    with socket.create_connection(("127.0.0.1", port), timeout=5) as client:
        with contextlib.suppress(ConnectionError):
            client.sendall(data)
        return client.recv(4096).split(b"\r\n")[0]


def check_limits(project):
    """Oversized requests are refused, and clients that never finish theirs must not stop the others."""
    with serving(project, stderr=subprocess.DEVNULL, preexec_fn=lambda: resource.setrlimit(resource.RLIMIT_NOFILE, (100, 100))) as (_, base):
        port = int(base.rsplit(":", 1)[1])
        post = b"POST /notes HTTP/1.1\r\nHost: x\r\n"
        assert b" 413 " in exchange(port, post + b"Content-Length: 1048577\r\n\r\n")
        chunk = b"10000\r\n" + b"a" * 65536 + b"\r\n"
        assert b" 413 " in exchange(port, post + b"Transfer-Encoding: chunked\r\n\r\n" + chunk * 17)
        assert b" 431 " in exchange(port, post + b"X-Long: " + b"a" * 40000 + b"\r\n\r\n")
        assert b" 431 " in exchange(port, post + b"X-A: b\r\n" * 100 + b"\r\n")
        # Within the limits, the login refuses these.
        assert b" 401 " in exchange(port, post + b"X-A: b\r\n" * 99 + b"\r\n")
        assert b" 401 " in exchange(port, post + b"Cookie: " + b"a" * 30000 + b"\r\n\r\n")
        assert b" 401 " in exchange(port, post + b"Content-Length: 1048576\r\n\r\n" + b"a" * 1048576)
        slow = []
        for _ in range(50):
            slow.append(socket.create_connection(("127.0.0.1", port), timeout=5))
            slow[-1].sendall(post)
        assert status(f"{base}/healthz") == 200
        # More connections than the limit for open files block everyone, until they end. Linux lets new ones wait, macOS resets them.
        for _ in range(60):
            slow.append(socket.create_connection(("127.0.0.1", port), timeout=5))
        # A busy machine may not have taken them all yet.
        for _ in range(10):
            try:
                status(f"{base}/healthz")
            except OSError:
                break
            time.sleep(0.2)
        else:
            raise AssertionError("expected no answer")
        for client in slow:
            client.close()
        for _ in range(50):
            with contextlib.suppress(ConnectionError, urllib.error.URLError):
                assert status(f"{base}/healthz") == 200
                break
            time.sleep(0.1)
        else:
            raise AssertionError("the server did not recover")


def check_server(project):
    with serving(project) as (server, base):
        headers = {"Authorization": "Bearer secret", "Content-Type": "application/json"}
        assert status(urllib.request.Request(f"{base}/notes", b'{"text":"milk"}', headers)) == 201
        assert status(urllib.request.Request(f"{base}/notes/1", headers=headers)) == 200
        assert status(f"{base}/notes/1") == 401
        try:
            urllib.request.urlopen(urllib.request.Request(f"{base}/notes", b'{"text":5}', headers), timeout=5)
            raise AssertionError("a number was accepted as a text")
        except urllib.error.HTTPError as refused:
            assert refused.code == 422 and json.load(refused)["errors"] == [{"detail": "must be a text", "pointer": "#/text"}]
        # A browser asks without a token, and it sends text/plain to any site without asking.
        asked = {"Origin": "https://app.example", "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "authorization"}
        assert status(urllib.request.Request(f"{base}/notes", headers=asked, method="OPTIONS")) == 204
        assert status(urllib.request.Request(f"{base}/notes/1", headers={**headers, "Origin": "https://app.example"})) == 200
        foreign = {"Authorization": "Bearer secret", "Content-Type": "text/plain", "Origin": "https://evil.example"}
        assert status(urllib.request.Request(f"{base}/notes", b'{"text":"evil"}', foreign)) == 403
        assert status(urllib.request.Request(f"{base}/notes/2", headers=headers)) == 404
        task = b'{"title":"milk","done":false,"minutes":5}'
        assert status(urllib.request.Request(f"{base}/tasks", task, headers)) == 201
        assert status(urllib.request.Request(f"{base}/tasks/1", task, headers, method="PUT")) == 200
        assert json.load(urllib.request.urlopen(urllib.request.Request(f"{base}/tasks", headers=headers), timeout=5)) == [{"id": 1, **json.loads(task)}]
        line = b'{"quantity":12,"task_id":1,"note_id":1,"code":"a"}'
        assert status(urllib.request.Request(f"{base}/order_lines", line, headers)) == 201
        assert status(urllib.request.Request(f"{base}/order_lines", line.replace(b":1,", b":2,").replace(b'"a"', b'"b"'), headers)) == 404
        assert status(urllib.request.Request(f"{base}/order_lines", line, headers)) == 409
        plain = urllib.request.Request(f"{base}/order_lines", b'{"quantity":12,"task_id":1,"code":"c"}', headers)
        made = json.load(urllib.request.urlopen(plain, timeout=5))["id"]
        assert status(urllib.request.Request(f"{base}/order_lines/{made}", headers=headers, method="DELETE")) == 204
        assert status(urllib.request.Request(f"{base}/tasks/1", headers=headers, method="DELETE")) == 409
        assert status(urllib.request.Request(f"{base}/order_lines/1", headers=headers, method="DELETE")) == 204
        assert status(urllib.request.Request(f"{base}/tasks/1", headers=headers, method="DELETE")) == 204
        category, bob = b'{"name":"food"}', {**headers, "Authorization": "Bearer other"}
        assert status(urllib.request.Request(f"{base}/categories", category, bob)) == 403
        assert status(urllib.request.Request(f"{base}/categories", category, headers)) == 201
        assert status(urllib.request.Request(f"{base}/categories/1", headers=bob)) == 200
        assert status(f"{base}/categories") == 200
        assert status(f"{base}/categories/1") == 401
        assert status(f"{base}/shelves") == 401
        server.send_signal(signal.SIGTERM)
        assert server.wait(timeout=10) == 0


class Link:
    """Passes connections on to PostgreSQL. It can cut them, or go silent like a network that loses packets."""
    def __init__(self, host, port):
        self.target, self.state, self.open = (host, port), "up", []
        self.listener = socket.create_server(("127.0.0.1", 0))
        self.port = self.listener.getsockname()[1]
        threading.Thread(target=self.accept, daemon=True).start()

    def accept(self):
        while True:
            client = self.listener.accept()[0]
            self.open.append(client)
            if self.state == "down":
                client.close()
                continue
            server = socket.create_connection(self.target)
            self.open.append(server)
            for source, sink in ((client, server), (server, client)):
                threading.Thread(target=self.copy, args=(source, sink), daemon=True).start()

    def copy(self, source, sink):
        with contextlib.suppress(OSError):
            while data := source.recv(65536):
                if self.state != "silent":
                    sink.sendall(data)
            sink.shutdown(socket.SHUT_WR)

    def set(self, state):
        self.state = state
        # A silent network loses nothing that arrives later, so end those connections when it is back.
        if state != "silent":
            for end in self.open:
                with contextlib.suppress(OSError):
                    end.shutdown(socket.SHUT_RDWR)
            self.open.clear()


def wait_ready(base, code):
    """The seconds until /readyz answers `code`."""
    begun = time.monotonic()
    while status(f"{base}/readyz") != code:
        assert time.monotonic() - begun < 15, f"/readyz does not answer {code}"
        time.sleep(0.02)
    return time.monotonic() - begun


def check_ready(project):
    """/readyz follows the database and a stop, while /healthz and the other requests go on."""
    url = urllib.parse.urlsplit(os.environ["DATABASE_URL"])
    link = Link(url.hostname, url.port or 5432)
    through = url._replace(netloc=f"{url.username}:{url.password}@127.0.0.1:{link.port}").geturl()
    with serving(project, {"DATABASE_URL": through, "STOP_DELAY": "3"}) as (server, base):
        times = [wait_ready(base, 200)]
        for state, code in (("down", 503), ("up", 200), ("silent", 503), ("up", 200)):
            link.set(state)
            times.append(wait_ready(base, code))
            assert status(f"{base}/healthz") == 200
        server.send_signal(signal.SIGTERM)
        begun = time.monotonic()
        times.append(wait_ready(base, 503))
        assert status(urllib.request.Request(f"{base}/notes", headers={"Authorization": "Bearer secret"})) == 200
        assert server.wait(timeout=10) == 0
        assert 2.5 < time.monotonic() - begun < 5
    with serving(project, {"STOP_DELAY": "60"}) as (server, base):
        wait_ready(base, 200)
        server.send_signal(signal.SIGTERM)
        wait_ready(base, 503)
        server.send_signal(signal.SIGTERM)
        assert server.wait(timeout=10) == 0
    print("Seconds until /readyz showed the start, cut, back, silent, back and stop:", *(f"{t:.1f}" for t in times))


def check_slow(project):
    """A query that waits for a locked row ends by itself. The other requests go on, also when each thread waits for one."""
    headers = {"Authorization": "Bearer secret", "Content-Type": "application/json"}
    with serving(project, {"DATABASE_URL": os.environ["DATABASE_URL"] + "&options=-c%20search_path%3Dpublic"}) as (_, base):
        made = json.load(urllib.request.urlopen(urllib.request.Request(f"{base}/notes", b'{"text":"milk"}', headers), timeout=5))["id"]
        change = urllib.request.Request(f"{base}/notes/{made}", b'{"text":"oats"}', headers, method="PUT")
        lock = subprocess.Popen(["psql", "-qX", os.environ["DATABASE_URL"]], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        lock.stdin.write(f"BEGIN; SELECT id FROM notes WHERE id = {made} FOR UPDATE;\n")
        lock.stdin.flush()
        lock.stdout.readline()
        begun = time.monotonic()
        slow = []
        clients = [threading.Thread(target=lambda: slow.append(status(change, 20))) for _ in range(10)]
        for client in clients:
            client.start()
        time.sleep(5)  # Longer than /readyz needs to notice an outage.
        assert status(f"{base}/readyz") == 200
        assert [status(f"{base}/healthz") for _ in range(50)] == [200] * 50 and not slow
        for client in clients:
            client.join()
        assert status(f"{base}/readyz") == 200
        assert slow == [503] * 10 and 9 < time.monotonic() - begun < 13
        lock.communicate("ROLLBACK;\n", timeout=10)
        assert status(change) == 200


def open_list(project):
    """Lets everyone read the list of categories, as SKILL.md says."""
    for name, old, new in (
        ("categories", '@http.get(path: "/", body_plan: .Worker)\n', '@http.get(path: "/", public: true, body_plan: .Worker)\n'),
        ("categories", "        let _ = boot.auth.user(auth)?\n", ""),
        ("categories_tests", 'assert http.call(.Get, "/categories").status == 401', 'assert http.call(.Get, "/categories").status == 200'),
    ):
        file = project / f"app/{name}.blood"
        text = file.read_text()
        assert old in text
        file.write_text(text.replace(old, new, 1))


def rebuild_notes(project):
    """SQLite changes some tables only by building a new one while foreign keys are off."""
    api, last = project / "app/api.blood", "Shelves.state_migration(12),\n"
    text = api.read_text()
    assert text.count(last) == 1
    api.write_text(text.replace(last, last + """        sql.Migration { version: 13, name: "rebuild_notes", up: "PRAGMA foreign_keys = OFF; CREATE TABLE new_notes(id INTEGER PRIMARY KEY, owner TEXT NOT NULL, text TEXT NOT NULL); INSERT INTO new_notes SELECT * FROM notes; DROP TABLE notes; ALTER TABLE new_notes RENAME TO notes" },
"""))


def check_waiting(project, postgres):
    """Migrations at the same time wait for each other, on SQLite also beyond its timeout of 5 seconds."""
    def migrate():
        return subprocess.Popen([project / "server", "migrate"], cwd=project)

    shown, refused = (subprocess.run([project / "server", *wanted], cwd=project, env={**os.environ, "API_TOKENS": "ada=secret"}, capture_output=True, text=True, timeout=60) for wanted in (["pending"], []))
    assert shown.returncode == 0 and "-- 1 create_notes\nCREATE TABLE notes(" in shown.stdout, shown
    assert refused.returncode != 0 and "run migrate first" in refused.stderr and "versions=1," in refused.stderr, refused
    if not postgres:
        with contextlib.closing(sqlite3.connect(project / "app.db", isolation_level=None)) as other:
            other.execute("BEGIN IMMEDIATE")
            waiting = migrate()
            time.sleep(7)
            assert waiting.poll() is None, "migrate must wait"
            other.execute("ROLLBACK")
            assert waiting.wait(timeout=30) == 0
        for _ in range(10):
            for file in project.glob("app.db*"):
                file.unlink()
            assert [rival.wait(timeout=60) for rival in [migrate() for _ in range(4)]] == [0] * 4
    assert [rival.wait(timeout=60) for rival in [migrate() for _ in range(4)]] == [0] * 4
    assert subprocess.run([project / "server", "pending"], cwd=project, capture_output=True, text=True, timeout=60).stdout == "Nothing to migrate\n"


def main(compiler, template):
    version = json.loads((ROOT / "tools/toolchain.json").read_text())["version"]
    assert re.findall(r'toolchain: "(.+?)"', (template / "workspace.blood").read_text()) == [version]
    with tempfile.TemporaryDirectory() as temporary:
        source, project = Path(temporary, "source"), Path(temporary, "project")
        publish(source)
        options = ["--postgres"] if "postgres" in template.name else []
        tool = build_tool(compiler, Path(temporary))
        check_failures(tool, Path(temporary))
        check_removal(tool, compiler, Path(temporary, "removal"), source, options)
        start(tool, compiler, project, source, *options)
        add_resources(tool, project)
        open_list(project)
        if "postgres" not in template.name:
            rebuild_notes(project)
            shutil.copy(ROOT / "tools/migrate_tests.blood", project / "app")
        for command in (["check"], ["lint"], ["test"], ["build", "--dev", "app.main", "-o", "server"]):
            run(compiler, *command, cwd=project)
        if "postgres" in template.name:
            # What follows # hides the schema from the driver. The test must stop before it writes anywhere else.
            url = os.environ["TEST_DATABASE_URL"]
            for wrong, error in ((url + "#x", "SearchPathIsIgnored"), (url.split("?")[0], "SslModeIsNotSet")):
                changed = {**os.environ, "BLOOD_PKG_ALLOW_LOCAL": "1", "TEST_DATABASE_URL": wrong}
                refused = subprocess.run([compiler, "test"], cwd=project, env=changed, capture_output=True, text=True, timeout=300)
                assert refused.returncode != 0 and error in refused.stdout + refused.stderr
        check_waiting(project, "postgres" in template.name)
        check_log(project, "postgres" in template.name)
        check_server(project)
        check_limits(project)
        if "postgres" in template.name:
            check_slow(project)
            test_tls.check(project / "server")
            test_pooler.check(project / "server")
            check_ready(project)
        else:
            check_unreadable(project)
    print(f"The skill's {template.name} and the resources added to it work as a project of their own")


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve(), SKILL / ("template-postgres" if "--postgres" in sys.argv else "template"))
