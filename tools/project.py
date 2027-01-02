"""Starts projects from the templates of this checkout, for the tests that are still written in Python."""
import contextlib
import os
import shutil
import socket
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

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


def status(request):
    try:
        return urllib.request.urlopen(request, timeout=5).status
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


def free_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


@contextlib.contextmanager
def serving(project, more={}, **options):
    """The server and its address, once it answers."""
    port = free_port()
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
