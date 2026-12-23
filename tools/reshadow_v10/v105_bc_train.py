"""V10.5 Pure-AST Symbolic Teacher Behavioral Cloning + WDL Value + 3 Hindsight Aux Cold-Start Trainer.

Loads an RV10BC01 (.bin or .bin.gz) trajectory file exported by `DeckSearch.dll --v10-export-bc`
and trains the 14.3M 6-layer V105Model with:
  1) Win-weighted Policy Cross-Entropy (emphasizing winning Roach OTK & strong midgame trajectories)
  2) Pure Monte Carlo (gamma=1.0) WDL Cross-Entropy (bounded v = P(W) - P(L) in [-1, +1])
  3) 3 Training-Only Hindsight Aux Heads:
       - rem_turns_norm       (turns remaining / 12)
       - opp_next_dmg_norm    (opponent's exact next-turn face damage / 20)
       - own_future_burst_norm (own max single-turn face damage remaining / 20)
"""
from __future__ import annotations

import argparse
import gzip
import math
import struct
import sys
import time
from contextlib import nullcontext
from dataclasses import dataclass
from pathlib import Path
from typing import List, Tuple

_THIS_DIR = Path(__file__).resolve().parent
_REPO_ROOT = _THIS_DIR.parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

import numpy as np
import torch
import torch.nn.functional as F

from tools.reshadow_v10.client import (
    EXTRA_OPT_DIM,
    _observation,
    collate_v10_frames,
    load_model_export,
)
from tools.reshadow_v10.exit_train import save_v105_checkpoint
from tools.reshadow_v10.v105_wdl import V105Model, make_v105_large_config

MAX_EVENTS_MODEL = 32
_STEP_HDR = struct.Struct("<9i")
_OPT_STRUCT = struct.Struct("<11i16f")


def _read_exact(f, n: int) -> bytes:
    buf = f.read(n)
    if len(buf) != n:
        raise EOFError(f"Unexpected EOF reading {n} bytes (got {len(buf)})")
    return buf


def _ints(f, n: int) -> Tuple[int, ...]:
    return struct.unpack(f"<{n}i", _read_exact(f, 4 * n))


def _read_option_row(f):
    vals = _OPT_STRUCT.unpack(_read_exact(f, _OPT_STRUCT.size))
    int_vals = np.array(vals[:11], dtype=np.int32)
    ext = np.array(vals[11:], dtype=np.float32)
    opt = {
        "step": int(vals[0]),
        "action_kind": int(vals[1]),
        "entity_index": int(vals[2]),
        "mode_id": int(vals[3]),
        "native_index": int(vals[4]),
        "source_rule": int(vals[5]),
        "target_rule": int(vals[6]),
        "product_rule": int(vals[7]),
        "operator_rule": int(vals[8]),
        "multiplicity": int(vals[9]),
        "is_chosen": bool(vals[10]),
        "opt": ext,
    }
    return opt, int_vals, ext


@dataclass
class V105BcSample:
    frame: dict
    action: int
    outcome_class: int  # 0=loss, 1=draw, 2=win
    rem_turns_norm: float
    opp_next_dmg_norm: float
    own_future_burst_norm: float
    policy_weight: float
    deck: int


