"""Probe coherent option tenure vs local release under one game rule.

At every natural opening public effect prices are sampled independent of the
construction. A switch is allowed for one decision, an observed own-turn, a
delayed first divergence or a sequence of decisions. Only the battle result
can select the path. No game- or card-specific label reaches this controller.
"""
from pathlib import Path
import numpy as np
import torch
from frontier import parser,collect
from wave import save,sha
from temporal_options import load_continuation,advance_history
from portfolio_frontier import Portfolio
from option_market import Market


class Cycle(Market):
    def __init__(self,c):
        super().__init__(c)
        self.reserve=Portfolio(c)
        self.net,self.spec=load_continuation(c.options,"cuda")
        if sha(c.init)!=self.spec["reference"]:raise ValueError("wrong actor")
        self.margin=torch.tensor(self.spec["calibration"]["threshold"],device="cuda")

    def guide(self,d):
        cfg=super().guide(d);self.reserve.guide(d)
        c=self.args;n=len(cfg)
        r=np.random.default_rng(c.seed+41417)
        self.h=torch.zeros(n,192,device="cuda")
        self.gaps=torch.tensor(r.integers(0,4,n),device="cuda")
        self.clock=torch.zeros(n,dtype=torch.long,device="cuda")
        self.start=torch.full_like(self.clock,-1)
        self.cooldown=torch.tensor(r.integers(1,5,n),device="cuda")
        self.edits=torch.zeros(c.branches,dtype=torch.long,device="cuda")
        self.sample=torch.tensor(r.uniform(.3,1.55,size=n),device="cuda",dtype=torch.float)
        return cfg

    def __call__(self,q,g,x,legal,ep,pad,logits,ctx,base,entities,effects):
        b=self.args.branches
        i=q[:,0].long();arm=i%b
        own=(q[:,1]==self.focal[i//b])&(q[:,3]>1)
        turn=q[:,4].long(); live=q[:,5]<0
        terms=(q,g,x,legal,ep,pad,logits,ctx,base,entities,effects)
        aged=super().__call__(*terms)
        reserving=self.reserve(*terms)
        act=torch.cat((legal,effects),2).half().float()
        ents=torch.cat((x,entities),2).half().float()
        state=g.half().float();h=self.h[i]
        z=self.net(state,ents,act,ep,pad,base,h)
        threshold=self.margin[None,:,None]
        # The learned release and an uninformed proposal see exactly the
        # same public menu. A wider release subset is intervention-only.
        wider=torch.where((arm==2)|(arm==4)|(arm==5),self.sample[i],0.)
        score=(z-threshold+wider[:,None,None]).amax(1)
        score=score.scatter(1,base[:,None],0.).masked_fill(pad,-1e4)
        student=score.argmax(1)
        alt=torch.where((arm==3)|(arm==6),reserving,torch.where((arm==5)|(arm==7),aged,student))
        attempt=own & live & (alt!=base)
        clock=self.clock[i];begin=self.start[i]
        ready=(clock>=self.gaps[i]) | (arm==1) | (arm==3) | (arm==6)
        # Past interventions can affect later proposals, never vice versa.
        release=(arm==1)|(arm==3)|(arm==6)|((arm==2)&(begin<0))|((arm==4)&((begin<0)|(begin==turn)))|((arm==5)|(arm==7))&((begin<0)|(turn<begin+self.cooldown[i]))
        active=attempt&ready&release
        fallback=torch.where((arm==3)|(arm==5)|(arm==6)|(arm==7),
                       torch.where(student!=base,student,base),base)
        # If an arm is not currently releasing its price intervention, the
        # learned student remains available, but the reference arm is pure.
        chosen=torch.where(active,alt,fallback)
        chosen=torch.where((arm==0)|~own,base,chosen)
        actual=torch.where(live,chosen,q[:,5].long())
        self.start[i]=torch.where(active&(begin<0),turn,begin)
        self.clock[i]=clock+attempt.long()
        rows=torch.arange(len(g),device=g.device)
        self.h[i]=torch.where(own[:,None],advance_history(h,state,act[rows,actual],act[rows,base]),h)
        self.edits.scatter_add_(0,arm,(own&live&(chosen!=base)).long())
        return chosen


if __name__=="__main__":
    p=parser()
    p.add_argument("--options",type=Path,required=True)
    p.add_argument("--start",type=int,default=5); p.add_argument("--budget",type=int,default=18)
    c=p.parse_args()
    if c.branches!=8 or c.roots%544 or not 1<=c.budget<=128:raise ValueError("release grid")
    policy=Cycle(c)
    collect(c,policy)
    save(c.out/"cycle.json",dict(parent=sha(c.options),edits=policy.edits.tolist(),seed=c.seed,
          split="train",scope="turn-level option periods, identical tactical budgets and terminal utility only"))

