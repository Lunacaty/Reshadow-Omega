"""Matched menu question. No retraining or evaluation from this command."""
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


from .menu_receipt import elect
from .option_trial import report as raw_report


def report(r,count):
    c=r.cost
    if (not c["virtual_steps"]or c["market_count"]<=0 or c["proposal_transitions"]<c["virtual_steps"]
            or c["proposal_transitions"]>c["virtual_steps"]+sum(a.count(-1)for a in c["neural_kinds"])):
        raise ValueError("missing forecast charge")
    q,rows=raw_report(r,count,forecast_steps=c["proposal_transitions"])
    votes=c['sealed_choice']
    d=Counter()
    panels={}
    for p,_,_,_,_,_,_,b,u,h,bb,uu,hh in rows:
        arms=c['menu_support'][p]
        k=votes[p]
        if k!=elect(arms,c['neural_values'][p]):raise ValueError("changed quote")
        channel="unavailable"if k<0 else ("no_trade","proposal","runner")[k]
        d[channel]+=1
        i=max(k,0)
        for label in ("all",channel,*(["acted"]if k>0 else [])):
            stats=panels.setdefault(label,Counter())
            stats["roots"]+=1
            if None in (b,u,h):stats["unknown"]+=1;continue
            diff=(b,u,h)[i]-b
            stats["primary"]+=diff
            stats["improve"]+=int(diff>0);stats["harm"]+=int(diff<0)
            if None in (bb,uu,hh):stats["missing"]+=1;continue
            second=(bb,uu,hh)[i]-bb
            stats["both"]+=1
            stats["other"]+=second;stats["avg"]+=.5*(diff+second)
            stats["flip"]+=int(diff*second<0)
            stats["double_win"]+=int(min(diff,second)>0)
            stats["double_loss"]+=int(max(diff,second)<0)
            stats["ungated_proposal"]+=.5*(u-b+uu-bb)
            stats["ungated_runner"]+=.5*(h-b+hh-bb)
    if len(rows)!=len(votes):raise ValueError("elector count")
    q["gate"]={k:dict(v)for k,v in panels.items()}
    q["gate"]["raw"]=dict(d)
    q["cost"]=dict(shadow_steps=c["virtual_steps"],shadow_rows=c["virtual_queries"],
        charges=c["proposal_transitions"],issued=c["market_count"],unpriced_prompt=c["menu_support"].count(-1),
        unknown_own=c["menu_support"].count(-2))
    return q,rows

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--out",type=Path,required=True);ap.add_argument("--dll",type=Path,required=True)
    args=ap.parse_args();d=args.out.resolve();pl=read(d/"plan.json")
    if (d!=args.out or sha(args.dll)!=pl["engine"] or pl["intervention"]!="menu-tender/1"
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
    write(d/"public.json",dict(phase="menu_choice",parents=pl["starts"],generation=g))
    print("menu tender",pl["starts"],flush=True)
    r,_=run_v9_wave(["dotnet",str(args.dll)],d/"wave",net,dev,opponent_model=opp,
        mode="handoff",split="train",seed=pl["seed"],count=pl["starts"],lanes=pl["lanes"],workers=pl["workers"],
        solver_budget=0,max_turn_span=0,k_schedule="1",version_tag=g,asset_choice=True,menu_choice=True,quote_menu=True,
        ladder_window=64,ladder_cuts=1,conditional_redraw=True,max_action_budget=12288,
        record_natural_steps=False,amp_bf16=False,engine_lock=d/"runtime_v9.json")
    proto=read(d/"wave/protocol.json")
    if proto["roster_sha256"]!=ROSTER or not proto["asset_choice"]or not proto["quote_menu"]or not proto["menu_choice"] or proto["seed_domain"]!=0:
        raise ValueError("wrong split")
    q,rows=report(r,pl["starts"])
    write(d/"choices.json",dict(columns="parent,row,k,turn,base,proposal,runner,zb,za,zr,bb,ba,br",
        aliases="runner shares proposal when same choice; role 12/13 distinct first/other",
        visible="predecision decision rows only",rows=rows))
    q.update(network=r.cost["actual_policy_rows"],engine=r.cost["total_engine_transitions"],
          seconds=r.elapsed_sec,receipt={k:sha(d/k)for k in ["plan.json","runtime_v9.json",
          "wave/protocol.json","wave/wave_accounting.json","wave/models.json","wave/asset_rows.json",
          "wave/isolated_arms.json","wave/visible.v9.gz","wave/links.jsonl.gz","wave/menu_witness.jsonl.gz","choices.json"]})
    print("tallies",q["gate"],flush=True)
    write(d/"outcome.json",q)
    _save_json(d/"public.json",dict(phase="done",parents=pl["starts"],generation=g))


if __name__=="__main__":main()
