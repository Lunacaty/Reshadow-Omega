"""Read-only Linux process/GPU accounting for an already running curriculum."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import time


def processes(root_pid):
    records = {}
    for entry in Path("/proc").iterdir():
        if not entry.name.isdigit():
            continue
        try:
            stat = (entry / "stat").read_text()
            fields = stat[stat.rindex(")") + 2:].split()
            records[int(entry.name)] = {"parent": int(fields[1]), "ticks": int(fields[11]) + int(fields[12]),
                                       "rssPages": int(fields[21]), "startTicks": int(fields[19])}
        except (OSError, ValueError, IndexError):
            pass
    descendants = {root_pid}
    while True:
        more = {pid for pid, row in records.items() if row["parent"] in descendants}
        if more <= descendants:
            break
        descendants |= more
    return {str(pid): row for pid, row in records.items() if pid in descendants}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pid", type=int, required=True)
    parser.add_argument("--status", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--interval", type=float, default=5)
    args = parser.parse_args()
    if args.interval < 1:
        parser.error("Sampling interval must be at least one second")
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("a", buffering=1, encoding="utf-8") as destination:
        destination.write(json.dumps({"type": "observer-start", "unix": time.time(), "rootPid": args.pid,
            "cpus": os.cpu_count(), "affinity": sorted(os.sched_getaffinity(0)),
            "clockTicks": os.sysconf("SC_CLK_TCK"), "pageBytes": os.sysconf("SC_PAGE_SIZE"),
            "coverage": "from observer start only; never extrapolate earlier phases"}) + "\n")
        while Path(f"/proc/{args.pid}").exists():
            row = {"type": "sample", "unix": time.time(), "processes": processes(args.pid)}
            try:
                status = json.loads(Path(args.status).read_text())
                run = status["runs"][-1]
                row["run"] = run
                log = Path(args.status).parent / (str(run["seed"]) + ".log")
                lines = [line for line in log.read_text().splitlines() if line.startswith("[") and "Stage " in line]
                row["lastStageEvent"] = lines[-1] if lines else None
                query = subprocess.run(["nvidia-smi", "--query-gpu=name,utilization.gpu,utilization.memory,memory.used,memory.total,power.draw",
                    "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=3)
                row["gpu"] = query.stdout.strip()
                row["gpuQueryExitCode"] = query.returncode
            except (OSError, ValueError, KeyError, subprocess.TimeoutExpired) as error:
                row["observerError"] = str(error)
            destination.write(json.dumps(row, ensure_ascii=False) + "\n")
            time.sleep(args.interval)
        destination.write(json.dumps({"type": "observer-end", "unix": time.time()}) + "\n")


if __name__ == "__main__":
    main()
