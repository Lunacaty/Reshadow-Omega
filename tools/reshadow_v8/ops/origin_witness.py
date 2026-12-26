"""Offline: follow physical items first observed after a proposed creator.
These records are exclusively for evaluation; neither proposal learner nor
switch policy receives object, deck or audit information.
"""
from pathlib import Path
from collections import Counter,defaultdict
from itertools import groupby
import argparse,json,gzip
import numpy as np
from skill_witness import inspect
from wave import sha,save


def audit(root):
    cfg=json.loads((root/"protocol.json").read_text())
    s=json.loads((root/"summary.json").read_text())
    training=cfg["split"]=="train"
    b=4 if training else 2
    if sha(root/"arena/games.jsonl")!=s["receipt"] or sha(root/"origins.npz")!=s["origins"]:
        raise ValueError("unsealed evidence")
    m=json.loads((root/("programs.json" if training else "assignment.json")).read_text())
    games={r["id"]:r for r in map(json.loads,(root/"arena/games.jsonl").open())}
    with np.load(root/"origins.npz") as d:
        t=d["actions"];q=d["candidates"]
    if training:
        with np.load(root/"payoff.npz") as data:
            valid=data["valid"];reward=data["reward"]
    idx=t[:,0].argsort(kind="stable")
    edge=np.r_[0,np.bincount(t[:,0],minlength=len(games)).cumsum()]
    cards=defaultdict(Counter);stats=defaultdict(Counter);witnesses=[];examples=[]
    seen=set()
    def key(e):return e["game"] if "game" in e else e["stamp"]["i"]*b+e["stamp"]["lseat"]
    with gzip.open(root/"arena/private_steps.jsonl.gz","rt") as f:
        for gid,events in groupby(map(json.loads,f),key):
            rows=list(events);i=gid//b;seat=m["seat"][i];game=games[gid]
            if gid in seen or game["step"]!=sum("stamp" in e for e in rows):
                raise ValueError("invalid action census")
            seen.add(gid)
            side=str(gid%b) if training else ("new" if m["active"][i]==gid else "control")
            deck=game["deck"+str(seat)]
            if deck in (8,12,13):
                v,notes=inspect(game,seat,rows)
                cards[f"{side}/{deck}"].update(v)
                witnesses.extend(dict(game=gid,seat=seat,deck=deck,side=side,won=game["winner"]==seat,**event)
                        for event in notes if event["type"]!="choice")
            if training and not valid[i]:continue
            tape=t[idx[edge[gid]:edge[gid+1]]]
            owner=[e for e in rows if e.get("stamp",e)["seat"]==seat]
            if len(owner)!=len(tape):raise ValueError("unmatched lifetime")
            offered=np.flatnonzero(tape[:,8])
            if not len(offered):continue
            row=offered[0]
            a=owner[row]["stamp"]
            if a["picked"]!=tape[row,5]:raise ValueError("wrong origin action")
            j=next((k for k in range(row+1,len(owner)) if "stamp" in owner[k]),None)
            counts=stats[side];counts["offered"]+=1
            if j is None or owner[j]["stamp"]["turn"]!=a["turn"]:
                counts["turnClosed"]+=1
                if tape[:,14].any():raise ValueError("boundary bleed")
                continue
            inv=owner[j]["stamp"]["hand"]
            before={x[0] for x in a["hand"]}
            new={(z[0],z[1]) for z in inv if z[0] not in before}
            visible={(z[0],z[1]) for k,z in enumerate(inv) if int(tape[j,16])&(1<<k)}
            if visible!=new or bool(new)!=bool(tape[j,14]):raise ValueError("hand delta mismatch")
            if not new:continue
            counts["created"]+=1;counts["createdItems"]+=len(new)
            counts["alteredRetention"]+=int(tape[:,12].any())
            fire=defaultdict(set);all_objects=defaultdict(set);passed=set();crossed=set()
            remain=set(new)
            for e in owner[j:]:
                if "stamp" not in e:continue
                x=e["stamp"];t1=x["turn"]
                inventory={tuple(v[:2]) for v in x["hand"]}
                remain&=inventory
                used=set(x.get("mats") or [])
                if x["kind"] in ("PlayCard","FuseCards"):used.add(x.get("src"))
                all_objects[t1].update(v for v in inventory if v[0] in used)
                for v in list(remain):
                    if x["kind"]=="EndTurn" and v[0] in x["playable"]:passed.add(v)
                    if t1>a["turn"]:crossed.add(v)
                    if v[0] in used:
                        fire[t1].add(v);remain.remove(v)
            later={k for k in fire if k>a["turn"] and fire[k]}
            joint={k for k in later if len(all_objects[k])>1}
            counts["delayed"]+=int(bool(later))
            counts["laterJoint"]+=int(bool(joint))
            counts["laterJointWins"]+=int(bool(joint) and game["winner"]==seat)
            counts["offeredPass"]+=int(bool(passed))
            counts["crossed"]+=int(bool(crossed))
            counts["materializedAfterPass"]+=int(any(fire[k]&passed for k in later))
            if joint and training and side=="3" and reward[i,3]>reward[i,:3].max():
                examples.append(dict(game=gid,deck=deck,seedGroup=i,creator=a["kind"],source=a.get("card"),
                    turn=a["turn"],exercised=min(joint),made=sorted(new),used=sorted(all_objects[min(joint)]),
                    previouslyPlayable=sorted(passed),result=reward[i].tolist()))
    if len(seen)!=len(games):raise ValueError("missing games")
    return dict(stats=dict(stats),summary=dict(cards),effects=examples,witnesses=witnesses,
                origin=sha(root/"summary.json"),scope="natural, actual visible deltas; co-use includes fusion and materials")


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--input",type=Path,required=True);p.add_argument("--out",type=Path,required=True)
    c=p.parse_args();o=audit(c.input);save(c.out,o)
    for key,item in o["stats"].items():print(key,item)
    print("Examples",len(o["effects"]),o["effects"][:1])
    for key,item in o["summary"].items():
        if key[0] not in ("1","2"):print(key,item)

