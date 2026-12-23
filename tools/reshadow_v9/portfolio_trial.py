"""New, matched training-domain resource portfolios. No player-supplied games.
Effects are measured by the untouched isolated tracker, not queried for moves.
Neither game outcomes nor mechanism observations are training inputs here.
"""
from collections import Counter
from pathlib import Path
import gzip,json,argparse,time,torch
from .episode_course import origin,ACTOR,WEIGHTS
from . import resource_guard
from .wave_client import run_v9_wave
from .bridge_fit import read,write,sha,ROSTER
from .train_v9 import _save_json
from .guard_report import visible_prefix
ROLES=(5,7,8,9)

class Portfolio:
    guard=True
    portfolio=True
    def __init__(self,probe=False,assembly=False):
        self.assembly=assembly
        self.probe_only=probe
        self.received=Counter()
    def observe(self,p,t,raw,role,pick,arrays):
        r=abs(role)
        if r not in ROLES or pick==raw or not 0<=pick<len(arrays[6]):raise ValueError("bad routed correction")
        self.received[p,r]+=1

def analyze(d,rec,r,*,probe=False):
    w=d/"wave";proto=read(w/"protocol.json")
    n=r.cost["complete_prefix"];cells=proto["mechanism_cells"]
    if not (proto["full_program"]and proto["guarded_sources"]and proto["resource_portfolio"]and
            proto["split"]=="train"and proto["seed_domain"]==0 and proto["roster_sha256"]==ROSTER and
            proto["count"]==n and (probe or n%cells==0)and not r.samples and
            not r.cost["fork_fallbacks"] and not r.cost["scheduled_transitions"] and not r.cost["uniform_transitions"]):
        raise ValueError("not a closed portfolio wave")
    def pack(a):
        v={(z["parent"],z["role"]):z for z in a}
        if len(v)!=len(a)or v.keys()!={(p,a)for p in range(n)for a in ROLES}:raise ValueError("missing arm")
        return v
    if bool(proto.get('resource_assembly',False))!=rec.assembly:raise ValueError('assembly receipt')
    plant={a:Counter()for a in ROLES}
    accounts=pack(r.cost["axis_rows"])
    isolated=pack(read(w/"isolated_arms.json")["rows"])
    outcomes=pack([dict(parent=x["parent_id"],role=x["arm_role"],score=x["score"]if x["score"]in(0,.5,1)else None)
                   for x in r.finished])
    with gzip.open(w/"public_lines.jsonl.gz","rt",encoding="utf8")as f:
        tape=pack([json.loads(b)for b in f])
    activity={i:Counter()for i in ROLES}
    changes={i:Counter()for i in ROLES}
    opened=set();cells_order=[];firsts=[]
    for p in range(n):
        q={ (isolated[p,a]["opening_sha256"],isolated[p,a]["deck"],isolated[p,a]["other"],isolated[p,a]["first"]) for a in ROLES}
        if len(q)!=1:raise ValueError("unpaired")
        h,*idx=q.pop()
        if h in opened:raise ValueError("overlap")
        opened.add(h)
        if p<cells:cells_order.append(tuple(idx))
        if cells_order[p%cells]!=tuple(idx):raise ValueError("schedule moved")
        for a in ROLES:
            v=accounts[p,a];z=v["portfolio"]
            b=[x["b"]for x in tape[p,a]["rows"]]
            if not (v["solver"] and v["pressure"] and v["axis"]and v["gate"]is None and
                z["copy"]==(rec.assembly or a in (7,9))and z["reserve"]==(not rec.assembly and a in (8,9))and b[0]["move"]=="Mulligan"and
                v["asked"]+v["forced"]==len(b) and v["subsets"]==v["eligible"]>0 and
                z["verified"]==z["next"]+z["ready"]+z["upgrades"]<=z["proposed"] and
                v["edits"]==rec.received[p,a]==sum(e["pick"]!=e["raw"]for e in b)and
                [(c["turn"],c["selected"],"portfolio-"+c["why"])for c in z["changes"]]==
                [(x["turn"],x["pick"],x["why"])for x in b if x["why"].startswith("portfolio-")]):
                raise ValueError(f"unmatched resource ledger {p}/{a}")
            for k in ("proposed","verified","ready","next","upgrades","selected","abort"):
                activity[a][k]+=z[k]
            changes[a].update(c["why"]for c in z["changes"])
            if rec.assembly:
                line=z["assembly"]
                if line["recipes"]<1 or line["producers"]<1 or line["lean"]!=(a in (7,9))or line["staged"]!=(a in (8,9)):
                    raise ValueError("no usable template")
                plant[a].update(dict(two=int(line["two"]>0),full=int(line["all"]>0),hand=int(line["holding"]>0),
                            finish=int(line["final"]>0),spare=int(line["subset"]>0),release=int(line["cancel"]>0)))
                if a==5 and line["issued"]:raise ValueError("assembly control changed")
            if a==5:
                if not rec.assembly and (z["changes"] or z["proposed"]):raise ValueError("control moved")
                ref=b;continue
            for i,(x,y)in enumerate(zip(ref,b)):
                if x["pick"]!=y["pick"]:
                    if not y["why"].startswith("portfolio-")or visible_prefix(ref[:i+1])!=visible_prefix(b[:i+1]):
                        raise ValueError(f"outside intervention {p}/{a}/{i}")
                    firsts.append((p,a,i,y["turn"],y["why"]))
                    break
            else:
                if len(ref)!=len(b)or outcomes[p,a]["score"]!=outcomes[p,5]["score"]:
                    raise ValueError("diverged without correction")
    if len(set(cells_order))!=len(cells_order):raise ValueError("cell duplicate")
    def diff(x,y):
        z=[(outcomes[p,x]["score"],outcomes[p,y]["score"])for p in range(n)]
        keep=[(a,b)for a,b in z if None not in (a,b)]
        return dict(resolved=len(keep),before=sum(a for a,b in keep),after=sum(b for a,b in keep),
                      gained=sum(a<b for a,b in keep),lost=sum(a>b for a,b in keep),net=sum(b-a for a,b in keep))
    summary={f"{x}-{y}":diff(x,y)for x,y in ((5,7),(5,8),(5,9),(7,9),(8,9))}
    return dict(starts=n,cells=cells,actor=ACTOR,active=activity,overrides=changes,comparisons=summary,assembly=plant,
                starts_with_changes={a:sum(t[1]==a for t in firsts)for a in ROLES},
                engine=r.cost["total_engine_transitions"],seconds=r.elapsed_sec),firsts

