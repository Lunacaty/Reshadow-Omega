"""Small real-CUDA integration: paired prefix, bounded lag, complete work outputs.

This is a correctness check, not a throughput or strength experiment.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

from run_generation_study import atomic_json, digest, study_lease


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-run", required=True)
    parser.add_argument("--assembly", required=True)
    parser.add_argument("--dotnet", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--seed", type=int, default=20261211)
    args = parser.parse_args()
    output = Path(args.output).resolve()
    source = Path(args.source_run).resolve()
    with study_lease(output):
        prefix = output / "common-prefix.otraj"
        environment = dict(os.environ, OMEGA_USE_CUDA="1", OMEGA_ROOT_BUDGET="uniform",
            DOTNET_GCHeapCount=format(min(2, os.cpu_count() or 1), "x"), OMP_NUM_THREADS="2", OPENBLAS_NUM_THREADS="1")
        model = source / "stage4_bootstrap.rnet"
        if not prefix.exists():
            with (output / "prefix.log").open("a", encoding="utf-8") as log:
                subprocess.run([args.dotnet, args.assembly, "--omega-collect-selfplay", str(source), str(model), str(model),
                    str(prefix), "4", "0", "4", str(args.seed)], env=environment, stdout=log, stderr=subprocess.STDOUT, check=True)
        for arm, schedule in (("frozen", "sequential"), ("bounded", "microbatch")):
            with (output / (arm + ".log")).open("a", encoding="utf-8") as log:
                subprocess.run([sys.executable, str(Path(__file__).with_name("run_generation_study.py")),
                    "--source-run", str(source), "--assembly", args.assembly, "--dotnet", args.dotnet,
                    "--output", str(output / arm), "--arm", arm, "--schedule", schedule,
                    "--generations", "2", "--window", "4", "--epochs", "1", "--workers", "4",
                    "--gc-heaps", str(min(2, os.cpu_count() or 1)), "--seed", str(args.seed),
                    "--first-trajectory", str(prefix)], env=environment, stdout=log, stderr=subprocess.STDOUT, check=True)
            print("INTEGRATION_ARM " + arm, flush=True)
        import torch
        first = [torch.load(output / arm / "generation-1.pt", map_location="cpu", weights_only=True)
                 for arm in ("frozen", "bounded")]
        if first[0].keys() != first[1].keys():
            raise ValueError("Paired-prefix model contracts differ")
        difference = max((a.float() - first[1][key].float()).abs().max().item() for key, a in first[0].items())
        data = [digest(output / arm / "window-0.otraj") for arm in ("frozen", "bounded")]
        results = {arm: json.loads((output / arm / "result.json").read_text()) for arm in ("frozen", "bounded")}
        report = dict(protocol="paired-generation-integration-v1", prefixSha256=digest(prefix),
            firstReleaseSha256=data, firstLearnerMaximumWeightDifference=difference, results=results,
            passed=data[0] == data[1] and difference == 0,
            limitation="four-episode windows and one epoch; shared host; no throughput or playing-strength conclusion")
        atomic_json(output / "integration-report.json", report)
        if not report["passed"]:
            raise ValueError("Differences exist before the first lagged generation")
        print("PAIRED_PREFIX_EQUAL " + str(difference), flush=True)


if __name__ == "__main__":
    main()
