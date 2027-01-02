"""Validate the OpenAPI document of the service, generate a Python client from it and use that client. Downloads packages from PyPI."""
import importlib
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import venv
from pathlib import Path

HERE = Path(__file__).resolve().parent


def free_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def expect(what, got, wanted):
    assert got == wanted, f"{what}: {got!r} instead of {wanted!r}"
    print(f"{what}: {got}")


def use(port):
    """Runs inside the virtual environment, next to the generated package `client`."""
    from client import AuthenticatedClient
    from client.models import TaskInput
    create, tasks, get, delete = (importlib.import_module(f"client.api.default.{name}") for name in ("create_task", "list_tasks", "get_task", "delete_task"))
    ada, bob, nobody = (AuthenticatedClient(f"http://127.0.0.1:{port}", token=f"{token}-token") for token in ("ada", "bob", "no"))
    for _ in range(100):
        try:
            tasks.sync(client=ada)
            break
        except Exception as error:
            if type(error).__name__ != "ConnectError":
                raise
            time.sleep(0.05)

    milk = create.sync(client=ada, body=TaskInput(title="milk", minutes=5))
    expect("created", (milk.title, milk.minutes), ("milk", 5))
    bread = create.sync(client=ada, body=TaskInput(title="bread"))
    expect("without the optional field", bread.minutes, None)
    expect("list", [t.title for t in tasks.sync(client=ada)], ["milk", "bread"])
    expect("list with a limit", [t.title for t in tasks.sync(client=ada, limit=1)], ["milk"])
    expect("list with a title", [t.title for t in tasks.sync(client=ada, title="bread")], ["bread"])
    expect("read", get.sync(milk.id, client=ada), milk)
    expect("read by another user", int(get.sync_detailed(milk.id, client=bob).status_code), 404)
    expect("unknown token", int(tasks.sync_detailed(client=nobody).status_code), 401)
    expect("empty title", int(create.sync_detailed(client=ada, body=TaskInput(title=" ")).status_code), 422)
    expect("deleted", int(delete.sync_detailed(milk.id, client=ada).status_code), 204)
    expect("deleted again", int(delete.sync_detailed(milk.id, client=ada).status_code), 404)


def main(compiler):
    with tempfile.TemporaryDirectory() as temporary:
        project = Path(temporary, "project")
        shutil.copytree(HERE, project)
        shutil.copytree(HERE.parents[1] / "packages", project / "packages")
        for command in (["check"], ["lint"], ["build", "app.main", "-o", "server"]):
            subprocess.run([compiler, *command], cwd=project, check=True, stdout=sys.stderr, timeout=300)
        document = Path(temporary, "openapi.json")
        document.write_bytes(subprocess.run([project / "server", "openapi"], check=True, capture_output=True, timeout=30).stdout)
        expect("operations", sum(len(methods) for methods in json.loads(document.read_text())["paths"].values()), 4)

        venv.create(Path(temporary, "venv"), with_pip=True)
        programs = Path(temporary, "venv", "bin")
        environment = {**os.environ, "PATH": f"{programs}:{os.environ['PATH']}"}
        for command in (
            ["pip", "install", "-q", "--disable-pip-version-check", "--only-binary", ":all:", "-r", HERE / "requirements.txt"],
            ["openapi-spec-validator", document],
            ["openapi-python-client", "generate", "--path", document, "--output-path", "client", "--meta", "none", "--fail-on-warning"],
        ):
            subprocess.run([programs / command[0], *command[1:]], cwd=temporary, env=environment, check=True, timeout=300)

        port = free_port()
        server = subprocess.Popen([project / "server", str(port), Path(temporary, "tasks.db")])
        try:
            subprocess.run([programs / "python", Path(__file__).resolve(), "--use", str(port)], env={**environment, "PYTHONPATH": temporary}, check=True, timeout=60)
            server.send_signal(signal.SIGTERM)
            expect("exit code", server.wait(timeout=10), 0)
        finally:
            server.kill()


if __name__ == "__main__":
    if sys.argv[1] == "--use":
        use(int(sys.argv[2]))
    else:
        main(Path(sys.argv[1]).resolve())
