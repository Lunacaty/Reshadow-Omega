"""Public route proposals; do not call the assisted continuation an alternate draw."""
from collections import Counter,defaultdict
from pathlib import Path
import gzip
import numpy as np
from .bundle_bank import Book as Base,join as check,ARMS,TWIN

class Book(Base):
    def __init__(self,path):
        super().__init__(path)
        self.helps=[]
        self.targets=gzip.open(Path(path)/"finish_visible.gz","xb",compresslevel=3)
    def __exit__(self,*exc):
        try:super().__exit__(*exc)
        finally:self.targets.close()
    def observe(self,key,options,natural,arrays):
        if options[1]!=-2:
            return super().observe(key,options,natural,arrays)
        p,r,s,t=key
        if (r not in TWIN or s!=0 or not 0<=options[0]<len(arrays[6]) or natural==options[0]
            or len(arrays)!=14 or not np.isfinite(arrays[-1]).all() or int(arrays[-1].argmax())!=natural
            or options[2:]!=[-1,-1]):
            raise ValueError("invalid proof action")
        for a in arrays:np.save(self.targets,np.ascontiguousarray(a),allow_pickle=False)
        self.helps.append([p,r,t,options[0],natural])
    def seal(self,r):
        if not self.file.closed or not self.targets.closed:raise ValueError("unfinished receipts")
        return score(r.cost,self.rows,self.helps,
            [[z["parent_id"],z["arm_role"],z["score"] if z["score"] in (0,.5,1) else None] for z in r.finished])

def score(cost,rows,helps,terms):
    edges,_=check(cost,rows,terms)
    root={p:j for j,(p,r,*_)in enumerate(rows)if r==5}
    by={(x["parent"],x["role"]):x for x in cost["bundle_rows"]}
    steps=defaultdict(list);labels=defaultdict(list)
    for j,(p,r,t,u,v,*_)in enumerate(rows):steps[p,r].append((t,u,v))
    for j,(p,r,t,v,u)in enumerate(helps):
        if r not in TWIN or (p,r) not in by or t<=by[p,r]["started"] or min(u,v)<0 or v==u:
            raise ValueError("bad finish scope")
        labels[p,r].append(j)
    bad=Counter()
    for p,j in root.items():
        for r0,r1 in zip(ARMS,TWIN,strict=True):
            if (p,r1) not in by:raise ValueError("missing same-deal finish")
            a,b=by[p,r0],by[p,r1]
            path=a["path"]
            if (not path or not 1<=path["Kind"]<=8 or not 0<=max(path["AbsentA"],path["AbsentB"])<path["Capacity"]
                or min(path["AbsentA"],path["AbsentB"])<0 or not 1<=path["Available"]<=10 or path!=b["path"]
                or path!=by[p,5]["path"] or a["queries"] or a["helped"] or b["helped"]!=len(labels[p,r1])):
                raise ValueError("unexpected path, price, or intervention")
            if (any(a[k]!=b[k]for k in ("cross","received","attempts","forced","changed","blocked"))
                or (r0!=5 and steps[p,r0]!=steps[p,r1])):
                bad[p]+=1
    plans=[];stats=defaultdict(Counter)
    for plan in edges["plans"]:
        p=plan["parent"];x=plan["first"];y=plan["second"]
        if y is None:raise ValueError("missing matched arm")
        for ix,r in enumerate(TWIN):
            if not labels[p,r] and x[ix]!=y[ix]:bad[p]+=1
        if bad[p]:continue
        h=by[p,5];path=h["path"];joint=by[p,9];guided=by[p,3]
        initial=x[3]-x[0];aided=y[3]-y[0]
        def used(entry):return all(entry[k]["kind"]=="played" and entry[k]["turn"]>entry["started"]for k in ("a","b"))
        for key in ("total","kind_"+str(path["Kind"]),"in_hand" if path["InHand"] else "in_pool"):
            g=stats[key];g["n"]+=1;g["same"]+=int(h["same"]);g["actual_both"]+=int(joint["cross"]==3)
            g["held_until_next"]+=int(joint["received"]==3)
            g["used_both"]+=int(used(joint));g["guided_both"]+=int(used(guided))
            g["queries"]+=sum(by[p,r]["queries"] for r in TWIN)
            g["changes"]+=sum(by[p,r]["helped"] for r in TWIN)
            for k,u,v in zip(("free","a","b","ab"),x,y,strict=True):
                g[k]+=u;g["guided_"+k]+=v
                g["rescued_"+k]+=int(v>u);g["spoiled_"+k]+=int(v<u)
            g["joint_only"]+=int(x[3]>max(x[:3]));g["aided_only"]+=int(y[3]>max(y[:3]))
            g["joint_net"]+=initial;g["aided_net"]+=aided;g["gap"]+=aided-initial
            g["both_positive"]+=int(initial>0 and aided>0)
            g["unlock"]+=int(initial<=0 and aided>0);g["negate"]+=int(initial>0 and aided<=0)
        plans.append(dict(parent=p,root=plan["root"],base=x,assisted=y,kind=path["Kind"],
                     onward=plan["prefix"],proof={r:labels[p,r]for r in TWIN if labels[p,r]}))
    stats["total"].update(nominated=len(root),divergent=len(bad),unresolved=len(root)-len(edges["plans"]))
    return dict(rows=rows,helps=helps,plans=plans,arms=terms,excluded=sorted(bad)),{k:dict(v)for k,v in stats.items()}
