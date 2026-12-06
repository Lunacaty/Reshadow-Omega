"""Bounded generation-lag experiment. Never changes a production model pointer.

Run each arm in a separate directory. Formal evaluation must run after all work
has stopped; wall time here includes speculative work and quota replacements.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from enum import Enum
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import time


class WorkKind(str, Enum):
    BC = "bc-teacher"
    DAGGER = "online-dagger"
    SELFPLAY = "frozen-selfplay"
    LEARNER = "learner"
    EVALUATION = "independent-evaluation"


@dataclass(frozen=True)
class WorkItem:
    key: str
    kind: WorkKind
    generation: int
    behavior_version: int | None
    snapshots: dict
    command: list
    outputs: list


@contextmanager
def study_lease(directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / "writer.lock").open("a+b") as lease:
        if os.name == "posix":
            import fcntl
            fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
        else:
            import msvcrt
            lease.write(b"\0")
            lease.flush()
            lease.seek(0)
            msvcrt.locking(lease.fileno(), msvcrt.LK_NBLCK, 1)
        try:
            yield
        finally:
            if os.name == "posix":
                fcntl.flock(lease, fcntl.LOCK_UN)
            else:
                lease.seek(0)
                msvcrt.locking(lease.fileno(), msvcrt.LK_UNLCK, 1)


def digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda: f.read(1048576), b""):
            h.update(block)
    return h.hexdigest()


def atomic_json(path, value):
    path = Path(path)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8") as f:
        json.dump(value, f, ensure_ascii=False, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(temporary, path)


def execute(directory, item, environment):
    def verify_inputs():
        for path, expected in item.snapshots.items():
            if Path(path).is_absolute() and (not Path(path).is_file() or digest(path) != expected):
                raise ValueError("Work snapshot changed: " + path)

    verify_inputs()
    record = directory / (item.key + ".work.json")
    identity = asdict(item)
    if record.exists():
        previous = json.loads(record.read_text(encoding="utf-8"))
        if previous["item"] != identity:
            raise ValueError("Work identity changed: " + item.key)
        if previous["state"] == "complete":
            if previous["hashes"] != {p: digest(p) for p in item.outputs}:
                raise ValueError("Committed work output changed: " + item.key)
            return previous
    state = {"item": identity, "state": "running", "started": time.time()}
    atomic_json(record, state)
    command = list(item.command)
    if item.kind == WorkKind.LEARNER:
        training_state = item.outputs[0] + ".training-state.pt"
        if Path(training_state).is_file():
            command += ["--resume-training-state", training_state]
    with (directory / (item.key + ".log")).open("a", encoding="utf-8") as log:
        result = subprocess.run(command, env=environment, stdout=log, stderr=subprocess.STDOUT)
    state.update(ended=time.time(), exitCode=result.returncode)
    if result.returncode:
        state["state"] = "failed"
        atomic_json(record, state)
        raise RuntimeError("Work failed; inspect " + str(directory / (item.key + ".log")))
    try:
        verify_inputs()
    except ValueError as error:
        state.update(state="failed", error=str(error))
        atomic_json(record, state)
        raise
    state.update(state="complete", hashes={p: digest(p) for p in item.outputs})
    atomic_json(record, state)
    return state


def completed_result(directory):
    path = directory / "result.json"
    if not path.exists():
        return None
    result = json.loads(path.read_text(encoding="utf-8"))
    if digest(result["candidate"]) != result["candidateSha256"]:
        raise ValueError("Completed experiment candidate changed")
    for work in directory.glob("*.work.json"):
        record = json.loads(work.read_text(encoding="utf-8"))
        if "item" not in record:
            continue
        if record["state"] != "complete" or record["hashes"] != {p: digest(p) for p in record["item"]["outputs"]}:
            raise ValueError("Completed experiment work changed")
    return result


def episode_info(path):
    with Path(path).open("rb") as f:
        header = f.read(20)
    if len(header) != 20 or header[:8] not in (b"OTRAJ003", b"OTRAJ008"):
        raise ValueError("Work requires a complete OTRAJ003 or OTRAJ008 episode")
    episode, rows = struct.unpack("<qi", header[8:])
    size = Path(path).stat().st_size - 20
    if rows <= 0 or size <= 0 or size % rows:
        raise ValueError("Corrupt work episode")
    return {"path": str(path), "episode": episode, "rows": rows, "rowWidth": size // rows, "wireFormat": header[:8].decode("ascii"),
            "sha256": digest(path)}


def quota_replacements(fresh, stale, fraction):
    """Keep whole episodes and cap stale rows as well as stale episode count."""
    if not 0 <= fraction < 1:
        raise ValueError("Invalid stale quota")
    kept = list(stale)
    removed = []
    while kept and (sum(e["rows"] for e in kept) > fraction * sum(e["rows"] for e in fresh + kept)
                    or len(kept) > fraction * len(fresh + kept)):
        victim = max(kept, key=lambda e: (e["rows"], e["episode"]))
        kept.remove(victim)
        removed.append(victim)
    return kept, removed


def assemble(path, episodes):
    if not episodes or len({e["episode"] for e in episodes}) != len(episodes):
        raise ValueError("A release requires complete, unique episodes")
    formats = {e.get("wireFormat", "OTRAJ003") for e in episodes}
    if len({e["rowWidth"] for e in episodes}) != 1 or len(formats) != 1:
        raise ValueError("Episode tensor contracts differ")
    temporary = Path(str(path) + ".tmp")
    with temporary.open("wb") as output:
        output.write(next(iter(formats)).encode("ascii"))
        for episode in sorted(episodes, key=lambda e: e["episode"]):
            if digest(episode["path"]) != episode["sha256"]:
                raise ValueError("Episode changed before release")
            with open(episode["path"], "rb") as source:
                source.seek(8)
                shutil.copyfileobj(source, output)
        output.flush()
        os.fsync(output.fileno())
    os.replace(temporary, path)


def validate_release(generation, release, fraction):
    if any(not 0 <= generation - e["version"] <= 1 for e in release):
        raise ValueError("Behavior version lag exceeded one")
    stale = [e for e in release if e["version"] != generation]
    if (len(stale) > fraction * len(release)
            or sum(e["rows"] for e in stale) > fraction * sum(e["rows"] for e in release)):
        raise ValueError("Whole-episode or row-weighted stale quota exceeded")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-run", required=True)
    parser.add_argument("--assembly", required=True)
    parser.add_argument("--dotnet", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--arm", choices=["frozen", "bounded"], required=True)
    parser.add_argument("--schedule", choices=["sequential", "overlap", "microbatch"], default="sequential")
    parser.add_argument("--generations", type=int, default=3)
    parser.add_argument("--window", type=int, default=80)
    parser.add_argument("--stale-fraction", type=float, default=.25)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--gc-heaps", type=int, default=min(4, os.cpu_count() or 1))
    parser.add_argument("--epochs", type=int, default=10)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--root-budget", choices=["uniform", "adaptive"], default="uniform")
    parser.add_argument("--first-trajectory", help="Frozen common initial capture for paired generation experiments")
    args = parser.parse_args()
    if (args.generations < 1 or args.window < 4 or args.epochs < 1 or not 0 <= args.stale_fraction <= .25
            or not 0 < args.seed < 2147482000 or not 1 <= args.workers <= 128 or not 1 <= args.gc_heaps <= 128):
        parser.error("Use positive generations/epochs, window >=4, and stale fraction in [0,.25]")
    if args.arm == "frozen" and args.schedule != "sequential":
        parser.error("Frozen control has no speculative overlap")
    with study_lease(args.output):
        run_study(args)


def run_study(args):
    source = Path(args.source_run).resolve()
    directory = Path(args.output).resolve()
    directory.mkdir(parents=True, exist_ok=True)
    script = Path(__file__).resolve().parent
    bank = source / "sv2_01_ast_bank.json"
    roster = source / "rosters.json"
    initial = source / "stage4_bootstrap.rnet"
    immutable = [bank, roster, initial, initial.with_suffix(".pt"),
                 source / "stage4_tactical_drills.otraj", source / "stage4_dagger.otraj",
                 source / "stage4_bootstrap.otraj", Path(args.assembly).resolve(),
                 *[script / name for name in ("run_generation_study.py", "train_omega.py", "omega_core.py",
                                               "training_state.py", "training_columns.py", "gpu_timeslice.py")]]
    if args.first_trajectory:
        prefix = Path(args.first_trajectory).resolve()
        immutable += [prefix, Path(str(prefix) + ".work.json"), Path(str(prefix) + ".capture.json"),
                      Path(str(prefix) + ".models/current.rnet"), Path(str(prefix) + ".models/current.pt")]
    identity = {"protocol": "bounded-generation-v1", "arguments": vars(args),
                "inputs": {str(p): digest(p) for p in immutable}}
    identity_path = directory / "identity.json"
    if identity_path.exists() and json.loads(identity_path.read_text(encoding="utf-8")) != identity:
        raise ValueError("Generation experiment identity changed")
    atomic_json(identity_path, identity)
    if (restored := completed_result(directory)) is not None:
        print(json.dumps({"restoredCompletedExperiment": str(directory), "candidate": restored["candidate"]}), flush=True)
        return
    environment = dict(os.environ, OMEGA_USE_CUDA="1", OMEGA_ROOT_BUDGET=args.root_budget,
                       DOTNET_GCHeapCount=format(args.gc_heaps, "x"), OMP_NUM_THREADS="2", MKL_NUM_THREADS="2",
                       OPENBLAS_NUM_THREADS="1", OMEGA_CUDA_MAX_BATCH="32")
    for name in list(environment):
        if name.startswith("OMEGA_RESUME_") or name == "OMEGA_EVALUATION_RESUME_FROM":
            environment.pop(name)
    for name in ("OMEGA_TRAIN_PRELOAD", "OMEGA_TRAIN_PREFETCH"):
        environment.pop(name, None)
    environment.pop("OMEGA_GPU_SLICE_DIRECTORY", None)
    if args.schedule == "microbatch":
        environment["OMEGA_GPU_SLICE_DIRECTORY"] = str(directory / "gpu-service")
    held_out = json.loads(roster.read_text(encoding="utf-8"))["heldOutCardIds"]
    cards = json.loads(bank.read_text(encoding="utf-8"))["cards"]
    indices = [str(i) for i, card in enumerate(cards) if card["cardId"] in held_out]
    summaries = []
    current = initial
    anchor = initial
    speculative = None
    speculative_count = int(args.window * args.stale_fraction) if args.arm == "bounded" else 0

    def collect(generation, behavior_version, model, historical, first, count, tag):
        output = directory / f"g{generation}-{tag}.otraj"
        snapshots = {str(p): digest(p) for p in (model, model.with_suffix(".pt"), historical,
                                                historical.with_suffix(".pt"), bank, roster)}
        item = WorkItem(f"g{generation}-{tag}", WorkKind.SELFPLAY, generation, behavior_version,
                        snapshots, [args.dotnet, str(Path(args.assembly).resolve()), "--omega-collect-selfplay",
                                    str(source), str(model), str(historical), str(output), str(count),
                                    str(first), str(args.workers), str(args.seed)],
                        [str(output), str(output) + ".work.json"])
        execute(directory, item, environment)
        metadata = json.loads(Path(str(output) + ".work.json").read_text(encoding="utf-8"))
        episodes = []
        for entry in metadata["episodes"]:
            info = episode_info(entry["path"])
            if info["sha256"].upper() != entry["sha256"].upper():
                raise ValueError("Committed episode changed")
            episodes.append(dict(info, version=behavior_version, offset=int(Path(entry["path"]).stem)))
        return episodes

    started_path = directory / "started.json"
    if not started_path.exists():
        atomic_json(started_path, {"unix": time.time()})
    started = json.loads(started_path.read_text())["unix"]
    with ThreadPoolExecutor(max_workers=1) as pool:
        for generation in range(args.generations):
            first = generation * args.window
            stale = speculative.result() if speculative is not None else []
            stale_count = speculative_count if generation else 0
            if generation == 0 and args.first_trajectory:
                metadata = json.loads(Path(str(prefix) + ".work.json").read_text(encoding="utf-8"))
                if (metadata["games"] != args.window or metadata["firstEpisode"] != 0 or metadata["seed"] != args.seed
                        or metadata["bank"].lower() != digest(bank) or metadata["rosters"].lower() != digest(roster)
                        or digest(Path(str(prefix) + ".models/current.rnet")) != digest(initial)
                        or digest(Path(str(prefix) + ".models/current.pt")) != digest(initial.with_suffix(".pt"))
                        or metadata["trajectory"].lower() != digest(prefix)):
                    raise ValueError("The paired initial capture has different models, rosters, seeds, or budgets")
                fresh = []
                for entry in metadata["episodes"]:
                    info = episode_info(entry["path"])
                    if info["sha256"].upper() != entry["sha256"].upper():
                        raise ValueError("Frozen initial episode changed")
                    fresh.append(dict(info, version=0, offset=int(Path(entry["path"]).stem)))
            else:
                fresh = collect(generation, generation, current, anchor, first + stale_count,
                                args.window - stale_count, "fresh")
            # Re-capture rejected old episodes on current weights with the same seed/id.
            stale, rejected = quota_replacements(fresh, stale, args.stale_fraction)
            for episode in rejected:
                fresh += collect(generation, generation, current, anchor, episode["offset"], 1,
                                 "replacement-" + str(episode["offset"]))
            stale, rejected_again = quota_replacements(fresh, stale, args.stale_fraction)
            if rejected_again:
                raise ValueError("Stale quota still exceeded after complete-episode replacements")
            release = fresh + stale
            validate_release(generation, release, args.stale_fraction)
            trajectory = directory / f"window-{generation}.otraj"
            assemble(trajectory, release)
            atomic_json(directory / f"window-{generation}.release.json", {
                "generation": generation, "episodes": release, "staleRows": sum(e["rows"] for e in stale),
                "totalRows": sum(e["rows"] for e in release), "rejectedSpeculativeEpisodes": rejected,
                "trajectorySha256": digest(trajectory), "behaviorProbabilities": "unknown; supervision only"})
            # At most one speculative sampler and one learner. No unbounded future generations.
            if speculative_count and generation + 1 < args.generations:
                arguments = (generation + 1, generation, current, anchor,
                             (generation + 1) * args.window, speculative_count, "speculative")
                speculative = pool.submit(collect, *arguments)
                if args.schedule == "sequential":
                    speculative.result()
            else:
                speculative = None
            checkpoint = directory / f"generation-{generation + 1}.pt"
            metrics = directory / f"generation-{generation + 1}.metrics.json"
            trajectories = ([source / "stage4_bootstrap.otraj"] if generation == 0 else []) + [
                source / "stage4_tactical_drills.otraj", source / "stage4_dagger.otraj", trajectory]
            command = [sys.executable, str(script / "train_omega.py"), "--ast-bank", str(bank),
                       "--traj-files", *map(str, trajectories), "--init-ckpt", str(current.with_suffix(".pt")),
                       "--rnad-anchor", str(anchor.with_suffix(".pt")), "--rnad-kl", ".03",
                       "--out-ckpt", str(checkpoint), "--out-rnet", str(checkpoint.with_suffix(".rnet")),
                       "--out-metrics", str(metrics), "--epochs", str(args.epochs), "--batch-size", "256",
                       "--lr", ".0008", "--seed", str(args.seed + generation),
                       "--deterministic", "--columnar-cache", str(directory / "columns"), "--zero-shot-indices", *indices]
            inputs = {str(p): digest(p) for p in [*trajectories, current.with_suffix(".pt"), anchor.with_suffix(".pt")]}
            item = WorkItem(f"g{generation}-learn", WorkKind.LEARNER, generation, None, inputs, command,
                            list(map(str, [checkpoint, checkpoint.with_suffix(".rnet"), metrics])))
            summaries.append(execute(directory, item, environment))
            anchor, current = current, checkpoint.with_suffix(".rnet")
            print(json.dumps({"generation": generation + 1, "model": str(current),
                              "staleEpisodes": len(stale), "episodes": len(release)}), flush=True)
    atomic_json(directory / "result.json", {"protocol": "bounded-generation-v1", "status": "awaiting-independent-evaluation",
        "arm": args.arm, "schedule": args.schedule, "elapsedSeconds": time.time() - started,
        "wallTimeScope": "since first invocation, including any interrupted-work or recovery downtime",
        "candidate": str(current), "candidateSha256": digest(current), "generations": summaries,
        "commonInitialCapture": None if not args.first_trajectory else {"path": str(prefix), "sha256": digest(prefix),
            "captureInputSha256": digest(str(prefix) + ".capture.json"),
            "samplingSeconds": json.loads(Path(str(prefix) + ".work.json").read_text())["seconds"],
            "accounting": "common pre-collected prefix; sampling cost excluded from every arm and reported separately"},
        "quota": {"maximumVersionLag": 1, "staleFractionEpisodesAndRows": args.stale_fraction,
                  "maximumSamplerProcesses": 1, "maximumLearnerProcesses": 1},
        "gpuTimeQuota": ("3 inference batches : 1 learning batch when both are pending; initialization and transfers excluded"
                         if args.schedule == "microbatch" else "not enforced; bounded process concurrency only"),
        "replay": "current release only; frozen expert BC/DAgger/drill sources are separate from behavior-version replay"})


if __name__ == "__main__":
    main()
