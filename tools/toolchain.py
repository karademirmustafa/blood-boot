"""Install the pinned Blood compiler, prove that it builds the probe reproducibly, or pin another version."""
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
PIN_FILE = ROOT / "tools/toolchain.json"
PIN = json.loads(PIN_FILE.read_text())
OWN_VERSION = "experiments/addresses/moskito/"
UPSTREAM = "https://github.com/anomalyco/blood"
PROBE = ROOT / "experiments/toolchain"
HOSTS = {("Linux", "x86_64"): "linux-x86_64", ("Linux", "aarch64"): "linux-arm64",
         ("Darwin", "arm64"): "macos-arm64"}


def host():
    key = (platform.system(), platform.machine())
    if key not in HOSTS:
        raise SystemExit(f"No pinned Blood build for {key[0]} {key[1]}")
    return HOSTS[key]


def verify_digest(path, expected):
    with open(path, "rb") as file:
        digest = hashlib.sha256()
        for block in iter(lambda: file.read(1 << 20), b""):
            digest.update(block)
    if digest.hexdigest() != expected:
        raise SystemExit("Checksum mismatch. Nothing was installed.")


def install(dest):
    name = host()
    dest = Path(dest).resolve()
    if dest.exists():
        raise SystemExit("Destination already exists. Choose a new directory.")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        archive = Path(tmp, "blood.tar.gz")
        url = f"{PIN['source']}blood-{PIN['version']}-{name}.tar.gz"
        try:
            with urllib.request.urlopen(url, timeout=60) as src, open(archive, "wb") as out:
                shutil.copyfileobj(src, out)
        except OSError as error:
            raise SystemExit(f"Download failed: {error}\nCheck network access to {url}")
        verify_digest(archive, PIN["sha256"][name])
        stage = Path(tmp, "stage")
        stage.mkdir()
        with tarfile.open(archive) as tar:
            for item in tar:
                parts = Path(item.name).parts
                if item.name.startswith("/") or ".." in parts or not (item.isfile() or item.isdir()):
                    raise SystemExit("Unexpected archive entry. Nothing was installed.")
            tar.extractall(stage)
        stage.rename(dest)
    print(dest / "blood")


def run(command, **options):
    try:
        return subprocess.run(command, text=True, check=True, timeout=300, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, **options).stdout
    except subprocess.CalledProcessError as error:
        raise SystemExit(f"{Path(command[0]).name} failed with status {error.returncode}\n{error.stdout}")
    except (OSError, subprocess.TimeoutExpired) as error:
        raise SystemExit(f"Could not run {Path(command[0]).name}: {error}")


def verify(compiler):
    compiler = shutil.which(compiler)
    if not compiler:
        raise SystemExit("Compiler not found. Run: python3 tools/toolchain.py install .blood-toolchain")
    compiler = str(Path(compiler).absolute())
    version = run([compiler, "--version"]).strip()
    if version.split()[:2] != ["blood", PIN["version"]]:
        raise SystemExit(f"Expected Blood {PIN['version']}, found {version}")
    digests = []
    for _ in range(2):
        # Separate source and cache directories, so the second build cannot reuse the first.
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as cache:
            work = Path(tmp, "probe")
            env = dict(os.environ, BLOOD_CACHE_DIR=cache, BLOOD_TOOLCHAIN_AUTO="0", BLOOD_CPU="generic")
            shutil.copytree(PROBE, work)
            result = run([compiler, "test"], cwd=work, env=env)
            if not re.search(r"\bpassed=1 failed=0 skipped=0\b", result):
                raise SystemExit("The probe test did not run exactly once:\n" + result)
            binary = Path(tmp, "probe-bin")
            run([compiler, "build", "-o", str(binary)], cwd=work, env=env)
            if run([str(binary)]) != "blood boot toolchain ok\n":
                raise SystemExit("Unexpected probe output")
            digests.append(hashlib.sha256(binary.read_bytes()).hexdigest())
    if digests[0] != digests[1]:
        raise SystemExit("Builds differ: " + " ".join(digests))
    print(json.dumps({"compiler": version, "host": host(), "clean_builds": 2,
                      "binary_sha256": digests[0], "identical": True}))


def read_release(version, tags, sums):
    """Turn the output of `git ls-remote` and SHA256SUMS.txt into a pin."""
    commits = {name: commit for commit, name in re.findall(r"^([0-9a-f]{40})\t(\S+)$", tags, re.M)}
    tag = f"refs/tags/v{version}"
    commit = commits.get(tag + "^{}") or commits.get(tag)
    digests = {file: digest for digest, file in re.findall(r"^([0-9a-f]{64})  (\S+)$", sums, re.M)}
    names = {name: f"blood-{version}-{name}.tar.gz" for name in HOSTS.values()}
    missing = [file for file in names.values() if file not in digests]
    if not commit or missing:
        raise SystemExit(f"Release {version} is incomplete: " + (", ".join(missing) or "no tag"))
    return {"version": version, "tag_commit": commit, "source": f"{UPSTREAM}/releases/download/v{version}/",
            "sha256": {name: digests[file] for name, file in names.items()}}


