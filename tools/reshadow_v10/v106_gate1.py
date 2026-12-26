"""Reshadow V10.6 Takeover Ladder Evaluator (T0 / T-1 / T-3) & Complete Gate 1 Auto-Verdict.

Implements Sections 4.2, 4.3, 4.4, and 4.5 of the V10.6 specification:
  1. Evaluates any V10.6 / u800 checkpoint on a pre-built machine-game takeover bank
     (`T0` same-turn lethal realization, `T-1` / `T-3` early takeover terminal win rate)
     keyed strictly by `case_id` so paired comparisons across arms are exact.
  2. Reports exact case counts honestly when a tier has fewer cases than target (never injects
     artificial hands or human OTK fixtures).
  3. Computes the complete Gate 1 primary + secondary verdict + global <=50,000 game budget audit
     using stratified game-level paired bootstrap (Section 4.4) and stop-loss diagnosis (Section 4.5).
"""
from __future__ import annotations

import argparse
from contextlib import nullcontext
import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Dict, List, Optional, Union

_THIS_DIR = Path(__file__).resolve().parent
_REPO_ROOT = _THIS_DIR.parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

import numpy as np
import torch

from tools.reshadow_v10.client import (
    INVALID,
    ONGOING,
    V10Client,
    collate_v10_frames,
    load_model_export,
)
from tools.reshadow_v10.model import V10Model, V10ModelConfig
from tools.reshadow_v10.v106_condition import V106Model
from tools.reshadow_v10.v106_train_ppo import (
    ROACH_DECK,
    RUNE_DECK,
    load_v106_checkpoint,
    paired_bootstrap_ci,
)


class _TakeoverPipeClient(V10Client):
    """Thin V10Client subclass invoking `--v10-v106-takeover BANK TIER LANES`."""

    def __init__(self, dll: Path, bank_json: Path, tier: str, case_indices: List[int], cwd: Path):
        count = len(case_indices)
        matchups = np.array([[0, int(ci), -1] for ci in case_indices], dtype=np.int32)
        self._bank_json = str(bank_json)
        self._tier = tier
        # Override Popen command cleanly via a tiny wrapper using process_args
        self.transport = "pipe"
        self.count = count
        self._arena_dir = self._socket = self._reader = None
        self._process = None
        self._scratch = bytearray(65536)
        self.frames = []
        cmd = ["dotnet", str(Path(dll).resolve(strict=True)), "--v10-v106-takeover", self._bank_json, self._tier, str(count)]
        import os
        self._process = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            cwd=cwd,
            env=os.environ.copy(),
        )
        self._reader = self._process.stdout
        from tools.reshadow_v10.client import HELLO_OPERATING_TELEMETRY, _ints, _read_exact
        ver = bytes(_read_exact(self._reader, 8, self._scratch))
        if ver != HELLO_OPERATING_TELEMETRY:
            self.close(graceful=False)
            raise ValueError(f"Unexpected takeover bridge handshake: {ver!r}")
        self._cached_role = True
        self._has_telemetry = True
        self._has_operating_telemetry = True
        self._has_v106_probes = False
        if _ints(self._reader, 1, self._scratch) != (self.count,):
            self.close(graceful=False)
            raise ValueError("Takeover lane count mismatch")
        self._write(matchups)
        self.frames = self._read_batch()


