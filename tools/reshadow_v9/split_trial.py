"""First disagreement vs continuation, a sealed-development-only factorial.

At a new deal the two bare policies play the same prefix with a fixed opponent.
If they differ, run NN (new,new), OO (old,old), NO (new,old), ON (old,new)
with the same exact history and RNG. A game with no difference has zero effect,
not four independent votes. No label ever flows back to the learner.
"""
from __future__ import annotations
import argparse
from collections import defaultdict
from pathlib import Path
import time
import numpy as np
import torch
from . import resource_guard
from .bridge_fit import actor, read, sha, write
from .paired_evidence import weights_sha256
from .train_v9 import load_checkpoint
from .wave_client import run_v9_wave


def effects(record):
    if not record["split"]:
        return np.zeros(6)
    nn,oo,no,on=record["outcomes"]
    if any(x is None for x in (nn,oo,no,on)):
        return None
    first_only=no-oo
    later_only=on-oo
    coupled=nn-no-on+oo
    return np.array([nn-oo,first_only,later_only,coupled,
                     first_only+coupled/2,later_only+coupled/2],dtype=np.float64)


def aggregate(block, estimate=False):
    by_cell=defaultdict(list)
    lo=hi=0.
    n_resolved=n_diff=0
    candidate=control=0.
    for r in block:
        nn,oo,*_=r["outcomes"]
        if nn is not None and oo is not None:
            candidate+=nn
            control+=oo
            n_resolved+=1
        if r["split"]:
            lo+=(0 if nn is None else nn)-(1 if oo is None else oo)
            hi+=(1 if nn is None else nn)-(0 if oo is None else oo)
            n_diff+=1
        d=effects(r)
        if d is not None:by_cell[r["cell"]].append(d)
    names=("net","replace_first_only","replace_suffix_only","interaction","first_share","suffix_share")
    cells=[np.stack(rows) for rows in by_cell.values()]
    scores=np.concatenate(cells,axis=0) if cells else np.zeros((0,6))
    out=dict(planned=len(block),changed=n_diff,both_known=n_resolved,
             candidate=candidate,control=control,pair_net=candidate-control,
             pair_bounds=[lo,hi],usable_effects=len(scores),
             improved=int((scores[:,0]>0).sum()),worse=int((scores[:,0]<0).sum()),
             nonadditive=int((scores[:,3]!=0).sum()),
             first_flips=int((scores[:,1]!=0).sum()),later_flips=int((scores[:,2]!=0).sum()),
             **dict(zip(names,scores.sum(0).tolist())))
    if estimate and len(scores):
        rng=np.random.default_rng(621519)
        draws=np.zeros((4096,len(names)))
        for x in cells:
            draws+=x[rng.integers(len(x),size=(len(draws),len(x)))].sum(1)
        out["paired_deal_bootstrap_ci95_pp"]=dict(zip(names,np.quantile(
            100*draws/len(scores),[.025,.975],axis=0).T.tolist()))
    return out


