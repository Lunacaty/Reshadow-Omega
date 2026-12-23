"""Learn a context-conditioned residual within a single actor.

For actual rescues use the shortest observed successful prefix and its
release. For equivalent wins use only an auxiliary representational
objective, not a WDL advantage. Ordinary decisions target abstention.
"""
from collections import Counter,defaultdict
from dataclasses import replace
import numpy as np
import torch
from torch.nn import functional as F
from . import resource_guard
from .counterrank import check,bind,high_watermark
from .policy_effect import ConditionalSupport
from .prefix_credit import _signature
from .score_window import reserve
from .wave_client import collate_samples_to_batch


def expand(model,opt,pl):
    if (model.support is not None or model.cfg.conditional_support or len(opt.param_groups)!=1 or
            [id(x)for x in model.parameters()]!=[id(p)for p in opt.param_groups[0]["params"]]):
        raise ValueError("wrong migration")
    b=next(model.parameters())
    model.support=ConditionalSupport(model.cfg,model.spec).to(b.device,dtype=b.dtype)
    model.cfg=replace(model.cfg,conditional_support=True)
    opt.param_groups[0]["lr"]=pl["lr"]
    opt.add_param_group(dict(params=list(model.support.parameters()),lr=pl["support_lr"]))
    model.invalidate_rule_cache()
    return dict(new_parameters=sum(p.numel()for p in model.support.parameters()),old_slots=len(opt.state))


def merge(model,opt):
    if len(opt.param_groups)!=2:raise ValueError("invalid state")
    group,extra=opt.param_groups
    combined=group["params"]+extra["params"]
    if [id(p)for p in model.parameters()]!=[id(x)for x in combined] or any(
        p not in opt.state for p in extra["params"]):raise ValueError("lost optimizer slots")
    group["params"]=combined;opt.param_groups.pop()


def outcomes(samples):
    # First separate parents in which both strategies already win.
    # Their teacher choice is demonstration of an executable action,
    # not evidence that the action is better than the incumbent.
    groups=defaultdict(list);aux=[];aux_held=[]
    for s in samples:
        if not s.is_handoff:raise ValueError("not a terminal menu")
        groups[s.parent_id].append(s)
    for p,v in groups.items():
        h=high_watermark(v)
        if not h and v[0].zb==v[-1].za==1.:
            for s in v:
                if sum(_signature(s,j)==_signature(s,s.a) for j in range(len(s.legal)))==1:
                    (aux_held if reserve("rescues-42",p)else aux).append(s)
    fit,test,stats=bind(samples,42)
    for s in aux+aux_held:
        s.parent_id+=42_000_000
        s.demo=True
    if not fit or not test or not aux or {s.parent_id for s in fit+aux}&{s.parent_id for s in test+aux_held}:
        raise ValueError("bad support")
    return fit,test,aux,aux_held,dict(**stats,demos=len(aux),unseen_demos=len(aux_held))


def partition(primary,demo,controls,seed):
    rng=np.random.default_rng(seed)
    def chosen(rows):
        groups=defaultdict(list)
        for s in rows:groups[s.parent_id].append(s)
        return [v[int(rng.integers(len(v)))]for v in groups.values()]
    # All positive changes train as a sequence of real marginal decisions,
    # deliberately oversampled relative to tied endpoints.
    examples=primary*4+demo+chosen(controls)
    rng.shuffle(examples)
    work=[];packets=[]
    for s in examples:
        u=work+[s]
        if work and (len(u)>48 or len(u)*max(len(x.legal)for x in u)>10000 or
                len(u)*max(len(x.event)for x in u)>12288):
            packets.append(work);work=[]
        if len(s.legal)>10000:raise ValueError("over budget")
        work.append(s)
    if work:packets.append(work)
    return packets


