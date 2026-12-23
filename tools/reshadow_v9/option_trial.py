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


def report(res,count,*,forecast_steps=0):
    c=res.cost
    events=c["asset_rows"]
    if (len(events)!=count or c["complete_prefix"]!=count or c["fork_fallbacks"]
            or c["scheduled_transitions"] or c["uniform_transitions"] or c["cross_turn_attempts"]
            or c["proposal_transitions"]!=forecast_steps or not c["menu_coverage"]["menus"]):
        raise ValueError("menu contrast protocol mismatch")
    f={(r["parent_id"],r["arm_role"]):r["score"]for r in res.finished}
    if len(f)!=len(res.finished):raise ValueError("duplicate score")
    panels={}
    seen=set()
    rows=[]
    def number(x):return float(x)if math.isfinite(x)else None
    for s in res.samples:
        p=s.parent_id;r=events[p]
        if (not r or p in seen or not s.training_eligible or not s.is_handoff or s.arm_role!=0
                or s.baseline_role!=2 or s.proposal_role!=1 or s.k!=r["k"] or s.turn!=r["turn"]
                or s.visible_row<0 or s.a!=r["proposal"]["move"] or s.b!=r["control"]["move"]):
            raise ValueError("bad proposal mapping")
        seen.add(p)
        twin=c["redraw_source"][p]==2
        third=r["runner"]["move"]
        if (third==s.a)!=r["alias"]or third==s.b or third<0 or third>=len(s.legal):
            raise ValueError("ambiguous runner")
        primary=[s.zb,s.za,s.za if r["alias"]else f[p,12]]
        alt=[s.redraw_b,s.redraw_a,s.redraw_a if r["alias"]else f[p,13]] if twin else [math.nan]*3
        rows.append([p,s.visible_row,s.k,s.turn,s.b,s.a,third,*map(number,primary),*map(number,alt)])
        origin,dest=r["control"]["family"],r["proposal"]["family"]
        entry=["total","alias" if r["alias"]else "distinct",
               "early" if s.turn<=4 else "middle" if s.turn<=6 else "late",
               "from_"+origin,"to_"+dest,"gain_"+r["proposal"]["gains"][0],
               "cost_"+r["proposal"]["costs"][0]]
        for title in entry:
            v=panels.setdefault(title,Counter())
            v["offers"]+=1
            if not all(map(math.isfinite,primary)):v["unknown"]+=1;continue
            b,a,u=primary
            v["resolved"]+=1
            for name,z in zip(("base","proposal","runner"),primary):v[name]+=float(z)
            if not all(map(math.isfinite,alt)):v["missing_other"]+=1;continue
            v["both"]+=1
            j,i,h=alt
            for name,z in zip(("base_other","proposal_other","runner_other"),alt):v[name]+=float(z)
            for key,d,k in (("proposal",a-b,i-j),("runner",u-b,h-j),("contrast",a-u,i-h)):
                v[key+"_avg"]+=float((d+k)/2)
                v[key+"_flip"]+=int(d*k<0)
                v[key+"_both_good"]+=int(d>0 and k>0)
                v[key+"_both_bad"]+=int(d<0 and k<0)
                v[key+"_only_one"]+=int((d!=0)!=(k!=0))
                v[key+"_weak_rescue"]+=int(d+k>0 and d*k==0)
            v["unique"]+=int(a>b and a>u and i>j and i>h)
    if not seen or seen!={p for p,r in enumerate(events)if r}:
        raise ValueError("unresolved root")
    q=c["ladder_summary"]
    if not q["paired_steps"]==len(seen)or (panels["total"]["unknown"]==0 and
        q["net_points_on_resolved_chains"]!=panels["total"]["proposal"]-panels["total"]["base"]):
        raise ValueError("ladder counters")
    return dict(groups={k:dict(v)for k,v in panels.items()},parents=count,missed=count-len(seen),
                conditional=q["conditional"],coverage=c["menu_coverage"]),sorted(rows)


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--out",type=Path,required=True);ap.add_argument("--dll",type=Path,required=True)
    args=ap.parse_args();d=args.out.resolve();pl=read(d/"plan.json")
    if (d!=args.out or sha(args.dll)!=pl["engine"] or pl["intervention"]!="menu-choice/1"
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
    print("menu contrast",pl["starts"],flush=True)
    r,_=run_v9_wave(["dotnet",str(args.dll)],d/"wave",net,dev,opponent_model=opp,
        mode="handoff",split="train",seed=pl["seed"],count=pl["starts"],lanes=pl["lanes"],workers=pl["workers"],
        solver_budget=0,max_turn_span=0,k_schedule="1",version_tag=g,asset_choice=True,menu_choice=True,
        ladder_window=64,ladder_cuts=1,conditional_redraw=True,max_action_budget=12288,
        record_natural_steps=False,amp_bf16=False,engine_lock=d/"runtime_v9.json")
    proto=read(d/"wave/protocol.json")
    if proto["roster_sha256"]!=ROSTER or not proto["asset_choice"]or not proto["menu_choice"] or proto["seed_domain"]!=0:
        raise ValueError("wrong split")
    q,rows=report(r,pl["starts"])
    write(d/"choices.json",dict(columns="parent,row,k,turn,base,proposal,runner,zb,za,zr,bb,ba,br",
        aliases="runner shares proposal when same choice; role 12/13 distinct first/other",
        visible="predecision decision rows only",rows=rows))
    q.update(network=r.cost["actual_policy_rows"],engine=r.cost["total_engine_transitions"],
          seconds=r.elapsed_sec,receipt={k:sha(d/k)for k in ["plan.json","runtime_v9.json",
          "wave/protocol.json","wave/wave_accounting.json","wave/models.json","wave/asset_rows.json",
          "wave/isolated_arms.json","wave/visible.v9.gz","wave/links.jsonl.gz","choices.json"]})
    print("tallies",q["groups"]["total"],flush=True)
    write(d/"outcome.json",q)
    _save_json(d/"public.json",dict(phase="done",parents=pl["starts"],generation=g))


if __name__=="__main__":main()
