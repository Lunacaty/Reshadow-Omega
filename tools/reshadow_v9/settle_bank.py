"""Train-only plan settlement versus continued preparation; counters are measurements only. All arms compared; no post-hoc winner mining."""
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
            if (options[0]!=natural or options[1]!=options[2] or
                    not 0<=options[2]<n or options[2]!=options[3] or natural==options[2]):
                raise ValueError("stale first menu")
        elif MASK[r]==0 or options[1:]!=[-1]*3 or not 0<=options[0]<n or options[0]==natural:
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
            if p in roots or t>8 or moves[0]!=old or min(moves)<0 or old in moves[1:] or moves[1]!=moves[2] or moves[2]!=moves[3]:
                raise ValueError("bad root")
            roots[p]=j
        elif p not in roots or MASK[r]==0 or moves[0]<0 or moves[0]==old or moves[1:]!=[-1]*3:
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
        if not (h["Seat"]==0 and h["Turn"]==start and h["Pick"]==root[3] and h["Alt"]==root[6]):
            raise ValueError("wrong first offer")
        for r,i in meta[p].items():
            record=i.get("settlement")
            if not isinstance(record,dict) or record["mode"]!=MASK[r] or (MASK[r]<2 and
                    (record["attempts"] or record["on"] or record["ticks"])):
                raise ValueError("unexpected rollout")
            if record["on"]>record["attempts"] or (MASK[r]!=3 and record["ticks"]):
                raise ValueError("inconsistent simulated steps")
            if MASK[r]==3 and record["on"]!=record["edge"]+record["safe"]:
                raise ValueError("unwitnessed release")
            if i["root"]!=h or i["edits"]!=(len(steps[p,r])+1 if MASK[r] else 0):
                raise ValueError("cross-world plan change or missing edit")
            if MASK[r]==0:
                if i["steps"]:raise ValueError("unrequested steering")
                continue
            if len(i["steps"])!=i["edits"] or i["steps"][0]!=h:raise ValueError("incomplete plan")
            for k,b in zip(steps[p,r],i["steps"][1:],strict=True):
                if [p,r,b["Turn"],b["Pick"],b["Alt"]]!=links[k][:5] or b["Turn"]<start:
                    raise ValueError("unbound followup")
        kinds=["total",h["Kind"],"hand" if not h["Keep"]["Missing"] and h["Keep"]["Damage"]>0 else "conditional",
              "early" if start<=4 else "late"]
        for tag in kinds:stats[tag]["eligible"]+=1
        if any(z is None for z in ends[p].values()):continue
        x=[ends[p][r] for r in ARMS]
        y=[ends[p][r] for r in TWIN] if pair else None
        plans.append(dict(parent=p,root=j,first=x,other=y,changed={r:steps[p,r]for r in roles if steps[p,r]}))
        for tag in kinds:
            g=stats[tag];g["resolved"]+=1
            for name,r in zip(("base","hold","cash","vote"),ARMS,strict=True):
                g[name]+=ends[p][r]
                rec=meta[p][r]["settlement"]
                for a in ("attempts","on","edge","safe","unclear","bad","ticks","targets","returned","steps"):
                    g[name+"_"+a]+=rec[a]
                g[name+"_released"]+=int(rec["on"]>0)
                g[name+"_paid"]+=int(meta[p][r]["hits"]>0)
                if pair:
                    g[name+"_joint"]+=(ends[p][r]+y[MASK[r]])/2
                    g[name+"_over_hold"]+=((x[MASK[r]]-x[1])+(y[MASK[r]]-y[1]))/2
                    g[name+"_both_vs_hold"]+=int(x[MASK[r]]>x[1] and y[MASK[r]]>y[1])
                    g[name+"_hurt_vs_hold"]+=int(x[MASK[r]]<x[1] and y[MASK[r]]<y[1])
                for a in ("ever","held","used","generated","played","connected","hits","power","damage"):
                    g[name+"_"+a]+=int(meta[p][r][a]>0)
                g[name+"_multi"]+=int(meta[p][r]["hits"]>=2)
                g[name+"_lethal"]+=int(meta[p][r]["power"]>=20 and ends[p][r]==1)
                g[name+"_max"]=max(g[name+"_max"],meta[p][r]["power"])
            g["better"]+=int(x[3]>x[0]);g["worse"]+=int(x[3]<x[0])
            g["repeated"]+=int(meta[p][9]["edits"]>1)
            g["across"]+=int(any(t["Turn"]>start for t in meta[p][9]["steps"]))
            if pair:
                g["paired"]+=1
                g["two_net"]+=((x[3]-x[0])+(y[3]-y[0]))/2
                g["both_positive"]+=int(x[3]>x[0] and y[3]>y[0])
                g["both_negative"]+=int(x[3]<x[0] and y[3]<y[0])
    return {"plans":plans,"arms":terms,"rows":links},{k:dict(v)for k,v in stats.items()}