def _compute_hindsight_targets(ep_steps: List[Tuple[dict, int, int, int, int]], winner: int, roach_max_face: int) -> List[V105BcSample]:
    n = len(ep_steps)
    if n == 0:
        return []
    seats = [s[2] for s in ep_steps]
    turns = [s[4] for s in ep_steps]
    hp0 = np.zeros(n, dtype=np.float32)
    hp1 = np.zeros(n, dtype=np.float32)
    for idx, (frame, _, seat, _, _) in enumerate(ep_steps):
        g = frame["observation"]["global_vec"]
        own_hp = float(g[1]) * 20.0
        opp_hp = float(g[2]) * 20.0
        if seat == 0:
            hp0[idx], hp1[idx] = own_hp, opp_hp
        else:
            hp0[idx], hp1[idx] = opp_hp, own_hp

    terminal_turn = max(turns)
    segs: List[Tuple[int, int, int, int, float]] = []
    i = 0
    while i < n:
        s = seats[i]
        t = turns[i]
        j = i + 1
        while j < n and seats[j] == s and turns[j] == t:
            j += 1
        opp_hp_start = hp1[i] if s == 0 else hp0[i]
        if j < n:
            opp_hp_end = hp1[j] if s == 0 else hp0[j]
        else:
            opp_hp_end = 0.0 if winner == s else (hp1[j - 1] if s == 0 else hp0[j - 1])
        dmg_dealt = max(0.0, float(opp_hp_start - opp_hp_end))
        segs.append((s, t, i, j, dmg_dealt))
        i = j

    step_opp_next = np.zeros(n, dtype=np.float32)
    step_own_burst = np.zeros(n, dtype=np.float32)
    n_seg = len(segs)
    for k, (s, _, a, b, _) in enumerate(segs):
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

    out: List[V105BcSample] = []
    for idx, (frame, act, actor, deck, turn_num) in enumerate(ep_steps):
        if winner < 0:
            cls = 1
            pw = 1.0
        elif actor == winner:
            cls = 2
            pw = 3.5 if (deck == 8 and roach_max_face >= 15) else 2.2
        else:
            cls = 0
            pw = 0.75
        rem = max(0.0, min(2.0, (float(terminal_turn) - float(turn_num)) / 12.0))
        out.append(
            V105BcSample(
                frame=frame,
                action=int(act),
                outcome_class=cls,
                rem_turns_norm=rem,
                opp_next_dmg_norm=float(step_opp_next[idx]),
                own_future_burst_norm=float(step_own_burst[idx]),
                policy_weight=float(pw),
                deck=int(deck),
            )
        )
    return out


