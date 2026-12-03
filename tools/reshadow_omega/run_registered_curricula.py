"""Execute the frozen three-seed curriculum without publishing any candidate."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import time

from training_state import file_digest


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--plan", required=True)
    parser.add_argument("--dotnet", required=True)
    parser.add_argument("--assembly", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--gc-heaps", type=int, default=min(4, os.cpu_count() or 1))
    parser.add_argument("--smoke-first", action="store_true")
    parser.add_argument("--teacher-corpora", help="Qualified, frozen teacher data keyed by original curriculum seed")
    args = parser.parse_args()
    if args.gc_heaps < 1 or args.gc_heaps > 128:
        parser.error("GC heap count must be in [1,128]")
    plan_directory = Path(args.plan).resolve()
    plan = json.loads((plan_directory / "plan.json").read_text(encoding="utf-8"))
    for kind, digest in plan["panels"].items():
        if file_digest(plan_directory / ("panel-" + kind + ".json")).upper() != digest.upper():
            raise ValueError("Registered transfer panel changed")
    if file_digest(plan_directory / "rosters.json").upper() != plan["rosterSha256"].upper():
        raise ValueError("Registered training roster changed")
    directory = Path(args.output).resolve()
    directory.mkdir(parents=True, exist_ok=True)
    state_path = directory / "curricula-status.json"
    identity = {"planSha256": file_digest(plan_directory / "plan.json"),
                "assemblySha256": file_digest(args.assembly), "workers": args.workers, "gcHeaps": args.gc_heaps,
                "controllerSha256": file_digest(__file__)}
    teacher_corpora = {}
    if args.teacher_corpora:
        frozen = json.loads(Path(args.teacher_corpora).read_text(encoding="utf-8"))
        if frozen["protocol"] != "frozen-teacher-corpora-v1":
            raise ValueError("Unsupported teacher corpus registration")
        teacher_corpora = frozen["seeds"]
        if set(teacher_corpora.values()) != set(frozen["manifests"]):
            raise ValueError("Teacher registration does not bind every imported manifest")
        for path, expected in frozen["manifests"].items():
            if file_digest(path) != expected:
                raise ValueError("Qualified teacher corpus manifest changed")
        identity["teacherCorporaSha256"] = file_digest(args.teacher_corpora)
        identity["teacherManifestHashes"] = frozen["manifests"]
    status = {"identity": identity, "runs": []}
    if state_path.exists():
        status = json.loads(state_path.read_text())
        if status["identity"] != identity:
            raise ValueError("Registered curriculum resume identity mismatch")

    def save():
        temporary = state_path.with_suffix(".tmp")
        temporary.write_text(json.dumps(status, indent=2), encoding="utf-8")
        os.replace(temporary, state_path)

    seeds = ([(-1, True)] if args.smoke_first else []) + [(seed, False) for seed in plan["trainingSeeds"]]
    for seed, smoke in seeds:
        previous = next((run for run in status["runs"] if run["seed"] == seed), None)
        if previous and previous.get("state") == "complete":
            if file_digest(Path(previous["runDirectory"]) / "candidate.json") != previous["candidateSha256"]:
                raise ValueError("Completed candidate changed")
            continue
        environment = dict(os.environ, OMEGA_TRAIN_SEED=str(20261202 if smoke else seed),
            OMEGA_WORKERS=str(min(4, args.workers) if smoke else args.workers), OMEGA_USE_CUDA="1",
            OMEGA_EXCLUSION_PLAN=str(plan_directory / "exclusions.json"),
            OMEGA_EXPECT_TRAINING_ROSTER=str(plan_directory / "rosters.json"),
            OMEGA_TRAIN_COLUMN_CACHE=str(directory / "columns"), DOTNET_GCHeapCount=format(args.gc_heaps, "x"),
            OMP_NUM_THREADS="2", MKL_NUM_THREADS="2", OPENBLAS_NUM_THREADS="1")
        environment.pop("OMEGA_TEACHER_CORPUS", None)
        if not smoke and str(seed) in teacher_corpora:
            path = teacher_corpora[str(seed)]
            if file_digest(path) != identity["teacherManifestHashes"][path]:
                raise ValueError("A queued teacher corpus manifest changed")
            environment["OMEGA_TEACHER_CORPUS"] = path
        if smoke:
            environment.update(OMEGA_STAGE4_GAMES="6", OMEGA_DAGGER_GAMES="6", OMEGA_DRILLS="10",
                OMEGA_STAGE5_GENS="1", OMEGA_STAGE5_GAMES="6", OMEGA_EVAL_BLOCKS="1", OMEGA_EPOCHS="1")
        run = previous or {"seed": seed, "smoke": smoke}
        if previous is None:
            status["runs"].append(run)
        if previous and previous.get("runDirectory"):
            environment["OMEGA_RESUME_TRAJECTORIES_FROM"] = previous["runDirectory"]
            environment["OMEGA_RESUME_TRAINING_FROM"] = previous["runDirectory"]
            environment["OMEGA_EVALUATION_RESUME_FROM"] = previous["runDirectory"]
        run.update(state="running", startedUtc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
        save()
        log_path = directory / (str(seed) + ".log")
        with log_path.open("a", encoding="utf-8") as log:
            process = subprocess.Popen([args.dotnet, args.assembly, "--train-omega"], env=environment,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
            for line in process.stdout:
                log.write(line)
                log.flush()
                if "Omega training run " in line:
                    run["runDirectory"] = line.split("Omega training run ", 1)[1].strip()
                    save()
            result = process.wait()
        run["exitCode"] = result
        if result:
            run["state"] = "failed"
            save()
            raise RuntimeError(f"Curriculum {seed} failed; see {log_path}")
        candidate = Path(run["runDirectory"]) / "candidate.json"
        if not candidate.is_file():
            raise RuntimeError("Curriculum exited without a complete candidate manifest")
        run.update(state="complete", candidateSha256=file_digest(candidate))
        save()
        print(json.dumps(run), flush=True)


if __name__ == "__main__":
    main()
