"""Interleaved, fixed-work matrix/self-play measurements before sealed evaluation.

This measures scheduling plus graph execution together. It never establishes
strength non-inferiority, and does not treat padded inference rows as games.
"""
import argparse
from contextlib import ExitStack
import json
import os
from pathlib import Path, PurePosixPath
import statistics
import subprocess
import time

from bridge_checkpoint_sync import backup_lease, index_digest
from capture_curriculum_resources import processes
from run_generation_study import atomic_json, digest, study_lease


def validate_report(workload, report, games):
    if workload == "matrix":
        counters = [report["counters"]]
        if report["games"] != games or report["completedGames"] != games or report["invalidPairs"]:
            raise ValueError("Matrix measurement did not finish its exact valid-game budget")
        if report["timing"]["stages"].get("ecology-restored-games", {}).get("items", 0):
            raise ValueError("Restored games cannot be counted as measured throughput")
        seconds = report["seconds"]
        equality = [r["sha256"] for block in report["blocks"] for r in block["replays"]]
        if len(equality) != games:
            raise ValueError("Matrix workload lost its complete game traces")
    else:
        counters = [report["currentCounters"], report["anchorCounters"]]
        valid = report["timing"]["stages"].get("selfplay-valid-games", {}).get("items", 0)
        if report["games"] != games or valid != games:
            raise ValueError("Self-play measurement did not finish its exact valid-game budget")
        if not 0 < report["completeEpisodes"] <= games:
            raise ValueError("Missing accepted complete self-play episodes")
        seconds = report["seconds"]
        equality = report["trajectory"]
    if seconds <= 0 or not counters[0] or sum(c["cudaItems"] for c in counters if c) <= 0:
        raise ValueError("Missing real CUDA work or positive phase time")
    if any(c and (c["cudaFaults"] or c["simdItems"]) for c in counters):
        raise ValueError("A throughput arm used mixed or failed inference backends")
    return dict(validGames=games, phaseSeconds=seconds, validGamesPerHour=games * 3600 / seconds,
                equality=equality)


def backup_covers(directory, required):
    directory = Path(directory)
    ack = json.loads((directory / "acknowledged.json").read_text())
    manifest = json.loads((directory / f"checkpoint-{ack['generation']:06d}.json").read_text())
    if index_digest(manifest) != ack["indexSha256"]:
        raise ValueError("Remote acknowledgment differs from its backup index")
    return all(manifest["files"].get(str(PurePosixPath(p).relative_to('/content')), {}).get("sha256") == sha
               for p, sha in required.items())


