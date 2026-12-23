"""Fast batched GPU evaluator for V10.5 Crucible (Roach D08 vs Spellboost Rune D04) against Frozen u800.

Runs 3 arenas with balanced Seat 0/1 and First/Second (deterministic seeds, zero hidden-info leakage):
  1) New Roach (D08) vs New Rune (D04)   [pure + optional +Lethal]
  2) New Rune  (D04) vs u800 Rune (D04)  [anti-sandbagging check, pure]
  3) New Roach (D08) vs u800 Rune (D04)  [absolute anchor check, pure + optional +Lethal]

Legacy V10Model (u800) inputs have Opt4/Opt5/Opt6 (option_feat[:, :, 17:20]) zeroed so it receives
100% bit-exact legacy features even when C# runs with RESHADOW_V10_AST_OVERFLOW_OPTS=1.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from contextlib import nullcontext
from pathlib import Path
from typing import Optional

_THIS_DIR = Path(__file__).resolve().parent
_REPO_ROOT = _THIS_DIR.parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

import numpy as np
import torch

from tools.reshadow_v10.client import V10Client, collate_v10_frames, load_model_export
from tools.reshadow_v10.v105_wdl import V105Model, load_v10_or_v105


def _infer_actions(
    model: torch.nn.Module,
    graph: V9RuleGraphData,
    frames: list[dict],
    device: torch.device,
    rule_count: int,
    use_bf16: bool,
    zero_ast_opts: bool,
    micro_batch: int = 128,
) -> list[int]:
    if not frames:
        return []
    amp_ctx = (
        torch.autocast(device_type="cuda", dtype=torch.bfloat16)
        if (use_bf16 and device.type == "cuda")
        else nullcontext()
    )
    out_acts: list[int] = []
    with torch.inference_mode():
        for off in range(0, len(frames), micro_batch):
            sub = frames[off : off + micro_batch]
            batch = collate_v10_frames(
                sub,
                device,
                rule_count=rule_count,
                max_recent_events=model.cfg.max_recent_events,
            )
            if zero_ast_opts and batch.option_feat is not None and batch.option_feat.shape[-1] >= 20:
                batch.option_feat = batch.option_feat.clone()
                batch.option_feat[:, :, 17:20] = 0.0
            with amp_ctx:
                res = model(graph, batch, use_rule_cache=True)
            lg = res["logits"].float().cpu()
            for bi, fr in enumerate(sub):
                n_o = len(fr["options"])
                if n_o <= 1:
                    out_acts.append(0)
                else:
                    out_acts.append(int(lg[bi, :n_o].argmax().item()))
    return out_acts


def run_arena(
    *,
    name: str,
    model_a: torch.nn.Module,
    model_b: torch.nn.Module,
    is_v105_a: bool,
    is_v105_b: bool,
    deck_a: int,
    deck_b: int,
    games: int,
    base_seed: int,
    dll: str,
    dotnet: str,
    graph: V9RuleGraphData,
    device: torch.device,
    use_bf16: bool,
    lethal_both: bool,
    roster_size: int = 14,
) -> dict:
    """Plays `games` balanced matches (4 rotations: seat A/B x first 0/1) in parallel SHM lanes."""
    t0 = time.time()
    n_lanes = min(games, 64)
    # Build deterministic assignment queue of (cell, seed, a_seat)
    queue: list[tuple[int, int, int]] = []
    for g in range(games):
        a_seat = g % 2
        first_seat = (g // 2) % 2
        d0 = deck_a if a_seat == 0 else deck_b
        d1 = deck_b if a_seat == 0 else deck_a
        cell = 2 * (d0 * roster_size + d1) + first_seat
        seed = base_seed + (g // 4) * 7919 + 17 + (g % 4)
        queue.append((cell, seed, a_seat))

    # Run in batches of n_lanes (exact 1 episode per lane assignment!)
    wins_a = losses_a = draws = invalids = 0
    zero_inst = zero_held = zero_ge2 = d8_games = 0
    rule_count = int(graph.rule_to_node.numel())

    env = {
        "RESHADOW_V10_HOLD_CELL": "1",
        "RESHADOW_V10_AST_OVERFLOW_OPTS": "1",
        "RESHADOW_V10_LETHAL_BOTH": "1" if lethal_both else "0",
        "RESHADOW_V10_LETHAL_ASSIST": "0",
        "RESHADOW_V10_FACTORY_ASSIST": "0",
        "RESHADOW_V10_SANDBOX_GROUP": "0",
        "RESHADOW_V10_PAIR_GROUP": "0",
        "RESHADOW_V10_GO_EXPLORE": "0",
    }

    old_env = {k: os.environ.get(k) for k in env}
    os.environ.update(env)
    try:
        for start in range(0, len(queue), n_lanes):
            chunk = queue[start : start + n_lanes]
            m = len(chunk)
            assignments = [(c, s, -1) for (c, s, _) in chunk]
            a_seats = [a_s for (_, _, a_s) in chunk]
            done = [False] * m

            with V10Client(dll, m, matchups=assignments, transport="shm") as client:
                max_ticks = 800
                ticks = 0
                while not all(done) and ticks < max_ticks:
                    ticks += 1
                    frames = client.frames
                    idx_a: list[int] = []
                    idx_b: list[int] = []
                    acts = np.zeros(m, dtype=np.int32)
                    for li in range(m):
                        if done[li]:
                            continue
                        fr = frames[li]
                        out = int(fr["outcome"])
                        if out != -2:
                            done[li] = True
                            if out == -1:
                                draws += 1
                            elif out in (0, 1):
                                if out == a_seats[li]:
                                    wins_a += 1
                                else:
                                    losses_a += 1
                            else:
                                invalids += 1
                            op = fr.get("operating_telemetry")
                            if op is not None and len(op) >= 19:
                                d0, d1 = int(op[0]), int(op[1])
                                for s_i, dk in ((0, d0), (1, d1)):
                                    if dk == 8:
                                        off = 3 + s_i * 8
                                        zero_inst += int(op[off + 0])
                                        zero_held += int(op[off + 1])
                                        zero_ge2 += int(op[off + 2])
                                        d8_games += 1
                            continue
                        if len(fr["options"]) <= 1:
                            acts[li] = 0
                            continue
                        if int(fr["seat"]) == a_seats[li]:
                            idx_a.append(li)
                        else:
                            idx_b.append(li)

                    if all(done):
                        break

                    if model_a is model_b:
                        both = idx_a + idx_b
                        if both:
                            chosen = _infer_actions(
                                model_a, graph, [frames[i] for i in both], device, rule_count, use_bf16, not is_v105_a
                            )
                            for li, a in zip(both, chosen):
                                acts[li] = a
                    else:
                        if idx_a:
                            ca = _infer_actions(
                                model_a, graph, [frames[i] for i in idx_a], device, rule_count, use_bf16, not is_v105_a
                            )
                            for li, a in zip(idx_a, ca):
                                acts[li] = a
                        if idx_b:
                            cb = _infer_actions(
                                model_b, graph, [frames[i] for i in idx_b], device, rule_count, use_bf16, not is_v105_b
                            )
                            for li, a in zip(idx_b, cb):
                                acts[li] = a

                    client.step(acts)
    finally:
        for k, v in old_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    valid = wins_a + losses_a + draws
    wr = 100.0 * (wins_a + 0.5 * draws) / max(1, valid)
    zhold = 100.0 * zero_held / max(1, zero_inst)
    return {
        "name": name,
        "valid": valid,
        "invalid": invalids,
        "wins_a": wins_a,
        "losses_a": losses_a,
        "draws": draws,
        "wr_a_pct": round(wr, 2),
        "d8_zhold_pct": round(zhold, 2) if d8_games > 0 else None,
        "d8_ge2_per_game": round(zero_ge2 / max(1, d8_games), 2) if d8_games > 0 else None,
        "sec": round(time.time() - t0, 1),
    }


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--ckpt", required=True, help="New V10.5 checkpoint to evaluate")
    p.add_argument("--u800", required=True, help="Frozen V10 u800 anchor checkpoint")
    p.add_argument("--dll", required=True)
    p.add_argument("--games", type=int, default=64)
    p.add_argument("--seed", type=int, default=900001)
    p.add_argument("--bf16", action="store_true")
    p.add_argument("--out-json", default="")
    args = p.parse_args()

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    graph = load_model_export(args.dll, "cpu").to(device)

    new_model, new_ck = load_v10_or_v105(args.ckpt, device)
    u800_model, _ = load_v10_or_v105(args.u800, device)
    new_model.eval()
    u800_model.eval()
    is_v105_new = isinstance(new_model, V105Model)
    is_v105_u800 = isinstance(u800_model, V105Model)

    with torch.inference_mode():
        new_model._compile_rules(graph, use_cache=True)
        u800_model._compile_rules(graph, use_cache=True)

    arenas = [
        ("New_D08_vs_New_D04_pure", new_model, new_model, is_v105_new, is_v105_new, 8, 4, False, args.seed),
        ("New_D08_vs_New_D04_lethal", new_model, new_model, is_v105_new, is_v105_new, 8, 4, True, args.seed + 10000),
        ("New_D04_vs_u800_D04_pure", new_model, u800_model, is_v105_new, is_v105_u800, 4, 4, False, args.seed + 20000),
        ("New_D08_vs_u800_D04_pure", new_model, u800_model, is_v105_new, is_v105_u800, 8, 4, False, args.seed + 30000),
        ("New_D08_vs_u800_D04_lethal", new_model, u800_model, is_v105_new, is_v105_u800, 8, 4, True, args.seed + 40000),
    ]

    results = []
    upd = int(new_ck.get("update", -1))
    print(f"=== V10.5 Eval (ckpt={Path(args.ckpt).name}, u={upd}, games={args.games}) ===", flush=True)
    for name, ma, mb, va, vb, da, db, lb, sd in arenas:
        r = run_arena(
            name=name,
            model_a=ma,
            model_b=mb,
            is_v105_a=va,
            is_v105_b=vb,
            deck_a=da,
            deck_b=db,
            games=args.games,
            base_seed=sd,
            dll=args.dll,
            dotnet="dotnet",
            graph=graph,
            device=device,
            use_bf16=args.bf16,
            lethal_both=lb,
        )
        results.append(r)
        extra = ""
        if r["d8_zhold_pct"] is not None:
            extra = f" | D8 zHold={r['d8_zhold_pct']:.1f}% 0c>=2={r['d8_ge2_per_game']:.2f}/g"
        print(
            f"  [{r['name']:28s}] WR={r['wr_a_pct']:5.1f}% ({r['wins_a']}W-{r['losses_a']}L-{r['draws']}D, inv={r['invalid']}){extra} ({r['sec']}s)",
            flush=True,
        )

    payload = {"ckpt": str(args.ckpt), "update": upd, "ts": time.strftime("%Y-%m-%d %H:%M:%S"), "arenas": results}
    if args.out_json:
        Path(args.out_json).parent.mkdir(parents=True, exist_ok=True)
        with open(args.out_json, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(payload, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
