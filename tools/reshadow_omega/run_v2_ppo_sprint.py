"""
Reshadow-Omega V2.1 端到端完整实测冲刺脚本（229.md 全量加固版）：
  1. 无硬编码机器路径（自动基于仓库根目录与命令行参数解析）；
  2. 严格继承课程 rosters.json（84 副零样本隔离训练牌组 + heldOutCardIds），在 PPO 与蒸馏全程执行零样本暴露审计；
  3. 仅在 cal_fit 分片上拟合 WDL 温度，并在严格无交集的 cal_test 分片上独立诊断校准误差；
  4. 按真实有效局数更新 PFSP 对手池，强制行为模型指纹匹配与阻塞式 PPO 比率门禁；
  5. 严格区分 PASSED_ALL_GATES / GATES_FAILED 状态，绝不吞掉残局或挑战赛失败。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from calibrate_wdl_temperature import calibrate_checkpoint_file
from omega_core import infer_model_config_from_checkpoint
from pfsp_league import PfspLeague


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for ch in iter(lambda: f.read(1 << 20), b""):
            h.update(ch)
    return h.hexdigest().upper()


def run_cmd(cmd, cwd=None, check=True):
    print(f"[RUN] {' '.join(cmd)}", flush=True)
    t0 = time.time()
    res = subprocess.run(cmd, cwd=cwd, text=True, capture_output=True, encoding="utf-8", errors="replace")
    dt = time.time() - t0
    if res.stdout:
        for line in res.stdout.strip().splitlines()[-12:]:
            print(f"  | {line}", flush=True)
    if res.returncode != 0:
        if res.stderr:
            print(f"  ! STDERR: {res.stderr[-800:]}", flush=True)
        if check:
            raise RuntimeError(f"Command failed (rc={res.returncode}, {dt:.1f}s): {' '.join(cmd)}")
    print(f"  [OK {dt:.1f}s rc={res.returncode}]", flush=True)
    return res


def main():
    ap = argparse.ArgumentParser(description="Reshadow-Omega V2.1 Clean PPO + Distillation Sprint")
    ap.add_argument("--train-dir", default=os.path.join(REPO_ROOT, "game", ".omega-work", "train-d00fc0e1de1a4af38e28b9c067de47be"))
    ap.add_argument("--init-ckpt", default=None, help="Optional starting .pt checkpoint (defaults to <train-dir>/stage5_gen3.pt)")
    ap.add_argument("--out-dir", default=os.path.join(REPO_ROOT, "game", ".omega-work", "v2-runs", "ppo-sprint-v21"))
    ap.add_argument("--iters", type=int, default=4)
    ap.add_argument("--games-per-iter", type=int, default=80)
    ap.add_argument("--close-fraction", type=float, default=.35)
    ap.add_argument("--seed", type=int, default=20261200)
    ap.add_argument("--advantage-baseline", choices=["privileged", "public", "monte-carlo"], default="privileged")
    ap.add_argument("--slot-belief-coef", type=float, default=.15)
    ap.add_argument("--promotion-blocks", type=int, default=56)
    ap.add_argument("--promotion-margin", type=float, default=0.)
    ap.add_argument("--league-specialist", action="append", default=[])
    ap.add_argument("--temperature", type=float, default=1.0)
    ap.add_argument("--lr-scale", type=float, default=1.0)
    ap.add_argument("--magnet-kl", type=float, default=0.08)
    ap.add_argument("--enforce-zero-shot", action="store_true", default=True)
    args = ap.parse_args()
    if not 0 <= args.close_fraction <= 1 or args.promotion_blocks < 0 or not 0 <= args.promotion_margin < .5:
        ap.error("Use valid close-state fraction, promotion blocks and practical margin")

    py_exe = sys.executable
    game_dir = os.path.join(REPO_ROOT, "game")
    dll_path = os.path.join(REPO_ROOT, "tools", "decksearch", "bin", "Release", "net10.0", "DeckSearch.dll")
    if not os.path.isfile(dll_path):
        dll_path = os.path.join(game_dir, "tools", "decksearch", "bin", "Release", "net10.0", "DeckSearch.dll")
    train_dir = os.path.abspath(args.train_dir)
    out_dir = os.path.abspath(args.out_dir)

    ast_path = os.path.join(train_dir, "sv2_01_ast_bank.json")
    if not os.path.isfile(ast_path):
        ast_path = os.path.join(train_dir, "ast-bank.json")
    rosters_path = os.path.join(train_dir, "rosters.json")
    stage5_pt = os.path.abspath(args.init_ckpt) if args.init_ckpt else os.path.join(train_dir, "stage5_gen3.pt")
    val_trajs = [
        os.path.join(train_dir, fn)
        for fn in ("stage5_gumbel_gen1.otraj", "stage5_gumbel_gen2.otraj", "stage5_gumbel_gen3.otraj")
        if os.path.isfile(os.path.join(train_dir, fn))
    ]
    if not val_trajs:
        fallback = os.path.join(train_dir, "gumbel_gen3.otraj")
        if os.path.isfile(fallback):
            val_trajs = [fallback]

    for req_p in (dll_path, ast_path, rosters_path, stage5_pt):
        if not os.path.isfile(req_p):
            raise FileNotFoundError(f"Required sprint input missing: {req_p}")
    if not val_trajs:
        raise FileNotFoundError(f"No stage5 validation trajectories found in {train_dir}")

    d_model, n_heads, n_layers, arch_version = infer_model_config_from_checkpoint(stage5_pt)
    with open(rosters_path, "r", encoding="utf-8") as rf:
        rosters_obj = json.load(rf)
    held_out_card_ids = [int(x) for x in rosters_obj.get("heldOutCardIds", [])]
    held_out_cores = rosters_obj.get("heldOutCoreCombinations", [])

    os.makedirs(out_dir, exist_ok=True)
    summary = {
        "schema": "omega-v2.1-ppo-sprint",
        "trainDir": train_dir,
        "rostersPath": rosters_path,
        "heldOutCardIds": held_out_card_ids,
        "enforceZeroShot": bool(args.enforce_zero_shot),
        "iterations": [],
        "gates": {},
    }

    # Step 0: Calibrate Stage5 baseline on disjoint cal_fit partition
    print("\n========== [Step 0] Calibrate Stage5 V2 Baseline (cal_fit) ==========", flush=True)
    iter0_pt = os.path.join(out_dir, "iter0_cal.pt")
    iter0_rnet = os.path.join(out_dir, "iter0_cal.rnet")
    cal0 = calibrate_checkpoint_file(ast_path, stage5_pt, val_trajs, iter0_pt, iter0_rnet, partition="fit", held_out_card_ids=held_out_card_ids)
    summary["stage5CalibrationFit"] = cal0
    print(f"[cal0-fit] {json.dumps(cal0)}", flush=True)

    league = PfspLeague(power=2.0, min_prob_floor=0.05, max_historical=16)
    league.register("iter0_cal", iter0_rnet, role="sentinel", step=0)
    for index, path in enumerate(args.league_specialist):
        league.register(f"specialist-{index}", os.path.abspath(path), role="specialist")

    snapshot_pts = [iter0_pt]
    all_otrajs = []
    cur_pt = iter0_pt
    cur_rnet = iter0_rnet

    for it in range(1, args.iters + 1):
        print(f"\n========== [PPO Iter {it}/{args.iters}] ==========", flush=True)
        otraj_path = os.path.join(out_dir, f"iter{it}.otraj")
        opp_ids = []
        opp_rnet = "self"
        if it > 1:
            reserved = ("sentinel",) if it % 3 == 0 else ("specialist",) if it % 3 == 1 else ()
            sampled = league.sample_opponents(2, seed=args.seed + it, reserved_roles=reserved)
            sampled = [op for op in sampled if os.path.abspath(op.checkpoint_path) != os.path.abspath(cur_rnet)]
            if sampled:
                opp_ids = [s.opponent_id for s in sampled]
                # 按局混排：self（最新策略）+ PFSP 历史难缠对手，防止单轮过拟合单一对手
                opp_rnet = ",".join(["self"] + [s.checkpoint_path for s in sampled])

        cmd_col = [
            "dotnet", dll_path, "--omega-collect-onpolicy",
            cur_rnet, otraj_path, str(args.games_per_iter), str(args.seed + 100 + it * 100),
            f"{args.temperature:.4f}", "0", "16", opp_rnet, str(args.close_fraction), rosters_path,
        ]
        res_col = run_cmd(cmd_col, cwd=game_dir)
        all_otrajs.append(otraj_path)

        m_score = re.search(r"mainScore=([0-9.]+)", res_col.stdout)
        m_games = re.search(r"games=(\d+)/(\d+)", res_col.stdout)
        main_score = float(m_score.group(1)) if m_score else 0.5
        valid_games = int(m_games.group(1)) if m_games else 0
        with open(otraj_path + ".matches.json", encoding="utf-8") as f:
            matches = json.load(f)
        if (matches["trajectorySha256"].upper() != sha256_file(otraj_path).upper()
                or len(matches["opponents"]) != len(opp_ids) + 1):
            raise RuntimeError("Collector match evidence does not match the trajectory and league fixtures")
        league.record_match_panel(matches, opp_ids)

        ppo_dir = os.path.join(out_dir, f"iter{it}_ppo")
        manifest_path = os.path.join(out_dir, f"iter{it}_manifest.json")
        trainer_state_path = os.path.join(out_dir, "ppo_trainer_state.pt")
        with open(manifest_path, "w", encoding="utf-8") as f:
            json.dump({
                "astBank": ast_path,
                "initCheckpoint": cur_pt,
                "behaviorRnet": cur_rnet,
                "trainerStatePath": trainer_state_path,
                "trajectories": [otraj_path],
                "outDir": ppo_dir,
                "heldOutCardIds": held_out_card_ids,
                "heldOutCoreCombinations": held_out_cores,
                "enforceZeroShotIsolation": bool(args.enforce_zero_shot),
                "enforceRatioGate": True,
                "ratioTol": 1e-2,
                "dModel": d_model,
                "nHeads": n_heads,
                "nLayers": n_layers,
                "archVersion": arch_version,
                "epochs": 2,
                "batchSize": 64,
                "lrAdam": 1.5e-4 * float(args.lr_scale),
                "lrMuon": 1.5e-3 * float(args.lr_scale),
                "clipEps": 0.15,
                "entropyCoef": 0.006,
                "magnetKlCoef": float(args.magnet_kl),
                "privCriticCoef": 0.5,
                "auxCoef": 0.2,
                "beliefCoef": 0.25,
                "slotBeliefCoef": args.slot_belief_coef,
                "advantageBaseline": args.advantage_baseline,
                "compareGaeBaselines": True,
                "validationFraction": .125,
                "emaDecay": 0.997,
                "intraTurnLambda": 0.85,
                "perPhaseAdvantageNorm": True,
                "tdWdlAlpha": 0.6,
                "useLearnabilityWeight": True,
                "useCuda": True,
                "seed": args.seed + 200 + it,
            }, f, indent=2)

        run_cmd([py_exe, os.path.join(SCRIPT_DIR, "train_policy_ppo.py"), "--manifest", manifest_path])
        with open(os.path.join(ppo_dir, "ppo-report.json"), "r", encoding="utf-8") as rf:
            ppo_rep = json.load(rf)

        # 236.md 3.1 修复：推进权重使用 Learner (rawPt) 而非慢速 EMA（避免每轮被 0.997^100 吞掉 60%+ 策略更新）；
        # 跨轮慢速 EMA 留在 trainer_state.pt 中专职担任 R-NaD 磁体锚点
        next_pt = os.path.join(out_dir, f"iter{it}_cal.pt")
        next_rnet = os.path.join(out_dir, f"iter{it}_cal.rnet")
        cal_stats = calibrate_checkpoint_file(ast_path, ppo_rep["rawPt"], val_trajs, next_pt, next_rnet, partition="fit", held_out_card_ids=held_out_card_ids)

        promotion = {"status": "unconditional-pass", "note": "promotion_blocks=0"}
        if args.promotion_blocks > 0:
            screen_dir = os.path.join(out_dir, f"promotion-{it}")
            screen_config = screen_dir + ".json"
            with open(screen_config, "w", encoding="utf-8") as f:
                json.dump({"experiment": "ppo-promotion", "outDir": screen_dir,
                    "arms": {"A": {"pilot": "bare", "rnetPath": cur_rnet},
                             "B": {"pilot": "bare", "rnetPath": next_rnet}},
                    "schedule": {"seed": args.seed + 700 + it, "blocks": args.promotion_blocks},
                    "report": {"practicalMargin": args.promotion_margin}}, f)
            screen = run_cmd(["dotnet", dll_path, "--omega-challenge-study", screen_config], cwd=game_dir, check=False)
            if screen.returncode not in (0, 2):
                raise RuntimeError(f"Candidate evaluation failed with exit code {screen.returncode}")
            with open(os.path.join(screen_dir, "analysis.json"), encoding="utf-8") as f:
                promotion = json.load(f)["summary"]
        league.register(f"iter{it}_cal", next_rnet, role="historical", step=it)
        league.save(os.path.join(out_dir, "pfsp-league.json"))
        if promotion["status"] in ("passed", "unconditional-pass"):
            snapshot_pts.append(next_pt)
            cur_pt, cur_rnet = next_pt, next_rnet

        last_h = ppo_rep["history"][-1] if ppo_rep.get("history") else {}
        adv_diag = ppo_rep.get("advantageDiagnostics") or {}
        ev_pub = float((adv_diag.get("public") or {}).get("explainedVariance", 0.0))
        ev_priv = float((adv_diag.get("privileged") or {}).get("explainedVariance", ev_pub))
        telemetry = {
            "entropy": round(float(last_h.get("entropy", 0.0)), 4),
            "approxKl": round(float(last_h.get("approx_kl", 0.0)), 5),
            "clipFrac": round(float(last_h.get("clip_frac", 0.0)), 4),
            "magnetKl": round(float(last_h.get("magnet_kl", 0.0)), 5),
            "lrBraked": int(last_h.get("lr_braked", 0)),
            "evPublic": round(ev_pub, 4),
            "evPrivileged": round(ev_priv, 4),
            "evPrivGain": round(ev_priv - ev_pub, 4),
        }

        summary["iterations"].append({
            "iter": it,
            "opponent": ",".join(["self"] + opp_ids) if opp_ids else "self",
            "validGames": valid_games,
            "promotion": promotion,
            "telemetry": telemetry,
            "heldOutPolicyDrift": ppo_rep["heldOutPolicyDrift"],
            "advantageDiagnostics": adv_diag,
            "freshGames": sum(not m["resumed"] and m["winner"] is not None for m in matches["matches"]),
            "resumedGames": sum(m["resumed"] and m["winner"] is not None for m in matches["matches"]),
            "mainScore": main_score,
            "onlineSteps": ppo_rep["onlineSteps"],
            "preRatioCheck": ppo_rep["preRatioCheck"],
            "exposureAudit": ppo_rep["exposureAudit"],
            "finalLoss": last_h.get("loss", 0.0),
            "calibrationFit": cal_stats,
        })

    league.save(os.path.join(out_dir, "pfsp-league.json"))

    # Snapshot Pool Ensemble Distillation (zero-shot isolated)
    print("\n========== [Snapshot Pool Distillation (zero-shot audited)] ==========", flush=True)
    dist_pt = os.path.join(out_dir, "v21_distilled_raw.pt")
    dist_rnet = os.path.join(out_dir, "v21_distilled_raw.rnet")
    dist_cmd = [
        py_exe, os.path.join(SCRIPT_DIR, "distill_snapshot_pool.py"),
        "--ast-bank", ast_path,
        "--teachers", *snapshot_pts,
        "--student-init", cur_pt,
        "--otraj", *all_otrajs,
        "--out-pt", dist_pt,
        "--out-rnet", dist_rnet,
        "--epochs", "2",
        "--batch-size", "64",
        "--temperature", "1.2",
        "--d-model", str(d_model),
        "--n-heads", str(n_heads),
        "--n-layers", str(n_layers),
        "--arch-version", str(arch_version),
    ]
    if held_out_card_ids:
        dist_cmd.extend(["--held-out-card-ids", *[str(x) for x in held_out_card_ids]])
    for core in held_out_cores:
        dist_cmd.extend(["--held-out-core", *map(str, core)])
    if args.enforce_zero_shot:
        dist_cmd.append("--enforce-zero-shot")
    run_cmd(dist_cmd)

    final_pt = os.path.join(out_dir, "v21_final_cal.pt")
    final_rnet = os.path.join(out_dir, "v21_final_cal.rnet")
    final_cal = calibrate_checkpoint_file(ast_path, dist_pt, val_trajs, final_pt, final_rnet, partition="fit", held_out_card_ids=held_out_card_ids)
    summary["finalCalibrationFit"] = final_cal
    summary["finalPtSha256"] = sha256_file(final_pt)
    summary["finalRnetSha256"] = sha256_file(final_rnet)

    # Independent Disjoint Calibration Diagnosis (cal_test ONLY)
    print("\n========== [Final V2.1 Independent Evaluations (cal_test)] ==========", flush=True)
    res_cal_diag = run_cmd([
        py_exe, os.path.join(SCRIPT_DIR, "diagnose_v2_calibration.py"),
        "--ast-bank", ast_path, "--ckpt", final_pt, "--traj", *val_trajs, "--partition", "test",
    ])
    summary["finalCalibrationTestDiag"] = json.loads(res_cal_diag.stdout)

    # 12 Tactical Puzzles (strict gate)
    res_puz = run_cmd(["dotnet", dll_path, "--puzzle-omega", final_rnet], cwd=game_dir, check=False)
    puzzle_passed = res_puz.returncode == 0
    summary["gates"]["tacticalPuzzles"] = {"passed": puzzle_passed, "exitCode": res_puz.returncode}
    summary["puzzleSummary"] = [ln for ln in res_puz.stdout.splitlines() if "PASS" in ln or "FAIL" in ln or "12" in ln][-14:]

    # 32-game Fair Teacher Diagnosis: iter0_cal vs v21_final_cal
    diag_iter0 = os.path.join(out_dir, "diag-iter0-cal.json")
    diag_final = os.path.join(out_dir, "diag-v21-final.json")
    run_cmd(["dotnet", dll_path, "--omega-loss-diagnosis", iter0_rnet, diag_iter0, "32", "20261203", "8"], cwd=game_dir)
    run_cmd(["dotnet", dll_path, "--omega-loss-diagnosis", final_rnet, diag_final, "32", "20261203", "8"], cwd=game_dir)
    with open(diag_iter0, encoding="utf-8") as f_d0:
        summary["teacherDiagIter0Cal"] = json.load(f_d0)
    with open(diag_final, encoding="utf-8") as f_df:
        summary["teacherDiagV21Final"] = json.load(f_df)

    # Copy base_vocab alongside v21_final_cal.rnet for --omega-baseline compatibility
    src_vocab = os.path.splitext(stage5_pt)[0] + "_base_vocab.json"
    if not os.path.isfile(src_vocab):
        src_vocab = os.path.join(train_dir, "stage5_gen3_base_vocab.json")
    if os.path.isfile(src_vocab):
        import shutil
        shutil.copyfile(src_vocab, os.path.join(out_dir, "v21_final_cal_base_vocab.json"))

    t_diag = summary["teacherDiagV21Final"]
    c_diag = summary["finalCalibrationTestDiag"]
    zero_shot_ok = all(it_s["exposureAudit"]["clean"] for it_s in summary["iterations"])
    teacher_ok = (int(t_diag.get("validGames", 0)) >= 16 and int(t_diag.get("wins", 0)) > 0 and float(t_diag.get("scoreRate", 0.0)) >= 0.25)
    cal_ok = (int(c_diag.get("wdlSamples", 0)) >= 100 and float(c_diag.get("wdlEce", 1.0)) <= 0.15)
    summary["gates"]["zeroShotIsolation"] = {"passed": zero_shot_ok}
    summary["gates"]["teacherDiagnosis"] = {
        "passed": teacher_ok,
        "validGames": int(t_diag.get("validGames", 0)),
        "wins": int(t_diag.get("wins", 0)),
        "scoreRate": float(t_diag.get("scoreRate", 0.0)),
    }
    summary["gates"]["independentCalibration"] = {
        "passed": cal_ok,
        "wdlSamples": int(c_diag.get("wdlSamples", 0)),
        "wdlEce": float(c_diag.get("wdlEce", 1.0)),
    }
    all_gates_ok = puzzle_passed and zero_shot_ok and teacher_ok and cal_ok
    summary["status"] = "PASSED_ALL_GATES" if all_gates_ok else "GATES_FAILED"

    sum_path = os.path.join(out_dir, "sprint-v21-summary.json")
    with open(sum_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    print(f"\n[SPRINT_STATUS={summary['status']}] Summary saved to {sum_path}", flush=True)
    if not all_gates_ok:
        sys.exit(2)


if __name__ == "__main__":
    main()
