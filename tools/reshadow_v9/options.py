"""Persistent options, not a second policy. No hindsight input at inference.

Rows are current observation and causal event state; the only carry between
decisions is the discrete goal *previously selected by this network*. The
goal can change at every live menu. Bootstrap option labels, used only by
the trainer, are inferred from ordered actor-visible stock-to-use intervals.
"""
from collections import Counter
import torch
from torch import nn
import torch.nn.functional as F

class OptionLayer(nn.Module):
    def __init__(self,d,k):
        super().__init__()
        self.k=k
        self.context=nn.Sequential(nn.Linear(3*d,d),nn.LayerNorm(d),nn.SiLU())
        self.rank=nn.Linear(d,k)
        self.affinity=nn.Linear(d,k)
        self.worker=nn.Sequential(nn.Linear(3*d,d//2),nn.LayerNorm(d//2),nn.SiLU(),
                                  nn.Linear(d//2,k,bias=False))
        nn.init.zeros_(self.worker[-1].weight)
        nn.init.zeros_(self.affinity.weight)
        nn.init.zeros_(self.affinity.bias)
    def forward(self,logits,acts,state,memory,mask,last):
        b=logits.shape[0]
        if last is None or last.shape!=(b,)or last.dtype!=torch.long:raise ValueError("missing plan carry")
        # Mean is over valid options and commutes with padding/permutation.
        pooled=(acts*mask[...,None]).sum(1)/mask.sum(1).clamp_min(1)[:,None].to(acts.dtype)
        ctx=self.context(torch.cat([state,memory,pooled],-1))
        prior=F.one_hot(last+1,self.k+1)[:,1:].to(ctx.dtype)
        fresh=self.rank(ctx).float()
        # Signed inertia: positive for continue, negative for abandon. Zero at
        # initialization. No intervention threshold or predetermined duration.
        inertia=self.affinity(ctx).float()
        manager=fresh+prior*inertia
        choice=manager.argmax(-1)
        adjustment=self.worker(torch.cat((acts,acts*ctx[:,None,:],acts*memory[:,None,:]),-1)).float()
        conditional=(logits.float().unsqueeze(-1)+adjustment).masked_fill(~mask[:,:,None],-1e4)
        chosen=conditional.gather(2,choice[:,None,None].expand(-1,logits.shape[1],1)).squeeze(2)
        return dict(logits=chosen,option=choice,manager=manager,conditional=conditional,
                    fresh=fresh,affinity=inertia)

class OptionState:
    """One instance per wave. No peeking at counterfactual arms or reusing
    a model's carry in a sibling lane. The matched validation arm 6 is the
    legacy comparator and must never enter this table.
    """
    def __init__(self,device):
        self.empty=torch.tensor(-1,dtype=torch.long,device=device)
        self.pending={}
        self.trace=[]
    def take(self,meta):
        ids=[(int(r[0]),int(r[4]))for r in meta]
        if (len(set(ids))!=len(ids) or any(r[3]!=5 or r[4]!=r[13] or r[8]<2 or r[0]<0 for r in meta)):
            raise ValueError("not an autonomous option owner")
        return torch.stack([self.pending.get(k,self.empty)for k in ids])
    def update(self,meta,next_goal):
        if next_goal.shape!=(len(meta),):raise ValueError("missing next goal")
        for row,v in zip(meta,next_goal.detach().unbind(),strict=True):
            key=int(row[0]),int(row[4])
            self.pending[key]=v
            self.trace.append((int(row[2]),int(row[5]),v))
    def drop(self,lane):
        for seat in (0,1):self.pending.pop((lane,seat),None)
    def summary(self):
        if self.pending:raise ValueError("orphan option owner")
        seq=[(p,t)for p,t,_ in self.trace]
        tags=torch.stack([v for _,_,v in self.trace]).tolist() if seq else []
        switches=carry=cross=0
        prev={};hist=Counter();runs=Counter()
        longest=0
        for (p,t),z in zip(seq,tags,strict=True):
            hist[z]+=1
            if p in prev:
                old,turn=prev[p]
                switches+=z!=old;carry+=z==old;cross+=t>turn and z==old
                if z!=old:runs[p]=0
            prev[p]=z,t
            runs[p]+=1;longest=max(longest,runs[p])
        return dict(parents=len(prev),menus=len(seq),carry=carry,switch=switches,
                    across_turn=cross,longest=longest,usage=dict(hist))
