"""Wait for registered curricula, audit their lineage, then evaluate sealed panels.

Candidates are never promoted here. Failed research gates remain recorded results.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import time

from run_generation_study import atomic_json, digest, study_lease


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--plan", required=True)
    parser.add_argument("--curricula", required=True)
    parser.add_argument("--assembly", required=True)
    parser.add_argument("--dotnet", required=True)
    parser.add_argument("--reference", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--wait", action="store_true")
    parser.add_argument("--verify-replays", action="store_true",
                        help="Require and independently replay recorded sealed games before completing a panel")
    parser.add_argument("--performance-preflight", action="store_true")
    parser.add_argument("--performance-games", type=int, default=20)
    parser.add_argument("--performance-backup-directory", action="append", default=[])
    args = parser.parse_args()
    with study_lease(args.output):
        evaluate(args)


def evaluate(args):
    directory = Path(args.output).resolve()
    plan_directory = Path(args.plan).resolve()
    plan = json.loads((plan_directory / "plan.json").read_text(encoding="utf-8"))
    reference = Path(args.reference).resolve()
    vocabulary = reference.with_name(reference.stem + "_base_vocab.json")
    if not vocabulary.exists() and reference.name == "sv2_01_omega.rnet":
        vocabulary = reference.with_name("sv2_01_base_vocab.json")
    identity = {"protocol": "registered-evaluation-v1", "planSha256": digest(plan_directory / "plan.json"),
                "assemblySha256": digest(args.assembly), "referenceSha256": digest(args.reference),
                "referenceCheckpointSha256": digest(Path(args.reference).with_suffix(".pt")),
                "referenceVocabularySha256": digest(vocabulary), "verifyReplays": args.verify_replays,
                "commonReferenceCache": str(directory / "common-reference-cache"),
                "source": {name: digest(Path(__file__).with_name(name)) for name in
                           ("run_registered_evaluation.py", "audit_training_exposure.py", "run_generation_study.py")}}
    if getattr(args, "performance_preflight", False):
        identity["performancePreflight"] = dict(games=args.performance_games,
            backupDirectories=args.performance_backup_directory,
            sources={name: digest(Path(__file__).with_name(name)) for name in
                ("run_throughput_study.py", "bridge_checkpoint_sync.py", "capture_curriculum_resources.py")})
    status_path = directory / "evaluation-status.json"
    status = {"identity": identity, "candidates": {}}
    if status_path.exists():
        status = json.loads(status_path.read_text(encoding="utf-8"))
        if status["identity"] != identity:
            raise ValueError("Sealed evaluation inputs changed")
    atomic_json(status_path, status)
    for kind, expected in plan["panels"].items():
        if digest(plan_directory / f"panel-{kind}.json").upper() != expected.upper():
            raise ValueError("A sealed panel was modified")
    if digest(plan_directory / "rosters.json").upper() != plan["rosterSha256"].upper():
        raise ValueError("Frozen training roster changed")

    # Archive each completed curriculum while the next one is running. This is
    # CPU/file I/O only; sealed matches wait until every registered seed finishes.
    while True:
        curricula = json.loads(Path(args.curricula).read_text(encoding="utf-8"))
        runs = {run["seed"]: run for run in curricula["runs"] if not run["smoke"]}
        for seed in plan["trainingSeeds"]:
            run = runs.get(seed)
            if run is None or run["state"] != "complete":
                continue
            source = Path(run["runDirectory"])
            if digest(source / "candidate.json") != run["candidateSha256"]:
                raise ValueError("Completed curriculum manifest changed")
            candidate = json.loads((source / "candidate.json").read_text(encoding="utf-8"))
            if candidate["trainingRosterSha256"].upper() != plan["rosterSha256"].upper():
                raise ValueError("Candidate training rosters differ from the sealed registration")
            record = status["candidates"].setdefault(str(seed), {"runDirectory": str(source), "panels": {}})
            if record.get("archive"):
                if digest(record["archive"]) != record["archiveSha256"]:
                    raise ValueError("Curriculum evidence archive changed")
                continue
            target = directory / str(seed)
            target.mkdir(exist_ok=True)
            audit = target / "exposure-audit.json"
            with (target / "exposure-audit.log").open("a", encoding="utf-8") as log:
                subprocess.run([sys.executable, str(Path(__file__).with_name("audit_training_exposure.py")),
                    "--run", str(source), "--output", str(audit)], stdout=log, stderr=subprocess.STDOUT, check=True,
                    env=dict(os.environ, CUDA_VISIBLE_DEVICES=""))
            # 232.md 维度6 P0 修复：显式解析审计 JSON 校验全部三项隔离状态
            audit_payload = json.loads(audit.read_text(encoding="utf-8"))
            if (
                audit_payload.get("status") != "passed"
                or audit_payload.get("gradientIsolationStatus") == "failed"
                or audit_payload.get("coreIsolationStatus") == "failed"
            ):
                raise RuntimeError(
                    f"Exposure audit rejected seed={seed}: status={audit_payload.get('status')}, "
                    f"grad={audit_payload.get('gradientIsolationStatus')}, core={audit_payload.get('coreIsolationStatus')}"
                )
            bundle = target / "exposure-bundle.json"
            atomic_json(bundle, [str(audit)])
            archive = target / "curriculum-evidence.tgz"
            temporary = archive.with_suffix(".tmp")
            with tarfile.open(temporary, "w:gz", compresslevel=3) as package:
                for path in sorted(source.rglob("*")):
                    if not path.is_file():
                        continue
                    # Preserve actual datasets, optimization states, weights and all
                    # raw journals. Column caches live outside the source run.
                    if path.name.endswith(".lock"):
                        continue
                    if path.suffix == ".episode" and path.parent.name.endswith(".otraj.episodes"):
                        # Consolidated .otraj keeps the exact frame bytes; retain the
                        # per-episode provenance but avoid storing every row twice.
                        continue
                    package.add(path, arcname=path.relative_to(source), recursive=False)
                package.add(audit, arcname="exposure-audit.json")
            os.replace(temporary, archive)
            record.update(archive=str(archive), archiveSha256=digest(archive),
                          candidateSha256=run["candidateSha256"], weightsSha256=candidate["weightsSha256"],
                          exposureAudit=str(audit), exposureAuditSha256=digest(audit), bundle=str(bundle))
            atomic_json(status_path, status)
            print(json.dumps({"seed": seed, "archived": str(archive)}), flush=True)
        failed = [run for run in runs.values() if run["state"] == "failed"]
        if failed:
            raise RuntimeError("A registered curriculum failed; completed candidates were archived")
        if all(seed in runs and runs[seed]["state"] == "complete" for seed in plan["trainingSeeds"]):
            break
        if not args.wait:
            raise RuntimeError("Registered curricula are incomplete; use --wait to keep following this run")
        time.sleep(5)

    environment = dict(os.environ, OMEGA_USE_CUDA="1", DOTNET_GCHeapCount=format(min(4, os.cpu_count() or 1), "x"),
                       OMP_NUM_THREADS="2", MKL_NUM_THREADS="2", OPENBLAS_NUM_THREADS="1")
    for key in list(environment):
        if key.startswith("OMEGA_RESUME_") or key in ("OMEGA_EVALUATION_RESUME_FROM", "OMEGA_GPU_SLICE_DIRECTORY"):
            environment.pop(key)
    if getattr(args, "performance_preflight", False):
        run_preflight(args, status, status_path, runs, plan, environment)
    for seed in plan["trainingSeeds"]:
        record = status["candidates"][str(seed)]
        source = Path(record["runDirectory"])
        candidate = json.loads((source / "candidate.json").read_text(encoding="utf-8"))
        if digest(source / "candidate.json") != record["candidateSha256"]:
            raise ValueError("Candidate changed before sealed evaluation")
        for kind in ("B", "C", "D"):
            panel_record = record["panels"].get(kind)
            if panel_record and panel_record["state"] == "complete":
                if digest(panel_record["report"]) != panel_record["reportSha256"]:
                    raise ValueError("Completed sealed report changed")
                continue
            panel_environment = dict(environment, OMEGA_EXPOSURE_BUNDLE=record["bundle"],
                                     OMEGA_REFERENCE_CACHE=str(directory / "common-reference-cache"))
            if panel_record and panel_record.get("runDirectory"):
                panel_environment["OMEGA_EVALUATION_RESUME_FROM"] = panel_record["runDirectory"]
            panel_record = panel_record or {"state": "running"}
            record["panels"][kind] = panel_record
            atomic_json(status_path, status)
            with (directory / str(seed) / f"panel-{kind}.log").open("a", encoding="utf-8") as log:
                process = subprocess.Popen([args.dotnet, str(Path(args.assembly).resolve()), "--omega-transfer",
                    str(plan_directory / f"panel-{kind}.json"), candidate["rnet"], str(Path(args.reference).resolve())],
                    env=panel_environment, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                    text=True, encoding="utf-8", errors="replace")
                for line in process.stdout:
                    log.write(line)
                    log.flush()
                    if "Evaluation journal " in line:
                        journal = Path(line.split("Evaluation journal ", 1)[1].strip())
                        # journal = run/duels/transfer/fingerprint (also on explicit resume).
                        panel_record["runDirectory"] = str(journal.parents[2])
                        atomic_json(status_path, status)
                    if f"Transfer {kind}: " in line:
                        panel_record["report"] = str(Path(line.split(". ", 1)[1].strip()) / "transfer-report.json")
                code = process.wait()
            report_path = panel_record.get("report")
            if report_path is None or not Path(report_path).exists():
                panel_record.update(state="failed", exitCode=code)
                atomic_json(status_path, status)
                raise RuntimeError(f"Panel {seed}/{kind} did not produce an auditable report")
            report = json.loads(Path(report_path).read_text(encoding="utf-8"))
            if report["candidateSha256"].upper() != candidate["weightsSha256"].upper():
                raise ValueError("Sealed report belongs to another candidate")
            if any(group["invalidBlocks"] for group in report["groups"]):
                panel_record.update(state="failed", exitCode=code, reportSha256=digest(report_path))
                atomic_json(status_path, status)
                raise RuntimeError("Sealed panel contains invalid blocks; valid journal blocks remain resumable")
            if args.verify_replays:
                panel_root = Path(panel_record["runDirectory"])
                blocks = [json.loads(p.read_text()) for p in panel_root.glob("duels/transfer/*/[0-9]*.json")]
                if not blocks or any(len(block.get("replays") or []) != 4 for block in blocks):
                    raise ValueError("A sealed block is missing its complete action traces")
                with (directory / str(seed) / f"panel-{kind}-replays.log").open("a", encoding="utf-8") as log:
                    subprocess.run([args.dotnet, str(Path(args.assembly).resolve()), "--omega-verify-replay", str(panel_root)],
                        env=dict(environment, OMEGA_USE_CUDA="0"), stdout=log, stderr=subprocess.STDOUT, check=True)
                panel_record["engineReplayVerifiedGames"] = len(blocks) * 4
            panel_record.update(state="complete", gateStatus=report["status"], exitCode=code,
                                reportSha256=digest(report_path))
            atomic_json(status_path, status)
            print(json.dumps({"seed": seed, "panel": kind, "status": report["status"]}), flush=True)
    status["state"] = "completed-without-promotion"
    atomic_json(status_path, status)


def run_preflight(args, status, status_path, runs, plan, environment):
    """No sealed result may be opened until the registered performance job ends."""
    output = Path(args.output) / "throughput"
    report = output / "throughput-status.json"
    previous = status.get("performancePreflight")
    if previous and previous["state"] == "complete":
        if digest(report) != previous["reportSha256"]:
            raise ValueError("Committed performance evidence changed")
        return
    status["performancePreflight"] = dict(state="running", report=str(report))
    atomic_json(status_path, status)
    command = [sys.executable, str(Path(__file__).with_name("run_throughput_study.py")),
        "--source-run", runs[plan["trainingSeeds"][0]]["runDirectory"],
        "--assembly", args.assembly, "--dotnet", args.dotnet, "--weights", args.reference,
        "--output", str(output), "--curricula", args.curricula, "--games", str(args.performance_games)]
    for directory in args.performance_backup_directory:
        command += ["--backup-directory", directory]
    with (Path(args.output) / "throughput.log").open("a", encoding="utf-8") as log:
        subprocess.run(command, env=environment, stdout=log, stderr=subprocess.STDOUT, check=True)
    if json.loads(report.read_text())["state"] != "complete":
        raise ValueError("Performance preflight did not complete its registered work")
    status["performancePreflight"].update(state="complete", reportSha256=digest(report))
    atomic_json(status_path, status)


if __name__ == "__main__":
    main()