def pinned_files(version):
    found = run(["git", "ls-files", "*.blood"], cwd=ROOT).splitlines()
    return [ROOT / name for name in found
            if not name.startswith(OWN_VERSION) and f'toolchain: "{version}"' in (ROOT / name).read_text()]


def pin(version, dest):
    """Install `version` into `dest`, then move every project from the pinned version to it."""
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise SystemExit("Use a version such as 0.0.30")
    if Path(dest).exists():
        raise SystemExit("Destination already exists. Choose a new directory.")
    if run(["git", "status", "--porcelain"], cwd=ROOT):
        raise SystemExit("Commit or stash your changes first, so that you can undo this.")
    tags = run(["git", "ls-remote", UPSTREAM, f"refs/tags/v{version}*"])
    try:
        with urllib.request.urlopen(f"{UPSTREAM}/releases/download/v{version}/SHA256SUMS.txt", timeout=60) as source:
            sums = source.read().decode()
    except OSError as error:
        raise SystemExit(f"Download failed: {error}")
    old, files = PIN["version"], pinned_files(PIN["version"])
    PIN.update(read_release(version, tags, sums))
    install(dest)
    PIN_FILE.write_text(json.dumps(PIN, indent=2) + "\n")
    for file in files:
        file.write_text(file.read_text().replace(f'toolchain: "{old}"', f'toolchain: "{version}"'))
    compiler = Path(dest, "blood").resolve()
    for project in (file.parent for file in files):
        if not (project / "package.lock").exists():
            continue
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp, "project")
            shutil.copytree(ROOT / "packages", work / "packages")
            shutil.copytree(project, work, dirs_exist_ok=True, ignore=shutil.ignore_patterns(".*"))
            run([str(compiler), "pkg", "update"], cwd=work, env=dict(os.environ, BLOOD_TOOLCHAIN_AUTO="0"))
            shutil.copy(work / "package.lock", project / "package.lock")
        print(f"updated {(project / 'package.lock').relative_to(ROOT)}")


def rejects(message, action, *args):
    try:
        action(*args)
    except SystemExit as error:
        assert message in str(error), error
    else:
        raise AssertionError(f"Expected failure: {message}")


def self_test():
    source = (PROBE / "package.blood").read_text()
    assert f'toolchain: "{PIN["version"]}"' in source
    assert PIN["source"].endswith(f"/v{PIN['version']}/")
    assert re.fullmatch("[0-9a-f]{40}", PIN["tag_commit"])
    assert set(PIN["sha256"]) == set(HOSTS.values())
    assert all(re.fullmatch("[0-9a-f]{64}", v) for v in PIN["sha256"].values())
    with tempfile.TemporaryDirectory() as tmp:
        sample, target = Path(tmp, "sample"), Path(tmp, "install")
        sample.write_bytes(b"blood")
        verify_digest(sample, hashlib.sha256(b"blood").hexdigest())
        rejects("Checksum mismatch", verify_digest, sample, "0" * 64)
        with patch("urllib.request.urlopen", side_effect=OSError("offline")), \
                patch(f"{__name__}.host", return_value="linux-x86_64"):
            rejects("Download failed", install, target)
        assert not target.exists()
    files = [f"blood-1.2.3-{name}.tar.gz" for name in HOSTS.values()]
    sums = "".join(f"{str(i) * 64}  {file}\n" for i, file in enumerate(files))
    tag, commit, other = (f"{letter * 40}\trefs/tags/v{name}\n" for letter, name in (("a", "1.2.3"), ("b", "1.2.3^{}"), ("c", "1.2.30")))
    release = read_release("1.2.3", "warning: redirected\n" + tag + commit + other, sums)
    assert release["tag_commit"] == "b" * 40 and release["sha256"]["macos-arm64"] == "2" * 64
    rejects("no tag", read_release, "1.2.3", other, sums)
    rejects(files[0], read_release, "1.2.3", tag, sums.replace("0" * 64, "0"))
    assert ROOT / "workspace.blood" in pinned_files(PIN["version"])
    assert pinned_files("0.0.25") == []  # Moskito's example
    rejects("failed with status 3", run, [sys.executable, "-c", "raise SystemExit(3)"])
    print("Toolchain pin checks passed")


if __name__ == "__main__":
    args = sys.argv[1:]
    if len(args) == 2 and args[0] == "install":
        install(args[1])
    elif 1 <= len(args) <= 2 and args[0] == "verify":
        verify(args[1] if len(args) == 2 else "blood")
    elif len(args) == 3 and args[0] == "pin":
        pin(*args[1:])
    elif args == ["--self-test"]:
        self_test()
    else:
        raise SystemExit("Use install DIR, verify [BLOOD], pin VERSION DIR or --self-test")
