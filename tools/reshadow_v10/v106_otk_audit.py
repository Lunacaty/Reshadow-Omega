"""Auditable V10.6 Bypass OTK & Combo Telemetry Runner.

Runs strict read-only engine-side solver audits (via V106OtkAudit.cs / RESHADOW_V106_OTK_AUDIT_JSONL)
on unbiased consecutive openings, comparing u800, Control, and Arm A under identical hardware/precision
with zero policy override, zero reward shaping, and zero fog-of-war leakage.

Metrics reported (all engine-verified executable paths):
  1. Reach16             : fraction of games reaching an engine-verified >=16 face-damage line (T >= 5)
  2. Lethal16Conversion  : conversion rate when opp_hp >= 16 AND solver verified same-turn lethal
  3. MissedLethal16      : count of turns where opp_hp >= 16 AND verified lethal existed, yet failed to kill
  4. BurstPeak (T5..T9)  : distribution of verified executable single-turn burst at start of T5..T9
  + Explicit SolverUnknown / timeout tracking
  + Exact 4-quadrant breakdown (A-only wins, Control-only wins, Both wins, Both losses)
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from contextlib import nullcontext
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np
import torch

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from tools.reshadow_v10.client import INVALID, ONGOING, V10Client, resolve_transport
from tools.reshadow_v10.model import V10Model, V10ModelConfig
from tools.reshadow_v10.v106_condition import V106Model
from tools.reshadow_v10.v106_train_ppo import (
    ROACH_DECK,
    RUNE_DECK,
    collate_v10_frames,
    load_model_export,
    load_v106_checkpoint,
    make_eval_schedule,
    paired_bootstrap_ci,
)


def run_audited_eval(
    *,
    dll: Path,
    rule_graph,
    learner: V106Model | V10Model,
    frozen_u800: V10Model,
    games: int,
    lanes: int,
    eval_seed: int,
    device: torch.device,
    out_jsonl: Path,
    solver_budget: int = 240,
    transport: str = "auto",
    use_bf16: bool = False,
    enable_audit: bool = True,
) -> List[dict]:
    """Runs deterministic paired evaluation with optional C# bypass OTK audit sidecar."""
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
    all_audit_by_key: Dict[str, dict] = {}
    outcome_by_key: Dict[str, dict] = {}

    tmp_dir = out_jsonl.parent / f".tmp_{out_jsonl.stem}"
    if enable_audit:
        tmp_dir.mkdir(parents=True, exist_ok=True)

    prev_audit_env = os.environ.get("RESHADOW_V106_OTK_AUDIT_JSONL")
    prev_budget_env = os.environ.get("RESHADOW_V106_OTK_BUDGET")
    try:
        for chunk_idx, offset in enumerate(range(0, games, lanes)):
            chunk = schedule[offset : offset + lanes]
            n_cur = len(chunk)
            matchups = np.array([[c["cell"], c["seed"], -1] for c in chunk], dtype=np.int32)
            done_lane = [False] * n_cur

            chunk_file = tmp_dir / f"chunk_{chunk_idx:04d}.jsonl"
            if enable_audit:
                if chunk_file.exists():
                    chunk_file.unlink()
                os.environ["RESHADOW_V106_OTK_AUDIT_JSONL"] = str(chunk_file)
                os.environ["RESHADOW_V106_OTK_BUDGET"] = str(solver_budget)
            else:
                os.environ.pop("RESHADOW_V106_OTK_AUDIT_JSONL", None)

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
                    al = [i for i in range(n_cur) if not done_lane[i] and frames[i]["deck"] == ROACH_DECK]
                    ao = [i for i in range(n_cur) if not done_lane[i] and frames[i]["deck"] == RUNE_DECK]

                    with torch.inference_mode(), amp_ctx:
                        if al:
                            bl = collate_v10_frames([frames[i] for i in al], device=device, rule_count=rule_count)
                            out = (
                                learner(rule_graph, bl, use_rule_cache=True, resource_mode="off")
                                if is_v106
                                else learner(rule_graph, bl, use_rule_cache=True)
                            )
                            pk = out["logits"].argmax(dim=-1).cpu().numpy()
                            for k, li in enumerate(al):
                                acts[li] = int(pk[k])
                        if ao:
                            bo = collate_v10_frames([frames[i] for i in ao], device=device, rule_count=rule_count)
                            out_o = frozen_u800(rule_graph, bo, use_rule_cache=True)
                            pk_o = out_o["logits"].argmax(dim=-1).cpu().numpy()
                            for k, li in enumerate(ao):
                                acts[li] = int(pk_o[k])

                    nf = client.step(acts)
                    for i in range(n_cur):
                        if done_lane[i]:
                            continue
                        oc = int(nf[i]["outcome"])
                        if oc == ONGOING:
                            continue
                        done_lane[i] = True
                        sp = chunk[i]
                        outcome_by_key[sp["key"]] = {
                            "key": sp["key"],
                            "seed": sp["seed"],
                            "roach_seat": sp["roach_seat"],
                            "first": sp["first"],
                            "outcome": oc,
                            "win": oc == sp["roach_seat"],
                            "invalid": oc == INVALID,
                        }

            if enable_audit and chunk_file.exists():
                for line in chunk_file.read_text(encoding="utf-8").splitlines():
                    if not line.strip():
                        continue
                    rec = json.loads(line)
                    k = rec["key"]
                    if k in outcome_by_key and k not in all_audit_by_key:
                        all_audit_by_key[k] = rec
                chunk_file.unlink()
    finally:
        if prev_audit_env is None:
            os.environ.pop("RESHADOW_V106_OTK_AUDIT_JSONL", None)
        else:
            os.environ["RESHADOW_V106_OTK_AUDIT_JSONL"] = prev_audit_env
        if prev_budget_env is None:
            os.environ.pop("RESHADOW_V106_OTK_BUDGET", None)
        else:
            os.environ["RESHADOW_V106_OTK_BUDGET"] = prev_budget_env
        if enable_audit and tmp_dir.exists():
            try:
                tmp_dir.rmdir()
            except OSError:
                pass

    ordered: List[dict] = []
    for sp in schedule:
        k = sp["key"]
        if enable_audit:
            if k not in all_audit_by_key:
                raise RuntimeError(f"Missing OTK audit record for scheduled key {k}")
            rec = all_audit_by_key[k]
            assert rec["outcome"] == outcome_by_key[k]["outcome"], (
                f"Outcome mismatch for {k}: audit={rec['outcome']} vs live={outcome_by_key[k]['outcome']}"
            )
            rec["score"] = 1.0 if rec["win"] else (0.5 if rec["outcome"] == -1 else 0.0)
            ordered.append(rec)
        else:
            rec = outcome_by_key[k]
            rec["score"] = 1.0 if rec["win"] else (0.5 if rec["outcome"] == -1 else 0.0)
            ordered.append(rec)

    if enable_audit:
        out_jsonl.parent.mkdir(parents=True, exist_ok=True)
        with out_jsonl.open("w", encoding="utf-8") as f:
            for rec in ordered:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return ordered


