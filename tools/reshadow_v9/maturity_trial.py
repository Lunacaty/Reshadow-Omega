"""Can waiting for the next energy refill change what a resource is worth?

Only unassisted decisions precede admission. Forced alternatives are diagnostics,
never used for training, selection from blind data, or changes to the policy.
"""
from __future__ import annotations
from collections import Counter
from pathlib import Path
import argparse,math
import torch
from . import resource_guard
from .bridge_fit import actor,sha,read,write,ROSTER
from .paired_evidence import weights_sha256
from .train_v9 import load_checkpoint,_save_json
from .wave_client import run_v9_wave


def report(cost,finished,count):
    m=cost["maturity_rows"]
    if (len(m)!=count or cost["complete_prefix"]!=count or
        any(cost[k]for k in ("fork_fallbacks","cross_turn_attempts","scheduled_transitions",
            "uniform_transitions","deferred_tactics","proposal_transitions"))):
        raise ValueError("wrong mode or incomplete")
    pairs=[{}for _ in m]
    for x in finished:
        p=x["parent_id"];r=x["arm_role"];v=x["score"]
        if not 0<=p<count or r in pairs[p]:raise ValueError("duplicate or unknown parent")
        if v is not None and math.isfinite(v):
            if v not in (0.,.5,1.):raise ValueError("bad terminal")
        else:v=None
        pairs[p][r]=v
    s=Counter();diff=Counter()
    for row,arm in zip(m,pairs,strict=True):
        if not row["changes"]:
            if set(arm)!={5} or row["start"] or row["priority"]:raise ValueError("phantom intervention")
            continue
        if (set(arm)!=({5,7,8} if row["priority"]else {5,7}) or row["price"]<=row["pp"]
            or not row["start"] or row["changes"]<=0
            or (row["arrived"] and row["arrived"]<=row["start"])
            or row["offered"] and (row["arrived"]!=row["start"]+1 or not row["present"])
            or int(row["priority"])+int(row["usual"])!=int(row["offered"])):
            raise ValueError("misbound maturity")
        s["split"]+=1;s["changed_moves"]+=row["changes"]
        for k in ("arrived","present","offered","priority","usual"):s[k]+=bool(row[k])
        if any(x is None for x in arm.values()):s["unknown"]+=1;continue
        s["complete"]+=1
        # 7=spend now; 8=keep then free if a later difference exists;
        # 5=keep and try a direct use, otherwise identical to keep then free.
        now=arm[7];wait=arm.get(8,arm[5]);priority=arm[5]
        for k,delta in (("defer",wait-now),("release",priority-wait),("joint",priority-now)):
            diff[k]+=delta
            diff[k+"_up"]+=int(delta>0);diff[k+"_down"]+=int(delta<0)
            if row["offered"]:diff[k+"_executable"]+=delta
    return dict(counts=dict(s),differences=dict(diff),parents=count)


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--out",type=Path,required=True);ap.add_argument("--dll",type=Path,required=True)
    args=ap.parse_args();d=args.out.resolve();pl=read(d/"plan.json")
    if (d!=args.out or sha(args.dll)!=pl["engine"] or pl["intervention"]!="resource-maturity/1"
            or pl["starts"]%272 or (d/"wave").exists()):raise ValueError("unbound trial")
    g=pl["generation"]
    p=d.parent/pl["campaign"]/("group_C/gen_%03d/v9_C_g%03d.pt"%(g,g))
    if p.resolve()!=p or p.parents[3]!=d.parent or sha(p)!=pl["weights"]:
        raise ValueError("wrong starting network")
    dev=torch.device("cuda:0");resource_guard.configure(d,dev)
    net,_=load_checkpoint(p,dev);net.eval().requires_grad_(False)
    opp=actor(d.parent,dev)
    if weights_sha256(net)!=pl["actor"]:raise ValueError("wrong owner")
    write(d/"public.json",dict(phase="resource_maturity",parents=pl["starts"],generation=g))
    print("maturity contrasts",pl["starts"],flush=True)
    r,_=run_v9_wave(["dotnet",str(args.dll)],d/"wave",net,dev,opponent_model=opp,
        mode="natural",split="train",seed=pl["seed"],count=pl["starts"],lanes=pl["lanes"],workers=pl["workers"],
        solver_budget=pl["budget"],max_turn_span=0,maturity=True,k_schedule="1",
        version_tag=g,max_action_budget=12288,record_natural_steps=False,amp_bf16=False,
        engine_lock=d/"runtime_v9.json")
    proto=read(d/"wave/protocol.json")
    if r.samples or proto["roster_sha256"]!=ROSTER or not proto["maturity"] or proto["seed_domain"]!=0:
        raise ValueError("not a pure timing study")
    models=read(d/"wave/models.json")["weights"]
    if models["student"]!=models["anchor"] or models["student"]!=pl["actor"]:
        raise ValueError("not a pure option experiment")
    q=report(r.cost,r.finished,pl["starts"])
    if not q["counts"].get("split"):raise ValueError("no eligible exchange")
    q.update(network=r.cost["actual_policy_rows"],engine=r.cost["total_engine_transitions"],
             proposals=r.cost["proposal_transitions"],seconds=r.elapsed_sec,
             receipt={k:sha(d/k)for k in ["plan.json","runtime_v9.json","wave/protocol.json",
                "wave/wave_accounting.json","wave/models.json","wave/isolated_arms.json"]})
    print({k:v for k,v in q.items()if k!="receipt"},flush=True)
    write(d/"outcome.json",q)
    _save_json(d/"public.json",dict(phase="done",parents=pl["starts"],generation=g))
if __name__=="__main__":main()
