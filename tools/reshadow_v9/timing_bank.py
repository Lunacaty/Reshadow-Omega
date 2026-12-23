"""Training-only timing tape: owner-visible rows and de-identified edges kept apart."""
from collections import Counter,defaultdict
import gzip,math,json
import numpy as np


class Journal:
    def __init__(self,path):
        self.path=path
        self.rows=[]
        self.file=gzip.open(path/"timing_visible.gz","xb",compresslevel=3)

    def observe(self,key,a,b,phase,arrays):
        pid,role,seat,turn=key
        legal=arrays[6]
        if (len(arrays)!=14 or not 0<=a<len(legal) or b!=int(arrays[-1].argmax())
            or len(arrays[-1])!=len(legal) or a==b or role not in (4,5) or phase not in (1,2)
            or not np.isfinite(arrays[-1]).all()):
            raise ValueError("bad transition")
        for v in arrays:np.save(self.file,np.ascontiguousarray(v),allow_pickle=False)
        self.rows.append([pid,role,seat,turn,a,b,phase])

    def __enter__(self):return self
    def __exit__(self,*exc):self.file.close()

    def seal(self,result):
        if not self.file.closed:raise ValueError("tape incomplete")
        arm=[]
        for q in result.finished:
            v=q["score"]
            arm.append([q["parent_id"],q["arm_role"],v if v is not None and math.isfinite(v) else None])
        return join(result.cost,self.rows,arm)


def join(cost,links,term):
    n=cost["complete_prefix"];aa=cost["maturity_rows"];bb=cost["extension_rows"]
    if n!=len(aa) or n!=len(bb) or any(cost[k] for k in ("fork_fallbacks","proposal_transitions",
            "deferred_tactics","scheduled_transitions","uniform_transitions")):
        raise ValueError("not isolated")
    rows=defaultdict(list);scores=defaultdict(dict);groups=defaultdict(Counter)
    for i,(p,r,s,t,a,b,k)in enumerate(links):
        if not 0<=p<n or r not in (4,5) or s not in (0,1) or k not in (1,2) or a==b:
            raise ValueError("foreign edge")
        rows[p,r].append(i)
    for p,r,z in term:
        if not 0<=p<n or r in scores[p] or z not in (0,.5,1,None):raise ValueError("bad arm")
        scores[p][r]=z
    plans=[]
    for i,(q,u)in enumerate(zip(aa,bb,strict=True)):
        has=bool(q["changes"]); expected={5}
        if has:
            expected.add(7)
            if q["priority"]:expected.add(8)
            if u:
                expected.update([4,6])
                if u["priority"]:expected.add(9)
        if set(scores[i])!=expected:raise ValueError("missing branch")
        if not has:
            if u or rows[i,4] or rows[i,5]:raise ValueError("phantom edge")
            continue
        def bind(m,r):
            if not m:
                if rows[i,r]:raise ValueError("phantom other world")
                return []
            ids=rows[i,r]
            # The second world reuses the first frozen menu and first decision.
            if r==4:ids=[rows[i,5][0],*ids]
            if (m["changes"]<1 or [links[j][-1]for j in ids]!=[1]*m["changes"]+[2]*int(m["priority"])
                or m["priority"] and (not m["offered"] or m["arrived"]!=m["start"]+1)
                or any(links[j][2]!=links[ids[0]][2] for j in ids)):
                raise ValueError("wrong joint option")
            return ids
        r=bind(q,5);s=bind(u,4)
        if u and any(q[k]!=u[k]for k in ("start","price","pp","voluntary")):
            raise ValueError("early divergence")
        group="immediate" if q["voluntary"] else "material"
        seen=groups[group];seen["eligible"]+=1;seen["match"]+=int(bool(u))
        if any(v is None for v in scores[i].values()):
            seen["unresolved"]+=1;continue
        def contrast(sweep,raw,wait,final):
            spend=sweep[raw];cash=sweep[final];free=sweep.get(wait,cash)
            return [free-spend,cash-free,cash-spend]
        first=contrast(scores[i],7,8,5);second=contrast(scores[i],6,9,4)if u else None
        plans.append(dict(parent=i,left=r,right=s,left_diff=first,right_diff=second))
        for j,k in enumerate(("hold","release","joint")):
            a=first[j]
            seen[k+"_net"]+=a
            seen[k+"_gain"]+=int(a>0);seen[k+"_loss"]+=int(a<0)
            if second is None:continue
            b=second[j]
            seen[k+"_agree_up"]+=int(a>0 and b>0);seen[k+"_agree_down"]+=int(a<0 and b<0)
            seen[k+"_opposite"]+=int(a*b<0);seen[k+"_once"]+=int((a!=0)!=(b!=0))
            seen[k+"_mean_net"]+=(a+b)/2.
    return dict(rows=links,arms=term,plans=plans),{k:dict(v)for k,v in groups.items()}
