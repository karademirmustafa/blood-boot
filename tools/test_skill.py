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
import urllib.request
from pathlib import Path

import test_pooler
import test_tls

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills/blood-boot"
URL = "https://github.com/karademirmustafa/blood-boot.git"


def run(*command, cwd):
    subprocess.run(command, cwd=cwd, check=True, timeout=300, env={**os.environ, "BLOOD_PKG_ALLOW_LOCAL": "1"})


def publish(folder):
    """A Git repository with the modules as they are now, so that unmerged changes are tested too."""
    shutil.copytree(ROOT / "packages", folder / "packages")
    run("git", "init", "-q", "-b", "main", cwd=folder)
    run("git", "add", "-A", cwd=folder)
    run("git", "-c", "user.name=test", "-c", "user.email=test@localhost", "commit", "-qm", "test", cwd=folder)


def status(request):
    try:
        return urllib.request.urlopen(request, timeout=5).status
    except urllib.error.HTTPError as error:
        return error.code


def check_notes(compiler, template, folder, old):
    """The resource of the template is what the script writes, also in an `old` project, which has its API in main.blood."""
    shutil.copytree(template, folder)
    for name in ("notes.blood", "notes_tests.blood"):
        (folder / "app" / name).unlink()
    for name in ("api.blood", "main.blood"):
        file = folder / "app" / name
        file.write_text(file.read_text().replace("Notes", "Others").replace("notes", "others"))
    main, api = folder / "app/main.blood", folder / "app/api.blood"
    if old:
        main.write_text(main.read_text() + api.read_text().split("namespace app\n", 1)[1].replace("needs { Others }", "needs { boot.auth.Auth, sql.Db, std.Log, Others }"))
        api.write_text("namespace app\n\nconst UNRELATED: u64 = 1\n")
    run(compiler, "run", SKILL / "add_resource.blood", "--", "Note", "notes", "text:text", cwd=folder)
    assert '@http.mount(path: "/notes")' in (main if old else api).read_text()
    for name in ("notes.blood", "notes_tests.blood"):
        assert (folder / "app" / name).read_text().replace("Others.Live, ", "") == (template / "app" / name).read_text(), name


def add_resources(compiler, project):
    """Several resources, so that each one finds those before it. A refusal must leave every file as it was."""
    def add(*arguments):
        return subprocess.run([compiler, "run", SKILL / "add_resource.blood", "--", *arguments], cwd=project, timeout=300).returncode

    def files():
        return {path.name: path.read_text() for path in (project / "app").iterdir()}

    assert add("Task", "tasks", "title:text:sort", "done:bool:filter", "minutes:int:filter:sort") == 0
    assert add("Partner", "partner_api", "quantity:int") == 0
    assert add("OrderLine", "order_lines", "quantity:int:sort", "task:tasks", "note:notes") == 0
    assert add("Category", "categories", "name:text:sort", "--writers", "admin") == 0
    assert add("Shelf", "shelves", "category:categories", "co_owner:text", "size:int", "--writers", "shelf-keeper") == 0
    assert add("Plan", "plans", "shelf:shelves", "title:text") == 0
    assert add("Step", "steps", "plan:plans", "category:categories:filter", "title:text:sort") == 0
    api = project / "app/api.blood"
    api.write_text(api.read_text() + "\n@derive(Copy, Eq)\nenum Priority { Low, High }\n")
    before = files()
    assert "Tasks.migration(2),\n        PartnerApi.migration(3),\n        OrderLines.migration(4)," in before["api.blood"]
    for refused in (
        ["Task", "tasks", "title:text"],
        ["Note", "other_notes", "title:text"],
        ["Order", "orders"],
        ["Order", "orders", "select:text"],
        ["Order", "orders", "total:float"],
        ["Order", "orders", "total:int:sorted"],
        ["Order", "orders", "sort:text"],
        ["Order", "orders", "after:int:filter"],
        ["Order", "orders", "line:order_lines", "line_id:int"],
        ["Order", "orders", "total:int", "total:int"],
        ["Order", "../orders", "total:int"],
        ["Priority", "priorities", "total:int"],
        ["Choice", "option", "total:int"],
        ["Copy", "copies", "total:int"],
        ["String", "strings", "total:int"],
        ["Order", "clone", "total:int"],
        ["Order", "orders", "problems:text"],
        ["Order", "schema_migrations", "total:int"],
        ["Order", "sqlite_stats", "total:int"],
        ["Owner", "tasks_owner", "total:int"],
        ["Order", "orders", "task:tasks", "--writers", "admin"],
        ["Order", "orders", "total:int", "--writers"],
        ["Order", "orders", "total:int", "--writers", ""],
        ["Order", "orders", "total:int", "--writers", 'a"b'],
    ):
        assert add(*refused) == 2, refused
        assert files() == before, refused
    needs = "layer Api.Live: Api needs { Notes, Tasks, PartnerApi, OrderLines, Categories, Shelves, Plans, Steps }"
    for old, new in (("fn migrations()", "fn changes()"), (needs, needs + " fails { X }")):
        assert old in before["api.blood"]
        api.write_text(before["api.blood"].replace(old, new))
        changed = files()
        assert add("Order", "orders", "total:int") == 2
        assert files() == changed
    api.write_text(before["api.blood"])
    main = project / "app/main.blood"
    main.write_text(before["main.blood"].replace(", boot.auth.Roles(boot.auth.roles(settings.roles)?)", ""))
    changed = files()
    assert changed != before and add("Order", "orders", "total:int", "--writers", "admin") == 2
    assert files() == changed
    # An identity provider can give the roles too.
    main.write_text(changed["main.blood"].replace("boot.auth.Tokens(", "boot.auth.Provider("))
    assert add("Order", "orders", "total:int", "--writers", "admin") == 0
    for name in files().keys() - before.keys():
        (project / "app" / name).unlink()
    for name, text in before.items():
        (project / "app" / name).write_text(text)
    notes = project / "app/notes.blood"
    notes.write_text(before["notes.blood"].replace("owner TEXT NOT NULL", "writer TEXT NOT NULL") + "// boot.auth.user_with_role(\n")
    changed = files()
    assert add("Photo", "photos", "note:notes") == 2
    assert files() == changed
    notes.write_text(before["notes.blood"])
    tests = project / "app/database_tests.blood"
    if tests.exists():
        tests.write_text(before[tests.name].replace("fn test_database(", "fn database("))
        changed = files()
        assert add("Order", "orders", "total:int") == 2
        assert files() == changed
        tests.write_text(before[tests.name])


