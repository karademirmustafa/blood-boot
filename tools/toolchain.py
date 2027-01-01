"""Install the pinned Blood compiler, or prove that it builds the probe reproducibly."""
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
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PIN = json.loads((ROOT / "tools/toolchain.json").read_text())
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


def blood(compiler, args, cwd, cache):
    env = dict(os.environ, BLOOD_CACHE_DIR=str(cache), BLOOD_TOOLCHAIN_AUTO="0", BLOOD_CPU="generic")
    try:
        done = subprocess.run([compiler, *args], cwd=cwd, env=env, text=True, capture_output=True, timeout=300)
    except subprocess.TimeoutExpired:
        raise SystemExit(f"blood {args[0]} did not finish within 300 seconds")
    if done.returncode:
        raise SystemExit(f"blood {args[0]} failed\n{done.stdout}{done.stderr}")
    return done.stdout + done.stderr


def verify(compiler):
    compiler = shutil.which(compiler)
    if not compiler:
        raise SystemExit("Compiler not found. Run: python3 tools/toolchain.py install .blood-toolchain")
    compiler = str(Path(compiler).absolute())
    version = subprocess.check_output([compiler, "--version"], text=True).strip()
    if version.split()[:2] != ["blood", PIN["version"]]:
        raise SystemExit(f"Expected Blood {PIN['version']}, found {version}")
    digests = []
    for _ in range(2):
        # Separate source and cache directories, so the second build cannot reuse the first.
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as cache:
            work = Path(tmp, "probe")
            shutil.copytree(PROBE, work)
            result = blood(compiler, ["test"], work, cache)
            if not re.search(r"\bpassed=1 failed=0 skipped=0\b", result):
                raise SystemExit("The probe test did not run exactly once:\n" + result)
            binary = Path(tmp, "probe-bin")
            blood(compiler, ["build", "-o", str(binary)], work, cache)
            output = subprocess.check_output([str(binary)], text=True, timeout=10)
            if output != "blood boot toolchain ok\n":
                raise SystemExit("Unexpected probe output")
            digests.append(hashlib.sha256(binary.read_bytes()).hexdigest())
    if digests[0] != digests[1]:
        raise SystemExit("Builds differ: " + " ".join(digests))
    print(json.dumps({"compiler": version, "host": host(), "clean_builds": 2,
                      "binary_sha256": digests[0], "identical": True}))


def self_test():
    source = (PROBE / "package.blood").read_text()
    assert f'toolchain: "{PIN["version"]}"' in source
    assert PIN["source"].endswith(f"/v{PIN['version']}/")
    assert re.fullmatch("[0-9a-f]{40}", PIN["tag_commit"])
    assert set(PIN["sha256"]) == set(HOSTS.values())
    assert all(re.fullmatch("[0-9a-f]{64}", v) for v in PIN["sha256"].values())
    with tempfile.TemporaryDirectory() as tmp:
        sample = Path(tmp, "sample")
        sample.write_bytes(b"blood")
        verify_digest(sample, hashlib.sha256(b"blood").hexdigest())
        try:
            verify_digest(sample, "0" * 64)
        except SystemExit:
            pass
        else:
            raise AssertionError("A wrong checksum was accepted")
        target, original = Path(tmp, "install"), urllib.request.urlopen

        def offline(*args, **kwargs):
            raise urllib.error.URLError("offline")

        urllib.request.urlopen = offline
        try:
            install(target)
        except SystemExit as error:
            assert "Download failed" in str(error) and not target.exists()
        else:
            raise AssertionError("An offline install did not fail")
        finally:
            urllib.request.urlopen = original
    print("Toolchain pin checks passed")


if __name__ == "__main__":
    args = sys.argv[1:]
    if len(args) == 2 and args[0] == "install":
        install(args[1])
    elif 1 <= len(args) <= 2 and args[0] == "verify":
        verify(args[1] if len(args) == 2 else "blood")
    elif args == ["--self-test"]:
        self_test()
    else:
        raise SystemExit("Use install DIR, verify [BLOOD] or --self-test")
