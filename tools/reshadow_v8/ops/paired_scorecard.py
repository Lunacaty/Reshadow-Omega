"""Post-game only. Paired outcomes, observed opportunity and skill counts.
Player-identity-sensitive checks are deliberately confined to this observer.
"""
import json, gzip, hashlib, argparse
from collections import Counter,defaultdict
from itertools import groupby
from pathlib import Path
from skill_witness import inspect

def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def read(root):
    protocol=json.loads((root/"protocol.json").read_text())
    assignment=json.loads((root/"assignment.json").read_text())
    s=json.loads((root/"summary.json").read_text())
    if protocol["split"]!="evaluation only" or protocol["assignment"]!=digest(root/"assignment.json"):
        raise ValueError("isolated evaluation pairs only")
    arena=root/"arena"
    if s["receipt"]!=digest(arena/"games.jsonl"):raise ValueError("archive drift")
    games={g["id"]:g for g in map(json.loads,(arena/"games.jsonl").open())}
    arms={j:name for name in ("active","base") for j in assignment[name]}
    if len(arms)!=len(games) or len(arms)!=2*len(assignment["seat"]):raise ValueError("missing pair")
    counts=defaultdict(Counter);examples=[];seen=set();matched=defaultdict(Counter)
    def group(g):
        if "game" in g:return g["game"]
        s=g["stamp"];return 2*s["i"]+s["lseat"]
    with gzip.open(arena/"private_steps.jsonl.gz","rb") as f:
        for j,it in groupby(map(json.loads,f),group):
            if j in seen:raise ValueError("trace split")
            seen.add(j);g=games[j]
            entries=list(it)
            if sum("stamp" in x for x in entries)!=g["step"]:raise ValueError("incomplete moves")
            actor=assignment["seat"][j//2]
            if g["lseat"]!=actor or g["i"]!=j//2:raise ValueError("orientation drift")
            k=g["deck"+str(actor)];key=f"{arms[j]}/{k}"
            metrics,witness=inspect(g,actor,entries)
            metrics["d"]=int(g["winner"]==-2)
            if len([x for x in entries if x.get("seat")==actor and x.get("prompt")=="Mulligan"])!=1:
                raise ValueError("missing true opening")
            count=next(len(x["ids"]) for x in entries if x.get("seat")==actor and x.get("prompt")=="Mulligan")
            metrics["replaced_"+str(count)]=1
            if any(x.get("stamp",{}).get("advised",-1)>=0 for x in entries):metrics["guided"]=1
            counts[key].update(metrics)
            for rec in witness:examples.append(dict(game=j,arm=arms[j],seat=actor,deck=k,foe=g["deck"+str(1-actor)],
                          winner=g["winner"],reference=games[j^1]["winner"],**rec))
    if seen!=set(games):raise ValueError("missing games")
    for a,b,actor in zip(assignment["active"],assignment["base"],assignment["seat"]):
        left,right=games[a],games[b]
        if (a^1)!=b or any(left[x]!=right[x] for x in ("shuffle","deck0","deck1","first")):
            raise ValueError("not matched")
        if not left["known"] or not right["known"]:continue
        def value(g):return .5 if g["winner"]==-2 else int(g["winner"]==actor)
        diff=value(left)-value(right)
        metric=Counter(net=diff,pairs=1,good=int(diff>0),bad=int(diff<0))
        matched[str(left["deck"+str(actor)])].update(metric)
        matched["first" if actor==left["first"] else "second"].update(metric)
        matched["all"].update(metric)
    if matched["all"]["net"]!=s["all_effect"]["net"]:raise ValueError("score mismatch")
    return dict(source=digest(root/"summary.json"),policy=protocol["scope"],counts=counts,matched=matched,examples=examples,
            scope="observed opportunities; single arm self-play. Failed search or unseen route is unresolved.")

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--out",type=Path,required=True);p.add_argument("roots",type=Path,nargs="+")
    cfg=p.parse_args();cfg.out.mkdir(parents=True,exist_ok=True)
    for r in cfg.roots:
        d=read(r)
        (cfg.out/(r.name+".json")).write_text(json.dumps(d,indent=1,ensure_ascii=False)+"\n")
        print("MATCHED",d["matched"]["all"],d["matched"]["first"],d["matched"]["second"])
        for k in (8,12,13):
            for name in ("base","active"):
                key=f"{name}/{k}";print(key,dict(d["counts"][key]))

