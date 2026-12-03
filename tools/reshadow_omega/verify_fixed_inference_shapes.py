"""Compare real daemon scalar/batch/permuted outputs with a fixed physical shape."""
import argparse
import hashlib
import json
import os
from pathlib import Path

import numpy as np

from benchmark_omega_inference import replay
from run_generation_study import atomic_json, digest
from train_omega import build_traj_dtype, load_trajectory_splits


def main():
    parser = argparse.ArgumentParser()
    for name in ("ast-bank", "checkpoint", "trajectory", "output"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--physical-batch", type=int, default=64)
    parser.add_argument("--observations", type=int, default=96)
    args = parser.parse_args()
    if not 1 <= args.physical_batch <= 128 or not 2 <= args.observations <= 128:
        parser.error("Physical batches and observation count must fit the wire contract")
    os.environ["OMEGA_INFERENCE_FIXED_BATCH"] = str(args.physical_batch)
    os.environ.pop("OMEGA_POLICY_FIXED_BATCH", None)
    args.repeats = 1
    cards = len(json.loads(Path(args.ast_bank).read_text(encoding="utf-8"))["cards"])
    dtype = build_traj_dtype(cards)
    train, validation, _, _ = load_trajectory_splits([args.trajectory], dtype)
    rows = np.concatenate((train, validation))
    selected = rows[np.linspace(0, len(rows) - 1, args.observations, dtype=int)]
    fields = ["card_idx", "pad_mask", "feats", "own_bag", "opp_bag", "opp_clan", "act_cnt",
              "act_kind", "act_src", "act_dst", "act_feats", "legal_mask"]
    wire = np.empty(args.observations, dtype=np.dtype([(field, dtype.fields[field][0]) for field in fields]))
    for field in fields:
        wire[field] = selected[field]
    payloads = [(1, wire[i:i + 1].tobytes()) for i in range(len(wire))]
    payloads += [(len(wire), wire.tobytes()), (len(wire), wire[::-1].tobytes())]
    comparisons = []
    for mode in (0, 1, 2):
        timings, outputs = replay(args, True, payloads, cards, mode=mode, compact=False)
        scalars = np.stack(outputs[:len(wire)])
        batch = outputs[-2].reshape(scalars.shape)
        permutation = outputs[-1].reshape(scalars.shape)[::-1]
        error = max(float(np.max(np.abs(scalars - batch))), float(np.max(np.abs(scalars - permutation))))
        comparisons.append(dict(mode=mode, observations=len(wire), maxAbsoluteDifference=error,
            exactlyEqual=bool(np.array_equal(scalars, batch) and np.array_equal(scalars, permutation)),
            passed=error <= 1e-4, batchTimings=timings[-2:]))
    result = dict(protocol="fixed-inference-shape-numerics-v1", physicalBatch=args.physical_batch,
        astSha256=digest(args.ast_bank), checkpointSha256=digest(args.checkpoint),
        trajectorySha256=digest(args.trajectory), forwardSourceSha256=digest(Path(__file__).with_name("omega_core.py")),
        observationSha256=hashlib.sha256(wire.tobytes()).hexdigest(),
        comparisons=comparisons, passed=all(row["passed"] for row in comparisons),
        scope="real Full/Value/Policy wire responses; scalar versus batch and permutation; no playing-strength conclusion")
    atomic_json(args.output, result)
    print(json.dumps(result), flush=True)
    if not result["passed"]:
        raise ValueError("Fixed physical inference failed its original 1e-4 numeric gate")


if __name__ == "__main__":
    main()
