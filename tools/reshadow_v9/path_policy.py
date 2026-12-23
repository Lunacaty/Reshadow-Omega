"""Whole-continuation preference transport, v1.

A logged fork provides two REAL continuations from one common prefix, not a bag of
"good moves". Fit only the ordinary policy's final linear weight with a projected
score-function step. The control net is needed for paired evaluation, not play.
"""
from __future__ import annotations
import argparse
from collections import Counter, defaultdict
import gzip
import hashlib
import json
import math
from pathlib import Path
import time

import numpy as np
import torch
from torch import nn

from . import resource_guard
from .bridge_fit import actor, read, sha, write, source, graph_for, PROBE
from .bridge_trial import report
from .paired_evidence import weights_sha256, read_history
from .train_v9 import load_checkpoint, _save_checkpoint
from .wave_client import run_v9_wave, HandoffSample, collate_samples_to_batch

V="paired-whole-path/v1"


def route_edges(rows,keys):
    """Bind V9ExitLadder spine exits to actual actions, removing the shared prefix.

    Each result maps a public record to the score-function contributions of the
    relevant paths. Role 0 is the common spine, role 1 its final autonomous suffix,
    and role 2+j the autonomous alternative at the j-th disagreement.
    """
    seen=0
    entered=False
    trunk=None
    rays={}
    n=len(keys)
    for row,role,lid,prev,split,a,b in rows:
        if role==0:
            if trunk is None:trunk=lid
            if trunk!=lid:raise ValueError("two spines")
            if split:
                if seen>=n or keys[seen]!=(row,a,b) or a==b:
                    raise ValueError("bad cut")
                entered=True
                # (earlier cuts already exited); ray j takes b, all later rays take a.
                yield row,[(seen,b)]+[(k,a) for k in range(seen+1,n+1)]
                seen+=1
            elif entered:
                yield row,[(k,None) for k in range(seen,n+1)]
        elif role==1:
            if split or seen!=n or trunk!=lid:raise ValueError("misbound spine suffix")
            yield row,[(n,None)]
        elif 2<=role<2+n:
            i=role-2
            if split or seen<=i or prev!=trunk or rays.setdefault(role,lid)!=lid:
                raise ValueError("misbound independent exit")
            yield row,[(i,None)]
        else:
            raise ValueError("unknown ray")
    if seen!=n:raise ValueError("missing edge")


def targets(jobs):
    w,p,m,_,sig=source(jobs,PROBE)
    meta=w.parent/'records/handoff_meta.npz'
    cost=read(w/'wave_accounting.json')
    cuts=cost['ladder_rows']
    if len(cuts)!=sig["roots"]:raise ValueError("unstable training set")
    with np.load(meta,allow_pickle=False) as data:
        base,after=data["baseline_role"],data["proposal_role"]
    links=defaultdict(list)
    with gzip.open(w/'links.jsonl.gz','rt') as f:
        for exp,line in enumerate(f):
            i,pid,r,lid,prev,turn,k,split,a,b=json.loads(line)
            if i!=exp or not 0<=pid<len(cuts):raise ValueError("unexpected link")
            links[pid].append((i,r,lid,prev,split,a,b))
    groups=defaultdict(list)
    for i in np.flatnonzero(m["is_handoff"]):
        groups[int(m['parent'][i])].append(int(i))
    edge={}
    labels={}
    details=Counter()
    for pid,r in enumerate(cuts):
        idx=sorted(groups.get(pid,[]),key=lambda j:base[j])
        n=len(idx)
        if n!=len(r["at"]):raise ValueError("wrong fork count")
        if not n:continue
        if not m["pair_mask"][idx].all():
            details["incomplete"]+=1
            continue
        if (base[idx].tolist()!=list(range(2,2+n)) or after[idx[:-1]].tolist()!=list(range(3,2+n))
            or after[idx[-1]] not in (0,1) or m['k'][idx].tolist()!=r['at']
            or not np.array_equal(m['za'][idx[:-1]],m['zb'][idx[1:]])):
            raise ValueError("outcome adjacent to wrong cut")
        y=m['zb'][idx].astype(float).tolist()+[float(m['za'][idx[-1]])]
        if not all(x in (0,.5,1) for x in y):raise ValueError("nonterminal")
        keys=[tuple(int(m[name][j]) for name in ('visible_row','a','b')) for j in idx]
        for row,binding in route_edges(links[pid],keys):
            if row in edge:raise ValueError("duplicate frame")
            edge[row]=pid,binding
        labels[pid]=y
        details["full"]+=1
        details["spans_turns"]+=int(len(set(r["turns"]))>1)
    sealed=read(w.parent/'summary.json')["wave_accounting"]
    if (sealed["openings_sha256"]!=cost["openings_sha256"] or
            details["full"]!=sealed["ladder_summary"]["fully_resolved_nonempty"]):
        raise ValueError("incomplete arm selection")
    sig.update(source_links=sha(w/'links.jsonl.gz'),source_accounting=sha(w/'wave_accounting.json'))
    return w,p,edge,labels,dict(details),sig


