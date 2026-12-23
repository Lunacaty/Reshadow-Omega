"""Terminal-only zero-sum PPO for the isolated V10 engine with persistent lanes and AR boundary GAE."""
from __future__ import annotations

import argparse
from collections import OrderedDict
from contextlib import nullcontext
from dataclasses import asdict, dataclass
import json
import math
import os
from pathlib import Path
import time

import numpy as np
import torch

from tools.reshadow_v9.schema import V9FeatureSpec

from .client import (
    CANCEL_STEP,
    EP_TELEMETRY_DIM,
    MAX_EVENTS_MODEL,
    V10Client,
    collate_observations,
    collate_v10_frames,
    load_model_export,
    resolve_transport,
)
from .model import V10_CHECKPOINT_FORMAT, V10Model, V10ModelConfig


def option_groups(frame, row_count):
    """Use the exact marginal over remaining native leaves (used by V9 baseline evaluation)."""
    groups = []
    for option in frame["options"]:
        ks = option.get("native_indices")
        if ks is None:
            ks = [option["native_index"]]
        if len(ks) == 0:
            raise ValueError("empty V10 action group")
        groups.append(list(map(int, ks)))
    leaves = [k for group in groups for k in group]
    if not groups or len(leaves) != len(set(leaves)) or any(k < 0 or k >= row_count for k in leaves):
        raise ValueError("V10 option groups overlap or reference a nonexistent native action")
    compatible = frame.get("compatible_native_indices")
    if compatible is not None and sorted(leaves) != sorted(map(int, compatible)):
        raise ValueError("V10 options do not exhaust the compatible native menu")
    return groups


def batched_option_log_probs(frames, logits):
    """One ragged reduction over all actual leaves for V9 baseline models."""
    width = logits.shape[1]
    leaf_rows, lengths, option_counts = [], [], []
    for b, f in enumerate(frames):
        groups = option_groups(f, len(f["observation"]["legal"]))
        option_counts.append(len(groups))
        for group in groups:
            lengths.append(len(group))
            leaf_rows.extend(b * width + k for k in group)
    if not option_counts:
        return []

    def index(values):
        return torch.as_tensor(values, device=logits.device, dtype=torch.long)

    x = logits.float().reshape(-1).index_select(0, index(leaf_rows))
    lens = index(lengths)
    maxima = torch.segment_reduce(x.detach(), "max", lengths=lens)
    denom = torch.segment_reduce(
        (x - maxima.repeat_interleave(lens, output_size=len(leaf_rows))).exp(),
        "sum",
        lengths=lens,
    )
    group_logits = maxima + denom.log()
    counts = index(option_counts)
    frame_max = torch.segment_reduce(group_logits.detach(), "max", lengths=counts)
    shifted = group_logits - frame_max.repeat_interleave(counts, output_size=len(lengths))
    log_norm = torch.segment_reduce(shifted.exp(), "sum", lengths=counts).log()
    return (shifted - log_norm.repeat_interleave(counts, output_size=len(lengths))).split(option_counts)


def plan_v10_microbatches(frames, lane_cap=256, token_cap=65536, max_recent_events=MAX_EVENTS_MODEL):
    """Deterministic microbatch planner bounding B * total_tokens to avoid OOM."""
    sizes = []
    for f in frames:
        o = f["observation"]
        tot = (
            1
            + len(o["entity"])
            + len(o["event"])
            + len(f.get("prefix", ()))
            + len(f.get("options", ()))
        )
        sizes.append(max(1, tot))
    order = sorted(range(len(frames)), key=lambda i: (sizes[i], i), reverse=True)
    groups, current = [], []
    max_tok = 0
    for i in order:
        t = sizes[i]
        nt = max(max_tok, t)
        if current and (len(current) + 1 > lane_cap or (len(current) + 1) * nt > token_cap):
            groups.append(current)
            current = [i]
            max_tok = t
        else:
            current.append(i)
            max_tok = nt
    if current:
        groups.append(current)
    return groups


def distribution_for(model, graph, frames, device, cache=False, *, use_bf16=False):
    rule_count = int(graph.rule_to_node.numel())
    dev = torch.device(device)
    amp_ctx = (
        torch.autocast(device_type="cuda", dtype=torch.bfloat16)
        if (use_bf16 and dev.type == "cuda")
        else nullcontext()
    )
    if isinstance(model, V10Model):
        batch = collate_v10_frames(
            frames,
            device,
            rule_count=rule_count,
            max_recent_events=model.cfg.max_recent_events,
        )
        with amp_ctx:
            out = model(graph, batch, use_rule_cache=cache)
        logp = [out["option_log_probs"][b, : len(f["options"])] for b, f in enumerate(frames)]
        return logp, out["value"], None

    batch = collate_observations(frames, device, rule_count=rule_count)
    with amp_ctx:
        out = model(graph, batch, use_rule_cache=cache)
    logp = batched_option_log_probs(frames, out["logits"])
    return logp, out["value"].mul(2).sub(1), out["wdl"]


@dataclass
class Transition:
    frame: dict
    action: int
    old_logp: float
    old_value: float
    is_atomic_boundary: bool = True
    policy_version: int = 0
    adv: float = 0.0
    target: float = 0.0


