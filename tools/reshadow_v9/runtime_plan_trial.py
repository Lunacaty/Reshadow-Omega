"""Full public plan vs the existing solver and lookahead on new natural starts.

No learner and no human turns. The full candidate may use more computation.
Its single-game whole-turn receipts are separate from batched quote timings.
"""
from pathlib import Path
from collections import Counter
import argparse,gzip,json
import numpy as np
import torch
from .bridge_fit import read,sha,write
from .episode_course import origin,ACTOR,WEIGHTS
from .search_feedback_eval import report
from .train_v9 import _save_json
from .wave_client import run_v9_wave
from . import resource_guard

class NoTrainingRows:
    def observe(self,*args):
        pass

def inspect(result,wave,n,compare):
    proto=read(wave/"protocol.json")
    if not proto["runtime_plan_candidate"] or not proto["runtime_goal_candidate"] or not proto["profiles"]:
        raise ValueError("not the complete public route")
    roster=read(wave/"route_roster.json")
    if len(roster)!=14 or len({x["deck"] for x in roster})!=14 or not all(x["ends"]>0 for x in roster):
        raise ValueError("typed catalogue does not cover the specified roster")
    wanted={(i,j)for i in range(n)for j in ((5,7)if compare else (7,))}
    rows={(q["parent"],q["role"]):q for q in result.cost["runtime_search"]}
    public={}
    if set(rows)!=wanted:raise ValueError("missing roles")
    with gzip.open(wave/"public_lines.jsonl.gz","rt",encoding="utf8")as r:
        for line in r:
            z=json.loads(line);key=z["parent"],z["role"]
            if key not in rows or key in public or z["rows"][0]["b"]["move"]!="Mulligan":
                raise RuntimeError("public route tape missing a natural start")
            public[key]=len(z["rows"])
    if set(public)!=wanted or result.samples:raise ValueError("unsealed audit or leaked training rows")
    stats=Counter();whole=[];quotes=[]
    for (i,k),q in rows.items():
        c=q["campaign"]
        if k==5:
            if c is not None:raise RuntimeError("control had the new controller")
            continue
        if c is None or c["mulligan"]!=1 or c["open"]!=q["calls"]:
            raise RuntimeError("uncosted opening or unreal planner")
        for a in ("mulligan","opening_changes","plan_accepted","renewed","switched","abandoned",
                  "witnesses","executed_suffix","suffix_discarded","verified"):
            stats[a]+=c[a]
        for extra in ("resource_reprices","course_follows"):
            if extra in c:stats[extra]+=c[extra]
        whole.extend(c["turn_ms"])
        for z in q["decisions"]:
            quotes.append(z["batch_ms"])
            for x in z["routes"]:
                if x is not None:stats["offer/"+(x["Axis"] or "opening-curve")]+=1
            if z["chosen_plan"]:
                stats["commit/"+(z["plan"] or "opening-curve")]+=1
            if z["chosen_plan"]and z["pick"]==z["options"][0]:
                stats["same_first_different_policy"]+=1
    return (dict(stats),roster,whole,quotes)

def run(out,dll,net,device,seed,n,lanes,workers,budget,compare,smoke=False,lock=None):
    return run_v9_wave(["dotnet",str(dll)],out,net,device,mode="natural",split="val"if compare else "train",
        seed=seed,count=n,lanes=lanes,workers=workers,solver_budget=budget,max_turn_span=0,k_schedule="1",
        opponent_model=net,record_natural_steps=False,max_action_budget=12288,runtime_compare=compare,
        runtime_look=True,runtime_parallel=True,runtime_probe=smoke,runtime_goal_candidate=True,
        runtime_plan_candidate=True,runtime_book=None if compare else NoTrainingRows(),engine_lock=lock)[0]

def main(out,dll):
    p=read(out/"plan.json")
    if (out.resolve()!=out or p["type"]!="public-campaign/1"or p["engine"]!=sha(dll)or p["source"]!=WEIGHTS or
        p["starts"]!=272 or not torch.cuda.is_available() or (out/"wave").exists()):
        raise ValueError("unsealed plan")
    d=torch.device("cuda:0");resource_guard.configure(out,d)
    m=origin(out.parent,d).eval().requires_grad_(False)
    def progress(a,**kw):
        _save_json(out/"public.json",dict(phase=a,**kw))
        print(a,kw,flush=True)
    progress("solo complete-plan real clocks",starts=3)
    solos=[];solo_ms=[];q_solo=[]
    for a,seed in enumerate(p["solo_seeds"]):
        f=out/f"solo{a+1}"
        r=run(f,dll,m,d,seed,1,8,8,p["solver"],False,True)
        v,_,whole,quotes=inspect(r,f,1,False)
        solo_ms.extend(whole);q_solo.extend(quotes)
        solos.append(dict(seconds=r.elapsed_sec,turns=len(whole),quotes=len(quotes),audit=v))
    quant=lambda z:np.quantile(z,[.5,.95]).tolist()
    timing=dict(games=solos,whole_turn_ms=quant(solo_ms),local_quote_ms=quant(q_solo),turn_n=len(solo_ms),
        scope="one actual game at a time, within local bridge; no website roundtrip")
    write(out/"clock.json",timing)
    progress("paired full public campaign vs 89",starts=p["starts"],real_clock_ms=timing["whole_turn_ms"])
    r=run(out/"wave",dll,m,d,p["seed"],p["starts"],p["lanes"],p["workers"],p["solver"],True,lock=out/"runtime_v9.json")
    result,pairs=report(r,out/"wave",p["starts"],(ACTOR,ACTOR),full=True)
    stats,roster,_,_=inspect(r,out/"wave",p["starts"],True)
    write(out/"pairs.json",pairs)
    metrics=dict(result=result,campaign=stats,roster=roster,clock=timing,seconds=r.elapsed_sec,
        source=ACTOR,engine=r.cost["total_engine_transitions"],
        sha={k:sha(out/k)for k in ("plan.json","runtime_v9.json","clock.json","pairs.json","wave/isolated_arms.json",
             "wave/wave_accounting.json","wave/protocol.json","wave/models.json","wave/route_roster.json",
             "wave/public_lines.jsonl.gz")})
    write(out/"outcome.json",metrics)
    progress("complete",net=result["net"],audit=stats,targets=result["targets_by_deck"])
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--out",type=Path,required=True);p.add_argument("--dll",type=Path,required=True)
    a=p.parse_args();main(a.out,a.dll)
