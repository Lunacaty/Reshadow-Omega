"""Offline-only natural-prefix checks for an unassisted vs assisted pair.

A concrete assisted terminal continuation from the exact unassisted
information set is evidence of an opportunity. A failed search means
unresolved, not impossible. The reference trajectory is never a lesson.
"""
from pathlib import Path
from collections import Counter,defaultdict
from itertools import groupby
import argparse,hashlib,json,gzip
import numpy as np
from skill_witness import inspect,FORMS


def uid(row):
    if "game" in row:return row["game"]
    s=row["stamp"];return s["i"]*2+s["lseat"]


def read(root):
    p=json.loads((root/"protocol.json").read_text())
    if p["split"]!="evaluation only":raise ValueError("never mix train and eval")
    s=json.loads((root/"summary.json").read_text())
    arena=root/"arena"
    for k,v in (("trace",root/"decisions.npz"),("receipt",arena/"games.jsonl")):
        if hashlib.sha256(v.read_bytes()).hexdigest()!=s[k]:raise ValueError("manifest")
    with np.load(root/"decisions.npz",allow_pickle=False) as f:
        arr=f["actions"]
    decisions=defaultdict(list)
    for r in arr.tolist():decisions[r[0]].append(r[1:])
    games={g["id"]:g for g in map(json.loads,(arena/"games.jsonl").open())}
    traces={}
    transcript=arena/"private_steps.jsonl"
    with (transcript.open() if transcript.exists() else gzip.open(str(transcript)+".gz","rt")) as f:
        for gid,moves in groupby(map(json.loads,f),uid):
            g=games[gid]
            if gid in traces:raise ValueError("split trace")
            rows=list(moves)
            if sum("stamp" in a for a in rows)!=g["step"]:raise ValueError("incomplete trace")
            traces[gid]=rows
    if set(games)!=set(traces) or len(games)!=s["n"]:raise ValueError("missing rows")
    return p,games,traces,decisions


def unpack(row):
    if "stamp" in row:
        s=row["stamp"]
        selected=("kind","src","card","target","target_zone","cost","picked","mats")
        ignore=("projected_win","projectedWin","advised","forecast")
    else:
        s=row;selected=("ids","picked");ignore=()
    state={k:v for k,v in s.items() if k not in selected and k not in ignore}
    choice={k:s.get(k) for k in selected}
    return s["seat"],s["turn"],state,choice


def compare(a,b,pa,pb,seat):
    # A natural fork counts only when prefix observations, prompt IDs, raw
    # and learned choices are identical until a real solver intervention.
    n=0
    for j,(x,y) in enumerate(zip(a,b)):
        owner,t,z,u=unpack(x);owner2,t2,w,v=unpack(y)
        if z!=w or owner!=owner2 or t!=t2:return "state_drift",j,t
        if owner==seat:
            if n>=min(len(pa),len(pb)):return "missing_choice",j,t
            left,right=pa[n],pb[n];n+=1
            if left[:4]!=right[:4]:return "policy_drift",j,t
            if u!=v:
                if not (right[-1] and right[4]!=left[4] and right[4]==v["picked"] and left[4]==u["picked"]):
                    return "not_assisted",j,t
                return "assisted",j,t
        if u!=v:return "opponent_drift",j,t
        if any(x.get(k)!=y.get(k) for k in ("after","active_after","terminal","turn_after","product")):
            return "engine_drift",j,t
    return ("identical" if len(a)==len(b) else "length_drift"),len(a),None


def fish(rows,seat,choices):
    for event in rows:
        x=event.get("stamp",{})
        if x.get("seat")!=seat or x.get("kind")!="FuseCards":continue
        ids=set(x.get("forecast") or ())&FORMS.keys()
        if len(ids)<2 or event.get("product") not in ids:continue
        s=x["position"];board=s["field"]
        foe=tuple(sorted(tuple(a[1:]) for a in board if a[2]==0))
        own=tuple(sorted(tuple(a[1:]) for a in board if a[2]==1))
        pressure=sum(a[2] for a in foe)
        menu=tuple(sorted(ids));state=(x["turn"],x["pp"],x["bonus"],x["combo"],s["life"],
             tuple(sorted((card,cost) for _,card,cost in x["hand"])),own,menu)
        choices[state].append(((foe,x["hp"]),event["product"],pressure))


