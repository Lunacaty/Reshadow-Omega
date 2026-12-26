"""Independent offline evidence, never loaded by a training or policy process.
Separate an intended exercise policy from actual induced play, and publicly
legal retention from an object that simply could not have been consumed.
"""
from pathlib import Path
from collections import Counter,defaultdict
from itertools import groupby
import argparse,gzip,json
import numpy as np
from wave import sha,save
from skill_witness import inspect, FORMS

def outcome(g,seat):
    if not g["known"]:return None
    return .5 if g["winner"]==-2 else int(g["winner"]==seat)

def audit(root,output):
    p=json.loads((root/"protocol.json").read_text());s=json.loads((root/"summary.json").read_text())
    arena=root/"arena";file=arena/"games.jsonl"
    if (p["split"]!="evaluation only" or p["solver"]!=0 or sha(file)!=s["receipt"] or
        sha(root/"moves.npz")!=s["trace"] or sha(root/"assignment.json")!=p["assignment"]):
        raise ValueError("sealed evaluation required")
    assign=json.loads((root/"assignment.json").read_text())
    games={v["id"]:v for v in map(json.loads,file.open())}
    with np.load(root/"moves.npz") as a:tape=a["tape"]
    order=tape[:,0].argsort(kind="stable")
    offsets=np.r_[0,np.bincount(tape[:,0],minlength=len(games)).cumsum()]
    seen=set();stats=defaultdict(Counter);advice=defaultdict(Counter);notes=[]
    def key(r):return r["game"] if "game" in r else r["stamp"]["i"]*2+r["stamp"]["lseat"]
    with gzip.open(arena/"private_steps.jsonl.gz","rb") as f:
        for gid,records in groupby(map(json.loads,f),key):
            if gid in seen:raise ValueError("duplicate")
            seen.add(gid)
            i=gid//2;seat=assign["seat"][i];game=games[gid]
            deck=game["deck"+str(seat)]
            if deck not in (8,12,13):continue
            side="new" if assign["active"][i]==gid else "plain"
            label=side+"/"+str(deck)
            rows=list(records)
            original=games[assign["base"][i]]
            value=outcome(game,seat);control=outcome(original,seat)
            diff=None if value is None or control is None else value-control
            counts,witness=inspect(game,seat,rows)
            info=dict(game=gid,control=assign["base"][i],side=side,deck=deck,delta=diff)
            notes+= [dict(info,**u) for u in witness if u["type"]!="choice"]
            stats[label].update(counts)
            if deck!=13:continue
            own=[e for e in rows if e.get("stamp",e)["seat"]==seat]
            steps=tape[order[offsets[gid]:offsets[gid+1]]]
            if len(own)!=len(steps):raise ValueError("unmatched step")
            count=Counter(n=1);watch=None;trail=[];exposures=0
            for event,m in zip(own,steps):
                a=event.get("stamp")
                if a is None:continue
                turn=a["turn"]
                if int(m[4])!=a["picked"]:raise ValueError("trajectory mismatch")
                if m[5]:
                    exposures+=1;count["options"]=1
                if watch is not None:
                    k,card=watch["entity"],watch["cid"]
                    hand={(z,c) for z,c,_ in a["hand"]}
                    if (k,card) not in hand:watch=None
                    else:
                        if k in a["playable"] and m[11]==2 and m[12]==1:
                            count["postponedPlayable"]=1;watch["postpone"]=turn
                        if k in a["playable"] and a["kind"]=="EndTurn":
                            count["voluntaryEnd"]=1;watch.setdefault("skipped",turn)
                        if min(watch.get("postpone",999),watch.get("skipped",999))<turn:
                            watch["carried"]=True;count["carried"]=1
                        use=a.get("src")==k and a["kind"]=="PlayCard"
                        material=(k in (a.get("mats") or []))
                        if use or material:
                            watch["consumed"]=turn;watch["how"]="cast" if use else "material"
                            if m[11]==1 and m[3]!=m[4]:
                                watch["accelerated"]=True;count["accelerated"]=1
                            if watch.get("carried"):
                                count["playedAfter" if use else "materialAfter"]=1
                            watch=None
                if m[5] and m[7]>0 and event.get("product") in FORMS:
                    card=event["product"];product=FORMS[card]
                    board=[v for v in a["position"].get("field",[]) if v[2]==0]
                    mode=("free","first","retain")[(int(m[8])-1)%3] if m[8]>0 else "natural"
                    count["picked"]=1;count["chose"+product]=1
                    if m[3]!=m[4]:count["changedAcquisition"]=1
                    if m[8]>0 and m[9]>0 and (m[8]-1)//3!=(m[9]-1)//3:count["contextDifferentProduct"]=1
                    watch=dict(type="transaction",t=turn,entity=a["src"],cid=card,product=product,
                       position=len(board),pressure=sum(w[3] for w in board),
                       hp=a["position"]["life"],pp=a["pp"],mode=mode,base=int(m[6]),token=int(m[7]),
                       decision=int(m[8]),shadow=int(m[9]))
                    trail.append(watch)
            if exposures>=2:count["repeatMenu"]=1
            if len(trail)>=2:count["repeatProduct"]=1
            if len({x["product"] for x in trail})>1:count["mixed"]=1
            if len({x["mode"] for x in trail if x["mode"]!="natural"})>1:count["mixedProgram"]=1
            if (steps[:,3]!=steps[:,4]).any():
                count["changed"]=1
                if diff is not None and diff!=0:count["gained" if diff>0 else "lost"]=1
            advice[label].update(count)
            if trail:notes.append(dict(info,type="ledger",products=trail))
    if len(seen)!=len(games):raise ValueError("partial evidence")
    for k,v in advice.items():print(k,dict(v),flush=True)
    save(output,dict(protocol=sha(root/"protocol.json"),summary=sha(root/"summary.json"),
                     accounting=stats,plans=advice,proof=notes))
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("input","out"):p.add_argument("--"+k,type=Path,required=True)
    c=p.parse_args();audit(c.input,c.out)