def evaluate_takeover_tier(
    *,
    dll: Path,
    bank_json: Path,
    tier: str,
    rule_graph,
    learner: V106Model | V10Model,
    frozen_u800: V10Model,
    max_cases: int,
    lanes: int,
    device: torch.device,
    resource_mode: str = "normal",
    use_bf16: bool = True,
    train_seed: Optional[int] = None,
) -> dict:
    bank = json.loads(bank_json.read_text(encoding="utf-8"))
    tier_key = {"t0": "PrefixLenT0", "t1": "PrefixLenT1", "t3": "PrefixLenT3"}[tier]
    elig = [c for c in bank["Cases"] if int(c[tier_key]) >= 0]
    available = len(elig)
    n_run = min(available, max_cases)
    insufficient = available < max_cases
    if n_run == 0:
        return {
            "tier": tier,
            "available_cases": 0,
            "requested_cases": max_cases,
            "insufficient_samples": True,
            "valid_games": 0,
            "invalid_games": 0,
            "win_rate": float("nan"),
            "records": [],
        }

    learner.eval()
    frozen_u800.eval()
    is_v106 = isinstance(learner, V106Model)
    rule_count = int(rule_graph.rule_to_node.numel())
    amp_ctx = (
        torch.autocast(device_type="cuda", dtype=torch.bfloat16)
        if (use_bf16 and device.type == "cuda")
        else nullcontext()
    )
    shuf_rng = torch.Generator(device=device).manual_seed(777777 + hash(tier) % 10000)

    records: List[Optional[dict]] = [None] * n_run
    wins = losses = draws = invalids = 0
    t0 = time.perf_counter()

    for offset in range(0, n_run, lanes):
        n_cur = min(lanes, n_run - offset)
        idxs = list(range(offset, offset + n_cur))
        done = [False] * n_cur
        with _TakeoverPipeClient(dll, bank_json, tier, idxs, cwd=_REPO_ROOT) as client:
            while not all(done):
                frames = client.frames
                acts = np.zeros(n_cur, dtype=np.int32)
                act_l = [i for i in range(n_cur) if not done[i] and frames[i]["deck"] == ROACH_DECK]
                act_o = [i for i in range(n_cur) if not done[i] and frames[i]["deck"] == RUNE_DECK]
                with torch.inference_mode(), amp_ctx:
                    if act_l:
                        b_l = collate_v10_frames([frames[i] for i in act_l], device=device, rule_count=rule_count)
                        if is_v106:
                            out_l = learner(
                                rule_graph, b_l, use_rule_cache=True,
                                resource_mode=resource_mode,
                                shuffle_rng=shuf_rng if resource_mode == "shuffle" else None,
                            )
                        else:
                            out_l = learner(rule_graph, b_l, use_rule_cache=True)
                        picks = out_l["logits"].argmax(dim=-1).cpu().numpy()
                        for k, li in enumerate(act_l):
                            acts[li] = int(picks[k])
                    if act_o:
                        b_o = collate_v10_frames([frames[i] for i in act_o], device=device, rule_count=rule_count)
                        out_o = frozen_u800(rule_graph, b_o, use_rule_cache=True)
                        picks_o = out_o["logits"].argmax(dim=-1).cpu().numpy()
                        for k, li in enumerate(act_o):
                            acts[li] = int(picks_o[k])

                nxt = client.step(acts)
                for i in range(n_cur):
                    if done[i]:
                        continue
                    outcome = nxt[i]["outcome"]
                    if outcome == ONGOING:
                        continue
                    done[i] = True
                    c = elig[offset + i]
                    rs = int(c["RoachSeat"])
                    if outcome == INVALID:
                        invalids += 1
                        score = -1.0
                    elif outcome == -1:
                        draws += 1
                        score = 0.5
                    elif outcome == rs:
                        wins += 1
                        score = 1.0
                    else:
                        losses += 1
                        score = 0.0
                    records[offset + i] = {
                        "key": f"case{c['CaseId']}:{c['OrigSeed']}:{rs}:{c['FirstPlayer']}",
                        "case_id": int(c["CaseId"]),
                        "seed": int(c["OrigSeed"]),
                        "roach_seat": rs,
                        "first": int(c["FirstPlayer"]),
                        "train_seed": train_seed,
                        "outcome": int(outcome),
                        "score": score,
                    }

    valid_g = wins + losses + draws
    return {
        "tier": tier,
        "resource_mode": resource_mode,
        "available_cases": available,
        "requested_cases": max_cases,
        "evaluated_cases": n_run,
        "insufficient_samples": insufficient,
        "valid_games": valid_g,
        "invalid_games": invalids,
        "wins": wins,
        "losses": losses,
        "draws": draws,
        "win_rate": (wins + 0.5 * draws) / max(1, valid_g),
        "elapsed_sec": time.perf_counter() - t0,
        "records": records,
    }


