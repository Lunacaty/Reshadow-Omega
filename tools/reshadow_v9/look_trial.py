"""Fixed, silent neural and greedy forecasts. No validation observations,
no winner-selected candidate, no virtual frame ever used as a learner label."""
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

from .local_look import foil


def aggregate(rows):
    # Every eligible root has one vote, even when both continuations tie.
    # Agreement in the two actual suffixes is not a selection criterion.
    if not rows:return {"n":0}
    x=np.asarray(rows,dtype=np.float64)
    a,b,va,vb,greedy=x.T
    truth=a-b; neural=va-vb
    n=len(rows)
    valid=truth!=0
    def score(pred):
        buy=pred>1.e-6
        tie=np.abs(pred)<=1.e-6
        correct=valid & ~tie & (np.sign(pred)==np.sign(truth))
        return dict(selected=int(buy.sum()),right=int(correct.sum()),
                    tied=int((valid & tie).sum()),
                    wrong=int((valid & ~tie & ~correct).sum()),
                    error_sq=float(np.square(truth-pred).mean()),
                    net=float(truth[buy].sum()))
    both=np.vstack((va,vb)).T.reshape(-1); outcomes=np.vstack((a,b)).T.reshape(-1)
    delta=truth*((neural>1.e-6).astype(float)-(greedy>1.e-6))
    gain=truth*(neural>1.e-6)
    curve={}
    for k in range(5):
        idx=np.minimum((both*5).astype(int),4)==k
        if idx.any():
            curve[str(k)]=[int(idx.sum()),float(both[idx].mean()),float(outcomes[idx].mean())]
    result=dict(n=n,different=int(valid.sum()),neural=score(neural),greedy=score(greedy),
                wins_available=float(np.maximum(0.,truth).sum()),
                gain_over_greedy=float(delta.sum()),calibration=curve,
                leaf_mse=float(np.square(both-outcomes).mean()),
                constant_half_mse=float(np.square(.5-outcomes).mean()))
    if n>=25:
        # Descriptive uncertainty across fresh training roots, not held-out validation.
        rng=np.random.default_rng(210521)
        re=rng.integers(0,n,size=(2000,n))
        for key,data in (("vs_greedy",delta),("vs_keep",gain)):
            result[key+"_interval_pp"]=np.quantile(100*data[re].mean(1),[.025,.975]).tolist()
    return result


def summarize(res,count,seed):
    cost=res.cost
    if (cost["complete_prefix"]!=count or cost["fork_fallbacks"] or
        cost["mode"]!="handoff" or cost["split"]!="train" or
        cost["scheduled_parents"] or cost["cross_turn_attempts"]):
        raise ValueError("wrong train split or incomplete virtual trajectories")
    target=cost["stop_turn"]; point=cost["stop_point"]; prior=cost["stop_prior"]
    outputs=cost["neural_values"]; marks=cost["neural_kinds"]
    if not all(len(a)==count for a in (target,point,prior,outputs,marks)):
        raise ValueError("wrong per-parent ledger")
    seen=set();slices=defaultdict(list);all_rows=[]
    lost=defaultdict(int);cue=defaultdict(int)
    for s in res.samples:
        if s.arm_role>=16 or not s.training_eligible:
            raise ValueError("shadow row entered training")
        if not s.is_handoff:continue
        p=s.parent_id
        witness=cost["ladder_rows"][p]
        move,style=foil(seed,p,s.old_logits,s.legal,s.b)
        if (s.a!=move or style!=cost["foil_modes"][p] or p in seen or
            s.arm_role!=0 or witness["at"]!=[s.k] or witness["turns"]!=[s.turn]
            or s.k!=point[p] or target[p]>s.turn or
            s.baseline_role!=2 or s.proposal_role!=1):
            raise ValueError("unbound policy pair")
        seen.add(p);cue[style]+=1
        v=outputs[p];m=marks[p]
        if len(v)!=4 or len(m)!=4 or any(mark not in (1,2,-1) or
            (mark==-1)!=(x is None) for x,mark in zip(v,m)):
            raise ValueError("missing virtual sibling")
        if not np.isfinite([s.za,s.zb,s.redraw_a,s.redraw_b]).all():
            lost["actual_unresolved"]+=1;continue
        if prior[p] is None or -1 in m:
            lost["forecast_unresolved"]+=1;continue
        a=(s.za+s.redraw_a)*.5;b=(s.zb+s.redraw_b)*.5
        va=(v[0]+v[2])*.5;vb=(v[1]+v[3])*.5
        if not (0<=va<=1 and 0<=vb<=1 and np.isfinite(prior[p])):
            raise ValueError("invalid leaf")
        row=[a,b,va,vb,prior[p]]
        all_rows.append(row)
        for label in (style, "early" if s.turn<=4 else "later",
                      "terminal" if 1 in m else "no_terminal",
                      "same" if s.legal[s.a,:9].argmax()==s.legal[s.b,:9].argmax() else "cross"):
            slices[label].append(row)
    if seen!={i for i,k in enumerate(point) if k} or any(
            any(m) for p,m in enumerate(marks) if p not in seen):
        raise ValueError("incomplete nominee tape")
    if sum(row.count(2) for row in marks)!=cost["probe_leaves"]:
        raise ValueError("leaf count changed")
    return dict(games=count, nominated=len(seen), not_reached=count-len(seen),
                lost=dict(lost), modes=dict(cue), overall=aggregate(all_rows),
                slices={k:aggregate(v) for k,v in slices.items()},
                probe_queries=cost["probe_rows"],probe_forwards=cost["probe_forwards"],
                terminal_leaves=sum(m.count(1) for m in marks),network_leaves=cost["probe_leaves"],
                forecast_steps=cost["neural_steps"],total_inference=cost["actual_policy_rows"],
                actual_inference=cost["actual_policy_rows"]-cost["probe_forwards"],
                openings=cost["openings_sha256"])


def collect(dll,out,candidate,opponent,device,plan):
    return run_v9_wave(["dotnet",str(dll)],out/"wave",candidate,device,
              opponent_model=opponent,mode="handoff",split="train",
              seed=plan["seed"],count=plan["starts"],lanes=plan["lanes"],
              workers=plan["workers"],solver_budget=0,max_turn_span=0,
              neural_meter=True,stop_contrast=True,ladder_window=64,ladder_cuts=1,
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
                      seed=plan["seed"],method="neural-public-contrast/1"))
    t=time.monotonic()
    res,_=collect(args.dll,out,candidate,parent,dev,plan)
    result=summarize(res,plan["starts"],plan["seed"])
    save_three_part_records(out/"records",res.samples,res.finished,resumable_replay=True)
    files=["wave/links.jsonl.gz","wave/visible.v9.gz","wave/wave_accounting.json",
           "wave/protocol.json","wave/models.json","records/handoff_meta.npz",
           "runtime_v9.json","locked.json","plan.json"]
    result["source"]={name:sha(out/name) for name in files}
    result["elapsed_s"]=round(time.monotonic()-t,2)
    write(out/"outcome.json",result)
    print({k:v for k,v in result.items() if k not in {"source","slices"}},flush=True)

if __name__=="__main__":main()
