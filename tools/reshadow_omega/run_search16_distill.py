"""
Reshadow-Omega V2.1 Search16 搜索蒸馏闭环脚本（Stage 5 Gen 4 & Gen 5）：
  - 使用 Gumbel Sequential-Halving (OMEGA_STAGE5_SIMS=16) + CUDA Graphs 并发采集零样本隔离自对弈轨迹（OTRAJ003，含主阶段/换牌/多选与精确斩杀校验）；
  - 通过 train_omega.py 滑动课程窗口 + 固定上一代 R-NaD KL 锚点 + 留出卡物理隔离，将 search16 的后手返场与深层战术能力蒸馏回 0-搜索裸网；
  - 执行独立 cal_fit/cal_test 温度校准、12 残局考核、32 局公平教师诊断与 224 局 policy-vs-legacy 正式基准。
"""

from __future__ import annotations

import argparse
import glob
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from calibrate_wdl_temperature import calibrate_checkpoint_file
from train_policy_ppo import resolve_held_out_card_indices


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for ch in iter(lambda: f.read(1 << 20), b""):
            h.update(ch)
    return h.hexdigest().upper()


def run_cmd(cmd, cwd=None, env_extra=None, check=True):
    print(f"[RUN] {' '.join(cmd)}", flush=True)
    t0 = time.time()
    env = os.environ.copy()
    if env_extra:
        env.update(env_extra)
    res = subprocess.run(cmd, cwd=cwd, env=env, text=True, capture_output=True, encoding="utf-8", errors="replace")
    dt = time.time() - t0
    if res.stdout:
        for line in res.stdout.strip().splitlines()[-14:]:
            print(f"  | {line}", flush=True)
    if res.returncode != 0:
        if res.stderr:
            print(f"  ! STDERR: {res.stderr[-1000:]}", flush=True)
        if check:
            raise RuntimeError(f"Command failed (rc={res.returncode}, {dt:.1f}s): {' '.join(cmd)}")
    print(f"  [OK {dt:.1f}s rc={res.returncode}]", flush=True)
    return res


