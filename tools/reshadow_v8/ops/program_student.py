"""V8 C1: distil a receding, six-policy public controller into one
causal action selector with a memory of actions ACTUALLY taken.

The learned change is relative to a fixed direct model. Hypothetical
policies each own a private copy; a physical player may only move from
the history before the vote into one of the two original first actions.
Future actions, votes and results are objectives, never model inputs.
"""
from pathlib import Path
import numpy as np
import torch
from torch import nn
import torch.nn.functional as F
from wave import sha, ROSTER
from recurrent_plan import ForkedProgram
from finish_sequence import anonymous,block

VERSION="c1-action-program-01"
CAPSULE="a3f89dedc764796e2591a31d8739f524d7a16e03f285757d34e195a4ea4d472e"
BOOTSTRAP="38eb80892a2bc424e9660abe6df2e96f2d759482356cdda733d75c244deb6dc4"
SLOTS=3
EVENT=74

def token(menu,extra):
    # Subject/target indices and absolute ordinals do not enter memory.
    return torch.cat((menu[...,:12],menu[...,15:21],menu[...,36:68],extra),-1)

def bounded(scores,pad):
    return scores.masked_fill(pad,-1e4)

def aggregate(z,pad):
    valid=(~pad).unsqueeze(-1)
    return z.masked_fill(~valid,0).sum(1)/valid.sum(1).clamp_min(1),z.masked_fill(~valid,-1e3).amax(1)

def pack(z,c):
    return torch.cat((z/c.clamp_min(1).sqrt(),torch.log1p(c)),2).flatten(1)

class ProgramPolicy(nn.Module):
    def __init__(self,w):
        super().__init__()
        self.actor=nn.LayerNorm(192)
        self.context=block(15+192,w)
        self.events=block((EVENT+1)*SLOTS,w)
        self.entities=block(51+24,w)
        self.state=block(w*4,w)
        self.action=block(166+24,w)
        self.choice=block(w*3+3,w)
        self.joint=block(w*3,w)
        self.encoder=block(w*4,w)
        self.normalize=nn.Sequential(nn.LayerNorm(w),nn.SiLU(),nn.Dropout(.08))
        self.preference=nn.Linear(w,1)
        self.effect=nn.Linear(w,2*EVENT)
        self.score=nn.Linear(w,1)
        self.marginal=nn.Linear(w,1)
        # Neutral prior for the first update.
        nn.init.zeros_(self.preference.weight)
        nn.init.zeros_(self.preference.bias)

    def forward(self,g,x,xe,y,ye,actor,ep,pad,history,prior,targets=None):
        state=self.context(torch.cat((g[:,:15],self.actor(actor)),1))
        ent=self.entities(torch.cat((x[:,:,:17],x[:,:,18:],xe),2))
        ctx=self.state(torch.cat((state,self.events(history),*aggregate(ent,ep)),1))
        ef=F.pad(ent.masked_fill(ep[:,:,None],0.),(0,0,1,0))
        def pointer(k):
            index=(y[:,:,k]*32).round().long().clamp(0,x.size(1))
            return ef.gather(1,index.unsqueeze(-1).expand(-1,-1,ef.size(-1)))
        move=self.action(torch.cat((anonymous(y),ye),2))
        prior=bounded(prior,pad)
        top=prior.amax(1,keepdim=True)
        other=prior.softmax(1)
        hints=torch.stack(((prior-top).clamp(-6,0)/4,other,(prior==top).float()),2)
        q=self.choice(torch.cat((move,pointer(12),pointer(13),hints),2))
        z=self.joint(torch.cat((ctx,*aggregate(q,pad)),1)).unsqueeze(1)
        encoded=self.normalize(self.encoder(torch.cat((q,z.expand_as(q),q*z,q-z),2)))
        change=self.preference(encoded).squeeze(-1).float()
        # The reference remains deployable without the adapter. Give the
        # new scorer enough room to overturn a high-confidence action, but
        # never change a hard legality decision or a protected ending.
        logits=bounded(prior+2.6*torch.tanh(change/2.6),pad)
        if targets is None:return logits
        row=torch.arange(len(g),device=g.device)
        selected=encoded[row,targets]
        return (logits,self.score(selected).squeeze(1),self.effect(selected),
                self.marginal(encoded).squeeze(-1).float())

