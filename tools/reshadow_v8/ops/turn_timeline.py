"""Train-only natural trajectory extraction. Preserve each actor's public
hand chronologically from the first turn to the last. Never expose a later
observation to the current decision. Tokens are equivalence classes of rule
mechanics, not raw identifiers, deck labels, or future draws.
"""
from itertools import groupby
from pathlib import Path
import gzip,json,argparse
import numpy as np
from wave import save,sha,semantics,V8RuleBank

def collect(src):
    root=src/"arena"
    p=json.loads((src/"protocol.json").read_text())
    d=json.loads((root/"design.json").read_text())
    if (p["split"]!="train" or d["mode"]!="frontier" or d.get("revisit") or d["offset"]
        or d["train_cells"]!=272 or d["count"]!=p["roots"] or d["seed"]!=p["seed"] or d["siblings"]!=p["branches"]):
        raise ValueError("original training games required")
    seat=json.loads((src/"programs.json").read_text())["seat"]
    b=p["branches"]
    def key(r):return r["game"] if "game" in r else r["stamp"]["i"]*b+r["stamp"]["lseat"]
    games={r["id"]:r for r in map(json.loads,(root/"games.jsonl").open())}
    seen=set();timeline=[];tags=[];starts=[];unknown=0
    with gzip.open(root/"private_steps.jsonl.gz","rb") as f:
        for j,events in groupby(map(json.loads,f),key):
            if j in seen:raise ValueError("duplicate game")
            seen.add(j);g=games[j]
            if not g["known"]:unknown+=1;continue
            tag=seat[j//b];turns=0;history=[[],[]];last=-1
            for r in events:
                s=r.get("stamp")
                if s is None:continue
                turns+=1;who=s["seat"];last=who
                # Keep only first nonprompt state in each own turn and
                # the state just before actually ending it. First and end
                # can coincide: phase is an explicit public evaluation query.
                t=s["turn"];h=history[who]
                start=not h or h[-1][0]!=t
                stop=s["kind"]=="EndTurn"
                if not start and not stop:continue
                scene=s["position"];objs=s["hand"];field=scene["field"]
                if len(objs)>12 or len(field)>12:raise ValueError("observation width")
                own=[c for _,c,_ in objs];cost=[v for _,_,v in objs]
                panel=[v for _,c,l,a,b0,w in field for v in (c,l,a,b0,w)]
                feature=[scene["life"],s["hp"],s["pp"],s["maxpp"],s["bonus"],s["combo"],len(own),len(field),
                        *own,*([0]*(12-len(own))),*cost,*([0]*(12-len(cost))),*panel,*([0]*(60-len(panel)))]
                if start:h.append([t,0,*feature])
                if stop:h.append([t,1,*feature])
            if turns!=g["step"]:raise ValueError("incomplete public history")
            for actor,h in enumerate(history):
                if not h:continue
                starts.append(len(timeline));timeline.extend(h)
                tags.append((j//b,j%b,actor,int(actor==tag),g["winner"],int(last==actor),len(h)))
    if len(seen)!=len(games):raise ValueError("incomplete archive")
    info=dict(src=src.name,seed=p["seed"],physical=len(seen),unknown=unknown,roots=p["roots"],rules=d["rules"],roster=d["roster"],
        timeline=len(timeline),actors=len(tags),proof=sha(root/"private_steps.jsonl.gz"))
    return np.asarray(timeline,dtype="i4"),np.asarray(tags,dtype="i4"),info

def build(c):
    c.out.mkdir();sources=[];rows=0;skipped=0
    bank=V8RuleBank.from_json(c.bank)
    tab=c.out/"semantics.bin";semantics(tab,bank)
    z=np.fromfile(tab,dtype=[("id","<i4"),("vec","<f4",(96,))],offset=8)
    index=z["id"];roles=z["vec"][:,:32].astype("f2")
    for i,src in enumerate(c.sources):
        raw,tags,group=collect(src)
        if any(x["seed"]==group["seed"] or x["roster"]!=group["roster"] for x in sources) or group["rules"]!=bank.rules_hash:
            raise ValueError("incompatible cohorts")
        token=np.column_stack((raw[:,10:22],raw[:,34::5]))
        pos=np.searchsorted(index,token)
        known=(pos<len(index))&(index[pos.clip(0,len(index)-1)]==token)
        unknown=int(((token!=0)&~known).sum())
        raw[:,10:22]=np.where(known[:,:12],pos[:,:12]+1,0)
        raw[:,34::5]=np.where(known[:,12:],pos[:,12:]+1,0)
        if raw.min() < -32768 or raw.max()>32767:raise ValueError("width")
        # Store only role table vectors. Actor code receives actual public
        # rule features at inference, never a source index or time of arrival.
    
        name=group["src"]+".npz";p=c.out/name
        np.savez_compressed(p,frames=raw.astype("i2"),tags=tags,roles=roles)
        group.update(dataset=sha(p),file=name,unknown_roles=unknown)
        rows+=len(raw);skipped+=unknown;sources.append(group)
        print("HISTORY",group["src"],len(raw),len(tags),unknown,flush=True)
        save(c.job/"public.json",dict(phase="collect",generation=81,roots=i+1,requested=len(c.sources),steps=rows))
        del raw,tags,token,pos,known
    s=dict(schema="natural-inventory-sequences-v2",split="train",rules=bank.rules_hash,groups=sources,rows=rows,
       unknown_roles=skipped,code=sha(__file__))
    save(c.out/"summary.json",s);print("TRAIN",rows,skipped,flush=True)
    save(c.job/"public.json",dict(phase="done",generation=81,roots=len(sources),requested=len(sources),steps=rows))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","bank"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--sources",nargs="+",type=Path,required=True)
    build(p.parse_args())

