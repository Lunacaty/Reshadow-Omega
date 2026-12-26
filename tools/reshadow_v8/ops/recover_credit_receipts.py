"""Aggregate immutable R39 data after late recorder schema failure.
No inference or gameplay; never manufacture discarded actor inputs.
"""
from pathlib import Path
import sys,json,hashlib
from collections import Counter
import numpy as np
d=Path(sys.argv[1])
sha=lambda rel:hashlib.sha256((d/rel).read_bytes()).hexdigest()
load=lambda rel:json.loads((d/rel).read_text())
p,a,b=load("protocol.json"),load("assignment.json"),load("arena/design.json")
if p["split"]!="train" or not b["turn_credit"] or sha("assignment.json")!=p["assignment"]:
    raise ValueError("training receipt required")
runs={q["id"]:q for q in map(json.loads,(d/"arena/games.jsonl").open())}
with np.load(d/"moves.npz",allow_pickle=False) as q:
    incoming=q["inquiry"]
    panel=q["draw"]
assert len(runs)==2*p["count"] and len(incoming)==sum(len(r["ballot"]["reviews"]) for r in runs.values())
t=Counter()
effect=Counter()
arms=6 if p["portfolio"] else 4
def opposed(y):return 1 in y and -1 in y
for x,y,seat in zip(a["active"],a["base"],a["seat"]):
    l,r=runs[x],runs[y]
    assert l["known"] and r["known"] and l["lseat"]==seat and (x^1)==y and not r["ballot"]["reviews"]
    assert all(l[k]==r[k] for k in ("shuffle","first","deck0","deck1")) and np.array_equal(panel[x],panel[y])
    def score(w):return .5 if w==-2 else int(w==seat)
    def verdict(w):return None if w in (None,-1) else int(score(w)*2)-1
    left=score(l["winner"]);right=score(r["winner"])
    effect.update(pairs=1,active_wins=int(left==1),active_draws=int(left==.5),control_wins=int(right==1),
        control_draws=int(right==.5),net=left-right,gains=int(left>right),losses=int(left<right))
    for v in l["ballot"]["reviews"]:
        w=v["credit_world"];assert w in (0,1,2) and len(v["finished"])==3*arms
        take=slice(w*arms,(w+1)*arms)
        for i,(o,f) in enumerate(zip(v["terminals"],v["finished"])):
            if i//arms!=w or o is not None:assert o==f
        before=list(map(verdict,v["terminals"][take]));after=list(map(verdict,v["finished"][take]))
        t.update(requests=1,priced=before.count(None),unknown=after.count(None),opposed_at_vote=int(opposed(before)),
                 opposed_after=int(opposed(after)),new=int(not opposed(before) and opposed(after)))
        if None in after:continue
        a0,b0,a1,b1,a2,b2=after
        t.update(complete=1,launch=int(a0!=b0),continuation=int(len({a0,a1,a2})>1),
                 combo_only=int(a0==b0==a1==a2 and (b1>a0 or b2>a0)),interaction=int((b1-a1!=b0-a0) or (b2-a2!=b0-a0)),
                 rescue=int(max(after)>a0),adopt_rescue=int(after[v["program"]]>a0),cost=int(after[v["program"]]<a0))
s=dict(source="posthoc only: sealed physical results and sampled terminal verdicts",trainable=False,
       observations="unrecoverable; not used for training",receipt=sha("arena/games.jsonl"),trace=sha("moves.npz"),all_effect=effect,completion=t)
print(s)
with (d/"summary.json").open("x") as f:json.dump(s,f,indent=2)

