"""Empirical inventory prerequisites, learned from natural training games.

Witness a PUBLIC object's current play opportunity, then follow the same
physical object and definition. Distinguish spending now, delayed exercise,
and expiry. Only the AFTER-THE-FACT label sees future use or terminal score.
Never put physical identifiers, deck IDs or later hand state on the policy.
"""
from collections import defaultdict,Counter
from itertools import groupby
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import json,gzip,argparse
import numpy as np
from wave import sha, save, semantics, V8RuleBank

def capture(src):
    arena=src/"arena"
    cfg=json.loads((src/"protocol.json").read_text());d=json.loads((arena/"design.json").read_text())
    if (cfg["split"]!="train" or d["mode"]!="frontier" or d.get("revisit") or d["train_cells"]!=272 or
        d["count"]!=cfg["roots"] or d["seed"]!=cfg["seed"] or d["siblings"]!=cfg["branches"]):
        raise ValueError("non-natural archive: "+src.name)
    b=cfg["branches"]
    games={g["id"]:g for g in map(json.loads,(arena/"games.jsonl").open())}
    def key(t):return t["game"] if "game" in t else t["stamp"]["i"]*b+t["stamp"]["lseat"]
    records=[];seen=set();dedup=set()
    with gzip.open(arena/"private_steps.jsonl.gz","rb") as f:
        for j,items in groupby(map(json.loads,f),key):
            if j in seen:raise ValueError("duplicate")
            seen.add(j)
            u=games[j]
            if not u["known"]:continue
            events=[r["stamp"] for r in items if "stamp" in r]
            if len(events)!=u["step"]:raise ValueError("partial trace")
            for seat in range(2):
                played={};focus=[x for x in events if x["seat"]==seat]
                if not focus:continue
                tlast=focus[-1]["turn"];won=u["winner"]==seat
                for step,x in enumerate(focus):
                    if x["kind"]=="PlayCard":
                        played.setdefault((x["src"],x["card"]),[]).append((step,x["turn"]))
                tested=set()
                for step,x in enumerate(focus):
                    if not x.get("playable"):continue
                    t=x["turn"]
                    legal=set(x["playable"])
                    for item,card,cost in x["hand"]:
                        k=(item,card)
                        if item not in legal or (t,k) in tested:continue
                        tested.add((t,k))
                        end,when=next(((j0,a) for j0,a in played.get(k,()) if j0>=step),(-1,-1))
                        if end>=0 and any(not any(v==item and z==card for v,z,_ in r["hand"])
                                          for r in focus[step:end]):continue
                        delay=when-t if when!=-1 else -1
                        # One reference snapshot per physically distinct
                        # moment/outcome. A common prefix with a different
                        # subsequent use or result remains a separate label.
                        view=x.get("position") or {}
                        if not view:continue
                        f=view.get("field",[])
                        def area(owner):
                            v=[q for q in f if q[2]==owner]
                            return [len(v),sum(q[3] for q in v),sum(q[4] for q in v),sum(q[5] for q in v)]
                        obs=[view["life"],x["hp"],x["pp"],x["maxpp"],x["combo"],x["bonus"],cost,
                             len(x["hand"]),*area(1),*area(0)]
                        hand=[c for _,c,_ in x["hand"]]
                        if len(hand)>12:continue
                        label=[delay,int(when==tlast and delay>0),int(won),int(u["winner"]==-2)]
                        identity=(j//b,seat,t,item,tuple(obs),tuple(hand),tuple(label))
                        if identity in dedup:continue
                        dedup.add(identity)
                        records.append([j//b,seat,t,card,*label,*obs,*hand,*([0]*(12-len(hand)))])
    if len(seen)!=len(games):raise ValueError("missing game")
    info=dict(src=src.name,seed=cfg["seed"],roots=cfg["roots"],rows=len(records),rules=d["rules"],roster=d["roster"],
              physical=len(seen),proof=sha(arena/"private_steps.jsonl.gz"))
    return np.asarray(records,dtype="i4"),info

def harvest(c):
    c.out.mkdir()
    inputs=[];records=[]
    with ProcessPoolExecutor(max_workers=5) as pool:
        for j,(x,s) in enumerate(pool.map(capture,c.sources)):
            if not len(x):raise ValueError("empty cohort")
            print("CAUSAL",s["src"],len(x),int((x[:,4]>0).sum()),flush=True)
            inputs.append(s);records.append(np.column_stack((np.full(len(x),j,dtype="i4"),x)))
            save(c.job/"public.json",dict(phase="collect",generation=81,roots=j+1,requested=len(c.sources),steps=sum(len(q) for q in records)))
    bank=V8RuleBank.from_json(c.bank)
    if (any(r["rules"]!=bank.rules_hash for r in inputs) or len(set(r["roster"] for r in inputs))>1
        or len(set(r["seed"] for r in inputs))!=len(inputs)):raise ValueError("mixed rules or overlapping roots")
    tab=c.out/"semantics.bin";semantics(tab,bank)
    raw=np.fromfile(tab,dtype=[("id","<i4"),("sem","<f4",(96,))],offset=8)
    sig=raw["sem"][:,:32].astype("f2")
    # Distinct IDs with the same public mechanical signature collapse here.
    roles,idx=np.unique(sig,axis=0,return_inverse=True)
    index={int(k):int(v)+1 for k,v in zip(raw["id"],idx)}
    data=np.concatenate(records)
    keys=data[:,0:3]
    label=data[:,5:9].astype("i2")
    scene=data[:,9:25].astype("f")
    lookup=np.concatenate((data[:,4:5],data[:,25:]),axis=1)
    tokens=np.zeros_like(lookup,dtype="i2")
    for k in np.unique(lookup):
        if k!=0:tokens[lookup==k]=index.get(int(k),0)
    p=c.out/"objects.npz"
    np.savez_compressed(p,origin=keys,labels=label,scene=scene,hand=tokens,roles=roles)
    active=label[:,0]>0;used=(label[:,1]>0)&(label[:,2]>0)
    s=dict(split="train",inputs=inputs,rows=len(data),roles=len(roles),missing=int((tokens[:,0]==0).sum()),
           later=int(active.sum()),winning_end=int(used.sum()),multiple_turns=int(((label[:,0]>=2)&used).sum()),
           rules=bank.rules_hash,source=sha(__file__),artifact=sha(p))
    save(c.out/"summary.json",s)
    print("OBJECTS",{k:v for k,v in s.items() if k not in ("inputs","source")},flush=True)
    save(c.job/"public.json",dict(phase="done",generation=81,roots=len(inputs),requested=len(inputs),steps=len(data)))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for item in ("job","out","bank"):p.add_argument("--"+item,type=Path,required=True)
    p.add_argument("--sources",nargs="+",type=Path,required=True)
    harvest(p.parse_args())