def objective(output,pack,rows):
    pred=output["support_logits"].float()
    actor=output["logits"].float()
    base=pack.old_logits.float().detach()
    control=[];labels=[];coef=[];primary=[]
    for j,s in enumerate(rows):
        if not s.is_handoff:
            control.append(j);labels.append(0);coef.append(.6)
        elif getattr(s,"demo",False):
            labels.append(1+s.a);coef.append(.23)
        elif s.intent==s.a:
            labels.append(1+s.a);coef.append(1.);primary.append(j)
        else:
            labels.append(0);coef.append(1.);control.append(j)
    def t(x):return torch.as_tensor(x,device=actor.device)
    y=t(labels)
    z=t(coef)
    ce=F.cross_entropy(pred,y,reduction="none")
    total=(ce*z).sum()/z.sum()
    valid=pack.legal_valid
    def margin(q):
        other=valid & (torch.arange(actor.shape[1],device=actor.device)[None,:]!=q[:,None])
        def gap(x):return x.gather(1,q[:,None]).squeeze(1)-x.masked_fill(~other,-1.e4).amax(1)
        return gap(actor),gap(base)
    top=base.masked_fill(~valid,-1.e4).argmax(1)
    chosen=torch.where(y==0,top,y-1)
    g,old=margin(chosen)
    if primary:
        total=total+.7*(.045-g[primary]).relu().mean()
    if control:
        total=total+2.*(.75*old[control].clamp(0.,.04)-g[control]).relu().mean()
    base=F.log_softmax(base.masked_fill(~valid,-1.e4),dim=1)
    drift=(base.exp()*(base-F.log_softmax(actor.masked_fill(~valid,-1.e4),1))).sum(1).mean()
    return total+.3*drift


def train(model,opt,graph,dev,rows,test,demo,aux_held,pl):
    from .train_v9 import _module_grad_norms
    torch.manual_seed(pl["seed"])
    info=expand(model,opt,pl)
    prior,err=check(model,graph,dev,rows+test,True)
    primary=[s for s in rows if s.is_handoff];controls=[s for s in rows if not s.is_handoff]
    if {s.parent_id for s in rows+demo}&{s.parent_id for s in test+aux_held}:
        raise ValueError("overlap")
    history=[];n=0;totals=Counter()
    drops={m:m.p for m in model.modules() if isinstance(m,torch.nn.Dropout)}
    for m in drops:m.p=0.
    model.train()
    for epoch in range(pl["rounds"]):
        packs=partition(primary,demo,controls,pl["seed"]+epoch)
        losses=[]
        for part in packs:
            resource_guard.poll();n+=1
            opt.zero_grad(set_to_none=True)
            batch=collate_samples_to_batch(part,device=dev,spec=model.spec)
            out=model(graph,batch,use_rule_cache=False)
            obj=objective(out,batch,part)
            if batch.value_mask.any():
                take=batch.value_mask
                obj=obj+.08*F.cross_entropy(out["wdl"][take],(batch.zb[take]*2).round().long())
            if batch.event_target_mask.any():
                z=batch.event_target_mask
                obj=obj+.025*F.smooth_l1_loss(out["event_pred"][z],batch.event_target[z])
            obj.backward()
            if not bool(torch.isfinite(obj)&torch.isfinite(torch.nn.utils.clip_grad_norm_(model.parameters(),2.))):
                raise ValueError("nonfinite support update")
            totals.update(_module_grad_norms(model))
            opt.step()
            losses.append(float(obj.detach()))
        history.append([len(packs),float(np.mean(losses))])
        print("support step",epoch+1,history[-1],flush=True)
    for m,p in drops.items():m.p=p
    opt.zero_grad(set_to_none=True);model.eval();merge(model,opt)
    if not n or min(totals[k]for k in ("rule_program","event_memory","state_layers","action_scorer"))<=0:
        raise ValueError("inactive update")
    def explain(v):
        # Auxiliary agreement on equivalent outcomes is not a rescued game.
        with torch.no_grad():
            c=0
            for j in range(0,len(v),24):
                part=v[j:j+24]
                q=collate_samples_to_batch(part,device=dev,spec=model.spec)
                z=model(graph,q,use_rule_cache=True)["logits"].argmax(1).tolist()
                c+=sum(s.a==i for s,i in zip(part,z,strict=True))
            return [c,len(v)]
    return dict(steps=n,skipped_nonfinite=0,gen_lr=pl["lr"],history=history,upgrade=info,initial=prior,
        old_logits_error=err,grad_norms_mean={k:v/n for k,v in totals.items()},joined_slots=len(opt.state),
        aux_agreement=explain(demo),unseen_aux_agreement=explain(aux_held),
        trained=check(model,graph,dev,rows)[0],untouched=check(model,graph,dev,test)[0])
