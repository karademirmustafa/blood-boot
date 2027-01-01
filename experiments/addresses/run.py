"""Build each version of the address task, check it and optionally measure it."""
import argparse
import json
import os
import re
import shutil
import statistics
import subprocess
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import acceptance

HERE = Path(__file__).resolve().parent
# Package to build, file to edit, arguments that prepare the database.
APPS = {
    "raw": (".", "main.blood", ""),
    "boot": ("app", "app/main.blood", "migrate"),
    "boot-postgres": ("app", "app/main.blood", "migrate"),
    "moskito": ("app", "app/addresses.blood", "db migrate"),
    "moskito-tuned": ("app", "app/addresses.blood", "db migrate"),
}


def run(*command, cwd):
    done = subprocess.run(command, cwd=cwd, capture_output=True, text=True, timeout=300)
    if done.returncode:
        raise SystemExit(f"{' '.join(map(str, command))}\n{done.stdout}{done.stderr}")


def number_rows(main):
    """Use PostgreSQL's types for ids, which SQLite spells differently."""
    text = main.read_text()
    text = text.replace("id INTEGER PRIMARY KEY", "id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY")
    main.write_text(text.replace("customer_id INTEGER", "customer_id BIGINT"))


def prepare(name, work, compiler, vendor):
    """Build the starting version, apply the change and build again."""
    source = name.split("-")[0]
    project = work / name
    shutil.copytree(HERE / source, project)
    if vendor:
        shutil.copytree(vendor, project / "vendor")
    if source == "boot":
        shutil.copytree(HERE.parents[1] / "packages", project / "packages")
    if name == "boot-postgres":
        for file in ("package.lock", "workspace.blood"):
            shutil.copy(HERE.parent / "postgres" / file, project / file)
        run("git", "apply", HERE / "postgres.patch", cwd=project)
        number_rows(project / "app/main.blood")
    package, base, server = project / APPS[name][0], work / f"{name}-base", work / f"{name}-server"
    run(compiler, "build", "-o", base, cwd=package)
    # One line of context is enough, because the PostgreSQL version changes the lines around the new table.
    run("git", "apply", "-C1", HERE / f"{source}.patch", cwd=project)
    if name == "boot-postgres":
        number_rows(project / "app/main.blood")
    if name == "moskito-tuned":
        main = project / "app/main.blood"
        text = main.read_text()
        for old, new in [("Options { .{} }", "Options { .{ log_requests: false } }"),
                         ("serve(port, .{})", "serve(port, .{ workers: 0 })")]:
            assert text.count(old) == 1, old
            text = text.replace(old, new)
        main.write_text(text)
    run(compiler, "check", cwd=project)
    run(compiler, "lint", cwd=project)
    if vendor:
        run(compiler, "test", "app", cwd=project)
    run(compiler, "build", "-o", server, cwd=package)
    return project, base, server


def check_health(server):
    with tempfile.TemporaryDirectory() as tmp, acceptance.serving(server, os.path.join(tmp, "app.db"), "") as call:
        acceptance.expect("health without a token", call("GET", "/healthz", token=None)[0], 200)


def spread(values):
    return [statistics.median(values), min(values), max(values)]


def edit_times(name, project, compiler, rounds=3):
    """Seconds to check and to build after changing one number."""
    package, file, _ = APPS[name]
    path, text, seen = project / file, (project / file).read_text(), {"check": [], "build": []}
    assert re.search(r"\b200\b", text)
    for turn in range(rounds + 1):  # The first turn warms the cache.
        path.write_text(re.sub(r"\b200\b", str(300 + turn), text))
        for step, command, cwd in [("check", ["check"], project),
                                   ("build", ["build", "-o", project / "edited"], project / package)]:
            start = time.monotonic()
            run(compiler, *command, cwd=cwd)
            if turn:
                seen[step].append(time.monotonic() - start)
    path.write_text(text)
    return {f"{step}_s": spread(times) for step, times in seen.items()}


