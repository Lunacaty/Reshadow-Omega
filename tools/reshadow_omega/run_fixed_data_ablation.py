"""Paired BC-replay or anchor ablation on one frozen, completed curriculum.

Optimizer seeds share the corpus and initialization. This is not three
independent end-to-end curricula, and does not select or promote a winner.
"""
import argparse
import json
import os
from pathlib import Path
import sys
import time

from run_generation_study import WorkItem, WorkKind, atomic_json, digest, execute, study_lease


def arm_parameters(family):
    if family == "replay":
        return [("bc-0", 0., .03), ("bc-25", .25, .03)]
    if family == "anchor":
        return [("anchor-0", 0., 0.), ("anchor-003", 0., .03)]
    raise ValueError("Unsupported fixed-data ablation")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--family", choices=["replay", "anchor"], required=True)
    source_group = parser.add_mutually_exclusive_group(required=True)
    source_group.add_argument("--source-run")
    source_group.add_argument("--curriculum-status", help="Resolve the completed seed's current run after any exact recovery")
    parser.add_argument("--curriculum-seed", type=int, default=20261203)
    parser.add_argument("--output", required=True)
    parser.add_argument("--epochs", type=int, default=10)
    parser.add_argument("--seeds", type=int, nargs="+", default=[20261221, 20261222, 20261223])
    parser.add_argument("--screening", action="store_true", help="Permit one optimizer seed; never label it replication")
    parser.add_argument("--after-evaluation", help="Wait for this independent evaluation-status.json to finish before using the GPU")
    args = parser.parse_args()
    if args.epochs < 1 or len(set(args.seeds)) != len(args.seeds) or any(seed <= 0 for seed in args.seeds):
        parser.error("Use positive epochs and distinct positive optimizer seeds")
    if len(args.seeds) < 3 and not args.screening:
        parser.error("Use at least three paired optimizer seeds, or declare --screening")
    script = Path(__file__).resolve().parent
    queued_sources = {name: digest(script / name) for name in ("run_fixed_data_ablation.py", "run_generation_study.py",
        "audit_training_exposure.py", "train_omega.py", "omega_core.py", "training_state.py", "training_columns.py", "gpu_timeslice.py")}
    while args.after_evaluation:
        path = Path(args.after_evaluation)
        if path.exists() and json.loads(path.read_text()).get("state") == "completed-without-promotion":
            break
        time.sleep(5)
    if any(digest(script / name) != expected for name, expected in queued_sources.items()):
        raise ValueError("Queued ablation source changed before GPU admission")
    if args.curriculum_status:
        status = json.loads(Path(args.curriculum_status).read_text())
        selected = next((run for run in status["runs"] if run["seed"] == args.curriculum_seed and not run["smoke"]), None)
        if selected is None or selected["state"] != "complete":
            raise ValueError("The selected source curriculum is incomplete")
        args.source_run = selected["runDirectory"]
        if digest(Path(args.source_run) / "candidate.json") != selected["candidateSha256"]:
            raise ValueError("Completed source curriculum manifest changed")
    with study_lease(args.output):
        run(args)


