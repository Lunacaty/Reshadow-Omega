"""Post-hoc physical continuity, separate from choice-model labels.
A learned refusal while playable is not necessarily a full turn held.
This measures each subsequent threshold on the same identity.
"""
from pathlib import Path
import io,gzip,itertools,json,tarfile,argparse
from collections import Counter
import numpy as np


def audit(path,tag):
    result=Counter();cases=[]
    with tarfile.open(path) as t:
        def read(member):return t.extractfile(tag+"/"+member)
        protocol=json.load(read("protocol.json"))
        if protocol.get("split")!="evaluation only" or not protocol.get("same_source"):
            raise ValueError("expected held-out same-source transaction archive")
        games={j["id"]:j for j in map(json.loads,read("arena/games.jsonl"))}
        z=np.load(io.BytesIO(read("decisions.npz").read()),allow_pickle=False)['fields']
        eligible=set(z[z[:,10]>0,0].astype(int).tolist())
        with gzip.GzipFile(fileobj=read("arena/private_steps.jsonl.gz")) as ev:
            def key(x):return x["game"] if "game" in x else 2*x["stamp"]["i"]+x["stamp"]["lseat"]
            for i,seq in itertools.groupby(map(json.loads,ev),key):
                if i not in eligible:continue
                rows=z[z[:,0]==i]
                src=target=first=None
                record=dict(game=i,deck=games[i]["deck"+str(i%2)],won=games[i]["winner"]==i%2)
                for q,r in zip(rows,[r for r in seq if r.get("stamp",r)["seat"]==i%2],strict=True):
                    a=r.get("stamp",r)
                    if a["turn"]!=q[1] or a["picked"]!=q[4]:raise ValueError("trace mismatch")
                    if "stamp" not in r:continue
                    if q[5]:
                        src=a.get("src");target=r.get("product")
                        record.update(product=target,created=a["turn"])
                    if src is None or target is None:continue
                    same=any(h[0]==src and h[1]==target for h in a["hand"])
                    if q[10] and same and src in a["playable"] and first is None:
                        first=a["turn"];record["refused"]=first
                    if first is None:continue
                    if not same:break
                    if a["kind"]=="EndTurn" and a["turn"]==first:
                        record["inHandAtPass"]=True
                        if src in a["playable"]:record["stillPlayable"]=True
                    if a["turn"]>first:
                        record.setdefault("again",a["turn"])
                        if a["kind"]=="PlayCard" and a.get("src")==src:record["spent"]=a["turn"]
                        if a["kind"]=="FuseCards" and src in (a.get("mats") or []):record["material"]=a["turn"]
                cases.append(record)
                result["deferred"]+=1
                for keyname in ("refused","inHandAtPass","stillPlayable","again","spent","material"):
                    if keyname in record:result[keyname]+=1
    return dict(tag=tag,counts=dict(result),cases=sorted(cases,key=lambda a:a["game"]))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--archive",type=Path,required=True);p.add_argument("--tag",required=True)
    p.add_argument("--out",type=Path,required=True);c=p.parse_args()
    report=audit(c.archive,c.tag)
    with c.out.open("x",encoding="utf8") as f:json.dump(report,f,indent=2)
    print(report["counts"])
    print([r for r in report["cases"] if "spent" in r or "material" in r])

