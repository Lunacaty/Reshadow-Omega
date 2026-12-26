"""Sealed intervention evidence. An object deliberately passed earlier in a
turn may no longer be legal at EndTurn. Keep the two denominators separate.
Only credit a retention intervention when the action actually displaced
would consume that particular playable item, and a later sighting is real.
"""
from pathlib import Path
from collections import Counter,defaultdict
from itertools import groupby
import gzip,json,argparse
import numpy as np
from wave import sha,save
from skill_witness import inspect,FORMS


def audit(root):
    s=json.loads((root/"summary.json").read_text())
    cfg=json.loads((root/"protocol.json").read_text())
    if sha(root/"arena/games.jsonl")!=s["receipt"] or sha(root/"rolling.npz")!=s["rolling"]:
        raise ValueError("missing training receipts")
    train=cfg["split"]=="train";b=cfg["branches"] if train else 2
    m=json.loads((root/("programs.json" if train else "assignment.json")).read_text())
    games={g["id"]:g for g in map(json.loads,(root/"arena/games.jsonl").open())}
    with np.load(root/"rolling.npz") as d:
        t=d["actions"]
    order=t[:,0].argsort(kind="stable")
    cut=np.r_[0,np.bincount(t[:,0],minlength=len(games)).cumsum()]
    seen=set();stats=defaultdict(Counter);evidence=[];strategies=defaultdict(Counter)
    def key(e):return e["game"] if "game" in e else e["stamp"]["i"]*b+e["stamp"]["lseat"]
    with gzip.open(root/"arena/private_steps.jsonl.gz","rb") as f:
        for gid,events in groupby(map(json.loads,f),key):
            game=games[gid];i=gid//b;seat=m["seat"][i]
            name=str(gid%b) if train else ("new" if m["active"][i]==gid else "control")
            deck=game["deck"+str(seat)]
            if gid in seen:raise ValueError("duplicate group")
            seen.add(gid)
            if deck not in (8,12,13):continue
            rows=list(events);own=[e for e in rows if e.get("stamp",e)["seat"]==seat]
            tape=t[order[cut[gid]:cut[gid+1]]]
            if len(tape)!=len(own) or sum("stamp" in q for q in rows)!=game["step"]:raise ValueError("row accounting")
            counts,notes=inspect(game,seat,rows)
            info=dict(game=gid,seat=seat,deck=deck,side=name,won=game["winner"]==seat)
            evidence.extend(dict(info,**a) for a in notes if a["type"]!="choice")
            stats[f"{name}/{deck}"].update(counts)
            tally=Counter(n=1);pending={};used=[]
            for e,r in zip(own,tape):
                a=e.get("stamp")
                if not a:continue
                if int(r[5])!=a["picked"]:raise ValueError("choice drift")
                t0=a["turn"];legal=set(a["playable"]);free=set(a["zero"])
                spend=set(a.get("mats") or [])
                if a["kind"] in ("PlayCard","FuseCards"):spend.add(a.get("src"))
                now={(k,c) for k,c,_ in a["hand"]}
                pending={obj:record for obj,record in pending.items() if obj in now}
                for j,(k,c,cost) in enumerate(a["hand"]):
                    tag="zero" if deck==8 and k in free else "form" if deck==13 and c in FORMS else "other"
                    if r[11] and int(r[13])&(1<<j) and k in legal and not int(r[14])&(1<<j):
                        pending.setdefault((k,c),(tag,t0));tally[tag+"Altered"]=1
                    if (k,c) not in pending:continue
                    name0,when=pending[k,c]
                    if t0>when:tally[name0+"Crossed"]=1
                    if t0>=when+2:tally[name0+"Held2"]=1
                    if k in spend:
                        if t0>when:
                            tally[name0+"UsedLater"]=1
                            if t0>=when+2:tally[name0+"Used2"]=1
                            if name0!="other":used.append(dict(type="physical",origin=when,turn=t0,kind=name0,source=c))
                        pending.pop((k,c))
            evidence.extend(dict(info,**a) for a in used)
            tally["create"]=int(tape[:,10].any());tally["protect"]=int(tape[:,11].any())
            strategies[f"{name}/{deck}"].update(tally)
    if len(seen)!=len(games):raise ValueError("incomplete panel")
    return dict(summary=dict(stats),decisions=dict(strategies),evidence=evidence,origin=sha(root/"summary.json"))


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--input",type=Path,required=True);p.add_argument("--out",type=Path,required=True)
    c=p.parse_args();o=audit(c.input);save(c.out,o)
    for key,item in sorted(o["summary"].items()):
        if key.endswith("/8") or key[0] not in ("1","2"):print(key,item,o["decisions"][key])

