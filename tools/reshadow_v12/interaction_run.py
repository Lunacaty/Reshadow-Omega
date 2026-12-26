"""Optional one-pass collection, action fitting and independent evaluation.

No training starts on import. The budget is provided explicitly by the caller.
"""
from __future__ import annotations
import argparse
from collections import defaultdict
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import random

from .interaction import Book, Controller, Graph, Job, Link, allocate, anchor
from .action_policy import Proposal, Student, alternatives
from .acceptance import _stats
from .train import emit, A_SHA, U_SHA


class Reset:
    def __init__(self,graph):
        self.graph=graph

    def actor(self):
        return lambda i,v:Controller(self.graph).pick(v)


class Restricted:
    def __init__(self,student,omit):
        self.student=student
        self.omit=omit

    def actor(self):
        prev=[]
        def choose(i,v):
            if v.turn in self.omit:
                j=v.base
            else:
                j=self.student.choose(v,prev)
            prev.append(v.menu[j])
            return j
        return choose


def scrambled(g):
    rng=random.Random(41202)
    # Preserve origin, timing, reliability and edge type. Reassign destinations.
    groups=defaultdict(list)
    for e in sorted(g.data):
        if e in g.edges.get(e.cause,()):
            groups[e.kind,e.lag].append(e)
    data=defaultdict(list)
    for group in groups.values():
        keys=sorted(set(e.response for e in group))
        dest=keys.copy()
        rng.shuffle(dest)
        mapping=dict(zip(keys,dest,strict=True))
        for e in group:
            data[Link(e.cause,e.lag,mapping[e.response],e.kind)].extend(g.data[e])
    return Graph(dict(data),g.min_roots)


