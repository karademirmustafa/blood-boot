"""Build the skill's template as a project of its own, the way an agent would, and send real requests."""
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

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


def check_server(project):
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    server = subprocess.Popen([project / "server"], cwd=project, env={**os.environ, "PORT": str(port), "API_TOKENS": "ada=secret"})
    try:
        base = f"http://127.0.0.1:{port}"
        for _ in range(50):
            try:
                assert status(f"{base}/healthz") == 200
                break
            except urllib.error.URLError:
                time.sleep(0.1)
        headers = {"Authorization": "Bearer secret", "Content-Type": "application/json"}
        assert status(urllib.request.Request(f"{base}/notes", b'{"text":"milk"}', headers)) == 201
        assert status(urllib.request.Request(f"{base}/notes/1", headers=headers)) == 200
        assert status(f"{base}/notes/1") == 401
        server.send_signal(signal.SIGTERM)
        assert server.wait(timeout=10) == 0
    finally:
        server.kill()


def main(compiler):
    version = json.loads((ROOT / "tools/toolchain.json").read_text())["version"]
    assert re.findall(r'toolchain: "(.+?)"', (SKILL / "template/workspace.blood").read_text()) == [version]
    with tempfile.TemporaryDirectory() as temporary:
        source, project = Path(temporary, "source"), Path(temporary, "project")
        publish(source)
        shutil.copytree(SKILL / "template", project)
        manifest = project / "app/package.blood"
        text = manifest.read_text()
        assert text.count(URL) == 3
        manifest.write_text(text.replace(URL, source.as_uri()))
        for command in (["pkg", "lock"], ["check"], ["lint"], ["test"], ["build", "--dev", "app.main", "-o", "server"]):
            run(compiler, *command, cwd=project)
        run(project / "server", "migrate", cwd=project)
        check_server(project)
    print("The skill's template works as a project of its own")


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
