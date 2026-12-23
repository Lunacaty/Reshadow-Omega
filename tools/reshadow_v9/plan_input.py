"""One actor's visible, provisional plan is an input, not a privileged output.

Rows represent a typed goal, a missing condition, a bound resource, a possible
substitute or an exit condition. Each optional entity pointer addresses the
actor's existing visible entity tensor; plan rows do not contain card IDs,
private slots, hypothetical draws, win labels, or solver confidence.
"""
from dataclasses import dataclass
import torch
from torch import nn

PLAN_WIDTH=16
PLAN_LIMIT=12
CUE_KINDS=5

@dataclass(frozen=True)
class PublicPlan:
    # [B,P,16], [B,P], [B,P]. The first five scalars are a single semantic kind.
    rows: torch.Tensor
    valid: torch.Tensor
    binding: torch.Tensor

    def to(self,device):
        return PublicPlan(self.rows.to(device),self.valid.to(device),self.binding.to(device))

class PlanInput(nn.Module):
    def __init__(self,d):
        super().__init__()
        self.d=d
        self.features=nn.Sequential(nn.Linear(PLAN_WIDTH,d),nn.SiLU(),nn.Linear(d,d))
        self.bound=nn.Linear(d,d,bias=False)
        self.key=nn.Linear(d,d,bias=False)
        self.query=nn.Linear(d,d,bias=False)
        self.value=nn.Linear(d,d,bias=False)
        self.global_write=nn.Linear(d,d,bias=False)
        self.entity_write=nn.Linear(d,d,bias=False)
        nn.init.zeros_(self.global_write.weight)
        nn.init.zeros_(self.entity_write.weight)

    def forward(self,g,entity,visible,plan,*,representation=False):
        if not isinstance(plan,PublicPlan):
            raise TypeError("use the actor's explicit public plan contract")
        b,e,d=entity.shape
        x,m,j=plan.rows,plan.valid,plan.binding
        if (x.ndim!=3 or not 0<=x.shape[1]<=PLAN_LIMIT or x.shape!=(b,x.shape[1],PLAN_WIDTH) or
            m.shape!=x.shape[:2] or m.dtype!=torch.bool or j.shape!=m.shape or j.dtype!=torch.long or
            visible.shape!=(b,e) or g.shape!=(b,d) or any(t.device!=g.device for t in (x,m,j,visible))):
            raise ValueError("malformed public plan slots")
        if (not torch.isfinite(x).all() or (x.abs()>1).any() or (j < -1).any() or
            ((j>=e)&(j>=0)).any() or (j[~m]!=-1).any() or (x[~m]!=0).any()):
            raise ValueError("unearned or out-of-range public plan fact")
        kinds=x[...,:CUE_KINDS][m]
        if (kinds.numel() and ((kinds.sum(-1)!=1).any() or ((kinds!=0)&(kinds!=1)).any())):
            raise ValueError("public plan needs a typed cue")
        if x.shape[1]==0:
            return (g,entity,torch.zeros_like(g)) if representation else (g,entity)
        slot=j.clamp_min(0)
        active=(j>=0)&m
        h=entity.gather(1,slot.unsqueeze(-1).expand(-1,-1,d)) if e else g.new_zeros((b,x.shape[1],d))
        if e and (active & ~visible.gather(1,slot)).any():
            raise ValueError("plan refers to unavailable entity")
        # Add to existing state tokens rather than appending zero attention
        # keys. A converted checkpoint is exactly unchanged at inauguration.
        z=self.features(x.to(g.dtype))+self.bound(h)*active.unsqueeze(-1)
        z=z*m.unsqueeze(-1)
        s=((self.query(g).unsqueeze(1)*self.key(z)).sum(-1).float()*(d**-.5))
        a=torch.softmax(s.masked_fill(~m,-1e4),-1)*m
        a=a/a.sum(-1,keepdim=True).clamp_min(1e-9)
        summary=(self.value(z)*a.to(z.dtype).unsqueeze(-1)).sum(1)
        g=g+self.global_write(summary)
        if e:
            delta=self.entity_write(z)*active.unsqueeze(-1)
            ix=slot.unsqueeze(-1).expand_as(delta)
            acc=entity.new_zeros((b,e,d)).scatter_add(1,ix,delta)
            cnt=entity.new_zeros((b,e,1)).scatter_add(1,slot.unsqueeze(-1),active.unsqueeze(-1).to(entity.dtype))
            entity=entity+acc/cnt.clamp_min(1)
        return (g,entity,summary) if representation else (g,entity)

class PlanAdvantage(nn.Module):
    """A bounded comparison residual, not a replacement WDL estimator."""
    def __init__(self,d):
        super().__init__()
        self.state=nn.Linear(2*d,d,bias=False)
        self.program=nn.Linear(d,d,bias=False)
        self.read=nn.Linear(d,1,bias=False)
        nn.init.zeros_(self.read.weight)

    def forward(self,base,state,mem,program,available):
        key=torch.tanh(self.state(torch.cat([state,mem],-1)))
        concept=torch.tanh(self.program(program))
        delta=.55*torch.tanh(self.read(key*concept).squeeze(-1).float())*available
        skew=torch.stack((-delta,torch.zeros_like(delta),delta),-1)
        # Paired route returns must not rewrite the neutral WDL head by
        # providing competing absolute outcome labels. The shared state is
        # still trainable, protected by its own live-outcome/value trust loss.
        return base.detach()+skew,delta

def from_frozen_actor(actor,*,factorized=False):
    """Copy an old single-network checkpoint; every shared weight remains trainable."""
    from dataclasses import replace
    from .model import ReshadowV9Model
    if actor.cfg.plan_conditioned or actor.options is not None or actor.passage is not None or actor.effect is not None:
        raise ValueError("only one compatible existing actor is allowed")
    converted=ReshadowV9Model(replace(actor.cfg,plan_conditioned=True,plan_factorized=factorized),actor.spec)
    p=next(actor.parameters())
    converted=converted.to(device=p.device,dtype=p.dtype)
    x=converted.load_state_dict(actor.state_dict(),strict=False)
    want={k for k in converted.state_dict() if k.startswith(("plan_input.","plan_advantage."))}
    if set(x.missing_keys)!=want or x.unexpected_keys:
        raise ValueError("migrating changed more than the new context input")
    converted.train(actor.training).requires_grad_(True)
    return converted