def summarize_arm(records: List[dict]) -> dict:
    valid = [r for r in records if not r.get("invalid", False)]
    n = len(valid)
    wins = [r for r in valid if r["win"]]
    losses = [r for r in valid if not r["win"]]

    r16_yes = sum(1 for r in valid if r["reach16"])
    r16_unk = sum(1 for r in valid if r["reach16_unknown"])

    l16_opp = sum(r["lethal16_opp_turns"] for r in valid)
    l16_conv = sum(r["lethal16_converted"] for r in valid)
    l16_miss = sum(r["missed_lethal16"] for r in valid)
    l16_unk = sum(r["lethal16_unknown_turns"] for r in valid)

    lany_opp = sum(r["lethal_any_opp_turns"] for r in valid)
    lany_conv = sum(r["lethal_any_converted"] for r in valid)
    lany_miss = sum(r["missed_lethal_any"] for r in valid)
    lany_unk = sum(r["lethal_any_unknown_turns"] for r in valid)

    # Split lethal conversion by enemy HP buckets: 1..9, 10..15, >=16
    buckets = {
        "hp_1_9": [0, 0, 0],     # [opp, conv, unk]
        "hp_10_15": [0, 0, 0],
        "hp_ge_16": [0, 0, 0],
    }
    for r in valid:
        for td in r.get("turns_detail", []):
            if td["t"] < 5:
                continue
            hp = td["opp_hp"]
            b = "hp_ge_16" if hp >= 16 else ("hp_10_15" if hp >= 10 else "hp_1_9")
            if td["lethal"]:
                buckets[b][0] += 1
                if td["killed"]:
                    buckets[b][1] += 1
            elif td["lethal_unk"]:
                buckets[b][2] += 1

    burst_by_turn = {}
    for t in (5, 6, 7, 8, 9):
        vals = [r[f"burst_peak_t{t}"] for r in valid if r.get(f"burst_peak_t{t}", -1) >= 0]
        if vals:
            arr = np.array(vals, dtype=np.float64)
            burst_by_turn[f"T{t}"] = {
                "n_reached": len(vals),
                "mean": float(arr.mean()),
                "median": float(np.median(arr)),
                "p75": float(np.percentile(arr, 75)),
                "p90": float(np.percentile(arr, 90)),
                "ge_10_rate": float((arr >= 10).mean()),
                "ge_12_rate": float((arr >= 12).mean()),
                "ge_16_rate": float((arr >= 16).mean()),
            }
        else:
            burst_by_turn[f"T{t}"] = {"n_reached": 0}

    def avg(xs, k):
        return float(sum(x[k] for x in xs) / max(1, len(xs)))

    return {
        "valid_games": n,
        "invalid_games": len(records) - n,
        "wins": len(wins),
        "win_rate": len(wins) / max(1, n),
        "reach16_games": r16_yes,
        "reach16_rate": r16_yes / max(1, n),
        "reach16_unknown_games": r16_unk,
        "lethal16_opp_turns": l16_opp,
        "lethal16_converted": l16_conv,
        "missed_lethal16": l16_miss,
        "lethal16_conversion_rate": (l16_conv / l16_opp) if l16_opp > 0 else None,
        "lethal16_unknown_turns": l16_unk,
        "lethal_any_opp_turns": lany_opp,
        "lethal_any_converted": lany_conv,
        "missed_lethal_any": lany_miss,
        "lethal_any_conversion_rate": (lany_conv / lany_opp) if lany_opp > 0 else None,
        "lethal_any_unknown_turns": lany_unk,
        "lethal_by_hp_bucket": {
            bk: {
                "opp_turns": v[0],
                "converted": v[1],
                "missed": v[0] - v[1],
                "conversion_rate": (v[1] / v[0]) if v[0] > 0 else None,
                "unknown_turns": v[2],
            }
            for bk, v in buckets.items()
        },
        "burst_peak": burst_by_turn,
        "avg_max_verified_burst": avg(valid, "max_verified_burst"),
        "avg_roach_max_turn_face_dmg": avg(valid, "roach_max_turn_face_dmg"),
        "avg_roach_max_combo": avg(valid, "roach_max_combo"),
        "avg_early_dmg_t1_5": avg(valid, "roach_early_dmg_t1_5"),
        "in_wins": {
            "count": len(wins),
            "avg_kill_turn": avg(wins, "kill_turn"),
            "avg_kill_turn_dmg": avg(wins, "kill_turn_dmg"),
            "avg_kill_turn_opp_hp": avg(wins, "kill_turn_opp_hp_start"),
            "avg_early_dmg_t1_5": avg(wins, "roach_early_dmg_t1_5"),
            "avg_max_verified_burst": avg(wins, "max_verified_burst"),
            "reach16_in_wins": sum(1 for r in wins if r["reach16"]),
        },
        "in_losses": {
            "count": len(losses),
            "avg_early_dmg_t1_5": avg(losses, "roach_early_dmg_t1_5"),
            "avg_max_verified_burst": avg(losses, "max_verified_burst"),
            "reach16_in_losses": sum(1 for r in losses if r["reach16"]),
            "missed_lethal_any_in_losses": sum(r["missed_lethal_any"] for r in losses),
            "missed_lethal16_in_losses": sum(r["missed_lethal16"] for r in losses),
        },
    }