def load(server, migrate, seconds):
    """Requests per second and p99 with 32 connections, for one read and one write."""
    with tempfile.TemporaryDirectory() as tmp, open(os.devnull, "w") as quiet:
        with acceptance.serving(server, os.path.join(tmp, "app.db"), migrate, stderr=quiet) as call:
            customer = call("POST", "/customers", {"name": "Acme"})[1]["id"]
            path = f"/customers/{customer}/addresses"
            one = f"{path}/{call('POST', path, acceptance.HOME)[1]['id']}"
            script = Path(tmp, "post.lua")
            script.write_text(f"wrk.method = 'POST'\nwrk.body = '{json.dumps(acceptance.HOME)}'\n"
                              "wrk.headers['Content-Type'] = 'application/json'\n")
            result = {}
            for name, url, extra in [("read", one, []), ("write", path, ["-s", str(script)])]:
                out = subprocess.run(
                    ["wrk", "-t1", "-c32", f"-d{seconds}s", "--latency", "-H", f"Authorization: Bearer {acceptance.ADA}",
                     *extra, f"http://127.0.0.1:{call.port}{url}"],
                    check=True, capture_output=True, text=True).stdout
                if "Non-2xx" in out or "Socket errors" in out:
                    raise SystemExit(out)
                value, unit = re.search(r"99%\s+([\d.]+)(us|ms|s)\b", out).groups()
                result[f"{name}_rps"] = float(re.search(r"Requests/sec:\s+([\d.]+)", out)[1])
                result[f"{name}_p99_ms"] = float(value) * {"us": 0.001, "ms": 1, "s": 1000}[unit]
            status = Path(f"/proc/{call.pid}/status").read_text()
            result["peak_mb"] = int(re.search(r"VmHWM:\s+(\d+)", status)[1]) * 1024 / 1e6
            return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("blood", help="Blood 0.0.30")
    parser.add_argument("--moskito", nargs=2, metavar=("PROJECT", "BLOOD"),
                        help="a project made by `moskito new`, and Blood 0.0.25")
    parser.add_argument("--postgres", action="store_true",
                        help="only run two instances on the empty PostgreSQL database in DATABASE_URL")
    parser.add_argument("--measure", action="store_true", help="also time edits and load (Linux, needs wrk)")
    parser.add_argument("--seconds", type=int, default=3)
    parser.add_argument("--rounds", type=int, default=3)
    args = parser.parse_args()
    chosen = {"raw": (args.blood, None), "boot": (args.blood, None)}
    if args.postgres:
        if args.moskito or args.measure:
            parser.error("--postgres runs alone")
        chosen = {"boot-postgres": (args.blood, None)}
    if args.moskito:
        vendor, compiler = Path(args.moskito[0]).resolve() / "vendor", args.moskito[1]
        chosen["moskito"] = (compiler, vendor)
        if args.measure:
            chosen["moskito-tuned"] = (compiler, vendor)
    with tempfile.TemporaryDirectory() as tmp:
        built, results = {}, {}
        with ThreadPoolExecutor(2) as pool:
            ready = {name: pool.submit(prepare, name, Path(tmp), os.path.abspath(compiler), vendor)
                     for name, (compiler, vendor) in chosen.items()}
        for name, future in ready.items():
            project, base, server = future.result()
            acceptance.accept(str(server), str(base), APPS[name][2], 2 if args.postgres else 1)
            if name.startswith("boot"):
                check_health(server)
            built[name] = str(server)
            results[name] = {"accepted": True, "binary_mb": os.path.getsize(server) / 1e6}
            if args.measure:
                results[name].update(edit_times(name, project, os.path.abspath(chosen[name][0])))
        if args.measure:
            samples = {name: [] for name in built}
            for turn in range(args.rounds):
                for name in list(built)[::-1 if turn % 2 else 1]:
                    samples[name].append(load(built[name], APPS[name][2], args.seconds))
            for name, seen in samples.items():
                for metric in seen[0]:
                    results[name][metric] = spread([sample[metric] for sample in seen])
    rounded = json.loads(json.dumps(results), parse_float=lambda x: round(float(x), 2))
    print("\n".join(f"{name}: {json.dumps(row)}" for name, row in rounded.items()))


if __name__ == "__main__":
    main()
