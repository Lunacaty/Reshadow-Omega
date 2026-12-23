"""Policy-native support for exceptional choices. No external advisor at inference.

A null logit competes with actions in the auxiliary objective, not in the
game. A sparse residual in the *existing policy* gives the optimizer a way
to cross a large gap on supported actions without shifting every near tie.
"""
import torch
import torch.nn.functional as F
from torch import nn


class ConditionalSupport(nn.Module):
    def __init__(self,cfg,spec,width=96):
        super().__init__()
        d=cfg.state_dim
        self.objects=nn.Linear(spec.entity_dim,48,bias=False)
        self.position=nn.Sequential(nn.Linear(spec.global_dim+2*d+96,width),nn.LayerNorm(width),nn.SiLU())
        self.item=nn.Sequential(nn.Linear(d+spec.legal_dim+96,width),nn.LayerNorm(width),nn.SiLU())
        self.query=nn.Sequential(nn.Linear(5*width,width),nn.LayerNorm(width),nn.SiLU(),nn.Linear(width,1))
        nn.init.zeros_(self.query[-1].weight)
        nn.init.constant_(self.query[-1].bias,-3.)
        self.width=width

    def forward(self,base,act,context,mem,batch):
        # All inputs are from the actor's existing public channels. The
        # object key is deliberately not a scalar predictor: use the legal
        # pointers for binding. There is no token for a card identity.
        valid=batch.legal_valid
        b,a=valid.shape
        if a==0:
            return base,base.new_zeros(b,1)
        ent=batch.entity.clone()
        ent[:,:,15]=0.
        em=self.objects(ent)
        def gather(idx):
            if em.shape[1]==0:return em.new_zeros((b,a,em.shape[2]))
            safe=idx.long().clamp(0,em.shape[1]-1)
            ok=(idx>=0)&(idx<em.shape[1])&batch.entity_valid.gather(1,safe)
            return em.gather(1,safe.unsqueeze(-1).expand(-1,-1,em.shape[-1]))*ok.unsqueeze(-1)
        def pool(x,mask):
            if x.shape[1]==0:return x.new_zeros((b,2*x.shape[2]))
            mask=mask.unsqueeze(-1)
            mu=(x*mask).sum(1)/mask.sum(1).clamp_min(1).to(x.dtype)
            mx=x.masked_fill(~mask,torch.finfo(x.dtype).min).amax(1)
            mx=torch.where(mask.any(1),mx,torch.zeros_like(mx))
            return torch.cat([mu,mx],-1)
        pos=self.position(torch.cat([batch.global_vec,context,mem,pool(em,batch.entity_valid)],-1))
        item=self.item(torch.cat([act,batch.legal,gather(batch.subject),gather(batch.target)],-1))
        menu=pool(item,valid)[:,None].expand(-1,a,-1)
        pos=pos[:,None].expand_as(item)
        extra=self.query(torch.cat([pos,item,item*pos,menu],-1)).squeeze(-1).float()
        choices=torch.cat([extra.new_zeros((b,1)),extra.masked_fill(~valid,-1.e4)],1)
        mass=F.softmax(choices,dim=1)[:,1:]
        # Initial change is exactly zero at every menu width. Auxiliary
        # gradients remain available on both sides of this ordinary ReLU.
        result=base.float()+2.*F.relu(mass-.22)
        return result.masked_fill(~valid,-1.e4),choices
