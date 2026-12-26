"""Compare an unchanged reference, turn-level reachability and inventory contracts."""
import numpy as np
import torch
from frontier import parser,collect
from schedule_frontier import public_features


class Contracts:
    def __init__(self,cfg):
        self.cfg=cfg
        self.values=None

    def guide(self,d):
        n,b=self.cfg.roots,self.cfg.branches
        stream=np.random.default_rng(self.cfg.seed+122818)
        arm=np.arange(n*b)%b
        # Arm one is pure terminal search. Other arms propose overlapping
        # resource portfolios at independent horizons.
        self.deadline=stream.integers(6,12,n*b)
        self.degree=stream.uniform(.51,.94,n*b)
        seat=np.repeat(d["seat"],b)
        start=np.where(arm==1,4,np.maximum(4,self.deadline-2))
        budget=np.where(arm==0,0,self.cfg.budget)
        minimum=np.where(arm==1,255,stream.integers(6,16,n*b))
        return np.stack((seat,start,budget,minimum),1)

    def __call__(self,q,g,x,legal,ep,pad,logits,c,base):
        if self.values is None:
            self.values=torch.as_tensor(np.stack([self.deadline,self.degree],1),device=q.device,dtype=g.dtype)
        ids=q[:,0].long()
        arm=ids[:,None]%self.cfg.branches
        schedule=self.values[ids]
        cheap,saving,scale,impact,flow,extra,reusable,danger,access=public_features(g,x,legal,ep)
        play=legal[:,:,0]>0
        # A charge has positive option value if it is efficient to pack, has
        # a deferred input, or can reuse other resources. No identity tests.
        portable=cheap+1.25*saving>=schedule[:,1:2]
        multiplier=impact & scale
        parked=portable|multiplier
        stored=torch.where(arm==2,parked,
               torch.where(arm==3,parked|flow,
               torch.where(arm==4,parked|impact|(reusable & ~extra),
               torch.where(arm==5,flow|(reusable & ~extra),
               torch.where(arm==6,impact|portable,parked|reusable)))))
        active=(q[:,4:5]<schedule[:,:1]) & (arm>1)
        need_room=(g[:,10:11]>=1) & (arm%2==1)
        protect=active & ~need_room & (~danger | (arm%2==0)) & play & stored
        value=logits.masked_fill(protect,-1e4)
        # Try conserving scaling producers until the cost of their missing
        # inputs has been paid; the real engine evaluates the consequence.
        producers=play & scale & extra & ~impact
        delay=producers & (g[:,8:9]<.2) & (arm>=4)
        value=value-delay.float()*7
        trade=(legal[:,:,6]>0)&(legal[:,:,13]>0)
        value=value+4.*(trade & active & (arm>=5)).float()
        return torch.where((arm[:,0]<=1),base,value.masked_fill(pad,-torch.inf).argmax(-1))


if __name__=="__main__":
    p=parser()
    p.add_argument("--budget",type=int,default=8)
    args=p.parse_args()
    if not 1<=args.budget<=128:raise ValueError("reachability budget")
    collect(args,Contracts(args))