def finish(episode, winner, gamma, lam):
    """Zero-sum GAE from acting seat; discount only across true atomic game transitions."""
    if winner not in (-1, 0, 1):
        raise ValueError("Cannot learn from an invalid outcome")
    gae, nxt, next_seat = 0.0, 0.0, None
    for tr in reversed(episode):
        seat = tr.frame["seat"]
        if next_seat is None:
            reward = 0.0 if winner == -1 else (1.0 if winner == seat else -1.0)
            delta = reward - tr.old_value
        else:
            s = 1.0 if seat == next_seat else -1.0
            step_gamma = gamma if tr.is_atomic_boundary else 1.0
            step_lam = lam if tr.is_atomic_boundary else 1.0
            delta = step_gamma * s * nxt - tr.old_value
            gae *= step_gamma * step_lam * s
        gae += delta
        tr.adv = gae
        tr.target = gae + tr.old_value
        nxt = tr.old_value
        next_seat = seat
    return episode


def compute_lr(
    update: int,
    *,
    peak_lr: float = 3e-4,
    min_lr: float = 1e-4,
    warmup_updates: int = 50,
    total_updates: int = 1000,
) -> float:
    """50-update linear warmup followed by cosine decay (3e-4 -> 1e-4)."""
    u = max(0, int(update))
    if warmup_updates > 0 and u < warmup_updates:
        return float(peak_lr) * float(u + 1) / float(warmup_updates)
    warmup_end = max(0, int(warmup_updates) - 1) if warmup_updates > 0 else 0
    decay_steps = max(1, (int(total_updates) - 1) - warmup_end)
    progress = min(1.0, max(0.0, float(u - warmup_end) / float(decay_steps)))
    return float(min_lr) + 0.5 * (float(peak_lr) - float(min_lr)) * (1.0 + math.cos(math.pi * progress))


def compute_entropy_coef(
    update: int,
    *,
    start_ent: float = 0.015,
    end_ent: float = 0.0015,
    total_updates: int = 1000,
) -> float:
    """Linear annealing of entropy bonus coefficient (0.015 -> 0.0015)."""
    if total_updates <= 1:
        return float(start_ent)
    u = max(0, int(update))
    progress = min(1.0, max(0.0, float(u) / float(total_updates - 1)))
    return float(start_ent) + (float(end_ent) - float(start_ent)) * progress


def add_operating_result(table, receipt, outcome, assignment):
    """Training-only diagnostic. Seat order is converted to own/opponent + initiative."""
    if receipt is None or outcome not in (-3, -1, 0, 1):
        return
    deck0, deck1, first, *counts = receipt
    for seat, (own, enemy) in enumerate(((deck0, deck1), (deck1, deck0))):
        if assignment is not None and seat != assignment[1]:
            continue  # Do not mistake frozen-opponent behavior for learner behavior.
        mode = "selfplay" if assignment is None else "snapshot"
        key = f"{mode}:{own}:{enemy}:{'first' if seat == first else 'second'}"
        row = table.setdefault(key, dict(games=0, wins=0, draws=0, invalid=0,
                                          legal_zero_instances=0, held_past_turn=0,
                                          used_after_ge2=0, used_same_turn=0,
                                          late_use_net_face_damage=0, used_next_turn=0,
                                          early_use_with_net_heal=0, late_use_with_net_heal=0))
        if outcome == -3:
            row["invalid"] += 1
            continue
        row["games"] += 1
        row["wins"] += int(outcome == seat)
        row["draws"] += int(outcome == -1)
        for field, value in zip(("legal_zero_instances", "held_past_turn", "used_after_ge2",
                                 "used_same_turn", "late_use_net_face_damage", "used_next_turn",
                                 "early_use_with_net_heal", "late_use_with_net_heal"),
                                counts[seat * 8:(seat + 1) * 8], strict=True):
            row[field] += value


def summarize_ep_telemetry(vectors) -> dict:
    """Aggregate 24-dim offline episode telemetry (never fed into model inputs or rewards)."""
    if not vectors:
        return {"episodes": 0}
    arr = np.asarray(vectors, dtype=np.float64)
    if arr.ndim != 2 or arr.shape[1] != EP_TELEMETRY_DIM:
        raise ValueError(f"Expected (*, {EP_TELEMETRY_DIM}) telemetry array, got {arr.shape}")
    lethal_turns = arr[:, 21]
    decisive = lethal_turns[lethal_turns > 0.0]
    return {
        "episodes": int(arr.shape[0]),
        "avg_turns": round(float(arr[:, 0].mean()), 3),
        "avg_steps": round(float(arr[:, 1].mean()), 3),
        "step_limit_truncation_rate": round(float(arr[:, 2].mean()), 5),
        "avg_auto_end_turns": round(float(arr[:, 3].mean()), 4),
        "max_combo": int(arr[:, 4].max()),
        "avg_max_combo": round(float(arr[:, 4].mean()), 3),
        "max_turn_face_dmg": int(arr[:, 5].max()),
        "avg_max_turn_face_dmg": round(float(arr[:, 5].mean()), 3),
        "zero_cost_avg_held_turns": round(float(arr[:, 6].mean()), 4),
        "zero_cost_held_ge2_total": int(arr[:, 7].sum()),
        "avg_fuse_count": round(float(arr[:, 8].mean()), 4),
        "avg_fuse_materials": round(float(arr[:, 9].mean()), 4),
        "avg_normal_evolves": round(float(arr[:, 10].mean()), 4),
        "avg_super_evolves": round(float(arr[:, 11].mean()), 4),
        "avg_p0_life": round(float(arr[:, 12].mean()), 3),
        "avg_p1_life": round(float(arr[:, 13].mean()), 3),
        "avg_p0_deck_count": round(float(arr[:, 14].mean()), 3),
        "avg_p0_cemetery_count": round(float(arr[:, 15].mean()), 3),
        "avg_p0_banished_count": round(float(arr[:, 16].mean()), 3),
        "avg_spells_played": round(float(arr[:, 17].mean()), 3),
        "avg_followers_played": round(float(arr[:, 18].mean()), 3),
        "avg_amulets_played": round(float(arr[:, 19].mean()), 3),
        "avg_fuse_transforms": round(float(arr[:, 20].mean()), 4),
        "avg_lethal_turn": round(float(decisive.mean()), 3) if decisive.size > 0 else 0.0,
        "max_option_width": int(arr[:, 22].max()),
        "avg_mulligan_tossed": round(float(arr[:, 23].mean()), 3),
    }


