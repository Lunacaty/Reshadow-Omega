"""Align the new four-cell speculative quotes to actual pre-choice tensors.
Never use quote futures at inference, equate them with training game outcomes
or treat the advantage of an exclusive teacher as the first action's value.
"""
from bisect import bisect_left,bisect_right
from collections import Counter,defaultdict
from pathlib import Path
import argparse,gzip,hashlib,json
from .bridge_fit import ROSTER

def read(p):return json.loads(p.read_bytes())
def file_sha(p):
    with p.open("rb")as f:return hashlib.file_digest(f,"sha256").hexdigest()

def align(candidates,quotes):
    """Retain only quotes whose position is forced even with duplicate menus."""
    if not quotes:return []
    def qkey(q):
        ok=bool(q["promote"])
        return (q["turn"],q["original"],q["choice"]if ok else q["original"],
                q["basis"]if ok else "quote-veto")
    first=[];last=[];p=-1
    for q in quotes:
        ix=candidates.get(qkey(q),[])
        j=bisect_right(ix,p)
        if j==len(ix):raise ValueError("quote not on an actually exercised menu")
        p=ix[j];first.append(p)
    p=10**9
    for q in reversed(quotes):
        ix=candidates.get(qkey(q),[])
        j=bisect_left(ix,p)-1
        if j<0:raise ValueError("quote order is not causal")
        p=ix[j];last.append(p)
    return [x if x==y else None for x,y in zip(first,reversed(last),strict=True)]

def receipt(q):
    if not q.get("split") or q["split"]=="unknown":return None
    keys=("old","without_next_plan","with_same_plan","choice_world")
    x=[[t for t in q[k]]for k in keys]
    if any(len(c)!=2 or any(not v["done"] or
           not 0<=v["value"]<=1 or v["terminal"] not in (-1,0,1) for v in c)for c in x):
        raise ValueError("incomplete four-arm ground truth")
    def delta(i,j):return [a["value"]-b["value"]for a,b in zip(x[i],x[j],strict=True)]
    policy=delta(1,0);joint=delta(3,2);interaction=[b-a for a,b in zip(policy,joint,strict=True)]
    return dict(policy_diff=policy,joint_diff=joint,interaction=interaction,split=q["split"],
        depth=q["horizon"],terminal_witnesses=sum(all(t["terminal"]!=0 for t in cell)for cell in x))

def collect(root,seal):
    if root.resolve()!=root or file_sha(root/"outcome.json")!=seal:raise ValueError("unsealed trial")
    d=read(root/"outcome.json");p=read(root/"wave/protocol.json")
    if p["split"]!="train"or p["seed_domain"]!=0 or p["roster_sha256"]!=ROSTER or not all(
           p.get(k,False)for k in ("quote_isolate","quote_horizon","route_quote","route_slate")):
        raise ValueError("wrong training domain or missing factorial arms")
    for f in ("wave/protocol.json","wave/wave_accounting.json","wave/public_lines.jsonl.gz","episodes.json"):
        q=root/f;assert q.resolve()==q and file_sha(q)==d["sha"][f]
    src={(x["parent"],x["role"]):x["quote"]for x in read(root/"wave/wave_accounting.json")["axis_rows"] if x["role"]==6}
    if len(src)!=d["parents"] or len(src)!=d["stats"]["resolved"]+d["stats"]["quarantined"]+d["stats"]["unresolved"]:
        raise ValueError("unaccounted parents")
    fact={q["parent"]:q for q in read(root/"episodes.json")}
    count=Counter();samples=[];used=set()
    with gzip.open(root/"wave/public_lines.jsonl.gz","rt",encoding="utf8")as f:
        for line in f:
            r=json.loads(line);i=r["parent"]
            if r["role"]!=6 or i not in fact:continue
            if i in used:raise ValueError("duplicate root tape")
            used.add(i);x=src[i,6]
            if not x["isolate"]:raise ValueError("missing causal quote")
            q=x["instances"];menu=defaultdict(list);pos=[]
            for rec in r["rows"]:
                b=rec["b"]
                if b["legal"]<=1:continue
                j=len(pos);pos.append(b)
                menu[b["turn"],b["raw"],b["pick"],b["why"]].append(j)
            ix=fact[i]["arms"][1]["ids"]
            if len(pos)!=len(ix):raise ValueError("lost tensor pointer")
            for k,t in zip(align(menu,q),q,strict=True):
                z=receipt(t)
                if not z:continue
                count["complete"]+=1
                if k is None:
                    count["ambiguous"]+=1;continue
                if not 0<=t["choice"]<pos[k]["legal"]:raise ValueError("label out of menu")
                count[z["split"]]+=1
                count["two_positive_direct"]+=min(z["policy_diff"])>.025
                count["two_negative_direct"]+=max(z["policy_diff"])<-.025
                count["two_positive_joint"]+=min(z["joint_diff"])>.025
                count["joint_only"]+=min(z["joint_diff"])>.025 and max(z["policy_diff"])<=.025
                samples.append(dict(**z,step=ix[k],parent=i,turn=t["turn"],base=t["original"],
                         option=t["choice"],legal=pos[k]["legal"],played=t["promote"],
                         actual_outcomes=fact[i]["scores"]))
    if len(used)!=len(fact):raise ValueError("missing action tape")
    return dict(count),samples

def selftest():
    a=dict(turn=1,original=0,choice=1,basis="bound-probe",promote=True)
    b=dict(turn=2,original=3,choice=4,basis="bound-test",promote=False)
    ix={(1,0,1,"bound-probe"):[0,2],(2,3,3,"quote-veto"):[1,3]}
    assert align(ix,[a,b])==[None,None]
    assert align(ix,[a,b,a])==[0,1,2]
    cell=lambda p:dict(done=True,terminal=0,value=p)
    z=dict(split="recoverable-without-plan",horizon=3,old=[cell(.2),cell(.45)],
           without_next_plan=[cell(.6),cell(.45)],with_same_plan=[cell(.7),cell(.35)],
           choice_world=[cell(.6),cell(.8)])
    y=receipt(z)
    assert abs(y["policy_diff"][0]-.4)<1e-9 and y["policy_diff"][1]==0
    assert y["joint_diff"][0]<0 and y["joint_diff"][1]>0
    print("exact menu identity and credit separation OK",flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--source",type=Path);p.add_argument("--seal")
    p.add_argument("--output",type=Path);p.add_argument("--selftest",action="store_true");a=p.parse_args()
    if a.selftest:selftest()
    else:
        stats,rows=collect(a.source.resolve(),a.seal)
        print(json.dumps(dict(stats=stats,source=a.seal,rows=len(rows))))
        if a.output:
            with a.output.open("x",encoding="utf8")as f:json.dump(dict(stats=stats,rows=rows,source=a.seal),f)
