"""Add a required column to the skill's PostgreSQL template while the old and the new version serve."""
import http.client
import json
import os
import signal
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import test_skill  # noqa: E402
from test_tls import free_port  # noqa: E402

HEADERS = {"Authorization": "Bearer secret", "Content-Type": "application/json"}
ROWS = 200_000
# An ALTER TABLE waits for open transactions, and every later request waits behind it. So give up early and try again.
PATIENCE = "SET LOCAL lock_timeout = '500ms'; "
ADD = [PATIENCE + "ALTER TABLE notes ADD COLUMN priority BIGINT"]
REQUIRE = [
    # Before the check, which also refuses an update of an old row that is still empty.
    "UPDATE notes SET priority = 0 WHERE priority IS NULL",
    # Without NOT VALID, the check would read the whole table while nobody can use it.
    PATIENCE + "ALTER TABLE notes ADD CONSTRAINT priority_set CHECK (priority IS NOT NULL) NOT VALID",
    "ALTER TABLE notes VALIDATE CONSTRAINT priority_set",
    PATIENCE + "ALTER TABLE notes ALTER COLUMN priority SET NOT NULL",
    PATIENCE + "ALTER TABLE notes DROP CONSTRAINT priority_set",
]
AT_ONCE = ["ALTER TABLE notes ADD COLUMN priority BIGINT; UPDATE notes SET priority = 0; ALTER TABLE notes ALTER COLUMN priority SET NOT NULL"]


def variant(template, folder, migrations, reads="priority"):
    """The template with more migrations, and with the new column in its API."""
    added = "".join(f'        sql.Migration {{ version: {number}, name: "step_{number}", up: "{up}" }},\n'
                    for number, up in enumerate(migrations, 2))
    subprocess.run(["cp", "-R", template, folder], check=True)
    notes, api = folder / "app/notes.blood", folder / "app/api.blood"
    for file, count, old, new in (
        (notes, 1, "struct Note { id: i64, text: str }", "struct Note { id: i64, text: str, priority: i64 }"),
        (notes, 1, "INSERT INTO notes(owner, text) VALUES($owner, $text) RETURNING id, text", "INSERT INTO notes(owner, text, priority) VALUES($owner, $text, 1) RETURNING id, text, priority"),
        (notes, 2, "SELECT id, text FROM notes", f"SELECT id, text, {reads} FROM notes"),
        (notes, 1, "AND owner = $owner RETURNING id, text", f"AND owner = $owner RETURNING id, text, {reads}"),
        (api, 1, "Notes.migration(1),\n", "Notes.migration(1),\n" + added),
    ):
        text = file.read_text()
        assert text.count(old) == count, old
        file.write_text(text.replace(old, new))
    return folder


def query(statement):
    return subprocess.run(["psql", os.environ["DATABASE_URL"], "-qAt", "-v", "ON_ERROR_STOP=1", "-c", statement],
                          check=True, capture_output=True, text=True, timeout=30).stdout.strip()


def call(port, path, body=None):
    """The status and the answer. The status is 0 if the connection fails."""
    request = urllib.request.Request(f"http://127.0.0.1:{port}{path}", body, HEADERS)
    try:
        with urllib.request.urlopen(request, timeout=20) as answer:
            return answer.status, json.load(answer)
    except urllib.error.HTTPError as error:
        return error.code, None
    except (OSError, http.client.HTTPException, ValueError):
        return 0, None


class Instance:
    """A running version and 4 clients that write a note and read an old and the new one."""
    running = []

    def __init__(self, project):
        self.port, self.answers, self.slowest = free_port(), {}, 0
        self.stop, self.lock = threading.Event(), threading.Lock()
        self.server = subprocess.Popen([project / "server"], stderr=subprocess.DEVNULL,
                                       env={**os.environ, "PORT": str(self.port), "API_TOKENS": "ada=secret"})
        Instance.running.append(self)
        for _ in range(100):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{self.port}/healthz", timeout=5)
                break
            except urllib.error.URLError:
                time.sleep(0.05)
        self.clients = [threading.Thread(target=self.work, daemon=True) for _ in range(4)]
        for client in self.clients:
            client.start()

    def work(self):
        while not self.stop.is_set():
            note = self.ask("write", "/notes", b'{"text":"milk"}')
            for number in [1] + ([note["id"]] if note else []):
                self.ask("read", f"/notes/{number}")

    def ask(self, kind, path, body=None):
        started = time.monotonic()
        status, note = call(self.port, path, body)
        with self.lock:
            self.answers[kind, status] = self.answers.get((kind, status), 0) + 1
            self.slowest = max(self.slowest, time.monotonic() - started)
        return note

    def end(self, name):
        self.stop.set()
        for client in self.clients:
            client.join()
        self.server.send_signal(signal.SIGTERM)
        assert self.server.wait(timeout=10) == 0
        print(f"{name}: {self.answers}, slowest request {self.slowest:.2f} s")
        return self.answers


