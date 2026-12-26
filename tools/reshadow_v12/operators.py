"""Deterministic, role-visible V10 menu operators for one turn. No per-card lookup."""
from dataclasses import dataclass, field
import hashlib
import numpy as np

from .coverage import BASE, BUILD, FIGHT, choose

MAIN, TARGET, NATIVE, CANCEL = 0, 1, 6, 7
PLAY, ATTACK, END, EXTRA = 0, 6, 7, 5


def is_assist(f):
    opts=f["options"]
    return len(opts)==1 and opts[0]["step"]==NATIVE and opts[0]["extra"][15]==12


def public(f):
    o=f["observation"]
    g=o["global_vec"]
    p=f.get("v106_probe")
    if p is None:
        raise ValueError("Main decision missing public probe")
    # Current enemy board attack is a pressure feature, never a survival certificate.
    attack=sum(round(float(x[16])*10) for x in o["entity"] if x[1]>.5 and x[7]<-.5)
    margin=round(float(g[1])*20)-attack
    roles=list(map(int,p["hand_ast_role"]))
    costs=p["hand_eff_cost"]
    generator=any(r>=0 and r & 4 for r in roles)
    recycle=any(r>=0 and r & 2 for r in roles)
    paired=any(r>=0 and r & 1 and any(k!=j and price==0 for k,price in enumerate(costs))
               for j,r in enumerate(roles))
    valid=p["cond_valid"]
    cap=float(p["base_capacity"][4]) if valid[4] else 0.
    flags=(margin<=4,generator,sum(c==0 for c in costs)>=2,cap>=8,g[13]<g[14],recycle)
    return sum(int(flag)<<k for k,flag in enumerate(flags)), int(paired), int(paired and margin>4)


def inventory(f):
    p=f["v106_probe"]
    result={}
    for j,row in enumerate(p["hand_rows"]):
        role=int(p["hand_ast_role"][j])
        deltas=p["raw_delta"][j]
        good=p["valid"][j]
        loss=max([0.]+[float(x) for x,ok in zip(deltas,good) if ok])
        result[int(row)]=(role>=0 and bool(role & 4),loss>0)
    return result


def reserve(f, order, produced):
    info=inventory(f)
    opts=f["options"]
    if not produced:
        for i in order:
            o=opts[i]
            if o["kind"]==PLAY and info.get(o["entity_index"],(False,False))[0]:
                return i,True
    # Re-evaluate after every real action. Only direct hand plays are suppressed.
    for i in order:
        o=opts[i]
        if o["kind"] in (EXTRA,):  # never force an extra-PP toggle
            if i==order[0]:
                return i,produced
            continue
        if o["kind"]!=PLAY or not info.get(o["entity_index"],(False,False))[1]:
            return i,produced
    return order[0],produced


def contest(f,order):
    opts=f["options"]
    obs=f["observation"]
    # Resolve native targets on every step, including a collapsed single target.
    # Prefer an apparent kill on the largest attacker, then face, then the actor.
    def best(i):
        o=opts[i]
        value=(0,0)
        if o["kind"]!=ATTACK or o["step"] not in (MAIN,TARGET):
            return value
        for j in o["native_indices"]:
            if obs["legal"][j,16]>.5:
                value=max(value,(1,0))
                continue
            s,t=int(obs["subject"][j]),int(obs["target"][j])
            if s<0 or t<0:
                continue
            attacker,victim=obs["entity"][s],obs["entity"][t]
            if victim[7]<0 and victim[1]>.5 and victim[34]<.5 and attacker[16]>=victim[18]:
                value=max(value,(2,float(victim[16])))
        return value
    return max(order,key=best)


@dataclass
class Path:
    policy: tuple
    facts: list = field(default_factory=lambda:[-1]*4)
    prefixes: list = field(default_factory=lambda:[None]*4)
    selected: list = field(default_factory=lambda:[0]*4)
    made: list = field(default_factory=lambda:[False]*4)
    trace: object = field(default_factory=hashlib.sha256)
    assists: int=0
    changed: int=0
    ability: tuple|None=None

    def act(self,f,scores,own,observation_digest):
        if own:
            self.trace.update(observation_digest)
            p=f.get("v106_probe")
            if p is not None:
                for k in ("hand_rows","hand_ast_role","hand_eff_cost","raw_delta",
                          "valid","base_capacity","cond_valid"):
                    self.trace.update(np.asarray(p[k]).tobytes())
        opts=f["options"]
        turn=int(f["observation"]["turn"])
        main=(own and not f["prefix"] and not f["observation"]["is_choice_prompt"]
              and (opts[0]["step"]==MAIN or is_assist(f)))
        if main and turn==7 and self.ability is None:
            _,reach,safe=public(f)
            self.ability=(reach,safe)
        if is_assist(f):
            self.assists+=1
        pick=0
        if len(opts)>1:
            if len(scores)!=len(opts) or not np.isfinite(scores).all():
                raise ValueError("Action scores do not match current menu")
            order=sorted(range(len(opts)),key=lambda i:-scores[i])
            pick=order[0]
            if own and 3<=turn<=6:
                d=turn-3
                if main and self.facts[d]<0:
                    self.facts[d]=public(f)[0]
                    self.prefixes[d]=self.trace.hexdigest()
                    self.selected[d]=choose(self.policy[d],self.facts[d])
                if main and self.selected[d]==BUILD:
                    pick,self.made[d]=reserve(f,order,self.made[d])
                elif self.selected[d]==FIGHT and (main or (f["prefix"] and
                        f["prefix"][0]["step"]==MAIN and f["prefix"][0]["kind"]==ATTACK)):
                    pick=contest(f,order)
                self.changed+=int(pick!=order[0])
        if own:
            self.trace.update(int(pick).to_bytes(4,"little"))
        return pick

    def finish(self,value):
        reach,safe=self.ability or (0,0)
        return dict(facts=self.facts,prefix=self.prefixes,digest=self.trace.hexdigest(),
                    score=value,reach=reach,safe=safe,assists=self.assists,changed=self.changed)