class PFSPSnapshotPool:
    """Stage 2 historical snapshot archive with weakness-weighted (1 - EMA_winrate) PFSP sampling."""

    def __init__(
        self,
        pool_dir: Path,
        *,
        stage2_games: int = 1_500_000,
        archive_every_games: int = 500_000,
        selfplay_ratio: float = 0.70,
        ema_alpha: float = 0.05,
        max_cached_models: int = 8,
    ):
        self.pool_dir = Path(pool_dir)
        self.stage2_games = int(stage2_games)
        self.archive_every_games = max(1, int(archive_every_games))
        self.selfplay_ratio = float(selfplay_ratio)
        self.ema_alpha = float(ema_alpha)
        self.max_cached_models = max(1, int(max_cached_models))
        self.entries: list[dict] = []
        self._by_id: dict[str, dict] = {}
        self.next_archive_games = self.archive_every_games
        self._model_cache: OrderedDict[str, V10Model] = OrderedDict()

    def __len__(self) -> int:
        return len(self.entries)

    def is_stage2_active(self, total_games: int) -> bool:
        return int(total_games) >= self.stage2_games and len(self.entries) > 0

    def sampling_weights(self) -> np.ndarray:
        if not self.entries:
            return np.empty((0,), dtype=np.float64)
        raw = np.array([max(0.05, 1.0 - float(e["ema_winrate"])) for e in self.entries], dtype=np.float64)
        return raw / raw.sum()

    def maybe_archive(self, total_games: int, model, optimizer, update: int, seed_cursor: int) -> list[dict]:
        archived = []
        while int(total_games) >= self.next_archive_games:
            snap_id = f"snap_g{self.next_archive_games:09d}_u{int(update):06d}"
            snap_path = self.pool_dir / f"{snap_id}.pt"
            save_checkpoint(snap_path, model, optimizer, update, seed_cursor)
            entry = {
                "id": snap_id,
                "path": str(snap_path),
                "games": int(total_games),
                "update": int(update),
                "ema_winrate": 0.5,
                "games_played": 0,
            }
            self.entries.append(entry)
            self._by_id[snap_id] = entry
            archived.append(entry)
            self.next_archive_games += self.archive_every_games
        if archived:
            self.save_manifest()
        return archived

    def sample_opponent_id(self, rng: np.random.Generator) -> str:
        if not self.entries:
            raise RuntimeError("Cannot sample PFSP opponent from empty pool")
        probs = self.sampling_weights()
        idx = int(rng.choice(len(self.entries), p=probs))
        return self.entries[idx]["id"]

    def update_winrate(self, snap_id: str, learner_score: float) -> None:
        entry = self._by_id.get(snap_id)
        if entry is None:
            return
        entry["ema_winrate"] = (1.0 - self.ema_alpha) * float(entry["ema_winrate"]) + self.ema_alpha * float(learner_score)
        entry["games_played"] = int(entry["games_played"]) + 1

    def get_model(self, snap_id: str, device) -> V10Model:
        if snap_id in self._model_cache:
            m = self._model_cache.pop(snap_id)
            self._model_cache[snap_id] = m
            return m
        entry = self._by_id[snap_id]
        m, _ = load_v10_checkpoint(entry["path"], device)
        m.eval()
        m.invalidate_rule_cache()
        self._model_cache[snap_id] = m
        while len(self._model_cache) > self.max_cached_models:
            self._model_cache.popitem(last=False)
        return m

    def to_state_dict(self) -> dict:
        return {
            "stage2_games": self.stage2_games,
            "archive_every_games": self.archive_every_games,
            "selfplay_ratio": self.selfplay_ratio,
            "ema_alpha": self.ema_alpha,
            "next_archive_games": self.next_archive_games,
            "entries": [dict(e) for e in self.entries],
        }

    def load_state_dict(self, state: dict) -> None:
        if not state:
            return
        self.next_archive_games = int(state.get("next_archive_games", self.next_archive_games))
        self.entries = []
        self._by_id = {}
        for raw in state.get("entries", ()):
            p = Path(raw["path"])
            if p.exists():
                entry = dict(raw)
                self.entries.append(entry)
                self._by_id[entry["id"]] = entry

    def save_manifest(self) -> None:
        self.pool_dir.mkdir(parents=True, exist_ok=True)
        manifest = self.pool_dir / "pfsp_pool.json"
        tmp = manifest.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(self.to_state_dict(), indent=2), encoding="utf-8")
        os.replace(tmp, manifest)

    def summary(self) -> dict:
        if not self.entries:
            return {"pool_size": 0, "next_archive_games": self.next_archive_games}
        wrs = [float(e["ema_winrate"]) for e in self.entries]
        return {
            "pool_size": len(self.entries),
            "next_archive_games": self.next_archive_games,
            "min_ema_winrate": round(min(wrs), 4),
            "mean_ema_winrate": round(sum(wrs) / len(wrs), 4),
            "max_ema_winrate": round(max(wrs), 4),
        }