def report(folder,planned,candidate,anchor,extra):
    acc=read(folder/"wave_accounting.json")
    raw=read(folder/"isolated_arms.json")
    hashes=read(folder/"models.json")["weights"]
    p=read(folder/"protocol.json")
    if not (p.get("first_suffix") and not p.get("paired_correction")
            and p["mode"]=="natural" and p["split"]=="val" and p["seed_domain"]==2
            and p["count"]==acc["complete_prefix"]==raw["accepted_parent_prefix"]==planned
            and hashes["student"]==candidate and hashes["opponent"]==anchor
            and not acc["proposal_transitions"] and not acc["fork_fallbacks"] and
            all(len(acc[k])==planned for k in ("correction_counts","first_correction_turn",
                                               "first_new_kind","first_old_kind"))):
        raise ValueError("incomplete factorial or contaminated evaluation")
    groups=defaultdict(dict)
    for a in raw["rows"]:
        i,k=a["parent"],a["role"]
        if i not in range(planned) or k in groups[i] or a["matchup"]!="val" or a["score"] not in (0.,.5,1.,None):
            raise ValueError("invalid arm")
        groups[i][k]=a
    rows=[]; signatures=set()
    for i,split in enumerate(acc["correction_counts"]):
        v=groups[i]
        keys={(r["opening_sha256"],r["deck"],r["other"],r["first"]) for r in v.values()}
        if len(keys)!=1 or split not in (0,1) or set(v)!=({5,6,7,8} if split else {5}):
            raise ValueError("bad pairing")
        key=keys.pop()
        if key[0] in signatures:raise ValueError("repeated opening")
        signatures.add(key[0])
        old=acc["first_old_kind"][i]
        new=acc["first_new_kind"][i]
        if not (old in range(9) and new in range(9) if split else old==new==-1):
            raise ValueError("bad action families")
        rows.append(dict(cell=key[1:],split=split,turn=acc["first_correction_turn"][i],old=old,new=new,
                         outcomes=tuple(v.get(role,v[5])["score"] for role in (5,6,7,8))))
    out=aggregate(rows,True)
    out.update(cells=len({r["cell"] for r in rows}),actual_arms=len(raw["rows"]),
               candidate_hash=candidate,control_hash=anchor,opening_digest=acc["openings_sha256"],
               policy_rows=int(extra["actual_policy_rows"]),reference_rows=int(extra["comparison_rows"]),
               total_net_rows=int(extra["total_net_rows"]))
    for name,key in [("decks",lambda r:r["cell"][0]),("by_turn",lambda r:r["turn"] if r["split"] else None),
                     ("by_kind",lambda r:f'{r["old"]}>{r["new"]}' if r["split"] else None),
                     ("by_scope",lambda r:("cross" if r["old"]!=r["new"] else "same") if r["split"] else None)]:
        buckets=defaultdict(list)
        for r in rows:
            k=key(r)
            if k is not None:buckets[str(k)].append(r)
        out[name]={k:aggregate(v) for k,v in sorted(buckets.items())}
    return out


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--out",type=Path,required=True)
    ap.add_argument("--dll",type=Path,required=True)
    args=ap.parse_args()
    out=args.out.resolve()
    plan=read(out/"plan.json")
    if out!=args.out or (out/"val").exists() or sha(args.dll)!=plan["engine"] or not torch.cuda.is_available():
        raise ValueError("wrong runtime or previously opened trial")
    path=out.parent/plan["campaign"]/"group_C"/("gen_%03d"%plan["generation"])
    weight=path/("v9_C_g%03d.pt"%plan["generation"])
    receipt=read(path/"summary.json")
    if (path.resolve()!=path or path.parents[1].parent!=out.parent or weight.resolve()!=weight
            or receipt["checkpoint_sha256"]!=plan["weights"] or sha(weight)!=plan["weights"]):
        raise ValueError("wrong checkpoint")
    dev=torch.device("cuda:0")
    resource_guard.configure(out,dev)
    parent=actor(out.parent,dev)
    candidate,_=load_checkpoint(weight,dev)
    candidate.eval().requires_grad_(False)
    x,y=weights_sha256(candidate),weights_sha256(parent)
    if x==y or receipt["parent_sha256"]!=y:raise ValueError("bad independent checkpoint pair")
    write(out/"locked.json",dict(candidate=x,control=y,starts=plan["starts"],
          seed=plan["seed"],method="single-net-first-suffix/1"))
    t=time.monotonic()
    res,_=run_v9_wave(["dotnet",str(args.dll)],out/"val",candidate,dev,
                      mode="natural",split="val",seed=plan["seed"],count=plan["starts"],
                      lanes=plan["lanes"],workers=plan["workers"],solver_budget=0,
                      max_turn_span=0,opponent_model=parent,first_suffix=True,
                      record_natural_steps=False,max_action_budget=8192,amp_bf16=False,
                      engine_lock=out/"runtime_v9.json")
    if res.samples:raise ValueError("validation cannot feed training")
    result=report(out/"val",plan["starts"],x,y,res.cost)
    result["elapsed_s"]=round(time.monotonic()-t,2)
    write(out/"outcome.json",result)
    print({k:v for k,v in result.items() if not isinstance(v,dict)},flush=True)


if __name__=="__main__":main()
