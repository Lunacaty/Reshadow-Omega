"""Path-shaped, train-only acquisition with a same-origin control.

Both controllers use precisely the same single frozen network, search budget,
public AST and cutoff. Only phase 2 may try a supported preparation before
the short value horizon understands it. Never emit a promoted model or
mistake one weaker trial for a good policy label.
"""
import argparse,collections,json
from pathlib import Path
import torch
from .bridge_fit import read,sha,write,ROSTER
from .episode_course import origin,WEIGHTS,ACTOR
from .search_selfplay import SearchEpisodes
from .runtime_plan_trial import inspect
from .train_v9 import _save_json
from .wave_client import run_v9_wave
from . import resource_guard

def acquire(top,phase,dll,m,device,p,smoke=False):
    top.mkdir()
    kw=dict(opponent_model=m,record_natural_steps=False,k_schedule="1",max_turn_span=0,
        runtime_look=True,runtime_parallel=True,runtime_goal_candidate=True,
        runtime_plan_candidate=True,runtime_curriculum=phase,runtime_probe=smoke,max_action_budget=12288)
    with SearchEpisodes(top) as sink:
        r,_=run_v9_wave(["dotnet",str(dll)],top/"wave",m,device,mode="natural",split="train",
            seed=p["seed"],count=p["starts"],lanes=p["lanes"],workers=p["workers"],solver_budget=p["budget"],
            engine_lock=top/"runtime_v9.json",runtime_book=sink,**kw)
    w=top/"wave"
    q=read(w/"protocol.json");a=read(w/"isolated_arms.json")
    n=p["starts"]
    if (r.samples or r.cost["emitted_roles"]!=[128]*n or a["accepted_parent_prefix"]!=n or
        q["seed_domain"]!=0 or q["split"]!="train"or not q["runtime_corpus"]or
        q["runtime_curriculum"]!=phase or q["roster_sha256"]!=ROSTER or not q["route_training_cells"]):
        raise ValueError("wrong corpus provenance")
    if not smoke and set(read(w/"models.json")["weights"].values())!={ACTOR}:
        raise ValueError("training corridor received another network")
    stat,roster,_,_=inspect(r,w,n,False)
    receipt={x["parent"]:x for x in r.cost["runtime_search"]}
    record=collections.defaultdict(list)
    for j,x in enumerate(sink.index):
        if x[1] not in (7,-7):raise ValueError("nonactor frame")
        record[x[0]].append(j)
    rows={}
    for g in a["rows"]:
        j=g["parent"];z=receipt[j];seq=record[j]
        if g["role"]!=7 or g["matchup"]!="train"or not seq or j in rows:
            raise ValueError("invalid acquisition game")
        edits=[q for q in z["decisions"]if q["practice"]]
        if len(edits)!=z["campaign"]["practice"]or len(edits)>5 or phase==1 and edits:
            raise ValueError("practice budget exceeded/control changed")
        for x in z["decisions"]:
            k=x["menu"]
            if not 0<=k<len(seq):raise ValueError("unbound proposal")
            row=sink.index[seq[k]]
            if row[0]!=j or row[3]!=x["options"][0] or max(x["options"])>=row[5]:
                raise ValueError("proposal attached to different actor menu")
        rows[j]=dict(**g,record=seq,practice=edits,continuations=z["campaign"].get("continuations",[]))
    if len(rows)!=n:raise ValueError("lost a complete corridor")
    write(top/"games.json",[rows[j]for j in range(n)])
    files=("episodes.v9.gz","games.json","runtime_v9.json","wave/protocol.json","wave/isolated_arms.json",
          "wave/wave_accounting.json","wave/models.json","wave/route_roster.json","wave/public_lines.jsonl.gz")
    wash=dict(phase=phase,acquisition_only=True,training_domain=0,tensors=len(sink.index),
              campaign=stat,iter_seconds=r.elapsed_sec,sha={k:sha(top/k)for k in files})
    write(top/"corpus.json",wash)
    return rows,wash,q["route_training_cells"]

def score(x,y,n):
    totals=collections.defaultdict(collections.Counter)
    for j in range(n):
        a,b=x[j],y[j]
        e=("opening_sha256","deck","other","first","matchup")
        if tuple(a[k]for k in e)!=tuple(b[k]for k in e):raise ValueError("practice changed the opening")
        d=totals[a["deck"]];d["starts"]+=1
        if a["score"]is None or b["score"]is None:d["unresolved"]+=1
        else:
            d["control"]+=a["score"];d["practice"]+=b["score"]
            d["better"]+=b["score"]>a["score"];d["worse"]+=b["score"]<a["score"]
        d["override"]+=len(b["practice"])
        d["control_override"]+=len(a["practice"])
        d["whole_policy_steps"]+=len(b["continuations"])
        for k in ("zero_legal","held_zero_two","spent_zero_after_two","zero_cashed_two","from20","regular_window",
                  "replacement","regular_at_replacement","draws","judgment_played","used_original","copied_later","spent_original"):
            for mode,row in (("control",a),("practice",b)):
                if k in (row["mechanism"]or{}):d[f"{k}/{mode}"]+=row["mechanism"][k]
    return {str(k):dict(v)for k,v in totals.items()}

def main(out,dll,smoke=False):
    p=read(out/"plan.json")
    if out.resolve()!=out or p["type"] not in ("paired-plan-course/1","material-acquisition/1","conditional-cover/1")or p["engine"]!=sha(dll)or p["source"]!=WEIGHTS:
        raise ValueError("unlocked discovery plan")
    if smoke:
        from .tests.test_v9_runtime_look import ProbeWdl
        device=torch.device("cpu");torch.set_num_threads(1);m=ProbeWdl()
        if p["starts"]!=4:raise ValueError("too many engineering starts")
    else:
        if p["starts"]!={"material-acquisition/1":52,"conditional-cover/1":44}.get(p["type"],64)or not torch.cuda.is_available():
            raise ValueError("unexpected planned game count")
        device=torch.device("cuda:0");resource_guard.configure(out,device)
        m=origin(out.parent,device).eval().requires_grad_(False)
    def progress(a,**k):_save_json(out/"public.json",dict(phase=a,**k));print(a,k,flush=True)
    A,B={"material-acquisition/1":(3,4),"conditional-cover/1":(4,5)}.get(p["type"],(1,2))
    progress("matched train origins: control",starts=p["starts"],protocol=A)
    a,ctrl,cells=acquire(out/"priced",A,dll,m,device,p,smoke)
    progress("same train origins: candidate",starts=p["starts"],protocol=B)
    b,trt,lst=acquire(out/"practice",B,dll,m,device,p,smoke)
    if cells!=lst:raise ValueError("different public study grid")
    tab=score(a,b,p["starts"])
    summary=dict(starts=p["starts"],control=ctrl,practice=trt,by_deck=tab,
        opponent_decks=sorted({r["other"]for r in a.values()}),cell_count=len(cells),
        plan_sha=sha(out/"plan.json"),actor=ACTOR,acquisition_only=True)
    write(out/"outcome.json",summary)
    progress("typed training acquisition sealed",starts=p["starts"],decks=len(tab),
             edits=sum(v["override"]for v in tab.values()),targets={k:v for k,v in tab.items()if k in ("4","8","13")})

if __name__=="__main__":
    a=argparse.ArgumentParser()
    a.add_argument("--out",type=Path,required=True);a.add_argument("--dll",type=Path,required=True)
    a.add_argument("--smoke",action="store_true")
    q=a.parse_args();main(q.out,q.dll,q.smoke)
