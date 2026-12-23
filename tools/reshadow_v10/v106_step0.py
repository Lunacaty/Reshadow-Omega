"""Reshadow V10.6 Step 0: Offline 8-Dim Condition Probe Data Collection, Training & 6-Gate Verification.

Runs 100% locally ($0 cloud spend):
  1. Collects N complete, legal Deck 08 (Roach) vs Deck 04 (Spellboost Rune) games via
     V10Client(RV10LIV5, fixed_decks=True, emit_v106_probes=True) using frozen u800
     (Roach T=1.0 sampling for state diversity vs frozen deterministic u800 Rune).
  2. Extracts exact frozen u800 representations (global_h [256], card_h [256]) inline during
     rollout alongside C# V106ConditionProbe 8-dim counterfactual labels and metadata.
  3. Splits strictly by complete game_id / original seed (70% train / 15% val / 15% test).
  4. Trains ConditionHead (512 -> 128 -> 8) with masked SmoothL1Loss (zero backbone drift).
  5. Evaluates all 6 hard Step 0 acceptance gates (Section 3.3 of V10.6 spec) on held-out test set.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
import json
import math
import os
import sys
import time
from pathlib import Path
from typing import Dict, List, Tuple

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
    V106_PROBE_CLIP,
    V106_PROBE_DIM,
    V10Client,
    collate_v10_frames,
    load_model_export,
)
from tools.reshadow_v10.v106_condition import (
    PROBE_NAMES,
    ConditionHead,
    V106Model,
    compute_condition_loss,
)

ROACH_DECK = 8
RUNE_DECK = 4


def _make_matchups(lanes: int, base_seed: int) -> np.ndarray:
    """Balanced fixed-deck Roach (08) vs Rune (04) across seat 0/1 and first 0/1."""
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


def _fast_policy_and_hidden(
    model: V106Model,
    rule_graph,
    batch,
) -> Tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
    """Exact u800 backbone + policy logits without unused WDL/ConditionHead FLOPs."""
    seq, _seq_valid, E, T_ev, P, O = model.encode_backbone(rule_graph, batch, use_rule_cache=True)
    global_h = seq[:, 0, :]
    entity_h = seq[:, 1 : 1 + E, :]
    opt_offset = 1 + E + T_ev + P
    opt_h = seq[:, opt_offset : opt_offset + O, :]
    if O > 0:
        g_exp = global_h.unsqueeze(1).expand_as(opt_h)
        pair_in = torch.cat([opt_h, g_exp, opt_h * g_exp], dim=-1)
        raw_base = model.policy_head(pair_in).squeeze(-1).float()
        if model.cfg.logit_softcap > 0:
            base_logits = model.cfg.logit_softcap * torch.tanh(raw_base / model.cfg.logit_softcap)
        else:
            base_logits = raw_base
        logits = base_logits.masked_fill(~batch.option_valid, -torch.inf)
    else:
        logits = torch.empty((seq.shape[0], 0), device=seq.device, dtype=torch.float32)
    return logits, global_h, entity_h


def _collect_shard_worker(cfg: dict) -> dict:
    """Runs one isolated collector process with capped CPU threads for high multi-core throughput."""
    torch.set_num_threads(int(cfg["threads"]))
    try:
        torch.set_num_interop_threads(1)
    except RuntimeError:
        pass
    os.environ["RESHADOW_V10_WORKERS"] = str(int(cfg["cs_workers"]))
    out_npz = Path(cfg["out_npz"])
    collect_step0_dataset(
        dll=Path(cfg["dll"]),
        u800_path=Path(cfg["u800_path"]),
        out_npz=out_npz,
        target_games=int(cfg["target_games"]),
        min_decisions=int(cfg["min_decisions"]),
        min_critical=int(cfg["min_critical"]),
        max_games=int(cfg["max_games"]),
        lanes=int(cfg["lanes"]),
        base_seed=int(cfg["base_seed"]),
        roach_temp=float(cfg["roach_temp"]),
        shard_tag=str(cfg["shard_tag"]),
    )
    return {"out_npz": str(out_npz)}


def merge_step0_shards(shard_paths: List[Path], merged_npz: Path) -> Path:
    dec_game_id_parts = []
    dec_global_h_parts = []
    dec_card_ptr = [0]
    dec_turn_parts = []
    dec_max_pp_parts = []
    dec_room_parts = []
    dec_is_crit_parts = []
    dec_has_fin_parts = []
    dec_legal_zero_parts = []
    dec_rem_fin_parts = []
    dec_rem_rec_parts = []
    dec_base_cap_parts = []
    dec_cond_valid_parts = []
    dec_outcome_cls_parts = []
    card_h_parts = []
    card_raw_delta_parts = []
    card_valid_parts = []
    card_ast_role_parts = []
    card_eff_cost_parts = []

    merged_meta = {
        "valid_games": 0,
        "invalid_games": 0,
        "roach_wins": 0,
        "roach_draws": 0,
        "total_decisions": 0,
        "total_critical": 0,
        "total_hand_cards": 0,
        "total_neg_deltas": 0,
        "total_unparsed_cards": 0,
        "shards": len(shard_paths),
        "elapsed_sec": 0.0,
    }
    gid_offset = 0
    for sp in shard_paths:
        with np.load(sp, allow_pickle=False) as d:
            m = json.loads(str(d["meta_json"]))
            for k in (
                "valid_games", "invalid_games", "roach_wins", "roach_draws",
                "total_decisions", "total_critical", "total_hand_cards",
                "total_neg_deltas", "total_unparsed_cards",
            ):
                merged_meta[k] += int(m[k])
            merged_meta["elapsed_sec"] = max(merged_meta["elapsed_sec"], float(m["elapsed_sec"]))
            gids = d["dec_game_id"] + gid_offset
            gid_offset += int(m["valid_games"])
            dec_game_id_parts.append(gids)
            dec_global_h_parts.append(d["dec_global_h"])
            ptr_off = dec_card_ptr[-1]
            dec_card_ptr.extend((d["dec_card_ptr"][1:] + ptr_off).tolist())
            dec_turn_parts.append(d["dec_turn"])
            dec_max_pp_parts.append(d["dec_max_pp"])
            dec_room_parts.append(d["dec_room"])
            dec_is_crit_parts.append(d["dec_is_crit"])
            dec_has_fin_parts.append(d["dec_has_fin"])
            dec_legal_zero_parts.append(d["dec_legal_zero"])
            dec_rem_fin_parts.append(d["dec_rem_fin"])
            dec_rem_rec_parts.append(d["dec_rem_rec"])
            dec_base_cap_parts.append(d["dec_base_cap"])
            dec_cond_valid_parts.append(d["dec_cond_valid"])
            dec_outcome_cls_parts.append(d["dec_outcome_cls"])
            card_h_parts.append(d["card_h"])
            card_raw_delta_parts.append(d["card_raw_delta"])
            card_valid_parts.append(d["card_valid"])
            card_ast_role_parts.append(d["card_ast_role"])
            card_eff_cost_parts.append(d["card_eff_cost"])

    merged_meta["roach_wr"] = merged_meta["roach_wins"] / max(1, merged_meta["valid_games"])
    merged_npz.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        merged_npz,
        meta_json=np.array(json.dumps(merged_meta)),
        dec_game_id=np.concatenate(dec_game_id_parts, axis=0),
        dec_global_h=np.concatenate(dec_global_h_parts, axis=0),
        dec_card_ptr=np.asarray(dec_card_ptr, dtype=np.int64),
        dec_turn=np.concatenate(dec_turn_parts, axis=0),
        dec_max_pp=np.concatenate(dec_max_pp_parts, axis=0),
        dec_room=np.concatenate(dec_room_parts, axis=0),
        dec_is_crit=np.concatenate(dec_is_crit_parts, axis=0),
        dec_has_fin=np.concatenate(dec_has_fin_parts, axis=0),
        dec_legal_zero=np.concatenate(dec_legal_zero_parts, axis=0),
        dec_rem_fin=np.concatenate(dec_rem_fin_parts, axis=0),
        dec_rem_rec=np.concatenate(dec_rem_rec_parts, axis=0),
        dec_base_cap=np.concatenate(dec_base_cap_parts, axis=0),
        dec_cond_valid=np.concatenate(dec_cond_valid_parts, axis=0),
        dec_outcome_cls=np.concatenate(dec_outcome_cls_parts, axis=0),
        card_h=np.concatenate(card_h_parts, axis=0),
        card_raw_delta=np.concatenate(card_raw_delta_parts, axis=0),
        card_valid=np.concatenate(card_valid_parts, axis=0),
        card_ast_role=np.concatenate(card_ast_role_parts, axis=0),
        card_eff_cost=np.concatenate(card_eff_cost_parts, axis=0),
    )
    for sp in shard_paths:
        sp.unlink(missing_ok=True)
    print(
        f"[Step0-Merge DONE] saved={merged_npz} ({merged_npz.stat().st_size / (1024*1024):.1f}MB) "
        f"games={merged_meta['valid_games']} (invalid={merged_meta['invalid_games']}) "
        f"decs={merged_meta['total_decisions']} crit={merged_meta['total_critical']} "
        f"u800_RoachWR={merged_meta['roach_wr']*100:.1f}% negDelta={merged_meta['total_neg_deltas']} "
        f"unparsed={merged_meta['total_unparsed_cards']}",
        flush=True,
    )
    return merged_npz


def collect_step0_dataset(
    *,
    dll: Path,
    u800_path: Path,
    out_npz: Path,
    target_games: int = 1200,
    min_decisions: int = 20000,
    min_critical: int = 500,
    max_games: int = 3000,
    lanes: int = 24,
    base_seed: int = 20261223,
    roach_temp: float = 1.0,
    device_str: str = "cpu",
    shard_tag: str = "",
) -> Path:
    device = torch.device(device_str)
    rule_graph = load_model_export(dll, device=device, cwd=_REPO_ROOT)
    rule_count = int(rule_graph.rule_to_node.numel())

    model, _ = V106Model.from_v10_checkpoint(u800_path, device=device, use_resource_adapter=False)
    model.eval()

    matchups = _make_matchups(lanes, base_seed)
    lane_buffers: List[List[dict]] = [[] for _ in range(lanes)]

    # Committed arrays (only from valid completed games)
    dec_game_id: List[int] = []
    dec_global_h: List[np.ndarray] = []
    dec_card_ptr: List[int] = [0]
    dec_turn: List[int] = []
    dec_max_pp: List[int] = []
    dec_room: List[int] = []
    dec_is_crit: List[bool] = []
    dec_has_fin: List[bool] = []
    dec_legal_zero: List[int] = []
    dec_rem_fin: List[int] = []
    dec_rem_rec: List[int] = []
    dec_base_cap: List[np.ndarray] = []
    dec_cond_valid: List[np.ndarray] = []
    dec_outcome_cls: List[int] = []  # 0=loss, 1=draw, 2=win for Roach

    card_h_list: List[np.ndarray] = []
    card_raw_delta: List[np.ndarray] = []
    card_valid: List[np.ndarray] = []
    card_ast_role: List[np.ndarray] = []
    card_eff_cost: List[np.ndarray] = []

    valid_games = 0
    invalid_games = 0
    roach_wins = 0
    roach_draws = 0
    total_decisions = 0
    total_critical = 0
    total_neg_deltas = 0
    total_unparsed_cards = 0
    total_hand_cards = 0

    rng = torch.Generator(device=device).manual_seed(base_seed + 777)
    t0 = time.perf_counter()

    with V10Client(
        dll,
        count=lanes,
        matchups=matchups,
        cwd=_REPO_ROOT,
        transport="pipe",
        fixed_decks=True,
        emit_v106_probes=True,
    ) as client:
        while True:
            frames = client.frames
            batch = collate_v10_frames(frames, device=device, rule_count=rule_count)
            with torch.inference_mode():
                logits, g_h_t, e_h_t = _fast_policy_and_hidden(model, rule_graph, batch)
                g_h_all = g_h_t.cpu().numpy()
                e_h_all = e_h_t.cpu().numpy()

                # Route policy: Roach (Deck 08) stochastic sampling T=roach_temp; Frozen Rune (Deck 04) deterministic argmax
                acts = np.empty(lanes, dtype=np.int32)
                for i, f in enumerate(frames):
                    if f["deck"] == ROACH_DECK and roach_temp > 0.0:
                        probs = F.softmax(logits[i] / roach_temp, dim=-1)
                        acts[i] = int(torch.multinomial(probs, 1, generator=rng).item())
                    else:
                        acts[i] = int(logits[i].argmax().item())

            # Record Roach main-phase root decisions BEFORE stepping
            for i, f in enumerate(frames):
                probe = f.get("v106_probe")
                is_root = (not f["observation"]["is_choice_prompt"]) and (len(f["prefix"]) == 0)
                if f["deck"] == ROACH_DECK and is_root and probe is not None and probe["hand_count"] > 0:
                    h_rows = probe["hand_rows"]
                    c_h = e_h_all[i, h_rows].astype(np.float16, copy=True)
                    lane_buffers[i].append(
                        {
                            "seat": int(f["seat"]),
                            "turn": int(f["observation"]["turn"]),
                            "global_h": g_h_all[i].astype(np.float16, copy=True),
                            "card_h": c_h,
                            "raw_delta": probe["raw_delta"].astype(np.float32, copy=True),
                            "valid": probe["valid"].astype(bool, copy=True),
                            "ast_role": probe["hand_ast_role"].astype(np.int8, copy=True),
                            "eff_cost": probe["hand_eff_cost"].astype(np.int8, copy=True),
                            "is_critical_zero": bool(probe["is_critical_zero"]),
                            "hand_has_finisher": bool(probe["hand_has_finisher"]),
                            "legal_zero_count": int(probe["legal_zero_count"]),
                            "ledger_rem_finisher": int(probe["ledger_rem_finisher"]),
                            "ledger_rem_recycler": int(probe["ledger_rem_recycler"]),
                            "max_pp": int(probe["max_pp"]),
                            "room": int(probe["room"]),
                            "base_capacity": probe["base_capacity"].astype(np.float32, copy=True),
                            "cond_valid": probe["cond_valid"].astype(bool, copy=True),
                            "neg_delta_count": int(probe["neg_delta_count"]),
                        }
                    )

            next_frames = client.step(acts)

            # Check for completed episodes on each lane
            for i, nf in enumerate(next_frames):
                outcome = nf["outcome"]
                if outcome == ONGOING:
                    continue
                buf = lane_buffers[i]
                lane_buffers[i] = []
                if outcome == INVALID:
                    invalid_games += 1
                    continue

                # P0 #3 hard assertion: verify decks stayed strictly fixed to {8, 4}
                op_tel = nf.get("operating_telemetry")
                assert op_tel is not None, "Missing operating telemetry on completed episode"
                d0, d1 = int(op_tel[0]), int(op_tel[1])
                assert {d0, d1} == {ROACH_DECK, RUNE_DECK}, f"Fixed-deck violation: d0={d0}, d1={d1}"
                roach_seat = 0 if d0 == ROACH_DECK else 1

                if outcome == -1:
                    roach_draws += 1
                    r_cls = 1
                elif outcome == roach_seat:
                    roach_wins += 1
                    r_cls = 2
                else:
                    r_cls = 0

                gid = valid_games
                valid_games += 1

                for rec in buf:
                    hc = rec["card_h"].shape[0]
                    dec_game_id.append(gid)
                    dec_global_h.append(rec["global_h"])
                    dec_card_ptr.append(dec_card_ptr[-1] + hc)
                    dec_turn.append(rec["turn"])
                    dec_max_pp.append(rec["max_pp"])
                    dec_room.append(rec["room"])
                    dec_is_crit.append(rec["is_critical_zero"])
                    dec_has_fin.append(rec["hand_has_finisher"])
                    dec_legal_zero.append(rec["legal_zero_count"])
                    dec_rem_fin.append(rec["ledger_rem_finisher"])
                    dec_rem_rec.append(rec["ledger_rem_recycler"])
                    dec_base_cap.append(rec["base_capacity"])
                    dec_cond_valid.append(rec["cond_valid"])
                    dec_outcome_cls.append(r_cls)

                    card_h_list.append(rec["card_h"])
                    card_raw_delta.append(rec["raw_delta"])
                    card_valid.append(rec["valid"])
                    card_ast_role.append(rec["ast_role"])
                    card_eff_cost.append(rec["eff_cost"])

                    total_decisions += 1
                    if rec["is_critical_zero"]:
                        total_critical += 1
                    total_neg_deltas += rec["neg_delta_count"]
                    total_hand_cards += hc
                    total_unparsed_cards += int((rec["ast_role"] < 0).sum())

                if valid_games % 50 == 0:
                    el = time.perf_counter() - t0
                    wr = 100.0 * roach_wins / max(1, valid_games)
                    tag = f"[{shard_tag}]" if shard_tag else ""
                    print(
                        f"[Step0-Collect{tag}] games={valid_games}/{target_games} ({valid_games / max(0.1, el):.2f} g/s) "
                        f"invalid={invalid_games} decs={total_decisions} crit={total_critical} "
                        f"u800_RoachWR={wr:.1f}% negDelta={total_neg_deltas} unparsed={total_unparsed_cards}",
                        flush=True,
                    )

            done_enough = (
                valid_games >= target_games
                and total_decisions >= min_decisions
                and total_critical >= min_critical
            )
            if done_enough or valid_games >= max_games:
                break

    elapsed = time.perf_counter() - t0
    out_npz.parent.mkdir(parents=True, exist_ok=True)
    meta = {
        "valid_games": valid_games,
        "invalid_games": invalid_games,
        "roach_wins": roach_wins,
        "roach_draws": roach_draws,
        "roach_wr": roach_wins / max(1, valid_games),
        "total_decisions": total_decisions,
        "total_critical": total_critical,
        "total_hand_cards": total_hand_cards,
        "total_neg_deltas": total_neg_deltas,
        "total_unparsed_cards": total_unparsed_cards,
        "base_seed": base_seed,
        "roach_temp": roach_temp,
        "elapsed_sec": elapsed,
    }
    np.savez_compressed(
        out_npz,
        meta_json=np.array(json.dumps(meta)),
        dec_game_id=np.asarray(dec_game_id, dtype=np.int32),
        dec_global_h=np.stack(dec_global_h, axis=0),
        dec_card_ptr=np.asarray(dec_card_ptr, dtype=np.int64),
        dec_turn=np.asarray(dec_turn, dtype=np.int16),
        dec_max_pp=np.asarray(dec_max_pp, dtype=np.int8),
        dec_room=np.asarray(dec_room, dtype=np.int8),
        dec_is_crit=np.asarray(dec_is_crit, dtype=bool),
        dec_has_fin=np.asarray(dec_has_fin, dtype=bool),
        dec_legal_zero=np.asarray(dec_legal_zero, dtype=np.int8),
        dec_rem_fin=np.asarray(dec_rem_fin, dtype=np.int8),
        dec_rem_rec=np.asarray(dec_rem_rec, dtype=np.int8),
        dec_base_cap=np.stack(dec_base_cap, axis=0),
        dec_cond_valid=np.stack(dec_cond_valid, axis=0),
        dec_outcome_cls=np.asarray(dec_outcome_cls, dtype=np.int8),
        card_h=np.concatenate(card_h_list, axis=0),
        card_raw_delta=np.concatenate(card_raw_delta, axis=0),
        card_valid=np.concatenate(card_valid, axis=0),
        card_ast_role=np.concatenate(card_ast_role, axis=0),
        card_eff_cost=np.concatenate(card_eff_cost, axis=0),
    )
    print(
        f"[Step0-Collect DONE] saved={out_npz} ({out_npz.stat().st_size / (1024 * 1024):.1f}MB) "
        f"games={valid_games} (invalid={invalid_games}) decs={total_decisions} crit={total_critical} "
        f"cards={total_hand_cards} negDelta={total_neg_deltas} unparsed={total_unparsed_cards} time={elapsed:.1f}s",
        flush=True,
    )
    return out_npz


def _exact_auroc(y_true: np.ndarray, y_score: np.ndarray) -> float:
    """Tie-aware exact Mann-Whitney U AUROC without external dependencies."""
    y_true = np.asarray(y_true, dtype=bool)
    y_score = np.asarray(y_score, dtype=np.float64)
    n_pos = int(y_true.sum())
    n_neg = int((~y_true).sum())
    if n_pos == 0 or n_neg == 0:
        return float("nan")
    order = np.argsort(y_score, kind="mergesort")
    s_sorted = y_score[order]
    y_sorted = y_true[order]
    ranks = np.empty(len(y_score), dtype=np.float64)
    i = 0
    n = len(y_score)
    while i < n:
        j = i + 1
        while j < n and s_sorted[j] == s_sorted[i]:
            j += 1
        avg_rank = 0.5 * (i + 1 + j)
        ranks[i:j] = avg_rank
        i = j
    sum_pos_ranks = ranks[y_sorted].sum()
    return float((sum_pos_ranks - n_pos * (n_pos + 1) / 2.0) / (n_pos * n_neg))


def _pearson_r(a: np.ndarray, b: np.ndarray) -> float:
    if len(a) < 2:
        return float("nan")
    da = a - a.mean()
    db = b - b.mean()
    denom = math.sqrt(float((da * da).sum() * (db * db).sum()))
    if denom <= 1e-12:
        return float("nan")
    return float((da * db).sum() / denom)


def _eval_predictions(
    pred_raw: np.ndarray,
    raw_delta: np.ndarray,
    valid: np.ndarray,
    card_ptr: np.ndarray,
    dec_indices: np.ndarray,
    dec_is_crit: np.ndarray,
) -> Dict[str, object]:
    """Computes all 6 Section 3.3 metrics strictly on the specified decision subset."""
    # Gather card indices belonging to dec_indices
    card_slices = []
    crit_card_slices = []
    for di in dec_indices:
        s, e = int(card_ptr[di]), int(card_ptr[di + 1])
        card_slices.append((s, e))
        if dec_is_crit[di]:
            crit_card_slices.append((s, e))

    def _gather(slices):
        if not slices:
            return (
                np.empty((0, V106_PROBE_DIM), dtype=np.float32),
                np.empty((0, V106_PROBE_DIM), dtype=np.float32),
                np.empty((0, V106_PROBE_DIM), dtype=bool),
            )
        idx = np.concatenate([np.arange(s, e) for s, e in slices])
        return pred_raw[idx], raw_delta[idx], valid[idx]

    p_all, y_all, v_all = _gather(card_slices)
    p_crit, y_crit, v_crit = _gather(crit_card_slices)

    err_all = np.abs(p_all - y_all)
    mae_all = float(err_all[v_all].mean()) if v_all.any() else float("nan")

    err_crit = np.abs(p_crit - y_crit)
    mae_crit = float(err_crit[v_crit].mean()) if v_crit.any() else float("nan")

    nz_mask = v_all & (np.abs(y_all) > 1e-4)
    mae_nonzero = float(err_all[nz_mask].mean()) if nz_mask.any() else float("nan")

    # Per-dim MAE and Pearson r
    per_dim = {}
    for k, name in enumerate(PROBE_NAMES):
        mk = v_all[:, k]
        if mk.any():
            per_dim[name] = {
                "mae": float(err_all[mk, k].mean()),
                "r": _pearson_r(p_all[mk, k], y_all[mk, k]),
                "nonzero_frac": float((np.abs(y_all[mk, k]) > 1e-4).mean()),
                "count": int(mk.sum()),
            }

    # Same-state pairwise ranking accuracy (pairs with |D_i - D_j| >= 1.0 under same condition k)
    def _ranking_acc(slices):
        correct = 0
        total = 0
        for s, e in slices:
            if e - s < 2:
                continue
            ps = pred_raw[s:e]
            ys = raw_delta[s:e]
            vs = valid[s:e]
            for k in range(V106_PROBE_DIM):
                vk = vs[:, k]
                if vk.sum() < 2:
                    continue
                yk = ys[vk, k]
                pk = ps[vk, k]
                dy = yk[:, None] - yk[None, :]
                dp = pk[:, None] - pk[None, :]
                # Upper triangle only, |dy| >= 1.0
                iu = np.triu_indices(len(yk), k=1)
                dy_u = dy[iu]
                dp_u = dp[iu]
                strong = np.abs(dy_u) >= 1.0 - 1e-5
                if not strong.any():
                    continue
                total += int(strong.sum())
                correct += int(((dy_u[strong] * dp_u[strong]) > 0.0).sum())
        return (correct / total if total > 0 else float("nan")), correct, total

    rank_all, rank_all_ok, rank_all_n = _ranking_acc(card_slices)
    rank_crit, rank_crit_ok, rank_crit_n = _ranking_acc(crit_card_slices)

    # High-potential card AUROC: max_{valid k} raw_delta[c, k] >= 2.0
    def _high_pot_auroc(p_mat, y_mat, v_mat):
        has_any = v_mat.any(axis=1)
        if not has_any.any():
            return float("nan"), 0, 0
        p_m = np.where(v_mat[has_any], p_mat[has_any], -1e9)
        y_m = np.where(v_mat[has_any], y_mat[has_any], -1e9)
        y_max = y_m.max(axis=1)
        p_max = p_m.max(axis=1)
        y_bin = y_max >= 2.0 - 1e-5
        return _exact_auroc(y_bin, p_max), int(y_bin.sum()), int(len(y_bin))

    auroc_all, hp_pos_all, hp_n_all = _high_pot_auroc(p_all, y_all, v_all)
    auroc_crit, hp_pos_crit, hp_n_crit = _high_pot_auroc(p_crit, y_crit, v_crit)

    return {
        "mae_all": mae_all,
        "mae_crit": mae_crit,
        "mae_nonzero": mae_nonzero,
        "nonzero_frac_all": float(nz_mask.sum() / max(1, int(v_all.sum()))),
        "rank_acc_all": rank_all,
        "rank_pairs_all": rank_all_n,
        "rank_acc_crit": rank_crit,
        "rank_pairs_crit": rank_crit_n,
        "auroc_all": auroc_all,
        "high_pot_pos_all": hp_pos_all,
        "high_pot_n_all": hp_n_all,
        "auroc_crit": auroc_crit,
        "high_pot_pos_crit": hp_pos_crit,
        "high_pot_n_crit": hp_n_crit,
        "per_dim": per_dim,
    }


def train_and_evaluate_step0(
    *,
    dataset_npz: Path,
    out_dir: Path,
    epochs: int = 30,
    batch_size: int = 2048,
    lr: float = 1e-3,
    weight_decay: float = 1e-4,
    beta: float = 0.25,
    seed: int = 20261223,
) -> Dict[str, object]:
    torch.manual_seed(seed)
    np.random.seed(seed)

    data = np.load(dataset_npz, allow_pickle=False)
    meta = json.loads(str(data["meta_json"]))
    dec_game_id = data["dec_game_id"]
    dec_global_h = data["dec_global_h"]
    dec_card_ptr = data["dec_card_ptr"]
    dec_is_crit = data["dec_is_crit"]
    dec_base_cap = data["dec_base_cap"]
    dec_cond_valid = data["dec_cond_valid"]

    card_h = data["card_h"]
    card_raw_delta = data["card_raw_delta"]
    card_valid = data["card_valid"]
    card_ast_role = data["card_ast_role"]
    card_eff_cost = data["card_eff_cost"]

    # Map each card row back to its decision index
    n_dec = len(dec_game_id)
    n_cards = len(card_h)
    card_counts = np.diff(dec_card_ptr)
    card_dec_idx = np.repeat(np.arange(n_dec, dtype=np.int32), card_counts)
    assert len(card_dec_idx) == n_cards

    # Strict game-level 70% / 15% / 15% split (zero leakage across decisions from same game/seed!)
    unique_games = np.unique(dec_game_id)
    rng_np = np.random.default_rng(seed)
    perm_games = rng_np.permutation(unique_games)
    n_g = len(perm_games)
    n_tr = int(round(0.70 * n_g))
    n_va = int(round(0.15 * n_g))
    tr_games = set(perm_games[:n_tr].tolist())
    va_games = set(perm_games[n_tr : n_tr + n_va].tolist())
    te_games = set(perm_games[n_tr + n_va :].tolist())

    dec_tr = np.array([i for i in range(n_dec) if int(dec_game_id[i]) in tr_games], dtype=np.int32)
    dec_va = np.array([i for i in range(n_dec) if int(dec_game_id[i]) in va_games], dtype=np.int32)
    dec_te = np.array([i for i in range(n_dec) if int(dec_game_id[i]) in te_games], dtype=np.int32)

    card_is_tr = np.isin(dec_game_id[card_dec_idx], list(tr_games))
    card_is_va = np.isin(dec_game_id[card_dec_idx], list(va_games))
    card_is_te = np.isin(dec_game_id[card_dec_idx], list(te_games))

    # Interaction diagnostic I_FR = B7 - B5 - B6 + B4 across all valid high-FR decisions
    fr_ok = dec_cond_valid[:, 7] & dec_cond_valid[:, 5] & dec_cond_valid[:, 6] & dec_cond_valid[:, 4]
    i_fr = dec_base_cap[fr_ok, 7] - dec_base_cap[fr_ok, 5] - dec_base_cap[fr_ok, 6] + dec_base_cap[fr_ok, 4]

    print(
        f"[Step0-Split] games={n_g} (tr={len(tr_games)}, va={len(va_games)}, te={len(te_games)}) | "
        f"decs={n_dec} (tr={len(dec_tr)}, va={len(dec_va)}, te={len(dec_te)}) | "
        f"crit={int(dec_is_crit.sum())} (tr={int(dec_is_crit[dec_tr].sum())}, va={int(dec_is_crit[dec_va].sum())}, te={int(dec_is_crit[dec_te].sum())}) | "
        f"I_FR mean={float(i_fr.mean()) if len(i_fr) else 0:.2f} pos={(i_fr > 0.5).mean()*100 if len(i_fr) else 0:.1f}%",
        flush=True,
    )

    # Simple baselines fitted strictly on train split
    # 1) All-zero baseline
    pred_zero = np.zeros_like(card_raw_delta)
    base_zero_te = _eval_predictions(pred_zero, card_raw_delta, card_valid, dec_card_ptr, dec_te, dec_is_crit)

    # 2) (cost_bucket, ast_role) grouped train mean baseline
    cost_b = np.clip(card_eff_cost, 0, 10)
    global_dim_mean = np.zeros(V106_PROBE_DIM, dtype=np.float32)
    for k in range(V106_PROBE_DIM):
        mk = card_is_tr & card_valid[:, k]
        global_dim_mean[k] = float(card_raw_delta[mk, k].mean()) if mk.any() else 0.0

    group_means: Dict[Tuple[int, int, int], float] = {}
    for c_val in range(11):
        for r_val in (-1, 0, 1, 2, 3):
            m_cr = card_is_tr & (cost_b == c_val) & (card_ast_role == r_val)
            if not m_cr.any():
                continue
            for k in range(V106_PROBE_DIM):
                mk = m_cr & card_valid[:, k]
                if mk.any():
                    group_means[(c_val, r_val, k)] = float(card_raw_delta[mk, k].mean())

    pred_grouped = np.empty_like(card_raw_delta)
    for k in range(V106_PROBE_DIM):
        pred_grouped[:, k] = global_dim_mean[k]
    for idx in range(n_cards):
        cv = int(cost_b[idx])
        rv = int(card_ast_role[idx])
        for k in range(V106_PROBE_DIM):
            v = group_means.get((cv, rv, k))
            if v is not None:
                pred_grouped[idx, k] = v
    base_grp_te = _eval_predictions(pred_grouped, card_raw_delta, card_valid, dec_card_ptr, dec_te, dec_is_crit)

    # Build contiguous float32 tensors for fast CPU training of ConditionHead (66.7K params!)
    x_tr_idx = np.nonzero(card_is_tr & card_valid.any(axis=1))[0]
    x_va_idx = np.nonzero(card_is_va & card_valid.any(axis=1))[0]

    # Normalized targets y_k = clip(D_k, -8, 8) / 8
    card_norm_target = np.clip(card_raw_delta, -V106_PROBE_CLIP, V106_PROBE_CLIP) / V106_PROBE_CLIP

    head = ConditionHead(d_model=dec_global_h.shape[1], hidden_dim=128, probe_dim=V106_PROBE_DIM)
    opt = torch.optim.AdamW(head.parameters(), lr=lr, weight_decay=weight_decay)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=epochs, eta_min=lr * 0.05)

    best_val_loss = float("inf")
    best_state = None
    t_train0 = time.perf_counter()

    # Pre-materialize train/val tensors (compact: ~120k * 512 * 4B = ~240MB RAM, super fast!)
    tr_g = torch.from_numpy(dec_global_h[card_dec_idx[x_tr_idx]].astype(np.float32))
    tr_c = torch.from_numpy(card_h[x_tr_idx].astype(np.float32))
    tr_y = torch.from_numpy(card_norm_target[x_tr_idx].astype(np.float32))
    tr_v = torch.from_numpy(card_valid[x_tr_idx])

    va_g = torch.from_numpy(dec_global_h[card_dec_idx[x_va_idx]].astype(np.float32))
    va_c = torch.from_numpy(card_h[x_va_idx].astype(np.float32))
    va_y = torch.from_numpy(card_norm_target[x_va_idx].astype(np.float32))
    va_v = torch.from_numpy(card_valid[x_va_idx])

    n_tr_c = len(x_tr_idx)
    for ep in range(1, epochs + 1):
        head.train()
        perm = torch.randperm(n_tr_c)
        tr_loss_sum = 0.0
        tr_steps = 0
        for start in range(0, n_tr_c, batch_size):
            bi = perm[start : start + batch_size]
            opt.zero_grad(set_to_none=True)
            pred = head(tr_g[bi], tr_c[bi])
            loss = compute_condition_loss(pred, tr_y[bi], tr_v[bi], beta=beta)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(head.parameters(), 1.0)
            opt.step()
            tr_loss_sum += float(loss.item())
            tr_steps += 1
        sched.step()

        head.eval()
        with torch.no_grad():
            va_pred = head(va_g, va_c)
            va_loss = float(compute_condition_loss(va_pred, va_y, va_v, beta=beta).item())
            va_mae_raw = float(((va_pred * V106_PROBE_CLIP - torch.from_numpy(card_raw_delta[x_va_idx])).abs()[va_v]).mean().item())
        if va_loss < best_val_loss:
            best_val_loss = va_loss
            best_state = {k: v.detach().cpu().clone() for k, v in head.state_dict().items()}
        if ep in (1, 5, 10, 20, epochs):
            print(
                f"[Step0-Train] ep={ep:02d}/{epochs} tr_loss={tr_loss_sum / max(1, tr_steps):.5f} "
                f"va_loss={va_loss:.5f} va_mae={va_mae_raw:.4f}",
                flush=True,
            )

    assert best_state is not None
    head.load_state_dict(best_state)
    head.eval()

    # Predict across all cards in chunks for clean held-out test evaluation
    pred_raw_all = np.empty((n_cards, V106_PROBE_DIM), dtype=np.float32)
    with torch.no_grad():
        for start in range(0, n_cards, 4096):
            end = min(n_cards, start + 4096)
            g_ch = torch.from_numpy(dec_global_h[card_dec_idx[start:end]].astype(np.float32))
            c_ch = torch.from_numpy(card_h[start:end].astype(np.float32))
            pred_raw_all[start:end] = (head(g_ch, c_ch).numpy()) * V106_PROBE_CLIP

    te_metrics = _eval_predictions(pred_raw_all, card_raw_delta, card_valid, dec_card_ptr, dec_te, dec_is_crit)
    va_metrics = _eval_predictions(pred_raw_all, card_raw_delta, card_valid, dec_card_ptr, dec_va, dec_is_crit)

    best_base_crit_mae = min(base_zero_te["mae_crit"], base_grp_te["mae_crit"])
    crit_rel_improv = (best_base_crit_mae - te_metrics["mae_crit"]) / max(1e-9, best_base_crit_mae)

    gates = {
        "gate1_mae_all_le_0.50": {
            "value": te_metrics["mae_all"],
            "threshold": 0.50,
            "pass": bool(te_metrics["mae_all"] <= 0.50),
        },
        "gate2_mae_crit_le_0.75": {
            "value": te_metrics["mae_crit"],
            "threshold": 0.75,
            "pass": bool(te_metrics["mae_crit"] <= 0.75),
        },
        "gate3_mae_nonzero_le_0.85": {
            "value": te_metrics["mae_nonzero"],
            "threshold": 0.85,
            "pass": bool(te_metrics["mae_nonzero"] <= 0.85),
        },
        "gate4_rank_acc_ge_0.80": {
            "value": te_metrics["rank_acc_all"],
            "threshold": 0.80,
            "pass": bool(te_metrics["rank_acc_all"] >= 0.80),
        },
        "gate5_auroc_ge_0.85": {
            "value": te_metrics["auroc_all"],
            "threshold": 0.85,
            "pass": bool(te_metrics["auroc_all"] >= 0.85),
        },
        "gate6_crit_rel_improv_ge_0.20": {
            "value": crit_rel_improv,
            "threshold": 0.20,
            "best_baseline_crit_mae": best_base_crit_mae,
            "zero_baseline_crit_mae": base_zero_te["mae_crit"],
            "grouped_baseline_crit_mae": base_grp_te["mae_crit"],
            "pass": bool(crit_rel_improv >= 0.20),
        },
    }
    all_pass = all(g["pass"] for g in gates.values())

    out_dir.mkdir(parents=True, exist_ok=True)
    ckpt_path = out_dir / "condition_head_step0.pt"
    torch.save(
        {
            "condition_head": best_state,
            "d_model": int(dec_global_h.shape[1]),
            "hidden_dim": 128,
            "probe_dim": V106_PROBE_DIM,
            "best_val_loss": best_val_loss,
            "gates": gates,
            "all_pass": all_pass,
        },
        ckpt_path,
    )

    report = {
        "dataset_meta": meta,
        "split": {
            "games_train": len(tr_games),
            "games_val": len(va_games),
            "games_test": len(te_games),
            "decs_train": len(dec_tr),
            "decs_val": len(dec_va),
            "decs_test": len(dec_te),
            "crit_train": int(dec_is_crit[dec_tr].sum()),
            "crit_val": int(dec_is_crit[dec_va].sum()),
            "crit_test": int(dec_is_crit[dec_te].sum()),
        },
        "interaction_I_FR": {
            "count": int(len(i_fr)),
            "mean": float(i_fr.mean()) if len(i_fr) else 0.0,
            "pos_frac": float((i_fr > 0.5).mean()) if len(i_fr) else 0.0,
        },
        "train_elapsed_sec": time.perf_counter() - t_train0,
        "test_metrics": te_metrics,
        "val_metrics": va_metrics,
        "baseline_zero_test": base_zero_te,
        "baseline_grouped_test": base_grp_te,
        "gates": gates,
        "all_pass": all_pass,
    }
    report_path = out_dir / "step0_report.json"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    print("\n================ V10.6 STEP 0 HELD-OUT TEST REPORT ================")
    print(f"All-Zero Baseline  | MAE_all={base_zero_te['mae_all']:.4f} | MAE_crit={base_zero_te['mae_crit']:.4f} | MAE_nz={base_zero_te['mae_nonzero']:.4f}")
    print(f"Grouped Baseline   | MAE_all={base_grp_te['mae_all']:.4f} | MAE_crit={base_grp_te['mae_crit']:.4f} | MAE_nz={base_grp_te['mae_nonzero']:.4f} | Rank={base_grp_te['rank_acc_all']*100:.2f}% | AUROC={base_grp_te['auroc_all']:.4f}")
    print(f"ConditionHead (u800)| MAE_all={te_metrics['mae_all']:.4f} | MAE_crit={te_metrics['mae_crit']:.4f} | MAE_nz={te_metrics['mae_nonzero']:.4f} | Rank={te_metrics['rank_acc_all']*100:.2f}% (crit {te_metrics['rank_acc_crit']*100:.2f}%) | AUROC={te_metrics['auroc_all']:.4f} (crit {te_metrics['auroc_crit']:.4f})")
    print("-------------------------------------------------------------------")
    for k, g in gates.items():
        status = "PASS" if g["pass"] else "FAIL"
        print(f"  [{status}] {k:32s} = {g['value']:.4f} (threshold {g['threshold']})")
    print("-------------------------------------------------------------------")
    for name, d in te_metrics["per_dim"].items():
        print(f"  Dim {name:8s}: MAE={d['mae']:.4f}  r={d['r']:.4f}  nz={d['nonzero_frac']*100:5.1f}%  n={d['count']}")
    print(f"================ VERDICT: {'STEP 0 PASS' if all_pass else 'STEP 0 FAIL'} ================\n", flush=True)
    return report


def main() -> None:
    p = argparse.ArgumentParser(description="V10.6 Step 0 Offline Condition Probe Collector & Verifier")
    p.add_argument("--target-games", type=int, default=1000)
    p.add_argument("--min-decisions", type=int, default=20000)
    p.add_argument("--min-critical", type=int, default=500)
    p.add_argument("--max-games", type=int, default=3000)
    p.add_argument("--lanes", type=int, default=16)
    p.add_argument("--procs", type=int, default=4)
    p.add_argument("--threads", type=int, default=4)
    p.add_argument("--seed", type=int, default=20261223)
    p.add_argument("--roach-temp", type=float, default=1.0)
    p.add_argument("--epochs", type=int, default=35)
    p.add_argument("--lr", type=float, default=1e-3)
    p.add_argument("--beta", type=float, default=0.02)
    p.add_argument("--out-dir", type=Path, default=_REPO_ROOT / "artifacts" / "v106_step0")
    p.add_argument("--skip-collect", action="store_true")
    args = p.parse_args()

    dll = _REPO_ROOT / "tools" / "decksearch" / "bin" / "Release" / "net10.0" / "DeckSearch.dll"
    u800 = _REPO_ROOT / "artifacts" / "v10_all14_u800_final.pt"
    dataset_npz = args.out_dir / "step0_dataset.npz"

    if not args.skip_collect or not dataset_npz.exists():
        if args.procs <= 1:
            torch.set_num_threads(args.threads)
            collect_step0_dataset(
                dll=dll,
                u800_path=u800,
                out_npz=dataset_npz,
                target_games=args.target_games,
                min_decisions=args.min_decisions,
                min_critical=args.min_critical,
                max_games=args.max_games,
                lanes=args.lanes,
                base_seed=args.seed,
                roach_temp=args.roach_temp,
            )
        else:
            args.out_dir.mkdir(parents=True, exist_ok=True)
            t_all = time.perf_counter()
            shard_cfgs = []
            shard_paths = []
            for si in range(args.procs):
                sp = args.out_dir / f"step0_shard_{si}.npz"
                shard_paths.append(sp)
                shard_cfgs.append(
                    {
                        "dll": str(dll),
                        "u800_path": str(u800),
                        "out_npz": str(sp),
                        "target_games": math.ceil(args.target_games / args.procs),
                        "min_decisions": math.ceil(args.min_decisions / args.procs),
                        "min_critical": math.ceil(args.min_critical / args.procs),
                        "max_games": math.ceil(args.max_games / args.procs),
                        "lanes": args.lanes,
                        "base_seed": args.seed + si * 1000003,
                        "roach_temp": args.roach_temp,
                        "threads": args.threads,
                        "cs_workers": 2,
                        "shard_tag": f"S{si}",
                    }
                )
            with ProcessPoolExecutor(max_workers=args.procs) as ex:
                list(ex.map(_collect_shard_worker, shard_cfgs))
            merge_step0_shards(shard_paths, dataset_npz)
            print(f"[Step0-Parallel] total wall time={time.perf_counter() - t_all:.1f}s", flush=True)

    train_and_evaluate_step0(
        dataset_npz=dataset_npz,
        out_dir=args.out_dir,
        epochs=args.epochs,
        lr=args.lr,
        beta=args.beta,
        seed=args.seed,
    )


if __name__ == "__main__":
    main()
