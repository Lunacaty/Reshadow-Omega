"""Ordered hand events from whole public self-play trajectories.

Only the actor's own visible hand and public performed actions are joined.
Physical ids are temporary equality keys; no identity, actual draw, hidden
hand or skill annotation is saved. A plan conditions on two resources that
will be used *in order on the same later turn*. The learned proposal at
runtime must supply both resources and a deadline using the prefix alone.
"""
import argparse,gzip,json
from itertools import groupby
from pathlib import Path
import numpy as np
from wave import save,sha

VERSION="joint-event-graphs-1"

def extract(root,output,c):
    read=lambda name:json.loads((root/name).read_text())
    s,p,d=map(read,("summary.json","protocol.json","arena/design.json"))
    if not (p["split"]=="train" and p["learn_live"] and not p["evidence"] and p["weights"]==sha(c.init)
            and d["training_critic"] and d["seed"]==p["seed"] and s["unknown"]==s["incomplete"]==0
            and s["complete"]==s["deals"] and s["teacher"]["file"]==sha(root/"playbook.npz")
            and p["assignment"]==sha(root/"assignment.json")):raise ValueError("wrong stream: "+root.name)
    assignment=read("assignment.json")
    who=np.asarray(assignment["seat"],int)
    rng=np.random.default_rng(p["seed"]+322411)
    with np.load(root/"playbook.npz",allow_pickle=False) as f:
        h=f["h"].astype(int);outcome=f["outcome"];choices=f["actual"];x=f["x"]
    order=h[:,0].argsort(kind="stable")
    offset=np.r_[0,np.bincount(h[:,0],minlength=len(outcome)).cumsum()]
    pos=(x[:,0]>0)&(x[:,1]>0)
    beginnings=np.r_[0,h[:,2].cumsum()[:-1]]
    timeline=[];edges=[];seen=set()
    def key(ev):
        if "game" in ev:return ev["game"]
        a=ev["stamp"];return a["i"]*2+a["lseat"]
    validation=np.random.default_rng(302441+p["seed"]).permutation(len(who))%6==0
    evidence=shift=bad_slots=0
    with gzip.open(root/"arena/private_steps.jsonl.gz","rb") as f:
        for gid,history in groupby(map(json.loads,f),key):
            if gid in seen:raise ValueError("reopened game")
            seen.add(gid)
            role=who[gid//2]
            idx=order[offset[gid]:offset[gid+1]]
            n=0;trace=[];hit=0
            for entry in history:
                a=entry.get("stamp",entry)
                if a["seat"]!=role or a["turn"]<=0:continue
                k=-1
                if a["legal"]>1:
                    if n>=len(idx):raise ValueError("extra menu")
                    k=idx[n];n+=1
                    if (a["turn"],a["legal"],a["picked"])!=(h[k,1],h[k,3],choices[k]):
                        raise ValueError("misaligned actor step "+str((gid,k,n,a["turn"],a["legal"],a["picked"],h[k,1],h[k,3],choices[k])))
                if "stamp" not in entry:continue
                hand=tuple(a["hand"])
                members=tuple((o[0],o[1]) for o in hand)
                used=set(a.get("mats") or ())
                if a["kind"] in ("PlayCard","FuseCards"):used.add(a.get("src"))
                trace.append((k,n-1,a["turn"],members,used,set(a["playable"])))
            if n!=len(idx):raise ValueError("missing menus")
            # Read backwards. An item cannot survive a change of public
            # form or a hand departure and then qualify as continuous.
            memory={};chosen=set();game_rows=[]
            for counter in range(len(trace)-1,-1,-1):
                k,slot,t,hand,used,available=trace[counter]
                memory={obj:v for obj,v in memory.items() if obj in hand}
                for obj in hand:
                    if obj[0] in used:memory[obj]=(t,counter)
                if k<0 or not 2<=len(hand)<=10:continue
                z=beginnings[k]
                slots=np.flatnonzero(pos[z:z+h[k,2]])+z
                if len(slots)!=len(hand):
                    bad_slots+=1;continue
                future=[memory.get(obj,(-9,-1)) for obj in hand]
                uptime=[(u-t if u in (t+1,t+2) else -1) for u,_ in future]
                steps=[m for u,m in future]
                flags=[int(obj[0] in available) for obj in hand]
                game_rows.append((int(k),slots,uptime,steps,flags))
                if outcome[gid]<=0:continue
                for horizon in (1,2):
                    candidates=[v for v,y in enumerate(uptime) if y==horizon]
                    if len(candidates)<2:continue
                    # One cross-turn teaching chain per start turn and
                    # release horizon. Prefer a genuine affordable conflict.
                    legal=[m for m in candidates if flags[m]]
                    signature=(t,horizon)
                    if signature in chosen or not legal:continue
                    i=int(rng.choice(legal))
                    j=int(rng.choice([m for m in candidates if m!=i]))
                    if steps[i]>steps[j]:i,j=j,i
                    selection=idx[slot:];keep=selection[h[selection,1]<=t+horizon]
                    if not len(keep) or h[keep[-1],1]!=t+horizon:continue
                    if k!=keep[0]:raise ValueError("unmatched opening")
                    chosen.add(signature)
                    pivot=slots[i];second=slots[j]
                    paired=int(outcome[gid]>outcome[gid^1])
                    for a0 in keep:
                        edges.append((a0,pivot,second,t+horizon-h[a0,1],horizon,paired,int(k)))
                    evidence+=1;shift+=paired
            # Restrict near-duplicate adjacent menus in the proposal loss.
            # This selection uses the current turn, never the hidden world.
            served=set()
            for k,slots,due,steps,flags in reversed(game_rows):
                turn=h[k,1]
                if turn in served:continue
                served.add(turn)
                def fill(x):return list(x)+[-1]*(10-len(x))
                timeline.append([k,*fill(slots),*fill(due),*fill(steps),*fill(flags)])
    if len(seen)!=len(outcome):raise ValueError("missing games")
    if bad_slots>max(10,len(h)//100):raise ValueError("different hand order contract "+str((bad_slots,len(h))))
    rows=np.asarray(timeline,np.int32);teach=np.asarray(edges,np.int32).reshape(-1,7)
    hit=validation[h[teach[:,0],0]//2] if len(teach) else np.zeros(0,bool)
    np.savez_compressed(output,query=rows,chain=teach,validation=validation)
    return dict(name=root.name,seed=p["seed"],roots=s["deals"],query=len(rows),chains=evidence,changed=shift,
              instructions=len(teach),development=int(hit.sum()),mismatch=bad_slots,bank=p["bank"],
              data=sha(output),teacher=s["teacher"]["file"],source=sha(root/"arena/private_steps.jsonl.gz"))

def run(c):
    c.out.mkdir()
    save(c.out/"protocol.json",dict(split="train",version=VERSION,teacher=sha(c.init),code=sha(__file__),
         scope="order of jointly exercised public objects on a later turn; only authenticated online self-play"))
    records=[]
    for i,folder in enumerate(c.streams):
        record=extract(folder,c.out/(folder.name+".npz"),c)
        records.append(record)
        print("GRAMMAR",record["name"],record["query"],record["chains"],record["changed"],record["mismatch"],flush=True)
        save(c.out/"progress.json",records)
        save(c.job/"public.json",dict(generation=38,phase="collect",roots=i+1,requested=len(c.streams),
                        steps=sum(r["instructions"] for r in records)))
    if len({r["teacher"] for r in records})!=len(records):raise ValueError("repeated intake")
    stats={k:sum(r[k] for r in records) for k in ("roots","query","chains","changed","instructions","development","mismatch")}
    save(c.out/"summary.json",dict(streams=records,**stats));print("SEALED",stats,flush=True)
    save(c.job/"public.json",dict(generation=38,phase="done",roots=len(records),requested=len(records),
                            steps=stats["instructions"]))
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("out","job","init"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--streams",type=Path,nargs="+",required=True)
    run(p.parse_args())
