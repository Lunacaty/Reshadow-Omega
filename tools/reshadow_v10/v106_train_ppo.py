"""Reshadow V10.6 Single-Sided Frozen-Opponent Zero-Search PPO Trainer & Key-Paired Evaluator.

Strictly implements Sections 2, 4, and 5 of the V10.6 Condition Probe Ablation specification
plus all P1 audit fixes:
  - P1-1: Per-game key-aligned evaluation keyed strictly by (seed, roach_seat, first),
          disjoint train/eval seed namespaces, raw per-game JSON persistence, and
          stratified game-level paired bootstrap 95% CI.
  - P1-2: Consumes V106Model public-only cond_valid masking and corrected Shuffle bucketing.
  - P1-3: Fail-fast guards requiring verified Phase 0 shared WDL + Step 0 all_pass bundle
          and a true fixed offline probe replay pool (never rolling online deque).
  - Exact atomic-boundary GAE derived from engine `fresh` transition flag (handles incremental
    Choice / Fuse final confirmations cleanly).
  - Hard global episode cap counting BOTH valid and invalid episodes so budget never overruns.
"""
from __future__ import annotations

import argparse
from contextlib import nullcontext
from dataclasses import dataclass
import json
import math
import random
import sys
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple

_THIS_DIR = Path(__file__).resolve().parent
_REPO_ROOT = _THIS_DIR.parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

import numpy as np
import torch
import torch.nn.functional as F

from tools.reshadow_v10.client import (
    INVALID,
    ONGOING,
    V106_PROBE_DIM,
    V10Client,
    collate_v10_frames,
    load_model_export,
    resolve_transport,
)
from tools.reshadow_v10.model import V10Model, V10ModelConfig
from tools.reshadow_v10.v106_condition import (
    V106_CHECKPOINT_FORMAT,
    V106Model,
    compute_condition_loss,
)

ROACH_DECK = 8
RUNE_DECK = 4

# Disjoint canonical seed namespaces (P1-1: train and eval NEVER share seeds)
DEFAULT_TRAIN_SEED = 20261223
DEFAULT_PHASE0_SEED = 50000001
DEFAULT_TAKEOVER_SEED = 70000001
DEFAULT_EVAL_SEED = 90000001


