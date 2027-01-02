"""Run a job on three instances, then kill, stop and disconnect them. Needs psql and an empty database in DATABASE_URL."""
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROUNDS, FAILURES = 20, 10


def query(statement):
    return subprocess.run(["psql", os.environ["DATABASE_URL"], "-qAt", "-v", "ON_ERROR_STOP=1", "-c", statement],
                          check=True, capture_output=True, text=True, timeout=30).stdout.strip()


def expect(what, got, wanted):
    assert got == wanted, f"{what}: {got!r} instead of {wanted!r}"
    print(f"{what}: {got}")


def until(what, statement, wanted, seconds=15):
    """How long it takes until the database answers `wanted`."""
    started = time.monotonic()
    while (got := query(statement)) != wanted:
        assert time.monotonic() - started < seconds, f"{what}: {got!r} instead of {wanted!r}"
        time.sleep(0.05)
    return time.monotonic() - started


class Instance:
    def __init__(self, project, folder, name, seconds=0):
        self.name, self.log = name, open(Path(folder, f"{name}.log"), "w+")
        self.process = subprocess.Popen([project / "server", "jobs"], stderr=self.log,
                                        env={**os.environ, "INSTANCE": name, "COUNT_SECONDS": str(seconds)})

    def stop(self):
        self.process.send_signal(signal.SIGTERM)
        return self.process.wait(timeout=30)

    def failures(self):
        self.log.seek(0)
        return self.log.read().count("job failed")


# The jobs read the time from the database, so the test replaces its clock. It stands still until `forward` moves it.
CLOCK = """
CREATE TABLE clock(at TIMESTAMPTZ NOT NULL);
INSERT INTO clock VALUES ('2030-01-01 00:30Z');
CREATE FUNCTION public.clock_timestamp() RETURNS TIMESTAMPTZ LANGUAGE SQL AS 'SELECT at FROM public.clock';
DO $$ BEGIN EXECUTE format('ALTER DATABASE %I SET search_path = public, pg_catalog', current_database()); END $$;
"""


def forward(interval="1 hour"):
    query(f"UPDATE clock SET at = at + INTERVAL '{interval}'")


def runs():
    return query("SELECT count(*) FROM counts")


WORKING = "SELECT count(*) FROM pg_stat_activity WHERE query LIKE 'SELECT pg_sleep%' AND state = 'active'"


def check(project, folder, started):
    def start(name, seconds=0):
        started.append(Instance(project, folder, name, seconds))
        return started[-1]

    three = [start(name) for name in ("a", "b", "c")]
    until("new job", "SELECT count(*) FROM boot_jobs", "1")
    forward("29 minutes 59.6 seconds")
    time.sleep(2)
    expect("runs 0.4 seconds before the first time", runs(), "0")
    forward("0.4 seconds")
    until("run", "SELECT count(*) FROM counts", "1")
    slowest = 0
    for number in range(2, ROUNDS + 1):
        forward("5 hours" if number == ROUNDS else "1 hour")
        slowest = max(slowest, until("run", "SELECT count(*) FROM counts", str(number)))
    time.sleep(2)
    expect(f"runs for {ROUNDS} times on three instances, one of them five hours late", runs(), str(ROUNDS))
    print(f"slowest start: {slowest:.1f} s")
    print("runs by instance:", query("SELECT string_agg(instance || ' ' || n, ', ' ORDER BY instance) FROM (SELECT instance, count(*) n FROM counts GROUP BY 1) x"))

    query("SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE usename = current_user AND datname = current_database() AND pid <> pg_backend_pid()")
    forward()
    print(f"run after every connection was cut: {until('run', 'SELECT count(*) FROM counts', str(ROUNDS + 1)):.1f} s")
    expect("stopped", [instance.stop() for instance in three], [0, 0, 0])
    expect("failures in the log", sum(instance.failures() for instance in three), 0)

    query("TRUNCATE counts")
    forward()
    slow = start("slow", seconds=60)
    until("slow run", WORKING, "1")
    other = start("other")
    time.sleep(2)
    expect("runs while one instance works", runs(), "0")
    slow.process.kill()
    print(f"another instance took over after {until('run', 'SELECT count(*) FROM counts', '1'):.1f} s")
    expect("run saved by", query("SELECT instance FROM counts"), "other")
    expect("stopped", other.stop(), 0)

    forward()
    last = start("last", seconds=3)
    until("run", WORKING, "1")
    expect("stopped while it works", last.stop(), 0)
    expect("the run is saved", query("SELECT count(*) FROM counts WHERE instance = 'last'"), "1")

    three = [start(name) for name in ("d", "e", "f")]
    # The first is refused at once, the second only when the transaction ends.
    for reason in ("INSERT INTO orders VALUES (-1)",
                   "DELETE FROM orders; ALTER TABLE counts ADD CONSTRAINT late FOREIGN KEY (orders) REFERENCES orders(id) DEFERRABLE INITIALLY DEFERRED NOT VALID"):
        query(reason)
        for _ in range(FAILURES // 2):
            forward()
            until("failure", "SELECT count(*) FROM boot_jobs, clock WHERE retry_at = FLOOR(EXTRACT(EPOCH FROM at)) + 60", "1")
    query("ALTER TABLE counts DROP CONSTRAINT late")
    forward("59 seconds")
    time.sleep(3)
    expect(f"lines in the log for {FAILURES} failures", sum(instance.failures() for instance in three), FAILURES)
    expect("runs saved before the wait is over", runs(), "2")
    forward("1 second")
    until("retry", "SELECT count(*) FROM counts", "3")
    print("run again after the wait")
    expect("stopped", [instance.stop() for instance in three], [0, 0, 0])


def main(compiler):
    with tempfile.TemporaryDirectory() as temporary:
        project = Path(temporary, "project")
        shutil.copytree(HERE, project)
        shutil.copytree(HERE.parents[1] / "packages", project / "packages")
        for command in (["check"], ["lint"], ["build", "app.main", "-o", "server"]):
            subprocess.run([compiler, *command], cwd=project, check=True, stdout=sys.stderr, timeout=300)
        subprocess.run([project / "server", "migrate"], check=True, timeout=60)
        query(CLOCK)
        started = []
        try:
            check(project, temporary, started)
        except BaseException:
            for instance in started:
                instance.log.seek(0)
                print(instance.name, instance.log.read()[-2000:])
            raise
        finally:
            for instance in started:
                instance.process.kill()
                instance.log.close()


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
