"""Causal replay of all five observed zero-resource forks from collection 96.

The original training outcomes are only a read-only comparator. The engine
reconstructs each pure engine prefix, checks the recorded actor's opening,
legal menu, hand/costs and both public HP, then tries the novel continuation.
No validation or human trajectory is loaded. No model is updated.
"""
import argparse,gzip,json
from pathlib import Path
import torch
from .bridge_fit import read,sha,write,ROSTER
from .episode_course import origin,WEIGHTS,ACTOR
from .train_v9 import _save_json
from .search_selfplay import SearchEpisodes
from .wave_client import run_v9_wave
from . import resource_guard

def anchors(source):
    original=read(source/"outcome.json")
    if not original["acquisition_only"]or original["actor"]!=ACTOR or original["starts"]!=64:
        raise ValueError("wrong reference acquisition")
    p=source/"practice";s=original["practice"]["sha"]
    for k in ("games.json","wave/public_lines.jsonl.gz","wave/protocol.json"):
        if sha(p/k)!=s[k]:raise ValueError("unsealed visible reference")
    g={z["parent"]:z for z in read(p/"games.json")}
    k={i for i,z in g.items()if z["deck"]==8 and z["mechanism"]["zero_legal"]}
    if len(k)!=5:raise ValueError("the predeclared target cohort is not complete")
    with gzip.open(p/"wave/public_lines.jsonl.gz","rt",encoding="utf8")as f:
        tape={z["parent"]:z["rows"]for z in map(json.loads,f)if z["parent"]in k}
    a=[]
    for i in sorted(k):
        ordinal=-1
        for r in tape[i]:
            b=r["b"]
            ordinal+=b["legal"]>1
            h=[b["hand"][j:j+3]for j in range(0,len(b["hand"]),3)]
            if b["move"]!="PlayCard"or b["card"]==10113140 or not any(
                u==b["src"]and c==b["card"]and p==0 for u,c,p in h):
                continue
            if b["why"]!="actor"or b["raw"]!=b["pick"]or b["legal"]<2:
                raise ValueError("the actual consumption was not a plain reproducible actor choice")
            a.append(dict(Origin=i,Ordinal=ordinal,Turn=b["turn"],Menu=b["legal"],Pick=b["pick"],Card=b["card"],
                 Pp=b["pp"],Hp=b["hp"],Foe=b["foe"],Opening=g[i]["opening_sha256"],Stock=sorted((c,p)for _,c,p in h)))
            break
    if {z["Origin"]for z in a}!=k:raise ValueError("lost recorded opportunity")
    return a,[g[x["Origin"]]for x in a]

def main(out,dll):
    plan=read(out/"plan.json")
    if (out.resolve()!=out or plan["type"]!="natural-causal-cover/1"or plan["source"]!=WEIGHTS or
        plan["engine"]!=sha(dll)or plan["anchor_sha"]!=sha(out/"anchors.json")or not torch.cuda.is_available()):
        raise ValueError("unsealed focus plan")
    y=read(out/"anchors.json");reference=read(out/"reference.json")
    if len(y)!=5 or len(reference)!=5 or sha(out/"reference.json")!=plan["reference_sha"]:
        raise ValueError("invalid precommitted origin set")
    dev=torch.device("cuda:0");resource_guard.configure(out,dev)
    m=origin(out.parent,dev).eval().requires_grad_(False)
    def status(phase,**k):_save_json(out/"public.json",dict(phase=phase,**k));print(phase,k,flush=True)
    status("five already-observed natural target decisions: causal continuations only",starts=5)
    p=out/"wave"
    with SearchEpisodes(out) as book:
        r,_=run_v9_wave(["dotnet",str(dll)],p,m,dev,mode="natural",split="train",seed=493911707,count=5,
            lanes=16,workers=8,solver_budget=84,max_turn_span=0,k_schedule="1",max_action_budget=12288,
            opponent_model=m,record_natural_steps=False,runtime_look=True,runtime_parallel=True,
            runtime_goal_candidate=True,runtime_plan_candidate=True,runtime_curriculum=6,
            runtime_focus_anchors=out/"anchors.json",runtime_book=book,engine_lock=out/"runtime_v9.json")
    if r.samples:raise ValueError("uncontrolled labels")
    proto=read(p/"protocol.json")
    w=read(p/"isolated_arms.json")
    if (proto["roster_sha256"]!=ROSTER or proto["seed_domain"]!=0 or proto["runtime_curriculum"]!=6 or
        proto["focused_origins"]!=[a["Origin"]for a in y]or w["accepted_parent_prefix"]!=5 or
        r.cost["emitted_roles"]!=[128]*5 or set(read(p/"models.json")["weights"].values())!={ACTOR}):
        raise ValueError("different causal acquisition domain")
    rec={z["parent"]:z for z in r.cost["runtime_search"]}
    pairs=[]
    for after in sorted(w["rows"],key=lambda a:a["parent"]):
        j=after["parent"];before=reference[j];f=rec[j]["focus"]
        if (not f or not f["started"]or f["origin"]!=y[j]["Origin"]or
            any(before[k]!=after[k]for k in ("opening_sha256","deck","other","first","matchup"))):
            raise ValueError("different natural prefix")
        pairs.append(dict(origin=f["origin"],baseline=before["score"],candidate=after["score"],
                         outcome=after["mechanism"],focus=f,base_mechanism=before["mechanism"]))
    if len(pairs)!=5:raise ValueError("lost treatment games")
    hashfiles=("anchors.json","reference.json","episodes.v9.gz","runtime_v9.json","wave/protocol.json",
        "wave/isolated_arms.json","wave/wave_accounting.json","wave/public_lines.jsonl.gz","wave/models.json")
    z=dict(pairs=pairs,edited=sum(p["focus"]["edits"]>0 for p in pairs),labels=False,
           engine_seconds=r.elapsed_sec,sha={k:sha(out/k)for k in hashfiles})
    write(out/"outcome.json",z)
    status("causal branches sealed",edited=z["edited"],results=[(x["origin"],x["baseline"],x["candidate"])for x in pairs])

if __name__=="__main__":
    a=argparse.ArgumentParser()
    a.add_argument("--out",type=Path,required=True)
    a.add_argument("--dll",type=Path)
    a.add_argument("--prepare",type=Path)
    q=a.parse_args()
    if q.prepare:
        y,g=anchors(q.prepare)
        q.out.mkdir(parents=True)
        write(q.out/"anchors.json",y)
        write(q.out/"reference.json",g)
    else:main(q.out,q.dll)
