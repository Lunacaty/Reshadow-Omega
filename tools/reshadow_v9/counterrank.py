"""One policy, exact function-preserving input expansion, and rank-sensitive trust.

Candidate-dependent reading of state and memory lives in the original scorer.
There is no second actor, permanent teacher, or strategy keyword.
"""
from dataclasses import replace
from collections import defaultdict,Counter
import math
import numpy as np
import torch
import torch.nn.functional as F
from .wave_client import collate_samples_to_batch
from . import resource_guard


def expand(model,optimizer):
    """Migrate exactly one AdamW slot with gate closed; preserve its existing columns."""
    scorer=model.action_scorer
    layer=scorer.score_head[0];old=layer.weight;d=model.cfg.state_dim
    if (model.cfg.decision_cross or scorer.decision_cross or old.shape!=(d,4*d)
            or not isinstance(optimizer,torch.optim.AdamW) or old.grad is not None
            or [id(p)for g in optimizer.param_groups for p in g["params"]]!=[id(p)for p in model.parameters()]):
        raise ValueError("wrong source model")
    places=[(g,j) for g in optimizer.param_groups for j,p in enumerate(g["params"])if p is old]
    if len(places)!=1 or old not in optimizer.state:raise ValueError("optimizer missing old projection")
    g,j=places[0];state=optimizer.state[old]
    if not {"step","exp_avg","exp_avg_sq"}<=set(state):raise ValueError("uninitialized projection")
    migrated={"step":state["step"]}
    for k,v in state.items():
        if k=="step":continue
        if k not in ("exp_avg","exp_avg_sq","max_exp_avg_sq") or v.shape!=old.shape:
            raise ValueError("invalid moments")
        migrated[k]=F.pad(v,(0,2*d))
    full=torch.nn.Parameter(F.pad(old.detach(),(0,2*d)))
    del optimizer.state[old]
    g["params"][j]=full
    layer.weight=full;layer.in_features=6*d
    optimizer.state[full]=migrated
    scorer.decision_cross=True
    model.cfg=replace(model.cfg,decision_cross=True)
    model.invalidate_rule_cache()
    if [id(p)for group in optimizer.param_groups for p in group["params"]]!=[id(p)for p in model.parameters()]:
        raise ValueError("mismatched order")
    return dict(columns_added=2*d,new_scalars=2*d*d,retained_slots=len(optimizer.state))


def high_watermark(seq):
    """Follow changes only up to the first observed winning student exit.
    Equal full results carry NO action preference even for a terminal solver.
    """
    if not seq or any(not s.training_eligible or not s.is_handoff or s.b!=int(s.old_logits.argmax())
            or not 0<=s.a<len(s.legal) or s.a==s.b for s in seq):
        raise ValueError("not a genuine decision")
    if any(not math.isfinite(s.za+s.zb)for s in seq):return None
    if any(u.parent_id!=v.parent_id or u.za!=v.zb or u.k>=v.k for u,v in zip(seq,seq[1:])):
        raise ValueError("broken exit ladder")
    if seq[0].zb==seq[-1].za:return None
    if seq[0].zb>seq[-1].za:return (0,seq[0].zb-seq[-1].za)
    n=next(i+1 for i,s in enumerate(seq)if s.za>=seq[-1].za)
    return (n,seq[-1].za-seq[0].zb)


def bind(rows,tag):
    # Do not tell the model that an indistinguishable slot is a different answer.
    from .prefix_credit import _signature
    from .score_window import reserve
    groups=defaultdict(list);counts=Counter();fit=[];held=[]
    for s in rows:
        if s.is_handoff:groups[s.parent_id].append(s)
    for p,chain in groups.items():
        if p<0 or p>=1_000_000:raise ValueError("bad parent")
        entry=high_watermark(chain)
        if not entry:continue
        n,d=entry
        use=chain[:n+1]
        picks=[s.a if i<n else s.b for i,s in enumerate(use)]
        if any(sum(_signature(s,j)==_signature(s,k)for j in range(len(s.legal)))!=1
               for s,k in zip(use,picks)):
            counts["aliases"]+=1;continue
        dst=held if reserve("rescues-"+str(tag),p)else fit
        for i,(s,k)in enumerate(zip(use,picks,strict=True)):
            # Deal with placement in an auxiliary loss. WDL sees only genuine
            # unassisted outcomes, never a fractional artificial outcome.
            s.parent_id=p+tag*1_000_000
            s.intent=k;s.depth=n;s.scale=d;s.required=len(use);s.source=tag
            dst.append(s)
        counts["positive"if n else "protect"]+=1
        counts["multi"]+=int(n>=2)
    return fit,held,dict(counts)