def certify(a,b):
    p,g,t,raw=read(a);q,f,r,adv=read(b)
    if p["solver"]!=0 or q["solver"]<=0 or g.keys()!=f.keys():raise ValueError("bad arms")
    controls=("clock","schedule","release_threshold") if "clock" in p or "clock" in q else ("threshold",)
    for k in ("seed","script","bridge","engine","actor","options","bank",*controls):
        if p[k]!=q[k]:raise ValueError("different public contract "+k)
    table=defaultdict(Counter);deviations=Counter();witness=[];choices=defaultdict(list)
    for gid in sorted(g):
        left=g[gid];right=f[gid];seat=left["lseat"]
        if any(left[k]!=right[k] for k in ("lseat","deck0","deck1","first","shuffle","i")):
            raise ValueError("deal mismatch")
        k=left["deck"+str(seat)]
        counts=table[str(k)]
        counts["games"]+=1
        if not left["known"] or not right["known"]:
            counts["unknown"]+=1;continue
        x,y=t[gid],r[gid]
        if k==13:fish(x,seat,choices)
        kind,j,turn=compare(x,y,raw[gid],adv[gid],seat)
        deviations[kind]+=1
        if kind!="assisted" and kind!="identical":
            counts["unmatched"]+=1;continue
        win=left["winner"]==seat
        peer=right["winner"]==seat
        counts["bare_wins"]+=int(win)
        counts["assisted_wins"]+=int(peer)
        counts["wins_added"]+=int(peer and not win)
        counts["wins_lost"]+=int(win and not peer)
        if kind=="identical":counts["identical"]+=1
        if k not in (8,12,13):continue
        score,m=inspect(left,seat,x)
        for name in ("plannedFull","pureFull","full","chainTenWin"):counts["bare_"+name]+=score[name]
        if kind!="assisted":continue
        counts["forks"]+=1
        # An opponent's response or a later turn is not a witnessed one-turn
        # finisher at the divergence, even if it eventually wins.
        last=y[-1].get("stamp")
        if not peer or not last or last["turn"]!=turn or last["seat"]!=seat or not y[-1]["terminal"]:continue
        mc,desc=inspect(right,seat,y)
        counts["same_turn_verified"]+=1
        counts["same_turn_corrected_loss"]+=int(not win)
        special=[z for z in ("plannedFull","pureFull","mixedFull","full","chainTenWin") if mc[z]]
        for z in special:counts["witness_"+z]+=1
        if special:
            witness.append(dict(game=gid,seat=seat,deck=k,first_override=j,turn=turn,
                         unassisted_win=win,observed=special,detail=desc))
    groups=[v for v in choices.values() if len({u[0] for u in v})>1]
    varied=[v for v in groups if len({u[1] for u in v})>1]
    return dict(protocol="paired naturally reached prefix; witnessed same-turn assisted win only; all other searches inconclusive",
        seed=p["seed"],bare=a.name,assisted=b.name,hash=p["options"],budget=q["solver"],compared=len(g),
        deviations=dict(deviations),decks={k:dict(v) for k,v in table.items()},witness=witness,
        fish={"same_public_resources_and_menu_varying_opposition":len(groups),
              "different_selected_product":len(varied),"scope":"descriptive, different public histories possible"})


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("left","right","out"):p.add_argument("--"+k,type=Path,required=True)
    c=p.parse_args()
    d=certify(c.left,c.right)
    c.out.write_text(json.dumps(d,ensure_ascii=False,indent=1)+"\n")
    print(d["deviations"],d["fish"])
    for k in ("8","12","13"):print(k,d["decks"][k])

