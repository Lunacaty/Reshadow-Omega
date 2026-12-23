"""Owner-only observations, matched outcomes and descriptive adoption counts."""
from collections import defaultdict,Counter
from pathlib import Path
import gzip
import numpy as np

ROLES=(5,7,8,9,4,6)
class Book:
    def __init__(self,path,guard=False):
        self.guard=bool(guard)
        self.base=Path(path)
        self.f=gzip.open(Path(path)/"timing_visible.gz","xb",compresslevel=2)
        self.links=[]
    def __enter__(self):return self
    def __exit__(self,*exc):self.f.close()
    def observe(self,p,t,old,role,new,arrays):
        n=len(arrays[-1])
        if (p<0 or t<0 or abs(role) not in ROLES or not 0<=new<n or old==new or
            int(arrays[-1].argmax())!=old or len(arrays)!=14 or len(arrays[6])!=n or
            not np.isfinite(arrays[-1]).all()):raise ValueError("non-action")
        self.links.append([p,t,old,role,new])
        for a in arrays:np.save(self.f,np.ascontiguousarray(a),allow_pickle=False)
    def seal(self,r,openings):
        if not self.f.closed:raise ValueError("unclosed")
        return join(r.cost,self.links,[[x["parent_id"],x["arm_role"],
                   x["score"]if x["score"]in(0,.5,1)else None] for x in r.finished],openings,self.base/"wave/public_lines.jsonl.gz",self.guard)