def check_removal(compiler, template, folder, url):
    """A project without the sample works, and what one script writes the other one removes."""
    def script(name, *arguments):
        return subprocess.run([compiler, "run", SKILL / name, "--", *arguments], cwd=folder, capture_output=True, text=True, timeout=300)

    def files():
        return {path.name: path.read_text() for path in (folder / "app").rglob("*.blood")}

    def add(*arguments):
        done = script("add_resource.blood", *arguments)
        assert done.returncode == 0, done.stderr

    def refused(reason):
        before, done = files(), script("remove_resource.blood", "notes")
        assert (done.returncode, files()) == (2, before) and reason in done.stderr, done.stderr

    shutil.copytree(template, folder)
    manifest = folder / "app/package.blood"
    manifest.write_text(manifest.read_text().replace(URL, url))
    refused("only resource")
    api = folder / "app/api.blood"
    text = api.read_text()
    api.write_text(text.replace("service Api {\n", 'service Api {\n    @http.get(path: "/version")\n    fn version() -> str\n\n'))
    refused("needs only `Notes`")
    api.write_text(text)
    add("Task", "tasks", "title:text")
    one = files()
    add("Link", "links", "note:notes")
    refused("links to `notes`")
    assert script("remove_resource.blood", "links").returncode == 0
    left = files()
    mark = "        // version: 3 was removed. Databases may have it, so do not use it again.\n"
    assert mark in left["api.blood"] and {**left, "api.blood": left["api.blood"].replace(mark, "")} == one
    add("Tag", "tags", "name:text", "--writers", "admin")
    assert "Tags.migration(4)," in files()["api.blood"]
    notes = folder / "app/notes.blood"
    sample = notes.read_text()
    notes.write_text(sample + "\nshareable struct Shelf {}\n")
    other = folder / "app/reports/other.blood"
    other.parent.mkdir()
    for use in ('const MOST: str = "SELECT count(*) FROM notes"', "fn short(note: Note) -> str { note.text }", "fn first() -> sql.Migration { Notes.migration(1) }", "fn shelf() -> Shelf { Shelf {} }"):
        other.write_text(f"namespace app\n\n{use}\n")
        refused(use)
    shutil.rmtree(other.parent)
    notes.write_text(sample)
    text = api.read_text()
    api.write_text(text.replace("Notes.migration(1),\n        ", "Notes.migration(1), "))
    refused("not alone on its line")
    api.write_text(text)
    assert script("remove_resource.blood", "notes").returncode == 0
    assert not [name for name, text in files().items() if "note" in (name + text).lower()]
    for command in (["pkg", "lock"], ["check"], ["lint"], ["test"]):
        run(compiler, *command, cwd=folder)


@contextlib.contextmanager
def serving(project, **options):
    """The server and its address, once it answers."""
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    settings = {"PORT": str(port), "API_TOKENS": "ada=secret,bob=other", "API_ROLES": "ada=admin", "WEB_ORIGINS": "https://app.example"}
    server = subprocess.Popen([project / "server"], cwd=project, env={**os.environ, **settings}, **options)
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
        return error.headers["X-Request-Id"]
    raise AssertionError("expected 500")