def _eval_v10_forward_microbatched(
    model,
    graph,
    frames,
    device,
    *,
    cache=False,
    use_bf16=False,
    lane_cap=256,
    token_cap=65536,
):
    """Run V10Model across microbatches and return per-frame padded log_probs [B, O_max] and values [B]."""
    dev = torch.device(device)
    amp_ctx = (
        torch.autocast(device_type="cuda", dtype=torch.bfloat16)
        if (use_bf16 and dev.type == "cuda")
        else nullcontext()
    )
    rule_count = int(graph.rule_to_node.numel())
    B = len(frames)
    max_o = max(len(f["options"]) for f in frames)
    all_logp = torch.full((B, max_o), -torch.inf, device=dev, dtype=torch.float32)
    all_val = torch.empty((B,), device=dev, dtype=torch.float32)

    groups = plan_v10_microbatches(
        frames,
        lane_cap=lane_cap,
        token_cap=token_cap,
        max_recent_events=model.cfg.max_recent_events,
    )
    for ids in groups:
        sub = [frames[i] for i in ids]
        batch = collate_v10_frames(
            sub,
            dev,
            rule_count=rule_count,
            max_recent_events=model.cfg.max_recent_events,
        )
        with amp_ctx:
            out = model(graph, batch, use_rule_cache=cache)
        idx_t = torch.as_tensor(ids, device=dev, dtype=torch.long)
        o_sub = out["option_log_probs"].shape[1]
        all_logp[idx_t, :o_sub] = out["option_log_probs"].float()
        all_val[idx_t] = out["value"].float()
    return all_logp, all_val


def _sample_actions_for_model(
    model,
    graph,
    frames,
    device,
    generator,
    *,
    use_bf16=False,
    lane_cap=256,
    token_cap=65536,
):
    logp, values = _eval_v10_forward_microbatched(
        model,
        graph,
        frames,
        device,
        cache=True,
        use_bf16=use_bf16,
        lane_cap=lane_cap,
        token_cap=token_cap,
    )
    valid_mask = torch.isfinite(logp)
    has_any_valid = valid_mask.any(dim=-1).all()
    no_nan = (~torch.isnan(logp)).all() & torch.isfinite(values).all()
    if not bool(has_any_valid & no_nan):
        raise FloatingPointError("non-finite policy or value during V10 collection")

    probs = logp.exp()
    draws = torch.multinomial(probs, 1, generator=generator).squeeze(1)
    selected = logp.gather(1, draws.unsqueeze(1)).squeeze(1)

    packed = (
        torch.stack(
            (
                draws,
                selected.float().view(torch.int32).long(),
                values.float().view(torch.int32).long(),
            )
        )
        .cpu()
        .numpy()
    )
    return (
        packed[0],
        packed[1].astype(np.int32).view(np.float32),
        packed[2].astype(np.int32).view(np.float32),
    )


def _assign_lane_mode(lane_i: int, pfsp_pool, stage2_active: bool, rng: np.random.Generator):
    if not stage2_active or pfsp_pool is None:
        return None
    if float(rng.random()) < pfsp_pool.selfplay_ratio:
        return None
    snap_id = pfsp_pool.sample_opponent_id(rng)
    learner_seat = int(rng.integers(0, 2))
    return (snap_id, learner_seat)


