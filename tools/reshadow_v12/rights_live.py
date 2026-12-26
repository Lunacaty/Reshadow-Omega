"""Opt-in, offline, one-root continuation pricing with the frozen V10 actors.

The right is the choice to initiate a direct PlayCard of a given continuous
hand entry. Automatic loss, fusion, prompts and cancellation remain real rules.
This is not a posterior over the opponent's hidden hand.
"""
from __future__ import annotations
import argparse
from dataclasses import asdict
import json
from pathlib import Path
import random

from .rights import Planner, Menu, End
from .train import emit, A_SHA, U_SHA


def hand(o):
    # V9Observation uses exactly these actor-local coordinates in extended mode.
    # Neither physical engine ID nor its deck position is needed.
    def key(j):
        r=o["entity"][j]
        return round(float(r[15])*32)-1,round(float(r[12])*4)
    rows={int(j):key(int(j)) for j in o["own_hand_rows"]}
    if len(set(rows.values()))!=len(rows) or any(k<0 or v<1 for k,v in rows.values()):
        raise ValueError("Ambiguous actor-local hand entries")
    return rows


class Trace:
    def __init__(self,seat,root_number,slot,forced=(),planner=None,world=None):
        self.seat=seat
        self.root_number=root_number
        self.slot=slot
        self.forced=forced
        self.planner=planner
        self.world=world
        self.eligible=0
        self.focus=None
        self.tail=None
        self.path=[]
        self.nodes=[]

    def observe_frame(self,f,seal,base):
        o=f["observation"]
        t=int(o["turn"])
        if t<3:
            return
        slots=f["options"]
        g=o["global_vec"]
        is_main=(not f["prefix"] and not o["is_choice_prompt"] and g[80]>.5)
        rows=hand(o)
        plays={j:rows[a["entity_index"]] for j,a in enumerate(slots)
               if is_main and a["step"]==0 and a["kind"]==0 and a["entity_index"] in rows}
        if self.focus is None:
            if t!=3 or not plays or len(slots)<2:
                return
            self.eligible+=1
            if self.eligible!=self.root_number:
                return
            slot=next(iter(plays)) if self.slot is None else self.slot
            if slot not in plays:
                raise ValueError(f"Select a legal direct play among {list(plays)}")
            self.focus=plays[slot]
            self.root_slot=slot
            sizes=tuple(round(float(g[j])*40) for j in (15,16))
            self.tail=sizes if self.seat==0 else sizes[::-1]
        # The visible order of this exact menu binds slot -> action. Repeated
        # names are kept. Only the base action is moved to the front of the ranking.
        actions=(str(base),)+tuple(str(j) for j in range(len(slots)) if j!=base)
        uses=frozenset(str(j) for j,k in plays.items() if k==self.focus)
        v=Menu(seal,t,actions,uses,self.focus in rows.values())
        if self.planner is not None:
            previous=self.planner.nodes.get((self.world,tuple(self.path)))
            if previous is not None and previous!=v:
                raise ValueError("Requested branch cannot be replayed")
        self.nodes.append(v)

    def actor(self):
        def choose(i,v):
            if self.focus is None:
                return v.base
            if len(self.nodes)!=len(self.path)+1 or self.nodes[-1].obs!=v.seal:
                raise ValueError("Observation and actor lost synchronization")
            k=len(self.path)
            a=self.forced[k] if k<len(self.forced) else str(v.base)
            if a not in self.nodes[-1].actions:
                raise ValueError("Illegal forced choice")
            self.path.append(a)
            return int(a)
        return choose

    def ingest(self,planner,world,result):
        if not self.nodes or len(self.path)!=len(self.nodes) or tuple(self.path[:len(self.forced)])!=self.forced:
            raise ValueError("Root absent, prefix invalid or truncated. Do not discard this world.")
        for i,v in enumerate(self.nodes):
            planner.add(world,self.path[:i],v)
        planner.add(world,self.path,End(result))

    def receipt(self,world,result):
        return dict(world=world,path=self.path,forced=self.forced,result=result,
                    observations=[dict(asdict(v),uses=sorted(v.uses)) for v in self.nodes])


