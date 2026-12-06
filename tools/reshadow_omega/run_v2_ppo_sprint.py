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
import atexit
import copy
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from collections import defaultdict
from dataclasses import dataclass

import torch

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from calibrate_wdl_temperature import calibrate_checkpoint_file
from omega_core import infer_model_config_from_checkpoint, use_checkpoint_semantics
from pfsp_league import PfspLeague
from train_policy_ppo import resolve_held_out_card_indices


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


def promotion_interval(groups, expected_strata, margin, planned_looks, method="hoeffding"):
    blocks = sum(len(values) for values in groups.values())
    if len(groups) != expected_strata:
        return {"status": "insufficient-precision", "blockCount": blocks,
                "meanDelta": None, "ciLow95": -0.5, "ciHigh95": 0.5}
    means = [sum(values) / len(values) for values in groups.values()]
    mean = sum(means) / expected_strata
    if method == "sprt":
        # The paired block is the independent observation. Both decision
        # boundaries are verified by the sequentially adjusted block interval.
        return promotion_interval(groups, expected_strata, margin, planned_looks, method="paired_t")
    if method == "paired_t":
        from scipy.stats import t as student_t

        if any(len(values) < 2 for values in groups.values()):
            return {"status": "insufficient-precision", "blockCount": blocks,
                    "meanDelta": mean, "ciLow95": -0.5, "ciHigh95": 0.5}
        variances = []
        for values in groups.values():
            m_s = sum(values) / len(values)
            variances.append(sum((v - m_s) ** 2 for v in values) / (len(values) * (len(values) - 1)))
        var_sum = sum(variances)
        se = math.sqrt(var_sum) / expected_strata
        df_denom = sum(v ** 2 / (len(values) - 1) for v, values in zip(variances, groups.values()))
        df = var_sum ** 2 / df_denom if df_denom > 0.0 else blocks - expected_strata
        adj_alpha = 0.05 / max(1, int(planned_looks))
        radius = float(student_t.isf(adj_alpha / 2, df)) * se
        low, high = max(-0.5, mean - radius), min(0.5, mean + radius)
        # Non-regression gate: require statistically positive lower bound above margin
        status = ("passed" if low > margin
                  else "below-margin" if high <= margin else "insufficient-precision")
        return {"status": status, "blockCount": blocks, "meanDelta": mean, "ciLow95": low, "ciHigh95": high, "se": se}
    squared_weights = sum(1.0 / len(values) for values in groups.values()) / expected_strata ** 2
    radius = math.sqrt(math.log(40 * planned_looks) * squared_weights / 2)
    low, high = max(-.5, mean - radius), min(.5, mean + radius)
    status = "passed" if low > margin else "below-margin" if high <= margin else "insufficient-precision"
    return {"status": status, "blockCount": blocks, "meanDelta": mean, "ciLow95": low, "ciHigh95": high}


def promotion_screen_status(result, margin, *, allow_uncertain=False):
    if result["status"] != "insufficient-precision" or result["meanDelta"] is None:
        return result["status"]
    mean, se = result["meanDelta"], result.get("se")
    if allow_uncertain:
        if se is not None and mean < margin - se:
            return "large-estimated-regression"
        return "screened-nonreject"
    if mean >= margin:
        return "screened-nonreject"
    return result["status"]


def screen_promotion(dll, game_dir, out_dir, current_rnet, next_rnet, seed, blocks, every, margin,
                     method="hoeffding", *, allow_uncertain=False, cuda=None):
    if blocks == 0:
        return {"status": "unconditional-pass", "note": "promotion_blocks=0"}
    every = min(every or blocks, blocks)
    # paired_t requires >= 2 paired blocks per stratum (56 blocks for 28 clan strata); avoid a doomed Look 1 + 2x Bonferroni penalty.
    if method in ("paired_t", "sprt") and every < 56:
        every = min(blocks, 56)
    planned_looks = math.ceil(blocks / every)
    groups = defaultdict(list)
    looks = []
    for first in range(0, blocks, every):
        size = min(every, blocks - first)
        directory = os.path.join(out_dir, f"look-{first}-{size}")
        config = directory + ".json"
        os.makedirs(out_dir, exist_ok=True)
        study = {"experiment": "ppo-promotion", "outDir": directory,
                 "arms": {"A": {"pilot": "bare", "rnetPath": current_rnet},
                          "B": {"pilot": "bare", "rnetPath": next_rnet}},
                 "schedule": {"seed": seed, "blocks": size, "firstBlock": first, "workers": 32 if cuda else 16},
                 "report": {"practicalMargin": abs(margin)}}
        if cuda:
            study["cuda"] = cuda
        with open(config, "w", encoding="utf-8") as f:
            json.dump(study, f)
        process = run_cmd(["dotnet", dll, "--omega-challenge-study", config], cwd=game_dir, check=False)
        if process.returncode not in (0, 2):
            raise RuntimeError(f"Candidate evaluation failed with exit code {process.returncode}")
        with open(os.path.join(directory, "analysis.json"), encoding="utf-8") as f:
            evidence = json.load(f)
        panel = evidence["duel"]["blocks"]
        if (evidence["summary"]["status"] == "invalid-run" or
                [block["index"] for block in panel] != list(range(first, first + size))):
            raise RuntimeError("Promotion evidence contains invalid or missing four-game blocks")
        for block in panel:
            winners = block["winners"]
            if len(winners) != 4 or any(w not in (0, 1, -2) for w in winners):
                raise RuntimeError("Promotion evidence contains an incomplete match block")
            groups[block["clanA"], block["clanB"]].append((winners.count(0) + 0.5 * winners.count(-2)) / 4 - 0.5)
        looks.append(promotion_interval(groups, evidence["expectedStrata"], margin, planned_looks, method=method))
        if looks[-1]["status"] != "insufficient-precision":
            break
    method_label = {"hoeffding": "stratum-weighted-hoeffding-bonferroni",
                    "paired_t": "stratum-paired-empirical-variance",
                    "sprt": "stratum-paired-empirical-variance"}.get(method, method)
    result = looks[-1].copy()
    if method == "hoeffding" or "se" in result:
        result["status"] = promotion_screen_status(result, margin, allow_uncertain=allow_uncertain)
    return {**result, "looks": looks, "practicalMargin": margin, "maxBlocks": blocks,
            "method": method_label}


