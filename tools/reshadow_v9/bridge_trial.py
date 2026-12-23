"""Fresh, paired, teacher-free V9 development match. No training/selection on these rows."""
from __future__ import annotations
import argparse
from collections import defaultdict
from pathlib import Path
import time

import numpy as np
import torch

from . import resource_guard
from .bridge_fit import actor, FIT, read, sha, write
from .paired_evidence import weights_sha256
from .public_bridge import Bridge
from .wave_client import run_v9_wave


def summarize(cells):
    n=len(cells)
    finite=[r for r in cells if r["x"] is not None and r["y"] is not None]
    diff=[r["x"]-r["y"] for r in finite]
    def bound(r,hi):
        if not r["n"]:return 0
        return (int(hi) if r["x"] is None else r["x"])-(int(not hi) if r["y"] is None else r["y"])
    return dict(n=n,changed=sum(r["n"]>0 for r in cells),actions=sum(r["n"] for r in cells),
                resolved=len(finite),candidate=sum(r["x"] for r in finite),control=sum(r["y"] for r in finite),
                improved=sum(v>0 for v in diff),harmed=sum(v<0 for v in diff),
                same=sum(v==0 for v in diff),net=sum(diff),
                score_bounds=[sum(bound(r,hi) for r in cells)/max(n,1) for hi in (False,True)])


def report(folder,planned,model_hash,control_hash,*,opponent_hash=None):
    cost=read(folder/"wave_accounting.json")
    raw=read(folder/"isolated_arms.json")
    meta=read(folder/"models.json")
    p=read(folder/"protocol.json")
    if not(p["paired_correction"] and p["mode"]=="natural" and p["split"]=="val" and
           p["seed_domain"]==2 and p["count"]==cost["complete_prefix"]==raw["accepted_parent_prefix"]==planned
           and meta["weights"]["student"]==model_hash and
           (meta["weights"]["opponent"]==control_hash and "comparator"not in meta["weights"] if opponent_hash is None else
               meta["weights"]["opponent"]==opponent_hash and meta["weights"]["comparator"]==control_hash) and
           not cost["proposal_transitions"] and not cost["fork_fallbacks"]):
        raise ValueError("unexpected trial contract")
    arms=defaultdict(dict)
    for row in raw["rows"]:
        i,role=row["parent"],row["role"]
        if (role in arms[i] or i<0 or i>=planned or row["matchup"]!="val" or
                row["score"] not in (0.,.5,1.,None)):
            raise ValueError("bad outcome")
        arms[i][role]=row
    pairs,groups=[],defaultdict(list)
    for i,v in enumerate(cost["correction_counts"]):
        keys={(r["opening_sha256"],r["deck"],r["other"],r["first"]) for r in arms[i].values()}
        if len(keys)!=1 or set(arms[i])!=({5,6} if v else {5}):
            raise ValueError("not a paired parent")
        key=keys.pop()
        x=arms[i][5]
        y=arms[i].get(6,x)
        r=dict(x=x["score"],y=y["score"],n=v,d=x["deck"],first=cost["first_correction_turn"][i])
        pairs.append(r)
        if r["x"] is not None and r["y"] is not None:
            groups[key[1:]].append(r["x"]-r["y"])
    if len(pairs)!=planned:raise ValueError("truncated schedule")
    summary=summarize(pairs)
    summary["cells_in_resolved"]=len(groups)
    if groups:
        rng=np.random.default_rng(81915)
        samples=np.zeros(2048)
        for body in groups.values():
            s=np.asarray(body)
            samples+=s[rng.integers(len(s),size=(len(samples),len(s)))].sum(1)
        summary["resolved_stratified_delta_ci95"]=np.quantile(samples/summary["resolved"],[.025,.975]).tolist()
    summary["decks"]={str(i):summarize([p for p in pairs if p["d"]==i]) for i in range(14)}
    summary["first_change"]={str(i):summarize([p for p in pairs if p["first"]==i and p["n"]])
                             for i in sorted(set(p["first"] for p in pairs if p["n"]))}
    summary["candidate_hash"]=model_hash
    summary["control_hash"]=control_hash
    if opponent_hash is not None:summary["opponent_hash"]=opponent_hash
    summary["actual_rows"]=cost["network_rows"]
    summary["opening_digest"]=cost["openings_sha256"]
    return summary


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--out",type=Path,required=True)
    ap.add_argument("--dll",type=Path,required=True)
    args=ap.parse_args()
    out=args.out.resolve()
    trial=read(out/"plan.json")
    if out!=args.out or not torch.cuda.is_available() or sha(args.dll)!=trial["engine"]:
        raise ValueError("wrong runtime")
    path=out.parent/"v9_campaign_11_bridge"/"bridge.pt"
    if sha(path)!=trial["weights"]:raise ValueError("wrong bridge")
    if (out/"val").exists():raise ValueError("never replay a partially opened match")
    dev=torch.device("cuda:0")
    resource_guard.configure(out,dev)
    anchor=actor(out.parent,dev)
    state=torch.load(path,weights_only=True,map_location="cpu")
    if state["sources"]!=list(FIT):raise ValueError("wrong folds")
    policy=Bridge(anchor,state).to(dev).eval()
    parent_hash=weights_sha256(anchor)
    policy_hash=weights_sha256(policy)
    cfg=dict(candidate=policy_hash,control=parent_hash,starts=trial["starts"],seed=trial["seed"])
    write(out/"locked.json",cfg)
    print(cfg,flush=True)
    start=time.monotonic()
    res,_=run_v9_wave(["dotnet",str(args.dll)],out/"val",policy,dev,
                       mode="natural",split="val",seed=trial["seed"],count=trial["starts"],
                       lanes=trial["lanes"],workers=trial["workers"],solver_budget=0,
                       max_turn_span=0,opponent_model=anchor,paired_correction=True,
                       record_natural_steps=False,max_action_budget=8192,amp_bf16=False,
                       engine_lock=out/"runtime_v9.json")
    if res.samples:raise RuntimeError("evaluation produced training samples")
    summary=report(out/"val",trial["starts"],policy_hash,parent_hash)
    summary["elapsed_s"]=round(time.monotonic()-start,2)
    write(out/"outcome.json",summary)
    print({k:v for k,v in summary.items() if k not in ("decks","first_change")},flush=True)


if __name__=="__main__":
    main()
