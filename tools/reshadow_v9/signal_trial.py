"""Read-only, paired policy microscope on pre-existing training-domain tapes.

An observation goes in once per linked action pair. Scores never enter a
model. Values, timing, and matched-arm changes here are diagnostics, not
training examples, a substitute for fresh games, or a promotion criterion.
"""
import argparse
import gzip
import json
import math
from collections import Counter,defaultdict
from pathlib import Path

import numpy as np
import torch

from . import resource_guard
from .bridge_fit import packets, graph_for, sha, read, write, ROSTER, GRAPH, TREE
from .paired_evidence import weights_sha256
from .schema import OBSERVATION_SCHEMA
from .train_v9 import load_checkpoint
from .wave_client import collate_samples_to_batch


def align(cost, finished, edges, keep, kind):
    scores=defaultdict(dict)
    for arm in finished:
        p,r,z=arm["parent"],arm["role"],arm["score"]
        if p not in keep:continue
        if r in scores[p] or z not in (0,.5,1):raise ValueError("bad terminal evidence")
        scores[p][r]=z
    links=defaultdict(list);seen=set()
    for row,p,role,lane,previous,turn,k,fork,a,b in edges:
        if p not in keep or not fork:continue
        if role!=0 or a==b or row in seen:raise ValueError("bad edge")
        links[p].append((row,turn,k,a,b));seen.add(row)
    if set(scores)!=keep:raise ValueError("missing roots")
    rows=[]
    for p in sorted(keep):
        idx=links[p];s=cost["ladder_rows"][p]
        if (len(idx)!=len(s["at"]) or s["shared"] or [r[2] for r in idx]!=s["at"]
                or [r[1] for r in idx]!=s["turns"]):
            raise ValueError("different spine")
        n=len(idx)
        if not n:continue
        ledger=scores[p]
        if (len(ledger)!=n+1 or (0 in ledger)==(1 in ledger)
                or set(ledger)-{0,1}!=set(range(2,n+2))):
            raise ValueError("incomplete ladder")
        terminal=ledger[0 if 0 in ledger else 1]
        cuts=[ledger[2+j] for j in range(n)]+[terminal]
        order=None
        if kind=="release":
            order=cost["order_rows"][p]
            if order["changed"]+order["hold_changes"]!=n:
                raise ValueError("wrong decision order")
        for j,(r,turn,k,a,b)in enumerate(idx):
            tag=("order" if j<order["changed"] else "wait") if order else "reserve"
            # Immediate: stop immediately after this change. Full: execute
            # remaining recommendations; both contrasted with exiting now.
            rows.append(dict(row=r,p=p,turn=turn,k=k,a=a,b=b,prior=cuts[j],
                             one=cuts[j+1]-cuts[j],full=terminal-cuts[j],
                             first=j==0,later=idx[-1][1]>turn,kind=tag))
    return rows


def source(jobs,spec):
    d=jobs/spec["campaign"];w=d/"wave"
    if d.resolve()!=d or jobs not in d.parents:raise ValueError("unsafe source")
    for f,h in spec["bind"].items():
        file=d/f
        if file.resolve()!=file or d not in file.parents or sha(file)!=h:
            raise ValueError("changed tape "+f)
    p=read(w/"protocol.json");c=read(w/"wave_accounting.json")
    if (p["split"]!="train" or p["seed_domain"]!=0 or p["mode"]!="handoff" or
            p["ladder"]!="v9.exit-ladder/1" or p["roster_sha256"]!=ROSTER or
            p["observation"]!=OBSERVATION_SCHEMA or c["complete_prefix"]!=p["count"]
            or c["fork_fallbacks"] or sha(w/"rule_graph.json").upper()!=GRAPH
            or sha(w/"rule_tree.json").upper()!=TREE):
        raise ValueError("wrong protocol")
    if spec["kind"]=="reserve":
        keep=set(read(d/"diagnostics.json")["exclude"])
        with np.load(d/"records/handoff_meta.npz",allow_pickle=False)as data:
            if keep.intersection(data["parent"]):raise ValueError("in-sample")
    elif spec["kind"]=="release":
        keep=set(range(p["count"]))
    else:raise ValueError("unexpected cohort")
    with gzip.open(w/"links.jsonl.gz","rt") as f:
        rows=align(c,read(w/"isolated_arms.json")["rows"],map(json.loads,f),keep,spec["kind"])
    if len(keep)!=spec["roots"] or len(rows)!=spec["rows"]:raise ValueError("cohort mismatch")
    return w,p,rows


def signature(sample,i):
    a,b=sample.material_ptr[i:i+2]
    return (sample.legal[i].tobytes(),int(sample.subject[i]),int(sample.target[i]),
            int(sample.action_rule[i]),int(sample.product_rule[i]),sample.material_idx[a:b].tobytes())


