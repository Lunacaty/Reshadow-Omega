"""Ablate spendable resources one at a time AND jointly on identical prefixes."""
from collections import Counter,defaultdict
from pathlib import Path
import gzip,math
import numpy as np

ARMS=(5,7,8,9)
TWIN=(4,6,2,3)
MASK={role:i for lanes in (ARMS,TWIN) for i,role in enumerate(lanes)}

class Book:
    def __init__(self,path):
        self.file=gzip.open(Path(path)/"timing_visible.gz","xb",compresslevel=3)
        self.rows=[]
    def __enter__(self):return self
    def __exit__(self,*exc):self.file.close()
    def observe(self,key,options,natural,arrays):
        p,r,s,t=key
        n=len(arrays[6])
        if (p<0 or r not in MASK or s!=0 or not 1<=t<=8 or n<2 or len(options)!=4
            or len(arrays)!=14 or len(arrays[-1])!=n or not np.isfinite(arrays[-1]).all()
            or int(arrays[-1].argmax())!=natural):
            raise ValueError("invalid factorial prompt")
        if r==5:
            if (options[0]!=natural or natural in (options[1],options[3]) or
                 any(j<0 or j>=n for j in options)):
                raise ValueError("inconsistent four-way menus")
        elif not MASK[r] or options[1:]!=[-1,-1,-1] or not 0<=options[0]<n or options[0]==natural:
            raise ValueError("unsolicited sibling move")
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
    for j,(p,r,t,natural,*moves) in enumerate(links):
        if not 0<=p<n or r not in MASK or not 1<=t<=8 or len(moves)!=4:
            raise ValueError("bad action")
        if r==5:
            if p in roots or moves[0]!=natural or min(moves)<0 or natural in (moves[1],moves[3]):
                raise ValueError("bad matched menu")
            roots[p]=j
        elif p not in roots or not MASK[r] or moves[0]<0 or moves[0]==natural or moves[1:]!=[-1]*3:
            raise ValueError("bad child")
        steps[p,r].append(j)
    for p,r,z in terms:
        if not 0<=p<n or r not in MASK or r in ends[p] or z not in (None,0,.5,1):
            raise ValueError("bad terminal")
        ends[p][r]=z
    for item in cost["bundle_rows"]:
        p,r=item["parent"],item["role"]
        if p not in roots or r not in MASK or r in meta[p] or MASK[r]!=item["mask"]:
            raise ValueError("unlinked metadata")
        meta[p][r]=item
    stats=defaultdict(Counter);plans=[]
    for p in range(n):
        roles=set(ends[p])
        if p not in roots:
            if roles!={5} or meta[p]:raise ValueError("missing baseline")
            continue
        pair=roles==set(MASK)
        if set(meta[p])!=roles or not pair and roles!=set(ARMS) or any(steps[p,r]for r in MASK if r not in roles):
            raise ValueError("incomplete cross")
        j=roots[p];seed=links[j];start=seed[2];h=meta[p][5]
        for r,i in meta[p].items():
            m=MASK[r]
            changed=0 if r==5 else len(steps[p,r])+int(seed[4+m]!=seed[3])
            if (changed!=i["changed"] or i["started"]!=start or i["forced"]+changed!=i["attempts"]
                or not 0<=i["gap"]<1e37 or any(links[k][2]!=start for k in steps[p,r])
                or any(h[k]!=i[k] for k in ("prices","same","material","tag"))
                or any(i[k] not in (-1,0,1,2,3) for k in ("cross","received"))
                or i["blocked"] & ~m or i["blocked"]<0):
                raise ValueError("unbalanced reservation record")
            for k in ("a","b"):
                y=i[k]
                if (y["kind"] not in ("","played","material","lost") or bool(y["kind"])!=bool(y["turn"])
                    or y["turn"] and y["turn"]<start):
                    raise ValueError("invalid physical use")
        groups=["total","same" if h["same"] else "different","tag"+str(h["tag"])]
        if h["same"] and h["prices"][0]!=h["prices"][1]:groups.append("same_at_other_cost")
        for tag in groups:
            g=stats[tag];g["eligible"]+=1;g["twin"]+=int(pair)
            g["intervened_b"]+=int(meta[p][8]["changed"]>0)
            g["double_changed"]+=int(meta[p][9]["blocked"]==3)
        if any(x is None for x in ends[p].values()):continue
        x=[ends[p][r]for r in ARMS]
        y=[ends[p][r]for r in TWIN] if pair else None
        win=x[3]>max(x[:3])
        both=meta[p][9]
        together=both["cross"]==3
        used=[z for z in ("a","b")if both[z]["kind"]=="played" and both[z]["turn"]>start]
        actual=together and len(used)==2
        plans.append(dict(parent=p,root=j,first=x,second=y,dual=actual,
                    prefix={r:steps[p,r]for r in roles if steps[p,r]}))
        for tag in groups:
            g=stats[tag];g["resolved"]+=1;g["joint_only"]+=int(win);g["joint_worst"]+=int(x[3]<min(x[:3]))
            g["next"]+=int(both["received"]==3);g["saved"]+=int(together)
            g["both_used"]+=int(actual);g["both_used_only"]+=int(actual and win)
            for key,v in zip(("free","A","B","AB"),x,strict=True):g[key]+=v
            g["interaction"]+=x[3]+x[0]-x[1]-x[2]
            if y is not None:
                g["paired"]+=1
                g["consistent"]+=int(win and y[3]>max(y[:3]))
                g["two_net"]+=((x[3]-x[0])+(y[3]-y[0]))/2
                g["both_positive"]+=int(x[3]>x[0] and y[3]>y[0])
                g["both_negative"]+=int(x[3]<x[0] and y[3]<y[0])
    return {"plans":plans,"arms":terms,"rows":links},{k:dict(v)for k,v in stats.items()}
