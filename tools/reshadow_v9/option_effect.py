"""Action-conditioned outcomes inside one policy. No lookahead at inference.

Every estimate is a function of the current visible decision only. Immediate
and later labels never feed the forward pass. A noisy preference is not a
target for health, WDL, or a command to suppress unrelated legal choices.
"""
import torch
from torch import nn
from torch.nn import functional as F
from .menu_ledger import ledger,WIDTH

class OptionEffect(nn.Module):
    def __init__(self,cfg,spec,width=128):
        super().__init__()
        d=cfg.state_dim
        def block(a,b):return nn.Sequential(nn.Linear(a,b),nn.LayerNorm(b),nn.SiLU())
        self.situation=block(2*d+spec.global_dim,width)
        self.choice=block(d+WIDTH+spec.legal_dim,width)
        # Predict the observed next decision and the next own turn. No
        # padding-as-death and no estimate fitted on an unavailable future.
        self.transition=block(3*width,width)
        self.change=nn.Linear(width,26)
        self.price=block(3*width+52,width)
        self.pick=nn.Linear(width,1)
        # Unlike a null action in a large softmax, the probability of an
        # exception is not automatically proportional to the menu size.
        self.open=nn.Sequential(block(3*width,width),nn.Linear(width,1))
        nn.init.zeros_(self.open[-1].weight)
        nn.init.constant_(self.open[-1].bias,-2.)

    def forward(self,base,act,context,mem,batch,n_rules):
        valid=batch.legal_valid;mask=valid[...,None]
        B,N=valid.shape
        if N==0:return base,base.new_zeros(B,N,26),base,base.new_zeros(B)
        state=self.situation(torch.cat([context,mem,batch.global_vec],-1))
        s=state[:,None].expand(-1,N,-1)
        v=self.choice(torch.cat([act,batch.legal,ledger(batch,n_rules)],-1))
        h=self.transition(torch.cat([v,s,v*s],-1))
        pred=self.change(h).float()
        def avg(x):return (x*mask).sum(1)/mask.sum(1).clamp_min(1).to(x.dtype)
        ref=avg(pred)[:,None]
        item=self.price(torch.cat([h,v,s,pred,pred-ref],-1))
        candidate=self.pick(item).squeeze(-1).float().masked_fill(~valid,-1e4)
        peak=item.masked_fill(~mask,torch.finfo(item.dtype).min).amax(1)
        peak=torch.where(valid.any(1,keepdim=True),peak,torch.zeros_like(peak))
        gate=self.open(torch.cat([state,avg(item),peak],-1)).squeeze(-1).float()
        shift=2.*F.relu(2.*gate.sigmoid()-1.)[:,None]*candidate.softmax(1)
        return (base.float()+shift).masked_fill(~valid,-1e4),pred,candidate,gate