def measure(command, environment, log_path, resource_path):
    started = time.monotonic()
    with log_path.open("w", encoding="utf-8") as log, resource_path.open("w", encoding="utf-8") as resources:
        child = subprocess.Popen(command, env=environment, stdout=log, stderr=subprocess.STDOUT)
        try:
            while child.poll() is None:
                gpu = subprocess.run(["nvidia-smi", "--query-gpu=name,utilization.gpu,memory.used,power.draw",
                                      "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=5)
                users = subprocess.run(["nvidia-smi", "--query-compute-apps=pid", "--format=csv,noheader,nounits"],
                                       capture_output=True, text=True, timeout=5)
                if gpu.returncode or users.returncode:
                    raise RuntimeError("GPU resource sampling failed")
                descendants = processes(child.pid)
                foreign = [pid.strip() for pid in users.stdout.splitlines() if pid.strip() not in descendants]
                resources.write(json.dumps(dict(unix=time.time(), processes=descendants, gpu=gpu.stdout.strip(),
                                                foreignGpuPids=foreign)) + "\n")
                resources.flush()
                if foreign and child.poll() is None:
                    raise RuntimeError("Unrelated CUDA work overlapped a performance measurement")
                try:
                    child.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    pass
            if child.returncode:
                raise RuntimeError("Throughput work failed; inspect " + str(log_path))
        finally:
            if child.poll() is None:
                child.terminate()
                try:
                    child.wait(timeout=20)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait()
    return time.monotonic() - started


def run(args):
    output = Path(args.output).resolve()
    assembly, source, weights = Path(args.assembly).resolve(), Path(args.source_run).resolve(), Path(args.weights).resolve()
    required = {str(p): digest(p) for p in (assembly, weights, weights.with_suffix(".pt"),
                source / "rosters.json", source / "sv2_01_ast_bank.json")}
    vocabulary = weights.with_name(weights.stem + "_base_vocab.json")
    if not vocabulary.exists() and weights.name == "sv2_01_omega.rnet":
        vocabulary = weights.with_name("sv2_01_base_vocab.json")
    required[str(vocabulary)] = digest(vocabulary)
    if len(json.loads((source / "sv2_01_ast_bank.json").read_text())["cards"]) != 293:
        raise ValueError("The formal throughput workload must use the 293-card standard bank")
    identity = dict(protocol="registered-throughput-v1", games=args.games, workers=args.workers, seed=args.seed,
        snapshots=required, order=["AB", "BA", "AB"], A="synchronous/eager", B="asynchronous/graphs",
        sources={p.name: digest(p) for p in Path(__file__).parent.glob("*.py")},
        backupDirectories=sorted(args.backup_directory), gcHeaps=min(2, os.cpu_count() or 1))
    with study_lease(output):
        status_path = output / "throughput-status.json"
        status = dict(identity=identity, measurements=[])
        if status_path.exists():
            status = json.loads(status_path.read_text())
            if status["identity"] != identity:
                raise ValueError("Throughput registration changed")
        atomic_json(status_path, status)
        # Do not hold the writer lease while waiting for the final local ACK.
        if args.backup_directory:
            curricula = json.loads(Path(args.curricula).read_text())
            candidates = {}
            for row in curricula["runs"]:
                if row["smoke"]:
                    continue
                if row["state"] != "complete":
                    raise ValueError("Performance measurements require all curricula to finish")
                manifest = Path(row["runDirectory"]) / "candidate.json"
                candidate = json.loads(manifest.read_text())
                for p in (manifest, Path(candidate["rnet"]), Path(candidate["rnet"]).with_suffix(".pt")):
                    candidates[str(p)] = digest(p)
            while not backup_covers(args.backup_directory[0], candidates):
                print("PERFORMANCE_WAIT final candidate weights await verified local backup", flush=True)
                time.sleep(10)
        with ExitStack() as leases:
            # This pauses only our backup compression, never training or ecology.
            for directory in sorted(args.backup_directory):
                leases.enter_context(backup_lease(directory))
            for workload in ("matrix", "selfplay"):
                for repeat, order in enumerate(identity["order"]):
                    for arm in order:
                        key = f"{workload}-{repeat}-{arm}"
                        previous = next((r for r in status["measurements"] if r["key"] == key), None)
                        if previous:
                            if digest(previous["report"]) != previous["reportSha256"]:
                                raise ValueError("Committed throughput report changed")
                            continue
                        if any(digest(p) != sha for p, sha in required.items()):
                            raise ValueError("Frozen performance inputs changed")
                        env = {k: v for k, v in os.environ.items() if not k.startswith("OMEGA_")}
                        env.update(OMEGA_USE_CUDA="1", OMEGA_BASELINE_BACKEND="cuda", OMEGA_CUDA_AGGREGATE="1",
                            OMEGA_SYNCHRONOUS_MATCHES="1" if arm == "A" else "0",
                            OMEGA_CUDA_GRAPHS="0" if arm == "A" else "1",
                            DOTNET_GCHeapCount=format(identity["gcHeaps"], "x"), OMP_NUM_THREADS="2",
                            MKL_NUM_THREADS="2", OPENBLAS_NUM_THREADS="1")
                        seed = args.seed + repeat
                        if workload == "matrix":
                            matrix_output = output / key
                            if matrix_output.exists():
                                raise ValueError("Incomplete matrix measurement must use a fresh registered directory")
                            command = [args.dotnet, str(assembly), "--omega-matrix-work", str(weights), str(matrix_output),
                                       str(args.games), str(args.workers), str(seed)]
                        else:
                            trajectory = output / (key + ".otraj")
                            if trajectory.exists() or Path(str(trajectory) + ".episodes").exists():
                                raise ValueError("Incomplete self-play measurement must use a fresh registered directory")
                            command = [args.dotnet, str(assembly), "--omega-collect-selfplay", str(source), str(weights),
                                       str(weights), str(trajectory), str(args.games), "0", str(args.workers), str(seed)]
                        log = output / (key + ".log")
                        outer_seconds = measure(command, env, log, output / (key + ".resources.jsonl"))
                        if workload == "matrix":
                            report_path = matrix_output / "matrix-work.json"
                        else:
                            report_path = Path(str(trajectory) + ".work.json")
                        report = json.loads(report_path.read_text())
                        summary = validate_report(workload, report, args.games)
                        if summary["phaseSeconds"] > outer_seconds + .1:
                            raise ValueError("Phase timing exceeds the complete child lifetime")
                        row = dict(key=key, workload=workload, repeat=repeat, arm=arm, report=str(report_path),
                            reportSha256=digest(report_path), outerSeconds=outer_seconds,
                            outerGamesPerHour=args.games * 3600 / outer_seconds, **summary)
                        status["measurements"].append(row)
                        atomic_json(status_path, status)
                        print(json.dumps(row), flush=True)
        comparisons = []
        for workload in ("matrix", "selfplay"):
            for repeat in range(3):
                pair = {r["arm"]: r for r in status["measurements"] if r["workload"] == workload and r["repeat"] == repeat}
                comparisons.append(dict(workload=workload, repeat=repeat,
                    phaseSpeedup=pair["A"]["phaseSeconds"] / pair["B"]["phaseSeconds"],
                    endToEndSpeedup=pair["A"]["outerSeconds"] / pair["B"]["outerSeconds"],
                    identicalEvidence=pair["A"]["equality"] == pair["B"]["equality"]))
        status.update(state="complete", comparisons=comparisons,
            medianEndToEndSpeedup={w: statistics.median(r["endToEndSpeedup"] for r in comparisons if r["workload"] == w)
                                   for w in ("matrix", "selfplay")},
            limitation="fixed development workloads, old frozen weights; separate strength gates required; A/B combines scheduler and graphs")
        atomic_json(status_path, status)


def main():
    parser = argparse.ArgumentParser()
    for name in ("source-run", "assembly", "dotnet", "weights", "output", "curricula"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--games", type=int, default=20)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--seed", type=int, default=20261231)
    parser.add_argument("--backup-directory", action="append", default=[])
    args = parser.parse_args()
    if args.games < 20 or args.games % 20 or not 1 <= args.workers <= 128:
        parser.error("Games must cover complete 20-game league cycles; workers must be in [1,128]")
    run(args)


if __name__ == "__main__":
    main()
