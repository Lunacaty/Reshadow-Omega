"""Offline evidence only. No inference or training code imports this file."""
from pathlib import Path
from collections import Counter,defaultdict
import itertools,json,argparse,gzip
import numpy as np
from skill_witness import FORMS
from wave import save,sha


def norm(event):
    x=event.get("stamp",event)
    omit={"game","i","lseat","advised","forecast","projected_win","projectedWin"}
    move={"picked","ids","card","kind","src","target","target_zone","cost","mats"}
    return ({k:v for k,v in x.items() if k not in omit and k not in move},
            {k:v for k,v in x.items() if k in move})


def audit(root):
    info=json.loads((root/"protocol.json").read_text())
    s=json.loads((root/"summary.json").read_text())
    if (info["split"]!="evaluation only" or s["trace"]!=sha(root/"decisions.npz") or
        s["receipt"]!=sha(root/"arena/games.jsonl")):raise ValueError("not a sealed evaluation")
    with np.load(root/"decisions.npz",allow_pickle=False) as z:a=z["fields"]
    tape=defaultdict(list)
    for row in a:tape[int(row[0])].append(row)
    games={r["id"]:r for r in map(json.loads,(root/"arena/games.jsonl").open())}
    def key(x):return x["game"] if "game" in x else 2*x["stamp"]["i"]+x["stamp"]["lseat"]
    flags={i:{j for j,x in enumerate(r) if x[3]!=x[4]} for i,r in tape.items()}
    pending={i for i,g in games.items() if g["deck"+str(g["lseat"])]==13}
    traces={}
    path=root/"arena/private_steps.jsonl"
    stream=path.open() if path.exists() else gzip.open(str(path)+".gz","rt")
    with stream:
        for i,events in itertools.groupby(map(json.loads,stream),key):
            if i in pending or (i^1) in pending:traces[i]=list(events)
    tally=Counter();details=[]
    for i in sorted(pending):
        records=traces[i];seat=i%2;g=games[i]
        outcome=int(g["winner"]==seat)
        tally["games"]+=1
        timeline=[(h,ev) for h,ev in enumerate(records) if ev.get("stamp",ev)["seat"]==seat]
        if len(timeline)!=len(tape[i]):raise ValueError("private action count")
        tag=None;changed=[];late=None;src=None;adopted=None
        for n,((h,ev),probe) in enumerate(zip(timeline,tape[i])):
            x=ev.get("stamp",ev)
            if x["picked"]!=probe[4] or x["legal"]!=probe[2]:raise ValueError("action identity")
            if probe[3]!=probe[4]:changed.append(h)
            if probe[5]:
                if tag is not None:raise ValueError("double activation")
                options=sorted(set(x.get("forecast") or ())&FORMS.keys())
                enemy=[v for v in x["position"]["field"] if v[2]==0]
                form=FORMS.get(ev.get("product"),"none")
                tag=dict(game=i,turn=x["turn"],kind=form,offered="".join(FORMS[v] for v in options),
                     foes=len(enemy),pressure=sum(v[3] for v in enemy),changed=bool(probe[8]),won=bool(outcome))
                src=x.get("src");adopted=ev.get("product")
                tally["opportunities"]+=1
                tally["picked_"+form]+=1
                if tag["changed"]:tally["changed_"+form]+=1
            if tag is None or "stamp" not in ev:continue
            if probe[9]:tag["accelerated"]=True
            if probe[10]:
                tag["deferred"]=True
                if src in x["playable"]:tag["declinedPlayable"]=True
            if x["kind"]=="EndTurn" and src in x["playable"] and any(
                r==src and c==adopted for r,c,v in x["hand"]):
                tag["passedAvailable"]=True
                late=x["turn"] if late is None else late
            if x["kind"]=="PlayCard" and x.get("src")==src and x.get("card")==adopted:
                tag["played"]=x["turn"]
                if late is not None and x["turn"]>late:tag["laterPlay"]=True
                if x["turn"]==tag["turn"]:tag["sameTurn"]=True
            if x["kind"]=="FuseCards" and src in (x.get("mats") or []) and late is not None and x["turn"]>late:
                tag["laterMaterial"]=True
        if tag is None:continue
        for kind in ("accelerated","deferred","declinedPlayable","passedAvailable","played","sameTurn","laterPlay","laterMaterial"):
            if tag.get(kind):tally[kind]+=1
        if changed and not flags[i^1]:
            control=traces[i^1]
            until=changed[0]
            if len(control)<=until or any(norm(x)!=norm(y) for x,y in zip(records[:until],control[:until])):
                tally["prefixUnknown"]+=1
            else:
                state,move=norm(records[until]);other,old=norm(control[until])
                if state!=other or move==old:
                    tally["prefixUnknown"]+=1
                elif g["known"] and games[i^1]["known"]:
                    v=float(g["score"]+games[i^1]["score"]-1)
                    tag["effect"]=v
                    tag["old"]=FORMS.get(control[until].get("product"),old.get("kind"))
                    tally["aligned"]+=1
                    tally["rescued" if v>0 else "harmed" if v<0 else "tied"]+=1
                    if tag["changed"] and tag["old"] in FORMS.values() and tag["old"]!=tag["kind"]:
                        tally["switchedForm"]+=1
        details.append(tag)
    return dict(summary=dict(tally),trace=sha(root/"summary.json"),cases=details,
        scope="same physical deal; the opposite arm must make no learned edits and the public prefix must match")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("input","out"):p.add_argument("--"+k,type=Path,required=True)
    c=p.parse_args();v=audit(c.input)
    save(c.out,v);print("TRANSFER",v["summary"])

