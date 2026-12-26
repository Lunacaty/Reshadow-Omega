"""Post-hoc physical evidence, kept out of policy and training.
Inspect the two proposed objects only by equality within the actor's
observed hand. A common deadline is not a record of actual joint use.
"""
from pathlib import Path
from collections import Counter,defaultdict
from itertools import groupby
import argparse,json,gzip
import numpy as np
from skill_witness import inspect
from duration_witness import canonical
from wave import sha,save


def audit(root):
    protocol=json.loads((root/"protocol.json").read_text())
    summary=json.loads((root/"summary.json").read_text())
    train=protocol["split"]=="train"
    b=4 if train else 2
    if sha(root/"arena/games.jsonl")!=summary["receipt"] or sha(root/"pairs.npz")!=summary["pairs" if train else "tape"]:
        raise ValueError("unsealed evidence")
    plan=json.loads((root/("programs.json" if train else "assignment.json")).read_text())
    if not train and sha(root/"assignment.json")!=protocol["assignment"]:raise ValueError("assignment")
    games={r["id"]:r for r in map(json.loads,(root/"arena/games.jsonl").open())}
    with np.load(root/"pairs.npz",allow_pickle=False) as f:
        q=f["candidates"];t=f["actions"]
    offers={int(j[0]):j.astype(int).tolist() for j in q}
    byid=np.argsort(t[:,0],kind="stable")
    lo=np.r_[0,np.bincount(t[:,0].astype(int),minlength=len(games)).cumsum()]
    counts=defaultdict(Counter);examples=[];effects=defaultdict(Counter);alignment=Counter()
    def index(e):return e["game"] if "game" in e else b*e["stamp"]["i"]+e["stamp"]["lseat"]
    stash={};checked=set()
    with gzip.open(root/"arena/private_steps.jsonl.gz","rt") as stream:
        for gid,items in groupby(map(json.loads,stream),index):
            rows=list(items);u=gid//b;seat=plan["seat"][u]
            name=str(gid%b) if train else ("new" if gid==plan["active"][u] else "control")
            game=games[gid];deck=game["deck"+str(seat)]
            if gid in checked or sum("stamp" in e for e in rows)!=game["step"]:raise ValueError("missing actions")
            checked.add(gid)
            if deck in (8,12,13):
                stats,details=inspect(game,seat,rows)
                counts[f"{name}/{deck}"].update(stats)
                examples.extend(dict(side=name,game=gid,seat=seat,deck=deck,won=game["winner"]==seat,**event)
                               for event in details if event["type"]!="choice")
            if not train:
                if (gid^1) in stash:
                    other=stash.pop(gid^1)
                    left,right=(rows,other) if name=="new" else (other,rows)
                    d=next((j for j,(x,y) in enumerate(zip(left,right)) if canonical(x)!=canonical(y)),None)
                    active=plan["active"][u]
                    if d is None:alignment["same" if len(left)==len(right) else "unknown"]+=1
                    else:
                        s,move=canonical(left[d]);prev,old=canonical(right[d])
                        if active not in offers or s!=prev or s["seat"]!=seat:alignment["unknown"]+=1
                        else:alignment["matched"]+=1
                else:stash[gid]=rows
            if gid not in offers:continue
            tally=effects[name]
            tape=t[byid[lo[gid]:lo[gid+1]]]
            decisions=[j for j,r in enumerate(rows) if r.get("stamp",r)["seat"]==seat and r.get("stamp",r)["legal"]>1]
            opened=np.where(tape[:,8])[0]
            if len(decisions)!=len(tape) or len(opened)!=1:raise ValueError("unrecorded basket")
            _,when,bit1,bit2,ordinary,arm=offers[gid]
            p=decisions[opened[0]]
            note=rows[p]["stamp"]
            if note["turn"]!=when or note["picked"]!=tape[opened[0],5]:raise ValueError("invalid onset")
            A,B=(tuple(note["hand"][k.bit_length()-1][:2]) for k in (bit1,bit2))
            if A==B or any(k[0] not in note["playable"] for k in (A,B)):raise ValueError("unavailable pair")
            tally["offered"]+=1
            tally["arm"+str(arm)]+=1
            tally["choiceChanged"]+=int(tape[:,12].any())
            tally["closed"]+=int(tape[:,11].any())
            used={};remaining={A,B};passed=False;later=False
            for r in rows[p:]:
                a=r.get("stamp")
                if not a or a["seat"]!=seat:continue
                remaining&={(i,j) for i,j,_ in a["hand"]}
                if not remaining:break
                if len(remaining)==2:
                    if a["turn"]>when:later=True
                    if a["kind"]=="EndTurn" and all(k[0] in a["playable"] for k in remaining):passed=True
                fire=set(a.get("mats") or [])
                if a["kind"] in ("PlayCard","FuseCards"):fire.add(a.get("src"))
                for k in tuple(remaining):
                    if k[0] in fire:
                        used[k]=a["turn"];remaining.remove(k)
            together=len(used)==2 and used[A]==used[B] and used[A]>when
            tally["bothAvailableAtPass"]+=int(passed)
            tally["bothCrossed"]+=int(later)
            tally["laterTogether"]+=int(together)
            tally["laterTogetherWon"]+=int(together and game["winner"]==seat)
            if together and deck in (8,12,13):
                examples.append(dict(game=gid,deck=deck,seat=seat,side=name,type="pair",when=when,
                                     exercised=used[A],won=game["winner"]==seat))
    if stash or checked!=set(games):raise ValueError("incomplete records")
    return dict(summary=dict(counts),plans=dict(effects),alignment=dict(alignment),examples=examples,
            origin=sha(root/"summary.json"),scope="both public objects actually used on a common later own turn, material and transformation count as uses")


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--input",type=Path,required=True);p.add_argument("--out",type=Path,required=True)
    c=p.parse_args();r=audit(c.input);save(c.out,r);print("ALIGN",r["alignment"])
    for z,d in r["plans"].items():print(z,d)
    for z,d in r["summary"].items():
        if z[0] not in ("1","2"):print(z,d)

