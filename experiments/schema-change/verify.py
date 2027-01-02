"""Add a required column to the skill's PostgreSQL template while the old and the new version serve."""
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
    # Without NOT VALID, the check would read the whole table while nobody can use it.
    PATIENCE + "ALTER TABLE notes ADD CONSTRAINT priority_set CHECK (priority IS NOT NULL) NOT VALID",
    "UPDATE notes SET priority = 0 WHERE priority IS NULL",
    "ALTER TABLE notes VALIDATE CONSTRAINT priority_set",
    PATIENCE + "ALTER TABLE notes ALTER COLUMN priority SET NOT NULL",
    PATIENCE + "ALTER TABLE notes DROP CONSTRAINT priority_set",
]
AT_ONCE = ["ALTER TABLE notes ADD COLUMN priority BIGINT; UPDATE notes SET priority = 0; ALTER TABLE notes ALTER COLUMN priority SET NOT NULL"]


def variant(template, folder, migrations, reads="priority"):
    """The template with more migrations, and with the new column in its API."""
    text = (template / "app/main.blood").read_text()
    added = "".join(f'        sql.Migration {{ version: {number}, name: "step_{number}", up: "{up}" }},\n'
                    for number, up in enumerate(migrations, 2))
    for old, new in (
        ("struct Note { id: i64, text: str }", "struct Note { id: i64, text: str, priority: i64 }"),
        ("INSERT INTO notes(owner, text) VALUES($owner, $text) RETURNING id, text", "INSERT INTO notes(owner, text, priority) VALUES($owner, $text, 1) RETURNING id, text, priority"),
        ("SELECT id, text FROM notes", f"SELECT id, text, {reads} FROM notes"),
        ("        },\n    ]\n}", f"        }},\n{added}    ]\n}}"),
    ):
        assert text.count(old) == 1, old
        text = text.replace(old, new)
    subprocess.run(["cp", "-R", template, folder], check=True)
    (folder / "app/main.blood").write_text(text)
    return folder


def query(statement):
    return subprocess.run(["psql", os.environ["DATABASE_URL"], "-qAt", "-v", "ON_ERROR_STOP=1", "-c", statement],
                          check=True, capture_output=True, text=True, timeout=30).stdout.strip()


def call(port, path, body=None):
    request = urllib.request.Request(f"http://127.0.0.1:{port}{path}", body, HEADERS)
    try:
        with urllib.request.urlopen(request, timeout=20) as answer:
            return answer.status, json.load(answer)
    except urllib.error.HTTPError as error:
        return error.code, None


class Instance:
    """A running version and 4 clients that write a note and read an old and the new one."""

    def __init__(self, project):
        self.port, self.answers, self.slowest, self.stop = free_port(), {}, 0, threading.Event()
        self.server = subprocess.Popen([project / "server"], stderr=subprocess.DEVNULL,
                                       env={**os.environ, "PORT": str(self.port), "API_TOKENS": "ada=secret"})
        for _ in range(100):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{self.port}/healthz", timeout=5)
                break
            except urllib.error.URLError:
                time.sleep(0.05)
        self.clients = [threading.Thread(target=self.work) for _ in range(4)]
        for client in self.clients:
            client.start()

    def work(self):
        while not self.stop.is_set():
            started = time.monotonic()
            status, note = call(self.port, "/notes", b'{"text":"milk"}')
            self.count("write", status)
            for number in [1] + ([note["id"]] if note else []):
                self.count("read", call(self.port, f"/notes/{number}")[0])
            self.slowest = max(self.slowest, time.monotonic() - started)

    def count(self, kind, status):
        self.answers[kind, status] = self.answers.get((kind, status), 0) + 1

    def end(self, name):
        self.stop.set()
        for client in self.clients:
            client.join()
        self.server.send_signal(signal.SIGTERM)
        assert self.server.wait(timeout=10) == 0
        print(f"{name}: {self.answers}, slowest round {self.slowest:.2f} s")
        return self.answers


def migrate(project):
    return subprocess.run([project / "server", "migrate"], capture_output=True, text=True, timeout=60).returncode


def fresh(old, rows):
    query("DROP TABLE IF EXISTS notes, schema_migrations")
    assert migrate(old) == 0
    query(f"INSERT INTO notes(owner, text) SELECT 'ada', 'old' FROM generate_series(1, {rows})")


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
        assert answers["write", 409] > 0 and answers["read", 200] > 0, "the old version should fail to write"

        fresh(old, ROWS)
        first = Instance(old)
        # An open transaction that only read the table is enough to hold up the change.
        reader = subprocess.Popen(["psql", os.environ["DATABASE_URL"], "-q"], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, text=True)
        reader.stdin.write("BEGIN; SELECT FROM notes LIMIT 1;\n")
        reader.stdin.flush()
        time.sleep(0.5)
        assert migrate(add) == 1, "the change did not give up"
        reader.communicate("ROLLBACK;\n", timeout=10)
        assert migrate(add) == 0
        second = Instance(add)
        time.sleep(0.5)
        works(first, "column added, old version", 1.5)
        assert migrate(require) == 0
        third = Instance(require)
        time.sleep(0.5)
        works(second, "column required, version in between", 1.5)
        works(third, "column required, new version", 1.5)
        assert query("SELECT is_nullable FROM information_schema.columns WHERE table_name = 'notes' AND column_name = 'priority'") == "NO"
        assert query("SELECT count(*) FROM notes WHERE priority IS NULL") == "0"


def works(instance, name, longest):
    """Everything was answered, and nobody waited much longer than `lock_timeout`."""
    answers = instance.end(name)
    assert set(answers) == {("write", 201), ("read", 200)}, answers
    assert instance.slowest < longest, f"{instance.slowest:.2f} s"


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