def loss(logits,pack,rows):
    """Top-1 term on real rescue/return decisions, normalized by parent.
    On free decisions preserve the runner-up margin, especially near ties.
    """
    b=pack.old_logits.float().argmax(1)
    Y=logits.float(); B,A=Y.shape;dev=Y.device
    grouped=defaultdict(list);trust=[];target=[]
    for j,s in enumerate(rows):
        if s.is_handoff:
            grouped[s.parent_id].append(j);target.append(s.intent)
        else:
            trust.append(j);target.append(int(s.old_logits.argmax()))
    q=torch.tensor(target,device=dev)
    alt=pack.legal_valid & (torch.arange(A,device=dev)[None,:]!=q[:,None])
    def gap(t):
        return t.gather(1,q[:,None]).squeeze(1)-t.masked_fill(~alt,-1e4).amax(1)
    margin=gap(Y)
    old=gap(pack.old_logits.float()).detach()
    vals=[]
    for p,ids in grouped.items():
        if len(ids)!=rows[ids[0]].required:raise ValueError("partial sequence")
        deficit=(.04-margin[ids]).relu()
        v=F.smooth_l1_loss(deficit,torch.zeros_like(deficit),beta=.04,reduction="none")
        vals.append((.55*v.mean()+.45*v.max())*rows[ids[0]].scale)
    aim=torch.stack(vals).mean() if vals else Y[:0].sum()
    guard=Y[:0].sum()
    if trust:
        own=old[trust]
        # Crossings are expensive even with near-identical softmax. Include
        # near misses, but never demand more confidence than the incumbent had.
        dif=(own.clamp(0.,.05)*.7-margin[trust]).relu()
        guard=F.smooth_l1_loss(dif,torch.zeros_like(dif),beta=.004)
        legal=pack.legal_valid[trust]
        def temp(t):return F.log_softmax((t.float()/.014).masked_fill(~legal,-1.e6),1)
        src=temp(pack.old_logits[trust].detach())
        guard=guard+.007*(src.exp()*(src-temp(Y[trust]))).sum(1).mean()
    base=F.log_softmax(pack.old_logits.float().masked_fill(~pack.legal_valid,-1.e6),1)
    kl=(base.exp()*(base-F.log_softmax(Y.masked_fill(~pack.legal_valid,-1.e6),1))).sum(1).mean()
    return aim+4.*guard+.4*kl


@torch.inference_mode()
def check(model,graph,dev,data,identity=False):
    model.eval();model.invalidate_rule_cache()
    groups=defaultdict(list);queue=[]
    c=Counter(natural=0,drift=0,multi=0,complete=0,positive=0,won=0,lost=0,protected=0,
              win42=0,changed=0,eligible=0,alt=0)
    maxerr=0.
    def probe():
        nonlocal maxerr
        pack=collate_samples_to_batch(queue,device=dev,spec=model.spec)
        y=model(graph,pack,use_rule_cache=True)["logits"].float()
        if not bool(y[pack.legal_valid].isfinite().all()):raise ValueError("nonfinite")
        if identity:
            err=float((y-pack.old_logits)[pack.legal_valid].abs().max())
            if err>.001:raise ValueError("wrong source actor")
            maxerr=max(err,maxerr)
        for s,i in zip(queue,y.argmax(1).tolist(),strict=True):
            b=int(s.old_logits.argmax())
            if s.is_handoff:
                groups[s.parent_id].append((s,s.intent==i))
                if s.intent!=b:c["eligible"]+=1;c["changed"]+=int(s.intent==i)
                if i not in (s.a,s.b):c["alt"]+=1
            else:
                c["natural"]+=1;c["drift"]+=int(b!=i)
        queue.clear()
    for s in sorted(data,key=lambda s:len(s.legal)):
        if queue and (len(queue)>=28 or (len(queue)+1)*len(s.legal)>12288):probe()
        queue.append(s)
    if queue:probe()
    for key,v in groups.items():
        s=v[0][0];correct=all(t[1]for t in v)
        if len(v)!=s.required:raise ValueError("bad grouping")
        if s.depth:
            c["positive"]+=1;c["complete"]+=int(correct)
            c["multi"]+=int(s.depth>1 and correct)
            c["win42"]+=int(s.source==42 and correct)
            if correct:c["won"]+=s.scale
        else:
            c["protected"]+=1
            if not correct:c["lost"]+=s.scale
    model.invalidate_rule_cache()
    return dict(c),maxerr


