"""One large, imbalanced-safe V9 search-feedback update, no game starts.

Policy labels come from actually executed public-search decisions or exact
engine proofs. Natural terminal WDL never comes from simulated leaf values.
One independent natural matchup remains mandatory after the learning gate.
"""
import argparse
import base64
from collections import Counter
import json
from pathlib import Path
import random
import shutil
import numpy as np
import torch
import torch.nn.functional as F
from . import resource_guard
from .bridge_fit import graph_for,sha
from .episode_course import WEIGHTS,origin
from .paired_evidence import weights_sha256
from .plan_feedback import masked_logp
from .plan_input import from_frozen_actor
from .train_symmetric import load_corpus,fold,_read,_apply,quote_terms
from .train_v9 import _build_adaptive_batches,_commit_generation,_save_json,load_checkpoint

def _avg(v,w):
    return (v*w).sum()/w.sum().clamp_min(1e-9)

def objective(model,reference,g,rows,device):
    b,z=_apply(model,g,rows,device)
    pi=masked_logp(z["logits"],b.legal_valid)
    w=torch.tensor([a.weight for a in rows],dtype=torch.float32,device=device)
    expect=torch.tensor([a.target for a in rows],dtype=torch.float32,device=device)
    abs_v=z["wdl"].float().log_softmax(-1)
    with torch.no_grad():
        base=reference(g,b,use_rule_cache=True)["wdl"].float().log_softmax(-1)
    raw=torch.full_like(pi,-1e4);target=torch.zeros_like(pi)
    anchor=torch.tensor([a.anchor for a in rows],dtype=torch.float32,device=device)
    teacher=torch.tensor([a.teach for a in rows],dtype=torch.float32,device=device)
    for j,a in enumerate(rows):
        a_logits=torch.as_tensor(a.frame.old_logits,device=device)
        raw[j,:a_logits.numel()]=a_logits
        if a.soft is not None:
            u=torch.as_tensor(a.soft,device=device)
            if u.numel()!=a_logits.numel():raise ValueError("soft target outside legal menu")
            target[j,:u.numel()]=u
    prior=masked_logp(raw,b.legal_valid)
    nll=_avg(-(expect*abs_v).sum(-1),w)
    v_trust=_avg(((base-abs_v)*base.exp()).sum(-1),w)
    brier=_avg((abs_v.exp()-expect).square().sum(-1),w)
    policy_trust=_avg(((prior-pi)*prior.exp()).masked_fill(~b.legal_valid,0).sum(-1),w*anchor)
    x=(target*(target.clamp_min(1e-20).log()-pi)).sum(-1)
    fidelity=_avg(x,w*teacher)
    return nll,v_trust,brier,policy_trust,fidelity

@torch.no_grad()
def diagnostic(model,base,g,rows,device):
    model.eval();model.invalidate_rule_cache()
    sums=np.zeros(5);scale=np.zeros(5)
    for j in range(0,len(rows),16):
        q=rows[j:j+16]
        vv=[float(t)for t in objective(model,base,g,q,device)]
        episode=sum(a.weight for a in q)
        w=np.array([episode]*3+[sum(a.anchor*a.weight for a in q),sum(a.teach*a.weight for a in q)])
        sums+=w*vv;scale+=w
    if np.min(scale)<=0:raise ValueError("insufficient actual held metrics")
    return dict(zip(("wdl_nll","wdl_trust","wdl_brier","neutral_policy_kl","teacher_policy_kl"),(sums/scale).tolist()))

def sources(jobs):
    rows=[];quotes=[];suff=[];sources=[];stats=[];in_play=set();table=None
    for j in jobs:
        r,q,s,w,k,opened=load_corpus(j,distill=True)
        if opened&in_play:raise ValueError("physical origin reused across cohorts")
        in_play.update(opened)
        pairs=_read(j/"receipt.json")
        if len(opened)!=pairs["physical_games"]:raise ValueError("nonunique physical games")
        p=_read(w/"protocol.json")
        if table is None:table=(w,p)
        elif table[1]["rules_digest"]!=p["rules_digest"]:raise ValueError("engine rules changed")
        rows.extend(r);quotes.extend(q);suff.extend(s)
        sources.append(dict(group=j.name,starts=len(opened),receipt=sha(j/"receipt.json")))
        stats.append(dict(source=j.name,games=len(opened),**k))
    return rows,quotes,suff,sources,stats,table

