"""Compare continuous training with an interrupted/resumed real Omega learner."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

import torch


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--ast-bank", required=True)
    parser.add_argument("--trajectory", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--supply-modes", action="store_true")
    args = parser.parse_args()
    directory = Path(args.output)
    directory.mkdir(parents=True, exist_ok=True)
    common = [sys.executable, str(Path(__file__).with_name("train_omega.py")),
              "--ast-bank", args.ast_bank, "--traj-files", args.trajectory,
              "--epochs", "2", "--batch-size", "32", "--seed", "4703", "--deterministic"]

    def run(name, *extra):
        output = directory / name
        with (directory / (name + ".log")).open("w") as log:
            subprocess.run(common + ["--out-ckpt", str(output) + ".pt",
                "--out-rnet", str(output) + ".rnet", "--out-metrics", str(output) + ".json", *extra],
                stdout=log, stderr=subprocess.STDOUT, check=True)
        return output

    continuous = run("continuous")
    interrupted = run("interrupted", "--stop-after-steps", "2")
    if Path(str(interrupted) + ".pt").exists():
        raise AssertionError("Paused training incorrectly produced final inference weights")
    resumed = run("resumed", "--resume-training-state", str(interrupted) + ".pt.training-state.pt")
    expected = torch.load(str(continuous) + ".pt", map_location="cpu", weights_only=True)
    actual = torch.load(str(resumed) + ".pt", map_location="cpu", weights_only=True)
    maximum = max((expected[k].double() - actual[k].double()).abs().max().item() for k in expected)
    left = json.loads(Path(str(continuous) + ".json").read_text())
    right = json.loads(Path(str(resumed) + ".json").read_text())
    fields = ["finalMetrics", "beliefRecall", "optimizerBatches", "optimizedRows", "replayedBcRows"]
    if maximum or any(left[k] != right[k] for k in fields):
        raise AssertionError(f"Resume differs: max weight difference {maximum}")
    summary = {"maxWeightDifference": maximum, "optimizerBatches": left["optimizerBatches"],
               "optimizedRows": left["optimizedRows"], "metricsEqual": True}
    if args.supply_modes:
        cache = ["--columnar-cache", str(directory / "columns")]
        summary["supplyModes"] = []
        for name, extra in (("columnar", cache), ("preloaded", cache + ["--preload-training"]),
                            ("prefetched", cache + ["--prefetch-training"])):
            output = run(name, *extra)
            weights = torch.load(str(output) + ".pt", map_location="cpu", weights_only=True)
            difference = max((expected[k].double() - weights[k].double()).abs().max().item() for k in expected)
            metrics = json.loads(Path(str(output) + ".json").read_text())
            if difference or any(left[k] != metrics[k] for k in fields):
                raise AssertionError(f"Supply mode {name} differs: {difference}")
            summary["supplyModes"].append({"mode": name, "maxWeightDifference": difference,
                                           "elapsedSec": metrics["elapsedSec"]})
        partial = run("prefetch-paused", *cache, "--prefetch-training", "--stop-after-steps", "2")
        output = run("prefetch-resumed", *cache, "--prefetch-training", "--resume-training-state",
                     str(partial) + ".pt.training-state.pt")
        weights = torch.load(str(output) + ".pt", map_location="cpu", weights_only=True)
        if any(not torch.equal(expected[k], weights[k]) for k in expected):
            raise AssertionError("Prefetch resume consumed or skipped a future batch")
        summary["prefetchResumeExact"] = True
    (directory / "resume-verification.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