def minibatches(rows,seed,cap=40):
    chains=defaultdict(list);free=defaultdict(list)
    rng=np.random.default_rng(seed)
    for s in rows:(chains if s.is_handoff else free)[s.parent_id].append(s)
    controls=[v[int(rng.integers(len(v)))]for v in free.values()]
    rng.shuffle(controls)
    seq=list(chains.values());rng.shuffle(seq)
    # Pack intact sequences. Bound the single largest action tensor and keep
    # ordinary decisions throughout, not as a separate destructive last epoch.
    batches=[];work=[];k=0
    for j,v in enumerate(seq):
        if len(v)>12:raise ValueError("too many choices")
        z=v+controls[k:(j+1)*len(controls)//len(seq)]
        k+=len(z)-len(v)
        if work and (len(work)+len(z)>cap or max(len(s.legal)for s in work+z)*(len(work)+len(z))>12288 or
                max(len(s.event)for s in work+z)*(len(work)+len(z))>8192):
            batches.append(work);work=[]
        work.extend(z)
    if work:batches.append(work)
    if k!=len(controls):raise ValueError("unbalanced")
    return batches


def train(model,opt,graph,dev,rows,test,pl):
    from .train_v9 import _module_grad_norms
    torch.manual_seed(pl["seed"])
    info=expand(model,opt)
    prior,err=check(model,graph,dev,rows+test,True)
    in_layer=model.action_scorer.score_head[0]
    d=model.cfg.state_dim;hist=[];n=0
    drops={m:m.p for m in model.modules()if isinstance(m,torch.nn.Dropout)}
    for m in drops:m.p=0.
    for g in opt.param_groups:g["lr"]=pl["lr"]
    model.train()
    totals=Counter()
    for epoch in range(pl["rounds"]):
        packs=minibatches(rows,pl["seed"]+epoch)
        losses=[]
        for part in packs:
            resource_guard.poll()
            n+=1
            opt.zero_grad(set_to_none=True)
            batch=collate_samples_to_batch(part,device=dev,spec=model.spec)
            out=model(graph,batch,use_rule_cache=False)
            objective=loss(out["logits"],batch,part)
            take=batch.value_mask
            if take.any():
                objective=objective+.08*F.cross_entropy(out["wdl"][take],(batch.zb[take]*2).round().long())
            if batch.event_target_mask.any():
                z=batch.event_target_mask
                objective=objective+.025*F.smooth_l1_loss(out["event_pred"][z],batch.event_target[z])
            objective.backward()
            if not bool(torch.isfinite(objective)&torch.isfinite(torch.nn.utils.clip_grad_norm_(model.parameters(),1.5))):
                raise ValueError("nonfinite rank fit")
            totals.update(_module_grad_norms(model))
            w=in_layer.weight[:,4*d:]
            start=w.detach().clone()
            opt.step()
            with torch.no_grad():
                w.add_(w-start,alpha=pl["new_column_factor"]-1)
            losses.append(float(objective.detach()))
        hist.append([len(packs),float(np.mean(losses))])
        print("rank",epoch+1,hist[-1],flush=True)
    for m,p in drops.items():m.p=p
    opt.zero_grad(set_to_none=True);model.eval()
    if not n or not float(in_layer.weight[:,4*d:].abs().max())>0 or min(
        totals[k]for k in ("rule_program","event_memory","state_layers","action_scorer"))<=0:
        raise ValueError("inactive update")
    return dict(steps=n,skipped_nonfinite=0,gen_lr=pl["lr"],history=hist,upgrade=info,initial=prior,
        old_logits_error=err,grad_norms_mean={k:v/n for k,v in totals.items()},
        trained=check(model,graph,dev,rows)[0],untouched=check(model,graph,dev,test)[0])