def migrate(project):
    return subprocess.run([project / "server", "migrate"], capture_output=True, text=True, timeout=60).returncode


def migrate_twice(project):
    """An open transaction that only read the table is enough to hold up the change. It gives up, and works later."""
    reader = subprocess.Popen(["psql", os.environ["DATABASE_URL"], "-qAt"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    try:
        reader.stdin.write("BEGIN; SELECT id FROM notes LIMIT 1;\n")
        reader.stdin.flush()
        reader.stdout.readline()
        assert migrate(project) == 1, "the change did not give up"
    finally:
        reader.communicate("ROLLBACK;\n", timeout=10)
    assert migrate(project) == 0


EDIT_ERRORS = []


def edit(done):
    """Changes an old row again and again without naming the new column."""
    while not done.is_set():
        try:
            query(f"UPDATE notes SET text = 'edited' WHERE id = {ROWS}")
        except subprocess.SubprocessError as error:
            EDIT_ERRORS.append(f"{error} {error.stderr}")


def fresh(old, rows):
    query("DROP TABLE IF EXISTS notes, schema_migrations")
    assert migrate(old) == 0
    query(f"INSERT INTO notes(owner, text) SELECT 'ada', 'old' FROM generate_series(1, {rows})")
    # PostgreSQL cleans up after such changes by itself. That also holds up an ALTER TABLE, here at random.
    query("ALTER TABLE notes SET (autovacuum_enabled = false)")


def main(compiler):
    with tempfile.TemporaryDirectory() as temporary:
        folder = Path(temporary)
        test_skill.publish(folder / "source")
        old = folder / "old"
        subprocess.run(["cp", "-R", test_skill.SKILL / "template-postgres", old], check=True)
        manifest = old / "app/package.blood"
        manifest.write_text(manifest.read_text().replace(test_skill.URL, (folder / "source").as_uri()))
        test_skill.run(compiler, "pkg", "lock", cwd=old)
        projects = [
            old,
            variant(old, folder / "at-once", AT_ONCE),
            variant(old, folder / "add", ADD, "COALESCE(priority, 0) AS priority"),
            variant(old, folder / "require", ADD + REQUIRE),
        ]
        for project in projects:
            test_skill.run(compiler, "build", "app.main", "-o", "server", cwd=project)
        _, at_once, add, require = projects

        fresh(old, ROWS)
        running = Instance(old)
        time.sleep(0.5)
        assert migrate(at_once) == 0
        time.sleep(0.5)
        answers = running.end("all at once, old version")
        assert answers.get(("write", 409)) and answers.get(("read", 200)), "the old version should fail to write"

        fresh(old, ROWS)
        first = Instance(old)
        migrate_twice(add)
        second = Instance(add)
        time.sleep(0.5)
        works(first, "column added, old version", 3)
        edited = threading.Event()
        editor = threading.Thread(target=edit, args=(edited,), daemon=True)
        editor.start()
        migrate_twice(require)
        edited.set()
        editor.join()
        assert not EDIT_ERRORS, EDIT_ERRORS[:1]
        assert query(f"SELECT text FROM notes WHERE id = {ROWS}") == "edited"
        third = Instance(require)
        time.sleep(0.5)
        works(second, "column required, version in between", 3)
        works(third, "column required, new version", 3)
        assert query("SELECT is_nullable FROM information_schema.columns WHERE table_name = 'notes' AND column_name = 'priority'") == "NO"
        assert query("SELECT count(*) FROM notes WHERE priority IS NULL") == "0"


def works(instance, name, longest):
    """Everything was answered, and nobody waited much longer than `lock_timeout`."""
    answers = instance.end(name)
    assert set(answers) == {("write", 201), ("read", 200)}, answers
    assert instance.slowest < longest, f"{instance.slowest:.2f} s"


if __name__ == "__main__":
    try:
        main(Path(sys.argv[1]).resolve())
    finally:
        for instance in Instance.running:
            instance.stop.set()
            instance.server.kill()
