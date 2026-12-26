"""Reshadow V8 — Isolated End-to-End Training & Gate Evaluation Orchestrator.

Coordinates:
  1. C# DeckSearch `--v8-collect-paired` (natural-prefix paired evaluation + isolated hidden_meta.jsonl),
     wiring Gen-g trained student checkpoint into Gen-(g+1) collection via `--student-ckpt` & `--opponent-ckpt`.
  2. Python `train_v8.py` (3-loss normalized training with strict conditional-practice selector isolation
     and rule-namespace / rules_hash compatibility checks).
  3. Reproducible per-generation receipts (`collection_accounting.json`, `v8_progress.jsonl`, SHA-256).

Completely isolated from legacy `tools/reshadow_omega/run_v5_league.py`.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from typing import List, Optional


def run_cmd(cmd: List[str], cwd: Path) -> None:
    print(f"[V8-Loop] $ {' '.join(cmd)}", flush=True)
    proc = subprocess.run(cmd, cwd=str(cwd), check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"Command failed (exit={proc.returncode}): {' '.join(cmd)}")


def file_sha256_prefix(path: Path, n: int = 16) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()[:n]


def main() -> None:
    parser = argparse.ArgumentParser(description="Run isolated Reshadow V8 Gen-1..N closed loop.")
    parser.add_argument("--work-dir", required=True, help="Isolated V8 run directory (never mix with runs/v5*)")
    parser.add_argument("--generations", type=int, default=2)
    parser.add_argument("--roots", type=int, default=16, help="Natural roots per generation (Section 7 full=1568)")
    parser.add_argument("--screen-w", type=int, default=4, help="Screening paired worlds per candidate")
    parser.add_argument("--final-w", type=int, default=16, help="Finalist paired worlds")
    parser.add_argument("--decks-per-clan", type=int, default=2)
    parser.add_argument("--prefix-limit", type=int, default=48, help="Upper bound for natural prefix sampling, 3..240")
    parser.add_argument("--epochs", type=int, default=4)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--seed", type=int, default=20261212)
    parser.add_argument("--disable-backward-synth", action="store_true", help="Section 7 ablation: disable backward synthesis")
    parser.add_argument("--preflight-only", action="store_true", help="No collection, training or file writes")
    parser.add_argument("--decksearch-dll", default="tools/decksearch/bin/Release/net10.0/DeckSearch.dll")
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parents[2]
    work_dir = Path(args.work_dir).resolve()
    dll_path = (repo_root / args.decksearch_dll).resolve()
    source_files = sorted((repo_root / "tools/decksearch/V8").glob("*.cs")) + sorted(
        (repo_root / "tools/reshadow_v8").rglob("*.py"))
    source_sha = {str(f.relative_to(repo_root)): file_sha256_prefix(f, 64) for f in source_files}
    if args.preflight_only:
        print(json.dumps({"dll": str(dll_path), "dll_sha256": file_sha256_prefix(dll_path, 64),
                          "sources": len(source_sha), "collect": False, "train": False}))
        return
    if work_dir.exists() and any(work_dir.iterdir()):
        raise FileExistsError("V8 generation output must be a fresh empty directory.")
    if min(args.generations, args.roots, args.screen_w, args.final_w, args.epochs, args.batch_size) < 1:
        raise ValueError("Positive training and pairing budgets are required.")
    work_dir.mkdir(parents=True, exist_ok=True)
    if not dll_path.exists():
        run_cmd(["dotnet", "build", "tools/decksearch/DeckSearch.csproj", "-c", "Release", "--nologo"], repo_root)

    prev_ckpt: Optional[Path] = None
    prev_rule_index: Optional[Path] = None
    frozen_opp_ckpt: Optional[Path] = None
    snapshots: List[Path] = []
    progress_log = work_dir / "v8_progress.jsonl"

    for gen in range(1, args.generations + 1):
        # Prescheduled current/champion/history rotation. Never pick by blind scores.
        if snapshots:
            frozen_opp_ckpt = snapshots[(-1, 0, len(snapshots) // 2)[(gen - 2) % 3]]
        gen_dir = work_dir / f"gen_{gen:03d}"
        data_dir = gen_dir / "data"
        ckpt_path = gen_dir / f"v8_gen{gen:03d}.pt"

        collect_cmd = [
            "dotnet",
            str(dll_path),
            "--v8-collect-paired",
            str(data_dir),
            "--roots",
            str(args.roots),
            "--screen-w",
            str(args.screen_w),
            "--final-w",
            str(args.final_w),
            "--decks-per-clan",
            str(args.decks_per_clan),
            "--prefix-limit", str(args.prefix_limit),
            "--roster-seed",
            str(args.seed),
            "--seed",
            str(args.seed + gen * 1009),
        ]
        if prev_ckpt is not None:
            collect_cmd.extend(["--student-ckpt", str(prev_ckpt)])
        if frozen_opp_ckpt is not None:
            collect_cmd.extend(["--opponent-ckpt", str(frozen_opp_ckpt)])
        if prev_rule_index is not None:
            collect_cmd.extend(["--rule-bank", str(prev_rule_index)])
        if args.disable_backward_synth:
            collect_cmd.append("--disable-backward-synth")
        elif gen > 1:
            collect_cmd.extend(["--prior-archive", str(work_dir / f"gen_{gen - 1:03d}" / "data" / "frontier")])
        run_cmd(collect_cmd, repo_root)

        accounting_path = data_dir / "collection_accounting.json"
        if not accounting_path.exists():
            raise RuntimeError(f"Missing collection_accounting.json after Gen {gen} collection: {accounting_path}")
        accounting = json.loads(accounting_path.read_text(encoding="utf-8"))

        if prev_ckpt is not None:
            expected_sha = file_sha256_prefix(prev_ckpt)
            actual_sha = str(accounting.get("StudentCkptSha256", ""))
            student_calls = int(accounting.get("StudentCalls", 0))
            if student_calls <= 0:
                raise RuntimeError(
                    f"Closed-loop violation on Gen {gen}: expected StudentCalls > 0 with {prev_ckpt}, got {student_calls}"
                )
            if not actual_sha or actual_sha != expected_sha:
                raise RuntimeError(
                    f"Closed-loop SHA mismatch on Gen {gen}: expected {expected_sha}, got {actual_sha}"
                )

        if frozen_opp_ckpt is not None and (
                accounting.get("OpponentCkptSha256") != file_sha256_prefix(frozen_opp_ckpt)
                or int(accounting.get("OpponentCalls", 0)) == 0):
            raise RuntimeError("Opponent snapshot identity or call count mismatch")
        ledger = json.loads((data_dir / "controller_accounting.json").read_text(encoding="utf-8"))
        split = json.loads((data_dir / "split_manifest.json").read_text(encoding="utf-8"))
        observed = split["breakdown_by_split"]
        if any(not observed.get(group, {}).get("complete_route_rows", 0)
               for group in ("train", "val", "blind_test")):
            raise RuntimeError("Missing completed routes in independent train/val/blind strata; increase roots")
        if any(file_sha256_prefix(repo_root / f, 64) != digest for f, digest in source_sha.items()):
            raise RuntimeError("Source changed during collection; freeze the revision before training")
        train_cmd = [
            sys.executable,
            "-m",
            "tools.reshadow_v8.train_v8",
            "--data-dir",
            str(data_dir),
            "--out-ckpt",
            str(ckpt_path),
            "--seed", str(args.seed + gen * 1013),
            "--epochs",
            str(args.epochs),
            "--batch-size",
            str(args.batch_size),
        ]
        if prev_ckpt is not None:
            train_cmd.extend(["--init-ckpt", str(prev_ckpt)])
        run_cmd(train_cmd, repo_root)

        new_ckpt_sha = file_sha256_prefix(ckpt_path)
        prev_ckpt = ckpt_path
        prev_rule_index = data_dir / "rule_index.json"
        snapshots.append(ckpt_path)
        manifest = dict(sources=source_sha, dll_sha256=file_sha256_prefix(dll_path, 64),
                        collect_command=collect_cmd, training_command=train_cmd,
                        outputs={str(f.relative_to(gen_dir)): file_sha256_prefix(f, 64)
                                 for f in sorted(gen_dir.rglob("*")) if f.is_file()})
        (gen_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

        record = {
            "gen": gen,
            "controller_summary": {k: v for k, v in ledger.items() if k != "roots"},
            "data_dir": str(data_dir),
            "checkpoint": str(ckpt_path),
            "checkpoint_sha256": new_ckpt_sha,
            "disable_backward_synth": bool(args.disable_backward_synth),
            "student_calls": int(accounting.get("StudentCalls", 0)),
            "student_ckpt_sha256": str(accounting.get("StudentCkptSha256", "")),
            "opponent_calls": int(accounting.get("OpponentCalls", 0)),
            "opponent_ckpt_sha256": str(accounting.get("OpponentCkptSha256", "")),
            "trainable_exec_samples": int(accounting.get("TrainableExecSamples", 0)),
            "trainable_select_samples": int(accounting.get("TrainableSelectSamples", 0)),
            "first_divergence_samples": int(accounting.get("FirstDivergenceSamples", 0)),
            "conditional_succeeded": int(accounting.get("ConditionalSucceeded", 0)),
            "grid_cells_covered": int(accounting.get("GridCellsCovered", 0)),
            "grid_cells_total": int(accounting.get("GridCellsTotal", 0)),
        }
        with progress_log.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
        print(
            f"[V8-Loop] Completed Gen {gen}/{args.generations} -> {ckpt_path} "
            f"(sha={new_ckpt_sha}, student_calls={record['student_calls']})",
            flush=True,
        )


if __name__ == "__main__":
    main()
