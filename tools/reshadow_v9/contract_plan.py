"""Single-net, reversible route choice. The incumbent is a real option (0),
not a plan multiplied into every move. Finite legal residuals only; teacher
trajectory labels and end scores are impossible inputs here.
"""
from torch import nn
import torch
import torch.nn.functional as F

K=6 # abstain, re-use, multi-component assembly, transform/reset, timed burst, other live preparation

class ContractLayer(nn.Module):
    def __init__(self,d,k):
        super().__init__()
        if k!=K:raise ValueError("bad contract count")
        self.k=k
        self.context=nn.Sequential(nn.Linear(3*d,d),nn.LayerNorm(d),nn.SiLU())
        self.worker=nn.Sequential(nn.Linear(3*d+36,d//2),nn.LayerNorm(d//2),nn.SiLU(),nn.Linear(d//2,k-1,bias=False))
        self.estimate=nn.Sequential(nn.Linear(2*d,d//2),nn.LayerNorm(d//2),nn.SiLU())
        self.value=nn.Linear(d//2,k-1)
        self.renew=nn.Linear(d//2,k-1,bias=False)
        nn.init.zeros_(self.worker[-1].weight);nn.init.zeros_(self.renew.weight)
        nn.init.zeros_(self.value.weight);nn.init.constant_(self.value.bias,-.12)

    def forward(self,base,acts,state,memory,batch,last):
        b,a=base.shape
        legal=batch.legal_valid
        if last is None or last.shape!=(b,) or last.dtype!=torch.long:
            raise ValueError("previous contract expected")
        pooled=(acts*legal[...,None]).sum(1)/legal.sum(1).clamp_min(1).unsqueeze(-1).to(acts.dtype)
        ctx=self.context(torch.cat([state,memory,pooled],dim=-1))
        adj=self.worker(torch.cat([acts,acts*ctx[:,None,:],acts*memory[:,None,:],batch.legal.to(acts.dtype)],-1)).float()
        q=base.float().masked_fill(~legal,-1e4)
        cond=torch.cat([q[:,:,None],q[:,:,None]+adj],-1).masked_fill(~legal[:,:,None],-1e4)
        prior=F.one_hot(last+1,K+1)[:,2:].to(ctx.dtype)
        summary=self.estimate(torch.cat([ctx,pooled],-1))
        start=.6*torch.tanh(self.value(summary).float())
        renewal=.35*torch.tanh(self.renew(summary).float())
        edge=start+prior*renewal
        value=torch.cat([torch.zeros_like(edge[:,:1]),edge],-1)
        choice=value.argmax(-1)
        assigned=cond.gather(2,choice[:,None,None].expand(-1,a,1)).squeeze(2)
        return dict(logits=assigned,option=choice,manager=value,initial_net=start,
                    conditional=cond,anchor=q,renewal=renewal)