def data_receipt(jobs):
    r,q,s,items,z,_=sources(jobs)
    fit=[a for a in r if not fold(a.game)]
    val=[a for a in r if fold(a.game)]
    return dict(sealed=items,policy_provenance=z,all_menus=len(r),train_menus=len(fit),held_menus=len(val),
                positive_teacher_train=sum(a.teach>0 for a in fit),positive_teacher_held=sum(a.teach>0 for a in val),
                train_covered_games=len({a.game for a in fit if a.teach>0}),
                held_covered_games=len({a.game for a in val if a.teach>0}),
                pair_roots=len(q),hypothetical_steps=len(s))

def _recovery_rng(randomizer,device):
    # These are JSON-native, so the atomic generation receipt also binds them.
    def encode(t):
        return base64.b64encode(bytes(t.tolist())).decode("ascii")
    version,state,cache=randomizer.getstate()
    return dict(rare=[version,list(state),cache],torch_cpu=encode(torch.get_rng_state()),
                torch_cuda=encode(torch.cuda.get_rng_state(device))if device.type=="cuda"else None)

def _set_recovery_rng(ticket,randomizer,device):
    def decode(t):
        return torch.tensor(list(base64.b64decode(t,validate=True)),dtype=torch.uint8,device="cpu")
    version,state,cache=ticket["rare"]
    randomizer.setstate((version,tuple(state),cache))
    torch.set_rng_state(decode(ticket["torch_cpu"]))
    if device.type=="cuda":
        torch.cuda.set_rng_state(decode(ticket["torch_cuda"]),device)

def _save_recovery(out,m,opt,rare,d,identity,initial,completed):
    if shutil.disk_usage(out).free<7_400_000_000:
        print("No recovery write: retaining the existing disk reserve",flush=True)
        return None
    q=out/"recovery"/f"after_{completed:06d}"
    q.mkdir(parents=True,exist_ok=False)
    state=dict(kind="scaled-feedback-recovery/1",identity=identity,initial=initial,
               train=dict(steps=completed),rng=_recovery_rng(rare,d))
    _commit_generation(q/"step.pt",m,opt,state)
    return completed

def _load_recovery(out,path,m,opt,rare,d,identity):
    if path.resolve()!=path or path.name!="step.pt"or path.parent.parent!=out/"recovery":
        raise ValueError("a recovery state must be an already sealed file of this exact run")
    rec=_read(path.parent/"summary.json")
    h=rec.pop("checkpoint_sha256",None)
    completed=rec["train"]["steps"]
    if (rec["kind"]!="scaled-feedback-recovery/1"or rec["identity"]!=identity or h!=sha(path)or
        type(completed)!=int or not 0<completed<identity["total_steps"] or
        path.parent.name!=f"after_{completed:06d}"):
        raise ValueError("wrong or incomplete intermediate state")
    load_checkpoint(path,d,existing_model=m,optimizer=opt,expected_meta=rec)
    _set_recovery_rng(rec["rng"],rare,d)
    return completed,rec["initial"]

