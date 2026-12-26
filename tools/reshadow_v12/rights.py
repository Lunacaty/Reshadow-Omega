"""Finite public-history planning with nested permissions and explicit unknowns.

Only exact engine terminal scores can close a leaf. Values are expectations over
a caller-specified finite ensemble, NOT population win probabilities.
"""
from __future__ import annotations
from collections import defaultdict
from dataclasses import dataclass
from fractions import Fraction as F
from functools import lru_cache
from typing import Callable

ZERO, ONE = F(0), F(1)


@dataclass(frozen=True)
class Menu:
    # obs must describe the entire history visible to the actor, not the deal.
    obs: str
    turn: int
    actions: tuple[str, ...]   # ranked proposals, ALL legal options, unique within menu
    uses: frozenset[str]       # actions exercising this individual right in this menu
    alive: bool                # same continuous hand entry is still present

    def __post_init__(self):
        if (not self.obs or not self.actions or self.turn<1 or
            len(set(self.actions))!=len(self.actions) or
            not self.uses.issubset(self.actions) or (not self.alive and self.uses)):
            raise ValueError("Invalid public menu")


@dataclass(frozen=True)
class End:
    score: F

    def __post_init__(self):
        if self.score not in (0,F(1,2),1):
            raise ValueError("Unknown is not a terminal score")


@dataclass(frozen=True)
class Probe:
    worlds: tuple[str,...]
    path: tuple[str,...]
    mass: F


@dataclass
class Bound:
    low: F
    high: F
    witness: dict     # observable history -> legal action attaining the lower bound
    probe: Probe|None

    def interval(self):
        return [float(self.low),float(self.high)]


def strongest(items):
    return max((x for x in items if x is not None),key=lambda p:p.mass,default=None)


def difference(a,b):
    return (a.low-b.high,a.high-b.low)


class Planner:
    """Lazy AND/OR tree. Each world is deterministic once the deal is fixed.

    A public branch controls one action for all still indistinguishable worlds.
    The policy may change after an actual observation. Worlds are never dropped.
    """
    def __init__(self,weights,late=7,*,deviations=None):
        if len(weights)<2 or any(not isinstance(k,str) for k in weights):
            raise ValueError("Supply distinct world keys, including alternative futures")
        w={k:F(str(v)) for k,v in weights.items()}
        if any(p<=0 for p in w.values()) or late<2:
            raise ValueError("Bad weight or horizon")
        if deviations is not None and (type(deviations)!=int or deviations<0):
            raise ValueError("Invalid policy budget")
        self.weights={k:v/sum(w.values()) for k,v in w.items()}
        self.late=late
        self.deviations=deviations
        self.nodes={}
        self.views={}

    def add(self,world,path,node):
        path=tuple(path)
        if world not in self.weights or not isinstance(node,(Menu,End)):
            raise ValueError("Not a registered scenario or receipt")
        if not path:
            if (not isinstance(node,Menu) or not node.uses or
                node.uses==set(node.actions) or node.turn>=self.late):
                raise ValueError("Root needs a real use/defer choice before the horizon")
            if any(self.nodes.get((w,()),node)!=node for w in self.weights):
                raise ValueError("Incompatible public roots")
        else:
            parent=self.nodes.get((world,path[:-1]))
            if not isinstance(parent,Menu) or path[-1] not in parent.actions:
                raise ValueError("Illegal or disconnected transition")
            if isinstance(node,Menu):
                if node.turn<parent.turn or (not parent.alive and node.alive):
                    raise ValueError("Hand epoch or turn reversed")
        key=(world,path)
        if key in self.nodes and self.nodes[key]!=node:
            raise ValueError("Non-deterministic replay")
        if isinstance(node,Menu):
            if self.views.setdefault(node.obs,(path,node))!=(path,node):
                raise ValueError("Same visible history has inconsistent menu or path")
        self.nodes[key]=node

    def unrestricted(self):
        """Price the same receipts with all policy deviations open. No new games."""
        all_actions=Planner(self.weights,self.late)
        all_actions.nodes=self.nodes
        all_actions.views=self.views
        return all_actions.solve()

    def solve(self):
        worlds=tuple(self.weights)
        if any((w,()) not in self.nodes for w in worlds):
            raise ValueError("Missing root. Cannot condition on survivors")
        now=self.nodes[worlds[0],()].turn

        @lru_cache(None)
        def evaluate(path,group,mode,credits):
            v=self.nodes[group[0],path]
            choices=[]
            optional=bool(set(v.actions)-v.uses)
            for a in v.actions:
                use=a in v.uses
                if not path and (mode=="now")!=use:
                    continue
                # A mandatory action cannot be refused. Only an optional right is priced.
                if mode!="now" and optional and use:
                    if v.turn==now or (isinstance(mode,int) and v.turn>=mode):
                        continue
                # Scope restriction is identical across arms. A non-use fallback
                # exists even if the base is a use and the budget is exhausted.
                extra=0
                if path and credits is not None:
                    fallback=next((x for x in v.actions if x not in v.uses),None)
                    extra=int(a not in (v.actions[0],fallback))
                    if extra>credits:
                        continue
                choices.append((a,extra))
            if not choices:
                raise ValueError("No admissible policy")
            def child(action,extra):
                new=path+(action,)
                low=high=ZERO
                missing=[]
                groups=defaultdict(list)
                picks={v.obs:action}
                candidates=[]
                # Total probability that ANY admissible holding policy can reach
                # a voluntary late use. A ceiling on the value of that right.
                reaches=mode=="reach" and optional and action in v.uses and v.turn>=self.late
                for w in group:
                    p=self.weights[w]
                    nxt=self.nodes.get((w,new))
                    if reaches:
                        low+=p
                        high+=p
                    elif mode=="reach" and not v.alive:
                        continue
                    elif nxt is None:
                        high+=p
                        missing.append(w)
                    elif isinstance(nxt,End):
                        if mode!="reach":
                            low+=p*F(nxt.score)
                            high+=p*F(nxt.score)
                    else:
                        groups[nxt.obs].append(w)
                if missing:
                    candidates.append(Probe(tuple(missing),new,sum(self.weights[w] for w in missing)))
                for g in groups.values():
                    c=evaluate(new,tuple(g),mode,None if credits is None else credits-extra)
                    low+=c.low
                    high+=c.high
                    picks.update(c.witness)
                    candidates.append(c.probe)
                return Bound(low,high,picks,strongest(candidates))
            arms=[child(*a) for a in choices]
            guaranteed=max(arms,key=lambda c:c.low)
            upper=max(c.high for c in arms)
            # The optimistic competitor determines what is still worth opening.
            promising=[c.probe for c in arms if c.high==upper and c.high>guaranteed.low]
            return Bound(guaranteed.low,upper,guaranteed.witness,strongest(promising))

        values={name:evaluate((),worlds,mode,self.deviations) for name,mode in
                (("S","now"),("H","free"),("B",self.late),("P",self.late+1),("R","reach"))}
        return Price(values,now,self.late,self.deviations)