@dataclass
class RolloutRequest:
    command: list[str]
    path: str
    opponent_ids: list[str]
    pool_path: str
    slot_opponent_ids: list[str | None]


def check_sprint_rosters(rosters, held_out_cards, held_out_cores):
    """Verify the declared card/core isolation and disjoint deck compositions before collection."""
    training_decks = rosters.get("train", [])
    holdout_decks = rosters.get("holdout", [])
    if len(training_decks) < 2:
        raise ValueError("Sprint roster requires at least two training decks")
    held_cards = set(held_out_cards)
    held_cores = [set(core) for core in held_out_cores]
    if any(len(core) < 2 for core in held_cores):
        raise ValueError("Held-out cores must contain at least two distinct cards")

    def signature(entry):
        deck = entry["deck"]
        cards = defaultdict(int)
        for card in deck["cards"]:
            key = card["card_id"] if "card_id" in card else card["cardId"]
            cards[int(key)] += int(card["count"])
        return str(deck.get("leaderClan", "")), tuple(sorted(cards.items()))

    evaluation = {signature(entry) for entry in holdout_decks}
    for i, entry in enumerate(training_decks):
        key = signature(entry)
        cards = {card for card, _ in key[1]}
        if cards & held_cards or any(core <= cards for core in held_cores):
            raise ValueError(f"Training deck {i + 1} contains a held-out card or core")
        if key in evaluation:
            raise ValueError(f"Training deck {i + 1} also appears in the held-out roster")
    return {"trainingDecks": len(training_decks), "holdoutDecks": len(holdout_decks)}


