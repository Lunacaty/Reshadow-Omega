"""Owner-only observations, matched outcomes and descriptive adoption counts."""
from collections import defaultdict,Counter
from pathlib import Path
import gzip
import numpy as np

ROLES=(5,7,8,9)
class Book:
    def __init__(self,path):
        self.f=gzip.open(Path(path)/"timing_visible.gz","xb",compresslevel=2)
        self.links=[]
    def __enter__(self):return self
    def __exit__(self,*exc):self.f.close()
    def observe(self,p,t,old,role,new,arrays):
        n=len(arrays[-1])
        if (p<0 or t<1 or abs(role) not in ROLES or not 0<=new<n or old==new or
            int(arrays[-1].argmax())!=old or len(arrays)!=14 or len(arrays[6])!=n or
            not np.isfinite(arrays[-1]).all()):raise ValueError("non-action")
        self.links.append([p,t,old,role,new])
        for a in arrays:np.save(self.f,np.ascontiguousarray(a),allow_pickle=False)
    def seal(self,r,openings):
        if not self.f.closed:raise ValueError("unclosed")
        return join(r.cost,self.links,[[x["parent_id"],x["arm_role"],
                   x["score"]if x["score"]in(0,.5,1)else None] for x in r.finished],openings)

def join(cost,links,term,openings):
    n=cost["complete_prefix"]
    if any(cost[k]for k in ("fork_fallbacks","deferred_tactics","scheduled_transitions","uniform_transitions",
                             "market_count","virtual_queries")):raise ValueError("foreign prefix source")
    def table(records,roles):
        q={(x["parent"],x["role"]):x for x in records}
        if len(records)!=len(q) or q.keys()!={(p,r)for p in range(n)for r in roles}:
            raise ValueError("mispaired treatment")
        return q
    origins=table(openings,ROLES)
    courses=table(cost["course_rows"],ROLES)
    plan=table(cost["axis_rows"],(8,9))
    ends=table([dict(parent=p,role=r,score=s)for p,r,s in term],ROLES)
    trace=defaultdict(list);groups=defaultdict(Counter);traces=[]
    for i,(p,t,a,r,b)in enumerate(links):
        if not 0<=p<n or t<1 or a==b or min(a,b)<0 or abs(r)not in ROLES:raise ValueError("foreign transition")
        trace[p,abs(r)].append(i)
    def pair(group,x,y):
        a=groups[group];a["seen"]+=1
        if x is None or y is None:a["unknown"]+=1;return
        if x not in (0,.5,1) or y not in (0,.5,1):raise ValueError("score")
        a["completed"]+=1;a["before"]+=x;a["after"]+=y
        a["up"]+=y>x;a["down"]+=y<x;a["gain"]+=y-x
    for p in range(n):
        if len({origins[p,r]["opening_sha256"]for r in ROLES})!=1:raise ValueError("opening split")
        scores={r:ends[p,r]["score"] for r in ROLES}
        chosen={};actions={}
        for r in ROLES:
            h=courses[p,r]
            if (not h["proof"] or h["policy"]!=(3 if r==7 else 0) or len(h["actions"])!=h["edits"]
                or h["asked"]!=sum(h[x]for x in ("large","invalid","unknown","ranked")) or
                any(a["why"] not in ("win","protect","survive","board-clock","contact")for a in h["actions"])):
                raise ValueError("incorrect solver or pressure arm")
            rows=trace[p,r]
            changes=[i for i in rows if links[i][3]>0]
            if len(rows)-len(changes)!=h["overrides"] or h["overrides"]>h["suffix"]:
                raise ValueError("solver attribution")
            if r in (8,9):
                m=plan[p,r]
                if m["persistent"]!=(r==9) or h["edits"]:raise ValueError("mixed treatment")
                c=[a for a in m["changes"] if a["original"]!=a["selected"]]
                if len(c)!=m["edits"]:raise ValueError("program edit count")
                effects=[(a["turn"],a["original"],a["selected"],a["legal"])for a in c]
                actions[r]=c
            else:
                effects=[(a["turn"],a["raw"],a["index"],a["legal"])for a in h["actions"]]
            if len(effects)!=len(changes) or len(changes)>12:raise ValueError("cost mismatch")
            for (t,old,new,w),j in zip(effects,changes):
                if links[j]!=[p,t,old,r,new] or max(old,new)>=w:raise ValueError("decision mismatch")
            chosen[r]=rows
        x=scores[5];y=scores[9];z=scores[8]
        for tag,r in (("pressure",7),("local",8),("persist",9)):pair(tag,x,scores[r])
        pair("persist_vs_local",z,y);pair("persist_vs_pressure",scores[7],y)
        if actions[9] or actions[8]:
            pair("touched",x,y);pair("paired_touched",z,y)
            for tag in {a["axis"]for r in (8,9)for a in actions[r]}:pair(tag,x,y)
            if len({a["turn"]for a in actions[9]})>1:pair("across",x,y)
            if len(actions[9])>=5:pair("five",x,y)
            if any(a["phase"]>=3 for a in actions[9]):pair("convert_proposal",x,y)
        traces.append(dict(parent=p,rows=chosen,scores=scores))
    return dict(rows=links,traces=traces),{k:dict(v)for k,v in groups.items()}
