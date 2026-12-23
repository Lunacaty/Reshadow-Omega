"""Ordered intervention exits. Only neighbouring *released* endpoints
are actions. A final verified suffix never labels the preceding decision."""
from collections import defaultdict,Counter
from pathlib import Path
import gzip
import numpy as np

EXITS=(7,8,9,4,6,2)
class Book:
    def __init__(self,path):
        self.f=gzip.open(Path(path)/"timing_visible.gz","xb",compresslevel=2)
        self.links=[]
    def __enter__(self):return self
    def __exit__(self,*exc):self.f.close()
    def observe(self,p,t,old,role,new,arrays):
        n=len(arrays[-1])
        if (p<0 or t<1 or role not in (*EXITS,-3,-1) or not 0<=new<n or old==new or
            int(arrays[-1].argmax())!=old or len(arrays)!=14 or len(arrays[6])!=n or
            not np.isfinite(arrays[-1]).all()):raise ValueError("non-action")
        self.links.append([p,t,old,role,new])
        for a in arrays:np.save(self.f,np.ascontiguousarray(a),allow_pickle=False)
    def seal(self,r):
        if not self.f.closed:raise ValueError("unclosed")
        return join(r.cost,self.links,[[x["parent_id"],x["arm_role"],
                   x["score"]if x["score"]in(0,.5,1)else None] for x in r.finished])

def join(cost,links,term):
    n=cost["complete_prefix"]
    if any(cost[k]for k in ("fork_fallbacks","deferred_tactics","scheduled_transitions","uniform_transitions",
                             "market_count","virtual_queries")):raise ValueError("foreign prefix source")
    owners={x["parent"]:x for x in cost["course_rows"]}
    if len(cost["course_rows"])!=n or owners.keys()!=set(range(n)):raise ValueError("wrong role ledger")
    ix=defaultdict(list);ans=defaultdict(dict);groups=defaultdict(Counter);traces=[]
    for j,(p,t,old,role,new) in enumerate(links):
        if not 0<=p<n or min(old,new)<0 or old==new or t<1:raise ValueError("invalid row")
        ix[p].append(j)
    for p,r,s in term:
        if not 0<=p<n or r in ans[p] or s not in (0,.5,1,None):raise ValueError("aliased ending")
        ans[p][r]=s
    def pair(names,old,new):
        for z in names:
            g=groups[z];g["seen"]+=1
            if old is None or new is None:g["unknown"]+=1;continue
            g["completed"]+=1;g["before"]+=old;g["after"]+=new
            g["gain"]+=new-old;g["up"]+=new>old;g["down"]+=new<old
    for p in range(n):
        rec=owners[p];rows=ix[p];m=rec["edits"];h=rec["overrides"]
        a=rec["actions"];scores=ans[p]
        if (rec["role"]!=5 or not rec["proof"] or rec["policy"]!=3 or not 0<=m<=6 or
            rec["offers"]!=m or len(a)!=m or len(rows)!=m+h or not 0<=h<=rec["suffix"] or
            rec["asked"]!=sum(rec[x]for x in ("large","invalid","unknown","ranked"))):
            raise ValueError("invalid course")
        wanted=list(EXITS[:m])+([-3]+[-1]*(h-1)if h else [])
        if wanted!=[links[i][3]for i in rows]:raise ValueError("misordered cuts")
        pre=list(EXITS[:m])+[3 if h else 5]
        if set(pre+[5])!=scores.keys():raise ValueError("missing exit")
        # The suffix can only change the very LAST comparison, whose
        # score is never used by the short prefix action supervisor.
        values=[scores[r]for r in pre]
        for k,b in enumerate(a):
            q,t,old,r,new=links[rows[k]]
            if (q!=p or t!=b["turn"] or not 2<=t<=8 or not max(old,new)<b["legal"] or
                    old!=b["raw"] or new!=b["index"] or new!=b["proposed"] or
                    not any(x==dict(index=new,why=b["why"],gain=b["gain"])for x in b["candidates"]) or
                    b["gain"]<=0 or (k and t<a[k-1]["turn"])):raise ValueError("unexplained edit")
            pair(["change",b["why"],"cut"+str(k+1),"early" if t<=4 else "late"],values[k],values[k+1])
        x,y=values[0],values[-1];z=scores[5]
        classes=["all"]
        if m:classes.append("edited")
        if len({b["turn"]for b in a})>1:classes.append("across")
        if any(b["turn"]<=4 for b in a):classes.append("opening")
        if len(a)>=5:classes.append("five")
        if m>1 and None not in values and max(values[1:-1])<=x<y:classes.append("delayed_gain")
        if any(b["why"]in ("reads-write","new-pool","stat-source","copy-source","scalable-strike")for b in a):
            classes.append("link")
        pair(classes,x,y);pair(["with_close"],x,z)
        if h:pair(["proof_only"],y,z)
        if m:pair(["first"],x,values[1])
        if m>1:pair(["beyond_first"],values[1],y)
        if h and m and links[rows[m]][1]<links[rows[m-1]][1]:raise ValueError("suffix before prep")
        traces.append(dict(parent=p,edits=rows[:m],solver=rows[m:],reasons=[x["why"]for x in a],
                           bare=values,final=z))
    g=groups["all"]
    if not g["unknown"] and not groups["change"]["unknown"] and abs(g["gain"]-groups["change"]["gain"])>1e-6:
        raise ValueError("orphaned correction")
    return dict(rows=links,traces=traces),{k:dict(v)for k,v in groups.items()}