def load(path,bank,device):
    d=torch.load(path,map_location=device,weights_only=True)
    if (d["version"]!=VERSION or d["policy"]!=CAPSULE or d["roster"]!=ROSTER or
        d["rules"]!=bank.rules_hash or d["code"]!=sha(__file__)):
        raise ValueError("inconsistent V8C1 state")
    model=ProgramPolicy(d["width"]).to(device)
    model.load_state_dict(d["state"],strict=True)
    return model,d

class Student(ForkedProgram):
    def __init__(self,policy,n,stride,enabled,logging):
        self.model=policy.eval()
        self.stride=stride
        self.offset=n*stride
        self.staged=torch.zeros(n,device="cuda",dtype=torch.bool)
        self.enabled=torch.as_tensor(enabled,dtype=torch.bool,device="cuda")
        size=n*(stride+2)
        self.last=torch.zeros(size,device="cuda",dtype=torch.long)
        self.hist=torch.zeros((size,SLOTS,EVENT+1),device="cuda")
        self.changed=torch.zeros(n,device="cuda",dtype=torch.long)
        self.logging=logging
        self.frozen=[]
        self.anchor=[]

    def inherit(self,to,parent):
        self.hist[to]=self.hist[parent]
        self.last[to]=self.last[parent]

    def apply(self,keys,choice,cache):
        (symbols,)=cache
        ar=torch.arange(len(keys),device=keys.device)
        self.hist[keys,-1,:EVENT]+=symbols[ar,choice]
        self.hist[keys,-1,EVENT]+=1.

    def rank(self,lanes,t,g,x,y,actor,public,pad,ep,own,leaf,real,scores,claimed):
        ix=torch.where(own&(t>0)&~leaf&((~pad).sum(1)>1))[0]
        if not len(ix):return scores,None
        key=lanes[ix];ids=key//self.stride
        here=real[ix]
        if self.staged[ids[here]].any():raise ValueError("missing actual choice")
        tick=t[ix]-self.last[key]
        if (tick<0).any():raise ValueError("crossed histories")
        now=self.hist[key]
        source=torch.arange(SLOTS,device="cuda")[None,:]+tick[:,None]
        now=now.gather(1,source.clamp_max(SLOTS-1)[:,:,None].expand(-1,-1,EVENT+1))
        now.masked_fill_(source[:,:,None]>=SLOTS,0.)
        self.hist[key]=now;self.last[key]=t[ix]
        base=scores[ix].half().float()
        if self.logging and here.any():
            fresh=ix[here]
            self.frozen.append(scores[fresh][~pad[fresh]].half().cpu().numpy())
            self.anchor.append(torch.stack((ids[here],t[fresh],claimed[fresh].long(),
                   bounded(scores[fresh],pad[fresh]).argmax(1)),1).int().cpu().numpy())
        e=x.size(1)
        xe=public[ix,:e].half().float();ye=public[ix,e:].half().float()
        menu=y[ix].half().float()
        offered=self.model(g[ix].half().float(),x[ix].half().float(),xe,menu,ye,actor[ix].half().float(),
                     ep[ix],pad[ix],pack(now[:,:,:EVENT],now[:,:,EVENT:]),base)
        allow=self.enabled[ids]&~claimed[ix]
        current=torch.where(allow[:,None],offered,scores[ix])
        changed=(bounded(current,pad[ix]).argmax(1)!=bounded(scores[ix],pad[ix]).argmax(1))
        self.changed[ids[here]]+=changed[here].long()
        scores[ix]=current.to(scores.dtype)
        return scores,(ix,key,(token(menu,ye),))

    def seal(self,root):
        h=np.concatenate(self.anchor);p=np.concatenate(self.frozen)
        with np.load(root/"playbook.npz",allow_pickle=False) as q:
            if not np.array_equal(h[:,:2],q["h"][:,:2]) or len(p)!=len(q["p"]):
                raise ValueError("unmatched anchor")
        if not np.isfinite(p).all():raise ValueError("anchor overflow")
        out=root/"reference.npz"
        np.savez_compressed(out,prior=p,base=h[:,3],closed=h[:,2])
        return sha(out)
