"""Feedback at the unit actually compared: one full conditional continuation.

This module does not collect games, infer a plan from winners, or treat a
teacher's leaf score as a terminal win. It consumes matched engine-only
terminal outcomes under one symmetric controller and the visible context
provided before each choice. Actor and WDL are objectives of the SAME net.
"""
from dataclasses import dataclass
from typing import Optional
import math
import torch
import torch.nn.functional as F


@dataclass(frozen=True)
class RouteOutcome:
    public_root: str
    controller: str
    seats: tuple[str,str]
    cohort: str
    # (precommitted common hypothetical world name, terminal actor score)
    # None signifies an unresolved world. It is not a loss or a draw.
    terminals: tuple[tuple[str,Optional[float]],...]


def matched_routes(a:RouteOutcome,b:RouteOutcome,min_worlds=2):
    if (
        a.cohort!="train" or b.cohort!="train" or not a.public_root or
        a.public_root!=b.public_root or not a.controller or a.controller!=b.controller or
        a.seats!=b.seats or a.seats!=(a.controller,a.controller)
    ):
        raise ValueError("need the same public root and continuation controller for both seats")
    if min_worlds<2 or tuple(k for k,_ in a.terminals)!=tuple(k for k,_ in b.terminals):
        raise ValueError("the two alternatives must use precommitted common worlds")
    names=[k for k,_ in a.terminals]
    if len(set(names))!=len(names)or not all(names):
        raise ValueError("a deal cannot be counted twice")
    p=[(x,y) for (_,x),(_,y) in zip(a.terminals,b.terminals,strict=True)]
    if any(z is not None and z not in (0.0,0.5,1.0) for x,y in p for z in (x,y)):
        raise ValueError("not an authoritative terminal score")
    p=[(x,y) for x,y in p if x is not None and y is not None]
    if len(p)<min_worlds:
        return None
    # Every resolved common draw counts, including ties and reverse wins.
    n=len(p)
    a_wdl=tuple(sum(x==z for x,_ in p)/n for z in (0.,.5,1.))
    b_wdl=tuple(sum(y==z for _,y in p)/n for z in (0.,.5,1.))
    gap=sum(y-x for x,y in p)/n
    delta=[y-x for x,y in p]
    direction=(1 if gap>0 else -1 if gap<0 else 0) if min(delta)>=0 or max(delta)<=0 else 0
    return dict(root=a.public_root,common=n,unresolved=len(names)-n,left=a_wdl,right=b_wdl,
                delta=gap,direction=direction)


def masked_logp(logits,legal):
    if logits.shape!=legal.shape or legal.dtype!=torch.bool or not legal.any(-1).all():
        raise ValueError("illegal policy menu")
    return F.log_softmax(logits.float().masked_fill(~legal,-1e4),dim=-1)


def _mean(x,w):
    valid=(w>=0)&torch.isfinite(w)
    if x.shape!=w.shape or not valid.all():
        raise ValueError("invalid per-episode normalization")
    return (x*w).sum()/w.sum().clamp_min(1e-9)


def episode_mass(group):
    """Every physical trajectory gets equal weight, not every micro-action."""
    if group.ndim!=1 or group.dtype!=torch.long:
        raise ValueError("episode group is an index, not a feature")
    _,route,count=torch.unique(group,return_inverse=True,return_counts=True)
    return count[route].float().reciprocal()


def actor_sequence(logits,legal,chosen,episode,trajectory_weight):
    # This is conditional sequence likelihood on the genuine visited policy,
    # not a sentence saying every predecessor action was locally profitable.
    # A caller must use only direction-supported completed advantages.
    if chosen.ndim!=1 or chosen.dtype!=torch.long or min(chosen.numel(),episode.numel())<1 or (
        (chosen<0).any() or (chosen>=legal.shape[1]).any() or
        not legal.gather(1,chosen[:,None]).all()
    ):
        raise ValueError("actor target outside engine menu")
    return _mean(-masked_logp(logits,legal).gather(1,chosen[:,None]).squeeze(1),
                 episode_mass(episode)*trajectory_weight)


def impartial_value(wdl,terminal_distribution,episode,weights):
    if (
        wdl.shape!=terminal_distribution.shape or wdl.shape[-1]!=3 or
        (terminal_distribution<0).any() or not torch.isfinite(terminal_distribution).all() or
        not torch.allclose(terminal_distribution.sum(-1),torch.ones_like(weights),atol=1e-5)
    ):
        raise ValueError("WDL needs a certified complete outcome distribution")
    return _mean(-(terminal_distribution*F.log_softmax(wdl.float(),-1)).sum(-1),episode_mass(episode)*weights)


def option_margin(left_wdl,right_wdl,terminal_delta,supported):
    # There need not be different first moves. Here the same public root is
    # scored under each continuing plan, so compare WDL rather than force an
    # impossible 'same action beats itself' preference.
    if left_wdl.shape!=right_wdl.shape or terminal_delta.shape!=left_wdl.shape[:-1]or not torch.isfinite(terminal_delta).all():
        raise ValueError("invalid matched option value")
    p=F.softmax(left_wdl.float(),-1)
    q=F.softmax(right_wdl.float(),-1)
    d=q[...,2]+.5*q[...,1]-p[...,2]-.5*p[...,1]
    return _mean(F.smooth_l1_loss(d,terminal_delta,reduction="none",beta=.15),supported.to(d.dtype))


def preserve_neutral_policy(logits,old_logits,legal,weights):
    # Old neutral replay provides an action-distribution anchor only. Its old
    # value estimates cannot become labels for the new policy's outcomes.
    a=masked_logp(logits,legal)
    b=masked_logp(old_logits.detach(),legal)
    return _mean(((b-a)*b.exp()).masked_fill(~legal,0).sum(-1),weights)