def join(cost,links,term,openings,public,guard=False):
    roles=ROLES[:4] if guard else ROLES
    import json
    n=cost["complete_prefix"]
    if any(cost[k]for k in ("fork_fallbacks","deferred_tactics","scheduled_transitions","uniform_transitions",
                             "market_count","virtual_queries")):raise ValueError("foreign prefix source")
    def table(records,roles):
        q={(x["parent"],x["role"]):x for x in records}
        if len(records)!=len(q) or q.keys()!={(p,r)for p in range(n)for r in roles}:
            raise ValueError("mispaired treatment")
        return q
    origins=table(openings,roles)
    courses=table(cost["course_rows"],roles)
    plan=table(cost["axis_rows"],roles)
    ends=table([dict(parent=p,role=r,score=s)for p,r,s in term],roles)
    trace=defaultdict(list);groups=defaultdict(Counter);traces=[]
    for i,(p,t,a,r,b)in enumerate(links):
        if not 0<=p<n or t<0 or a==b or min(a,b)<0 or abs(r)not in roles:raise ValueError("foreign transition")
        trace[p,abs(r)].append(i)
    def pair(group,x,y):
        a=groups[group];a["seen"]+=1
        if x is None or y is None:a["unknown"]+=1;return
        if x not in (0,.5,1) or y not in (0,.5,1):raise ValueError("score")
        a["completed"]+=1;a["before"]+=x;a["after"]+=y
        a["up"]+=y>x;a["down"]+=y<x;a["gain"]+=y-x
    found=set();status=defaultdict(Counter)
    with gzip.open(public,"rt",encoding="utf-8")as fp:
        for line in fp:
            entry=json.loads(line);p=entry["parent"];r=entry["role"]
            if (p,r)in found or (p,r)not in origins:raise ValueError("extra game")
            found.add((p,r));rows=entry["rows"]
            q=plan[p,r];h=courses[p,r]
            flags=(True,True,r in (8,9)) if guard else (r in (8,9,6),r in(7,9,4,6),r in (4,6))
            if ((q["axis"],q["solver"],q["pressure"])!=flags
                or q["solver"]!=h["proof"] or q["mull"]!=1 or q["proofs"]!=h["suffix"] or
                q["proof_edits"]!=h["overrides"] or q["attempts"]!=h["proposals"] or
                q["edits"]!=len(trace[p,r]) or len(rows)!=q["asked"]+q["forced"] or
                q["subsets"]!=q["eligible"] or (q["solver"] and q["subsets"]<2) or
                (not q["solver"] and (q["proof_edits"]or q["attempts"] or q["eligible"])) or
                (not q["axis"] and q["considered"]) or (not guard and r==5 and q["edits"])):
                raise ValueError("incorrect intervention")
            c=status[r];c["games"]+=1
            if not rows or rows[0]["b"]["move"]!="Mulligan":raise ValueError("late root")
            if guard:
                gate=q["gate"];edits=gate["changes"]
                if not (gate["enabled"]==(r in (7,9)) and
                    0<=gate["matched"]<=gate["created"]<=gate["played"] and
                    0<=gate["below"]<=gate["played"]-gate["matched"] and
                    (gate["enabled"] or not edits)):
                    raise ValueError("gate status mismatch")
                if [(e["turn"],e["pick"],"guard-"+e["reason"])for e in edits]!=[
                       (a["b"]["turn"],a["b"]["pick"],a["b"]["why"])for a in rows if a["b"]["why"].startswith("guard-")]:
                    raise ValueError("unbound protected decision")
                c["edited_games"]+=bool(edits);c["produced_games"]+=gate["matched"]>0
                c["contract_steps"]+=len(edits)
                for k in ("played","below","created","matched"):c[k]+=gate[k]
            c["mull"]+=rows[0]["b"]["raw"]!=rows[0]["b"]["pick"]
            c["t1"]+=any(v["b"]["calls"] and v["b"]["turn"]==1 for v in rows)
            c["t1legal"]+=any(v["b"]["turn"]==1 and v["b"]["move"]!="Mulligan" and v["b"]["legal"]>1 for v in rows)
            c["early"]+=any(v["b"]["calls"] and v["b"]["turn"]<5 for v in rows)
            c["late"]+=any(v["b"]["calls"] and v["b"]["turn"]>=5 for v in rows)
            c["converted"]+=bool(q["proof_edits"])
            for label in ("asks","forced","edits","eligible","attempts","proofs","proof_edits","considered","typed","profile","plain","board"):
                c[label]+=q["asked" if label=="asks" else label]
            changed=[v["b"]for v in rows if v["b"]["raw"]!=v["b"]["pick"]]
            if len(changed)!=q["edits"]:raise ValueError("menu receipt mismatch")
            for a,j in zip(changed,trace[p,r]):
                sign=-1 if a["why"]=="verified-solver" else 1
                if (links[j]!=[p,a["turn"],a["raw"],r*sign,a["pick"]] or
                    max(a["raw"],a["pick"])>=a["legal"]):raise ValueError("misbound teacher")
            c["early_edited"]+=any(0<a["turn"]<5 for a in changed)
            c["late_edited"]+=any(a["turn"]>=5 for a in changed)
            c["five"]+=len(changed)>=5
            c["multi"]+=len({a["turn"]for a in changed if a["turn"]})>1
            c["solver_and_plan"]+=bool(q["proof_edits"] and (q["typed"]or q["profile"]))
    if found!=set(origins):raise ValueError("missing tape")
    for p in range(n):
        if len({origins[p,r]["opening_sha256"]for r in roles})!=1:raise ValueError("unpaired opening")
        scores={r:ends[p,r]["score"]for r in roles}
        comparisons=(("plan",5,7),("pressure",8,9)) if guard else (("bare+solver",5,7),("bare+ast",5,8),("bare+joint",5,9),("solver+ast",7,9),
             ("ast+solver",8,9),("solver+board",7,4),("board+ast",4,6),("bare+combined",5,6),("joint+board",9,6))
        for tag,i,j in comparisons:pair(tag,scores[i],scores[j])
        traces.append(dict(parent=p,rows={r:trace[p,r]for r in roles},scores=scores))
    return dict(rows=links,traces=traces),{k:dict(v)for k,v in groups.items()},{k:dict(v)for k,v in status.items()}