@torch.inference_mode()
def probe(w,p,rows,actors,dev):
    actions={k:[t[k]for t in rows]for k in ("a","b")}
    wanted={t["row"]:j for j,t in enumerate(rows)}
    graph=graph_for(w,p,actors["reference"],dev)
    for actor in actors.values():actor.invalidate_rule_cache()
    for packet in packets(w,actions,wanted,actors["reference"].spec):
        resource_guard.poll()
        x,index=zip(*packet)
        batch=collate_samples_to_batch(x,device=dev,spec=actors["reference"].spec)
        for one,j in zip(x,index,strict=True):
            a,b=rows[j]["a"],rows[j]["b"]
            rows[j]["alias"]=signature(one,a)==signature(one,b)
        for name,actor in actors.items():
            out=actor(graph,batch,use_rule_cache=True)
            logits=out["logits"].float().cpu().numpy();values=out["value"].cpu().numpy()
            for h,j in enumerate(index):
                t=rows[j];a,b=t["a"],t["b"]
                v=logits[h,:len(x[h].legal)]
                if not np.isfinite(v).all() or not np.isfinite(values[h]):
                    raise ValueError("nonfinite")
                pick=int(v.argmax())
                t[name]=(float(v[a]-v[b]),"a" if pick==a else "b" if pick==b else "other",float(values[h]))
    return rows


def aggregate(rows,names):
    # A sequence with nine interrupted menus is NOT nine independent wins.
    out={}
    for group,pred in [
            ("one",lambda t:t["one"]),("later_only",lambda t:t["full"] if not t["one"] else 0),
            ("full",lambda t:t["full"]),("full_first",lambda t:t["full"] if t["first"] else 0),
            ("full_cross",lambda t:t["full"] if t["later"] else 0)]:
        use=[(t,pred(t))for t in rows if pred(t)]
        if not use:continue
        effects={}
        for name in names:
            roots=defaultdict(list);hit=Counter();pos=[];neg=[]
            for t,y in use:
                margin,pick,v=t[name]
                delta=margin-t["reference"][0]
                sign=1 if y>0 else -1
                roots[t["p"]].append(sign*delta)
                hit["right" if sign*delta>1e-4 else "wrong" if sign*delta< -1e-4 else "flat"]+=1
                hit["plus" if y>0 else "minus"]+=1
                hit["actual_win" if pick==("a" if y>0 else "b") else
                    "other" if pick=="other" else "actual_loss"]+=1
                (pos if y>0 else neg).append(delta)
            u=np.asarray([np.mean(t)for t in roots.values()])
            boot=np.random.default_rng(991).choice(u,(3000,len(u)),replace=True).mean(1)
            effects[name]=dict(n=len(use),roots=len(u),**dict(hit),avg=float(u.mean()),
                              ci=np.quantile(boot,[.025,.975]).tolist(),
                              up=float(np.mean(pos))if pos else None,
                              down=float(np.mean(neg))if neg else None)
        out[group]=effects
    return out


def summarize(rows,names):
    report={}
    for kind in ("reserve","order","wait"):
        items=[t for t in rows if t["kind"]==kind]
        if not items:continue
        overview={}
        for name in names:
            prior=defaultdict(list)
            for t in items:prior[t["p"]].append((t[name][2]-t["prior"])**2)
            overview[name]=dict(Counter(t[name][1]for t in items),
                                brier=float(np.mean([np.mean(v)for v in prior.values()])))
        report[kind]=dict(count=len(items),roots=len(prior),alias=sum(r["alias"]for r in items),
                          overview=overview,contrast=aggregate(items,names))
    return report


def inspect_actor(jobs,record,dev):
    d=jobs/record["campaign"];g=record["generation"]
    ck=d/("v9_C_g%03d.pt"%g)
    if (ck.resolve()!=ck or jobs not in ck.parents or sha(d/"summary.json")!=record["summary"]
            or sha(ck)!=record["checkpoint"]):raise ValueError("mismatched archive")
    actor,_=load_checkpoint(ck,dev)
    if weights_sha256(actor)!=record["actor"]:raise ValueError("wrong state")
    return actor.eval().requires_grad_(False)


def main():
    parser=argparse.ArgumentParser();parser.add_argument("--out",type=Path,required=True)
    arg=parser.parse_args();root=arg.out.resolve()
    if root!=arg.out or (root/"outcome.json").exists():raise ValueError("unsafe destination")
    dev=torch.device("cuda:0");resource_guard.configure(root,dev)
    plan=read(root/"plan.json")
    jobs=root.parent
    if plan["phase"]!="locked-signal-v1":raise ValueError("unfrozen")
    actors={n:inspect_actor(jobs,x,dev)for n,x in plan["policies"].items()}
    totals={}
    for spec in plan["cohorts"]:
        w,p,rows=source(jobs,spec)
        probes=probe(w,p,rows,actors,dev)
        info=summarize(probes,list(actors))
        totals.update(info)
        print("read",spec["kind"],len(probes),[(k,v["alias"])for k,v in info.items()],flush=True)
        # No private observations, seeds or action IDs in the diagnostic output.
        folded=[{k:v for k,v in t.items()if k not in ("a","b","row")}for t in probes]
        write(root/(spec["kind"]+".json"),folded)
    write(root/"outcome.json",dict(plan=sha(root/"plan.json"),groups=totals,
          support={s["kind"]:sha(root/(s["kind"]+".json"))for s in plan["cohorts"]}))
    print("closed, no policy updates",flush=True)


if __name__=="__main__":main()
