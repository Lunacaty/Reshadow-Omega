"""Opt-in experiment. Public closed-loop controllers, no policy-gradient training."""
import argparse
from collections import defaultdict
import hashlib
import json
import os
from pathlib import Path
import random

import numpy as np
import torch

from .acceptance import _stats
from .coverage import ALL, FACTS, RULES, WORDS, choose, compact, fit, budget_summary
from .operators import Path as Trace
from .train import (ROOT, A_SHA, U_SHA, MAX_TICKS, emit, fingerprint, fixed_models, matchup, score)

DISCOVERY, HOLDOUT = 128, 512
DEFAULT=(0,)*4


def openings(n, test=False):
    start = 1_870_000_000 if test else 1_860_000_000
    seeds = random.Random(982731+int(test)).sample(range(start,start+9_000_000),n)
    return [dict(seed=s,seat=i//2%2,first=i%2) for i,s in enumerate(seeds)]


def play(client, rows, assignments, graph, models, *, ongoing, block=0):
    # assignments contains either four public rules or None for independent sampling.
    k=len(assignments)
    n=k*len(rows)
    if len(client.frames)!=n:
        raise ValueError("Inconsistent lanes")
    paths=[Trace(code or DEFAULT) for _ in rows for code in assignments]
    # Fixed per comparison lane. Independent of the deal seed provided to the engine.
    rand=[random.Random((918280+block)*(1<<32)+i) for i in range(n)]
    done=[None]*n
    idle=0
    for _ in range(MAX_TICKS):
        frames=client.frames
        groups=defaultdict(list)
        picks=np.zeros(n,dtype=np.int32)
        own=[False]*n
        logits={}
        for i, f in enumerate(frames):
            if done[i] is not None:
                idle+=1
                continue
            own[i]=f["seat"]==rows[i//k]["seat"]
            if f["episode"]!=1 or f["deck"]!=(8 if own[i] else 4):
                raise ValueError("Unexpected episode, actor or roster")
            if len(f["options"])>1:
                groups[own[i]].append(i)
        with torch.no_grad():
            for seat, lanes in groups.items():
                for start in range(0,len(lanes),64):
                    ids=lanes[start:start+64]
                    out=models[seat](graph,[frames[i] for i in ids],use_rule_cache=True)
                    values=out["logits"].float().cpu().tolist()
                    for i,z in zip(ids,values):
                        logits[i]=z[:len(frames[i]["options"])]
        for i,f in enumerate(frames):
            if done[i] is not None:
                continue
            z=logits.get(i,())
            # The audit digest is never fed to a selector. No opponent private observation is saved.
            picks[i]=paths[i].act(f,z,own[i],fingerprint(f) if own[i] else b"")
            if (assignments[i%k] is None and own[i] and len(z)>1
                    and 3<=f["observation"]["turn"]<=6):
                vals=np.asarray(z,dtype=float)
                picks[i]=rand[i].choices(range(len(z)),weights=np.exp(vals-vals.max()),k=1)[0]
        for i,f in enumerate(client.step(picks)):
            if done[i] is None and f["outcome"]!=ongoing:
                value=score(f["outcome"],rows[i//k],f["operating_telemetry"])
                done[i]=paths[i].finish(value)
                if assignments[i%k] is None:
                    # These audit fields describe deterministic execution only.
                    for key in ("digest","prefix","changed"):
                        done[i].pop(key)
        if None not in done:
            return [done[j:j+k] for j in range(0,n,k)],idle
    raise RuntimeError("An incomplete group cannot be used")


def run_batch(args, rows, policies, graph, models, *, block=0):
    from tools.reshadow_v10.client import V10Client, ONGOING
    assignments=np.array([matchup(r) for r in rows for _ in policies],dtype=np.int32)
    with V10Client(args.dll,len(assignments),matchups=assignments,cwd=ROOT,
                   fixed_decks=True,emit_v106_probes=True,transport=args.transport,
                   process_args=("--v12-coverage",)) as client:
        return play(client,rows,policies,graph,models,ongoing=ONGOING,block=block)


def eval_arms(result):
    joint=tuple(result["score"]["policy"])
    return dict(B=DEFAULT,E=joint[:2]+DEFAULT[2:],L=DEFAULT[:2]+joint[2:],J=joint,
                F=tuple(result["constant"]["policy"]),R=tuple(result["reach"]["policy"]),
                S=tuple(result["safe"]["policy"]))


def audit_paths(policies, paths):
    """Two rules that took the same actions must observe the same next decision."""
    seen={}
    for policy, leaf in zip(policies,paths,strict=True):
        prefix=()
        for d,rule in enumerate(policy):
            bits=leaf["facts"][d]
            item=(bits,leaf["prefix"][d])
            if seen.setdefault(prefix,item)!=item:
                raise ValueError("Evaluation prefix diverged")
            prefix+=(choose(rule,bits),)
        end=tuple(leaf[k] for k in ("digest","score","reach","safe","assists","changed"))
        if seen.setdefault(prefix,end)!=end:
            raise ValueError("Identical evaluation route diverged")


def paired(rows, specs):
    groups=defaultdict(list)
    if len(set(r["seed"] for r in rows))!=len(rows):
        raise ValueError("Repeated opening")
    for r in rows:
        groups[r["seat"],r["first"]].append(r)
    if set(groups)!={(i,j) for i in range(2) for j in range(2)} or any(
             len(x)!=len(rows)//4 or len(x)<2 for x in groups.values()):
        raise ValueError("Unbalanced evaluation")
    return {key:_stats(groups,coef,len(rows)) for key,coef in specs.items()}


def run(args):
    from tools.reshadow_v10.client import load_model_export
    if any(os.environ.get(s) not in (None,"0","") for s in
           ("RESHADOW_V10_CRUCIBLE_BOT","RESHADOW_V106_OTK_AUDIT_JSONL",
            "RESHADOW_V10_LETHAL_PROOF_ONLY","RESHADOW_V10_AST_OVERFLOW_OPTS")):
        raise RuntimeError("Unexpected environment overrides")
    args.out.mkdir(parents=True,exist_ok=False)
    torch.set_float32_matmul_precision("highest")
    base,foe=fixed_models(ROOT,args.device)
    models={True:base,False:foe}
    graph=load_model_export(args.dll,device=args.device,cwd=ROOT)
    train, holdout=openings(DISCOVERY),openings(HOLDOUT,True)
    emit(args.out/"manifest.json",dict(train=train,holdout=holdout,rules=RULES,facts=FACTS,
         base=A_SHA,foe=U_SHA,controllers=len(ALL),dll=hashlib.sha256(args.dll.read_bytes()).hexdigest(),
         sources={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in Path(__file__).parent.glob("*.py")},
         device=str(args.device),transport=args.transport))
    trees=[]
    search=[]
    # 81 complete schedules and 81 independent policies on the same natural opening.
    for start in range(len(train)):
        rows=train[start:start+1]
        data,idle=run_batch(args,rows,WORDS+[None]*81,graph,models,block=start)
        row=rows[0]
        batch=data[0]
        tree=compact(dict(zip(WORDS,batch[:81],strict=True)))
        trees.append(tree)
        ref=batch[81:]
        a=dict(row,idle=idle)
        for name,op in (("score","wins"),("reach","reach"),("safe","safe")):
            a[op]=int(max(tree[name])==1)
            a[op+"_iid"]=int(max(t[name] for t in ref)==1)
        a["assist_actions"]=sum(tree["assists"])
        search.append(a)
        emit(args.out/"trees.jsonl",dict(row,tree=tree,control=ref,comparison=a),True)
        print("collected",start+1,flush=True)
    summary=budget_summary(trees)
    summary["vs_independent"]=paired(search,{key:{key:1,key+"_iid":-1}
                                                for key in ("wins","reach","safe")})
    result=fit(trees)
    arms=eval_arms(result)
    emit(args.out/"discovery.json",dict(coverage=summary,fit=result,arms=arms))
    if not sum(r["assist_actions"] for r in search):
        raise RuntimeError("No observed assistance. Check the offline bridge and budget.")
    unique=list(dict.fromkeys(arms.values()))
    if len(unique)==1:
        emit(args.out/"summary.json",dict(combined_evidence=False,holdout_games=0,
             stopped="All selected policies are the baseline. No holdout needed."))
        return
    samples=[]
    for offset in range(0,len(holdout),16):
        batch=holdout[offset:offset+16]
        leaves,idle=run_batch(args,batch,unique,graph,models)
        for r,paths in zip(batch,leaves,strict=True):
            audit_paths(unique,paths)
            runs=dict(zip(unique,paths,strict=True))
            outcomes={k:runs[p] for k,p in arms.items()}
            record=dict(r,**{a:x["score"] for a,x in outcomes.items()},
                        reach_R=outcomes["R"]["reach"],reach_B=outcomes["B"]["reach"],
                        safe_S=outcomes["S"]["safe"],safe_B=outcomes["B"]["safe"],
                        safe_J=outcomes["J"]["safe"],
                        wins_ready_J=int(outcomes["J"]["safe"] and outcomes["J"]["score"]==1),
                        wins_ready_B=int(outcomes["B"]["safe"] and outcomes["B"]["score"]==1))
            samples.append(record)
            emit(args.out/"holdout.jsonl",dict(record,paths=outcomes),True)
        emit(args.out/"holdout_cost.jsonl",dict(offset=offset,idle=idle),True)
    if len(samples)!=HOLDOUT:
        raise ValueError("Missing data")
    stats=paired(samples,{"J-B":{"J":1,"B":-1},"J-L":{"J":1,"L":-1},
                          "J-E":{"J":1,"E":-1},"J-F":{"J":1,"F":-1},
                          "R-B":{"R":1,"B":-1},"S-B":{"S":1,"B":-1},
                          "reach":{"reach_R":1,"reach_B":-1},"safe":{"safe_S":1,"safe_B":-1},
                          "J_safe":{"safe_J":1,"safe_B":-1},
                          "J_wins_ready":{"wins_ready_J":1,"wins_ready_B":-1}})
    def positive(x):
        return not x["degenerate"] and x["ci95"][0]>0
    rare=summary["vs_independent"]["safe"]
    gains=all(positive(stats[m]) for m in ("J-B","J-E","J-L","J-F"))
    passes=positive(rare) and positive(stats["safe"]) and gains
    emit(args.out/"summary.json",dict(contrasts=stats,found_more=positive(rare),
         transferable=positive(stats["safe"]),midgame=gains,combined_evidence=passes,
         holdout_games=HOLDOUT*len(unique),
         same_policy_evidence=passes and positive(stats["J_safe"]) and positive(stats["J_wins_ready"])))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--dll",type=Path,required=True)
    p.add_argument("--device",default="cpu")
    p.add_argument("--transport",choices=["pipe","shm"],default="pipe")
    p.add_argument("--run-new-games",action="store_true")
    a=p.parse_args()
    if not a.run_new_games:
        p.error("No games started. The full experiment needs --run-new-games.")
    a.dll=a.dll.resolve(strict=True)
    a.device=torch.device(a.device)
    run(a)


if __name__=="__main__":
    main()
