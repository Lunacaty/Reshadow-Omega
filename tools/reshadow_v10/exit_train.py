"""Reshadow V10.5 Full GPU Gumbel-ExIt + Pure MC WDL + 3 Hindsight Aux Trainer.

Built directly on top of V10's proven SHM V10Client, Gate 0, PFSP, and paired-seed
infrastructure (zero reinvented wire protocols!).

Key capabilities:
  1. 12M 6-layer V105Model (d=384, L=6, ff=1024, rule=96) with Token Type Emb,
     Attention-Pooled SwiGLU bounded WDL Value Head (v in [-1, +1]), and 3 hindsight
     aux heads (rem_turns, opp_next_turn_face_dmg radar, own_future_max_burst radar).
  2. gamma = 1.0 Pure Monte-Carlo WDL Cross-Entropy (zero step-discount bias against
     slow combo decks like Roach!).
  3. Phase A (--search-k 0): Fast 256-lane SHM paired-seed (pair_group=2) self-play
     with symmetric 4/4 exact lethal unlock (LETHAL_BOTH=1) for rapid literacy + WDL
     value + threat/burst radar bootstrap.
  4. Phase B (--search-k 4, SANDBOX_GROUP=5): Native C# batched GPU Gumbel-ExIt!
     Expands top-K=4 Gumbel candidates per real lane onto 4 fog-safe determinized
     sandbox lanes (Common Random Numbers!), evaluates ALL L*4 children in ONE GPU
     forward pass, computes exact Gumbel Completed-Q improved policy pi_improved,
     and distills pi_improved via Cross-Entropy into the policy head!
  5. Supports focused 2-deck crucible (--matchup-pair 8,4 for Roach vs Spellboost Rune)
     as well as full 14-deck training (omit --matchup-pair).
"""
from __future__ import annotations

import argparse
from contextlib import nullcontext
from dataclasses import dataclass
import json
import math
import os
from pathlib import Path
import time
from typing import Optional

import numpy as np
import torch
import torch.nn.functional as F

from tools.reshadow_v9.rule_tree import RuleProgram
from tools.reshadow_v9.schema import V9RuleGraphData

from .client import V10Client, collate_v10_frames, resolve_transport
from .model import V10ModelConfig
from .ppo_train import (
    PFSPSnapshotPool,
    build_shuffled_matchups,
    compute_entropy_coef,
    compute_lr,
    load_model_export,
)
from .v105_wdl import (
    V105_CHECKPOINT_FORMAT,
    V105Model,
    load_v10_or_v105,
    make_v105_large_config,
)


@dataclass
class ExItSample:
    frame: dict
    action: int
    old_logp: float
    outcome_class: int            # 0 = loss, 1 = draw, 2 = win (from acting seat)
    rem_turns_norm: float         # (terminal_turn - cur_turn) / 12.0, clamped [0, 2]
    opp_next_dmg_norm: float      # opponent next-turn damage taken / 20.0, clamped [0, 1.5]
    own_future_burst_norm: float  # actor's max future single-turn face dmg / 20.0, clamped [0, 1.5]
    search_policy: Optional[np.ndarray] = None  # [n_opts] Gumbel-ExIt improved target policy
    adv: float = 0.0
    sample_weight: float = 1.0


def build_pair_matchups(lanes: int, deck_a: int, deck_b: int, seed: int, pair_group: int = 1, sandbox_group: int = 1, n_decks: int = 14, include_mirrors: bool = False):
    """Balanced matchups for focused 2-deck crucible (50% A vs B + optional 25% A mirror + 25% B mirror)."""
    # Cell encoding in V9MatchWorld: cell = 2 * (d0 * n_decks + d1) + first_player
    cells = [
        2 * (deck_a * n_decks + deck_b) + 0,
        2 * (deck_a * n_decks + deck_b) + 1,
        2 * (deck_b * n_decks + deck_a) + 0,
        2 * (deck_b * n_decks + deck_a) + 1,
    ]
    if include_mirrors:
        cells.extend([
            2 * (deck_a * n_decks + deck_a) + 0,
            2 * (deck_a * n_decks + deck_a) + 1,
            2 * (deck_b * n_decks + deck_b) + 0,
            2 * (deck_b * n_decks + deck_b) + 1,
        ])
    n_cells = len(cells)
    out = []
    stride = max(1, sandbox_group)
    for i in range(lanes):
        real_idx = i // stride
        group_idx = real_idx // max(1, pair_group)
        cell = cells[group_idx % n_cells]
        lane_seed = int(((seed + group_idx * 2654435761) & 0x7FFFFFFF) or 1)
        out.append((cell, lane_seed, -1))
    return out