def quadrant_breakdown(a_recs: List[dict], c_recs: List[dict]) -> dict:
    am = {r["key"]: r for r in a_recs if not r.get("invalid", False)}
    cm = {r["key"]: r for r in c_recs if not r.get("invalid", False)}
    keys = sorted(set(am.keys()) & set(cm.keys()))
    quads: Dict[str, List[str]] = {
        "a_win_ctrl_loss": [],
        "ctrl_win_a_loss": [],
        "both_win": [],
        "both_loss": [],
    }
    for k in keys:
        aw, cw = am[k]["win"], cm[k]["win"]
        if aw and not cw:
            quads["a_win_ctrl_loss"].append(k)
        elif cw and not aw:
            quads["ctrl_win_a_loss"].append(k)
        elif aw and cw:
            quads["both_win"].append(k)
        else:
            quads["both_loss"].append(k)

    def side_stats(ks, mp):
        if not ks:
            return {"n": 0}
        rs = [mp[k] for k in ks]
        n = len(rs)
        lany_opp = sum(r["lethal_any_opp_turns"] for r in rs)
        lany_conv = sum(r["lethal_any_converted"] for r in rs)
        return {
            "n": n,
            "avg_early_t1_5": sum(r["roach_early_dmg_t1_5"] for r in rs) / n,
            "avg_max_1t_dmg": sum(r["roach_max_turn_face_dmg"] for r in rs) / n,
            "avg_max_verified_burst": sum(r["max_verified_burst"] for r in rs) / n,
            "avg_max_combo": sum(r["roach_max_combo"] for r in rs) / n,
            "reach16": sum(1 for r in rs if r["reach16"]),
            "lethal_any_opp": lany_opp,
            "lethal_any_conv": lany_conv,
            "missed_lethal_any": lany_opp - lany_conv,
            "missed_lethal16": sum(r["missed_lethal16"] for r in rs),
            "avg_kill_turn": sum(r["kill_turn"] for r in rs if r["win"]) / max(1, sum(1 for r in rs if r["win"])),
        }

    out = {}
    for qname, ks in quads.items():
        out[qname] = {
            "count": len(ks),
            "arm_a": side_stats(ks, am),
            "control": side_stats(ks, cm),
        }
    return out