def compute_gate1_verdict(
    *,
    u800_eval: Union[dict, List[dict]],
    control_evals: List[dict],
    a_evals: List[dict],
    ab_evals: List[dict],
    shuffle_evals: List[dict],
    train_episode_totals: Dict[str, int],
    global_budget_cap: int = 50000,
    min_valid_coverage: float = 0.95,
    takeover_control: Optional[Dict[str, List[dict]]] = None,
    takeover_a: Optional[Dict[str, List[dict]]] = None,
    takeover_ab: Optional[Dict[str, List[dict]]] = None,
    takeover_shuffle: Optional[Dict[str, List[dict]]] = None,
    adapter_off_evals: Optional[List[dict]] = None,
) -> dict:
    """Computes complete Section 4.4 Gate 1 PASS/FAIL verdict + Section 4.5 stop-loss diagnosis.

    P1-1 fixed: Aligns all arms strictly by explicit `train_seed` dictionary (never positional `zip`).
    P1-2 fixed: Uses opening-clustered paired bootstrap + mandatory valid-pair coverage gate (`>= 95%`).
    P1-3 fixed: Reports complete Takeover Ladder (T0/T-1/T-3) metrics and secondary diagnostics alongside budget.
    """
    def _index_by_seed(arm_name: str, evals: List[dict]) -> Dict[int, dict]:
        by_s: Dict[int, dict] = {}
        for ev in evals:
            ts = ev.get("train_seed")
            if ts is None:
                raise ValueError(f"P1-1 GUARD: Arm `{arm_name}` eval missing explicit `train_seed`!")
            ts_i = int(ts)
            if ts_i in by_s:
                raise ValueError(f"P1-1 GUARD: Duplicate `train_seed={ts_i}` in arm `{arm_name}`!")
            by_s[ts_i] = ev
        return by_s

    ctrl_map = _index_by_seed("control", control_evals)
    a_map = _index_by_seed("a", a_evals)
    ab_map = _index_by_seed("ab", ab_evals)
    shuf_map = _index_by_seed("shuffle", shuffle_evals)

    seeds = sorted(ab_map.keys())
    for name, mp in (("control", ctrl_map), ("a", a_map), ("shuffle", shuf_map)):
        if sorted(mp.keys()) != seeds:
            raise ValueError(f"P1-1 GUARD: Seed set mismatch for arm `{name}`: {sorted(mp.keys())} != {seeds}")

    def _flatten(mp: Dict[int, dict]) -> List[dict]:
        out = []
        for ts in seeds:
            for r in mp[ts]["records"]:
                rr = dict(r)
                rr["train_seed"] = ts
                out.append(rr)
        return out

    rec_ctrl = _flatten(ctrl_map)
    rec_a = _flatten(a_map)
    rec_ab = _flatten(ab_map)
    rec_shuf = _flatten(shuf_map)

    # Align u800 baseline(s): supports either single shared u800_eval or per-eval_seed list
    u800_list = u800_eval if isinstance(u800_eval, list) else [u800_eval]
    u800_by_eval_seed = {int(e.get("eval_seed", -1)): e for e in u800_list}
    rec_u800 = []
    for ts in seeds:
        es = int(ab_map[ts].get("eval_seed", -1))
        u_ev = u800_by_eval_seed.get(es, u800_list[0])
        for r in u_ev["records"]:
            rr = dict(r)
            rr["train_seed"] = ts
            rec_u800.append(rr)

    ci_ab_vs_a = paired_bootstrap_ci(rec_ab, rec_a)
    ci_ab_vs_ctrl = paired_bootstrap_ci(rec_ab, rec_ctrl)
    ci_ab_vs_u800 = paired_bootstrap_ci(rec_ab, rec_u800)
    ci_ab_vs_shuf = paired_bootstrap_ci(rec_ab, rec_shuf)
    ci_a_vs_ctrl = paired_bootstrap_ci(rec_a, rec_ctrl)
    ci_a_vs_u800 = paired_bootstrap_ci(rec_a, rec_u800)

    # Per-seed checks strictly aligned by `train_seed` dictionary (immune to file order!)
    per_seed_diffs = []
    for ts in seeds:
        r_ab_s = [{**r, "train_seed": ts} for r in ab_map[ts]["records"]]
        r_a_s = [{**r, "train_seed": ts} for r in a_map[ts]["records"]]
        r_ctrl_s = [{**r, "train_seed": ts} for r in ctrl_map[ts]["records"]]
        c_ab_a = paired_bootstrap_ci(r_ab_s, r_a_s)
        c_a_ctrl = paired_bootstrap_ci(r_a_s, r_ctrl_s)
        per_seed_diffs.append({
            "train_seed": ts,
            "ab_minus_a": c_ab_a["mean_diff"],
            "ab_vs_a_ci": c_ab_a,
            "a_minus_ctrl": c_a_ctrl["mean_diff"],
            "a_vs_ctrl_ci": c_a_ctrl,
        })

    both_seeds_positive = len(per_seed_diffs) >= 2 and all(s["ab_minus_a"] > 0.0 for s in per_seed_diffs)
    min_cov_observed = min(
        ci_ab_vs_a["valid_pair_coverage"],
        ci_ab_vs_ctrl["valid_pair_coverage"],
        ci_ab_vs_u800["valid_pair_coverage"],
        ci_ab_vs_shuf["valid_pair_coverage"],
    )
    valid_coverage_ok = bool(min_cov_observed >= min_valid_coverage)

    # Summarize arm metrics & secondary behavior diagnostics
    def _arm_summary(evals: List[dict]) -> dict:
        vg = sum(int(e.get("valid_games", 0)) for e in evals)
        ig = sum(int(e.get("invalid_games", 0)) for e in evals)
        wins = sum(int(e.get("wins", 0)) for e in evals)
        draws = sum(int(e.get("draws", 0)) for e in evals)
        z_opp = sum(float(e.get("zero_opportunities_per_game", 0.0)) * int(e.get("valid_games", 0)) for e in evals)
        z_held = sum(float(e.get("zero_held_per_game", 0.0)) * int(e.get("valid_games", 0)) for e in evals)
        z_ge2 = sum(float(e.get("zero_played_after_ge2_per_game", 0.0)) * int(e.get("valid_games", 0)) for e in evals)
        return {
            "valid_games": vg,
            "invalid_games": ig,
            "win_rate": (wins + 0.5 * draws) / max(1, vg),
            "zero_opportunities_per_game": z_opp / max(1, vg),
            "zero_held_per_game": z_held / max(1, vg),
            "zero_played_after_ge2_per_game": z_ge2 / max(1, vg),
            "zHold": z_held / max(1e-9, z_opp),
            "mean_abs_delta_logit": float(np.mean([float(e.get("mean_abs_delta_logit", 0.0)) for e in evals])) if evals else 0.0,
            "shuffle_cov": float(np.mean([float(e.get("shuffle_cov", 0.0)) for e in evals])) if evals else 0.0,
        }

    # Summarize Takeover Ladder (T0 / T-1 / T-3) results across arms
    takeover_summary: Dict[str, dict] = {}
    all_takeover_dicts = {
        "control": takeover_control,
        "a": takeover_a,
        "ab": takeover_ab,
        "shuffle": takeover_shuffle,
    }
    takeover_games_total = 0
    for arm_k, td in all_takeover_dicts.items():
        if not td:
            continue
        takeover_summary[arm_k] = {}
        for tier_k, tier_list in sorted(td.items()):
            ev_cases = sum(int(e.get("evaluated_cases", 0)) for e in tier_list)
            vg = sum(int(e.get("valid_games", 0)) for e in tier_list)
            ig = sum(int(e.get("invalid_games", 0)) for e in tier_list)
            wins = sum(int(e.get("wins", 0)) for e in tier_list)
            draws = sum(int(e.get("draws", 0)) for e in tier_list)
            takeover_games_total += ev_cases
            takeover_summary[arm_k][tier_k] = {
                "evaluated_cases": ev_cases,
                "valid_games": vg,
                "invalid_games": ig,
                "win_rate": (wins + 0.5 * draws) / max(1, vg),
                "insufficient_samples": any(bool(e.get("insufficient_samples", False)) for e in tier_list),
            }

    # Global episode budget audit (train valid + train invalid + all eval + adapter_off + takeover)
    eval_games_total = (
        sum(int(e["games"]) for e in u800_list)
        + sum(int(e["games"]) for e in control_evals + a_evals + ab_evals + shuffle_evals)
        + sum(int(e["games"]) for e in (adapter_off_evals or []))
    )
    train_games_total = sum(int(v) for v in train_episode_totals.values())
    global_games_total = train_games_total + eval_games_total + takeover_games_total
    within_budget = global_games_total <= global_budget_cap

    primary_gates = {
        "ab_vs_a_ge_3pp": bool(ci_ab_vs_a["mean_diff"] >= 0.03),
        "ab_vs_control_ge_3pp": bool(ci_ab_vs_ctrl["mean_diff"] >= 0.03),
        "ab_vs_u800_positive": bool(ci_ab_vs_u800["mean_diff"] > 0.0),
        "ab_vs_a_ci_low_gt_0": bool(ci_ab_vs_a["ci_low"] > 0.0),
        "both_seeds_positive": bool(both_seeds_positive),
        "valid_pair_coverage_ge_95pct": valid_coverage_ok,
        "within_global_budget_50k": bool(within_budget),
    }
    gate1_pass = all(primary_gates.values())

    # Section 4.5 stop-loss diagnosis
    if gate1_pass:
        if ci_ab_vs_shuf["mean_diff"] < 0.01:
            diagnosis = "CAPACITY_CONFOUND_WARNING: A+B beat A/Control, but Shuffle also improved similarly; credit not yet isolated to condition predictions."
        else:
            diagnosis = "GATE1_PASS: Condition resource supervision + ResourceAdapter achieved significant paired gain over Control, A, u800, and Shuffle."
    elif not valid_coverage_ok:
        diagnosis = f"INVALID_EVAL_COVERAGE: Minimum paired valid coverage {min_cov_observed*100:.1f}% < {min_valid_coverage*100:.1f}%."
    elif ci_ab_vs_a["ci_high"] < 0.03:
        if ci_a_vs_ctrl["ci_low"] > 0.0:
            diagnosis = "STOP_KEEP_A: Aux ConditionLoss (A) improved over Control, but explicit ResourceAdapter (A+B) ruled out >=+3pp gain."
        else:
            diagnosis = "STOP_RULED_OUT: Upper 95% CI bound of A+B - A is below +3pp target within budget."
    else:
        diagnosis = "STOP_INSUFFICIENT_EVIDENCE: Did not pass Gate 1 within budget; stop without extending training."

    return {
        "gate1_pass": gate1_pass,
        "diagnosis": diagnosis,
        "primary_gates": primary_gates,
        "arm_summaries": {
            "u800": _arm_summary(u800_list),
            "control": _arm_summary(control_evals),
            "a": _arm_summary(a_evals),
            "ab": _arm_summary(ab_evals),
            "shuffle": _arm_summary(shuffle_evals),
            **({"adapter_off": _arm_summary(adapter_off_evals)} if adapter_off_evals else {}),
        },
        "paired_comparisons": {
            "ab_vs_a": ci_ab_vs_a,
            "ab_vs_control": ci_ab_vs_ctrl,
            "ab_vs_u800": ci_ab_vs_u800,
            "ab_vs_shuffle": ci_ab_vs_shuf,
            "a_vs_control": ci_a_vs_ctrl,
            "a_vs_u800": ci_a_vs_u800,
        },
        "per_seed_breakdown": per_seed_diffs,
        "takeover_ladder": takeover_summary,
        "training_protocol_notes": {
            "condition_loss_mix": "0.5 * online_cond_loss + 0.5 * offline_replay_cond_loss (offline replay sample count = 25% of online minibatch)",
        },
        "budget_audit": {
            "train_episodes_incl_invalid": train_games_total,
            "full_eval_games": eval_games_total,
            "takeover_eval_games": takeover_games_total,
            "global_total_games": global_games_total,
            "global_budget_cap": global_budget_cap,
            "within_budget": within_budget,
        },
    }


