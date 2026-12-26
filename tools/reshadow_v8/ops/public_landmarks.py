"""Prequential public menu sampling, without privileging either side or a card.
A shift towards later menus or richer decisions is assigned BEFORE the deal.
Only real TRAIN actions up to the decision are replayed; no old outcomes.
"""
import argparse, gzip, json, random
from pathlib import Path
from itertools import groupby
from concurrent.futures import ProcessPoolExecutor
from wave import save,sha
from opportunity_index import visible_key,public_relation

def source(job):
    src,anchor,graph,seed=job
    arena=src/"arena"
    meta=json.loads((src/"protocol.json").read_text())
    d=json.loads((arena/"design.json").read_text())
    b=meta["branches"]
    if (meta["split"]!="train" or meta.get("reference",meta.get("teacher"))!=anchor
        or d["mode"]!="frontier" or d["revisit"] or d["offset"] or d["train_cells"]!=272 or
        d["siblings"]!=b or d["count"]!=meta["roots"] or d["seed"]!=meta["seed"] or
        meta["bank"]!=d["rules"] or not d["reserve"]):raise ValueError("unexpected enrollment: "+str(src))
    def key(t):return t["game"] if "game" in t else t["stamp"]["i"]*b+t["stamp"]["lseat"]
    p=arena/"private_steps.jsonl.gz"
    records={};visited=set()
    with gzip.open(p,"rt") as f:
        for gid,game in groupby(map(json.loads,f),key):
            i,arm=divmod(gid,b)
            rng=random.Random((seed<<48)+(meta["seed"]<<21)+i)
            if arm!=rng.randrange(b):continue
            if i in visited:raise ValueError("non-contiguous game")
            visited.add(i)
            age=rng.choice((0,1,2,3,4,5,6))
            required=3 if rng.random()<.2 else 2
            history=[]
            for row in game:
                x=row.get("stamp",row)
                if "stamp" in row and x["turn"]>=age:
                    options=set(x.get("forecast") or ())
                    if len(options)>=required:
                        groups=[len(graph.get(key,set())&options) for _,key,_ in x["hand"]]
                        k=max(groups,default=0)
                        if k>=required:
                            records[i]=dict(seed=meta["seed"],opening=i,seat=x["seat"],step=x["step"],
                               kind=min(3,k),src=src.name,arm=arm,prefix=history,visible=visible_key(x),
                               alternatives=k,assigned_min_turn=age,assigned_min_menu=required)
                            break
                history.append([x["seat"],x["turn"],x["legal"],x["picked"]])
    if len(visited)!=meta["roots"]:raise ValueError("missing opening")
    r=[records[k] for k in sorted(records)]
    return r,dict(src=src.name,seed=meta["seed"],count=len(visited),eligible=len(r),
        two=sum(x["kind"]==2 for x in r),three=sum(x["kind"]==3 for x in r),
        rules=d["rules"],roster=d["roster"],steps=sha(p),engine=meta["engine"])

def index(c):
    anchor=sha(c.init)
    c.out.mkdir()
    graph=public_relation([c.graph],anchor)
    if not graph:raise ValueError("empty public relation")
    rows=[];receipts=[]
    with ProcessPoolExecutor(max_workers=5) as pool:
        for r,info in pool.map(source,[(p,anchor,graph,c.seed) for p in c.sources]):
            receipts.append(info);rows+=r
            print("MENUS",info["src"],info["count"],info["two"],info["three"],flush=True)
            save(c.job/"public.json",dict(phase="collect",roots=len(receipts),requested=len(c.sources),steps=len(rows)))
    if (len({x["seed"] for x in receipts})!=len(receipts) or len({x["rules"] for x in receipts})!=1
        or len({x["roster"] for x in receipts})!=1 or not rows):raise ValueError("mixed or empty training bank")
    p=c.out/"prefixes.json.gz"
    with gzip.open(p,"wt") as f:json.dump(rows,f,separators=(",",":"))
    save(c.out/"manifest.json",dict(schema="public-transaction-prefix-v1",actor=anchor,training_only=True,
         source=sha(__file__),same_source=True,cohorts=receipts,count=len(rows),sha=sha(p),
         sampling="one branch chosen ex ante, either seat, randomized minimum turn and minimum menu",
         seed=c.seed,support_log=sha(c.graph/"arena/private_steps.jsonl.gz")))
    save(c.job/"public.json",dict(phase="done",roots=len(receipts),requested=len(c.sources),steps=len(rows)))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","init","graph"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--seed",type=int,required=True)
    p.add_argument("--sources",nargs="+",type=Path,required=True)
    index(p.parse_args())