def verify_zero_interference(
    dll: Path, rule_graph, learner, u800, device: torch.device, out_dir: Path, eval_seed: int
) -> bool:
    """Proves enabling RESHADOW_V106_OTK_AUDIT_JSONL produces bit-for-bit identical outcomes."""
    off_recs = run_audited_eval(
        dll=dll, rule_graph=rule_graph, learner=learner, frozen_u800=u800,
        games=8, lanes=8, eval_seed=eval_seed + 77777, device=device,
        out_jsonl=out_dir / "_verify_off.jsonl", enable_audit=False,
    )
    on_path = out_dir / "_verify_on.jsonl"
    on_recs = run_audited_eval(
        dll=dll, rule_graph=rule_graph, learner=learner, frozen_u800=u800,
        games=8, lanes=8, eval_seed=eval_seed + 77777, device=device,
        out_jsonl=on_path, enable_audit=True,
    )
    if on_path.exists():
        on_path.unlink()
    ok = all(a["key"] == b["key"] and a["outcome"] == b["outcome"] for a, b in zip(off_recs, on_recs))
    if not ok:
        raise RuntimeError("ZERO-INTERFERENCE CHECK FAILED: audit sidecar altered outcomes!")
    return True


def main():
    p = argparse.ArgumentParser(description="V10.6 Bypass OTK & Combo Telemetry Auditor")
    p.add_argument("--games", type=int, default=128)
    p.add_argument("--lanes", type=int, default=16)
    p.add_argument("--eval-seed", type=int, default=90000001)
    p.add_argument("--seed-tag", default="s0")
    p.add_argument("--solver-budget", type=int, default=240)
    p.add_argument("--device", default="cpu")
    p.add_argument("--dll", default=str(_REPO_ROOT / "tools/decksearch/bin/Release/net10.0/DeckSearch.dll"))
    p.add_argument("--u800-ckpt", default=str(_REPO_ROOT / "artifacts/v10_all14_u800_final.pt"))
    p.add_argument("--ctrl-ckpt", default="")
    p.add_argument("--a-ckpt", default="")
    p.add_argument("--out-dir", default="")
    p.add_argument("--skip-zero-check", action="store_true")
    args = p.parse_args()

    train_seed_num = 20261223 if args.seed_tag == "s0" else 30261223
    ctrl_ckpt = Path(args.ctrl_ckpt or (_REPO_ROOT / f"artifacts/v106_step1/{args.seed_tag}/control/v106_control_seed{train_seed_num}_final.pt"))
    a_ckpt = Path(args.a_ckpt or (_REPO_ROOT / f"artifacts/v106_step1/{args.seed_tag}/a/v106_a_seed{train_seed_num}_final.pt"))
    out_dir = Path(args.out_dir or (_REPO_ROOT / f"artifacts/v106_step1/otk_audit_{args.seed_tag}"))
    out_dir.mkdir(parents=True, exist_ok=True)

    device = torch.device(args.device)
    dll = Path(args.dll)
    rule_graph = load_model_export(dll, device=device, cwd=_REPO_ROOT)

    ck_u = torch.load(str(args.u800_ckpt), map_location=device, weights_only=False)
    u800 = V10Model(V10ModelConfig(**ck_u["cfg"])).to(device)
    u800.load_state_dict(ck_u["model"], strict=True)
    u800.eval()

    ctrl, _ = load_v106_checkpoint(ctrl_ckpt, device)
    arm_a, _ = load_v106_checkpoint(a_ckpt, device)

    if not args.skip_zero_check:
        t0 = time.perf_counter()
        verify_zero_interference(dll, rule_graph, arm_a, u800, device, out_dir, args.eval_seed)
        print(f"[Zero-Interference Check PASS] 8/8 identical outcomes ({time.perf_counter()-t0:.1f}s)", flush=True)

    arms = [("u800", u800), ("control", ctrl), ("a", arm_a)]
    all_recs: Dict[str, List[dict]] = {}
    summaries: Dict[str, dict] = {}

    for arm_name, model in arms:
        t0 = time.perf_counter()
        jsonl_p = out_dir / f"otk_audit_{arm_name}.jsonl"
        recs = run_audited_eval(
            dll=dll, rule_graph=rule_graph, learner=model, frozen_u800=u800,
            games=args.games, lanes=args.lanes, eval_seed=args.eval_seed,
            device=device, out_jsonl=jsonl_p, solver_budget=args.solver_budget,
            enable_audit=True,
        )
        el = time.perf_counter() - t0
        all_recs[arm_name] = recs
        s = summarize_arm(recs)
        s["elapsed_sec"] = el
        summaries[arm_name] = s
        print(
            f"[{arm_name:7s}] N={s['valid_games']} WR={s['win_rate']*100:5.2f}% "
            f"| Reach16={s['reach16_games']}/{s['valid_games']} ({s['reach16_rate']*100:4.1f}%, unk={s['reach16_unknown_games']}) "
            f"| L16={s['lethal16_converted']}/{s['lethal16_opp_turns']} (miss={s['missed_lethal16']}, unk={s['lethal16_unknown_turns']}) "
            f"| LAny={s['lethal_any_converted']}/{s['lethal_any_opp_turns']} (miss={s['missed_lethal_any']}) "
            f"| maxBurst={s['avg_max_verified_burst']:.2f} ({el:.1f}s)",
            flush=True,
        )

    def _to_boot(recs, field):
        return [
            {
                "key": r["key"], "seed": r["seed"], "roach_seat": r["roach_seat"], "first": r["first"],
                "train_seed": train_seed_num, "outcome": r["outcome"],
                "score": float(r[field]) if isinstance(r[field], (bool, int, float)) else 0.0,
            }
            for r in recs
        ]

    report = {
        "meta": {
            "seed_tag": args.seed_tag,
            "train_seed": train_seed_num,
            "eval_seed": args.eval_seed,
            "games": args.games,
            "solver_budget": args.solver_budget,
            "device": str(device),
            "precision": "fp32" if device.type == "cpu" else "bf16",
            "zero_interference_verified": not args.skip_zero_check,
        },
        "arm_summaries": summaries,
        "paired_ci": {
            "a_vs_control_wr": paired_bootstrap_ci(_to_boot(all_recs["a"], "score"), _to_boot(all_recs["control"], "score")),
            "a_vs_u800_wr": paired_bootstrap_ci(_to_boot(all_recs["a"], "score"), _to_boot(all_recs["u800"], "score")),
            "a_vs_control_reach16": paired_bootstrap_ci(_to_boot(all_recs["a"], "reach16"), _to_boot(all_recs["control"], "reach16")),
            "a_vs_u800_reach16": paired_bootstrap_ci(_to_boot(all_recs["a"], "reach16"), _to_boot(all_recs["u800"], "reach16")),
        },
        "quadrants_a_vs_control": quadrant_breakdown(all_recs["a"], all_recs["control"]),
    }

    out_summary = out_dir / "otk_audit_summary.json"
    out_summary.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("SAVED:", out_summary, flush=True)


if __name__ == "__main__":
    main()
