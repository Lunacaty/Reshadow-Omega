"""One on-policy release ladder after verified order gains. No fitting."""
from __future__ import annotations
import argparse
from collections import Counter
from pathlib import Path

import torch
import numpy as np
from . import resource_guard
from .bridge_fit import actor,sha,read,write,ROSTER
from .paired_evidence import weights_sha256
from .train_v9 import load_checkpoint,_save_json
from .wave_client import run_v9_wave,save_three_part_records


def summarize(cost,n,finished):
    rows=cost["order_rows"]
    if (cost["complete_prefix"]!=n or len(rows)!=n or cost["fork_fallbacks"]
        or cost["scheduled_transitions"] or cost["uniform_transitions"]
        or cost["cross_turn_attempts"] or cost["deferred_tactics"]):
        raise ValueError("mixed order probe")
    out=Counter()
    arms=[{} for _ in rows]
    for x in finished:
        pid,r=x["parent_id"],x["arm_role"]
        if not 0<=pid<n or r in arms[pid]:raise ValueError("duplicate/unmatched endpoint")
        v=x["score"]
        if v is not None and np.isfinite(v) and v not in (0.,.5,1.):raise ValueError("score")
        arms[pid][r]=float(v) if v is not None and np.isfinite(v) else None
    for p,k,t in zip(rows,cost["ladder_rows"],arms,strict=True):
        if not (0<=p["changed"]<=p["applied"]==p["issued"]<=p["chosen"]<=3
            and p["changed"]+p["hold_changes"]==len(k["at"])<=8
            and 0<=p["hold_changes"]<=p["hold_menus"] and p["tried"]<=32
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
        if p["bound_product"]:out["confirmed_live"]+=1
        if p["hold_menus"]:out["available"]+=1
        out["multiple"]+=int(p["blocked_multiple"]>0)
        if not p["hold_changes"]:continue
        c=p["changed"]
        if not (p["bound_product"] and p["applied"]==p["chosen"] and
                p["at"]<=p["first_hold"]<p["at"]+2 and
                all(p["at"]<=u<p["at"]+2 for u in k["turns"][c:])):
            raise ValueError("misbound hold")
        spines=set(t)&{0,1}
        if len(spines)!=1 or set(t)-spines!=set(range(2,2+len(k["at"]))):
            raise ValueError("incomplete matched exits")
        out["held"]+=1
        out["mature_observed"]+=p["mature"]
        out["hold_changes"]+=p["hold_changes"]
        out["cut_reached"]+=int(len(k["at"])==8)
        # The first exit **after all earlier order changes**, not role 2
        # unless the student would have executed that order on its own.
        after=t[next(iter(spines))]
        before=t[2+c]
        if before is None or after is None:
            out["unknown"]+=1
            continue
        out["resolved"]+=1
        out["net"]+=after-before
        out["better"]+=int(after>before)
        out["worse"]+=int(after<before)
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
    write(d/"public.json",dict(phase="delay_collection",parents=n,generation=1))
    print("delay intervention",n,flush=True)
    r,_=run_v9_wave(["dotnet",str(a.dll)],d/"wave",net,dev,opponent_model=opp,
        mode="handoff",split="train",seed=pl["seed"],count=n,lanes=pl["lanes"],
        workers=pl["workers"],solver_budget=0,max_turn_span=0,order_probe=True,delay_order=True,
        k_schedule="1",version_tag=1,ladder_window=64,ladder_cuts=8,max_action_budget=12288,
        record_natural_steps=False,amp_bf16=False,engine_lock=d/"runtime_v9.json")
    c=r.cost
    protocol=read(d/"wave/protocol.json")
    if protocol["roster_sha256"]!=ROSTER or not protocol.get("order_probe") or not protocol.get("delay_order"):
        raise ValueError("order recipe")
    stat=summarize(c,n,r.finished)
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
