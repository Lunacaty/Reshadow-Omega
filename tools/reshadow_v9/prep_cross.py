"""Training-only crossed, matched timing and late completion. Never an inference policy."""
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
            or len(arrays[-1])!=len(legal) or a==b or not (role in (4,5) and phase==1 or 2<=role<=9 and phase==3)
            or phase==3 and (role<2 or role>9)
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



MATE = {5:8,7:9,4:2,6:3}
def join(cost,links,term):
    """Never infer an assisted outcome from a missing arm. A bitwise-
    identical policy trajectory is shared only before an actual change.
    Four columns are direct, defer, direct+late, defer+late.
    """
    n=cost["complete_prefix"];aa=cost["maturity_rows"];bb=cost["extension_rows"]
    lead=cost.get("lead_plans")is not None
    if lead and any(len(cost[k])!=n*m for k,m in (("lead_attempts",1),("lead_plans",1),("lead_miss",10))):
        raise ValueError("missing preparation totals")
    changes=cost["finish_changes"];queries=cost["finish_queries"]
    if (n!=len(aa) or n!=len(bb) or len(changes)!=10*n or len(queries)!=10*n
            or cost["fork_fallbacks"] or cost["deferred_tactics"]):
        raise ValueError("unbound trial")
    index=defaultdict(list);scores=defaultdict(dict);groups=defaultdict(Counter)
    for j,(p,r,s,t,a,b,k)in enumerate(links):
        if not 0<=p<n or s not in (0,1) or a==b or a<0 or b<0:raise ValueError("bad event")
        if k==1 and (r==5 or lead and r==4):
            index[p,0 if r==5 else 1].append(j)
        elif k==3 and 2<=r<=9:
            child=MATE.get(r,r)
            if (r!=child)!= (not index[p,child]):raise ValueError("missing first proof")
            index[p,child].append(j)
        else:raise ValueError("not an early option or terminal difference")
    for p,r,z in term:
        if not 0<=p<n or r in scores[p] or z not in (0,.5,1,None):raise ValueError("foreign result")
        scores[p][r]=z
    plans=[]
    for i,(q,u)in enumerate(zip(aa,bb,strict=True)):
        first=index[i,0]
        if lead and (cost["lead_attempts"][i]<cost["lead_plans"][i] or first and not cost["lead_plans"][i]):
            raise ValueError("no locked proposal")
        if (len(first)!=q["changes"] or len(first)>1 and not lead or q["priority"]
                or not u and index[i,1]
                or u and (not q["changes"] or u["changes"]!=1+len(index[i,1]) or u["priority"] or
                             any(q[k]!=u[k]for k in ("start","price","pp","voluntary")))):
            raise ValueError("not a one-action fork")
        expected={5} if not first else {5,7} if not u else {5,7,4,6}
        extra={}
        for j in range(10):
            active=index[i,j] if j>=2 else []
            count=changes[i*10+j]
            if (count!=len(active) or count<0 or queries[i*10+j]<0 or
               (count or queries[i*10+j]) and (not first or j not in {MATE[r]for r in expected if r in MATE})):
                raise ValueError("unbound change")
            if active:
                if any(links[h][2]!=links[first[0]][2] or links[h][3]<=links[first[0]][3]for h in active):
                    raise ValueError("premature proof")
                extra[j]=active
        if set(scores[i])!=expected|set(extra):raise ValueError("missing result")
        if not first:continue
        if not ((3<=q["start"]<=8) if lead else 1<=q["start"]<=6):
            raise ValueError("bad preparation time")
        if any(links[h][2:4]!=links[first[0]][2:4] for h in first+index[i,1]):
            raise ValueError("prepared outside one turn")
        seen=groups["program" if lead else "play"if q["voluntary"]else "material"]
        seen["multiple"]+=int(len(first)>1)
        seen["eligible"]+=1;seen["paired"]+=int(u is not None)
        if any(z is None for z in scores[i].values()):
            seen["unknown"]+=1;continue
        def four(a,b):
            v=scores[i];c=MATE[a];d=MATE[b]
            return [v[a],v[b],v[c]if c in extra else v[a],v[d]if d in extra else v[b]]
        x=four(7,5);y=four(6,4)if u else None
        plans.append(dict(parent=i,entry=first[0],finish=extra,first=x,second=y,
                          prefix=first,alternative_prefix=[first[0],*index[i,1]] if u else None))
        for k,f in (("raw",lambda v:v[1]-v[0]),("help",lambda v:v[3]-v[2]),
                    ("no_change_help",lambda v:v[2]-v[0]),("changed_help",lambda v:v[3]-v[1]),
                    ("interaction",lambda v:v[3]-v[2]-v[1]+v[0])):
            left=f(x);seen[k+"_net"]+=left;seen[k+"_up"]+=int(left>0);seen[k+"_down"]+=int(left<0)
            if not y:continue
            right=f(y)
            seen[k+"_both_up"]+=int(left>0 and right>0)
            seen[k+"_both_down"]+=int(left<0 and right<0)
            seen[k+"_flip"]+=int(left*right<0)
            seen[k+"_one"]+=int((left==0)!=(right==0))
            seen[k+"_mean"]+=(left+right)/2
    return dict(rows=links,arms=term,plans=plans),{k:dict(v)for k,v in groups.items()}
