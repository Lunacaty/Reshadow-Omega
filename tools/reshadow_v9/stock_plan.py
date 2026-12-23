"""Resource-addressable intentions in one network. The live interface takes the
current public menu and this owner's previous predictions ONLY. Neither an
oracle nor a selected action, card name, deck ID or search result enters it.
"""
import torch
from torch import nn
import torch.nn.functional as F
from collections import Counter
from .options import OptionState

H=9
K=9
W=4+K

def align(keys,last):
    # local id, version, public face-rule, replacement flag. A shifted hand
    # slot may keep its own assignment; a new generation never inherits one.
    same=(keys[:,:,None,:]==last[:,None,:,:4]).all(-1)&(keys[:,:,None,0]>0)
    return (same.float()@last[:,:,4:].float()).float()

def relations(batch,hand):
    """Every hand slot is independently addressable, even if two cards share
    a printed identity. CSR contributes ALL materials; no best-subset alias.
    """
    b,a=batch.legal_valid.shape
    dev=hand.device
    slot=torch.arange(H,device=dev)
    mask=batch.legal_valid[...,None]&hand[:,None,:]
    subjects=(batch.subject[...,None]==slot)&mask
    targets=(batch.target[...,None]==slot)&mask
    used=torch.zeros((b*a,H+1),device=dev)
    if batch.material_idx.numel():
        counts=batch.material_ptr[1:]-batch.material_ptr[:-1]
        j=torch.repeat_interleave(torch.arange(b*a,device=dev),counts,output_size=batch.material_idx.numel())
        ids=batch.material_idx
        used[j,torch.where((ids>=0)&(ids<H),ids,H)]=1.
    materials=(used[:,:H].reshape(b,a,H)>0)&mask
    return torch.stack((subjects,targets,materials),-1).float()

def conditioned(base,impact,roles,legal):
    # "unassigned" carries no direct proposal. This makes an explicit no-plan
    # intervention possible on exactly the same live state.
    adj=(impact.float()*roles[:,None,:,1:].float()).sum((-2,-1))
    return (base.float()+adj).masked_fill(~legal,-1e4)

class StockLayer(nn.Module):
    def __init__(self,d,count):
        super().__init__()
        if count!=K:raise ValueError("bad stock vocabulary")
        self.entity=nn.Sequential(nn.Linear(4*d,d),nn.LayerNorm(d),nn.SiLU())
        self.intent=nn.Linear(d,K)
        self.persistence=nn.Linear(d,K)
        self.read=nn.Sequential(nn.Linear(2*d+36,d//2),nn.LayerNorm(d//2),nn.SiLU())
        self.touch=nn.Linear(d//2,3*(K-1))
        self.query=nn.Linear(d//2,16,bias=False)
        self.key=nn.Linear(d,16*(K-1))
        # Additive geometry: first wave exactly the parent policy.
        for p in (self.persistence,self.touch,self.key):
            nn.init.zeros_(p.weight);nn.init.zeros_(p.bias)

    def forward(self,base,acts,state,memory,batch,last,entities):
        b,a=base.shape
        if last is None or tuple(last.shape)!=(b,H,W):raise ValueError("missing private planning state")
        def pad(x):return F.pad(x[:,:H],(0,0,0,max(0,H-x.shape[1])))
        me=pad(entities)
        face=pad(batch.entity_rule[...,None])
        v=pad(batch.entity)
        g=batch.global_vec
        # Contract of V9Observation: the owner's hand precedes field, facts
        # and anonymous opposing cards, never inferred from hidden slots.
        slots=torch.arange(H,device=g.device)[None,:]
        exists=(slots<torch.round(g[:,11:12]*9))&(v[:,:,0]>.5)&(v[:,:,7]>.5)&(v[:,:,15]>0)&(g[:,:1]>0)
        keys=torch.stack((v[:,:,15],v[:,:,12],face[:,:,0],g[:,29:30].expand(-1,H)),-1).float()*exists[...,None]
        prior=align(keys,last)
        pooled=(acts*batch.legal_valid[...,None]).sum(1)/batch.legal_valid.sum(1).clamp_min(1)[:,None].to(acts.dtype)
        ctx=torch.cat((state,memory,pooled),-1)
        h=self.entity(torch.cat([me,ctx[:,None].expand(-1,H,-1)],-1))
        fresh=self.intent(h).float()
        change=2*torch.tanh(self.persistence(h).float())
        raw=fresh+change*prior
        belief=raw.softmax(-1)*exists[...,None]
        future=torch.cat((keys,belief),-1)
        # Direct effects of interacting with a resource, and a low-rank
        # path for other decisions (e.g. defending or making room to use it).
        u=self.read(torch.cat([acts,acts*state[:,None],batch.legal.to(acts.dtype)],-1))
        direct=(relations(batch,exists)[...,None]*self.touch(u).view(b,a,1,3,K-1).float()).sum(-2)
        indirect=torch.einsum("bad,bhkd->bahk",self.query(u),self.key(h).view(b,H,K-1,16)).float()/12
        impact=(direct+indirect)*exists[:,None,:,None]
        logits=conditioned(base,impact,belief,batch.legal_valid)
        return dict(logits=logits,option=future,impact=impact,manager=raw,fresh=fresh,
                    roles=belief,stock_mask=exists,anchor=base.float())

class StockState(OptionState):
    def __init__(self,device):
        super().__init__(device)
        self.empty=torch.zeros(H,W,device=device)
    def update(self,meta,next_goal):
        if tuple(next_goal.shape)!=(len(meta),H,W):raise ValueError("wrong stock state")
        for row,v in zip(meta,next_goal.detach().unbind(),strict=True):
            self.pending[int(row[0]),int(row[4])]=v
            self.trace.append((int(row[2]),int(row[5]),v))
    def summary(self):
        if self.pending:raise ValueError("orphan manager")
        prev={};same=changed=cross=live=0;hist=Counter()
        tags=torch.stack([v for _,_,v in self.trace]).cpu().tolist()if self.trace else []
        for (p,t,_),rows in zip(self.trace,tags,strict=True):
            seen={}
            for v in rows:
                if v[0]<=0:continue
                key=tuple(v[:4]);z=max(range(K),key=v[4:].__getitem__)
                if key in seen:raise ValueError("duplicate hand reference")
                seen[key]=z,t;hist[z]+=1;live+=1
                if key in prev.get(p,{}):
                    a,u=prev[p][key]
                    same+=a==z;changed+=a!=z;cross+=a==z and u<t and z!=0
            prev[p]=seen
        return dict(parents=len(prev),menus=len(tags),assignments=live,carry=same,
                    revised=changed,cross_turn=cross,roles=dict(hist))