class Price:
    def __init__(self,values,turn,late,credits):
        self.values=values
        self.turn=turn
        self.late=late
        self.credits=credits
        S,H,B,P,R=[values[k] for k in ("S","H","B","P","R")]
        # V(B) <= V(P) <= V(H) and V(H)-V(B) <= Pr(max reach).
        # Using these bounds does not assume a successful conversion at T7.
        self.net=difference(H,S)
        self.cost=difference(S,B)
        self.late_gain=(max(ZERO,H.low-B.high),min(R.high,H.high-B.low))
        self.turn_gain=(max(ZERO,P.low-B.high),min(R.high,P.high-B.low))
        if any(l>u for l,u in (self.late_gain,self.turn_gain)):
            raise ValueError("Inconsistent nested restrictions")
        self.net=(max(self.net[0],B.low-S.high),min(self.net[1],B.high+R.high-S.low))
        lo,hi=self.net
        if lo>hi:
            raise ValueError("Inconsistent decision bounds")
        self.verdict=("defer" if lo>0 else "use_now" if hi<0 else
                      "tie" if lo==hi==0 else "unknown")

    def next_probe(self,*,attribution=False):
        if self.verdict!="unknown" and not attribution:
            return None
        V=self.values
        arms=("H","S") if self.verdict=="unknown" else ("B","P","H","S")
        candidates=[V[k] for k in arms if V[k].probe]
        # Do not estimate the capacity or draw a fresh future if the main
        # decision is settled. Prefer high unresolved probability mass.
        c=max(candidates,key=lambda b:(b.probe.mass,b.high-b.low),default=None)
        return None if c is None else c.probe

    def report(self):
        # If even the optimistic reach mass cannot cover the cheapest possible
        # cost, a successful line need not be found to reject deferral.
        ceiling=self.values["R"].high
        required=max(ZERO,self.cost[0])
        return dict(scope="finite worlds",deviations=self.credits,root=self.turn,late=self.late,
                    values={k:v.interval() for k,v in self.values.items()},
                    late_right=list(map(float,self.late_gain)),cutoff_turn_right=list(map(float,self.turn_gain)),
                    min_cost_over_max_reach=float(required/ceiling) if ceiling else None,
                    reach_below_cost=ceiling<required,
                    net=list(map(float,self.net)),signed_cost=list(map(float,self.cost)),
                    decision=self.verdict)

    def action(self,obs):
        if self.verdict not in ("use_now","defer"):
            return None
        # A witness is an executable contingent plan. Unknown histories must
        # defer to a legal fallback, never look up worlds or oracle suffixes.
        return self.values["S" if self.verdict=="use_now" else "H"].witness.get(obs)


def advance(planner,transition:Callable,limit,*,attribution=False):
    """Request actual missing engine results. No inferred or synthetic outcomes."""
    cost=0
    while True:
        price=planner.solve()
        p=price.next_probe(attribution=attribution)
        if not p or cost+len(p.worlds)>limit:
            return price,cost
        for w in p.worlds:
            node=transition(w,p.path)
            if node is None:
                return planner.solve(),cost
            planner.add(w,p.path,node)
            cost+=1
