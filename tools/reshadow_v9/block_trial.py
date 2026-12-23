"""Engine-only train-domain 2x2: postpone product yes/no x late proof yes/no.

Evidence, never a direct policy target. All unassisted decisions are frozen
pi; no replays from people and no knowledge of specific decks or cards.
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
    rows=cost["option_rows"]
    if (len(rows)!=count or cost["complete_prefix"]!=count or
        any(cost[k] for k in ("fork_fallbacks","cross_turn_attempts","scheduled_transitions",
                              "uniform_transitions","deferred_tactics"))):
        raise ValueError("partial or incompatible option trial")
    vs=[{}for _ in rows]
    for x in finished:
        p=x["parent_id"];r=x["arm_role"];z=x["score"]
        if not 0<=p<count or r in vs[p]:raise ValueError("duplicate result")
        if z is not None and math.isfinite(z):
            if z not in (0.,.5,1.):raise ValueError("invalid score")
        else:z=None
        vs[p][r]=z
    summary=Counter(); totals=Counter()
    for arm,b in zip(vs,rows,strict=True):
        m=b["order"];q=b["both"]
        summary["matched"]+=int(m["chosen"]>0)
        summary["orders"]+=int(b["raw"])
        summary["bound"]+=int(m["bound_product"])
        summary["checks"]+=int(m["tried"])
        summary["offered"]+=int(m["hold_menus"]>0)
        req={5}
        if b["raw"]:req.add(6)
        if q["held"]:req.update((7,8,9))
        if set(arm)!=req or b["raw"]!=bool(m["changed"]) or m["hold_changes"]!=q["held"]:
            raise ValueError("unmatched option")
        if not q["held"]:
            if b["hold"] is not None or b["cash"] is not None or q["due"] or q["attempts"]:
                raise ValueError("unexpected branch")
            continue
        h,c=b["hold"],b["cash"]
        if (not m["bound_product"] or m["at"]+2!=q["due"] or not m["at"]<=m["first_hold"]<q["due"]
            or q["due"]!=h["due"] or q["due"]!=c["due"] or c["held"] or h["attempts"] or not h["held"]):
            raise ValueError("unmatched release schedule")
        summary["split"]+=1
        summary["long"]+=int(q["held"]>8)
        for label,r in (("both",q),("cash",c),("wait",h)):
            for k in ("reached","present","attempts","offered","changed"):
                summary[label+"_"+k]+=r[k]
        # Same conditioning until the first late proposal in each companion.
        # A policy difference before that time cannot be attributed to proof.
        if q["held"]!=h["held"] or q["reached"]!=h["reached"] or q["present"]!=h["present"]:
            summary["pre_release_mismatch"]+=1
            continue
        if any(arm[i] is None for i in (5,7,8,9)):summary["unknown"]+=1;continue
        summary["complete"]+=1
        y,no,hold,cash=arm[5],arm[7],arm[8],arm[9]
        for name,delta in (("hold",hold-no),("hold_after_solver",y-cash),("solver",cash-no),
                           ("solver_after_hold",y-hold),("both",y-no),("interaction",y-cash-hold+no)):
            totals[name]+=delta
            totals[name+"_better"]+=int(delta>0)
            totals[name+"_worse"]+=int(delta<0)
        if (not c["changed"] and cash!=no) or (not q["changed"] and y!=hold):
            summary["unexplained_flip"]+=1
    return dict(counts=dict(summary),differences=dict(totals))


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--out",type=Path,required=True);ap.add_argument("--dll",type=Path,required=True)
    args=ap.parse_args();d=args.out.resolve();pl=read(d/"plan.json")
    if (d!=args.out or sha(args.dll)!=pl["engine"] or pl["intervention"]!="resource-block/1"
            or pl["starts"]%272 or (d/"wave").exists()):raise ValueError("unbound trial")
    p=d.parent/pl["campaign"]/"group_C/gen_001/v9_C_g001.pt"
    if p.resolve()!=p or p.parents[3]!=d.parent or sha(p)!=pl["weights"]:
        raise ValueError("wrong starting network")
    dev=torch.device("cuda:0");resource_guard.configure(d,dev)
    net,_=load_checkpoint(p,dev);net.eval().requires_grad_(False)
    opp=actor(d.parent,dev)
    if weights_sha256(net)!=pl["actor"]:raise ValueError("wrong owner")
    write(d/"public.json",dict(phase="option_contrasts",parents=pl["starts"],generation=1))
    print("option contrasts",pl["starts"],flush=True)
    r,_=run_v9_wave(["dotnet",str(args.dll)],d/"wave",net,dev,opponent_model=opp,
        mode="natural",split="train",seed=pl["seed"],count=pl["starts"],lanes=pl["lanes"],workers=pl["workers"],
        solver_budget=pl["budget"],max_turn_span=0,resource_block=True,k_schedule="1",
        version_tag=1,max_action_budget=12288,record_natural_steps=False,amp_bf16=False,
        engine_lock=d/"runtime_v9.json")
    proto=read(d/"wave/protocol.json")
    if r.samples or proto["roster_sha256"]!=ROSTER or not proto["resource_block"]:
        raise ValueError("not a pure option experiment")
    q=report(r.cost,r.finished,pl["starts"])
    q.update(network=r.cost["actual_policy_rows"],engine=r.cost["total_engine_transitions"],
             proposals=r.cost["proposal_transitions"],seconds=r.elapsed_sec,
             receipt={k:sha(d/k)for k in ["plan.json","runtime_v9.json","wave/protocol.json",
                "wave/wave_accounting.json","wave/models.json","wave/isolated_arms.json"]})
    print({k:v for k,v in q.items()if k!="receipt"},flush=True)
    write(d/"outcome.json",q)
    _save_json(d/"public.json",dict(phase="done",parents=pl["starts"],generation=1))
if __name__=="__main__":main()
