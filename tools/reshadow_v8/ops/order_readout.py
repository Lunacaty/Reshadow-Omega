"""Count physical order reversals after play. No outputs go to the learner."""
from pathlib import Path
import argparse
from collections import Counter
import gzip
import json
from itertools import groupby
import numpy as np
from program_readout import trace_id


def audit(root):
    folder=root/"arena"
    games={r["id"]:r for r in map(json.loads,(folder/"games.jsonl").open())}
    with np.load(root/"order.npz",allow_pickle=False) as q:
        active=q["active"]
        turns=q["turn"]
        starts=q["start"]
        finish=q["finish"]
        delta=q["delta"]
    items={}
    def object_id(x):
        return (x.get("src"),x.get("card")) if x.get("kind")=="PlayCard" else None
    with gzip.open(folder/"private_steps.jsonl.gz","rb") as log:
        for k,records in groupby(map(json.loads,log),trace_id):
            if turns[k]==0:continue
            seat=games[k]["lseat"]
            choices=[r["stamp"] for r in records if "stamp" in r and r["stamp"]["seat"]==seat]
            first=choices[starts[k]-1]
            if first["turn"]!=turns[k] or not object_id(first):
                raise ValueError("unknown order origin "+str(k))
            second=choices[finish[k]-1] if finish[k]>0 else {}
            items[k]=(object_id(first),object_id(second))
    metrics={}
    for i,a in enumerate(active):
        if turns[a]==0:continue
        b=a^1
        x,y=items[a]
        u,v=items[b]
        if x==u:raise ValueError("same physical opening")
        kind=("exact" if y==u and v==x else "different_copy" if y and v else
              "AB_only" if v else "BA_only" if y else "neither")
        row=metrics.setdefault(kind,Counter())
        row.update(dict(n=1,reverse_better=int(delta[i]>0),forward_better=int(delta[i]<0),
                        net=float(delta[i])))
    return metrics


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("root",type=Path)
    p.add_argument("--out",type=Path,required=True)
    c=p.parse_args()
    obj=audit(c.root)
    with c.out.open("x",encoding="utf8") as f:json.dump(obj,f,indent=1)
    print(obj)
