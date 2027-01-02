"""Compare requests per second, CPU time and memory with telemetry off, on and with the collector stopped. Needs wrk and Linux."""
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import verify


def measure(server, collector, mode, folder):
    port, receiver, running = verify.free_port(), verify.free_port(), []
    try:
        if mode == "on":
            running.append(subprocess.Popen([collector, "--config", verify.HERE / "collector.yaml"], env={"COLLECTOR": f"127.0.0.1:{receiver}", "RECEIVED": "/dev/null"}, stderr=subprocess.DEVNULL))
            verify.wait_for(receiver)
        environment = {"PORT": str(port), "PEOPLE_URL": "http://127.0.0.1:1"}
        if mode != "off":
            environment["OTEL_EXPORTER_OTLP_ENDPOINT"] = f"http://127.0.0.1:{receiver}"
        with open(folder / "log", "w") as log:
            process = subprocess.Popen([server], env=environment, stderr=log)
        running.append(process)
        verify.wait_for(port)

        def cpu():
            fields = Path(f"/proc/{process.pid}/stat").read_text().rsplit(")", 1)[1].split()
            return (int(fields[11]) + int(fields[12])) / os.sysconf("SC_CLK_TCK")

        before = cpu()
        load = subprocess.run(["wrk", "-t1", "-c16", "-d3s", "--latency", f"http://127.0.0.1:{port}/people/1"], check=True, capture_output=True, text=True).stdout
        used = cpu() - before
        memory = int(re.search(r"VmRSS:\s+(\d+)", Path(f"/proc/{process.pid}/status").read_text())[1]) // 1024
        requests = int(re.search(r"(\d+) requests", load)[1])
        slowest = re.search(r"99%\s+([\d.]+\w+)", load)[1]
        process.terminate()
        process.wait(timeout=20)
        dropped = sum(int(n) for n in re.findall(r'"telemetry was dropped","fields":{"count":(\d+)', (folder / "log").read_text()))
        print(f"{mode:5} {requests / 3:8.0f}/s  {used / requests * 1e6:5.1f} us CPU  99% under {slowest}  {memory} MB  {dropped} dropped", flush=True)
    finally:
        for process in running:
            process.kill()


def main(compiler, collector):
    with tempfile.TemporaryDirectory() as temporary:
        project = Path(temporary, "project")
        shutil.copytree(verify.HERE, project)
        shutil.copytree(verify.HERE.parents[1] / "packages", project / "packages")
        subprocess.run([compiler, "build", "app.main", "-o", "server"], cwd=project, check=True, timeout=300)
        modes = ["off", "on", "stopped"]
        for _ in range(6):
            for mode in modes:
                measure(project / "server", collector, mode, Path(temporary))
            modes.reverse()


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
