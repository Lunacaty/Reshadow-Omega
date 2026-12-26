"""Export anonymous self-action lifetimes from sealed training games.

Only match the ACTING player's previous publicly visible object to that
same player's own later physical use. Never use another player's hand, a
card number, a deck field, a hidden order, a lookup table or a reward.
The learning file contains no identifiers, only per-slot labels. Its data
cannot be read by a serving actor. No held-out trajectory can be opened.
"""
from pathlib import Path
import argparse,gzip,json
from collections import Counter
from itertools import groupby
import numpy as np
from wave import save,sha


def serial(item,b,wire):
    if "game" in item:
        opening,arm=divmod(item["game"],wire)
        if arm>=b:raise ValueError("hypothetical lane cannot enter training")
        return opening*b+arm
    r=item["stamp"];return r["i"]*b+r["lseat"]


def export(path,out):
    cfg=json.loads((path/"protocol.json").read_text())
    if cfg["split"]!="train" or not cfg["extended"]:raise ValueError("private training cohort only")
    s=json.loads((path/"summary.json").read_text())
    if (sha(path/"actions.npy.gz")!=s["archive"] or sha(path/"returns.npz")!=s["returns"]
        or sha(path/"programs.json")!=cfg["programs"]):raise ValueError("receipt mismatch")
    with np.load(path/"returns.npz",allow_pickle=False) as f:
        valid=f["valid"]&f["retain"]
    with gzip.open(path/"actions.npy.gz","rb") as f:
        h,g,x=[np.load(f,allow_pickle=False) for _ in range(3)]
    if len(h)!=s["saved_rows"] or len(x)!=h[:,2].sum():raise ValueError("missing evidence")
    seats=json.loads((path/"programs.json").read_text())["seat"]
    n,b=valid.shape
    order=np.argsort(h[:,0],kind="stable")
    cuts=np.r_[0,np.bincount(h[:,0],minlength=n*b).cumsum()]
    offset=h[:,2].cumsum()-h[:,2]
    hand=(x[:,0]>0)&(x[:,1]>0)
    del x,g
    # Values: 0 outside main hand; 1 censored; 2 play; 3 transform;
    # 4 used as material. Delay is relative to the actual own turn.
    use=np.zeros(len(hand),np.uint8)
    delay=np.zeros(len(hand),np.uint8)
    legal=np.zeros(len(hand),bool)
    phase=np.zeros(len(h),bool)
    seen=set();stats=Counter()
    with gzip.open(path/"arena/private_steps.jsonl.gz","rt") as f:
        for j,game in groupby(map(json.loads,f),lambda r:serial(r,b,cfg.get("world_branches",b))):
            if j in seen or j<0 or j>=n*b:raise ValueError("noncontiguous actor stream")
            seen.add(j)
            if not valid.flat[j]:continue
            actor=seats[j//b]
            obs=order[cuts[j]:cuts[j+1]]
            data=[];t=0
            for row in game:
                a=row.get("stamp",row)
                if a["seat"]!=actor:continue
                k=-1
                if a["legal"]>1:
                    k=obs[t];t+=1
                    if (a["seat"],a["legal"],a["turn"],a["picked"])!=(h[k,1],h[k,3],h[k,4],h[k,5]):
                        raise ValueError("misaligned visible prefix")
                if "stamp" not in row:continue
                # Privilege boundary: no face values or unobservable object
                # IDs are exported. IDs in this local tuple are equality keys
                # inside one visible hand and are discarded after this game.
                keys=[z[0] for z in a["hand"]]
                data.append((k,a["turn"],keys,a["playable"],a["kind"],a.get("src"),a.get("mats")))
            if t!=len(obs):raise ValueError("missing actions")
            nxt={}
            for k,turn,keys,playable,kind,src,mats in reversed(data):
                if kind=="PlayCard" and src in keys:nxt[src]=(turn,2)
                elif kind=="FuseCards":
                    if src in keys:nxt[src]=(turn,3)
                    for item in mats or ():
                        if item in keys:nxt[item]=(turn,4)
                if k<0:continue
                lo=offset[k]
                indices=np.flatnonzero(hand[lo:lo+h[k,2]])+lo
                if len(indices)!=len(keys) or len(set(keys))!=len(keys):
                    raise ValueError("ambiguous slot mapping")
                phase[k]=True
                for slot,obj in zip(indices,keys):
                    legal[slot]=obj in playable
                    when,kind=nxt.get(obj,(turn,1))
                    if when<turn:raise ValueError("negative time")
                    delay[slot]=min(255,when-turn)
                    use[slot]=kind
                # A future return of an object is not a proof that an
                # unrelated prior occupant of this slot was retained.
                nxt={k2:z for k2,z in nxt.items() if k2 in keys}
            stats["games"]+=1
    if len(seen)!=n*b:raise ValueError("game coverage")
    dst=out/(path.name+".npz")
    np.savez_compressed(dst,phase=phase,use=use,delay=delay,legal=legal)
    stats.update(rows=int(phase.sum()),slots=int((use>0).sum()),censored=int((use==1).sum()),
        executable=int(legal.sum()),later=int((delay>0).sum()),
        deferred=int(((delay>0)&legal).sum()),transforms=int((use==3).sum()),materials=int((use==4).sum()))
    return dict(group=path.name,archive=s["archive"],source=sha(path/"summary.json"),rules=cfg["bank"],
        labels=sha(dst),seed=cfg["seed"],counts=dict(stats))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--out",type=Path,required=True);p.add_argument("--job",type=Path,required=True)
    p.add_argument("--sources",nargs="+",type=Path,required=True)
    c=p.parse_args()
    c.out.mkdir()
    results=[]
    for k,path in enumerate(c.sources):
        value=export(path,c.out)
        print("SLOTS",value["group"],value["counts"],flush=True)
        results.append(value)
        save(c.job/"public.json",dict(phase="collect",generation=4,roots=k+1,requested=len(c.sources),
             games=sum(x["counts"]["games"] for x in results),steps=sum(x["counts"]["rows"] for x in results)))
    save(c.out/"manifest.json",dict(version="anonymous-lineage-v1",code=sha(__file__),receipts=results,
         access="self-visible equality, first subsequent observed use only; no raw or card ID, no evaluation game"))
    save(c.job/"public.json",dict(phase="done",generation=4,roots=len(results),requested=len(results)))

