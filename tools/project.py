"""Starts projects from the templates of this checkout, for the measurement in experiments/change-impact."""
import os
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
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


def build_tool(compiler, folder):
    run(compiler, "build", "-o", folder / "boot", cwd=ROOT / "cli")
    return folder / "boot"


def start(tool, compiler, project, source, *options):
    """A new project with the modules of `source`."""
    run(tool, "new", project, "--modules", source.as_uri(), *options, cwd=project.parent, path=compiler.parent)
    manifest = (project / "app/package.blood").read_text()
    assert URL not in manifest and manifest.count(source.as_uri()) == 4
