"""Run the page and the API, and after each save test, rebuild and restart only what changed."""
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).parent
WASM = ["--emit", "cdylib", "--target", "wasm32-unknown-unknown", "--dev"]
SERVICES = {
    "api": {"api": ["address_api.main", "--dev"]},
    "page": {"page": ["address_page.main", "--dev"], "page.wasm": ["address_page.bw_call", *WASM]},
}


def snapshot():
    return {p: p.stat().st_mtime_ns for p in HERE.glob("*/*.blood")}


def affected(paths):
    folders = {p.parent.name for p in paths}
    return list(SERVICES) if "contract" in folders else [s for s in SERVICES if s in folders]


def update(compiler, services, running):
    began = time.monotonic()
    files = {name: args for s in services for name, args in SERVICES[s].items()}
    # Files stay in target/next until every job passes, because the running page serves target/page.wasm.
    jobs = [["test", "contract", *services],
            *(["build", *args, "-o", f"target/next/{name}"] for name, args in files.items())]

    def run(job):
        return subprocess.run([compiler, *job], cwd=HERE, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)

    failed = [r.stdout for r in ThreadPoolExecutor().map(run, jobs) if r.returncode]
    names = " and ".join(services)
    if failed:
        print(failed[0], f"\n{names}: not updated, the last good version keeps running", flush=True)
        return
    for name in files:
        os.replace(HERE / "target/next" / name, HERE / "target" / name)
    for name in services:
        if name in running:
            running[name].terminate()
            running[name].wait()
        running[name] = subprocess.Popen([f"target/{name}"], cwd=HERE)
    print(f"{names}: tested and restarted in {time.monotonic() - began:.1f} s", flush=True)


def main(compiler):
    (HERE / "target/next").mkdir(parents=True, exist_ok=True)
    running, seen = {}, snapshot()
    try:
        update(compiler, list(SERVICES), running)
        print("Open http://localhost:8080 and reload it after a change. Ctrl-C stops both services.", flush=True)
        while True:
            time.sleep(0.2)
            now = snapshot()
            changed = [p for p in now.keys() | seen.keys() if now.get(p) != seen.get(p)]
            seen = now
            if services := affected(changed):
                update(compiler, services, running)
    except KeyboardInterrupt:
        pass
    finally:
        for server in running.values():
            server.terminate()


if __name__ == "__main__":
    main(os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else "blood")
