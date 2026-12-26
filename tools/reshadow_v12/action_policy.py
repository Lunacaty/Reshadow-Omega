"""Per-action nonparametric policy improvement from matched real terminal returns."""
from collections import defaultdict
from dataclasses import dataclass
from math import exp
from .interaction import Controller, distance


@dataclass(frozen=True)
class Proposal:
    """Run the interaction graph, optionally overriding one action at a proven prefix."""
    graph: object
    reference: object=None
    at: int=-1
    alt: int=-1

    def actor(self):
        controller=Controller(self.graph)
        def choose(i,v):
            if i<=self.at and self.reference.steps[i].v!=v:
                raise ValueError("Prefix mismatch in advantage comparison")
            slot=controller.pick(v,self.alt if i==self.at else None)
            if i<self.at and self.reference.steps[i].slot!=slot:
                raise ValueError("Controller changed before comparison")
            return slot
        return choose


def alternatives(graph,run):
    for i,s in enumerate(run.steps):
        unique=s.v.unique()
        if s.v.menu[s.v.base] not in unique or s.action not in unique:
            continue
        if s.slot!=s.v.base:
            yield Proposal(graph,run,i,s.v.base)
        else:
            # No positive-support cutoff. This includes actions absent from the graph.
            for j in unique.values():
                if j!=s.slot:
                    yield Proposal(graph,run,i,j)


def context(v,previous):
    return (v.turn,v.x,tuple(sorted(v.menu)),tuple(previous[-2:]))


def kernel(c,d):
    t,x,m,h=c
    u,y,n,j=d
    a,b=set(m),set(n)
    return exp(-10*distance(x,y)-abs(t-u)-2*(1-len(a&b)/len(a|b))-(tuple(h)!=tuple(j)))


class Student:
    """Scores any legal semantic action against the current greedy reference.

    Only matched outcomes enter this learner. No privileged goal, oracle route,
    graph, solver, simulator or empirical outcome is queried at decision time.
    """
    def __init__(self,min_roots=2):
        self.min_roots=min_roots
        self.samples=defaultdict(lambda:defaultdict(list))

    def observe(self,group,proposal,other):
        ref=proposal.reference
        i=proposal.at
        if i<0 or i>=min(len(ref.steps),len(other.steps)) or ref.steps[:i]!=other.steps[:i]:
            raise ValueError("Missing paired prefix")
        s,z=ref.steps[i],other.steps[i]
        if s.v!=z.v or proposal.alt!=z.slot or s.action==z.action:
            raise ValueError("Unmatched comparison")
        if s.action not in s.v.unique() or z.action not in s.v.unique():
            raise ValueError("Ambiguous action")
        if ref.result not in (0,.5,1) or other.result not in (0,.5,1):
            raise ValueError("Invalid outcome")
        if z.slot==s.v.base:
            pair=(s.action,z.action)
            gap=ref.result-other.result
        elif s.slot==s.v.base:
            pair=(z.action,s.action)
            gap=other.result-ref.result
        else:
            raise ValueError("No greedy reference")
        c=context(s.v,[p.action for p in ref.steps[:i]])
        self.samples[pair][group].append((c,gap))

    def estimate(self,pair,c):
        total=weight=0.
        supported=0
        for group in self.samples.get(pair,{}).values():
            w,gap=max(((kernel(c,old),y) for old,y in group),key=lambda t:t[0])
            # One vote per opening. Far-away evidence cannot force a deviation.
            if w>=.1:
                total+=w*gap
                weight+=w
                supported+=1
        return total/(1+weight) if supported>=self.min_roots else 0.

    def choose(self,v,prev):
        c=context(v,prev)
        base=v.menu[v.base]
        best=v.base
        score=0.
        available=v.unique()
        if base in available:
            for a,j in sorted(available.items()):
                value=self.estimate((a,base),c)
                if value>score:
                    best,score=j,value
        return best

    def actor(self):
        prev=[]
        def choose(i,v):
            best=self.choose(v,prev)
            prev.append(v.menu[best])
            return best
        return choose

    def dump(self):
        return dict(min_roots=self.min_roots,samples=[
            [a,b,list(groups.values())] for (a,b),groups in sorted(self.samples.items())])

    @classmethod
    def load(cls,raw):
        obj=cls(raw["min_roots"])
        for a,b,groups in raw["samples"]:
            for i,group in enumerate(groups):
                obj.samples[a,b][i]=group
        return obj