def collect(engine,out,row,*,worlds,cap,deviations,root_number=1,slot=None,late=7):
    if not 2<=worlds<=128 or cap<worlds or root_number<1 or late<=3:
        raise ValueError("Invalid bounds")
    out.mkdir(parents=True,exist_ok=False)
    # The first lane is the unmodified deal. Siblings vary no hidden hand or
    # opponent model. Draw the tail permutation seeds before inspecting outcomes.
    tails=random.Random(982661).sample(range(1,2**30),worlds-1)
    p=Planner({str(j):1 for j in range(worlds)},late,deviations=deviations)
    emit(out/"manifest.json",dict(row=row,seeds=tails,rights="direct PlayCard initiation",
        scope="post-mulligan suffixes; fixed original hidden hands",models=[A_SHA,U_SHA],
        engine=engine.identity,root_number=root_number,slot=slot,cap=cap,late=late,deviations=deviations))
    def batch(keys,forced,tail=None):
        probes=[Trace(row["seat"],root_number,slot,forced,p,k) for k in keys]
        tasks=[(row,agent) for agent in probes]
        variants=None if tail is None else [(tails[int(k)-1],*tail) for k in keys]
        runs=engine.play(tasks,opening_tails=variants)
        for k,a,r in zip(keys,probes,runs,strict=True):
            a.ingest(p,k,r.result)
            emit(out/"paths.jsonl",a.receipt(k,r.result),True)
        return probes[0]

    first=batch(["0"],())
    for offset in range(1,worlds,16):
        batch([str(k) for k in range(offset,min(worlds,offset+16))],(),first.tail)
    while True:
        value=p.solve()
        probe=value.next_probe(attribution=True)
        emit(out/"bounds.jsonl",dict(value.report(),spent=engine.scored),True)
        if probe is None or len(probe.worlds)>cap-engine.scored:
            break
        # Evaluate the entire missing information set. No peeking at a winner.
        for ref in (True,False):
            keys=[w for w in probe.worlds if (w=="0")==ref]
            for i in range(0,len(keys),16):
                batch(keys[i:i+16],probe.path,None if ref else first.tail)
    all_legal=p.unrestricted()
    emit(out/"result.json",dict(value.report(),counts=engine.stats(),focus_slot=first.root_slot,
         unrestricted=all_legal.report(),
         policies={k:v.witness for k,v in value.values.items() if k!="R"},
         exact=all(v.low==v.high for k,v in value.values.items() if k!="R")))
    return value


def reprice(out,*,late=7,deviations=None):
    """Use only saved paths. A trial missing from the receipt set stays open."""
    out=Path(out)
    manifest=json.loads((out/"manifest.json").read_text(encoding="utf-8"))
    p=Planner({str(j):1 for j in range(1+len(manifest["seeds"]))},late,deviations=deviations)
    with (out/"paths.jsonl").open(encoding="utf-8") as source:
        for row in source:
            r=json.loads(row)
            w,path,obs=r["world"],r["path"],r["observations"]
            if len(obs)!=len(path) or path[:len(r["forced"])]!=r["forced"]:
                raise ValueError("Incomplete or incompatible path receipt")
            for i,v in enumerate(obs):
                p.add(w,path[:i],Menu(v["obs"],v["turn"],tuple(v["actions"]),
                                      frozenset(v["uses"]),v["alive"]))
            p.add(w,path,End(r["result"]))
    return p.solve()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dll",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    for k in ("seed","seat","first","worlds","cap","deviations"):
        p.add_argument("--"+k,type=int,required=True)
    p.add_argument("--root-number",type=int,default=1)
    p.add_argument("--slot",type=int)
    p.add_argument("--late",type=int,default=7)
    p.add_argument("--run-new-games",action="store_true")
    a=p.parse_args()
    if (not a.run_new_games or a.seat not in (0,1) or a.first not in (0,1)
        or not 0<a.seed<2**31 or a.deviations< -1 or a.out.exists()):
        p.error("No start. Need an unused directory, valid inputs and --run-new-games")
    from .interaction_live import Engine
    engine=Engine(a.dll)
    collect(engine,a.out,dict(seed=a.seed,seat=a.seat,first=a.first),
            worlds=a.worlds,cap=a.cap,deviations=None if a.deviations==-1 else a.deviations,
            root_number=a.root_number,slot=a.slot,late=a.late)


if __name__=="__main__":
    main()
