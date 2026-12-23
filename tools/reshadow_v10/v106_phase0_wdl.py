"""Reshadow V10.6 Phase 0: Shared WDL Value Head Warmup + True Fixed Offline Probe Replay Pool.

Strictly addresses P1-3 without re-running Step 0:
  1. Collects N complete, legal fixed-deck Deck 08 (Roach) vs Deck 04 (Rune) games on strictly
     disjoint Phase 0 seeds (50,000,001+) using frozen u800 (Roach T=1.0 vs frozen Rune argmax).
  2. Saves a compact fixed offline probe replay pool (`phase0_offline_pool.pt`, ~8k-12k real
     probed main-phase Roach frames) for Step 1 PPO's 25% offline ConditionLoss minibatch.
  3. Trains the shared WDLAttentionValueHead (512 hidden, 4 queries) on frozen u800 backbone
     state sequences `seq[:, :1+E+T_ev, :]` with strict 70/15/15 game-level split, evaluating
     held-out test WDL Cross-Entropy and Brier Score against the constant-prior baseline.
  4. Bundles the trained `wdl_value_head` together with the untouched Step 0 `condition_head`
     (verifying `step0_report.json` `all_pass == True`) into `phase0_shared_init.pt`.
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
    V10Client,
    collate_v10_frames,
    load_model_export,
)
from tools.reshadow_v10.v105_wdl import WDLAttentionValueHead
from tools.reshadow_v10.v106_condition import V106Model
from tools.reshadow_v10.v106_step0 import ROACH_DECK, RUNE_DECK, _make_matchups


def _compact_frame_for_replay(frame: dict) -> dict:
    """Strips redundant Python dict lists, keeping compact numpy arrays required by collate_v10_frames + probes."""
    obs = frame["observation"]
    obs_compact = {
        "seat": int(obs["seat"]),
        "turn": int(obs["turn"]),
        "is_choice_prompt": bool(obs["is_choice_prompt"]),
        "global_vec": np.array(obs["global_vec"], dtype=np.float32, copy=True),
        "entity": np.array(obs["entity"], dtype=np.float32, copy=True),
        "entity_rule": np.array(obs["entity_rule"], dtype=np.int32, copy=True),
        "event": np.array(obs["event"], dtype=np.float32, copy=True),
        "event_subject_rule": np.array(obs["event_subject_rule"], dtype=np.int32, copy=True),
        "event_target_rule": np.array(obs["event_target_rule"], dtype=np.int32, copy=True),
        "legal": np.array(obs["legal"], dtype=np.float32, copy=True),
        "action_rule": np.array(obs["action_rule"], dtype=np.int32, copy=True),
        "product_rule": np.array(obs["product_rule"], dtype=np.int32, copy=True),
        "own_hand_rows": np.array(obs["own_hand_rows"], dtype=np.int32, copy=True),
        "own_hand_held_turns": np.array(obs["own_hand_held_turns"], dtype=np.int32, copy=True),
    }
    p = frame["v106_probe"]
    probe_compact = {
        "hand_count": int(p["hand_count"]),
        "hand_rows": np.array(p["hand_rows"], dtype=np.int32, copy=True),
        "norm_target": np.array(p["norm_target"], dtype=np.float32, copy=True),
        "valid": np.array(p["valid"], dtype=bool, copy=True),
        "cond_valid": np.array(p["cond_valid"], dtype=bool, copy=True),
    }
    return {
        "seat": int(frame["seat"]),
        "deck": int(frame["deck"]),
        "min_select": int(frame["min_select"]),
        "max_select": int(frame["max_select"]),
        "turn_actions": int(frame["turn_actions"]),
        "opponent_prior": np.array(frame["opponent_prior"], dtype=np.float32, copy=True),
        "observation": obs_compact,
        "_opt_mat": np.array(frame["_opt_mat"], dtype=np.int32, copy=True),
        "_opt_ext": np.array(frame["_opt_ext"], dtype=np.float32, copy=True),
        "_pfx_mat": np.array(frame["_pfx_mat"], dtype=np.int32, copy=True),
        "_pfx_ext": np.array(frame["_pfx_ext"], dtype=np.float32, copy=True),
        "prefix": (),
        "v106_probe": probe_compact,
    }


def _collect_phase0_shard(cfg: dict) -> dict:
    torch.set_num_threads(int(cfg["threads"]))
    try:
        torch.set_num_interop_threads(1)
    except RuntimeError:
        pass
    os.environ["RESHADOW_V10_WORKERS"] = str(int(cfg["cs_workers"]))

    dll = Path(cfg["dll"])
    u800_path = Path(cfg["u800_path"])
    out_pt = Path(cfg["out_pt"])
    target_games = int(cfg["target_games"])
    lanes = int(cfg["lanes"])
    base_seed = int(cfg["base_seed"])
    roach_temp = float(cfg["roach_temp"])
    shard_tag = str(cfg["shard_tag"])
    max_replay_frames = int(cfg["max_replay_frames"])

    device = torch.device("cpu")
    rule_graph = load_model_export(dll, device=device, cwd=_REPO_ROOT)
    rule_count = int(rule_graph.rule_to_node.numel())
    model, _ = V106Model.from_v10_checkpoint(u800_path, device=device, use_resource_adapter=False)
    model.eval()

    matchups = _make_matchups(lanes, base_seed)
    lane_wdl_bufs: List[List[Tuple[np.ndarray, int]]] = [[] for _ in range(lanes)]
    lane_rep_bufs: List[List[dict]] = [[] for _ in range(lanes)]

    wdl_seqs: List[np.ndarray] = []  # variable-length [state_len, 256] float16
    wdl_cls: List[int] = []
    wdl_gid: List[int] = []
    replay_frames: List[dict] = []

    valid_games = invalid_games = roach_wins = roach_draws = 0
    rng = torch.Generator(device=device).manual_seed(base_seed + 555)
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
        while valid_games < target_games:
            frames = client.frames
            batch = collate_v10_frames(frames, device=device, rule_count=rule_count)
            with torch.inference_mode():
                seq, seq_valid, E, T_ev, P, O = model.encode_backbone(rule_graph, batch, use_rule_cache=True)
                global_h = seq[:, 0, :]
                opt_offset = 1 + E + T_ev + P
                opt_h = seq[:, opt_offset : opt_offset + O, :]
                g_exp = global_h.unsqueeze(1).expand_as(opt_h)
                pair_in = torch.cat([opt_h, g_exp, opt_h * g_exp], dim=-1)
                raw_base = model.policy_head(pair_in).squeeze(-1).float()
                if model.cfg.logit_softcap > 0:
                    raw_base = model.cfg.logit_softcap * torch.tanh(raw_base / model.cfg.logit_softcap)
                logits = raw_base.masked_fill(~batch.option_valid, -torch.inf)

                state_len = 1 + E + T_ev
                state_seq_np = seq[:, :state_len, :].cpu().numpy()
                state_val_np = seq_valid[:, :state_len].cpu().numpy()

                acts = np.empty(lanes, dtype=np.int32)
                for i, f in enumerate(frames):
                    if f["deck"] == ROACH_DECK and roach_temp > 0.0:
                        probs = F.softmax(logits[i] / roach_temp, dim=-1)
                        acts[i] = int(torch.multinomial(probs, 1, generator=rng).item())
                    else:
                        acts[i] = int(logits[i].argmax().item())

            for i, f in enumerate(frames):
                if f["deck"] != ROACH_DECK:
                    continue
                is_root = (not f["observation"]["is_choice_prompt"]) and (len(f["prefix"]) == 0)
                if not is_root:
                    continue
                # Store compact valid-only state token matrix [N_valid, 256] float16 for exact WDL pooling!
                vm = state_val_np[i]
                lane_wdl_bufs[i].append((state_seq_np[i, vm].astype(np.float16, copy=True), int(f["observation"]["turn"])))
                if f.get("v106_probe") is not None and f["v106_probe"]["hand_count"] > 0 and len(replay_frames) < max_replay_frames:
                    lane_rep_bufs[i].append(_compact_frame_for_replay(f))

            next_frames = client.step(acts)
            for i, nf in enumerate(next_frames):
                outcome = nf["outcome"]
                if outcome == ONGOING:
                    continue
                wbuf = lane_wdl_bufs[i]
                rbuf = lane_rep_bufs[i]
                lane_wdl_bufs[i] = []
                lane_rep_bufs[i] = []
                if outcome == INVALID:
                    invalid_games += 1
                    continue
                op_tel = nf["operating_telemetry"]
                d0, d1 = int(op_tel[0]), int(op_tel[1])
                assert {d0, d1} == {ROACH_DECK, RUNE_DECK}, f"Fixed-deck violation in Phase 0: {d0},{d1}"
                r_seat = 0 if d0 == ROACH_DECK else 1
                if outcome == -1:
                    r_cls = 1
                    roach_draws += 1
                elif outcome == r_seat:
                    r_cls = 2
                    roach_wins += 1
                else:
                    r_cls = 0

                gid = valid_games
                valid_games += 1
                for s_arr, _turn in wbuf:
                    wdl_seqs.append(s_arr)
                    wdl_cls.append(r_cls)
                    wdl_gid.append(gid)
                if len(replay_frames) < max_replay_frames:
                    need = max_replay_frames - len(replay_frames)
                    replay_frames.extend(rbuf[:need])

                if valid_games % 32 == 0 or valid_games >= target_games:
                    el = time.perf_counter() - t0
                    print(
                        f"[Phase0-Collect[{shard_tag}]] games={valid_games}/{target_games} ({valid_games/max(0.1,el):.2f} g/s) "
                        f"inv={invalid_games} wdl_samples={len(wdl_seqs)} replay={len(replay_frames)} "
                        f"WR={100.0*roach_wins/max(1,valid_games):.1f}%",
                        flush=True,
                    )

    out_pt.parent.mkdir(parents=True, exist_ok=True)
    torch.save(
        {
            "meta": {
                "valid_games": valid_games,
                "invalid_games": invalid_games,
                "roach_wins": roach_wins,
                "roach_draws": roach_draws,
                "base_seed": base_seed,
            },
            "wdl_seqs": wdl_seqs,
            "wdl_cls": np.asarray(wdl_cls, dtype=np.int64),
            "wdl_gid": np.asarray(wdl_gid, dtype=np.int32),
            "replay_frames": replay_frames,
        },
        out_pt,
    )
    return {"out_pt": str(out_pt)}


def _collate_wdl_batch(seqs: List[np.ndarray], indices: np.ndarray) -> Tuple[torch.Tensor, torch.Tensor]:
    B = len(indices)
    max_n = max(seqs[int(i)].shape[0] for i in indices)
    D = seqs[int(indices[0])].shape[1]
    x = torch.zeros((B, max_n, D), dtype=torch.float32)
    m = torch.zeros((B, max_n), dtype=torch.bool)
    for b, idx in enumerate(indices):
        arr = seqs[int(idx)]
        n = arr.shape[0]
        x[b, :n] = torch.from_numpy(arr.astype(np.float32))
        m[b, :n] = True
    return x, m


def _eval_wdl(head: WDLAttentionValueHead, seqs: List[np.ndarray], cls: np.ndarray, indices: np.ndarray) -> dict:
    head.eval()
    ce_sum = 0.0
    brier_sum = 0.0
    n_tot = len(indices)
    with torch.no_grad():
        for start in range(0, n_tot, 256):
            idx = indices[start : start + 256]
            x, m = _collate_wdl_batch(seqs, idx)
            y = torch.from_numpy(cls[idx])
            _val, logits, _aux = head(x, m)
            ce_sum += float(F.cross_entropy(logits, y, reduction="sum").item())
            probs = F.softmax(logits, dim=-1)
            onehot = F.one_hot(y, num_classes=3).float()
            brier_sum += float(((probs - onehot) ** 2).sum(dim=-1).sum().item())
    return {
        "n": int(n_tot),
        "ce": ce_sum / max(1, n_tot),
        "brier": brier_sum / max(1, n_tot),
    }


def build_phase0_artifacts(args: argparse.Namespace) -> None:
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    step0_report_path = out_dir / "step0_report.json"
    step0_cond_path = out_dir / "condition_head_step0.pt"
    assert step0_report_path.exists(), f"Missing Step 0 report: {step0_report_path}"
    assert step0_cond_path.exists(), f"Missing Step 0 ConditionHead: {step0_cond_path}"
    step0_report = json.loads(step0_report_path.read_text(encoding="utf-8"))
    if not step0_report.get("all_pass", False):
        raise RuntimeError("Refusing to build Phase 0 bundle: Step 0 did not pass all 6 gates!")
    step0_cond_ck = torch.load(str(step0_cond_path), map_location="cpu", weights_only=False)

    dll = _REPO_ROOT / "tools" / "decksearch" / "bin" / "Release" / "net10.0" / "DeckSearch.dll"
    u800 = _REPO_ROOT / "artifacts" / "v10_all14_u800_final.pt"

    shard_paths = [out_dir / f"phase0_shard_{si}.pt" for si in range(args.procs)]
    t0 = time.perf_counter()
    cfgs = []
    for si in range(args.procs):
        cfgs.append(
            {
                "dll": str(dll),
                "u800_path": str(u800),
                "out_pt": str(shard_paths[si]),
                "target_games": math.ceil(args.games / args.procs),
                "lanes": args.lanes,
                "base_seed": args.seed + si * 1000003,
                "roach_temp": args.roach_temp,
                "threads": args.threads,
                "cs_workers": 2,
                "shard_tag": f"P0S{si}",
                "max_replay_frames": math.ceil(args.replay_pool_size / args.procs),
            }
        )

    with ProcessPoolExecutor(max_workers=args.procs) as ex:
        list(ex.map(_collect_phase0_shard, cfgs))

    wdl_seqs: List[np.ndarray] = []
    wdl_cls_parts: List[np.ndarray] = []
    wdl_gid_parts: List[np.ndarray] = []
    replay_frames: List[dict] = []
    total_valid = total_invalid = total_wins = total_draws = 0
    gid_off = 0
    for sp in shard_paths:
        sd = torch.load(str(sp), map_location="cpu", weights_only=False)
        m = sd["meta"]
        total_valid += int(m["valid_games"])
        total_invalid += int(m["invalid_games"])
        total_wins += int(m["roach_wins"])
        total_draws += int(m["roach_draws"])
        wdl_seqs.extend(sd["wdl_seqs"])
        wdl_cls_parts.append(sd["wdl_cls"])
        wdl_gid_parts.append(sd["wdl_gid"] + gid_off)
        gid_off += int(m["valid_games"])
        replay_frames.extend(sd["replay_frames"])
        sp.unlink(missing_ok=True)

    wdl_cls = np.concatenate(wdl_cls_parts, axis=0)
    wdl_gid = np.concatenate(wdl_gid_parts, axis=0)

    # Save fixed offline probe replay pool (P1-3)
    pool_path = out_dir / "phase0_offline_pool.pt"
    torch.save(
        {
            "format": "reshadow-v10.6-offline-probe-pool/1",
            "base_seed": args.seed,
            "games": total_valid,
            "invalid_games": total_invalid,
            "frames": replay_frames,
        },
        pool_path,
    )
    print(
        f"[Phase0-Pool] Saved fixed offline probe replay pool: {pool_path} "
        f"({len(replay_frames)} frames, {pool_path.stat().st_size / (1024*1024):.1f}MB)",
        flush=True,
    )

    # Strict 70/15/15 game-level split for shared WDL warmup
    torch.manual_seed(args.seed)
    rng_np = np.random.default_rng(args.seed)
    ug = rng_np.permutation(np.unique(wdl_gid))
    n_tr = int(round(0.70 * len(ug)))
    n_va = int(round(0.15 * len(ug)))
    tr_g = set(ug[:n_tr].tolist())
    va_g = set(ug[n_tr : n_tr + n_va].tolist())
    te_g = set(ug[n_tr + n_va :].tolist())

    idx_tr = np.array([i for i in range(len(wdl_gid)) if int(wdl_gid[i]) in tr_g], dtype=np.int64)
    idx_va = np.array([i for i in range(len(wdl_gid)) if int(wdl_gid[i]) in va_g], dtype=np.int64)
    idx_te = np.array([i for i in range(len(wdl_gid)) if int(wdl_gid[i]) in te_g], dtype=np.int64)

    # Constant-prior baseline on held-out test split
    tr_counts = np.bincount(wdl_cls[idx_tr], minlength=3).astype(np.float64)
    prior_p = (tr_counts + 1e-6) / (tr_counts.sum() + 3e-6)
    te_y = wdl_cls[idx_te]
    prior_ce = float(-np.log(prior_p[te_y]).mean())
    te_oh = np.eye(3, dtype=np.float64)[te_y]
    prior_brier = float(((prior_p[None, :] - te_oh) ** 2).sum(axis=1).mean())

    wdl_head = WDLAttentionValueHead(dim=256, hidden_dim=512, n_queries=4, aux_dim=3)
    opt = torch.optim.AdamW(wdl_head.parameters(), lr=args.lr, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=args.epochs, eta_min=args.lr * 0.05)

    best_va_ce = float("inf")
    best_wdl_state = None
    for ep in range(1, args.epochs + 1):
        wdl_head.train()
        perm = rng_np.permutation(idx_tr)
        tr_ce_sum = 0.0
        for start in range(0, len(perm), args.batch_size):
            bi = perm[start : start + args.batch_size]
            x, m = _collate_wdl_batch(wdl_seqs, bi)
            y = torch.from_numpy(wdl_cls[bi])
            opt.zero_grad(set_to_none=True)
            _val, logits, _aux = wdl_head(x, m)
            loss = F.cross_entropy(logits, y)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(wdl_head.parameters(), 1.0)
            opt.step()
            tr_ce_sum += float(loss.item()) * len(bi)
        sched.step()

        va_res = _eval_wdl(wdl_head, wdl_seqs, wdl_cls, idx_va)
        if va_res["ce"] < best_va_ce:
            best_va_ce = va_res["ce"]
            best_wdl_state = {k: v.detach().cpu().clone() for k, v in wdl_head.state_dict().items()}
        if ep in (1, 5, 10, args.epochs):
            print(
                f"[Phase0-WDL] ep={ep:02d}/{args.epochs} tr_ce={tr_ce_sum/max(1,len(idx_tr)):.4f} "
                f"va_ce={va_res['ce']:.4f} va_brier={va_res['brier']:.4f}",
                flush=True,
            )

    assert best_wdl_state is not None
    wdl_head.load_state_dict(best_wdl_state)
    te_res = _eval_wdl(wdl_head, wdl_seqs, wdl_cls, idx_te)
    va_best = _eval_wdl(wdl_head, wdl_seqs, wdl_cls, idx_va)

    bundle_path = out_dir / "phase0_shared_init.pt"
    bundle_meta = {
        "format": "reshadow-v10.6-phase0-shared/1",
        "step0_all_pass": True,
        "step0_gates": step0_report["gates"],
        "phase0_seed": args.seed,
        "phase0_games": total_valid,
        "phase0_invalid_games": total_invalid,
        "phase0_roach_wr": total_wins / max(1, total_valid),
        "wdl_samples_total": int(len(wdl_cls)),
        "offline_replay_frames": int(len(replay_frames)),
        "wdl_val": va_best,
        "wdl_test": te_res,
        "wdl_prior_test": {"ce": prior_ce, "brier": prior_brier},
        "elapsed_sec": time.perf_counter() - t0,
    }
    torch.save(
        {
            "format": "reshadow-v10.6-phase0-shared/1",
            "step0_all_pass": True,
            "wdl_value_head": best_wdl_state,
            "condition_head": step0_cond_ck["condition_head"],
            "meta": bundle_meta,
        },
        bundle_path,
    )
    (out_dir / "phase0_report.json").write_text(json.dumps(bundle_meta, indent=2), encoding="utf-8")
    print(
        f"\n[Phase0 DONE] Saved shared bundle: {bundle_path}\n"
        f"  Prior Baseline Test : CE={prior_ce:.4f}  Brier={prior_brier:.4f}\n"
        f"  Shared WDL Head Test: CE={te_res['ce']:.4f}  Brier={te_res['brier']:.4f}\n"
        f"  Fixed Replay Pool   : {len(replay_frames)} real probed frames ({pool_path})\n"
        f"  Step 0 ConditionHead: preserved untouched (all_pass=True)\n",
        flush=True,
    )


def main() -> None:
    p = argparse.ArgumentParser(description="V10.6 Phase 0 Shared WDL Init + Fixed Offline Probe Pool Builder")
    p.add_argument("--games", type=int, default=256)
    p.add_argument("--replay-pool-size", type=int, default=8192)
    p.add_argument("--lanes", type=int, default=16)
    p.add_argument("--procs", type=int, default=4)
    p.add_argument("--threads", type=int, default=4)
    p.add_argument("--seed", type=int, default=50000001)
    p.add_argument("--roach-temp", type=float, default=1.0)
    p.add_argument("--epochs", type=int, default=15)
    p.add_argument("--batch-size", type=int, default=256)
    p.add_argument("--lr", type=float, default=5e-4)
    p.add_argument("--out-dir", type=Path, default=_REPO_ROOT / "artifacts" / "v106_step0")
    args = p.parse_args()
    build_phase0_artifacts(args)


if __name__ == "__main__":
    main()