def batches(w,spec,edge):
    left=dict(edge)
    bucket=[]
    def emit():
        packet=[]
        widest=longest=0
        for row in sorted(bucket,key=lambda r:(len(r[0].legal)//4,len(r[0].event))):
            s=row[0]
            n=len(packet)+1
            a,t=max(widest,len(s.legal)),max(longest,len(s.event))
            if packet and (n>72 or a*n>4000 or t*n>14500):
                yield packet
                packet=[]
                a,t=len(s.legal),len(s.event)
            widest,longest=a,t
            packet.append(row)
        if packet:yield packet
    for row,pick,obs in read_history(w/'visible.v9.gz',spec):
        item=left.pop(row,None)
        if item is None:continue
        pid,edges=item
        n=len(obs["legal"])
        if (pick==-1)!=(edges[0][1] is not None):raise ValueError("wrong split marker")
        choices=[(k,pick if chosen is None else chosen) for k,chosen in edges]
        if not all(0<=chosen<n for k,chosen in choices):raise ValueError("bad action")
        if n>1:
            sample=HandoffSample(parent_id=0,version=1,k=0,arm_role=0,seat=0,turn=0,
                old_logits=np.zeros(n,np.float32),a=0,b=0,is_handoff=False,is_natural_student=False,**obs)
            bucket.append((sample,pid,choices))
        if len(bucket)>=640:
            yield from emit()
            bucket.clear()
        if not left:break
    if left:raise ValueError("truncated visible records")
    yield from emit()


def held(pid):
    return int.from_bytes(hashlib.sha256(f"path-13-frozen:{pid}".encode()).digest()[:4],"little")%5==0


def score_features(hidden,raw,valid,cap):
    """Exact d log softmax(softcap(w.h)) / dw at the incumbent."""
    if cap>0:
        z=(raw/cap).tanh()
        deriv=hidden*(1-z.square()).unsqueeze(-1)
        logits=cap*z
    else:
        deriv,logits=hidden,raw
    probs=logits.masked_fill(~valid,-torch.inf).softmax(-1)
    return deriv-(probs.unsqueeze(-1)*deriv).sum(1,keepdim=True)


def accumulate(w,p,edge,labels,model,dev):
    graph=graph_for(w,p,model,dev)
    head=model.action_scorer.score_head[-1]
    width=head.in_features
    cap=model.action_scorer.softcap
    vectors={pid:np.zeros((len(y),width),np.float64) for pid,y in labels.items()}
    counts={pid:np.zeros(len(y),np.int64) for pid,y in labels.items()}
    # Prefix lengths removed from every pair normalization separately.
    common={pid:np.zeros(len(y)-1,np.int64) for pid,y in labels.items()}
    reserves=[]
    samples=0
    model.invalidate_rule_cache()
    with torch.inference_mode():
        cache=[]
        hook=head.register_forward_hook(lambda m,x,y:cache.append((x[0],y)))
        try:
            for packet in batches(w,model.spec,edge):
                resource_guard.poll()
                batch=collate_samples_to_batch([q[0] for q in packet],device=dev,spec=model.spec)
                cache.clear()
                out=model(graph,batch,use_rule_cache=True)
                h=torch.cat([t[0] for t in cache],1).float()
                raw=torch.cat([t[1] for t in cache],1).squeeze(-1).float()
                valid=batch.legal_valid
                score=score_features(h,raw,valid,cap)
                # Materialize compact, unpadded, public action features once.
                top=out['logits'].masked_fill(~valid,-torch.inf).argmax(-1)
                rid=torch.arange(len(packet),device=dev)
                margin=(raw[rid,top,None]-raw).masked_select(valid).cpu().numpy()
                alt=(h-h[rid,top,None,:])[valid].cpu().numpy()
                grad=score[valid].cpu().numpy()
                if not np.isfinite(grad).all() or not np.isfinite(margin).all():
                    raise ValueError("non-finite feature")
                start=0
                for s,pid,choices in packet:
                    stop=start+len(s.legal)
                    if not held(pid):
                        reserves.append((margin[start:stop].copy(),alt[start:stop].copy()))
                    # Only edges shared by both subsequent alternatives cancel.
                    ids=[k for k,_ in choices]
                    for k,a in choices:
                        vectors[pid][k]+=grad[start+a]
                        counts[pid][k]+=1
                    if len(choices)>1:
                        for k in ids[:-1]:
                            if choices[ids.index(k)][1]==choices[-1][1]:
                                common[pid][k]+=1
                    start=stop
                    samples+=1
        finally:hook.remove()
    model.invalidate_rule_cache()
    return vectors,counts,common,reserves,samples

def design(labels,vectors,counts,common):
    x,y,weights,pids=[],[],[],[]
    for pid,outcomes in labels.items():
        n=len(outcomes)-1
        if np.any(counts[pid]<=0):raise ValueError("empty path")
        pairs=[(0,n,1. if n==1 else .5)]
        if n>1:pairs.extend((i,i+1,.5/n) for i in range(n))
        for i,j,w in pairs:
            changes=counts[pid][j]+counts[pid][i]-2*common[pid][i]
            if changes<2:raise ValueError("empty path difference")
            x.append((vectors[pid][j]-vectors[pid][i])/math.sqrt(changes))
            y.append(outcomes[j]-outcomes[i])
            weights.append(w)
            pids.append(pid)
    return tuple(np.array(t) for t in (x,y,weights,pids))


def fit_step(data,reserves,move_limit=.018):
    x,y,weight,pids=data
    val=np.array([held(pid) for pid in pids])
    tr=~val
    if tr.sum()<50 or val.sum()<10:raise ValueError("no held training evidence")
    z=x[tr]*np.sqrt(weight[tr,None])
    g=z.T@z
    reg=2.*np.trace(g)/len(g)+1e-8
    delta=np.linalg.solve(g+reg*np.eye(len(g)),x[tr].T@(weight[tr]*y[tr]))
    # Softcap is monotone. Turn recorded top-vs-alternative margins into
    # crossings for THIS ray, no repeated engine games / no test-based search.
    lengths=np.array([len(m) for m,h in reserves],dtype=np.int64)
    starts=np.r_[0,lengths.cumsum()[:-1]]
    m=np.concatenate([m for m,h in reserves]).astype(float)
    h=np.concatenate([h for m,h in reserves])
    if not np.isfinite(h).all() or np.min(m)<-1e-4:raise ValueError("bad actor margins")
    slope=h@delta
    crossing=np.minimum.reduceat(np.divide(np.maximum(0.,m),slope,out=np.full_like(m,np.inf),where=slope>1e-7),starts)
    bound=float(np.partition(crossing,int(move_limit*len(crossing)))[int(move_limit*len(crossing))])
    rate=min(1.,bound*.99,.20/max(1e-9,float(np.linalg.norm(delta))))
    if not np.isfinite(rate) or rate<=0:raise ValueError("no conservative update")
    pred=x@delta
    def diag(mask):
        nz=mask & (y!=0)
        return dict(parents=len(set(pids[mask].tolist())),rows=int(mask.sum()),
                    nonzero=int(nz.sum()),sign_match=int(np.sum(y[nz]*pred[nz]>0)),
                    moment=float(np.average(y[mask]*pred[mask],weights=weight[mask])))
    trained=rate*delta
    stats=dict(fit=diag(tr),training_holdout=diag(val),regularization=float(reg),step=rate,
               projected_net=float(np.linalg.norm(trained)),constrained_rows=len(lengths),
               changed_actions=int(np.sum(crossing<rate)),limit=move_limit)
    return trained,stats


class DualReadout(nn.Module):
    """One backbone pass supplies the ordinary actor and the old paired control."""
    def __init__(self,anchor,policy):
        super().__init__()
        self.anchor=anchor
        self.cfg,self.spec=anchor.cfg,anchor.spec
        self.head=policy.action_scorer.score_head[-1]
        self.selection_sha=weights_sha256(policy)
        k='action_scorer.score_head.3.weight'
        other=policy.state_dict()
        if set(other)!=set(anchor.state_dict()):raise ValueError("different actor geometry")
        if any(not torch.equal(v,other[n]) for n,v in anchor.state_dict().items() if n!=k):
            raise ValueError("not an isolated last-layer step")

    def invalidate_rule_cache(self):self.anchor.invalidate_rule_cache()

    def forward(self,rule_graph,batch,use_rule_cache=False):
        latest=[]
        def capture(m,x,y):latest.append(self.head(x[0]).squeeze(-1).float())
        handle=self.anchor.action_scorer.score_head[-1].register_forward_hook(capture)
        try:out=self.anchor(rule_graph,batch,use_rule_cache=use_rule_cache)
        finally:handle.remove()
        z=torch.cat(latest,1)
        cap=self.anchor.action_scorer.softcap
        if cap>0:z=cap*torch.tanh(z/cap)
        out["anchor_logits"]=out["logits"]
        out["logits"]=z.masked_fill(~batch.legal_valid,-1.e4)
        return out


def run(out,dll):
    trial=read(out/'plan.json')
    if not torch.cuda.is_available() or sha(dll)!=trial["engine"] or (out/"val").exists():
        raise ValueError("unavailable or previously opened trial")
    dev=torch.device("cuda:0")
    resource_guard.configure(out,dev)
    anchor=actor(out.parent,dev)
    parent_hash=weights_sha256(anchor)
    ckpt=out/'path_v1.pt'
    if (out/'fit.json').is_file():
        info=read(out/'fit.json')
        if sha(ckpt)!=info['artifact']:raise ValueError("incomplete training archive")
    else:
        t0=time.monotonic()
        w,p,edge,labels,counts,sig=targets(out.parent)
        print("fixed",counts,len(edge),flush=True)
        vectors,n,pfx,reserves,total=accumulate(w,p,edge,labels,anchor,dev)
        delta,diag=fit_step(design(labels,vectors,n,pfx),reserves)
        candidate=actor(out.parent,dev)
        head=candidate.action_scorer.score_head[-1]
        with torch.no_grad():
            head.weight.add_(torch.as_tensor(delta,dtype=head.weight.dtype,device=dev)[None])
        info=dict(version=V,solver="one projected ridge update; no optimizer momentum",source=sig,
                  parent_hash=parent_hash,groups=counts,natural_decisions=total,stats=diag,
                  ordinary_actor=weights_sha256(candidate),elapsed_fit=round(time.monotonic()-t0,2))
        _save_checkpoint(ckpt,candidate,None,info)
        info["artifact"]=sha(ckpt)
        write(out/'fit.json',info)
        print("update",diag,flush=True)
        del vectors,reserves,candidate
    candidate,meta=load_checkpoint(ckpt,dev)
    if (meta!={k:v for k,v in info.items() if k!='artifact'} or meta["version"]!=V or
        weights_sha256(candidate)!=info["ordinary_actor"] or meta["parent_hash"]!=parent_hash):
        raise ValueError("changed projected head")
    policy=DualReadout(anchor,candidate).to(dev).eval()
    policy_hash=weights_sha256(policy)
    write(out/'locked.json',dict(candidate=policy_hash,control=parent_hash,
          ordinary=info['ordinary_actor'],starts=trial["starts"],seed=trial["seed"],method=V))
    start=time.monotonic()
    res,_=run_v9_wave(["dotnet",str(dll)],out/"val",policy,dev,
                       mode="natural",split="val",seed=trial["seed"],count=trial["starts"],
                       lanes=trial["lanes"],workers=trial["workers"],solver_budget=0,
                       max_turn_span=0,opponent_model=anchor,paired_correction=True,
                       record_natural_steps=False,max_action_budget=8192,amp_bf16=False,
                       engine_lock=out/"runtime_v9.json")
    if res.samples:raise RuntimeError("evaluation produced training samples")
    summary=report(out/"val",trial["starts"],policy_hash,parent_hash)
    summary["elapsed_s"]=round(time.monotonic()-start,2)
    summary["ordinary_actor"]=info["ordinary_actor"]
    write(out/"outcome.json",summary)
    print({k:v for k,v in summary.items() if k not in ("decks","first_change")},flush=True)


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument("--out",type=Path,required=True)
    ap.add_argument("--dll",type=Path,required=True)
    args=ap.parse_args()
    if args.out!=args.out.resolve():raise ValueError("wrong directory")
    run(args.out,args.dll)