def seal_mc_episode(episode_steps: list[dict], winner: int, sample_weight: float = 1.0) -> list[ExItSample]:
    """Converts a finished episode into Pure MC WDL (gamma=1.0) + 3 hindsight aux targets."""
    if winner not in (-1, 0, 1) or not episode_steps:
        return []

    # 1. Extract per-(seat, turn) start/min leader life from public global_vec[1]=own_hp/20, [2]=opp_hp/20
    # Track life of each seat (0 and 1) at each chronological step
    n = len(episode_steps)
    life0 = np.zeros(n, dtype=np.float32)
    life1 = np.zeros(n, dtype=np.float32)
    turns = np.zeros(n, dtype=np.int32)
    seats = np.zeros(n, dtype=np.int32)
    for idx, st in enumerate(episode_steps):
        fr = st["frame"]
        obs = fr["observation"]
        g = obs["global_vec"]
        s = int(fr["seat"])
        seats[idx] = s
        turns[idx] = int(obs["turn"])
        if s == 0:
            life0[idx] = float(g[1]) * 20.0
            life1[idx] = float(g[2]) * 20.0
        else:
            life1[idx] = float(g[1]) * 20.0
            life0[idx] = float(g[2]) * 20.0

    # Account for terminal lethal blow on the final step
    final_l0 = 0.0 if winner == 1 else float(life0[-1])
    final_l1 = 0.0 if winner == 0 else float(life1[-1])
    terminal_turn = int(turns.max())

    # Compute face damage dealt during each contiguous turn segment (seat, turn)
    # Segment k = [seg_start, seg_end) where active seat & turn are constant
    segs: list[tuple[int, int, int, int, float]] = []  # (seat, turn, start, end, face_dmg_dealt_to_opp)
    i = 0
    while i < n:
        s = int(seats[i])
        t = int(turns[i])
        j = i + 1
        while j < n and int(seats[j]) == s and int(turns[j]) == t:
            j += 1
        opp_before = float(life1[i] if s == 0 else life0[i])
        if j < n:
            opp_after = float(life1[j] if s == 0 else life0[j])
        else:
            opp_after = final_l1 if s == 0 else final_l0
        dmg_dealt = max(0.0, opp_before - opp_after)
        segs.append((s, t, i, j, dmg_dealt))
        i = j

    # For each segment k:
    #   - opp_next_dmg = face_dmg_dealt by the NEXT segment belonging to (1 - s)
    #   - own_future_burst = max face_dmg_dealt over all segments >= k belonging to s
    step_opp_next = np.zeros(n, dtype=np.float32)
    step_own_burst = np.zeros(n, dtype=np.float32)
    n_seg = len(segs)
    for k, (s, t, a, b, _) in enumerate(segs):
        next_opp = 0.0
        for m in range(k + 1, n_seg):
            if segs[m][0] == 1 - s:
                next_opp = segs[m][4]
                break
        max_burst = 0.0
        for m in range(k, n_seg):
            if segs[m][0] == s and segs[m][4] > max_burst:
                max_burst = segs[m][4]
        step_opp_next[a:b] = min(1.5, next_opp / 20.0)
        step_own_burst[a:b] = min(1.5, max_burst / 20.0)

    out: list[ExItSample] = []
    for idx, st in enumerate(episode_steps):
        seat = int(seats[idx])
        if winner == -1:
            cls = 1
            mc_ret = 0.0
        elif winner == seat:
            cls = 2
            mc_ret = 1.0
        else:
            cls = 0
            mc_ret = -1.0
        rem = max(0.0, min(2.0, (float(terminal_turn) - float(turns[idx])) / 12.0))
        out.append(
            ExItSample(
                frame=st["frame"],
                action=int(st["action"]),
                old_logp=float(st["old_logp"]),
                outcome_class=cls,
                rem_turns_norm=rem,
                opp_next_dmg_norm=float(step_opp_next[idx]),
                own_future_burst_norm=float(step_own_burst[idx]),
                search_policy=st.get("search_policy"),
                adv=mc_ret - float(st["old_value"]),
                sample_weight=float(sample_weight),
            )
        )
    return out


def compute_v105_exit_loss(
    model: V105Model,
    graph: V9RuleGraphData,
    samples: list[ExItSample],
    device: torch.device,
    *,
    rule_count: int,
    value_only: bool = False,
    clip: float = 0.2,
    entropy_coef: float = 0.005,
    wdl_coef: float = 1.0,
    aux_coef: float = 0.20,
    kl_ref_model: Optional[torch.nn.Module] = None,
    kl_coef: float = 0.0,
    use_bf16: bool = False,
) -> dict[str, torch.Tensor]:
    """Single-minibatch V10.5 ExIt loss (Pure MC WDL + 3 Aux + Gumbel-ExIt CE / MC-PPO)."""
    amp_ctx = (
        torch.autocast(device_type="cuda", dtype=torch.bfloat16)
        if (use_bf16 and device.type == "cuda")
        else nullcontext()
    )
    batch = collate_v10_frames(
        [s.frame for s in samples],
        device,
        rule_count=rule_count,
        max_recent_events=model.cfg.max_recent_events,
    )
    with amp_ctx:
        out = model(graph, batch, use_rule_cache=False)

    wdl_logits = out["wdl_logits"].float()
    wdl_probs = out["wdl_probs"].float()
    value = out["value"].float()
    aux_pred = out["aux_pred"].float()

    y_cls = torch.tensor([s.outcome_class for s in samples], dtype=torch.long, device=device)
    wdl_loss = F.cross_entropy(wdl_logits, y_cls)

    y_win = y_cls.float() * 0.5
    p_win = wdl_probs[:, 2] + 0.5 * wdl_probs[:, 1]
    brier = F.mse_loss(p_win, y_win)

    aux_target = torch.tensor(
        [[s.rem_turns_norm, s.opp_next_dmg_norm, s.own_future_burst_norm] for s in samples],
        dtype=torch.float32,
        device=device,
    )
    aux_loss = F.smooth_l1_loss(aux_pred[:, :3], aux_target)
    dmg_mae = (aux_pred[:, 1] - aux_target[:, 1]).abs().mean() * 20.0
    burst_mae = (aux_pred[:, 2] - aux_target[:, 2]).abs().mean() * 20.0

    if value_only:
        zero = torch.zeros((), dtype=torch.float32, device=device)
        total = wdl_coef * wdl_loss + aux_coef * aux_loss
        return {
            "loss": total,
            "wdl_loss": wdl_loss,
            "aux_loss": aux_loss,
            "brier": brier,
            "dmg_mae": dmg_mae,
            "burst_mae": burst_mae,
            "policy_loss": zero,
            "entropy": zero,
            "kl": zero,
            "value_abs_max": value.abs().max(),
        }

    logp_mat = out["option_log_probs"].float()
    opt_valid = out["option_valid"]
    safe_logp = torch.where(opt_valid, logp_mat, torch.zeros_like(logp_mat))
    probs = torch.where(opt_valid, logp_mat.exp(), torch.zeros_like(logp_mat))
    ent = -(probs * safe_logp).sum(dim=-1).mean()

    B, O = logp_mat.shape
    weights = torch.tensor([s.sample_weight for s in samples], dtype=torch.float32, device=device)
    has_search = torch.tensor([s.search_policy is not None for s in samples], dtype=torch.bool, device=device)

    per_row_policy = torch.zeros(B, dtype=torch.float32, device=device)
    if bool(has_search.any()):
        pi_t = torch.zeros((B, O), dtype=torch.float32, device=device)
        for bi, s in enumerate(samples):
            if s.search_policy is not None:
                n_o = min(O, len(s.search_policy))
                pi_t[bi, :n_o] = torch.as_tensor(s.search_policy[:n_o], dtype=torch.float32, device=device)
        pi_t = pi_t * opt_valid.float()
        pi_t = pi_t / pi_t.sum(dim=-1, keepdim=True).clamp_min(1e-8)
        ce_row = -(pi_t * safe_logp).sum(dim=-1)
        per_row_policy = torch.where(has_search, ce_row, per_row_policy)

    if bool((~has_search).any()):
        act_t = torch.tensor([s.action for s in samples], dtype=torch.long, device=device)
        selected = logp_mat.gather(1, act_t.unsqueeze(1)).squeeze(1)
        old = torch.tensor([s.old_logp for s in samples], dtype=torch.float32, device=device)
        adv = torch.tensor([s.adv for s in samples], dtype=torch.float32, device=device)
        ppo_mask = ~has_search
        adv_sub = adv[ppo_mask]
        if adv_sub.numel() > 1:
            adv_mean = adv_sub.mean()
            adv_std = adv_sub.std(unbiased=False).clamp_min(1e-6)
            adv = (adv - adv_mean) / adv_std
        ratio = (selected - old).clamp(-20.0, 20.0).exp()
        ppo_row = -torch.minimum(ratio * adv, ratio.clamp(1.0 - clip, 1.0 + clip) * adv)
        per_row_policy = torch.where(ppo_mask, ppo_row, per_row_policy)

    policy_loss = (per_row_policy * weights).sum() / weights.sum().clamp_min(1e-6)

    if kl_ref_model is not None and kl_coef > 0.0:
        with torch.no_grad(), amp_ctx:
            ref_out = kl_ref_model(graph, batch, use_rule_cache=True)
        ref_logp = ref_out["option_log_probs"].float()
        safe_ref = torch.where(opt_valid, ref_logp, torch.zeros_like(ref_logp))
        kl_val = (probs * (safe_logp - safe_ref)).sum(dim=-1).clamp_min(0.0).mean()
    else:
        kl_val = torch.zeros((), dtype=torch.float32, device=device)

    total = policy_loss + wdl_coef * wdl_loss + aux_coef * aux_loss - entropy_coef * ent + float(kl_coef) * kl_val
    return {
        "loss": total,
        "wdl_loss": wdl_loss,
        "aux_loss": aux_loss,
        "brier": brier,
        "dmg_mae": dmg_mae,
        "burst_mae": burst_mae,
        "policy_loss": policy_loss,
        "entropy": ent,
        "kl": kl_val,
        "value_abs_max": value.abs().max(),
    }


