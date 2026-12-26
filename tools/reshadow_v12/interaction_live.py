"""Opt-in new-engine bridge. Frozen actors, no symbolic tactic or card-id lookup."""
from __future__ import annotations
from collections import defaultdict
import hashlib
import os
from pathlib import Path

import numpy as np
import torch

from .interaction import Book, Job, Run, Step, View
from .train import ROOT, MAX_TICKS, fixed_models, fingerprint, matchup, score


def rule_signatures(program):
    """Fold typed operator shapes. Numeric indices are only temporary join keys."""
    alphabet=[bytes(x-1 for x in row if x) for row in program.alphabet.tolist()]
    labels=program.labels.tolist()
    bank=[]
    for group,edges in program.levels:
        children=defaultdict(list)
        for parent,child,role in edges.tolist():
            children[parent].append((alphabet[role],bank[child]))
        for j,idx in enumerate(group.tolist()):
            source=(alphabet[labels[idx]],tuple(sorted(children[j])))
            bank.append(hashlib.blake2b(repr(source).encode(),digest_size=12).digest())
    return tuple(bank[r] for r in program.root.tolist())


def encode(f,top,rules,seal):
    """Public structural equality, not a tactical role ontology."""
    obs=f["observation"]
    def rule(i):
        return rules[i] if i>=0 else None
    def atom(o):
        j=int(o["entity_index"])
        entity=None
        if j>=0:
            row=obs["entity"][j]
            # Side, location, kind and current attributes. No local reference or age.
            entity=(rule(obs["entity_rule"][j]),tuple(np.rint(row[:12]).astype(int).tolist()),
                    tuple(np.rint(10*row[[13,16,18,23,24]]).astype(int).tolist()))
        return (int(o["step"]),int(o["kind"]),int(o["mode_id"]),entity,
                tuple(rule(o[k]) for k in ("source_rule","target_rule","product_rule","operator_rule")))
    def tag(option):
        material=(bool(obs["is_choice_prompt"]),prefix,atom(option))
        return hashlib.blake2s(repr(material).encode(),digest_size=12).hexdigest()
    prefix=tuple(atom(x) for x in f["prefix"])
    tags=tuple(tag(o) for o in f["options"])
    g=obs["global_vec"]
    # Undo the public HUD scaling from V9Observation.cs. No preferred sign.
    units=(12,20,20,10,10,2,3,3,10,20,20,9,9,5,5,40,40,30,30,1,1,1,1,1,1,1,1)
    x=np.rint(g[:len(units)]*units).astype(int).tolist()
    e=obs["entity"]
    for side in (1,-1):
        for zone in (0,1):
            rows=e[(e[:,7]*side>.5)&(e[:,zone]>.5)]
            for col in (13,16,18):
                x.append(int(np.rint(10*rows[:,col]).sum()))
    return View(int(obs["turn"]),tags,tuple(x),top,seal,bool(f["fresh"]))


def action_picker(agent):
    return agent.pick if isinstance(agent,Job) else agent.actor()


