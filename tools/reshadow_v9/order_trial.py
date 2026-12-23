"""Single controlled order intervention, visible-information prior; no fitting."""
from __future__ import annotations
import argparse
from collections import Counter
from pathlib import Path

import torch
from . import resource_guard
from .bridge_fit import actor,sha,read,write,ROSTER
from .paired_evidence import weights_sha256
from .train_v9 import load_checkpoint,_save_json
from .wave_client import run_v9_wave,save_three_part_records


def summarize(cost,n):
    rows=cost["order_rows"]
    if (cost["complete_prefix"]!=n or len(rows)!=n or cost["fork_fallbacks"]
        or cost["scheduled_transitions"] or cost["uniform_transitions"]
        or cost["cross_turn_attempts"] or cost["deferred_tactics"]):
        raise ValueError("mixed order probe")
    out=Counter()
    for p,k in zip(rows,cost["ladder_rows"],strict=True):
        if not (0<=p["changed"]<=p["applied"]==p["issued"]<=p["chosen"]<=3
            and p["changed"]==len(k["at"]) and p["tried"]<=32
            and p["kind"] in (0,1,2) and bool(p["kind"])==bool(p["chosen"])):
            raise ValueError("unbound treatment")
        out["tried_roots"]+=int(p["tried"]>0)
        out["tests"]+=p["tried"]
        out["first_world"]+=int(p["productive"]>0)
        if p["chosen"]:
            out["matched"]+=1
            out["extra" if p["kind"]==2 else "cheaper"]+=1
            out["complete"]+=int(p["chosen"]==p["applied"])
            out["moved"]+=int(p["changed"]>0)
    return dict(out)


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--out",type=Path,required=True)
    ap.add_argument("--dll",type=Path,required=True)
    a=ap.parse_args(); d=a.out.resolve()
    pl=read(d/"plan.json");n=pl["starts"]
    if d!=a.out or sha(a.dll)!=pl["engine"] or n%272 or (d/"wave").exists():
        raise ValueError("ordered training split needs a new grid")
    path=d.parent/pl["campaign"]/"group_C/gen_001/v9_C_g001.pt"
    if path.resolve()!=path or path.parents[3]!=d.parent or sha(path)!=pl["weights"]:
        raise ValueError("wrong baseline")
    dev=torch.device("cuda:0");resource_guard.configure(d,dev)
    net,_=load_checkpoint(path,dev);net.eval().requires_grad_(False)
    opp=actor(d.parent,dev)
    if weights_sha256(net)!=pl["actor"]:raise ValueError("wrong actor")
    write(d/"public.json",dict(phase="order_collection",parents=n,generation=1))
    print("order experiment",n,flush=True)
    r,_=run_v9_wave(["dotnet",str(a.dll)],d/"wave",net,dev,opponent_model=opp,
        mode="handoff",split="train",seed=pl["seed"],count=n,lanes=pl["lanes"],
        workers=pl["workers"],solver_budget=0,max_turn_span=0,order_probe=True,
        k_schedule="1",version_tag=1,ladder_window=64,ladder_cuts=3,max_action_budget=12288,
        record_natural_steps=False,amp_bf16=False,engine_lock=d/"runtime_v9.json")
    c=r.cost
    protocol=read(d/"wave/protocol.json")
    if protocol["roster_sha256"]!=ROSTER or not protocol.get("order_probe"):
        raise ValueError("order recipe")
    stat=summarize(c,n)
    if r.samples:save_three_part_records(d/"records",r.samples,r.finished,resumable_replay=True)
    # No isolated tracker events or deck diagnostics are read by this procedure.
    result=dict(openings=n, order=stat, pairs=c["ladder_summary"],
        network=c["actual_policy_rows"],engine=c["total_engine_transitions"],
        proposals=c["proposal_transitions"],duration=round(r.elapsed_sec,2),
        files={fn:sha(d/fn) for fn in ("plan.json","runtime_v9.json","wave/protocol.json",
        "wave/wave_accounting.json","wave/models.json","wave/links.jsonl.gz","wave/visible.v9.gz")})
    print({k:v for k,v in result.items() if k!="files"},flush=True)
    write(d/"outcome.json",result)
    _save_json(d/"public.json",dict(phase="done",parents=n,generation=1))


if __name__=="__main__":main()