def schedule(n,stage):
    if n<8 or n%4 or n>100000:
        raise ValueError("Use balanced stages of 8 to 100000 openings, divisible by four")
    start=1_910_000_000+stage*1_000_000
    seeds=random.Random(158812+stage).sample(range(start,start+1_000_000),n)
    return [dict(seed=s,seat=i//2%2,first=i%2) for i,s in enumerate(seeds)]


def limits(n,m,h,edits,contrasts):
    return n*(2+2*edits)+m*(1+contrasts)+8*h


def triples(run,graph=None):
    """Three actual decisions connected by two temporal links, never latent states."""
    history=None
    if graph is not None:
        actor=Controller(graph)
        for s in run.steps:
            if actor.pick(s.v)!=s.slot:
                raise ValueError("Proposal could not be reproduced")
        history=actor.history
    for i,s in enumerate(run.steps):
        for d in (0,1):
            j=anchor(run,i,d)
            if j is None:
                continue
            for e in (0,1):
                k=anchor(run,j,e)
                if k is None:
                    continue
                m,t=run.steps[j],run.steps[k]
                if history is not None:
                    if not (3<=s.v.turn<=4 and 5<=t.v.turn<=6):
                        continue
                    if sum(a.slot!=a.v.base for a in (s,m,t))<2:
                        continue
                    u,v=history[j][1],history[k][1]
                    if u is None or v is None or (u.cause,u.lag,v.cause,v.lag)!=(s.action,d,m.action,e):
                        continue
                    if history[i][0]!=s.action:
                        continue
                yield (s.action,d,m.action,e,t.action)


def run(engine,out,n,m,h,edits,contrasts,width=16):
    if edits<1 or contrasts<1 or width<1:
        raise ValueError("Positive budgets required")
    train,fit,test=[schedule(v,i) for i,v in enumerate((n,m,h))]
    out.mkdir(parents=True,exist_ok=False)
    emit(out/"manifest.json",dict(train=train,fit=fit,test=test,edits=edits,
        contrasts=contrasts,max_games=limits(n,m,h,edits,contrasts),width=width,
        actors=[A_SHA,U_SHA],engine=getattr(engine,"identity",None),
        files={p.name:hashlib.sha256(p.read_bytes()).hexdigest()
               for p in Path(__file__).parent.glob("*.py")}))
    def execute(tasks,split):
        for i in range(0,len(tasks),width):
            batch=tasks[i:i+width]
            runs=engine.play([(r,a) for r,a,_ in batch])
            for (r,a,tag),trace in zip(batch,runs,strict=True):
                emit(out/(split+".jsonl"),dict(seed=r["seed"],tag=tag,
                     trace=asdict(trace)),True)
                yield r,a,tag,trace

    def stop(reason):
        emit(out/"summary.json",dict(stopped=reason,counts=engine.stats()))
        return False

    books={r["seed"]:Book(12000+i) for i,r in enumerate(train)}
    def collect(tasks):
        for r,a,tag,trace in execute(tasks,"discovery"):
            books[r["seed"]].add(trace,a if isinstance(a,Job) else None)
    def expand():
        for _ in range(edits):
            assignments=allocate(books)
            tasks=[(r,assignments[r["seed"]],"edit") for r in train if r["seed"] in assignments]
            if not tasks:
                break
            collect(tasks)
    collect([(r,Job(),"base") for r in train])
    expand()
    # Compose from the disjoint half of the openings, then recursively edit the
    # actual new branches. No stitched latent state enters the simulator.
    halves=[Graph.pool({r["seed"]:books[r["seed"]] for i,r in enumerate(train) if (i//4)%2==s})
            for s in (0,1)]
    collect([(r,Proposal(halves[1-(i//4)%2]),"compose") for i,r in enumerate(train)
             if halves[1-(i//4)%2].edges])
    expand()
    g=Graph.pool(books)
    seen_triples={t for b in books.values() for r in b.runs.values() for t in triples(r)}
    emit(out/"graph.json",g.dump())
    for s,book in books.items():
        depths=[sum(step.slot!=step.v.base and 3<=step.v.turn<=6 for step in r.steps)
                for r in book.runs.values()]
        emit(out/"witness.jsonl",dict(seed=s,midgame_edit_counts=depths,
             replications=book.replications,tests=[asdict(t) for t in book.evidence()]),True)
    if not any(g.weight(e)>0 for edges in g.edges.values() for e in edges):
        return stop("No transferable interactions with pooled positive support")

    # New deals. Sample action interventions without consulting the result.
    tasks=[]
    for i,(r,_,_,ref) in enumerate(execute([(r,Proposal(g),"proposal") for r in fit],"selection")):
        alts=list(alternatives(g,ref))
        random.Random(33897+i).shuffle(alts)
        alts.sort(key=lambda p:(p.reference.steps[p.at].slot==p.reference.steps[p.at].v.base,
                                p.reference.steps[p.at].v.turn>6))
        tasks.extend((r,a,dict(at=a.at,alt=a.alt)) for a in alts[:contrasts])
    student=Student()
    for r,p,_,z in execute(tasks,"selection"):
        student.observe(r["seed"],p,z)
    emit(out/"student.json",student.dump())
    if not any(len(groups)>=student.min_roots and any(
               gap>0 for group in groups.values() for _,gap in group)
               for groups in student.samples.values()):
        return stop("No supported action pair with any positive terminal difference")

    student=Student.load(json.loads((out/"student.json").read_text(encoding="utf8")))
    arms=dict(B=Job(),G=Proposal(g),reset=Reset(g),shuffle=Proposal(scrambled(g)),
              tail=Restricted(student,{3,4,5,6}),E=Restricted(student,{5,6}),
              L=Restricted(student,{3,4}),J=student)
    rows={r["seed"]:dict(r) for r in test}
    # Verify that arms with equal histories get exactly the same public menus.
    current=None
    for r,_,name,trace in execute([(r,a,k) for r in test for k,a in arms.items()],"heldout"):
        s=r["seed"]
        if s!=current:
            seen={}
            current=s
        prefix=()
        for step in trace.steps:
            if seen.setdefault(prefix,step.v)!=step.v:
                raise ValueError("Identical evaluation prefix diverged")
            prefix+=(step.slot,)
        if seen.setdefault(prefix,trace.result)!=trace.result:
            raise ValueError("Identical evaluation actions had different outcomes")
        rows[s][name]=trace.result
        if name=="G":
            fresh=sorted(set(triples(trace,g))-seen_triples)
            rows[s]["new_chain"]=bool(fresh)
            emit(out/"new_chains.jsonl",dict(seed=s,chains=fresh),True)
    cells=defaultdict(list)
    for r in rows.values():
        cells[r["seat"],r["first"]].append(r)
    diffs={a+"-"+b:_stats(cells,{a:1,b:-1},h) for a,b in
           [("G","B"),("G","reset"),("G","shuffle"),("J","B"),("J","tail"),("J","E"),("J","L")]}
    emit(out/"summary.json",dict(counts=engine.stats(),contrasts=diffs,
                                 new_chain_openings=sum(r["new_chain"] for r in rows.values()),
                                 scores={k:sum(r[k] for r in rows.values())/h for k in arms}))
    return True


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dll",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--device",default="cpu")
    p.add_argument("--transport",choices=["pipe","shm"],default="pipe")
    for name in ("discover","fit","holdout","edits","contrasts","max-games"):
        p.add_argument("--"+name,required=True,type=int)
    p.add_argument("--run-new-games",action="store_true")
    a=p.parse_args()
    sizes=(a.discover,a.fit,a.holdout,a.edits,a.contrasts)
    cost=limits(*sizes)
    for i,n in enumerate(sizes[:3]):
        schedule(n,i)
    if min(sizes)<=0 or not a.run_new_games or cost>a.max_games or a.out.exists():
        p.error(f"No start. Require --run-new-games, unused output, positive budgets and cap >= {cost}.")
    from .interaction_live import Engine
    engine=Engine(a.dll,a.device,a.transport)
    run(engine,a.out,*sizes)


if __name__=="__main__":
    main()