@torch.no_grad()
def collect(
    client,
    model,
    graph,
    device,
    generator,
    *,
    pending,
    ticks,
    gamma,
    lam,
    required,
    policy_version=0,
    use_bf16=False,
    lane_cap=256,
    token_cap=65536,
    pfsp_pool: PFSPSnapshotPool | None = None,
    stage2_active: bool = False,
    lane_assignments: list | None = None,
    matchmaker_rng: np.random.Generator | None = None,
    opp_generator: torch.Generator | None = None,
    crucible_full_heal_bot: bool = False,
    crucible_learner_seats: list[int] | None = None,
):
    """Collect completed learner trajectories into `sealed`, supporting Stage 2 PFSP mixed lanes."""
    model.eval()
    model.invalidate_rule_cache()
    sealed = []
    invalid = 0
    terminal = 0
    selfplay_games = 0
    pfsp_games = 0
    cells_seen = set()
    ticks_executed = 0
    completed_telemetries = []
    operating_matchups = {}
    num_lanes = len(client.frames)
    if lane_assignments is None:
        lane_assignments = [None] * num_lanes
    if matchmaker_rng is None:
        matchmaker_rng = np.random.default_rng(int(policy_version) ^ 0x5F3759DF)

    # Initialize unassigned empty lanes at start of collection
    for lane_i in range(num_lanes):
        if not pending[lane_i] and lane_assignments[lane_i] is None and stage2_active:
            lane_assignments[lane_i] = _assign_lane_mode(lane_i, pfsp_pool, stage2_active, matchmaker_rng)

    for _ in range(ticks):
        fs = client.frames
        choices = np.full(num_lanes, -1, dtype=np.int32)
        step_records = {}

        learner_lanes = []
        opp_buckets: dict[str, list[int]] = {}
        for i, f in enumerate(fs):
            if not f["options"]:
                continue
            cells_seen.add((int(f["deck"]), int(f["seat"])))
            assign = lane_assignments[i]
            if assign is None:
                learner_lanes.append(i)
            else:
                snap_id, learner_seat = assign
                if int(f["seat"]) == learner_seat:
                    learner_lanes.append(i)
                else:
                    opp_buckets.setdefault(snap_id, []).append(i)

        if learner_lanes:
            acts_np, lps_np, vals_np = _sample_actions_for_model(
                model,
                graph,
                [fs[i] for i in learner_lanes],
                device,
                generator,
                use_bf16=use_bf16,
                lane_cap=lane_cap,
                token_cap=token_cap,
            )
            for idx_pos, lane_i in enumerate(learner_lanes):
                act_int = int(acts_np[idx_pos])
                choices[lane_i] = act_int
                step_records[lane_i] = (act_int, float(lps_np[idx_pos]), float(vals_np[idx_pos]))

        for snap_id, opp_lanes in opp_buckets.items():
            opp_model = pfsp_pool.get_model(snap_id, device)
            opp_gen = opp_generator if opp_generator is not None else generator
            opp_acts_np, _, _ = _sample_actions_for_model(
                opp_model,
                graph,
                [fs[i] for i in opp_lanes],
                device,
                opp_gen,
                use_bf16=use_bf16,
                lane_cap=lane_cap,
                token_cap=token_cap,
            )
            for idx_pos, lane_i in enumerate(opp_lanes):
                choices[lane_i] = int(opp_acts_np[idx_pos])

        ns = client.step(choices)
        ticks_executed += 1
        if len(ns) != len(fs):
            raise ValueError("lane count changed")

        for lane_i in range(num_lanes):
            f, after = fs[lane_i], ns[lane_i]
            if not f["options"]:
                continue
            changed = int(after["episode"]) != int(f["episode"])
            result = int(after["outcome"])
            assign = lane_assignments[lane_i]

            if lane_i in step_records:
                learner_seat = crucible_learner_seats[lane_i] if (crucible_full_heal_bot and crucible_learner_seats is not None) else None
                if learner_seat is None or int(f["seat"]) == learner_seat:
                    act_int, old_lp, old_val = step_records[lane_i]
                    is_cancel = int(f["options"][act_int]["step"]) == CANCEL_STEP
                    is_atomic_boundary = not is_cancel and (changed or len(after["prefix"]) == 0 or int(after["seat"]) != int(f["seat"]))
                    pending[lane_i].append(
                        Transition(
                            frame=f,
                            action=act_int,
                            old_logp=old_lp,
                            old_value=old_val,
                            is_atomic_boundary=is_atomic_boundary,
                            policy_version=policy_version,
                        )
                    )

            if changed:
                telem = after.get("ep_telemetry")
                add_operating_result(operating_matchups, after.get("operating_telemetry"), result, assign)
                if telem is not None:
                    completed_telemetries.append(np.asarray(telem, dtype=np.float32))
                if telem is not None and bool(telem[2]) and result != -3:
                    raise RuntimeError("truncated episode was mislabeled as a game result")
                if result in (-1, 0, 1):
                    if pending[lane_i]:
                        sealed.extend(finish(pending[lane_i], result, gamma, lam))
                    terminal += 1
                    if assign is None:
                        selfplay_games += 1
                    else:
                        pfsp_games += 1
                        snap_id, learner_seat = assign
                        learner_score = 0.5 if result == -1 else (1.0 if result == learner_seat else 0.0)
                        pfsp_pool.update_winrate(snap_id, learner_score)
                else:
                    invalid += 1
                pending[lane_i] = []
                lane_assignments[lane_i] = _assign_lane_mode(lane_i, pfsp_pool, stage2_active, matchmaker_rng)
            elif result != -2:
                raise RuntimeError("terminal result did not advance lane episode")

        if len(sealed) >= required or not (learner_lanes or opp_buckets):
            break

    telem_summary = summarize_ep_telemetry(completed_telemetries)
    return sealed, {
        "invalid_lanes": invalid,
        "valid_games": terminal,
        "selfplay_games": selfplay_games,
        "pfsp_games": pfsp_games,
        "pending_open_games": sum(1 for p in pending if p),
        "pending_open_steps": sum(map(len, pending)),
        "discarded_open_steps": 0,
        "sealed_steps": len(sealed),
        "ticks_executed": ticks_executed,
        "distinct_deck_seats": len(cells_seen),
        "telemetry": telem_summary,
        "operating_matchups": operating_matchups,
    }


