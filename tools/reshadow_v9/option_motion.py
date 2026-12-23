"""Within-menu outcomes are latent quantities at inference, never inputs.
A single-logit model: no evaluator, program or learned controller at runtime.
"""
import torch
from torch import nn
from torch.nn import functional as F
from .menu_ledger import ledger,WIDTH

class OptionMotion(nn.Module):
    def __init__(self,cfg,spec,width=128):
        super().__init__()
        d=cfg.state_dim
        def block(a,b):return nn.Sequential(nn.Linear(a,b),nn.LayerNorm(b),nn.SiLU())
        self.situation=block(2*d+spec.global_dim,width)
        self.choice=block(d+WIDTH+spec.legal_dim,width)
        self.transition=block(3*width,width)
        self.common=nn.Linear(width,26)
        self.deviation=nn.Linear(width,26)
        self.opportunity=nn.Linear(width,3)
        self.price=block(2*width+59,width)
        self.pick=nn.Linear(width,1)
        self.open=nn.Sequential(block(3*width,width),nn.Linear(width,1))
        nn.init.zeros_(self.open[-1].weight)
        nn.init.constant_(self.open[-1].bias,-2.)
    def forward(self,base,act,context,mem,batch,n_rules):
        valid=batch.legal_valid;mask=valid[...,None]
        B,N=valid.shape
        if N==0:return base,base.new_zeros(B,N,29),base,base.new_zeros(B)
        def avg(x):return (x*mask).sum(1)/mask.sum(1).clamp_min(1).to(x.dtype)
        state=self.situation(torch.cat([context,mem,batch.global_vec],-1))
        s=state[:,None].expand(-1,N,-1)
        v=self.choice(torch.cat([act,batch.legal,ledger(batch,n_rules)],-1))
        h=self.transition(torch.cat([v,v-avg(v)[:,None],v*s],-1))
        dev=self.deviation(h).float()
        diff=dev-avg(dev)[:,None]
        pred=diff+self.common(avg(h)).float()[:,None]
        term=self.opportunity(h).float()
        z=torch.cat([pred,term.sigmoid()],-1)
        delta=z-avg(z)[:,None]
        # Include the existing learned preference margin, not its index.
        margin=base.float()-base.float().masked_fill(~valid,-1e4).amax(1,keepdim=True)
        item=self.price(torch.cat([h,v,z,delta,margin[...,None].clamp(-2.,0.)],-1))
        candidate=self.pick(item).squeeze(-1).float().masked_fill(~valid,-1e4)
        peak=item.masked_fill(~mask,torch.finfo(item.dtype).min).amax(1)
        peak=torch.where(valid.any(1,keepdim=True),peak,torch.zeros_like(peak))
        gate=self.open(torch.cat([state,avg(item),peak],-1)).squeeze(-1).float()
        # Ranking doesn't shrink by 1/menu size. At migration the new
        # branch is exactly silent independently of arity and padding.
        excess=(candidate-candidate.amax(1,keepdim=True)).clamp(-3.,0.)
        move=(2*gate.sigmoid()-1).relu()[:,None]*excess
        return (base.float()+move).masked_fill(~valid,-1e4),torch.cat([pred,term],-1),candidate,gate
