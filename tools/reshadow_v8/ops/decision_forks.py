"""Recover ordinary self-play decision forks before either outcome.
A contrast requires identical traces through the entire prefix from T0
and identical public actor state at the divergence. Every forced treatment
is compared to the natural sibling action; later events are labels only.
"""
import argparse,json,gzip
from pathlib import Path
from collections import Counter,defaultdict
from concurrent.futures import ProcessPoolExecutor
from itertools import groupby
import numpy as np
from wave import save,sha,semantics,V8RuleBank

KINDS=("PlayCard","EngageAmulet","FuseCards","Evolve","SuperEvolve","UseExtraPp","Attack","EndTurn")
KIND={k.lower():i for i,k in enumerate(KINDS)}

def capture(src):
    arena=src/"arena"
    p=json.loads((src/"protocol.json").read_text())
    d=json.loads((arena/"design.json").read_text())
    if (p["split"]!="train" or d["mode"]!="frontier" or d.get("revisit") or d["offset"] or d["train_cells"]!=272
            or d["count"]!=p["roots"] or d["seed"]!=p["seed"] or d["siblings"]!=p["branches"]):
        raise ValueError("natural training only")
    assign=json.loads((src/"programs.json").read_text())["seat"]
    games={x["id"]:x for x in map(json.loads,(arena/"games.jsonl").open())}
    b=p["branches"]
    def key(t):return t["game"] if "game" in t else t["stamp"]["i"]*b+t["stamp"]["lseat"]
    pending=defaultdict(dict);finished=set();out=[];count=Counter()
    path=arena/"private_steps.jsonl.gz"
    with gzip.open(path,"rb") as f:
        for j,seq in groupby(map(json.loads,f),key):
            i,a=divmod(j,b)
            if i in finished or a in pending[i]:raise ValueError("duplicate")
            pending[i][a]=[r.get("stamp",r) for r in seq]
            if len(pending[i])<b:continue
            series=pending.pop(i);finished.add(i)
            if not all(games[b*i+k]["known"] for k in series):count["unknown"]+=1;continue
            seat=assign[i]
            for k,rows in series.items():
                if sum("kind" in q for q in rows)!=games[b*i+k]["step"]:raise ValueError("missing moves")
            groups=[list(sorted(series))]
            for n in range(max(map(len,series.values()))):
                children=[]
                for group in groups:
                    rows={k:series[k][n] for k in group if n<len(series[k])}
                    split=defaultdict(list)
                    for k,r in rows.items():
                        split[(r["seat"],r["turn"],r.get("prompt"),r["picked"])].append(k)
                    children.extend(family for family in split.values() if len(family)>1)
                    if len(split)<2:continue
                    choices=sorted(split.values(),key=lambda z:z[0])
                    s=rows[choices[0][0]]
                    if s["seat"]!=seat or "kind" not in s:continue
                    check=("seat","turn","legal","hp","pp","maxpp","bonus","combo","hand","position","playable")
                    if any(s[key]!=r.get(key) for r in rows.values() for key in check):
                        count["drift"]+=1;continue
                    hand=s["hand"];board=s["position"]["field"]
                    if len(hand)>12 or len(board)>12:count["overflow"]+=1;continue
                    view=[s["position"]["life"],s["hp"],s["pp"],s["maxpp"],s["bonus"],s["combo"],len(hand),len(board)]
                    tokens=[k for _,k,_ in hand];cost=[v for _,_,v in hand]
                    field=[v for _,c,w,t,h,g in board for v in (c,w,t,h,g)]
                    obs=view+tokens+[0]*(12-len(hand))+cost+[0]*(12-len(hand))+field+[0]*(60-len(field))
                    def record(family):
                        r=rows[family[0]];kind=KIND.get(r["kind"].lower())
                        if kind is None:count["unsupported"]+=1;return
                        def mean(x):return sum(x)/len(x)
                        value=mean([.5 if games[b*i+k]["winner"]==-2 else int(games[b*i+k]["winner"]==seat) for k in family])
                        subject=r.get("card") or 0
                        return [family[0],kind,subject,r["cost"],int(r.get("target_zone")=="Leader"),len(r.get("mats") or [])],value
                    current=record(choices[0])
                    if current is None:continue
                    left,value=current
                    for groupB in choices[1:]:
                        alt=record(groupB)
                        if alt is None:continue
                        right,payoff=alt
                        if left[1:]==right[1:]:count["same_projection"]+=1;continue
                        out.append(([i,seat,n,s["turn"],*left,*right],obs,[value,payoff]))
                groups=children
                if not groups:break
    if pending or len(finished)!=len(assign):raise ValueError("incomplete archives")
    return dict(src=src.name,seed=p["seed"],rules=d["rules"],roster=d["roster"],pairs=len(out),excluded=count,sha=sha(path)),out

def run(c):
    c.out.mkdir();bank=V8RuleBank.from_json(c.bank)
    tab=c.out/"semantics.bin";semantics(tab,bank)
    table=np.fromfile(tab,dtype=[("id","<i4"),("role","<f4",(96,))],offset=8)
    roles=table["role"][:,:32].astype("f2")
    if not (np.diff(table["id"])>0).all():raise ValueError("public lookup")
    def tok(a):
        pos=np.searchsorted(table["id"],a)
        ok=(pos<len(roles))&(table["id"][np.minimum(pos,len(roles)-1)]==a)
        if ((~ok)&(a!=0)).any():raise ValueError("missing semantics")
        return np.where(ok,pos+1,0)
    groups=[];data=[]
    with ProcessPoolExecutor(max_workers=4) as pool:
        for j,(group,roster) in enumerate(pool.map(capture,c.sources)):
            if group["rules"]!=bank.rules_hash or any(x["seed"]==group["seed"] or x["roster"]!=group["roster"] for x in groups):
                raise ValueError("incompatible samples")
            groups.append(group)
            data.extend([([j,*stamp],features,outcome) for stamp,features,outcome in roster])
            save(c.job/"public.json",dict(phase="collect",generation=81,roots=j+1,requested=len(c.sources),steps=len(data)))
            print("FORKS",group["src"],len(roster),group["excluded"],flush=True)
    stamps,obs,sc=map(np.asarray,zip(*data))
    obs[:,8:20]=tok(obs[:,8:20]);obs[:,32::5]=tok(obs[:,32::5])
    stamps[:,[7,13]]=tok(stamps[:,[7,13]])
    f=c.out/"contrasts.npz"
    np.savez_compressed(f,meta=stamps.astype("i4"),state=obs.astype("i4"),score=sc.astype("f"),roles=roles)
    d=sc[:,1]-sc[:,0];cells={}
    for name,k in KIND.items():
        use=stamps[:,6]==k
        cells[name]=dict(n=int(use.sum()),gain=int((d[use]>0).sum()),loss=int((d[use]<0).sum()))
    s=dict(split="train",code=sha(__file__),data=sha(f),groups=groups,rules=bank.rules_hash,count=len(data),
        reference=cells,gains=int((d>0).sum()),losses=int((d<0).sum()),by_origin=len(set(map(tuple,stamps[:,:2]))))
    save(c.out/"summary.json",s);print("FORK TOTAL",s["by_origin"],s["count"],s["gains"],s["losses"],cells,flush=True)
    save(c.job/"public.json",dict(phase="done",generation=81,roots=len(groups),requested=len(groups),steps=len(data)))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for item in ("job","out","bank"):p.add_argument("--"+item,type=Path,required=True)
    p.add_argument("--sources",nargs="+",type=Path,required=True)
    run(p.parse_args())