def make_fixed_matchups(lanes: int, base_seed: int) -> np.ndarray:
    rows = np.empty((lanes, 3), dtype=np.int32)
    for i in range(lanes):
        first = i % 2
        if (i // 2) % 2 == 0:
            d0, d1 = ROACH_DECK, RUNE_DECK
        else:
            d0, d1 = RUNE_DECK, ROACH_DECK
        cell = (d0 * 14 + d1) * 2 + first
        seed = (base_seed + i * 104729) & 0x7FFFFFFF
        if seed == 0:
            seed = 1
        rows[i] = (cell, seed, -1)
    return rows


def make_eval_schedule(games: int, eval_seed: int) -> List[dict]:
    """Deterministic paired evaluation schedule with unique (seed, roach_seat, first) keys."""
    schedule = []
    for idx in range(games):
        first = idx % 2
        if (idx // 2) % 2 == 0:
            d0, d1, roach_seat = ROACH_DECK, RUNE_DECK, 0
        else:
            d0, d1, roach_seat = RUNE_DECK, ROACH_DECK, 1
        cell = (d0 * 14 + d1) * 2 + first
        seed = (eval_seed + idx * 104729) & 0x7FFFFFFF
        if seed == 0:
            seed = 1
        schedule.append(
            {
                "index": idx,
                "key": f"{seed}:{roach_seat}:{first}",
                "seed": int(seed),
                "cell": int(cell),
                "d0": int(d0),
                "d1": int(d1),
                "roach_seat": int(roach_seat),
                "first": int(first),
            }
        )
    return schedule


@dataclass
class LearnerStep:
    frame: dict
    action: int
    old_logp: float
    old_value: float
    is_atomic_boundary: bool = True
    adv: float = 0.0
    outcome_cls: int = 1  # 0=loss, 1=draw, 2=win


def compute_single_sided_gae(
    steps: List[LearnerStep],
    outcome_cls: int,
    gamma: float = 1.0,
    lam: float = 0.98,
) -> List[LearnerStep]:
    """Single-sided GAE over learner's own decisions using exact engine atomic boundaries."""
    terminal_r = -1.0 if outcome_cls == 0 else (1.0 if outcome_cls == 2 else 0.0)
    gae = 0.0
    nxt_v = 0.0
    for idx in range(len(steps) - 1, -1, -1):
        tr = steps[idx]
        tr.outcome_cls = outcome_cls
        if idx == len(steps) - 1:
            delta = terminal_r - tr.old_value
            gae = delta
        else:
            step_g = gamma if tr.is_atomic_boundary else 1.0
            step_l = lam if tr.is_atomic_boundary else 1.0
            delta = step_g * nxt_v - tr.old_value
            gae = delta + step_g * step_l * gae
        tr.adv = float(gae)
        nxt_v = tr.old_value
    return steps


def _module_param_groups(model: V106Model, phase: int, *, use_cond: bool, use_adapter: bool) -> List[dict]:
    """Exact Section 2.2 per-module LR schedule for Phase 1 vs Phase 2."""
    rule_params = list(model.rule_encoder.parameters()) + list(model.interpreter.parameters())
    rule_ids = {id(p) for p in rule_params}
    policy_params = list(model.policy_head.parameters())
    policy_ids = {id(p) for p in policy_params}
    wdl_params = list(model.wdl_value_head.parameters())
    wdl_ids = {id(p) for p in wdl_params}
    cond_params = list(model.condition_head.parameters())
    cond_ids = {id(p) for p in cond_params}
    adapter_params = list(model.resource_adapter.parameters())
    adapter_ids = {id(p) for p in adapter_params}
    legacy_v_ids = {id(p) for p in model.value_head.parameters()}

    excluded = rule_ids | policy_ids | wdl_ids | cond_ids | adapter_ids | legacy_v_ids
    transformer_params = [p for p in model.parameters() if id(p) not in excluded]

    for p in model.value_head.parameters():
        p.requires_grad_(False)

    if phase == 1:
        for p in rule_params + transformer_params:
            p.requires_grad_(False)
        for p in policy_params + wdl_params:
            p.requires_grad_(True)
        for p in cond_params:
            p.requires_grad_(use_cond)
        for p in adapter_params:
            p.requires_grad_(use_adapter)
        groups = [
            {"name": "policy", "params": policy_params, "lr": 2e-5},
            {"name": "wdl", "params": wdl_params, "lr": 2e-4},
        ]
        if use_cond:
            groups.append({"name": "condition", "params": cond_params, "lr": 1e-4})
        if use_adapter:
            groups.append({"name": "adapter", "params": adapter_params, "lr": 3e-4})
        return groups

    for p in rule_params + transformer_params + policy_params + wdl_params:
        p.requires_grad_(True)
    for p in cond_params:
        p.requires_grad_(use_cond)
    for p in adapter_params:
        p.requires_grad_(use_adapter)
    groups = [
        {"name": "rule", "params": rule_params, "lr": 5e-6},
        {"name": "transformer", "params": transformer_params, "lr": 1e-5},
        {"name": "policy", "params": policy_params, "lr": 2e-5},
        {"name": "wdl", "params": wdl_params, "lr": 1e-4},
    ]
    if use_cond:
        groups.append({"name": "condition", "params": cond_params, "lr": 5e-5})
    if use_adapter:
        groups.append({"name": "adapter", "params": adapter_params, "lr": 1e-4})
    return groups


def _pack_probe_targets(
    frames: List[dict],
    max_e: int,
    device: torch.device,
) -> Tuple[torch.Tensor, torch.Tensor, bool]:
    B = len(frames)
    target = np.zeros((B, max_e, V106_PROBE_DIM), dtype=np.float32)
    valid = np.zeros((B, max_e, V106_PROBE_DIM), dtype=bool)
    any_valid = False
    for bi, f in enumerate(frames):
        probe = f.get("v106_probe")
        is_root = (not f["observation"]["is_choice_prompt"]) and (len(f.get("prefix", ())) == 0)
        if probe is None or not is_root or probe["hand_count"] == 0:
            continue
        rows = probe["hand_rows"]
        nt = probe["norm_target"]
        vm = probe["valid"]
        for hi, r in enumerate(rows):
            if 0 <= r < max_e:
                target[bi, r] = nt[hi]
                valid[bi, r] = vm[hi]
                if vm[hi].any():
                    any_valid = True
    return torch.from_numpy(target).to(device), torch.from_numpy(valid).to(device), any_valid


def save_v106_checkpoint(path: Path, model: V106Model, meta: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    torch.save(
        {
            "format": V106_CHECKPOINT_FORMAT,
            "cfg": model.cfg.__dict__,
            "v106_cfg": {
                "value_hidden_dim": model.value_hidden_dim,
                "value_queries": model.value_queries,
                "aux_dim": model.aux_dim,
                "adapter_scale": model.adapter_scale,
                "use_resource_adapter": model.use_resource_adapter,
            },
            "model": model.state_dict(),
            "meta": meta,
        },
        path,
    )


def load_v106_checkpoint(path: Path, device: torch.device) -> Tuple[V106Model, dict]:
    ck = torch.load(str(path), map_location=device, weights_only=False)
    cfg = V10ModelConfig(**ck["cfg"])
    vc = ck.get("v106_cfg", {})
    model = V106Model(
        cfg,
        value_hidden_dim=int(vc.get("value_hidden_dim", 512)),
        value_queries=int(vc.get("value_queries", 4)),
        aux_dim=int(vc.get("aux_dim", 3)),
        use_token_type_emb=False,
        adapter_scale=float(vc.get("adapter_scale", 1.5)),
        use_resource_adapter=bool(vc.get("use_resource_adapter", True)),
    ).to(device)
    model.load_state_dict(ck["model"], strict=True)
    return model, ck


def evaluate_against_frozen_u800(
    *,
    dll: Path,
    rule_graph,
    learner: V106Model | V10Model,
    frozen_u800: V10Model,
    games: int,
    lanes: int,
    eval_seed: int,
    device: torch.device,
    resource_mode: str = "normal",
    transport: str = "auto",
    use_bf16: bool = True,
    train_seed: Optional[int] = None,
) -> dict:
    """P1-1 fixed: deterministic key-paired evaluation strictly indexed by (seed, roach_seat, first)."""
    if train_seed is not None and int(train_seed) == int(eval_seed):
        raise ValueError(f"Train seed and eval seed must be strictly disjoint (both {eval_seed})")

    learner.eval()
    frozen_u800.eval()
    is_v106 = isinstance(learner, V106Model)
    rule_count = int(rule_graph.rule_to_node.numel())
    amp_ctx = (
        torch.autocast(device_type="cuda", dtype=torch.bfloat16)
        if (use_bf16 and device.type == "cuda")
        else nullcontext()
    )

    schedule = make_eval_schedule(games, eval_seed)
    records: List[Optional[dict]] = [None] * games

    total_wins = total_losses = total_draws = total_invalids = 0
    z_opp_sum = z_held_sum = z_ge2_sum = 0
    delta_abs_sum = 0.0
    delta_count = 0
    shuf_cov_sum = 0.0
    shuf_calls = 0
    shuf_rng = torch.Generator(device=device).manual_seed(eval_seed + 4242)

    t0 = time.perf_counter()
    for offset in range(0, games, lanes):
        chunk = schedule[offset : offset + lanes]
        n_cur = len(chunk)
        matchups = np.array([[c["cell"], c["seed"], -1] for c in chunk], dtype=np.int32)
        done_lane = [False] * n_cur

        with V10Client(
            dll,
            count=n_cur,
            matchups=matchups,
            cwd=_REPO_ROOT,
            transport=resolve_transport(transport),
            fixed_decks=True,
            emit_v106_probes=False,
        ) as client:
            while not all(done_lane):
                frames = client.frames
                acts = np.zeros(n_cur, dtype=np.int32)
                active_l = [i for i in range(n_cur) if not done_lane[i] and frames[i]["deck"] == ROACH_DECK]
                active_o = [i for i in range(n_cur) if not done_lane[i] and frames[i]["deck"] == RUNE_DECK]

                with torch.inference_mode(), amp_ctx:
                    if active_l:
                        b_l = collate_v10_frames([frames[i] for i in active_l], device=device, rule_count=rule_count)
                        if is_v106:
                            out_l = learner(
                                rule_graph,
                                b_l,
                                use_rule_cache=True,
                                resource_mode=resource_mode,
                                shuffle_rng=shuf_rng if resource_mode == "shuffle" else None,
                            )
                            cm = out_l["consume_mask"]
                            if cm.any():
                                delta_abs_sum += float(out_l["delta_logit"][cm].abs().sum().item())
                                delta_count += int(cm.sum().item())
                            if resource_mode == "shuffle":
                                shuf_cov_sum += float(out_l["shuffle_cov"].item())
                                shuf_calls += 1
                        else:
                            out_l = learner(rule_graph, b_l, use_rule_cache=True)
                        picks = out_l["logits"].argmax(dim=-1).cpu().numpy()
                        for k, li in enumerate(active_l):
                            acts[li] = int(picks[k])

                    if active_o:
                        b_o = collate_v10_frames([frames[i] for i in active_o], device=device, rule_count=rule_count)
                        out_o = frozen_u800(rule_graph, b_o, use_rule_cache=True)
                        picks_o = out_o["logits"].argmax(dim=-1).cpu().numpy()
                        for k, li in enumerate(active_o):
                            acts[li] = int(picks_o[k])

                next_frames = client.step(acts)
                for i in range(n_cur):
                    if done_lane[i]:
                        continue
                    outcome = next_frames[i]["outcome"]
                    if outcome == ONGOING:
                        continue
                    done_lane[i] = True
                    spec_c = chunk[i]
                    rec = {
                        "key": spec_c["key"],
                        "seed": spec_c["seed"],
                        "roach_seat": spec_c["roach_seat"],
                        "first": spec_c["first"],
                        "d0": spec_c["d0"],
                        "d1": spec_c["d1"],
                        "outcome": int(outcome),
                    }
                    if outcome == INVALID:
                        total_invalids += 1
                        rec.update({"score": -1.0, "z_opp": 0, "z_held": 0, "z_ge2": 0})
                    else:
                        op_tel = next_frames[i]["operating_telemetry"]
                        d0, d1, fp = int(op_tel[0]), int(op_tel[1]), int(op_tel[2])
                        assert d0 == spec_c["d0"] and d1 == spec_c["d1"] and fp == spec_c["first"], (
                            f"Eval matchup mismatch at {spec_c['key']}: got ({d0},{d1},{fp})"
                        )
                        r_seat = spec_c["roach_seat"]
                        off = 3 + r_seat * 8
                        zo, zh, zg = int(op_tel[off + 0]), int(op_tel[off + 1]), int(op_tel[off + 2])
                        z_opp_sum += zo
                        z_held_sum += zh
                        z_ge2_sum += zg
                        if outcome == -1:
                            total_draws += 1
                            score = 0.5
                        elif outcome == r_seat:
                            total_wins += 1
                            score = 1.0
                        else:
                            total_losses += 1
                            score = 0.0
                        rec.update({"score": score, "z_opp": zo, "z_held": zh, "z_ge2": zg})
                    # Store strictly by canonical schedule index, NEVER completion order!
                    records[spec_c["index"]] = rec

    assert all(r is not None for r in records), "Incomplete evaluation schedule!"
    valid_g = total_wins + total_losses + total_draws
    wr = (total_wins + 0.5 * total_draws) / max(1, valid_g)
    return {
        "resource_mode": resource_mode,
        "eval_seed": int(eval_seed),
        "train_seed": int(train_seed) if train_seed is not None else None,
        "games": games,
        "valid_games": valid_g,
        "invalid_games": total_invalids,
        "wins": total_wins,
        "losses": total_losses,
        "draws": total_draws,
        "win_rate": wr,
        "zero_opportunities_per_game": z_opp_sum / max(1, valid_g),
        "zero_held_per_game": z_held_sum / max(1, valid_g),
        "zero_played_after_ge2_per_game": z_ge2_sum / max(1, valid_g),
        "zHold": z_held_sum / max(1, z_opp_sum),
        "mean_abs_delta_logit": delta_abs_sum / max(1, delta_count),
        "shuffle_cov": shuf_cov_sum / max(1, shuf_calls),
        "elapsed_sec": time.perf_counter() - t0,
        "records": records,
    }


def paired_bootstrap_ci(
    records_a: List[dict],
    records_b: List[dict],
    *,
    n_boot: int = 10000,
    seed: int = 20261223,
    stratify_keys: Tuple[str, ...] = ("train_seed", "roach_seat", "first"),
) -> dict:
    """P1-1 & P1-2 fixed: Key-matched, opening-clustered, stratified game-level paired bootstrap 95% CI for mean(A - B).

    - Matches every record strictly by `(train_seed, key)` where `key = (seed, roach_seat, first)`,
      completely immune to completion-order permutations or seed-file ordering.
    - Clusters all observations sharing the same opening `key` across seeds so identical openings
      reused across training seeds are ALWAYS resampled jointly (prevents fake CI narrowing),
      while disjoint openings across seeds remain independent stratified clusters.
    - Reports `valid_pair_coverage = n_pairs / total_pairs` so high-invalid runs cannot pass.
    """
    def _rec_id(r: dict) -> Tuple:
        base_k = str(r["key"])
        ts = r.get("train_seed")
        return (ts, base_k)

    map_a = {_rec_id(r): r for r in records_a}
    map_b = {_rec_id(r): r for r in records_b}
    if len(map_a) != len(records_a) or len(map_b) != len(records_b):
        raise ValueError("Duplicate (train_seed, game_key) entries detected in paired bootstrap input!")
    common_keys = sorted(set(map_a.keys()) & set(map_b.keys()))
    if len(common_keys) != len(map_a) or len(common_keys) != len(map_b):
        raise ValueError(f"Mismatched eval key sets: |A|={len(map_a)}, |B|={len(map_b)}, |A∩B|={len(common_keys)}")

    total_pairs = len(common_keys)
    # Cluster by unique opening key `base_k` so shared openings across seeds are resampled together
    clusters: Dict[str, dict] = {}
    all_diffs: List[float] = []
    for k in common_keys:
        ra, rb = map_a[k], map_b[k]
        sa, sb = float(ra["score"]), float(rb["score"])
        if sa < 0.0 or sb < 0.0:
            continue
        diff = sa - sb
        all_diffs.append(diff)
        base_k = str(ra["key"])
        cl = clusters.get(base_k)
        if cl is None:
            cl = {
                "diffs": [],
                "train_seeds": set(),
                "roach_seat": ra.get("roach_seat"),
                "first": ra.get("first"),
            }
            clusters[base_k] = cl
        cl["diffs"].append(diff)
        cl["train_seeds"].add(ra.get("train_seed"))

    n_pairs = len(all_diffs)
    n_clusters = len(clusters)
    coverage = n_pairs / max(1, total_pairs)
    if n_pairs == 0 or n_clusters == 0:
        return {
            "n_pairs": 0,
            "total_pairs": int(total_pairs),
            "n_clusters": 0,
            "n_strata": 0,
            "valid_pair_coverage": float(coverage),
            "mean_diff": 0.0,
            "ci_low": 0.0,
            "ci_high": 0.0,
        }

    # Build strata over opening clusters (preserving stratification on train_seed set, seat, first)
    strata: Dict[Tuple, List[Tuple[float, int]]] = {}
    for cl in clusters.values():
        st_parts = []
        for sk in stratify_keys:
            if sk == "train_seed":
                st_parts.append(tuple(sorted(cl["train_seeds"], key=lambda x: (x is None, str(x)))))
            else:
                st_parts.append(cl.get(sk))
        st_key = tuple(st_parts)
        strata.setdefault(st_key, []).append((float(sum(cl["diffs"])), len(cl["diffs"])))

    rng = np.random.default_rng(seed)
    boot_sums = np.zeros(n_boot, dtype=np.float64)
    boot_cnts = np.zeros(n_boot, dtype=np.float64)
    for items in strata.values():
        s_arr = np.asarray([x[0] for x in items], dtype=np.float64)
        c_arr = np.asarray([x[1] for x in items], dtype=np.float64)
        idx = rng.integers(0, len(items), size=(n_boot, len(items)))
        boot_sums += s_arr[idx].sum(axis=1)
        boot_cnts += c_arr[idx].sum(axis=1)
    boot_means = boot_sums / np.maximum(1.0, boot_cnts)
    return {
        "n_pairs": int(n_pairs),
        "total_pairs": int(total_pairs),
        "n_clusters": int(n_clusters),
        "n_strata": int(len(strata)),
        "valid_pair_coverage": float(coverage),
        "mean_diff": float(np.mean(all_diffs)),
        "ci_low": float(np.percentile(boot_means, 2.5)),
        "ci_high": float(np.percentile(boot_means, 97.5)),
    }


def _load_verified_phase0_and_pool(args: argparse.Namespace, learner: V106Model, device: torch.device, use_cond: bool) -> List[dict]:
    """P1-3 strict fail-fast guards: refuses silent launch with unverified/missing Phase 0 or offline pool."""
    if args.allow_unverified_smoke_test:
        print("[WARN] --allow-unverified-smoke-test enabled: skipping strict Phase 0 guards (TEST ONLY)", flush=True)
        return []

    p0_path = Path(args.init_phase0_ckpt)
    if not p0_path.exists():
        raise RuntimeError(
            f"P1-3 GUARD: Missing shared Phase 0 bundle `{p0_path}`. Run v106_phase0_wdl.py first!"
        )
    p0 = torch.load(str(p0_path), map_location=device, weights_only=False)
    if not p0.get("step0_all_pass", False):
        raise RuntimeError("P1-3 GUARD: Phase 0 bundle does not certify `step0_all_pass == True`!")
    if "wdl_value_head" not in p0:
        raise RuntimeError("P1-3 GUARD: Phase 0 bundle missing shared `wdl_value_head` weights!")
    learner.wdl_value_head.load_state_dict(p0["wdl_value_head"], strict=True)
    print(f"[Phase0-Guard PASS] Loaded verified shared WDL head from {p0_path}", flush=True)

    offline_pool: List[dict] = []
    if use_cond:
        if "condition_head" not in p0:
            raise RuntimeError("P1-3 GUARD: Phase 0 bundle missing Step 0 `condition_head` weights!")
        learner.condition_head.load_state_dict(p0["condition_head"], strict=True)
        print(f"[Phase0-Guard PASS] Loaded verified Step 0 ConditionHead from {p0_path}", flush=True)

        pool_path = Path(args.offline_probe_pool)
        if not pool_path.exists():
            raise RuntimeError(
                f"P1-3 GUARD: Missing fixed offline probe replay pool `{pool_path}`. Run v106_phase0_wdl.py first!"
            )
        pool_obj = torch.load(str(pool_path), map_location="cpu", weights_only=False)
        offline_pool = list(pool_obj.get("frames", []))
        for rf in offline_pool:
            obs = rf["observation"]
            obs.setdefault("action_rule", np.empty(0, dtype=np.int32))
            obs.setdefault("product_rule", np.empty(0, dtype=np.int32))
        if len(offline_pool) < 100:
            raise RuntimeError(f"P1-3 GUARD: Offline probe replay pool too small ({len(offline_pool)} < 100 frames)!")
        print(f"[Phase0-Guard PASS] Loaded fixed offline probe pool: {len(offline_pool)} frames from {pool_path}", flush=True)

    return offline_pool


def train_v106_arm(args: argparse.Namespace) -> None:
    if args.max_total_episodes <= 0:
        args.max_total_episodes = args.total_games + max(64, int(math.ceil(args.total_games * 0.05)))
    if args.eval_seed == args.seed:
        raise ValueError(f"P1-1 GUARD: Train seed ({args.seed}) must differ from eval seed ({args.eval_seed})!")

    torch.manual_seed(args.seed)
    np.random.seed(args.seed)
    random.seed(args.seed)

    device = torch.device(args.device)
    dll = Path(args.dll)
    rule_graph = load_model_export(dll, device=device, cwd=_REPO_ROOT)
    rule_count = int(rule_graph.rule_to_node.numel())

    ck_u800 = torch.load(str(args.u800_ckpt), map_location=device, weights_only=False)
    frozen_u800 = V10Model(V10ModelConfig(**ck_u800["cfg"])).to(device)
    frozen_u800.load_state_dict(ck_u800["model"], strict=True)
    frozen_u800.eval()
    for p in frozen_u800.parameters():
        p.requires_grad_(False)

    use_cond = args.arm in ("a", "ab")
    use_adapter = args.arm == "ab"
    res_mode = "normal" if use_adapter else "off"

    learner, _ = V106Model.from_v10_checkpoint(
        args.u800_ckpt,
        device=device,
        value_hidden_dim=512,
        value_queries=4,
        aux_dim=3,
        adapter_scale=args.adapter_scale,
        use_resource_adapter=use_adapter,
    )
    offline_pool = _load_verified_phase0_and_pool(args, learner, device, use_cond)

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    metrics_path = out_dir / "metrics.jsonl"

    phase = 1
    opt = torch.optim.AdamW(
        _module_param_groups(learner, phase=1, use_cond=use_cond, use_adapter=use_adapter),
        weight_decay=1e-4,
    )
    amp_ctx = (
        torch.autocast(device_type="cuda", dtype=torch.bfloat16)
        if (args.bf16 and device.type == "cuda")
        else nullcontext()
    )

    eff_lanes = max(1, min(int(args.lanes), int(args.max_total_episodes)))
    matchups = make_fixed_matchups(eff_lanes, args.seed)
    lane_bufs: List[List[LearnerStep]] = [[] for _ in range(eff_lanes)]
    # Tracks whether the previous step on lane `i` was a learner decision awaiting next-frame `fresh` boundary
    lane_prev_learner_step: List[Optional[LearnerStep]] = [None] * eff_lanes

    total_valid_games = 0
    total_invalid_games = 0
    update_idx = 0
    t_start = time.perf_counter()

    def budget_exhausted() -> bool:
        return (total_valid_games >= args.total_games) or (
            (total_valid_games + total_invalid_games) >= args.max_total_episodes
        )

    with V10Client(
        dll,
        count=eff_lanes,
        matchups=matchups,
        cwd=_REPO_ROOT,
        transport=resolve_transport(args.transport),
        fixed_decks=True,
        emit_v106_probes=use_cond,
    ) as client:
        while not budget_exhausted():
            if phase == 1 and total_valid_games >= args.phase1_games:
                phase = 2
                opt = torch.optim.AdamW(
                    _module_param_groups(learner, phase=2, use_cond=use_cond, use_adapter=use_adapter),
                    weight_decay=1e-4,
                )
                print(f"[Phase 2] Unfroze backbone at valid_games={total_valid_games}", flush=True)

            rollout_steps: List[LearnerStep] = []
            upd_games = upd_wins = upd_draws = upd_invalid = 0
            upd_z_opp = upd_z_held = upd_z_ge2 = 0
            learner.eval()

            while upd_games < args.games_per_update and not budget_exhausted():
                frames = client.frames
                acts = np.zeros(eff_lanes, dtype=np.int32)
                idx_l = [i for i in range(eff_lanes) if frames[i]["deck"] == ROACH_DECK]
                idx_o = [i for i in range(eff_lanes) if frames[i]["deck"] == RUNE_DECK]

                # Mark previous learner step's exact atomic boundary whenever we return to a fresh state
                for i in range(eff_lanes):
                    prev_st = lane_prev_learner_step[i]
                    if prev_st is not None:
                        # If next frame is a fresh engine state (or switched to opponent), previous learner step committed!
                        prev_st.is_atomic_boundary = bool(frames[i].get("fresh", True)) or (frames[i]["deck"] != ROACH_DECK)
                        lane_prev_learner_step[i] = None

                with torch.inference_mode(), amp_ctx:
                    if idx_l:
                        b_l = collate_v10_frames([frames[i] for i in idx_l], device=device, rule_count=rule_count)
                        out_l = learner(rule_graph, b_l, use_rule_cache=True, resource_mode=res_mode)
                        probs = F.softmax(out_l["logits"], dim=-1)
                        sampled = torch.multinomial(probs, 1).squeeze(-1)
                        logp_sel = out_l["option_log_probs"].gather(1, sampled.unsqueeze(1)).squeeze(1)
                        vals_l = out_l["value"]
                        for k, li in enumerate(idx_l):
                            a_pick = int(sampled[k].item())
                            acts[li] = a_pick
                            f = frames[li]
                            if len(f["options"]) > 1:
                                st_obj = LearnerStep(
                                    frame=f,
                                    action=a_pick,
                                    old_logp=float(logp_sel[k].item()),
                                    old_value=float(vals_l[k].item()),
                                    is_atomic_boundary=True,  # updated on next frame via `fresh`
                                )
                                lane_bufs[li].append(st_obj)
                                lane_prev_learner_step[li] = st_obj

                    if idx_o:
                        b_o = collate_v10_frames([frames[i] for i in idx_o], device=device, rule_count=rule_count)
                        out_o = frozen_u800(rule_graph, b_o, use_rule_cache=True)
                        picks_o = out_o["logits"].argmax(dim=-1).cpu().numpy()
                        for k, li in enumerate(idx_o):
                            acts[li] = int(picks_o[k])

                next_frames = client.step(acts)
                for i in range(eff_lanes):
                    outcome = next_frames[i]["outcome"]
                    if outcome == ONGOING:
                        continue
                    if lane_prev_learner_step[i] is not None:
                        lane_prev_learner_step[i].is_atomic_boundary = True
                        lane_prev_learner_step[i] = None
                    buf = lane_bufs[i]
                    lane_bufs[i] = []
                    if outcome == INVALID:
                        upd_invalid += 1
                        total_invalid_games += 1
                        continue
                    op_tel = next_frames[i]["operating_telemetry"]
                    d0, d1 = int(op_tel[0]), int(op_tel[1])
                    assert {d0, d1} == {ROACH_DECK, RUNE_DECK}, f"Fixed-deck train violation: d0={d0}, d1={d1}"
                    r_seat = 0 if d0 == ROACH_DECK else 1
                    off = 3 + r_seat * 8
                    upd_z_opp += int(op_tel[off + 0])
                    upd_z_held += int(op_tel[off + 1])
                    upd_z_ge2 += int(op_tel[off + 2])
                    if outcome == -1:
                        cls = 1
                        upd_draws += 1
                    elif outcome == r_seat:
                        cls = 2
                        upd_wins += 1
                    else:
                        cls = 0
                    upd_games += 1
                    total_valid_games += 1
                    if buf:
                        rollout_steps.extend(compute_single_sided_gae(buf, cls, gamma=1.0, lam=0.98))

            update_idx += 1
            if not rollout_steps:
                continue

            advs = np.array([s.adv for s in rollout_steps], dtype=np.float32)
            advs = (advs - advs.mean()) / (advs.std() + 1e-8)
            for s, a_norm in zip(rollout_steps, advs):
                s.adv = float(a_norm)

            prog = min(1.0, total_valid_games / max(1, args.total_games))
            ent_coef = args.entropy_start + (args.entropy_end - args.entropy_start) * prog

            learner.train()
            ppo_loss_acc = wdl_loss_acc = cond_loss_acc = ent_acc = delta_abs_acc = 0.0
            opt_steps = 0
            n_steps = len(rollout_steps)
            mb_size = args.micro_batch_size

            for _ep in range(args.ppo_epochs):
                order = np.random.permutation(n_steps)
                sub_mb_cap = 64
                for start in range(0, n_steps, mb_size):
                    idx_mb = order[start : start + mb_size]
                    mb = [rollout_steps[int(j)] for j in idx_mb]
                    mb_len = len(mb)
                    opt.zero_grad(set_to_none=True)

                    mb_ppo = mb_wdl = mb_ent = mb_cond_on = mb_delta_sum = 0.0
                    mb_cond_on_w = 0.0
                    mb_delta_cnt = 0
                    has_offline_rep = bool(use_cond and len(offline_pool) >= max(1, mb_len // 4))

                    # Exact gradient accumulation over <=64-frame sub-chunks (4x lower peak VRAM, identical math!)
                    for s0 in range(0, mb_len, sub_mb_cap):
                        sub = mb[s0 : s0 + sub_mb_cap]
                        w_sub = float(len(sub)) / float(mb_len)
                        sub_frames = [s.frame for s in sub]
                        batch = collate_v10_frames(sub_frames, device=device, rule_count=rule_count)
                        actions_t = torch.tensor([s.action for s in sub], dtype=torch.long, device=device)
                        old_lp_t = torch.tensor([s.old_logp for s in sub], dtype=torch.float32, device=device)
                        adv_t = torch.tensor([s.adv for s in sub], dtype=torch.float32, device=device)
                        cls_t = torch.tensor([s.outcome_cls for s in sub], dtype=torch.long, device=device)

                        with amp_ctx:
                            out = learner(rule_graph, batch, use_rule_cache=False, resource_mode=res_mode)
                            lp = out["option_log_probs"].gather(1, actions_t.unsqueeze(1)).squeeze(1)
                            ratio = torch.exp((lp - old_lp_t).clamp(-10.0, 10.0))
                            surr1 = ratio * adv_t
                            surr2 = torch.clamp(ratio, 1.0 - args.ppo_clip, 1.0 + args.ppo_clip) * adv_t
                            ppo_loss = -torch.min(surr1, surr2).mean()

                            probs_m = torch.where(batch.option_valid, out["option_log_probs"].exp(), torch.zeros_like(out["option_log_probs"]))
                            lp_safe = torch.where(batch.option_valid, out["option_log_probs"], torch.zeros_like(out["option_log_probs"]))
                            entropy = -(probs_m * lp_safe).sum(dim=-1).mean()

                            wdl_loss = F.cross_entropy(out["wdl_logits"], cls_t)
                            sub_loss = (ppo_loss + args.wdl_coef * wdl_loss - ent_coef * entropy) * w_sub

                            if use_cond:
                                p_t, p_v, has_p = _pack_probe_targets(sub_frames, out["cond_pred"].shape[1], device)
                                if has_p:
                                    c_on = compute_condition_loss(out["cond_pred"], p_t, p_v)
                                    c_scale = 0.5 if has_offline_rep else 1.0
                                    sub_loss = sub_loss + (args.condition_coef * c_scale * w_sub) * c_on
                                    mb_cond_on += float(c_on.item()) * w_sub
                                    mb_cond_on_w += w_sub

                        sub_loss.backward()
                        mb_ppo += float(ppo_loss.item()) * w_sub
                        mb_wdl += float(wdl_loss.item()) * w_sub
                        mb_ent += float(entropy.item()) * w_sub
                        cm = out["consume_mask"]
                        if cm.any():
                            mb_delta_sum += float(out["delta_logit"][cm].abs().sum().item())
                            mb_delta_cnt += int(cm.sum().item())
                        del out, batch, sub_loss

                    # Separate autograd pass for 25% fixed offline probe replay pool (zero VRAM stacking!)
                    mb_cond_val = mb_cond_on / max(1e-6, mb_cond_on_w) if mb_cond_on_w > 0 else 0.0
                    if has_offline_rep:
                        n_rep = max(1, mb_len // 4)
                        rep_frames = random.sample(offline_pool, n_rep)
                        rep_b = collate_v10_frames(rep_frames, device=device, rule_count=rule_count)
                        with amp_ctx:
                            rep_out = learner(rule_graph, rep_b, use_rule_cache=False, resource_mode="off")
                            rp_t, rp_v, r_has = _pack_probe_targets(rep_frames, rep_out["cond_pred"].shape[1], device)
                            if r_has:
                                c_off = compute_condition_loss(rep_out["cond_pred"], rp_t, rp_v)
                                c_scale = 0.5 if mb_cond_on_w > 0 else 1.0
                                (args.condition_coef * c_scale * c_off).backward()
                                mb_cond_val = (0.5 * mb_cond_val + 0.5 * float(c_off.item())) if mb_cond_on_w > 0 else float(c_off.item())
                        del rep_out, rep_b

                    torch.nn.utils.clip_grad_norm_(learner.parameters(), 1.0)
                    opt.step()

                    ppo_loss_acc += mb_ppo
                    wdl_loss_acc += mb_wdl
                    cond_loss_acc += mb_cond_val
                    ent_acc += mb_ent
                    if mb_delta_cnt > 0:
                        delta_abs_acc += mb_delta_sum / mb_delta_cnt
                    opt_steps += 1

            if device.type == "cuda":
                torch.cuda.empty_cache()

            rec = {
                "update": update_idx,
                "phase": phase,
                "arm": args.arm,
                "seed": args.seed,
                "valid_games": total_valid_games,
                "invalid_games": total_invalid_games,
                "total_episodes": total_valid_games + total_invalid_games,
                "upd_wr": (upd_wins + 0.5 * upd_draws) / max(1, upd_games),
                "upd_zHold": upd_z_held / max(1, upd_z_opp),
                "upd_z_ge2": upd_z_ge2 / max(1, upd_games),
                "ppo_loss": ppo_loss_acc / max(1, opt_steps),
                "wdl_loss": wdl_loss_acc / max(1, opt_steps),
                "cond_loss": cond_loss_acc / max(1, opt_steps),
                "entropy": ent_acc / max(1, opt_steps),
                "mean_abs_delta": delta_abs_acc / max(1, opt_steps),
                "elapsed_sec": time.perf_counter() - t_start,
            }
            with metrics_path.open("a", encoding="utf-8") as mf:
                mf.write(json.dumps(rec) + "\n")
            print(
                f"[V10.6-{args.arm}|P{phase}|u{update_idx:03d}] games={total_valid_games}/{args.total_games} "
                f"(tot={total_valid_games+total_invalid_games}/{args.max_total_episodes}, inv={total_invalid_games}) "
                f"WR={rec['upd_wr']*100:5.1f}% zHold={rec['upd_zHold']*100:4.1f}% "
                f"wdl={rec['wdl_loss']:.3f} cond={rec['cond_loss']:.4f} |dLogit|={rec['mean_abs_delta']:.3f}",
                flush=True,
            )

    final_ckpt = out_dir / f"v106_{args.arm}_seed{args.seed}_final.pt"
    save_v106_checkpoint(
        final_ckpt,
        learner,
        {
            "arm": args.arm,
            "seed": args.seed,
            "valid_games": total_valid_games,
            "invalid_games": total_invalid_games,
            "total_episodes": total_valid_games + total_invalid_games,
        },
    )
    print(f"[V10.6-{args.arm}] Saved final checkpoint: {final_ckpt}", flush=True)


def run_p1_unit_tests() -> None:
    """Verifies P1-1 paired bootstrap invariance to completion order, P1-3 fail-fast guards, and GAE boundaries."""
    # 1. P1-1 Astra/GPT 2-game completion-order swap regression test!
    recs_a = [
        {"key": "90000001:0:0", "seed": 90000001, "roach_seat": 0, "first": 0, "train_seed": 1, "score": 1.0},
        {"key": "90104730:0:1", "seed": 90104730, "roach_seat": 0, "first": 1, "train_seed": 1, "score": 0.0},
    ]
    # Identical outcomes on same seeds, reversed completion order!
    recs_b_reversed = [
        {"key": "90104730:0:1", "seed": 90104730, "roach_seat": 0, "first": 1, "train_seed": 1, "score": 0.0},
        {"key": "90000001:0:0", "seed": 90000001, "roach_seat": 0, "first": 0, "train_seed": 1, "score": 1.0},
    ]
    ci = paired_bootstrap_ci(recs_a, recs_b_reversed, n_boot=2000, seed=42)
    assert ci["mean_diff"] == 0.0 and ci["ci_low"] == 0.0 and ci["ci_high"] == 0.0, f"P1-1 FAILED: {ci}"
    print(f"[P1-1 PASS] Completion-order swap paired CI = [{ci['ci_low']:.3f}, {ci['ci_high']:.3f}] (exact [0, 0])")

    # 2. P1-3 fail-fast guard test (missing Phase 0 bundle must throw RuntimeError)
    class _DummyArgs:
        allow_unverified_smoke_test = False
        init_phase0_ckpt = "artifacts/v106_nonexistent_phase0.pt"
        offline_probe_pool = "artifacts/v106_nonexistent_pool.pt"

    threw = False
    try:
        _load_verified_phase0_and_pool(_DummyArgs(), None, torch.device("cpu"), True)
    except RuntimeError as e:
        threw = "P1-3 GUARD" in str(e)
    assert threw, "P1-3 guard failed to reject missing Phase 0 bundle!"
    print("[P1-3 PASS] Missing Phase 0 bundle strictly rejected with fail-fast RuntimeError")

    # 3. Exact GAE atomic boundary test (sub-steps have gamma=lam=1.0, atomic steps apply lam=0.98)
    s0 = LearnerStep(frame={}, action=0, old_logp=-0.5, old_value=0.0, is_atomic_boundary=False)
    s1 = LearnerStep(frame={}, action=0, old_logp=-0.5, old_value=0.2, is_atomic_boundary=True)
    s2 = LearnerStep(frame={}, action=0, old_logp=-0.5, old_value=0.5, is_atomic_boundary=True)
    out = compute_single_sided_gae([s0, s1, s2], outcome_cls=2, gamma=1.0, lam=0.98)
    # s2: delta=1.0-0.5=0.5, gae=0.5
    # s1: delta=0.5-0.2=0.3, gae=0.3 + 0.98*0.5 = 0.79
    # s0 (non-atomic sub-step -> step_lam=1.0!): delta=0.2-0.0=0.2, gae=0.2 + 1.0*0.79 = 0.99
    assert abs(out[2].adv - 0.5) < 1e-6 and abs(out[1].adv - 0.79) < 1e-6 and abs(out[0].adv - 0.99) < 1e-6, (
        f"GAE boundary test failed: {[x.adv for x in out]}"
    )
    print("[GAE PASS] Exact sub-step vs atomic-boundary GAE verified")


def main() -> None:
    p = argparse.ArgumentParser(description="V10.6 Single-Sided Frozen-Opponent PPO & Key-Paired Evaluator")
    p.add_argument("--self-test", action="store_true")
    p.add_argument("--arm", choices=("control", "a", "ab"), default="ab")
    p.add_argument("--seed", type=int, default=DEFAULT_TRAIN_SEED)
    p.add_argument("--eval-seed", type=int, default=DEFAULT_EVAL_SEED)
    p.add_argument("--total-games", type=int, default=4608)
    p.add_argument("--max-total-episodes", type=int, default=0, help="Hard cap incl. invalid episodes (0 => auto +5%)")
    p.add_argument("--phase1-games", type=int, default=1024)
    p.add_argument("--games-per-update", type=int, default=128)
    p.add_argument("--lanes", type=int, default=64)
    p.add_argument("--micro-batch-size", type=int, default=256)
    p.add_argument("--ppo-epochs", type=int, default=2)
    p.add_argument("--ppo-clip", type=float, default=0.15)
    p.add_argument("--entropy-start", type=float, default=0.010)
    p.add_argument("--entropy-end", type=float, default=0.003)
    p.add_argument("--wdl-coef", type=float, default=0.5)
    p.add_argument("--condition-coef", type=float, default=0.2)
    p.add_argument("--adapter-scale", type=float, default=1.5)
    p.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
    p.add_argument("--bf16", action="store_true", default=True)
    p.add_argument("--transport", default="auto")
    p.add_argument("--dll", default=str(_REPO_ROOT / "tools" / "decksearch" / "bin" / "Release" / "net10.0" / "DeckSearch.dll"))
    p.add_argument("--u800-ckpt", default=str(_REPO_ROOT / "artifacts" / "v10_all14_u800_final.pt"))
    p.add_argument("--init-phase0-ckpt", default=str(_REPO_ROOT / "artifacts" / "v106_step0" / "phase0_shared_init.pt"))
    p.add_argument("--offline-probe-pool", default=str(_REPO_ROOT / "artifacts" / "v106_step0" / "phase0_offline_pool.pt"))
    p.add_argument("--allow-unverified-smoke-test", action="store_true")
    p.add_argument("--out-dir", default=str(_REPO_ROOT / "artifacts" / "v106_runs"))
    p.add_argument("--eval-ckpt", default="", help="Path to V10.6 checkpoint or 'u800' for raw u800 baseline")
    p.add_argument("--eval-games", type=int, default=1536)
    p.add_argument("--eval-mode", choices=("normal", "off", "zero", "shuffle"), default="normal")
    p.add_argument("--eval-out", default="")
    p.add_argument("--eval-train-seed", type=int, default=None)
    args = p.parse_args()

    if args.self_test:
        run_p1_unit_tests()
        return

    if args.eval_ckpt:
        device = torch.device(args.device)
        rule_graph = load_model_export(Path(args.dll), device=device, cwd=_REPO_ROOT)
        ck_u800 = torch.load(str(args.u800_ckpt), map_location=device, weights_only=False)
        frozen_u800 = V10Model(V10ModelConfig(**ck_u800["cfg"])).to(device)
        frozen_u800.load_state_dict(ck_u800["model"], strict=True)
        eval_ts = args.eval_train_seed
        if args.eval_ckpt == "u800":
            learner = frozen_u800
            mode = "off"
        else:
            learner, ck_meta = load_v106_checkpoint(Path(args.eval_ckpt), device)
            mode = args.eval_mode
            if eval_ts is None and isinstance(ck_meta, dict) and ck_meta.get("seed") is not None:
                eval_ts = int(ck_meta["seed"])
        res = evaluate_against_frozen_u800(
            dll=Path(args.dll),
            rule_graph=rule_graph,
            learner=learner,
            frozen_u800=frozen_u800,
            games=args.eval_games,
            lanes=args.lanes,
            eval_seed=args.eval_seed,
            device=device,
            resource_mode=mode,
            transport=args.transport,
            use_bf16=args.bf16,
            train_seed=eval_ts,
        )
        if args.eval_out:
            out_p = Path(args.eval_out)
            out_p.parent.mkdir(parents=True, exist_ok=True)
            out_p.write_text(json.dumps(res, indent=2), encoding="utf-8")
        print(json.dumps({k: v for k, v in res.items() if k != "records"}, indent=2))
        return

    train_v106_arm(args)


if __name__ == "__main__":
    main()
