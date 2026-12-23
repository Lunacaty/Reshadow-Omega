"""Whitened policy fitting whose update folds into the original action scorer.

The linear transform uses training menus only. Every menu, not each listed
alternative, supplies equal mass. No runtime transforms or extra parameters.
"""
import copy
import torch
from .score_window import scores
from . import resource_guard


@torch.no_grad()
def basis(menu):
    x=menu.features.double()
    w=menu.w[menu.row].double().reciprocal()/len(menu.table)
    mean=w@x
    centered=x-mean
    cov=centered.T@(centered*w[:,None])
    prior=cov.diag().mean().clamp_min(1.e-8)
    # A ridge avoids arbitrarily amplifying nearly constant coordinates.
    vals,vec=torch.linalg.eigh(cov)
    ridge=.02*prior
    rot=(vec*(vals.clamp_min(0.)+ridge).rsqrt()[None,:])@vec.T
    return (mean.float(),rot.float(),dict(rank=int((vals>ridge).sum()),ridge=float(ridge),
            leading_share=float(vals[-1]/vals.sum().clamp_min(1.e-8))))


def fold(head,offset,mean,rot):
    """x @ W.T + b + (x-mu) @ R @ D.T == x @ (W + D R.T).T + (b - D R.T mu)."""
    fitted=copy.deepcopy(head)
    with torch.no_grad():
        delta=offset@rot.T
        fitted[0].weight.add_(delta)
        fitted[0].bias.sub_(delta@mean)
    return fitted


def fit(original,optimizer,training,holdout,steps=144,lr=.00045):
    head=original.action_scorer.score_head;cap=original.action_scorer.softcap
    training.init_from(head,cap);holdout.init_from(head,cap)
    original.eval().requires_grad_(False)
    mean,rot,conditioning=basis(training)
    white=(training.features-mean)@rot
    before=head[0](training.features)
    rest=head[1:]
    view=torch.nn.Parameter(torch.zeros_like(head[0].weight))
    local=torch.optim.AdamW([view],lr=lr,weight_decay=.01)
    curve=[];chosen=None;rank=None
    for t in range(steps):
        if t%10==0:resource_guard.poll()
        local.zero_grad(set_to_none=True)
        y=scores(rest,before+white@view.T,cap)
        loss=training.cost(y)
        loss.backward()
        if not bool(torch.isfinite(loss)&torch.isfinite(torch.nn.utils.clip_grad_norm_([view],1.))):
            raise ValueError("nonfinite update")
        local.step()
        if (t+1)%12==0:
            candidate=fold(head,view.detach(),mean,rot)
            # Step selection never sees the held-out parents, only training menus.
            report=training.report(candidate,cap)
            drift=report["drift"]/report["natural"]
            bad=report["lost"]/report["defence"]
            key=(drift<=.05 and bad<=.1, report["chain"]-report["lost"]-max(0.,drift-.05)*200,
                report["all_multi"],-report["drift"])
            if rank is None or key>rank:
                rank=key;chosen=(t+1,candidate,view.detach().clone())
            curve.append([t+1,float(loss.detach()),report])
    n,selected,v=chosen
    with torch.no_grad():
        expected=scores(rest,before+white@v.T,cap)
        head.load_state_dict(selected.state_dict())
        error=float((expected-scores(head,training.features,cap)).abs().amax())
        if not error<=1.e-4:raise ValueError("fold changed scores")
    # The auxiliary optimizer was in another basis. Drop only the two stale
    # moment pairs from the main AdamW; unrelated Adam slots are inherited.
    clear=0
    for param in head[0].parameters():clear+=int(optimizer.state.pop(param,None)is not None)
    optimizer.zero_grad(set_to_none=True)
    return dict(steps=steps,selected=n,gen_lr=lr,skipped_nonfinite=0,tensors=2,curve=curve,
                conditioning=conditioning,fold_error=error,cleared_slots=clear,
                trained=training.report(head,cap),untouched=holdout.report(head,cap))
