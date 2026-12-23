"""Standalone calibration: how much does the next use of a resource matter?
A single intervention on a natural student prefix, followed by the same policy.
No fitting or re-labelling an aborted offer as a draw.
"""
import argparse
from collections import Counter
import math
from pathlib import Path
import torch
from . import resource_guard
from .bridge_fit import actor,sha,read,write,ROSTER
from .paired_evidence import weights_sha256
from .train_v9 import load_checkpoint,_save_json
from .wave_client import run_v9_wave


def report(res,count):
    c=res.cost
    grants=c["asset_rows"]
    if (len(grants)!=count or c["complete_prefix"]!=count or c["fork_fallbacks"]
            or c["scheduled_transitions"] or c["uniform_transitions"] or c["cross_turn_attempts"]
            or c["proposal_transitions"]):
        raise ValueError("asset protocol mismatch")
    panels={}
    cuts={p for p,r in enumerate(grants)if r}
    seen=set()
    for s in res.samples:
        p=s.parent_id
        if (p not in cuts or p in seen or not s.is_handoff or s.arm_role!=0 or s.a==s.b or
                s.baseline_role!=2 or s.proposal_role!=1 or s.k!=grants[p]["k"] or s.turn!=grants[p]["turn"]):
            raise ValueError("bad nomination")
        seen.add(p)
        s.training_eligible=False
        d=s.za-s.zb;alt=s.redraw_a-s.redraw_b
        r=grants[p]
        for panel in ("all",r["origin"]+"_vs_"+r["other"],r["source"],
                      "dual" if r["dual"]else "single"):
            v=panels.setdefault(panel,Counter())
            v["offers"]+=1
            v["immediate"]+=int(r["age"]==0)
            if not math.isfinite(d):v["unknown"]+=1;continue
            v["moves"]+=int(d!=0);v["net"]+=float(d)
            if not math.isfinite(alt):v["missing_redraw"]+=1;continue
            v["both"]+=1;v["pair_net"]+=.5*float(d+alt);v["redraw_net"]+=float(alt)
            v["same_positive"]+=int(d>0 and alt>0)
            v["same_negative"]+=int(d<0 and alt<0)
            v["opposite"]+=int(d*alt<0)
            v["one_only"]+=int((d!=0)!=(alt!=0))
    if cuts!=seen or not seen:raise ValueError("empty or missing transfer evidence")
    primary=panels["all"]
    q=c["ladder_summary"]
    if (q["conditional"]["resolved"]!=primary["both"] or q["paired_steps"]!=len(seen)
            or q["net_points_on_resolved_chains"]!=primary["net"]):
        raise ValueError("incompatible outcome counters")
    return dict(groups={k:dict(v)for k,v in panels.items()},parents=count,
                missed=count-len(cuts),conditional=q["conditional"])


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--out",type=Path,required=True);ap.add_argument("--dll",type=Path,required=True)
    args=ap.parse_args();d=args.out.resolve();pl=read(d/"plan.json")
    if (d!=args.out or sha(args.dll)!=pl["engine"] or pl["intervention"]!="asset-choice/1"
            or pl["starts"]%272 or (d/"wave").exists() or pl["generation"]<1):
        raise ValueError("unbound contrast")
    g=pl["generation"]
    p=d.parent/pl["campaign"]/("group_C/gen_%03d/v9_C_g%03d.pt"%(g,g))
    if p.resolve()!=p or p.parents[3]!=d.parent or sha(p)!=pl["weights"]:
        raise ValueError("wrong owner state")
    dev=torch.device("cuda:0");resource_guard.configure(d,dev)
    net,_=load_checkpoint(p,dev);net.eval().requires_grad_(False)
    opp=actor(d.parent,dev)
    if weights_sha256(net)!=pl["actor"]:raise ValueError("actor changed")
    write(d/"public.json",dict(phase="resource_choice",parents=pl["starts"],generation=g))
    print("asset contrast",pl["starts"],flush=True)
    r,_=run_v9_wave(["dotnet",str(args.dll)],d/"wave",net,dev,opponent_model=opp,
        mode="handoff",split="train",seed=pl["seed"],count=pl["starts"],lanes=pl["lanes"],workers=pl["workers"],
        solver_budget=0,max_turn_span=0,k_schedule="1",version_tag=g,asset_choice=True,
        ladder_window=64,ladder_cuts=1,conditional_redraw=True,max_action_budget=12288,
        record_natural_steps=False,amp_bf16=False,engine_lock=d/"runtime_v9.json")
    proto=read(d/"wave/protocol.json")
    if proto["roster_sha256"]!=ROSTER or not proto["asset_choice"] or proto["seed_domain"]!=0:
        raise ValueError("wrong split")
    q=report(r,pl["starts"])
    q.update(network=r.cost["actual_policy_rows"],engine=r.cost["total_engine_transitions"],
          seconds=r.elapsed_sec,receipt={k:sha(d/k)for k in ["plan.json","runtime_v9.json",
          "wave/protocol.json","wave/wave_accounting.json","wave/models.json","wave/asset_rows.json",
          "wave/isolated_arms.json","wave/visible.v9.gz","wave/links.jsonl.gz"]})
    print("tallies",q["groups"]["all"],flush=True)
    write(d/"outcome.json",q)
    _save_json(d/"public.json",dict(phase="done",parents=pl["starts"],generation=g))


if __name__=="__main__":main()