def check_log(project):
    """Without tables requests fail. The log must name the route and the statement under the ID of each, but not what the user sent."""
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
        assert b" 431 " in exchange(port, post + b"X-Long: " + b"a" * 20000 + b"\r\n\r\n")
        assert b" 431 " in exchange(port, post + b"X-A: b\r\n" * 32 + b"\r\n")
        # Within the limits, the login refuses these.
        assert b" 401 " in exchange(port, post + b"X-A: b\r\n" * 31 + b"\r\n")
        assert b" 401 " in exchange(port, post + b"Content-Length: 1048576\r\n\r\n" + b"a" * 1048576)
        slow = []
        for _ in range(50):
            slow.append(socket.create_connection(("127.0.0.1", port), timeout=5))
            slow[-1].sendall(post)
        assert status(f"{base}/healthz") == 200
        # More connections than the limit for open files block everyone, until they end. Linux lets new ones wait, macOS resets them.
        for _ in range(60):
            slow.append(socket.create_connection(("127.0.0.1", port), timeout=5))
        try:
            status(f"{base}/healthz")
            raise AssertionError("expected no answer")
        except OSError:
            pass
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
        line = b'{"quantity":2,"task_id":1,"note_id":1}'
        assert status(urllib.request.Request(f"{base}/order_lines", line, headers)) == 201
        assert status(urllib.request.Request(f"{base}/order_lines", line.replace(b"1", b"2"), headers)) == 404
        assert status(urllib.request.Request(f"{base}/tasks/1", headers=headers, method="DELETE")) == 409
        assert status(urllib.request.Request(f"{base}/order_lines/1", headers=headers, method="DELETE")) == 204
        assert status(urllib.request.Request(f"{base}/tasks/1", headers=headers, method="DELETE")) == 204
        category, bob = b'{"name":"food"}', {**headers, "Authorization": "Bearer other"}
        assert status(urllib.request.Request(f"{base}/categories", category, bob)) == 403
        assert status(urllib.request.Request(f"{base}/categories", category, headers)) == 201
        assert status(urllib.request.Request(f"{base}/categories/1", headers=bob)) == 200
        server.send_signal(signal.SIGTERM)
        assert server.wait(timeout=10) == 0


def rebuild_notes(project):
    """SQLite changes some tables only by building a new one while foreign keys are off."""
    api, last = project / "app/api.blood", "Steps.migration(8),\n"
    text = api.read_text()
    assert text.count(last) == 1
    api.write_text(text.replace(last, last + """        sql.Migration { version: 9, name: "rebuild_notes", up: "PRAGMA foreign_keys = OFF; CREATE TABLE new_notes(id INTEGER PRIMARY KEY, owner TEXT NOT NULL, text TEXT NOT NULL); INSERT INTO new_notes SELECT * FROM notes; DROP TABLE notes; ALTER TABLE new_notes RENAME TO notes" },
"""))


def check_waiting(project, postgres):
    """Migrations at the same time wait for each other, on SQLite also beyond its timeout of 5 seconds."""
    def migrate():
        return subprocess.Popen([project / "server", "migrate"], cwd=project)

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


def main(compiler, template):
    version = json.loads((ROOT / "tools/toolchain.json").read_text())["version"]
    assert re.findall(r'toolchain: "(.+?)"', (template / "workspace.blood").read_text()) == [version]
    with tempfile.TemporaryDirectory() as temporary:
        source, project = Path(temporary, "source"), Path(temporary, "project")
        publish(source)
        for old in (False, True):
            check_notes(compiler, template, Path(temporary, f"notes-{old}"), old)
        check_removal(compiler, template, Path(temporary, "removal"), source.as_uri())
        shutil.copytree(template, project)
        manifest = project / "app/package.blood"
        text = manifest.read_text()
        assert text.count(URL) == 4
        manifest.write_text(text.replace(URL, source.as_uri()))
        add_resources(compiler, project)
        if "postgres" not in template.name:
            rebuild_notes(project)
            shutil.copy(ROOT / "tools/migrate_tests.blood", project / "app")
        for command in (["pkg", "lock"], ["check"], ["lint"], ["test"], ["build", "--dev", "app.main", "-o", "server"]):
            run(compiler, *command, cwd=project)
        if "postgres" in template.name:
            # What follows # hides the schema from the driver. The test must stop before it writes anywhere else.
            url = os.environ["TEST_DATABASE_URL"]
            for wrong, error in ((url + "#x", "SearchPathIsIgnored"), (url.split("?")[0], "SslModeIsNotSet")):
                changed = {**os.environ, "BLOOD_PKG_ALLOW_LOCAL": "1", "TEST_DATABASE_URL": wrong}
                refused = subprocess.run([compiler, "test"], cwd=project, env=changed, capture_output=True, text=True, timeout=300)
                assert refused.returncode != 0 and error in refused.stdout + refused.stderr
        check_log(project)
        check_waiting(project, "postgres" in template.name)
        check_server(project)
        check_limits(project)
        if "postgres" in template.name:
            test_tls.check(project / "server")
            test_pooler.check(project / "server")
        else:
            check_unreadable(project)
    print(f"The skill's {template.name} and the resources added to it work as a project of their own")


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve(), SKILL / ("template-postgres" if "--postgres" in sys.argv else "template"))
