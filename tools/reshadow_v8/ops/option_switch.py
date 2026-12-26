"""One-factor policy release in a natural game.

Run an independent control alongside a full temporal policy and randomized
open-loop permissions to launch one, one turn, or several interventions.
Sampling never observes sibling outcomes or the actual unseen future. Only
the actor's own public state and earlier decisions update the release clock.
No solver in any arm: causal evidence on the student's own mistakes.
"""
from pathlib import Path
import numpy as np
import torch
from wave import save,sha
from frontier import collect,parser
from temporal_options import load_continuation,advance_history


class Switch:
    extended=True
    shared_search=True
    def __init__(self,c):
        self.args=c
        self.net,self.meta=load_continuation(c.options,"cuda")
        if sha(c.init)!=self.meta["reference"]:raise ValueError("different reference")
        self.threshold=torch.tensor(self.meta["calibration"]["threshold"],device="cuda")

    def guide(self,d):
        c=self.args; n=c.roots*c.branches
        r=np.random.default_rng(c.seed+88716)
        i=np.arange(c.roots)
        d["seat"]=((r.permutation(272)[i%272]+i//272)%2).tolist()
        self.focus=torch.tensor(d["seat"],device="cuda")
        self.h=torch.zeros(n,192,device="cuda")
        self.count=torch.zeros(n,dtype=torch.long,device="cuda")
        self.begin=torch.full_like(self.count,-1)
        self.book=torch.full_like(self.count,-1)
        self.shift=torch.tensor(r.integers(1,7,c.roots),device="cuda")
        # Every physical game has its own unshared private outcome stream.
        return np.stack((np.repeat(d["seat"],c.branches),np.zeros(n),np.zeros(n),np.full(n,255)),1)

    def __call__(self,q,g,x,legal,ep,pad,logits,ctx,base,entities,effects):
        gid=q[:,0].long(); arm=gid%self.args.branches; root=gid//self.args.branches
        own=(q[:,1]==self.focus[root])&(q[:,3]>1)
        turn=q[:,4].long()
        g=g.half().float()
        a=torch.cat((legal,effects),2).half().float()
        e=torch.cat((x,entities),2).half().float()
        h=self.h[gid]
        z=self.net(g,e,a,ep,pad,base,h)-self.threshold[None,:,None]
        z=z.scatter(2,base[:,None,None].expand(-1,2,1),0.).masked_fill(pad[:,None],-1e4)
        any_pick=z.amax(1).argmax(1)
        plan,tactical=z.argmax(2).unbind(1)
        pick=torch.where(arm==4,plan,torch.where(arm==5,tactical,any_pick))
        cnt=self.count[gid]; first=self.begin[gid]; shift=self.shift[root]
        active=((arm==1)|((arm==2)&(cnt==0))|((arm==3)&((first<0)|(first==turn)))|
                ((arm==4)|(arm==5))|((arm==6)&(cnt==shift))|((arm==7)&(cnt>=shift)))
        allow=own&(pick!=base)
        chosen=torch.where(active & allow,pick,base)
        self.count[gid]=cnt+allow.long()
        self.begin[gid]=torch.where(allow & (first<0),turn,first)
        self.book[gid]=torch.where((chosen!=base)&(self.book[gid]<0),cnt,self.book[gid])
        r=torch.arange(len(g),device=g.device)
        self.h[gid]=torch.where(own[:,None],advance_history(h,g,a[r,chosen],a[r,base]),h)
        return chosen


if __name__=="__main__":
    p=parser();p.add_argument("--options",type=Path,required=True)
    c=p.parse_args()
    if c.branches!=8 or c.roots%544:raise ValueError("balanced blocks only")
    actor=Switch(c)
    collect(c,actor)
    save(c.out/"release.json",dict(parent=sha(c.options),search_budget=0,split="train",
        schedule=["control","all","one","turn","strategy","execution","later-one","later-all"],
        shifted=actor.shift.tolist(),first=actor.book.tolist(),
        meaning="randomized eligibility at first/later own deviation or sustained option"))

