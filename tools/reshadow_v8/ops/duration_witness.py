"""Private paired evidence, never imported by policy/training."""
from pathlib import Path
from collections import Counter,defaultdict
from itertools import groupby
import argparse,json,gzip
import numpy as np
from skill_witness import inspect
from wave import sha,save


def canonical(e):
    a=e.get("stamp",e)
    skip={"game","i","lseat","forecast","advised","projectedWin","projected_win"}
    move={"picked","card","src","target","target_zone","mats","ids","kind","cost"}
    return {k:v for k,v in a.items() if k not in skip|move},{k:v for k,v in a.items() if k in move}


def audit(root):
    protocol=json.loads((root/"protocol.json").read_text())
    result=json.loads((root/"summary.json").read_text())
    plan=json.loads((root/"assignment.json").read_text())
    if protocol["split"]!="evaluation only" or sha(root/"assignment.json")!=protocol["assignment"]:
        raise ValueError("not sealed")
    if sha(root/"arena/games.jsonl")!=result["receipt"] or sha(root/"pins.npz")!=result["tape"]:
        raise ValueError("missing receipts")
    g={r["id"]:r for r in map(json.loads,(root/"arena/games.jsonl").open())}
    with np.load(root/"pins.npz",allow_pickle=False) as d:
        tape=d["actions"]
        deposits={int(w[0]):int(w[4]) for w in d["candidates"] if w[4]>0}
    seats=plan["seat"]
    counts=defaultdict(Counter);examples=[];pairs=Counter()
    def index(e):return e["game"] if "game" in e else 2*e["stamp"]["i"]+e["stamp"]["lseat"]
    stash={};trades=[]
    with gzip.open(root/"arena/private_steps.jsonl.gz","rt") as stream:
        for gid,items in groupby(map(json.loads,stream),index):
            rows=list(items);u=gid//2;seat=seats[u]
            if gid not in (plan["active"][u],plan["base"][u]):raise ValueError("assignment")
            tag="new" if gid==plan["active"][u] else "anchor"
            deck=g[gid]["deck"+str(seat)]
            if sum("stamp" in e for e in rows)!=g[gid]["step"]:raise ValueError("missing actions")
            if deck in (8,12,13):
                stats,details=inspect(g[gid],seat,rows)
                counts[f"{tag}/{deck}"].update(stats)
                if tag=="new" and gid in deposits:counts[f"{tag}/{deck}"]["pinned"]+=1
                examples.extend(dict(side=tag,game=gid,seat=seat,deck=deck,won=g[gid]["winner"]==seat,**event)
                                for event in details)
            if (gid^1) not in stash:
                stash[gid]=rows;continue
            other=stash.pop(gid^1)
            left,right=(rows,other) if tag=="new" else (other,rows)
            active=plan["active"][u];ctrl=plan["base"][u]
            pairs["total"]+=1
            d=next((j for j,(x,y) in enumerate(zip(left,right)) if canonical(x)!=canonical(y)),None)
            if d is None:
                pairs["same" if len(left)==len(right) and active not in deposits else "unknown"]+=1
                continue
            curr,move=canonical(left[d]);ref,old=canonical(right[d])
            if active not in deposits or curr!=ref or old.get("kind")!="PlayCard" or curr["seat"]!=seat:
                pairs["unknown"]+=1;continue
            pairs["matched"]+=1
            src=old["src"];product=old["card"]
            now=curr["turn"]
            r=dict(game=active,seat=seat,deck=deck,turn=now,duration=deposits[active],
                   defended=product,redirect=move.get("kind"),free=src in curr["zero"],
                   won=g[active]["winner"]==seat,reference_won=g[ctrl]["winner"]==seat)
            for ev in left[d:]:
                a=ev.get("stamp")
                if a is None or a["seat"]!=seat:continue
                if not any(row[0]==src and row[1]==product for row in a["hand"]):break
                lag=a["turn"]-now
                if a["kind"]=="EndTurn" and src in a["playable"]:r["passed"]=True
                if lag>0:r["held"]=lag
                if a["kind"]=="PlayCard" and a.get("src")==src:r["spent"]=lag
                if src in (a.get("mats") or []):r["material"]=lag
            trades.append(r)
            for k in ("free","passed","held","spent","material"):
                if r.get(k):pairs[k]+=1
    if stash or pairs["total"]!=result["deals"]:raise ValueError("unmatched physical games")
    return dict(scope="paired physical starts, same observed prefix and different action. Forecast-only fields omitted. Only active side receives projected menus; raw controls lack forecast opportunity counts.",
               diagnostics=dict(counts),examples=examples,consistency=dict(pairs),changed=trades,
               receipt=sha(root/"summary.json"))


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--input",type=Path,required=True);p.add_argument("--out",type=Path,required=True)
    c=p.parse_args();w=audit(c.input);save(c.out,w)
    print("MATCHED",w["consistency"])
    for k,v in w["diagnostics"].items():print(k,v)

