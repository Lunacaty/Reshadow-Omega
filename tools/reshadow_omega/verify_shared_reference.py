"""Real matched-game test of shared sealed controls, on a separate tiny A panel."""
import argparse
import json
import os
from pathlib import Path
import subprocess

from run_generation_study import atomic_json, digest, study_lease


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-run", required=True)
    parser.add_argument("--assembly", required=True)
    parser.add_argument("--dotnet", required=True)
    parser.add_argument("--reference", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    output = Path(args.output).resolve()
    source = Path(args.source_run).resolve()
    with study_lease(output):
        roster = json.loads((source / "rosters.json").read_text())
        # A is a development panel. Do not open the registered B/C/D panels.
        holdout = roster["holdout"]
        panel = dict(kind="A", seed=20261212, blocksPerDeck=1, workers=2, trainingRoster=str(source / "rosters.json"),
            decks=[dict(family="integration-only", deck=holdout[0]["deck"])],
            opponents=[dict(family="integration-opponent", deck=holdout[3]["deck"])])
        panel_path = output / "panel-A.json"
        atomic_json(panel_path, panel)
        candidate = json.loads((source / "candidate.json").read_text())["rnet"]
        environment = dict(os.environ, OMEGA_USE_CUDA="1", OMEGA_REFERENCE_CACHE=str(output / "shared"),
            DOTNET_GCHeapCount=format(min(2, os.cpu_count() or 1), "x"), OMP_NUM_THREADS="2", OPENBLAS_NUM_THREADS="1")
        for key in list(environment):
            if "RESUME" in key or key == "OMEGA_EXPOSURE_BUNDLE":
                environment.pop(key)
        reports = []
        for arm, weights in (("first", source / "stage4_bootstrap.rnet"), ("second", Path(candidate))):
            with (output / (arm + ".log")).open("w", encoding="utf-8") as log:
                process = subprocess.Popen([args.dotnet, args.assembly, "--omega-transfer", str(panel_path), str(weights), args.reference],
                    env=environment, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
                run = None
                for line in process.stdout:
                    log.write(line)
                    log.flush()
                    if "Transfer A: " in line:
                        run = Path(line.split(". ", 1)[1].strip())
                if process.wait() not in (0, 2) or run is None:
                    raise RuntimeError("Shared-reference integration did not produce valid scores")
            report = json.loads((run / "transfer-report.json").read_text())
            if any(group["invalidBlocks"] for group in report["groups"]):
                raise ValueError("Invalid games in reference-cache integration")
            with (output / (arm + "-replay.log")).open("w", encoding="utf-8") as log:
                subprocess.run([args.dotnet, args.assembly, "--omega-verify-replay", str(run)],
                    env=dict(environment, OMEGA_USE_CUDA="0"), stdout=log, stderr=subprocess.STDOUT, check=True)
            journals = list(run.glob("duels/transfer/*/00000000.json"))
            block = json.loads(journals[0].read_text())
            reports.append(dict(runDirectory=str(run), reportSha256=digest(run / "transfer-report.json"),
                commonReference=report["commonReference"], controlReplaySha256=[r["sha256"] for r in block["replays"][2:]],
                controlWinners=block["winners"][2:]))
        first, second = reports
        passed = (first["commonReference"]["newlyPlayedReferenceGames"] == 2
            and second["commonReference"]["newlyPlayedReferenceGames"] == 0
            and second["commonReference"]["reusedReferenceGames"] == 2
            and first["controlReplaySha256"] == second["controlReplaySha256"]
            and first["controlWinners"] == second["controlWinners"])
        atomic_json(output / "integration-report.json", dict(protocol="shared-reference-integration-v1", passed=passed, reports=reports,
            limitation="tiny development A panel; tests reuse and engine replay, not strength or throughput"))
        if not passed:
            raise ValueError("Common controls were recomputed or their raw evidence changed")
        print("SHARED_REFERENCE_VERIFIED two candidate arms, six new games, eight engine-replayed game records", flush=True)


if __name__ == "__main__":
    main()