class Engine:
    def __init__(self,dll,device="cpu",transport="pipe"):
        from tools.reshadow_v10.client import load_model_export
        for key in ("RESHADOW_V10_CRUCIBLE_BOT","RESHADOW_V106_PROBES","RESHADOW_V106_OTK_AUDIT_JSONL",
                    "RESHADOW_V10_LETHAL_BOTH","RESHADOW_V10_AST_OVERFLOW_OPTS"):
            if os.environ.get(key) not in ("",None,"0"):
                raise ValueError("Unexpected engine override: "+key)
        self.dll=Path(dll).resolve(strict=True)
        self.transport=transport
        torch.set_float32_matmul_precision("highest")
        base,foe=fixed_models(ROOT,torch.device(device))
        self.models={True:base,False:foe}
        self.graph=load_model_export(self.dll,device=torch.device(device),cwd=ROOT)
        self.rules=rule_signatures(self.graph.program)
        self.identity=dict(dll=hashlib.sha256(self.dll.read_bytes()).hexdigest(),
                           rules=self.graph.rules_digest,device=str(device),transport=transport)
        self.scored=self.ticks=self.idle=self.calls=0

    def stats(self):
        return dict(scored=self.scored,steps=self.ticks,filler=self.idle,processes=self.calls)

    @torch.no_grad()
    def play(self,tasks,*,opening_tails=None):
        from tools.reshadow_v10.client import V10Client, ONGOING
        n=len(tasks)
        if not n:
            return []
        agents=[action_picker(a) for _,a in tasks]
        history=[hashlib.sha256() for _ in tasks]
        steps=[[] for _ in tasks]
        done=[None]*n
        pairs=np.array([matchup(r) for r,_ in tasks],dtype=np.int32)
        extra=()
        if opening_tails is not None:
            if len(opening_tails)!=n:
                raise ValueError("Opening suffix lane count")
            extra=("--v12-opening-tails="+",".join(".".join(map(str,row)) for row in opening_tails),)
        self.calls+=1
        with V10Client(self.dll,n,matchups=pairs,cwd=ROOT,transport=self.transport,
                       fixed_decks=True,emit_v106_probes=False,process_args=extra) as client:
            for _ in range(MAX_TICKS):
                groups=defaultdict(list)
                actions=np.zeros(n,dtype=np.int32)
                for i,f in enumerate(client.frames):
                    if done[i] is not None:
                        self.idle+=1
                        continue
                    own=f["seat"]==tasks[i][0]["seat"]
                    if f["episode"]!=1 or f["deck"]!=(8 if own else 4):
                        raise ValueError("Unexpected opening")
                    self.ticks+=1
                    if len(f["options"])>1:
                        groups[own].append(i)
                for owner,lanes in groups.items():
                    for j in range(0,len(lanes),64):
                        ii=lanes[j:j+64]
                        out=self.models[owner](self.graph,[client.frames[z] for z in ii],use_rule_cache=True)
                        for i,z in zip(ii,out["logits"].float().cpu().numpy(),strict=True):
                            valid=z[:len(client.frames[i]["options"])]
                            if not np.isfinite(valid).all():
                                raise ValueError("Invalid action logits")
                            actions[i]=valid.argmax()
                for i,f in enumerate(client.frames):
                    if done[i] is not None or f["seat"]!=tasks[i][0]["seat"]:
                        continue
                    history[i].update(fingerprint(f))
                    if hasattr(tasks[i][1],"observe_frame"):
                        tasks[i][1].observe_frame(f,history[i].hexdigest(),int(actions[i]))
                    if f["observation"]["turn"]>=3:
                        v=encode(f,int(actions[i]),self.rules,history[i].hexdigest())
                        slot=agents[i](len(steps[i]),v)
                        if not 0<=slot<len(v.menu):
                            raise ValueError("Illegal proposal")
                        actions[i]=slot
                        steps[i].append(Step(v,slot))
                    history[i].update(int(actions[i]).to_bytes(4,"little"))
                for i,f in enumerate(client.step(actions)):
                    if done[i] is not None or f["outcome"]==ONGOING:
                        continue
                    row,agent=tasks[i]
                    result=score(f["outcome"],row,f["operating_telemetry"])
                    done[i]=Run(tuple(steps[i]),result)
                    if isinstance(agent,Job):
                        agent.check(done[i])
                    self.scored+=1
                if None not in done:
                    return done
        raise RuntimeError("Unfinished experiment")


def probe(engine):
    # Two episodes of one NEW opening, never part of a learning or evaluation set.
    row=dict(seed=1817321167,seat=0,first=0)
    b=Book(91)
    base,=engine.play([(row,Job())])
    b.add(base)
    i=next(i for i,s in enumerate(base.steps) if s.v.turn<=6 and len(s.v.menu)>1)
    v=base.steps[i].v
    edit=Job(base.steps[:i]+(Step(v,(v.base+1)%len(v.menu)),))
    other,=engine.play([(row,edit)])
    b.add(other,edit)
    if other.path[i]==base.path[i] or not any(s.v.x!=v.x for s in base.steps):
        raise ValueError("No action change or static observation channel")
    return dict(engine=engine.stats(),intervention_turn=v.turn,verified_prefix=i,
                menu_width=len(v.menu),own_menus=[len(base.steps),len(other.steps)],
                diff_links=len(list(b.evidence())),trained=False)