def load_v105_bc_dataset(path: Path) -> Tuple[List[V105BcSample], dict]:
    opener = gzip.open if str(path).endswith(".gz") else open
    samples: List[V105BcSample] = []
    stats = {"games": 0, "steps": 0, "d8_games": 0, "d8_wins": 0, "d8_burst15": 0, "d8_burst20": 0, "z_held": 0, "z_leg": 0}
    t0 = time.perf_counter()

    with opener(path, "rb") as f:
        magic = _read_exact(f, 8)
        if magic != b"RV10BC01":
            raise ValueError(f"Unexpected BC magic: {magic!r}")
        while True:
            raw_n = f.read(4)
            if not raw_n or len(raw_n) < 4:
                break
            (step_count,) = struct.unpack("<i", raw_n)
            if step_count < 0:
                break
            winner, d0, d1, first, roach_max_face, z_held, z_leg = struct.unpack("<7i", _read_exact(f, 7 * 4))

            ep_steps: List[Tuple[dict, int, int, int, int]] = []
            for _ in range(step_count):
                sh = _STEP_HDR.unpack(_read_exact(f, _STEP_HDR.size))
                actor, deck, teacher_opt, n_opts, min_sel, max_sel, turn_actions, turn_num, is_prompt = sh
                prior = np.frombuffer(_read_exact(f, 15 * 4), dtype="<f4").copy()
                obs = _observation(f, bytearray(65536))
                if len(obs["event"]) > MAX_EVENTS_MODEL:
                    obs["event"] = obs["event"][-MAX_EVENTS_MODEL:].copy()
                    obs["event_subject_rule"] = obs["event_subject_rule"][-MAX_EVENTS_MODEL:].copy()
                    obs["event_target_rule"] = obs["event_target_rule"][-MAX_EVENTS_MODEL:].copy()

                opt_mat = np.empty((n_opts, 12), dtype=np.int32)
                opt_ext = np.empty((n_opts, EXTRA_OPT_DIM), dtype=np.float32)
                options = []
                for j in range(n_opts):
                    opt, vals_arr, ext = _read_option_row(f)
                    (cnt,) = _ints(f, 1)
                    members = _ints(f, cnt) if cnt > 0 else ()
                    opt["native_indices"] = members
                    opt["extra"] = ext
                    opt_mat[j, :11] = vals_arr
                    opt_mat[j, 11] = cnt
                    opt_ext[j] = ext
                    options.append(opt)

                (pn,) = _ints(f, 1)
                pfx_mat = np.empty((pn, 11), dtype=np.int32)
                pfx_ext = np.empty((pn, EXTRA_OPT_DIM), dtype=np.float32)
                prefix = []
                for j in range(pn):
                    popt, pvals, pext = _read_option_row(f)
                    popt["extra"] = pext
                    pfx_mat[j] = pvals
                    pfx_ext[j] = pext
                    prefix.append(popt)

                frame = {
                    "seat": actor,
                    "deck": deck,
                    "outcome": -2,
                    "episode": stats["games"] + 1,
                    "min_select": min_sel,
                    "max_select": max_sel,
                    "turn_actions": turn_actions,
                    "opponent_prior": prior,
                    "observation": obs,
                    "options": options,
                    "prefix": prefix,
                    "_opt_mat": opt_mat,
                    "_opt_ext": opt_ext,
                    "_pfx_mat": pfx_mat,
                    "_pfx_ext": pfx_ext,
                }
                ep_steps.append((frame, teacher_opt, actor, deck, turn_num))

            samples.extend(_compute_hindsight_targets(ep_steps, winner, roach_max_face))
            stats["games"] += 1
            stats["steps"] += len(ep_steps)
            if d0 == 8 or d1 == 8:
                if d0 == 8 and d1 != 8:
                    stats["d8_games"] += 1
                    if winner == 0:
                        stats["d8_wins"] += 1
                elif d1 == 8 and d0 != 8:
                    stats["d8_games"] += 1
                    if winner == 1:
                        stats["d8_wins"] += 1
                if roach_max_face >= 15:
                    stats["d8_burst15"] += 1
                if roach_max_face >= 20:
                    stats["d8_burst20"] += 1
                stats["z_held"] += z_held
                stats["z_leg"] += z_leg

    dt = time.perf_counter() - t0
    zpct = 100.0 * stats["z_held"] / max(1, stats["z_leg"])
    wr = 100.0 * stats["d8_wins"] / max(1, stats["d8_games"])
    print(
        f"[V10.5-BC] Loaded {stats['games']} games, {stats['steps']} steps in {dt:.1f}s | "
        f"D8_vs_Opp WR={stats['d8_wins']}/{stats['d8_games']} ({wr:.1f}%) "
        f">=15={stats['d8_burst15']} >=20={stats['d8_burst20']} zHold={zpct:.1f}%",
        flush=True,
    )
    return samples, stats


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dll", required=True)
    p.add_argument("--bc-file", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--epochs", type=int, default=8)
    p.add_argument("--batch-size", type=int, default=2048)
    p.add_argument("--micro-size", type=int, default=256)
    p.add_argument("--lr", type=float, default=4.0e-4)
    p.add_argument("--min-lr", type=float, default=6.0e-5)
    p.add_argument("--wdl-coef", type=float, default=1.0)
    p.add_argument("--aux-coef", type=float, default=0.25)
    p.add_argument("--seed", type=int, default=20261222)
    p.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
    args = p.parse_args()

    dev = torch.device(args.device)
    use_bf16 = dev.type == "cuda" and torch.cuda.is_bf16_supported(including_emulation=False)
    amp_ctx = torch.autocast(device_type="cuda", dtype=torch.bfloat16) if use_bf16 else nullcontext()

    torch.manual_seed(args.seed)
    rng = np.random.default_rng(args.seed)

    graph = load_model_export(args.dll, "cpu").to(dev)
    rule_count = int(graph.rule_to_node.numel())
    samples, stats = load_v105_bc_dataset(Path(args.bc_file))
    # Filter trivial 1-option frames for policy efficiency while keeping multi-option decisions
    train_samples = [s for s in samples if len(s.frame["options"]) >= 2]
    print(f"[V10.5-BC] Training samples (n_opts>=2): {len(train_samples)} / {len(samples)}", flush=True)

    model = V105Model(
        make_v105_large_config(),
        value_hidden_dim=768,
        value_queries=4,
        aux_dim=3,
        use_token_type_emb=True,
    ).to(dev)
    n_params = sum(param.numel() for param in model.parameters())
    print(f"[V10.5-BC] Model params={n_params:,} dev={dev} bf16={use_bf16}", flush=True)

    optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=1e-4)
    n_total = len(train_samples)
    steps_per_epoch = max(1, (n_total + args.batch_size - 1) // args.batch_size)
    total_opt_steps = args.epochs * steps_per_epoch
    global_step = 0

    for ep in range(1, args.epochs + 1):
        t0 = time.perf_counter()
        model.train()
        order = rng.permutation(n_total)
        ep_pol = ep_wdl = ep_aux = ep_brier = ep_dmg = ep_brst = ep_acc = 0.0
        n_steps = 0

        for off in range(0, n_total, args.batch_size):
            ii = order[off : off + args.batch_size]
            n_big = len(ii)
            # Cosine LR with 5% warmup
            warmup = max(5, int(0.05 * total_opt_steps))
            if global_step < warmup:
                cur_lr = args.lr * float(global_step + 1) / float(warmup)
            else:
                prog = min(1.0, float(global_step - warmup) / float(max(1, total_opt_steps - warmup)))
                cur_lr = args.min_lr + 0.5 * (args.lr - args.min_lr) * (1.0 + math.cos(math.pi * prog))
            for pg in optimizer.param_groups:
                pg["lr"] = cur_lr

            optimizer.zero_grad(set_to_none=True)
            for m_off in range(0, n_big, args.micro_size):
                sub_ii = ii[m_off : m_off + args.micro_size]
                mb = [train_samples[int(i)] for i in sub_ii]
                frac = float(len(sub_ii)) / float(n_big)

                batch = collate_v10_frames(
                    [s.frame for s in mb],
                    dev,
                    rule_count=rule_count,
                    max_recent_events=model.cfg.max_recent_events,
                )
                with amp_ctx:
                    out = model(graph, batch, use_rule_cache=False)

                logp = out["option_log_probs"].float()
                act_t = torch.tensor([s.action for s in mb], dtype=torch.long, device=dev)
                pw_t = torch.tensor([s.policy_weight for s in mb], dtype=torch.float32, device=dev)
                nll = -logp.gather(1, act_t.unsqueeze(1)).squeeze(1)
                pol_loss = (nll * pw_t).sum() / pw_t.sum().clamp_min(1e-6)
                acc_val = (logp.argmax(dim=-1) == act_t).float().mean()

                wdl_logits = out["wdl_logits"].float()
                wdl_probs = out["wdl_probs"].float()
                y_cls = torch.tensor([s.outcome_class for s in mb], dtype=torch.long, device=dev)
                wdl_loss = F.cross_entropy(wdl_logits, y_cls)
                y_win = y_cls.float() * 0.5
                p_win = wdl_probs[:, 2] + 0.5 * wdl_probs[:, 1]
                brier = F.mse_loss(p_win, y_win)

                aux_pred = out["aux_pred"].float()
                aux_tgt = torch.tensor(
                    [[s.rem_turns_norm, s.opp_next_dmg_norm, s.own_future_burst_norm] for s in mb],
                    dtype=torch.float32,
                    device=dev,
                )
                aux_loss = F.smooth_l1_loss(aux_pred[:, :3], aux_tgt)
                dmg_mae = (aux_pred[:, 1] - aux_tgt[:, 1]).abs().mean() * 20.0
                brst_mae = (aux_pred[:, 2] - aux_tgt[:, 2]).abs().mean() * 20.0

                loss = pol_loss + args.wdl_coef * wdl_loss + args.aux_coef * aux_loss
                (loss * frac).backward()

                ep_pol += float(pol_loss.detach()) * frac
                ep_wdl += float(wdl_loss.detach()) * frac
                ep_aux += float(aux_loss.detach()) * frac
                ep_brier += float(brier.detach()) * frac
                ep_dmg += float(dmg_mae.detach()) * frac
                ep_brst += float(brst_mae.detach()) * frac
                ep_acc += float(acc_val.detach()) * frac

            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
            model.invalidate_rule_cache()
            global_step += 1
            n_steps += 1

        d = max(1, n_steps)
        dt = time.perf_counter() - t0
        print(
            f"[V10.5-BC] ep={ep:02d}/{args.epochs} lr={cur_lr:.2e} pol={ep_pol/d:.3f} acc={100*ep_acc/d:5.1f}% "
            f"wdl={ep_wdl/d:.3f} brier={ep_brier/d:.4f} dmgMAE={ep_dmg/d:.2f} brstMAE={ep_brst/d:.2f} dt={dt:.1f}s",
            flush=True,
        )

    out_path = Path(args.out)
    save_v105_checkpoint(
        out_path,
        model,
        None,
        update=0,
        seed_cursor=args.seed,
        total_games=0,
        rules_digest=graph.rules_digest,
        extra={"bc_stats": stats},
    )
    print(f"[V10.5-BC] SAVED -> {out_path}", flush=True)


if __name__ == "__main__":
    main()