def run(args):
    source, output = Path(args.source_run).resolve(), Path(args.output).resolve()
    script = Path(__file__).resolve().parent
    candidate_path = source / "candidate.json"
    candidate = json.loads(candidate_path.read_text())
    from audit_training_exposure import audit
    source_audit = output / "source-exposure-audit.json"
    if audit(source, source_audit)["status"] != "passed":
        raise ValueError("The fixed source failed its complete training-lineage/exposure audit")
    bank = source / "sv2_01_ast_bank.json"
    roster = source / "rosters.json"
    for path, key in ((bank, "astBankSha256"), (roster, "trainingRosterSha256")):
        if digest(path).upper() != candidate[key].upper():
            raise ValueError("Frozen source curriculum changed")
    files = [source / name for name in ("stage4_bootstrap.otraj", "stage4_tactical_drills.otraj",
        "stage4_dagger.otraj", "stage5_gumbel_gen1.otraj")]
    for path in files:
        if digest(path).upper() != candidate["trajectoryHashes"][path.name].upper():
            raise ValueError("A paired corpus differs from the completed candidate manifest")
    initial = source / "stage4_bootstrap.pt"
    immutable = [candidate_path, bank, roster, initial, source_audit, *files,
        *[script / name for name in ("run_fixed_data_ablation.py", "run_generation_study.py", "train_omega.py", "omega_core.py",
                                     "training_state.py", "training_columns.py", "gpu_timeslice.py", "audit_training_exposure.py")]]
    identity = dict(protocol="fixed-corpus-paired-ablation-v1", family=args.family, epochs=args.epochs, seeds=args.seeds,
        screening=args.screening, inputs={str(path): digest(path) for path in immutable})
    identity_path = output / "identity.json"
    if identity_path.exists() and json.loads(identity_path.read_text()) != identity:
        raise ValueError("Paired ablation resume inputs changed")
    atomic_json(identity_path, identity)
    roster_json = json.loads(roster.read_text())
    ids = {card["cardId"]: index for index, card in enumerate(json.loads(bank.read_text())["cards"])}
    unseen = [str(ids[card]) for card in roster_json["heldOutCardIds"]]
    environment = dict(os.environ, OMEGA_USE_CUDA="1", OMP_NUM_THREADS="2", MKL_NUM_THREADS="2", OPENBLAS_NUM_THREADS="1")
    environment.pop("OMEGA_GPU_SLICE_DIRECTORY", None)
    records = []
    for seed_index, seed in enumerate(args.seeds):
        parameters = arm_parameters(args.family)
        for name, fraction, kl in parameters if seed_index % 2 == 0 else reversed(parameters):
            key = str(seed) + "-" + name
            checkpoint, metrics = output / (key + ".pt"), output / (key + ".metrics.json")
            command = [sys.executable, str(script / "train_omega.py"), "--ast-bank", str(bank),
                "--traj-files", *map(str, files[1:]), "--replay-bc-file", str(files[0]), "--replay-bc-fraction", str(fraction),
                "--init-ckpt", str(initial), "--rnad-anchor", str(initial), "--rnad-kl", str(kl),
                "--out-ckpt", str(checkpoint), "--out-rnet", str(checkpoint.with_suffix(".rnet")), "--out-metrics", str(metrics),
                "--epochs", str(args.epochs), "--batch-size", "256", "--lr", ".0008", "--seed", str(seed),
                "--deterministic", "--prefetch-training", "--columnar-cache", str(output / "columns"),
                "--zero-shot-indices", *unseen]
            item = WorkItem(key, WorkKind.LEARNER, 1, None, identity["inputs"], command,
                list(map(str, [checkpoint, checkpoint.with_suffix(".rnet"), metrics])))
            execute(output, item, environment)
            value = json.loads(metrics.read_text())
            records.append(dict(seed=seed, arm=name, metrics=str(metrics), metricsSha256=digest(metrics),
                model=str(checkpoint.with_suffix(".rnet")), modelSha256=digest(checkpoint.with_suffix(".rnet")),
                optimizedRows=value["optimizedRows"], modelParams=value["modelParams"],
                elapsedSec=value["elapsedSec"], finalMetrics=value["finalMetrics"]))
            atomic_json(output / "progress.json", dict(identity=identity, completed=records))
            print("ABLATION " + key, flush=True)
    for seed in args.seeds:
        group = [record for record in records if record["seed"] == seed]
        if len({record["optimizedRows"] for record in group}) != 1 or len({record["modelParams"] for record in group}) != 1:
            raise ValueError("Paired arms have unequal optimization or parameter budgets")
    atomic_json(output / "result.json", dict(identity=identity, status="awaiting-independent-strength-evaluation", records=records,
        limitation="shared frozen corpus; paired optimizer seeds; no end-to-end replication or playing-strength conclusion"))


if __name__ == "__main__":
    main()
