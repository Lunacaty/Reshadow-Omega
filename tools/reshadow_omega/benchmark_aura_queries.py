"""AB/BA/AB engine allocation and full tactical-episode comparison."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--before", required=True)
    parser.add_argument("--after", required=True)
    parser.add_argument("--dotnet", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--episodes", type=int, default=20)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--shared-host", action="store_true")
    parser.add_argument("--gc-heaps", type=int, default=min(4, os.cpu_count() or 1))
    parser.add_argument("--optimization", default="lazy-aura-context")
    args = parser.parse_args()
    output = Path(args.output).resolve()
    output.mkdir(parents=True, exist_ok=True)
    if not 1 <= args.gc_heaps <= 128:
        parser.error("GC heap count must be in [1,128]")
    environment = dict(os.environ, DOTNET_GCHeapCount=format(args.gc_heaps, "x"), DOTNET_gcServer="1")
    results = []
    hashes = {}
    for pair, order in enumerate((("before", "after"), ("after", "before"), ("before", "after"))):
        for treatment in order:
            root = Path(getattr(args, treatment)).resolve()
            assembly = root / "tools/decksearch/bin/Release/net10.0/DeckSearch.dll"
            if not assembly.is_file():
                assembly = root / "game/tools/decksearch/bin/Release/net10.0/DeckSearch.dll"
            hashes[treatment] = hashlib.sha256(assembly.read_bytes()).hexdigest()
            command = [args.dotnet, str(assembly), "--omega-collect-drills", str(args.episodes), str(args.workers)]
            name = f"{pair}-{treatment}"
            with (output / (name + ".log")).open("w", encoding="utf-8") as log:
                process = subprocess.Popen(command, cwd=root, env=environment, stdout=subprocess.PIPE,
                                           stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
                run = None
                for line in process.stdout:
                    log.write(line)
                    log.flush()
                    if "Drill fixture " in line:
                        run = Path(line.split("Drill fixture ", 1)[1].strip())
                if process.wait() != 0 or run is None:
                    raise RuntimeError("Benchmark failed: " + name)
            shutil.copyfile(run / "result.json", output / (name + ".json"))
            value = json.loads((run / "result.json").read_text())
            results.append({"pair": pair, "treatment": treatment, "runDirectory": str(run), **value})
            print(json.dumps({"pair": pair, "treatment": treatment, "seconds": value["seconds"],
                              "allocatedBytes": value["allocatedBytes"], "sha256": value["sha256"]}), flush=True)
            if len({row["sha256"] for row in results}) != 1:
                raise AssertionError("Optimized engine changed the committed tactical trajectories")
    ratios = []
    for pair in range(3):
        before = next(row for row in results if row["pair"] == pair and row["treatment"] == "before")
        after = next(row for row in results if row["pair"] == pair and row["treatment"] == "after")
        ratios.append({"speedup": before["seconds"] / after["seconds"],
                       "allocationReduction": 1 - after["allocatedBytes"] / before["allocatedBytes"]})
    report = {"protocol": "engine-allocation-ab-v2", "optimization": args.optimization, "gcHeaps": args.gc_heaps,
              "scope": "complete tactical episodes; same labels and server GC",
              "sharedHost": args.shared_host, "assemblyHashes": hashes, "ratios": ratios, "results": results,
              "byteIdenticalTrajectories": True,
              "limitation": "Shared-host timings are diagnostic; repeat in isolation before a formal throughput claim"
              if args.shared_host else None}
    (output / "summary.json").write_text(json.dumps(report, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
