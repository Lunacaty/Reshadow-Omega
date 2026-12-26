"""Step 1.5 Forensic Dissection of Arm A Missed-Lethal Losing Games.

For each of the 12 losing games of Arm A (from the unbiased 128-game Seed 0 audit)
where the pre-decision solver found a lethal candidate:
  1. Exports the complete legal action sequence (PP, hand, board, opp HP per step).
  2. Certifies determinism: checks draw usage, real unmodified world kill, and 5/5 hidden-deck shuffles.
  3. Replays the exact real game prefix up to each missed-lethal turn on V10Client, then walks
     step-by-step along the verified lethal path while querying Arm A's exact policy distribution
     to measure:
       - Exact rank & softmax probability of the lethal action at EVERY step/substep
       - Exact first divergence step (and what Arm A chose instead!)
       - Diagnostic classification per GPT's table:
         * False positive / draw-dependent
         * Near-miss greedy error (correct action rank 2-3)
         * Missing execution knowledge (very low probability / rank > 3)
         * Long-sequence drift (rank mostly 1-2, multiple divergences)
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np
import torch
import torch.nn.functional as F

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from tools.reshadow_v10.client import ONGOING, V10Client, resolve_transport
from tools.reshadow_v10.model import V10Model, V10ModelConfig
from tools.reshadow_v10.v106_train_ppo import (
    ROACH_DECK,
    RUNE_DECK,
    collate_v10_frames,
    load_model_export,
    load_v106_checkpoint,
)


def main():
    repo = _REPO_ROOT
    dll = repo / "tools/decksearch/bin/Release/net10.0/DeckSearch.dll"
    out_dir = repo / "artifacts/v106_step1/step15_forensic"
    out_dir.mkdir(parents=True, exist_ok=True)

    # Load the exact 12 losing games with missed_lethal_any > 0 from Seed 0 audit
    audit_path = repo / "artifacts/v106_step1/otk_audit_s0/otk_audit_a.jsonl"
    raw_recs = [json.loads(x) for x in audit_path.read_text(encoding="utf-8").splitlines() if x.strip()]
    target_games = [r for r in raw_recs if not r["win"] and r["missed_lethal_any"] > 0]
    print(f"Loaded {len(target_games)} target losing games for Step 1.5 forensic dissection", flush=True)

    device = torch.device("cpu")
    rule_graph = load_model_export(dll, device=device, cwd=repo)
    rule_count = int(rule_graph.rule_to_node.numel())

    ck_u = torch.load(str(repo / "artifacts/v10_all14_u800_final.pt"), map_location=device, weights_only=False)
    u800 = V10Model(V10ModelConfig(**ck_u["cfg"])).to(device)
    u800.load_state_dict(ck_u["model"], strict=True)
    u800.eval()

    arm_a, _ = load_v106_checkpoint(repo / "artifacts/v106_step1/s0/a/v106_a_seed20261223_final.pt", device)
    arm_a.eval()

    # ── Pass 1: Run all 12 games with RESHADOW_V106_OTK_FORENSIC_DETAIL=1 and capture exact prefix_picks per turn ──
    n = len(target_games)
    matchups = np.array([[g["cell"], g["seed"], -1] for g in target_games], dtype=np.int32)
    forensic_jsonl = out_dir / "pass1_forensic_games.jsonl"
    if forensic_jsonl.exists():
        forensic_jsonl.unlink()

    os.environ["RESHADOW_V106_OTK_AUDIT_JSONL"] = str(forensic_jsonl)
    os.environ["RESHADOW_V106_OTK_BUDGET"] = "200"
    os.environ["RESHADOW_V106_OTK_FORENSIC_DETAIL"] = "1"

    prefix_history: List[List[int]] = [[] for _ in range(n)]
    turn_start_prefix_len: List[Dict[int, int]] = [{} for _ in range(n)]
    done = [False] * n
    t0 = time.perf_counter()

    try:
        with V10Client(
            dll, count=n, matchups=matchups, cwd=repo,
            transport=resolve_transport("auto"), fixed_decks=True, emit_v106_probes=False,
        ) as client:
            while not all(done):
                frames = client.frames
                acts = np.zeros(n, dtype=np.int32)
                al = [i for i in range(n) if not done[i] and frames[i]["deck"] == ROACH_DECK]
                ao = [i for i in range(n) if not done[i] and frames[i]["deck"] == RUNE_DECK]

                for i in al:
                    obs = frames[i]["observation"]
                    t = int(obs["turn"])
                    if t >= 1 and not obs["is_choice_prompt"] and t not in turn_start_prefix_len[i]:
                        # First main-phase AR step of Roach turn t
                        if frames[i]["turn_actions"] == 0:
                            turn_start_prefix_len[i][t] = len(prefix_history[i])

                with torch.inference_mode():
                    if al:
                        bl = collate_v10_frames([frames[i] for i in al], device=device, rule_count=rule_count)
                        out = arm_a(rule_graph, bl, use_rule_cache=True, resource_mode="off")
                        pk = out["logits"].argmax(dim=-1).cpu().numpy()
                        for k, li in enumerate(al):
                            acts[li] = int(pk[k])
                    if ao:
                        bo = collate_v10_frames([frames[i] for i in ao], device=device, rule_count=rule_count)
                        out_o = u800(rule_graph, bo, use_rule_cache=True)
                        pk_o = out_o["logits"].argmax(dim=-1).cpu().numpy()
                        for k, li in enumerate(ao):
                            acts[li] = int(pk_o[k])

                for i in range(n):
                    if not done[i]:
                        prefix_history[i].append(int(acts[i]))

                nf = client.step(acts)
                for i in range(n):
                    if not done[i] and int(nf[i]["outcome"]) != ONGOING:
                        done[i] = True
    finally:
        os.environ.pop("RESHADOW_V106_OTK_AUDIT_JSONL", None)
        os.environ.pop("RESHADOW_V106_OTK_BUDGET", None)
        os.environ.pop("RESHADOW_V106_OTK_FORENSIC_DETAIL", None)

    print(f"[Pass 1 DONE in {time.perf_counter()-t0:.1f}s]", flush=True)
    pass1_by_key = {
        rec["key"]: rec
        for rec in (json.loads(x) for x in forensic_jsonl.read_text(encoding="utf-8").splitlines() if x.strip())
    }

    # ── Pass 2: For every missed-lethal turn, walk along the verified lethal path on V10Client & score Arm A policy ──
    cases_out = []
    for gi, g in enumerate(target_games):
        key = g["key"]
        p1 = pass1_by_key[key]
        roach_seat = p1["roach_seat"]
        missed_turns = [
            td for td in p1["turns_detail"]
            if td["t"] >= 5 and td["pre_solver_lethal"] and not td["actual_killed"]
        ]
        for td in missed_turns:
            t_num = td["t"]
            forensic = td.get("forensic")
            actual_actions = td.get("actual_actions") or []
            pref_len = turn_start_prefix_len[gi].get(t_num)
            case_rec = {
                "key": key,
                "cell": g["cell"],
                "seed": g["seed"],
                "roach_seat": roach_seat,
                "first": g["first"],
                "turn": t_num,
                "opp_hp_start": td["opp_hp"],
                "own_hp_start": td["own_hp"],
                "z_hand": td["z_hand"],
                "actual_dmg": td["actual_dmg"],
                "actual_combo": td["actual_combo"],
                "actual_actions": actual_actions,
                "solver_source": forensic["SolverSource"] if forensic else "none",
                "used_draw": forensic["UsedDraw"] if forensic else None,
                "total_draws": forensic["TotalDraws"] if forensic else None,
                "real_world_killed": forensic["RealWorldKilled"] if forensic else False,
                "real_world_used_draw": forensic["RealWorldUsedDraw"] if forensic else None,
                "shuffles_killed_of_5": forensic["ShufflesKilledOf5"] if forensic else 0,
                "deterministic_certified": forensic["DeterministicCertified"] if forensic else False,
                "solved_steps": forensic["Steps"] if forensic else [],
                "policy_walk": [],
                "v10client_walk_killed": False,
                "walk_error": None,
            }

            if forensic and forensic.get("Steps") and pref_len is not None:
                # Replay prefix_history[gi][:pref_len] on a fresh 1-lane V10Client, then walk solved_steps!
                m1 = np.array([[g["cell"], g["seed"], -1]], dtype=np.int32)
                steps = forensic["Steps"]
                walk_log = []
                walk_err = None
                walk_killed = False
                with V10Client(
                    dll, count=1, matchups=m1, cwd=repo,
                    transport=resolve_transport("auto"), fixed_decks=True, emit_v106_probes=False,
                ) as cl:
                    # 1) Replay exact prefix up to start of turn t_num
                    for p_act in prefix_history[gi][:pref_len]:
                        nf = cl.step(np.array([p_act], dtype=np.int32))
                        if int(nf[0]["outcome"]) != ONGOING:
                            walk_err = "ended_during_prefix"
                            break

                    # 2) Walk exact C#-verified incremental-AR option picks while querying Arm A!
                    ar_picks = forensic.get("ArOptionPicks") or []
                    ar_step_map = forensic.get("ArStepMap") or []
                    if walk_err is None and ar_picks:
                        for sub_global, (matched_opt, si) in enumerate(zip(ar_picks, ar_step_map)):
                            fr = cl.frames[0]
                            if fr["deck"] != ROACH_DECK:
                                walk_err = f"unexpected_actor_at_sub_{sub_global}"
                                break
                            opts = fr["options"]
                            if matched_opt < 0 or matched_opt >= len(opts):
                                walk_err = f"opt_{matched_opt}_oob_len_{len(opts)}_at_sub_{sub_global}"
                                break
                            st = steps[si] if si < len(steps) else steps[-1]
                            with torch.inference_mode():
                                b1 = collate_v10_frames([fr], device=device, rule_count=rule_count)
                                out = arm_a(rule_graph, b1, use_rule_cache=True, resource_mode="off")
                                logits = out["logits"][0, : len(opts)].float()
                                probs = F.softmax(logits, dim=-1).cpu().numpy()
                                order = np.argsort(-logits.cpu().numpy())
                                rank_1idx = int(np.where(order == matched_opt)[0][0]) + 1
                                top1_opt = int(order[0])

                            is_leaf = int(opts[matched_opt]["native_index"]) >= 0
                            walk_log.append({
                                "ar_idx": sub_global,
                                "solved_step": int(si),
                                "is_leaf": is_leaf,
                                "desc": st["Desc"],
                                "n_opts": len(opts),
                                "target_opt": int(matched_opt),
                                "arm_a_rank": rank_1idx,
                                "arm_a_prob": float(probs[matched_opt]),
                                "top1_opt": top1_opt,
                                "top1_prob": float(probs[top1_opt]),
                                "top1_step_kind": int(opts[top1_opt]["step"]),
                                "target_step_kind": int(opts[matched_opt]["step"]),
                                "pp_before": st["PpBefore"],
                                "opp_hp_before": st["OppHpBefore"],
                                "opp_hp_after": st["OppHpAfter"],
                            })

                            nf = cl.step(np.array([matched_opt], dtype=np.int32))
                            oc = int(nf[0]["outcome"])
                            if oc != ONGOING:
                                walk_killed = (oc == roach_seat)
                                break

                case_rec["policy_walk"] = walk_log
                case_rec["v10client_walk_killed"] = walk_killed
                case_rec["walk_error"] = walk_err

                # Summary statistics for this turn's lethal path
                if walk_log:
                    ranks = [w["arm_a_rank"] for w in walk_log]
                    probs_l = [w["arm_a_prob"] for w in walk_log]
                    divs = [w for w in walk_log if w["arm_a_rank"] > 1]
                    first_div = divs[0] if divs else None
                    case_rec["walk_summary"] = {
                        "n_ar_decisions": len(walk_log),
                        "n_native_steps": len(steps),
                        "n_rank1": sum(1 for r in ranks if r == 1),
                        "n_rank2_3": sum(1 for r in ranks if r in (2, 3)),
                        "n_rank_gt3": sum(1 for r in ranks if r > 3),
                        "max_rank": max(ranks),
                        "min_prob": min(probs_l),
                        "mean_prob": float(np.mean(probs_l)),
                        "path_joint_prob": float(np.prod(probs_l)),
                        "first_div_solved_step": first_div["solved_step"] if first_div else None,
                        "first_div_desc": first_div["desc"] if first_div else None,
                        "first_div_rank": first_div["arm_a_rank"] if first_div else None,
                        "first_div_prob": first_div["arm_a_prob"] if first_div else None,
                        "first_div_n_opts": first_div["n_opts"] if first_div else None,
                        "first_div_top1_prob": first_div["top1_prob"] if first_div else None,
                    }

            cases_out.append(case_rec)

    # Aggregate forensic summary
    total_turns = len(cases_out)
    cert_det = [c for c in cases_out if c["deterministic_certified"]]
    real_ok = [c for c in cases_out if c["real_world_killed"]]
    draw_dep = [c for c in cases_out if c["used_draw"]]
    walk_ok = [c for c in cases_out if c["v10client_walk_killed"]]

    first_div_ranks = [
        c["walk_summary"]["first_div_rank"]
        for c in walk_ok
        if c.get("walk_summary") and c["walk_summary"]["first_div_rank"] is not None
    ]
    all_div_ranks = [
        w["arm_a_rank"]
        for c in walk_ok
        for w in c["policy_walk"]
        if w["arm_a_rank"] > 1
    ]

    summary = {
        "n_games": len(target_games),
        "n_missed_lethal_turns": total_turns,
        "deterministic_certified_turns": len(cert_det),
        "deterministic_certified_games": len({c["key"] for c in cert_det}),
        "real_world_killed_turns": len(real_ok),
        "real_world_killed_games": len({c["key"] for c in real_ok}),
        "draw_dependent_turns": len(draw_dep),
        "v10client_walk_killed_turns": len(walk_ok),
        "first_divergence_rank_dist": {
            "rank_2": sum(1 for r in first_div_ranks if r == 2),
            "rank_3": sum(1 for r in first_div_ranks if r == 3),
            "rank_4_5": sum(1 for r in first_div_ranks if r in (4, 5)),
            "rank_gt5": sum(1 for r in first_div_ranks if r > 5),
        },
        "all_divergences_on_verified_paths": {
            "total_divergent_substeps": len(all_div_ranks),
            "rank_2_3": sum(1 for r in all_div_ranks if r in (2, 3)),
            "rank_gt3": sum(1 for r in all_div_ranks if r > 3),
        },
        "cases": cases_out,
    }

    out_path = out_dir / "step15_forensic_report.json"
    out_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print("SAVED:", out_path, flush=True)
    print("\n=== STEP 1.5 FORENSIC SUMMARY ===")
    print(json.dumps({k: v for k, v in summary.items() if k != "cases"}, ensure_ascii=False, indent=2))
    print("\n=== PER-TURN BREAKDOWN ===")
    for c in cases_out:
        ws = c.get("walk_summary") or {}
        print(
            f"  {c['key']} T{c['turn']:2d} oppHP={c['opp_hp_start']:2d} z={c['z_hand']} "
            f"| src={c['solver_source']:8s} draw={str(c['used_draw']):5s} realKill={str(c['real_world_killed']):5s} "
            f"shuf={c['shuffles_killed_of_5']}/5 cert={str(c['deterministic_certified']):5s} walkKill={str(c['v10client_walk_killed']):5s} "
            f"| steps={len(c['solved_steps']):2d} AR={ws.get('n_ar_decisions',0):2d} "
            f"1stDiv=@step{ws.get('first_div_solved_step')} rank={ws.get('first_div_rank')}/{ws.get('first_div_n_opts')} "
            f"p={ws.get('first_div_prob',0):.3f} (top1={ws.get('first_div_top1_prob',0):.3f}) "
            f"maxR={ws.get('max_rank')} minP={ws.get('min_prob',0):.4f} jointP={ws.get('path_joint_prob',0):.5f}"
        )


if __name__ == "__main__":
    main()
