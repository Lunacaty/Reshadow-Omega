"""Offline V10 bridge for the T3-T6 experiment. No changes to the live controller."""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import random

import numpy as np
import torch

from .acceptance import summarize
from .crossed import (EARLY, LATE, actor_sum, capture, phase, sample, streams, weights)

ROOT = Path(__file__).resolve().parents[2]
ARMS = ("B", "E", "L", "J", "C")
A_SHA = "591e68ec6fe635d9791ce6feaa2279619323a633ea284bae12fd31e3fb2c26dc"
U_SHA = "4899aaedbd00e513a356ad7c9ae3e74939da97f5bb109e05e64a26024fd3189b"
# Keep checkpoint identity separate from the game and from the exploration RNG.
N_TRAIN = 3072
N_EVAL = 1024
SIGMA = 0.8
LR = 8e-6
MAX_TICKS = 2048
ROOTS_PER_UPDATE = 32


def schedule(n, evaluation=False):
    # Fixed, disjoint ranges. The indices only name benchmark decks, never cards.
    rng = random.Random(173315 if evaluation else 173314)
    start = 1_840_000_000 if evaluation else 1_820_000_000
    seeds = rng.sample(range(start, start+10_000_000), n)
    return [dict(seed=seed, seat=(i//2) % 2, first=i % 2) for i, seed in enumerate(seeds)]


def matchup(row):
    a,b = (8,4) if row["seat"] == 0 else (4,8)
    return [(14*a+b)*2+row["first"], row["seed"], -1]


def controller(own, turn, arm):
    if not own:
        return "foe"
    p = phase(turn)
    if p is None:
        return "base"
    if arm in ("train", "J", "C") or (arm=="E" and p==EARLY) or (arm=="L" and p==LATE):
        return "control" if arm=="C" else "student"
    return "base"


def make_keys(rng, width, method):
    key = rng.getrandbits(128)
    if method=="cross":
        return streams(key, width)
    # Same deal, same per-policy marginal noise, four independent policy trajectories.
    if method!="diagonal":
        raise ValueError(method)
    r = random.Random(key)
    return [streams(r.getrandbits(128), width)[0] for _ in range(4)]


def fingerprint(frame):
    """For alignment checks only. Do not feed IDs, hashes, seeds or arm indices to the policy."""
    digest = hashlib.blake2s()
    for x in [frame["seat"], frame["deck"], frame["turn_actions"],
              frame["min_select"], frame["max_select"], frame["options"], frame["prefix"],
              frame["opponent_prior"], *frame["observation"].values()]:
        digest.update(x.tobytes() if isinstance(x, np.ndarray) else repr(x).encode("utf8"))
        digest.update(b"\x00")
    return digest.digest()


def score(outcome, row, receipt):
    if outcome not in (-1,0,1) or receipt is None:
        raise ValueError("Invalid, incomplete or missing terminal receipt")
    a,b = (8,4) if row["seat"]==0 else (4,8)
    if tuple(receipt[:3]) != (a,b,row["first"]):
        raise ValueError("Wrong seat, deck or opening order")
    return 0.5 if outcome==-1 else float(outcome==row["seat"])


def verify_histories(histories, count, arms, method):
    for k in range(0, count, len(arms)):
        hs = histories[k:k+len(arms)]
        if any(h[0] != hs[0][0] for h in hs[1:]):
            raise RuntimeError("Divergence before learner's T3")
        groups = ((0,1),(2,3)) if method=="cross" else (
            ((0,2),(1,3)) if method=="eval" else ())
        for i,j in groups:
            if hs[i][1] != hs[j][1]:
                raise RuntimeError("Paired T3-4 prefix changed before the first T5 decision")


def collect(client, rows, graph, models, device, method, rng, *, ongoing=-2):
    """One explicitly seeded episode per lane. Never use the auto-reset episode as a pair."""
    arms = ARMS if method=="eval" else ("train",)*4
    n = len(rows) * len(arms)
    if n != len(client.frames):
        raise ValueError("Unexpected lane count")
    training = method!="eval"
    policy_keys = []
    if training:
        width = models["student"].policy_head[-1].in_features
        for _ in rows:
            policy_keys.extend(make_keys(rng, width, method))
    visits = [[0]*7 for _ in range(n)]
    histories = [[[], []] for _ in range(n)]
    records = []
    results = [None]*n
    previous = [0]*n
    noise_span = 0.0
    idle = 0
    for tick in range(MAX_TICKS):
        frames = client.frames
        actions = np.zeros(n, dtype=np.int32)
        groups = {}
        pending = []
        for i, f in enumerate(frames):
            if results[i] is not None:
                # The fixed-width V10 wire auto-restarts a completed lane.
                # A legal filler step is mandatory. Never train, score or infer on these.
                idle += 1
                continue
            if f["episode"] != 1:
                raise RuntimeError("Unexpected auto-reset")
            row = rows[i//len(arms)]
            own = f["seat"] == row["seat"]
            if f["deck"] != (8 if own else 4):
                raise RuntimeError("Seat mismatch")
            turn = int(f["observation"]["turn"])
            if own:
                if turn < previous[i]:
                    raise RuntimeError("Non-monotone actor turn")
                previous[i] = turn
            if previous[i] < 5:
                pending.append((i, 0 if previous[i]<3 else 1, fingerprint(f)))
            if len(f["options"]) <= 1:
                continue
            tag = controller(own, turn, arms[i%len(arms)])
            groups.setdefault(tag, []).append(i)
        with torch.no_grad():
            for tag, owners in groups.items():
                batch = [frames[i] for i in owners]
                learn = training and tag=="student"
                dirs = None
                if learn:
                    dirs = [policy_keys[i][phase(frames[i]["observation"]["turn"])].direction
                            for i in owners]
                lp, noise = capture(models[tag], graph, batch, dirs, SIGMA)
                if not learn:
                    if not torch.isfinite(lp.max(-1).values).all():
                        raise RuntimeError("Invalid policy score")
                    actions[owners] = lp.argmax(-1).cpu().numpy()
                    continue
                lp = lp.cpu().tolist()
                noise = noise.cpu().tolist()
                for r,i in enumerate(owners):
                    frame = frames[i]
                    t = frame["observation"]["turn"]
                    p = phase(t)
                    stream = policy_keys[i][p]
                    u = stream.coin(t, visits[i][t])
                    visits[i][t] += 1
                    size = len(frame["options"])
                    pick = sample(lp[r][:size], u)
                    actions[i] = pick
                    span = noise[r][:size]
                    noise_span += max(span)-min(span)
                    records.append((i//4, i%4, p, frame, pick, stream.direction, lp[r][pick]))
        for i,period,fp in pending:
            histories[i][period].append((fp, int(actions[i])))
        next_frames = client.step(actions)
        for i, f in enumerate(next_frames):
            if results[i] is not None or f["outcome"]==ongoing:
                continue
            results[i] = score(f["outcome"], rows[i//len(arms)], f["operating_telemetry"])
        if None not in results:
            verify_histories(histories,n,arms,method)
            ys = [results[i:i+len(arms)] for i in range(0,n,len(arms))]
            info = dict(idle_steps=idle, active_steps=n*(tick+1)-idle, menus=len(records),
                        avg_noise_span=noise_span/max(1,len(records)))
            return ys, records, info
    raise RuntimeError("Unfinished deal. No partial group is usable.")


def update(model, graph, device, opt, outcomes, records, method, *, planner=None):
    if planner is None:
        from tools.reshadow_v10.ppo_train import plan_v10_microbatches as planner
    coef = weights(outcomes,method)
    if method=="cross":
        # Both copies of an early path have the same policy score. Marginalize
        # over both late continuations before counting informative early deals.
        early = coef[:,:,EARLY].reshape(-1,2,2).mean(-1)
        coef[:,:,EARLY] = early.repeat_interleave(2,dim=1)
    samples = [r for r in records if float(coef[r[:3]]) != 0]
    opt.zero_grad(set_to_none=True)
    info = dict(nonzero_early=sum(x[2]==EARLY for x in samples),
                nonzero_late=sum(x[2]==LATE for x in samples),
                early_deals=len({x[0] for x in samples if x[2]==EARLY}),
                late_deals=len({x[0] for x in samples if x[2]==LATE}))
    if not samples:
        return dict(info, grad=0.0, stepped=False)
    worst = 0.
    slices = planner([r[3] for r in samples], lane_cap=64, token_cap=10000)
    for idx in slices:
        rows = [samples[j] for j in idx]
        lp, _ = capture(model, graph, [x[3] for x in rows], [x[5] for x in rows], SIGMA)
        chosen = torch.tensor([x[4] for x in rows], device=device)
        a = torch.tensor([float(coef[x[:3]]) for x in rows], device=device)
        old = torch.tensor([x[6] for x in rows], device=device)
        err = (lp.detach().gather(1, chosen[:, None]).squeeze(1)-old).abs().max().item()
        if not (err <= 0.001):
            raise RuntimeError(f"Rollout/replay log probability mismatch {err}")
        worst = max(worst, err)
        actor_sum(lp,chosen,a,len(outcomes)).backward()
    norm = torch.nn.utils.clip_grad_norm_(model.parameters(), 1., error_if_nonfinite=True)
    opt.step()
    model.invalidate_rule_cache()
    return dict(info, grad=float(norm), replay_max=worst, stepped=True)


def fixed_models(root, device):
    from tools.reshadow_v10.model import V10Model, V10ModelConfig
    from tools.reshadow_v10.v106_condition import V106Model, V106_CHECKPOINT_FORMAT
    def checked(filename, expected):
        p = root/filename
        if hashlib.sha256(p.read_bytes()).hexdigest() != expected:
            raise RuntimeError(f"Unexpected checkpoint at {p}")
        return torch.load(p, map_location="cpu", weights_only=True)
    a = checked("artifacts/v106_step1/s0/a/v106_a_seed20261223_final.pt", A_SHA)
    u = checked("artifacts/v10_all14_u800_final.pt", U_SHA)
    if a["format"]!=V106_CHECKPOINT_FORMAT or a["meta"]["arm"]!="a" or a["v106_cfg"]["use_resource_adapter"]:
        raise RuntimeError("Expected the frozen Arm A without a resource adapter")
    base = V106Model(V10ModelConfig(**a["cfg"]), **a["v106_cfg"])
    foe = V10Model(V10ModelConfig(**u["cfg"]))
    for m, saved in ((base,a),(foe,u)):
        m.load_state_dict(saved["model"], strict=True)
        m.to(device).eval().requires_grad_(False)
    return base,foe


def emit(path, obj, append=False):
    with path.open("a" if append else "x", encoding="utf8") as out:
        print(json.dumps(obj, ensure_ascii=False, allow_nan=False), file=out)


def batch_run(rows, graph, models, args, method, rng):
    from tools.reshadow_v10.client import V10Client, ONGOING
    copies = len(ARMS) if method=="eval" else 4
    assign = np.array([matchup(x) for x in rows for _ in range(copies)], dtype=np.int32)
    with V10Client(args.dll, len(assign), matchups=assign, cwd=ROOT, transport=args.transport,
                   fixed_decks=True, emit_v106_probes=False) as client:
        return collect(client, rows, graph, models, args.device, method, rng, ongoing=ONGOING)


def run(args):
    from tools.reshadow_v10.client import load_model_export
    if args.out.exists():
        raise FileExistsError(args.out)
    if any(os.getenv(k) not in (None,"","0") for k in
           ("RESHADOW_V10_CRUCIBLE_BOT","RESHADOW_V106_PROBES","RESHADOW_V106_OTK_AUDIT_JSONL",
            "RESHADOW_V10_LETHAL_BOTH","RESHADOW_V10_LETHAL_PROOF_ONLY")):
        raise RuntimeError("Use unmodified V10 network-only training bridge")
    torch.manual_seed(120387)
    torch.set_float32_matmul_precision("highest")
    base, foe = fixed_models(ROOT,args.device)
    graph = load_model_export(args.dll,device=args.device,cwd=ROOT)
    train, test = schedule(N_TRAIN), schedule(N_EVAL,True)
    if {x["seed"] for x in train} & {x["seed"] for x in test}:
        raise RuntimeError("Train and evaluation sets overlap")
    args.out.mkdir(parents=True,exist_ok=False)
    manifest = dict(train=train, evaluation=test, anchor=A_SHA, opponent=U_SHA,
                    sigma=SIGMA, lr=LR, roots_per_update=ROOTS_PER_UPDATE,
                    dll=hashlib.sha256(args.dll.read_bytes()).hexdigest(),
                    sources={x.name:hashlib.sha256(x.read_bytes()).hexdigest()
                             for x in Path(__file__).parent.glob("*.py")},
                    rng=120387, torch=str(torch.__version__), transport=args.transport,
                    device=str(args.device), rules=str(graph.rules_digest))
    emit(args.out/"manifest.json", manifest)
    models = dict(base=base,foe=foe)
    for method in ("diagonal", "cross"):
        model = copy.deepcopy(base)
        model.invalidate_rule_cache()
        model.requires_grad_(True).eval()
        # Only parameters reachable from option logits receive gradients.
        opt = torch.optim.AdamW(model.parameters(), lr=LR, weight_decay=0.)
        rng = random.Random(748200)
        models["student"] = model
        for offset in range(0, N_TRAIN, ROOTS_PER_UPDATE):
            rows = train[offset:offset+ROOTS_PER_UPDATE]
            scores, records, info = batch_run(rows,graph,models,args,method,rng)
            info.update(update(model,graph,args.device,opt,scores,records,method))
            emit(args.out/(method+".jsonl"), dict(offset=offset, scores=scores, **info), True)
            del records
            print(method, offset+len(rows), info, flush=True)
        # Saving the last step only prevents selection on the locked evaluation.
        torch.save(dict(format="reshadow-v12-midgame/1",method=method,base=A_SHA,
                        state=model.state_dict()),args.out/(method+".pt"))
        model.requires_grad_(False).eval()
        if method=="diagonal":
            models["control"] = model
        del opt
    results = []
    for offset in range(0,N_EVAL,ROOTS_PER_UPDATE):
        rows = test[offset:offset+ROOTS_PER_UPDATE]
        scores, _, info = batch_run(rows,graph,models,args,"eval",None)
        for name, values in zip(rows,scores):
            result = dict(name,**dict(zip(ARMS,values)))
            emit(args.out/"evaluation.jsonl",result,True)
            results.append(result)
        emit(args.out/"eval_cost.jsonl",dict(offset=offset,**info),True)
    summary = summarize(results,expected=N_EVAL)
    emit(args.out/"summary.json",summary)
    print(summary,flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dll",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--device",default="cuda")
    parser.add_argument("--transport",choices=("auto","pipe","shm"),default="auto")
    parser.add_argument("--run-training-and-evaluation",action="store_true",
                        help="Start the full paired training and evaluation. Costs apply on rented hardware.")
    args=parser.parse_args()
    if not args.run_training_and_evaluation:
        parser.error("Specify --run-training-and-evaluation to launch a new run")
    args.dll=args.dll.resolve(strict=True)
    args.device=torch.device(args.device)
    run(args)


if __name__=="__main__":
    main()
