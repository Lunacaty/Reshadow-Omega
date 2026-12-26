"""Outcome-only rescue of a completed self-play archive after a failed
decision-key equality check. Never reconstruct a missing control choice,
lift term, research bucket or training pair from realized results.
"""
import gzip,json,hashlib,argparse
from itertools import groupby
from collections import Counter,defaultdict
from pathlib import Path
from skill_witness import inspect
from wave import save,sha

def recover(d,target):
    if (d/"summary.json").exists() or (d/"decisions.npz").exists():raise ValueError("use normal seal")
    p=json.loads((d/"protocol.json").read_text());m=json.loads((d/"programs.json").read_text())
    if p["split"]!="train" or p["programs"]!=sha(d/"programs.json"):raise ValueError("protocol mismatch")
    n=p["roots"];b=p["branches"];a=d/"arena";games={g["id"]:g for g in map(json.loads,(a/"games.jsonl").open())}
    if set(games)!=set(range(n*b)):raise ValueError("missing outcomes")
    for i in range(n):
        if len({tuple(games[j][k] for k in ("first","deck0","deck1","i","shuffle")) for j in range(i*b,(i+1)*b)})!=1:
            raise ValueError("unmatched opening")
    def key(u):return u["game"] if "game" in u else u["stamp"]["i"]*b+u["stamp"]["lseat"]
    log=a/"private_steps.jsonl.gz"
    groups=defaultdict(Counter);seen=set();witness=[];prefix=defaultdict(set)
    with gzip.open(log,"rb") as f:
        for j,events in groupby(map(json.loads,f),key):
            g=games[j];i,arm=divmod(j,b);seat=m["seat"][i];deck=g["deck"+str(seat)]
            rows=list(events)
            if j in seen or sum("stamp" in x for x in rows)!=g["step"]:raise ValueError("missing trace")
            seen.add(j)
            digest=hashlib.sha256()
            for row in rows:
                x=row.get("stamp",row)
                if x["seat"]==seat and x["turn"]>=m["start"][i]:break
                digest.update(str((x["seat"],x["turn"],x["legal"],x["picked"])).encode())
            prefix[i].add(digest.digest())
            groups[f"{arm}/all"].update(n=1,w=int(g["winner"]==seat),draw=int(g["winner"]==-2),unknown=int(not g["known"]))
            if deck in (8,12,13):
                s,w=inspect(g,seat,rows)
                groups[f"{arm}/{deck}"].update(s)
                for v in w:
                    if v["type"]!="choice":witness.append(dict(game=j,opening=i,arm=arm,seat=seat,winner=g["winner"],**v))
    if set(games)!=seen:raise ValueError("incomplete rows")
    cohorts=[dict(groups[f"{j}/all"]) for j in range(b)]
    diff=sum(len(s)>1 for s in prefix.values())
    print("MARGINAL",cohorts,"prefix difference",diff,flush=True)
    save(target,dict(scope="outcomes only; pre-action case agreement failed; never use as paired targets",
        counts=groups,witnesses=witness,programs=p["programs"],log=sha(log),games=sha(a/"games.jsonl"),
        mismatched_history=diff,n=n*b))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for s in ("input","out"):p.add_argument("--"+s,type=Path,required=True)
    c=p.parse_args();recover(c.input,c.out)

