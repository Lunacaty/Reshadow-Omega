"""Does a live AST-derived alternative earn its slot in the SAME search?
Both sides use identical frozen weights, solver, opponents, seeds and budget.
Retain visible actor timelines for exact later analysis, never a learner.
"""
from pathlib import Path
from collections import Counter
import argparse,gzip,json,torch
from .bridge_fit import read,sha,write
from .episode_course import origin,ACTOR,WEIGHTS
from .search_feedback_eval import report
from .train_v9 import _save_json
from .wave_client import run_v9_wave
from . import resource_guard

def evidence(r,out,n):
    p=read(out/"protocol.json")
    if not p["runtime_goal_candidate"] or not p["profiles"] or p["runtime_corpus"]:
        raise ValueError("wrong typed search study")
    log={(x["parent"],x["role"]):x for x in r.cost["runtime_search"]}
    if len(log)!=2*n:raise ValueError("missing shortlisted controller")
    stats=Counter();seen=set()
    with gzip.open(out/"public_lines.jsonl.gz","rt",encoding="utf8")as f:
        for line in f:
            z=json.loads(line);key=z["parent"],z["role"]
            if key not in log or key in seen or z["rows"][0]["b"]["move"]!="Mulligan":
                raise ValueError("missing real actor timeline")
            seen.add(key)
    if seen!=set(log):raise ValueError("incomplete observed paths")
    for (i,role),t in log.items():
        if role==5 and (t["nominated"]or t["typed_chosen"]):
            raise ValueError("extra candidate in incumbent")
        valid=[x for x in t["decisions"]if x["typed"]>=0]
        picked=[x for x in valid if x["typed"]==x["pick"]]
        if len(valid)!=t["nominated"]or len(picked)!=t["typed_chosen"]or any(
           len(x["options"])!=3 or x["options"][-1]!=x["typed"] or not x.get("basis")for x in valid):
            raise ValueError("changed work or corrupt nomination")
        stats["actual_nominations"]+=len(valid);stats["selected_nominations"]+=len(picked)
        stats["games_with_nomination"]+=bool(valid)
        stats["games_with_selected"]+=bool(picked)
        for x in valid:stats["nominated/"+x["basis"]]+=1
        for x in picked:stats["used/"+x["basis"]]+=1
    return dict(stats)

def main(out,dll):
    z=read(out/"plan.json")
    if (out.resolve()!=out or z["engine"]!=sha(dll)or z["source"]!=WEIGHTS or z["type"]!="one-typed-slot/1"
        or z["starts"]!=392 or not torch.cuda.is_available()or (out/"wave").exists()):
        raise ValueError("unsealed goal proposal comparison")
    d=torch.device("cuda:0");resource_guard.configure(out,d)
    m=origin(out.parent,d).eval().requires_grad_(False)
    def state(a,**k):_save_json(out/"public.json",dict(phase=a,**k));print(a,k,flush=True)
    state("same public search, one typed shortlist slot",starts=z["starts"])
    r,_=run_v9_wave(["dotnet",str(dll)],out/"wave",m,d,mode="natural",split="val",seed=z["seed"],
        count=z["starts"],lanes=z["lanes"],workers=z["workers"],solver_budget=z["budget"],max_turn_span=0,
        k_schedule="1",opponent_model=m,record_natural_steps=False,max_action_budget=12288,
        runtime_look=True,runtime_parallel=True,runtime_compare=True,runtime_goal_candidate=True,
        engine_lock=out/"runtime_v9.json")
    summary,pairs=report(r,out/"wave",z["starts"],(ACTOR,ACTOR))
    stats=evidence(r,out/"wave",z["starts"])
    write(out/"pairs.json",pairs)
    item=dict(result=summary,nomination=stats,seconds=r.elapsed_sec,source=ACTOR,
        sha={k:sha(out/k)for k in ("plan.json","runtime_v9.json","pairs.json","wave/isolated_arms.json",
                         "wave/wave_accounting.json","wave/protocol.json","wave/models.json","wave/public_lines.jsonl.gz")})
    write(out/"outcome.json",item)
    state("done",net=summary["net"],stats=stats,targets=summary["targets_by_deck"])
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--out",type=Path,required=True);p.add_argument("--dll",type=Path,required=True)
    z=p.parse_args();main(z.out,z.dll)
