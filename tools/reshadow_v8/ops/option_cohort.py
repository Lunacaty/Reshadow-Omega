"""Closed-loop policy improvement in the train partition only.

Frozen G81 remains a common reference. The first branch acts greedily under
the learned option critic. Other branches vary intervention propensity and
public feature preferences, drawn before play, on the same physical deal.
Normal terminal outcomes select new comparisons, not a handcrafted surrogate.
"""
from pathlib import Path
import numpy as np
import torch
from frontier import collect, parser
from option_learner import load_policy
from wave import sha


def evaluate_options(net,g,x,legal,ep,pad,base,entities,effects):
    # An actor-visible semantic projection exists for each legal action.
    # Match quantisation of historical reading, not the real hidden state.
    return net(g.half().float(),torch.cat((x,entities),2).half().float(),
               torch.cat((legal,effects),2).half().float(),ep,pad,base)


class PolicyCohort:
    extended=True
    shared_search=True
    def __init__(self,cfg):
        self.cfg=cfg
        self.policy,meta=load_policy(cfg.options,"cuda")
        if sha(cfg.init)!=meta["reference"]:
            raise ValueError("option learner requires the matching frozen reference")
        self.prior=sha(cfg.options)
        self.parameters=None

    def guide(self,d):
        rng=np.random.default_rng(self.cfg.seed+140317)
        n=self.cfg.roots*self.cfg.branches
        arm=np.arange(n)%self.cfg.branches
        # Each intervention takes place only at a normal legal choice.
        # Arm 1 is a deterministic, unperturbed deployment of the new head.
        self.brake=np.array([0.,0.,1.5,-1.,0.,.5])[arm].astype("f")
        self.scale=np.array([0.,0.,0.,0.,1.8,1.8])[arm].astype("f")
        self.proj=rng.standard_normal((n,24)).astype("f")
        self.cut=rng.integers(2,10,n)
        return np.stack((np.repeat(d['seat'],self.cfg.branches),np.full(n,self.cfg.start),
                   np.full(n,self.cfg.budget),np.full(n,255)),1)

    def __call__(self,q,g,x,legal,ep,pad,logits,ctx,base,entities,effects):
        if self.parameters is None:
            self.parameters=[torch.as_tensor(z,device=g.device) for z in
                             (self.brake,self.scale,self.proj,self.cut)]
        v=evaluate_options(self.policy,g,x,legal,ep,pad,base,entities,effects)
        i=q[:,0].long()
        brake,scale,proj,cut=[t[i] for t in self.parameters]
        switch=(i%self.cfg.branches==5)&(q[:,4]>=cut)
        eps=scale[:,None]*torch.where(switch,-1.,1.)[:,None]
        signal=(effects*proj[:,None,:]).sum(-1)/effects.norm(dim=2).clamp_min(1)
        v=v+eps*signal-brake[:,None]
        return v.scatter(1,base[:,None],0.).masked_fill(pad,-torch.inf).argmax(-1)


if __name__=="__main__":
    p=parser()
    p.add_argument("--options",required=True,type=Path)
    p.add_argument("--start",type=int,default=5)
    p.add_argument("--budget",type=int,default=12)
    c=p.parse_args()
    assert c.branches==6 and 0<=c.start<=20 and 0<=c.budget<=128
    actor=PolicyCohort(c)
    collect(c,actor)
    from wave import save
    save(c.out/"option_source.json",dict(model=actor.prior,learner=sha(Path(__file__).with_name("option_learner.py")),
         arms=["reference","learned","conservative","permissive","semantic","temporal"],
         split="train",shared_tactical=True))