def optimize(
    model,
    graph,
    optimizer,
    rows,
    device,
    rng,
    *,
    epochs,
    size,
    clip,
    entropy,
    policy_version=0,
    use_bf16=False,
    grad_clip=1.0,
    kl_ref_model=None,
    kl_ref_rule_emb=None,
    kl_coef=0.0,
    value_only=False,
):
    if not rows:
        raise RuntimeError("no sealed transition: cannot update")
    model.eval()
    model.invalidate_rule_cache()
    dev = torch.device(device)
    amp_ctx = (
        torch.autocast(device_type="cuda", dtype=torch.bfloat16)
        if (use_bf16 and dev.type == "cuda")
        else nullcontext()
    )
    rule_count = int(graph.rule_to_node.numel())

    adv = torch.tensor([r.adv for r in rows], dtype=torch.float32, device=dev)
    adv = (adv - adv.mean()) / adv.std(unbiased=False).clamp_min(1e-6)

    total_policy_loss = 0.0
    total_value_loss = 0.0
    total_entropy = 0.0
    total_kl = 0.0
    opt_steps = 0

    if value_only:
        for name, param in model.named_parameters():
            param.requires_grad_(name.startswith("value_head."))
    else:
        for param in model.parameters():
            param.requires_grad_(True)

    try:
        for epoch in range(epochs):
            order = rng.permutation(len(rows))
            for off in range(0, len(order), size):
                ii = order[off : off + size]
                b = [rows[int(i)] for i in ii]
                batch = collate_v10_frames(
                    [x.frame for x in b],
                    dev,
                    rule_count=rule_count,
                    max_recent_events=model.cfg.max_recent_events,
                )
                with amp_ctx:
                    out = model(graph, batch, use_rule_cache=False)

                logp_mat = out["option_log_probs"].float()
                opt_valid = out["option_valid"]
                v = out["value"].float()

                act_t = torch.tensor([x.action for x in b], dtype=torch.long, device=dev)
                selected = logp_mat.gather(1, act_t.unsqueeze(1)).squeeze(1)
                old = torch.tensor([x.old_logp for x in b], dtype=torch.float32, device=dev)

                if epoch == 0 and off == 0:
                    same_ver = torch.tensor([x.policy_version == policy_version for x in b], dtype=torch.bool, device=dev)
                    if bool(same_ver.any()):
                        tol = 2e-2 if use_bf16 else 1e-4
                        if not torch.allclose(selected[same_ver].detach(), old[same_ver], atol=tol, rtol=tol):
                            raise RuntimeError("same weights do not reproduce collection policy")

                safe_logp = torch.where(opt_valid, logp_mat, torch.zeros_like(logp_mat))
                probs = torch.where(opt_valid, logp_mat.exp(), torch.zeros_like(logp_mat))
                ent = -(probs * safe_logp).sum(dim=-1).mean()

                targets = torch.tensor([r.target for r in b], dtype=torch.float32, device=dev)
                value_loss = torch.nn.functional.smooth_l1_loss(v, targets)

                if value_only:
                    policy = torch.zeros((), dtype=torch.float32, device=dev)
                    kl_val = torch.zeros((), dtype=torch.float32, device=dev)
                    loss = 0.5 * value_loss
                else:
                    ratio = (selected - old).clamp(-20.0, 20.0).exp()
                    aa = adv[torch.as_tensor(ii, device=dev, dtype=torch.long)]
                    policy = -torch.minimum(ratio * aa, ratio.clamp(1.0 - clip, 1.0 + clip) * aa).mean()
                    if kl_ref_model is not None and kl_coef > 0.0:
                        with torch.no_grad(), amp_ctx:
                            ref_out = kl_ref_model(
                                graph,
                                batch,
                                use_rule_cache=True,
                                precompiled_rule_emb=kl_ref_rule_emb,
                            )
                        ref_logp = ref_out["option_log_probs"].float()
                        safe_ref_logp = torch.where(opt_valid, ref_logp, torch.zeros_like(ref_logp))
                        kl_per_row = (probs * (safe_logp - safe_ref_logp)).sum(dim=-1).clamp_min(0.0)
                        kl_val = kl_per_row.mean()
                    else:
                        kl_val = torch.zeros((), dtype=torch.float32, device=dev)
                    loss = policy + 0.5 * value_loss - entropy * ent + float(kl_coef) * kl_val

                if not torch.isfinite(loss):
                    raise FloatingPointError("non-finite PPO loss")

                optimizer.zero_grad(set_to_none=True)
                loss.backward()
                trainable_params = [p for p in model.parameters() if p.requires_grad]
                torch.nn.utils.clip_grad_norm_(trainable_params, grad_clip, error_if_nonfinite=True)
                optimizer.step()
                model.invalidate_rule_cache()

                total_policy_loss += float(policy.detach())
                total_value_loss += float(value_loss.detach())
                total_entropy += float(ent.detach())
                total_kl += float(kl_val.detach())
                opt_steps += 1
    finally:
        for param in model.parameters():
            param.requires_grad_(True)

    denom = max(1, opt_steps)
    return {
        "opt_steps": opt_steps,
        "policy_loss": total_policy_loss / denom,
        "value_loss": total_value_loss / denom,
        "entropy": total_entropy / denom,
        "kl_div": total_kl / denom,
        "kl_coef": float(kl_coef) if not value_only else 0.0,
        "value_only": bool(value_only),
    }


def load_baseline(path, device):
    from tools.reshadow_v9.train_v9 import load_checkpoint

    model, _ = load_checkpoint(Path(path), device)
    return model.eval()


def save_checkpoint(path, model, optimizer, update, seed_cursor, *, total_games=0, pfsp_pool=None):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    torch.save(
        {
            "format": V10_CHECKPOINT_FORMAT,
            "cfg": asdict(model.cfg),
            "spec": asdict(model.spec),
            "model": {k: v.cpu() for k, v in model.state_dict().items()},
            "optimizer": optimizer.state_dict() if optimizer is not None else None,
            "update": int(update),
            "seed_cursor": int(seed_cursor),
            "total_games": int(total_games),
            "pfsp_pool": pfsp_pool.to_state_dict() if pfsp_pool is not None else None,
        },
        tmp,
    )
    os.replace(tmp, path)


def load_v10_checkpoint(path, device, optimizer=None):
    ck = torch.load(path, map_location="cpu", weights_only=True)
    if ck.get("format") != V10_CHECKPOINT_FORMAT or ck.get("spec") != asdict(V9FeatureSpec()):
        raise ValueError(f"Unsupported V10 checkpoint format or observation layout: {ck.get('format')}")
    cfg = V10ModelConfig(**ck["cfg"])
    model = V10Model(cfg=cfg, spec=V9FeatureSpec(**ck["spec"])).to(device)
    model.load_state_dict(ck["model"], strict=True)
    model.invalidate_rule_cache()
    if optimizer is not None and ck.get("optimizer") is not None:
        optimizer.load_state_dict(ck["optimizer"])
    return model, ck


