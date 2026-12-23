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
            or len(arrays[-1])!=len(legal) or a==b or role not in (4,5) or phase not in (1,2,4)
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
    """Same owner and observed prefix; shorter exits are materialized
    on their first divergence. Equal trajectories count only once.
    Never pair a missing alternative future to a primary result.
    """
    n=cost["complete_prefix"];paid=cost["payments"]
    aa,bb,rr,tt=[cost[k] for k in ("maturity_rows","extension_rows","reservation_rows","reservation_twins")]
    if len(paid)!=10*n or any(len(x)!=n for x in (aa,bb,rr,tt)) or any(cost[k] for k in
            ("fork_fallbacks","deferred_tactics","scheduled_transitions","uniform_transitions")):
        raise ValueError("not unlabelled timing")
    indices=defaultdict(list);scores=defaultdict(dict);groups=defaultdict(Counter)
    for j,(p,r,s,t,a,b,k) in enumerate(links):
        if s!=0 or not 0<=p<n or r not in (4,5) or k not in (1,2,4) or a<0 or b<0 or a==b:
            raise ValueError("invalid reservation")
        indices[p,r].append(j)
    for p,r,z in term:
        if not 0<=p<n or r in scores[p] or z not in (0,.5,1,None):raise ValueError("bad outcome")
        scores[p][r]=z
    plans=[]
    for i,(q,u,c,h) in enumerate(zip(aa,bb,rr,tt,strict=True)):
        first=indices[i,5];second=indices[i,4]
        if not first:
            if (q["changes"] or second or u or h or c["early"] or c["later"] or set(scores[i])!={5}
                    or any(paid[10*i:10*i+10])):
                raise ValueError("missing entry")
            continue
        if (not 1<=q["start"]<=6 or links[first[0]][-1]!=1 or (not u and (second or h))
                or u and (not h or any(u[k]!=q[k] for k in ("start","price","pp","voluntary")))):
            raise ValueError("broken pairing")
        expect=set()
        def build(rows,acct,extra,roles):
            natural,once,until,rolling=roles
            turns=[links[x][3] for x in rows]
            phases=[links[x][6] for x in rows]
            later=sorted({t for t in turns if t>q["start"]})
            if (turns[0]!=q["start"] or phases!=[1]+[2]*extra["early"]+[4]*extra["later"]
                or turns!=sorted(turns) or (cost.get("offers") is None and turns[-1]>q["start"]+2) or len(rows)!=acct["changes"]
                or acct["priority"] or any((t==q["start"])!=(k!=4)for t,k in zip(turns,phases))
                or later!=extra["renewed_turns"] or extra["later_offers"]<extra["later"]):
                raise ValueError("invalid crossing")
            expect.update([natural,rolling])
            if extra["early"]:expect.add(once)
            if extra["later"]:expect.add(until)
            tail=until if extra["later"]else rolling
            return [natural,once if extra["early"]else tail,tail,rolling]
        r=build(first,q,c,(7,8,9,5));b=build([first[0],*second],u,h,(6,2,3,4)) if u else None
        actual={j for j,z in enumerate(paid[10*i:10*i+10]) if z is not None}
        if set(scores[i])!=expect or actual!=expect:raise ValueError("missing or extraneous branch")
        g=groups["play"if q["voluntary"]else "material"]
        g["eligible"]+=1;g["paired"]+=int(bool(u));g["followup"]+=int(c["later_offers"]>0)
        g["same"]+=int(c["early"]>0);g["renew"]+=int(c["later"]>0)
        g["several"]+=int(len(c["renewed_turns"])>1);g["end_"+(c["reason"]or "game")]+=1
        if any(z is None for z in scores[i].values()):
            g["unresolved"]+=1;continue
        x=[scores[i][j] for j in r];y=[scores[i][j] for j in b] if b else None
        plans.append(dict(parent=i,prefix=first,roles=r,first=x,second=y,other_roles=b,
                          alternative_prefix=[first[0],*second] if u else None))
        for j,k in enumerate(("plain","once","current","rolling")):
            g[k]+=x[j]
            usage=paid[10*i+r[j]]
            if usage["kind"]=="played" and usage["turn"]>q["start"]:
                g[k+"_paid"]+=1
                g[k+"_paid_win"]+=int(x[j]==1)
        for a,j,k in ((1,0,"defer"),(2,1,"protect"),(3,2,"extend"),(3,0,"total")):
            left=x[a]-x[j];g[k+"_net"]+=left
            g[k+"_up"]+=int(left>0);g[k+"_down"]+=int(left<0)
            if y is None:continue
            right=y[a]-y[j]
            g[k+"_both_up"]+=int(left>0 and right>0)
            g[k+"_both_down"]+=int(left<0 and right<0)
            g[k+"_conflict"]+=int(left*right<0)
            g[k+"_one"]+=int((left==0)!=(right==0))
            g[k+"_mean"]+=(left+right)/2
    return dict(rows=links,arms=term,plans=plans),{k:dict(v)for k,v in groups.items()}
