"""Read only sealed paired training trajectories. At identical first menus,
give separate supervision for choosing a course and carrying it after the
first edit. Nothing here is imported by the live network.
"""
from collections import Counter,defaultdict
from pathlib import Path
import hashlib
import numpy as np
from .episode_bank import frames,COLUMNS
from .episode_course import ACTOR,WEIGHTS
from .bridge_fit import sha,read,ROSTER

def motif(how):
    if how.startswith("portfolio-"):
        if any(x in how for x in ("assembly","ingredient","station","spare-inputs")):return 2
        return 1
    if any(x in how for x in ("refresh","new-pool","discount","bridge-budget")):return 3
    if any(x in how for x in ("copy","rebind","save-operand","save-consumer")):return 1
    if any(x in how for x in ("scale","capacity","convert","token","unlock","enhance","reuse","deploy-source")):return 4
    # Pressure-only actions, forced steps, mulligans and verified terminal
    # moves are NOT themselves a plan. Filler can be learned within a route.
    return 0

def build(src,signature):
    if src.resolve()!=src or sha(src/"outcome.json")!=signature:
        raise ValueError("seal mismatch")
    out=read(src/"outcome.json");p=read(src/"wave/protocol.json")
    if (p["mode"]!="natural"or p["split"]!="train"or p["seed_domain"]!=0 or not p["route_slate"]or
         not p["episode_course"]or not p["full_program"]or p["roster_sha256"]!=ROSTER or
         p["count"]!=out["parents"]or out["actor"]!=ACTOR or out["source"]!=WEIGHTS):
        raise ValueError("cannot admit foreign rollout")
    for n,h in out["sha"].items():
        f=src/n
        if not f.resolve().is_relative_to(src)or sha(f)!=h:raise ValueError("data changed: "+n)
    for n,k in (("rule_graph.json","graph_sha256"),("rule_tree.json","rule_tree_sha256")):
        if sha(src/"wave"/n).upper()!=p[k]:raise ValueError("rules changed")
    rows=read(src/"episodes.json");meter=Counter()
    train=[];held=[];needed=set();selected=set()
    trace_rows={}
    for r in rows:
        f=int(r["first"]);left,full,single,ready=r["arms"];parent=int(r["parent"])
        terminal=r["scores"]
        if not all(x in (0,.5,1)for x in terminal):raise ValueError("unknown terminal")
        if f>=0:
            assert full["edits"][:1]==single["edits"][:1]==[f]
            kinds=[motif(full["basis"][i])for i in full["edits"]]
            # Bind the anticipated objective to what the whole AST-led route
            # actually tried to accomplish. Prefer the *earliest* concrete
            # named typed route rather than the terminal tactical action.
            kind=next((k for k in kinds if k),0)
            if not kind and len(full["edits"])>=2:kind=5
        else:kind=0
        if kind:
            o=full["ids"][f];bid=left["ids"][f];picked=next((j for j in full["edits"] if motif(full["basis"][j])),f)
            assert o not in trace_rows
            items=[]
            diff=terminal[1]-terminal[0]
            # If the effort ALSO beats a common first action followed by the
            # incumbent, it's evidence of continuing. Else it trains only
            # local onset/abstention; no reward for long wandering.
            suffix=terminal[1]-terminal[2]
            strict=terminal[1]>max(terminal[k]for k in (0,2,3))
            if (full["edits"] and len(full["edits"])==1) and suffix!=0:
                raise ValueError("inconsistent continuation label")
            label=(parent,f,kind,diff,suffix,strict,o,bid,tuple(full["edits"]),terminal)
            group=(label,full,left,single,ready)
            if int.from_bytes(hashlib.sha256(("options/80/held/%d"%parent).encode()).digest()[:2],"little")%5==0:
                held.append(group)
            else:train.append(group)
            # Keep full paths for a causal learner-owned carry. Roles remain
            # outside the V9 tensors.
            for si,t in enumerate(r["arms"][:3]):
                for j,i in enumerate(t["ids"]):
                    if j>=f:needed.add(i)
            meter["selected"]+=1
            meter["positive"]+=diff>0;meter["negative"]+=diff<0
            meter["positive_continuation"]+=suffix>0;meter["over_all"]+=strict
            meter["ast_specific"]+=kind<5
            meter[f"motif_{kind}"]+=1
    def subset(f):
        for x in frames(f):
            if x.step in needed:yield x.step,x
    tape=dict(subset(src/"episodes.v9.gz"))
    if set(tape)!=needed or not train or not held:raise ValueError("too few complete pairs")
    data=dict(n=len(rows),fit=len(train),held=len(held),retained_frames=len(tape),**meter)
    return train,held,tape,p,data

def targets(groups,tape):
    acts=[];paths=[]
    for label,full,left,single,r in groups:
        parent,f,kind,net,suffix,strict,o,bid,marks,terminal=label
        l,v=tape[bid],tape[o]
        if l.b!=v.b or l.a==v.a or l.turn!=v.turn or l.legal.shape!=v.legal.shape:
            raise ValueError("not a legal common root")
        def same(x,y):
            return x.turn==y.turn and all(np.array_equal(getattr(x,n),getattr(y,n))for n in COLUMNS[:-1])
        if not same(l,v):raise ValueError("mismatched initial context")
        edits=set(marks);last=max(edits);part=[];renew_at=-1
        # Only the first *later* disagreement of 6/7 is causal. Once
        # trajectories diverge, do not attach a paired label to either menu.
        for j in range(f+1,min(len(full["ids"]),len(single["ids"]))):
            a,b=[tape[arm["ids"][j]]for arm in (full,single)]
            if not same(a,b):raise ValueError("continued arms lost common prefix")
            if a.a!=b.a:
                if j in edits and not a.proof:renew_at=j
                break
        for j,i in enumerate(full["ids"]):
            if j<f:continue
            s=tape[i];other=l.a if j==f else s.b
            s.route=kind;s.est=net if j==f else suffix
            s.first=(j==f);s.last=-1;s.original=tape[single["ids"][j]].a if j==renew_at else other
            s.start=float(j==f);s.keep=float(j==renew_at)
            s.gate=s.start+(.65*s.keep)
            # Full route execution can teach the conditional Worker even in a
            # tie, but continuing a losing route doesn't earn selector credit.
            s.exec=(1. if strict else .65 if net>0 else .28) if j in edits else .12
            s.weight=(3. if j==f else .9 if j in edits else .35)
            s.kl=.65 if strict else 1.
            if s.proof:s.gate=0.;s.exec*=.3
            part.append(s)
            if j==f or j in edits or j%4==0 and j<=last:acts.append(s)
        paths.append(part)
        # Anchor distribution where the same root is resolved without
        # intervening. No easier positions from a different data set.
        for j,i in enumerate(left["ids"]):
            if j<=f or j%7:continue
            s=tape[i];s.route=0;s.est=0.;s.gate=0.;s.last=-1;s.exec=.1
            s.first=False;s.original=s.b;s.start=s.keep=0.;s.weight=.4;s.kl=1.
            acts.append(s)
    return acts,paths