def main():
    ap = argparse.ArgumentParser(description="Reshadow-Omega V2.1 Clean PPO + Distillation Sprint")
    ap.add_argument("--train-dir", default=os.path.join(REPO_ROOT, "game", ".omega-work", "train-d00fc0e1de1a4af38e28b9c067de47be"))
    ap.add_argument("--init-ckpt", default=None, help="Starting .pt checkpoint (auto-selects a V4 <train-dir>/stage5_gen3.pt)")
    ap.add_argument("--preflight", action="store_true", help="Check sprint inputs and print the plan without starting collection")
    ap.add_argument("--out-dir", default=os.path.join(REPO_ROOT, "game", ".omega-work", "v2-runs", "ppo-sprint-v21"))
    ap.add_argument("--decksearch-dll", help="Use a specific Release assembly for a reproducible run")
    ap.add_argument("--iters", type=int, default=4)
    ap.add_argument("--games-per-iter", type=int, default=256)
    ap.add_argument("--calibration-games", type=int, default=80,
                    help="Fresh self-play games held out from PPO and distillation")
    ap.add_argument("--teacher-games", type=int, default=32)
    ap.add_argument("--actor-backend", choices=("simd", "cuda"), default="simd")
    ap.add_argument("--adaptive-matchups", action="store_true")
    ap.add_argument("--persist-close-pool", action="store_true")
    ap.add_argument("--overlap-rollout", action=argparse.BooleanOptionalAction, default=None,
                    help="Speculatively collect the candidate's next-round rollout during promotion screening; discard if rejected")
    ap.add_argument("--value-target-mode", choices=["terminal", "ema_td"], default="terminal")
    ap.add_argument("--policy-objective", choices=["ppo", "spo"],
                    help="Policy objective override. V4 defaults to SPO and earlier models use PPO.")
    ap.add_argument("--ema-td-lambda", type=float, default=0.8)
    ap.add_argument("--rollback-max-val-kl", type=float, default=None)
    ap.add_argument("--mask-mulligan-heuristics", action="store_true")
    ap.add_argument("--reanalyze-every", type=int, default=0,
                    help="Collect search advice every N PPO rounds (zero disables it)")
    ap.add_argument("--reanalyze-roots", type=int, default=1024)
    ap.add_argument("--reanalyze-simulations", type=int, default=64)
    ap.add_argument("--close-fraction", type=float, default=.35)
    ap.add_argument("--seed", type=int, default=20261200)
    ap.add_argument("--advantage-baseline", choices=["privileged", "public", "monte-carlo"], default="privileged")
    ap.add_argument("--slot-belief-coef", type=float, default=.075)
    ap.add_argument("--promotion-blocks", type=int, default=56)
    ap.add_argument("--promotion-look-every", type=int, default=28,
                    help="Check after this many paired blocks; zero selects a single look")
    ap.add_argument("--promotion-every", type=int, default=8,
                    help="Screen accumulated changes every N rounds and at the final round")
    ap.add_argument("--promotion-margin", type=float, default=-.02,
                    help="Lower confidence bound required for promotion, as a score delta")
    ap.add_argument("--promotion-method", choices=["hoeffding", "paired_t", "sprt"], default="paired_t",
                    help="Promotion gate statistical test (paired_t / sprt for high sample efficiency, or hoeffding)")
    ap.add_argument("--promotion-backend", choices=["simd", "cuda"], default=None,
                    help="Promotion gate backend (defaults to matching --actor-backend)")
    ap.add_argument("--exploiter-every", type=int, default=0,
                    help="Train and register a dedicated Exploiter every N PPO rounds (0 disables)")
    ap.add_argument("--league-specialist", action="append", default=[])
    ap.add_argument("--temperature", type=float, default=1.0)
    ap.add_argument("--lr-scale", type=float, default=1.0)
    ap.add_argument("--ast-consistency-coef", type=float, default=0.0)
    ap.add_argument("--adaptive-entropy", action="store_true")
    ap.add_argument("--compare-gae-baselines", action="store_true")
    ap.add_argument("--magnet-kl", type=float, default=0.08)
    ap.add_argument("--enforce-zero-shot", action="store_true", default=True)
    ap.add_argument("--skip-final-ceremony", action="store_true",
                    help="Skip end-of-sprint distillation, calibration, puzzles, and teacher eval")
    args = ap.parse_args()
    if args.promotion_backend is None:
        args.promotion_backend = args.actor_backend
    args.mask_mulligan_heuristics |= os.environ.get("OMEGA_DISABLE_MULLIGAN_HEURISTIC") == "1"
    if args.mask_mulligan_heuristics:
        os.environ["OMEGA_DISABLE_MULLIGAN_HEURISTIC"] = "1"
    if args.overlap_rollout is None:
        args.overlap_rollout = (args.actor_backend == "cuda" and args.promotion_backend == "simd"
                                and args.promotion_blocks > 0)
    if args.iters < 1 or args.games_per_iter < 1 or args.calibration_games < 8 or args.teacher_games < 1:
        ap.error("Use positive training and teacher game counts, and at least eight calibration games")
    if (not 0 <= args.close_fraction <= 1 or min(args.promotion_blocks, args.promotion_look_every) < 0
            or args.promotion_every < 1 or not -.5 < args.promotion_margin < .5):
        ap.error("Use valid close-state fraction, promotion blocks and practical margin")
    if args.promotion_method in ("paired_t", "sprt") and 0 < args.promotion_blocks < 56:
        ap.error("--promotion-blocks must be 0 or at least 56 for paired_t/sprt; use hoeffding for a smaller panel")
    if (args.reanalyze_every < 0 or not 1 <= args.reanalyze_roots <= 2048
            or not 4 <= args.reanalyze_simulations <= 256
            or (args.reanalyze_every and args.close_fraction <= 0)):
        ap.error("Use valid reanalysis budgets and a positive close-state fraction")

    if not math.isfinite(args.temperature) or args.temperature < 1e-3:
        ap.error("--temperature must be finite and at least 0.001")
    if not math.isfinite(args.lr_scale) or args.lr_scale <= 0:
        ap.error("--lr-scale must be finite and positive")
    for name in ("ast_consistency_coef", "slot_belief_coef", "magnet_kl"):
        value = getattr(args, name)
        if not math.isfinite(value) or value < 0:
            ap.error(f"--{name.replace('_', '-')} must be finite and nonnegative")
    if not 0.0 <= args.ema_td_lambda <= 1.0:
        ap.error("--ema-td-lambda must be in [0, 1]")
    if args.rollback_max_val_kl is not None and (
        not math.isfinite(args.rollback_max_val_kl) or args.rollback_max_val_kl <= 0
    ):
        ap.error("--rollback-max-val-kl must be finite and positive")
    if args.exploiter_every < 0:
        ap.error("--exploiter-every must be nonnegative")

    py_exe = sys.executable
    os.environ.setdefault("OMEGA_PYTHON", py_exe)
    game_dir = os.path.join(REPO_ROOT, "game")
    dll_path = os.path.abspath(args.decksearch_dll) if args.decksearch_dll else os.path.join(
        REPO_ROOT, "tools", "decksearch", "bin", "Release", "net10.0", "DeckSearch.dll")
    if not args.decksearch_dll and not os.path.isfile(dll_path):
        dll_path = os.path.join(game_dir, "tools", "decksearch", "bin", "Release", "net10.0", "DeckSearch.dll")
    train_dir = os.path.abspath(args.train_dir)
    out_dir = os.path.abspath(args.out_dir)

    ast_path = os.path.join(train_dir, "sv2_01_ast_bank.json")
    if not os.path.isfile(ast_path):
        ast_path = os.path.join(train_dir, "ast-bank.json")
    rosters_path = os.path.join(train_dir, "rosters.json")
    stage5_pt = os.path.abspath(args.init_ckpt) if args.init_ckpt else os.path.join(train_dir, "stage5_gen3.pt")
    for req_p in (dll_path, ast_path, rosters_path, stage5_pt, *args.league_specialist):
        if not os.path.isfile(req_p):
            raise FileNotFoundError(f"Required sprint input missing: {req_p}")
    d_model, n_heads, n_layers, arch_version = infer_model_config_from_checkpoint(stage5_pt)
    with open(rosters_path, "r", encoding="utf-8") as rf:
        rosters_obj = json.load(rf)
    held_out_card_ids = [int(x) for x in rosters_obj.get("heldOutCardIds", [])]
    held_out_cores = rosters_obj.get("heldOutCoreCombinations", [])

    semantics = {}
    use_checkpoint_semantics(semantics, stage5_pt)
    if args.init_ckpt is None and not semantics.get("omegaV4"):
        ap.error("Default checkpoint is pre-V4. Select a V4 --init-ckpt, or pass the old checkpoint explicitly for a legacy run")
    cuda_actor = args.actor_backend == "cuda" or args.promotion_backend == "cuda"
    actor_python = os.environ["OMEGA_PYTHON"]
    if cuda_actor:
        if not torch.cuda.is_available():
            ap.error("CUDA collection or promotion requires the sprint's Python to have CUDA-enabled PyTorch")
        if os.path.realpath(actor_python) != os.path.realpath(py_exe):
            if not os.path.isfile(actor_python):
                ap.error("OMEGA_PYTHON must point to an existing Python executable")
            probe = subprocess.run([actor_python, "-c", "import torch; raise SystemExit(not torch.cuda.is_available())"],
                                   capture_output=True, timeout=30)
            if probe.returncode:
                ap.error("OMEGA_PYTHON does not provide working CUDA PyTorch for the collector")

    with open(ast_path, encoding="utf-8") as f:
        ast_bank = json.load(f)
    held_out_indices = resolve_held_out_card_indices(ast_bank, held_out_card_ids)
    for core in held_out_cores:
        resolve_held_out_card_indices(ast_bank, core)
    roster_check = check_sprint_rosters(rosters_obj, held_out_card_ids, held_out_cores)
    reserved_outputs = ("sprint-inputs.json", "sprint-v21-summary.json", "iter0.pt", "iter0.rnet", "close-prefix-pool.json")
    if any(os.path.exists(os.path.join(out_dir, name)) for name in reserved_outputs):
        ap.error("--out-dir contains an earlier sprint; choose a new output directory")
    inputs = {
        "checkpoint": stage5_pt, "checkpointSha256": sha256_file(stage5_pt),
        "astBank": ast_path, "astBankSha256": sha256_file(ast_path),
        "rosters": rosters_path, "rostersSha256": sha256_file(rosters_path),
        "decksearchSha256": sha256_file(dll_path),
        "shape": [d_model, n_heads, n_layers], "archVersion": arch_version,
        "omegaV4": bool(semantics.get("omegaV4")),
        "sv2RuleFeatures": bool(semantics.get("sv2RuleFeatures")),
        "clanDeckContext": bool(semantics.get("clanDeckContext")),
        "heldOutCards": len(held_out_indices), "heldOutCores": len(held_out_cores),
        **roster_check,
        "actorBackend": args.actor_backend, "actorPython": actor_python,
        "learnerDevice": "cuda" if torch.cuda.is_available() else "cpu",
        "policyObjective": args.policy_objective or ("spo" if semantics.get("omegaV4") else "ppo"),
        "temperature": args.temperature, "promotionBlocks": args.promotion_blocks,
        "promotionEvery": args.promotion_every,
    }
    if args.preflight:
        print(json.dumps(inputs, ensure_ascii=False, indent=2))
        return
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "sprint-inputs.json"), "x", encoding="utf-8") as f:
        json.dump(inputs, f, ensure_ascii=False, indent=2)
    summary = {
        "schema": "omega-v2.1-ppo-sprint",
        "trainDir": train_dir,
        "rostersPath": rosters_path,
        "heldOutCardIds": held_out_card_ids,
        "enforceZeroShot": bool(args.enforce_zero_shot),
        "inputs": inputs,
        "iterations": [],
        "gates": {},
    }

    print("\n========== [Step 0] Export initial behavior policy ==========", flush=True)
    iter0_pt = os.path.join(out_dir, "iter0.pt")
    iter0_rnet = os.path.join(out_dir, "iter0.rnet")
    def promotion_cuda(incumbent_pt, candidate_pt):
        if args.promotion_backend == "cuda":
            return {"astBank": ast_path, "checkpointA": incumbent_pt, "checkpointB": candidate_pt,
                    "zeroShotIndices": held_out_indices}
        return None

    export = [py_exe, os.path.join(SCRIPT_DIR, "omega_core.py"), "--mode", "adapt", "--ast-bank", ast_path,
              "--ckpt", stage5_pt, "--out-ckpt", iter0_pt, "--rnet", iter0_rnet]
    if held_out_indices:
        export.extend(["--zero-shot-indices", *map(str, held_out_indices)])
    run_cmd(export)

    league = PfspLeague(power=2.0, min_prob_floor=0.05, max_historical=16)
    league.register("iter0", iter0_rnet, role="sentinel", step=0)
    for index, path in enumerate(args.league_specialist):
        league.register(f"specialist-{index}", os.path.abspath(path), role="specialist")

    snapshot_pts = []
    all_otrajs = []
    pending_snapshots = []
    pending_otrajs = []
    cur_pt = iter0_pt
    cur_rnet = iter0_rnet
    accepted_trainer_state = None
    sprint_kl_lr_override = None
    screened_checkpoint = cur_pt, cur_rnet, accepted_trainer_state

    close_pool = os.path.join(out_dir, "close-prefix-pool.json")
    prepared_rollout = None
    exploiter_job = None
    last_exploiter_iter = 0
    reserved_specialist = None

    def finish_exploiter(wait=False):
        nonlocal exploiter_job, reserved_specialist
        if exploiter_job is None:
            return
        process, directory = exploiter_job
        code = process.wait() if wait else process.poll()
        if code is None:
            return
        exploiter_job = None
        if code != 0:
            print(f"[warn] Exploiter exited with code {code} ({directory})", flush=True)
            return
        with open(os.path.join(directory, "exploiter-summary.json"), encoding="utf-8") as result:
            evidence = json.load(result)
        registration = evidence["registration"]
        if registration and registration["registered"]:
            opponent_id = registration["exploiterId"]
            league.register(opponent_id, evidence["finalRnet"], role="specialist", step=it)
            if opponent_id in league.opponents:
                league.record_result(opponent_id, 1.0 - registration["vsMainWinRate"], registration["games"])
                reserved_specialist = opponent_id

    def stop_exploiter():
        if exploiter_job is not None:
            process, _ = exploiter_job
            if process.poll() is None:
                process.kill()
                process.wait()

    atexit.register(stop_exploiter)

    def prepare_rollout(it, learner_pt, learner_rnet, directory, rollout_league=None):
        rollout_league = league if rollout_league is None else rollout_league
        otraj_path = os.path.join(directory, f"iter{it}.otraj")
        opp_ids = []
        slot_opp_ids = [None]
        opp_rnet = "self"
        if it > 1:
            reserved = ("specialist",) if (args.exploiter_every and (it - 1) % args.exploiter_every == 0) or it % 3 == 1 else ()
            sentinel = rollout_league.opponents.get("iter0")
            sentinel_mastered = (
                sentinel is not None
                and sentinel.games >= 16
                and sentinel.win_rate > 0.75
            )
            if it % 3 == 0 and not sentinel_mastered:
                reserved += ("sentinel",)
            sampled = rollout_league.sample_opponents(2, seed=args.seed + it, reserved_roles=reserved, exclude_rnet=learner_rnet)
            if reserved_specialist in rollout_league.opponents:
                reserved_opponent = rollout_league.opponents[reserved_specialist]
                sampled = [reserved_opponent, *(s for s in sampled if s.opponent_id != reserved_specialist)][:2]
            if sampled:
                opp_ids = [s.opponent_id for s in sampled]
                # 264.md §3.2.4 + 265.md P0-1：池内仅 1 个对手时按 2:1 混排 self,self,opp，并保存完整 slot_opp_ids 映射
                self_slots = ["self", "self"] if len(sampled) == 1 else ["self"]
                slot_opp_ids = [None] * len(self_slots) + opp_ids
                opp_rnet = ",".join(self_slots + [s.checkpoint_path for s in sampled])

        cmd_col = [
            "dotnet", dll_path, "--omega-collect-onpolicy",
            learner_rnet, otraj_path, str(args.games_per_iter), str(args.seed + 100 + it * 100),
            str(args.temperature), "0", "96" if args.actor_backend == "cuda" else "16",
            opp_rnet, str(args.close_fraction), rosters_path,
        ]
        if args.actor_backend == "cuda":
            cmd_col.extend(["--cuda", ast_path, learner_pt])
        if args.adaptive_matchups:
            matchup_path = os.path.join(directory, f"iter{it}-matchup-weights.json")
            with open(matchup_path, "w", encoding="utf-8") as f:
                json.dump([
                    {**weight, "opponentSlot": slot}
                    for slot, opponent_id in enumerate(slot_opp_ids)
                    if opponent_id is not None
                    for weight in rollout_league.opponent_conditional_matchup_weights(opponent_id)
                ], f, ensure_ascii=False)
            cmd_col.extend(["--matchup-weights", matchup_path])
        pool_path = os.path.join(directory, "close-prefix-pool.json")
        if args.persist_close_pool or args.reanalyze_every:
            if pool_path != close_pool and os.path.isfile(close_pool):
                shutil.copyfile(close_pool, pool_path)
            cmd_col.extend(["--close-pool", pool_path])
        return RolloutRequest(cmd_col, otraj_path, opp_ids, pool_path, slot_opp_ids)

    def remove_staging(directory):
        target = os.path.realpath(directory)
        root = os.path.realpath(out_dir)
        if os.path.dirname(target) != root or not os.path.basename(target).startswith("candidate-"):
            raise ValueError("Unexpected speculative rollout staging directory")
        shutil.rmtree(target)

    for it in range(1, args.iters + 1):
        print(f"\n========== [PPO Iter {it}/{args.iters}] ==========", flush=True)
        finish_exploiter()
        # 249.md 7.2 修复：异步 Exploiter 完成时不丢弃已采完的投机轨迹，保留 reserved_specialist 供下一轮使用
        reused_rollout = prepared_rollout is not None
        if reused_rollout:
            rollout, res_col = prepared_rollout
            prepared_rollout = None
            if os.path.isfile(rollout.pool_path):
                os.replace(rollout.pool_path, close_pool)
            destination = os.path.join(out_dir, os.path.basename(rollout.path))
            os.replace(rollout.path, destination)
            os.replace(rollout.path + ".matches.json", destination + ".matches.json")
            remove_staging(os.path.dirname(rollout.path))
            rollout = RolloutRequest(rollout.command, destination, rollout.opponent_ids, close_pool, rollout.slot_opponent_ids)
        else:
            rollout = prepare_rollout(it, cur_pt, cur_rnet, out_dir)
            res_col = run_cmd(rollout.command, cwd=game_dir)
        otraj_path, opp_ids = rollout.path, rollout.opponent_ids
        if reserved_specialist in opp_ids:
            reserved_specialist = None

        m_score = re.search(r"mainScore=([0-9.]+)", res_col.stdout)
        m_games = re.search(r"games=(\d+)/(\d+)", res_col.stdout)
        main_score = float(m_score.group(1)) if m_score else 0.5
        valid_games = int(m_games.group(1)) if m_games else 0
        with open(otraj_path + ".matches.json", encoding="utf-8") as f:
            matches = json.load(f)
        if (matches["trajectorySha256"].upper() != sha256_file(otraj_path).upper()
                or len(matches["opponents"]) != len(rollout.slot_opponent_ids)):
            raise RuntimeError("Collector match evidence does not match the trajectory and league fixtures")
        league.record_match_panel(matches, rollout.slot_opponent_ids)

        search_advice = None
        if args.reanalyze_every and it % args.reanalyze_every == 0:
            output_advice = os.path.join(out_dir, f"iter{it}-reanalyze.otraj")
            reanalyze_workers = "128" if args.actor_backend == "cuda" else "8"
            command = ["dotnet", dll_path, "--omega-reanalyze", cur_rnet, rosters_path, close_pool,
                       output_advice, str(args.reanalyze_roots), str(args.reanalyze_simulations),
                       str(args.seed + 2300 + it), reanalyze_workers, "--temperature", str(args.temperature)]
            if args.actor_backend == "cuda":
                command.extend(["--cuda", ast_path, cur_pt])
            search = run_cmd(command, cwd=game_dir, check=False)
            if search.returncode == 0:
                search_advice = output_advice
            elif search.returncode != 3:
                raise RuntimeError(f"Reanalysis collection failed with exit code {search.returncode}")

        ppo_dir = os.path.join(out_dir, f"iter{it}_ppo")
        manifest_path = os.path.join(out_dir, f"iter{it}_manifest.json")
        candidate_trainer_state = os.path.join(ppo_dir, "trainer_state.pt")
        with open(manifest_path, "w", encoding="utf-8") as f:
            json.dump({
                "astBank": ast_path,
                "initCheckpoint": cur_pt,
                "behaviorRnet": cur_rnet,
                "trainerStateIn": accepted_trainer_state,
                "trainerStateOut": candidate_trainer_state,
                "klLrScale": sprint_kl_lr_override,
                "trajectories": [otraj_path],
                "reanalyzeTrajectory": search_advice,
                "outDir": ppo_dir,
                "heldOutCardIds": held_out_card_ids,
                "heldOutCoreCombinations": held_out_cores,
                "enforceZeroShotIsolation": bool(args.enforce_zero_shot),
                "enforceRatioGate": True,
                "ratioTol": 1e-4 if args.actor_backend == "cuda" else 1e-2,
                "wideSimdReplay": False,
                "exportEmaRnet": False,
                "dModel": d_model,
                "nHeads": n_heads,
                "nLayers": n_layers,
                "archVersion": arch_version,
                "epochs": 2,
                "batchSize": 128,
                "lrAdam": 1.5e-4 * float(args.lr_scale),
                "lrMuon": 5.25e-4 * float(args.lr_scale),
                "lrWarmupFraction": 0.0,
                "astConsistencyCoef": args.ast_consistency_coef,
                "clipEps": 0.15,
                "policyObjective": args.policy_objective,
                "entropyCoef": 0.006,
                "targetEntropy": 0.25 - 0.15 * (it - 1) / max(1, args.iters - 1) if args.adaptive_entropy else None,
                "magnetKlCoef": float(args.magnet_kl),
                "privCriticCoef": 0.5,
                "auxCoef": 0.2,
                "beliefCoef": 0.25,
                "slotBeliefCoef": args.slot_belief_coef,
                "advantageBaseline": args.advantage_baseline,
                "compareGaeBaselines": bool(args.compare_gae_baselines),
                "validationFraction": 0.125 if args.rollback_max_val_kl is not None else 0.0,
                "emaDecay": 0.997,
                "intraTurnLambda": 1.0,
                "perPhaseAdvantageNorm": True,
                "useLearnabilityWeight": True,
                "valueTargetMode": args.value_target_mode,
                "emaTdLambda": args.ema_td_lambda,
                "rollbackMaxValKl": args.rollback_max_val_kl,
                "maskMulliganHeuristics": args.mask_mulligan_heuristics,
                "useCuda": True,
                "seed": args.seed + 200 + it,
            }, f, indent=2)

        run_cmd([py_exe, os.path.join(SCRIPT_DIR, "train_policy_ppo.py"), "--manifest", manifest_path])
        with open(os.path.join(ppo_dir, "ppo-report.json"), "r", encoding="utf-8") as rf:
            ppo_rep = json.load(rf)

        # 236.md 3.1 修复：推进权重使用 Learner (rawPt) 而非慢速 EMA（避免每轮被 0.997^100 吞掉 60%+ 策略更新）；
        # 跨轮慢速 EMA 留在 trainer_state.pt 中专职担任 R-NaD 磁体锚点
        next_pt, next_rnet = ppo_rep["rawPt"], ppo_rep["rawRnet"]
        rolled_back = bool((ppo_rep.get("atomicRollback") or {}).get("triggered", False))
        should_screen = args.promotion_blocks == 0 or it % args.promotion_every == 0 or it == args.iters
        if rolled_back:
            next_pt, next_rnet = cur_pt, cur_rnet
            # Preserve candidate_trainer_state written by train_policy_ppo.py on rollback:
            # weights/EMA/optimizer are restored to pre-update state while kl_lr_scale is halved.
            if os.path.isfile(candidate_trainer_state):
                accepted_trainer_state = candidate_trainer_state
            else:
                candidate_trainer_state = accepted_trainer_state

        screening = (dll_path, game_dir, os.path.join(out_dir, f"promotion-{it}"),
                     screened_checkpoint[1], next_rnet, args.seed + 700 + it,
                     args.promotion_blocks, args.promotion_look_every, args.promotion_margin,
                     args.promotion_method)
        screen_options = {"allow_uncertain": True, "cuda": promotion_cuda(screened_checkpoint[0], next_pt)}
        speculation = "disabled"
        if rolled_back and (not should_screen or args.promotion_blocks == 0 or cur_rnet == screened_checkpoint[1]):
            promotion = {"status": "skipped-atomic-rollback", "reason": (ppo_rep.get("atomicRollback") or {}).get("reason")}
            speculation = "skipped-atomic-rollback"
        elif not should_screen:
            promotion = {"status": "scheduled-later"}
        elif args.overlap_rollout and args.promotion_blocks and it < args.iters:
            staged_dir = tempfile.mkdtemp(prefix=f"candidate-{it + 1}-", dir=out_dir)
            projected_league = copy.deepcopy(league)
            if next_rnet != screened_checkpoint[1]:
                projected_league.register(f"iter{it}", next_rnet, role="historical", step=it)
            staged = prepare_rollout(it + 1, next_pt, next_rnet, staged_dir, rollout_league=projected_league)
            stdout_path = os.path.join(staged_dir, "collector.stdout.log")
            stderr_path = os.path.join(staged_dir, "collector.stderr.log")
            with open(stdout_path, "wb") as stdout, open(stderr_path, "wb") as stderr:
                proc = subprocess.Popen(staged.command, cwd=game_dir, stdout=stdout, stderr=stderr)
            try:
                promotion = screen_promotion(*screening, **screen_options)
                # 264.md §3.2.4：仅当 status 与 screened 一致（已注册 iter{it}）时保留投机采集，避免 league 记分失配
                if promotion["status"] in ("passed", "screened-nonreject"):
                    proc.wait()
                    with open(stdout_path, encoding="utf-8", errors="replace") as stdout, open(
                        stderr_path, encoding="utf-8", errors="replace"
                    ) as stderr:
                        result = subprocess.CompletedProcess(staged.command, proc.returncode, stdout.read(), stderr.read())
                    if result.returncode == 0:
                        prepared_rollout = (staged, result)
                        speculation = "ready-for-next-round"
                    else:
                        remove_staging(staged_dir)
                        speculation = "collector-failed"
                else:
                    proc.terminate()
                    try:
                        proc.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        proc.wait()
                    remove_staging(staged_dir)
                    speculation = "cancelled-on-rejection"
            except Exception:
                proc.kill()
                proc.wait()
                remove_staging(staged_dir)
                raise
        else:
            promotion = screen_promotion(*screening, **screen_options)
        status = promotion["status"]
        screened = status in ("passed", "unconditional-pass", "screened-nonreject")
        prev_screened_rnet = screened_checkpoint[1]
        if screened or status in ("scheduled-later", "insufficient-precision"):
            cur_pt, cur_rnet = next_pt, next_rnet
            accepted_trainer_state = candidate_trainer_state
        if screened:
            screened_checkpoint = cur_pt, cur_rnet, accepted_trainer_state
            sprint_kl_lr_override = None
            seen_pts = {os.path.normcase(os.path.realpath(p)) for p in snapshot_pts}
            for cand_pt in (*pending_snapshots, next_pt):
                cand_real = os.path.normcase(os.path.realpath(cand_pt))
                if cand_real not in seen_pts:
                    snapshot_pts.append(cand_pt)
                    seen_pts.add(cand_real)
            snapshot_pts = snapshot_pts[-4:]
            seen_tr = {os.path.normcase(os.path.realpath(p)) for p in all_otrajs}
            for cand_tr in (*pending_otrajs, otraj_path):
                cand_real = os.path.normcase(os.path.realpath(cand_tr))
                if cand_real not in seen_tr:
                    all_otrajs.append(cand_tr)
                    seen_tr.add(cand_real)
            all_otrajs = all_otrajs[-3:]
            pending_snapshots.clear()
            pending_otrajs.clear()
            registered_paths = {os.path.normcase(os.path.realpath(op.checkpoint_path)) for op in league.opponents.values()}
            next_real = os.path.normcase(os.path.realpath(next_rnet))
            if next_rnet != prev_screened_rnet and next_real not in registered_paths:
                league.register(f"iter{it}", next_rnet, role="historical", step=it)
        elif status in ("scheduled-later", "insufficient-precision") and not rolled_back:
            # V5 修复：仅缓冲未筛查快照，待晋升门禁通过后再注册进 league，彻底杜绝回滚后退化权重永久污染对手池
            snap_every = max(1, (args.promotion_every or 2) // 2)
            if it % snap_every == 0 and next_rnet != prev_screened_rnet:
                pending_snapshots.append(next_pt)
                pending_otrajs.append(otraj_path)
        elif status in ("below-margin", "large-estimated-regression"):
            cur_pt, cur_rnet, accepted_trainer_state = screened_checkpoint
            if accepted_trainer_state and os.path.isfile(accepted_trainer_state):
                try:
                    import torch as _torch
                    st = _torch.load(accepted_trainer_state, map_location="cpu", weights_only=False)
                    if isinstance(st, dict) and "kl_lr_scale" in st:
                        st["kl_lr_scale"] = max(0.25, float(st["kl_lr_scale"]) * 0.6)
                        st["rolled_back"] = True
                        rb_state_path = os.path.join(out_dir, f"iter{it}_rollback_trainer_state.pt")
                        _torch.save(st, rb_state_path)
                        accepted_trainer_state = rb_state_path
                        # 262.md P1-1 修复：同步更新 screened_checkpoint，确保连续拒绝时 kl_lr_scale 正确累乘 0.6^k
                        screened_checkpoint = (cur_pt, cur_rnet, rb_state_path)
                except Exception:
                    pass
            else:
                sprint_kl_lr_override = max(0.25, float(sprint_kl_lr_override or 1.0) * 0.6)
            pending_snapshots.clear()
            pending_otrajs.clear()
        league.save(os.path.join(out_dir, "pfsp-league.json"))
        # 263.md 7.2 & 266.md P0-6：仅在通过晋升筛查且权重前进后启动 Exploiter，改用间隔计数避免与 promotion_every 模耦合漏触发
        if args.exploiter_every and it < args.iters and (it - last_exploiter_iter) >= args.exploiter_every and exploiter_job is None and screened and cur_rnet != prev_screened_rnet:
            last_exploiter_iter = it
            exp_dir = os.path.join(out_dir, f"exploiter-{it}")
            os.makedirs(exp_dir, exist_ok=True)
            use_gpu_exploiter = args.actor_backend == "cuda"
            exp_actor = "cuda" if use_gpu_exploiter else "simd"
            exp_device = "cuda" if use_gpu_exploiter else "cpu"
            command = [
                py_exe, os.path.join(SCRIPT_DIR, "train_exploiter.py"),
                "--decksearch-dll", dll_path, "--ast-bank", ast_path, "--roster", rosters_path,
                "--target-rnet", cur_rnet, "--init-pt", cur_pt, "--init-rnet", cur_rnet,
                "--out-dir", exp_dir, "--league-path", os.path.join(exp_dir, "pfsp-league.json"),
                "--exploiter-id", f"exploiter_iter{it}_{args.seed + 5000 + it}",
                "--games-per-round", str(max(64, args.games_per_iter // 2)),
                "--actor-backend", exp_actor, "--train-device", exp_device,
                "--workers", str(min(64, max(16, args.games_per_iter // 4))) if use_gpu_exploiter else "8",
                "--seed", str(args.seed + 5000 + it),
            ]
            if args.mask_mulligan_heuristics:
                command.append("--mask-mulligan-heuristics")
            with open(os.path.join(exp_dir, "exploiter.log"), "wb") as log:
                process = subprocess.Popen(command, cwd=game_dir, stdout=log, stderr=subprocess.STDOUT)
            exploiter_job = (process, exp_dir)
            if use_gpu_exploiter:
                # 261.md 5.4 修复：CUDA 模式下在轮间直接用 GPU 跑完 Exploiter（数十秒），杜绝 CPU 跑 Transformer 拖死整轮冲刺
                finish_exploiter(wait=True)

        hist_list = ppo_rep.get("history") or []
        active_hist = [h for h in hist_list if h.get("optimizer_batches", 1) > 0]
        last_h = active_hist[-1] if active_hist else (hist_list[-1] if hist_list else {})
        adv_diag = ppo_rep.get("advantageDiagnostics") or {}
        ev_pub = adv_diag.get("public", {}).get("all", {}).get("explainedVariance")
        ev_priv = adv_diag.get("privileged", {}).get("all", {}).get("explainedVariance")
        telemetry = {
            "entropy": round(float(last_h.get("entropy", 0.0)), 4),
            "approxKl": round(float(last_h.get("approx_kl", 0.0)), 5),
            "clipFrac": round(float(last_h.get("clip_frac", 0.0)), 4),
            "magnetKl": round(float(last_h.get("magnet_kl", 0.0)), 5),
            "lrBraked": int(last_h.get("lr_braked", 0)),
            "evPublic": round(ev_pub, 4) if ev_pub is not None else None,
            "evPrivileged": round(ev_priv, 4) if ev_priv is not None else None,
            "evPrivGain": round(ev_priv - ev_pub, 4) if ev_priv is not None and ev_pub is not None else None,
        }

        inf_stats = matches.get("inference") or {}
        cuda_n = int(inf_stats.get("cudaItems", 0) or 0)
        simd_n = int(inf_stats.get("simdItems", 0) or 0)
        wide_simd_n = int(inf_stats.get("wideActionSimdItems", 0) or 0)
        total_inf = cuda_n + simd_n
        wide_simd_ratio = round(wide_simd_n / total_inf, 6) if total_inf > 0 else 0.0

        summary["iterations"].append({
            "iter": it,
            "opponent": ",".join(["self"] + opp_ids) if opp_ids else "self",
            "validGames": valid_games,
            "actorBackend": matches.get("backend"),
            "actorInference": inf_stats,
            "wideActionSimdRatio": wide_simd_ratio,
            "promotion": promotion,
            "nextRolloutSpeculation": speculation,
            "reusedSpeculativeRollout": reused_rollout,
            "trajectory": otraj_path,
            "telemetry": telemetry,
            "heldOutPolicyDrift": ppo_rep["heldOutPolicyDrift"],
            "atomicRollback": ppo_rep.get("atomicRollback"),
            "valueTurnBuckets": ppo_rep.get("valueTurnBuckets"),
            "advantageDiagnostics": adv_diag,
            "criticWarmup": ppo_rep["criticWarmup"],
            "freshGames": sum(not m["resumed"] and m["winner"] is not None for m in matches["matches"]),
            "resumedGames": sum(m["resumed"] and m["winner"] is not None for m in matches["matches"]),
            "restoredClosePrefixes": matches.get("restoredPrefixes", 0),
            "searchReanalysis": ppo_rep.get("searchReanalysis"),
            "mainScore": main_score,
            "onlineSteps": ppo_rep["onlineSteps"],
            "preRatioCheck": ppo_rep["preRatioCheck"],
            "exposureAudit": ppo_rep["exposureAudit"],
            "finalLoss": last_h.get("loss", 0.0),
            "acceptedTrainerState": accepted_trainer_state,
        })

    finish_exploiter(wait=True)
    league.save(os.path.join(out_dir, "pfsp-league.json"))

    if args.skip_final_ceremony:
        summary["finalCeremonySkipped"] = True
        summary["finalPt"] = cur_pt
        summary["finalRnet"] = cur_rnet
        with open(os.path.join(out_dir, "sprint-summary.json"), "w", encoding="utf-8") as f:
            json.dump(summary, f, indent=2, ensure_ascii=False)
        print(f"\n[sprint] --skip-final-ceremony enabled; final={cur_rnet}", flush=True)
        return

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
        "--batch-size", "128",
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
    if args.mask_mulligan_heuristics:
        dist_cmd.append("--mask-mulligan-heuristics")
    if len(snapshot_pts) < 2:
        dist_pt, dist_rnet = cur_pt, cur_rnet
        summary["distillationSelection"] = {"status": "single-incumbent", "selected": "incumbent", "teachers": len(snapshot_pts)}
    else:
        run_cmd(dist_cmd)
        dist_gate = screen_promotion(
            dll_path, game_dir, os.path.join(out_dir, "distillation-promotion"), cur_rnet, dist_rnet,
            args.seed + 7_000, args.promotion_blocks, args.promotion_look_every, args.promotion_margin,
            method=args.promotion_method, cuda=promotion_cuda(cur_pt, dist_pt))
        if dist_gate["status"] in ("passed", "unconditional-pass", "screened-nonreject"):
            selected = "student"
        else:
            selected = "incumbent"
            dist_pt, dist_rnet = cur_pt, cur_rnet
        summary["distillationSelection"] = {**dist_gate, "selected": selected, "teachers": len(snapshot_pts)}

    final_pt = os.path.join(out_dir, "v21_final_cal.pt")
    final_rnet = os.path.join(out_dir, "v21_final_cal.rnet")
    calibration_traj = os.path.join(out_dir, "final-calibration.otraj")
    cal_cmd = [
        "dotnet", dll_path, "--omega-collect-onpolicy", dist_rnet, calibration_traj,
        str(args.calibration_games), str(args.seed + 100_000), str(args.temperature),
        "0", "96" if args.actor_backend == "cuda" else "16", "self", "0", rosters_path,
    ]
    if args.actor_backend == "cuda":
        cal_cmd.extend(["--cuda", ast_path, dist_pt])
    run_cmd(cal_cmd, cwd=game_dir)
    final_cal = calibrate_checkpoint_file(ast_path, dist_pt, calibration_traj, final_pt, final_rnet,
                                         partition="fit", held_out_card_ids=held_out_card_ids)
    summary["finalCalibrationFit"] = final_cal
    summary["finalCalibrationTrajectorySha256"] = sha256_file(calibration_traj)
    summary["finalPtSha256"] = sha256_file(final_pt)
    summary["finalRnetSha256"] = sha256_file(final_rnet)

    # Independent Disjoint Calibration Diagnosis (cal_test ONLY)
    print("\n========== [Final V2.1 Independent Evaluations (cal_test)] ==========", flush=True)
    diag_cmd = [
        py_exe, os.path.join(SCRIPT_DIR, "diagnose_v2_calibration.py"),
        "--ast-bank", ast_path, "--ckpt", final_pt, "--traj", calibration_traj, "--partition", "test",
    ]
    if held_out_card_ids:
        diag_cmd.extend(["--held-out-card-ids", *map(str, held_out_card_ids)])
    res_cal_diag = run_cmd(diag_cmd)
    summary["finalCalibrationTestDiag"] = json.loads(res_cal_diag.stdout)

    # Tactical Puzzles (5B terminal-outcome-v1: 6 terminal cases)
    res_puz = run_cmd(["dotnet", dll_path, "--puzzle-omega", final_rnet], cwd=game_dir, check=False)
    puzzle_counts = re.search(r"\[Omega Puzzle Result\] (\d+)/(\d+)", res_puz.stdout)
    puzzle_gate = {}
    gate_match = re.search(r"\{[^{}]*\"gate\"[^{}]*\}", res_puz.stdout, re.S)
    if gate_match:
        try:
            puzzle_gate = json.loads(gate_match.group(0))
        except json.JSONDecodeError:
            puzzle_gate = {}
    puzzle_passed = (res_puz.returncode == 0 and bool(puzzle_gate.get("passed"))
                     and puzzle_gate.get("gate") == "5B terminal-outcome-v1")
    summary["gates"]["tacticalPuzzles"] = {
        "passed": puzzle_passed,
        "exitCode": res_puz.returncode,
        "gate": puzzle_gate.get("gate"),
        "terminalPassed": int(puzzle_gate["measured"]) if isinstance(puzzle_gate.get("measured"), (int, float)) else None,
        "terminalTotal": 6,
        "casesPassed": int(puzzle_counts[1]) if puzzle_counts else None,
        "casesTotal": int(puzzle_counts[2]) if puzzle_counts else None,
    }
    summary["puzzleSummary"] = [ln for ln in res_puz.stdout.splitlines() if "PASS" in ln or "FAIL" in ln or "12" in ln or "terminal-outcome-v1" in ln][-16:]

    # Evaluate the selected policy on the teacher panel.
    diag_final = os.path.join(out_dir, "diag-v21-final.json")
    run_cmd(["dotnet", dll_path, "--omega-loss-diagnosis", final_rnet, diag_final,
             str(args.teacher_games), "20261203", "8"], cwd=game_dir)
    with open(diag_final, encoding="utf-8") as f_df:
        summary["teacherDiagV21Final"] = json.load(f_df)

    # Copy base_vocab alongside v21_final_cal.rnet for --omega-baseline compatibility
    src_vocab = os.path.splitext(stage5_pt)[0] + "_base_vocab.json"
    if not os.path.isfile(src_vocab):
        src_vocab = os.path.join(train_dir, "stage5_gen3_base_vocab.json")
    if os.path.isfile(src_vocab):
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