def main():
    ap = argparse.ArgumentParser(description="Reshadow-Omega V2.1 Search16 Distillation (Gen 4 & Gen 5)")
    ap.add_argument("--train-dir", default=os.path.join(REPO_ROOT, "game", ".omega-work", "train-d00fc0e1de1a4af38e28b9c067de47be"))
    ap.add_argument("--out-dir", default=os.path.join(REPO_ROOT, "game", ".omega-work", "v2-runs", "search16-distill-v21"))
    ap.add_argument("--gens", type=int, default=2, help="Number of search16 generations (default: 2 => Gen4 & Gen5)")
    ap.add_argument("--games-per-gen", type=int, default=240)
    ap.add_argument("--sims", type=int, default=16)
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--epochs", type=int, default=8)
    args = ap.parse_args()

    py_exe = sys.executable
    py_dir = os.path.dirname(py_exe)
    game_dir = os.path.join(REPO_ROOT, "game")
    dll_path = os.path.join(REPO_ROOT, "tools", "decksearch", "bin", "Release", "net10.0", "DeckSearch.dll")
    if not os.path.isfile(dll_path):
        dll_path = os.path.join(game_dir, "tools", "decksearch", "bin", "Release", "net10.0", "DeckSearch.dll")
    train_dir = os.path.abspath(args.train_dir)
    out_dir = os.path.abspath(args.out_dir)
    os.makedirs(out_dir, exist_ok=True)

    ast_path = os.path.join(train_dir, "sv2_01_ast_bank.json")
    rosters_path = os.path.join(train_dir, "rosters.json")
    drill_traj = os.path.join(train_dir, "stage4_tactical_drills.otraj")
    dagger_traj = os.path.join(train_dir, "stage4_dagger.otraj")
    gen1_traj = os.path.join(train_dir, "stage5_gumbel_gen1.otraj")
    gen2_traj = os.path.join(train_dir, "stage5_gumbel_gen2.otraj")
    gen3_traj = os.path.join(train_dir, "stage5_gumbel_gen3.otraj")
    cur_pt = os.path.join(train_dir, "stage5_gen3.pt")
    cur_rnet = os.path.join(train_dir, "stage5_gen3.rnet")
    anc_pt = os.path.join(train_dir, "stage5_gen2.pt")
    anc_rnet = os.path.join(train_dir, "stage5_gen2.rnet")

    for req_p in (dll_path, ast_path, rosters_path, drill_traj, dagger_traj, gen1_traj, gen2_traj, gen3_traj, cur_pt, cur_rnet):
        if not os.path.isfile(req_p):
            raise FileNotFoundError(f"Missing required input: {req_p}")

    ast_bank = json.load(open(ast_path, encoding="utf-8"))
    rosters_obj = json.load(open(rosters_path, encoding="utf-8"))
    held_out_ids = [int(x) for x in rosters_obj.get("heldOutCardIds", [])]
    zs_indices = [str(i) for i in resolve_held_out_card_indices(ast_bank, held_out_ids)]

    collect_env = {
        "PATH": py_dir + os.pathsep + os.environ.get("PATH", ""),
        "OMEGA_STAGE5_SIMS": str(args.sims),
    }
    cuda_env = {
        "PATH": py_dir + os.pathsep + os.environ.get("PATH", ""),
        "OMEGA_USE_CUDA": "1",
        "OMEGA_CUDA_GRAPHS": "1",
        "OMEGA_INFERENCE_FIXED_BATCH": "32",
        "OMEGA_STAGE5_SIMS": str(args.sims),
    }

    gumbel_history = [gen1_traj, gen2_traj, gen3_traj]
    summary = {
        "schema": "omega-v2.1-search16-distill",
        "sims": args.sims,
        "gamesPerGen": args.games_per_gen,
        "generations": [],
    }

    for g_idx in range(1, args.gens + 1):
        gen_num = 3 + g_idx
        print(f"\n========== [Search{args.sims} Distillation Gen {gen_num}] ==========", flush=True)
        out_traj = os.path.join(out_dir, f"stage5_gumbel_gen{gen_num}_s{args.sims}.otraj")
        run_cmd([
            "dotnet", dll_path, "--omega-collect-gumbel",
            cur_pt, cur_rnet, rosters_path, ast_path, out_traj,
            str(args.games_per_gen), str(500000 + gen_num * 10000), str(args.workers),
            anc_pt if os.path.isfile(anc_pt) else "none",
            anc_rnet if os.path.isfile(anc_rnet) else "none",
        ], cwd=game_dir, env_extra=collect_env)
        gumbel_history.append(out_traj)

        # 滑动窗口：保留残局 + DAgger + 最近 4 代 Gumbel 搜索自对弈轨迹
        active_trajs = [drill_traj, dagger_traj] + gumbel_history[-4:]
        next_pt = os.path.join(out_dir, f"stage5_gen{gen_num}_s{args.sims}.pt")
        next_rnet = os.path.join(out_dir, f"stage5_gen{gen_num}_s{args.sims}.rnet")
        next_metrics = os.path.join(out_dir, f"stage5_gen{gen_num}_s{args.sims}_metrics.json")
        lr = 0.0006 if g_idx == 1 else 0.00045

        py_cmd = [
            py_exe, os.path.join(SCRIPT_DIR, "train_omega.py"),
            "--ast-bank", ast_path,
            "--traj-files", *active_trajs,
            "--init-ckpt", cur_pt,
            "--rnad-anchor", cur_pt,
            "--rnad-kl", "0.08",
            "--out-ckpt", next_pt,
            "--out-rnet", next_rnet,
            "--out-metrics", next_metrics,
            "--epochs", str(args.epochs),
            "--batch-size", "256",
            "--lr", str(lr),
            "--seed", str(20261800 + gen_num),
            "--zero-shot-indices", *zs_indices,
        ]
        run_cmd(py_cmd, cwd=REPO_ROOT)

        metrics_obj = json.load(open(next_metrics, encoding="utf-8")) if os.path.isfile(next_metrics) else {}
        summary["generations"].append({
            "gen": gen_num,
            "traj": out_traj,
            "ckpt": next_pt,
            "rnet": next_rnet,
            "metrics": metrics_obj,
        })
        anc_pt, anc_rnet = cur_pt, cur_rnet
        cur_pt, cur_rnet = next_pt, next_rnet

    # Disjoint cal_fit calibration -> independent cal_test diagnosis
    print("\n========== [Disjoint Calibration & Independent Diagnosis] ==========", flush=True)
    final_pt = os.path.join(out_dir, f"v21_s{args.sims}_final_cal.pt")
    final_rnet = os.path.join(out_dir, f"v21_s{args.sims}_final_cal.rnet")
    cal_trajs = gumbel_history[-4:]
    cal_fit = calibrate_checkpoint_file(ast_path, cur_pt, cal_trajs, final_pt, final_rnet, partition="fit")
    summary["finalCalibrationFit"] = cal_fit
    summary["finalPtSha256"] = sha256_file(final_pt)
    summary["finalRnetSha256"] = sha256_file(final_rnet)

    src_vocab = os.path.join(train_dir, "stage5_gen3_base_vocab.json")
    if os.path.isfile(src_vocab):
        shutil.copyfile(src_vocab, os.path.join(out_dir, f"v21_s{args.sims}_final_cal_base_vocab.json"))

    res_diag = run_cmd([
        py_exe, os.path.join(SCRIPT_DIR, "diagnose_v2_calibration.py"),
        "--ast-bank", ast_path, "--ckpt", final_pt, "--traj", *cal_trajs, "--partition", "test",
    ])
    summary["finalCalibrationTestDiag"] = json.loads(res_diag.stdout)

    # 12 Tactical Puzzles
    res_puz = run_cmd(["dotnet", dll_path, "--puzzle-omega", final_rnet], cwd=game_dir, check=False)
    summary["puzzleExitCode"] = res_puz.returncode
    summary["puzzleSummary"] = [ln for ln in res_puz.stdout.splitlines() if "PASS" in ln or "FAIL" in ln or "12" in ln][-14:]

    # 32-game Fair Teacher Diagnosis
    diag_final = os.path.join(out_dir, "diag-v21-s16-final.json")
    run_cmd(["dotnet", dll_path, "--omega-loss-diagnosis", final_rnet, diag_final, "32", "20261203", "8"], cwd=game_dir)
    summary["teacherDiagV21S16"] = json.load(open(diag_final, encoding="utf-8"))

    # Formal 224-game policy-vs-legacy (0-search bare net vs Legacy Greedy)
    res_base = run_cmd([
        "dotnet", dll_path, "--omega-baseline", "policy-vs-legacy", "56", "0", "24", "20261203", final_rnet,
    ], cwd=game_dir, env_extra=cuda_env)
    summary["baselineStdoutTail"] = res_base.stdout.strip().splitlines()[-10:]

    sum_path = os.path.join(out_dir, "search16-distill-summary.json")
    with open(sum_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    print(f"\n[SEARCH16_DISTILL_DONE] Summary saved to {sum_path}", flush=True)


if __name__ == "__main__":
    main()