def run_gate1_self_test() -> None:
    """Verifies Gate 1 primary gates, seed-order invariance (P1-1), opening-cluster bootstrap & coverage (P1-2), and budget cap (P1-3)."""
    def _mk_ev(seed_id: int, scores: List[float], eval_base: int = 90000001) -> dict:
        recs = [
            {"key": f"{eval_base + i}:{i % 2}:{(i // 2) % 2}", "seed": eval_base + i, "roach_seat": i % 2, "first": (i // 2) % 2, "score": s}
            for i, s in enumerate(scores)
        ]
        vg = sum(1 for s in scores if s >= 0.0)
        return {"train_seed": seed_id, "eval_seed": eval_base, "games": len(scores), "valid_games": vg, "invalid_games": len(scores) - vg, "wins": sum(1 for s in scores if s == 1.0), "draws": 0, "records": recs}

    u800 = _mk_ev(0, [0.0] * 170 + [1.0] * 30)
    ctrl_0, ctrl_1 = _mk_ev(1, [0.0] * 165 + [1.0] * 35), _mk_ev(2, [0.0] * 165 + [1.0] * 35)
    a_0, a_1 = _mk_ev(1, [0.0] * 160 + [1.0] * 40), _mk_ev(2, [0.0] * 160 + [1.0] * 40)
    ab_0, ab_1 = _mk_ev(1, [0.0] * 140 + [1.0] * 60), _mk_ev(2, [0.0] * 140 + [1.0] * 60)
    shuf_0, shuf_1 = _mk_ev(1, [0.0] * 158 + [1.0] * 42), _mk_ev(2, [0.0] * 158 + [1.0] * 42)

    v_pass = compute_gate1_verdict(
        u800_eval=u800,
        control_evals=[ctrl_0, ctrl_1],
        a_evals=[a_0, a_1],
        ab_evals=[ab_0, ab_1],
        shuffle_evals=[shuf_0, shuf_1],
        train_episode_totals={"control": 9216, "a": 9216, "ab": 9216},
        global_budget_cap=50000,
    )
    assert v_pass["gate1_pass"], f"Expected Gate 1 PASS, got: {v_pass}"

    # P1-1 regression test: swapping a_evals file order must NOT flip FAIL -> PASS!
    a_bad0 = _mk_ev(1, [0.0] * 100 + [1.0] * 100)  # A beats AB on seed 1 (-10pp)
    a_bad1 = _mk_ev(2, [0.0] * 180 + [1.0] * 20)   # AB beats A on seed 2 (+40pp)
    ab_bad0 = _mk_ev(1, [0.0] * 120 + [1.0] * 80)
    ab_bad1 = _mk_ev(2, [0.0] * 100 + [1.0] * 100)
    v_ord1 = compute_gate1_verdict(u800_eval=u800, control_evals=[ctrl_0, ctrl_1], a_evals=[a_bad0, a_bad1], ab_evals=[ab_bad0, ab_bad1], shuffle_evals=[shuf_0, shuf_1], train_episode_totals={"control": 1000})
    v_ord2 = compute_gate1_verdict(u800_eval=u800, control_evals=[ctrl_0, ctrl_1], a_evals=[a_bad1, a_bad0], ab_evals=[ab_bad0, ab_bad1], shuffle_evals=[shuf_0, shuf_1], train_episode_totals={"control": 1000})
    assert not v_ord1["gate1_pass"] and not v_ord2["gate1_pass"], "P1-1 FAIL: Seed order swapped verdict!"
    assert abs(v_ord1["paired_comparisons"]["ab_vs_a"]["mean_diff"] - v_ord2["paired_comparisons"]["ab_vs_a"]["mean_diff"]) < 1e-12

    # P1-2 regression test 1: duplicating identical opening keys across 2 seeds must NOT shrink CI!
    s1_a = [{**r, "train_seed": 1} for r in _mk_ev(1, [0.0] * 97 + [1.0] * 3)["records"]]
    s1_b = [{**r, "train_seed": 1} for r in _mk_ev(1, [0.0] * 100)["records"]]
    ci_one = paired_bootstrap_ci(s1_a, s1_b, seed=42)
    s2_a = s1_a + [{**r, "train_seed": 2} for r in _mk_ev(2, [0.0] * 97 + [1.0] * 3)["records"]]
    s2_b = s1_b + [{**r, "train_seed": 2} for r in _mk_ev(2, [0.0] * 100)["records"]]
    ci_dup = paired_bootstrap_ci(s2_a, s2_b, seed=42)
    assert abs(ci_one["ci_low"] - ci_dup["ci_low"]) < 1e-12 and abs(ci_one["ci_high"] - ci_dup["ci_high"]) < 1e-12, (
        f"P1-2 FAIL: Duplicated openings shrunk CI! one={ci_one} dup={ci_dup}"
    )

    # P1-2 regression test 2: 99/100 invalid games must FAIL valid_pair_coverage gate!
    inv_a0, inv_a1 = _mk_ev(1, [-1.0] * 99 + [0.0]), _mk_ev(2, [-1.0] * 99 + [0.0])
    inv_ab0, inv_ab1 = _mk_ev(1, [-1.0] * 99 + [1.0]), _mk_ev(2, [-1.0] * 99 + [1.0])
    inv_u = _mk_ev(0, [-1.0] * 99 + [0.0])
    v_inv = compute_gate1_verdict(u800_eval=inv_u, control_evals=[inv_a0, inv_a1], a_evals=[inv_a0, inv_a1], ab_evals=[inv_ab0, inv_ab1], shuffle_evals=[inv_a0, inv_a1], train_episode_totals={"control": 1000})
    assert not v_inv["gate1_pass"] and not v_inv["primary_gates"]["valid_pair_coverage_ge_95pct"], "P1-2 FAIL: 99% invalid passed!"

    # P1-3 budget cap rejection
    v_over = compute_gate1_verdict(
        u800_eval=u800,
        control_evals=[ctrl_0, ctrl_1],
        a_evals=[a_0, a_1],
        ab_evals=[ab_0, ab_1],
        shuffle_evals=[shuf_0, shuf_1],
        train_episode_totals={"control": 20000, "a": 20000, "ab": 20000},
        global_budget_cap=50000,
    )
    assert not v_over["gate1_pass"] and not v_over["primary_gates"]["within_global_budget_50k"]
    print("[Gate1-SelfTest PASS] Primary gates, P1-1 seed-keyed alignment, P1-2 opening-cluster CI & coverage, and P1-3 budget cap verified")


def main() -> None:
    p = argparse.ArgumentParser(description="V10.6 Takeover Ladder Evaluator & Gate 1 Auto-Verdict")
    p.add_argument("--self-test", action="store_true")
    p.add_argument("--eval-takeover", action="store_true")
    p.add_argument("--bank-json", type=Path)
    p.add_argument("--tier", choices=("t0", "t1", "t3"), default="t0")
    p.add_argument("--ckpt", default="u800")
    p.add_argument("--mode", choices=("normal", "off", "zero", "shuffle"), default="normal")
    p.add_argument("--max-cases", type=int, default=128)
    p.add_argument("--lanes", type=int, default=16)
    p.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
    p.add_argument("--out-json", type=Path)
    p.add_argument("--dll", type=Path, default=_REPO_ROOT / "tools" / "decksearch" / "bin" / "Release" / "net10.0" / "DeckSearch.dll")
    p.add_argument("--u800-ckpt", type=Path, default=_REPO_ROOT / "artifacts" / "v10_all14_u800_final.pt")
    args = p.parse_args()

    if args.self_test:
        run_gate1_self_test()
        return

    if args.eval_takeover:
        assert args.bank_json and args.bank_json.exists(), f"Missing takeover bank: {args.bank_json}"
        device = torch.device(args.device)
        rule_graph = load_model_export(args.dll, device=device, cwd=_REPO_ROOT)
        ck = torch.load(str(args.u800_ckpt), map_location=device, weights_only=False)
        frozen_u800 = V10Model(V10ModelConfig(**ck["cfg"])).to(device)
        frozen_u800.load_state_dict(ck["model"], strict=True)
        learner = frozen_u800 if args.ckpt == "u800" else load_v106_checkpoint(Path(args.ckpt), device)[0]
        res = evaluate_takeover_tier(
            dll=args.dll,
            bank_json=args.bank_json,
            tier=args.tier,
            rule_graph=rule_graph,
            learner=learner,
            frozen_u800=frozen_u800,
            max_cases=args.max_cases,
            lanes=args.lanes,
            device=device,
            resource_mode=args.mode,
        )
        if args.out_json:
            args.out_json.parent.mkdir(parents=True, exist_ok=True)
            args.out_json.write_text(json.dumps(res, indent=2), encoding="utf-8")
        print(json.dumps({k: v for k, v in res.items() if k != "records"}, indent=2))


if __name__ == "__main__":
    main()