def fit(out,jobs,resume=None):
    if (out/"receipt.json").exists():raise ValueError("this scale trial already sealed")
    p=_read(out/"plan.json")
    if (out.resolve()!=out or len(jobs)!=5 or p["type"]!="sealed-symmetric-scale/1" or p["source"]!=WEIGHTS or
        not torch.cuda.is_available()or p["sources"]!=[sha(j/"receipt.json")for j in jobs] or
        not 1.8e-5<=p["lr"]<=3.2e-5):
        raise ValueError("need the prescribed cohorts and compute budget")
    d=torch.device("cuda:0");resource_guard.configure(out,d)
    rows,quotes,_,sourced,counts,(wave,proto)=sources(jobs)
    if sum(x["starts"]for x in sourced)!=1200:
        raise ValueError("do not label a smaller run as the full scale test")
    train=[a for a in rows if not fold(a.game)]
    held=[a for i,a in enumerate(rows)if fold(a.game)and (a.teach>0 or a.cue.any() or i%3==0)]
    hold_plan=[x for x in quotes if fold(x.left.game)]
    train_plan=[x for x in quotes if not fold(x.left.game)]
    n=sum(a.teach>0 for a in train);h=sum(a.teach>0 for a in held)
    if n<500 or h<60:
        _save_json(out/"receipt.json",dict(advanced=False,reason="insufficient credible policy improvements",
                                         supported=[n,h],cohorts=sourced));return
    torch.manual_seed(187874)
    reference=origin(out.parent,d).eval().requires_grad_(False)
    m=from_frozen_actor(reference,factorized=True)
    g=graph_for(wave,proto,m,d)
    rng=np.random.default_rng(p["seed"]);rare=random.Random(p["seed"])
    opt=torch.optim.AdamW(m.parameters(),lr=p["lr"],betas=(.9,.98),weight_decay=.009)
    by={id(x.frame):x for x in train}
    batches=_build_adaptive_batches([x.frame for x in train],24,12288,rng)
    identity=dict(plan=sha(out/"plan.json"),implementation=sha(Path(__file__)),train_menus=len(train),
                  held_menus=len(held),total_steps=len(batches))
    if resume is None:
        initial=diagnostic(m,reference,g,held,d)
        torch.manual_seed(p["seed"])
        start=0
    else:
        start,initial=_load_recovery(out,resume,m,opt,rare,d,identity)
    last=start or None
    recovery_at={len(batches)//3,2*len(batches)//3}
    _save_json(out/"public.json",dict(phase="large symmetric search policy and natural WDL train",
              games=1200,supported_menus=[n,h],initial=initial,step=start,expected=len(batches),recoverable_step=last))
    for i in range(start,len(batches)):
        b=batches[i]
        resource_guard.poll();m.train();m.invalidate_rule_cache();opt.zero_grad(set_to_none=True)
        q=[by[id(t)]for t in b]
        v,trust,br,anchor,pi=objective(m,reference,g,q,d)
        loss=.30*v+4.0*trust+.50*anchor+1.8*pi
        if train_plan and i%9==0:
            group=rare.sample(train_plan,min(3,len(train_plan)))
            _,gap,policy,_=quote_terms(m,g,group,d)
            loss=loss+.24*gap+.16*policy
        if not torch.isfinite(loss):raise ValueError("nonfinite scaled objective")
        loss.backward();torch.nn.utils.clip_grad_norm_(m.parameters(),1.,error_if_nonfinite=True);opt.step()
        completed=i+1
        if completed in recovery_at:
            last=_save_recovery(out,m,opt,rare,d,identity,initial,completed)or last
        if completed%120==0 or completed in recovery_at:
            _save_json(out/"public.json",dict(phase="large symmetric search policy and natural WDL train",
                       games=1200,step=completed,expected=len(batches),supported_menus=[n,h],recoverable_step=last))
    final=diagnostic(m,reference,g,held,d)
    ok=(final["wdl_nll"]<=initial["wdl_nll"]+.015 and final["neutral_policy_kl"]<.08 and
        final["teacher_policy_kl"]<.98*initial["teacher_policy_kl"])
    ck=out/"checkpoint/v9_symmetric_g001.pt"
    meta=dict(group="symmetric-scale",generation=1,parent_sha256=WEIGHTS,campaign_sha256=sha(out/"plan.json"),
              weights_sha256=weights_sha256(m),train=dict(steps=len(batches),goal="scaled-search-policy"),
              sources=sourced,supported_menus=[n,h])
    _commit_generation(ck,m,opt,meta)
    z=dict(before=initial,after=final,eligible_for_natural_gate=ok,never_auto_promote=True,
           update=meta,finished_checkpoint=sha(ck),policy_provenance=counts,held_menus=len(held))
    _save_json(out/"receipt.json",z)
    _save_json(out/"public.json",dict(phase="scaled training candidate sealed",eligible=ok,games=1200))
    print(z,flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path)
    p.add_argument("--sources",type=Path,nargs="+",required=True)
    p.add_argument("--resume",type=Path)
    z=p.parse_args()
    if z.out is None:
        if z.resume is not None:p.error("--resume needs --out and exact source receipts")
        print(json.dumps(data_receipt(z.sources),ensure_ascii=False),flush=True)
    else:fit(z.out,z.sources,z.resume)