def build_shuffled_matchups(lanes, seed, seed_cursor=0):
    """Uniformly cover all 392 matchup cells across lanes without clustering on 0..7."""
    rng = np.random.default_rng(int(seed) ^ 0x5EED0392)
    full_cycles = (lanes + 391) // 392
    cells = np.concatenate([rng.permutation(392) for _ in range(full_cycles)])[:lanes]
    seeds = np.arange(seed_cursor + 1, seed_cursor + lanes + 1, dtype=np.int32)
    seeds = np.maximum(1, seeds)
    legacy = np.full((lanes,), -1, dtype=np.int32)
    return np.stack([cells.astype(np.int32), seeds, legacy], axis=1)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dll", required=True)
    p.add_argument("--resume", help="Resume V10Model checkpoint (reshadow-v10-ppo/3)")
    p.add_argument("--gate0-receipt", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--pool-dir", help="Directory for Stage 2 PFSP archived snapshots")
    p.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
    p.add_argument("--transport", choices=("auto", "shm", "pipe"), default="auto")
    p.add_argument("--seed", required=False, type=int, default=20261218)
    p.add_argument("--lanes", type=int, default=512)
    p.add_argument("--ticks", type=int, default=1024)
    p.add_argument("--min-steps", type=int, default=4096)
    p.add_argument("--updates", type=int, default=1)
    p.add_argument("--total-updates", type=int, default=None, help="Total planned updates for LR/entropy schedules")
    p.add_argument("--lr", type=float, default=3e-4)
    p.add_argument("--min-lr", type=float, default=1e-4)
    p.add_argument("--warmup-updates", type=int, default=50)
    p.add_argument("--entropy-start", type=float, default=0.015)
    p.add_argument("--entropy-end", type=float, default=0.0015)
    p.add_argument("--gamma", type=float, default=0.999)
    p.add_argument("--lam", type=float, default=0.95)
    p.add_argument("--clip", type=float, default=0.2)
    p.add_argument("--epochs", type=int, default=2)
    p.add_argument("--minibatch-size", "--batch-size", dest="batch_size", type=int, default=4096)
    p.add_argument("--micro-lanes", type=int, default=256)
    p.add_argument("--micro-tokens", type=int, default=65536)
    p.add_argument("--stage2-games", type=int, default=1_500_000)
    p.add_argument("--archive-every-games", type=int, default=500_000)
    p.add_argument("--pfsp-selfplay-ratio", type=float, default=0.70)
    p.add_argument("--pfsp-ema-alpha", type=float, default=0.05)
    p.add_argument("--no-bf16", action="store_true")
    p.add_argument("--value-warmup-updates", type=int, default=0, help="Initial updates training value_head only (policy frozen)")
    p.add_argument("--kl-ref", default=None, help="Optional frozen reference checkpoint for decaying KL anchor")
    p.add_argument("--kl-coef-start", type=float, default=0.0)
    p.add_argument("--kl-coef-end", type=float, default=0.0)
    p.add_argument("--kl-decay-updates", type=int, default=0)
    p.add_argument("--metrics-out", default=None)
    args = p.parse_args()

    # Check receipt/file/source/config and evidence before any native export or allocation.
    from .gate0 import validate_gate0
    try:
        receipt = json.loads(Path(args.gate0_receipt).read_text(encoding="utf-8"))
        if args.resume:
            metadata = torch.load(args.resume, map_location="cpu", weights_only=True)
            config = V10ModelConfig(**metadata["cfg"])
            del metadata
        else:
            config = V10ModelConfig()
        validate_gate0(receipt, args.dll, receipt.get("rules_digest"), model_config=config)
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RuntimeError) as exc:
        p.error(f"Gate 0 preflight rejected: {exc}")
    # A matching binary/config still must produce the actual claimed rule digest.
    # Export parses fixed rules only: no game lanes, model or optimizer exist yet.
    graph_cpu = load_model_export(args.dll, "cpu")
    if graph_cpu.rules_digest != receipt["rules_digest"]:
        p.error("Gate 0 rule digest does not match the binary's exported rules")
    dev = torch.device(args.device)
    use_bf16 = not args.no_bf16 and dev.type == "cuda" and torch.cuda.is_bf16_supported(including_emulation=False)
    transport = resolve_transport(args.transport)
    graph = graph_cpu.to(dev)

    torch.manual_seed(args.seed ^ 0x7A193C35)
    start_update = 0
    seed_cursor = args.seed
    total_games = 0
    out_path = Path(args.out)
    pool_dir = Path(args.pool_dir) if args.pool_dir else (out_path.parent / f"{out_path.stem}_pool")
    pfsp_pool = PFSPSnapshotPool(
        pool_dir,
        stage2_games=args.stage2_games,
        archive_every_games=args.archive_every_games,
        selfplay_ratio=args.pfsp_selfplay_ratio,
        ema_alpha=args.pfsp_ema_alpha,
    )

    if args.resume:
        model, ck = load_v10_checkpoint(args.resume, dev)
        optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr)
        if ck.get("optimizer") is not None:
            optimizer.load_state_dict(ck["optimizer"])
        start_update = int(ck.get("update", 0))
        seed_cursor = int(ck.get("seed_cursor", args.seed))
        total_games = int(ck.get("total_games", 0))
        if ck.get("pfsp_pool"):
            pfsp_pool.load_state_dict(ck["pfsp_pool"])
    else:
        model = V10Model().to(dev)
        optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr)

    total_updates = int(args.total_updates) if args.total_updates is not None else max(1, start_update + args.updates)
    kl_ref_model = None
    kl_ref_rule_emb = None
    if args.kl_ref and (args.kl_coef_start > 0.0 or args.kl_coef_end > 0.0):
        kl_ref_model, _ = load_v10_checkpoint(args.kl_ref, dev)
        kl_ref_model.eval()
        for param in kl_ref_model.parameters():
            param.requires_grad_(False)
        with torch.no_grad():
            kl_ref_rule_emb = kl_ref_model._compile_rules(graph, use_cache=True).detach()
    starts = build_shuffled_matchups(args.lanes, args.seed, seed_cursor=seed_cursor)
    pending = [[] for _ in range(args.lanes)]
    lane_assignments = [None] * args.lanes
    matchmaker_rng = np.random.default_rng(args.seed ^ 0x2B992DDF)
    opp_generator = torch.Generator(device=dev)

    # Single persistent native server across all updates so long games finish naturally
    with V10Client(
        args.dll,
        args.lanes,
        matchups=starts,
        transport=transport,
    ) as client:
        for step_idx in range(args.updates):
            update = start_update + step_idx
            t0 = time.perf_counter()
            seed = args.seed + update
            cur_lr = compute_lr(
                update,
                peak_lr=args.lr,
                min_lr=args.min_lr,
                warmup_updates=args.warmup_updates,
                total_updates=total_updates,
            )
            cur_ent = compute_entropy_coef(
                update,
                start_ent=args.entropy_start,
                end_ent=args.entropy_end,
                total_updates=total_updates,
            )
            for pg in optimizer.param_groups:
                pg["lr"] = cur_lr

            stage2_active = pfsp_pool.is_stage2_active(total_games)
            g = torch.Generator(device=dev).manual_seed(seed ^ 0x1CAE89D3)
            opp_generator.manual_seed(seed ^ 0x517CC1B7)
            rows, counts = collect(
                client,
                model,
                graph,
                dev,
                g,
                pending=pending,
                ticks=args.ticks,
                gamma=args.gamma,
                lam=args.lam,
                required=args.min_steps,
                policy_version=update,
                use_bf16=use_bf16,
                lane_cap=args.micro_lanes,
                token_cap=args.micro_tokens,
                pfsp_pool=pfsp_pool,
                stage2_active=stage2_active,
                lane_assignments=lane_assignments,
                matchmaker_rng=matchmaker_rng,
                opp_generator=opp_generator,
            )
            if len(rows) < args.min_steps:
                raise RuntimeError(f"insufficient completed rollout ({len(rows)} < {args.min_steps}); no update")
            value_only = update < int(args.value_warmup_updates)
            cur_kl = 0.0
            if not value_only and kl_ref_model is not None:
                kl_u = update - int(args.value_warmup_updates)
                if args.kl_decay_updates > 0:
                    prog = min(1.0, max(0.0, float(kl_u) / float(args.kl_decay_updates)))
                    cur_kl = float(args.kl_coef_start) + (float(args.kl_coef_end) - float(args.kl_coef_start)) * prog
                else:
                    cur_kl = float(args.kl_coef_start)
            opt_stats = optimize(
                model,
                graph,
                optimizer,
                rows,
                dev,
                np.random.default_rng(seed),
                epochs=args.epochs,
                size=args.batch_size,
                clip=args.clip,
                entropy=cur_ent,
                policy_version=update,
                use_bf16=use_bf16,
                kl_ref_model=kl_ref_model,
                kl_ref_rule_emb=kl_ref_rule_emb,
                kl_coef=cur_kl,
                value_only=value_only,
            )
            total_games += int(counts["valid_games"])
            seed_cursor += args.lanes
            archived = pfsp_pool.maybe_archive(total_games, model, optimizer, update + 1, seed_cursor)
            if stage2_active and counts["pfsp_games"] > 0:
                pfsp_pool.save_manifest()
            elapsed = time.perf_counter() - t0
            telem = counts.get("telemetry", {})
            games_s = round(float(counts["valid_games"]) / max(elapsed, 1e-6), 3)
            max_face_dmg = telem.get("max_turn_face_dmg", 0)
            burst20_rate = 1.0 if max_face_dmg >= 20 else 0.0
            record = {
                "update": update + 1,
                "transport": transport,
                "bf16": use_bf16,
                "elapsed_s": round(elapsed, 4),
                "games_s": games_s,
                "lr": round(cur_lr, 8),
                "entropy_coef": round(cur_ent, 6),
                "total_games": total_games,
                "stage2_active": stage2_active,
                "archived_snapshots": [a["id"] for a in archived],
                "pfsp_pool": pfsp_pool.summary(),
                **counts,
                **opt_stats,
            }
            print(json.dumps(record), flush=True)
            if args.metrics_out:
                mpath = Path(args.metrics_out)
                mpath.parent.mkdir(parents=True, exist_ok=True)
                with mpath.open("a", encoding="utf-8") as mf:
                    mf.write(json.dumps(record) + "\n")
            save_checkpoint(
                out_path,
                model,
                optimizer,
                update + 1,
                seed_cursor,
                total_games=total_games,
                pfsp_pool=pfsp_pool,
            )


if __name__ == "__main__":
    main()

