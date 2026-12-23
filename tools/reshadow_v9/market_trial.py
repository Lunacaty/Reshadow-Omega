"""Train-domain timing pairs under two compatible futures. No deployment intervention."""
from pathlib import Path
import argparse
import torch
from . import resource_guard
from .bridge_fit import actor,sha,read,write,ROSTER
from .paired_evidence import weights_sha256
from .train_v9 import load_checkpoint,_save_json
from .wave_client import run_v9_wave
from .renewal_bank import Journal

def audit(cost):
    import numpy as np
    from collections import Counter
    n=cost["complete_prefix"]
    keys=("offers","other_offers","maturity_rows","extension_rows")
    if any(len(cost[k])!=n for k in keys):
        raise ValueError("incorrect coverage")
    audit=Counter()
    for primary,twin,c,d in zip(*(cost[k]for k in keys),strict=True):
        if (twin is None)!=(d is None) or twin is not None and (not twin or not primary or {**twin[0],"shared":False}!=primary[0]):
            raise ValueError("inconsistent first price")
        for series,receipt,t in ((primary,c,False),(twin,d,True)):
            if series is None:continue
            last=kept=0;gap=.045;floor=0
            for i,s in enumerate(series):
                arm=s["arm"];price=s["cost"];turn=s["when"]
                if (len(arm)!=4 or any(x not in (0,.5,1,None)for x in arm)
                     or s["first"]!=(i==0) or s["shared"]!=bool(t and i==0)
                     or not (0<=price<1e37) or not max(1,last)<=turn or not i and turn>6):
                    raise ValueError("invalid quote")
                resolved=None not in arm
                better=resolved and (arm[1]>arm[0] or arm[3]>arm[2])
                value=(arm[1]+arm[3])/2 if resolved else -1
                cheap=np.float32(price)<=min(np.float32(.07),np.float32(gap)+np.float32(.025))
                ok=(resolved and arm[1]>=arm[0] and arm[3]>=arm[2] and value>=max(floor,.5)
                    and (better or bool(cheap)))
                if ok!=s["keep"] or not ok and i+1<len(series):
                    raise ValueError("renewal decision inconsistent")
                if not s["shared"]:
                    audit["tested"]+=1
                    key="initial" if not i else ("late" if turn>series[0]["when"] else "early")
                    audit[key]+=1
                    audit[key+"_keep"]+=int(ok)
                    audit[key+"_dominates"]+=int(ok and better)
                    audit[key+"_unresolved"]+=int(not resolved)
                if i==0:gap=price;floor=value-.25
                kept+=int(ok);last=turn
            if kept!=receipt["changes"] or kept and receipt["start"]!=series[0]["when"]:
                raise ValueError("execution mismatch")
    if cost["market_count"]!=audit["tested"]:
        raise ValueError("incomplete forecasts")
    return dict(audit)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--out",type=Path,required=True);ap.add_argument("--dll",type=Path,required=True)
    args=ap.parse_args();d=args.out.resolve();pl=read(d/"plan.json")
    if (d!=args.out or sha(args.dll)!=pl["engine"] or pl["intervention"]!="price/1" or pl["budget"]!=0
            or pl["starts"]%272 or (d/"wave").exists()):raise ValueError("unbound trial")
    g=pl["generation"]
    p=d.parent/pl["campaign"]/("group_C/gen_%03d/v9_C_g%03d.pt"%(g,g))
    if p.resolve()!=p or p.parents[3]!=d.parent or sha(p)!=pl["weights"]:
        raise ValueError("wrong starting network")
    dev=torch.device("cuda:0");resource_guard.configure(d,dev)
    net,_=load_checkpoint(p,dev);net.eval().requires_grad_(False)
    opp=actor(d.parent,dev)
    if weights_sha256(net)!=pl["actor"]:raise ValueError("wrong owner")
    write(d/"public.json",dict(phase="renewable_pricing",parents=pl["starts"],generation=g))
    print("repriced options: plain/single/through turn/renew",pl["starts"],flush=True)
    with Journal(d)as book:
        r,_=run_v9_wave(["dotnet",str(args.dll)],d/"wave",net,dev,opponent_model=opp,
        mode="natural",split="train",seed=pl["seed"],count=pl["starts"],lanes=pl["lanes"],workers=pl["workers"],
        solver_budget=pl["budget"],max_turn_span=0,maturity=True,exchange_sink=book,renew_timing=True,reprice=True,k_schedule="1",
        version_tag=g,max_action_budget=12288,record_natural_steps=False,amp_bf16=False,
        engine_lock=d/"runtime_v9.json")
    proto=read(d/"wave/protocol.json")
    if r.samples or proto["roster_sha256"]!=ROSTER or not proto["maturity"] or not proto["resource_futures"] or not proto["renew_timing"] or not proto["reprice"] or proto["plan_cross"] or proto["preparation_cross"] or proto["seed_domain"]!=0:
        raise ValueError("not a pure timing study")
    models=read(d/"wave/models.json")["weights"]
    if models["student"]!=models["anchor"] or models["student"]!=pl["actor"]:
        raise ValueError("not a pure option experiment")
    if r.cost["complete_prefix"]!=pl["starts"]:raise ValueError("short wave")
    forecasts=audit(r.cost)
    edges,groups=book.seal(r)
    if set(groups)-{"play","material"}:raise ValueError("wrong leads")
    write(d/"timing_links.json",edges)
    q=dict(counts=groups,forecasts=forecasts,virtual=r.cost["virtual_queries"],parents=pl["starts"],rows=len(book.rows),network=r.cost["actual_policy_rows"],
           engine=r.cost["total_engine_transitions"],seconds=r.elapsed_sec,
           receipt={k:sha(d/k)for k in ["plan.json","runtime_v9.json","wave/protocol.json",
               "timing_visible.gz","timing_links.json","wave/wave_accounting.json","wave/models.json"]})
    print("resolved",forecasts,len(edges["plans"]),{k:[v["eligible"],v["renew"],v["extend_net"]] for k,v in groups.items()},flush=True)
    write(d/"outcome.json",q)
    _save_json(d/"public.json",dict(phase="done",parents=pl["starts"],generation=g))
if __name__=="__main__":main()
