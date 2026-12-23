"""Sealed, two-suffix *training* cuts for a single-policy update.

Read only the matching engine tape, the published action labels and hashes.
Forecast values/virtual actions cannot become rewards. No match from evaluation
may enter this importer. The first visible context is retained, not reconstructed
by rerunning games with a different teacher.
"""
from __future__ import annotations
import gzip
import json
import numpy as np
from .bridge_fit import (sha,read,graph_for,ANCHOR,ROSTER,GRAPH,TREE)
from .schema import OBSERVATION_SCHEMA
from .train_v9 import _restore_replay
from .ladder import condition

METHODS={"20_stop":"first-nonattack-stop/1","21_look":"neural-public-contrast/1"}


def provenance(d,owner,expected):
    name=d.name.removeprefix("v9_campaign_")
    if name not in METHODS or d.resolve()!=d or d.name!="v9_campaign_"+name:
        raise ValueError("unexpected campaign input")
    if sha(d/"outcome.json")!=expected:
        raise ValueError("training input drift")
    rec=read(d/"outcome.json")
    files=rec["source"]
    names=("records/handoff_meta.npz","wave/visible.v9.gz","wave/links.jsonl.gz",
           "wave/wave_accounting.json","wave/protocol.json","wave/models.json",
           "locked.json","plan.json","runtime_v9.json")
    if (set(names)!=set(files) or any((d/f).resolve()!=d/f for f in names)
            or any(sha(d/f)!=files[f] for f in names if f not in names[:2])):
        raise ValueError("mismatched training files")
    w=d/"wave"
    p,r,a=[read(w/(k+".json")) for k in ("protocol","models","wave_accounting")]
    lock=read(d/"locked.json")
    if (p["mode"]!="handoff" or p["split"]!="train" or p["seed_domain"]!=0 or
            not p["conditional_redraw"] or not p["stop_contrast"] or
            bool(p.get("neural_meter"))!=(name=="21_look") or
            p["observation"]!=OBSERVATION_SCHEMA or p["roster_sha256"]!=ROSTER or
            p["graph_sha256"]!=GRAPH or p["rule_tree_sha256"]!=TREE or
            sha(w/"rule_graph.json").upper()!=GRAPH or sha(w/"rule_tree.json").upper()!=TREE or
            not (p["count"]==r["accepted_parent_prefix"]==a["complete_prefix"]==rec["games"]==lock["starts"]) or
            a["fork_fallbacks"] or a["split"]!="train" or a["stop_reason"]!="parent_count" or
            r["visible_format"]!="V9VIS007" or r["version"]!=0 or
            lock["method"]!=METHODS[name] or lock["candidate"]!=owner or
            lock["opponent"]!=ANCHOR or lock["seed"]!=p["seed"] or
            r["weights"]!={"student":owner,"opponent":ANCHOR,"anchor":owner}):
        raise ValueError("ineligible or stale train source")
    return p,a,{k:files[k] for k in names[:2]}


def join(rows,m,base,count):
    if len(rows)!=len(m["is_handoff"]):
        raise ValueError("lost labels")
    parents=set()
    n=valid=same=conflict=0
    delta=0.
    for i,s in enumerate(rows):
        if (not s.training_eligible or not 0<=s.parent_id<count or s.version!=0 or
                s.arm_role not in (0,1,2) or s.visible_row!=m["visible_row"][i] or
                s.parent_id!=m["parent"][i] or s.is_handoff!=m["is_handoff"][i] or
                not np.isfinite(s.old_logits).all()):
            raise ValueError("unbound or imagined row")
        if s.is_handoff:
            if (s.parent_id in parents or s.arm_role!=0 or s.a==s.b or s.b!=int(s.old_logits.argmax()) or
                not 0<=s.a<len(s.legal) or m["baseline_role"][i]!=2 or m["proposal_role"][i]!=1):
                raise ValueError("invalid fork")
            parents.add(s.parent_id)
            s.baseline_role,s.proposal_role=2,1
            s.redraw_a,s.redraw_b=float(m["redraw_a"][i]),float(m["redraw_b"][i])
            if any(not (np.isnan(v) or v in (0.,.5,1.))
                   for v in [s.za,s.zb,s.redraw_a,s.redraw_b]):
                raise ValueError("bad terminal score")
            delta0=s.za-s.zb; delta1=s.redraw_a-s.redraw_b
            if not np.isclose(condition(s),m["effective_difference"][i],equal_nan=True):
                raise ValueError("incorrect suffix join")
            valid+=int(np.isfinite(delta0+delta1))
            same+=int(delta0*delta1>0)
            conflict+=int(delta0*delta1<0)
            n+=1
            if np.isfinite(delta0+delta1):
                delta+=condition(s)
        s.parent_id+=base
    if n==0:raise ValueError("empty training cut")
    return dict(nominated=n,resolved_both=valid,same_nonzero=same,opposite=conflict,net_actual=delta)


def restore(jobs,owner,model,device,digests):
    output=[];counts={};seeds=set();keys=set()
    graph=None
    if set(digests)!=set(METHODS):
        raise ValueError("wrong training sources")
    for k,name in enumerate(METHODS):
        d=jobs/("v9_campaign_"+name);w=d/"wave"
        p,a,h=provenance(d,owner,digests[name])
        if graph is None:graph=graph_for(w,p,model,device)
        if (a["openings_sha256"] in keys or p["seed"] in seeds or p["count"]>=1000000):
            raise ValueError("duplicate or oversized source")
        seeds.add(p["seed"]);keys.add(a["openings_sha256"])
        with np.load(d/"records/handoff_meta.npz",allow_pickle=False) as f:
            m={key:f[key] for key in ("visible_row","is_handoff","parent","redraw_a","redraw_b",
                                       "effective_difference","baseline_role","proposal_role")}
        rows=_restore_replay(d,dict(generation=0,replay_sha256=h,samples=len(m["parent"]),wave_accounting=a))
        bound={s.visible_row:(s.parent_id,s.arm_role,s.a,s.b) for s in rows if s.is_handoff}
        with gzip.open(w/"links.jsonl.gz","rt") as f:
            for line in f:
                row,pid,role,_,_,_,_,fork,aa,bb=json.loads(line)
                if row in bound and (bound.pop(row)!=(pid,role,aa,bb) or not fork):
                    raise ValueError("engine/policy cut discrepancy")
        if bound:raise ValueError("missing engine cuts")
        counts[name]=join(rows,m,k*1000000,p["count"])
        output.extend(rows)
    return graph,output,counts
