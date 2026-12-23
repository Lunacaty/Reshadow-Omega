"""Collect a single, pre-nominated stop-versus-continue decision per fresh game.

A first-passage training probe, not a benchmark: naturally played games, no
attack forfeited at nomination, identical two legal actions in both worlds.
Both suffixes (including every prompt) are played by frozen neural policies.
The two-world hand-coded estimate is measured, not used to choose a move or
set its target. No isolated mechanism labels or deck IDs are read here.
"""
from __future__ import annotations
import argparse
from pathlib import Path
import time
from collections import defaultdict
import numpy as np
import torch
from . import resource_guard
from .bridge_fit import actor, read, sha, write
from .paired_evidence import weights_sha256
from .train_v9 import load_checkpoint
from .wave_client import run_v9_wave,save_three_part_records

def aggregate(rows):
    both=[r for r in rows if r["alt"] is not None and r["main"] is not None]
    complete=[r for r in rows if r["main"] is not None]
    gain=lambda r:(r["main"]+r["alt"])/2
    wins=[r for r in both if gain(r)>0]
    losses=[r for r in both if gain(r)<0]
    eligible=[r for r in wins+losses if r["prior"] is not None]
    below=sum(r["gap"]>=2*gain(r) for r in wins)
    return dict(n=len(rows),base_known=len(complete),
                base_net=sum(r["main"] for r in complete),
                two_worlds=len(both),mean_net=sum(gain(r) for r in both),
                better=len(wins),worse=len(losses),
                mixed=sum(r["main"]*r["alt"]<0 for r in both),
                consistent_win=sum(r["main"]>0 and r["alt"]>0 for r in wins),
                still_behind_at_eta2=below,
                gap_med=float(np.median([r["gap"] for r in both])) if both else None,
                greedy_comparable=len(eligible),
                greedy_correct=sum(gain(r)*r["prior"]>1e-6 for r in eligible),
                greedy_tied=sum(abs(r["prior"])<=1e-6 for r in eligible),
                greedy_wrong=sum(gain(r)*r["prior"] < -1e-6 for r in eligible),
                greedy_missed_profit=sum(r["prior"] is not None and r["prior"]< -1e-6 for r in wins))

def summarize(res, count):
    cost=res.cost
    if (cost["complete_prefix"]!=count or cost["fork_fallbacks"] or
            cost["mode"]!="handoff" or cost["split"]!="train" or
            cost["scheduled_parents"] or cost["cross_turn_attempts"]):
        raise ValueError("invalid or incomplete natural training probe")
    target=cost["stop_turn"]; point=cost["stop_point"]; prior=cost["stop_prior"]
    rows=[]
    by=defaultdict(list)
    if len(target)!=count or len(point)!=count or len(prior)!=count:
        raise ValueError("opportunity accounting")
    seen=set()
    for s in res.samples:
        if not s.is_handoff:continue
        pid=s.parent_id
        witness=cost["ladder_rows"][pid]
        k=s.legal[:,:9].argmax(-1)
        if (pid in seen or s.arm_role!=0 or witness["at"]!=[s.k] or
                witness["turns"]!=[s.turn] or s.k!=point[pid] or
                target[pid]>s.turn or len(k)<=1 or 6 in k or 8 in k or
                k[s.a]!=7 or k[s.b]==7 or s.b!=int(np.argmax(s.old_logits)) or
                s.baseline_role!=2 or s.proposal_role!=1):
            raise ValueError("bad first-passage stop pair")
        seen.add(pid)
        gap=float(s.old_logits[s.b]-s.old_logits[s.a])
        if not 0<=gap<1e6:raise ValueError("unbound logits")
        main=s.za-s.zb; alt=s.redraw_a-s.redraw_b
        row=dict(parent=pid,turn=s.turn,kind=int(k[s.b]),gap=gap,
                 main=float(main) if np.isfinite(main) else None,
                 alt=float(alt) if np.isfinite(alt) else None,
                 prior=prior[pid])
        rows.append(row)
        by["kind_"+str(row["kind"])].append(row)
        by["turn_"+str(s.turn)].append(row)
        by["one" if len(k)==2 else "several"].append(row)
        if np.any((k==0)&(s.legal[:,10]==0)):
            by["zero_cost_available"].append(row)
    nominated=sum(x>0 for x in point)
    agree=sum(x["agree"] for x in cost["ladder_rows"])
    twins=cost["ladder_summary"]["conditional"]
    out=aggregate(rows)
    if (nominated!=agree+len(rows) or twins["resolved"]!=out["two_worlds"]
            or len(rows)!=sum(bool(x["at"]) for x in cost["ladder_rows"])):
        raise ValueError("incomplete paired denominator")
    return dict(games=count,nominated=nominated,already_stop=agree,
                not_reached=count-nominated,redraw=twins,overall=out,
                slices={key:aggregate(items) for key,items in sorted(by.items())},
                natural_transitions=cost["natural_transitions"],
                network_rows=cost["actual_policy_rows"],
                openings=cost["openings_sha256"])

def collect(dll,out,candidate,opponent,device,plan):
    return run_v9_wave(["dotnet",str(dll)],out/"wave",candidate,device,
              opponent_model=opponent,mode="handoff",split="train",
              seed=plan["seed"],count=plan["starts"],lanes=plan["lanes"],
              workers=plan["workers"],solver_budget=0,max_turn_span=0,
              stop_contrast=True,ladder_window=64,ladder_cuts=1,
              k_schedule="1",conditional_redraw=True,record_natural_steps=True,
              max_natural_samples_per_game=3,max_action_budget=8192,
              amp_bf16=False,engine_lock=out/"runtime_v9.json")
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--out",type=Path,required=True)
    ap.add_argument("--dll",type=Path,required=True)
    args=ap.parse_args()
    out=args.out.resolve()
    plan=read(out/"plan.json")
    if out!=args.out or (out/"wave").exists() or sha(args.dll)!=plan["engine"] or not torch.cuda.is_available():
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
    write(out/"locked.json",dict(candidate=x,opponent=y,starts=plan["starts"],
                      seed=plan["seed"],method="first-nonattack-stop/1"))
    t=time.monotonic()
    res,_=collect(args.dll,out,candidate,parent,dev,plan)
    result=summarize(res,plan["starts"])
    save_three_part_records(out/"records",res.samples,res.finished,resumable_replay=True)
    files=["wave/links.jsonl.gz","wave/visible.v9.gz","wave/wave_accounting.json",
           "wave/protocol.json","wave/models.json","records/handoff_meta.npz",
           "runtime_v9.json","locked.json","plan.json"]
    result["source"]={name:sha(out/name) for name in files}
    result["elapsed_s"]=round(time.monotonic()-t,2)
    write(out/"outcome.json",result)
    print({k:v for k,v in result.items() if k not in {"source","slices"}},flush=True)

if __name__=="__main__":main()
