"""Train-only reasoned counterfactuals. All arms compared; no post-hoc winner mining."""
from .bundle_bank import ARMS,TWIN,MASK
from pathlib import Path
from collections import Counter,defaultdict
import gzip
import numpy as np

class Book:
    def __init__(self,path):
        self.file=gzip.open(Path(path)/"timing_visible.gz","xb",compresslevel=3)
        self.rows=[]
    def __enter__(self):return self
    def __exit__(self,*exc):self.file.close()
    def observe(self,key,options,natural,arrays):
        p,r,s,t=key
        logits=arrays[-1];n=len(logits)
        if p<0 or r not in MASK or s!=0 or t<1 or n<2 or len(options)!=4 or (
            len(arrays)!=14 or len(arrays[6])!=n or not np.isfinite(logits).all() or
            int(logits.argmax())!=natural):
            raise ValueError("unbound public decision")
        if r==5:
            if (options[0]!=natural or options[1]!=np.argsort(-logits,kind="stable")[1] or
                    not 0<=options[2]<n or options[2]!=options[3] or natural==options[2]):
                raise ValueError("stale first menu")
        elif MASK[r]!=3 or options[1:]!=[-1]*3 or not 0<=options[0]<n or options[0]==natural:
            raise ValueError("unexpected subsequent edit")
        for a in arrays:np.save(self.file,np.ascontiguousarray(a),allow_pickle=False)
        self.rows.append([p,r,t,natural,*options])
    def seal(self,r):
        if not self.file.closed:raise ValueError("unfinished tape")
        return join(r.cost,self.rows,[[z["parent_id"],z["arm_role"],z["score"] if z["score"] in (0,.5,1) else None] for z in r.finished])

def join(cost,links,terms):
    n=cost["complete_prefix"]
    if any(cost[k] for k in ("fork_fallbacks","deferred_tactics","scheduled_transitions","uniform_transitions",
                              "market_count","virtual_queries")):
        raise ValueError("foreign intervention")
    roots={};steps=defaultdict(list);ends=defaultdict(dict);meta=defaultdict(dict)
    for j,(p,r,t,old,*moves) in enumerate(links):
        if not 0<=p<n or r not in MASK or t<1 or len(moves)!=4:raise ValueError("bad frame")
        if r==5:
            if p in roots or t>12 or moves[0]!=old or min(moves)<0 or old in moves[1:] or moves[2]!=moves[3]:
                raise ValueError("bad root")
            roots[p]=j
            continue  # the common split is not an edit on the unmodified arm
        elif p not in roots or MASK[r]!=3 or moves[0]<0 or moves[0]==old or moves[1:]!=[-1]*3:
            raise ValueError("unbound continuation")
        steps[p,r].append(j)
    for p,r,z in terms:
        if not 0<=p<n or r not in MASK or r in ends[p] or z not in (None,0,.5,1):raise ValueError("bad result")
        ends[p][r]=z
    for item in cost["bundle_rows"]:
        p,r=item["parent"],item["role"]
        if p not in roots or r not in MASK or r in meta[p] or MASK[r]!=item["policy"]:
            raise ValueError("unlinked cost certificate")
        meta[p][r]=item
    stats=defaultdict(Counter);plans=[]
    for p in range(n):
        roles=set(ends[p])
        if p not in roots:
            if roles!={5} or meta[p]:raise ValueError("wrong untouched spine")
            continue
        pair=roles==set(MASK)
        if set(meta[p])!=roles or not pair and roles!=set(ARMS) or any(steps[p,r]for r in MASK if r not in roles):
            raise ValueError("incomplete cross")
        j=roots[p];root=links[j];start=root[2];h=meta[p][5]["root"]
        if not (h["Seat"]==0 and h["Turn"]==start and h["Pick"]==root[3] and
                h["Alt"]==root[6] and h["Runner"]==root[5] and all(0<=x<h["Legal"]for x in root[4:])):
            raise ValueError("wrong first offer")
        if h["Kind"]=="prepare":
            if (not 3<=start<=8 or h["PlainWin"] or h["NewWin"]!=4 or h["FirstHit"] or h["NearHit"]):
                raise ValueError("not a later owner win")
        elif h["Kind"]=="convert":
            if h["PlainWin"] or h["NewWin"]!=4:raise ValueError("unsound conversion")
        elif h["Kind"]=="survive":
            if h["PlainLoss"]!=4 or h["NewLoss"]:raise ValueError("unsound defense")
        else:raise ValueError("unknown route")
        for r,i in meta[p].items():
            if (i["root"]!=h or i["edits"]!=(len(steps[p,r])+1 if MASK[r] else 0) or
                    len(i["steps"])!=len(steps[p,r]) or i["queries"]!=i["agree"]+i["miss"]+len(i["steps"]) or
                    i["queries"]>12 or i["miss"]>1 or (MASK[r]!=3 and i["queries"])):
                raise ValueError("cross-world change or missing edit")
            for k,b in zip(steps[p,r],i["steps"],strict=True):
                if ([p,r,b["Turn"],b["Pick"],b["Alt"]]!=links[k][:5] or
                      not start<=b["Turn"]<=start+int(h["Kind"]=="prepare") or b["Reason"] not in ("prompt","renew")):
                    raise ValueError("unbound continuation")
        tags=["total",h["Kind"],"early" if start<=4 else "late","different" if root[5]!=root[6] else "same",
              "one" if h["FirstHit"]==4 else "changed"]
        if h["Kind"]=="prepare":
            tags.extend(["t"+str(start),
                "followed" if any(a["Turn"]>start for a in meta[p][9]["steps"]) else "released"])
        if keep:=h.get("Kept"):
            if (h["Kind"]!="prepare" or keep["Count"]not in (1,2)or "Tracked"in keep or
                keep["PublicRemainder"]<0 or keep["Costs"]<0 or not keep["Role"]):
                raise ValueError("unbound resource")
            tags.extend(["hold"+str(keep["Count"]),"link:"+keep["Role"]])
            if meta[p][9].get("released"):tags.append("observed_use")
            if meta[p][9].get("retired"):tags.append("retired")
        for tag in tags:stats[tag]["eligible"]+=1
        if any(z is None for z in ends[p].values()):continue
        x=[ends[p][r]for r in ARMS];y=[ends[p][r]for r in TWIN]if pair else None
        plans.append(dict(parent=p,root=j,first=x,other=y,changed={r:steps[p,r]for r in roles if steps[p,r]},kind=h["Kind"]))
        for tag in tags:
            g=stats[tag];g["resolved"]+=1
            for k,name in enumerate(("base","next","once","full")):
                g[name]+=x[k]
                g[name+"_better"]+=int(x[k]>x[0])
                g[name+"_worse"]+=int(x[k]<x[0])
                if pair:
                    g[name+"_joint"]+=(x[k]+y[k])/2
                    g[name+"_both_win"]+=int(x[k]>x[0] and y[k]>y[0])
                    g[name+"_both_lose"]+=int(x[k]<x[0] and y[k]<y[0])
                    g[name+"_reverse"]+=int((x[k]-x[0])*(y[k]-y[0])<0)
            g["modified"]+=int(len(steps[p,9])>0)
            g["edits"]+=len(steps[p,9])
            g["abstained"]+=meta[p][9]["miss"]
            g["asked"]+=meta[p][9]["queries"]
            g["renewed"]+=meta[p][9]["renew"]
            g["choice"]+=meta[p][9]["prompt"]
            if pair:g["paired"]+=1
    return {"plans":plans,"arms":terms,"rows":links},{k:dict(v)for k,v in stats.items()}