def save_v105_checkpoint(
    path: Path,
    model: V105Model,
    optimizer: Optional[torch.optim.Optimizer],
    *,
    update: int,
    seed_cursor: int,
    total_games: int,
    rules_digest: str,
    extra: Optional[dict] = None,
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "format": V105_CHECKPOINT_FORMAT,
        "cfg": model.cfg.__dict__,
        "v105_cfg": {
            "value_hidden_dim": model.value_hidden_dim,
            "value_queries": model.value_queries,
            "aux_dim": model.aux_dim,
            "use_token_type_emb": model.use_token_type_emb,
        },
        "rules_digest": rules_digest,
        "update": int(update),
        "seed_cursor": int(seed_cursor),
        "total_games": int(total_games),
        "model": model.state_dict(),
        "optimizer": optimizer.state_dict() if optimizer is not None else None,
    }
    if extra:
        payload.update(extra)
    tmp = path.with_suffix(".pt.tmp")
    torch.save(payload, tmp)
    tmp.replace(path)


@torch.inference_mode()
def _infer_chunked(model: V105Model, graph: V9RuleGraphData, frames: list[dict], device: torch.device, rule_count: int, use_bf16: bool, micro_batch: int = 256):
    amp_ctx = torch.autocast(device_type="cuda", dtype=torch.bfloat16) if (use_bf16 and device.type == "cuda") else nullcontext()
    all_logits: list[torch.Tensor] = []
    all_values: list[float] = []
    for off in range(0, len(frames), micro_batch):
        sub = frames[off : off + micro_batch]
        batch = collate_v10_frames(sub, device, rule_count=rule_count, max_recent_events=model.cfg.max_recent_events)
        with amp_ctx:
            out = model(graph, batch, use_rule_cache=True)
        lg = out["logits"].float().cpu()
        vs = out["value"].float().cpu().tolist()
        for bi, f in enumerate(sub):
            all_logits.append(lg[bi, : len(f["options"])])
            all_values.append(float(vs[bi]))
    return all_logits, all_values