def run(out,dll):
    p=read(out/"plan.json")
    if out.resolve()!=out or sha(dll)!=p["engine"] or p["source"]!=WEIGHTS or p["intervention"]not in ("portfolio/1","assembly/1"):
        raise ValueError("wrong portfolio manifest")
    dev=torch.device("cuda:0");resource_guard.configure(out,dev)
    actor=origin(out.parent,dev).eval().requires_grad_(False)
    rec=Portfolio(assembly=p["intervention"]=="assembly/1")
    write(out/"public.json",dict(phase="matched",starts=p["starts"],arms=4))
    print("resource portfolio",p,flush=True)
    r,_=run_v9_wave(["dotnet",str(dll)],out/"wave",actor,dev,opponent_model=actor,
        mode="natural",split="train",seed=p["seed"],count=p["starts"],lanes=p["lanes"],workers=p["workers"],
        solver_budget=p["budget"],max_turn_span=0,record_natural_steps=False,playbook_sink=rec,
        k_schedule="1",amp_bf16=False,max_action_budget=12288,engine_lock=out/"runtime_v9.json")
    if set(read(out/"wave/models.json")["weights"].values())!={ACTOR}:raise ValueError("foreign weights")
    data,firsts=analyze(out,rec,r)
    write(out/"forks.json",firsts)
    data["sha"]={f:sha(out/f)for f in ("plan.json","forks.json","wave/models.json","wave/protocol.json",
            "wave/isolated_arms.json","wave/wave_accounting.json","wave/profiles.json","wave/public_lines.jsonl.gz")}
    write(out/"outcome.json",data)
    _save_json(out/"public.json",dict(phase="done",starts=data["starts"],net=data["comparisons"]["5-9"]["net"]))
    print(data["comparisons"],flush=True)

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--out",type=Path,required=True);ap.add_argument("--dll",type=Path,required=True)
    args=ap.parse_args();run(args.out,args.dll)