def collect_exit(
    client: V10Client,
    model: V105Model,
    graph: V9RuleGraphData,
    device: torch.device,
    *,
    required_steps: int,
    max_ticks: int,
    rng: np.random.Generator,
    use_bf16: bool,
    search_k: int = 0,
    sandbox_group: int = 1,
    gumbel_c_scale: float = 2.5,
    search_prob: float = 1.0,
    pair_group: int = 1,
    pair_mixed_boost: float = 2.0,
    pair_alt_temp: float = 1.15,
    pending: list[list[dict]],
    pair_pending_eps: dict,
    pfsp_pool: Optional[PFSPSnapshotPool] = None,
    lane_assignments: Optional[list] = None,
    stage2_active: bool = False,
) -> tuple[list[ExItSample], dict]:
    """Collects trajectories via SHM V10Client — supporting both fast Phase A (search_k=0)
    and Batched GPU Gumbel-ExIt Phase B (search_k=4, sandbox_group=5)."""
    model.eval()
    rule_count = int(graph.rule_to_node.numel())
    n_lanes = client.count
    stride = max(1, sandbox_group) if search_k > 0 else 1
    real_lanes = list(range(0, n_lanes, stride))
    sealed: list[ExItSample] = []

    deck_stats: dict[int, list[int]] = {}  # deck -> [wins, losses, draws] (non-mirror only so WR isn't diluted!)
    zero_stats = [0, 0, 0, 0]  # [total_zero_inst, held_past, ge2, games_d8]
    total_games = 0
    invalid_games = 0
    search_steps = 0
    ticks = 0

    def _record_completed_real_lane(r_idx: int, frame: dict):
        nonlocal total_games, invalid_games
        outcome = int(frame["outcome"])
        if outcome == -2:
            return
        ep_buf = pending[r_idx]
        pending[r_idx] = []
        if outcome not in (-1, 0, 1):
            invalid_games += 1
            return
        total_games += 1
        op = frame.get("operating_telemetry")
        if op is not None and len(op) >= 19:
            d0, d1 = int(op[0]), int(op[1])
            for seat_i, dk in ((0, d0), (1, d1)):
                if d0 != d1:
                    st = deck_stats.setdefault(dk, [0, 0, 0])
                    if outcome == -1:
                        st[2] += 1
                    elif outcome == seat_i:
                        st[0] += 1
                    else:
                        st[1] += 1
                if dk == 8:
                    c_off = 3 + seat_i * 8
                    zero_stats[0] += int(op[c_off + 0])
                    zero_stats[1] += int(op[c_off + 1])
                    zero_stats[2] += int(op[c_off + 2])
                    zero_stats[3] += 1

        if not ep_buf:
            return
        # Paired-seed variance cancellation when pair_group == 2
        if pair_group == 2 and search_k == 0:
            gid = (r_idx // stride) // 2
            sib = (r_idx // stride) % 2
            ep_id = int(frame["episode"]) - 1
            key = (gid, ep_id)
            if key not in pair_pending_eps:
                pair_pending_eps[key] = (sib, ep_buf, outcome)
                if len(pair_pending_eps) > 1024:
                    oldest = next(iter(pair_pending_eps))
                    _, obuf, oout = pair_pending_eps.pop(oldest)
                    sealed.extend(seal_mc_episode(obuf, oout, sample_weight=1.0))
            else:
                _, obuf, oout = pair_pending_eps.pop(key)
                w = float(pair_mixed_boost) if (outcome != oout) else 1.0
                sealed.extend(seal_mc_episode(obuf, oout, sample_weight=w))
                sealed.extend(seal_mc_episode(ep_buf, outcome, sample_weight=w))
        else:
            sealed.extend(seal_mc_episode(ep_buf, outcome, sample_weight=1.0))

    while len(sealed) < required_steps and ticks < max_ticks:
        ticks += 1
        frames = client.frames
        # First harvest any newly completed real episodes
        for r_idx in real_lanes:
            _record_completed_real_lane(r_idx, frames[r_idx])
        if len(sealed) >= required_steps:
            break

        # Evaluate ALL real lanes in ONE batched GPU pass
        r_frames = [frames[r_idx] for r_idx in real_lanes]
        r_logits, r_vals = _infer_chunked(model, graph, r_frames, device, rule_count, use_bf16)

        if search_k <= 0 or stride <= 1:
            # Fast Phase A: direct temperature sampling (paired alt lane gets higher temp for exploration!)
            acts = np.zeros(n_lanes, dtype=np.int32)
            for li, r_idx in enumerate(real_lanes):
                lg = r_logits[li]
                n_o = int(lg.numel())
                if n_o <= 1:
                    a = 0
                    lp = 0.0
                else:
                    temp = pair_alt_temp if (pair_group == 2 and (r_idx % 2 == 1)) else 1.0
                    probs = F.softmax(lg / temp, dim=-1).numpy()
                    probs = probs / probs.sum()
                    a = int(rng.choice(n_o, p=probs))
                    lp = float(F.log_softmax(lg, dim=-1)[a].item())
                acts[r_idx] = a
                if n_o > 1:
                    pending[r_idx].append({
                        "frame": frames[r_idx],
                        "action": a,
                        "old_logp": lp,
                        "old_value": r_vals[li],
                        "search_policy": None,
                    })
            client.step(acts)
            continue

        # Phase B: Batched GPU Gumbel-ExIt!
        # Identify which real lanes run Gumbel lookahead on this tick
        k_max = min(search_k, stride - 1)
        search_lanes: list[tuple[int, int, list[int], np.ndarray, torch.Tensor, float]] = []
        direct_acts: dict[int, tuple[int, float, Optional[np.ndarray]]] = {}

        for li, r_idx in enumerate(real_lanes):
            fr = frames[r_idx]
            lg = r_logits[li]
            n_o = int(lg.numel())
            is_main_root = (
                n_o >= 2
                and int(fr["observation"].get("turn", 0)) >= 1
                and len(fr.get("prefix", ())) == 0
                and not bool(fr["observation"].get("is_choice_prompt", False))
            )
            if is_main_root and (search_prob >= 1.0 or rng.random() < search_prob):
                # Sample Gumbel(0,1) noise & pick Top-K candidates
                u = rng.uniform(1e-6, 1.0 - 1e-6, size=n_o).astype(np.float32)
                gumbel = -np.log(-np.log(u))
                lg_np = lg.numpy()
                score = gumbel + lg_np
                k_use = min(k_max, n_o)
                top_idx = np.argpartition(-score, k_use - 1)[:k_use]
                top_idx = top_idx[np.argsort(-score[top_idx])].tolist()
                search_lanes.append((li, r_idx, top_idx, gumbel, lg, r_vals[li]))
            else:
                if n_o <= 1:
                    a, lp = 0, 0.0
                else:
                    probs = F.softmax(lg, dim=-1).numpy()
                    probs = probs / probs.sum()
                    a = int(rng.choice(n_o, p=probs))
                    lp = float(F.log_softmax(lg, dim=-1)[a].item())
                direct_acts[r_idx] = (a, lp, None)

        if search_lanes:
            # 1) Clone real lanes -> sandbox lanes via -3 (instant fog-safe CRN clone in C#!)
            cmd_clone = np.full(n_lanes, -2, dtype=np.int32)
            for _, r_idx, top_idx, _, _, _ in search_lanes:
                for k_i in range(len(top_idx)):
                    cmd_clone[r_idx + 1 + k_i] = -3
            client.step(cmd_clone)

            # 2) Execute all K candidate options across all search lanes in parallel!
            cmd_exp = np.full(n_lanes, -2, dtype=np.int32)
            active_sb: list[tuple[int, int, int, int]] = []  # (search_pos, k_i, sb_lane, root_seat)
            for s_pos, (_, r_idx, top_idx, _, _, _) in enumerate(search_lanes):
                root_seat = int(frames[r_idx]["seat"])
                for k_i, opt_idx in enumerate(top_idx):
                    sb_lane = r_idx + 1 + k_i
                    cmd_exp[sb_lane] = int(opt_idx)
                    active_sb.append((s_pos, k_i, sb_lane, root_seat))
            sb_frames = client.step(cmd_exp)
            done_sb_frames: dict[int, dict] = {}
            for _, _, sb_lane, _ in active_sb:
                if int(sb_frames[sb_lane]["outcome"]) != -2:
                    done_sb_frames[sb_lane] = sb_frames[sb_lane]

            # 3) If any sandbox child landed on an intermediate AR prefix / pending choice, finish up to 2 greedy sub-steps
            for _sub in range(2):
                need_sub = []
                for _, _, sb_lane, _ in active_sb:
                    if sb_lane in done_sb_frames:
                        continue
                    sfr = sb_frames[sb_lane]
                    if int(sfr["outcome"]) == -2 and (
                        len(sfr.get("prefix", ())) > 0 or bool(sfr["observation"].get("is_choice_prompt", False))
                    ):
                        need_sub.append(sb_lane)
                if not need_sub:
                    break
                sub_lgs, _ = _infer_chunked(model, graph, [sb_frames[s] for s in need_sub], device, rule_count, use_bf16)
                cmd_sub = np.full(n_lanes, -2, dtype=np.int32)
                for s_i, sb_lane in enumerate(need_sub):
                    cmd_sub[sb_lane] = int(sub_lgs[s_i].argmax().item()) if sub_lgs[s_i].numel() > 0 else 0
                sb_frames = client.step(cmd_sub)
                for sb_lane in need_sub:
                    if int(sb_frames[sb_lane]["outcome"]) != -2:
                        done_sb_frames[sb_lane] = sb_frames[sb_lane]

            # 4) Single batched GPU Value evaluation over ALL non-terminal sandbox children!
            eval_sb_lanes = [sb_lane for _, _, sb_lane, _ in active_sb if sb_lane not in done_sb_frames and int(sb_frames[sb_lane]["outcome"]) == -2]
            sb_val_map: dict[int, float] = {}
            if eval_sb_lanes:
                _, sb_vals = _infer_chunked(model, graph, [sb_frames[s] for s in eval_sb_lanes], device, rule_count, use_bf16)
                for sb_lane, v_c in zip(eval_sb_lanes, sb_vals):
                    sb_val_map[sb_lane] = float(v_c)

            # 5) Compute Gumbel AlphaZero Completed-Q improved policy pi_improved & chosen action a*!
            q_by_search: list[list[float]] = [[0.0] * len(sl[2]) for sl in search_lanes]
            for s_pos, k_i, sb_lane, root_seat in active_sb:
                sfr = done_sb_frames.get(sb_lane, sb_frames[sb_lane])
                out_c = int(sfr["outcome"])
                if out_c in (-1, 0, 1):
                    q_val = 0.0 if out_c == -1 else (1.0 if out_c == root_seat else -1.0)
                elif out_c != -2:
                    q_val = search_lanes[s_pos][5]  # invalid fallback -> root value
                else:
                    v_c = sb_val_map.get(sb_lane, 0.0)
                    q_val = v_c if int(sfr["seat"]) == root_seat else -v_c
                q_by_search[s_pos][k_i] = float(q_val)

            for s_pos, (_, r_idx, top_idx, gumbel, lg, v_root) in enumerate(search_lanes):
                n_o = int(lg.numel())
                lg_np = lg.numpy().astype(np.float32)
                q_completed = np.full(n_o, float(v_root), dtype=np.float32)
                for k_i, opt_idx in enumerate(top_idx):
                    q_completed[opt_idx] = q_by_search[s_pos][k_i]
                sigma_q = gumbel_c_scale * (q_completed - float(v_root))
                imp_logits = lg_np + sigma_q
                imp_logits -= imp_logits.max()
                pi_imp = np.exp(imp_logits)
                pi_imp /= max(1e-8, float(pi_imp.sum()))

                # Pick action maximizing Gumbel + logits + sigma(Q) among explored Top-K!
                best_k = max(range(len(top_idx)), key=lambda k_i: float(gumbel[top_idx[k_i]] + lg_np[top_idx[k_i]] + sigma_q[top_idx[k_i]]))
                chosen_a = int(top_idx[best_k])
                lp = float(F.log_softmax(lg, dim=-1)[chosen_a].item())
                direct_acts[r_idx] = (chosen_a, lp, pi_imp)
                search_steps += 1

        # 6) Commit chosen actions on all real lanes (sandbox lanes stay paused with -2)
        cmd_real = np.full(n_lanes, -2, dtype=np.int32)
        for li, r_idx in enumerate(real_lanes):
            a, lp, pi_imp = direct_acts[r_idx]
            cmd_real[r_idx] = a
            if len(frames[r_idx]["options"]) > 1:
                pending[r_idx].append({
                    "frame": frames[r_idx],
                    "action": a,
                    "old_logp": lp,
                    "old_value": r_vals[li],
                    "search_policy": pi_imp,
                })
        client.step(cmd_real)

    summary = {
        "valid_games": total_games,
        "invalid_games": invalid_games,
        "sealed_steps": len(sealed),
        "search_steps": search_steps,
        "ticks": ticks,
        "deck_stats": {str(k): v for k, v in sorted(deck_stats.items())},
        "d8_zero": {
            "inst": zero_stats[0],
            "held": zero_stats[1],
            "ge2": zero_stats[2],
            "games": zero_stats[3],
            "zhold_pct": round(100.0 * zero_stats[1] / max(1, zero_stats[0]), 2),
        },
    }
    return sealed, summary


def optimize_exit(
    model: V105Model,
    graph: V9RuleGraphData,
    optimizer: torch.optim.Optimizer,
    samples: list[ExItSample],
    device: torch.device,
    rng: np.random.Generator,
    *,
    epochs: int,
    batch_size: int,
    micro_batch_size: int = 256,
    clip: float,
    entropy_coef: float,
    wdl_coef: float,
    aux_coef: float,
    use_bf16: bool,
    grad_clip: float = 1.0,
    value_only: bool = False,
    kl_ref_model: Optional[torch.nn.Module] = None,
    kl_coef: float = 0.0,
) -> dict:
    model.train()
    model.invalidate_rule_cache()
    rule_count = int(graph.rule_to_node.numel())
    if value_only:
        for name, p in model.named_parameters():
            p.requires_grad_(name.startswith("wdl_value_head."))
    else:
        for p in model.parameters():
            p.requires_grad_(True)

    acc = {"loss": 0.0, "wdl_loss": 0.0, "aux_loss": 0.0, "brier": 0.0, "dmg_mae": 0.0, "burst_mae": 0.0, "policy_loss": 0.0, "entropy": 0.0, "kl": 0.0, "value_abs_max": 0.0}
    steps = 0
    mbs = max(1, min(int(micro_batch_size), int(batch_size)))
    try:
        for _ in range(epochs):
            order = rng.permutation(len(samples))
            for off in range(0, len(order), batch_size):
                ii = order[off : off + batch_size]
                n_big = len(ii)
                optimizer.zero_grad(set_to_none=True)
                for m_off in range(0, n_big, mbs):
                    sub_ii = ii[m_off : m_off + mbs]
                    mb = [samples[int(i)] for i in sub_ii]
                    frac = float(len(sub_ii)) / float(n_big)
                    res = compute_v105_exit_loss(
                        model, graph, mb, device,
                        rule_count=rule_count,
                        value_only=value_only,
                        clip=clip,
                        entropy_coef=entropy_coef,
                        wdl_coef=wdl_coef,
                        aux_coef=aux_coef,
                        kl_ref_model=kl_ref_model,
                        kl_coef=kl_coef,
                        use_bf16=use_bf16,
                    )
                    loss = res["loss"]
                    if not torch.isfinite(loss):
                        raise FloatingPointError("Non-finite V10.5 ExIt loss")
                    (loss * frac).backward()
                    for k in ("loss", "wdl_loss", "aux_loss", "brier", "dmg_mae", "burst_mae", "policy_loss", "entropy", "kl"):
                        acc[k] += float(res[k].detach()) * frac
                    acc["value_abs_max"] = max(acc["value_abs_max"], float(res["value_abs_max"].detach()))
                trainable = [p for p in model.parameters() if p.requires_grad]
                torch.nn.utils.clip_grad_norm_(trainable, grad_clip, error_if_nonfinite=True)
                optimizer.step()
                model.invalidate_rule_cache()
                steps += 1
    finally:
        for p in model.parameters():
            p.requires_grad_(True)

    d = max(1, steps)
    return {k: (round(v, 4) if k == "value_abs_max" else round(v / d, 5)) for k, v in acc.items()} | {"opt_steps": steps}


def run_local_smoke_test(checkpoint: Optional[str], graph_json: str, tree_json: str) -> None:
    """Fast (<3s) CPU verification of 12M V105Model + 3 Aux Heads + Gumbel-ExIt loss + save/load."""
    dev = torch.device("cpu")
    graph = V9RuleGraphData.from_json(Path(graph_json))
    graph.program = RuleProgram.read(Path(tree_json), graph.rules_digest, len(graph.rule_to_node))
    graph = graph.to(dev)
    rc = int(graph.rule_to_node.numel())

    t0 = time.perf_counter()
    model = V105Model(make_v105_large_config(), value_hidden_dim=768, value_queries=4, aux_dim=3, use_token_type_emb=True).to(dev)
    n_total = sum(p.numel() for p in model.parameters())
    n_wdl = sum(p.numel() for p in model.wdl_value_head.parameters())

    def _dummy_frame(seat: int, turn: int, hp_own: float, hp_opp: float) -> dict:
        g = np.zeros(98, dtype=np.float32)
        g[1] = hp_own / 20.0
        g[2] = hp_opp / 20.0
        return {
            "seat": seat,
            "opponent_prior": np.full(15, 1.0 / 15.0, dtype=np.float32),
            "min_select": 0,
            "max_select": 0,
            "turn_actions": 0,
            "observation": {
                "seat": seat,
                "turn": turn,
                "is_choice_prompt": False,
                "global_vec": g,
                "entity": np.zeros((2, 128), dtype=np.float32),
                "entity_rule": np.array([0, 1], dtype=np.int32),
                "event": np.zeros((1, 32), dtype=np.float32),
                "event_subject_rule": np.array([-1], dtype=np.int32),
                "event_target_rule": np.array([-1], dtype=np.int32),
                "legal": np.zeros((2, 36), dtype=np.float32),
                "action_rule": np.array([0, 1], dtype=np.int32),
                "product_rule": np.array([-1, -1], dtype=np.int32),
                "own_hand_rows": np.array([], dtype=np.int32),
                "own_hand_held_turns": np.array([], dtype=np.int32),
            },
            "prefix": [],
            "options": [
                {
                    "step": 0, "action_kind": 0, "entity_index": 0, "mode_id": -1,
                    "native_index": 0, "source_rule": 0, "target_rule": -1,
                    "product_rule": -1, "operator_rule": 0, "multiplicity": 1,
                    "is_chosen": False, "opt": np.zeros(16, dtype=np.float32),
                },
                {
                    "step": 0, "action_kind": 7, "entity_index": -1, "mode_id": -1,
                    "native_index": 1, "source_rule": -1, "target_rule": -1,
                    "product_rule": -1, "operator_rule": 1, "multiplicity": 1,
                    "is_chosen": False, "opt": np.zeros(16, dtype=np.float32),
                },
            ],
        }

    ep = [
        {"frame": _dummy_frame(0, 7, 20.0, 20.0), "action": 0, "old_logp": -0.5, "old_value": 0.1, "search_policy": np.array([0.85, 0.15], dtype=np.float32)},
        {"frame": _dummy_frame(1, 7, 17.0, 20.0), "action": 1, "old_logp": -0.7, "old_value": -0.1, "search_policy": np.array([0.10, 0.90], dtype=np.float32)},
        {"frame": _dummy_frame(0, 8, 20.0, 17.0), "action": 0, "old_logp": -0.3, "old_value": 0.4, "search_policy": None},
    ]
    samples = seal_mc_episode(ep, winner=0)
    assert abs(samples[1].opp_next_dmg_norm * 20.0 - 17.0) < 1e-3, f"Expected 17 dmg radar, got {samples[1].opp_next_dmg_norm*20}"
    assert abs(samples[0].own_future_burst_norm * 20.0 - 17.0) < 1e-3, f"Expected 17 burst radar, got {samples[0].own_future_burst_norm*20}"

    opt = torch.optim.AdamW(model.parameters(), lr=1e-4)
    m = compute_v105_exit_loss(model, graph, samples, dev, rule_count=rc, value_only=False)
    assert torch.isfinite(m["loss"]) and float(m["value_abs_max"]) <= 1.0001
    opt.zero_grad()
    m["loss"].backward()
    opt.step()

    tmp_ckpt = Path(graph_json).parent / "v105_12m_smoke.pt"
    save_v105_checkpoint(tmp_ckpt, model, opt, update=1, seed_cursor=1, total_games=1, rules_digest=graph.rules_digest)
    reloaded, _ = load_v10_or_v105(str(tmp_ckpt), dev)
    assert isinstance(reloaded, V105Model) and reloaded.cfg.n_layers == 6 and reloaded.cfg.d_model == 384
    tmp_ckpt.unlink(missing_ok=True)
    dt = time.perf_counter() - t0
    print(f"[V10.5 12M SMOKE PASS] dt={dt:.2f}s | total_params={n_total:,} (wdl_head={n_wdl:,}) | loss={float(m['loss']):.4f} |v|_max={float(m['value_abs_max']):.4f}<=1.0")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--smoke-test", action="store_true")
    p.add_argument("--checkpoint", default=None)
    p.add_argument("--graph", default=None)
    p.add_argument("--tree", default=None)
    p.add_argument("--dll", default=None)
    p.add_argument("--resume", default=None)
    p.add_argument("--out", default=None)
    p.add_argument("--metrics-out", default=None)
    p.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
    p.add_argument("--transport", choices=("auto", "shm", "pipe"), default="shm")
    p.add_argument("--seed", type=int, default=20261222)
    p.add_argument("--lanes", type=int, default=256)
    p.add_argument("--ticks", type=int, default=2048)
    p.add_argument("--min-steps", type=int, default=16384)
    p.add_argument("--updates", type=int, default=100)
    p.add_argument("--total-updates", type=int, default=300)
    p.add_argument("--lr", type=float, default=3.0e-4)
    p.add_argument("--min-lr", type=float, default=5.0e-5)
    p.add_argument("--warmup-updates", type=int, default=20)
    p.add_argument("--entropy-start", type=float, default=0.020)
    p.add_argument("--entropy-end", type=float, default=0.003)
    p.add_argument("--clip", type=float, default=0.20)
    p.add_argument("--epochs", type=int, default=2)
    p.add_argument("--batch-size", type=int, default=2048)
    p.add_argument("--micro-batch-size", type=int, default=256)
    p.add_argument("--wdl-coef", type=float, default=1.0)
    p.add_argument("--aux-coef", type=float, default=0.20)
    p.add_argument("--search-k", type=int, default=0, help="0=Phase A fast MC-WDL; 4=Phase B Batched GPU Gumbel-ExIt (requires SANDBOX_GROUP=5)")
    p.add_argument("--gumbel-c-scale", type=float, default=2.5)
    p.add_argument("--search-prob", type=float, default=1.0)
    p.add_argument("--pair-group", type=int, default=2)
    p.add_argument("--pair-mixed-boost", type=float, default=2.0)
    p.add_argument("--pair-alt-temp", type=float, default=1.15)
    p.add_argument("--matchup-pair", default=None, help="Focused 2-deck crucible e.g. '8,4' for Roach vs Spellboost Rune")
    p.add_argument("--include-mirrors", action="store_true", help="Include 25%% A-mirror + 25%% B-mirror in --matchup-pair")
    p.add_argument("--kl-ref", default=None, help="Optional frozen reference checkpoint for decaying KL anchor")
    p.add_argument("--kl-coef-start", type=float, default=0.0)
    p.add_argument("--kl-coef-end", type=float, default=0.0)
    p.add_argument("--kl-decay-updates", type=int, default=40)
    p.add_argument("--save-every", type=int, default=20)
    p.add_argument("--no-bf16", action="store_true")
    args = p.parse_args()

    if args.smoke_test:
        run_local_smoke_test(args.checkpoint, args.graph, args.tree)
        return

    if not args.dll or not args.out:
        p.error("--dll and --out are required for training")

    dev = torch.device(args.device)
    use_bf16 = not args.no_bf16 and dev.type == "cuda" and torch.cuda.is_bf16_supported(including_emulation=False)
    transport = resolve_transport(args.transport)
    graph = load_model_export(args.dll, "cpu").to(dev)

    torch.manual_seed(args.seed ^ 0x7A193C35)
    rng = np.random.default_rng(args.seed ^ 0x517CC1B7)

    start_update = 0
    seed_cursor = args.seed
    total_games = 0
    if args.resume:
        model, ck = load_v10_or_v105(args.resume, dev)
        if not isinstance(model, V105Model):
            model, ck = V105Model.from_v10_checkpoint(args.resume, dev)
        optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=1e-4)
        if ck.get("optimizer") is not None and ck.get("format", "").startswith("reshadow-v10.5"):
            try:
                optimizer.load_state_dict(ck["optimizer"])
            except Exception:
                pass
        start_update = int(ck.get("update", 0))
        seed_cursor = int(ck.get("seed_cursor", args.seed))
        total_games = int(ck.get("total_games", 0))
    else:
        model = V105Model(make_v105_large_config(), value_hidden_dim=768, value_queries=4, aux_dim=3, use_token_type_emb=True).to(dev)
        optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=1e-4)

    kl_ref_model = None
    if args.kl_ref and max(args.kl_coef_start, args.kl_coef_end) > 0.0:
        kl_ref_model, _ = load_v10_or_v105(args.kl_ref, dev)
        kl_ref_model.eval()
        for p_ref in kl_ref_model.parameters():
            p_ref.requires_grad_(False)
        with torch.inference_mode():
            kl_ref_model._compile_rules(graph, use_cache=True)

    n_params = sum(param.numel() for param in model.parameters())
    print(f"[V10.5-ExIt] model_params={n_params:,} layers={model.cfg.n_layers} d={model.cfg.d_model} dev={dev} bf16={use_bf16} search_k={args.search_k} matchup={args.matchup_pair} kl_ref={bool(kl_ref_model)}", flush=True)

    sandbox_group = (args.search_k + 1) if args.search_k > 0 else 1
    os.environ["RESHADOW_V10_SANDBOX_GROUP"] = str(sandbox_group if args.search_k > 0 else 0)
    os.environ["RESHADOW_V10_PAIR_GROUP"] = str(args.pair_group if args.search_k == 0 else 1)

    if args.matchup_pair:
        da, db = [int(x.strip()) for x in args.matchup_pair.split(",")]
        os.environ["RESHADOW_V10_HOLD_CELL"] = "1"
        starts = build_pair_matchups(args.lanes, da, db, seed_cursor, pair_group=(args.pair_group if args.search_k == 0 else 1), sandbox_group=sandbox_group, include_mirrors=args.include_mirrors)
    else:
        starts = build_shuffled_matchups(args.lanes, args.seed, seed_cursor=seed_cursor)

    out_path = Path(args.out)
    metrics_path = Path(args.metrics_out) if args.metrics_out else out_path.with_suffix(".jsonl")
    metrics_path.parent.mkdir(parents=True, exist_ok=True)
    pending = [[] for _ in range(args.lanes)]
    pair_pending_eps: dict = {}

    with V10Client(args.dll, args.lanes, matchups=starts, transport=transport) as client:
        for step_idx in range(args.updates):
            u = start_update + step_idx
            t0 = time.perf_counter()
            cur_lr = compute_lr(u, peak_lr=args.lr, min_lr=args.min_lr, warmup_updates=args.warmup_updates, total_updates=args.total_updates)
            cur_ent = compute_entropy_coef(u, start_ent=args.entropy_start, end_ent=args.entropy_end, total_updates=args.total_updates)
            for pg in optimizer.param_groups:
                pg["lr"] = cur_lr

            samples, c_stats = collect_exit(
                client, model, graph, dev,
                required_steps=args.min_steps,
                max_ticks=args.ticks,
                rng=rng,
                use_bf16=use_bf16,
                search_k=args.search_k,
                sandbox_group=sandbox_group,
                gumbel_c_scale=args.gumbel_c_scale,
                search_prob=args.search_prob,
                pair_group=args.pair_group,
                pair_mixed_boost=args.pair_mixed_boost,
                pair_alt_temp=args.pair_alt_temp,
                pending=pending,
                pair_pending_eps=pair_pending_eps,
            )
            t_col = time.perf_counter() - t0
            if kl_ref_model is not None and args.kl_decay_updates > 0:
                frac_kl = min(1.0, float(u) / float(args.kl_decay_updates))
                cur_kl = args.kl_coef_start + (args.kl_coef_end - args.kl_coef_start) * frac_kl
            else:
                cur_kl = args.kl_coef_end if kl_ref_model is not None else 0.0
            o_stats = optimize_exit(
                model, graph, optimizer, samples, dev, rng,
                epochs=args.epochs,
                batch_size=args.batch_size,
                micro_batch_size=args.micro_batch_size,
                clip=args.clip,
                entropy_coef=cur_ent,
                wdl_coef=args.wdl_coef,
                aux_coef=args.aux_coef,
                kl_ref_model=kl_ref_model if cur_kl > 0.0 else None,
                kl_coef=cur_kl,
                use_bf16=use_bf16,
            )
            total_games += c_stats["valid_games"]
            dt = time.perf_counter() - t0

            row = {
                "update": u + 1,
                "total_games": total_games,
                "dt": round(dt, 2),
                "t_col": round(t_col, 2),
                "lr": round(cur_lr, 7),
                "ent_coef": round(cur_ent, 5),
                "search_k": args.search_k,
                **c_stats,
                **o_stats,
            }
            with metrics_path.open("a", encoding="utf-8") as mf:
                mf.write(json.dumps(row, ensure_ascii=False) + "\n")

            ds = c_stats["deck_stats"]
            d8_w, d8_l, d8_d = ds.get("8", [0, 0, 0])
            d8_wr = 100.0 * d8_w / max(1, d8_w + d8_l + d8_d)
            d8z = c_stats["d8_zero"]
            print(
                f"u={u+1:04d} g={total_games:6d} (+{c_stats['valid_games']:3d} inv={c_stats['invalid_games']}) "
                f"steps={c_stats['sealed_steps']:5d} srch={c_stats['search_steps']:5d} "
                f"D8_WR={d8_wr:5.1f}% ({d8_w}W-{d8_l}L) zHold={d8z['zhold_pct']:5.1f}% ge2={d8z['ge2']:3d} "
                f"wdl={o_stats['wdl_loss']:.3f} brier={o_stats['brier']:.4f} dmgMAE={o_stats['dmg_mae']:.2f} brstMAE={o_stats['burst_mae']:.2f} "
                f"pol={o_stats['policy_loss']:.3f} ent={o_stats['entropy']:.3f} |v|={o_stats['value_abs_max']:.2f} dt={dt:.1f}s",
                flush=True,
            )

            if (u + 1) % args.save_every == 0 or (step_idx + 1) == args.updates:
                save_v105_checkpoint(
                    out_path, model, optimizer,
                    update=u + 1, seed_cursor=seed_cursor + u + 1,
                    total_games=total_games, rules_digest=graph.rules_digest,
                )
                if (u + 1) % (args.save_every * 2) == 0:
                    snap = out_path.parent / f"{out_path.stem}_u{u+1:04d}.pt"
                    save_v105_checkpoint(
                        snap, model, None,
                        update=u + 1, seed_cursor=seed_cursor + u + 1,
                        total_games=total_games, rules_digest=graph.rules_digest,
                    )


if __name__ == "__main__":
    main()
